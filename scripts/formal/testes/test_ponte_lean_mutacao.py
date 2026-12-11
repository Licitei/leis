import subprocess
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
PONTE = REPO / "scripts/formal/verificar_ponte_lean.py"
LINDB = REPO / "scripts/formal/lean/Formal/Lindb.lean"
ESFERAS = REPO / "scripts/formal/lean/Formal/Esferas.lean"
PRIORIDADE = REPO / "scripts/formal/lean/Formal/Prioridade.lean"


class TestPonteLeanMutacao(unittest.TestCase):
    def _rodar_ponte(self) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(PONTE)],
            cwd=str(REPO),
            capture_output=True,
            text=True,
        )

    def test_ponte_quebra_ao_mutar_valor_45_para_44(self) -> None:
        orig = LINDB.read_text(encoding="utf-8")
        try:
            mutado = orig.replace("def prazoPadraoLindb : Int := 45", "def prazoPadraoLindb : Int := 44", 1)
            self.assertNotEqual(orig, mutado)
            LINDB.write_text(mutado, encoding="utf-8")
            res = self._rodar_ponte()
            self.assertNotEqual(res.returncode, 0, "ponte deveria falhar com prazoPadraoLindb = 44")
        finally:
            LINDB.write_text(orig, encoding="utf-8")

    def test_ponte_quebra_ao_mutar_linha_fonte_lindb(self) -> None:
        orig = LINDB.read_text(encoding="utf-8")
        try:
            mutado = orig.replace('"art. 1º, caput", 7, 7⟩', '"art. 1º, caput", 8, 8⟩', 1)
            self.assertNotEqual(orig, mutado)
            LINDB.write_text(mutado, encoding="utf-8")
            res = self._rodar_ponte()
            self.assertNotEqual(res.returncode, 0, "ponte deveria falhar com linha alterada 7 -> 8")
        finally:
            LINDB.write_text(orig, encoding="utf-8")

    def test_ponte_quebra_ao_mutar_linha_fonte_esferas(self) -> None:
        orig = ESFERAS.read_text(encoding="utf-8")
        try:
            mutado = orig.replace('"art. 24, § 4º", 847, 847⟩', '"art. 24, § 4º", 845, 845⟩', 1)
            self.assertNotEqual(orig, mutado)
            ESFERAS.write_text(mutado, encoding="utf-8")
            res = self._rodar_ponte()
            self.assertNotEqual(res.returncode, 0, "ponte deveria falhar com art. 24 § 4º apontando para L845")
        finally:
            ESFERAS.write_text(orig, encoding="utf-8")

    def test_ponte_quebra_ao_mutar_rotulo_fonte_esferas(self) -> None:
        orig = ESFERAS.read_text(encoding="utf-8")
        try:
            mutado = orig.replace('"art. 24, § 4º", 847, 847⟩', '"art. 24, § 3º", 847, 847⟩', 1)
            self.assertNotEqual(orig, mutado)
            ESFERAS.write_text(mutado, encoding="utf-8")
            res = self._rodar_ponte()
            self.assertNotEqual(res.returncode, 0, "ponte deveria falhar com rótulo alterado em art. 24 § 4º")
        finally:
            ESFERAS.write_text(orig, encoding="utf-8")

    def test_ponte_quebra_ao_mutar_linha_fonte_prioridade(self) -> None:
        orig = PRIORIDADE.read_text(encoding="utf-8")
        try:
            mutado = orig.replace('"art. 55, § 1º", 1288, 1288⟩', '"art. 55, § 1º", 1290, 1290⟩', 1)
            self.assertNotEqual(orig, mutado)
            PRIORIDADE.write_text(mutado, encoding="utf-8")
            res = self._rodar_ponte()
            self.assertNotEqual(res.returncode, 0, "ponte deveria falhar com art. 55 § 1º apontando para L1290")
        finally:
            PRIORIDADE.write_text(orig, encoding="utf-8")

    def test_ponte_quebra_com_excecao_sem_fundamento_ancorado(self) -> None:
        orig = PRIORIDADE.read_text(encoding="utf-8")
        try:
            mutado = orig.replace(
                '⟨"art55-par1-exceto-sem-comprometimento", "art55-par1-regra-geral", fonteLei14133Art55Par1⟩',
                '⟨"art55-par1-exceto-sem-comprometimento", "art55-par1-regra-geral", fonteInventada⟩',
                1,
            )
            self.assertNotEqual(orig, mutado)
            PRIORIDADE.write_text(mutado, encoding="utf-8")
            res = self._rodar_ponte()
            self.assertNotEqual(res.returncode, 0, "ponte deveria falhar com ExcecaoDe usando fundamento não ancorado")
        finally:
            PRIORIDADE.write_text(orig, encoding="utf-8")

    def test_ponte_quebra_ao_trocar_fundamento_valido_incorreto(self) -> None:
        orig = PRIORIDADE.read_text(encoding="utf-8")
        try:
            mutado = orig.replace(
                '⟨"art55-par1-exceto-sem-comprometimento", "art55-par1-regra-geral", fonteLei14133Art55Par1⟩',
                '⟨"art55-par1-exceto-sem-comprometimento", "art55-par1-regra-geral", fonteCFArt22PU⟩',
                1,
            )
            self.assertNotEqual(orig, mutado)
            PRIORIDADE.write_text(mutado, encoding="utf-8")
            res = self._rodar_ponte()
            self.assertNotEqual(res.returncode, 0, "ponte deveria falhar ao trocar por outra fonte válida porém incorreta")
        finally:
            PRIORIDADE.write_text(orig, encoding="utf-8")

    def test_ponte_quebra_ao_remover_entrada_excecao_ou_sintaxe_nao_auditada(self) -> None:
        orig = PRIORIDADE.read_text(encoding="utf-8")
        try:
            removida = orig.replace(
                '  ⟨"cf-art30-II-cede-superior", "cf-art30-II-suplementar-municipal", fonteCFArt30II⟩,\n',
                "",
                1,
            )
            self.assertNotEqual(orig, removida)
            PRIORIDADE.write_text(removida, encoding="utf-8")
            res1 = self._rodar_ponte()
            self.assertNotEqual(res1.returncode, 0, "ponte deveria falhar se uma ExcecaoDe for removida")

            nao_padrao = orig.replace(
                '⟨"art55-par1-exceto-sem-comprometimento", "art55-par1-regra-geral", fonteLei14133Art55Par1⟩',
                'ExcecaoDe.mk "art55-par1-exceto-sem-comprometimento" "art55-par1-regra-geral" fonteLei14133Art55Par1',
                1,
            )
            self.assertNotEqual(orig, nao_padrao)
            PRIORIDADE.write_text(nao_padrao, encoding="utf-8")
            res2 = self._rodar_ponte()
            self.assertNotEqual(res2.returncode, 0, "ponte deveria falhar se houver sintaxe ExcecaoDe não interpretada")

            concat = orig.replace(
                'def excecoesArt55Par1 : List ExcecaoDe := [\n  ⟨"art55-par1-exceto-sem-comprometimento", "art55-par1-regra-geral", fonteLei14133Art55Par1⟩\n]',
                'def excecoesArt55Par1 : List ExcecaoDe := [\n  ⟨"art55-par1-exceto-sem-comprometimento", "art55-par1-regra-geral", fonteLei14133Art55Par1⟩\n] ++ [⟨"x", "y", fonteCFArt22PU⟩]',
                1,
            )
            self.assertNotEqual(orig, concat)
            PRIORIDADE.write_text(concat, encoding="utf-8")
            res3 = self._rodar_ponte()
            self.assertNotEqual(res3.returncode, 0, "ponte deveria falhar ao concatenar lista após ']' com '++'")
        finally:
            PRIORIDADE.write_text(orig, encoding="utf-8")


if __name__ == "__main__":
    unittest.main()
