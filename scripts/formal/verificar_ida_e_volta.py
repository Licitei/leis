#!/usr/bin/env python3
"""Verificador mecânico de ida e volta (`Cond` ↔ português controlado) no kernel Lean.

Modos de uso:
  python3 scripts/formal/verificar_ida_e_volta.py --conferir
  python3 scripts/formal/verificar_ida_e_volta.py --candidata caminho/candidata.json
  python3 scripts/formal/verificar_ida_e_volta.py --regra-id ID --regra-pt "Se ..."

Sem pacotes Python externos (apenas biblioteca padrão).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
LEAN_DIR = REPO / "scripts/formal/lean"
REGRAS_PT_PADRAO = REPO / "results/regras-pt.md"
IDA_E_VOLTA_LEAN = LEAN_DIR / "Formal/IdaEVolta.lean"
FORMAL_LEAN = LEAN_DIR / "Formal.lean"


def dir_temporario() -> Path:
    tmp_raiz = Path("/tmp").resolve()
    base = os.environ.get("TMPDIR")
    if base:
        cand = Path(base).resolve()
        if cand != tmp_raiz and not cand.is_relative_to(tmp_raiz):
            cand.mkdir(parents=True, exist_ok=True)
            return cand
    p = (Path.home() / ".cache/ci-tmp").resolve()
    if p == tmp_raiz or p.is_relative_to(tmp_raiz):
        raise RuntimeError("diretório temporário não pode ficar sob /tmp")
    p.mkdir(parents=True, exist_ok=True)
    return p


def localizar_lake() -> str:
    encontrado = shutil.which("lake")
    if encontrado:
        return encontrado
    elan_lake = Path.home() / ".elan/bin/lake"
    if elan_lake.is_file():
        return str(elan_lake)
    raise RuntimeError("executável `lake` não encontrado no PATH nem em ~/.elan/bin/lake")


def ambiente_elan() -> dict[str, str]:
    env = os.environ.copy()
    elan_bin = str(Path.home() / ".elan/bin")
    if elan_bin not in env.get("PATH", "").split(os.pathsep):
        env["PATH"] = f"{elan_bin}{os.pathsep}{env.get('PATH', '')}"
    return env


def executar_lean_arquivo(caminho_lean: Path) -> subprocess.CompletedProcess[str]:
    lake = localizar_lake()
    return subprocess.run(
        [lake, "env", "lean", str(caminho_lean)],
        cwd=LEAN_DIR,
        env=ambiente_elan(),
        capture_output=True,
        text=True,
        check=False,
    )


def dividir_linha_tabela_md(linha: str) -> list[str]:
    """Divide uma linha de tabela Markdown respeitando pipes escapados (`\\|`)."""
    texto = linha.strip()
    if texto.startswith("|"):
        texto = texto[1:]
    if texto.endswith("|") and not texto.endswith("\\|"):
        texto = texto[:-1]
    celulas: list[str] = []
    atual: list[str] = []
    i = 0
    while i < len(texto):
        if texto[i] == "\\" and i + 1 < len(texto) and texto[i + 1] == "|":
            atual.append("|")
            i += 2
        elif texto[i] == "|":
            celulas.append("".join(atual).strip())
            atual = []
            i += 1
        else:
            atual.append(texto[i])
            i += 1
    celulas.append("".join(atual).strip())
    return celulas


def ler_regras_pt_md(caminho: Path = REGRAS_PT_PADRAO) -> list[dict[str, str]]:
    if not caminho.is_file():
        raise RuntimeError(f"arquivo ausente: {caminho}")
    linhas = caminho.read_text(encoding="utf-8").splitlines()
    regras: list[dict[str, str]] = []
    atual_id: str | None = None
    atual_ast: str | None = None
    esperando_linha_regra = False

    for linha in linhas:
        if linha.startswith("## "):
            titulo = linha[3:].strip()
            if titulo == "Índice das regras":
                atual_id = None
                continue
            atual_id = titulo
            atual_ast = None
            esperando_linha_regra = False
            continue
        if atual_id is None:
            continue
        if linha.startswith("- **AST `Cond`:**"):
            m = re.search(r"`([^`]+)`\s*$", linha)
            if m:
                atual_ast = m.group(1)
            continue
        if linha.startswith("| Tradução mecânica do AST `Cond`"):
            esperando_linha_regra = True
            continue
        if esperando_linha_regra:
            if linha.startswith("|---"):
                continue
            if linha.startswith("|"):
                celulas = dividir_linha_tabela_md(linha)
                if len(celulas) >= 2 and celulas[0]:
                    regras.append(
                        {
                            "id": atual_id,
                            "cond_ast_str": atual_ast or "",
                            "regra_pt": celulas[0],
                        }
                    )
                esperando_linha_regra = False

    if not regras:
        raise RuntimeError(f"nenhuma regra encontrada em {caminho}")
    return regras


def ler_textos_ida_e_volta_lean(caminho: Path = IDA_E_VOLTA_LEAN) -> list[tuple[str, str]]:
    if not caminho.is_file():
        raise RuntimeError(f"módulo Lean ausente: {caminho}")
    texto = caminho.read_text(encoding="utf-8")
    m = re.search(r"def\s+textosRegrasPt\s*:\s*List\s*\(String\s*×\s*String\)\s*:=\s*\[(.*?)\n\]", texto, re.S)
    if not m:
        raise RuntimeError(f"bloco `textosRegrasPt` não encontrado em {caminho}")
    pares = re.findall(r'\(\s*"([^"\\]*(?:\\.[^"\\]*)*)"\s*,\s*"([^"\\]*(?:\\.[^"\\]*)*)"\s*\)', m.group(1), re.S)
    if not pares:
        raise RuntimeError(f"nenhum par (id, texto) encontrado em `textosRegrasPt` de {caminho}")

    def desescapar(s: str) -> str:
        return json.loads(f'"{s}"')

    return [(desescapar(rid), desescapar(pt)) for rid, pt in pares]


def checar_higiene_lean(caminho: Path = IDA_E_VOLTA_LEAN) -> None:
    texto = caminho.read_text(encoding="utf-8")
    # Remove comentários de linha e de bloco para inspeção simples de palavras proibidas
    sem_bloco = re.sub(r"/-.*?-/", "", texto, flags=re.S)
    sem_coment = re.sub(r"--[^\n]*", "", sem_bloco)
    sem_strings = re.sub(r'"(?:\\.|[^"\\])*"', '""', sem_coment)
    for proibido in ("sorry", "admit", "native_decide"):
        if re.search(rf"\b{proibido}\b", sem_strings):
            raise AssertionError(f"{caminho.name} contém `{proibido}` proibido")
    if "#auditar_axiomas" not in sem_coment:
        raise AssertionError(f"{caminho.name} precisa chamar `#auditar_axiomas`")
    if not FORMAL_LEAN.is_file() or "import Formal.IdaEVolta" not in FORMAL_LEAN.read_text(encoding="utf-8"):
        raise AssertionError("scripts/formal/lean/Formal.lean deve importar `Formal.IdaEVolta`")


def conferir_ida_e_volta(regras_pt_path: Path = REGRAS_PT_PADRAO) -> int:
    regras_md = ler_regras_pt_md(regras_pt_path)
    pares_lean = ler_textos_ida_e_volta_lean(IDA_E_VOLTA_LEAN)
    checar_higiene_lean(IDA_E_VOLTA_LEAN)

    pares_md = [(r["id"], r["regra_pt"]) for r in regras_md]
    if pares_md != pares_lean:
        ids_md = [p[0] for p in pares_md]
        ids_lean = [p[0] for p in pares_lean]
        if ids_md != ids_lean:
            raise AssertionError(
                f"lista de IDs em {regras_pt_path} ({ids_md}) difere de {IDA_E_VOLTA_LEAN.name} ({ids_lean})"
            )
        for (rid, pt_md), (_, pt_lean) in zip(pares_md, pares_lean):
            if pt_md != pt_lean:
                raise AssertionError(
                    f"divergência de português controlado em `{rid}`:\n"
                    f"  regras-pt.md:   {pt_md}\n"
                    f"  IdaEVolta.lean: {pt_lean}"
                )

    proc = executar_lean_arquivo(IDA_E_VOLTA_LEAN)
    if proc.returncode != 0:
        raise AssertionError(
            f"kernel Lean falhou ao verificar {IDA_E_VOLTA_LEAN.name} (código {proc.returncode}):\n"
            f"{proc.stdout}\n{proc.stderr}"
        )
    return len(pares_md)


def lean_str(s: str) -> str:
    return json.dumps(s, ensure_ascii=False)


def valor_ast_para_lean(v: dict[str, Any]) -> str:
    tipo = v.get("tipo")
    if tipo == "inteiro":
        n = int(v["valor"])
        return f"Valor.inteiro ({n})" if n < 0 else f"Valor.inteiro {n}"
    if tipo == "booleano":
        b = "true" if bool(v["valor"]) else "false"
        return f"Valor.booleano {b}"
    if tipo == "simbolo":
        return f"Valor.simbolo {lean_str(str(v['codigo']))} {lean_str(str(v['rotulo']))}"
    raise ValueError(f"tipo de valor AST desconhecido: {tipo!r}")


def expr_ast_para_lean(e: dict[str, Any]) -> str:
    no = e.get("no")
    if no == "campo":
        cid = e.get("id")
        mapa = {
            "tributo": "CampoFato.tributo",
            "ano": "CampoFato.ano",
            "combustivel_regime_especifico": "CampoFato.combustivel",
        }
        if cid not in mapa:
            raise ValueError(f"campo desconhecido no AST: {cid!r}")
        return f"ExprFato.campo {mapa[cid]}"
    if no == "constante":
        return f"ExprFato.constante ({valor_ast_para_lean(e['valor'])})"
    raise ValueError(f"nó Expr desconhecido: {no!r}")


def cond_ast_para_lean(c: dict[str, Any]) -> str:
    no = c.get("no")
    if no == "verdadeiro":
        return "CondFato.verdadeiro"
    if no == "falso":
        return "CondFato.falso"
    if no == "cmp":
        mapa_op = {
            "=": "Op.eq",
            "<=": "Op.le",
            "<": "Op.lt",
            ">=": "Op.ge",
            ">": "Op.gt",
            "!=": "Op.ne",
        }
        op = c.get("op")
        if op not in mapa_op:
            raise ValueError(f"operador desconhecido no AST: {op!r}")
        return f"CondFato.cmp {mapa_op[op]} ({expr_ast_para_lean(c['esq'])}) ({expr_ast_para_lean(c['dir'])})"
    if no == "nao":
        return f"CondFato.nao ({cond_ast_para_lean(c['sub'])})"
    if no == "e":
        return f"CondFato.e ({cond_ast_para_lean(c['esq'])}) ({cond_ast_para_lean(c['dir'])})"
    if no == "ou":
        return f"CondFato.ou ({cond_ast_para_lean(c['esq'])}) ({cond_ast_para_lean(c['dir'])})"
    raise ValueError(f"nó Cond desconhecido: {no!r}")


def gerar_codigo_lean_candidata(dados: dict[str, Any]) -> str:
    rid = str(dados.get("id", "")).strip()
    if not rid:
        raise ValueError("candidata sem campo `id`")

    linhas: list[str] = [
        "import Formal.Auditoria",
        "import Formal.Cond",
        "import Formal.Nucleo",
        "import Formal.ReformaTributaria",
        "import Formal.IdaEVolta",
        "",
        "namespace VerificacaoCandidata",
        "",
        "open Formal.Cond",
        "open Formal.Nucleo",
        "open Formal.ReformaTributaria",
        "open Formal.IdaEVolta",
        "",
    ]

    verificar_aliquota = False

    # Lado 1 (original): `original_pt`, `original_cond_pt`, `original_ast` ou busca por `id` em `origFatoPorId`
    if "original_pt" in dados:
        linhas.extend(
            [
                f"def resOrig : Except String (CondFato × Aliquota) := parseRegraFatoPt {lean_str(dados['original_pt'])}",
                "theorem orig_parse_ok : resOrig.isOk = true := by decide +kernel",
                "def cfOrig : CondFato := match resOrig with | .ok (c, _) => c | .error _ => .falso",
                "def condOrig : Cond FatoTransicao := condFatoParaCond cfOrig",
                "def aliqOrig : Aliquota := match resOrig with | .ok (_, a) => a | .error _ => .fixa 0",
            ]
        )
        verificar_aliquota = True
    elif "original_cond_pt" in dados:
        linhas.extend(
            [
                f"def resOrigCond : Except String CondFato := parseCondFatoPt {lean_str(dados['original_cond_pt'])}",
                "theorem orig_parse_ok : resOrigCond.isOk = true := by decide +kernel",
                "def cfOrig : CondFato := match resOrigCond with | .ok c => c | .error _ => .falso",
                "def condOrig : Cond FatoTransicao := condFatoParaCond cfOrig",
            ]
        )
    elif "original_ast" in dados:
        linhas.extend(
            [
                f"def cfOrig : CondFato := {cond_ast_para_lean(dados['original_ast'])}",
                "def condOrig : Cond FatoTransicao := condFatoParaCond cfOrig",
            ]
        )
        if "original_conclusao_pt" in dados:
            linhas.extend(
                [
                    f"def resAliqOrig : Except String (Aliquota × List UInt8) := parseAliquotaPt {lean_str(dados['original_conclusao_pt'])}",
                    "theorem orig_aliq_parse_ok : (match resAliqOrig with | .ok (_, rest) => rest.isEmpty | .error _ => false) = true := by decide +kernel",
                    "def aliqOrig : Aliquota := match resAliqOrig with | .ok (a, _) => a | .error _ => .fixa 0",
                ]
            )
            verificar_aliquota = True
    else:
        linhas.extend(
            [
                f"def origOpt : Option (CondFato × Aliquota) := origFatoPorId {lean_str(rid)}",
                "theorem orig_existe : origOpt.isSome = true := by decide +kernel",
                "def cfOrig : CondFato := match origOpt with | some (c, _) => c | none => .falso",
                "def condOrig : Cond FatoTransicao := condFatoParaCond cfOrig",
                "def aliqOrig : Aliquota := match origOpt with | some (_, a) => a | none => .fixa 0",
            ]
        )
        verificar_aliquota = True

    # Lado 2 (reconstruída/candidata): `reconstruida_pt`, `regra_pt`, `cond_pt`, `reconstruida_cond_pt`, `cond_ast`
    if "reconstruida_pt" in dados or "regra_pt" in dados:
        pt = dados.get("reconstruida_pt", dados.get("regra_pt"))
        linhas.extend(
            [
                f"def resCand : Except String (CondFato × Aliquota) := parseRegraFatoPt {lean_str(pt)}",
                "theorem cand_parse_ok : resCand.isOk = true := by decide +kernel",
                "def cfCand : CondFato := match resCand with | .ok (c, _) => c | .error _ => .falso",
                "def condCand : Cond FatoTransicao := condFatoParaCond cfCand",
                "def aliqCand : Aliquota := match resCand with | .ok (_, a) => a | .error _ => .fixa 0",
            ]
        )
        if verificar_aliquota:
            linhas.append("theorem cand_aliquota_eq : aliqOrig = aliqCand := by decide +kernel")
    elif "reconstruida_cond_pt" in dados or "cond_pt" in dados:
        pt = dados.get("reconstruida_cond_pt", dados.get("cond_pt"))
        linhas.extend(
            [
                f"def resCandCond : Except String CondFato := parseCondFatoPt {lean_str(pt)}",
                "theorem cand_parse_ok : resCandCond.isOk = true := by decide +kernel",
                "def cfCand : CondFato := match resCandCond with | .ok c => c | .error _ => .falso",
                "def condCand : Cond FatoTransicao := condFatoParaCond cfCand",
            ]
        )
        if "conclusao_pt" in dados and verificar_aliquota:
            linhas.extend(
                [
                    f"def resAliqCand : Except String (Aliquota × List UInt8) := parseAliquotaPt {lean_str(dados['conclusao_pt'])}",
                    "theorem cand_aliq_parse_ok : (match resAliqCand with | .ok (_, rest) => rest.isEmpty | .error _ => false) = true := by decide +kernel",
                    "def aliqCand : Aliquota := match resAliqCand with | .ok (a, _) => a | .error _ => .fixa 0",
                    "theorem cand_aliquota_eq : aliqOrig = aliqCand := by decide +kernel",
                ]
            )
    elif "cond_ast" in dados:
        linhas.extend(
            [
                f"def cfCand : CondFato := {cond_ast_para_lean(dados['cond_ast'])}",
                "def condCand : Cond FatoTransicao := condFatoParaCond cfCand",
            ]
        )
    else:
        raise ValueError("candidata precisa informar `regra_pt`, `reconstruida_pt`, `cond_pt` ou `cond_ast`")

    linhas.extend(
        [
            "",
            "theorem cand_equiv_decide : condFatoEquiv cfOrig cfCand = true := by decide +kernel",
            "",
            "theorem cand_denota_eq (x : FatoTransicao) : denota condOrig x = denota condCand x := by",
            "  dsimp only [condOrig, condCand]",
            "  rw [denota_condFatoParaCond, denota_condFatoParaCond]",
            "  exact condFatoEquiv_sound cfOrig cfCand cand_equiv_decide x",
            "",
            "#auditar_axiomas",
            "",
            "end VerificacaoCandidata",
            "",
        ]
    )
    return "\n".join(linhas)


def verificar_candidata(dados: dict[str, Any]) -> str:
    codigo = gerar_codigo_lean_candidata(dados)
    with tempfile.TemporaryDirectory(dir=dir_temporario(), prefix="ida-e-volta-") as tmpdir:
        arq = Path(tmpdir) / "Candidata.lean"
        arq.write_text(codigo, encoding="utf-8")
        proc = executar_lean_arquivo(arq)
        if proc.returncode != 0:
            raise AssertionError(
                f"prova de ida e volta FALHOU no kernel Lean para `{dados.get('id', '?')}` "
                f"(código {proc.returncode}):\n{proc.stdout}\n{proc.stderr}"
            )
    return str(dados["id"])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--conferir",
        action="store_true",
        help="confere results/regras-pt.md contra Formal.IdaEVolta e executa a prova no kernel Lean",
    )
    parser.add_argument(
        "--regras-pt",
        type=Path,
        default=REGRAS_PT_PADRAO,
        help=f"caminho para regras-pt.md (padrão: {REGRAS_PT_PADRAO.relative_to(REPO)})",
    )
    parser.add_argument(
        "--candidata",
        type=str,
        default=None,
        help="arquivo JSON de regra candidata (ou '-' para stdin) a provar no kernel Lean",
    )
    parser.add_argument("--regra-id", type=str, default=None, help="ID da regra para verificação via CLI")
    parser.add_argument("--regra-pt", type=str, default=None, help="sentença em português controlado para --regra-id")
    args = parser.parse_args(argv)

    if not args.conferir and args.candidata is None and args.regra_id is None:
        parser.error("informe --conferir, --candidata CAMINHO ou --regra-id ID --regra-pt TEXTO")

    if args.conferir:
        try:
            n = conferir_ida_e_volta(args.regras_pt)
        except (AssertionError, RuntimeError, ValueError) as exc:
            print(f"erro: {exc}", file=sys.stderr)
            return 1
        print(f"ida-e-volta ok: {n} regras conferidas e provadas no kernel Lean (Formal.IdaEVolta)")
        return 0

    try:
        if args.candidata is not None:
            bruto = sys.stdin.read() if args.candidata == "-" else Path(args.candidata).read_text(encoding="utf-8")
            dados = json.loads(bruto)
            if not isinstance(dados, dict):
                raise ValueError("JSON da candidata deve ser um objeto")
        else:
            if not args.regra_pt:
                raise ValueError("--regra-id exige --regra-pt")
            dados = {"id": args.regra_id, "regra_pt": args.regra_pt}
        rid = verificar_candidata(dados)
    except (AssertionError, RuntimeError, ValueError, json.JSONDecodeError, OSError) as exc:
        print(f"erro: {exc}", file=sys.stderr)
        return 1

    print(f"ida-e-volta candidata ok: `{rid}` provada no kernel Lean (denota c1 = denota c2)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
