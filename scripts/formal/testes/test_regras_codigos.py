#!/usr/bin/env python3
"""Testes unitários e de mutação para regras-codigos.json e regras-schema.json.

Uso:
    python3 -m unittest scripts/formal/testes/test_regras_codigos.py -v
"""

from __future__ import annotations

import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parents[3]
SCRIPTS_FORMAL = RAIZ / "scripts/formal"
REGRAS_PATH = SCRIPTS_FORMAL / "dados/calendario/regras-codigos.json"
SCHEMA_PATH = SCRIPTS_FORMAL / "dados/calendario/regras-schema.json"
SCRIPT = SCRIPTS_FORMAL / "validar_calendario.py"

if str(SCRIPTS_FORMAL) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_FORMAL))

import validar_calendario as vc  # noqa: E402


def _base_tmp() -> Path:
    base = Path(os.environ.get("TMPDIR") or (Path.home() / ".cache/ci-tmp"))
    base.mkdir(parents=True, exist_ok=True)
    return base


class TestRegrasSchema(unittest.TestCase):
    def test_schema_existe_draft_2020_12_e_additional_properties_false(self) -> None:
        self.assertTrue(SCHEMA_PATH.is_file())
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        self.assertEqual(schema.get("$schema"), "https://json-schema.org/draft/2020-12/schema")
        self.assertEqual(schema["properties"]["versao_schema"]["const"], 1)

        objetos = 0

        def caminhar(no: object, caminho: str) -> None:
            nonlocal objetos
            if isinstance(no, dict):
                if no.get("type") == "object":
                    objetos += 1
                    self.assertIs(no.get("additionalProperties"), False, caminho)
                for k, v in no.items():
                    caminhar(v, f"{caminho}.{k}")
            elif isinstance(no, list):
                for i, item in enumerate(no):
                    caminhar(item, f"{caminho}[{i}]")

        caminhar(schema, "regras-schema")
        self.assertGreaterEqual(objetos, 4)


class TestRegrasCodigosDadosReais(unittest.TestCase):
    def setUp(self) -> None:
        self.doc = json.loads(REGRAS_PATH.read_text(encoding="utf-8"))
        self.regras: list[dict[str, Any]] = self.doc["regras"]
        self.por_id: dict[str, dict[str, Any]] = {r["id"]: r for r in self.regras}

    def test_regras_codigos_json_valido_integralmente(self) -> None:
        self.assertTrue(REGRAS_PATH.is_file())
        erros = vc.validar_regras_codigos_arquivo(REGRAS_PATH, repo_root=RAIZ)
        self.assertEqual(erros, [], "\n".join(erros))

    def test_todos_os_seis_codigos_e_dispositivos_presentes(self) -> None:
        codigos = {r["codigo"] for r in self.regras}
        self.assertEqual(codigos, {"cpc", "clt", "jec", "cpp", "lei_9784", "paf"})

        esperados = {
            "cpc-geral-dias-uteis",
            "cpc-art-229-dobra-litisconsortes",
            "cpc-art-180-dobra-mp",
            "cpc-art-183-dobra-fazenda",
            "cpc-art-186-dobra-defensoria",
            "cpc-art-224-par2-dje",
            "lei-11419-art-4-dje",
            "cpc-art-231-termo-inicial",
            "cpc-art-1003-par5-recursos",
            "cpc-art-1023-embargos-declaracao",
            "clt-art-775-dias-uteis",
            "jec-art-12-a-dias-uteis",
            "cpp-art-798-dias-corridos",
            "cpp-art-798-a-suspensao-recesso",
            "lei-9784-art-66-dias-corridos",
            "paf-dec-70235-art-5-dias-corridos",
        }
        self.assertTrue(esperados.issubset(set(self.por_id)), esperados - set(self.por_id))

    def test_regimes_multiplicadores_e_prazos_padrao(self) -> None:
        for rid in (
            "cpc-art-229-dobra-litisconsortes",
            "cpc-art-180-dobra-mp",
            "cpc-art-183-dobra-fazenda",
            "cpc-art-186-dobra-defensoria",
        ):
            self.assertEqual(self.por_id[rid]["multiplicador"], 2, rid)
            self.assertEqual(self.por_id[rid]["regime"], "uteis", rid)

        self.assertTrue(self.por_id["cpc-art-229-dobra-litisconsortes"]["regras_especiais"]["exige_autos_fisicos"])
        self.assertEqual(self.por_id["cpc-art-1003-par5-recursos"]["prazo_padrao_dias"], 15)
        self.assertEqual(self.por_id["cpc-art-1023-embargos-declaracao"]["prazo_padrao_dias"], 5)
        self.assertEqual(self.por_id["clt-art-775-dias-uteis"]["regime"], "uteis")
        self.assertEqual(self.por_id["jec-art-12-a-dias-uteis"]["regime"], "uteis")
        self.assertEqual(self.por_id["cpp-art-798-dias-corridos"]["regime"], "corridos")
        self.assertFalse(self.por_id["cpp-art-798-dias-corridos"]["regras_especiais"]["prorroga_comeco"])
        self.assertTrue(self.por_id["cpp-art-798-a-suspensao-recesso"]["regras_especiais"]["suspensao_recesso_20_12_20_01"])
        self.assertEqual(self.por_id["lei-9784-art-66-dias-corridos"]["regime"], "corridos")
        self.assertEqual(self.por_id["paf-dec-70235-art-5-dias-corridos"]["regime"], "corridos")
        self.assertTrue(self.por_id["paf-dec-70235-art-5-dias-corridos"]["regras_especiais"]["prorroga_comeco"])

    def test_todas_as_normas_conferem_sha256_e_linhas_literais_em_federal(self) -> None:
        for r in self.regras:
            norma = r["norma"]
            arq = RAIZ / norma["arquivo_corpus"]
            self.assertTrue(arq.is_file(), f"{r['id']}: arquivo ausente {arq}")
            linhas = arq.read_text(encoding="utf-8").splitlines()
            span = "\n".join(linhas[norma["linha_inicio"] - 1 : norma["linha_fim"]])
            self.assertIn(norma["trecho"], span, f"{r['id']}: trecho não encontrado nas linhas")
            self.assertEqual(
                norma["sha256_trecho"],
                vc.calcular_sha256_trecho(norma["trecho"]),
                f"{r['id']}: sha256 divergente",
            )


class TestRegrasCodigosNegativos(unittest.TestCase):
    def setUp(self) -> None:
        self.doc = json.loads(REGRAS_PATH.read_text(encoding="utf-8"))

    def test_sha256_divergente_falha(self) -> None:
        mut = copy.deepcopy(self.doc)
        mut["regras"][0]["norma"]["sha256_trecho"] = "0" * 64
        erros = vc.validar_regras_codigos_documento(mut, repo_root=RAIZ)
        self.assertTrue(any("sha256_trecho" in e for e in erros), erros)

    def test_linha_errada_falha(self) -> None:
        mut = copy.deepcopy(self.doc)
        mut["regras"][0]["norma"]["linha_inicio"] = 1
        mut["regras"][0]["norma"]["linha_fim"] = 5
        erros = vc.validar_regras_codigos_documento(mut, repo_root=RAIZ)
        self.assertTrue(any("não encontrado literalmente" in e for e in erros), erros)

    def test_trecho_inventado_falha(self) -> None:
        mut = copy.deepcopy(self.doc)
        trecho = "Texto inventado fora do corpus"
        mut["regras"][0]["norma"]["trecho"] = trecho
        mut["regras"][0]["norma"]["sha256_trecho"] = vc.calcular_sha256_trecho(trecho)
        erros = vc.validar_regras_codigos_documento(mut, repo_root=RAIZ)
        self.assertTrue(any("não encontrado literalmente" in e for e in erros), erros)

    def test_codigo_invalido_multiplicador_e_id_duplicado_falham(self) -> None:
        mut = copy.deepcopy(self.doc)
        mut["regras"][0]["codigo"] = "desconhecido"
        mut["regras"][1]["multiplicador"] = 3
        mut["regras"].append(copy.deepcopy(mut["regras"][2]))
        erros = vc.validar_regras_codigos_documento(mut, repo_root=RAIZ)
        self.assertTrue(any("codigo" in e for e in erros), erros)
        self.assertTrue(any("multiplicador" in e for e in erros), erros)
        self.assertTrue(any("duplicado" in e for e in erros), erros)

    def test_cli_regras_fixture_invalida_falha(self) -> None:
        mut = copy.deepcopy(self.doc)
        mut["regras"][0]["norma"]["sha256_trecho"] = "f" * 64
        with tempfile.TemporaryDirectory(dir=_base_tmp()) as tmp:
            arq = Path(tmp) / "regras_ruins.json"
            arq.write_text(json.dumps(mut), encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(SCRIPT), "--conferir", "--regras", str(arq)],
                capture_output=True,
                text=True,
                cwd=RAIZ,
            )
            self.assertEqual(proc.returncode, 1)
            self.assertIn("sha256_trecho", proc.stderr)


if __name__ == "__main__":
    unittest.main()
