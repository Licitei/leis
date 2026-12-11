#!/usr/bin/env python3
"""Amostra viva de precisão: sorteia, com semente determinística, achados
fora do conjunto dourado, nos estratos `alta` e `media`, para conferência
manual na fonte oficial.

Uso:
    python3 scripts/formal/avaliacao/amostra_precisao_viva.py achados.jsonl
    python3 scripts/formal/avaliacao/amostra_precisao_viva.py achados.jsonl --computar

Sem `--computar`, emite `results/precisao-viva-amostra.json` com até 30 casos
por tipo e por estrato de confiança (`alta` e `media`; a precisão em `alta`
já é medida pelo próprio dourado, mas o estrato sai para cobrir o que escapar
dele) — semente fixa 20261210, universo = achados do estrato cujo par
(tipo, path, trecho) não está no dourado, porque os do dourado já têm veredito
manual. Cada caso recebe id estável `tipo:{conf}-amostra-N`. Com `--computar`, lê os vereditos preenchidos em
`results/precisao-viva-vereditos.jsonl` e emite `results/precisao-viva.json`
com a taxa de precisão por tipo — tudo gerado, nada escrito à mão.

Cada caso sorteado é identificado por (tipo, path, trecho, linha, contexto).
O verificador humano registra em
`results/precisao-viva-vereditos.jsonl` uma linha por caso com `veredito`
(`confirmado`, `falso-positivo`, `erro-de-captura`, `inconclusivo`),
`fonte_url` e `evidencia` — os dois últimos obrigatórios para `confirmado` e
`falso-positivo`, como no dourado.
"""

import json
import random
import sys
from pathlib import Path

SEMENTE = 20261210
TETO_POR_TIPO = 30
TIPOS = [
    "interna-inexistente",
    "interna-deslocada",
    "externa-inexistente",
    "faixas-lacuna",
    "faixas-lacuna-fronteira",
    "faixas-sobreposicao",
    "faixas-sobreposicao-fronteira",
]
RAIZ = Path(__file__).resolve().parents[3]


def carregar_jsonl(caminho):
    if not Path(caminho).exists():
        return []
    with open(caminho, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def chave_dourado(r):
    return (r.get("tipo"), r.get("norma_arquivo"), r.get("trecho"))


def chave_achado(h):
    return (h.get("tipo"), h.get("path"), h.get("trecho"))


def amostrar(achados_path):
    achados = carregar_jsonl(achados_path)
    dourado = carregar_jsonl(RAIZ / "scripts/formal/avaliacao/verificados.jsonl")
    chaves_dourado = {chave_dourado(r) for r in dourado}
    casos = []
    for tipo in TIPOS:
        for conf in ("alta", "media"):
            universo = [
                h
                for h in achados
                if h.get("tipo") == tipo
                and h.get("confianca") == conf
                and chave_achado(h) not in chaves_dourado
            ]
            universo.sort(key=lambda h: (h.get("path", ""), h.get("linha", 0), str(h.get("trecho", "")), str(h.get("alvo") or h.get("quebra") or "")))
            rng = random.Random(f"{SEMENTE}:{tipo}:{conf}")
            sorteados = rng.sample(universo, min(TETO_POR_TIPO, len(universo))) if universo else []
            for i, h in enumerate(sorteados, 1):
                casos.append(
                    {
                        "amostra_id": f"{tipo}:{conf}-amostra-{i}",
                        "tipo": tipo,
                        "confianca": conf,
                        "path": h.get("path"),
                        "linha": h.get("linha"),
                        "trecho": h.get("trecho"),
                        "alvo": h.get("alvo") or h.get("quebra"),
                        "contexto": h.get("contexto") or h.get("detalhe"),
                        "universo_fora_do_dourado": len(universo),
                    }
                )
    saida = {
        "semente": SEMENTE,
        "teto_por_tipo": TETO_POR_TIPO,
        "achados": Path(achados_path).name,
        "casos": casos,
        "por_tipo": {
            t: {
                conf: {
                    "universo": next(
                        (c["universo_fora_do_dourado"] for c in casos if c["tipo"] == t and c["confianca"] == conf), 0
                    ),
                    "amostrados": len([c for c in casos if c["tipo"] == t and c["confianca"] == conf]),
                }
                for conf in ("alta", "media")
            }
            for t in TIPOS
        },
    }
    destino = RAIZ / "results/precisao-viva-amostra.json"
    destino.write_text(json.dumps(saida, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(casos)} casos em {destino}")
    for t in TIPOS:
        for conf in ("alta", "media"):
            p = saida["por_tipo"][t][conf]
            if p["universo"] or p["amostrados"]:
                print(f"  {t}/{conf}: {p['amostrados']} amostrados de {p['universo']} fora do dourado")


def computar():
    amostra = json.loads((RAIZ / "results/precisao-viva-amostra.json").read_text(encoding="utf-8"))
    vereditos = {
        v["amostra_id"]: v
        for v in carregar_jsonl(RAIZ / "results/precisao-viva-vereditos.jsonl")
    }
    por_tipo = {}
    pendentes = []
    VERD = {"confirmado", "falso-positivo", "erro-de-captura", "inconclusivo"}
    problemas = []
    for vid, v in vereditos.items():
        if v.get("veredito") not in VERD:
            problemas.append(f"{vid}: veredito inválido {v.get('veredito')!r}")
        if v.get("veredito") in {"confirmado", "falso-positivo"}:
            for campo in ("fonte_url", "evidencia"):
                if not v.get(campo):
                    problemas.append(f"{vid}: {campo} obrigatório para {v['veredito']}")
    if problemas:
        for p in problemas:
            print("ERRO:", p)
        sys.exit(1)
    for caso in amostra["casos"]:
        v = vereditos.get(caso["amostra_id"])
        tipo = caso["tipo"]
        chave = f'{tipo}/{caso.get("confianca", "?")}'
        slot = por_tipo.setdefault(
            chave,
            {"amostrados": 0, "verificados": 0, "confirmado": 0, "falso-positivo": 0,
             "erro-de-captura": 0, "inconclusivo": 0, "pendentes": 0, "precisao_viva": None},
        )
        slot["amostrados"] += 1
        if not v:
            slot["pendentes"] += 1
            pendentes.append(caso["amostra_id"])
            continue
        slot["verificados"] += 1
        verd = v.get("veredito", "inconclusivo")
        slot[verd] = slot.get(verd, 0) + 1
    for tipo, slot in por_tipo.items():
        base = slot["confirmado"] + slot["falso-positivo"]
        if base:
            slot["precisao_viva"] = round(slot["confirmado"] / base, 4)
    saida = {
        "semente": amostra["semente"],
        "gerado_por": "scripts/formal/avaliacao/amostra_precisao_viva.py --computar",
        "nota": "precisao_viva = confirmado / (confirmado + falso-positivo); "
        "erro-de-captura e inconclusivo ficam fora do denominador, como no dourado."
        + (
            " ATENÇÃO: verificação parcial e a ordem de verificação não é "
            "aleatória — as taxas sobre subconjuntos verificados podem ser "
            "enviesadas enquanto houver pendentes."
            if pendentes
            else ""
        ),
        "por_tipo": por_tipo,
    }
    destino = RAIZ / "results/precisao-viva.json"
    destino.write_text(json.dumps(saida, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"precisão viva em {destino}")
    for tipo, slot in sorted(por_tipo.items()):
        print(f"  {tipo}: {slot}")
    if pendentes:
        print(f"pendentes de veredito: {len(pendentes)}")
    return 1 if pendentes else 0


def main():
    if "--computar" in sys.argv:
        sys.exit(computar())
    achados = next((a for a in sys.argv[1:] if not a.startswith("--")), None)
    if not achados:
        sys.exit("uso: amostra_precisao_viva.py achados.jsonl [--computar]")
    amostrar(achados)


if __name__ == "__main__":
    main()
