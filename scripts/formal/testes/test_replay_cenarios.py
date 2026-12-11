#!/usr/bin/env python3
"""Testes do replay determinístico (`scripts/formal/replay_cenarios.py`).

Verifica:
- integridade do manifesto versionado `results/cenarios-reforma.replay.json`
  contra `lean-toolchain`, `lakefile.toml`, os módulos `.lean` e
  `results/cenarios-reforma.json`;
- ausência de caminhos locais (`/home/...`, etc.), chaves voláteis e termos
  proibidos;
- normalização determinística da saída de `lake build` (frio vs. quente);
- mutações negativas: 1 byte alterado em `.lean`, `lean-toolchain`, saída do
  `leanchecker` ou `results/cenarios-reforma.json` deve falhar em `--conferir`.

Uso: python3 -m unittest discover -s scripts/formal/testes -p 'test_*.py'
"""

from __future__ import annotations

import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
SCRIPTS_FORMAL = RAIZ / "scripts/formal"
SCRIPT_REPLAY = SCRIPTS_FORMAL / "replay_cenarios.py"
MANIFESTO_REAL = RAIZ / "results/cenarios-reforma.replay.json"
CENARIOS_REAL = RAIZ / "results/cenarios-reforma.json"

if str(SCRIPTS_FORMAL) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_FORMAL))

import replay_cenarios as replay  # noqa: E402


def _base_tmp() -> Path:
    base = Path(os.environ.get("TMPDIR") or (Path.home() / ".cache/ci-tmp"))
    base.mkdir(parents=True, exist_ok=True)
    return base


def _flip_1_byte(caminho: Path) -> bytes:
    dados = bytearray(caminho.read_bytes())
    assert len(dados) > 0, f"arquivo vazio: {caminho}"
    dados[-1] = ord("X") if dados[-1] != ord("X") else ord("Y")
    original = caminho.read_bytes()
    caminho.write_bytes(bytes(dados))
    return original


def _criar_stub_lake(
    bin_dir: Path,
    saida_cenarios: bytes,
    arquivo_lc_saida: Path,
    arquivo_build_saida: Path,
) -> None:
    bin_dir.mkdir(parents=True, exist_ok=True)
    cenarios_ref = bin_dir / "cenarios_esperado.json"
    cenarios_ref.write_bytes(saida_cenarios)

    stub = bin_dir / "lake"
    stub.write_text(
        f"""#!{sys.executable}
import sys
from pathlib import Path

args = sys.argv[1:]
if args == ["build"]:
    sys.stdout.write(Path({str(arquivo_build_saida)!r}).read_text(encoding="utf-8"))
    sys.exit(0)
if args == ["env", "leanchecker", "--fresh", "--verbose", "Formal"]:
    texto = Path({str(arquivo_lc_saida)!r}).read_text(encoding="utf-8")
    sys.stdout.write(texto)
    sys.exit(0)
if args == ["exe", "--quiet", "cenarios"]:
    sys.stdout.buffer.write(Path({str(cenarios_ref)!r}).read_bytes())
    sys.exit(0)
sys.stderr.write(f"stub lake: comando inesperado: {{args!r}}\\n")
sys.exit(2)
""",
        encoding="utf-8",
    )
    stub.chmod(stub.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


class TestManifestoVersionado(unittest.TestCase):
    def test_manifesto_existe_e_bate_com_entradas_reais(self) -> None:
        self.assertTrue(
            MANIFESTO_REAL.is_file(),
            f"manifesto ausente: {MANIFESTO_REAL.relative_to(RAIZ)}",
        )
        manifesto = json.loads(MANIFESTO_REAL.read_text(encoding="utf-8"))
        self.assertEqual(manifesto.get("versao"), replay.VERSAO_MANIFESTO)

        replay.prevalidar_manifesto_contra_arquivos(manifesto, RAIZ)

        modulos = manifesto["entradas"]["modulos_lean"]
        caminhos = [m["caminho"] for m in modulos]
        self.assertEqual(caminhos, sorted(caminhos), "modulos_lean fora da ordem lexicográfica")
        self.assertIn("scripts/formal/lean/Formal.lean", caminhos)
        self.assertIn("scripts/formal/lean/Formal/CenariosReforma.lean", caminhos)

        etapas = manifesto["etapas"]
        self.assertEqual(etapas["lake_build"]["codigo_saida"], 0)
        self.assertEqual(etapas["leanchecker"]["codigo_saida"], 0)
        self.assertEqual(etapas["leanchecker"]["modulo"], "Formal")
        self.assertIn("replaying Formal", etapas["leanchecker"]["saida_normalizada"])
        self.assertEqual(etapas["cenarios_exe"]["codigo_saida"], 0)
        self.assertEqual(etapas["cenarios_exe"]["sha256"], manifesto["saida_cenarios"]["sha256"])
        self.assertTrue(manifesto["saida_cenarios"]["igual_byte_a_byte"])

    def test_sem_caminhos_locais_volatilidade_ou_termos_proibidos(self) -> None:
        manifesto_texto = MANIFESTO_REAL.read_text(encoding="utf-8")
        script_texto = SCRIPT_REPLAY.read_text(encoding="utf-8")

        self.assertNotIn("/home/", manifesto_texto)
        self.assertNotIn("/Users/", manifesto_texto)
        self.assertNotIn(str(RAIZ), manifesto_texto)
        self.assertNotIn(str(Path.home()), manifesto_texto)

        for rotulo, texto in (("manifesto", manifesto_texto), ("script", script_texto)):
            self.assertNotIn("z" + "3", texto.lower(), rotulo)
            self.assertNotIn("formaliza" + "mos a legislação", texto.lower(), rotulo)
            self.assertNotIn("edi" + "tal", texto.lower(), rotulo)
            self.assertNotIn("licita" + "ção", texto.lower(), rotulo)
            self.assertNotRegex(texto.lower(), r"\bb" + r"ll\b", rotulo)

        self.assertNotRegex(manifesto_texto, r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}")
        manifesto_obj = json.loads(manifesto_texto)
        replay.verificar_sem_caminhos_ou_volatilidade(manifesto_obj, RAIZ)


class TestNormalizacaoReplay(unittest.TestCase):
    def test_normalizacao_lake_build_frio_e_quente_coincidem(self) -> None:
        lean_dir = RAIZ / "scripts/formal/lean"
        saida_fria = (
            "info: formal: no previous manifest, creating one from scratch\n"
            "info: toolchain not updated; already up-to-date\n"
            "✔ [2/30] Built Formal.Auditoria (2.6s)\n"
            "info: Formal/Nucleo.lean:735:0: Formal.Nucleo: 29 teorema(s) declarado(s), axiomas [propext, Quot.sound]\n"
            "info: Formal/ReformaTributaria.lean:451:0: Formal.ReformaTributaria: 13 teorema(s) declarado(s), axiomas [propext,\n"
            " Classical.choice,\n"
            " Quot.sound]\n"
            "Build completed successfully (30 jobs).\n"
        )
        saida_quente = (
            "ℹ [4/30] Replayed Formal.ReformaTributaria\n"
            "info: Formal/ReformaTributaria.lean:451:0: Formal.ReformaTributaria: 13 teorema(s) declarado(s), axiomas [propext,\n"
            " Classical.choice,\n"
            " Quot.sound]\n"
            "ℹ [6/30] Replayed Formal.Nucleo\n"
            "info: Formal/Nucleo.lean:735:0: Formal.Nucleo: 29 teorema(s) declarado(s), axiomas [propext, Quot.sound]\n"
            "Build completed successfully (30 jobs).\n"
        )
        self.assertEqual(
            replay.normalizar_saida_lake_build(saida_fria, "", RAIZ, lean_dir),
            replay.normalizar_saida_lake_build(saida_quente, "", RAIZ, lean_dir),
        )

    def test_normalizacao_remove_caminhos_e_rejeita_volatilidade(self) -> None:
        lean_dir = RAIZ / "scripts/formal/lean"
        bruto = f"/home/alguem/work/Formal/Nucleo.lean {RAIZ}/scripts/formal/lean/Formal.lean {Path.home()}/.elan"
        norm = replay.normalizar_texto(bruto, RAIZ, lean_dir)
        self.assertNotIn("/home/", norm)
        self.assertNotIn(str(RAIZ), norm)
        self.assertNotIn(str(Path.home()), norm)

        with self.assertRaises(replay.ErroReplay):
            replay.verificar_sem_caminhos_ou_volatilidade({"generated_at": "2026-12-10T00:00:00Z"}, RAIZ)
        with self.assertRaises(replay.ErroReplay):
            replay.verificar_sem_caminhos_ou_volatilidade({"saida": "/home/alguem/leis"}, RAIZ)


class TestMutacoesNegativas(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="test-replay-cenarios-", dir=_base_tmp())
        self.raiz = Path(self._tmp.name) / "repo"
        self.lean_dir = self.raiz / "scripts/formal/lean"
        (self.lean_dir / "Formal").mkdir(parents=True)
        (self.raiz / "results").mkdir(parents=True)

        self.toolchain = self.lean_dir / "lean-toolchain"
        self.toolchain.write_text("leanprover/lean4:v4.36.0\n", encoding="utf-8")

        self.lakefile = self.lean_dir / "lakefile.toml"
        self.lakefile.write_text('name = "formal"\n', encoding="utf-8")

        self.formal_lean = self.lean_dir / "Formal.lean"
        self.formal_lean.write_text("import Formal.CenariosReforma\n", encoding="utf-8")

        self.cenarios_lean = self.lean_dir / "Formal/CenariosReforma.lean"
        self.cenarios_lean.write_text("def versaoModelo : Nat := 1\n", encoding="utf-8")

        self.cenarios_json = self.raiz / "results/cenarios-reforma.json"
        self.cenarios_json.write_text('{\n  "cenarios": [{"id": "exemplo"}]\n}\n', encoding="utf-8")

        self.lc_saida = Path(self._tmp.name) / "leanchecker_stdout.txt"
        self.lc_saida.write_text("replaying Formal with --fresh\n", encoding="utf-8")

        self.build_saida = Path(self._tmp.name) / "build_stdout.txt"
        self.build_saida.write_text("Build completed successfully (2 jobs).\n", encoding="utf-8")

        self.bin_dir = Path(self._tmp.name) / "bin"
        _criar_stub_lake(self.bin_dir, self.cenarios_json.read_bytes(), self.lc_saida, self.build_saida)

        self.env = os.environ.copy()
        self.env["PATH"] = f"{self.bin_dir}{os.pathsep}{self.env.get('PATH', '')}"

        gerar = self._rodar_replay("--gerar")
        self.assertEqual(gerar.returncode, 0, gerar.stdout + gerar.stderr)
        conferir = self._rodar_replay("--conferir")
        self.assertEqual(conferir.returncode, 0, conferir.stdout + conferir.stderr)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _rodar_replay(self, modo: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SCRIPT_REPLAY), modo, "--raiz", str(self.raiz)],
            cwd=self.raiz,
            env=self.env,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_mutacao_1_byte_em_modulo_lean_falha(self) -> None:
        _flip_1_byte(self.cenarios_lean)
        res = self._rodar_replay("--conferir")
        self.assertNotEqual(res.returncode, 0, "1 byte alterado em .lean deveria falhar")

    def test_mutacao_1_byte_em_lean_toolchain_falha(self) -> None:
        _flip_1_byte(self.toolchain)
        res = self._rodar_replay("--conferir")
        self.assertNotEqual(res.returncode, 0, "1 byte alterado em lean-toolchain deveria falhar")

    def test_mutacao_1_byte_em_saida_do_leanchecker_falha(self) -> None:
        # Caso 1: saída viva do leanchecker muda em 1 byte
        self.lc_saida.write_text("replaying Formal with --fresH\n", encoding="utf-8")
        res_vivo = self._rodar_replay("--conferir")
        self.assertNotEqual(res_vivo.returncode, 0, "1 byte alterado na saída viva do leanchecker deveria falhar")

        # Restaura saída viva e altera 1 byte no manifesto registrado
        self.lc_saida.write_text("replaying Formal with --fresh\n", encoding="utf-8")
        manifesto_path = self.raiz / "results/cenarios-reforma.replay.json"
        obj = json.loads(manifesto_path.read_text(encoding="utf-8"))
        obj["etapas"]["leanchecker"]["saida_normalizada"] = "replaying Formal with --fresH"
        manifesto_path.write_text(replay.serializar_manifesto(obj), encoding="utf-8")
        res_manifesto = self._rodar_replay("--conferir")
        self.assertNotEqual(
            res_manifesto.returncode,
            0,
            "1 byte alterado na saída registrada do leanchecker deveria falhar",
        )

    def test_mutacao_1_byte_em_cenarios_reforma_json_falha(self) -> None:
        _flip_1_byte(self.cenarios_json)
        res = self._rodar_replay("--conferir")
        self.assertNotEqual(res.returncode, 0, "1 byte alterado em cenarios-reforma.json deveria falhar")

        # Mesmo atualizando o hash no manifesto, a comparação byte a byte contra o binário deve falhar
        manifesto_path = self.raiz / "results/cenarios-reforma.replay.json"
        obj = json.loads(manifesto_path.read_text(encoding="utf-8"))
        meta = replay.sha256_bytes(self.cenarios_json.read_bytes())
        obj["saida_cenarios"].update(meta)
        obj["etapas"]["cenarios_exe"].update(meta)
        manifesto_path.write_text(replay.serializar_manifesto(obj), encoding="utf-8")
        res_exe = self._rodar_replay("--conferir")
        self.assertNotEqual(
            res_exe.returncode,
            0,
            "divergência byte a byte contra `lake exe --quiet cenarios` deveria falhar",
        )

    def test_novo_modulo_lean_nao_registrado_falha(self) -> None:
        (self.lean_dir / "Formal/Extra.lean").write_text("def extra : Nat := 1\n", encoding="utf-8")
        res = self._rodar_replay("--conferir")
        self.assertNotEqual(res.returncode, 0, "novo arquivo .lean fora do manifesto deveria falhar")

    def test_mutacao_1_byte_em_lakefile_falha_e_dot_lake_ignorado(self) -> None:
        dot_lake = self.lean_dir / ".lake/packages/fake/Ignorado.lean"
        dot_lake.parent.mkdir(parents=True, exist_ok=True)
        dot_lake.write_text("def ignorado : Nat := 0\n", encoding="utf-8")
        res_ok = self._rodar_replay("--conferir")
        self.assertEqual(res_ok.returncode, 0, f".lake deveria ser ignorado: {res_ok.stderr}")

        _flip_1_byte(self.lean_dir / "lakefile.toml")
        res_fail = self._rodar_replay("--conferir")
        self.assertNotEqual(res_fail.returncode, 0, "1 byte alterado em lakefile.toml deveria falhar")

    def test_saida_inesperada_leanchecker_ou_x_built_com_exit_zero_falha_no_gerar(self) -> None:
        self.lc_saida.write_text(
            "replaying Formal with --fresh\nwarning: unexpected axiom\n", encoding="utf-8"
        )
        res_lc = self._rodar_replay("--gerar")
        self.assertNotEqual(
            res_lc.returncode, 0, "saída inesperada do leanchecker com exit 0 deveria falhar em --gerar"
        )

        self.lc_saida.write_text("replaying Formal with --fresh\n", encoding="utf-8")
        self.build_saida.write_text(
            "✖ [1/2] Built Formal.Nucleo\nBuild completed successfully (2 jobs).\n", encoding="utf-8"
        )
        res_bld = self._rodar_replay("--gerar")
        self.assertNotEqual(
            res_bld.returncode, 0, "linha ✖ Built com exit 0 deveria falhar em --gerar"
        )


if __name__ == "__main__":
    unittest.main()
