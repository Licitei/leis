#!/usr/bin/env python3
"""Executa `lake exe --quiet cenarios` e confere saída contra results/cenarios-reforma.json.

Nenhuma alíquota ou regra legal é reimplementada aqui: o executável em Lean
(`Formal.CenariosReforma`) é a única fonte de cálculo, e os spans das `Fonte`s
contra `federal/` são conferidos por `scripts/formal/verificar_ponte_lean.py`.
"""

from __future__ import annotations

import difflib
import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
LEAN_DIR = REPO / "scripts/formal/lean"
JSON_VERSIONADO = REPO / "results/cenarios-reforma.json"
CMD_REGENERAR = "(cd scripts/formal/lean && lake exe --quiet cenarios) > results/cenarios-reforma.json"


def localizar_lake() -> str:
    encontrado = shutil.which("lake")
    if encontrado:
        return encontrado
    elan_lake = Path.home() / ".elan/bin/lake"
    if elan_lake.is_file():
        return str(elan_lake)
    raise AssertionError("executável `lake` não encontrado no PATH nem em ~/.elan/bin/lake")


def executar_cenarios_lean() -> str:
    lake = localizar_lake()
    env = os.environ.copy()
    elan_bin = str(Path.home() / ".elan/bin")
    if elan_bin not in env.get("PATH", "").split(os.pathsep):
        env["PATH"] = f"{elan_bin}{os.pathsep}{env.get('PATH', '')}"
    proc = subprocess.run(
        [lake, "exe", "--quiet", "cenarios"],
        cwd=LEAN_DIR,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise AssertionError(
            f"erro ao executar `lake exe --quiet cenarios` (código {proc.returncode}):\n{proc.stderr}"
        )
    return proc.stdout


def conferir_cenarios() -> int:
    if not JSON_VERSIONADO.is_file():
        raise AssertionError(f"arquivo versionado ausente: {JSON_VERSIONADO.relative_to(REPO)}")

    esperado_texto = JSON_VERSIONADO.read_text(encoding="utf-8")
    atual_texto = executar_cenarios_lean()

    try:
        esperado = json.loads(esperado_texto)
    except json.JSONDecodeError as exc:
        raise AssertionError(f"JSON versionado inválido: {exc}") from exc

    try:
        atual = json.loads(atual_texto)
    except json.JSONDecodeError as exc:
        raise AssertionError(f"saída de `lake exe --quiet cenarios` não é JSON válido: {exc}") from exc

    if atual_texto != esperado_texto or atual != esperado:
        diff = "".join(
            difflib.unified_diff(
                esperado_texto.splitlines(keepends=True),
                atual_texto.splitlines(keepends=True),
                fromfile=str(JSON_VERSIONADO.relative_to(REPO)),
                tofile="lake exe --quiet cenarios",
                n=2,
            )
        )
        raise AssertionError(
            "saída de `lake exe --quiet cenarios` divergiu de results/cenarios-reforma.json "
            f"(regenere com: {CMD_REGENERAR}):\n" + diff[:4000]
        )

    return len(atual.get("cenarios", []))


class TestCenariosReforma(unittest.TestCase):
    def test_cenarios_batem_byte_a_byte(self) -> None:
        self.assertGreater(conferir_cenarios(), 0)


def main() -> int:
    try:
        n = conferir_cenarios()
    except AssertionError as exc:
        raise SystemExit(f"erro: {exc}") from exc
    print(
        f"cenários Lean ok: {n} cenários conferidos byte a byte contra "
        f"{JSON_VERSIONADO.relative_to(REPO)}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
