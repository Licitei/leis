#!/usr/bin/env python3
"""Validador determinístico das revisões de fidelidade por IA (revisoes.jsonl).

Valida exclusivamente com biblioteca padrão do Python:
- esquema completo por linha (campos obrigatórios, tipos, datas YYYY-MM-DD,
  URL, veredito, reviewer_type='ia', leitura A/B e formato SHA-256 de hash_trecho);
- independência entre leitura A e leitura B por id_regra (modelos distintos,
  famílias distintas e fora da família do autor — padrão 'gemini');
- vinculação ao texto oficial baixado (--textos-oficiais DIR): hash_trecho deve
  bater com o SHA-256 dos bytes UTF-8 exatos do arquivo oficial usado e
  trecho_citado deve aparecer literalmente nesse mesmo arquivo;
- elegibilidade para a etiqueta revisado-por-ia (somente quando há leituras A
  e B válidas, independentes, verificadas contra --textos-oficiais e ambas com
  veredito 'conforme').

Uso:
    python3 scripts/formal/avaliacao/conferir_revisoes.py --conferir
    python3 scripts/formal/avaliacao/conferir_revisoes.py --conferir \
        --textos-oficiais DIR --familia-autor gemini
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

RAIZ = Path(__file__).resolve().parents[3]
REVISOES_PADRAO = RAIZ / "scripts/formal/avaliacao/revisoes.jsonl"

CAMPOS_OBRIGATORIOS = (
    "id_regra",
    "hash_trecho",
    "url_fonte",
    "data_acesso",
    "veredito",
    "trecho_citado",
    "justificativa",
    "reviewer_type",
    "reviewer_model",
    "leitura",
    "data",
)
VEREDITOS_VALIDOS = frozenset({"conforme", "divergente", "ambiguo"})
LEITURAS_VALIDAS = frozenset({"A", "B"})
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
DATA_ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
CAMPOS_FAMILIA_AUTOR = ("author_family", "familia_autor", "author_model", "modelo_autor")
FAMILIA_AUTOR_PADRAO = "gemini"

ALIAS_FAMILIA = {
    "openai": "openai",
    "gpt": "openai",
    "chatgpt": "openai",
    "o1": "openai",
    "o3": "openai",
    "o4": "openai",
    "deepseek": "deepseek",
    "gemini": "gemini",
    "claude": "claude",
    "anthropic": "claude",
    "llama": "llama",
    "meta": "llama",
    "qwen": "qwen",
    "mistral": "mistral",
    "mixtral": "mistral",
    "grok": "grok",
    "xai": "grok",
    "command": "cohere",
    "cohere": "cohere",
}


def normalizar_familia(valor: str) -> str:
    """Extrai o identificador canônico da família de um modelo ou nome de família."""
    s = valor.strip().lower()
    if "/" in s:
        s = s.rsplit("/", 1)[-1]
    s = re.split(r"[#:]", s, maxsplit=1)[0].strip()
    if not s:
        return ""
    if s in ALIAS_FAMILIA:
        return ALIAS_FAMILIA[s]
    for prefixo, familia in ALIAS_FAMILIA.items():
        if re.match(rf"^{re.escape(prefixo)}(?:[-_.\d]|$)", s):
            return familia
    return re.split(r"[-_.\s]+", s, maxsplit=1)[0]


def familia_modelo(modelo: str) -> str:
    return normalizar_familia(modelo)


def validar_url(url: str) -> bool:
    s = url.strip()
    if not s or any(ch.isspace() for ch in s):
        return False
    parsed = urllib.parse.urlparse(s)
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def validar_data(valor: str) -> bool:
    s = valor.strip()
    if not DATA_ISO_RE.match(s):
        return False
    try:
        dt.date.fromisoformat(s)
    except ValueError:
        return False
    return True


def sha256_bytes(dados: bytes) -> str:
    return hashlib.sha256(dados).hexdigest()


def sha256_texto(texto: str) -> str:
    return sha256_bytes(texto.encode("utf-8"))


def carregar_textos_oficiais(diretorio: Path) -> tuple[dict[str, tuple[str, str]], list[str]]:
    """Carrega textos oficiais UTF-8 em {caminho_relativo_posix: (conteudo, sha256_bytes)}."""
    if not diretorio.exists():
        return {}, [f"diretório --textos-oficiais inexistente: {diretorio}"]
    if not diretorio.is_dir():
        return {}, [f"caminho --textos-oficiais não é diretório: {diretorio}"]

    textos: dict[str, tuple[str, str]] = {}
    raiz_res = diretorio.resolve()
    for caminho in sorted(diretorio.rglob("*")):
        if not caminho.is_file():
            continue
        try:
            caminho.resolve().relative_to(raiz_res)
        except ValueError:
            continue
        try:
            bruto = caminho.read_bytes()
            conteudo = bruto.decode("utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        textos[caminho.relative_to(diretorio).as_posix()] = (conteudo, sha256_bytes(bruto))

    if not textos:
        return {}, [f"diretório --textos-oficiais sem arquivos UTF-8 legíveis: {diretorio}"]
    return textos, []


def validar_registro(
    reg: object,
    num_linha: int,
    textos: dict[str, tuple[str, str]] | None,
    textos_dir: Path | None,
    familia_autor_cli: str | None,
) -> list[str]:
    erros: list[str] = []
    prefixo = f"linha {num_linha}"
    if not isinstance(reg, dict):
        return [f"{prefixo}: registro deve ser um objeto JSON"]

    id_regra = reg.get("id_regra")
    if isinstance(id_regra, str) and id_regra.strip():
        prefixo = f"linha {num_linha} ({id_regra.strip()})"

    for campo in CAMPOS_OBRIGATORIOS:
        val = reg.get(campo)
        if not isinstance(val, str) or not val.strip():
            erros.append(f"{prefixo}: campo obrigatório '{campo}' ausente ou vazio")

    if isinstance(reg.get("veredito"), str) and reg["veredito"].strip():
        if reg["veredito"] not in VEREDITOS_VALIDOS:
            erros.append(
                f"{prefixo}: veredito inválido {reg['veredito']!r}; "
                f"esperado um de {sorted(VEREDITOS_VALIDOS)}"
            )

    if isinstance(reg.get("reviewer_type"), str) and reg["reviewer_type"].strip():
        if reg["reviewer_type"] != "ia":
            erros.append(
                f"{prefixo}: reviewer_type deve ser 'ia', obtido {reg['reviewer_type']!r}"
            )

    if isinstance(reg.get("leitura"), str) and reg["leitura"].strip():
        if reg["leitura"] not in LEITURAS_VALIDAS:
            erros.append(
                f"{prefixo}: leitura inválida {reg['leitura']!r}; esperado 'A' ou 'B'"
            )

    if isinstance(reg.get("url_fonte"), str) and reg["url_fonte"].strip():
        if not validar_url(reg["url_fonte"]):
            erros.append(f"{prefixo}: url_fonte inválida {reg['url_fonte']!r}")

    for campo_data in ("data_acesso", "data"):
        val_data = reg.get(campo_data)
        if isinstance(val_data, str) and val_data.strip() and not validar_data(val_data):
            erros.append(f"{prefixo}: {campo_data} inválida {val_data!r}")

    hash_trecho = reg.get("hash_trecho")
    trecho = reg.get("trecho_citado")
    hash_valido = False
    if isinstance(hash_trecho, str) and hash_trecho.strip():
        if not SHA256_RE.match(hash_trecho):
            erros.append(
                f"{prefixo}: hash_trecho deve ser SHA-256 hex minúsculo (64 chars), obtido {hash_trecho!r}"
            )
        else:
            hash_valido = True

    reviewer_model = reg.get("reviewer_model")
    if isinstance(reviewer_model, str) and reviewer_model.strip():
        fam_revisor = familia_modelo(reviewer_model)
        if not fam_revisor:
            erros.append(f"{prefixo}: não foi possível identificar a família de {reviewer_model!r}")
        else:
            familias_autor: list[tuple[str, str]] = [("protocolo-padrao", FAMILIA_AUTOR_PADRAO)]
            if familia_autor_cli:
                fam_cli = normalizar_familia(familia_autor_cli)
                if fam_cli and fam_cli != FAMILIA_AUTOR_PADRAO:
                    familias_autor.append(("CLI", fam_cli))
            for campo_autor in CAMPOS_FAMILIA_AUTOR:
                if campo_autor in reg and reg[campo_autor] is not None:
                    val_autor = reg[campo_autor]
                    if not isinstance(val_autor, str) or not val_autor.strip():
                        erros.append(f"{prefixo}: campo '{campo_autor}' inválido")
                    else:
                        fam_campo = normalizar_familia(val_autor)
                        if fam_campo and all(f != fam_campo for _, f in familias_autor):
                            familias_autor.append((campo_autor, fam_campo))
            for origem, fam_autor in familias_autor:
                if fam_revisor == fam_autor:
                    erros.append(
                        f"{prefixo}: reviewer_model {reviewer_model!r} (família {fam_revisor!r}) "
                        f"pertence à mesma família do autor ({origem}: {fam_autor!r})"
                    )

    arquivo_oficial = reg.get("arquivo_oficial")
    if arquivo_oficial is not None and (not isinstance(arquivo_oficial, str) or not arquivo_oficial.strip()):
        erros.append(f"{prefixo}: campo opcional 'arquivo_oficial' deve ser string não vazia")

    if textos is not None and isinstance(trecho, str) and trecho.strip():
        if isinstance(arquivo_oficial, str) and arquivo_oficial.strip() and textos_dir is not None:
            alvo = (textos_dir / arquivo_oficial).resolve()
            raiz_res = textos_dir.resolve()
            try:
                rel = alvo.relative_to(raiz_res).as_posix()
            except ValueError:
                erros.append(
                    f"{prefixo}: leitura inválida: arquivo_oficial fora de {textos_dir}: {arquivo_oficial!r}"
                )
                rel = None
            if rel is not None:
                if rel not in textos:
                    erros.append(
                        f"{prefixo}: leitura inválida: arquivo_oficial não encontrado ou ilegível: {arquivo_oficial!r}"
                    )
                else:
                    conteudo_arq, sha_arq = textos[rel]
                    if hash_valido and hash_trecho != sha_arq:
                        erros.append(
                            f"{prefixo}: leitura inválida: hash_trecho {hash_trecho} diverge do sha256 "
                            f"do texto oficial {rel} ({sha_arq})"
                        )
                    if trecho not in conteudo_arq:
                        erros.append(
                            f"{prefixo}: leitura inválida: trecho_citado não aparece literalmente em {rel}"
                        )
        else:
            correspondentes = [
                (rel, conteudo)
                for rel, (conteudo, sha_arq) in textos.items()
                if hash_valido and sha_arq == hash_trecho
            ]
            if not correspondentes:
                erros.append(
                    f"{prefixo}: leitura inválida: nenhum texto oficial em {textos_dir} tem sha256 igual a hash_trecho ({hash_trecho})"
                )
            elif not any(trecho in conteudo for _, conteudo in correspondentes):
                nomes = ", ".join(rel for rel, _ in correspondentes)
                erros.append(
                    f"{prefixo}: leitura inválida: trecho_citado não aparece literalmente no texto oficial identificado por hash_trecho ({nomes})"
                )

    return erros


def avaliar_linhas(
    linhas_raw: list[str],
    textos_oficiais: Path | None = None,
    familia_autor: str | None = None,
) -> dict:
    """Valida linhas JSONL e calcula independência A/B e elegibilidade para revisado-por-ia."""
    erros: list[str] = []
    textos: dict[str, tuple[str, str]] | None = None
    if textos_oficiais is not None:
        textos, erros_dir = carregar_textos_oficiais(textos_oficiais)
        erros.extend(erros_dir)
        if erros_dir:
            textos = None

    erros_por_regra: dict[str, list[str]] = {}
    leituras_por_regra: dict[str, dict[str, dict]] = {}
    total_leituras = 0

    for num_linha, linha in enumerate(linhas_raw, 1):
        if not linha.strip():
            continue
        total_leituras += 1
        try:
            reg = json.loads(linha)
        except json.JSONDecodeError as exc:
            erros.append(f"linha {num_linha}: JSON inválido ({exc.msg})")
            continue

        erros_linha = validar_registro(reg, num_linha, textos, textos_oficiais, familia_autor)
        erros.extend(erros_linha)

        id_regra = reg.get("id_regra") if isinstance(reg, dict) else None
        if isinstance(id_regra, str) and id_regra.strip():
            rid = id_regra.strip()
            bucket_erros = erros_por_regra.setdefault(rid, [])
            bucket_erros.extend(erros_linha)

            leitura = reg.get("leitura")
            if isinstance(leitura, str) and leitura in LEITURAS_VALIDAS:
                mapa = leituras_por_regra.setdefault(rid, {})
                if leitura in mapa:
                    msg = f"linha {num_linha} ({rid}): leitura {leitura!r} duplicada para {rid!r}"
                    erros.append(msg)
                    bucket_erros.append(msg)
                else:
                    mapa[leitura] = reg

    por_regra: dict[str, dict] = {}
    elegiveis: list[str] = []
    bloqueadas: list[str] = []

    todas_regras = sorted(set(leituras_por_regra) | set(erros_por_regra))
    for rid in todas_regras:
        mapa = leituras_por_regra.get(rid, {})
        errs_regra = list(erros_por_regra.get(rid, []))

        reg_a = mapa.get("A")
        reg_b = mapa.get("B")
        if reg_a is not None and reg_b is not None:
            mod_a = str(reg_a.get("reviewer_model") or "").strip()
            mod_b = str(reg_b.get("reviewer_model") or "").strip()
            if mod_a and mod_b:
                if mod_a.lower() == mod_b.lower():
                    msg = f"regra {rid}: leituras A e B usam o mesmo modelo ({mod_a!r})"
                    erros.append(msg)
                    errs_regra.append(msg)
                else:
                    fam_a = familia_modelo(mod_a)
                    fam_b = familia_modelo(mod_b)
                    if fam_a and fam_b and fam_a == fam_b:
                        msg = (
                            f"regra {rid}: leituras A ({mod_a!r}) e B ({mod_b!r}) "
                            f"pertencem à mesma família ({fam_a!r})"
                        )
                        erros.append(msg)
                        errs_regra.append(msg)

        motivos_bloqueio: list[str] = []
        if textos is None:
            motivos_bloqueio.append("textos oficiais não validados (--textos-oficiais ausente ou inválido)")
        if errs_regra:
            motivos_bloqueio.append("leitura(s) ou independência inválida(s)")
        ver_a = reg_a.get("veredito") if reg_a else None
        ver_b = reg_b.get("veredito") if reg_b else None
        ver_a_str = ver_a if isinstance(ver_a, str) else None
        ver_b_str = ver_b if isinstance(ver_b, str) else None

        if reg_a is None:
            motivos_bloqueio.append("leitura A ausente")
        elif ver_a_str in {"divergente", "ambiguo"}:
            motivos_bloqueio.append(f"leitura A com veredito {ver_a_str!r}")
        if reg_b is None:
            motivos_bloqueio.append("leitura B ausente")
        elif ver_b_str in {"divergente", "ambiguo"}:
            motivos_bloqueio.append(f"leitura B com veredito {ver_b_str!r}")
        if (
            ver_a_str in VEREDITOS_VALIDOS
            and ver_b_str in VEREDITOS_VALIDOS
            and ver_a_str != ver_b_str
        ):
            motivos_bloqueio.append(
                f"divergência entre A ({ver_a_str!r}) e B ({ver_b_str!r})"
            )

        elegivel = (
            textos is not None
            and not errs_regra
            and reg_a is not None
            and reg_b is not None
            and ver_a_str == "conforme"
            and ver_b_str == "conforme"
        )
        if elegivel:
            elegiveis.append(rid)
            status = "elegivel"
        else:
            bloqueadas.append(rid)
            if errs_regra:
                status = "invalida"
            elif reg_a is None or reg_b is None:
                status = "incompleta"
            else:
                status = "bloqueada"

        por_regra[rid] = {
            "status": status,
            "elegivel_revisado_por_ia": elegivel,
            "leituras": sorted(mapa),
            "veredito_A": reg_a.get("veredito") if reg_a else None,
            "veredito_B": reg_b.get("veredito") if reg_b else None,
            "motivos_bloqueio": motivos_bloqueio,
            "erros": errs_regra,
        }

    return {
        "valido": len(erros) == 0,
        "total_leituras": total_leituras,
        "total_regras": len(todas_regras),
        "erros": erros,
        "elegiveis": elegiveis,
        "bloqueadas": bloqueadas,
        "por_regra": por_regra,
    }


def conferir_arquivo(
    arquivo: Path,
    textos_oficiais: Path | None = None,
    familia_autor: str | None = None,
) -> dict:
    if not arquivo.is_file():
        return {
            "valido": False,
            "total_leituras": 0,
            "total_regras": 0,
            "erros": [f"arquivo não encontrado: {arquivo}"],
            "elegiveis": [],
            "bloqueadas": [],
            "por_regra": {},
        }
    linhas = arquivo.read_text(encoding="utf-8").splitlines()
    return avaliar_linhas(linhas, textos_oficiais=textos_oficiais, familia_autor=familia_autor)


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Valida revisões de fidelidade por IA em revisoes.jsonl."
    )
    parser.add_argument(
        "arquivo_pos",
        nargs="?",
        type=Path,
        help="Caminho alternativo para revisoes.jsonl",
    )
    parser.add_argument(
        "--arquivo",
        type=Path,
        dest="arquivo_opt",
        help="Caminho alternativo para revisoes.jsonl (padrão: scripts/formal/avaliacao/revisoes.jsonl)",
    )
    parser.add_argument(
        "--conferir",
        action="store_true",
        help="Executa a conferência determinística e falha em caso de erro",
    )
    parser.add_argument(
        "--textos-oficiais",
        type=Path,
        dest="textos_oficiais",
        help="Diretório com os textos oficiais baixados para checagem literal de trecho_citado",
    )
    parser.add_argument(
        "--familia-autor",
        "--author-family",
        dest="familia_autor",
        help="Modelo ou família do autor a bloquear como revisor independente (ex.: gemini)",
    )
    parser.add_argument(
        "--exigir-elegibilidade",
        action="store_true",
        help="Também falha se alguma regra presente não estiver elegível para revisado-por-ia",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="emitir_json",
        help="Imprime relatório estruturado em JSON",
    )
    return parser.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    arquivo = args.arquivo_opt or args.arquivo_pos or REVISOES_PADRAO
    res = conferir_arquivo(
        arquivo,
        textos_oficiais=args.textos_oficiais,
        familia_autor=args.familia_autor,
    )
    if args.emitir_json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        for err in res["erros"]:
            print(f"ERRO: {err}")
        for rid in res["bloqueadas"]:
            info = res["por_regra"][rid]
            print(
                f"BLOQUEADA ({rid}): {', '.join(info['motivos_bloqueio'])}"
            )
        print(
            f"revisões: {res['total_leituras']} leitura(s), {res['total_regras']} regra(s), "
            f"{len(res['elegiveis'])} elegível(is) para revisado-por-ia, "
            f"{len(res['bloqueadas'])} bloqueada(s)/incompleta(s), {len(res['erros'])} erro(s)"
        )

    if not res["valido"]:
        return 1
    if args.exigir_elegibilidade and res["bloqueadas"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
