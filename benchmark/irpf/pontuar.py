#!/usr/bin/env python3
"""Pontuação no formato TaxCalcBench para o benchmark IRPF:
- strict: todas as linhas exatas ao centavo
- lenient: todas as linhas dentro de R$ 5,00
- acerto por linha (strict e lenient)
"""

from __future__ import annotations

import json
import sys
from decimal import Decimal

CAMPOS = [
    "total_rendimentos_tributaveis",
    "completa.total_deducoes",
    "completa.base_calculo",
    "completa.imposto_devido",
    "simplificada.desconto_simplificado",
    "simplificada.base_calculo",
    "simplificada.imposto_devido",
    "imposto_pago",
    "saldo",
    "melhor_opcao",
]


def gold_de_oficial(o: dict) -> dict:
    c, s = o["completa"], o["simplificada"]
    sc = Decimal(c["saldo_pagar"]) - Decimal(c["imposto_restituir"])
    ss = Decimal(s["saldo_pagar"]) - Decimal(s["imposto_restituir"])
    melhor = "simplificada" if ss < sc else ("completa" if sc < ss else "empate")
    return {
        "id": o["id"],
        "total_rendimentos_tributaveis": c["total_rendimentos_tributaveis"],
        "completa.total_deducoes": c["total_deducoes"],
        "completa.base_calculo": c["base_calculo"],
        "completa.imposto_devido": c["imposto_devido"],
        "simplificada.desconto_simplificado": s["desconto_simplificado"],
        "simplificada.base_calculo": s["base_calculo"],
        "simplificada.imposto_devido": s["imposto_devido"],
        "imposto_pago": c["imposto_pago"],
        "saldo": str(min(sc, ss)),
        "melhor_opcao": melhor,
    }


def achatar(r: dict) -> dict:
    out = {}
    for k, v in r.items():
        if isinstance(v, dict):
            for k2, v2 in v.items():
                out[f"{k}.{k2}"] = v2
        else:
            out[k] = v
    return out


def num(x: object) -> Decimal | None:
    try:
        return Decimal(str(x).replace("R$", "").strip())
    except Exception:
        return None


def comparar(g: dict, p: dict) -> dict[str, tuple[bool, bool]]:
    linhas: dict[str, tuple[bool, bool]] = {}
    for k in CAMPOS:
        gv, pv = g.get(k), p.get(k)
        if k == "melhor_opcao":
            ok = pv is not None and (gv == "empate" or str(pv).lower() == gv)
            linhas[k] = (ok, ok)
            continue
        a, b = num(gv), num(pv)
        if a is None or b is None:
            linhas[k] = (False, False)
            continue
        linhas[k] = (a == b.quantize(Decimal("0.01")), abs(a - b) <= 5)
    return linhas


def pontuar(golds: dict[str, dict], preds: dict[str, dict]) -> tuple[dict, dict]:
    tot = {
        "casos": 0,
        "respondidos": 0,
        "strict": 0,
        "lenient": 0,
        "linhas": 0,
        "linhas_ok": 0,
        "linhas_ok_len": 0,
    }
    por_caso: dict[str, dict[str, bool] | None] = {}
    for cid, g in golds.items():
        tot["casos"] += 1
        p = preds.get(cid)
        if p is None:
            tot["linhas"] += len(CAMPOS)
            por_caso[cid] = None
            continue
        tot["respondidos"] += 1
        linhas = comparar(g, p)
        por_caso[cid] = {k: v[0] for k, v in linhas.items()}
        tot["linhas"] += len(linhas)
        tot["linhas_ok"] += sum(v[0] for v in linhas.values())
        tot["linhas_ok_len"] += sum(v[1] for v in linhas.values())
        tot["strict"] += int(all(v[0] for v in linhas.values()))
        tot["lenient"] += int(all(v[1] for v in linhas.values()))
    return tot, por_caso


def carregar_gold(caminho: str) -> dict[str, dict]:
    with open(caminho, encoding="utf-8") as f:
        return {g["id"]: g for g in (gold_de_oficial(json.loads(l)) for l in f if l.strip())}


if __name__ == "__main__":
    golds = carregar_gold(sys.argv[1])
    preds = {}
    with open(sys.argv[2], encoding="utf-8") as f:
        for l in f:
            if l.strip():
                p = json.loads(l)
                preds[p["id"]] = achatar(p)
    tot, por = pontuar(golds, preds)
    print(json.dumps(tot, ensure_ascii=False))
    for cid, v in por.items():
        if v is None or not all(v.values()):
            print(cid, "SEM RESPOSTA" if v is None else [k for k, ok in v.items() if not ok])
