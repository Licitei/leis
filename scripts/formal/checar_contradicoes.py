#!/usr/bin/env python3
"""Gera e confere results/contradicoes-regras.json a partir de `lake exe --quiet contradicoes`.

Executa o verificador exaustivo em Lean (`Formal.Contradicoes`), valida que todas
as fontes apontam para dispositivos existentes no acervo, agrupa os conflitos
encontrados em candidatos a achado (nunca inseridos automaticamente em ERROS.md
nem em scripts/formal/avaliacao/verificados.jsonl) e compara byte a byte no modo
`--conferir`.

Uso:
  python3 scripts/formal/checar_contradicoes.py --gerar
  python3 scripts/formal/checar_contradicoes.py --conferir
  python3 scripts/formal/checar_contradicoes.py --conferir --saida caminho.json
"""

from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
LEAN_DIR = REPO / "scripts/formal/lean"
SAIDA_PADRAO = REPO / "results/contradicoes-regras.json"
CMD_REGENERAR = "python3 scripts/formal/checar_contradicoes.py --gerar"

TERMO_SOLVER_ANTIGO = "z" + "3"
TERMOS_PROIBIDOS = (
    TERMO_SOLVER_ANTIGO,
    "formalizamos " + "a legislação",
    "formalizamos " + "a legislacao",
    " b" + "ll ",
)
PADRAO_CAMINHO_LOCAL = re.compile(r"(/" + r"home/|/" + r"Users/|[A-Za-z]:\\)")


def localizar_lake() -> str:
    encontrado = shutil.which("lake")
    if encontrado:
        return encontrado
    elan_lake = Path.home() / ".elan/bin/lake"
    if elan_lake.is_file():
        return str(elan_lake)
    raise RuntimeError("executável `lake` não encontrado no PATH nem em ~/.elan/bin/lake")


def executar_contradicoes_lean() -> dict[str, Any]:
    lake = localizar_lake()
    env = os.environ.copy()
    elan_bin = str(Path.home() / ".elan/bin")
    if elan_bin not in env.get("PATH", "").split(os.pathsep):
        env["PATH"] = f"{elan_bin}{os.pathsep}{env.get('PATH', '')}"
    proc = subprocess.run(
        [lake, "exe", "--quiet", "contradicoes"],
        cwd=LEAN_DIR,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"erro ao executar `lake exe --quiet contradicoes` (código {proc.returncode}):\n{proc.stderr}"
        )
    try:
        dados = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"saída de `lake exe --quiet contradicoes` não é JSON válido: {exc}") from exc
    if not isinstance(dados, dict) or not isinstance(dados.get("modulos"), list):
        raise RuntimeError("JSON de `contradicoes` sem lista `modulos`")
    return dados


def validar_fonte(fonte: dict[str, Any], contexto: str) -> None:
    norma = fonte.get("norma")
    ini = fonte.get("linha_inicio")
    fim = fonte.get("linha_fim")
    if not isinstance(norma, str) or not norma:
        raise RuntimeError(f"{contexto}: fonte sem campo `norma`")
    alvo = REPO / norma
    if not alvo.is_file():
        raise RuntimeError(f"{contexto}: norma inexistente no acervo: {norma}")
    linhas = alvo.read_text(encoding="utf-8").splitlines()
    if not isinstance(ini, int) or not isinstance(fim, int) or ini < 1 or fim < ini or fim > len(linhas):
        raise RuntimeError(f"{contexto}: span inválido {norma}:{ini}-{fim} (1..{len(linhas)})")
    trecho = "\n".join(linhas[ini - 1 : fim]).strip()
    if not trecho:
        raise RuntimeError(f"{contexto}: trecho vazio em {norma}:{ini}-{fim}")


def slug_id(texto: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", texto.lower()).strip("-")


def construir_candidatos(modulos: list[dict[str, Any]]) -> list[dict[str, Any]]:
    candidatos: list[dict[str, Any]] = []
    for mod in modulos:
        nome_mod = mod["modulo"]
        grupos: dict[tuple[str, ...], dict[str, Any]] = {}
        for conflito in mod.get("conflitos", []):
            regra_ids = tuple(conflito.get("regra_ids", []))
            if not regra_ids:
                raise RuntimeError(f"{nome_mod}: conflito sem `regra_ids`: {conflito}")
            for regra in conflito.get("regras", []):
                validar_fonte(regra["fonte"], f"{nome_mod}:{regra.get('id')}")
            if regra_ids not in grupos:
                fontes_vistas: list[dict[str, Any]] = []
                chaves_fontes: set[tuple[str, str, int, int]] = set()
                for regra in conflito.get("regras", []):
                    f = regra["fonte"]
                    chave = (f["norma"], f["dispositivo"], f["linha_inicio"], f["linha_fim"])
                    if chave not in chaves_fontes:
                        chaves_fontes.add(chave)
                        fontes_vistas.append(f)
                grupos[regra_ids] = {
                    "id": f"candidato-{slug_id(nome_mod)}-{slug_id('--'.join(regra_ids))}",
                    "status": "candidato_pendente_conferencia_manual",
                    "modulo": nome_mod,
                    "origem": "checagem_exaustiva_modelo_lean",
                    "regra_ids": list(regra_ids),
                    "fontes": fontes_vistas,
                    "pontos_afetados": 0,
                    "exemplos_entradas": [],
                    "nota_honestidade": (
                        "Candidato a achado detectado no modelo Lean sobre o domínio finito verificado. "
                        "Requer conferência manual na fonte oficial; nunca é inserido automaticamente em "
                        "ERROS.md ou scripts/formal/avaliacao/verificados.jsonl."
                    ),
                }
            g = grupos[regra_ids]
            g["pontos_afetados"] += 1
            if len(g["exemplos_entradas"]) < 5:
                g["exemplos_entradas"].append(conflito["entrada"])
        candidatos.extend(grupos.values())
    return candidatos


def validar_texto_seguro(texto: str) -> None:
    if PADRAO_CAMINHO_LOCAL.search(texto):
        raise RuntimeError("saída contém caminho local proibido")
    lower = texto.lower()
    for termo in TERMOS_PROIBIDOS:
        if termo in lower:
            raise RuntimeError(f"saída contém termo proibido: {termo!r}")


def construir_relatorio(dados_lean: dict[str, Any]) -> dict[str, Any]:
    modulos = dados_lean["modulos"]
    for mod in modulos:
        conflitos = mod.get("conflitos", [])
        if mod.get("conflitos_encontrados") != len(conflitos):
            raise RuntimeError(f"{mod.get('modulo')}: contagem inconsistente de conflitos")
        if mod.get("sem_conflito") != (len(conflitos) == 0):
            raise RuntimeError(f"{mod.get('modulo')}: flag sem_conflito inconsistente")

    candidatos = construir_candidatos(modulos)
    modulos_sem = sum(1 for m in modulos if m["sem_conflito"])
    modulos_com = len(modulos) - modulos_sem
    total_pontos = sum(int(m["pontos_testados"]) for m in modulos)
    total_conflitos = sum(int(m["conflitos_encontrados"]) for m in modulos)

    return {
        "gerador": "lake exe contradicoes (Formal.Contradicoes) + scripts/formal/checar_contradicoes.py",
        "escopo": (
            "Checagem exaustiva sobre domínios finitos de entrada dos módulos Lean experimentais "
            "(ReformaTributaria, Licitacoes, DispensaMEEPP, Esferas e Lindb). "
            "Qualquer conflito encontrado no modelo vira candidato a achado para conferência manual na fonte oficial "
            "e nunca entra automaticamente em ERROS.md nem em scripts/formal/avaliacao/verificados.jsonl."
        ),
        "regra_honestidade": (
            "Conflitos detectados no modelo Lean não provam defeito no texto legal nem substituem conferência "
            "na fonte oficial; permanecem exclusivamente como candidatos em results/contradicoes-regras.json."
        ),
        "resumo": {
            "modulos_verificados": len(modulos),
            "modulos_sem_conflito": modulos_sem,
            "modulos_com_conflito": modulos_com,
            "total_pontos_testados": total_pontos,
            "total_conflitos": total_conflitos,
            "total_candidatos_a_achado": len(candidatos),
            "entra_automaticamente_em_erros_ou_dourado": False,
        },
        "modulos": modulos,
        "candidatos_a_achado": candidatos,
    }


def gerar_conteudo() -> tuple[str, dict[str, Any]]:
    dados_lean = executar_contradicoes_lean()
    relatorio = construir_relatorio(dados_lean)
    texto = json.dumps(relatorio, ensure_ascii=False, indent=2) + "\n"
    validar_texto_seguro(texto)
    return texto, relatorio


def conferir_arquivo(saida: Path = SAIDA_PADRAO) -> dict[str, Any]:
    if not saida.is_file():
        raise AssertionError(f"arquivo versionado ausente: {saida}")
    esperado = saida.read_text(encoding="utf-8")
    validar_texto_seguro(esperado)
    atual, relatorio = gerar_conteudo()
    if atual != esperado:
        diff = "".join(
            difflib.unified_diff(
                esperado.splitlines(keepends=True),
                atual.splitlines(keepends=True),
                fromfile=str(saida),
                tofile="checar_contradicoes.py (gerado)",
                n=2,
            )
        )
        raise AssertionError(
            f"saída gerada divergiu de {saida} (regenere com: {CMD_REGENERAR}):\n" + diff[:4000]
        )
    return relatorio


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    grupo = parser.add_mutually_exclusive_group()
    grupo.add_argument(
        "--gerar",
        action="store_true",
        help="gera e grava o JSON determinístico de contradições (padrão se --conferir não for passado)",
    )
    grupo.add_argument(
        "--conferir",
        action="store_true",
        help="não grava o arquivo; falha se a saída gerada divergir do arquivo versionado",
    )
    parser.add_argument(
        "--saida",
        type=Path,
        default=SAIDA_PADRAO,
        help=f"caminho do JSON de saída (padrão: {SAIDA_PADRAO.relative_to(REPO)})",
    )
    args = parser.parse_args(argv)

    if args.conferir:
        try:
            relatorio = conferir_arquivo(args.saida)
        except (AssertionError, RuntimeError) as exc:
            print(f"erro: {exc}", file=sys.stderr)
            return 1
        r = relatorio["resumo"]
        rel = args.saida.relative_to(REPO) if args.saida.is_relative_to(REPO) else args.saida
        print(
            f"contradições ok: {r['modulos_verificados']} módulos, "
            f"{r['total_pontos_testados']} pontos, {r['total_conflitos']} conflitos "
            f"({r['total_candidatos_a_achado']} candidatos) conferidos byte a byte contra {rel}"
        )
        return 0

    try:
        texto, relatorio = gerar_conteudo()
    except RuntimeError as exc:
        print(f"erro: {exc}", file=sys.stderr)
        return 1
    args.saida.parent.mkdir(parents=True, exist_ok=True)
    args.saida.write_text(texto, encoding="utf-8")
    r = relatorio["resumo"]
    rel = args.saida.relative_to(REPO) if args.saida.is_relative_to(REPO) else args.saida
    print(
        f"gerado {rel}: {r['modulos_verificados']} módulos, "
        f"{r['total_pontos_testados']} pontos, {r['total_conflitos']} conflitos "
        f"({r['total_candidatos_a_achado']} candidatos)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
