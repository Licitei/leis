#!/usr/bin/env python3
"""Testes unitários para o schema e validador do calendário de dias não úteis.

Uso:
    python3 -m unittest scripts/formal/testes/test_calendario.py -v
    python3 -m unittest discover -s scripts/formal/testes -p 'test_*.py'
"""

from __future__ import annotations

import copy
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
SCHEMA_PATH = SCRIPTS_FORMAL / "dados/calendario/schema.json"
SCRIPT = SCRIPTS_FORMAL / "validar_calendario.py"

if str(SCRIPTS_FORMAL) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_FORMAL))

import validar_calendario as vc  # noqa: E402

TRECHO_14759 = (
    "Art. 1º Fica declarado feriado nacional o dia 20 de novembro, "
    "para a celebração do Dia Nacional de Zumbi e da Consciência Negra."
)
ARQUIVO_CORPUS_14759 = "federal/br-federal-lei-2023-12-21-14759.md"


def _base_tmp() -> Path:
    base = Path(os.environ.get("TMPDIR") or (Path.home() / ".cache/ci-tmp"))
    base.mkdir(parents=True, exist_ok=True)
    return base


def _make_norma(**overrides: Any) -> dict[str, Any]:
    trecho = overrides.pop("trecho", TRECHO_14759)
    norma: dict[str, Any] = {
        "urn_lexml": "urn:lex:br:federal:lei:2023-12-21;14759",
        "artigo": "art. 1º",
        "link_oficial": "https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2023/lei/l14759.htm",
        "trecho": trecho,
        "sha256_trecho": vc.calcular_sha256_trecho(trecho),
        "arquivo_corpus": ARQUIVO_CORPUS_14759,
    }
    norma.update(overrides)
    return norma


def _make_registro(**overrides: Any) -> dict[str, Any]:
    reg: dict[str, Any] = {
        "id": "consciencia-negra-nacional",
        "nome": "Dia Nacional de Zumbi e da Consciência Negra",
        "regra": {"tipo": "data_fixa", "mes": 11, "dia": 20},
        "abrangencia": {"escopo": "nacional", "codigo": "BR"},
        "tipo": "feriado",
        "norma": _make_norma(),
        "vigente_de": "2023-12-22",
        "vigente_ate": None,
    }
    reg.update(overrides)
    return reg


def _make_documento(registros: list[dict[str, Any]] | None = None, **overrides: Any) -> dict[str, Any]:
    doc: dict[str, Any] = {
        "versao_schema": 1,
        "descricao": "Fixture de teste de calendário",
        "registros": registros if registros is not None else [_make_registro()],
    }
    doc.update(overrides)
    return doc


def _run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        capture_output=True,
        text=True,
        cwd=RAIZ,
    )


class TestSchemaJsonCalendario(unittest.TestCase):
    def test_schema_existe_e_draft_2020_12(self) -> None:
        self.assertTrue(SCHEMA_PATH.is_file())
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        self.assertEqual(schema.get("$schema"), "https://json-schema.org/draft/2020-12/schema")
        self.assertEqual(schema["properties"]["versao_schema"]["const"], 1)

    def test_schema_additional_properties_false_em_todos_objetos(self) -> None:
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        objetos_verificados = 0

        def caminhar(no: object, caminho: str) -> None:
            nonlocal objetos_verificados
            if isinstance(no, dict):
                if no.get("type") == "object":
                    objetos_verificados += 1
                    self.assertIs(
                        no.get("additionalProperties"),
                        False,
                        f"esperado additionalProperties: false em {caminho}",
                    )
                for k, v in no.items():
                    caminhar(v, f"{caminho}.{k}")
            elif isinstance(no, list):
                for i, item in enumerate(no):
                    caminhar(item, f"{caminho}[{i}]")

        caminhar(schema, "schema")
        self.assertGreaterEqual(objetos_verificados, 12)


class TestCalendarioPositivos(unittest.TestCase):
    def test_todos_os_tipos_de_regra(self) -> None:
        regras: list[tuple[str, dict[str, Any]]] = [
            ("regra-data-fixa", {"tipo": "data_fixa", "mes": 11, "dia": 20}),
            ("regra-data-fixa-bissexto", {"tipo": "data_fixa", "mes": 2, "dia": 29}),
            ("regra-data-unica", {"tipo": "data_unica", "data": "2024-02-29"}),
            ("regra-movel-pascoa", {"tipo": "movel_pascoa", "deslocamento_dias": -2}),
            ("regra-movel-pascoa-lim-min", {"tipo": "movel_pascoa", "deslocamento_dias": -60}),
            ("regra-movel-pascoa-lim-max", {"tipo": "movel_pascoa", "deslocamento_dias": 120}),
            (
                "regra-movel-pascoa-intervalo",
                {"tipo": "movel_pascoa_intervalo", "deslocamento_inicio": -48, "deslocamento_fim": -47},
            ),
            (
                "regra-intervalo-anual-virada",
                {"tipo": "intervalo_anual", "inicio_mes": 12, "inicio_dia": 20, "fim_mes": 1, "fim_dia": 20},
            ),
        ]
        registros = [_make_registro(id=reg_id, regra=regra) for reg_id, regra in regras]
        erros = vc.validar_documento(_make_documento(registros), repo_root=RAIZ)
        self.assertEqual(erros, [])

    def test_todos_os_escopos_de_abrangencia(self) -> None:
        abrangencias: list[tuple[str, dict[str, str]]] = [
            ("esc-nacional", {"escopo": "nacional", "codigo": "BR"}),
            ("esc-uf-sp", {"escopo": "uf", "codigo": "SP"}),
            ("esc-uf-df", {"escopo": "uf", "codigo": "DF"}),
            ("esc-ibge", {"escopo": "municipio_ibge", "codigo": "3550308"}),
            ("esc-tribunal-jf", {"escopo": "tribunal", "codigo": "JF"}),
            ("esc-tribunal-tjsp", {"escopo": "tribunal", "codigo": "TJSP"}),
            ("esc-orgao", {"escopo": "orgao_comarca", "codigo": "TJSP/Comarca:Campinas-1"}),
        ]
        registros = [_make_registro(id=reg_id, abrangencia=abr) for reg_id, abr in abrangencias]
        erros = vc.validar_documento(_make_documento(registros), repo_root=RAIZ)
        self.assertEqual(erros, [])

    def test_todas_as_27_ufs_validas(self) -> None:
        self.assertEqual(len(vc.UFS_VALIDAS), 27)
        registros = [
            _make_registro(
                id=f"uf-{uf.lower()}",
                abrangencia={"escopo": "uf", "codigo": uf},
            )
            for uf in sorted(vc.UFS_VALIDAS)
        ]
        erros = vc.validar_documento(_make_documento(registros), repo_root=RAIZ)
        self.assertEqual(erros, [])

    def test_todos_os_tipos_de_evento(self) -> None:
        tipos = ("feriado", "ponto_facultativo", "suspensao", "recesso", "indisponibilidade")
        registros = [_make_registro(id=f"tipo-{t.replace('_', '-')}", tipo=t) for t in tipos]
        erros = vc.validar_documento(_make_documento(registros), repo_root=RAIZ)
        self.assertEqual(erros, [])

    def test_vigente_ate_nula_preenchida_e_observacao(self) -> None:
        r_nula = _make_registro(id="vig-nula", vigente_de="2023-12-22", vigente_ate=None)
        r_igual = _make_registro(
            id="vig-igual",
            vigente_de="2024-01-01",
            vigente_ate="2024-01-01",
            observacao="Vigência de um único dia",
        )
        r_intervalo = _make_registro(
            id="vig-intervalo",
            vigente_de="2020-01-01",
            vigente_ate="2025-12-31",
            observacao=None,
        )
        erros = vc.validar_documento(_make_documento([r_nula, r_igual, r_intervalo]), repo_root=RAIZ)
        self.assertEqual(erros, [])

    def test_norma_sem_arquivo_corpus_com_trecho_e_hash_validos(self) -> None:
        trecho = "Art. 220. Suspende-se o curso do prazo processual nos dias compreendidos entre 20 de dezembro e 20 de janeiro, inclusive."
        norma = {
            "urn_lexml": "urn:lex:br:federal:lei:2015-03-16;13105",
            "artigo": "art. 220, caput",
            "link_oficial": "http://www.planalto.gov.br/ccivil_03/_ato2015-2018/2015/lei/l13105.htm",
            "trecho": trecho,
            "sha256_trecho": vc.calcular_sha256_trecho(trecho),
        }
        reg = _make_registro(
            id="recesso-cpc",
            regra={"tipo": "intervalo_anual", "inicio_mes": 12, "inicio_dia": 20, "fim_mes": 1, "fim_dia": 20},
            tipo="recesso",
            norma=norma,
            vigente_de="2016-03-18",
            vigente_ate=None,
        )
        erros = vc.validar_registro(reg, repo_root=RAIZ)
        self.assertEqual(erros, [])

    def test_arquivo_corpus_real_lei_14759(self) -> None:
        reg = _make_registro()
        self.assertEqual(reg["norma"]["arquivo_corpus"], ARQUIVO_CORPUS_14759)
        erros = vc.validar_registro(reg, repo_root=RAIZ)
        self.assertEqual(erros, [])


class TestCalendarioNegativos(unittest.TestCase):
    def test_registro_sem_campo_norma_falha(self) -> None:
        reg = _make_registro()
        del reg["norma"]
        erros = vc.validar_registro(reg, repo_root=RAIZ)
        self.assertTrue(any("norma" in e for e in erros), erros)

    def test_registro_com_norma_nula_falha(self) -> None:
        reg = _make_registro(norma=None)
        erros = vc.validar_registro(reg, repo_root=RAIZ)
        self.assertTrue(erros)

    def test_norma_sem_cada_campo_obrigatorio_falha(self) -> None:
        for campo in ("urn_lexml", "artigo", "link_oficial", "trecho", "sha256_trecho"):
            with self.subTest(campo=campo):
                reg = _make_registro()
                del reg["norma"][campo]
                erros = vc.validar_registro(reg, repo_root=RAIZ)
                self.assertTrue(any(campo in e for e in erros), erros)

    def test_urn_lexml_invalida_falha(self) -> None:
        for urn in ("urn:lex:pt:lei:2023;1", "lei-14759", "urn:lex:br:", "urn:lex:br:com espaco"):
            with self.subTest(urn=urn):
                reg = _make_registro(norma=_make_norma(urn_lexml=urn))
                erros = vc.validar_registro(reg, repo_root=RAIZ)
                self.assertTrue(any("urn_lexml" in e for e in erros), erros)

    def test_link_oficial_invalido_falha(self) -> None:
        for url in ("ftp://planalto.gov.br/a", "https://planalto.gov.br/com espaco", "https://", ""):
            with self.subTest(url=url):
                reg = _make_registro(norma=_make_norma(link_oficial=url))
                erros = vc.validar_registro(reg, repo_root=RAIZ)
                self.assertTrue(any("link_oficial" in e for e in erros), erros)

    def test_sha256_trecho_divergente_falha(self) -> None:
        norma = _make_norma()
        norma["sha256_trecho"] = "0" * 64
        reg = _make_registro(norma=norma)
        erros = vc.validar_registro(reg, repo_root=RAIZ)
        self.assertTrue(any("sha256_trecho" in e for e in erros), erros)

    def test_arquivo_corpus_inexistente_falha(self) -> None:
        reg = _make_registro(norma=_make_norma(arquivo_corpus="federal/nao-existe-99999.md"))
        erros = vc.validar_registro(reg, repo_root=RAIZ)
        self.assertTrue(any("arquivo_corpus" in e for e in erros), erros)

    def test_arquivo_corpus_sem_trecho_literal_falha(self) -> None:
        trecho_inventado = "Art. 999º Texto que não existe na Lei 14.759."
        reg = _make_registro(norma=_make_norma(trecho=trecho_inventado))
        erros = vc.validar_registro(reg, repo_root=RAIZ)
        self.assertTrue(any("não encontrado literalmente" in e for e in erros), erros)

    def test_arquivo_corpus_path_traversal_falha(self) -> None:
        reg = _make_registro(norma=_make_norma(arquivo_corpus="../etc/passwd"))
        erros = vc.validar_registro(reg, repo_root=RAIZ)
        self.assertTrue(any("arquivo_corpus" in e for e in erros), erros)

    def test_abrangencia_invalida_falha(self) -> None:
        casos = [
            {"escopo": "uf", "codigo": "XX"},
            {"escopo": "municipio_ibge", "codigo": "123456"},
            {"escopo": "nacional", "codigo": "SP"},
            {"escopo": "tribunal", "codigo": "tjsp"},
            {"escopo": "orgao_comarca", "codigo": "a"},
        ]
        for abr in casos:
            with self.subTest(abr=abr):
                reg = _make_registro(abrangencia=abr)
                erros = vc.validar_registro(reg, repo_root=RAIZ)
                self.assertTrue(erros)

    def test_regra_invalida_falha(self) -> None:
        casos = [
            {"tipo": "data_fixa", "mes": 2, "dia": 30},
            {"tipo": "data_fixa", "mes": 4, "dia": 31},
            {"tipo": "data_fixa", "mes": True, "dia": 1},
            {"tipo": "data_unica", "data": "2025-02-29"},
            {"tipo": "movel_pascoa", "deslocamento_dias": -61},
            {"tipo": "movel_pascoa", "deslocamento_dias": 121},
            {
                "tipo": "movel_pascoa_intervalo",
                "deslocamento_inicio": 10,
                "deslocamento_fim": 5,
            },
            {
                "tipo": "intervalo_anual",
                "inicio_mes": 2,
                "inicio_dia": 30,
                "fim_mes": 3,
                "fim_dia": 1,
            },
        ]
        for regra in casos:
            with self.subTest(regra=regra):
                reg = _make_registro(regra=regra)
                erros = vc.validar_registro(reg, repo_root=RAIZ)
                self.assertTrue(erros)

    def test_vigente_de_maior_que_vigente_ate_falha(self) -> None:
        reg = _make_registro(vigente_de="2025-05-02", vigente_ate="2025-05-01")
        erros = vc.validar_registro(reg, repo_root=RAIZ)
        self.assertTrue(any("vigente_de" in e and "vigente_ate" in e for e in erros), erros)

    def test_id_duplicado_no_documento_e_entre_arquivos_falha(self) -> None:
        r1 = _make_registro(id="mesmo-id")
        r2 = copy.deepcopy(r1)
        erros_doc = vc.validar_documento(_make_documento([r1, r2]), repo_root=RAIZ)
        self.assertTrue(any("duplicado" in e for e in erros_doc), erros_doc)

        with tempfile.TemporaryDirectory(dir=_base_tmp()) as tmp:
            pasta = Path(tmp)
            (pasta / "a.json").write_text(
                json.dumps(_make_documento([_make_registro(id="id-compartilhado")])),
                encoding="utf-8",
            )
            (pasta / "b.json").write_text(
                json.dumps(_make_documento([_make_registro(id="id-compartilhado")])),
                encoding="utf-8",
            )
            erros_dir = vc.validar_diretorio(pasta, repo_root=RAIZ, exigir_schema=False)
            self.assertTrue(any("duplicado" in e for e in erros_dir), erros_dir)

    def test_campo_desconhecido_extra_falha(self) -> None:
        doc_extra = _make_documento(campo_extra=123)
        self.assertTrue(any("desconhecido" in e for e in vc.validar_documento(doc_extra, repo_root=RAIZ)))

        reg_extra = _make_registro(extra_reg=True)
        self.assertTrue(any("desconhecido" in e for e in vc.validar_registro(reg_extra, repo_root=RAIZ)))

        reg_norma_extra = _make_registro(norma=_make_norma(extra_norma="x"))
        self.assertTrue(any("desconhecido" in e for e in vc.validar_registro(reg_norma_extra, repo_root=RAIZ)))

        reg_regra_extra = _make_registro(regra={"tipo": "data_fixa", "mes": 1, "dia": 1, "extra": 2})
        self.assertTrue(any("desconhecido" in e for e in vc.validar_registro(reg_regra_extra, repo_root=RAIZ)))

        reg_abr_extra = _make_registro(abrangencia={"escopo": "nacional", "codigo": "BR", "extra": "x"})
        self.assertTrue(any("desconhecido" in e for e in vc.validar_registro(reg_abr_extra, repo_root=RAIZ)))


class TestCalendarioCLI(unittest.TestCase):
    def test_cli_conferir_diretorio_padrao_passa(self) -> None:
        proc = _run_cli("--conferir")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("ok", proc.stdout.lower())
        esperados = len(
            [
                p
                for p in (SCRIPTS_FORMAL / "dados/calendario").glob("*.json")
                if p.name not in ("schema.json", "regras-schema.json", "regras-codigos.json")
                and not p.name.startswith("vetores-")
            ]
        )
        self.assertGreaterEqual(esperados, 2)
        self.assertIn(f"{esperados} arquivo(s) de dados validado(s)", proc.stdout)

    def test_cli_conferir_fixture_valida_e_invalida_sem_fonte(self) -> None:
        with tempfile.TemporaryDirectory(dir=_base_tmp()) as tmp:
            pasta = Path(tmp)
            valido = pasta / "valido.json"
            sem_fonte = pasta / "sem_fonte.json"

            valido.write_text(json.dumps(_make_documento()), encoding="utf-8")

            reg_sem_norma = _make_registro()
            del reg_sem_norma["norma"]
            sem_fonte.write_text(json.dumps(_make_documento([reg_sem_norma])), encoding="utf-8")

            proc_ok = _run_cli("--conferir", str(valido))
            self.assertEqual(proc_ok.returncode, 0, proc_ok.stderr)

            proc_fail = _run_cli("--conferir", str(sem_fonte))
            self.assertEqual(proc_fail.returncode, 1)
            self.assertIn("norma", proc_fail.stderr)


class TestDadosNacionais(unittest.TestCase):
    NACIONAIS_PATH = SCRIPTS_FORMAL / "dados/calendario/nacionais.json"

    def setUp(self) -> None:
        self.doc = json.loads(self.NACIONAIS_PATH.read_text(encoding="utf-8"))
        self.registros = self.doc["registros"]

    def test_nacionais_json_existe_e_valido(self) -> None:
        self.assertTrue(self.NACIONAIS_PATH.is_file())
        self.assertEqual(vc.validar_arquivo(self.NACIONAIS_PATH, repo_root=RAIZ), [])
        for reg in self.registros:
            self.assertIn("arquivo_corpus", reg["norma"])
            self.assertTrue(reg["norma"]["arquivo_corpus"])

    def test_todos_os_9_feriados_nacionais_presentes(self) -> None:
        feriados_nac = [
            r
            for r in self.registros
            if r["abrangencia"] == {"escopo": "nacional", "codigo": "BR"}
            and r["tipo"] == "feriado"
        ]
        datas = {(r["regra"]["mes"], r["regra"]["dia"]) for r in feriados_nac}
        esperadas = {
            (1, 1),
            (4, 21),
            (5, 1),
            (9, 7),
            (10, 12),
            (11, 2),
            (11, 15),
            (11, 20),
            (12, 25),
        }
        self.assertEqual(datas, esperadas)
        self.assertEqual(len(feriados_nac), 9)

    def test_suspensao_cpc_art_220_presente_e_vigencia(self) -> None:
        susp = [
            r
            for r in self.registros
            if r["abrangencia"] == {"escopo": "nacional", "codigo": "BR"}
            and r["tipo"] == "suspensao"
        ]
        self.assertEqual(len(susp), 1)
        reg = susp[0]
        self.assertEqual(
            reg["regra"],
            {
                "tipo": "intervalo_anual",
                "inicio_mes": 12,
                "inicio_dia": 20,
                "fim_mes": 1,
                "fim_dia": 20,
            },
        )
        self.assertEqual(reg["vigente_de"], "2016-03-18")
        self.assertEqual(reg["norma"]["arquivo_corpus"], "federal/br-federal-lei-2015-03-16-13105.md")

    def test_consciencia_negra_vigente_de_2023_12_22(self) -> None:
        cn = [
            r
            for r in self.registros
            if r["abrangencia"] == {"escopo": "nacional", "codigo": "BR"}
            and r["regra"] == {"tipo": "data_fixa", "mes": 11, "dia": 20}
        ]
        self.assertEqual(len(cn), 1)
        self.assertEqual(cn[0]["vigente_de"], "2023-12-22")
        self.assertEqual(cn[0]["norma"]["arquivo_corpus"], ARQUIVO_CORPUS_14759)

    def test_feriados_justica_federal_lei_5010_incisos_i_a_iv(self) -> None:
        jf = [
            r
            for r in self.registros
            if r["abrangencia"] == {"escopo": "tribunal", "codigo": "JF"}
        ]
        self.assertEqual(len(jf), 7)
        regras = {r["id"]: (r["tipo"], r["regra"], r["vigente_de"]) for r in jf}
        self.assertIn(
            (
                "recesso",
                {"tipo": "intervalo_anual", "inicio_mes": 12, "inicio_dia": 20, "fim_mes": 1, "fim_dia": 6},
                "1966-06-01",
            ),
            regras.values(),
        )
        self.assertIn(
            (
                "feriado",
                {"tipo": "movel_pascoa_intervalo", "deslocamento_inicio": -4, "deslocamento_fim": 0},
                "1966-06-01",
            ),
            regras.values(),
        )
        self.assertIn(
            (
                "feriado",
                {"tipo": "movel_pascoa_intervalo", "deslocamento_inicio": -48, "deslocamento_fim": -47},
                "1966-06-01",
            ),
            regras.values(),
        )
        datas_fixas_jf = {
            (r["regra"]["mes"], r["regra"]["dia"]): r["vigente_de"]
            for r in jf
            if r["regra"]["tipo"] == "data_fixa"
        }
        self.assertEqual(
            datas_fixas_jf,
            {
                (8, 11): "1966-06-01",
                (11, 1): "1966-06-01",
                (11, 2): "1966-06-01",
                (12, 8): "1979-12-06",
            },
        )

    def test_nenhum_registro_nacional_de_carnaval_corpus_christi_ou_paixao(self) -> None:
        nacionais = [r for r in self.registros if r["abrangencia"]["escopo"] == "nacional"]
        for r in nacionais:
            nome_lower = r["nome"].lower()
            self.assertNotIn("carnaval", nome_lower)
            self.assertNotIn("corpus christi", nome_lower)
            self.assertNotIn("paixão", nome_lower)
            self.assertNotIn("semana santa", nome_lower)
            self.assertNotIn(r["regra"]["tipo"], ("movel_pascoa", "movel_pascoa_intervalo"))


if __name__ == "__main__":
    unittest.main()
