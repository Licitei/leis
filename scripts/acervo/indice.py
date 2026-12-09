#!/usr/bin/env python3
"""Gera results/normas.jsonl.gz: uma linha de metadados por arquivo do acervo.

Lê os mesmos arquivos que cobertura.py (`.md` em federal/, estaduais/ e
municipais/, exceto README.md), sem reescrever nenhum. Saída ordenada por
caminho e determinística (gzip com mtime 0 e sem nome de arquivo no cabeçalho).

Origem de cada campo, sem adivinhação:
- tipo, numero, data: do frontmatter (norma_tipo, norma_numero, norma_data ou
  data) quando existir; senão do nome do arquivo, só quando ele segue
  `br-<esfera>-<tipo>-<AAAA-MM-DD>-<numero>` e o número é `N`, `N-N` ou
  `N-letra` (ex.: 51904-a). O resto fica null.
- titulo: do frontmatter; senão a primeira linha com letra do texto, fora do
  frontmatter, da nota de edição e de comentários HTML, sem marcação
  Markdown/HTML, pulando código de catálogo terminado em "@@@". Arquivo de
  uma linha só leva o texto inteiro.
- urn: do frontmatter; senão derivada (urn_origem "derivada") só para federal,
  com tipo mapeado em LEXML e número `N` (ou `N-N` em medida provisória, a
  forma das URNs já gravadas no acervo).
- fonte_url: frontmatter (fonte_url ou fonte) ou o URL após "Fonte:" (ou
  "Fonte do ato:", "Fonte portal X:", "Fonte impressão:"; não "Fonte do
  anexo:") na nota de edição.
- situacao: frontmatter.
Valores "desconhecido", "desconhecida" e "nao-informada" contam como null.

Uso:
    indice.py              # gera o arquivo e imprime a cobertura por campo
    indice.py --conferir   # falha se o arquivo versionado estiver desatualizado
"""

from __future__ import annotations

import gzip
import hashlib
import html
import io
import json
import os
import re
import sys
import zlib
from pathlib import Path

from cobertura import ESFERAS, UF_IBGE

RAIZ = Path(__file__).resolve().parents[2]
SAIDA = RAIZ / "results" / "normas.jsonl.gz"
CAMPOS = ("id", "caminho", "esfera", "uf", "ibge", "tipo", "numero", "data", "titulo",
          "urn", "urn_origem", "fonte_url", "situacao", "sha256", "bytes")
NULOS = {"", "desconhecido", "desconhecida", "nao-informada"}

# Tipo -> nome LexML em urn:lex:br:federal:<tipo>:... ; só tipos de autoridade
# "federal". Sem URN gravada no acervo que sirva de exemplo: lei, decreto e
# lei-delegada (nomes do padrão LexML).
LEXML = {
    "lei": "lei",
    "lei-complementar": "lei.complementar",
    "lei-delegada": "lei.delegada",
    "lei-constitucional": "lei.constitucional",
    "decreto": "decreto",
    "decreto-lei": "decreto.lei",
    "decreto-legislativo": "decreto.legislativo",
    "medida-provisoria": "medida.provisoria",
    "emenda-constitucional": "emenda.constitucional",
    "ato-complementar": "ato.complementar",
    "ato-institucional": "ato.institucional",
}

NOME = re.compile(
    r"^br-(?:federal|[a-z]{2}|municipal-\d{7})-([a-z0-9]+(?:-[a-z0-9]+)*?)"
    r"-(\d{4}-\d{2}-\d{2})-(\d+(?:-\d+|-[a-z])?)\.md$"
)
DATA = re.compile(r"^\d{4}-\d{2}-\d{2}$")
NOTA = re.compile(r"<!-- nota-edicao:inicio -->.*?<!-- nota-edicao:fim -->", re.S)
FONTE = re.compile(r"Fonte(?: do ato| portal [^:\n]{1,40}| impressão)?\s*:\s*[`<]?(https?://[^\s`<>)\]]+)")
COMENTARIO = re.compile(r"<!--.*?-->", re.S)
LINK = re.compile(r"!?\[([^\]]*)\]\([^)]*\)")
TAG = re.compile(r"(?<!\\)<[^<>]+>")  # \<\<Nome>> é texto, não tag


def valor(v: str | None) -> str | None:
    if v is None:
        return None
    v = str(v).strip()
    return None if v in NULOS else v


def frontmatter(texto: str) -> tuple[dict, str]:
    if not texto.startswith("---\n"):
        return {}, texto
    fim = texto.find("\n---\n", 3)
    if fim < 0:
        return {}, texto
    fm = {}
    for linha in texto[4:fim].splitlines():
        chave, sep, bruto = linha.partition(": ")
        if not sep or linha.startswith((" ", "-")):
            continue
        try:
            v = json.loads(bruto)
        except ValueError:
            v = bruto
        if isinstance(v, (str, int)) and not isinstance(v, bool):
            fm[chave] = str(v)
    return fm, texto[fim + 5:]


def titulo(corpo: str) -> str | None:
    corpo = COMENTARIO.sub("", NOTA.sub("", corpo))
    for linha in corpo.splitlines():
        t = html.unescape(TAG.sub(" ", LINK.sub(r"\1", linha)))
        t = re.sub(r"^\s*(?:#+|>|[-*+]\s|\d+\.\s)+", "", t)
        t = " ".join(re.sub(r"[*_`~\\]", "", t).split())
        if re.search(r"[^\W\d_]", t) and not t.endswith("@@@"):
            return t
    return None


def registro(raiz: Path, caminho: Path) -> dict:
    dados = caminho.read_bytes()
    texto = dados.decode("utf-8")
    fm, corpo = frontmatter(texto)
    rel = caminho.relative_to(raiz)
    esfera, sub = rel.parts[0], rel.parts[1] if len(rel.parts) > 2 else None
    m = NOME.match(caminho.name)
    nome_tipo, nome_data, nome_numero = m.groups() if m else (None, None, None)

    tipo = valor(fm.get("norma_tipo")) or nome_tipo
    numero = valor(fm.get("norma_numero")) or nome_numero
    data = valor(fm.get("norma_data")) or valor(fm.get("data")) or nome_data
    if data and not DATA.match(data):
        data = None

    urn, urn_origem = valor(fm.get("urn")), None
    if urn:
        urn_origem = "frontmatter"
    elif (esfera == "federal" and tipo in LEXML and data
          and re.fullmatch(r"\d+" + (r"(?:-\d+)?" if tipo == "medida-provisoria" else ""), numero or "")):
        urn, urn_origem = f"urn:lex:br:federal:{LEXML[tipo]}:{data};{numero}", "derivada"

    fonte = valor(fm.get("fonte_url")) or valor(fm.get("fonte"))
    if not (fonte and fonte.startswith(("http://", "https://"))):
        nota = NOTA.search(corpo)
        achado = FONTE.search(nota.group(0)) if nota else None
        fonte = achado.group(1).rstrip(".,;:") if achado else None

    return {
        "id": caminho.stem,
        "caminho": rel.as_posix(),
        "esfera": esfera,
        "uf": sub if esfera == "estaduais" else UF_IBGE.get(sub[:2]) if esfera == "municipais" and sub else None,
        "ibge": sub if esfera == "municipais" else None,
        "tipo": tipo,
        "numero": numero,
        "data": data,
        "titulo": valor(fm.get("titulo")) or titulo(corpo),
        "urn": urn,
        "urn_origem": urn_origem,
        "fonte_url": fonte,
        "situacao": valor(fm.get("situacao")),
        "sha256": hashlib.sha256(dados).hexdigest(),
        "bytes": len(dados),
    }


def arquivos(raiz: Path) -> list[Path]:
    achados = []
    for esfera in ESFERAS:
        for dirpath, _, nomes in os.walk(raiz / esfera):
            achados += [Path(dirpath) / n for n in nomes if n.endswith(".md") and n != "README.md"]
    return sorted(achados, key=lambda p: p.relative_to(raiz).as_posix())


def gerar(raiz: Path) -> list[dict]:
    regs = [registro(raiz, p) for p in arquivos(raiz)]
    ids = [r["id"] for r in regs]
    if len(set(ids)) != len(ids):
        raise SystemExit("indice: id repetido no acervo")
    return regs


def jsonl(regs: list[dict]) -> bytes:
    return "".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n" for r in regs).encode()


def comprimir(conteudo: bytes) -> bytes:
    buf = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=buf, compresslevel=9, mtime=0) as gz:
        gz.write(conteudo)
    return buf.getvalue()


def imprimir_cobertura(regs: list[dict]) -> None:
    print("campo | " + " | ".join(ESFERAS))
    tot = {e: sum(1 for r in regs if r["esfera"] == e) for e in ESFERAS}
    for campo in CAMPOS:
        cel = []
        for e in ESFERAS:
            n = sum(1 for r in regs if r["esfera"] == e and r[campo] is not None)
            cel.append(f"{n}/{tot[e]} ({100 * n / tot[e]:.1f}%)" if tot[e] else "0/0")
        print(f"{campo} | " + " | ".join(cel))


def main(argv: list[str]) -> int:
    if argv not in ([], ["--conferir"]):
        print(__doc__.split("Uso:")[1], file=sys.stderr)
        return 2
    regs = gerar(RAIZ)
    conteudo = jsonl(regs)
    if argv:
        try:
            bruto = SAIDA.read_bytes()
            em_dia = bruto[3:8] == bytes(5) and gzip.decompress(bruto) == conteudo  # sem FNAME, mtime 0
        except (OSError, EOFError, zlib.error):
            em_dia = False
        if not em_dia:
            print(f"indice: {SAIDA.relative_to(RAIZ)} desatualizado; rode scripts/acervo/indice.py",
                  file=sys.stderr)
            return 1
        print(f"indice: {SAIDA.relative_to(RAIZ)} em dia ({len(regs)} linhas)")
        return 0
    dados = comprimir(conteudo)
    SAIDA.write_bytes(dados)
    print(f"indice: {SAIDA.relative_to(RAIZ)} ({len(regs)} linhas, {len(dados)} bytes)")
    imprimir_cobertura(regs)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
