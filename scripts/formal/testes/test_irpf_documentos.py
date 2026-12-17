#!/usr/bin/env python3
"""Testes do gerador de documentos realistas do benchmark IRPF e do extrator de referência.

Valida:
- geração determinística de PDF 1.4 multipágina (sem corte de 68 linhas) e extração via `pdftotext`;
- determinismo byte a byte dos 104 pacotes e aderência a `benchmark/irpf/documentos-manifesto.json`;
- ausência de vazamento (slugs, códigos PGD, tipo T/D/A, parcela não dedutível, caminhos do repo);
- cobertura real do leiaute oficial da IN RFB nº 2.060/2021 (Quadros 1 a 8) e distratores bancários;
- prova de suficiência: extrator de referência (sem LLM) + motor Rust batendo 104/104 strict
  (1.040/1.040 linhas + 7/7 RRA exclusivo) contra o gabarito PGD oficial, tanto sobre `texto/`
  quanto sobre `pdf_texto/` (texto extraído dos PDFs);
- teste de mutação: alterar um número num documento altera o cálculo e quebra a concordância.

Uso: python3 -m unittest scripts/formal/testes/test_irpf_documentos.py
"""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
IRPF_DIR = RAIZ / "benchmark" / "irpf"
ENTRADAS = IRPF_DIR / "casos" / "entradas.json"
GABARITO = IRPF_DIR / "gabarito" / "oficial-pgd2026.jsonl"
MANIFESTO_REPO = IRPF_DIR / "documentos-manifesto.json"
RUST_BIN = RAIZ / "scripts" / "formal" / "irpf" / "target" / "release" / "irpf"

if str(IRPF_DIR) not in sys.path:
    sys.path.insert(0, str(IRPF_DIR))

import extrair_referencia as ER  # noqa: E402
import gerar_documentos as GD  # noqa: E402
import pdf_multipagina as PDF  # noqa: E402


def _tmpdir_raiz() -> str | None:
    """Prefere $TMPDIR ou ~/.cache/ci-tmp (disco) em vez de /tmp (tmpfs)."""
    env_tmp = os.environ.get("TMPDIR")
    if env_tmp and Path(env_tmp).is_dir():
        return env_tmp
    cache_tmp = Path.home() / ".cache" / "ci-tmp"
    if cache_tmp.is_dir():
        return str(cache_tmp)
    return None


class TestIrpfDocumentosRealistas(unittest.TestCase):
    _tmpdir: tempfile.TemporaryDirectory[str]
    docs_dir: Path
    manifesto: dict

    @classmethod
    def setUpClass(cls) -> None:
        cls._tmpdir = tempfile.TemporaryDirectory(
            prefix="irpf-docs-test-", dir=_tmpdir_raiz()
        )
        cls.docs_dir = Path(cls._tmpdir.name) / "docs"
        cls.manifesto = GD.gerar_todos_documentos(
            ENTRADAS,
            cls.docs_dir,
            semente=GD.SEMENTE_PADRAO,
            gerar_pdfs=True,
            extrair_pdfs=True,
        )

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmpdir.cleanup()

    def test_pdf_multipagina_sem_corte_68_linhas_e_acentos(self) -> None:
        linhas = [
            f"Linha {i:03d} — Cônjuge José & Maria — 13º salário R$ {i}.234,56 (§ 5º, nº {i})"
            for i in range(1, 211)
        ]
        texto = "\n".join(linhas) + "\n"
        pdf_path = Path(self._tmpdir.name) / "multipagina_210.pdf"
        num_pags, digest1 = PDF.escrever_pdf_multipagina(texto, pdf_path, titulo="Teste 210 linhas")
        _, digest2 = PDF.escrever_pdf_multipagina(texto, pdf_path, titulo="Teste 210 linhas")

        self.assertGreaterEqual(num_pags, 4, "210 linhas devem gerar ao menos 4 páginas A4")
        self.assertEqual(digest1, digest2, "PDF deve ser determinístico byte a byte")

        extraido = PDF.extrair_texto_pdf(pdf_path)
        for alvo in (linhas[0], linhas[67], linhas[68], linhas[149], linhas[209]):
            self.assertIn(alvo, extraido, f"linha perdida após extração PDF: {alvo}")

    def test_manifesto_deterministico_e_ids_opacos(self) -> None:
        self.assertEqual(self.manifesto["total_casos"], 104)
        self.assertGreaterEqual(self.manifesto["total_arquivos"], 400)
        self.assertGreaterEqual(self.manifesto["total_pdfs_multipagina"], 100)

        ids_opacos = [c["id_opaco"] for c in self.manifesto["casos"]]
        self.assertEqual(len(ids_opacos), len(set(ids_opacos)), "IDs opacos devem ser únicos")
        for id_op in ids_opacos:
            self.assertRegex(id_op, r"^doc-[0-9a-f]{12}$")

        # Manifesto fica fora da árvore `pacotes/`
        self.assertTrue((self.docs_dir / "manifesto.json").is_file())
        self.assertEqual(list((self.docs_dir / "pacotes").rglob("manifesto.json")), [])

        # Confere SHA-256 exatos contra o manifesto versionado no repositório
        self.assertTrue(MANIFESTO_REPO.is_file(), f"ausente: {MANIFESTO_REPO}")
        esperado = json.loads(MANIFESTO_REPO.read_text(encoding="utf-8"))
        atual = GD._manifesto_portavel(self.manifesto)
        self.assertEqual(
            atual,
            esperado,
            "hashes de texto/PDF divergiram de benchmark/irpf/documentos-manifesto.json",
        )

    def test_ausencia_de_vazamento_em_todos_textos_e_pdfs(self) -> None:
        casos = json.loads(ENTRADAS.read_text(encoding="utf-8"))
        por_id = {c["id"]: c for c in casos}

        for entry in self.manifesto["casos"]:
            cid = entry["caso_id"]
            caso = por_id[cid]
            for arq in entry["arquivos"]:
                for chave_rel in ("texto_rel", "pdf_texto_rel"):
                    caminho = self.docs_dir / arq[chave_rel]
                    txt = caminho.read_text(encoding="utf-8")
                    erros = GD.verificar_ausencia_vazamento(cid, str(caminho), txt)
                    self.assertEqual(erros, [], f"vazamento em {cid}/{arq['nome']}: {erros}")
                    # Descrição literal do caso também não deve vazar
                    if len(caso["descricao"]) > 25:
                        self.assertNotIn(caso["descricao"], txt)

    def test_cobertura_in2060_quadros_e_distratores_bancarios(self) -> None:
        com_q3_linha3 = 0
        com_q3_linha4 = 0
        com_q4_div = 0
        com_q5_plr = 0
        com_q6_rra = 0
        com_q7_plano_dep = 0
        casos_com_banco = 0

        for entry in self.manifesto["casos"]:
            tem_banco = False
            for arq in entry["arquivos"]:
                txt = (self.docs_dir / arq["texto_rel"]).read_text(encoding="utf-8")
                if "INFORME DE RENDIMENTOS FINANCEIROS" in txt:
                    self.assertIn("CADERNETA DE POUPANÇA", txt)
                    self.assertIn("CDB / RDB", txt)
                    tem_banco = True
                if "COMPROVANTE DE RENDIMENTOS PAGOS E DE IMPOSTO SOBRE A RENDA RETIDO NA FONTE" in txt:
                    for marcador in (
                        "1. Fonte Pagadora Pessoa Jurídica ou Pessoa Física",
                        "2. Pessoa Física Beneficiária dos Rendimentos",
                        "3. Rendimentos Tributáveis, Deduções e Imposto sobre a Renda Retido na Fonte",
                        "4. Rendimentos Isentos e Não Tributáveis",
                        "5. Rendimentos Sujeitos à Tributação Exclusiva",
                        "6. Rendimentos Recebidos Acumuladamente",
                        "7. Informações Complementares",
                        "8. Responsável pelas Informações",
                        "Aprovado pela Instrução Normativa RFB nº 2.060, de 13 de dezembro de 2021.",
                    ):
                        self.assertIn(marcador, txt)
                    if "Previdência complementar descontada em folha (Quadro 3, Linha 3):" in txt:
                        com_q3_linha3 += 1
                    if "Pensão alimentícia judicial descontada em folha (Quadro 3, Linha 4):" in txt:
                        com_q3_linha4 += 1
                    if "Distribuição de lucros e dividendos" in txt:
                        com_q4_div += 1
                    if "título de PLR correspondente a" in txt:
                        com_q5_plr += 1
                    if re.search(r"6\.1\s+Número do processo:\s*\d+", txt):
                        com_q6_rra += 1
                    if (
                        "Plano privado de assistência à saúde — coletivo empresarial em folha:" in txt
                        and "- Dependente:" in txt
                    ):
                        com_q7_plano_dep += 1
            if tem_banco:
                casos_com_banco += 1

        self.assertEqual(casos_com_banco, 104, "todos os 104 pacotes devem ter informe bancário distrator")
        self.assertGreaterEqual(com_q3_linha3, 5)
        self.assertGreaterEqual(com_q3_linha4, 3)
        self.assertGreaterEqual(com_q4_div, 1)
        self.assertGreaterEqual(com_q5_plr, 1)
        self.assertGreaterEqual(com_q6_rra, 11)
        self.assertGreaterEqual(com_q7_plano_dep, 5)

    def test_extrator_referencia_104_de_104_texto_e_pdf(self) -> None:
        self.assertTrue(
            RUST_BIN.is_file(),
            f"binário Rust ausente em {RUST_BIN}; compile `scripts/formal/irpf` antes do teste",
        )
        for fonte in ("texto", "pdf_texto"):
            res = ER.avaliar_extracao_sobre_manifesto(
                self.docs_dir, GABARITO, RUST_BIN, fonte=fonte
            )
            self.assertEqual(res["divergentes"], [], f"divergências em {fonte}: {res['divergentes']}")
            self.assertEqual(res["placar"]["casos"], 104, fonte)
            self.assertEqual(res["placar"]["strict"], 104, fonte)
            self.assertEqual(res["placar"]["linhas_ok"], 1040, fonte)
            self.assertEqual(res["rra_exclusivo"]["casos_com_rra_exclusivo"], 7, fonte)
            self.assertEqual(res["rra_exclusivo"]["exatos_vs_pgd"], 7, fonte)

    def test_mutacao_em_documento_altera_extracao(self) -> None:
        import subprocess
        from pontuar import achatar, carregar_gold, comparar

        entry = next(c for c in self.manifesto["casos"] if c["caso_id"] == "c06-salario-18000")
        pasta = self.docs_dir / "pacotes" / entry["id_opaco"] / "texto"
        arquivos = ER.carregar_pacote_pasta(pasta)
        caso_orig = ER.extrair_caso_de_documentos(arquivos, id_caso=entry["caso_id"])

        mutados = []
        alterou = False
        for nome, txt in arquivos:
            if "216.000,00" in txt:
                txt = txt.replace("216.000,00", "226.000,00", 1)
                alterou = True
            mutados.append((nome, txt))
        self.assertTrue(alterou)
        caso_mut = ER.extrair_caso_de_documentos(mutados, id_caso=entry["caso_id"])

        self.assertEqual(caso_orig["rendimentos_pj"][0]["rendimento"], 216000.0)
        self.assertEqual(caso_mut["rendimentos_pj"][0]["rendimento"], 226000.0)

        gold = carregar_gold(str(GABARITO))[entry["caso_id"]]
        for caso_in, esperado_ok in ((caso_orig, True), (caso_mut, False)):
            proc = subprocess.run(
                [str(RUST_BIN), "caso", "-", "--arred", "trunc"],
                input=json.dumps(caso_in, ensure_ascii=False),
                text=True,
                capture_output=True,
                check=True,
            )
            pred = achatar(json.loads(proc.stdout))
            linhas_cmp = comparar(gold, pred)
            todos_strict = all(v[0] for v in linhas_cmp.values())
            self.assertEqual(todos_strict, esperado_ok)


if __name__ == "__main__":
    unittest.main()
