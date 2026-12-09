#!/usr/bin/env python3
"""Teste de mutação do verificador.

Parte de uma norma limpa (fixture), confere que a varredura não acusa nada
dos tipos testados nela e, para cada mutação de mutacoes.json, injeta um
erro conhecido e exige que a varredura emita o tipo esperado com o trecho
mutado. Falha se o verificador deixar passar alguma mutação ou acusar a
norma limpa.

Uso: conferir.py <binário-formal> [diretório-de-trabalho]
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
NORMA = AQUI / "br-federal-lei-2020-03-10-99001.md"


def varrer(binario: str, texto: str, trabalho: Path) -> list[dict]:
    if trabalho.exists():
        shutil.rmtree(trabalho)
    (trabalho / "federal").mkdir(parents=True)
    (trabalho / "federal" / NORMA.name).write_text(texto, encoding="utf-8")
    saida = trabalho / "achados.jsonl"
    p = subprocess.run(
        [binario, str(saida), "federal"], cwd=trabalho, capture_output=True, text=True, timeout=300
    )
    if p.returncode != 0:
        raise RuntimeError(f"varredura falhou ({p.returncode}): {p.stderr[-2000:]}")
    return [json.loads(l) for l in saida.read_text(encoding="utf-8").splitlines() if l.strip()]


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 2
    binario = str(Path(argv[0]).resolve())
    base = Path(argv[1]) if len(argv) > 1 else Path(tempfile.mkdtemp(prefix="formal-mutacao-"))
    limpa = NORMA.read_text(encoding="utf-8")
    mutacoes = json.loads((AQUI / "mutacoes.json").read_text(encoding="utf-8"))
    tipos = {m["tipo"] for m in mutacoes}
    falhas = 0
    try:
        achados = varrer(binario, limpa, base / "limpa")
        ruido = [a for a in achados if a["tipo"] in tipos]
        if ruido:
            falhas += 1
            print(f"FALHOU norma limpa: {len(ruido)} achado(s) dos tipos testados")
            for a in ruido:
                print(f"  {a['tipo']}: {a.get('trecho')!r}")
        else:
            print("ok norma limpa: nenhum achado dos tipos testados")
        for i, m in enumerate(mutacoes):
            if limpa.count(m["de"]) != 1:
                falhas += 1
                print(f"FALHOU {m['nome']}: o trecho de origem não aparece exatamente uma vez")
                continue
            mutada = limpa.replace(m["de"], m["para"])
            achados = varrer(binario, mutada, base / f"m{i}")
            pegos = [
                a for a in achados
                if a["tipo"] == m["tipo"] and m["trecho_contem"] in (a.get("trecho") or "")
            ]
            if pegos:
                print(f"ok {m['nome']}: {m['tipo']} ({pegos[0].get('confianca')}) {pegos[0].get('trecho')!r}")
            else:
                falhas += 1
                print(f"FALHOU {m['nome']}: esperado {m['tipo']}, obtido {[a['tipo'] for a in achados]}")
    finally:
        if len(argv) < 2:
            shutil.rmtree(base, ignore_errors=True)
    print(f"mutações: {len(mutacoes)}; falhas: {falhas}")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
