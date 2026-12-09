#!/usr/bin/env python3
"""Preenche proveniência no conjunto dourado a partir de notas explícitas.

Regras (nada é inferido sem nota ou sem afirmação explícita da evidência):

- Só registros `confirmado` recebem `introduzido_por` e `corrigido_depois`.
- `introduzido_por`: só quando o dispositivo que contém o `trecho` traz
  exatamente uma nota de redação no próprio texto do acervo, no formato das
  compilações oficiais: "(Redação dada pela ...)", "(Incluído pela ...)",
  "(Acrescido/Acrescentado pela ...)", "(Alterado pela ...)",
  "(Renumerado pela ...)". Valor existente nunca é sobrescrito.
- `corrigido_depois`: só quando o dispositivo traz exatamente uma nota
  "(Revogado pela ...)" e o campo está vazio ou "desconhecido". O valor vira
  "sim: revogado pela <ato>".
- `origem`:
  - "captura" para veredito `erro-de-captura` (por definição do veredito);
  - "lei" para `confirmado` cuja evidência ou nota afirma que o erro está na
    publicação oficial ("publicação original/oficial", "texto original",
    "redação original", errata);
  - "compilação" só se a evidência disser que a publicação original está
    certa e a compilação errada (nenhum registro diz isso hoje);
  - ausente nos demais casos.
- `proveniencia_nota`: arquivo, linha e texto da nota usada, para auditoria.

O script é idempotente. Linhas sem mudança são preservadas byte a byte.

Uso:
    preencher_proveniencia.py [--conferir]   # --conferir: falha se algo mudaria
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
DOURADO = RAIZ / "scripts/formal/avaliacao/verificados.jsonl"

NOTA = re.compile(
    r"\(\s*((Reda[çc][ãa]o dada|Inclu[íi]d[oa]|Acrescid[oa]|Acrescentad[oa]|"
    r"Alterad[oa]|Renumerad[oa]|Revogad[oa])\s+pel[oa]s?\s+[^()\n]{3,200}?)\s*\)",
    re.I,
)
CABECALHO = re.compile(
    r"^\s*(\*\*)?(~~)?\s*(Art(igo)?\.?\s|§|Par[áa]grafo [úu]nico|[IVXLC]+\s*[-–—.)]|[a-z]\))",
    re.I,
)
LEI = re.compile(
    r"publica[çc][ãa]o (original|oficial)|texto original|reda[çc][ãa]o original|\berrata\b",
    re.I,
)
VAZIO_CORRIGIDO = {None, "", "desconhecido"}


def bloco_do_trecho(texto: str, trecho: str) -> tuple[int, str] | None:
    """Linha (1-based) e texto do dispositivo que contém o trecho."""
    i = texto.find(trecho)
    if i < 0:
        return None
    linhas = texto.split("\n")
    n = texto.count("\n", 0, i)
    inicio = n
    while inicio > 0 and not CABECALHO.match(linhas[inicio]) and linhas[inicio - 1].strip():
        inicio -= 1
    fim = n + 1
    while fim < len(linhas) and fim < n + 15 and not CABECALHO.match(linhas[fim]):
        fim += 1
    return n + 1, "\n".join(linhas[inicio:fim])


def notas(bloco: str) -> list[tuple[str, str]]:
    """(tipo, nota) distintas no bloco; tipo é 'revogado' ou 'redacao'."""
    vistos: dict[str, str] = {}
    for m in NOTA.finditer(bloco):
        nota = " ".join(m.group(1).split())
        tipo = "revogado" if m.group(2).lower().startswith("revogad") else "redacao"
        vistos.setdefault(nota, tipo)
    return [(t, n) for n, t in vistos.items()]


def ato_da_nota(nota: str) -> str:
    return re.sub(r"^\S+(\s+dada)?\s+pel[oa]s?\s+", "", nota, flags=re.I).strip()


def preencher(r: dict, cache: dict[str, str]) -> dict:
    novo = dict(r)
    if r["veredito"] == "erro-de-captura":
        novo["origem"] = "captura"
    elif r["veredito"] == "confirmado" and LEI.search(
        f"{r.get('evidencia') or ''} {r.get('nota') or ''}"
    ):
        novo["origem"] = "lei"

    caminho = RAIZ / r["norma_arquivo"]
    if r["norma_arquivo"] not in cache:
        cache[r["norma_arquivo"]] = (
            caminho.read_text(encoding="utf-8") if caminho.is_file() else ""
        )
    if r["veredito"] != "confirmado":
        return novo
    achado = bloco_do_trecho(cache[r["norma_arquivo"]], r["trecho"])
    if achado is None:
        return novo
    linha, bloco = achado
    ns = notas(bloco)
    redacoes = [n for t, n in ns if t == "redacao"]
    revogacoes = [n for t, n in ns if t == "revogado"]
    usada = None
    if len(redacoes) == 1 and not revogacoes and not r.get("introduzido_por"):
        novo["introduzido_por"] = ato_da_nota(redacoes[0])
        usada = redacoes[0]
    if len(revogacoes) == 1 and not redacoes and r.get("corrigido_depois") in VAZIO_CORRIGIDO:
        novo["corrigido_depois"] = f"sim: revogado pela {ato_da_nota(revogacoes[0])}"
        usada = revogacoes[0]
    if usada:
        novo["proveniencia_nota"] = {
            "arquivo": r["norma_arquivo"],
            "linha": linha,
            "nota": usada,
        }
    return novo


def main(argv: list[str]) -> int:
    conferir = "--conferir" in argv
    linhas = DOURADO.read_text(encoding="utf-8").splitlines()
    cache: dict[str, str] = {}
    saida = []
    mudou = 0
    for linha in linhas:
        r = json.loads(linha)
        novo = preencher(r, cache)
        if novo == r:
            saida.append(linha)
        else:
            mudou += 1
            saida.append(json.dumps(novo, ensure_ascii=False))
    sem_fonte = [
        f"{r['tipo']}:{r.get('id')}"
        for r in map(json.loads, linhas)
        if r.get("veredito") == "confirmado"
        and not all(str(r.get(c) or "").strip() for c in ("fonte_url", "evidencia"))
    ]
    if conferir:
        if sem_fonte:
            print("confirmado(s) sem fonte_url ou evidencia: " + ", ".join(sem_fonte))
            return 1
        if mudou:
            print(f"{mudou} registro(s) do dourado sem a proveniência derivável; rode preencher_proveniencia.py")
            return 1
        print("proveniência do dourado em dia")
        return 0
    if mudou:
        DOURADO.write_text("\n".join(saida) + "\n", encoding="utf-8")
    print(f"{mudou} registro(s) atualizado(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
