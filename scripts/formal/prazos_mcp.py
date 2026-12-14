#!/usr/bin/env python3
"""Biblioteca, CLI, servidor MCP stdio e servidor HTTP local para cálculo de prazos.

Delega toda a computação de datas, calendário e regras normativas ao binário Rust
`scripts/formal/prazos/target/release/prazos` usando apenas a biblioteca padrão Python 3.9+.

Importante: esta camada tem nível `teste` / cálculo (NÃO é prova formal) e não substitui
conferência na fonte oficial nem análise jurídica do caso concreto.
"""

from __future__ import annotations

import argparse
import datetime as dt
import ipaddress
import json
import re
import subprocess
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, BinaryIO, Sequence

DIR_FORMAL = Path(__file__).resolve().parent
RAIZ_REPO = DIR_FORMAL.parents[1]
DEFAULT_BIN_PATH = DIR_FORMAL / "prazos/target/release/prazos"
DEFAULT_CALENDARIO_DIR = DIR_FORMAL / "dados/calendario"

VERSAO_SERVICO = "0.1.0"
DATA_ISO_RE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
IBGE_RE = re.compile(r"[0-9]{7}")
TRIBUNAL_RE = re.compile(r"[A-Z0-9_-]{2,20}")

UFS_VALIDAS = frozenset(
    {
        "AC",
        "AL",
        "AP",
        "AM",
        "BA",
        "CE",
        "DF",
        "ES",
        "GO",
        "MA",
        "MT",
        "MS",
        "MG",
        "PA",
        "PB",
        "PR",
        "PE",
        "PI",
        "RJ",
        "RN",
        "RS",
        "RO",
        "RR",
        "SC",
        "SP",
        "SE",
        "TO",
    }
)

ARQUIVOS_IGNORADOS_CALENDARIO = frozenset(
    {"schema.json", "regras-schema.json", "regras-codigos.json"}
)

PARAMETROS_PUBLICOS = frozenset(
    {
        "data",
        "n",
        "regime",
        "codigo",
        "uf",
        "municipio_ibge",
        "tribunal",
        "incluir_nacional",
        "dobra",
        "autos_fisicos",
        "disponibilizacao_dje",
        "modalidade_art231",
        "excecao_cpp_798_a",
    }
)

AVISO_GARANTIA_NAO_PROVA = (
    "Este cálculo NÃO é parecer jurídico e NÃO prova que o prazo do caso concreto "
    "está juridicamente certo: apenas partes específicas da aritmética de calendário e "
    "do núcleo abstrato de contagem do CPC possuem prova formal em Lean 4/Aeneas/Kani "
    "(ver NIVEIS.md); os dados de calendário, regras de outros códigos em Rust, parsers, "
    "trilha e esta camada API/MCP/CLI NÃO são prova formal e dependem de conferência "
    "na fonte oficial e nos autos."
)

TOOL_CALCULAR_PRAZO: dict[str, Any] = {
    "name": "calcular_prazo",
    "description": (
        "Calcula prazos processuais brasileiros delegando ao motor Rust `prazos` com "
        "trilha cronológica auditável, normas oficiais e bloco explícito de garantias "
        "(incluindo avisos de pendência em `pendentes/*.json`). NÃO é prova formal do "
        "caso concreto nem parecer jurídico."
    ),
    "inputSchema": {
        "type": "object",
        "additionalProperties": False,
        "required": ["data"],
        "properties": {
            "data": {
                "type": "string",
                "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                "description": "Data base (publicação ou começo) no formato ISO YYYY-MM-DD.",
            },
            "n": {
                "type": "integer",
                "minimum": 0,
                "description": (
                    "Quantidade de dias do prazo. Obrigatório exceto para regras com prazo "
                    "padrão embutido (ex.: `cpc-art-1003-par5-recursos`, `cpc-art-1023-embargos-declaracao`)."
                ),
            },
            "regime": {
                "type": "string",
                "enum": ["uteis", "corridos"],
                "description": "Regime de contagem (`uteis` ou `corridos`) quando `codigo` não é informado.",
            },
            "codigo": {
                "type": "string",
                "description": (
                    "Regra normativa (ex.: `cpc-art-183`, `cpc-art-224-par2-dje`, `cpc-art-229`, "
                    "`cpc-art-231-termo-inicial`, `clt-art-775`, `jec-art-12-a`, `cpp-art-798`, "
                    "`cpp-art-798-a`, `lei-9784-art-66`, `paf-dec-70235-art-5`)."
                ),
            },
            "uf": {
                "oneOf": [
                    {"type": "string"},
                    {"type": "array", "items": {"type": "string"}},
                ],
                "description": "Sigla(s) de UF brasileira (ex.: 'SP').",
            },
            "municipio_ibge": {
                "oneOf": [
                    {"type": "string"},
                    {"type": "array", "items": {"type": "string"}},
                ],
                "description": "Código(s) IBGE de 7 dígitos do município (ex.: '3550308').",
            },
            "tribunal": {
                "oneOf": [
                    {"type": "string"},
                    {"type": "array", "items": {"type": "string"}},
                ],
                "description": "Sigla(s) de tribunal (ex.: 'TJSP', 'STJ', 'JF').",
            },
            "incluir_nacional": {
                "type": "boolean",
                "default": True,
                "description": "Indica se feriados e suspensões nacionais devem ser considerados.",
            },
            "dobra": {
                "type": "boolean",
                "default": False,
                "description": "Aplica dobra (2x) do prazo quando suportada pela regra.",
            },
            "autos_fisicos": {
                "type": "boolean",
                "default": True,
                "description": "Para `cpc-art-229`, indica autos físicos (true) ou eletrônicos (false).",
            },
            "disponibilizacao_dje": {
                "type": "string",
                "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                "description": "Data de disponibilização prévia no DJe (YYYY-MM-DD).",
            },
            "modalidade_art231": {
                "type": "string",
                "description": "Modalidade do termo inicial do art. 231 do CPC (I a IX ou nome snake_case).",
            },
            "excecao_cpp_798_a": {
                "type": "boolean",
                "default": False,
                "description": "Exceção do art. 798-A do CPP (réu preso, Lei Maria da Penha ou medida urgente).",
            },
        },
    },
}


def _caminho_relativo_ou_str(caminho: Path) -> str:
    try:
        return caminho.resolve().relative_to(RAIZ_REPO.resolve()).as_posix()
    except ValueError:
        return str(caminho)


def _validar_data_iso(valor: Any, campo: str) -> str:
    if not isinstance(valor, str) or DATA_ISO_RE.fullmatch(valor) is None:
        raise ValueError(f"'{campo}' deve ser string ISO YYYY-MM-DD, obtido {valor!r}")
    try:
        dt.date.fromisoformat(valor)
    except ValueError as exc:
        raise ValueError(f"'{campo}' não é uma data gregoriana válida: {valor!r}") from exc
    return valor


def _validar_bool(valor: Any, campo: str) -> bool:
    if not isinstance(valor, bool):
        raise ValueError(f"'{campo}' deve ser booleano, obtido {valor!r}")
    return valor


def _normalizar_lista_codigos(valor: str | Sequence[str] | None, campo: str) -> list[str]:
    if valor is None:
        return []
    if isinstance(valor, str):
        itens: list[str] = [valor]
    elif isinstance(valor, (list, tuple)):
        itens = list(valor)
    else:
        raise ValueError(f"'{campo}' deve ser string, lista de strings ou None")

    out: list[str] = []
    for item in itens:
        if not isinstance(item, str) or not item.strip():
            raise ValueError(f"item inválido em '{campo}': {item!r}")
        out.append(item.strip())
    return out


def _validar_ufs(valor: str | Sequence[str] | None) -> list[str]:
    brutos = _normalizar_lista_codigos(valor, "uf")
    out: list[str] = []
    for u in brutos:
        norm = u.upper()
        if norm not in UFS_VALIDAS:
            raise ValueError(f"sigla de UF inválida: {u!r}")
        out.append(norm)
    return out


def _validar_municipios_ibge(valor: str | Sequence[str] | None) -> list[str]:
    brutos = _normalizar_lista_codigos(valor, "municipio_ibge")
    for m in brutos:
        if IBGE_RE.fullmatch(m) is None:
            raise ValueError(f"código IBGE de município inválido (esperados 7 dígitos): {m!r}")
    return brutos


def _validar_tribunais(valor: str | Sequence[str] | None) -> list[str]:
    brutos = _normalizar_lista_codigos(valor, "tribunal")
    out: list[str] = []
    for t in brutos:
        norm = t.upper()
        if TRIBUNAL_RE.fullmatch(norm) is None:
            raise ValueError(f"código de tribunal inválido: {t!r}")
        out.append(norm)
    return out


def _listar_arquivos_calendario(cal_dir: Path) -> list[Path]:
    if not cal_dir.is_dir():
        raise FileNotFoundError(f"diretório de calendário inexistente: {cal_dir}")
    arquivos = sorted(
        p
        for p in cal_dir.iterdir()
        if p.is_file()
        and p.suffix == ".json"
        and p.name not in ARQUIVOS_IGNORADOS_CALENDARIO
        and not p.name.startswith("vetores-")
    )
    if not arquivos:
        raise FileNotFoundError(f"nenhum arquivo JSON de calendário encontrado em {cal_dir}")
    return arquivos


def coletar_avisos_pendencia(
    cal_dir: Path,
    *,
    ufs: Sequence[str],
    municipios_ibge: Sequence[str],
    tribunais: Sequence[str],
) -> list[dict[str, Any]]:
    """Consulta `pendentes/*.json` para entes solicitados com cobertura pendente."""
    pendentes_dir = cal_dir / "pendentes"
    if not pendentes_dir.is_dir():
        return []

    avisos: list[dict[str, Any]] = []
    ufs_set = list(dict.fromkeys(ufs))
    mun_set = list(dict.fromkeys(municipios_ibge))
    trib_set = list(dict.fromkeys(tribunais))

    for arq in sorted(pendentes_dir.glob("*.json")):
        try:
            doc = json.loads(arq.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            continue
        itens = doc.get("pendentes")
        if not isinstance(itens, list):
            continue
        fonte = _caminho_relativo_ou_str(arq)

        por_ibge = {
            item["ibge"]: item
            for item in itens
            if isinstance(item, dict) and isinstance(item.get("ibge"), str)
        }
        for mun in mun_set:
            item = por_ibge.get(mun)
            if item is not None:
                avisos.append(
                    {
                        "escopo": "municipio_ibge",
                        "codigo": mun,
                        "nome": item.get("municipio"),
                        "uf": item.get("uf"),
                        "status": item.get("status"),
                        "motivo": item.get("motivo"),
                        "portal_oficial": item.get("portal_oficial"),
                        "fonte_pendencia": fonte,
                    }
                )

        por_codigo = {
            item["codigo"]: item
            for item in itens
            if isinstance(item, dict)
            and isinstance(item.get("codigo"), str)
            and "ibge" not in item
        }
        for trib in trib_set:
            item = por_codigo.get(trib)
            if item is not None:
                avisos.append(
                    {
                        "escopo": "tribunal",
                        "codigo": trib,
                        "nome": item.get("nome"),
                        "status": item.get("status"),
                        "motivo": item.get("motivo"),
                        "portal": item.get("portal"),
                        "fonte_pendencia": fonte,
                    }
                )

        if arq.name == "estaduais.json":
            por_uf = {
                str(item.get("uf") or item.get("codigo")): item
                for item in itens
                if isinstance(item, dict) and (item.get("uf") or item.get("codigo"))
            }
            for uf_cod in ufs_set:
                item = por_uf.get(uf_cod)
                if item is not None:
                    avisos.append(
                        {
                            "escopo": "uf",
                            "codigo": uf_cod,
                            "nome": item.get("nome"),
                            "status": item.get("status"),
                            "motivo": item.get("motivo"),
                            "fonte_pendencia": fonte,
                        }
                    )

    return avisos


def montar_bloco_garantias(
    *,
    cal_dir: Path,
    arquivos_calendario: Sequence[Path],
    ufs: Sequence[str],
    municipios_ibge: Sequence[str],
    tribunais: Sequence[str],
) -> dict[str, Any]:
    """Monta o bloco explícito de níveis de garantia alinhado a `NIVEIS.md`."""
    avisos = coletar_avisos_pendencia(
        cal_dir, ufs=ufs, municipios_ibge=municipios_ibge, tribunais=tribunais
    )
    return {
        "aviso": AVISO_GARANTIA_NAO_PROVA,
        "nao_eh_prova_formal_do_caso_concreto": True,
        "referencia_niveis": "NIVEIS.md",
        "partes": {
            "aritmetica_calendario": {
                "niveis": ["kernel-lean+aeneas", "kani"],
                "prova_formal": True,
                "modulo": "nucleo_legal",
                "escopo": (
                    "Aritmética de datas gregorianas, Páscoa e intervalos anuais em "
                    "nucleo_legal/prazos nos domínios assumidos (não cobre leitura de JSON nem texto legal)."
                ),
                "origem": [
                    "scripts/formal/nucleo-legal/src/lib.rs",
                    "scripts/formal/lean-aeneas/Refinamento.lean",
                    "scripts/formal/prazos/src/data.rs",
                    "scripts/formal/prazos/src/pascoa.rs",
                    "scripts/formal/prazos/src/calendario.rs",
                ],
            },
            "nucleo_contagem_cpc": {
                "niveis": ["kernel-lean", "kernel-lean+aeneas"],
                "prova_formal": True,
                "modulo": "Formal.Prazos + Refinamento.lean",
                "escopo": (
                    "Modelo abstrato da contagem de prazos do CPC em Formal.Prazos (kernel-lean) e "
                    "refinamento Charon/Aeneas em Refinamento.lean (kernel-lean+aeneas); "
                    "não prova fidelidade jurídica ao caso concreto."
                ),
                "origem": [
                    "scripts/formal/lean/Formal/Prazos.lean",
                    "scripts/formal/lean-aeneas/Refinamento.lean",
                ],
            },
            "regras_outros_codigos": {
                "niveis": ["kernel-lean", "teste"],
                "prova_formal": False,
                "modulo": "Formal.PrazosCodigos (modelo) + regras.rs / regimes_corridos.rs",
                "escopo": (
                    "Modelo em Formal.PrazosCodigos (kernel-lean) combinado com implementação Rust em "
                    "regras.rs e regimes_corridos.rs no nível teste (sem refinamento Aeneas)."
                ),
                "origem": [
                    "scripts/formal/lean/Formal/PrazosCodigos.lean",
                    "scripts/formal/prazos/src/regras.rs",
                    "scripts/formal/prazos/src/regimes_corridos.rs",
                ],
            },
            "calendario_dados": {
                "niveis": ["dado-com-fonte", "teste"],
                "prova_formal": False,
                "escopo": (
                    "Não é prova formal: dados de feriados e suspensões em JSON com fonte oficial "
                    "(URN/link/trecho/sha256) validados por schema e testes determinísticos; "
                    "entes sem coleta verificada constam em avisos_pendencia."
                ),
                "arquivos_carregados": [_caminho_relativo_ou_str(p) for p in arquivos_calendario],
                "avisos_pendencia": avisos,
            },
            "parser_trilha_api_mcp": {
                "niveis": ["teste"],
                "prova_formal": False,
                "escopo": (
                    "Nível teste / cálculo (não é prova formal): parsing de parâmetros, serialização "
                    "da trilha, CLI Rust (main.rs) e biblioteca/servidores Python (prazos_mcp.py)."
                ),
                "origem": [
                    "scripts/formal/prazos/src/main.rs",
                    "scripts/formal/prazos_mcp.py",
                ],
            },
        },
    }


def _eh_regra_cpp_798_a(codigo: str) -> bool:
    norm = codigo.strip().lower()
    return norm in ("cpp-art-798-a-suspensao-recesso", "cpp-art-798-a", "cpp-798-a")


def calcular_prazo(
    data: str,
    n: int | None = None,
    regime: str | None = None,
    codigo: str | None = None,
    uf: str | Sequence[str] | None = None,
    municipio_ibge: str | Sequence[str] | None = None,
    tribunal: str | Sequence[str] | None = None,
    incluir_nacional: bool = True,
    dobra: bool = False,
    autos_fisicos: bool = True,
    disponibilizacao_dje: str | None = None,
    modalidade_art231: str | None = None,
    excecao_cpp_798_a: bool = False,
    *,
    calendario_dir: str | Path | None = None,
    binario: str | Path | None = None,
) -> dict[str, Any]:
    """Calcula prazo processual via binário Rust `prazos` e devolve JSON estruturado com garantias."""
    data_iso = _validar_data_iso(data, "data")
    if n is not None:
        if isinstance(n, bool) or not isinstance(n, int) or n < 0 or n > 0xFFFF_FFFF:
            raise ValueError(f"'n' deve ser inteiro >= 0 (até u32::MAX), obtido {n!r}")

    if regime is not None and regime not in ("uteis", "corridos"):
        raise ValueError(f"'regime' inválido: {regime!r} (use 'uteis' ou 'corridos')")

    if codigo is not None and (not isinstance(codigo, str) or not codigo.strip()):
        raise ValueError(f"'codigo' deve ser string não vazia, obtido {codigo!r}")

    incluir_nac = _validar_bool(incluir_nacional, "incluir_nacional")
    aplicar_dobra = _validar_bool(dobra, "dobra")
    autos_fis = _validar_bool(autos_fisicos, "autos_fisicos")
    excecao_798a = _validar_bool(excecao_cpp_798_a, "excecao_cpp_798_a")

    dje_iso = (
        _validar_data_iso(disponibilizacao_dje, "disponibilizacao_dje")
        if disponibilizacao_dje is not None
        else None
    )
    if modalidade_art231 is not None and (
        not isinstance(modalidade_art231, str) or not modalidade_art231.strip()
    ):
        raise ValueError(
            f"'modalidade_art231' deve ser string não vazia, obtido {modalidade_art231!r}"
        )

    ufs = _validar_ufs(uf)
    municipios = _validar_municipios_ibge(municipio_ibge)
    tribunais = _validar_tribunais(tribunal)

    bin_path = Path(binario) if binario is not None else DEFAULT_BIN_PATH
    if not bin_path.is_file():
        raise FileNotFoundError(
            f"binário Rust `prazos` não encontrado em {bin_path}; "
            "execute `cargo build --release --locked --manifest-path scripts/formal/prazos/Cargo.toml`"
        )

    cal_dir = Path(calendario_dir) if calendario_dir is not None else DEFAULT_CALENDARIO_DIR
    arquivos_cal = _listar_arquivos_calendario(cal_dir)

    cmd: list[str] = [
        str(bin_path),
        "calcular",
        "--comeco",
        data_iso,
        "--calendario-dir",
        str(cal_dir),
    ]

    regra_efetiva: str | None = codigo.strip() if codigo is not None else None
    if regra_efetiva is None:
        regime_efetivo = regime if regime is not None else "uteis"
        if excecao_798a:
            raise ValueError(
                "'excecao_cpp_798_a=True' exige `codigo='cpp-art-798-a-suspensao-recesso'`"
            )
        if not autos_fis:
            raise ValueError(
                "'autos_fisicos=False' exige `codigo='cpc-art-229-dobra-litisconsortes'`"
            )
        if modalidade_art231 is not None:
            if regime_efetivo != "uteis":
                raise ValueError("'modalidade_art231' exige regime 'uteis'")
            regra_efetiva = "cpc-art-231-termo-inicial"
        elif aplicar_dobra or dje_iso is not None:
            if regime_efetivo != "uteis":
                raise ValueError("'dobra' e 'disponibilizacao_dje' exigem regime 'uteis'")
            regra_efetiva = "cpc-geral-dias-uteis"

    if regra_efetiva is not None:
        if excecao_798a and not _eh_regra_cpp_798_a(regra_efetiva):
            raise ValueError(
                "'excecao_cpp_798_a=True' só se aplica a `cpp-art-798-a-suspensao-recesso`"
            )
        cmd.extend(["--codigo", regra_efetiva])
        if n is not None:
            cmd.extend(["--dias", str(n)])
        if modalidade_art231 is not None:
            cmd.extend(["--modalidade", modalidade_art231.strip()])
        if not autos_fis:
            cmd.append("--autos-eletronicos")
        if aplicar_dobra:
            cmd.append("--dobra")
        if dje_iso is not None:
            cmd.extend(["--dje", dje_iso])
        if excecao_798a:
            cmd.append("--excecao-798-a")
    else:
        if n is None:
            raise ValueError("'n' é obrigatório quando 'codigo' não é informado")
        regime_efetivo = regime if regime is not None else "uteis"
        cmd.extend(["--dias", str(n), "--regime", regime_efetivo])

    if not incluir_nac:
        cmd.append("--sem-nacional")
    for u in ufs:
        cmd.extend(["--uf", u])
    for m in municipios:
        cmd.extend(["--municipio", m])
    for t in tribunais:
        cmd.extend(["--tribunal", t])

    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    if proc.returncode != 0:
        detalhe = proc.stderr.strip() or f"falha ao executar `prazos` (código {proc.returncode})"
        raise ValueError(detalhe)

    bruto = json.loads(proc.stdout)
    if "resultado" in bruto:
        res_motor = bruto["resultado"]
        codigo_normativo = bruto.get("codigo")
        regra_aplicada = bruto.get("regra_aplicada")
        disp_dje_out = bruto.get("disponibilizacao_dje")
        data_pub_out = bruto.get("data_publicacao")
        multiplicador = bruto.get("multiplicador")
        n_dias_efetivo = bruto.get("n_dias_efetivo")
    else:
        res_motor = bruto
        codigo_normativo = None
        regra_aplicada = None
        disp_dje_out = None
        data_pub_out = None
        multiplicador = 1
        n_dias_efetivo = res_motor.get("n_dias")

    if regime is not None and res_motor.get("regime") != regime:
        raise ValueError(
            f"'regime' {regime!r} incompatível com 'codigo' {codigo!r} "
            f"(regime da regra: {res_motor.get('regime')!r})"
        )

    garantias = montar_bloco_garantias(
        cal_dir=cal_dir,
        arquivos_calendario=arquivos_cal,
        ufs=ufs,
        municipios_ibge=municipios,
        tribunais=tribunais,
    )

    return {
        "vencimento": res_motor["vencimento"],
        "comeco_efetivo": res_motor["comeco_efetivo"],
        "inicio_contagem": res_motor["inicio_contagem"],
        "publicacao_ou_comeco": res_motor["publicacao_ou_comeco"],
        "vencimento_nominal": res_motor["vencimento_nominal"],
        "regime": res_motor["regime"],
        "n_dias": res_motor["n_dias"],
        "n_dias_efetivo": n_dias_efetivo,
        "multiplicador": multiplicador,
        "codigo": codigo_normativo,
        "regra_aplicada": regra_aplicada,
        "disponibilizacao_dje": disp_dje_out,
        "data_publicacao": data_pub_out,
        "abrangencia_consultada": {
            "incluir_nacional": incluir_nac,
            "ufs": ufs,
            "municipios_ibge": municipios,
            "tribunais": tribunais,
        },
        "trilha": res_motor["trilha"],
        "garantias": garantias,
    }


def _validar_argumentos_objeto(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ValueError("corpo/argumentos devem ser um objeto JSON")
    desconhecidos = sorted(set(payload.keys()) - PARAMETROS_PUBLICOS)
    if desconhecidos:
        raise ValueError(f"parâmetro(s) desconhecido(s): {', '.join(desconhecidos)}")
    if "data" not in payload:
        raise ValueError("parâmetro obrigatório ausente: 'data'")
    return payload


def _erro_jsonrpc(req_id: Any, code: int, message: str) -> dict[str, Any]:
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": code, "message": message},
    }


def _processar_mensagem_mcp(msg: Any) -> dict[str, Any] | None:
    if not isinstance(msg, dict):
        return _erro_jsonrpc(None, -32600, "Invalid Request: esperado objeto JSON")

    has_id = "id" in msg
    req_id = msg.get("id")
    method = msg.get("method")
    if msg.get("jsonrpc") != "2.0" or not isinstance(method, str) or not method:
        return _erro_jsonrpc(req_id if has_id else None, -32600, "Invalid Request")

    params = msg.get("params")

    # Notificações JSON-RPC não recebem resposta.
    if method.startswith("notifications/") or not has_id:
        return None

    if method == "initialize":
        proto = "2024-11-05"
        if isinstance(params, dict) and isinstance(params.get("protocolVersion"), str):
            proto = params["protocolVersion"]
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": proto,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "prazos-mcp", "version": VERSAO_SERVICO},
            },
        }

    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}

    if method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {"tools": [TOOL_CALCULAR_PRAZO]},
        }

    if method == "tools/call":
        if not isinstance(params, dict):
            return _erro_jsonrpc(req_id, -32602, "Invalid params: 'params' deve ser objeto JSON")
        nome = params.get("name")
        if nome != "calcular_prazo":
            return _erro_jsonrpc(req_id, -32602, f"ferramenta desconhecida: {nome!r}")
        arguments = params.get("arguments", {})
        try:
            args_dict = _validar_argumentos_objeto(arguments)
            resultado = calcular_prazo(**args_dict)
        except (ValueError, TypeError) as exc:
            return _erro_jsonrpc(req_id, -32602, f"Invalid params: {exc}")
        except (FileNotFoundError, OSError, RuntimeError) as exc:
            return _erro_jsonrpc(req_id, -32603, f"Internal error: {exc}")

        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "content": [
                    {
                        "type": "text",
                        "text": json.dumps(resultado, ensure_ascii=False),
                    }
                ],
                "structuredContent": resultado,
                "isError": False,
            },
        }

    return _erro_jsonrpc(req_id, -32601, f"Method not found: {method}")


def _ler_exato(stream: BinaryIO, tamanho: int) -> bytes | None:
    chunks: list[bytes] = []
    restante = tamanho
    while restante > 0:
        bloco = stream.read(restante)
        if not bloco:
            return None
        chunks.append(bloco)
        restante -= len(bloco)
    return b"".join(chunks)


def _ler_mensagem_stdio(stdin: BinaryIO) -> tuple[str, bytes] | None:
    while True:
        linha = stdin.readline()
        if not linha:
            return None
        aparada = linha.strip()
        if not aparada:
            continue

        if aparada.startswith((b"{", b"[")):
            return ("ndjson", aparada)

        # Tenta framing LSP/MCP Content-Length
        headers: list[bytes] = [aparada]
        while True:
            prox = stdin.readline()
            if not prox:
                break
            if prox in (b"\r\n", b"\n"):
                break
            headers.append(prox.strip())

        content_length: int | None = None
        for h in headers:
            if b":" in h:
                k, v = h.split(b":", 1)
                if k.strip().lower() == b"content-length":
                    try:
                        content_length = int(v.strip().decode("ascii"))
                    except (UnicodeDecodeError, ValueError):
                        content_length = -1
        if content_length is None or content_length < 0 or content_length > 10_000_000:
            return ("ndjson", b"")

        corpo = _ler_exato(stdin, content_length)
        if corpo is None:
            return None
        return ("content-length", corpo)


def _enviar_resposta_stdio(stdout: BinaryIO, framing: str, resp: dict[str, Any]) -> None:
    dados = json.dumps(resp, ensure_ascii=False).encode("utf-8")
    if framing == "content-length":
        cabecalho = f"Content-Length: {len(dados)}\r\n\r\n".encode("ascii")
        stdout.write(cabecalho + dados)
    else:
        stdout.write(dados + b"\n")
    stdout.flush()


def servir_mcp_stdio(
    stdin: BinaryIO | None = None,
    stdout: BinaryIO | None = None,
) -> int:
    """Executa o servidor MCP JSON-RPC 2.0 sobre stdio (NDJSON e Content-Length)."""
    in_buf = stdin if stdin is not None else sys.stdin.buffer
    out_buf = stdout if stdout is not None else sys.stdout.buffer

    while True:
        lido = _ler_mensagem_stdio(in_buf)
        if lido is None:
            break
        framing, bruto = lido
        if not bruto:
            _enviar_resposta_stdio(
                out_buf, framing, _erro_jsonrpc(None, -32700, "Parse error")
            )
            continue
        try:
            msg = json.loads(bruto.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            _enviar_resposta_stdio(
                out_buf, framing, _erro_jsonrpc(None, -32700, f"Parse error: {exc}")
            )
            continue

        resp = _processar_mensagem_mcp(msg)
        if resp is not None:
            _enviar_resposta_stdio(out_buf, framing, resp)

    return 0


def validar_host_loopback(host: str) -> str:
    """Garante bind exclusivo em endereço loopback (`127.0.0.1`, `::1`, `localhost`)."""
    limpo = host.strip()
    if limpo == "localhost":
        return "127.0.0.1"
    try:
        ip = ipaddress.ip_address(limpo)
    except ValueError as exc:
        raise ValueError(
            f"host não-loopback recusado por segurança ({host!r}); use apenas 127.0.0.1"
        ) from exc
    if not ip.is_loopback:
        raise ValueError(
            f"host não-loopback recusado por segurança ({host!r}); use apenas 127.0.0.1"
        )
    return limpo


class _PrazosHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(
        self,
        server_address: tuple[str, int],
        *,
        quiet: bool = False,
    ) -> None:
        self.quiet = quiet
        super().__init__(server_address, PrazosHTTPHandler)


class PrazosHTTPHandler(BaseHTTPRequestHandler):
    """Handler HTTP local para `/health` e `/calcular_prazo`."""

    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        if getattr(self.server, "quiet", False):
            return
        super().log_message(format, *args)

    def _responder_json(self, status: HTTPStatus, payload: dict[str, Any]) -> None:
        corpo = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status.value)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(corpo)

    def do_GET(self) -> None:  # noqa: N802
        rota = self.path.split("?", 1)[0]
        if rota == "/health":
            self._responder_json(
                HTTPStatus.OK,
                {
                    "status": "ok",
                    "servico": "prazos_mcp",
                    "versao": VERSAO_SERVICO,
                    "binario": _caminho_relativo_ou_str(DEFAULT_BIN_PATH),
                    "binario_disponivel": DEFAULT_BIN_PATH.is_file(),
                    "nivel_garantia": "teste",
                },
            )
            return
        self._responder_json(HTTPStatus.NOT_FOUND, {"erro": "rota não encontrada"})

    def do_POST(self) -> None:  # noqa: N802
        rota = self.path.split("?", 1)[0]
        if rota != "/calcular_prazo":
            self._responder_json(HTTPStatus.NOT_FOUND, {"erro": "rota não encontrada"})
            return

        len_hdr = self.headers.get("Content-Length")
        if len_hdr is None:
            self._responder_json(
                HTTPStatus.BAD_REQUEST, {"erro": "cabeçalho Content-Length obrigatório"}
            )
            return
        try:
            tamanho = int(len_hdr)
        except ValueError:
            self._responder_json(HTTPStatus.BAD_REQUEST, {"erro": "Content-Length inválido"})
            return
        if tamanho < 0 or tamanho > 1_048_576:
            self._responder_json(
                HTTPStatus.BAD_REQUEST, {"erro": "tamanho do corpo fora do limite permitido"}
            )
            return

        bruto = self.rfile.read(tamanho)
        try:
            payload = json.loads(bruto.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            self._responder_json(HTTPStatus.BAD_REQUEST, {"erro": f"JSON inválido: {exc}"})
            return

        try:
            args_dict = _validar_argumentos_objeto(payload)
            resultado = calcular_prazo(**args_dict)
        except (ValueError, TypeError) as exc:
            self._responder_json(HTTPStatus.BAD_REQUEST, {"erro": str(exc)})
            return
        except (FileNotFoundError, OSError, RuntimeError) as exc:
            self._responder_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"erro": str(exc)})
            return

        self._responder_json(HTTPStatus.OK, resultado)


def criar_servidor_http(
    host: str = "127.0.0.1",
    port: int = 8765,
    *,
    quiet: bool = False,
) -> ThreadingHTTPServer:
    """Cria servidor HTTP local vinculado exclusivamente a loopback."""
    host_seguro = validar_host_loopback(host)
    if isinstance(port, bool) or not isinstance(port, int) or not (0 <= port <= 65535):
        raise ValueError(f"porta inválida: {port!r}")
    return _PrazosHTTPServer((host_seguro, port), quiet=quiet)


def _construir_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "API Python, CLI, servidor MCP stdio e servidor HTTP local (127.0.0.1) "
            "para cálculo de prazos delegando ao binário Rust `prazos`."
        )
    )
    sub = parser.add_subparsers(dest="subcomando", required=True)

    p_calc = sub.add_parser("calcular", help="Calcula um prazo e imprime JSON estruturado.")
    p_calc.add_argument("--data", required=True, help="Data base (YYYY-MM-DD).")
    p_calc.add_argument("--n", type=int, default=None, help="Quantidade de dias.")
    p_calc.add_argument(
        "--regime", choices=("uteis", "corridos"), default=None, help="Regime de contagem."
    )
    p_calc.add_argument("--codigo", default=None, help="Regra normativa (ex.: cpc-art-183).")
    p_calc.add_argument("--uf", action="append", default=None, help="Sigla de UF (repetível).")
    p_calc.add_argument(
        "--municipio-ibge",
        "--municipio",
        dest="municipio_ibge",
        action="append",
        default=None,
        help="Código IBGE de 7 dígitos (repetível).",
    )
    p_calc.add_argument(
        "--tribunal", action="append", default=None, help="Sigla de tribunal (repetível)."
    )
    p_calc.add_argument(
        "--sem-nacional", action="store_true", help="Desativa feriados/recesso nacionais."
    )
    p_calc.add_argument("--dobra", action="store_true", help="Aplica dobra (2x).")
    p_calc.add_argument(
        "--autos-eletronicos",
        action="store_true",
        help="Marca autos eletrônicos (afasta dobra do art. 229 do CPC).",
    )
    p_calc.add_argument(
        "--dje",
        "--disponibilizacao-dje",
        dest="disponibilizacao_dje",
        default=None,
        help="Data de disponibilização no DJe (YYYY-MM-DD).",
    )
    p_calc.add_argument(
        "--modalidade",
        "--modalidade-art231",
        dest="modalidade_art231",
        default=None,
        help="Modalidade do art. 231 do CPC.",
    )
    p_calc.add_argument(
        "--excecao-798-a",
        "--excecao-cpp-798-a",
        dest="excecao_cpp_798_a",
        action="store_true",
        help="Aplica exceção do art. 798-A do CPP.",
    )
    p_calc.add_argument(
        "--calendario-dir",
        default=None,
        help="Diretório alternativo de JSONs de calendário.",
    )

    sub.add_parser("mcp", help="Inicia servidor MCP local via stdio (JSON-RPC 2.0).")

    p_http = sub.add_parser("http", help="Inicia servidor HTTP local apenas em loopback.")
    p_http.add_argument(
        "--host",
        default="127.0.0.1",
        help="Endereço loopback de bind (padrão 127.0.0.1; hosts fora de loopback são recusados).",
    )
    p_http.add_argument("--port", type=int, default=8765, help="Porta TCP local (padrão 8765).")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _construir_parser()
    args = parser.parse_args(argv)

    if args.subcomando == "calcular":
        try:
            res = calcular_prazo(
                data=args.data,
                n=args.n,
                regime=args.regime,
                codigo=args.codigo,
                uf=args.uf,
                municipio_ibge=args.municipio_ibge,
                tribunal=args.tribunal,
                incluir_nacional=not args.sem_nacional,
                dobra=args.dobra,
                autos_fisicos=not args.autos_eletronicos,
                disponibilizacao_dje=args.disponibilizacao_dje,
                modalidade_art231=args.modalidade_art231,
                excecao_cpp_798_a=args.excecao_cpp_798_a,
                calendario_dir=args.calendario_dir,
            )
        except (ValueError, TypeError, FileNotFoundError, OSError) as exc:
            print(f"erro: {exc}", file=sys.stderr)
            return 1
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.subcomando == "mcp":
        return servir_mcp_stdio()

    if args.subcomando == "http":
        try:
            srv = criar_servidor_http(host=args.host, port=args.port)
        except (ValueError, OSError) as exc:
            print(f"erro: {exc}", file=sys.stderr)
            return 1
        host_bind, porta_bind = srv.server_address[:2]
        print(
            f"prazos_mcp HTTP ativo em http://{host_bind}:{porta_bind} (apenas loopback; nível teste)",
            file=sys.stderr,
            flush=True,
        )
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            srv.server_close()
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
