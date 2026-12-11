#!/usr/bin/env python3
"""Confere enunciados protegidos (Formal/Enunciados/) via `lake comparator`.

Verifica:
- cobertura 1:1 de todos os teoremas públicos dos 5 módulos protegidos
  (Lindb, Licitacoes, DispensaMEEPP, Esferas, ReformaTributaria) entre
  `Formal/*.lean`, `Formal/Enunciados/*.lean` e `comparator.json`;
- aprovação do `lake comparator` sobre o projeto real;
- testes negativos (em cópia isolada fora de `/tmp`): afrouxar enunciado,
  adulterar definição, usar axioma proibido ou deixar `sorry` fazem
  `lake comparator` falhar com código != 0.

Uso: python3 -m unittest scripts/formal/testes/test_enunciados_protegidos.py
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
LEAN_DIR = REPO / "scripts/formal/lean"
COMPARATOR_JSON = LEAN_DIR / "comparator.json"
MODULOS_PROTEGIDOS = (
    "Lindb",
    "Licitacoes",
    "DispensaMEEPP",
    "Esferas",
    "ReformaTributaria",
)
AXIOMAS_PERMITIDOS = ["propext", "Quot.sound", "Classical.choice"]
RE_TEOREMA_PUBLICO = re.compile(r"^theorem\s+(\w+)\b", re.M)


def localizar_lake() -> str:
    encontrado = shutil.which("lake")
    if encontrado:
        return encontrado
    elan_lake = Path.home() / ".elan/bin/lake"
    if elan_lake.is_file():
        return str(elan_lake)
    raise AssertionError("executável `lake` não encontrado no PATH nem em ~/.elan/bin/lake")


def env_com_elan() -> dict[str, str]:
    env = os.environ.copy()
    elan_bin = str(Path.home() / ".elan/bin")
    if elan_bin not in env.get("PATH", "").split(os.pathsep):
        env["PATH"] = f"{elan_bin}{os.pathsep}{env.get('PATH', '')}"
    return env


def base_temporaria() -> Path:
    tmpdir = os.environ.get("TMPDIR")
    tmp_root = Path("/tmp").resolve()
    if tmpdir:
        p = Path(tmpdir).resolve()
        if p != tmp_root and not p.is_relative_to(tmp_root):
            p.mkdir(parents=True, exist_ok=True)
            return p
    cache_tmp = Path.home() / ".cache/ci-tmp"
    cache_tmp.mkdir(parents=True, exist_ok=True)
    return cache_tmp


def rodar_comparator(workdir: Path, config: Path | None = None) -> subprocess.CompletedProcess[str]:
    cmd = [localizar_lake(), "comparator"]
    if config is not None:
        cmd.extend(["--config", str(config)])
    return subprocess.run(
        cmd,
        cwd=workdir,
        env=env_com_elan(),
        capture_output=True,
        text=True,
        check=False,
    )


class TestEnunciadosProtegidos(unittest.TestCase):
    _tmpdir: tempfile.TemporaryDirectory[str]
    _copia: Path
    _cfg_neg: Path
    _lindb_orig: str

    @classmethod
    def setUpClass(cls) -> None:
        cls._tmpdir = tempfile.TemporaryDirectory(
            prefix="leis-comparator-",
            dir=str(base_temporaria()),
        )
        cls._copia = Path(cls._tmpdir.name) / "lean"
        shutil.copytree(
            LEAN_DIR,
            cls._copia,
            ignore=shutil.ignore_patterns(".lake"),
        )
        cls._cfg_neg = cls._copia / "comparator-neg.json"
        cls._cfg_neg.write_text(
            json.dumps(
                {
                    "challenge_module": "Formal.Enunciados.Lindb",
                    "solution_module": "Formal.Lindb",
                    "theorem_names": ["Formal.Lindb.vigencia_lc95_art8par1"],
                    "definition_names": [],
                    "permitted_axioms": AXIOMAS_PERMITIDOS,
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        cls._lindb_orig = (cls._copia / "Formal/Lindb.lean").read_text(encoding="utf-8")

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmpdir.cleanup()

    def _restaurar_lindb(self) -> None:
        (self._copia / "Formal/Lindb.lean").write_text(self._lindb_orig, encoding="utf-8")

    def test_cobertura_completa_enunciados_e_comparator(self) -> None:
        self.assertTrue(COMPARATOR_JSON.is_file(), "comparator.json ausente")
        cfg = json.loads(COMPARATOR_JSON.read_text(encoding="utf-8"))

        self.assertEqual(cfg.get("challenge_module"), "Formal.Enunciados")
        self.assertEqual(cfg.get("solution_module"), "Formal")
        self.assertEqual(cfg.get("permitted_axioms"), AXIOMAS_PERMITIDOS)

        esperados: list[str] = []
        for mod in MODULOS_PROTEGIDOS:
            src_prova = (LEAN_DIR / f"Formal/{mod}.lean").read_text(encoding="utf-8")
            arq_enunc = LEAN_DIR / f"Formal/Enunciados/{mod}.lean"
            self.assertTrue(arq_enunc.is_file(), f"enunciado ausente: {arq_enunc}")
            src_enunc = arq_enunc.read_text(encoding="utf-8")

            thms_prova = RE_TEOREMA_PUBLICO.findall(src_prova)
            thms_enunc = RE_TEOREMA_PUBLICO.findall(src_enunc)
            self.assertEqual(
                thms_prova,
                thms_enunc,
                f"lista de teoremas públicos diverge em Formal/{mod}.lean vs Formal/Enunciados/{mod}.lean",
            )
            self.assertGreater(len(thms_prova), 0, f"nenhum teorema público em {mod}")
            esperados.extend(f"Formal.{mod}.{t}" for t in thms_prova)

        self.assertEqual(
            cfg.get("theorem_names"),
            esperados,
            "comparator.json deve listar exatamente todos os teoremas públicos dos 5 módulos protegidos",
        )

    def test_comparator_aceita_projeto_real(self) -> None:
        res = rodar_comparator(LEAN_DIR)
        self.assertEqual(
            res.returncode,
            0,
            f"`lake comparator` falhou no projeto real:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}",
        )
        self.assertIn("Your solution is okay!", res.stdout)

    def test_comparator_rejeita_enunciado_afrouxado(self) -> None:
        self._restaurar_lindb()
        alvo = self._copia / "Formal/Lindb.lean"
        original = (
            "theorem vigencia_lc95_art8par1 (p n : Int) :\n"
            "    inicioVigenciaVacatio p n = p + n := by\n"
            "  unfold inicioVigenciaVacatio ultimoDiaVacatio\n"
            "  omega"
        )
        afrouxado = (
            "theorem vigencia_lc95_art8par1 (p n : Int) :\n"
            "    inicioVigenciaVacatio p n = inicioVigenciaVacatio p n := by\n"
            "  rfl"
        )
        self.assertIn(original, self._lindb_orig)
        alvo.write_text(self._lindb_orig.replace(original, afrouxado, 1), encoding="utf-8")
        try:
            res = rodar_comparator(self._copia, self._cfg_neg)
            self.assertEqual(
                res.returncode,
                1,
                f"enunciado afrouxado deveria ser rejeitado (exit 1), obtido {res.returncode}:\n{res.stdout}\n{res.stderr}",
            )
            self.assertIn("do not match", res.stderr)
        finally:
            self._restaurar_lindb()

    def test_comparator_rejeita_definicao_adulterada(self) -> None:
        self._restaurar_lindb()
        alvo = self._copia / "Formal/Lindb.lean"
        original = (
            "def ultimoDiaVacatio (publicacao prazoDias : Int) : Int :=\n"
            "  publicacao + prazoDias - 1"
        )
        adulterado = (
            "def ultimoDiaVacatio (publicacao prazoDias : Int) : Int :=\n"
            "  publicacao + prazoDias - 1 + 0"
        )
        self.assertIn(original, self._lindb_orig)
        alvo.write_text(self._lindb_orig.replace(original, adulterado, 1), encoding="utf-8")
        try:
            res = rodar_comparator(self._copia, self._cfg_neg)
            self.assertEqual(
                res.returncode,
                1,
                f"definição adulterada deveria ser rejeitada (exit 1), obtido {res.returncode}:\n{res.stdout}\n{res.stderr}",
            )
            self.assertIn("does not match", res.stderr)
            self.assertIn("Formal.Lindb.ultimoDiaVacatio", res.stderr)
        finally:
            self._restaurar_lindb()

    def test_comparator_rejeita_axioma_proibido(self) -> None:
        self._restaurar_lindb()
        alvo = self._copia / "Formal/Lindb.lean"
        original = (
            "theorem vigencia_lc95_art8par1 (p n : Int) :\n"
            "    inicioVigenciaVacatio p n = p + n := by\n"
            "  unfold inicioVigenciaVacatio ultimoDiaVacatio\n"
            "  omega"
        )
        com_axioma = (
            "axiom atalhoProibido : ∀ p n : Int, inicioVigenciaVacatio p n = p + n\n\n"
            "theorem vigencia_lc95_art8par1 (p n : Int) :\n"
            "    inicioVigenciaVacatio p n = p + n :=\n"
            "  atalhoProibido p n"
        )
        self.assertIn(original, self._lindb_orig)
        # Remove `#auditar_axiomas` para garantir que a rejeição venha do `lake comparator`,
        # mesmo se alguém tentasse silenciar a auditoria interna do módulo.
        mutado = self._lindb_orig.replace(original, com_axioma, 1).replace("#auditar_axiomas", "")
        alvo.write_text(mutado, encoding="utf-8")
        try:
            res = rodar_comparator(self._copia, self._cfg_neg)
            self.assertEqual(
                res.returncode,
                1,
                f"axioma proibido deveria ser rejeitado (exit 1), obtido {res.returncode}:\n{res.stdout}\n{res.stderr}",
            )
            self.assertIn("atalhoProibido", res.stderr)
        finally:
            self._restaurar_lindb()

    def test_comparator_rejeita_sorry(self) -> None:
        self._restaurar_lindb()
        alvo = self._copia / "Formal/Lindb.lean"
        original = (
            "theorem vigencia_lc95_art8par1 (p n : Int) :\n"
            "    inicioVigenciaVacatio p n = p + n := by\n"
            "  unfold inicioVigenciaVacatio ultimoDiaVacatio\n"
            "  omega"
        )
        com_sorry = (
            "theorem vigencia_lc95_art8par1 (p n : Int) :\n"
            "    inicioVigenciaVacatio p n = p + n := by\n"
            "  sorry"
        )
        self.assertIn(original, self._lindb_orig)
        mutado = self._lindb_orig.replace(original, com_sorry, 1).replace("#auditar_axiomas", "")
        alvo.write_text(mutado, encoding="utf-8")
        try:
            res = rodar_comparator(self._copia, self._cfg_neg)
            self.assertEqual(
                res.returncode,
                1,
                f"prova com sorry deveria ser rejeitada (exit 1), obtido {res.returncode}:\n{res.stdout}\n{res.stderr}",
            )
            self.assertIn("sorryAx", res.stderr)
        finally:
            self._restaurar_lindb()


if __name__ == "__main__":
    unittest.main()
