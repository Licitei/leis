"""Testes de exportar_erros.py e cobertura.py (só biblioteca padrão).

Uso: python3 -m unittest discover -s scripts/formal/testes -p 'test_*.py'
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(RAIZ / "scripts/formal"))
import exportar_erros as ex  # noqa: E402
import cobertura  # noqa: E402  (exportar_erros já pôs scripts/acervo no path)

ACERVO = {
    "normas_total": 3,
    "normas_por_esfera": {"federal": 1, "estaduais": 1, "municipais": 1},
    "normas_por_uf": {"estaduais": {"MG": 1}, "municipais": {"SP": 1}},
    "municipios_com_normas": 1,
    "ufs_estaduais_com_normas": 1,
    "normas_por_ano": {"federal": {"2025": 1}, "estaduais": {"sem data no nome": 1}, "municipais": {"2020": 1}},
}


def registro(tipo: str, veredito: str, n: int, origem: str | None = None, palavras_por: str | None = None) -> dict:
    r = {
        "id": n, "tipo": tipo, "esfera": "federal", "norma_arquivo": f"federal/n{n}.md",
        "trecho": f"t{n}", "veredito": veredito, "fonte_url": "https://exemplo.gov.br",
        "evidencia": "e", "origem": origem,
    }
    if palavras_por is not None:
        r["palavras_por"] = palavras_por
    return r


REGISTROS = [
    registro("data-impossivel", "confirmado", 0, "lei", "redacao-original"),
    registro("condicao-impossivel", "confirmado", 1),
    registro("extenso-divergente", "erro-de-captura", 2),
]


class Metodo(unittest.TestCase):
    def test_kani_nao_e_metodo_de_achado(self):
        self.assertEqual(ex.metodo("data-impossivel"), "regex")
        self.assertNotIn("regex+Kani", set(ex.METODO.values()) | set(ex.METODO_DESCRICAO))

    def test_so_condicoes_e_faixas_tem_smt(self):
        smt = {t for t, m in ex.METODO.items() if m == "SMT"}
        self.assertTrue(all(t == "condicao-impossivel" or t.startswith("faixas-") for t in smt))


class Marcadores(unittest.TestCase):
    def test_avaliacao_readme_e_conferido(self):
        self.assertIn(ex.RAIZ / "scripts/formal/avaliacao/README.md", ex.READMES)

    def test_marcador_divergente_e_chave_inexistente(self):
        c = ex.contar(REGISTROS, ACERVO, {})
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            md = raiz / "README.md"
            md.write_text(
                "<!-- n:dourado.registros -->3<!-- /n --> "
                "<!-- n:erros_confirmados.registros -->9<!-- /n --> "
                "<!-- n:nao.existe -->1<!-- /n -->",
                encoding="utf-8",
            )
            with mock.patch.object(ex, "READMES", [md]), mock.patch.object(ex, "RAIZ", raiz):
                problemas = ex.conferir_marcadores(c)
                self.assertEqual(len(problemas), 2, problemas)
                ex.preencher_marcadores(c)
                self.assertIn("<!-- n:erros_confirmados.registros -->2<!-- /n -->", md.read_text(encoding="utf-8"))


class ErrosMd(unittest.TestCase):
    def test_sem_status_fica_nao_informada(self):
        c = ex.contar(REGISTROS, ACERVO, {})
        md = ex.gerar_erros_md(c, ex.linhas_csv(REGISTROS, {}))
        self.assertIn("| `nao-informada` | 2 |", md)
        self.assertNotIn("regex+Kani", md)
        self.assertIn("`erro-de-captura` (1 registros)", md)

    def test_status_na_coluna_e_na_contagem(self):
        status = {"federal/n0.md": "revogada"}
        c = ex.contar(REGISTROS, ACERVO, status)
        md = ex.gerar_erros_md(c, ex.linhas_csv(REGISTROS, status))
        self.assertIn("Status da norma |", md)
        self.assertIn("| regex | revogada |", md)
        self.assertEqual(c["erros_confirmados"]["status_norma"], {"nao-informada": 1, "revogada": 1})

    def test_csv_mantem_coluna_de_status(self):
        cabecalho = ex.gerar_csv(ex.linhas_csv(REGISTROS, {})).splitlines()[0]
        self.assertIn("status_norma", cabecalho)
        self.assertIn("palavras_por", cabecalho)

    def test_palavras_por_na_contagem_e_no_erros_md(self):
        regs = REGISTROS + [registro("data-impossivel", "confirmado", 3, None, "ato-alterador")]
        c = ex.contar(regs, ACERVO, {})
        self.assertEqual(
            c["erros_confirmados"]["por_palavras_por"],
            {"ato-alterador": 1, "nao-determinado": 1, "redacao-original": 1},
        )
        self.assertEqual(c["erros_confirmados"]["cobertura_campos"]["palavras_por"], 2)
        md = ex.gerar_erros_md(c, ex.linhas_csv(regs, {}))
        self.assertIn("### Autoria das palavras (`palavras_por`)", md)
        self.assertIn("| `redacao-original` | 1 |", md)
        self.assertIn("| `ato-alterador` | 1 |", md)
        self.assertIn("| `nao-determinado` | 1 |", md)
        self.assertIn("| Palavras por |", md)


class Cobertura(unittest.TestCase):
    def test_sem_alvo_nao_ha_coluna(self):
        md = cobertura.renderizar(ACERVO)
        self.assertNotIn("Alvo", md)
        self.assertIn("| **total** | **3** |\n", md)

    def test_com_alvo_ha_coluna(self):
        with mock.patch.dict(cobertura.ALVOS, {"federal": {"normas": 5}}):
            md = cobertura.renderizar(ACERVO)
        self.assertIn("| Esfera | Normas | Alvo | Lacuna |", md)
        self.assertIn("| federal | 1 | 5 | 4 |", md)


if __name__ == "__main__":
    unittest.main()
