"""Testes de scripts/formal/gerar_niveis.py, NIVEIS.md e results/niveis.json.

Uso: python3 -m unittest discover -s scripts/formal/testes -p 'test_*.py'
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(RAIZ / "scripts/formal"))
import gerar_niveis as gn  # noqa: E402


def _copiar_esqueleto(dest: Path) -> None:
    """Cria cópia mínima do repositório em `dest` para testes isolados da guarda."""
    for rel in (
        "README.md",
        "README.en.md",
        "NIVEIS.md",
        "results/counts.json",
        "results/niveis.json",
        "scripts/formal/README.md",
        "scripts/formal/src/main.rs",
        "scripts/formal/src/nucleo.rs",
        "scripts/formal/src/lint_pl.rs",
        "scripts/formal/src/bin/dispositivos.rs",
        "scripts/formal/src/bin/avaliar.rs",
        "scripts/formal/revalidar_smt2.py",
        "scripts/formal/exportar_erros.py",
        "scripts/formal/verificar_ponte_lean.py",
        "scripts/formal/lean-aeneas/gerar.py",
        "scripts/formal/avaliacao/conferir_revisoes.py",
        "scripts/formal/avaliacao/preencher_proveniencia.py",
        "scripts/formal/gerar_niveis.py",
        "scripts/formal/gerar_regras_pt.py",
        "scripts/formal/demo_lint_pl.py",
        "scripts/formal/testes/conferir_docs.py",
        "scripts/formal/testes/pl/conferir.py",
        "scripts/formal/testes/mutacao/conferir.py",
        "scripts/formal/replay_cenarios.py",
        "scripts/formal/verificar_ida_e_volta.py",
        "scripts/formal/checar_contradicoes.py",
        "scripts/formal/testes/mutacao_lean.py",
        "scripts/formal/validar_calendario.py",
        "scripts/formal/conferir_prazos_rust_lean.py",
        "scripts/formal/coletar_atos_tribunais.py",
        "scripts/formal/prazos_mcp.py",
        "scripts/formal/lean-aeneas/Refinamento.lean",
        "scripts/formal/avaliacao/verificados.jsonl",
    ):
        orig = RAIZ / rel
        if orig.is_file():
            alvo = dest / rel
            alvo.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(orig, alvo)
    prazos_src_dir = RAIZ / "scripts/formal/prazos/src"
    if prazos_src_dir.is_dir():
        (dest / "scripts/formal/prazos/src").mkdir(parents=True, exist_ok=True)
        for arq in prazos_src_dir.glob("*.rs"):
            shutil.copy2(arq, dest / "scripts/formal/prazos/src" / arq.name)
    lean_dir = RAIZ / "scripts/formal/lean/Formal"
    (dest / "scripts/formal/lean/Formal").mkdir(parents=True, exist_ok=True)
    for arq in lean_dir.glob("*.lean"):
        shutil.copy2(arq, dest / "scripts/formal/lean/Formal" / arq.name)


class TestInventarioReal(unittest.TestCase):
    def test_catalogo_tem_sete_niveis_canonicos(self) -> None:
        ids = [c["id"] for c in gn.CATALOGO_NIVEIS]
        self.assertEqual(
            ids,
            [
                "kernel-lean",
                "kernel-lean+aeneas",
                "cvc5",
                "kani",
                "conferido-na-fonte",
                "teste",
                "revisado-por-ia",
            ],
        )
        self.assertEqual(gn.NIVEIS_PROVA, {"kernel-lean", "kernel-lean+aeneas", "cvc5", "kani"})

    def test_guardas_passam_no_repositorio_real(self) -> None:
        falhas = gn.verificar_guardas(RAIZ, conferir_gerados=True)
        self.assertEqual(falhas, [], f"falhas inesperadas: {falhas}")

    def test_cli_conferir_retorna_zero(self) -> None:
        res = subprocess.run(
            [sys.executable, str(RAIZ / "scripts/formal/gerar_niveis.py"), "--conferir"],
            cwd=str(RAIZ),
            capture_output=True,
            text=True,
        )
        self.assertEqual(res.returncode, 0, res.stderr + res.stdout)

    def test_cobertura_dos_itens_esperados(self) -> None:
        dados = json.loads((RAIZ / "results/niveis.json").read_text(encoding="utf-8"))
        por_id = {it["id"]: it for it in dados["itens"]}

        # kernel-lean e kernel-lean+aeneas
        self.assertEqual(por_id["Nucleo.aplicar_conflito_se_valores_distintos"]["nivel"], "kernel-lean")
        self.assertEqual(por_id["Refinamento.div_euclid_spec"]["nivel"], "kernel-lean+aeneas")
        self.assertEqual(por_id["Refinamento.u32_lit_val"]["nivel"], "kernel-lean+aeneas")

        # kani (inclui harnesses diretos e expandidos por macro)
        self.assertEqual(por_id["divisao_euclidiana_divisor_7"]["nivel"], "kani")
        self.assertEqual(por_id["divisao_euclidiana_divisor_400"]["nivel"], "kani")
        self.assertEqual(por_id["data_ida_e_volta"]["nivel"], "kani")

        # tipos de achado
        self.assertEqual(por_id["condicao-impossivel"]["nivel"], "cvc5")
        self.assertEqual(por_id["faixas-lacuna-fronteira"]["nivel"], "cvc5")
        self.assertEqual(por_id["faixas-sobreposicao"]["nivel"], "cvc5")
        self.assertEqual(por_id["extenso-divergente"]["nivel"], "conferido-na-fonte")
        self.assertEqual(por_id["interna-revogada"]["nivel"], "conferido-na-fonte")
        self.assertEqual(por_id["designacao-duplicada"]["nivel"], "teste")
        self.assertEqual(por_id["externa-inexistente"]["nivel"], "teste")

        # ferramentas e códigos pl-*
        self.assertEqual(por_id["formal"]["nivel"], "teste")
        self.assertEqual(por_id["lint-pl"]["nivel"], "teste")
        self.assertEqual(por_id["dispositivos"]["nivel"], "teste")
        self.assertEqual(por_id["revalidar_smt2.py"]["nivel"], "teste")
        self.assertEqual(por_id["pl-acrescimo-colisao"]["nivel"], "teste")
        self.assertEqual(por_id["pl-tecnica-lc95"]["nivel"], "teste")
        self.assertEqual(por_id["pl-alvo-fora-do-acervo"]["nivel"], "teste")
        self.assertEqual(por_id["pl-remissao-organizacional-incorreta"]["nivel"], "teste")
        self.assertNotIn("pl-simulado", por_id)
        self.assertEqual(por_id["gerar_niveis.py"]["nivel"], "teste")
        self.assertEqual(por_id["pl/conferir.py"]["nivel"], "teste")
        self.assertEqual(por_id["mutacao/conferir.py"]["nivel"], "teste")
        self.assertEqual(por_id["prazos"]["nivel"], "teste")
        self.assertEqual(por_id["validar_calendario.py"]["nivel"], "teste")
        self.assertEqual(por_id["conferir_prazos_rust_lean.py"]["nivel"], "teste")
        self.assertEqual(por_id["coletar_atos_tribunais.py"]["nivel"], "teste")
        self.assertEqual(por_id["prazos_mcp.py"]["nivel"], "teste")
        self.assertEqual(por_id["irpf"]["nivel"], "teste")
        self.assertEqual(por_id["conferir_irpf_rust_lean.py"]["nivel"], "teste")
        self.assertEqual(por_id["Prazos.avancarUteis_eh_dia_util"]["nivel"], "kernel-lean")
        self.assertEqual(por_id["PrazosCodigos.prazoDobradoCpc_eq_2n"]["nivel"], "kernel-lean")
        self.assertEqual(por_id["Irpf.finalAnual2026Escolhido_mono"]["nivel"], "kernel-lean")
        self.assertEqual(
            por_id["ReformaTributariaDefinitiva.rsf61_cbs_2027_efetiva_e_neutralidade"]["nivel"],
            "kernel-lean",
        )
        self.assertEqual(por_id["Refinamento.de_dias_spec"]["nivel"], "kernel-lean+aeneas")
        self.assertEqual(por_id["Refinamento.vencimento_uteis_cpc_spec"]["nivel"], "kernel-lean+aeneas")
        self.assertEqual(dados["resumo"]["por_nivel"]["kernel-lean"], 466)
        self.assertEqual(dados["resumo"]["por_nivel"]["kernel-lean+aeneas"], 52)
        self.assertEqual(dados["resumo"]["por_nivel"]["teste"], 53)
        # 28 harnesses Kani (24 em nucleo.rs + 4 em prazos/src/*.rs)
        self.assertEqual(por_id["escalar_centimos_constantes_exato"]["nivel"], "kani")
        self.assertEqual(por_id["de_dias_ida_e_volta"]["nivel"], "kani")
        self.assertEqual(por_id["dias_de_dias_ida_e_volta"]["nivel"], "kani")
        self.assertEqual(por_id["pascoa_gregoriana_valida_e_domingo"]["nivel"], "kani")
        self.assertEqual(por_id["intervalo_anual_contem_extremos"]["nivel"], "kani")
        self.assertEqual(dados["resumo"]["por_nivel"]["kani"], 28)

        # hoje zero regras têm revisado-por-ia
        self.assertEqual(dados["resumo"]["por_nivel"]["revisado-por-ia"], 0)

    def test_niveis_md_declara_revisado_por_ia_nao_eh_prova_nem_humana(self) -> None:
        md = (RAIZ / "NIVEIS.md").read_text(encoding="utf-8").lower()
        self.assertIn("revisado-por-ia", md)
        self.assertIn("não é prova", md)
        self.assertIn("não é revisão humana nem revisão jurídica", md)
        self.assertNotIn("z" + "3", md)
        self.assertNotIn("formaliza" + "mos a legislação", md)


class TestGuardas(unittest.TestCase):
    def test_falha_se_niveis_md_divergir_de_gerar_niveis(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            _copiar_esqueleto(raiz)
            md = raiz / "NIVEIS.md"
            md.write_text(md.read_text(encoding="utf-8") + "\n<!-- alteracao manual -->\n", encoding="utf-8")
            falhas = gn.verificar_guardas(raiz, conferir_gerados=True)
            self.assertTrue(any("diverge" in f for f in falhas), falhas)

    def test_falha_se_readme_chamar_nao_prova_de_prova(self) -> None:
        casos = [
            ("README.md", "- `extenso-divergente` é provado pelo verificador.\n"),
            ("README.md", "- `extenso-divergente` é um tipo de achado e é provado pelo cvc5.\n"),
            ("README.md", "- `extenso-divergente` não é prova e é provado pelo cvc5.\n"),
            ("README.md", "- O regex prova que a data não existe.\n"),
            ("README.en.md", "- `data-impossivel` is proved by the parser.\n"),
            ("README.en.md", "- `extenso-divergente` is proven by cvc5.\n"),
            ("README.en.md", "- The `lint-pl` tool provides formal proof of bills.\n"),
            ("NIVEIS.md", "- Uma propriedade genérica foi provada sem citar nível canônico (só lean).\n"),
            ("NIVEIS.md", "| `extenso-divergente` | tipo de achado | `conferido-na-fonte` | provado |\n"),
            ("NIVEIS.md", "| `teste` | Sim | 1 | Erro |\n"),
        ]
        for arquivo, linha_ruim in casos:
            with self.subTest(arquivo=arquivo, linha=linha_ruim):
                with tempfile.TemporaryDirectory() as d:
                    raiz = Path(d)
                    _copiar_esqueleto(raiz)
                    alvo = raiz / arquivo
                    alvo.write_text(alvo.read_text(encoding="utf-8") + "\n" + linha_ruim, encoding="utf-8")
                    falhas = gn.verificar_guardas(raiz, conferir_gerados=False)
                    self.assertTrue(falhas, f"deveria falhar para {arquivo}: {linha_ruim}")

    def test_falha_se_chamar_revisado_por_ia_de_prova_ou_revisao_humana_juridica(self) -> None:
        casos = [
            ("README.md", "- Itens `revisado-por-ia` equivalem a revisão humana.\n"),
            ("README.md", "- O selo `revisado-por-ia` constitui revisão jurídica.\n"),
            ("README.md", "- `revisado-por-ia` não é prova e conta como revisão humana.\n"),
            ("README.md", "- `revisado-por-ia` não é prova e pode fundamentar parecer jurídico.\n"),
            ("README.en.md", "- `revisado-por-ia` counts as proof and human review.\n"),
            ("NIVEIS.md", "- `revisado-por-ia` é prova formal.\n"),
            ("NIVEIS.md", "- `revisado-por-ia` não é prova, mas equivale a revisão jurídica.\n"),
        ]
        for arquivo, linha_ruim in casos:
            with self.subTest(arquivo=arquivo, linha=linha_ruim):
                with tempfile.TemporaryDirectory() as d:
                    raiz = Path(d)
                    _copiar_esqueleto(raiz)
                    alvo = raiz / arquivo
                    alvo.write_text(alvo.read_text(encoding="utf-8") + "\n" + linha_ruim, encoding="utf-8")
                    falhas = gn.verificar_guardas(raiz, conferir_gerados=False)
                    self.assertTrue(falhas, f"deveria falhar para {arquivo}: {linha_ruim}")

        # Frase separada sobre revisão humana não deve gerar falso positivo
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            _copiar_esqueleto(raiz)
            alvo = raiz / "README.md"
            alvo.write_text(
                alvo.read_text(encoding="utf-8")
                + "\n- `revisado-por-ia` não é prova. A revisão humana continua obrigatória.\n",
                encoding="utf-8",
            )
            falhas = gn.verificar_guardas(raiz, conferir_gerados=False)
            self.assertEqual(falhas, [], f"falso positivo em frase separada: {falhas}")

    def test_falha_se_revisado_por_ia_aparecer_sem_duas_leituras_conforme(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            _copiar_esqueleto(raiz)
            # Sem revisoes.jsonl, inserir item marcado revisado-por-ia deve falhar
            niveis_json = raiz / "results/niveis.json"
            dados = json.loads(niveis_json.read_text(encoding="utf-8"))
            dados["itens"].append(
                {
                    "id": "regra-ficticia",
                    "nome": "regra-ficticia",
                    "categoria": "revisao-ia",
                    "nivel": "revisado-por-ia",
                    "prova": False,
                    "fonte": "ficticio",
                }
            )
            niveis_json.write_text(json.dumps(dados), encoding="utf-8")
            niveis_md = raiz / "NIVEIS.md"
            niveis_md.write_text(
                niveis_md.read_text(encoding="utf-8")
                + "\n| `regra-ficticia` | A=conforme | `revisado-por-ia` | `ficticio` |\n",
                encoding="utf-8",
            )
            falhas = gn.verificar_guardas(raiz, conferir_gerados=False)
            self.assertGreaterEqual(len(falhas), 2, falhas)

    def test_revisoes_jsonl_exige_leituras_a_e_b_independentes_conforme(self) -> None:
        import hashlib

        with tempfile.TemporaryDirectory() as d:
            raiz = Path(d)
            _copiar_esqueleto(raiz)
            textos_dir = raiz / "textos_oficiais"
            textos_dir.mkdir()
            conteudo_oficial = (
                "Art. 125. Em 2026, o imposto previsto no art. 156-A será cobrado "
                "à alíquota estadual de 0,1% (um décimo por cento).\n"
            )
            (textos_dir / "emc132.txt").write_text(conteudo_oficial, encoding="utf-8")
            hash_oficial = hashlib.sha256(conteudo_oficial.encode("utf-8")).hexdigest()
            trecho = "o imposto previsto no art. 156-A será cobrado à alíquota estadual de 0,1%"

            def reg(id_regra: str, leitura: str, modelo: str, veredito: str = "conforme", **extra: object) -> str:
                base: dict[str, object] = {
                    "id_regra": id_regra,
                    "hash_trecho": hash_oficial,
                    "url_fonte": "https://www.planalto.gov.br/ccivil_03/constituicao/emendas/emc/emc132.htm",
                    "data_acesso": "2026-12-10",
                    "veredito": veredito,
                    "trecho_citado": trecho,
                    "justificativa": "Alíquota e ano coincidem com o caput do art. 125.",
                    "reviewer_type": "ia",
                    "reviewer_model": modelo,
                    "leitura": leitura,
                    "data": "2026-12-10",
                    "arquivo_oficial": "emc132.txt",
                }
                base.update(extra)
                return json.dumps(base, ensure_ascii=False)

            rev = raiz / "scripts/formal/avaliacao/revisoes.jsonl"
            rev.write_text(
                "\n".join(
                    [
                        # Incompleto (sem hash/url/trecho): deve falhar mesmo com A+B conforme
                        json.dumps({"id_regra": "incompleta-sem-campos", "leitura": "A", "veredito": "conforme", "reviewer_type": "ia", "reviewer_model": "opencode-go/gpt-6-luna"}),
                        json.dumps({"id_regra": "incompleta-sem-campos", "leitura": "B", "veredito": "conforme", "reviewer_type": "ia", "reviewer_model": "opencode-go/deepseek-v4-pro"}),
                        # Mesma família: bloqueada
                        reg("mesma-familia", "A", "opencode-go/gpt-6-luna"),
                        reg("mesma-familia", "B", "openai/gpt-5"),
                        # Família do autor (gemini): bloqueada
                        reg("familia-autor", "A", "google-vertex/gemini-4-neon"),
                        reg("familia-autor", "B", "opencode-go/deepseek-v4-pro"),
                        # Apenas leitura A: bloqueada
                        reg("so-a", "A", "opencode-go/gpt-6-luna"),
                        # Divergência A/B: bloqueada
                        reg("b-divergente", "A", "opencode-go/gpt-6-luna"),
                        reg("b-divergente", "B", "opencode-go/deepseek-v4-pro", veredito="divergente"),
                        # Trecho inexistente no texto oficial: bloqueada
                        reg("trecho-falso", "A", "opencode-go/gpt-6-luna", trecho_citado="texto inventado"),
                        reg("trecho-falso", "B", "opencode-go/deepseek-v4-pro", trecho_citado="texto inventado"),
                        # Única regra que cumpre 100% do protocolo de conferir_revisoes.py
                        reg("valida-ab", "A", "opencode-go/gpt-6-luna"),
                        reg("valida-ab", "B", "opencode-go/deepseek-v4-pro"),
                    ]
                )
                + "\n",
                encoding="utf-8",
            )

            # Sem textos_oficiais, NENHUM item pode receber revisado-por-ia (alinhado a REVISAO.md)
            inv_sem_texto = gn.coletar_inventario(raiz)
            self.assertEqual(
                [it["id"] for it in inv_sem_texto["itens"] if it["nivel"] == "revisado-por-ia"],
                [],
            )

            # Com textos_oficiais validados, apenas valida-ab se qualifica
            inv = gn.coletar_inventario(raiz, textos_oficiais=textos_dir)
            revisoes_ia = [it["id"] for it in inv["itens"] if it["nivel"] == "revisado-por-ia"]
            self.assertEqual(revisoes_ia, ["valida-ab"])

            # Regerar NIVEIS.md e results/niveis.json com valida-ab e conferir com textos_oficiais
            (raiz / "NIVEIS.md").write_text(gn.renderizar_niveis_md(inv), encoding="utf-8")
            (raiz / "results/niveis.json").write_text(gn.renderizar_niveis_json(inv), encoding="utf-8")
            falhas = gn.verificar_guardas(raiz, conferir_gerados=True, textos_oficiais=textos_dir)
            self.assertEqual(falhas, [], falhas)


if __name__ == "__main__":
    unittest.main()
