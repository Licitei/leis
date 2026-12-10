#!/usr/bin/env python3
"""Traduz `nucleo-legal` (Rust) para `NucleoLegal.lean` com Charon e Aeneas.

Uso, a partir da raiz do repositório:

    python3 scripts/formal/lean-aeneas/gerar.py            # regrava o .lean
    python3 scripts/formal/lean-aeneas/gerar.py --conferir # falha se divergir

`charon` e `aeneas` vêm do release do Aeneas cuja revisão está em
`lakefile.toml` (`rev`); o diretório pode ser passado em `AENEAS_DIR` ou os
binários podem estar no `PATH`. O script confere a revisão antes de gerar.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
CRATE = AQUI.parent / "nucleo-legal"
SAIDA = AQUI / "NucleoLegal.lean"
LAKEFILE = AQUI / "lakefile.toml"


def binario(nome: str) -> str:
    base = os.environ.get("AENEAS_DIR")
    if base:
        caminho = Path(base) / nome
        if caminho.is_file():
            return str(caminho)
    achado = shutil.which(nome)
    if not achado:
        sys.exit(f"gerar.py: `{nome}` não encontrado (defina AENEAS_DIR ou PATH)")
    return achado


def revisao_fixada() -> str:
    m = re.search(r'name = "aeneas".*?rev = "([0-9a-f]{40})"', LAKEFILE.read_text(), re.S)
    if not m:
        sys.exit("gerar.py: revisão do Aeneas ausente em lakefile.toml")
    return m.group(1)


def conferir_versao(aeneas: str) -> None:
    rev = revisao_fixada()
    saida = subprocess.run([aeneas, "-version"], capture_output=True, text=True, check=True)
    versao = saida.stdout.strip()
    if not versao.endswith(rev[:7]):
        sys.exit(f"gerar.py: aeneas `{versao}` não corresponde à revisão {rev[:7]} do lakefile")


def rodar(cmd: list[str], **kwargs: object) -> None:
    """Roda `cmd` em silêncio e mostra a saída só se falhar."""
    feito = subprocess.run(cmd, capture_output=True, text=True, check=False, **kwargs)
    if feito.returncode != 0:
        sys.stderr.write(feito.stdout + feito.stderr)
        sys.exit(f"gerar.py: `{Path(cmd[0]).name}` falhou ({feito.returncode})")


def traduzir(destino: Path) -> Path:
    charon, aeneas = binario("charon"), binario("aeneas")
    conferir_versao(aeneas)
    llbc = destino / "nucleo_legal.llbc"
    ambiente = dict(os.environ, CARGO_TARGET_DIR=str(destino / "target"))
    rodar([charon, "cargo", "--preset=aeneas", "--dest-file", str(llbc)], cwd=CRATE, env=ambiente)
    rodar([aeneas, "-backend", "lean", "-dest", str(destino), str(llbc)])
    gerado = destino / "NucleoLegal.lean"
    texto = gerado.read_text()
    if re.search(r"^\s*axiom\b", texto, re.M):
        sys.exit("gerar.py: a tradução contém `axiom` (função da biblioteca padrão sem modelo)")
    return gerado


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--conferir", action="store_true", help="falha se o .lean versionado divergir")
    args = parser.parse_args()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            gerado = traduzir(Path(tmp)).read_text()
    finally:
        (CRATE / "Cargo.lock").unlink(missing_ok=True)
    if args.conferir:
        if not SAIDA.is_file() or SAIDA.read_text() != gerado:
            print(f"gerar.py: {SAIDA.name} difere da tradução de nucleo-legal; rode gerar.py", file=sys.stderr)
            return 1
        print(f"gerar.py: {SAIDA.name} confere com nucleo-legal")
        return 0
    SAIDA.write_text(gerado)
    print(f"gerar.py: {SAIDA.name} regravado")
    return 0


if __name__ == "__main__":
    sys.exit(main())
