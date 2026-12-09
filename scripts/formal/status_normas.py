#!/usr/bin/env python3
"""Situação das normas com erro confirmado, consultada na fonte oficial.

Para cada norma distinta dos registros `confirmado` do dourado:

- federal: consulta os dados abertos do Senado pela URN montada do nome do
  arquivo (`/dadosabertos/legislacao/urn?urn=...`). A resposta só é aceita
  quando a URN devolvida em `urlDocumento` é a consultada. O campo
  `identificacao.situacao` igual a "R" é o que o Senado mostra como "Norma
  revogada expressamente": vira `revogada`. Sem `situacao`, o Senado não
  registra revogação expressa: vira `sem-revogacao-expressa` (não é afirmação
  de vigência). Outro código fica com o próprio código; norma não achada fica
  `nao-informada`.
- estadual e municipal: fora do arquivo; exportar_erros.py as marca
  `nao-informada`. As fontes oficiais usadas no dourado (ALMG, Casa Civil GO,
  Alesp…) não foram consultadas sobre situação.

Grava results/status-normas.json (uma norma federal por linha, com URL e data
da consulta), lido por exportar_erros.py. Uso:
    status_normas.py
"""

from __future__ import annotations

import datetime
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
DOURADO = RAIZ / "scripts/formal/avaliacao/verificados.jsonl"
SAIDA = RAIZ / "results/status-normas.json"
SENADO = "https://legis.senado.leg.br/dadosabertos/legislacao/urn?urn="
FEDERAL = re.compile(r"^federal/br-federal-([a-z-]+?)-(\d{4}-\d\d-\d\d)-([\w-]+)\.md$")


def urn(caminho: str) -> str | None:
    m = FEDERAL.match(caminho)
    if not m:
        return None
    tipo, data, numero = m.groups()
    return f"urn:lex:br:federal:{tipo.replace('-', '.')}:{data};{numero}"


def consultar(u: str) -> tuple[str, str | None]:
    url = SENADO + urllib.parse.quote(u, safe=":;")
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "leis-status-normas"})
    for tentativa in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                d = json.load(r)
            break
        except (OSError, ValueError):
            if tentativa == 2:
                raise
            time.sleep(5)
    docs = d["DetalheDocumento"].get("documentos", {}).get("documento", [])
    ident = docs[0]["identificacao"] if len(docs) == 1 else {}
    if not ident.get("urlDocumento", "").endswith("urn=" + u):
        return url, None
    return url, ident.get("situacao") or ""


def main() -> int:
    registros = [json.loads(l) for l in DOURADO.read_text(encoding="utf-8").splitlines() if l.strip()]
    normas = sorted({r["norma_arquivo"] for r in registros if r["veredito"] == "confirmado"})
    hoje = datetime.date.today().isoformat()
    resultado: dict[str, dict] = {}
    for caminho in normas:
        u = urn(caminho)
        if u is None:
            continue
        url, codigo = consultar(u)
        situacao = {None: "nao-informada", "": "sem-revogacao-expressa", "R": "revogada"}.get(codigo, codigo)
        resultado[caminho] = {"situacao": situacao, "senado_situacao": codigo, "fonte_url": url, "consultado_em": hoje}
        time.sleep(0.3)
    linhas = ",\n".join(f"  {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" for k, v in resultado.items())
    SAIDA.write_text(f'{{\n "fonte": "{SENADO.split("?")[0]}",\n "normas": {{\n{linhas}\n }}\n}}\n', encoding="utf-8")
    contagem: dict[str, int] = {}
    for v in resultado.values():
        contagem[v["situacao"]] = contagem.get(v["situacao"], 0) + 1
    print(f"{len(resultado)} normas federais de {len(normas)}: {contagem}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
