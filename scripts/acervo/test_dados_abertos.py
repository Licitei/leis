"""Testes de exportar_dados_abertos.py com mini-corpus fixture.

    python3 -m unittest discover -s scripts/acervo -p 'test_*.py'
"""

from __future__ import annotations

import gzip
import hashlib
import importlib
import io
import json
import os
import sqlite3
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import exportar_dados_abertos as eda  # noqa: E402
import indice  # noqa: E402


def escrever(base: Path, rel: str, texto: str) -> None:
    p = base / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(texto, encoding="utf-8")


def tem_modulo(nome: str) -> bool:
    try:
        importlib.import_module(nome)
        return True
    except ImportError:
        return False


class ExportacaoDadosAbertos(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory()
        base = Path(cls.tmp.name)
        cls.acervo = base / "acervo"
        escrever(
            cls.acervo,
            "federal/br-federal-lei-2026-01-01-1.md",
            "---\ntitulo: \"LEI Nº 1, DE 2026\"\n---\nArt. 1º Texto.\n§ 1º Parágrafo.\nI - inciso;\n",
        )
        escrever(
            cls.acervo,
            "estaduais/MG/br-mg-lei-2026-01-02-2.md",
            "LEI Nº 2, DE 2026\n\nArt. 1º Outro texto.\n",
        )
        escrever(
            cls.acervo,
            "municipais/3550308/br-municipal-3550308-lei-2026-01-03-3.md",
            "Ementa sem artigos.\n",
        )

        regs = indice.gerar(cls.acervo)
        cls.normas_gz = base / "normas.jsonl.gz"
        cls.normas_gz.write_bytes(indice.comprimir(indice.jsonl(regs)))

        cls.dispositivos_jsonl = base / "dispositivos.jsonl"
        disp_rows = [
            {
                "id": "br-mg-lei-2026-01-02-2#art:1",
                "norma_id": "br-mg-lei-2026-01-02-2",
                "norma_caminho": "estaduais/MG/br-mg-lei-2026-01-02-2.md",
                "esfera": "estaduais",
                "caminho": "art:1",
                "tipo": "artigo",
                "segmento": 0,
                "rotulo_segmento": "corpo",
                "ordem": 1,
                "linha": 3,
                "revogado": False,
                "vetado": False,
            },
            {
                "id": "br-federal-lei-2026-01-01-1#art:1",
                "norma_id": "br-federal-lei-2026-01-01-1",
                "norma_caminho": "federal/br-federal-lei-2026-01-01-1.md",
                "esfera": "federal",
                "caminho": "art:1",
                "tipo": "artigo",
                "segmento": 0,
                "rotulo_segmento": "corpo",
                "ordem": 1,
                "linha": 4,
                "revogado": False,
                "vetado": False,
            },
            {
                "id": "br-federal-lei-2026-01-01-1#art:1/par:1",
                "norma_id": "br-federal-lei-2026-01-01-1",
                "norma_caminho": "federal/br-federal-lei-2026-01-01-1.md",
                "esfera": "federal",
                "caminho": "art:1/par:1",
                "tipo": "paragrafo",
                "segmento": 0,
                "rotulo_segmento": "corpo",
                "ordem": 2,
                "linha": 5,
                "revogado": False,
                "vetado": False,
            },
            {
                "id": "br-federal-lei-2026-01-01-1#art:1/par:1/inc:1",
                "norma_id": "br-federal-lei-2026-01-01-1",
                "norma_caminho": "federal/br-federal-lei-2026-01-01-1.md",
                "esfera": "federal",
                "caminho": "art:1/par:1/inc:1",
                "tipo": "inciso",
                "segmento": 0,
                "rotulo_segmento": "corpo",
                "ordem": 3,
                "linha": 6,
                "revogado": True,
                "vetado": False,
            },
        ]
        cls.dispositivos_jsonl.write_text(
            "\n".join(json.dumps(r, ensure_ascii=False) for r in disp_rows) + "\n",
            encoding="utf-8",
        )

        cls.verificados_jsonl = base / "verificados.jsonl"
        ver_rows = [
            {
                "id": 0,
                "tipo": "condicao-impossivel",
                "norma_arquivo": "federal/br-federal-lei-2026-01-01-1.md",
                "norma_titulo": "LEI Nº 1, DE 2026",
                "esfera": "federal",
                "caminho": "art:1/par:1/inc:1",
                "trecho": "superior a 10 e inferior a 5",
                "contexto": "contexto",
                "veredito": "confirmado",
                "fonte_url": "https://www.planalto.gov.br/ccivil_03/exemplo",
                "evidencia": "trecho literal",
                "introduzido_por": "",
                "corrigido_depois": "não",
                "origem": "lei",
            },
            {
                "id": 1,
                "tipo": "citacao-data",
                "norma_arquivo": "estaduais/MG/br-mg-lei-2026-01-02-2.md",
                "norma_titulo": "LEI Nº 2, DE 2026",
                "esfera": "estadual",
                "trecho": "Lei nº 9, de 31 de fevereiro de 2020",
                "veredito": "confirmado",
                "fonte_url": "https://www.almg.gov.br/exemplo",
                "evidencia": "evidencia literal",
                "introduzido_por": "Lei nº 2/2026",
            },
            {
                "id": 2,
                "tipo": "citacao-data",
                "norma_arquivo": "estaduais/MG/br-mg-lei-2026-01-02-2.md",
                "norma_titulo": "LEI Nº 2, DE 2026",
                "esfera": "estadual",
                "trecho": "falso positivo ignorado",
                "veredito": "falso-positivo",
                "fonte_url": "",
                "evidencia": "",
            },
        ]
        cls.verificados_jsonl.write_text(
            "\n".join(json.dumps(r, ensure_ascii=False) for r in ver_rows) + "\n",
            encoding="utf-8",
        )

        cls.status_json = base / "status-normas.json"
        cls.status_json.write_text(
            json.dumps({
                "fonte": "teste",
                "normas": {
                    "federal/br-federal-lei-2026-01-01-1.md": {"situacao": "vigente"},
                },
            }),
            encoding="utf-8",
        )

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmp.cleanup()

    def _exportar_em(self, sub: str, **kwargs) -> tuple[Path, dict]:
        out = Path(self.tmp.name) / sub
        resumo = eda.exportar(
            normas_path=self.normas_gz,
            verificados_path=self.verificados_jsonl,
            saida_dir=out,
            status_path=self.status_json,
            **kwargs,
        )
        return out, resumo

    def test_sqlite_schema_indices_fk_e_conteudo(self) -> None:
        out, resumo = self._exportar_em(
            "sqlite_ok",
            dispositivos_path=self.dispositivos_jsonl,
            formato="sqlite",
        )
        self.assertEqual(resumo["contagens"], {"normas": 3, "dispositivos": 4, "erros_confirmados": 2})
        db = out / "leis.sqlite"
        self.assertTrue(db.is_file())

        con = sqlite3.connect(str(db))
        try:
            con.execute("PRAGMA foreign_keys = ON")
            tabelas = {
                r[0]
                for r in con.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }
            self.assertEqual(tabelas, {"normas", "dispositivos", "erros_confirmados", "metadados"})

            indices = {
                r[0]
                for r in con.execute(
                    "SELECT name FROM sqlite_master WHERE type='index' AND name LIKE 'idx_%'"
                ).fetchall()
            }
            self.assertIn("idx_normas_esfera", indices)
            self.assertIn("idx_dispositivos_norma_id", indices)
            self.assertIn("idx_erros_metodo", indices)

            self.assertEqual(con.execute("SELECT COUNT(*) FROM normas").fetchone()[0], 3)
            self.assertEqual(con.execute("SELECT COUNT(*) FROM dispositivos").fetchone()[0], 4)
            self.assertEqual(con.execute("SELECT COUNT(*) FROM erros_confirmados").fetchone()[0], 2)

            self.assertEqual(con.execute("PRAGMA foreign_key_check").fetchall(), [])
            self.assertEqual(con.execute("PRAGMA integrity_check").fetchone()[0], "ok")

            metodos = dict(
                con.execute("SELECT ref, metodo FROM erros_confirmados ORDER BY ref").fetchall()
            )
            self.assertEqual(metodos, {"citacao-data:1": "regex", "condicao-impossivel:0": "SMT"})

            statuses = dict(
                con.execute("SELECT ref, status_norma FROM erros_confirmados").fetchall()
            )
            self.assertEqual(statuses["condicao-impossivel:0"], "vigente")
            self.assertEqual(statuses["citacao-data:1"], "nao-informada")

            meta = dict(con.execute("SELECT chave, valor FROM metadados").fetchall())
            self.assertEqual(meta["dispositivos_incluidos"], "true")
            self.assertEqual(meta["dispositivos_total"], "4")
        finally:
            con.close()

    def test_sem_dispositivos_cria_tabela_vazia(self) -> None:
        out, resumo = self._exportar_em("sem_disp", dispositivos_path=None, formato="auto")
        self.assertFalse(resumo["dispositivos_incluidos"])
        self.assertEqual(resumo["contagens"]["dispositivos"], 0)
        con = sqlite3.connect(str(out / "leis.sqlite"))
        try:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM dispositivos").fetchone()[0], 0)
            meta = dict(con.execute("SELECT chave, valor FROM metadados").fetchall())
            self.assertEqual(meta["dispositivos_incluidos"], "false")
        finally:
            con.close()

    def test_determinismo_sqlite_e_parquet(self) -> None:
        fmt = "todos" if eda.detectar_backend_parquet("auto") else "sqlite"
        out_a, res_a = self._exportar_em("det_a", dispositivos_path=self.dispositivos_jsonl, formato=fmt)
        out_b, res_b = self._exportar_em("det_b", dispositivos_path=self.dispositivos_jsonl, formato=fmt)
        self.assertEqual(res_a["sha256"], res_b["sha256"])
        for nome in res_a["arquivos"]:
            pa = Path(res_a["arquivos"][nome])
            pb = Path(res_b["arquivos"][nome])
            self.assertEqual(
                hashlib.sha256(pa.read_bytes()).hexdigest(),
                hashlib.sha256(pb.read_bytes()).hexdigest(),
                f"arquivo {nome} não foi determinístico",
            )
        self.assertTrue((out_a / "leis.sqlite").is_file())
        self.assertTrue((out_b / "leis.sqlite").is_file())

    def test_fallback_sem_backend_parquet(self) -> None:
        buf = io.StringIO()
        with redirect_stderr(buf):
            out, resumo = self._exportar_em(
                "fallback_auto",
                dispositivos_path=self.dispositivos_jsonl,
                formato="auto",
                backend_parquet="nenhum",
            )
        self.assertIsNone(resumo["backend_parquet"])
        self.assertIn("sqlite", resumo["arquivos"])
        self.assertNotIn("parquet_normas", resumo["arquivos"])
        self.assertTrue((out / "leis.sqlite").is_file())
        self.assertTrue(resumo["avisos"])
        self.assertIn("fallback", buf.getvalue().lower())

        with self.assertRaises(SystemExit):
            self._exportar_em(
                "fallback_estrito",
                formato="todos",
                backend_parquet="nenhum",
            )

    @unittest.skipUnless(tem_modulo("pyarrow.parquet"), "pyarrow não instalado")
    def test_parquet_pyarrow_integridade(self) -> None:
        import pyarrow.parquet as pq

        out, resumo = self._exportar_em(
            "pq_pyarrow",
            dispositivos_path=self.dispositivos_jsonl,
            formato="parquet",
            backend_parquet="pyarrow",
        )
        self.assertEqual(resumo["backend_parquet"], "pyarrow")
        t_normas = pq.read_table(out / "normas.parquet")
        t_disp = pq.read_table(out / "dispositivos.parquet")
        t_erros = pq.read_table(out / "erros_confirmados.parquet")
        self.assertEqual(t_normas.num_rows, 3)
        self.assertEqual(t_disp.num_rows, 4)
        self.assertEqual(t_erros.num_rows, 2)
        self.assertEqual(
            set(t_disp.column("tipo").to_pylist()),
            {"artigo", "paragrafo", "inciso"},
        )

    @unittest.skipUnless(tem_modulo("duckdb"), "duckdb não instalado")
    def test_parquet_duckdb_integridade(self) -> None:
        import duckdb

        out, resumo = self._exportar_em(
            "pq_duckdb",
            dispositivos_path=self.dispositivos_jsonl,
            formato="parquet",
            backend_parquet="duckdb",
        )
        self.assertEqual(resumo["backend_parquet"], "duckdb")
        con = duckdb.connect(":memory:")
        try:
            self.assertEqual(con.execute(f"SELECT COUNT(*) FROM read_parquet('{out / 'normas.parquet'}')").fetchone()[0], 3)
            self.assertEqual(con.execute(f"SELECT COUNT(*) FROM read_parquet('{out / 'dispositivos.parquet'}')").fetchone()[0], 4)
            self.assertEqual(con.execute(f"SELECT COUNT(*) FROM read_parquet('{out / 'erros_confirmados.parquet'}')").fetchone()[0], 2)
            ids_a = [
                r[0]
                for r in con.execute(f"SELECT id FROM read_parquet('{out / 'dispositivos.parquet'}')").fetchall()
            ]
        finally:
            con.close()

        out_b, _ = self._exportar_em(
            "pq_duckdb_b",
            dispositivos_path=self.dispositivos_jsonl,
            formato="parquet",
            backend_parquet="duckdb",
        )
        con_b = duckdb.connect(":memory:")
        try:
            ids_b = [
                r[0]
                for r in con_b.execute(f"SELECT id FROM read_parquet('{out_b / 'dispositivos.parquet'}')").fetchall()
            ]
        finally:
            con_b.close()
        self.assertEqual(ids_a, ids_b)
        self.assertEqual(
            ids_a,
            [
                "br-mg-lei-2026-01-02-2#art:1",
                "br-federal-lei-2026-01-01-1#art:1",
                "br-federal-lei-2026-01-01-1#art:1/par:1",
                "br-federal-lei-2026-01-01-1#art:1/par:1/inc:1",
            ],
        )

    def test_reuso_diretorio_remove_artefatos_obsoletos(self) -> None:
        out = Path(self.tmp.name) / "reuso_dir"
        out.mkdir(parents=True, exist_ok=True)
        for nome in ("normas.parquet", "dispositivos.parquet", "erros_confirmados.parquet"):
            (out / nome).write_bytes(b"obsoleto")

        buf = io.StringIO()
        with redirect_stderr(buf):
            eda.exportar(
                normas_path=self.normas_gz,
                verificados_path=self.verificados_jsonl,
                saida_dir=out,
                dispositivos_path=self.dispositivos_jsonl,
                status_path=self.status_json,
                formato="auto",
                backend_parquet="nenhum",
            )
        self.assertTrue((out / "leis.sqlite").is_file())
        for nome in ("normas.parquet", "dispositivos.parquet", "erros_confirmados.parquet"):
            self.assertFalse((out / nome).exists(), f"{nome} obsoleto não foi removido")

    def test_fk_dispositivo_orfao_falha(self) -> None:
        orfao = Path(self.tmp.name) / "orfao.jsonl"
        orfao.write_text(
            json.dumps({
                "id": "norma-inexistente#art:1",
                "norma_id": "norma-inexistente",
                "norma_caminho": "federal/norma-inexistente.md",
                "esfera": "federal",
                "caminho": "art:1",
                "tipo": "artigo",
                "segmento": 0,
                "rotulo_segmento": "corpo",
                "ordem": 1,
                "linha": 1,
                "revogado": False,
                "vetado": False,
            }) + "\n",
            encoding="utf-8",
        )
        with self.assertRaises(sqlite3.IntegrityError):
            self._exportar_em("fk_orfao", dispositivos_path=orfao, formato="sqlite")

    def test_dispositivos_jsonl_gz(self) -> None:
        disp_gz = Path(self.tmp.name) / "dispositivos.jsonl.gz"
        with gzip.open(disp_gz, "wb") as gz:
            gz.write(self.dispositivos_jsonl.read_bytes())
        out, resumo = self._exportar_em("disp_gz", dispositivos_path=disp_gz, formato="sqlite")
        self.assertEqual(resumo["contagens"]["dispositivos"], 4)
        con = sqlite3.connect(str(out / "leis.sqlite"))
        try:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM dispositivos").fetchone()[0], 4)
        finally:
            con.close()


if __name__ == "__main__":
    unittest.main()
