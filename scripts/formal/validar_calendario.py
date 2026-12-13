#!/usr/bin/env python3
"""Validador determinístico do calendário de dias não úteis.

Só usa a biblioteca padrão do Python (3.9+). Confere estrutura, tipos, datas,
abrangências, unicidade de `id` e exigência estrita de fonte oficial (`norma`,
`sha256_trecho` e conferência literal em `arquivo_corpus` quando informado).
Não é prova formal: valida apenas aderência ao esquema e invariantes locais.

Uso:
    python3 scripts/formal/validar_calendario.py --conferir [ARQUIVO ...]
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import sys
import urllib.parse
from pathlib import Path
from typing import Any

RAIZ_REPO = Path(__file__).resolve().parents[2]
DEFAULT_CALENDARIO_DIR = RAIZ_REPO / "scripts/formal/dados/calendario"

VERSAO_SCHEMA_ESPERADA = 1

TIPOS_EVENTO_VALIDOS = frozenset(
    {"feriado", "ponto_facultativo", "suspensao", "recesso", "indisponibilidade"}
)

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

ESCOPOS_VALIDOS = frozenset(
    {"nacional", "uf", "municipio_ibge", "tribunal", "orgao_comarca"}
)

ID_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
DATA_ISO_RE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
SHA256_RE = re.compile(r"[0-9a-f]{64}")
IBGE_RE = re.compile(r"[0-9]{7}")
TRIBUNAL_RE = re.compile(r"[A-Z0-9_-]{2,20}")
ORGAO_COMARCA_RE = re.compile(r"[A-Za-z0-9._:/-]{2,80}")

CAMPOS_DOC = frozenset({"versao_schema", "descricao", "registros"})
CAMPOS_REGISTRO_OBRIGATORIOS = frozenset(
    {
        "id",
        "nome",
        "regra",
        "abrangencia",
        "tipo",
        "norma",
        "vigente_de",
        "vigente_ate",
    }
)
CAMPOS_REGISTRO_PERMITIDOS = CAMPOS_REGISTRO_OBRIGATORIOS | {"observacao"}

CAMPOS_NORMA_OBRIGATORIOS = frozenset(
    {"urn_lexml", "artigo", "link_oficial", "trecho", "sha256_trecho"}
)
CAMPOS_NORMA_PERMITIDOS = CAMPOS_NORMA_OBRIGATORIOS | {"arquivo_corpus"}

DESLOCAMENTO_PASCOA_MIN = -60
DESLOCAMENTO_PASCOA_MAX = 120


def calcular_sha256_trecho(trecho: str) -> str:
    """Calcula o SHA-256 hexadecimal minúsculo do trecho em UTF-8."""
    if not isinstance(trecho, str):
        raise TypeError("trecho deve ser str")
    return hashlib.sha256(trecho.encode("utf-8")).hexdigest()


def _eh_int(valor: object) -> bool:
    return isinstance(valor, int) and not isinstance(valor, bool)


def _eh_str_nao_vazia(valor: object) -> bool:
    return isinstance(valor, str) and bool(valor.strip())


def _validar_chaves_objeto(
    obj: dict[str, Any],
    obrigatorias: frozenset[str],
    permitidas: frozenset[str],
    contexto: str,
) -> list[str]:
    erros: list[str] = []
    chaves = set(obj.keys())
    faltantes = sorted(obrigatorias - chaves)
    extras = sorted(chaves - permitidas)
    for campo in faltantes:
        erros.append(f"{contexto}: campo obrigatório ausente '{campo}'")
    for campo in extras:
        erros.append(f"{contexto}: campo desconhecido não permitido '{campo}'")
    return erros


def _parse_data_iso(valor: object, campo: str, contexto: str) -> tuple[dt.date | None, str | None]:
    if not isinstance(valor, str) or DATA_ISO_RE.fullmatch(valor) is None:
        return None, f"{contexto}: '{campo}' deve ser data ISO YYYY-MM-DD, obtido {valor!r}"
    try:
        return dt.date.fromisoformat(valor), None
    except ValueError:
        return None, f"{contexto}: '{campo}' não é uma data gregoriana válida: {valor!r}"


def _validar_mes_dia(mes: object, dia: object, prefixo_campo: str, contexto: str) -> list[str]:
    erros: list[str] = []
    mes_ok = _eh_int(mes) and 1 <= int(mes) <= 12  # type: ignore[arg-type]
    dia_ok = _eh_int(dia) and 1 <= int(dia) <= 31  # type: ignore[arg-type]
    if not mes_ok:
        erros.append(f"{contexto}: '{prefixo_campo}mes' deve ser inteiro em 1..12, obtido {mes!r}")
    if not dia_ok:
        erros.append(f"{contexto}: '{prefixo_campo}dia' deve ser inteiro em 1..31, obtido {dia!r}")
    if mes_ok and dia_ok:
        try:
            dt.date(2024, int(mes), int(dia))  # type: ignore[arg-type]
        except ValueError:
            erros.append(
                f"{contexto}: dia {dia} inválido para o mês {mes} (ano bissexto considerado)"
            )
    return erros


def _validar_regra(regra: object, contexto: str) -> list[str]:
    ctx = f"{contexto}.regra"
    if not isinstance(regra, dict):
        return [f"{ctx}: deve ser um objeto JSON"]

    tipo = regra.get("tipo")
    if not isinstance(tipo, str):
        return [f"{ctx}: campo obrigatório 'tipo' deve ser string"]

    if tipo == "data_fixa":
        obrigatorias = frozenset({"tipo", "mes", "dia"})
        erros = _validar_chaves_objeto(regra, obrigatorias, obrigatorias, ctx)
        if "mes" in regra or "dia" in regra:
            erros.extend(_validar_mes_dia(regra.get("mes"), regra.get("dia"), "", ctx))
        return erros

    if tipo == "data_unica":
        obrigatorias = frozenset({"tipo", "data"})
        erros = _validar_chaves_objeto(regra, obrigatorias, obrigatorias, ctx)
        if "data" in regra:
            _, err = _parse_data_iso(regra.get("data"), "data", ctx)
            if err:
                erros.append(err)
        return erros

    if tipo == "movel_pascoa":
        obrigatorias = frozenset({"tipo", "deslocamento_dias"})
        erros = _validar_chaves_objeto(regra, obrigatorias, obrigatorias, ctx)
        if "deslocamento_dias" in regra:
            desl = regra.get("deslocamento_dias")
            if not _eh_int(desl) or not (
                DESLOCAMENTO_PASCOA_MIN <= int(desl) <= DESLOCAMENTO_PASCOA_MAX  # type: ignore[arg-type]
            ):
                erros.append(
                    f"{ctx}: 'deslocamento_dias' deve ser inteiro em "
                    f"{DESLOCAMENTO_PASCOA_MIN}..{DESLOCAMENTO_PASCOA_MAX}, obtido {desl!r}"
                )
        return erros

    if tipo == "movel_pascoa_intervalo":
        obrigatorias = frozenset({"tipo", "deslocamento_inicio", "deslocamento_fim"})
        erros = _validar_chaves_objeto(regra, obrigatorias, obrigatorias, ctx)
        ini = regra.get("deslocamento_inicio")
        fim = regra.get("deslocamento_fim")
        ini_ok = _eh_int(ini) and DESLOCAMENTO_PASCOA_MIN <= int(ini) <= DESLOCAMENTO_PASCOA_MAX  # type: ignore[arg-type]
        fim_ok = _eh_int(fim) and DESLOCAMENTO_PASCOA_MIN <= int(fim) <= DESLOCAMENTO_PASCOA_MAX  # type: ignore[arg-type]
        if "deslocamento_inicio" in regra and not ini_ok:
            erros.append(
                f"{ctx}: 'deslocamento_inicio' deve ser inteiro em "
                f"{DESLOCAMENTO_PASCOA_MIN}..{DESLOCAMENTO_PASCOA_MAX}, obtido {ini!r}"
            )
        if "deslocamento_fim" in regra and not fim_ok:
            erros.append(
                f"{ctx}: 'deslocamento_fim' deve ser inteiro em "
                f"{DESLOCAMENTO_PASCOA_MIN}..{DESLOCAMENTO_PASCOA_MAX}, obtido {fim!r}"
            )
        if ini_ok and fim_ok and int(ini) > int(fim):  # type: ignore[arg-type]
            erros.append(
                f"{ctx}: 'deslocamento_inicio' ({ini}) não pode ser maior que 'deslocamento_fim' ({fim})"
            )
        return erros

    if tipo == "intervalo_anual":
        obrigatorias = frozenset({"tipo", "inicio_mes", "inicio_dia", "fim_mes", "fim_dia"})
        erros = _validar_chaves_objeto(regra, obrigatorias, obrigatorias, ctx)
        if "inicio_mes" in regra or "inicio_dia" in regra:
            erros.extend(
                _validar_mes_dia(regra.get("inicio_mes"), regra.get("inicio_dia"), "inicio_", ctx)
            )
        if "fim_mes" in regra or "fim_dia" in regra:
            erros.extend(
                _validar_mes_dia(regra.get("fim_mes"), regra.get("fim_dia"), "fim_", ctx)
            )
        return erros

    return [f"{ctx}: tipo de regra desconhecido {tipo!r}"]


def _validar_abrangencia(abrangencia: object, contexto: str) -> list[str]:
    ctx = f"{contexto}.abrangencia"
    if not isinstance(abrangencia, dict):
        return [f"{ctx}: deve ser um objeto JSON"]

    obrigatorias = frozenset({"escopo", "codigo"})
    erros = _validar_chaves_objeto(abrangencia, obrigatorias, obrigatorias, ctx)

    escopo = abrangencia.get("escopo")
    codigo = abrangencia.get("codigo")
    if not isinstance(escopo, str) or escopo not in ESCOPOS_VALIDOS:
        erros.append(f"{ctx}: 'escopo' inválido {escopo!r}")
        return erros

    if not isinstance(codigo, str):
        erros.append(f"{ctx}: 'codigo' deve ser string, obtido {codigo!r}")
        return erros

    if escopo == "nacional" and codigo != "BR":
        erros.append(f"{ctx}: para escopo 'nacional', 'codigo' deve ser 'BR', obtido {codigo!r}")
    elif escopo == "uf" and codigo not in UFS_VALIDAS:
        erros.append(f"{ctx}: sigla de UF inválida {codigo!r}")
    elif escopo == "municipio_ibge" and IBGE_RE.fullmatch(codigo) is None:
        erros.append(f"{ctx}: código IBGE deve ter 7 dígitos numéricos, obtido {codigo!r}")
    elif escopo == "tribunal" and TRIBUNAL_RE.fullmatch(codigo) is None:
        erros.append(
            f"{ctx}: código de tribunal inválido {codigo!r} (esperado ^[A-Z0-9_-]{{2,20}}$)"
        )
    elif escopo == "orgao_comarca" and ORGAO_COMARCA_RE.fullmatch(codigo) is None:
        erros.append(
            f"{ctx}: código de orgao_comarca inválido {codigo!r} "
            f"(esperado ^[A-Za-z0-9._:/-]{{2,80}}$)"
        )

    return erros


def _validar_url_oficial(url: object) -> bool:
    if not isinstance(url, str) or not url or any(ch.isspace() for ch in url):
        return False
    if not url.startswith(("https://", "http://")):
        return False
    parsed = urllib.parse.urlsplit(url)
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def _validar_norma(norma: object, repo_root: Path, contexto: str) -> list[str]:
    ctx = f"{contexto}.norma"
    if not isinstance(norma, dict):
        return [f"{ctx}: campo obrigatório 'norma' ausente ou não é objeto JSON"]

    erros = _validar_chaves_objeto(
        norma, CAMPOS_NORMA_OBRIGATORIOS, CAMPOS_NORMA_PERMITIDOS, ctx
    )

    urn = norma.get("urn_lexml")
    if "urn_lexml" in norma:
        if (
            not isinstance(urn, str)
            or not urn.startswith("urn:lex:br:")
            or len(urn) <= len("urn:lex:br:")
            or any(ch.isspace() for ch in urn)
        ):
            erros.append(
                f"{ctx}: 'urn_lexml' deve começar com 'urn:lex:br:' e não conter espaços, obtido {urn!r}"
            )

    if "artigo" in norma and not _eh_str_nao_vazia(norma.get("artigo")):
        erros.append(f"{ctx}: 'artigo' deve ser string não vazia")

    if "link_oficial" in norma and not _validar_url_oficial(norma.get("link_oficial")):
        erros.append(
            f"{ctx}: 'link_oficial' deve ser URL http:// ou https:// válida sem espaços, "
            f"obtido {norma.get('link_oficial')!r}"
        )

    trecho = norma.get("trecho")
    trecho_ok = _eh_str_nao_vazia(trecho)
    if "trecho" in norma and not trecho_ok:
        erros.append(f"{ctx}: 'trecho' deve ser string não vazia")

    sha = norma.get("sha256_trecho")
    if "sha256_trecho" in norma:
        if not isinstance(sha, str) or SHA256_RE.fullmatch(sha) is None:
            erros.append(
                f"{ctx}: 'sha256_trecho' deve conter 64 caracteres hexadecimais minúsculos, "
                f"obtido {sha!r}"
            )
        elif trecho_ok:
            esperado = calcular_sha256_trecho(trecho)  # type: ignore[arg-type]
            if sha != esperado:
                erros.append(
                    f"{ctx}: 'sha256_trecho' divergente (esperado {esperado}, obtido {sha})"
                )

    arquivo_corpus = norma.get("arquivo_corpus")
    if arquivo_corpus is not None:
        if not _eh_str_nao_vazia(arquivo_corpus):
            erros.append(f"{ctx}: 'arquivo_corpus' deve ser string não vazia ou null")
        else:
            rel = Path(arquivo_corpus)
            if rel.is_absolute():
                erros.append(
                    f"{ctx}: 'arquivo_corpus' deve ser relativo ao repositório: {arquivo_corpus!r}"
                )
            else:
                root_res = repo_root.resolve()
                alvo = (root_res / rel).resolve()
                if not alvo.is_relative_to(root_res):
                    erros.append(
                        f"{ctx}: 'arquivo_corpus' escapa da raiz do repositório: {arquivo_corpus!r}"
                    )
                elif not alvo.is_file():
                    erros.append(
                        f"{ctx}: 'arquivo_corpus' inexistente no repositório: {arquivo_corpus!r}"
                    )
                elif trecho_ok:
                    try:
                        conteudo = alvo.read_text(encoding="utf-8")
                    except (OSError, UnicodeDecodeError) as exc:
                        erros.append(
                            f"{ctx}: falha ao ler 'arquivo_corpus' ({arquivo_corpus}): {exc}"
                        )
                    else:
                        if trecho not in conteudo:  # type: ignore[operator]
                            erros.append(
                                f"{ctx}: 'trecho' não encontrado literalmente em {arquivo_corpus!r}"
                            )

    return erros


def validar_registro(
    registro: object,
    *,
    repo_root: Path | None = None,
    ids_vistos: set[str] | None = None,
    contexto: str = "registro",
) -> list[str]:
    """Valida um registro individual de calendário e devolve lista de erros."""
    root = repo_root if repo_root is not None else RAIZ_REPO
    if not isinstance(registro, dict):
        return [f"{contexto}: registro deve ser um objeto JSON"]

    erros = _validar_chaves_objeto(
        registro, CAMPOS_REGISTRO_OBRIGATORIOS, CAMPOS_REGISTRO_PERMITIDOS, contexto
    )

    reg_id = registro.get("id")
    if "id" in registro:
        if not isinstance(reg_id, str) or ID_RE.fullmatch(reg_id) is None:
            erros.append(
                f"{contexto}: 'id' deve ser slug kebab-case (^[a-z0-9]+(?:-[a-z0-9]+)*$), "
                f"obtido {reg_id!r}"
            )
        else:
            contexto = f"{contexto} ({reg_id})"
            if ids_vistos is not None:
                if reg_id in ids_vistos:
                    erros.append(f"{contexto}: id duplicado '{reg_id}'")
                else:
                    ids_vistos.add(reg_id)

    if "nome" in registro and not _eh_str_nao_vazia(registro.get("nome")):
        erros.append(f"{contexto}: 'nome' deve ser string não vazia")

    if "tipo" in registro:
        tipo_ev = registro.get("tipo")
        if not isinstance(tipo_ev, str) or tipo_ev not in TIPOS_EVENTO_VALIDOS:
            erros.append(f"{contexto}: 'tipo' inválido {tipo_ev!r}")

    if "regra" in registro:
        erros.extend(_validar_regra(registro.get("regra"), contexto))

    if "abrangencia" in registro:
        erros.extend(_validar_abrangencia(registro.get("abrangencia"), contexto))

    if "norma" in registro:
        erros.extend(_validar_norma(registro.get("norma"), root, contexto))

    data_de: dt.date | None = None
    data_ate: dt.date | None = None
    if "vigente_de" in registro:
        data_de, err_de = _parse_data_iso(registro.get("vigente_de"), "vigente_de", contexto)
        if err_de:
            erros.append(err_de)

    if "vigente_ate" in registro:
        vig_ate = registro.get("vigente_ate")
        if vig_ate is not None:
            data_ate, err_ate = _parse_data_iso(vig_ate, "vigente_ate", contexto)
            if err_ate:
                erros.append(err_ate)

    if data_de is not None and data_ate is not None and data_de > data_ate:
        erros.append(
            f"{contexto}: 'vigente_de' ({data_de.isoformat()}) posterior a "
            f"'vigente_ate' ({data_ate.isoformat()})"
        )

    if "observacao" in registro:
        obs = registro.get("observacao")
        if obs is not None and not isinstance(obs, str):
            erros.append(f"{contexto}: 'observacao' deve ser string ou null")

    return erros


def validar_documento(
    documento: object,
    *,
    repo_root: Path | None = None,
    ids_vistos: set[str] | None = None,
    origem: str = "documento",
) -> list[str]:
    """Valida um documento completo de calendário (`versao_schema`, `descricao`, `registros`)."""
    root = repo_root if repo_root is not None else RAIZ_REPO
    if not isinstance(documento, dict):
        return [f"{origem}: documento de calendário deve ser um objeto JSON"]

    erros = _validar_chaves_objeto(documento, CAMPOS_DOC, CAMPOS_DOC, origem)

    if "versao_schema" in documento:
        versao = documento.get("versao_schema")
        if not _eh_int(versao) or versao != VERSAO_SCHEMA_ESPERADA:
            erros.append(
                f"{origem}: 'versao_schema' deve ser {VERSAO_SCHEMA_ESPERADA}, obtido {versao!r}"
            )

    if "descricao" in documento and not _eh_str_nao_vazia(documento.get("descricao")):
        erros.append(f"{origem}: 'descricao' deve ser string não vazia")

    if "registros" in documento:
        registros = documento.get("registros")
        if not isinstance(registros, list):
            erros.append(f"{origem}: 'registros' deve ser array")
        else:
            vistos = ids_vistos if ids_vistos is not None else set()
            for idx, reg in enumerate(registros):
                erros.extend(
                    validar_registro(
                        reg,
                        repo_root=root,
                        ids_vistos=vistos,
                        contexto=f"{origem}:registros[{idx}]",
                    )
                )

    return erros


def validar_arquivo(
    caminho: Path | str,
    *,
    repo_root: Path | None = None,
    ids_vistos: set[str] | None = None,
) -> list[str]:
    """Lê e valida um arquivo JSON de calendário."""
    p = Path(caminho)
    if not p.is_file():
        return [f"{p}: arquivo inexistente"]
    try:
        bruto = p.read_text(encoding="utf-8")
        doc = json.loads(bruto)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return [f"{p}: JSON inválido ({exc})"]

    return validar_documento(doc, repo_root=repo_root, ids_vistos=ids_vistos, origem=str(p))


def _validar_schema_arquivo(schema_path: Path) -> list[str]:
    if not schema_path.is_file():
        return [f"{schema_path}: schema.json ausente"]
    try:
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return [f"{schema_path}: schema.json não é JSON válido ({exc})"]

    if not isinstance(schema, dict):
        return [f"{schema_path}: schema.json deve ser um objeto JSON"]
    meta = schema.get("$schema")
    if not isinstance(meta, str) or "2020-12" not in meta:
        return [f"{schema_path}: schema.json deve declarar JSON Schema Draft 2020-12"]
    return []


def validar_diretorio(
    diretorio: Path | str | None = None,
    *,
    repo_root: Path | None = None,
    exigir_schema: bool = True,
) -> list[str]:
    """Valida `schema.json` e todos os arquivos `*.json` de dados no diretório."""
    pasta = Path(diretorio) if diretorio is not None else DEFAULT_CALENDARIO_DIR
    if not pasta.is_dir():
        return [f"{pasta}: diretório de calendário inexistente"]

    erros: list[str] = []
    if exigir_schema:
        erros.extend(_validar_schema_arquivo(pasta / "schema.json"))

    ids_vistos: set[str] = set()
    arquivos = sorted(
        p
        for p in pasta.glob("*.json")
        if p.name != "schema.json" and not p.name.startswith("vetores-")
    )
    for arq in arquivos:
        erros.extend(validar_arquivo(arq, repo_root=repo_root, ids_vistos=ids_vistos))

    return erros


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Valida o schema e os arquivos JSON de calendário de dias não úteis."
    )
    parser.add_argument(
        "--conferir",
        action="store_true",
        help="Executa a validação e retorna código 0 se válido ou 1 se houver erros.",
    )
    parser.add_argument(
        "arquivos",
        nargs="*",
        help="Arquivos JSON específicos; se omitido, valida schema.json e dados do diretório padrão.",
    )
    args = parser.parse_args(argv)

    erros: list[str] = []
    if args.arquivos:
        ids_vistos: set[str] = set()
        for arq in args.arquivos:
            erros.extend(validar_arquivo(arq, repo_root=RAIZ_REPO, ids_vistos=ids_vistos))
        total_arquivos = len(args.arquivos)
    else:
        erros.extend(validar_diretorio(DEFAULT_CALENDARIO_DIR, repo_root=RAIZ_REPO, exigir_schema=True))
        total_arquivos = len(
            [
                p
                for p in DEFAULT_CALENDARIO_DIR.glob("*.json")
                if p.name != "schema.json" and not p.name.startswith("vetores-")
            ]
        )

    if erros:
        for err in erros:
            print(err, file=sys.stderr)
        return 1

    print(f"calendario: ok ({total_arquivos} arquivo(s) de dados validado(s))")
    return 0


if __name__ == "__main__":
    sys.exit(main())
