"""Testes para a política de divulgação responsável (DIVULGACAO.md).

Uso: python3 -m unittest discover -s scripts/formal/testes -p 'test_*.py'
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
DOC = RAIZ / "DIVULGACAO.md"
LINK = re.compile(r"\]\(([^)#\s]+)(?:#[^)]*)?\)")


class TestDivulgacaoDoc(unittest.TestCase):
    def test_arquivo_existe(self) -> None:
        self.assertTrue(DOC.is_file(), "DIVULGACAO.md deve existir na raiz do repositório")

    def test_secoes_essenciais(self) -> None:
        texto = DOC.read_text(encoding="utf-8")
        lower = texto.lower()

        # Seções principais
        self.assertIn("## Classificação em duas faixas", texto)
        self.assertIn("## Padrão de evidência", texto)
        self.assertIn("## Canal de contato, correção e retratação", texto)

        # Faixa 1: erros materiais em norma publicada
        self.assertIn("erros materiais", lower)
        self.assertIn("norma já publicada", lower)
        self.assertIn("ERROS.md", texto)
        self.assertIn("fonte_url", texto)

        # Faixa 2: lacunas/brechas e PLs em tramitação
        self.assertIn("lacunas exploráveis", lower)
        self.assertIn("brechas normativas", lower)
        self.assertIn("tramitação", lower)
        self.assertIn("notificação prévia e privada", lower)
        self.assertIn("órgão competente", lower)
        self.assertIn("30 dias úteis", lower)
        self.assertIn("lint-pl", texto)
        self.assertIn("projetos fictícios", lower)

        # Padrão de evidência
        self.assertIn("trecho literal", lower)
        self.assertIn("lista de confirmados", lower)
        self.assertIn("regex/parser", texto)
        self.assertIn("cvc5", texto)
        self.assertIn("interpretação jurídica vinculante", lower)

        # Canal de correção e retratação
        self.assertIn("erro de captura", lower)
        self.assertIn("retificação oficial", lower)
        self.assertIn("corrigido_depois", texto)
        self.assertIn("issue", lower)

    def test_nao_menciona_solver_proibido(self) -> None:
        texto = DOC.read_text(encoding="utf-8")
        termo_proibido = "z" + "3"
        self.assertNotIn(termo_proibido, texto.lower())

    def test_links_relativos_validos(self) -> None:
        texto = DOC.read_text(encoding="utf-8")
        for alvo in LINK.findall(texto):
            if re.match(r"[a-z]+:", alvo):
                continue
            self.assertTrue(
                (DOC.parent / alvo).exists(),
                f"link quebrado em DIVULGACAO.md: {alvo}",
            )


if __name__ == "__main__":
    unittest.main()
