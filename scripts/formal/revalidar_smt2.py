#!/usr/bin/env python3
"""Revalida os certificados SMT-LIB 2 emitidos pelo scanner formal.

Cada achado com campo `smt2` traz a fórmula e um comentário `; esperado: sat`
ou `; esperado: unsat`. Este script alimenta cada certificado a um solver
independente (por padrão, cvc5) e exige que o resultado coincida. Para achados
de lacuna/sobreposição, a fórmula já inclui a testemunha (`x = ...`), portanto
`sat` confirma que ela satisfaz a condição declarada.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any

ESPERADO_POR_TIPO = {
    "condicao-impossivel": "unsat",
    "faixas-lacuna": "sat",
    "faixas-lacuna-fronteira": "sat",
    "faixas-sobreposicao": "sat",
    "faixas-sobreposicao-fronteira": "sat",
}
RESULTADOS = {"sat", "unsat", "unknown"}


def esperado_no_certificado(smt2: str) -> str | None:
    for linha in smt2.splitlines():
        texto = linha.strip()
        if texto.startswith(";") and "esperado:" in texto:
            valor = texto.split("esperado:", 1)[1].strip().lower()
            if valor in {"sat", "unsat"}:
                return valor
    return None


def carregar_certificados(caminho: Path) -> tuple[list[dict[str, Any]], int, list[str]]:
    achados: list[dict[str, Any]] = []
    erros: list[str] = []
    sem_smt2 = 0
    with caminho.open("r", encoding="utf-8") as f:
        for numero, linha in enumerate(f, 1):
            if not linha.strip():
                continue
            try:
                achado = json.loads(linha)
            except json.JSONDecodeError as e:
                erros.append(f"{caminho}:{numero}: JSON inválido: {e}")
                continue
            if not isinstance(achado, dict):
                erros.append(f"{caminho}:{numero}: registro não é um objeto JSON")
                continue
            if "smt2" not in achado:
                sem_smt2 += 1
                continue
            if not isinstance(achado.get("smt2"), str):
                erros.append(f"{caminho}:{numero}: campo smt2 não é string")
                continue
            achado["_linha_jsonl"] = numero
            achados.append(achado)
    return achados, sem_smt2, erros


def validar_forma(achado: dict[str, Any]) -> str | None:
    tipo = achado.get("tipo")
    smt2 = achado["smt2"]
    esperado = esperado_no_certificado(smt2)
    if tipo not in ESPERADO_POR_TIPO:
        return f"tipo sem semântica de certificado conhecida: {tipo!r}"
    if esperado is None:
        return "certificado sem comentário `; esperado: sat|unsat` válido"
    if esperado != ESPERADO_POR_TIPO[tipo]:
        return f"tipo {tipo} exige {ESPERADO_POR_TIPO[tipo]}, mas o certificado declara {esperado}"
    if "(check-sat)" not in smt2:
        return "certificado sem `(check-sat)`"
    return None


def rodar_solver(solver: str, smt2: str, timeout: float) -> tuple[str | None, str]:
    comando = [solver, "--lang", "smt2"]
    try:
        p = subprocess.run(
            comando,
            input=smt2 if smt2.endswith("\n") else smt2 + "\n",
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError:
        return None, f"solver não encontrado: {solver}"
    except subprocess.TimeoutExpired:
        return None, f"timeout de {timeout:g}s"
    saida = p.stdout.strip().splitlines()
    resultado = saida[0].strip().lower() if saida else ""
    if p.returncode != 0:
        detalhe = (p.stderr or p.stdout).strip().replace("\n", " ")
        return None, f"exit {p.returncode}: {detalhe[:240]}"
    if resultado not in RESULTADOS:
        detalhe = (p.stdout + "\n" + p.stderr).strip().replace("\n", " ")
        return None, f"saída inesperada do solver: {detalhe[:240]}"
    return resultado, ""


def resumo_achado(achado: dict[str, Any]) -> str:
    return (
        f"linha_jsonl={achado.get('_linha_jsonl')} tipo={achado.get('tipo')} "
        f"path={achado.get('path')} trecho={str(achado.get('trecho', ''))[:140]}"
    )


def main() -> int:
    ap = argparse.ArgumentParser(description="revalida certificados SMT-LIB 2 com um solver independente")
    ap.add_argument("achados", type=Path, help="JSONL produzido pelo scanner formal")
    ap.add_argument("--solver", default="cvc5", help="executável do solver independente (padrão: cvc5)")
    ap.add_argument("--timeout", type=float, default=10.0, help="timeout por certificado em segundos")
    args = ap.parse_args()

    achados, sem_smt2, erros = carregar_certificados(args.achados)
    for e in erros:
        print(f"erro de leitura: {e}", file=sys.stderr)

    # Certificados idênticos são resolvidos uma vez; as ocorrências continuam
    # contadas no total, porque cada uma é uma afirmação independente do scan.
    unicos: dict[tuple[str, str], dict[str, Any]] = {}
    repetidos = 0
    invalidos: list[tuple[dict[str, Any], str]] = []
    for achado in achados:
        if problema := validar_forma(achado):
            invalidos.append((achado, problema))
            continue
        chave = (achado.get("tipo"), achado["smt2"])
        if chave in unicos:
            repetidos += 1
        else:
            unicos[chave] = achado

    por_resultado: Counter[str] = Counter()
    divergentes: list[tuple[dict[str, Any], str, str]] = []
    falhas_solver: list[tuple[dict[str, Any], str]] = []

    for (tipo, smt2), achado in unicos.items():
        esperado = ESPERADO_POR_TIPO[tipo]
        obtido, erro = rodar_solver(args.solver, smt2, args.timeout)
        if obtido is None:
            falhas_solver.append((achado, erro))
        elif obtido != esperado:
            divergentes.append((achado, esperado, obtido))
            por_resultado[obtido] += 1
        else:
            por_resultado[obtido] += 1

    total = len(achados)
    ok = len(unicos) - len(divergentes) - len(falhas_solver)
    print("Revalidação dos certificados SMT-LIB")
    print(f"achados com certificado: {total} ({len(unicos)} únicos; {repetidos} repetições)")
    print(f"concordam: {ok}; divergem: {len(divergentes)}; inválidos: {len(invalidos)}; falhas do solver: {len(falhas_solver)}")
    print(f"achados sem smt2 ignorados: {sem_smt2}")
    if por_resultado:
        print("resultados dos únicos executados: " + ", ".join(f"{k}={v}" for k, v in sorted(por_resultado.items())))

    for rotulo, itens in (
        ("inválido", [(a, p) for a, p in invalidos]),
        ("divergente", [(a, f"esperado={e} obtido={o}") for a, e, o in divergentes]),
        ("falha do solver", [(a, e) for a, e in falhas_solver]),
    ):
        if itens:
            print(f"\n{rotulo}s:")
            for achado, detalhe in itens:
                print(f"  - {resumo_achado(achado)} :: {detalhe}")

    if erros or invalidos or divergentes or falhas_solver:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
