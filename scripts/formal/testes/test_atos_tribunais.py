#!/usr/bin/env python3
"""Testes offline para o coletor de atos dos 12 tribunais prioritários.

Não realiza chamadas de rede: usa fixtures HTML locais de portarias, resoluções,
comunicados e tabelas para validar todos os 12 adaptadores, os dados reais em
`tribunais.json` + `pendentes/tribunais.json` e testes negativos de proveniência.

Uso:
    python3 -m unittest scripts/formal/testes/test_atos_tribunais.py -v
"""

from __future__ import annotations

import copy
import datetime as dt
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parents[3]
SCRIPTS_FORMAL = RAIZ / "scripts/formal"
SCRIPT = SCRIPTS_FORMAL / "coletar_atos_tribunais.py"

if str(SCRIPTS_FORMAL) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_FORMAL))

import coletar_atos_tribunais as cat  # noqa: E402
import validar_calendario as vc  # noqa: E402


def _base_tmp() -> Path:
    base = Path(os.environ.get("TMPDIR") or (Path.home() / ".cache/ci-tmp"))
    base.mkdir(parents=True, exist_ok=True)
    return base


class ClienteHttpFixture:
    """Cliente HTTP 100% offline alimentado por fixtures locais e falhas simuladas."""

    def __init__(self, paginas: dict[str, str], falhas: dict[str, cat.ErroColetaPortal] | None = None) -> None:
        self.paginas = paginas
        self.falhas = falhas or {}

    def obter_html(self, url: str) -> cat.RespostaHttp:
        if url in self.falhas:
            raise self.falhas[url]
        if url not in self.paginas:
            raise cat.ErroColetaPortal("erro_http", f"HTTP 404 (fixture ausente) em {url}")
        return cat.RespostaHttp(url_final=url, status=200, corpo=self.paginas[url])


FIXTURES_HTML: dict[str, str] = {
    cat.AdaptadorSTF.URL_CALENDARIO: """
        <html><body>
        <h3>Calendário - 2026</h3>
        <p><a href="https://atosnormativos.stf.jus.br/visualizador/x">Portaria 124/2026/GDG</a> - Suspende os prazos processuais no período de 2 a 31 de julho de 2026.</p>
        <p><a href="https://atosnormativos.stf.jus.br/visualizador/y">Resolução 923/2026/GPR</a> - Fica suspensa, nos dias 12 e 13 de novembro de 2026, a contagem dos prazos processuais dos feitos em tramitação no Supremo Tribunal Federal, nos termos do art. 105, § 2º, do Regimento Interno.</p>
        </body></html>
    """,
    cat.AdaptadorSTF.URL_NOTICIA_DEZ_2026: """
        <html><body>
        <p>O Supremo Tribunal Federal (STF) não terá expediente na segunda-feira (7) e na terça-feira (8), em razão de ponto facultativo e do feriado do Dia da Justiça (Lei 5.010/1966), respectivamente.</p>
        <p>O calendário de feriados e pontos facultativos do STF para 2026 foi estabelecido pela <a href="#">Portaria 189/2025</a> da Diretoria-Geral do Tribunal.</p>
        </body></html>
    """,
    cat.AdaptadorSTJ.urls_fonte[4]: """
        <html><body>
        <p>O Superior Tribunal de Justiça (STJ) informa que, devido às férias forenses, os prazos processuais ficarão suspensos de 2 a 31 de julho, conforme consta da <a href="#">Portaria STJ/GP 455/2026</a>.</p>
        </body></html>
    """,
    cat.AdaptadorTST.URL_JUSLABORIS_LISTA: """
        <html><body>
        <a href="/handle/20.500.12178/273381">Ato Conjunto n. 68/TST.CSJT.GP, de 13 de novembro de 2026</a>
        </body></html>
    """,
    cat.AdaptadorTST.URL_ATO_CONJ_68: """
        <html><body>
        <h1>Ato Conjunto n. 68/TST.CSJT.GP, de 13 de novembro de 2026</h1>
        <div>Dispõe sobre a suspensão da contagem dos prazos processuais, no âmbito da Justiça do Trabalho, nos dias 12 e 13 de novembro de 2026, em razão da instabilidade dos serviços da Microsoft.</div>
        </body></html>
    """,
    cat.AdaptadorTJSP.URL_COM_83777: """
        <html><body>
        <p>Portaria Presidência Nº 551 DE 13 DE novembro DE 2026.</p>
        <p>Dispõe sobre a suspensão dos prazos processuais nos dias 12 e 13 de novembro de 2026, em razão da instabilidade dos serviços da Microsoft.</p>
        </body></html>
    """,
    cat.AdaptadorTJSP.URL_IND_84328: """
        <html><body>
        <p>Para os fins do artigo 8º da Resolução TJSP nº 551/2011, artigo 3º do Provimento nº 87/2013 da Presidência do TJSP, artigo 3º do Provimento CG Nº 26/2013, a Secretaria de Tecnologia da Informação (STI) comunica que, devido a problemas de ordem técnica, o sistema EPROC apresentou Indisponibilidade, por tempo superior a 60 minutos, das 8h00 às 10h40 do dia 27/11/2026.</p>
        </body></html>
    """,
    cat.AdaptadorTJMG.URL_2026_PC1798: """
        <html><body>
        <ul>
          <li>1º, 2 e 3 de abril: Semana Santa</li>
          <li>8 de dezembro: Dia da Justiça</li>
        </ul>
        <h3>Suspensões de expediente</h3>
        <p>Fica suspenso o expediente forense, nos seguintes dias:</p>
        <ul><li>7 e 20 de janeiro de 2026</li><li>20 de abril de 2026</li></ul>
        <a href="x.pdf">Portaria Conjunta 1.798/PR/2026</a>
        </body></html>
    """,
    cat.AdaptadorTRF1.URL_PORTARIA_5_2026: """
        <html><body>
        <p>PORTARIA PRESI 5/2026</p>
        <p>V – 20 de abril, ponto facultativo;</p>
        <p>XXI – 20 de dezembro de 2026 a 6 de janeiro de 2027 , recesso forense (art. 62, inc. I, da Lei 5.010, de 30 de maio de 1966);</p>
        </body></html>
    """,
    cat.AdaptadorTRF2.URL_CALENDARIO: """
        <html><body><table>
        <tr><th>Data(s)</th><th>Feriado / suspensão</th><th>Abrangência</th><th>Motivo/ato</th></tr>
        <tr><td>Seg, 20/Abr</td><td>Ponto Facultativo</td><td>Estadual</td><td>PORTARIA PRES/TRF2 Nº 30, de 21 de janeiro de 2026</td></tr>
        <tr><td>Qui, 12/Nov a Sex, 13/Nov</td><td>Suspensão dos prazos processuais em razão da instabilidade dos serviços da Microsoft.</td><td>Nacional</td><td>PORTARIA PRESIDÊNCIA Nº 551 DE 13 DE NOVEMBRO DE 2026 (CNJ)</td></tr>
        </table></body></html>
    """,
    cat.AdaptadorTRF4.URL_AVISO_4553: """
        <html><body>
        <p>Em decorrência da interrupção do acesso externo aos sistemas da 4ª região, interrompido na quarta-feira (21/10) por medida de segurança, os prazos processuais no eproc foram suspensos neste dia (21/10/2026).</p>
        <p>Portaria TRF4 n. 917/2026</p>
        </body></html>
    """,
    cat.AdaptadorTRF5.URL_FERIADOS: """
        <html><body>
        <table>
          <tr><th>Mês</th><th>Feriados</th></tr>
          <tr><td>Janeiro</td><td>01 a 06.01.2026 (quinta-feira a terça-feira) — Recesso judiciário (Lei Federal nº 5.010/66)</td></tr>
          <tr><td>Março</td><td>06.03.2026 (sexta-feira) — Data Magna do Estado de Pernambuco (Lei Estadual nº 13.835/2009)</td></tr>
        </table>
        </body></html>
    """,
    cat.AdaptadorTRF6.URL_OUT_IND: """
        <html><body>
        <p>O Tribunal Regional Federal da 6ª Região (TRF6) suspendeu o expediente em toda a instituição e em suas subseções judiciárias nesta quarta-feira (21/10), em razão da indisponibilidade temporária do sistema "eproc" e de outros sistemas institucionais. A medida consta da Decisão PRESI 309/2026, assinada pelo presidente do TRF6. Além da suspensão do expediente, a decisão determina a suspensão dos prazos processuais durante o período de indisponibilidade dos sistemas.</p>
        </body></html>
    """,
}


class TestAdaptadoresOffline(unittest.TestCase):
    def test_todos_12_adaptadores_registrados(self) -> None:
        self.assertEqual(set(cat.ADAPTADORES.keys()), set(cat.TRIBUNAIS_PRIORITARIOS))
        self.assertEqual(len(cat.ADAPTADORES), 12)

    def test_adaptadores_individuais_com_fixtures_locais(self) -> None:
        stf = cat.AdaptadorSTF.parse_calendario_html(
            cat.AdaptadorSTF.URL_CALENDARIO, FIXTURES_HTML[cat.AdaptadorSTF.URL_CALENDARIO]
        )
        self.assertEqual(len(stf), 2)
        self.assertEqual(stf[0]["vigente_de"], "2026-07-02")
        self.assertEqual(stf[0]["vigente_ate"], "2026-07-31")

        stj = cat.AdaptadorSTJ.parse_noticia_html(
            cat.AdaptadorSTJ.urls_fonte[4], FIXTURES_HTML[cat.AdaptadorSTJ.urls_fonte[4]]
        )
        self.assertEqual(len(stj), 1)
        self.assertEqual(stj[0]["tipo"], "suspensao")

        tst = cat.AdaptadorTST.parse_item_html(
            cat.AdaptadorTST.URL_ATO_CONJ_68, FIXTURES_HTML[cat.AdaptadorTST.URL_ATO_CONJ_68]
        )
        self.assertEqual(len(tst), 1)
        self.assertEqual(tst[0]["vigente_de"], "2026-11-12")
        self.assertEqual(tst[0]["vigente_ate"], "2026-11-13")

        tjsp_susp = cat.AdaptadorTJSP.parse_comunicado_html(
            cat.AdaptadorTJSP.URL_COM_83777, FIXTURES_HTML[cat.AdaptadorTJSP.URL_COM_83777]
        )
        tjsp_ind = cat.AdaptadorTJSP.parse_comunicado_html(
            cat.AdaptadorTJSP.URL_IND_84328, FIXTURES_HTML[cat.AdaptadorTJSP.URL_IND_84328]
        )
        self.assertEqual(tjsp_susp[0]["tipo"], "suspensao")
        self.assertEqual(tjsp_ind[0]["tipo"], "indisponibilidade")

        tjrj_fixture = """
            <html><body><table>
              <tr><th>Data</th><th>Motivo</th><th>Abrangência</th><th>Ato</th></tr>
              <tr><td>20/04/2026</td><td>Ponto Facultativo</td><td>Estadual</td><td>Ato Executivo TJ 50/2026</td></tr>
            </table></body></html>
        """
        tjrj = cat.AdaptadorTJRJ.parse_html(cat.AdaptadorTJRJ.urls_fonte[0], tjrj_fixture)
        self.assertEqual(len(tjrj), 1)
        self.assertEqual(tjrj[0]["abrangencia"], {"escopo": "tribunal", "codigo": "TJRJ"})

        tjmg = cat.AdaptadorTJMG.parse_informe_html(
            cat.AdaptadorTJMG.URL_2026_PC1798, FIXTURES_HTML[cat.AdaptadorTJMG.URL_2026_PC1798]
        )
        self.assertEqual(len(tjmg), 3)

        trf1 = cat.AdaptadorTRF1.parse_portaria_html(
            cat.AdaptadorTRF1.URL_PORTARIA_5_2026, FIXTURES_HTML[cat.AdaptadorTRF1.URL_PORTARIA_5_2026]
        )
        self.assertEqual(len(trf1), 2)

        trf2 = cat.AdaptadorTRF2.parse_tabela_html(
            cat.AdaptadorTRF2.URL_CALENDARIO, FIXTURES_HTML[cat.AdaptadorTRF2.URL_CALENDARIO]
        )
        self.assertEqual(len(trf2), 2)

        trf3_fixture = """
            <html><body>
            <p>Portaria CATRF3R nº 53 de 20/02/2026 - Sobre suspensão de prazos e do expediente presencial no Tribunal Regional Federal da 3ª Região, no dia 02.03.2026.</p>
            </body></html>
        """
        trf3 = cat.AdaptadorTRF3.parse_html(cat.AdaptadorTRF3.urls_fonte[0], trf3_fixture)
        self.assertEqual(len(trf3), 1)
        self.assertEqual(trf3[0]["abrangencia"], {"escopo": "tribunal", "codigo": "TRF3"})

        trf4 = cat.AdaptadorTRF4.parse_aviso_html(
            cat.AdaptadorTRF4.URL_AVISO_4553, FIXTURES_HTML[cat.AdaptadorTRF4.URL_AVISO_4553]
        )
        self.assertEqual(len(trf4), 1)
        self.assertEqual(trf4[0]["tipo"], "indisponibilidade")

        trf5 = cat.AdaptadorTRF5.parse_feriados_html(
            cat.AdaptadorTRF5.URL_FERIADOS, FIXTURES_HTML[cat.AdaptadorTRF5.URL_FERIADOS]
        )
        self.assertEqual(len(trf5), 2)
        self.assertEqual(trf5[0]["vigente_de"], "2026-01-01")
        self.assertEqual(trf5[0]["vigente_ate"], "2026-01-06")

        trf6 = cat.AdaptadorTRF6.parse_noticia_html(
            cat.AdaptadorTRF6.URL_OUT_IND, FIXTURES_HTML[cat.AdaptadorTRF6.URL_OUT_IND]
        )
        self.assertEqual(len(trf6), 1)
        self.assertEqual(trf6[0]["tipo"], "indisponibilidade")

    def test_coleta_completa_offline_cobre_12_tribunais_e_registra_pendentes(self) -> None:
        falhas = {
            u: cat.ErroColetaPortal("erro_tls", f"SSL fail {u}") for u in cat.AdaptadorTJRJ.urls_fonte
        }
        falhas.update(
            {u: cat.ErroColetaPortal("timeout", f"Timeout {u}") for u in cat.AdaptadorTRF3.urls_fonte}
        )
        cliente = ClienteHttpFixture(FIXTURES_HTML, falhas=falhas)
        doc_trib, doc_pend = cat.coletar_todos(cliente=cliente, data_execucao="2026-12-14")

        with tempfile.TemporaryDirectory(dir=_base_tmp()) as tmp:
            pasta = Path(tmp)
            p_trib = pasta / "tribunais.json"
            p_pend = pasta / "pendentes_tribunais.json"
            p_trib.write_text(json.dumps(doc_trib, ensure_ascii=False), encoding="utf-8")
            p_pend.write_text(json.dumps(doc_pend, ensure_ascii=False), encoding="utf-8")
            erros = cat.conferir_arquivos(p_trib, p_pend, repo_root=RAIZ)
            self.assertEqual(erros, [], erros)

        pendentes_codigos = [p["codigo"] for p in doc_pend["pendentes"]]
        self.assertEqual(pendentes_codigos, ["TJRJ", "TRF3"])


class TestRejeicaoProvenienca(unittest.TestCase):
    def _registro_valido(self) -> dict[str, Any]:
        return cat.montar_registro_tribunal(
            reg_id="stf-teste-prov",
            nome="Suspensão de teste",
            codigo_tribunal="STF",
            tipo="suspensao",
            inicio=dt.date(2026, 7, 2),
            fim=dt.date(2026, 7, 31),
            urn_lexml="urn:lex:br:supremo.tribunal.federal:portaria:2026;124",
            artigo="art. 1º",
            link_oficial="https://portal.stf.jus.br/textos/verTexto.asp",
            trecho="Portaria 124/2026/GDG - Suspende os prazos processuais no período de 2 a 31 de julho de 2026.",
        )

    def test_rejeita_link_nao_jus_br_ou_ausente(self) -> None:
        urls_invalidas = [
            "",
            "https://www.planalto.gov.br/ccivil_03/leis/l5010.htm",
            "https://example.com/portaria.html",
            "https://jus.br.atacante.com/ato",
            "ftp://portal.stf.jus.br/ato",
        ]
        for url in urls_invalidas:
            with self.subTest(url=url):
                with self.assertRaises(cat.ErroProveniencaTribunal):
                    cat.montar_registro_tribunal(
                        reg_id="stf-invalido",
                        nome="Teste",
                        codigo_tribunal="STF",
                        tipo="suspensao",
                        inicio=dt.date(2026, 7, 2),
                        fim=dt.date(2026, 7, 2),
                        urn_lexml="urn:lex:br:supremo.tribunal.federal:portaria:2026;1",
                        artigo="art. 1º",
                        link_oficial=url,
                        trecho="Trecho oficial",
                    )
                reg = self._registro_valido()
                reg["norma"]["link_oficial"] = url
                self.assertTrue(cat.validar_registro_tribunal(reg, repo_root=RAIZ))

    def test_rejeita_trecho_vazio_ou_sha256_divergente(self) -> None:
        for trecho in ("", "   ", "\n\t"):
            with self.subTest(trecho=trecho):
                with self.assertRaises(cat.ErroProveniencaTribunal):
                    cat.montar_registro_tribunal(
                        reg_id="stf-sem-trecho",
                        nome="Teste",
                        codigo_tribunal="STF",
                        tipo="suspensao",
                        inicio=dt.date(2026, 7, 2),
                        fim=dt.date(2026, 7, 2),
                        urn_lexml="urn:lex:br:supremo.tribunal.federal:portaria:2026;1",
                        artigo="art. 1º",
                        link_oficial="https://portal.stf.jus.br/ato",
                        trecho=trecho,
                    )
                reg = self._registro_valido()
                reg["norma"]["trecho"] = trecho
                self.assertTrue(cat.validar_registro_tribunal(reg, repo_root=RAIZ))

        reg_hash_ruim = self._registro_valido()
        reg_hash_ruim["norma"]["sha256_trecho"] = "a" * 64
        erros = cat.validar_registro_tribunal(reg_hash_ruim, repo_root=RAIZ)
        self.assertTrue(any("sha256_trecho" in e for e in erros), erros)

    def test_rejeita_arquivo_corpus_nao_nulo_e_escopo_invalido(self) -> None:
        reg_corpus = self._registro_valido()
        reg_corpus["norma"]["arquivo_corpus"] = "federal/br-federal-lei-1949-04-06-662.md"
        self.assertTrue(cat.validar_registro_tribunal(reg_corpus, repo_root=RAIZ))

        reg_escopo = copy.deepcopy(self._registro_valido())
        reg_escopo["abrangencia"] = {"escopo": "nacional", "codigo": "BR"}
        self.assertTrue(cat.validar_registro_tribunal(reg_escopo, repo_root=RAIZ))


class TestDadosReaisTribunais(unittest.TestCase):
    TRIBUNAIS_PATH = SCRIPTS_FORMAL / "dados/calendario/tribunais.json"
    PENDENTES_PATH = SCRIPTS_FORMAL / "dados/calendario/pendentes/tribunais.json"

    def test_arquivos_existem_e_conferir_passa(self) -> None:
        self.assertTrue(self.TRIBUNAIS_PATH.is_file())
        self.assertTrue(self.PENDENTES_PATH.is_file())
        erros = cat.conferir_arquivos(self.TRIBUNAIS_PATH, self.PENDENTES_PATH, repo_root=RAIZ)
        self.assertEqual(erros, [], erros)
        self.assertEqual(vc.validar_arquivo(self.TRIBUNAIS_PATH, repo_root=RAIZ), [])

    def test_cobertura_integral_dos_12_tribunais_e_proveniencia(self) -> None:
        doc_t = json.loads(self.TRIBUNAIS_PATH.read_text(encoding="utf-8"))
        doc_p = json.loads(self.PENDENTES_PATH.read_text(encoding="utf-8"))

        self.assertGreater(len(doc_t["registros"]), 0)
        codigos_t = set()
        for reg in doc_t["registros"]:
            self.assertEqual(reg["abrangencia"]["escopo"], "tribunal")
            cod = reg["abrangencia"]["codigo"]
            self.assertIn(cod, cat.TRIBUNAIS_SET)
            codigos_t.add(cod)
            self.assertIn(
                reg["tipo"],
                {"suspensao", "recesso", "feriado", "ponto_facultativo", "indisponibilidade"},
            )
            norma = reg["norma"]
            self.assertTrue(cat.eh_link_oficial_jus_br(norma["link_oficial"]), norma["link_oficial"])
            self.assertTrue(norma["trecho"].strip())
            self.assertEqual(norma["sha256_trecho"], vc.calcular_sha256_trecho(norma["trecho"]))
            self.assertIsNone(norma["arquivo_corpus"])

        codigos_p = {p["codigo"] for p in doc_p["pendentes"]}
        self.assertEqual(codigos_t & codigos_p, set())
        self.assertEqual(codigos_t | codigos_p, cat.TRIBUNAIS_SET)

    def test_cli_conferir_offline_passa(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--conferir"],
            capture_output=True,
            text=True,
            cwd=RAIZ,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("atos-tribunais: ok", proc.stdout)


if __name__ == "__main__":
    unittest.main()
