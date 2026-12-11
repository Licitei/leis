"""Testes de scripts/formal/avaliacao/preencher_proveniencia.py (só biblioteca padrão).

Uso: python3 -m unittest discover -s scripts/formal/testes -p 'test_*.py'
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(RAIZ / "scripts/formal/avaliacao"))
import preencher_proveniencia as pp  # noqa: E402


def base_registro(**extra) -> dict:
    r = {
        "id": 1,
        "tipo": "extenso-divergente",
        "esfera": "federal",
        "norma_arquivo": "federal/br-federal-lei-2010-05-10-12345.md",
        "norma_titulo": "LEI Nº 12.345, DE 10 DE MAIO DE 2010",
        "trecho": "10 (vinte) dias",
        "veredito": "confirmado",
        "fonte_url": "https://www.planalto.gov.br/ccivil_03/_ato2007-2010/2010/lei/l12345.htm",
        "evidencia": "Art. 1º: 10 (vinte) dias",
    }
    r.update(extra)
    return r


class NotasEditoriais(unittest.TestCase):
    def test_redacao_dada_pela_preenche_introduzido_por_e_ato_alterador(self):
        texto = (
            "LEI Nº 12.345, DE 10 DE MAIO DE 2010\n\n"
            "Art. 1º O prazo será de 10 (vinte) dias. (Redação dada pela Lei nº 13.000, de 2014)\n"
        )
        r = base_registro()
        novo = pp.preencher(r, {r["norma_arquivo"]: texto})
        self.assertEqual(novo["introduzido_por"], "Lei nº 13.000, de 2014")
        self.assertEqual(novo["palavras_por"], "ato-alterador")
        self.assertEqual(novo["proveniencia_nota"]["nota"], "Redação dada pela Lei nº 13.000, de 2014")

    def test_incluido_e_acrescido_e_markdown_link_e_quebra_de_linha(self):
        casos = [
            (
                "Art. 2º Prazo de 10 (vinte) dias. (Incluído pela Lei nº 13.100, de 2015)\n",
                "Lei nº 13.100, de 2015",
            ),
            (
                "Art. 2º Prazo de 10 (vinte) dias. (Acrescido pelo art. 1º da "
                "[Lei nº 18.475, de 2 de janeiro de 2024](https://legis.alepe.pe.gov.br/?lo184752024).)\n",
                "art. 1º da Lei nº 18.475, de 2 de janeiro de 2024",
            ),
            (
                "Art. 2º Prazo de 10 (vinte) dias. (Redação alterada pelo art. 1° da Emenda\n"
                "Constitucional n° 68, de 18 de dezembro de 2025.)\n",
                "art. 1° da Emenda Constitucional n° 68, de 18 de dezembro de 2025",
            ),
            (
                "Art. 2º Prazo de 10 (vinte) dias.\n\n"
                "(Artigo com redação dada pelo art. 1º do Decreto nº 19.342, de 18/8/1978.)\n",
                "art. 1º do Decreto nº 19.342, de 18/8/1978",
            ),
        ]
        for texto, esperado in casos:
            with self.subTest(esperado=esperado):
                r = base_registro()
                novo = pp.preencher(r, {r["norma_arquivo"]: texto})
                self.assertEqual(novo["introduzido_por"], esperado)
                self.assertEqual(novo["palavras_por"], "ato-alterador")

    def test_ancestral_incluido_ou_artigo_inteiro_propaga_para_filho(self):
        texto_inc = (
            "Art. 5º Disposições:\n\n"
            "§ 1º Regras novas: (Incluído pela Lei nº 14.000, de 2020)\n\n"
            "I - prazo de 10 (vinte) dias;\n"
        )
        r = base_registro()
        novo = pp.preencher(r, {r["norma_arquivo"]: texto_inc})
        self.assertEqual(novo["introduzido_por"], "Lei nº 14.000, de 2020")
        self.assertEqual(novo["palavras_por"], "ato-alterador")

        texto_art = (
            "Art. 5º Regras:\n\n"
            "(Artigo com redação dada pelo art. 1º da Lei nº 14.500, de 2022.)\n\n"
            "I - prazo de 10 (vinte) dias;\n"
        )
        novo2 = pp.preencher(base_registro(), {r["norma_arquivo"]: texto_art})
        self.assertEqual(novo2["introduzido_por"], "art. 1º da Lei nº 14.500, de 2022")
        self.assertEqual(novo2["palavras_por"], "ato-alterador")
        self.assertEqual(novo2["proveniencia_nota"]["linha"], 3)

    def test_nota_de_artigo_apos_filhos_padrao_almg(self):
        texto = (
            "Art. 105 - Regra geral:\n\n"
            "§ 1º - O prazo será de 10 (vinte) dias.\n\n"
            "(Artigo com redação dada pelo art. 1º da Lei nº 7.366, de 2/10/1978.)\n\n"
            "Art. 106 - Outro artigo.\n"
        )
        r = base_registro(
            norma_arquivo="estaduais/MG/br-mg-lei-1973-12-26-6276.md",
            fonte_url="https://www.almg.gov.br/legislacao-mineira/LEI/6276/1973/",
        )
        novo = pp.preencher(r, {r["norma_arquivo"]: texto})
        self.assertEqual(novo["introduzido_por"], "art. 1º da Lei nº 7.366, de 2/10/1978")
        self.assertEqual(novo["palavras_por"], "ato-alterador")
        self.assertEqual(novo["proveniencia_nota"]["linha"], 5)
        self.assertIn("Lei nº 7.366", texto.splitlines()[novo["proveniencia_nota"]["linha"] - 1])

    def test_proveniencia_nota_linha_aponta_para_linha_da_nota_e_nao_do_trecho(self):
        texto = (
            "Art. 20. Texto inicial com 10 (vinte) dias\n"
            "continuação do caput\n"
            "(Redação dada pela Lei nº 14.100, de 2021)\n"
        )
        r = base_registro()
        novo = pp.preencher(r, {r["norma_arquivo"]: texto})
        self.assertEqual(novo["proveniencia_nota"]["linha"], 3)
        self.assertIn("Redação dada", texto.splitlines()[novo["proveniencia_nota"]["linha"] - 1])

    def test_caput_com_redacao_dada_nao_propaga_para_paragrafo_filho(self):
        for nota_caput in (
            "(Redação dada pela Lei nº 14.200, de 2021)",
            "(Caput acrescentado pelo art. 1º da Lei nº 14.200, de 2021.)",
        ):
            with self.subTest(nota_caput=nota_caput):
                texto = (
                    f"Art. 2º Caput alterado. {nota_caput}\n\n"
                    "§ 1º O prazo será de 10 (vinte) dias.\n"
                )
                r = base_registro(fonte_url="https://exemplo.gov.br/lei/12345")
                novo = pp.preencher(r, {r["norma_arquivo"]: texto})
                self.assertNotIn("introduzido_por", novo)
                self.assertNotIn("palavras_por", novo)

    def test_subdispositivo_inline_em_paragrafo_achatado(self):
        texto = (
            "Art. 111. Regime geral. (Redação dada pela EC nº 77, de 10.07.2013) "
            "§ 1º Aposentadoria: (Redação dada pela EC nº 77, de 10.07.2013) "
            "I – invalidez; (Redação dada pela EC nº 36, de 13.12.1999) "
            "II – compulsoriamente, aos setenta anos de idade; (Redação dada pela EC nº 36, de 13.12.1999) "
            "III – voluntariamente. (Redação dada pela EC nº 77, de 10.07.2013)\n"
        )
        r = base_registro(
            norma_arquivo="estaduais/AM/br-am-constituicao-1989.md",
            norma_titulo="CONSTITUIÇÃO DO ESTADO DO AMAZONAS",
            trecho="compulsoriamente, aos setenta anos de idade",
            fonte_url="https://sapl.al.am.leg.br/const.pdf",
        )
        novo = pp.preencher(r, {r["norma_arquivo"]: texto})
        self.assertEqual(novo["introduzido_por"], "EC nº 36, de 13.12.1999")
        self.assertEqual(novo["palavras_por"], "ato-alterador")

    def test_revogacao_almg_dispositivo_revogado(self):
        texto = (
            "Art. 1º Regra alterada. (Artigo com redação dada pela Lei nº 7.000, de 1978.)\n\n"
            "Art. 50 - (Revogado pelo art. 232 da Lei nº 6.763, de 26/12/1975.)\n\n"
            "Dispositivo revogado:\n\n"
            "\"Art. 50 - Prazo de 10 (vinte) dias.\"\n"
        )
        r = base_registro(
            norma_arquivo="estaduais/MG/br-mg-lei-1972-08-01-5960.md",
            fonte_url="https://www.almg.gov.br/legislacao-mineira/LEI/5960/1972/",
            corrigido_depois="desconhecido",
        )
        novo = pp.preencher(r, {r["norma_arquivo"]: texto})
        self.assertEqual(novo["corrigido_depois"], "sim: revogado pelo art. 232 da Lei nº 6.763, de 26/12/1975")
        self.assertNotIn("palavras_por", novo)
        self.assertEqual(novo["proveniencia_nota"]["linha"], 3)


class RedacaoOriginal(unittest.TestCase):
    def test_camara_publicacao_original_inclusive_mp_com_nr(self):
        texto = (
            "MEDIDA PROVISÓRIA Nº 1.999-13, DE 14 DE DEZEMBRO DE 1999.\n\n"
            "Art. 1º A Lei nº 9.000 passa a vigorar:\n"
            "\"Art. 2º Prazo até 31 de junho de 2001.\" (NR)\n"
        )
        r = base_registro(
            trecho="31 de junho de 2001",
            fonte_url=(
                "https://www2.camara.leg.br/legin/fed/medpro/1999/"
                "medidaprovisoria-1999-13-14-dezembro-1999-371785-publicacaooriginal-1-pe.html"
            ),
        )
        novo = pp.preencher(r, {r["norma_arquivo"]: texto})
        self.assertEqual(novo["palavras_por"], "redacao-original")

    def test_diario_oficial_e_frontmatter_original(self):
        r_do = base_registro(
            fonte_url="https://diariooficial.abc.go.gov.br/portal/edicoes/download/6737",
        )
        self.assertEqual(
            pp.preencher(r_do, {r_do["norma_arquivo"]: "Art. 1º 10 (vinte) dias.\n"})["palavras_por"],
            "redacao-original",
        )

        texto_fm = (
            "---\n"
            'edicao_id: "br-federal-resolucao-1970-08-11-1@original"\n'
            'edicao_tipo: "historica"\n'
            "---\n"
            "Art. 1º 10 (vinte) dias.\n"
        )
        r_fm = base_registro(fonte_url="https://legis.senado.leg.br/norma/561098/publicacao/15758328")
        self.assertEqual(pp.preencher(r_fm, {r_fm["norma_arquivo"]: texto_fm})["palavras_por"], "redacao-original")

    def test_introduzido_por_propria_norma_vs_ato_alterador(self):
        r_orig = base_registro(
            introduzido_por="LEI Nº 12.345, DE 10 DE MAIO DE 2010",
            fonte_url="https://exemplo.gov.br/lei/12345",
        )
        self.assertEqual(
            pp.preencher(r_orig, {r_orig["norma_arquivo"]: "Art. 1º 10 (vinte) dias.\n"})["palavras_por"],
            "redacao-original",
        )

        r_alt = base_registro(
            introduzido_por="Lei nº 13.846/2019",
            fonte_url="https://exemplo.gov.br/lei/12345",
        )
        self.assertEqual(
            pp.preencher(r_alt, {r_alt["norma_arquivo"]: "Art. 1º 10 (vinte) dias.\n"})["palavras_por"],
            "ato-alterador",
        )

    def test_nota_em_outro_artigo_nao_infere_redacao_original(self):
        texto = (
            "Art. 1º Regra alterada. (Redação dada pela Lei nº 13.500, de 2017)\n\n"
            "Art. 2º Prazo de 10 (vinte) dias.\n"
        )
        r = base_registro(fonte_url="https://www.planalto.gov.br/ccivil_03/_ato2007-2010/2010/lei/l12345.htm")
        novo = pp.preencher(r, {r["norma_arquivo"]: texto})
        self.assertNotIn("palavras_por", novo)
        self.assertNotIn("introduzido_por", novo)

    def test_ato_ratificado_embutido_e_mesmo_ano_com_data_distinta(self):
        # Decreto ratifica Convênio do mesmo ano: não é a própria norma.
        r_conv = base_registro(
            norma_arquivo="estaduais/MG/br-mg-decreto-1994-08-16-35854.md",
            norma_titulo="DECRETO Nº 35.854, DE 16 DE AGOSTO DE 1994 - Convênio ICMS 88/94",
            introduzido_por="Convênio ICMS 88, de 30 de junho de 1994",
            fonte_url="https://www.almg.gov.br/legislacao-mineira/DEC/35854/1994/",
        )
        novo_conv = pp.preencher(r_conv, {r_conv["norma_arquivo"]: "Cláusula primeira: 10 (vinte) dias.\n"})
        self.assertNotIn("palavras_por", novo_conv)

        # Mesmo tipo, número e ano, mas data posterior diferente -> ato-alterador, nunca redacao-original.
        r_data = base_registro(
            norma_arquivo="federal/br-federal-lei-2010-05-10-12345.md",
            introduzido_por="Lei nº 12.345, de 20 de junho de 2010",
            fonte_url="https://exemplo.gov.br/lei/12345",
        )
        novo_data = pp.preencher(r_data, {r_data["norma_arquivo"]: "Art. 1º 10 (vinte) dias.\n"})
        self.assertEqual(novo_data["palavras_por"], "ato-alterador")

    def test_conflito_entre_introduzido_por_e_publicacao_original_fica_indeterminado(self):
        r_conf = base_registro(
            norma_arquivo="federal/br-federal-decreto-1958-01-28-43120.md",
            introduzido_por="DECRETO Nº 43.120, DE 28 DE JANEIRO DE 1959",
            fonte_url="https://www2.camara.leg.br/legin/fed/decret/1950-1959/decreto-43120-28-janeiro-1958-publicacaooriginal.html",
            evidencia="Publicação original: DECRETO Nº 43.120, DE 28 DE JANEIRO DE 1959",
        )
        novo = pp.preencher(r_conf, {r_conf["norma_arquivo"]: "Art. 1º 10 (vinte) dias.\n"})
        self.assertNotIn("palavras_por", novo)

    def test_identidade_ignora_urls_e_cabecalho_editorial_modificada_pela(self):
        texto_sp = (
            "[Texto compilado](https://www.al.sp.gov.br/lei.complementar/370)\n\n"
            "LEI COMPLEMENTAR Nº 370, DE 19 DE DEZEMBRO DE 1984\n\n"
            "Art. 1º 10 (vinte) dias.\n"
        )
        r_sp = base_registro(
            norma_arquivo="estaduais/SP/br-sp-norma-27737.md",
            norma_titulo="LEI COMPLEMENTAR Nº 370, DE 19 DE DEZEMBRO DE 1984",
            introduzido_por="LEI COMPLEMENTAR Nº 370, DE 19 DE DEZEMBRO DE 1984",
            fonte_url="https://www.al.sp.gov.br/repositorio/legislacao/lei.complementar/1984/lei.complementar-370-19.12.1984.html",
        )
        self.assertEqual(pp.preencher(r_sp, {r_sp["norma_arquivo"]: texto_sp})["palavras_por"], "redacao-original")

        texto_ac = (
            "Modificada pela Lei nº 3.658, de 2020.\n\n"
            "LEI Nº 3.619, DE 27 DE MAIO DE 2020\n\n"
            "Art. 1º 10 (vinte) dias.\n"
        )
        r_ac = base_registro(
            norma_arquivo="estaduais/AC/br-ac-norma-138.md",
            norma_titulo="LEI Nº 3.619, DE 27 DE MAIO DE 2020",
            introduzido_por="LEI Nº 3.619, DE 27 DE MAIO DE 2020",
            fonte_url="https://legis.ac.gov.br/detalhar/138",
        )
        self.assertEqual(pp.preencher(r_ac, {r_ac["norma_arquivo"]: texto_ac})["palavras_por"], "redacao-original")


class CasosAmbiguosDevemFicarVazios(unittest.TestCase):
    def test_texto_sem_historico_editorial_nunca_vira_redacao_original(self):
        texto = "Art. 1º Prazo de 10 (vinte) dias.\n"
        for url in (
            "https://www.planalto.gov.br/ccivil_03/_ato2007-2010/2010/lei/l12345.htm",
            "https://www.almg.gov.br/legislacao-mineira/texto/LEI/12345/2010",
            "https://www.al.sp.gov.br/repositorio/legislacao/lei/2010/lei-12345.html",
        ):
            with self.subTest(url=url):
                r = base_registro(fonte_url=url)
                novo = pp.preencher(r, {r["norma_arquivo"]: texto})
                self.assertNotIn("palavras_por", novo)

    def test_portal_nao_anotado_com_nota_avulsa_fica_vazio(self):
        texto = (
            "Art. 1º Alterado. (Redação dada pela Lei nº 13.000, de 2014)\n\n"
            "Art. 2º Prazo de 10 (vinte) dias.\n"
        )
        r = base_registro(fonte_url="https://portal-desconhecido.gov.br/lei/12345")
        novo = pp.preencher(r, {r["norma_arquivo"]: texto})
        self.assertNotIn("palavras_por", novo)

    def test_compilacao_com_nr_nao_atribuido_fica_vazia(self):
        texto = (
            "Art. 1º Alterado. (Redação dada pela Lei nº 13.000, de 2014)\n\n"
            "Art. 2º Prazo de 10 (vinte) dias. (NR)\n"
        )
        r = base_registro(fonte_url="https://www.planalto.gov.br/ccivil_03/_ato2007-2010/2010/lei/l12345.htm")
        novo = pp.preencher(r, {r["norma_arquivo"]: texto})
        self.assertNotIn("palavras_por", novo)

    def test_pura_renumeracao_nao_atribui_autoria_das_palavras(self):
        texto = "Art. 1º Prazo de 10 (vinte) dias. (Renumerado pela Lei nº 13.000, de 2014)\n"
        r = base_registro(fonte_url="https://www.planalto.gov.br/ccivil_03/_ato2007-2010/2010/lei/l12345.htm")
        novo = pp.preencher(r, {r["norma_arquivo"]: texto})
        self.assertEqual(novo["introduzido_por"], "Lei nº 13.000, de 2014")
        self.assertNotIn("palavras_por", novo)

    def test_notas_conflitantes_no_mesmo_bloco_ficam_vazias(self):
        texto = (
            "Art. 1º Prazo de 10 (vinte) dias. "
            "(Redação dada pela Lei nº 13.000, de 2014) "
            "(Redação dada pela Lei nº 14.000, de 2020)\n"
        )
        r = base_registro(fonte_url="https://www.planalto.gov.br/ccivil_03/_ato2007-2010/2010/lei/l12345.htm")
        novo = pp.preencher(r, {r["norma_arquivo"]: texto})
        self.assertNotIn("introduzido_por", novo)
        self.assertNotIn("palavras_por", novo)

    def test_trecho_dentro_da_propria_nota_editorial_fica_vazio(self):
        texto = (
            "Art. 1º O Fundo tem finalidade ambiental.\n\n"
            "(Redação alterada pela Lei Ordinária nº 3.203, de 31 de junho de 2014).\n"
        )
        r = base_registro(
            tipo="data-impossivel",
            trecho="31 de junho de 2014",
            fonte_url="https://legisla.casacivil.go.gov.br/pesquisa_legislacao/111767",
            evidencia="(Redação alterada pela Lei Ordinária nº 3.203, de 31 de junho de 2014).",
        )
        novo = pp.preencher(r, {r["norma_arquivo"]: texto})
        self.assertNotIn("introduzido_por", novo)
        self.assertNotIn("palavras_por", novo)

    def test_introduzido_por_com_ano_anterior_a_norma_fica_vazio(self):
        r = base_registro(
            norma_arquivo="estaduais/MG/br-mg-decreto-2018-03-26-47394.md",
            introduzido_por="Decreto nº 46.318/2013, alterado pelo Decreto nº 47.216/2017",
            fonte_url="https://www.almg.gov.br/legislacao-mineira/DEC/47394/2018/",
        )
        novo = pp.preencher(r, {r["norma_arquivo"]: "ANEXO I: 10 (vinte) dias.\n"})
        self.assertNotIn("palavras_por", novo)

    def test_trecho_sintetico_nao_localizado_fica_vazio(self):
        texto = "Art. 1º Alterado. (Redação dada pela Lei nº 13.000, de 2014)\n\nArt. 2º Até R$ 10,00.\n"
        r = base_registro(
            tipo="faixas-lacuna-fronteira",
            trecho="inc:1: ≤ R$ 10,00; inc:2: ≥ R$ 11,00",
        )
        novo = pp.preencher(r, {r["norma_arquivo"]: texto})
        self.assertNotIn("palavras_por", novo)

    def test_nao_sobrescreve_valor_existente_e_ignora_nao_confirmado(self):
        texto = "Art. 1º 10 (vinte) dias. (Redação dada pela Lei nº 13.000, de 2014)\n"
        r_exist = base_registro(introduzido_por="Curadoria Manual", palavras_por="redacao-original")
        novo = pp.preencher(r_exist, {r_exist["norma_arquivo"]: texto})
        self.assertEqual(novo["introduzido_por"], "Curadoria Manual")
        self.assertEqual(novo["palavras_por"], "redacao-original")

        r_fp = base_registro(veredito="falso-positivo")
        novo_fp = pp.preencher(r_fp, {r_fp["norma_arquivo"]: texto})
        self.assertNotIn("introduzido_por", novo_fp)
        self.assertNotIn("palavras_por", novo_fp)


class ModoConferir(unittest.TestCase):
    def test_conferir_falha_quando_falta_proveniencia_e_passa_apos_rodar(self):
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            norma = raiz / "federal/br-federal-lei-2010-05-10-12345.md"
            norma.parent.mkdir(parents=True)
            norma.write_text(
                "Art. 1º Prazo de 10 (vinte) dias. (Redação dada pela Lei nº 13.000, de 2014)\n",
                encoding="utf-8",
            )
            dourado = raiz / "verificados.jsonl"
            r1 = base_registro()
            r2 = base_registro(id=2, veredito="falso-positivo")
            linha_r2 = json.dumps(r2, ensure_ascii=False)
            dourado.write_text(json.dumps(r1, ensure_ascii=False) + "\n" + linha_r2 + "\n", encoding="utf-8")

            with mock.patch.object(pp, "RAIZ", raiz), mock.patch.object(pp, "DOURADO", dourado):
                # Falha antes de preencher
                self.assertEqual(pp.main(["--conferir"]), 1)
                # Preenche
                self.assertEqual(pp.main([]), 0)
                # Passa depois de preencher
                self.assertEqual(pp.main(["--conferir"]), 0)
                linhas = dourado.read_text(encoding="utf-8").splitlines()
                self.assertEqual(linhas[1], linha_r2)  # linha inalterada preservada byte a byte
                atualizado = json.loads(linhas[0])
                self.assertEqual(atualizado["introduzido_por"], "Lei nº 13.000, de 2014")
                self.assertEqual(atualizado["palavras_por"], "ato-alterador")

    def test_conferir_falha_quando_confirmado_sem_fonte_ou_evidencia(self):
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            dourado = raiz / "verificados.jsonl"
            r = base_registro(fonte_url="", palavras_por="redacao-original")
            dourado.write_text(json.dumps(r, ensure_ascii=False) + "\n", encoding="utf-8")
            with mock.patch.object(pp, "RAIZ", raiz), mock.patch.object(pp, "DOURADO", dourado):
                self.assertEqual(pp.main(["--conferir"]), 1)


if __name__ == "__main__":
    unittest.main()
