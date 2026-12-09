#!/usr/bin/env python3
"""Falha se o README do verificador voltar a misturar pilotos com o principal.

Regras:
- o README abre com a seção "O que é checado", antes de qualquer outra `##`;
- toda `tipo` presente no conjunto dourado aparece no README como `tipo`;
- os módulos Lean de piloto só aparecem no README dentro da seção
  final "Experimentos e pilotos", que aponta para EXPERIMENTOS.md;
- EXPERIMENTOS.md começa com o aviso "Experimental";
- todo link relativo de README.md e EXPERIMENTOS.md aponta para arquivo
  existente.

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


def links_quebrados(arquivo: Path) -> list[str]:
    ruins = []
    for alvo in LINK.findall(arquivo.read_text(encoding="utf-8")):
        if re.match(r"[a-z]+:", alvo):
            continue
        if not (arquivo.parent / alvo).exists():
            ruins.append(alvo)
    return ruins


def main(argv: list[str]) -> int:
    base = Path(argv[0]) if argv else Path("scripts/formal")
    readme = (base / "README.md").read_text(encoding="utf-8")
    experimentos = base / "EXPERIMENTOS.md"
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

    for arquivo in (base / "README.md", experimentos):
        if arquivo.is_file():
            for alvo in links_quebrados(arquivo):
                falhas.append(f"{arquivo.name}: link quebrado {alvo}")

    for f in falhas:
        print(f)
    print(f"documentação: {len(falhas)} problema(s)")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
