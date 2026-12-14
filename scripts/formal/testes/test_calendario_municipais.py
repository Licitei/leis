#!/usr/bin/env python3
"""Testes do catálogo de feriados municipais das 26 capitais + Distrito Federal.

Valida:
1. Aderência a `schema.json` via `validar_calendario.py`;
2. Cobertura exaustiva e disjunta das 27 localidades (26 capitais + DF 5300108)
   pela união de `municipais-capitais.json` e `pendentes/municipais-capitais.json`;
3. Zero registro sem fonte oficial (`.gov.br` / `.leg.br`), `sha256_trecho` exato
   e conferência literal de `arquivo_corpus` quando a norma já está no acervo;
4. Compatibilidade de carregamento e cálculo no binário Rust `scripts/formal/prazos`.

Uso:
    python3 -m unittest scripts/formal/testes/test_calendario_municipais.py -v
"""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
import urllib.parse
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parents[3]
SCRIPTS_FORMAL = RAIZ / "scripts/formal"
CAPITAIS_PATH = SCRIPTS_FORMAL / "dados/calendario/municipais-capitais.json"
PENDENTES_PATH = SCRIPTS_FORMAL / "dados/calendario/pendentes/municipais-capitais.json"
BIN_RUST = SCRIPTS_FORMAL / "prazos/target/release/prazos"

if str(SCRIPTS_FORMAL) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_FORMAL))

import validar_calendario as vc  # noqa: E402

CAPITAIS_OFICIAIS_27: dict[str, tuple[str, str]] = {
    "1100205": ("Porto Velho", "RO"),
    "1200401": ("Rio Branco", "AC"),
    "1302603": ("Manaus", "AM"),
    "1400100": ("Boa Vista", "RR"),
    "1501402": ("Belém", "PA"),
    "1600303": ("Macapá", "AP"),
    "1721000": ("Palmas", "TO"),
    "2111300": ("São Luís", "MA"),
    "2211001": ("Teresina", "PI"),
    "2304400": ("Fortaleza", "CE"),
    "2408102": ("Natal", "RN"),
    "2507507": ("João Pessoa", "PB"),
    "2611606": ("Recife", "PE"),
    "2704302": ("Maceió", "AL"),
    "2800308": ("Aracaju", "SE"),
    "2927408": ("Salvador", "BA"),
    "3106200": ("Belo Horizonte", "MG"),
    "3205309": ("Vitória", "ES"),
    "3304557": ("Rio de Janeiro", "RJ"),
    "3550308": ("São Paulo", "SP"),
    "4106902": ("Curitiba", "PR"),
    "4205407": ("Florianópolis", "SC"),
    "4314902": ("Porto Alegre", "RS"),
    "5002704": ("Campo Grande", "MS"),
    "5103403": ("Cuiabá", "MT"),
    "5208707": ("Goiânia", "GO"),
    "5300108": ("Brasília", "DF"),
}


def _host_oficial(url: str) -> bool:
    host = (urllib.parse.urlsplit(url).hostname or "").lower()
    return host.endswith(".gov.br") or host.endswith(".leg.br")


class TestCalendarioMunicipaisCapitais(unittest.TestCase):
    def setUp(self) -> None:
        self.doc: dict[str, Any] = json.loads(CAPITAIS_PATH.read_text(encoding="utf-8"))
        self.registros: list[dict[str, Any]] = self.doc["registros"]
        self.pend_doc: dict[str, Any] = json.loads(PENDENTES_PATH.read_text(encoding="utf-8"))
        self.pendentes: list[dict[str, Any]] = self.pend_doc["pendentes"]

    def test_validacao_schema_e_cli_conferir(self) -> None:
        self.assertTrue(CAPITAIS_PATH.is_file())
        self.assertEqual(vc.validar_arquivo(CAPITAIS_PATH, repo_root=RAIZ), [])

        proc = subprocess.run(
            [sys.executable, str(SCRIPTS_FORMAL / "validar_calendario.py"), "--conferir", str(CAPITAIS_PATH)],
            capture_output=True,
            text=True,
            cwd=RAIZ,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("ok", proc.stdout.lower())

    def test_cobertura_exaustiva_26_capitais_mais_df(self) -> None:
        self.assertEqual(len(CAPITAIS_OFICIAIS_27), 27)

        cobertas: set[str] = set()
        for reg in self.registros:
            abr = reg["abrangencia"]
            self.assertEqual(abr["escopo"], "municipio_ibge")
            ibge = abr["codigo"]
            self.assertIn(ibge, CAPITAIS_OFICIAIS_27, f"IBGE inesperado fora das 27 capitais: {ibge}")
            cobertas.add(ibge)

        pendentes_ibge: set[str] = set()
        for item in self.pendentes:
            self.assertEqual(
                set(item.keys()),
                {"ibge", "municipio", "uf", "status", "motivo", "portal_oficial"},
            )
            ibge = item["ibge"]
            self.assertIn(ibge, CAPITAIS_OFICIAIS_27, f"IBGE pendente inesperado: {ibge}")
            self.assertNotIn(ibge, pendentes_ibge, f"IBGE pendente duplicado: {ibge}")
            pendentes_ibge.add(ibge)
            mun_esp, uf_esp = CAPITAIS_OFICIAIS_27[ibge]
            self.assertEqual(item["municipio"], mun_esp)
            self.assertEqual(item["uf"], uf_esp)
            self.assertEqual(item["status"], "pendente")
            self.assertTrue(item["motivo"].strip())
            self.assertTrue(vc._validar_url_oficial(item["portal_oficial"]), item["portal_oficial"])
            self.assertTrue(_host_oficial(item["portal_oficial"]), item["portal_oficial"])

        self.assertEqual(cobertas & pendentes_ibge, set(), "capital não pode estar coberta e pendente")
        self.assertEqual(cobertas | pendentes_ibge, set(CAPITAIS_OFICIAIS_27.keys()))
        self.assertEqual(self.pend_doc.get("total_capitais_brasil"), 27)
        self.assertEqual(set(self.pend_doc.get("cobertas_em_municipais_capitais", [])), cobertas)

    def test_zero_registro_sem_fonte_oficial_e_sha256_exato(self) -> None:
        for reg in self.registros:
            norma = reg["norma"]
            self.assertTrue(norma["urn_lexml"].startswith("urn:lex:br:"), reg["id"])
            self.assertTrue(norma["artigo"].strip(), reg["id"])
            self.assertTrue(_host_oficial(norma["link_oficial"]), f"{reg['id']}: {norma['link_oficial']}")
            self.assertEqual(
                norma["sha256_trecho"],
                vc.calcular_sha256_trecho(norma["trecho"]),
                f"{reg['id']}: sha256_trecho divergente",
            )
            arq = norma.get("arquivo_corpus")
            if arq is not None:
                self.assertTrue(arq.startswith("municipais/"), f"{reg['id']}: {arq}")
                alvo = RAIZ / arq
                self.assertTrue(alvo.is_file(), f"{reg['id']}: arquivo ausente {arq}")
                self.assertIn(norma["trecho"], alvo.read_text(encoding="utf-8"), reg["id"])

    def test_normas_do_acervo_apontam_para_arquivo_corpus(self) -> None:
        sp_regs = [r for r in self.registros if r["abrangencia"]["codigo"] == "3550308"]
        self.assertGreaterEqual(len(sp_regs), 5)
        for r in sp_regs:
            self.assertIsNotNone(r["norma"].get("arquivo_corpus"), r["id"])

        for ibge, arq_esp in (
            ("1302603", "municipais/1302603/br-municipal-1302603-lei-organica.md"),
            ("2611606", "municipais/2611606/br-municipal-2611606-lei-organica-1990-04-04.md"),
            ("2800308", "municipais/2800308/br-municipal-2800308-lei-organica-1990.md"),
        ):
            regs_cap = [r for r in self.registros if r["abrangencia"]["codigo"] == ibge]
            self.assertTrue(
                any(r["norma"].get("arquivo_corpus") == arq_esp for r in regs_cap),
                f"esperado arquivo_corpus={arq_esp} para {ibge}",
            )

    def test_compatibilidade_binario_rust_prazos(self) -> None:
        if not BIN_RUST.is_file():
            self.skipTest(f"binário Rust não compilado em {BIN_RUST}")

        # 2026-01-23 (sexta) + 1 dia útil em São Paulo (3550308):
        # 24/01 sáb, 25/01 dom + aniversário SP, 26/01 seg -> vencimento 26/01
        proc = subprocess.run(
            [
                str(BIN_RUST),
                "calcular",
                "--comeco",
                "2026-01-23",
                "--dias",
                "1",
                "--regime",
                "uteis",
                "--municipio",
                "3550308",
                "--calendario",
                str(CAPITAIS_PATH),
            ],
            capture_output=True,
            text=True,
            cwd=RAIZ,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        res = json.loads(proc.stdout)
        self.assertEqual(res["vencimento"], "2026-01-26")

        # 2026-04-12 (domingo) -> começo efetivo prorroga em Fortaleza (2304400) porque 13/04/2026 é feriado do tricentenário!
        proc_for = subprocess.run(
            [
                str(BIN_RUST),
                "calcular",
                "--comeco",
                "2026-04-13",
                "--dias",
                "1",
                "--regime",
                "uteis",
                "--municipio",
                "2304400",
                "--calendario",
                str(CAPITAIS_PATH),
            ],
            capture_output=True,
            text=True,
            cwd=RAIZ,
        )
        self.assertEqual(proc_for.returncode, 0, proc_for.stderr)
        res_for = json.loads(proc_for.stdout)
        self.assertEqual(res_for["comeco_efetivo"], "2026-04-14")
        self.assertEqual(res_for["vencimento"], "2026-04-15")


if __name__ == "__main__":
    unittest.main()
