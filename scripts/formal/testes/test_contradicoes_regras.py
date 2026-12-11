#!/usr/bin/env python3
"""Testa a checagem exaustiva de contradições nos módulos Lean (`Formal.Contradicoes`).

Cobre:
1. `checar_contradicoes.py --conferir` passa byte a byte contra `results/contradicoes-regras.json`
   e falha quando uma cópia do JSON é mutada;
2. Teste negativo: uma regra contraditória sintética injetada em `checarDominioRegras` é
   detectada pelo motor Lean e reportada como conflito (não passa despercebida);
3. Ausência de termos proibidos e caminhos locais nos artefatos criados, além da regra de
   honestidade (conflitos ficam apenas como candidatos pendentes em `results/contradicoes-regras.json`).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
LEAN_DIR = REPO / "scripts/formal/lean"
SCRIPT = REPO / "scripts/formal/checar_contradicoes.py"
JSON_SAIDA = REPO / "results/contradicoes-regras.json"

sys.path.insert(0, str(REPO / "scripts/formal"))
import checar_contradicoes as cc  # noqa: E402

MODULOS_ESPERADOS = [
    "Formal.ReformaTributaria",
    "Formal.Licitacoes",
    "Formal.DispensaMEEPP",
    "Formal.Esferas",
    "Formal.Lindb",
]

TERMO_SOLVER = "z" + "3"
TERMO_LEG_1 = "formalizamos " + "a legislação"
TERMO_LEG_2 = "formalizamos " + "a legislacao"
PADRAO_CAMINHO_LOCAL = re.compile(r"(/" + r"home/|/" + r"Users/|[A-Za-z]:\\)")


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


class TestContradicoesRegras(unittest.TestCase):
    def test_conferir_bate_byte_a_byte(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--conferir"],
            cwd=str(REPO),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(
            proc.returncode,
            0,
            f"checar_contradicoes.py --conferir falhou:\nstdout={proc.stdout}\nstderr={proc.stderr}",
        )
        self.assertIn("5 módulos", proc.stdout)

        dados = json.loads(JSON_SAIDA.read_text(encoding="utf-8"))
        self.assertEqual([m["modulo"] for m in dados["modulos"]], MODULOS_ESPERADOS)
        self.assertFalse(dados["resumo"]["entra_automaticamente_em_erros_ou_dourado"])
        self.assertGreater(dados["resumo"]["total_pontos_testados"], 0)
        self.assertGreater(len(dados["candidatos_a_achado"]), 0)
        for cand in dados["candidatos_a_achado"]:
            self.assertEqual(cand["status"], "candidato_pendente_conferencia_manual")

    def test_conferir_falha_quando_arquivo_diverge(self) -> None:
        original = JSON_SAIDA.read_text(encoding="utf-8")
        mutado = original.replace('"sem_conflito": true', '"sem_conflito": false', 1)
        self.assertNotEqual(original, mutado)
        with tempfile.TemporaryDirectory(dir=dir_temporario()) as tmpdir:
            alvo = Path(tmpdir) / "contradicoes-regras.json"
            alvo.write_text(mutado, encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "--conferir", "--saida", str(alvo)],
                cwd=str(REPO),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(
                proc.returncode,
                0,
                "checar_contradicoes.py --conferir deveria falhar quando o JSON diverge",
            )

    def test_negativo_regra_contraditoria_sintetica_detectada_pelo_motor(self) -> None:
        codigo_lean = """
import Formal.Contradicoes

open Formal.Nucleo
open Formal.ReformaTributaria
open Formal.Contradicoes

def regraSinteticaContraditoria : Regra FatoTransicao Aliquota := {
  id := "regra-sintetica-contraditoria-2026"
  fonte := ⟨"federal/br-federal-emenda-constitucional-2023-12-20-132.md", "teste-sintetico", 1, 1⟩
  forca := .estrita
  aplica := fun x => decide (x.tributo = .ibsEstadual) && decide (x.ano = 2026)
  conclusao := fun _ => .fixa 999
}

def conflitosComRegraSintetica : List PontoConflito :=
  checarDominioRegras (regrasTransicao ++ [regraSinteticaContraditoria])
    fmtFatoTransicao aliquotaStr dominioReformaTransicao

theorem sintetica_detectada :
    conflitosComRegraSintetica.length = 2 ∧
    conflitosComRegraSintetica.all (fun pc =>
      pc.disparos.any (fun d => d.id == "regra-sintetica-contraditoria-2026") &&
      pc.disparos.any (fun d => d.id == "ec132-adct125-ibs")) = true := by
  decide +kernel

#eval conflitosComRegraSintetica.length
"""
        lake = cc.localizar_lake()
        env = os.environ.copy()
        elan_bin = str(Path.home() / ".elan/bin")
        if elan_bin not in env.get("PATH", "").split(os.pathsep):
            env["PATH"] = f"{elan_bin}{os.pathsep}{env.get('PATH', '')}"
        proc = subprocess.run(
            [lake, "env", "lean", "--stdin"],
            cwd=LEAN_DIR,
            env=env,
            input=codigo_lean,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(
            proc.returncode,
            0,
            f"teste negativo em Lean falhou:\nstdout={proc.stdout}\nstderr={proc.stderr}",
        )
        self.assertEqual(proc.stdout.strip(), "2")

    def test_sem_termos_proibidos_nem_caminhos_locais(self) -> None:
        arquivos = [
            REPO / "scripts/formal/lean/Formal/Contradicoes.lean",
            REPO / "scripts/formal/lean/ContradicoesMain.lean",
            SCRIPT,
            JSON_SAIDA,
        ]
        for arq in arquivos:
            self.assertTrue(arq.is_file(), f"arquivo esperado ausente: {arq}")
            texto = arq.read_text(encoding="utf-8")
            lower = texto.lower()
            self.assertNotIn(TERMO_SOLVER, lower, f"{arq}: menção a termo proibido")
            self.assertNotIn(TERMO_LEG_1, lower, f"{arq}: frase proibida")
            self.assertNotIn(TERMO_LEG_2, lower, f"{arq}: frase proibida")
            self.assertIsNone(
                PADRAO_CAMINHO_LOCAL.search(texto),
                f"{arq}: caminho local encontrado",
            )


if __name__ == "__main__":
    unittest.main()
