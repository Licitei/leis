#!/usr/bin/env python3
"""Testa a geração determinística de results/regras-pt.md a partir de Formal.Cond.

Falha se `results/regras-pt.md` divergir da saída de `gerar_regras_pt.py --conferir`,
se alguma das 10 regras de `regrasTransicao` estiver ausente ou sem cláusulas fora do
modelo, ou se `--conferir` deixar de detectar divergência em cópia mutada.
"""

from __future__ import annotations

import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
GERADOR = REPO / "scripts/formal/gerar_regras_pt.py"
REGRAS_PT_MD = REPO / "results/regras-pt.md"

sys.path.insert(0, str(REPO / "scripts/formal"))
import gerar_regras_pt as grp  # noqa: E402

IDS_ESPERADOS = [
    "ec132-adct125-ibs",
    "ec132-adct125-cbs",
    "ec132-adct127-ibs-est",
    "ec132-adct127-ibs-mun",
    "ec132-adct127-pu-cbs",
    "lc214-art343",
    "lc214-art344-est",
    "lc214-art344-mun",
    "lc214-art346",
    "lc214-art347",
]

LINK = re.compile(r"\]\(([^)#\s]+)(?:#[^)]*)?\)")


class TestRegrasPt(unittest.TestCase):
    def test_regras_pt_bate_byte_a_byte(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(GERADOR), "--conferir"],
            cwd=str(REPO),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(
            proc.returncode,
            0,
            f"gerar_regras_pt.py --conferir falhou:\nstdout={proc.stdout}\nstderr={proc.stderr}",
        )
        self.assertIn("10 regras conferidas byte a byte", proc.stdout)

    def test_dez_regras_com_traducao_trecho_e_fora_do_modelo(self) -> None:
        dados = grp.executar_regras_pt_lean()
        regras = dados["regras"]
        self.assertEqual([r["id"] for r in regras], IDS_ESPERADOS)
        for r in regras:
            self.assertTrue(r["cond_pt"].strip(), f"{r['id']}: cond_pt vazio")
            self.assertTrue(r["conclusao_pt"].strip(), f"{r['id']}: conclusao_pt vazio")
            self.assertTrue(r["regra_pt"].startswith("Se "), f"{r['id']}: regra_pt malformado")
            self.assertGreater(len(r["fora_do_modelo"]), 0, f"{r['id']}: fora_do_modelo vazio")
            for c in r["fora_do_modelo"]:
                self.assertTrue(c["trecho"].strip(), f"{r['id']}: trecho fora_do_modelo vazio")
                self.assertTrue(c["motivo"].strip(), f"{r['id']}: motivo fora_do_modelo vazio")

        texto = REGRAS_PT_MD.read_text(encoding="utf-8")
        for rid in IDS_ESPERADOS:
            self.assertIn(f"## {rid}", texto)
        for alvo in LINK.findall(texto):
            if re.match(r"[a-z]+:", alvo):
                continue
            self.assertTrue(
                (REGRAS_PT_MD.parent / alvo).exists(),
                f"link quebrado em results/regras-pt.md: {alvo}",
            )

    def test_conferir_falha_quando_arquivo_diverge(self) -> None:
        original = REGRAS_PT_MD.read_text(encoding="utf-8")
        mutado = original.replace("2026", "2099", 1)
        self.assertNotEqual(original, mutado)
        with tempfile.TemporaryDirectory() as tmpdir:
            alvo = Path(tmpdir) / "regras-pt.md"
            alvo.write_text(mutado, encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(GERADOR), "--conferir", "--saida", str(alvo)],
                cwd=str(REPO),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(
                proc.returncode,
                0,
                "gerar_regras_pt.py --conferir deveria falhar quando o arquivo diverge",
            )


if __name__ == "__main__":
    unittest.main()
