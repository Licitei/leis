#!/usr/bin/env python3
"""Testes do catálogo de feriados estaduais (`estaduais.json`), manifesto de UFs e compatibilidade com `prazos`."""

from __future__ import annotations

import datetime as dt
import json
import subprocess
import sys
import unittest
import urllib.parse
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parents[3]
SCRIPTS_FORMAL = RAIZ / "scripts/formal"
CALENDARIO_DIR = SCRIPTS_FORMAL / "dados/calendario"
ESTADUAIS_PATH = CALENDARIO_DIR / "estaduais.json"
NACIONAIS_PATH = CALENDARIO_DIR / "nacionais.json"
PENDENTES_PATH = CALENDARIO_DIR / "pendentes/estaduais.json"
BIN_RUST = SCRIPTS_FORMAL / "prazos/target/release/prazos"

if str(SCRIPTS_FORMAL) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_FORMAL))

import validar_calendario as vc  # noqa: E402


def _dominio_oficial(url: str) -> bool:
    host = (urllib.parse.urlsplit(url).hostname or "").lower()
    return host.endswith(".gov.br") or host.endswith(".leg.br")


class TestCatalogoEstaduais(unittest.TestCase):
    doc: dict[str, Any]
    registros: list[dict[str, Any]]
    pendentes_doc: dict[str, Any]

    @classmethod
    def setUpClass(cls) -> None:
        cls.doc = json.loads(ESTADUAIS_PATH.read_text(encoding="utf-8"))
        cls.registros = cls.doc["registros"]
        cls.pendentes_doc = json.loads(PENDENTES_PATH.read_text(encoding="utf-8"))

    def test_estaduais_json_valido_e_ids_unicos_com_nacionais(self) -> None:
        self.assertTrue(ESTADUAIS_PATH.is_file())
        erros = vc.validar_diretorio(CALENDARIO_DIR, repo_root=RAIZ, exigir_schema=True)
        self.assertEqual(erros, [], erros)

        nac = json.loads(NACIONAIS_PATH.read_text(encoding="utf-8"))
        ids_nac = {r["id"] for r in nac["registros"]}
        ids_est = {r["id"] for r in self.registros}
        self.assertEqual(ids_nac & ids_est, set())
        self.assertEqual(len(ids_est), len(self.registros))

    def test_zero_registro_sem_fonte_oficial(self) -> None:
        self.assertGreater(len(self.registros), 0)
        for reg in self.registros:
            with self.subTest(id=reg["id"]):
                abr = reg["abrangencia"]
                self.assertEqual(abr["escopo"], "uf")
                self.assertIn(abr["codigo"], vc.UFS_VALIDAS)

                norma = reg["norma"]
                self.assertTrue(norma["urn_lexml"].startswith("urn:lex:br:"))
                self.assertTrue(norma["artigo"].strip())
                self.assertTrue(_dominio_oficial(norma["link_oficial"]), norma["link_oficial"])
                self.assertEqual(
                    norma["sha256_trecho"],
                    vc.calcular_sha256_trecho(norma["trecho"]),
                )
                ac = norma.get("arquivo_corpus")
                if ac is not None:
                    self.assertTrue(ac.startswith(f"estaduais/{abr['codigo']}/"), ac)
                    alvo = RAIZ / ac
                    self.assertTrue(alvo.is_file(), ac)
                    self.assertIn(norma["trecho"], alvo.read_text(encoding="utf-8"))

    def test_normas_presentes_no_acervo_usam_arquivo_corpus(self) -> None:
        por_id = {r["id"]: r for r in self.registros}
        esperados_no_acervo = {
            "ac-dia-do-catolico": "estaduais/AC/br-ac-norma-2249.md",
            "ba-dois-de-julho": "estaduais/BA/br-ba-norma-27298.md",
            "go-fundacao-cidade-de-goias": "estaduais/GO/br-go-norma-100979.md",
            "go-pedra-fundamental-goiania": "estaduais/GO/br-go-norma-100979.md",
            "go-dia-do-servidor-publico": "estaduais/GO/br-go-norma-100979.md",
            "mg-data-magna-tiradentes": "estaduais/MG/br-mg-constituicao-1989-09-21-1989.md",
            "rr-data-magna": "estaduais/RR/br-rr-constituicao-1991.md",
            "rs-data-magna": "estaduais/RS/br-rs-constituicao-1989.md",
            "se-independencia-de-sergipe": "estaduais/SE/br-se-constituicao-1989.md",
            "sp-data-magna-9-julho": "estaduais/SP/br-sp-norma-9458.md",
            "sp-consciencia-negra": "estaduais/SP/br-sp-norma-208491.md",
        }
        for reg_id, caminho in esperados_no_acervo.items():
            self.assertIn(reg_id, por_id)
            self.assertEqual(por_id[reg_id]["norma"]["arquivo_corpus"], caminho)

    def test_manifesto_cobre_exaustivamente_todas_27_ufs(self) -> None:
        self.assertTrue(PENDENTES_PATH.is_file())
        self.assertEqual(self.pendentes_doc.get("versao_schema"), 1)
        self.assertEqual(self.pendentes_doc.get("total_ufs"), 27)

        cobertas = self.pendentes_doc["cobertas"]
        pendentes = self.pendentes_doc["pendentes"]
        self.assertIsInstance(cobertas, list)
        self.assertIsInstance(pendentes, list)

        set_cobertas = set(cobertas)
        self.assertEqual(len(set_cobertas), len(cobertas))
        self.assertTrue(set_cobertas.issubset(vc.UFS_VALIDAS))

        set_pendentes: set[str] = set()
        for item in pendentes:
            uf = item["uf"]
            self.assertIn(uf, vc.UFS_VALIDAS)
            self.assertEqual(item["status"], "pendente")
            self.assertTrue(str(item["motivo"]).strip())
            self.assertTrue(_dominio_oficial(item["portal_oficial"]))
            self.assertNotIn(uf, set_pendentes)
            set_pendentes.add(uf)

        self.assertEqual(set_cobertas & set_pendentes, set())
        self.assertEqual(set_cobertas | set_pendentes, vc.UFS_VALIDAS)

        ufs_em_estaduais = {r["abrangencia"]["codigo"] for r in self.registros}
        self.assertEqual(ufs_em_estaduais, set_cobertas)

    def test_historicos_revogados_e_sc_fim_de_semana(self) -> None:
        por_id = {r["id"]: r for r in self.registros}
        self.assertEqual(por_id["pr-emancipacao-politica-historico"]["vigente_ate"], "2014-12-16")
        self.assertEqual(por_id["ro-dia-dos-evangelicos-historico"]["vigente_ate"], "2020-03-29")
        self.assertEqual(por_id["to-dia-da-autonomia-historico"]["vigente_ate"], "2009-02-17")
        self.assertEqual(por_id["pe-data-magna-lei-16059"]["vigente_ate"], "2017-12-13")

        for reg in self.registros:
            if reg["abrangencia"]["codigo"] == "SC" and reg["regra"]["tipo"] == "data_unica":
                d = dt.date.fromisoformat(reg["regra"]["data"])
                self.assertIn(d.weekday(), (5, 6), f"SC {reg['id']} caiu em dia útil: {d}")

    def test_compatibilidade_binario_rust_prazos(self) -> None:
        if not BIN_RUST.is_file():
            self.skipTest(f"binário Rust ausente: {BIN_RUST}")

        def rodar_calc(comeco: str, dias: int, uf: str) -> dict[str, Any]:
            proc = subprocess.run(
                [
                    str(BIN_RUST),
                    "calcular",
                    "--comeco",
                    comeco,
                    "--dias",
                    str(dias),
                    "--regime",
                    "uteis",
                    "--sem-nacional",
                    "--uf",
                    uf,
                    "--calendario",
                    str(ESTADUAIS_PATH),
                ],
                capture_output=True,
                text=True,
                cwd=RAIZ,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            return json.loads(proc.stdout)

        # SP: 9 de julho de 2026 (quinta-feira) é feriado estadual
        res_sp = rodar_calc("2026-07-08", 1, "SP")
        self.assertEqual(res_sp["vencimento"], "2026-07-10")

        # BA: 2 de julho de 2026 (quinta-feira) é feriado estadual
        res_ba = rodar_calc("2026-07-01", 1, "BA")
        self.assertEqual(res_ba["vencimento"], "2026-07-03")

        # ES: Nossa Senhora da Penha 2026 = Páscoa (2026-04-05) + 8 = 2026-04-13 (segunda-feira)
        res_es = rodar_calc("2026-04-10", 1, "ES")
        self.assertEqual(res_es["vencimento"], "2026-04-14")

        # SC: 11/08/2026 (terça-feira) é transferido para domingo (16/08), portanto terça é útil
        res_sc = rodar_calc("2026-08-10", 1, "SC")
        self.assertEqual(res_sc["vencimento"], "2026-08-11")

        # PR: 19/12 era feriado até 2014 (sexta em 2014 não pulava pois revogado em 17/12/2014; em 2013 quinta pulava)
        res_pr_2013 = rodar_calc("2013-12-18", 1, "PR")
        self.assertEqual(res_pr_2013["vencimento"], "2013-12-20")
        res_pr_2025 = rodar_calc("2025-12-18", 1, "PR")
        self.assertEqual(res_pr_2025["vencimento"], "2025-12-19")

        # RO: 18/06 vigorou de 2001 até 29/03/2020 (ADI 3940); em 2019 pula, em 2026 não pula
        res_ro_2019 = rodar_calc("2019-06-17", 1, "RO")
        self.assertEqual(res_ro_2019["vencimento"], "2019-06-19")
        res_ro_2026 = rodar_calc("2026-06-17", 1, "RO")
        self.assertEqual(res_ro_2026["vencimento"], "2026-06-18")


if __name__ == "__main__":
    unittest.main()
