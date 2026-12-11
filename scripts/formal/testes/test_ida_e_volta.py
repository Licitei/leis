#!/usr/bin/env python3
"""Testes do protocolo e verificador de ida e volta (`Formal.IdaEVolta` + `verificar_ida_e_volta.py`).

Cobre:
- Caso positivo: todas as 10 regras de `regrasTransicao` passam `verificar_ida_e_volta.py --conferir`;
- Caso positivo equivalente: reformulação semanticamente equivalente (`> 2026 e < 2029` para `>= 2027 e <= 2028`)
  passa na prova extensional `denota c1 x = denota c2 x` no kernel Lean;
- Casos negativos: mutar `<= 2028` para `< 2028`, inverter negação de combustível, mutar `cond_ast`
  ou mutar `results/regras-pt.md` faz o verificador / kernel Lean FALHAR.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
VERIFICADOR = REPO / "scripts/formal/verificar_ida_e_volta.py"
REGRAS_PT_MD = REPO / "results/regras-pt.md"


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


def rodar_verificador(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(VERIFICADOR), *args],
        cwd=str(REPO),
        capture_output=True,
        text=True,
        check=False,
    )


class TestIdaEVolta(unittest.TestCase):
    def test_conferir_dez_regras_passa(self) -> None:
        proc = rodar_verificador("--conferir")
        self.assertEqual(
            proc.returncode,
            0,
            f"verificar_ida_e_volta.py --conferir falhou:\nstdout={proc.stdout}\nstderr={proc.stderr}",
        )
        self.assertIn("10 regras conferidas e provadas no kernel Lean", proc.stdout)

    def test_candidata_equivalente_passa_no_kernel(self) -> None:
        candidata = {
            "id": "ec132-adct127-ibs-est",
            "regra_pt": (
                "Se o ano do fato gerador é maior que 2026 e "
                "o ano do fato gerador é menor que 2029 e "
                "o tributo é igual a IBS estadual, "
                "então aplica-se alíquota fixa de 0,05% (5 centésimos de ponto percentual)."
            ),
        }
        with tempfile.TemporaryDirectory(dir=dir_temporario(), prefix="test-iv-") as tmpdir:
            arq = Path(tmpdir) / "candidata_ok.json"
            arq.write_text(json.dumps(candidata, ensure_ascii=False), encoding="utf-8")
            proc = rodar_verificador("--candidata", str(arq))
        self.assertEqual(
            proc.returncode,
            0,
            f"candidata equivalente deveria passar:\nstdout={proc.stdout}\nstderr={proc.stderr}",
        )

    def test_nova_regra_candidata_com_original_e_reconstruida_passa(self) -> None:
        candidata = {
            "id": "regra-nova-teste",
            "original_pt": (
                "Se o tributo é igual a CBS e o ano do fato gerador é maior ou igual a 2027 "
                "e o ano do fato gerador é menor ou igual a 2028, "
                "então aplica-se alíquota fixa de 0,1% (10 centésimos de ponto percentual)."
            ),
            "reconstruida_pt": (
                "Se o ano do fato gerador é maior ou igual a 2027 e "
                "o ano do fato gerador é menor ou igual a 2028 e o tributo é igual a CBS, "
                "então aplica-se alíquota fixa de 0,1% (10 centésimos de ponto percentual)."
            ),
        }
        with tempfile.TemporaryDirectory(dir=dir_temporario(), prefix="test-iv-") as tmpdir:
            arq = Path(tmpdir) / "nova_ok.json"
            arq.write_text(json.dumps(candidata, ensure_ascii=False), encoding="utf-8")
            proc = rodar_verificador("--candidata", str(arq))
        self.assertEqual(
            proc.returncode,
            0,
            f"nova regra com reconstrução equivalente deveria passar:\nstdout={proc.stdout}\nstderr={proc.stderr}",
        )

    def test_mutacao_limite_menor_estrito_2028_falha(self) -> None:
        candidata = {
            "id": "ec132-adct127-ibs-est",
            "regra_pt": (
                "Se o tributo é igual a IBS estadual e o ano do fato gerador é maior ou igual a 2027 "
                "e o ano do fato gerador é menor que 2028, "
                "então aplica-se alíquota fixa de 0,05% (5 centésimos de ponto percentual)."
            ),
        }
        with tempfile.TemporaryDirectory(dir=dir_temporario(), prefix="test-iv-") as tmpdir:
            arq = Path(tmpdir) / "mutada_2028.json"
            arq.write_text(json.dumps(candidata, ensure_ascii=False), encoding="utf-8")
            proc = rodar_verificador("--candidata", str(arq))
        self.assertNotEqual(
            proc.returncode,
            0,
            "mutar `<= 2028` para `< 2028` deveria falhar na prova Lean",
        )

    def test_mutacao_inverter_negacao_combustivel_falha(self) -> None:
        candidata = {
            "id": "lc214-art347",
            "regra_pt": (
                "Se o tributo é igual a CBS e o ano do fato gerador é maior ou igual a 2027 "
                "e o ano do fato gerador é menor ou igual a 2028 "
                "e a operação envolve combustível sujeito ao regime específico (LC 214, arts. 172 a 180) é igual a verdadeiro, "
                "então aplica-se alíquota de referência reduzida em 0,1 ponto percentual (10 centésimos de ponto percentual)."
            ),
        }
        with tempfile.TemporaryDirectory(dir=dir_temporario(), prefix="test-iv-") as tmpdir:
            arq = Path(tmpdir) / "mutada_comb.json"
            arq.write_text(json.dumps(candidata, ensure_ascii=False), encoding="utf-8")
            proc = rodar_verificador("--candidata", str(arq))
        self.assertNotEqual(
            proc.returncode,
            0,
            "inverter negação de combustível em `lc214-art347` deveria falhar na prova Lean",
        )

    def test_mutacao_cond_ast_falha(self) -> None:
        candidata = {
            "id": "ec132-adct127-ibs-est",
            "cond_ast": {
                "no": "e",
                "esq": {
                    "no": "cmp",
                    "op": "=",
                    "esq": {"no": "campo", "id": "tributo"},
                    "dir": {
                        "no": "constante",
                        "valor": {"tipo": "simbolo", "codigo": "ibs_estadual", "rotulo": "IBS estadual"},
                    },
                },
                "dir": {
                    "no": "e",
                    "esq": {
                        "no": "cmp",
                        "op": ">=",
                        "esq": {"no": "campo", "id": "ano"},
                        "dir": {"no": "constante", "valor": {"tipo": "inteiro", "valor": 2027}},
                    },
                    "dir": {
                        "no": "cmp",
                        "op": "<",
                        "esq": {"no": "campo", "id": "ano"},
                        "dir": {"no": "constante", "valor": {"tipo": "inteiro", "valor": 2028}},
                    },
                },
            },
        }
        with tempfile.TemporaryDirectory(dir=dir_temporario(), prefix="test-iv-") as tmpdir:
            arq = Path(tmpdir) / "mutada_ast.json"
            arq.write_text(json.dumps(candidata, ensure_ascii=False), encoding="utf-8")
            proc = rodar_verificador("--candidata", str(arq))
        self.assertNotEqual(
            proc.returncode,
            0,
            "AST mutado (`< 2028`) deveria falhar na prova Lean",
        )

    def test_conferir_falha_se_regras_pt_divergir(self) -> None:
        original = REGRAS_PT_MD.read_text(encoding="utf-8")
        mutado = original.replace("é menor ou igual a 2028", "é menor que 2028", 1)
        self.assertNotEqual(original, mutado)
        with tempfile.TemporaryDirectory(dir=dir_temporario(), prefix="test-iv-") as tmpdir:
            arq = Path(tmpdir) / "regras-pt.md"
            arq.write_text(mutado, encoding="utf-8")
            proc = rodar_verificador("--conferir", "--regras-pt", str(arq))
        self.assertNotEqual(
            proc.returncode,
            0,
            "--conferir deveria falhar quando results/regras-pt.md diverge",
        )

    def test_portugues_invalido_e_cli_regra_id_falham_quando_divergem(self) -> None:
        proc_invalido = rodar_verificador(
            "--regra-id",
            "ec132-adct125-ibs",
            "--regra-pt",
            "Se o tributo for algo desconhecido, então aplica-se nada.",
        )
        self.assertNotEqual(
            proc_invalido.returncode,
            0,
            "português fora da gramática controlada deveria falhar no parser Lean",
        )

        proc_ok = rodar_verificador(
            "--regra-id",
            "ec132-adct125-ibs",
            "--regra-pt",
            (
                "Se o ano do fato gerador é igual a 2026 e o tributo é igual a IBS estadual, "
                "então aplica-se alíquota fixa de 0,1% (10 centésimos de ponto percentual)."
            ),
        )
        self.assertEqual(
            proc_ok.returncode,
            0,
            f"--regra-id com conjunção comutada deveria passar:\nstdout={proc_ok.stdout}\nstderr={proc_ok.stderr}",
        )

    def test_regra_nova_com_original_ast_e_conclusao_passa_e_rejeita_tmp(self) -> None:
        import importlib.util

        spec = importlib.util.spec_from_file_location("_verif_ida", VERIFICADOR)
        assert spec is not None and spec.loader is not None
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        orig_tmpdir = os.environ.get("TMPDIR")
        try:
            os.environ["TMPDIR"] = "/tmp"
            d = mod.dir_temporario()
            tmp_raiz = Path("/tmp").resolve()
            self.assertFalse(d == tmp_raiz or d.is_relative_to(tmp_raiz), f"dir_temporario caiu em /tmp: {d}")
        finally:
            if orig_tmpdir is None:
                os.environ.pop("TMPDIR", None)
            else:
                os.environ["TMPDIR"] = orig_tmpdir

        payload = {
            "id": "regra-nova-original-ast",
            "original_ast": {
                "no": "e",
                "esq": {
                    "no": "cmp",
                    "op": "=",
                    "esq": {"no": "campo", "id": "tributo"},
                    "dir": {
                        "no": "constante",
                        "valor": {"tipo": "simbolo", "codigo": "ibs_estadual", "rotulo": "IBS estadual"},
                    },
                },
                "dir": {
                    "no": "cmp",
                    "op": "=",
                    "esq": {"no": "campo", "id": "ano"},
                    "dir": {"no": "constante", "valor": {"tipo": "inteiro", "valor": 2026}},
                },
            },
            "original_conclusao_pt": "alíquota fixa de 0,1% (10 centésimos de ponto percentual)",
            "reconstruida_pt": (
                "Se o ano do fato gerador é igual a 2026 e o tributo é igual a IBS estadual, "
                "então aplica-se alíquota fixa de 0,1% (10 centésimos de ponto percentual)."
            ),
        }
        with tempfile.TemporaryDirectory(dir=dir_temporario()) as td:
            arq = Path(td) / "cand_ast.json"
            arq.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            proc = rodar_verificador("--candidata", str(arq))
        self.assertEqual(
            proc.returncode,
            0,
            f"original_ast + original_conclusao_pt + reconstruida_pt deveria passar:\nstdout={proc.stdout}\nstderr={proc.stderr}",
        )


if __name__ == "__main__":
    unittest.main()
