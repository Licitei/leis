"""Testes de gerar_site.py e da saída estática em site/.

    python3 -m unittest discover -s scripts/acervo -p 'test_*.py'
"""

from __future__ import annotations

import csv
import json
import re
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import gerar_site as gs  # noqa: E402

TERMO_PROIBIDO = chr(122) + "3"


def extrair_json_embutido(html_texto: str) -> dict:
    m = re.search(
        r'<script id="dados-embutidos" type="application/json">(.*?)</script>',
        html_texto,
        re.S,
    )
    if not m:
        raise AssertionError("bloco JSON embutido ausente em index.html")
    return json.loads(m.group(1))


class SiteVersionado(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.site_dir = RAIZ / "site"
        cls.dados_path = cls.site_dir / "dados.json"
        cls.html_path = cls.site_dir / "index.html"
        cls.counts_path = RAIZ / "results/counts.json"
        cls.dados = json.loads(cls.dados_path.read_text(encoding="utf-8"))
        cls.html = cls.html_path.read_text(encoding="utf-8")
        cls.counts = json.loads(cls.counts_path.read_text(encoding="utf-8"))

    def test_conferir_passa_e_determinismo_entre_execucoes(self):
        self.assertEqual(gs.main(["--conferir"]), 0)
        with tempfile.TemporaryDirectory() as d1, tempfile.TemporaryDirectory() as d2:
            self.assertEqual(gs.main(["--saida", d1]), 0)
            self.assertEqual(gs.main(["--saida", d2]), 0)
            for nome in ("dados.json", "index.html"):
                self.assertEqual(
                    (Path(d1) / nome).read_text(encoding="utf-8"),
                    (Path(d2) / nome).read_text(encoding="utf-8"),
                )

    def test_conferir_falha_quando_divergente_ou_ausente(self):
        with tempfile.TemporaryDirectory() as d:
            saida = Path(d)
            self.assertEqual(gs.main(["--saida", str(saida), "--conferir"]), 1)
            self.assertEqual(gs.main(["--saida", str(saida)]), 0)
            self.assertEqual(gs.main(["--saida", str(saida), "--conferir"]), 0)
            (saida / "index.html").write_text("alterado", encoding="utf-8")
            self.assertEqual(gs.main(["--saida", str(saida), "--conferir"]), 1)

    def test_contagens_batem_com_counts_json(self):
        self.assertEqual(
            self.dados["resumo"]["erros_confirmados"],
            self.counts["erros_confirmados"],
        )
        self.assertEqual(
            self.dados["resumo"]["dourado"],
            self.counts["dourado"],
        )
        for chave in (
            "normas_total",
            "normas_por_esfera",
            "ufs_estaduais_com_normas",
            "municipios_com_normas",
        ):
            self.assertEqual(
                self.dados["resumo"]["acervo"][chave],
                self.counts["acervo"][chave],
            )
        embutido = extrair_json_embutido(self.html)
        self.assertEqual(embutido, self.dados)

    def test_integridade_links_evidencia_e_metodo(self):
        registros = self.dados["registros"]
        self.assertEqual(len(registros), self.counts["erros_confirmados"]["registros"])
        repo_base = self.dados["repo_url"].rstrip("/")
        self.assertTrue(repo_base.startswith("https://github.com/Licitei/leis/blob/"))

        for r in registros:
            self.assertTrue(
                r["fonte_url"].startswith(("http://", "https://")),
                f"fonte_url inválida em {r['ref']}: {r['fonte_url']}",
            )
            self.assertTrue(r["evidencia"].strip(), f"evidencia vazia em {r['ref']}")
            self.assertTrue(r["trecho"].strip(), f"trecho vazio em {r['ref']}")
            arquivo = RAIZ / r["norma_arquivo"]
            self.assertTrue(arquivo.is_file(), f"arquivo ausente no acervo: {r['norma_arquivo']}")

            eh_smt = r["tipo"] == "condicao-impossivel" or r["tipo"].startswith("faixas-")
            if eh_smt:
                self.assertEqual(r["metodo"], "SMT")
                self.assertEqual(r["metodo_rotulo"], "Certificado cvc5")
            else:
                self.assertEqual(r["metodo"], "regex")
                self.assertEqual(r["metodo_rotulo"], "Conferido na fonte (regex/parser)")

    def test_sem_dependencias_externas_e_sem_termo_proibido(self):
        self.assertNotIn("<script src=", self.html.lower())
        self.assertNotIn("<link rel=\"stylesheet\"", self.html.lower())
        self.assertNotIn("prova formal", self.html.lower())

        script_txt = (RAIZ / "scripts/acervo/gerar_site.py").read_text(encoding="utf-8")
        for nome, texto in (
            ("gerar_site.py", script_txt),
            ("site/index.html", self.html),
            ("site/dados.json", self.dados_path.read_text(encoding="utf-8")),
        ):
            self.assertNotIn(
                TERMO_PROIBIDO,
                texto.lower(),
                f"menção proibida a {TERMO_PROIBIDO.upper()} encontrada em {nome}",
            )


class FontesAlternativas(unittest.TestCase):
    def test_csv_e_escape_script(self):
        with tempfile.TemporaryDirectory() as d:
            tmp = Path(d)
            csv_path = tmp / "abertos.csv"
            saida = tmp / "site"
            with csv_path.open("w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(
                    f,
                    fieldnames=[
                        "ref", "tipo", "esfera", "norma", "trecho", "evidencia",
                        "fonte_url", "introduzido_por", "corrigido_depois",
                        "origem", "status_norma", "veredito",
                    ],
                )
                w.writeheader()
                w.writerow({
                    "ref": "condicao-impossivel:1",
                    "tipo": "condicao-impossivel",
                    "esfera": "federal",
                    "norma": "federal/br-federal-lei-2021-04-01-14133.md",
                    "trecho": "</script><script>alert(1)</script>",
                    "evidencia": "trecho oficial literal",
                    "fonte_url": "https://www.planalto.gov.br/ccivil_03/_ato2019-2022/2021/lei/l14133.htm",
                    "introduzido_por": "Lei nº 14.133/2021",
                    "corrigido_depois": "",
                    "origem": "lei",
                    "status_norma": "sem-revogacao-expressa",
                    "veredito": "confirmado",
                })
                w.writerow({
                    "ref": "data-impossivel:2",
                    "tipo": "data-impossivel",
                    "esfera": "estadual",
                    "norma": "estaduais/MG/x.md",
                    "trecho": "31 de abril",
                    "evidencia": "fp",
                    "fonte_url": "https://exemplo.gov.br",
                    "introduzido_por": "",
                    "corrigido_depois": "",
                    "origem": "",
                    "status_norma": "nao-informada",
                    "veredito": "falso-positivo",
                })

            rc = gs.main([
                "--csv", str(csv_path),
                "--counts", str(tmp / "inexistente.json"),
                "--status", str(tmp / "inexistente-status.json"),
                "--saida", str(saida),
            ])
            self.assertEqual(rc, 0)
            dados = json.loads((saida / "dados.json").read_text(encoding="utf-8"))
            html = (saida / "index.html").read_text(encoding="utf-8")
            self.assertEqual(dados["resumo"]["erros_confirmados"]["registros"], 1)
            self.assertEqual(dados["resumo"]["erros_confirmados"]["por_metodo"], {"SMT": 1})
            self.assertNotIn("</script><script>alert(1)</script>", html)
            self.assertEqual(extrair_json_embutido(html), dados)

    def test_sqlite_fonte_aberta(self):
        with tempfile.TemporaryDirectory() as d:
            tmp = Path(d)
            db_path = tmp / "dados.sqlite"
            saida = tmp / "site"
            conn = sqlite3.connect(db_path)
            conn.execute(
                """
                CREATE TABLE erros_confirmados (
                    ref TEXT,
                    tipo TEXT,
                    esfera TEXT,
                    norma_arquivo TEXT,
                    norma_titulo TEXT,
                    caminho TEXT,
                    trecho TEXT,
                    evidencia TEXT,
                    fonte_url TEXT,
                    introduzido_por TEXT,
                    corrigido_depois TEXT,
                    origem TEXT,
                    status_norma TEXT,
                    veredito TEXT
                )
                """
            )
            conn.execute(
                """
                INSERT INTO erros_confirmados VALUES (
                    'data-impossivel:10', 'data-impossivel', 'municipal',
                    'municipais/3550308/br-sp-3550308-lei-1.md', 'Lei Municipal 1',
                    'art:2/par:1', '31 de fevereiro', 'Texto oficial: 31 de fevereiro',
                    'https://legislacao.prefeitura.sp.gov.br/leis/1',
                    'Lei 1/2020', 'não', 'lei', 'nao-informada', 'confirmado'
                )
                """
            )
            conn.execute(
                """
                INSERT INTO erros_confirmados VALUES (
                    'data-impossivel:11', 'data-impossivel', 'federal',
                    'federal/x.md', 'Lei X', '', '30 de março', 'falso',
                    'https://planalto.gov.br', '', '', '', 'revogada', 'falso-positivo'
                )
                """
            )
            conn.commit()
            conn.close()

            rc = gs.main([
                "--sqlite", str(db_path),
                "--counts", str(RAIZ / "results/counts.json"),
                "--saida", str(saida),
            ])
            self.assertEqual(rc, 0)
            dados = json.loads((saida / "dados.json").read_text(encoding="utf-8"))
            self.assertEqual(dados["resumo"]["erros_confirmados"]["registros"], 1)
            reg = dados["registros"][0]
            self.assertEqual(reg["uf"], "SP")
            self.assertEqual(reg["caminho"], "art:2/par:1")
            self.assertEqual(reg["metodo"], "regex")

    def test_csv_e_sqlite_juntos_falha(self):
        with self.assertRaises(SystemExit):
            gs.main(["--csv", "a.csv", "--sqlite", "b.sqlite"])


if __name__ == "__main__":
    unittest.main()
