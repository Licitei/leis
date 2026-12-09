#!/usr/bin/env python3
"""Falha se uma transcrição manual registrada aqui sumir do acervo.

Algumas peças do acervo vêm de páginas sem camada de texto e foram
transcritas por leitura visual. Uma nova extração automática da mesma fonte
pode trazer de volta o lixo que havia no lugar delas. Esta checagem exige
que cada arquivo listado contenha os marcadores da transcrição e não contenha
caractere de controle.

Uso:
    conferir_transcricoes.py [RAIZ]   # padrão: diretório atual
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

TRANSCRICOES: dict[str, list[str]] = {
    # Páginas 255 a 257 da fonte (PDF da ALEAP), sem camada de texto.
    "estaduais/AP/br-ap-constituicao-1991.md": [
        "transcrito por leitura visual",
        "EMENDA CONSTITUCIONAL Nº 0065, DE 30 DE AGOSTO DE 2022",
        "Altera a redação dos artigos 5º-E e 288, da Constituição Estadual",
        "§ 1º O orçamento do Estado alocará para cada Secretaria Estadual",
        "Art. 288. A lei disciplinará as formas de apoio à manutenção",
        "Edição nº 1399",
        "EMENDA CONSTITUCIONAL Nº 0066, DE 20 DE DEZEMBRO DE 2022",
        "Art. 68. Os Quadros de Oficiais da Polícia Militar do Amapá",
        "Quadro Especial de Oficiais (QEO)",
        "§ 2º Não poderá haver distinção de idade para o ingresso",
        "Edição nº 1455",
    ],
}

CONTROLE = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")


def main(argv: list[str]) -> int:
    raiz = Path(argv[0]) if argv else Path(".")
    falhas = 0
    for rel, marcadores in TRANSCRICOES.items():
        caminho = raiz / rel
        if not caminho.is_file():
            print(f"{rel}: arquivo ausente")
            falhas += 1
            continue
        texto = caminho.read_text(encoding="utf-8")
        for marcador in marcadores:
            if marcador not in texto:
                print(f"{rel}: falta o trecho transcrito {marcador!r}")
                falhas += 1
        if CONTROLE.search(texto):
            print(f"{rel}: caractere de controle no texto")
            falhas += 1
    total = sum(len(m) for m in TRANSCRICOES.values())
    print(f"{len(TRANSCRICOES)} arquivo(s), {total} marcador(es); {falhas} falha(s)")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
