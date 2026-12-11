"""Testes da demo reprodutível `demo_lint_pl.py` e dos fixtures de `lint-pl`.

Uso: python3 -m unittest discover -s scripts/formal/testes -p 'test_*.py'
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(RAIZ / "scripts/formal"))
import demo_lint_pl as demo  # noqa: E402


def _base_tmp() -> Path:
    base = Path(os.environ.get("TMPDIR") or (Path.home() / ".cache/ci-tmp"))
    base.mkdir(parents=True, exist_ok=True)
    return base


class TestDemoUnitario(unittest.TestCase):
    def test_pl_demo_marcado_como_ficticio(self) -> None:
        cabeca = "\n".join(demo.PL_FICTICIO.splitlines()[:4])
        self.assertIn("FICTÍCIO", cabeca)
        self.assertIn("EXEMPLO SINTÉTICO", cabeca)

    def test_workdir_padrao_respeita_tmpdir_ou_cache_ci(self) -> None:
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertNotEqual(demo.workdir_padrao().parent, Path("/tmp"))
        with mock.patch.dict(os.environ, {"TMPDIR": "/var/tmp/teste"}, clear=True):
            self.assertEqual(demo.workdir_padrao(), Path("/var/tmp/teste/leis-formal-demo-lint-pl"))

    def test_validar_resultados_detecta_divergencia(self) -> None:
        ruim_jsonl = json.dumps({"ordem": 1}) + "\n"
        falhas = demo.validar_resultados("(vigencia_certificada: false)", ruim_jsonl)
        self.assertTrue(falhas)

    def test_novos_fixtures_marcados_como_ficticios(self) -> None:
        pl_dir = RAIZ / "scripts/formal/testes/pl"
        for nome in (
            "pl-06-lacuna-e-reuso.txt",
            "pl-07-extenso-e-condicao.txt",
            "pl-08-estrutura-e-rotulo.txt",
            "pl-09-remissao-externa.txt",
            "pl-10-veto-e-duplicata.txt",
        ):
            primeira = (pl_dir / nome).read_text(encoding="utf-8").splitlines()[0]
            self.assertIn("FICTÍCIO", primeira, nome)
            self.assertIn("sintético", primeira, nome)

    def test_demo_md_tem_links_validos_e_nao_menciona_z3(self) -> None:
        doc = RAIZ / "scripts/formal/DEMO-LINT-PL.md"
        texto = doc.read_text(encoding="utf-8")
        self.assertNotIn("Z3", texto)
        self.assertIn("vigencia_certificada: false", texto)
        import re

        for alvo in re.findall(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", texto):
            if re.match(r"[a-z]+:", alvo):
                continue
            self.assertTrue((doc.parent / alvo).exists(), f"link quebrado em DEMO-LINT-PL.md: {alvo}")


class TestDemoIntegracao(unittest.TestCase):
    def test_demo_conferir_e_formatos(self) -> None:
        formal = demo.encontrar_binario(RAIZ, None)
        with tempfile.TemporaryDirectory(prefix="test-demo-lint-pl-", dir=_base_tmp()) as td:
            wd = Path(td)
            self.assertEqual(demo.conferir(formal, RAIZ, wd / "conf", demo.DATA_BASE_PADRAO), 0)

            out_dir = wd / "exec"
            _, md_out, jsonl_out = demo.executar_demo(formal, RAIZ, out_dir)
            self.assertTrue(md_out.is_file())
            self.assertTrue(jsonl_out.is_file())
            falhas = demo.validar_resultados(
                md_out.read_text(encoding="utf-8"),
                jsonl_out.read_text(encoding="utf-8"),
            )
            self.assertEqual(falhas, [])

            resumo = subprocess.run(
                [
                    sys.executable,
                    str(RAIZ / "scripts/formal/demo_lint_pl.py"),
                    "--workdir",
                    str(out_dir),
                    "--binario",
                    str(formal),
                    "--formato",
                    "resumo",
                ],
                cwd=RAIZ,
                capture_output=True,
                text=True,
            )
            self.assertEqual(resumo.returncode, 0, resumo.stderr)
            self.assertIn("Instruções: 6 | Achados: 11", resumo.stdout)
            # Garante que o scan mínimo não materializou o grafo-piloto de dezenas de MiB
            grafo_home = out_dir / "home/.cache/ci-tmp/leis-formal/grafo/grafo-versoes.jsonl"
            self.assertTrue(grafo_home.is_file(), f"esperado {grafo_home}")
            self.assertEqual(grafo_home.stat().st_size, 0)

    def test_conferir_com_workdir_relativo_fora_da_raiz(self) -> None:
        formal = demo.encontrar_binario(RAIZ, None)
        with tempfile.TemporaryDirectory(prefix="test-demo-rel-", dir=_base_tmp()) as td:
            cwd_externo = Path(td)
            proc = subprocess.run(
                [
                    sys.executable,
                    str(RAIZ / "scripts/formal/demo_lint_pl.py"),
                    "--raiz",
                    str(RAIZ),
                    "--binario",
                    str(formal),
                    "--workdir",
                    "reltest",
                    "--conferir",
                ],
                cwd=cwd_externo,
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("ok: demo lint-pl determinística", proc.stdout)

    def test_fixtures_pl_passam_100_por_cento(self) -> None:
        formal = demo.encontrar_binario(RAIZ, None)
        with tempfile.TemporaryDirectory(prefix="test-fixtures-pl-", dir=_base_tmp()) as td:
            wd = Path(td)
            proc = subprocess.run(
                [
                    sys.executable,
                    str(RAIZ / "scripts/formal/testes/pl/conferir.py"),
                    str(formal),
                    str(wd / "grafo"),
                    str(wd / "saida"),
                ],
                cwd=RAIZ,
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("ok: 10 fixtures conferidos", proc.stdout)


if __name__ == "__main__":
    unittest.main()
