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

CODIGOS_NORMATIVOS_VALIDOS = frozenset({"cpc", "clt", "jec", "cpp", "lei_9784", "paf"})
REGIMES_VALIDOS = frozenset({"uteis", "corridos"})
MODALIDADES_ART231_VALIDAS = frozenset(
    {
        "juntada_ar",
        "juntada_mandado",
        "ato_escrivao",
        "edital_dilacao",
        "consulta_eletronica",
        "juntada_carta",
        "publicacao_dje",
        "carga_autos",
        "citacao_eletronica_confirmada",
    }
)
CAMPOS_REGRAS_DOC = frozenset({"versao_schema", "descricao", "regras"})
CAMPOS_REGRA_CODIGO_OBRIGATORIOS = frozenset(
    {
        "id",
        "codigo",
        "nome",
        "regime",
        "multiplicador",
        "prazo_padrao_dias",
        "regras_especiais",
        "norma",
        "vigente_de",
    }
)
CAMPOS_REGRA_CODIGO_PERMITIDOS = CAMPOS_REGRA_CODIGO_OBRIGATORIOS | {"vigente_ate", "observacao"}
CAMPOS_REGRAS_ESPECIAIS_BOOL = frozenset(
    {
        "exclui_comeco",
        "inclui_vencimento",
        "prorroga_comeco",
        "prorroga_vencimento",
        "disponibilizacao_dje",
        "suspensao_recesso_20_12_20_01",
        "exige_autos_fisicos",
        "intimacao_pessoal",
    }
)
CAMPOS_REGRAS_ESPECIAIS_LISTA = frozenset({"modalidade_art231", "excecoes_suspensao"})
CAMPOS_REGRAS_ESPECIAIS_PERMITIDOS = CAMPOS_REGRAS_ESPECIAIS_BOOL | CAMPOS_REGRAS_ESPECIAIS_LISTA
CAMPOS_NORMA_CORPUS_OBRIGATORIOS = frozenset(
    {
        "urn_lexml",
        "artigo",
        "link_oficial",
        "arquivo_corpus",
        "linha_inicio",
        "linha_fim",
        "trecho",
        "sha256_trecho",
    }
)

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


def _validar_norma_corpus(norma: object, repo_root: Path, contexto: str) -> list[str]:
    ctx = f"{contexto}.norma"
    if not isinstance(norma, dict):
        return [f"{ctx}: campo obrigatório 'norma' ausente ou não é objeto JSON"]

    erros = _validar_chaves_objeto(
        norma, CAMPOS_NORMA_CORPUS_OBRIGATORIOS, CAMPOS_NORMA_CORPUS_OBRIGATORIOS, ctx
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

    linha_ini = norma.get("linha_inicio")
    linha_fim = norma.get("linha_fim")
    ini_ok = _eh_int(linha_ini) and int(linha_ini) >= 1  # type: ignore[arg-type]
    fim_ok = _eh_int(linha_fim) and int(linha_fim) >= 1  # type: ignore[arg-type]
    if "linha_inicio" in norma and not ini_ok:
        erros.append(f"{ctx}: 'linha_inicio' deve ser inteiro >= 1, obtido {linha_ini!r}")
    if "linha_fim" in norma and not fim_ok:
        erros.append(f"{ctx}: 'linha_fim' deve ser inteiro >= 1, obtido {linha_fim!r}")
    if ini_ok and fim_ok and int(linha_ini) > int(linha_fim):  # type: ignore[arg-type]
        erros.append(f"{ctx}: 'linha_inicio' ({linha_ini}) maior que 'linha_fim' ({linha_fim})")

    arquivo_corpus = norma.get("arquivo_corpus")
    if "arquivo_corpus" in norma:
        if not _eh_str_nao_vazia(arquivo_corpus) or not str(arquivo_corpus).startswith("federal/"):
            erros.append(
                f"{ctx}: 'arquivo_corpus' deve ser caminho relativo não vazio sob 'federal/', obtido {arquivo_corpus!r}"
            )
        else:
            rel = Path(str(arquivo_corpus))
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
                elif ini_ok and fim_ok and int(linha_ini) <= int(linha_fim):  # type: ignore[arg-type]
                    try:
                        linhas = alvo.read_text(encoding="utf-8").splitlines()
                    except (OSError, UnicodeDecodeError) as exc:
                        erros.append(
                            f"{ctx}: falha ao ler 'arquivo_corpus' ({arquivo_corpus}): {exc}"
                        )
                    else:
                        i0 = int(linha_ini)  # type: ignore[arg-type]
                        i1 = int(linha_fim)  # type: ignore[arg-type]
                        if i1 > len(linhas):
                            erros.append(
                                f"{ctx}: intervalo {i0}-{i1} excede {len(linhas)} linhas em {arquivo_corpus!r}"
                            )
                        elif trecho_ok:
                            span = "\n".join(linhas[i0 - 1 : i1])
                            if trecho not in span:  # type: ignore[operator]
                                erros.append(
                                    f"{ctx}: 'trecho' não encontrado literalmente em {arquivo_corpus}:{i0}-{i1}"
                                )

    return erros


def _validar_regras_especiais(especiais: object, contexto: str) -> list[str]:
    ctx = f"{contexto}.regras_especiais"
    if not isinstance(especiais, dict):
        return [f"{ctx}: deve ser um objeto JSON"]
    erros = _validar_chaves_objeto(especiais, frozenset(), CAMPOS_REGRAS_ESPECIAIS_PERMITIDOS, ctx)
    for campo in sorted(CAMPOS_REGRAS_ESPECIAIS_BOOL & set(especiais.keys())):
        if not isinstance(especiais[campo], bool):
            erros.append(f"{ctx}: '{campo}' deve ser booleano, obtido {especiais[campo]!r}")
    if "modalidade_art231" in especiais:
        mods = especiais["modalidade_art231"]
        if not isinstance(mods, list) or not mods:
            erros.append(f"{ctx}: 'modalidade_art231' deve ser array não vazio")
        else:
            for m in mods:
                if not isinstance(m, str) or m not in MODALIDADES_ART231_VALIDAS:
                    erros.append(f"{ctx}: modalidade_art231 inválida {m!r}")
    if "excecoes_suspensao" in especiais:
        excs = especiais["excecoes_suspensao"]
        if not isinstance(excs, list) or not excs:
            erros.append(f"{ctx}: 'excecoes_suspensao' deve ser array não vazio")
        else:
            for e in excs:
                if not _eh_str_nao_vazia(e):
                    erros.append(f"{ctx}: item inválido em 'excecoes_suspensao': {e!r}")
    return erros


def validar_regra_codigo(
    regra: object,
    *,
    repo_root: Path | None = None,
    ids_vistos: set[str] | None = None,
    contexto: str = "regra",
) -> list[str]:
    """Valida um item individual de `regras-codigos.json`."""
    root = repo_root if repo_root is not None else RAIZ_REPO
    if not isinstance(regra, dict):
        return [f"{contexto}: regra deve ser um objeto JSON"]

    erros = _validar_chaves_objeto(
        regra, CAMPOS_REGRA_CODIGO_OBRIGATORIOS, CAMPOS_REGRA_CODIGO_PERMITIDOS, contexto
    )

    reg_id = regra.get("id")
    if "id" in regra:
        if not isinstance(reg_id, str) or ID_RE.fullmatch(reg_id) is None:
            erros.append(
                f"{contexto}: 'id' deve ser slug kebab-case (^[a-z0-9]+(?:-[a-z0-9]+)*$), obtido {reg_id!r}"
            )
        else:
            contexto = f"{contexto} ({reg_id})"
            if ids_vistos is not None:
                if reg_id in ids_vistos:
                    erros.append(f"{contexto}: id duplicado '{reg_id}'")
                else:
                    ids_vistos.add(reg_id)

    if "codigo" in regra:
        cod = regra.get("codigo")
        if not isinstance(cod, str) or cod not in CODIGOS_NORMATIVOS_VALIDOS:
            erros.append(f"{contexto}: 'codigo' inválido {cod!r}")

    if "nome" in regra and not _eh_str_nao_vazia(regra.get("nome")):
        erros.append(f"{contexto}: 'nome' deve ser string não vazia")

    if "regime" in regra:
        reg = regra.get("regime")
        if not isinstance(reg, str) or reg not in REGIMES_VALIDOS:
            erros.append(f"{contexto}: 'regime' inválido {reg!r}")

    if "multiplicador" in regra:
        mult = regra.get("multiplicador")
        if not _eh_int(mult) or mult not in (1, 2):
            erros.append(f"{contexto}: 'multiplicador' deve ser 1 ou 2, obtido {mult!r}")

    if "prazo_padrao_dias" in regra:
        prazo = regra.get("prazo_padrao_dias")
        if prazo is not None and (not _eh_int(prazo) or int(prazo) < 0):  # type: ignore[arg-type]
            erros.append(f"{contexto}: 'prazo_padrao_dias' deve ser inteiro >= 0 ou null, obtido {prazo!r}")

    if "regras_especiais" in regra:
        erros.extend(_validar_regras_especiais(regra.get("regras_especiais"), contexto))

    if "norma" in regra:
        erros.extend(_validar_norma_corpus(regra.get("norma"), root, contexto))

    data_de: dt.date | None = None
    data_ate: dt.date | None = None
    if "vigente_de" in regra:
        data_de, err_de = _parse_data_iso(regra.get("vigente_de"), "vigente_de", contexto)
        if err_de:
            erros.append(err_de)

    if "vigente_ate" in regra:
        vig_ate = regra.get("vigente_ate")
        if vig_ate is not None:
            data_ate, err_ate = _parse_data_iso(vig_ate, "vigente_ate", contexto)
            if err_ate:
                erros.append(err_ate)

    if data_de is not None and data_ate is not None and data_de > data_ate:
        erros.append(
            f"{contexto}: 'vigente_de' ({data_de.isoformat()}) posterior a "
            f"'vigente_ate' ({data_ate.isoformat()})"
        )

    if "observacao" in regra:
        obs = regra.get("observacao")
        if obs is not None and not isinstance(obs, str):
            erros.append(f"{contexto}: 'observacao' deve ser string ou null")

    return erros


def validar_regras_codigos_documento(
    documento: object,
    *,
    repo_root: Path | None = None,
    origem: str = "regras-codigos",
) -> list[str]:
    """Valida o documento `regras-codigos.json` (`versao_schema`, `descricao`, `regras`)."""
    root = repo_root if repo_root is not None else RAIZ_REPO
    if not isinstance(documento, dict):
        return [f"{origem}: documento de regras-codigos deve ser um objeto JSON"]

    erros = _validar_chaves_objeto(documento, CAMPOS_REGRAS_DOC, CAMPOS_REGRAS_DOC, origem)

    if "versao_schema" in documento:
        versao = documento.get("versao_schema")
        if not _eh_int(versao) or versao != VERSAO_SCHEMA_ESPERADA:
            erros.append(
                f"{origem}: 'versao_schema' deve ser {VERSAO_SCHEMA_ESPERADA}, obtido {versao!r}"
            )

    if "descricao" in documento and not _eh_str_nao_vazia(documento.get("descricao")):
        erros.append(f"{origem}: 'descricao' deve ser string não vazia")

    if "regras" in documento:
        regras = documento.get("regras")
        if not isinstance(regras, list) or not regras:
            erros.append(f"{origem}: 'regras' deve ser array não vazio")
        else:
            ids_vistos: set[str] = set()
            for idx, reg in enumerate(regras):
                erros.extend(
                    validar_regra_codigo(
                        reg,
                        repo_root=root,
                        ids_vistos=ids_vistos,
                        contexto=f"{origem}:regras[{idx}]",
                    )
                )

    return erros


def validar_regras_codigos_arquivo(
    caminho: Path | str,
    *,
    repo_root: Path | None = None,
) -> list[str]:
    """Lê e valida um arquivo JSON `regras-codigos.json`."""
    p = Path(caminho)
    if not p.is_file():
        return [f"{p}: arquivo inexistente"]
    try:
        bruto = p.read_text(encoding="utf-8")
        doc = json.loads(bruto)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return [f"{p}: JSON inválido ({exc})"]
    return validar_regras_codigos_documento(doc, repo_root=repo_root, origem=str(p))


def validar_diretorio(
    diretorio: Path | str | None = None,
    *,
    repo_root: Path | None = None,
    exigir_schema: bool = True,
) -> list[str]:
    """Valida `schema.json`, `regras-schema.json`, `regras-codigos.json` e todos os `*.json` de calendário."""
    pasta = Path(diretorio) if diretorio is not None else DEFAULT_CALENDARIO_DIR
    if not pasta.is_dir():
        return [f"{pasta}: diretório de calendário inexistente"]

    erros: list[str] = []
    if exigir_schema:
        erros.extend(_validar_schema_arquivo(pasta / "schema.json"))
        erros.extend(_validar_schema_arquivo(pasta / "regras-schema.json"))
        erros.extend(validar_regras_codigos_arquivo(pasta / "regras-codigos.json", repo_root=repo_root))

    ids_vistos: set[str] = set()
    arquivos = sorted(
        p
        for p in pasta.glob("*.json")
        if p.name not in ("schema.json", "regras-schema.json", "regras-codigos.json")
        and not p.name.startswith("vetores-")
    )
    for arq in arquivos:
        erros.extend(validar_arquivo(arq, repo_root=repo_root, ids_vistos=ids_vistos))

    return erros


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Valida o schema e os arquivos JSON de calendário de dias não úteis e regras-codigos."
    )
    parser.add_argument(
        "--conferir",
        action="store_true",
        help="Executa a validação e retorna código 0 se válido ou 1 se houver erros.",
    )
    parser.add_argument(
        "--regras",
        action="store_true",
        help="Trata os arquivos posicionais como arquivos regras-codigos.json.",
    )
    parser.add_argument(
        "arquivos",
        nargs="*",
        help="Arquivos JSON específicos; se omitido, valida schema.json, regras-codigos.json e dados do diretório padrão.",
    )
    args = parser.parse_args(argv)

    erros: list[str] = []
    if args.arquivos:
        ids_vistos: set[str] = set()
        for arq in args.arquivos:
            if args.regras or Path(arq).name == "regras-codigos.json":
                erros.extend(validar_regras_codigos_arquivo(arq, repo_root=RAIZ_REPO))
            else:
                erros.extend(validar_arquivo(arq, repo_root=RAIZ_REPO, ids_vistos=ids_vistos))
        total_arquivos = len(args.arquivos)
    else:
        erros.extend(validar_diretorio(DEFAULT_CALENDARIO_DIR, repo_root=RAIZ_REPO, exigir_schema=True))
        total_arquivos = len(
            [
                p
                for p in DEFAULT_CALENDARIO_DIR.glob("*.json")
                if p.name not in ("schema.json", "regras-schema.json", "regras-codigos.json")
                and not p.name.startswith("vetores-")
            ]
        )

    if erros:
        for err in erros:
            print(err, file=sys.stderr)
        return 1

    print(f"calendario: ok ({total_arquivos} arquivo(s) de dados validado(s); regras-codigos.json ok)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
