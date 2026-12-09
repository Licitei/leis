#!/usr/bin/env python3
"""Conta o acervo por esfera, UF e ano e gera COBERTURA.md.

As contagens saem só dos arquivos `.md` em federal/, estaduais/ e municipais/
(exceto README.md), as mesmas normas que a varredura do verificador lê.

- Esfera: o diretório de topo.
- UF: o subdiretório em estaduais/; nas municipais, os dois primeiros dígitos
  do código IBGE do diretório; federal não tem UF.
- Ano: a data AAAA-MM-DD no nome do arquivo. Arquivos sem data no nome são
  contados à parte como "sem data no nome", sem tentar adivinhar o ano.

Alvo de cobertura: o repositório não define meta de quantas normas deveriam
existir por esfera ou UF. As colunas "Alvo" e "Lacuna" só aparecem quando uma
meta com fonte for registrada em ALVOS; nada é inventado.

Uso:
    cobertura.py            # imprime as contagens em JSON
"""

from __future__ import annotations

import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

ESFERAS = ("federal", "estaduais", "municipais")
DATA_NO_NOME = re.compile(r"-(\d{4})-\d{2}-\d{2}(?=-|\.md$)")

# Códigos IBGE de UF (dois primeiros dígitos do código de município).
UF_IBGE = {
    "11": "RO", "12": "AC", "13": "AM", "14": "RR", "15": "PA", "16": "AP",
    "17": "TO", "21": "MA", "22": "PI", "23": "CE", "24": "RN", "25": "PB",
    "26": "PE", "27": "AL", "28": "SE", "29": "BA", "31": "MG", "32": "ES",
    "33": "RJ", "35": "SP", "41": "PR", "42": "SC", "43": "RS", "50": "MS",
    "51": "MT", "52": "GO", "53": "DF",
}

# Metas de cobertura com fonte. Vazio: o repositório não definiu nenhuma.
ALVOS: dict[str, dict] = {}


def contar_acervo(raiz: Path) -> dict:
    por_esfera: Counter[str] = Counter()
    por_uf: Counter[tuple[str, str]] = Counter()
    por_ano: Counter[tuple[str, str]] = Counter()
    municipios: set[str] = set()
    for esfera in ESFERAS:
        base = raiz / esfera
        for dirpath, _, nomes in os.walk(base):
            rel = Path(dirpath).relative_to(base).parts
            for nome in nomes:
                if not nome.endswith(".md") or nome == "README.md":
                    continue
                por_esfera[esfera] += 1
                if esfera == "estaduais" and rel:
                    por_uf[(esfera, rel[0])] += 1
                elif esfera == "municipais" and rel:
                    municipios.add(rel[0])
                    por_uf[(esfera, UF_IBGE.get(rel[0][:2], "?"))] += 1
                m = DATA_NO_NOME.search(nome)
                por_ano[(esfera, m.group(1) if m else "sem data no nome")] += 1
    return {
        "normas_total": sum(por_esfera.values()),
        "normas_por_esfera": {e: por_esfera[e] for e in ESFERAS},
        "normas_por_uf": {
            e: {uf: n for (esf, uf), n in sorted(por_uf.items()) if esf == e}
            for e in ("estaduais", "municipais")
        },
        "municipios_com_normas": len(municipios),
        "ufs_estaduais_com_normas": sum(1 for (e, _) in por_uf if e == "estaduais"),
        "normas_por_ano": {
            e: {a: n for (esf, a), n in sorted(por_ano.items()) if esf == e}
            for e in ESFERAS
        },
    }


def fmt(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def renderizar(c: dict) -> str:
    com_alvo = bool(ALVOS)  # colunas de alvo só existem quando há meta com fonte
    linhas = [
        "# Cobertura do acervo",
        "",
        "<!-- Gerado por scripts/formal/exportar_erros.py a partir de scripts/acervo/cobertura.py. Não edite à mão. -->",
        "",
        "Contagem dos arquivos `.md` em `federal/`, `estaduais/` e `municipais/`, as mesmas",
        "normas que a varredura do verificador lê. A presença de um arquivo não certifica",
        "integralidade nem vigência.",
        "",
        "**Índice:** `results/normas.jsonl.gz` tem uma linha de metadados por arquivo (tipo, número,",
        "data, título, URN, fonte, sha256); gere com `python3 scripts/acervo/indice.py`.",
        "",
        "## Por esfera",
        "",
        "| Esfera | Normas | Alvo | Lacuna |" if com_alvo else "| Esfera | Normas |",
        "|---|---:|---:|---:|" if com_alvo else "|---|---:|",
    ]
    for e, n in c["normas_por_esfera"].items():
        if com_alvo:
            alvo = ALVOS.get(e, {}).get("normas")
            linhas.append(f"| {e} | {fmt(n)} | {fmt(alvo) if alvo else ''} | {fmt(alvo - n) if alvo else ''} |")
        else:
            linhas.append(f"| {e} | {fmt(n)} |")
    linhas.append(f"| **total** | **{fmt(c['normas_total'])}** |" + (" | |" if com_alvo else ""))
    linhas += [
        "",
        "## Por UF",
        "",
        f"Estaduais: {c['ufs_estaduais_com_normas']} UFs com normas. Municipais: "
        f"{c['municipios_com_normas']} municípios com normas, agrupados pela UF do código IBGE.",
        "",
        "| UF | Estaduais | Municipais | Alvo |" if com_alvo else "| UF | Estaduais | Municipais |",
        "|---|---:|---:|---:|" if com_alvo else "|---|---:|---:|",
    ]
    ufs = sorted(set(c["normas_por_uf"]["estaduais"]) | set(c["normas_por_uf"]["municipais"]))
    for uf in ufs:
        est = c["normas_por_uf"]["estaduais"].get(uf, 0)
        mun = c["normas_por_uf"]["municipais"].get(uf, 0)
        linhas.append(f"| {uf} | {fmt(est)} | {fmt(mun)} |" + (" |" if com_alvo else ""))
    linhas += [
        "",
        "## Por ano",
        "",
        "Ano tirado da data no nome do arquivo. Arquivos sem data no nome ficam na",
        "última linha; o ano deles não é adivinhado.",
        "",
        "| Ano | Federal | Estaduais | Municipais |",
        "|---|---:|---:|---:|",
    ]
    anos = sorted(
        {a for e in ESFERAS for a in c["normas_por_ano"][e] if a != "sem data no nome"}
    ) + ["sem data no nome"]
    for a in anos:
        cel = [fmt(c["normas_por_ano"][e].get(a, 0)) for e in ESFERAS]
        linhas.append(f"| {a} | " + " | ".join(cel) + " |")
    return "\n".join(linhas) + "\n"


if __name__ == "__main__":
    raiz = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")
    print(json.dumps(contar_acervo(raiz), ensure_ascii=False, indent=2))
