#!/usr/bin/env python3
"""Testes da conferência cruzada determinística entre motor Rust (`prazos`) e Lean 4 (`Formal.Prazos`).

Uso:
    python3 -m unittest scripts/formal/testes/test_prazos_rust_lean.py -v
"""

from __future__ import annotations

import copy
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parents[3]
SCRIPTS_FORMAL = RAIZ / "scripts/formal"
SCRIPT = SCRIPTS_FORMAL / "conferir_prazos_rust_lean.py"
NACIONAIS_PATH = SCRIPTS_FORMAL / "dados/calendario/nacionais.json"
VETORES_PATH = SCRIPTS_FORMAL / "dados/calendario/vetores-2015-2026.json"
BIN_RUST = SCRIPTS_FORMAL / "prazos/target/release/prazos"
LEAN_DIR = SCRIPTS_FORMAL / "lean"

if str(SCRIPTS_FORMAL) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_FORMAL))

import conferir_prazos_rust_lean as crl  # noqa: E402


def _base_tmp() -> Path:
    base = Path(os.environ.get("TMPDIR") or (Path.home() / ".cache/ci-tmp"))
    base.mkdir(parents=True, exist_ok=True)
    return base


def _binarios_disponiveis() -> bool:
    if not BIN_RUST.is_file():
        return False
    lake = shutil.which("lake") or str(Path.home() / ".elan/bin/lake")
    return Path(lake).is_file()


class TestPascoaPython(unittest.TestCase):
    def test_pascoas_gregorianas_2015_a_2026(self) -> None:
        esperadas = {
            2015: "2015-04-05",
            2016: "2016-03-27",
            2017: "2017-04-16",
            2018: "2018-04-01",
            2019: "2019-04-21",
            2020: "2020-04-12",
            2021: "2021-04-04",
            2022: "2022-04-17",
            2023: "2023-04-09",
            2024: "2024-03-31",
            2025: "2025-04-20",
            2026: "2026-04-05",
        }
        for ano, iso in esperadas.items():
            with self.subTest(ano=ano):
                d = crl.pascoa_gregoriana(ano)
                self.assertEqual(d.isoformat(), iso)
                self.assertEqual(d.weekday(), 6)

    def test_pascoa_fora_da_faixa_falha(self) -> None:
        with self.assertRaises(ValueError):
            crl.pascoa_gregoriana(1582)
        with self.assertRaises(ValueError):
            crl.pascoa_gregoriana(4100)


class TestExpansaoCalendarioNacionais(unittest.TestCase):
    def setUp(self) -> None:
        doc = json.loads(NACIONAIS_PATH.read_text(encoding="utf-8"))
        self.registros: list[dict[str, Any]] = doc["registros"]

    def test_transicao_consciencia_negra_2023_vs_2024_2026(self) -> None:
        filtro_br = {"incluir_nacional": True, "tribunais": []}
        self.assertEqual(crl.normas_nao_uteis_em(dt.date(2023, 11, 20), self.registros, filtro_br), [])
        for ano in (2024, 2025, 2026):
            self.assertEqual(
                crl.normas_nao_uteis_em(dt.date(ano, 11, 20), self.registros, filtro_br),
                ["consciencia-negra-nacional"],
            )

    def test_recesso_2015_vacatio_cpc_vs_jf_e_2016_cpc(self) -> None:
        filtro_br = {"incluir_nacional": True, "tribunais": []}
        filtro_jf = {"incluir_nacional": True, "tribunais": ["JF"]}
        self.assertEqual(crl.normas_nao_uteis_em(dt.date(2015, 12, 28), self.registros, filtro_br), [])
        self.assertEqual(
            crl.normas_nao_uteis_em(dt.date(2015, 12, 28), self.registros, filtro_jf),
            ["jf-recesso-dezembro-janeiro"],
        )
        self.assertEqual(
            crl.normas_nao_uteis_em(dt.date(2016, 12, 28), self.registros, filtro_br),
            ["cpc-art-220-suspensao-prazos-nacional"],
        )

    def test_pascoa_e_carnaval_nacional_vs_jf(self) -> None:
        filtro_br = {"incluir_nacional": True, "tribunais": []}
        filtro_jf = {"incluir_nacional": True, "tribunais": ["JF"]}
        # Sexta-feira Santa 2026-04-03 e Carnaval 2024-02-13
        self.assertEqual(crl.normas_nao_uteis_em(dt.date(2026, 4, 3), self.registros, filtro_br), [])
        self.assertEqual(
            crl.normas_nao_uteis_em(dt.date(2026, 4, 3), self.registros, filtro_jf),
            ["jf-semana-santa"],
        )
        self.assertEqual(crl.normas_nao_uteis_em(dt.date(2024, 2, 13), self.registros, filtro_br), [])
        self.assertEqual(
            crl.normas_nao_uteis_em(dt.date(2024, 2, 13), self.registros, filtro_jf),
            ["jf-carnaval"],
        )


class TestDeteccaoDivergencia(unittest.TestCase):
    def _vetor_base(self) -> dict[str, Any]:
        return {
            "id": "vetor-sintetico",
            "descricao": "Teste de divergência",
            "comeco": "2026-04-06",
            "dias": 2,
            "regime": "uteis",
            "incluir_nacional": True,
            "tribunais": [],
            "esperado": {
                "comeco_efetivo": "2026-04-06",
                "inicio_contagem": "2026-04-07",
                "vencimento": "2026-04-08",
                "ids_normas_puladas": [],
            },
        }

    def test_um_dia_diferenca_entre_rust_e_lean_falha(self) -> None:
        v = self._vetor_base()
        res_rust = {
            "comeco_efetivo": "2026-04-06",
            "inicio_contagem": "2026-04-07",
            "vencimento": "2026-04-08",
        }
        for campo, valor_errado in (
            ("vencimento", "2026-04-09"),
            ("inicio_contagem", "2026-04-08"),
            ("comeco_efetivo", "2026-04-07"),
        ):
            with self.subTest(campo=campo):
                res_lean = dict(res_rust)
                res_lean[campo] = valor_errado
                erros = crl.comparar_resultados_vetor(v, res_rust, res_lean, set())
                self.assertTrue(erros, f"era esperada falha para divergência em {campo}")
                self.assertIn(campo, erros[0])

    def test_divergencia_entre_esperado_e_motores_falha(self) -> None:
        v = self._vetor_base()
        v["esperado"]["vencimento"] = "2026-04-09"
        res_rust = {
            "comeco_efetivo": "2026-04-06",
            "inicio_contagem": "2026-04-07",
            "vencimento": "2026-04-08",
        }
        erros = crl.comparar_resultados_vetor(v, res_rust, dict(res_rust), set())
        self.assertTrue(erros)
        self.assertIn("vencimento", erros[0])

    def test_norma_pulada_esperada_ausente_falha(self) -> None:
        v = self._vetor_base()
        v["esperado"]["ids_normas_puladas"] = ["tiradentes-nacional"]
        res_rust = {
            "comeco_efetivo": "2026-04-06",
            "inicio_contagem": "2026-04-07",
            "vencimento": "2026-04-08",
        }
        erros = crl.comparar_resultados_vetor(v, res_rust, dict(res_rust), set())
        self.assertTrue(erros)
        self.assertIn("tiradentes-nacional", erros[0])

    def test_divergencia_trilha_calendario_python_vs_rust_falha(self) -> None:
        v = self._vetor_base()
        res_rust = {
            "comeco_efetivo": "2026-04-06",
            "inicio_contagem": "2026-04-07",
            "vencimento": "2026-04-08",
            "trilha": [
                {
                    "passo": "pulado",
                    "data": "2026-04-07",
                    "motivos": [
                        {
                            "motivo": "norma_calendario",
                            "id": "feriado-inexistente-em-python",
                        }
                    ],
                }
            ],
        }
        erros, _ = crl.verificar_trilha_calendario(v, res_rust, [])
        self.assertTrue(erros)
        self.assertIn("divergência de calendário", erros[0])

    def test_cli_falha_quando_esperado_diverge_por_um_dia(self) -> None:
        if not _binarios_disponiveis():
            self.skipTest("binário Rust ou Lean `lake` ausente para teste negativo end-to-end")

        doc = json.loads(VETORES_PATH.read_text(encoding="utf-8"))
        mutado = copy.deepcopy(doc)
        mutado["vetores"] = [mutado["vetores"][0]]
        venc = dt.date.fromisoformat(mutado["vetores"][0]["esperado"]["vencimento"])
        mutado["vetores"][0]["esperado"]["vencimento"] = (venc + dt.timedelta(days=1)).isoformat()

        with tempfile.TemporaryDirectory(dir=_base_tmp()) as tmp:
            arq = Path(tmp) / "vetores_divergentes.json"
            arq.write_text(json.dumps(mutado), encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "--conferir", "--vetores", str(arq)],
                capture_output=True,
                text=True,
                cwd=RAIZ,
                check=False,
            )
            self.assertEqual(proc.returncode, 1)
            self.assertIn("divergência", proc.stderr)


class TestConferenciaCruzadaRealRustLean(unittest.TestCase):
    def test_conferencia_cruzada_completa_rust_x_lean(self) -> None:
        if not _binarios_disponiveis():
            self.skipTest("binário Rust ou Lean `lake` ausente")

        total, erros = crl.conferir_vetores(
            calendario_path=NACIONAIS_PATH,
            vetores_path=VETORES_PATH,
            bin_rust=BIN_RUST,
            lean_dir=LEAN_DIR,
        )
        self.assertGreaterEqual(total, 30)
        self.assertEqual(erros, [], "\n".join(erros))

    def test_cli_conferir_passa(self) -> None:
        if not _binarios_disponiveis():
            self.skipTest("binário Rust ou Lean `lake` ausente")

        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--conferir"],
            capture_output=True,
            text=True,
            cwd=RAIZ,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("0 divergências", proc.stdout)


if __name__ == "__main__":
    unittest.main()
