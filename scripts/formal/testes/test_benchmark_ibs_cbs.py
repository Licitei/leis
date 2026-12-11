#!/usr/bin/env python3
"""Testes do benchmark diferencial IBS/CBS 2026–2028 (Fatia 1).

Valida:
- schema exato de 8 colunas em `benchmark/divergencias.csv`;
- consistência de `benchmark/comparacao-2026-2028.json`;
- pergunta sobre '31 de junho de 2026' e ausência de respostas inventadas em
  `benchmark/perguntas-llm.json`;
- declarações obrigatórias e links em `benchmark/README.md`;
- ausência de termos proibidos em todos os artefatos de `benchmark/`;
- lógica diferencial de `benchmark/executar_diferencial.py` e `benchmark/rodar_llm_local.py`
  em fixtures sintéticos (sem exigir Java nem rede).

Uso: python3 -m unittest discover -s scripts/formal/testes -p 'test_*.py'
"""

from __future__ import annotations

import csv
import importlib.util
import io
import json
import re
import sys
import unittest
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parents[3]
BENCH_DIR = RAIZ / "benchmark"
CSV_PATH = BENCH_DIR / "divergencias.csv"
COMP_JSON_PATH = BENCH_DIR / "comparacao-2026-2028.json"
PERGUNTAS_PATH = BENCH_DIR / "perguntas-llm.json"
README_PATH = BENCH_DIR / "README.md"
CENARIOS_PATH = RAIZ / "results" / "cenarios-reforma.json"
LINK_RE = re.compile(r"\]\(([^)#\s]+)(?:#[^)]*)?\)")

COLUNAS_ESPERADAS = [
    "cenario",
    "valor_leis",
    "valor_calculadora",
    "conta",
    "motivo",
    "texto_oficial",
    "fonte",
    "auditado",
]


def _carregar_modulo(nome: str, caminho: Path) -> Any:
    spec = importlib.util.spec_from_file_location(nome, caminho)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[nome] = mod
    spec.loader.exec_module(mod)
    return mod


DIF = _carregar_modulo("benchmark_executar_diferencial", BENCH_DIR / "executar_diferencial.py")
LLM = _carregar_modulo("benchmark_rodar_llm_local", BENCH_DIR / "rodar_llm_local.py")


class ClienteSintetico:
    """Cliente em memória simulando a API da Calculadora 1.7.3 para testes unitários."""

    def __init__(
        self,
        *,
        ibs_2027_404: bool = True,
        delta_cbs_valor_centavos: int = 0,
        pis_cofins_2027_ignorado: bool = True,
    ) -> None:
        self.ibs_2027_404 = ibs_2027_404
        self.delta_cbs_valor_centavos = delta_cbs_valor_centavos
        self.pis_cofins_2027_ignorado = pis_cofins_2027_ignorado

    def get_json(self, path: str) -> tuple[int, dict[str, str], Any]:
        if "data=2026-" in path:
            if "aliquota-uniao" in path:
                return 200, {}, {"aliquotaReferencia": 0.9}
            if "aliquota-uf" in path:
                return 200, {}, {"aliquotaReferencia": 0.1}
            if "aliquota-municipio" in path:
                return 200, {}, {"aliquotaReferencia": 0.0}
        if "aliquota-uniao" in path:
            return 404, {}, {"status": 404, "title": "Alíquota não encontrada"}
        if self.ibs_2027_404:
            return 404, {}, {"status": 404, "title": "Alíquota não encontrada"}
        return 200, {}, {"aliquotaReferencia": 0.05}

    def post_json(self, path: str, payload: dict[str, Any]) -> tuple[int, dict[str, str], Any]:
        headers = {"x-calc-app-version": "1.7.3", "x-calc-db-version": "V0074"}
        if path == "/base-calculo/base-calculo-unificada":
            ano = int(payload["anoFatoGerador"])
            if ano == 2026 or not self.pis_cofins_2027_ignorado:
                base = payload["vProd"] - payload["vPIS"] - payload["vCOFINS"]
                return 200, headers, {"baseRG": base, "avisos": []}
            return (
                200,
                headers,
                {
                    "baseRG": payload["vProd"],
                    "avisos": [
                        f"Campo vCOFINS não compõe as bases para o ano {ano} (vigência 2026–2026) e foi ignorado no cálculo",
                        f"Campo vPIS não compõe as bases para o ano {ano} (vigência 2026–2026) e foi ignorado no cálculo",
                    ],
                },
            )

        if path == "/regime-geral":
            item = payload["itens"][0]
            base_centavos = DIF.reais_para_centavos(item["baseCalculo"])
            ano = int(payload["dhFatoGerador"][:4])
            if ano == 2026:
                p_uf, p_mun, p_cbs = 10, 0, 90
                simulado = False
            else:
                nom = item["aliquotasNominais"]
                p_uf = DIF.pct_para_bps(nom["ibsEstadual"])
                p_mun = DIF.pct_para_bps(nom["ibsMunicipal"])
                p_cbs = DIF.pct_para_bps(nom["cbs"])
                simulado = True
                headers["x-warning-dados-simulados"] = "6"

            v_uf = (base_centavos * p_uf) // 10000
            v_mun = (base_centavos * p_mun) // 10000
            v_cbs = (base_centavos * p_cbs) // 10000 + self.delta_cbs_valor_centavos
            return (
                200,
                headers,
                {
                    "objetos": [
                        {
                            "nObj": 1,
                            "calculoSimulado": simulado,
                            "tribCalc": {
                                "IBSCBS": {
                                    "CST": "000",
                                    "cClassTrib": "000001",
                                    "gIBSCBS": {
                                        "vBC": f"{base_centavos / 100:.2f}",
                                        "gIBSUF": {
                                            "pIBSUF": f"{p_uf / 100:.2f}",
                                            "vIBSUF": f"{v_uf / 100:.2f}",
                                        },
                                        "gIBSMun": {
                                            "pIBSMun": f"{p_mun / 100:.2f}",
                                            "vIBSMun": f"{v_mun / 100:.2f}",
                                        },
                                        "vIBS": f"{(v_uf + v_mun) / 100:.2f}",
                                        "gCBS": {
                                            "pCBS": f"{p_cbs / 100:.2f}",
                                            "vCBS": f"{v_cbs / 100:.2f}",
                                        },
                                    },
                                }
                            },
                        }
                    ]
                },
            )
        raise AssertionError(f"endpoint sintético inesperado: {path}")


class TestBenchmarkIbsCbsArtefatos(unittest.TestCase):
    def test_divergencias_csv_schema_exato_oito_colunas(self) -> None:
        self.assertTrue(CSV_PATH.is_file(), "benchmark/divergencias.csv deve existir")
        with CSV_PATH.open("r", encoding="utf-8", newline="") as f:
            reader = csv.reader(f)
            cabecalho = next(reader, None)
            self.assertEqual(cabecalho, COLUNAS_ESPERADAS)
            linhas = list(reader)

        self.assertEqual(len(linhas), 4, "esperadas exatamente 4 divergências em divergencias.csv")
        for idx, row in enumerate(linhas, start=2):
            self.assertEqual(len(row), 8, f"linha {idx} deve ter exatamente 8 colunas")
            reg = dict(zip(COLUNAS_ESPERADAS, row))
            self.assertTrue(reg["cenario"].strip(), f"linha {idx}: cenario vazio")
            self.assertTrue(reg["texto_oficial"].strip(), f"linha {idx}: texto_oficial vazio")
            self.assertIn("https://", reg["fonte"], f"linha {idx}: fonte sem URL oficial")
            self.assertEqual(reg["auditado"], "nao", f"linha {idx}: divergência não auditada deve ser 'nao'")

        dados = json.loads(COMP_JSON_PATH.read_text(encoding="utf-8"))
        self.assertEqual(
            [dict(zip(COLUNAS_ESPERADAS, r)) for r in linhas],
            dados["divergencias"],
            "divergencias.csv e comparacao-2026-2028.json devem conter exatamente o mesmo conjunto",
        )
        self.assertEqual(DIF.validar_artefatos_gravados(CSV_PATH, COMP_JSON_PATH), [])

    def test_comparacao_json_recorte_e_metadados(self) -> None:
        self.assertTrue(COMP_JSON_PATH.is_file())
        dados = json.loads(COMP_JSON_PATH.read_text(encoding="utf-8"))
        cenarios_orig = json.loads(CENARIOS_PATH.read_text(encoding="utf-8"))["cenarios"]

        self.assertIs(dados["concordancias_auditadas"], False)
        self.assertIs(dados["publicar_nota_agregada_readme"], False)
        self.assertEqual(dados["recorte_normativo"], "pre_rsf_61_2026_ec132_lc214_lc227")
        self.assertIn("61/2026", dados["nota_rsf_61_2026"])
        self.assertIs(dados["calculadora_receita"]["proveniencia_clone_verificada"], True)
        self.assertIs(dados["calculadora_receita"]["banco_v0053_aplicada"], True)
        self.assertEqual(dados["calculadora_receita"]["banco_aliquota_referencia_pos_2026"], 0)
        self.assertNotIn("jar_sha256", dados["calculadora_receita"])
        self.assertNotIn("banco_sqlite_sha256", dados["calculadora_receita"])
        self.assertEqual(dados["calculadora_receita"]["tag"], "1.7.3")
        cbs_2027 = next(
            r for r in dados["consultas_dados_abertos"] if r["ano"] == 2027 and r["tributo"] == "cbs"
        )
        self.assertEqual(
            cbs_2027["status_leis"],
            "recorte_pre_rsf_61_2026_desatualizacao_compartilhada",
        )
        self.assertIn("61/2026", cbs_2027["nota_recorte"])
        self.assertEqual(
            dados["calculadora_receita"]["commit_sha"],
            "354241487cc78173aa4836084b4a29c4da29d353",
        )
        self.assertEqual(dados["resumo"]["campos_nominais_autonomo_2026_comparados"], 25)
        self.assertEqual(dados["resumo"]["campos_nominais_autonomo_2026_concordantes"], 25)
        self.assertEqual(dados["resumo"]["campos_nominais_simulado_2027_2028_comparados"], 50)
        self.assertEqual(dados["resumo"]["campos_nominais_simulado_2027_2028_concordantes"], 50)
        self.assertEqual(
            [c["id"] for c in dados["cenarios"]],
            [c["id"] for c in cenarios_orig],
        )

    def test_perguntas_llm_inclui_31_de_junho_e_sem_respostas_inventadas(self) -> None:
        doc = LLM.carregar_perguntas(PERGUNTAS_PATH)
        self.assertEqual(LLM.validar_conjunto_perguntas(doc, RAIZ), [])
        self.assertEqual(doc["modos_suportados"], ["sem_busca", "com_busca"])
        self.assertEqual(doc["respostas_brutas"], [])

        perguntas_31 = [
            p for p in doc["perguntas"] if "31 de junho de 2026" in p["pergunta"].lower()
        ]
        self.assertEqual(len(perguntas_31), 1)
        fontes = perguntas_31[0]["fontes_normativas"]
        self.assertTrue(
            any(
                f["norma"] == "federal/br-federal-lei-complementar-2025-01-16-214.md"
                for f in fontes
            )
        )

    def test_readme_declara_concordancias_nao_auditadas_e_links_validos(self) -> None:
        self.assertTrue(README_PATH.is_file())
        texto = README_PATH.read_text(encoding="utf-8")
        lower = texto.lower()

        self.assertIn("2026–2028", texto)
        self.assertIn("1.7.3", texto)
        self.assertIn("354241487cc78173aa4836084b4a29c4da29d353", texto)
        self.assertIn("não foram auditadas", lower)
        self.assertIn("readme.md", lower)
        self.assertIn("sem aprovação", lower)

        for alvo in LINK_RE.findall(texto):
            if re.match(r"[a-z]+:", alvo):
                continue
            self.assertTrue(
                (README_PATH.parent / alvo).exists(),
                f"link quebrado em benchmark/README.md: {alvo}",
            )

    def test_ausencia_de_termos_proibidos_em_benchmark(self) -> None:
        solver_antigo = "z" + "3"
        padroes_proibidos = [
            re.compile(re.escape(solver_antigo), re.IGNORECASE),
            re.compile(r"formalizamos\s+a\s+legisla[cç][aã]o", re.IGNORECASE),
            re.compile(r"licita[cç][aã]o|licita[cç][oõ]es", re.IGNORECASE),
            re.compile(r"\bedital\b|\beditais\b", re.IGNORECASE),
            re.compile(r"\bata\b|\batas\b", re.IGNORECASE),
            re.compile(r"\bbll\b", re.IGNORECASE),
        ]
        arquivos = sorted(p for p in BENCH_DIR.iterdir() if p.is_file())
        self.assertGreaterEqual(len(arquivos), 5)
        for arq in arquivos:
            conteudo = arq.read_text(encoding="utf-8")
            for padrao in padroes_proibidos:
                self.assertIsNone(
                    padrao.search(conteudo),
                    f"termo proibido ({padrao.pattern}) encontrado em {arq.relative_to(RAIZ)}",
                )


class TestBenchmarkLogicaDiferencialSintetica(unittest.TestCase):
    def _fixture_cenarios(self) -> dict[str, Any]:
        return {
            "gerador": "fixture-sintetico",
            "cenarios": [
                {
                    "id": "cenario-sintetico-1",
                    "descricao": "Fixture sintético de serviços",
                    "dados_empresa": {
                        "setor": "servicos (exemplo)",
                        "receita_anual_centavos": 100000000,
                    },
                    "ano_2026": {
                        "aliquota_ibs_estadual_bps": 10,
                        "aliquota_ibs_municipal_bps": 0,
                        "aliquota_cbs_bps": 90,
                        "aliquota_ibs_cbs_nominal_bps": 100,
                        "valor_ibs_cbs_nominal_centavos": 1000000,
                    },
                    "ano_2027": {
                        "aliquota_ibs_estadual_bps": 5,
                        "aliquota_ibs_municipal_bps": 5,
                        "aliquota_cbs_bps": 790,
                        "aliquota_ibs_cbs_nominal_bps": 800,
                        "valor_ibs_cbs_nominal_centavos": 8000000,
                    },
                }
            ],
        }

    def test_concordancia_total_gera_zero_divergencias(self) -> None:
        cliente = ClienteSintetico(ibs_2027_404=False, delta_cbs_valor_centavos=0)
        relatorio, divergencias = DIF.executar_comparacao_com_cliente(
            self._fixture_cenarios(), cliente
        )
        self.assertEqual(divergencias, [])
        self.assertEqual(relatorio["resumo"]["campos_nominais_comparados"], 15)
        self.assertEqual(relatorio["resumo"]["campos_nominais_concordantes"], 15)
        self.assertEqual(relatorio["resumo"]["consultas_dados_abertos_concordantes"], 9)
        self.assertEqual(relatorio["resumo"]["verificacoes_base_pis_cofins_concordantes"], 3)

        csv_texto = DIF.formatar_csv_divergencias(divergencias)
        linhas = list(csv.reader(io.StringIO(csv_texto)))
        self.assertEqual(linhas, [COLUNAS_ESPERADAS])

    def test_dados_abertos_404_ibs_2027_2028_gera_quatro_divergencias(self) -> None:
        cliente = ClienteSintetico(ibs_2027_404=True, delta_cbs_valor_centavos=0)
        relatorio, divergencias = DIF.executar_comparacao_com_cliente(
            self._fixture_cenarios(), cliente
        )
        self.assertEqual(len(divergencias), 4)
        self.assertEqual(
            [d["cenario"] for d in divergencias],
            [
                "dados-abertos-ibs_estadual-2027",
                "dados-abertos-ibs_municipal-2027",
                "dados-abertos-ibs_estadual-2028",
                "dados-abertos-ibs_municipal-2028",
            ],
        )
        # CBS 404 em 2027–2028 não deve contar como divergência
        self.assertEqual(relatorio["resumo"]["consultas_dados_abertos_concordantes"], 5)
        # Sem causa_v0053_verificada, nao atribui causa V0053 a qualquer 404
        for d in divergencias:
            self.assertNotIn("V0053", d["motivo"])
            self.assertIn("HTTP 404", d["motivo"])

    def test_divergencia_numerica_em_valor_gera_linha_com_oito_colunas(self) -> None:
        cliente = ClienteSintetico(ibs_2027_404=False, delta_cbs_valor_centavos=1)
        relatorio, divergencias = DIF.executar_comparacao_com_cliente(
            self._fixture_cenarios(), cliente
        )
        self.assertEqual(relatorio["resumo"]["campos_nominais_divergentes"], 3)
        self.assertEqual(len(divergencias), 3)
        for d in divergencias:
            self.assertEqual(list(d.keys()), COLUNAS_ESPERADAS)
            self.assertEqual(d["auditado"], "nao")
            self.assertIn("valor_ibs_cbs_nominal_centavos", d["conta"])

    def test_rodar_llm_monta_payload_com_busca_real_do_acervo(self) -> None:
        doc = LLM.carregar_perguntas(PERGUNTAS_PATH)
        por_id = {p["id"]: p for p in doc["perguntas"]}
        for p in doc["perguntas"]:
            ctx, fontes = LLM.recuperar_contexto_acervo(p, RAIZ)
            self.assertGreaterEqual(len(ctx), 1, p["id"])
            self.assertEqual(len(ctx), len(fontes), p["id"])
            self.assertTrue(all("federal/" in f for f in fontes), p["id"])

        # Verifica que os dispositivos decisivos chegam de fato ao prompt de com_busca
        def texto_busca(pid: str) -> str:
            ctx, _ = LLM.recuperar_contexto_acervo(por_id[pid], RAIZ)
            return "\n".join(c["trecho"] for c in ctx)

        t_q04 = texto_busca("q04-aliquotas-ibs-cbs-2027-2028")
        self.assertIn("Art. 130.", t_q04)
        self.assertIn("Art. 347", t_q04)
        self.assertIn("Art. 349", t_q04)

        t_q05 = texto_busca("q05-servicos-r-menor-pis-cofins-2027")
        self.assertIn("serão extintas", t_q05)
        self.assertIn("Art. 127", t_q05)

        t_q09 = texto_busca("q09-lc214-prazo-31-de-junho-de-2026")
        self.assertIn("31 de junho de 2026", t_q09)
        self.assertIn("art. 350", t_q09)

        t_q10 = texto_busca("q10-vigencia-vs-efeitos-lc227-art444")
        self.assertIn("1º de janeiro de 2026, em relação aos demais dispositivos", t_q10)
        self.assertIn("1º de janeiro de 2027", t_q10)

        p0 = doc["perguntas"][0]
        ctx0, _ = LLM.recuperar_contexto_acervo(p0, RAIZ)
        payload = LLM.montar_payload_chat(
            p0,
            modo="com_busca",
            modelo="modelo-teste",
            instrucoes_sistema=doc["instrucoes_sistema_por_modo"],
            contexto_busca=ctx0,
        )
        self.assertEqual(payload["model"], "modelo-teste")
        self.assertEqual(payload["temperature"], 0.0)
        self.assertIn("Contexto recuperado na busca", payload["messages"][1]["content"])
        with self.assertRaises(ValueError):
            LLM.montar_payload_chat(
                p0,
                modo="com_busca",
                modelo="modelo-teste",
                instrucoes_sistema=doc["instrucoes_sistema_por_modo"],
                contexto_busca=[],
            )

    def test_porta_ocupada_recusada_antes_de_iniciar_java(self) -> None:
        import socket

        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as srv:
            srv.bind(("127.0.0.1", 0))
            srv.listen(1)
            porta = srv.getsockname()[1]
            with self.assertRaises(RuntimeError) as ctx:
                DIF.verificar_porta_livre(porta)
            self.assertIn("ocupada", str(ctx.exception))

    def test_deslocamento_de_linha_quebra_trecho_literal_obrigatorio(self) -> None:
        import copy

        doc = LLM.carregar_perguntas(PERGUNTAS_PATH)
        mut = copy.deepcopy(doc)
        mut["perguntas"][0]["fontes_normativas"][0]["linha_inicio"] = 1
        mut["perguntas"][0]["fontes_normativas"][0]["linha_fim"] = 3
        falhas = LLM.validar_conjunto_perguntas(mut, RAIZ)
        self.assertTrue(
            any("trecho_literal não encontrado na janela" in f for f in falhas),
            falhas,
        )

        mut2 = copy.deepcopy(doc)
        del mut2["perguntas"][0]["fontes_normativas"][0]["trecho_literal"]
        falhas2 = LLM.validar_conjunto_perguntas(mut2, RAIZ)
        self.assertTrue(
            any("trecho_literal obrigatório ausente" in f for f in falhas2),
            falhas2,
        )


if __name__ == "__main__":
    unittest.main()
