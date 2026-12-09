#!/usr/bin/env python3
"""Falha se algum .md do acervo tiver caractere de controle fora de \\t, \\n e \\r.

Pega form feed (0x0C) deixado pelo pdftotext entre páginas e lixo de extração
de PDFs com fontes sem mapa Unicode (0x0E, 0x10, 0x14, 0x1B...), que costumam
aparecer juntos. Os bytes de 0x00 a 0x1F e 0x7F nunca fazem parte de uma
sequência UTF-8 multibyte, então a busca é feita direto nos bytes.

Uso:
    conferir_caracteres.py [RAIZ ...]   # padrão: federal estaduais municipais
    conferir_caracteres.py --testar     # roda os casos embutidos
"""

from __future__ import annotations

import os
import re
import sys
import tempfile
from pathlib import Path

RAIZES_PADRAO = ("federal", "estaduais", "municipais")
CONTROLE = re.compile(rb"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
MAX_POR_ARQUIVO = 5


def conferir_arquivo(caminho: Path) -> list[tuple[int, int, int]]:
    """Devolve (linha, coluna, byte) de cada caractere de controle proibido."""
    dados = caminho.read_bytes()
    achados = []
    for m in CONTROLE.finditer(dados):
        inicio_linha = dados.rfind(b"\n", 0, m.start()) + 1
        linha = dados.count(b"\n", 0, m.start()) + 1
        coluna = len(dados[inicio_linha : m.start()].decode("utf-8", "replace")) + 1
        achados.append((linha, coluna, dados[m.start()]))
    return achados


def conferir(raizes: list[Path]) -> int:
    arquivos = 0
    ruins = 0
    for raiz in raizes:
        if not raiz.is_dir():
            print(f"erro: {raiz} não é diretório", file=sys.stderr)
            return 2
        for dirpath, _, nomes in os.walk(raiz):
            for nome in nomes:
                if not nome.endswith(".md"):
                    continue
                arquivos += 1
                caminho = Path(dirpath, nome)
                if not CONTROLE.search(caminho.read_bytes()):
                    continue
                ruins += 1
                achados = conferir_arquivo(caminho)
                print(f"{caminho}: {len(achados)} caractere(s) de controle")
                for linha, coluna, byte in achados[:MAX_POR_ARQUIVO]:
                    print(f"  {caminho}:{linha}:{coluna}: 0x{byte:02X}")
                    if os.environ.get("GITHUB_ACTIONS"):
                        print(
                            f"::error file={caminho},line={linha},col={coluna}::"
                            f"caractere de controle 0x{byte:02X}"
                        )
    print(f"{arquivos} arquivo(s) .md conferido(s); {ruins} com caractere de controle")
    if arquivos == 0:
        print("erro: nenhum .md encontrado", file=sys.stderr)
        return 2
    return 1 if ruins else 0


def testar() -> int:
    casos = {
        "limpo.md": ("Art. 1º Texto.\r\n\tInciso.\n", 0),
        "ff.md": ("ARACAJU\n1990\x0c2\nLEI ORGÂNICA\n", 1),
        "lixo.md": ('&Y%"\x0fZ![\\ ]\x10^Y!\n', 2),
        "del.md": ("1 \x7f REMETENTE\n", 1),
        "acentos.md": ("Constituição — “aspas” ☐ ç\n", 0),
    }
    falhas = 0
    with tempfile.TemporaryDirectory() as tmp:
        raiz = Path(tmp)
        for nome, (texto, esperado) in casos.items():
            (raiz / nome).write_text(texto, encoding="utf-8")
            obtido = len(conferir_arquivo(raiz / nome))
            if obtido != esperado:
                print(f"FALHOU {nome}: esperado {esperado}, obtido {obtido}")
                falhas += 1
        if conferir([raiz]) != 1:
            print("FALHOU: conferir() deveria falhar com arquivos ruins")
            falhas += 1
        for nome in ("ff.md", "lixo.md", "del.md"):
            (raiz / nome).unlink()
        if conferir([raiz]) != 0:
            print("FALHOU: conferir() deveria passar só com arquivos limpos")
            falhas += 1
    print("testes ok" if not falhas else f"{falhas} teste(s) falharam")
    return 1 if falhas else 0


def main(argv: list[str]) -> int:
    if argv == ["--testar"]:
        return testar()
    return conferir([Path(a) for a in (argv or RAIZES_PADRAO)])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
