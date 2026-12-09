#!/usr/bin/env python3
"""Status de vigência das normas com erro confirmado, pelo grafo do verificador.

Para cada norma distinta dos registros `confirmado` do dourado, pergunta ao
grafo de vigência (`formal texto --em DATA <norma>`) se há texto vigente na
data. O grafo cobre só as normas-piloto; para as demais o status fica
ausente, sem tentar adivinhar.

- "vigente": o grafo devolve ao menos um dispositivo vigente na data;
- "revogada": a norma está no grafo e não tem dispositivo vigente na data.

Uso:
    status_normas.py <binário-formal> <dir-do-grafo> [--em AAAA-MM-DD]

Grava results/status-normas.json, lido por exportar_erros.py.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
DOURADO = RAIZ / "scripts/formal/avaliacao/verificados.jsonl"
SAIDA = RAIZ / "results/status-normas.json"
DISPOSITIVO = re.compile(r"^(Art\.|§|Parágrafo|[IVXLC]+ [-–—]|[a-z]\))", re.M)


def status(binario: str, grafo: str, norma_id: str, em: str) -> str | None:
    p = subprocess.run(
        [binario, "texto", "--em", em, norma_id, "--raiz", str(RAIZ), "--grafo", grafo],
        capture_output=True, text=True, timeout=600,
    )
    saida = p.stdout + p.stderr
    if "fora do grafo" in saida or p.returncode != 0:
        return None
    # O grafo pode resolver o id para outra norma; só aceita a resposta
    # quando o cabeçalho é a própria norma consultada.
    if not p.stdout.startswith(f"# {norma_id} "):
        return None
    return "vigente" if DISPOSITIVO.search(p.stdout) else "revogada"


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    binario, grafo = argv[0], argv[1]
    em = argv[argv.index("--em") + 1] if "--em" in argv else None
    if em is None:
        print("informe --em AAAA-MM-DD (a data entra no arquivo gerado)")
        return 2
    registros = [json.loads(l) for l in DOURADO.read_text(encoding="utf-8").splitlines() if l.strip()]
    normas = sorted({r["norma_arquivo"] for r in registros if r["veredito"] == "confirmado"})
    resultado: dict[str, str] = {}
    for caminho in normas:
        s = status(binario, grafo, Path(caminho).stem, em)
        if s:
            resultado[caminho] = s
    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    SAIDA.write_text(
        json.dumps(
            {
                "data": em,
                "fonte": "grafo de vigência do verificador (formal texto), normas-piloto",
                "normas_consultadas": len(normas),
                "normas_no_grafo": len(resultado),
                "normas": resultado,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"{len(resultado)} de {len(normas)} normas com status no grafo")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
