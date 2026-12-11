#!/usr/bin/env python3
"""Gera e confere results/regras-pt.md de forma 100% determinística (sem LLM).

Executa `lake exe --quiet regras_pt` em `scripts/formal/lean`, que traduz
mecanicamente o AST `Formal.Cond.Cond` e a conclusão de cada regra de
`Formal.ReformaTributaria.regrasTransicaoCond` para português controlado,
lê o trecho oficial literal do acervo em `federal/` usando as linhas de `Fonte`
e grava `results/regras-pt.md` lado a lado com as cláusulas deixadas de fora.

Uso:
  python3 scripts/formal/gerar_regras_pt.py
  python3 scripts/formal/gerar_regras_pt.py --conferir
  python3 scripts/formal/gerar_regras_pt.py --conferir --saida caminho.md
"""

from __future__ import annotations

import argparse
import difflib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
LEAN_DIR = REPO / "scripts/formal/lean"
SAIDA_PADRAO = REPO / "results/regras-pt.md"
CMD_REGENERAR = "python3 scripts/formal/gerar_regras_pt.py"


def localizar_lake() -> str:
    encontrado = shutil.which("lake")
    if encontrado:
        return encontrado
    elan_lake = Path.home() / ".elan/bin/lake"
    if elan_lake.is_file():
        return str(elan_lake)
    raise RuntimeError("executável `lake` não encontrado no PATH nem em ~/.elan/bin/lake")


def executar_regras_pt_lean() -> dict[str, Any]:
    lake = localizar_lake()
    env = os.environ.copy()
    elan_bin = str(Path.home() / ".elan/bin")
    if elan_bin not in env.get("PATH", "").split(os.pathsep):
        env["PATH"] = f"{elan_bin}{os.pathsep}{env.get('PATH', '')}"
    proc = subprocess.run(
        [lake, "exe", "--quiet", "regras_pt"],
        cwd=LEAN_DIR,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"erro ao executar `lake exe --quiet regras_pt` (código {proc.returncode}):\n{proc.stderr}"
        )
    try:
        dados = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"saída de `lake exe --quiet regras_pt` não é JSON válido: {exc}") from exc
    if not isinstance(dados, dict) or not isinstance(dados.get("regras"), list):
        raise RuntimeError("JSON de `regras_pt` sem lista `regras`")
    return dados


def ler_trecho_oficial(norma: str, linha_inicio: int, linha_fim: int) -> str:
    alvo = REPO / norma
    if not alvo.is_file():
        raise RuntimeError(f"norma inexistente no acervo: {norma}")
    linhas = alvo.read_text(encoding="utf-8").splitlines()
    if linha_inicio < 1 or linha_fim < linha_inicio or linha_fim > len(linhas):
        raise RuntimeError(
            f"span fora do arquivo em {norma}:{linha_inicio}-{linha_fim} (1..{len(linhas)})"
        )
    trecho = "\n".join(linhas[linha_inicio - 1 : linha_fim]).strip()
    if not trecho:
        raise RuntimeError(f"trecho vazio em {norma}:{linha_inicio}-{linha_fim}")
    return trecho


def escapar_celula_md(texto: str) -> str:
    linhas = [linha.strip() for linha in texto.splitlines() if linha.strip()]
    unido = "<br><br>".join(linhas)
    return unido.replace("|", "\\|")


def formatar_valor_ast(v: dict[str, Any]) -> str:
    tipo = v.get("tipo")
    if tipo == "inteiro":
        return str(v["valor"])
    if tipo == "booleano":
        return "verdadeiro" if v["valor"] else "falso"
    if tipo == "simbolo":
        return str(v["codigo"])
    raise RuntimeError(f"tipo de valor AST desconhecido: {tipo!r}")


def formatar_expr_ast(e: dict[str, Any]) -> str:
    no = e.get("no")
    if no == "campo":
        return str(e["id"])
    if no == "constante":
        return formatar_valor_ast(e["valor"])
    raise RuntimeError(f"nó Expr desconhecido: {no!r}")


def formatar_cond_ast(c: dict[str, Any], parent_prec: int = 0) -> str:
    no = c.get("no")
    if no == "verdadeiro":
        return "verdadeiro"
    if no == "falso":
        return "falso"
    if no == "cmp":
        return f"{formatar_expr_ast(c['esq'])} {c['op']} {formatar_expr_ast(c['dir'])}"
    if no == "nao":
        return f"nao ({formatar_cond_ast(c['sub'], 3)})"
    if no == "e":
        txt = f"{formatar_cond_ast(c['esq'], 2)} e {formatar_cond_ast(c['dir'], 2)}"
        return f"({txt})" if parent_prec > 2 else txt
    if no == "ou":
        txt = f"{formatar_cond_ast(c['esq'], 1)} ou {formatar_cond_ast(c['dir'], 1)}"
        return f"({txt})" if parent_prec > 1 else txt
    raise RuntimeError(f"nó Cond desconhecido: {no!r}")


def renderizar_markdown(dados: dict[str, Any]) -> str:
    regras: list[dict[str, Any]] = dados["regras"]
    out: list[str] = [
        "# Regras de transição em português controlado (AST `Cond` × acervo oficial)",
        "",
        "> **Experimental — geração mecânica e determinística (sem LLM).** Este arquivo é gerado",
        "> por [`scripts/formal/gerar_regras_pt.py`](../scripts/formal/gerar_regras_pt.py) a partir",
        "> do executável Lean `lake exe --quiet regras_pt` (`Formal.Cond` + `Formal.ReformaTributaria`)",
        "> e dos arquivos literais em `federal/` apontados por cada `Fonte`.",
        ">",
        "> **O que é provado e o que não é:** o kernel Lean prova que as 10 regras expressas com o",
        "> AST `Cond` (`regrasTransicao`) são extensionalmente idênticas às regras legadas",
        "> (`regrasTransicaoLegado`) para toda entrada (`regrasTransicao_aplica_equiv_legado` e",
        "> `regrasTransicao_aplicar_eq_legado`). A fidelidade do modelo ao texto legal oficial não é",
        "> provada pelo kernel e depende de revisão humana usando o comparativo lado a lado abaixo.",
        "",
        f"- **Módulo Lean:** `{dados['modulo']}`",
        f"- **Gerador Lean:** `{dados['gerador']}`",
        f"- **Total de regras:** {len(regras)}",
        f"- **Regenerar:** `{CMD_REGENERAR}`",
        f"- **Conferir:** `{CMD_REGENERAR} --conferir`",
        "",
        "## Índice das regras",
        "",
        "| Regra | Dispositivo | Fonte no acervo | Força | Cláusulas fora do modelo |",
        "|---|---|---|---|---:|",
    ]

    trechos_por_regra: list[tuple[dict[str, Any], str]] = []
    for r in regras:
        fonte = r["fonte"]
        norma = fonte["norma"]
        ini = int(fonte["linha_inicio"])
        fim = int(fonte["linha_fim"])
        trecho = ler_trecho_oficial(norma, ini, fim)
        trechos_por_regra.append((r, trecho))
        span_txt = f"L{ini}" if ini == fim else f"L{ini}–L{fim}"
        fora = r.get("fora_do_modelo", [])
        out.append(
            f"| [`{r['id']}`](#{r['id']}) | {escapar_celula_md(fonte['dispositivo'])} | "
            f"[`{norma}` ({span_txt})](../{norma}#L{ini}) | `{r['forca']}` | {len(fora)} |"
        )

    out.append("")

    for r, trecho in trechos_por_regra:
        fonte = r["fonte"]
        norma = fonte["norma"]
        ini = int(fonte["linha_inicio"])
        fim = int(fonte["linha_fim"])
        span_txt = f"L{ini}" if ini == fim else f"L{ini}–L{fim}"
        ast_str = formatar_cond_ast(r["cond_ast"])
        fora = r.get("fora_do_modelo", [])
        if not fora:
            raise RuntimeError(f"regra {r['id']} sem registro explícito de `fora_do_modelo`")

        out.extend(
            [
                f"## {r['id']}",
                "",
                f"- **Fonte:** [`{norma}` ({span_txt})](../{norma}#L{ini}) — {fonte['dispositivo']}",
                f"- **Força normativa:** `{r['forca']}`",
                f"- **AST `Cond`:** `{ast_str}`",
                "",
                "| Tradução mecânica do AST `Cond` (português controlado) | Trecho oficial literal no acervo |",
                "|---|---|",
                f"| {escapar_celula_md(r['regra_pt'])} | {escapar_celula_md(trecho)} |",
                "",
                "### Cláusulas do dispositivo deixadas de fora do modelo",
                "",
                "| Trecho / cláusula fora do modelo | Motivo |",
                "|---|---|",
            ]
        )
        for item in fora:
            out.append(
                f"| {escapar_celula_md(item['trecho'])} | {escapar_celula_md(item['motivo'])} |"
            )
        out.append("")

    return "\n".join(out)


def gerar_conteudo() -> tuple[str, int]:
    dados = executar_regras_pt_lean()
    md = renderizar_markdown(dados)
    return md, len(dados["regras"])


def conferir_arquivo(saida: Path = SAIDA_PADRAO) -> int:
    if not saida.is_file():
        raise AssertionError(f"arquivo versionado ausente: {saida}")
    esperado = saida.read_text(encoding="utf-8")
    atual, n_regras = gerar_conteudo()
    if atual != esperado:
        diff = "".join(
            difflib.unified_diff(
                esperado.splitlines(keepends=True),
                atual.splitlines(keepends=True),
                fromfile=str(saida),
                tofile="gerar_regras_pt.py (gerado)",
                n=2,
            )
        )
        raise AssertionError(
            f"saída gerada divergiu de {saida} (regenere com: {CMD_REGENERAR}):\n" + diff[:4000]
        )
    return n_regras


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--conferir",
        action="store_true",
        help="não grava o arquivo; falha se a saída gerada divergir do arquivo versionado",
    )
    parser.add_argument(
        "--saida",
        type=Path,
        default=SAIDA_PADRAO,
        help=f"caminho do Markdown de saída (padrão: {SAIDA_PADRAO.relative_to(REPO)})",
    )
    args = parser.parse_args(argv)

    if args.conferir:
        try:
            n = conferir_arquivo(args.saida)
        except (AssertionError, RuntimeError) as exc:
            print(f"erro: {exc}", file=sys.stderr)
            return 1
        rel = args.saida.relative_to(REPO) if args.saida.is_relative_to(REPO) else args.saida
        print(f"regras-pt ok: {n} regras conferidas byte a byte contra {rel}")
        return 0

    try:
        md, n = gerar_conteudo()
    except RuntimeError as exc:
        print(f"erro: {exc}", file=sys.stderr)
        return 1
    args.saida.parent.mkdir(parents=True, exist_ok=True)
    args.saida.write_text(md, encoding="utf-8")
    rel = args.saida.relative_to(REPO) if args.saida.is_relative_to(REPO) else args.saida
    print(f"gerado {rel}: {n} regras traduzidas mecanicamente a partir de Formal.Cond")
    return 0


if __name__ == "__main__":
    sys.exit(main())
