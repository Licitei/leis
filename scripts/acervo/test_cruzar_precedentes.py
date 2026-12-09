"""Testes de cruzar_precedentes.py com fixtures pequenos.

    python3 -m unittest discover -s scripts/acervo -p 'test_*.py'
"""

import csv
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cruzar_precedentes as cp  # noqa: E402


def escrever(raiz, rel, texto):
    caminho = os.path.join(raiz, rel)
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho, "w", encoding="utf-8") as f:
        f.write(texto)


def ficha(classe, numero, decisao, indice, ementa="Ementa curta."):
    especie = {"ADI": "Ação Direta de Inconstitucionalidade", "ADPF": "Arguição", "ADC": "Ação Declaratória"}[classe]
    return (
        f"# STF · {classe} {numero}\n\n"
        f"- **Órgão:** STF\n- **Espécie:** {especie}\n- **Número:** {numero}\n"
        f"- **Identificador:** `stf-{classe.lower()}-{numero}`\n"
        f"- **Fonte:** [Pangea/BNP — CNJ](https://bnp.pdpj.jus.br/pesquisa?orgao=stf&tipo={classe}&nr={numero})\n\n"
        f"## Ementa\n\n{ementa}\n\n## Decisão\n\n{decisao}\n\n## Ato impugnado\n\n{indice}\n\n"
        "[Consultar a decisão no tribunal](https://redir.stf.jus.br/x)\n\nTexto reproduzido de fonte oficial.\n"
    )


class Fixtures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        base = cls.tmp.name
        cls.acervo = os.path.join(base, "leis")
        cls.prec = os.path.join(base, "precedentes")
        a = cls.acervo
        # Federal por nome de arquivo.
        escrever(a, "federal/br-federal-lei-1990-12-11-8112.md",
                 "LEI Nº 8.112, DE 11 DE DEZEMBRO DE 1990\n\nArt. 250. Algo.\n\nArt. 251. Texto sem marca.\n\nArt. 252. Fim.\n")
        escrever(a, "federal/br-federal-lei-1999-11-10-9868.md", "LEI Nº 9.868\n\nArt. 5º Proposta não admite desistência.\n")
        # Estadual por título (nome opaco), com marca no artigo 3.
        escrever(a, "estaduais/BA/br-ba-norma-1.md",
                 "LEI Nº 11.634 DE 12 DE JANEIRO DE 2010\n\nEmenta.\n\nArt. 3º - Com marca (Vide ADI 9999).\n\n"
                 "Art. 5º - Aplica-se aos servidores\nart. 37 da CF quebrado na linha.\n\nArt. 6º - Fim.\n")
        # Duas leis estaduais com mesma identidade: ambígua.
        escrever(a, "estaduais/SP/br-sp-norma-1.md", "# LEI Nº 100, DE 1 DE MARÇO DE 2001\n\nArt. 1º A.\n")
        escrever(a, "estaduais/SP/br-sp-norma-2.md", "# LEI Nº 100, DE 2 DE MARÇO DE 2001\n\nArt. 1º B.\n")
        # Constituição estadual com marca da própria ADI quebrada entre linhas.
        escrever(a, "estaduais/PE/br-pe-constituicao-1989.md",
                 "Art. 97. Caput.\n§ 6º Teto do Estado e Municípios. (Expressão declarada por decisão na ADI\nnº 6811/2021.)\n")
        p = cls.prec
        escrever(p, "tribunais/STF/adi/README.md", "# índice\n")
        escrever(p, "tribunais/STF/adi/stf-adi-449.md", ficha(
            "ADI", "449",
            "Por votação unânime, o Tribunal julgou procedente a ação direta para declarar a inconstitucionalidade do art. 251 da Lei n° 8.112, de 11.12.90.",
            "LEG-FED CF ANO-1988 ART-00005 CF-1988 CONSTITUIÇÃO FEDERAL LEG-FED LEI-008112 ANO-1990 ART-00251"))
        escrever(p, "tribunais/STF/adi/stf-adi-4759.md", ficha(
            "ADI", "4759",
            "O Tribunal julgou procedente o pedido para declarar a inconstitucionalidade do artigo 5º da Lei nº 11.634, de 12 de janeiro de 2010, do Estado da Bahia. "
            "A legislação não admite desistência (art. 5º da Lei n. 9.868/99).",
            "LEG-EST LEI-011634 ANO-2010 ART-00003 ART-00005 LEI ORDINÁRIA, BA LEG-FED LEI-009868 ANO-1999 ART-00005"))
        escrever(p, "tribunais/STF/adi/stf-adi-10.md", ficha(
            "ADI", "10",
            "O Tribunal julgou improcedente a ação quanto à Lei nº 100/2001 do Estado de São Paulo.",
            "LEG-EST LEI-000100 ANO-2001 (SP)"))
        escrever(p, "tribunais/STF/adi/stf-adi-11.md", ficha(
            "ADI", "11",
            "O Tribunal julgou procedente a ação para declarar a inconstitucionalidade do art. 3º da Lei 11.634/2010 do Estado da Bahia.",
            "LEG-EST LEI-011634 ANO-2010 ART-00003 LEI ORDINÁRIA"))  # sem UF no índice
        escrever(p, "tribunais/STF/adi/stf-adi-6811.md", ficha(
            "ADI", "6811",
            "O Tribunal julgou procedente o pedido para declarar a inconstitucionalidade da expressão “e Municípios”, constante do art. 97, § 6º, da Constituição do Estado de Pernambuco.",
            "LEG-EST CES ANO-1989 ART-00097 PAR-00006 (PE)"))
        escrever(p, "tribunais/STF/sv/stf-sv-5.md",
                 "# STF · SV 5\n\n- **Número:** 5\n\n## Questão submetida a julgamento\n\n"
                 "A falta de defesa técnica não ofende a Constituição, vide art. 5º da Lei nº 9.868/1999.\n")
        cls.saida = os.path.join(base, "saida")
        cp.main(["--precedentes", p, "--acervo", a, "--saida", cls.saida])
        with open(os.path.join(cls.saida, "precedentes-normas.jsonl"), encoding="utf-8") as f:
            cls.ligacoes = [json.loads(l) for l in f]
        with open(os.path.join(cls.saida, "dispositivos-sem-marca.csv"), encoding="utf-8") as f:
            cls.sem_marca = list(csv.DictReader(f))
        with open(os.path.join(cls.saida, "precedentes-normas-resumo.json"), encoding="utf-8") as f:
            cls.resumo = json.load(f)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def ligacao(self, numero, arquivo_contem):
        return [l for l in self.ligacoes if l["numero"] == numero and arquivo_contem in l["norma_arquivo"]]

    def test_liga_federal_com_dispositivo(self):
        ls = self.ligacao("449", "8112")
        self.assertEqual([l["dispositivo"] for l in ls], ["art. 251"])
        self.assertEqual(ls[0]["resultado"], "procedente")
        self.assertEqual(ls[0]["precedente_path"], "tribunais/STF/adi/stf-adi-449.md")
        self.assertIn("art. 251 da Lei", ls[0]["trecho"])

    def test_cf_e_parametro_nao_ligado(self):
        self.assertFalse([l for l in self.ligacoes if "constituicao-1988" in l["norma_arquivo"]])

    def test_estadual_resolve_por_titulo_e_uf(self):
        ls = self.ligacao("4759", "br-ba-norma-1")
        self.assertEqual({l["dispositivo"] for l in ls}, {"art. 5"})
        self.assertEqual(ls[0]["norma"]["uf"], "BA")

    def test_norma_acessoria_nao_e_declarada(self):
        # Lei 9.868 é citada na mesma decisão, mas não como objeto declarado.
        self.assertTrue(self.ligacao("4759", "9868"))
        self.assertFalse([r for r in self.sem_marca if "9868" in r["norma_arquivo"]])

    def test_ambigua_nao_liga(self):
        self.assertFalse(self.ligacao("10", "estaduais/SP"))
        self.assertEqual(self.resumo["por_classe"]["ADI"]["ambiguas"], 1)
        self.assertEqual(len(self.resumo["ambiguas"][0]["candidatos"]), 2)

    def test_uf_ausente_nao_liga(self):
        self.assertFalse([l for l in self.ligacoes if l["numero"] == "11"])
        self.assertEqual(self.resumo["por_classe"]["ADI"]["uf_ausente_ou_ambigua_no_indice"], 1)

    def test_sem_marca(self):
        pares = {(r["numero"], r["dispositivo"]) for r in self.sem_marca}
        self.assertIn(("449", "art. 251"), pares)
        # art. 5 da lei baiana: sem marca, mesmo com "art. 37" em linha quebrada.
        self.assertIn(("4759", "art. 5"), pares)
        # Marca da própria ADI quebrada entre linhas conta como marca.
        self.assertNotIn(("6811", "art. 97"), pares)
        self.assertEqual(self.resumo["dispositivos_sem_marca"]["com_marca_da_propria_acao"], 1)

    def test_sv_livre_federal(self):
        ls = [l for l in self.ligacoes if l["classe"] == "SV"]
        self.assertEqual([(l["norma_arquivo"], l["dispositivo"]) for l in ls],
                         [("federal/br-federal-lei-1999-11-10-9868.md", "art. 5")])

    def test_readme_nao_conta(self):
        self.assertEqual(self.resumo["por_classe"]["ADI"]["arquivos"], 5)


class Unidades(unittest.TestCase):
    def test_artigos_da_lista(self):
        t = cp.sem_acento("arts. 18, § 5º, 19, VI, 21 e 46, XI, XVIII e XXI, todos da Lei 11.612/2009")
        i = t.index("lei 11")
        self.assertEqual(cp.artigos_colados(t, i, i + 14), ["18", "19", "21", "46"])

    def test_artigo_depois_da_norma(self):
        t = cp.sem_acento("(Lei nº 9.868/1999, art. 3º, I)")
        (i, j), = cp.citacoes_no_texto(t, "lei", "9868")
        self.assertEqual(cp.artigos_colados(t, i, j), ["3"])
        t = cp.sem_acento("arts. 53, §§ 6º e 7º; e 55, § 1º, da Constituição do Estado")
        self.assertEqual(cp.artigos_da_lista(t[6:])[0], ["53"])

    def test_resultado(self):
        self.assertEqual(cp.resultado_da_decisao("O Tribunal julgou improcedente a ação."), "improcedente")
        self.assertEqual(cp.resultado_da_decisao("julgou procedente, em parte, o pedido"), "parcialmente procedente")
        self.assertEqual(cp.resultado_da_decisao("O Tribunal não conheceu da ação."), "não conhecida")

    def test_uf_do_segmento(self):
        self.assertEqual(cp.uf_do_segmento("LEG-EST LEI-1 ANO-2001 LEI ORDINÁRIA, ES"), {"ES"})
        self.assertEqual(cp.uf_do_segmento("LEG-EST CES ANO-1989 ART-00012 (RS)."), {"RS"})
        self.assertEqual(cp.uf_do_segmento("LEG-EST LEI-1 ANO-2001 LEI ORDINÁRIA"), set())

    def test_sem_acento_preserva_tamanho(self):
        s = "Constituição nº 5 ﬁm"
        self.assertEqual(len(cp.sem_acento(s)), len(s))

    def test_titulo(self):
        self.assertEqual(cp.identidade_por_titulo("**LEI N.º 11.102 DE 15 DE JANEIRO DE 2026**\n"), ("lei", "11102", "2026"))
        self.assertEqual(cp.identidade_por_titulo("# LEI COMPLEMENTAR Nº 3, DE 22 DE AGOSTO DE 1990\n"),
                         ("lei-complementar", "3", "1990"))



class TabelaDoc(unittest.TestCase):
    def test_tabela_sai_do_resumo_e_substitui_so_o_bloco(self):
        doc = {"precedentes_revisao": "abc", "por_classe": {
            "ADI": {"arquivos": 7, "ligacoes_norma": 3, "dispositivos_sem_marca": 1},
            "ADC": {"arquivos": 2}}}
        tabela = cp.tabela_contagens(doc)
        self.assertIn("| contagem | ADC | ADI |", tabela)
        self.assertIn("| arquivos (sem README) | 2 | 7 |", tabela)
        self.assertIn("| ligações a norma (resolvidas) | 0 | 3 |", tabela)
        self.assertIn("`abc`", tabela)
        texto = f"antes\n{cp.INICIO}\nvelho 999\n{cp.FIM}\ndepois\n"
        novo = cp.bloco_doc(texto, tabela)
        self.assertNotIn("999", novo)
        self.assertTrue(novo.startswith("antes\n") and novo.endswith(f"{cp.FIM}\ndepois\n"))
        self.assertEqual(cp.bloco_doc(novo, tabela), novo)

if __name__ == "__main__":
    unittest.main()
