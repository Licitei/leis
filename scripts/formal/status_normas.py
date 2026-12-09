#!/usr/bin/env python3
"""Situação das normas com erro confirmado, consultada na fonte oficial.

Para cada norma federal distinta dos registros `confirmado` do dourado,
consulta os dados abertos do Senado pela URN montada do nome do arquivo
(`/dadosabertos/legislacao/urn?urn=...`). A resposta só é aceita quando a URN
devolvida em `urlDocumento` é a consultada. Tipo de norma sem URN conhecida
interrompe a execução em vez de virar `nao-informada` em silêncio.

- `identificacao.situacao` "R" vira `revogada`; `senado_vide` guarda a
  declaração de revogação da norma no todo, quando o Senado a registra;
- sem `situacao`, a vide "Declaração de Vigência Encerrada" vira
  `vigencia-encerrada`; sem ela, `sem-revogacao-expressa` (o Senado não
  registra revogação; não é afirmação de vigência);
- outro código, ou norma não achada, vira `nao-informada` (o código bruto
  fica em `senado_situacao`).

Estaduais e municipais ficam fora do arquivo; exportar_erros.py as marca
`nao-informada`. Grava results/status-normas.json (uma norma por linha, com
URL e data da consulta). Uso:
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
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
DOURADO = RAIZ / "scripts/formal/avaliacao/verificados.jsonl"
SAIDA = RAIZ / "results/status-normas.json"
SENADO = "https://legis.senado.leg.br/dadosabertos/legislacao/urn?urn="
FEDERAL = re.compile(r"^federal/br-federal-([a-z-]+?)-(\d{4}-\d\d-\d\d)-([\w-]+)\.md$")
# Tipo no nome do arquivo -> autoridade:tipo da URN LexML, conferidos no Senado.
URN_TIPO = {
    "lei": "federal:lei",
    "lei-complementar": "federal:lei.complementar",
    "lei-delegada": "federal:lei.delegada",
    "decreto": "federal:decreto",
    "decreto-lei": "federal:decreto.lei",
    "decreto-legislativo": "federal:decreto.legislativo",
    "medida-provisoria": "federal:medida.provisoria",
    "emenda-constitucional": "federal:emenda.constitucional",
    "resolucao-senado-federal": "senado.federal:resolucao",
    "resolucao-camara-deputados": "camara.deputados:resolucao",
    "resolucao-congresso-nacional": "congresso.nacional:resolucao",
}
ENCERRADA = "Declaração de Vigência Encerrada"


def urn(caminho: str) -> str:
    m = FEDERAL.match(caminho)
    if not m or m.group(1) not in URN_TIPO:
        raise SystemExit(f"tipo sem URN conhecida em URN_TIPO: {caminho}")
    tipo, data, numero = m.groups()
    return f"urn:lex:br:{URN_TIPO[tipo]}:{data};{numero}"


def consultar(u: str) -> dict:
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
    if len(docs) != 1 or not docs[0]["identificacao"].get("urlDocumento", "").endswith("urn=" + u):
        return {"situacao": "nao-informada", "senado_situacao": None, "fonte_url": url}
    codigo = docs[0]["identificacao"].get("situacao") or ""
    vides = [v.get("comentario") or "" for v in ((docs[0].get("vides") or {}).get("vide") or [])]
    if codigo == "R":
        vide = next((v for v in vides if v.startswith("Declaração de Revogação") and "no Todo" in v), "")
        situacao = "revogada"
    elif codigo == "" and ENCERRADA in vides:
        vide, situacao = ENCERRADA, "vigencia-encerrada"
    else:
        vide, situacao = "", "sem-revogacao-expressa" if codigo == "" else "nao-informada"
    return {"situacao": situacao, "senado_situacao": codigo, "senado_vide": vide, "fonte_url": url}


def main() -> int:
    registros = [json.loads(l) for l in DOURADO.read_text(encoding="utf-8").splitlines() if l.strip()]
    normas = sorted({r["norma_arquivo"] for r in registros if r["veredito"] == "confirmado"})
    hoje = datetime.date.today().isoformat()
    resultado: dict[str, dict] = {}
    for caminho in normas:
        if caminho.startswith("federal/"):
            resultado[caminho] = consultar(urn(caminho)) | {"consultado_em": hoje}
            time.sleep(0.3)
    linhas = ",\n".join(f"  {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" for k, v in resultado.items())
    SAIDA.write_text(f'{{\n "fonte": "{SENADO.split("?")[0]}",\n "normas": {{\n{linhas}\n }}\n}}\n', encoding="utf-8")
    print(f"{len(resultado)} normas federais de {len(normas)}: {dict(Counter(v['situacao'] for v in resultado.values()))}")
    sem_vide = sum(1 for v in resultado.values() if v["situacao"] == "revogada" and not v["senado_vide"])
    print(f"revogadas sem declaração de revogação no todo entre as vides: {sem_vide}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
