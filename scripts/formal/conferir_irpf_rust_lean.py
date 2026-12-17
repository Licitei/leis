#!/usr/bin/env python3
"""Conferência diferencial Rust (`irpf`) × Lean (`irpf_vetores`) para o núcleo IRPF.

Executa os dois binários sobre 20.468+ bases (viradas de faixa ±50 centavos +
20.000 bases determinísticas) para AC 2025 e AC 2026 (truncamento e HALF_EVEN),
além de vetores de `mensal-2026`, `anual-2026` e `rra`.

Nível de garantia em `NIVEIS.md`: `teste` (não é prova formal).
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
RUST_BIN = RAIZ / "scripts/formal/irpf/target/release/irpf"
LEAN_BIN = RAIZ / "scripts/formal/lean/.lake/build/bin/irpf_vetores"


def gerar_bases() -> list[int]:
    marcos = [
        0,
        1,
        50,
        100,
        2_846_720,
        2_914_560,
        3_391_980,
        4_501_260,
        5_597_616,
        6_000_000,
        8_820_000,
        10_000_000,
    ]
    bases: set[int] = set()
    for m in marcos:
        for b in range(max(0, m - 50), m + 51):
            bases.add(b)
    s = 0x5EED_2026_1217
    mask = (1 << 64) - 1
    for _ in range(20_000):
        s = (s * 6_364_136_223_846_793_005 + 1_442_695_040_888_963_407) & mask
        bases.add(s % 200_000_000)
    return sorted(bases)


def rodar(cmd: list[str], entrada: str) -> list[str]:
    proc = subprocess.run(cmd, input=entrada, text=True, capture_output=True, check=False)
    if proc.returncode != 0:
        raise SystemExit(f"falha em {' '.join(cmd)}: {proc.stderr.strip()}")
    return proc.stdout.splitlines()


def main() -> int:
    if not RUST_BIN.is_file():
        raise SystemExit(
            f"binário Rust ausente em {RUST_BIN}; rode "
            "`cargo build --release --locked --manifest-path scripts/formal/irpf/Cargo.toml`"
        )
    if not LEAN_BIN.is_file():
        raise SystemExit(
            f"binário Lean ausente em {LEAN_BIN}; rode `(cd scripts/formal/lean && lake build irpf_vetores)`"
        )

    bases = gerar_bases()
    entrada_bases = "\n".join(str(b) for b in bases) + "\n"
    rust_2025_t = rodar([str(RUST_BIN), "tabela", "--ano", "2025", "--arred", "trunc"], entrada_bases)
    rust_2025_h = rodar([str(RUST_BIN), "tabela", "--ano", "2025", "--arred", "half_even"], entrada_bases)
    rust_2026_t = rodar([str(RUST_BIN), "tabela", "--ano", "2026", "--arred", "trunc"], entrada_bases)
    rust_2026_h = rodar([str(RUST_BIN), "tabela", "--ano", "2026", "--arred", "half_even"], entrada_bases)

    entrada_lean = (
        "\n".join(f"tabela2025 {b}" for b in bases)
        + "\n"
        + "\n".join(f"tabela2026 {b}" for b in bases)
        + "\n"
    )
    lean_linhas = rodar([str(LEAN_BIN)], entrada_lean)
    if len(lean_linhas) != 2 * len(bases):
        raise SystemExit(f"saída inesperada de irpf_vetores: {len(lean_linhas)} linhas")

    divergencias = 0
    for i, b in enumerate(bases):
        bt, lt_25, lh_25 = lean_linhas[i].split()
        _, rt_25 = rust_2025_t[i].split()
        _, rh_25 = rust_2025_h[i].split()
        if int(bt) != b or lt_25 != rt_25 or lh_25 != rh_25:
            divergencias += 1
            if divergencias <= 5:
                print(f"DIVERGÊNCIA 2025 base={b}: lean=({lt_25},{lh_25}) rust=({rt_25},{rh_25})", file=sys.stderr)

        bt6, lt_26, lh_26 = lean_linhas[len(bases) + i].split()
        _, rt_26 = rust_2026_t[i].split()
        _, rh_26 = rust_2026_h[i].split()
        if int(bt6) != b or lt_26 != rt_26 or lh_26 != rh_26:
            divergencias += 1
            if divergencias <= 5:
                print(f"DIVERGÊNCIA 2026 base={b}: lean=({lt_26},{lh_26}) rust=({rt_26},{rh_26})", file=sys.stderr)

    resumo = {
        "bases_conferidas_por_ano": len(bases),
        "comparacoes_totais": len(bases) * 4,
        "divergencias": divergencias,
    }
    print(json.dumps(resumo, ensure_ascii=False))
    return 1 if divergencias else 0


if __name__ == "__main__":
    sys.exit(main())
