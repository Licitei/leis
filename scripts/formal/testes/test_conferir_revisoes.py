#!/usr/bin/env python3
"""Testes unitários para REVISAO.md, revisoes.jsonl e conferir_revisoes.py.

Uso: python3 -m unittest discover -s scripts/formal/testes -p 'test_*.py'
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
AVALIACAO_DIR = RAIZ / "scripts/formal/avaliacao"
sys.path.insert(0, str(AVALIACAO_DIR))

import conferir_revisoes as cr  # noqa: E402

REVISAO_MD = RAIZ / "REVISAO.md"
REVISOES_JSONL = AVALIACAO_DIR / "revisoes.jsonl"
SCRIPT = AVALIACAO_DIR / "conferir_revisoes.py"
LINK_RE = re.compile(r"\]\(([^)#\s]+)(?:#[^)]*)?\)")

TRECHO_PADRAO = (
    "Art. 125. Em 2026, o imposto previsto no art. 156-A será cobrado "
    "à alíquota estadual de 0,1% (um décimo por cento)."
)
TEXTO_OFICIAL_PADRAO = "EMENDA CONSTITUCIONAL Nº 132\n" + TRECHO_PADRAO + "\nFim.\n"
HASH_OFICIAL_PADRAO = hashlib.sha256(TEXTO_OFICIAL_PADRAO.encode("utf-8")).hexdigest()


def make_leitura(**overrides: object) -> dict[str, object]:
    trecho = str(overrides.get("trecho_citado", TRECHO_PADRAO))
    base: dict[str, object] = {
        "id_regra": "ec132-adct125-ibs",
        "hash_trecho": HASH_OFICIAL_PADRAO,
        "url_fonte": "https://www.planalto.gov.br/ccivil_03/constituicao/emendas/emc/emc132.htm",
        "data_acesso": "2026-12-10",
        "veredito": "conforme",
        "trecho_citado": trecho,
        "justificativa": "Alíquota estadual de 0,1% em 2026 coincide literalmente.",
        "reviewer_type": "ia",
        "reviewer_model": "opencode-go/gpt-6-luna",
        "leitura": "A",
        "data": "2026-12-10",
    }
    base.update(overrides)
    return base


def make_par_valido(id_regra: str = "ec132-adct125-ibs") -> list[dict[str, object]]:
    return [
        make_leitura(
            id_regra=id_regra,
            leitura="A",
            reviewer_model="opencode-go/gpt-6-luna",
        ),
        make_leitura(
            id_regra=id_regra,
            leitura="B",
            reviewer_model="opencode-go/deepseek-v4-pro",
        ),
    ]


def run_cli(arquivo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), str(arquivo), "--conferir", *args],
        capture_output=True,
        text=True,
        cwd=RAIZ,
    )


class TestRevisaoDocERodada1(unittest.TestCase):
    def test_arquivos_existem_e_rodada1_registrada(self) -> None:
        self.assertTrue(REVISAO_MD.is_file(), "REVISAO.md deve existir na raiz")
        self.assertTrue(REVISOES_JSONL.is_file(), "revisoes.jsonl deve existir")
        self.assertTrue(SCRIPT.is_file(), "conferir_revisoes.py deve existir")
        linhas = [l for l in REVISOES_JSONL.read_text(encoding="utf-8").splitlines() if l.strip()]
        self.assertEqual(
            len(linhas),
            20,
            "revisoes.jsonl deve conter as 20 leituras da 1ª rodada (10 regras × A/B)",
        )

    def test_conferir_repo_padrao_passa(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(SCRIPT), "--conferir"],
            capture_output=True,
            text=True,
            cwd=RAIZ,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("20 leitura(s), 10 regra(s)", proc.stdout)
        self.assertIn("0 erro(s)", proc.stdout)
        self.assertIn("BLOQUEADA (ec132-adct127-pu-cbs)", proc.stdout)
        self.assertIn(
            "divergência entre A ('divergente') e B ('conforme')",
            proc.stdout,
        )

        # Verifica a matriz exata A/B de todas as 10 regras no JSONL versionado
        # (evita falso positivo quando --conferir roda sem --textos-oficiais).
        regs = [
            json.loads(l)
            for l in REVISOES_JSONL.read_text(encoding="utf-8").splitlines()
            if l.strip()
        ]
        por_regra: dict[str, dict[str, dict[str, str]]] = {}
        for r in regs:
            por_regra.setdefault(r["id_regra"], {})[r["leitura"]] = r
        self.assertEqual(len(por_regra), 10)
        self.assertIn("ec132-adct127-pu-cbs", por_regra)

        elegiveis_sem_texto = 0
        for rid, par in por_regra.items():
            self.assertEqual(set(par.keys()), {"A", "B"}, rid)
            self.assertEqual(par["A"]["reviewer_model"], "opencode-go/gpt-6-luna")
            self.assertEqual(par["B"]["reviewer_model"], "opencode-go/deepseek-v4-pro")
            if rid == "ec132-adct127-pu-cbs":
                self.assertEqual(par["A"]["veredito"], "divergente")
                self.assertEqual(par["B"]["veredito"], "conforme")
            else:
                self.assertEqual(par["A"]["veredito"], "conforme", rid)
                self.assertEqual(par["B"]["veredito"], "conforme", rid)
                elegiveis_sem_texto += 1
        self.assertEqual(elegiveis_sem_texto, 9)

        # Se os textos oficiais em cache estiverem presentes localmente, confirma 9 elegiveis e 1 bloqueada.
        cache_oficiais = Path.home() / ".cache" / "ci-tmp" / "leis-p5-oficiais"
        if (cache_oficiais / "emc132.txt").is_file() and (cache_oficiais / "lcp214.txt").is_file():
            proc_of = subprocess.run(
                [sys.executable, str(SCRIPT), "--conferir", "--textos-oficiais", str(cache_oficiais)],
                capture_output=True,
                text=True,
                cwd=RAIZ,
            )
            self.assertEqual(proc_of.returncode, 0, proc_of.stdout + proc_of.stderr)
            self.assertIn("9 elegível(is) para revisado-por-ia, 1 bloqueada(s)/incompleta(s), 0 erro(s)", proc_of.stdout)
            self.assertIn("BLOQUEADA (ec132-adct127-pu-cbs): leitura A com veredito 'divergente', divergência entre A ('divergente') e B ('conforme')", proc_of.stdout)

    def test_declaracoes_obrigatorias_em_revisao_md(self) -> None:
        texto = REVISAO_MD.read_text(encoding="utf-8")
        lower = texto.lower()

        self.assertIn("opencode-go/gpt-6-luna", texto)
        self.assertIn("opencode-go/deepseek-v4-pro", texto)
        self.assertIn("gemini-4-neon", texto)
        self.assertIn("gemini-4-hydrogen", texto)

        # Declaracao explicita de IA, nao jurista humano, nao prova formal
        self.assertIn("exclusivamente por modelos de ia", lower)
        self.assertIn("advogado ou jurista humano", lower)
        self.assertIn("não é prova formal", lower)

        # DriftBench obrigatorio
        self.assertIn("DriftBench", texto)
        self.assertIn("63,3%", texto)
        self.assertIn("89,6%", texto)
        self.assertIn("BPF", texto)
        self.assertIn("arXiv:2606.16541", texto)

        # Independencia e entrada restrita
        self.assertIn("results/regras-pt.md", texto)
        self.assertIn("regrasTransicao", texto)
        self.assertIn("trecho_citado", texto)
        self.assertIn("hash_trecho", texto)
        self.assertIn("revisado-por-ia", texto)
        for v in ("conforme", "divergente", "ambiguo"):
            self.assertIn(v, texto)

        # Secao explicita de itens abertos / divergencias com o item da 1ª rodada
        self.assertIn("## Itens abertos e divergências", texto)
        pos_secao = texto.index("## Itens abertos e divergências")
        cauda = texto[pos_secao:]
        self.assertIn("ec132-adct127-pu-cbs", cauda)
        self.assertIn("bloqueada", cauda.lower())
        self.assertIn("divergente", cauda.lower())
        self.assertIn("conforme", cauda.lower())

    def test_revisao_md_sem_termos_proibidos_e_links_validos(self) -> None:
        texto = REVISAO_MD.read_text(encoding="utf-8")
        lower = texto.lower()

        termo_solver_antigo = "z" + "3"
        self.assertNotIn(termo_solver_antigo, lower)
        self.assertNotIn("formaliza" + "mos a legislação", lower)
        for termo in ("licita" + "ção", "licita" + "cao", "edi" + "tal", "bl" + "l"):
            self.assertNotIn(termo, lower)
        self.assertIsNone(re.search(r"\ba" + r"ta\b", lower))

        for alvo in LINK_RE.findall(texto):
            if re.match(r"[a-z]+:", alvo):
                continue
            self.assertTrue(
                (REVISAO_MD.parent / alvo).exists(),
                f"link quebrado em REVISAO.md: {alvo}",
            )


class TestFamiliaModelo(unittest.TestCase):
    def test_normalizacao_de_familias(self) -> None:
        self.assertEqual(cr.familia_modelo("opencode-go/gpt-6-luna"), "openai")
        self.assertEqual(cr.familia_modelo("openai/gpt-5"), "openai")
        self.assertEqual(cr.familia_modelo("opencode-go/deepseek-v4-pro"), "deepseek")
        self.assertEqual(cr.familia_modelo("deepseek/deepseek-r1"), "deepseek")
        self.assertEqual(cr.familia_modelo("gemini-4-neon"), "gemini")
        self.assertEqual(cr.familia_modelo("google-vertex/gemini-4-hydrogen"), "gemini")
        self.assertEqual(cr.familia_modelo("anthropic/claude-4-opus"), "claude")


class TestConferirRevisoes(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.jsonl = self.root / "revisoes.jsonl"
        self.oficiais = self.root / "oficiais"
        self.oficiais.mkdir()
        (self.oficiais / "ec132.txt").write_text(
            TEXTO_OFICIAL_PADRAO,
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def write_jsonl(self, registros: list[object]) -> None:
        with self.jsonl.open("w", encoding="utf-8") as f:
            for item in registros:
                if isinstance(item, str):
                    f.write(item + "\n")
                else:
                    f.write(json.dumps(item, ensure_ascii=False) + "\n")

    def test_par_valido_conforme_libera_elegibilidade(self) -> None:
        self.write_jsonl(make_par_valido())
        proc = run_cli(
            self.jsonl,
            "--textos-oficiais",
            str(self.oficiais),
            "--familia-autor",
            "gemini",
            "--exigir-elegibilidade",
            "--json",
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        data = json.loads(proc.stdout)
        self.assertTrue(data["valido"])
        self.assertEqual(data["elegiveis"], ["ec132-adct125-ibs"])
        self.assertEqual(data["bloqueadas"], [])
        self.assertEqual(data["erros"], [])

    def test_arquivo_inexistente_falha(self) -> None:
        proc = run_cli(self.root / "nao-existe.jsonl")
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("ERRO:", proc.stdout)

    def test_campos_obrigatorios_ausentes_ou_vazios_falham(self) -> None:
        campos_esperados = (
            "id_regra",
            "hash_trecho",
            "url_fonte",
            "data_acesso",
            "veredito",
            "trecho_citado",
            "justificativa",
            "reviewer_type",
            "reviewer_model",
            "leitura",
            "data",
        )
        self.assertEqual(cr.CAMPOS_OBRIGATORIOS, campos_esperados)
        for campo in campos_esperados:
            reg = make_leitura()
            del reg[campo]
            self.write_jsonl([reg])
            proc = run_cli(self.jsonl)
            self.assertNotEqual(proc.returncode, 0, f"deveria falhar sem {campo}")
            self.assertIn(campo, proc.stdout)

            reg_vazio = make_leitura(**{campo: "   "})
            self.write_jsonl([reg_vazio])
            proc2 = run_cli(self.jsonl)
            self.assertNotEqual(proc2.returncode, 0, f"deveria falhar com {campo} vazio")

    def test_json_invalido_e_nao_objeto_falham(self) -> None:
        self.write_jsonl(["{invalido"])
        self.assertNotEqual(run_cli(self.jsonl).returncode, 0)

        self.write_jsonl([["lista"]])
        self.assertNotEqual(run_cli(self.jsonl).returncode, 0)

    def test_valores_invalidos_de_veredito_reviewer_leitura_url_data_hash(self) -> None:
        casos_ruins = [
            {"veredito": "aprovado"},
            {"reviewer_type": "humano"},
            {"reviewer_type": "advogado"},
            {"leitura": "C"},
            {"url_fonte": "planalto.gov.br/sem-esquema"},
            {"url_fonte": "ftp://planalto.gov.br/ec132.htm"},
            {"data_acesso": "2026-02-30"},
            {"data_acesso": "2026-12-10T23:59:59"},
            {"data": "10/12/2026"},
            {"data": "2026-12-10T12:00:00Z"},
            {"hash_trecho": "abc123"},
        ]
        for mut in casos_ruins:
            self.write_jsonl([make_leitura(**mut)])
            proc = run_cli(self.jsonl)
            self.assertNotEqual(proc.returncode, 0, f"deveria falhar para {mut}")

    def test_hash_deve_bater_com_arquivo_oficial_completo_e_nao_so_trecho(self) -> None:
        outro_txt = "Texto oficial diverso sem o dispositivo."
        (self.oficiais / "outro.txt").write_text(outro_txt, encoding="utf-8")
        hash_outro = hashlib.sha256(outro_txt.encode("utf-8")).hexdigest()
        hash_so_trecho = hashlib.sha256(TRECHO_PADRAO.encode("utf-8")).hexdigest()

        # Hash apenas do trecho_citado (nao do arquivo oficial completo) deve falhar
        self.write_jsonl([make_leitura(hash_trecho=hash_so_trecho)])
        proc_trecho = run_cli(self.jsonl, "--textos-oficiais", str(self.oficiais))
        self.assertNotEqual(proc_trecho.returncode, 0)

        # Hash de outro arquivo onde o trecho nao aparece deve falhar
        self.write_jsonl([make_leitura(hash_trecho=hash_outro)])
        proc_outro = run_cli(self.jsonl, "--textos-oficiais", str(self.oficiais))
        self.assertNotEqual(proc_outro.returncode, 0)

    def test_sem_textos_oficiais_nunca_marca_regra_elegivel(self) -> None:
        self.write_jsonl(make_par_valido())
        proc = run_cli(self.jsonl, "--json")
        data = json.loads(proc.stdout)
        self.assertEqual(data["elegiveis"], [])
        self.assertEqual(data["bloqueadas"], ["ec132-adct125-ibs"])
        self.assertNotEqual(run_cli(self.jsonl, "--exigir-elegibilidade").returncode, 0)

    def test_familia_autor_padrao_bloqueia_gemini_sem_flag_cli(self) -> None:
        # Mesmo se o registro declarar author_family diferente, gemini segue bloqueada.
        for extra in ({}, {"author_family": "claude"}):
            with self.subTest(extra=extra):
                self.write_jsonl(
                    [
                        make_leitura(leitura="A", reviewer_model="google-vertex/gemini-4-neon", **extra),
                        make_leitura(leitura="B", reviewer_model="opencode-go/deepseek-v4-pro", **extra),
                    ]
                )
                proc = run_cli(self.jsonl, "--textos-oficiais", str(self.oficiais))
                self.assertNotEqual(proc.returncode, 0)
                self.assertIn("família do autor", proc.stdout)

    def test_veredito_nao_textual_nao_gera_excecao(self) -> None:
        self.write_jsonl(
            [
                make_leitura(leitura="A", reviewer_model="opencode-go/gpt-6-luna", veredito=[]),
                make_leitura(leitura="B", reviewer_model="opencode-go/deepseek-v4-pro", veredito={}),
            ]
        )
        proc = run_cli(self.jsonl, "--textos-oficiais", str(self.oficiais), "--json")
        self.assertNotEqual(proc.returncode, 0)
        data = json.loads(proc.stdout)
        self.assertFalse(data["valido"])
        self.assertEqual(data["elegiveis"], [])

    def test_checagem_literal_contra_textos_oficiais(self) -> None:
        # Trecho parafraseado nao esta literalmente no texto oficial -> leitura invalida
        trecho_parafraseado = (
            "Art. 125. Em 2026, o imposto do art. 156-A será cobrado a 0,1%."
        )
        self.write_jsonl(
            [
                make_leitura(
                    trecho_citado=trecho_parafraseado,
                    leitura="A",
                    reviewer_model="opencode-go/gpt-6-luna",
                ),
                make_leitura(
                    leitura="B",
                    reviewer_model="opencode-go/deepseek-v4-pro",
                ),
            ]
        )
        proc = run_cli(self.jsonl, "--textos-oficiais", str(self.oficiais), "--json")
        self.assertNotEqual(proc.returncode, 0)
        data = json.loads(proc.stdout)
        self.assertFalse(data["valido"])
        self.assertEqual(data["elegiveis"], [])
        self.assertIn("leitura inválida", "\n".join(data["erros"]))

    def test_diretorio_textos_oficiais_inexistente_ou_vazio_falha(self) -> None:
        self.write_jsonl(make_par_valido())
        proc_inex = run_cli(self.jsonl, "--textos-oficiais", str(self.root / "inexistente"))
        self.assertNotEqual(proc_inex.returncode, 0)

        vazio = self.root / "vazio"
        vazio.mkdir()
        proc_vazio = run_cli(self.jsonl, "--textos-oficiais", str(vazio))
        self.assertNotEqual(proc_vazio.returncode, 0)

    def test_arquivo_oficial_opcional_valido_invalido_e_traversal(self) -> None:
        (self.oficiais / "outro.txt").write_text("Texto sem o dispositivo.", encoding="utf-8")

        self.write_jsonl(
            [
                make_leitura(
                    leitura="A",
                    reviewer_model="opencode-go/gpt-6-luna",
                    arquivo_oficial="ec132.txt",
                ),
                make_leitura(
                    leitura="B",
                    reviewer_model="opencode-go/deepseek-v4-pro",
                    arquivo_oficial="ec132.txt",
                ),
            ]
        )
        self.assertEqual(run_cli(self.jsonl, "--textos-oficiais", str(self.oficiais)).returncode, 0)

        # Apontar para arquivo que nao contem o trecho falha
        self.write_jsonl([make_leitura(arquivo_oficial="outro.txt")])
        self.assertNotEqual(run_cli(self.jsonl, "--textos-oficiais", str(self.oficiais)).returncode, 0)

        # Path traversal falha
        self.write_jsonl([make_leitura(arquivo_oficial="../revisoes.jsonl")])
        self.assertNotEqual(run_cli(self.jsonl, "--textos-oficiais", str(self.oficiais)).returncode, 0)

    def test_independencia_mesmo_modelo_ou_mesma_familia_falha(self) -> None:
        # Mesmo modelo em A e B
        self.write_jsonl(
            [
                make_leitura(leitura="A", reviewer_model="opencode-go/gpt-6-luna"),
                make_leitura(leitura="B", reviewer_model="opencode-go/gpt-6-luna"),
            ]
        )
        self.assertNotEqual(run_cli(self.jsonl).returncode, 0)

        # Modelos diferentes da mesma familia (openai/gpt)
        self.write_jsonl(
            [
                make_leitura(leitura="A", reviewer_model="opencode-go/gpt-6-luna"),
                make_leitura(leitura="B", reviewer_model="openai/gpt-5"),
            ]
        )
        proc = run_cli(self.jsonl, "--json")
        self.assertNotEqual(proc.returncode, 0)
        data = json.loads(proc.stdout)
        self.assertEqual(data["elegiveis"], [])
        self.assertIn("mesma família", "\n".join(data["erros"]))

    def test_duplicidade_de_leitura_falha(self) -> None:
        self.write_jsonl(
            [
                make_leitura(leitura="A", reviewer_model="opencode-go/gpt-6-luna"),
                make_leitura(leitura="A", reviewer_model="opencode-go/deepseek-v4-pro"),
            ]
        )
        self.assertNotEqual(run_cli(self.jsonl).returncode, 0)

    def test_familia_do_autor_quando_informada_bloqueia(self) -> None:
        # Via CLI --familia-autor
        self.write_jsonl(
            [
                make_leitura(leitura="A", reviewer_model="google-vertex/gemini-4-pro"),
                make_leitura(leitura="B", reviewer_model="opencode-go/deepseek-v4-pro"),
            ]
        )
        proc_cli = run_cli(self.jsonl, "--familia-autor", "gemini-4-hydrogen")
        self.assertNotEqual(proc_cli.returncode, 0)
        self.assertIn("família do autor", proc_cli.stdout)

        # Via campo no registro (author_family / familia_autor)
        self.write_jsonl(
            [
                make_leitura(
                    leitura="A",
                    reviewer_model="google-vertex/gemini-4-pro",
                    author_family="gemini",
                ),
                make_leitura(
                    leitura="B",
                    reviewer_model="opencode-go/deepseek-v4-pro",
                    author_family="gemini",
                ),
            ]
        )
        proc_rec = run_cli(self.jsonl)
        self.assertNotEqual(proc_rec.returncode, 0)
        self.assertIn("família do autor", proc_rec.stdout)

    def test_elegibilidade_revisado_por_ia_bloqueios(self) -> None:
        casos_bloqueados = [
            # Apenas leitura A
            [make_leitura(leitura="A", reviewer_model="opencode-go/gpt-6-luna")],
            # Apenas leitura B
            [make_leitura(leitura="B", reviewer_model="opencode-go/deepseek-v4-pro")],
            # A conforme, B divergente
            [
                make_leitura(leitura="A", reviewer_model="opencode-go/gpt-6-luna", veredito="conforme"),
                make_leitura(leitura="B", reviewer_model="opencode-go/deepseek-v4-pro", veredito="divergente"),
            ],
            # A conforme, B ambiguo
            [
                make_leitura(leitura="A", reviewer_model="opencode-go/gpt-6-luna", veredito="conforme"),
                make_leitura(leitura="B", reviewer_model="opencode-go/deepseek-v4-pro", veredito="ambiguo"),
            ],
            # Ambos divergentes
            [
                make_leitura(leitura="A", reviewer_model="opencode-go/gpt-6-luna", veredito="divergente"),
                make_leitura(leitura="B", reviewer_model="opencode-go/deepseek-v4-pro", veredito="divergente"),
            ],
            # Ambos ambiguos
            [
                make_leitura(leitura="A", reviewer_model="opencode-go/gpt-6-luna", veredito="ambiguo"),
                make_leitura(leitura="B", reviewer_model="opencode-go/deepseek-v4-pro", veredito="ambiguo"),
            ],
        ]
        for registros in casos_bloqueados:
            self.write_jsonl(registros)
            proc = run_cli(self.jsonl, "--textos-oficiais", str(self.oficiais), "--json")
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            data = json.loads(proc.stdout)
            self.assertTrue(data["valido"])
            self.assertEqual(data["elegiveis"], [])
            self.assertEqual(data["bloqueadas"], ["ec132-adct125-ibs"])

            proc_estrito = run_cli(
                self.jsonl,
                "--textos-oficiais",
                str(self.oficiais),
                "--exigir-elegibilidade",
            )
            self.assertNotEqual(proc_estrito.returncode, 0)

    def test_multiplas_regras_uma_elegivel_e_outra_bloqueada(self) -> None:
        registros = make_par_valido("ec132-adct125-ibs") + [
            make_leitura(
                id_regra="lc214-art343",
                leitura="A",
                reviewer_model="opencode-go/gpt-6-luna",
                veredito="conforme",
            ),
            make_leitura(
                id_regra="lc214-art343",
                leitura="B",
                reviewer_model="opencode-go/deepseek-v4-pro",
                veredito="divergente",
            ),
        ]
        self.write_jsonl(registros)
        proc = run_cli(self.jsonl, "--textos-oficiais", str(self.oficiais), "--json")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["elegiveis"], ["ec132-adct125-ibs"])
        self.assertEqual(data["bloqueadas"], ["lc214-art343"])


if __name__ == "__main__":
    unittest.main()
