#!/usr/bin/env python3
"""Falha se algum .md do acervo citar caminho relativo `provas/...` inexistente.

O commit b752e2d1d7 apagou quase toda a pasta `provas/`; os snapshots e
manifestos citados no acervo continuam no commit pai. `--reescrever` troca cada
caminho relativo que sumiu da árvore atual pelo permalink desse commit, só se o
caminho existir lá (`git ls-tree`); os que existem nos dois lugares ficam
relativos e os que não existem em nenhum são listados e ficam como estão.
Idempotente: o permalink já escrito não é casado de novo.

Uso (da raiz do repositório):
    conferir_provas.py [RAIZ ...]                # padrão: federal estaduais municipais
    conferir_provas.py --reescrever [RAIZ ...]   # troca caminhos mortos por permalinks
    conferir_provas.py --testar                  # roda os casos embutidos
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

RAIZES_PADRAO = ("federal", "estaduais", "municipais")
COMMIT = "4f5dcea855a1170ee4a1ffac202cadf4e08ad8e6"
PERMALINK = f"https://github.com/Licitei/leis/{{}}/{COMMIT}/"
# Não casa dentro de URL nem de outro nome (`.../provas/`, `?u=provas/`,
# `xprovas/`); o ponto final de frase não entra no caminho. Sem `../` o caminho é
# relativo à raiz; com `../`, à pasta do .md (link Markdown).
CAMINHO = re.compile(r"(?<![\w/.=?&#%:-])((?:\.\./)*)(provas/[\w./-]*[\w/-])")


def arquivos_md(raizes: list[Path]):
    for raiz in raizes:
        if not raiz.is_dir():
            raise SystemExit(f"erro: {raiz} não é diretório")
        for dirpath, _, nomes in os.walk(raiz):
            for nome in sorted(nomes):
                if nome.endswith(".md"):
                    yield Path(dirpath, nome)


def existe(m: re.Match, md: Path, base: Path) -> bool:
    return (md.parent / m[1] / m[2] if m[1] else base / m[2]).exists()


def mortos(md: Path, base: Path) -> list[str]:
    """Caminhos `provas/...` citados em `md` que não existem."""
    return [m[0] for m in CAMINHO.finditer(md.read_text(encoding="utf-8")) if not existe(m, md, base)]


def conferir(raizes: list[Path], base: Path = Path(".")) -> int:
    arquivos = ruins = 0
    for caminho in arquivos_md(raizes):
        arquivos += 1
        achados = mortos(caminho, base)
        if achados:
            ruins += 1
            for p in sorted(set(achados)):
                print(f"{caminho}: caminho inexistente {p}")
    print(f"{arquivos} arquivo(s) .md conferido(s); {ruins} citando provas/ inexistente")
    if arquivos == 0:
        print("erro: nenhum .md encontrado", file=sys.stderr)
        return 2
    return 1 if ruins else 0


def reescrever(raizes: list[Path], no_commit: dict[str, str], base: Path = Path(".")) -> int:
    """`no_commit` mapeia caminho -> "blob" ou "tree" no COMMIT."""
    alterados = 0
    sem_fonte: set[str] = set()

    def troca(m: re.Match) -> str:
        p = m[2]
        if existe(m, caminho, base):
            return m[0]
        tipo = no_commit.get(p.rstrip("/"))
        if tipo is None:
            sem_fonte.add(m[0])
            return m[0]
        return PERMALINK.format(tipo) + p

    for caminho in arquivos_md(raizes):
        texto = caminho.read_text(encoding="utf-8")
        novo = CAMINHO.sub(troca, texto)
        if novo != texto:
            caminho.write_text(novo, encoding="utf-8")
            alterados += 1
    print(f"{alterados} arquivo(s) reescrito(s); {len(sem_fonte)} caminho(s) ausente(s) também em {COMMIT[:10]}")
    for p in sorted(sem_fonte):
        print(f"  sem fonte: {p}")
    return 0


def arvore_do_commit() -> dict[str, str]:
    saida = subprocess.run(
        ["git", "ls-tree", "-r", "-t", COMMIT, "provas"],
        capture_output=True, text=True, check=True,
    ).stdout
    return {linha.split("\t", 1)[1]: linha.split()[1] for linha in saida.splitlines()}


def testar() -> int:
    falhas = 0
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        (base / "provas/vivo").mkdir(parents=True)
        (base / "provas/vivo/a.xz").write_text("")
        acervo = base / "federal"
        acervo.mkdir()
        md = acervo / "x.md"
        md.write_text(
            'manifesto: "provas/morto/m.json"\n'
            "Snapshot: `provas/morto/f.html.xz`. Pasta: `provas/morto/`.\n"
            "Vivo: provas/vivo/a.xz. ![fig](../provas/vivo/a.xz)\n"
            "Sumido: `provas/sumido.pdf`; elipse provas/…/x.\n"
            f"Já: https://github.com/Licitei/leis/blob/{COMMIT}/provas/morto/f.html.xz\n"
            "Query: https://ex.test/?u=provas/morto/m.json ![fundo](../../provas/vivo/a.xz)\n",
            encoding="utf-8",
        )
        casos = {
            "mortos": (sorted(mortos(md, base)),
                       ["../../provas/vivo/a.xz", "provas/morto/", "provas/morto/f.html.xz",
                        "provas/morto/m.json", "provas/sumido.pdf"]),
            "conferir falha": (conferir([acervo], base), 1),
        }
        arvore = {"provas/morto/m.json": "blob", "provas/morto/f.html.xz": "blob", "provas/morto": "tree"}
        reescrever([acervo], arvore, base)
        uma = md.read_text()
        reescrever([acervo], arvore, base)
        casos["idempotente"] = (md.read_text(), uma)
        casos["sobra só os sem fonte"] = (mortos(md, base), ["provas/sumido.pdf", "../../provas/vivo/a.xz"])
        casos["query intacta"] = ("?u=provas/morto/m.json" in uma, True)
        casos["permalink de pasta"] = (f"tree/{COMMIT}/provas/morto/`" in uma, True)
        casos["vivo relativo"] = ("![fig](../provas/vivo/a.xz)" in uma and "Vivo: provas/vivo/a.xz." in uma, True)
        (base / "provas/sumido.pdf").write_text("")
        md.write_text(uma.replace("../../provas", "../provas"), encoding="utf-8")
        casos["conferir passa"] = (conferir([acervo], base), 0)
        for nome, (obtido, esperado) in casos.items():
            if obtido != esperado:
                print(f"FALHOU {nome}: esperado {esperado!r}, obtido {obtido!r}")
                falhas += 1
    print("testes ok" if not falhas else f"{falhas} teste(s) falharam")
    return 1 if falhas else 0


def main(argv: list[str]) -> int:
    if argv == ["--testar"]:
        return testar()
    if argv[:1] == ["--reescrever"]:
        return reescrever([Path(a) for a in (argv[1:] or RAIZES_PADRAO)], arvore_do_commit())
    return conferir([Path(a) for a in (argv or RAIZES_PADRAO)])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
