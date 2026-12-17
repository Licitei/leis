#!/usr/bin/env python3
"""Testes do harness LLM (`benchmark/irpf/rodar_llm.py`): schema, variantes e transporte por arquivos.

Valida (sem chamar APIs externas nem mocks):
- `TOOL_SCHEMA` / `CASO_JSON_SCHEMA` completo e compatível com todos os 104 casos de `entradas.json`;
- 5 variantes (`sem_ferramenta`, `com_calculadora`, `so_informe`, `so_pdf`, `dossie_estruturado`);
- ausência de caminhos do repositório/gabarito e de slugs de caso nos prompts exportados;
- transporte por arquivos (`--exportar-prompts` e `--importar-respostas`) 1 por caso e em lotes,
  tanto no modo com ferramenta (resposta = argumento `caso`, harness executa o binário Rust)
  quanto no modo sem ferramenta, preservando integralmente `raw_response`.

Uso: python3 -m unittest scripts/formal/testes/test_irpf_harness.py -v
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
IRPF_DIR = RAIZ / "benchmark" / "irpf"
ENTRADAS = IRPF_DIR / "casos" / "entradas.json"
GABARITO = IRPF_DIR / "gabarito" / "oficial-pgd2026.jsonl"
RUST_BIN = RAIZ / "scripts" / "formal" / "irpf" / "target" / "release" / "irpf"

if str(IRPF_DIR) not in sys.path:
    sys.path.insert(0, str(IRPF_DIR))

import extrair_referencia as ER  # noqa: E402
import gerar_documentos as GD  # noqa: E402
import rodar_llm as RL  # noqa: E402


def _tmpdir_raiz() -> str | None:
    env_tmp = os.environ.get("TMPDIR")
    if env_tmp and Path(env_tmp).is_dir():
        return env_tmp
    cache_tmp = Path.home() / ".cache" / "ci-tmp"
    if cache_tmp.is_dir():
        return str(cache_tmp)
    return None


class TestIrpfHarness(unittest.TestCase):
    _tmpdir: tempfile.TemporaryDirectory[str]
    docs_dir: Path
    casos: list[dict]

    @classmethod
    def setUpClass(cls) -> None:
        cls._tmpdir = tempfile.TemporaryDirectory(
            prefix="irpf-harness-test-", dir=_tmpdir_raiz()
        )
        cls.docs_dir = Path(cls._tmpdir.name) / "docs"
        cls.casos = json.loads(ENTRADAS.read_text(encoding="utf-8"))
        GD.gerar_todos_documentos(
            ENTRADAS, cls.docs_dir, gerar_pdfs=True, extrair_pdfs=True
        )

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmpdir.cleanup()

    def _validar_valor_contra_schema(self, valor: object, schema: dict, caminho: str) -> None:
        tipo = schema.get("type")
        if tipo == "object":
            self.assertIsInstance(valor, dict, caminho)
            assert isinstance(valor, dict)
            props = schema.get("properties", {})
            for req in schema.get("required", []):
                self.assertIn(req, valor, f"{caminho}: campo obrigatório ausente '{req}'")
            if schema.get("additionalProperties") is False:
                extras = set(valor.keys()) - set(props.keys())
                self.assertEqual(extras, set(), f"{caminho}: campos extras não declarados {extras}")
            for k, v in valor.items():
                if k in props:
                    self._validar_valor_contra_schema(v, props[k], f"{caminho}.{k}")
        elif tipo == "array":
            self.assertIsInstance(valor, list, caminho)
            assert isinstance(valor, list)
            item_schema = schema["items"]
            for idx, item in enumerate(valor):
                self._validar_valor_contra_schema(item, item_schema, f"{caminho}[{idx}]")
        elif tipo == "string":
            self.assertIsInstance(valor, str, caminho)
            if "enum" in schema:
                self.assertIn(valor, schema["enum"], f"{caminho}: valor fora do enum")
        elif tipo == "integer":
            self.assertIsInstance(valor, int, caminho)
            self.assertNotIsInstance(valor, bool, caminho)
            assert isinstance(valor, int)
            if "minimum" in schema:
                self.assertGreaterEqual(valor, schema["minimum"], caminho)
            if "maximum" in schema:
                self.assertLessEqual(valor, schema["maximum"], caminho)
        elif tipo == "number":
            self.assertIsInstance(valor, (int, float), caminho)
            self.assertNotIsInstance(valor, bool, caminho)
            assert isinstance(valor, (int, float))
            if "minimum" in schema:
                self.assertGreaterEqual(valor, schema["minimum"], caminho)

    def test_tool_schema_completo_e_aderente_aos_104_casos(self) -> None:
        fn = RL.TOOL_SCHEMA[0]["function"]
        self.assertEqual(fn["name"], "calcular_irpf_2025")
        caso_schema = fn["parameters"]["properties"]["caso"]
        props = caso_schema["properties"]

        for chave in (
            "id",
            "nascimento",
            "dependentes",
            "rendimentos_pj",
            "rendimentos_pj_dependentes",
            "carne_leao",
            "carne_leao_dependentes",
            "pagamentos",
            "rra",
            "isentos_informativos",
            "exclusivos_informativos",
        ):
            self.assertIn(chave, props, f"campo ausente no CASO_JSON_SCHEMA: {chave}")

        # Confirma simetria com structs Rust (`RendimentoPj.dependente`, `MesCarneLeao.dependente`, `RendimentoRra.num_meses` default)
        self.assertIn("dependente", props["rendimentos_pj"]["items"]["properties"])
        self.assertIn("dependente", props["carne_leao"]["items"]["properties"])
        self.assertNotIn("num_meses", props["rra"]["items"]["required"])

        # Valida recursivamente TODOS os 104 casos sanitizados contra `CASO_JSON_SCHEMA`
        for c in self.casos:
            sanit = RL._sanitizar_caso_estruturado(c, RL.id_opaco_caso(c["id"]))
            self._validar_valor_contra_schema(sanit, caso_schema, c["id"])

    def test_variantes_e_limpeza_anti_vazamento(self) -> None:
        amostra = [self.casos[0], self.casos[13], self.casos[66], self.casos[103]]
        for c in amostra:
            for modo in RL.MODOS_SUPORTADOS:
                pid, txt = RL.montar_conteudo_usuario(c, modo, docs_dir=self.docs_dir)
                self.assertRegex(pid, r"^doc-[0-9a-f]{12}$")
                self.assertEqual(RL.verificar_prompt_limpo(txt, c["id"], modo), [])
                if modo in ("so_informe", "so_pdf"):
                    self.assertIn("COMPROVANTE DE RENDIMENTOS PAGOS", txt)
                    self.assertIn("INFORME DE RENDIMENTOS FINANCEIROS", txt)
                    self.assertNotIn("Parcela não dedutível", txt)
                    self.assertNotIn(c["id"], txt)
                elif modo == "dossie_estruturado":
                    self.assertIn("DOSSIÊ ESTRUTURADO LEGADO", txt)
                    self.assertNotIn(c["id"], txt)

    def test_transporte_arquivos_com_ferramenta_so_pdf_1_por_caso(self) -> None:
        self.assertTrue(RUST_BIN.is_file(), f"binário Rust ausente em {RUST_BIN}")
        subconjunto = [self.casos[0], self.casos[13], self.casos[38], self.casos[66], self.casos[103]]
        dir_exp = Path(self._tmpdir.name) / "transporte_pdf_tool"
        indice = RL.exportar_prompts_arquivos(
            subconjunto,
            dir_exp,
            modo="so_pdf",
            usar_tool=True,
            docs_dir=self.docs_dir,
            tamanho_lote=1,
        )
        self.assertEqual(indice["total_casos"], 5)
        self.assertEqual(indice["total_prompts"], 5)

        # Simula um agente externo lendo apenas os pacotes pdf_texto e gravando em `respostas/`
        for idx, m in enumerate(indice["mapeamento"]):
            pid = m["prompt_id"]
            # Verifica prompt JSON e MD sem caminhos nem slugs
            for rel_p in (m["arquivo_prompt"], m["arquivo_prompt_md"]):
                p_txt = (dir_exp / rel_p).read_text(encoding="utf-8")
                self.assertEqual(RL.verificar_prompt_limpo(p_txt, m["caso_id"], "so_pdf"), [])

            pasta_pdf_txt = self.docs_dir / "pacotes" / pid / "pdf_texto"
            caso_ext = ER.extrair_caso_de_documentos(
                ER.carregar_pacote_pasta(pasta_pdf_txt), id_caso=pid
            )
            # Alterna formatos de resposta crua para testar robustez do importador
            if idx == 0:
                conteudo_resp = "Segue a extração:\n```json\n" + json.dumps({"caso": caso_ext}, ensure_ascii=False) + "\n```\n"
                (dir_exp / "respostas" / f"{pid}.txt").write_text(conteudo_resp, encoding="utf-8")
            elif idx == 1:
                (dir_exp / "respostas" / f"{pid}.json").write_text(
                    json.dumps({"caso": caso_ext}, ensure_ascii=False), encoding="utf-8"
                )
            else:
                (dir_exp / "respostas" / f"{pid}.json").write_text(
                    json.dumps(caso_ext, ensure_ascii=False), encoding="utf-8"
                )

        log_jsonl = Path(self._tmpdir.name) / "log_pdf_tool.jsonl"
        rel = RL.importar_e_pontuar_respostas(
            dir_exp, gabarito_path=GABARITO, rust_bin=RUST_BIN, saida_jsonl=log_jsonl
        )
        self.assertEqual(rel["erros_rust"], [])
        self.assertEqual(rel["divergentes"], [])
        self.assertEqual(rel["placar"]["strict"], 5)
        self.assertEqual(rel["placar"]["linhas_ok"], 50)

        linhas_log = [json.loads(l) for l in log_jsonl.read_text(encoding="utf-8").splitlines() if l.strip()]
        self.assertEqual(len(linhas_log), 5)
        self.assertIn("Segue a extração:", linhas_log[0]["raw_response"])
        self.assertTrue(all(r["rust_ok"] for r in linhas_log))

    def test_transporte_arquivos_em_lotes_com_ferramenta(self) -> None:
        subconjunto = self.casos[:12]
        dir_exp = Path(self._tmpdir.name) / "transporte_lotes"
        indice = RL.exportar_prompts_arquivos(
            subconjunto,
            dir_exp,
            modo="so_informe",
            usar_tool=True,
            docs_dir=self.docs_dir,
            tamanho_lote=5,
        )
        self.assertEqual(indice["total_casos"], 12)
        self.assertEqual(indice["total_prompts"], 3)

        por_lote: dict[str, list[dict]] = {}
        for m in indice["mapeamento"]:
            por_lote.setdefault(m["lote_id"], []).append(m)

        for lote_id, itens in por_lote.items():
            respostas_lote = []
            for m in itens:
                pid = m["prompt_id"]
                pasta_txt = self.docs_dir / "pacotes" / pid / "texto"
                caso_ext = ER.extrair_caso_de_documentos(
                    ER.carregar_pacote_pasta(pasta_txt), id_caso=pid
                )
                respostas_lote.append(caso_ext)
            (dir_exp / "respostas" / f"{lote_id}.json").write_text(
                json.dumps(respostas_lote, ensure_ascii=False), encoding="utf-8"
            )

        rel = RL.importar_e_pontuar_respostas(
            dir_exp, gabarito_path=GABARITO, rust_bin=RUST_BIN
        )
        self.assertEqual(rel["placar"]["strict"], 12)
        self.assertEqual(rel["divergentes"], [])

    def test_transporte_lotes_invalidos_e_sem_id_preservam_raw_response(self) -> None:
        subconjunto = self.casos[:6]
        dir_exp = Path(self._tmpdir.name) / "transporte_lotes_falhas"
        indice = RL.exportar_prompts_arquivos(
            subconjunto,
            dir_exp,
            modo="so_informe",
            usar_tool=True,
            docs_dir=self.docs_dir,
            tamanho_lote=3,
        )
        # Verifica coerência do prompt de lote (pede array JSON, sem pedir objeto único)
        p_lote1 = json.loads((dir_exp / "prompts" / "lote_001.json").read_text(encoding="utf-8"))
        self.assertIn("array JSON", p_lote1["system"])
        self.assertNotIn("Responda SOMENTE com o JSON do argumento `caso`", p_lote1["user"])

        # Lote 1: resposta textual inválida (sem JSON) -> todos os 3 casos preservam raw_response e status json_lote_invalido
        raw_invalido = "erro interno do modelo ao ler lote_001"
        (dir_exp / "respostas" / "lote_001.txt").write_text(raw_invalido, encoding="utf-8")

        # Lote 2: array JSON com 1 item válido e 2 itens sem id / ausentes -> 1 ok, 2 preservam raw_response
        lote2_itens = [m for m in indice["mapeamento"] if m["lote_id"] == "lote_002"]
        pid_ok = lote2_itens[0]["prompt_id"]
        caso_ok = ER.extrair_caso_de_documentos(
            ER.carregar_pacote_pasta(self.docs_dir / "pacotes" / pid_ok / "texto"),
            id_caso=pid_ok,
        )
        raw_lote2 = json.dumps([caso_ok, {"rendimentos_pj": []}], ensure_ascii=False)
        (dir_exp / "respostas" / "lote_002.json").write_text(raw_lote2, encoding="utf-8")

        log_jsonl = Path(self._tmpdir.name) / "log_lotes_falhas.jsonl"
        rel = RL.importar_e_pontuar_respostas(
            dir_exp, gabarito_path=GABARITO, rust_bin=RUST_BIN, saida_jsonl=log_jsonl
        )
        self.assertEqual(rel["placar"]["casos"], 6)
        self.assertEqual(rel["placar"]["strict"], 1)

        regs = {r["prompt_id"]: r for r in (json.loads(l) for l in log_jsonl.read_text(encoding="utf-8").splitlines())}
        for m in indice["mapeamento"]:
            r = regs[m["prompt_id"]]
            if m["lote_id"] == "lote_001":
                self.assertEqual(r["status"], "json_lote_invalido")
                self.assertEqual(r["raw_response"], raw_invalido)
            elif m["prompt_id"] == pid_ok:
                self.assertEqual(r["status"], "ok")
                self.assertEqual(r["raw_response"], raw_lote2)
            else:
                self.assertEqual(r["status"], "item_ausente_ou_sem_id_no_lote")
                self.assertEqual(r["raw_response"], raw_lote2)

    def test_transporte_arquivos_sem_ferramenta_registra_raw_e_trata_falhas(self) -> None:
        subconjunto = self.casos[:3]
        dir_exp = Path(self._tmpdir.name) / "transporte_sem_tool"
        indice = RL.exportar_prompts_arquivos(
            subconjunto,
            dir_exp,
            modo="so_informe",
            usar_tool=False,
            docs_dir=self.docs_dir,
            tamanho_lote=1,
        )
        golds_raw = {
            r["id"]: r
            for r in (json.loads(l) for l in GABARITO.read_text(encoding="utf-8").splitlines() if l.strip())
        }

        # Caso 0: resposta válida (copiada da saída do Rust para o caso 0)
        m0 = indice["mapeamento"][0]
        ok, stdout_rust, _ = RL.chamar_ferramenta_rust(subconjunto[0], rust_bin=RUST_BIN)
        self.assertTrue(ok)
        obj_resp0 = json.loads(stdout_rust)
        obj_resp0["id"] = m0["prompt_id"]
        (dir_exp / "respostas" / f"{m0['prompt_id']}.json").write_text(
            json.dumps(obj_resp0, ensure_ascii=False), encoding="utf-8"
        )

        # Caso 1: resposta crua inválida (texto sem JSON)
        m1 = indice["mapeamento"][1]
        (dir_exp / "respostas" / f"{m1['prompt_id']}.txt").write_text(
            "não consegui calcular este caso", encoding="utf-8"
        )

        # Caso 2: sem resposta gravada
        self.assertIn(subconjunto[0]["id"], golds_raw)

        log_jsonl = Path(self._tmpdir.name) / "log_sem_tool.jsonl"
        rel = RL.importar_e_pontuar_respostas(
            dir_exp, gabarito_path=GABARITO, rust_bin=RUST_BIN, saida_jsonl=log_jsonl
        )
        self.assertEqual(rel["placar"]["casos"], 3)
        self.assertEqual(rel["placar"]["respondidos"], 1)
        self.assertEqual(rel["placar"]["strict"], 1)

        regs = {r["id"]: r for r in (json.loads(l) for l in log_jsonl.read_text(encoding="utf-8").splitlines())}
        self.assertEqual(regs[subconjunto[0]["id"]]["status"], "ok")
        self.assertEqual(regs[subconjunto[1]["id"]]["status"], "json_invalido")
        self.assertEqual(regs[subconjunto[1]["id"]]["raw_response"], "não consegui calcular este caso")
        self.assertEqual(regs[subconjunto[2]["id"]]["status"], "sem_resposta")

    def test_envelopes_malformados_sem_crash_e_sem_falso_positivo_em_caso_zero(self) -> None:
        # Inclui c103-zero-rendimento para provar que objeto fora do schema nunca acerta por acidente
        caso_zero = next(c for c in self.casos if c["id"] == "c103-zero-rendimento")
        subconjunto = [caso_zero, self.casos[0], self.casos[1], self.casos[2]]
        dir_exp = Path(self._tmpdir.name) / "transporte_malformados"
        indice = RL.exportar_prompts_arquivos(
            subconjunto,
            dir_exp,
            modo="so_informe",
            usar_tool=True,
            docs_dir=self.docs_dir,
            tamanho_lote=1,
        )
        m0, m1, m2, m3 = indice["mapeamento"]
        # m0 (c103-zero-rendimento): objeto de erro fora do schema -> NÃO pode acertar 10/10!
        (dir_exp / "respostas" / f"{m0['prompt_id']}.json").write_text(
            json.dumps({"id": m0["prompt_id"], "erro": "falha do modelo"}, ensure_ascii=False),
            encoding="utf-8",
        )
        # m1: envelope com "caso" não-dict ("caso": "erro")
        (dir_exp / "respostas" / f"{m1['prompt_id']}.json").write_text(
            json.dumps({"id": m1["prompt_id"], "caso": "erro"}, ensure_ascii=False),
            encoding="utf-8",
        )
        # m2: envelope com "caso": null
        (dir_exp / "respostas" / f"{m2['prompt_id']}.json").write_text(
            json.dumps({"id": m2["prompt_id"], "caso": None}, ensure_ascii=False),
            encoding="utf-8",
        )
        # m3: tipo interno inválido que dispara erro real de desserialização no binário Rust
        (dir_exp / "respostas" / f"{m3['prompt_id']}.json").write_text(
            json.dumps({"id": m3["prompt_id"], "rendimentos_pj": [{"rendimento": "invalido"}]}, ensure_ascii=False),
            encoding="utf-8",
        )

        log_jsonl = Path(self._tmpdir.name) / "log_malformados.jsonl"
        rel = RL.importar_e_pontuar_respostas(
            dir_exp, gabarito_path=GABARITO, rust_bin=RUST_BIN, saida_jsonl=log_jsonl
        )
        self.assertEqual(rel["placar"]["strict"], 0)
        self.assertEqual(rel["placar"]["respondidos"], 0)
        self.assertEqual(len(rel["erros_rust"]), 1)

        regs = {r["id"]: r for r in (json.loads(l) for l in log_jsonl.read_text(encoding="utf-8").splitlines())}
        self.assertEqual(regs[caso_zero["id"]]["status"], "schema_caso_invalido")
        self.assertEqual(regs[self.casos[0]["id"]]["status"], "caso_invalido")
        self.assertEqual(regs[self.casos[1]["id"]]["status"], "caso_invalido")
        self.assertEqual(regs[self.casos[2]["id"]]["status"], "erro_rust")

    def test_lote_com_caso_nao_dict_jsonl_e_prosa_com_colchetes(self) -> None:
        # Regressão do crash AttributeError em `[{"caso": "erro"}]` e do extrator com `[Nota]` + array JSON
        extraido = RL.extrair_json_resposta('[Nota] Segue o resultado:\n[{"id": "doc-1", "rendimentos_pj": []}]')
        self.assertIsInstance(extraido, list)
        self.assertEqual(extraido[0]["id"], "doc-1")

        subconjunto = self.casos[:3]
        dir_exp = Path(self._tmpdir.name) / "transporte_lote_caso_str"
        RL.exportar_prompts_arquivos(
            subconjunto,
            dir_exp,
            modo="so_informe",
            usar_tool=True,
            docs_dir=self.docs_dir,
            tamanho_lote=3,
        )
        (dir_exp / "respostas" / "lote_001.json").write_text(
            json.dumps([{"caso": "erro"}, {"caso": []}], ensure_ascii=False),
            encoding="utf-8",
        )
        log_jsonl = Path(self._tmpdir.name) / "log_lote_caso_str.jsonl"
        rel = RL.importar_e_pontuar_respostas(
            dir_exp, gabarito_path=GABARITO, rust_bin=RUST_BIN, saida_jsonl=log_jsonl
        )
        self.assertEqual(rel["placar"]["strict"], 0)
        regs = [json.loads(l) for l in log_jsonl.read_text(encoding="utf-8").splitlines()]
        self.assertTrue(all(r["status"] == "item_ausente_ou_sem_id_no_lote" for r in regs))
        self.assertTrue(all('"caso": "erro"' in r["raw_response"] for r in regs))

    def test_transporte_lote_sem_ferramenta_e_dict_indexado_e_jsonl(self) -> None:
        subconjunto = self.casos[:4]
        dir_exp = Path(self._tmpdir.name) / "transporte_lote_sem_tool"
        indice = RL.exportar_prompts_arquivos(
            subconjunto,
            dir_exp,
            modo="so_informe",
            usar_tool=False,
            docs_dir=self.docs_dir,
            tamanho_lote=2,
        )
        # Lote 1 como dict indexado `{prompt_id: resposta}`
        lote1_map = {}
        for m, c in zip(indice["mapeamento"][:2], subconjunto[:2]):
            ok, out, _ = RL.chamar_ferramenta_rust(c, rust_bin=RUST_BIN)
            self.assertTrue(ok)
            obj = json.loads(out)
            obj["id"] = m["prompt_id"]
            lote1_map[m["prompt_id"]] = obj
        (dir_exp / "respostas" / "lote_001.json").write_text(
            json.dumps(lote1_map, ensure_ascii=False), encoding="utf-8"
        )
        # Lote 2 via arquivo `.jsonl`
        linhas_jsonl = []
        for m, c in zip(indice["mapeamento"][2:], subconjunto[2:]):
            ok, out, _ = RL.chamar_ferramenta_rust(c, rust_bin=RUST_BIN)
            self.assertTrue(ok)
            obj = json.loads(out)
            obj["id"] = m["prompt_id"]
            linhas_jsonl.append(json.dumps(obj, ensure_ascii=False))
        (dir_exp / "respostas" / "respostas.jsonl").write_text(
            "\n".join(linhas_jsonl) + "\n", encoding="utf-8"
        )

        rel = RL.importar_e_pontuar_respostas(
            dir_exp, gabarito_path=GABARITO, rust_bin=RUST_BIN
        )
        self.assertEqual(rel["placar"]["strict"], 4)
        self.assertEqual(rel["divergentes"], [])


if __name__ == "__main__":
    unittest.main()
