#!/usr/bin/env python3
"""Confere os fixtures ponta a ponta de lint-pl.

Uso: conferir.py <binário-formal> <cache-do-grafo> [diretório-de-saída]
O grafo precisa ter sido materializado previamente; os JSONL esperados foram
produzidos na data-base 2025-12-01.
"""
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
if len(sys.argv) < 3:
    raise SystemExit("uso: conferir.py <binário-formal> <cache-do-grafo> [saída]")
formal = Path(sys.argv[1])
grafo = Path(sys.argv[2])
saida = Path(sys.argv[3]) if len(sys.argv) > 3 else Path.home()/".cache/ci-tmp/leis-formal/fixture-check"
saida.mkdir(parents=True, exist_ok=True)
falhas = []
for pl in sorted(AQUI.glob("pl-*.txt")):
    nome = pl.stem
    jsonl = saida/f"{nome}.jsonl"
    cmd = [str(formal), "lint-pl", str(pl), "--em", "2025-12-01", "--grafo", str(grafo), "--jsonl", str(jsonl)]
    r = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    esperado = pl.with_suffix(".expected.jsonl")
    if r.returncode != 0:
        falhas.append((nome, f"exit {r.returncode}: {r.stderr.strip()}"))
    elif jsonl.read_bytes() != esperado.read_bytes():
        falhas.append((nome, "JSONL diverge do esperado"))
if falhas:
    for nome, erro in falhas:
        print(f"{nome}: {erro}")
    raise SystemExit(1)
print(f"ok: {len(list(AQUI.glob('pl-*.txt')))} fixtures conferidos")
