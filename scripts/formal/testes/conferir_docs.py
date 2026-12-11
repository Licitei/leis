#!/usr/bin/env python3
"""Falha se a documentação do verificador misturar pilotos ou omitir o nível alegado.

Regras:
- scripts/formal/README.md abre com "O que é checado", antes de qualquer outro `##`;
- todo `tipo` presente no conjunto dourado aparece em scripts/formal/README.md como `tipo`;
- os módulos Lean de piloto só aparecem em scripts/formal/README.md dentro da
  seção final "Experimentos e pilotos", que aponta para EXPERIMENTOS.md;
- EXPERIMENTOS.md começa com o aviso "Experimental";
- todo link relativo de README.md, README.en.md, scripts/formal/README.md e
  EXPERIMENTOS.md aponta para arquivo existente;
- zero menção a Z3 em README.md, README.en.md, scripts/formal/README.md,
  scripts/formal/EXPERIMENTOS.md, ERROS.md e COBERTURA.md;
- README.md tem seção "Nível alegado" e README.en.md tem seção
  "Claimed level of assurance" (ou "What is proved vs. checked"), ambas com
  tabela das camadas provadas por máquina (Lean 4, Aeneas, Kani, cvc5) e
  declaração explícita do que não é prova formal.

Uso: conferir_docs.py [DIRETÓRIO-DO-VERIFICADOR]   # padrão: scripts/formal
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

SECAO_EXPERIMENTOS = "## Experimentos e pilotos"
TERMOS_DE_PILOTO = [
    "Constituicao.lean",
    "Nucleo.lean",
    "Licitacoes.lean",
    "DispensaMEEPP",
    "Parametros14133",
    "ReformaTributaria",
    "CenariosReforma",
    "PatchPL",
    "Auditoria de substância",
]
LINK = re.compile(r"\]\(([^)#\s]+)(?:#[^)]*)?\)")
Z3_PROIBIDO = re.compile(r"\bz3\b", re.IGNORECASE)
TABELA_MD = re.compile(r"^\|(?:\s*:?-+:?\s*\|)+", re.M)
CAMADAS_PROVADAS = ("Lean 4", "Aeneas", "Kani", "cvc5")


def links_quebrados(arquivo: Path) -> list[str]:
    ruins = []
    for alvo in LINK.findall(arquivo.read_text(encoding="utf-8")):
        if re.match(r"[a-z]+:", alvo):
            continue
        if not (arquivo.parent / alvo).exists():
            ruins.append(alvo)
    return ruins


def extrair_secao(texto: str, cabecalho_re: str) -> str | None:
    m = re.search(cabecalho_re, texto, flags=re.M)
    if not m:
        return None
    resto = texto[m.end() :]
    prox = re.search(r"^## ", resto, flags=re.M)
    return resto[: prox.start()] if prox else resto


def conferir_nivel_alegado(
    arquivo: Path,
    cabecalho_re: str,
    nome_secao: str,
    nao_prova_re: str,
) -> list[str]:
    if not arquivo.is_file():
        return [f"{arquivo.name}: arquivo ausente"]
    texto = arquivo.read_text(encoding="utf-8")
    secao = extrair_secao(texto, cabecalho_re)
    if secao is None:
        return [f"{arquivo.name}: falta a seção '{nome_secao}'"]
    erros: list[str] = []
    if not TABELA_MD.search(secao):
        erros.append(f"{arquivo.name}: '{nome_secao}' precisa de tabela Markdown")
    for camada in CAMADAS_PROVADAS:
        if camada not in secao:
            erros.append(f"{arquivo.name}: '{nome_secao}' não menciona a camada '{camada}'")
    if not re.search(nao_prova_re, secao, flags=re.IGNORECASE):
        erros.append(f"{arquivo.name}: '{nome_secao}' não explicita o que não é prova formal")
    if not re.search(r"\b(?:regex|regular expressions)\b", secao, flags=re.IGNORECASE) or not re.search(
        r"\bparser\b", secao, flags=re.IGNORECASE
    ):
        erros.append(f"{arquivo.name}: '{nome_secao}' deve explicitar regex/parser para o não provado")
    return erros


def main(argv: list[str]) -> int:
    base = Path(argv[0]) if argv else Path("scripts/formal")
    raiz = base.resolve().parents[1]
    readme = (base / "README.md").read_text(encoding="utf-8")
    experimentos = base / "EXPERIMENTOS.md"
    readme_raiz = raiz / "README.md"
    readme_en = raiz / "README.en.md"
    erros_md = raiz / "ERROS.md"
    cobertura_md = raiz / "COBERTURA.md"
    falhas: list[str] = []

    secoes = re.findall(r"^## (.+)$", readme, flags=re.M)
    if not secoes or not secoes[0].startswith("O que é checado"):
        falhas.append(f"README: a primeira seção deve ser 'O que é checado', é {secoes[:1]}")

    tipos = {
        json.loads(l)["tipo"]
        for l in (base / "avaliacao/verificados.jsonl").read_text(encoding="utf-8").splitlines()
        if l.strip()
    }
    for tipo in sorted(tipos):
        if f"`{tipo}`" not in readme:
            falhas.append(f"README: o tipo de achado `{tipo}` do dourado não aparece")

    if readme.count(SECAO_EXPERIMENTOS) != 1:
        falhas.append(f"README: precisa de exatamente uma seção '{SECAO_EXPERIMENTOS}'")
        principal = readme
    else:
        principal, final = readme.split(SECAO_EXPERIMENTOS)
        if re.search(r"^## ", final, flags=re.M):
            falhas.append(f"README: '{SECAO_EXPERIMENTOS}' deve ser a última seção")
        if "EXPERIMENTOS.md" not in final:
            falhas.append("README: a seção de experimentos deve apontar para EXPERIMENTOS.md")
    for termo in TERMOS_DE_PILOTO:
        for n, linha in enumerate(principal.splitlines(), 1):
            if termo in linha:
                falhas.append(f"README:{n}: '{termo}' fora da seção de experimentos")

    if not experimentos.is_file():
        falhas.append("EXPERIMENTOS.md ausente")
    else:
        cabeca = "\n".join(experimentos.read_text(encoding="utf-8").splitlines()[:8])
        if "**Experimental.**" not in cabeca:
            falhas.append("EXPERIMENTOS.md: falta o aviso **Experimental.** no topo")

    docs_sem_z3 = [
        readme_raiz,
        readme_en,
        base / "README.md",
        experimentos,
        erros_md,
        cobertura_md,
    ]
    for arquivo in docs_sem_z3:
        if not arquivo.is_file():
            falhas.append(f"{arquivo}: arquivo ausente para checagem anti-Z3")
            continue
        for n, linha in enumerate(arquivo.read_text(encoding="utf-8").splitlines(), 1):
            if Z3_PROIBIDO.search(linha):
                rel = arquivo.relative_to(raiz) if arquivo.is_relative_to(raiz) else arquivo
                falhas.append(f"{rel}:{n}: menção proibida a Z3")

    falhas.extend(
        conferir_nivel_alegado(
            readme_raiz,
            r"^## Nível alegado\s*$",
            "Nível alegado",
            r"não\s+(?:é|tem)\s+prova\s+formal",
        )
    )
    falhas.extend(
        conferir_nivel_alegado(
            readme_en,
            r"^## (?:Claimed level of assurance|What is proved vs\. checked)\s*$",
            "Claimed level of assurance",
            r"not\s+(?:a\s+)?formal\s+proof",
        )
    )

    for arquivo in (readme_raiz, readme_en, base / "README.md", experimentos):
        if arquivo.is_file():
            for alvo in links_quebrados(arquivo):
                falhas.append(f"{arquivo.name}: link quebrado {alvo}")

    for f in falhas:
        print(f)
    print(f"documentação: {len(falhas)} problema(s)")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
