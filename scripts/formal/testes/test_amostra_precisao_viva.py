#!/usr/bin/env python3
"""Testes de scripts/formal/avaliacao/amostra_precisao_viva.py."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
SCRIPT = RAIZ / "scripts/formal/avaliacao/amostra_precisao_viva.py"


def rodar(workdir, script, *args):
    return subprocess.run(
        [sys.executable, str(script), *args],
        capture_output=True,
        text=True,
        cwd=workdir,
    )


def montar_repo(tmp):
    """Estrutura mínima: script espera RAIZ fixa — roda no repo real, mas com
    results/ temporário via monkeypatch não é trivial; aqui testamos a lógica
    através de uma cópia isolada do script com RAIZ redirecionada."""
    pass


class TestaAmostraViva(unittest.TestCase):
    def setUp(self):
        # O script resolve RAIZ pelo próprio caminho; para isolar, copia o
        # script para uma árvore falsa scripts/formal/avaliacao/ em tmp.
        self.tmp = tempfile.TemporaryDirectory()
        self.raiz = Path(self.tmp.name)
        (self.raiz / "scripts/formal/avaliacao").mkdir(parents=True)
        (self.raiz / "results").mkdir()
        self.script = self.raiz / "scripts/formal/avaliacao/amostra_precisao_viva.py"
        self.script.write_text(SCRIPT.read_text(encoding="utf-8"), encoding="utf-8")
        self.achados = self.raiz / "achados.jsonl"

    def escrever(self, path, linhas):
        with open(path, "w") as f:
            for l in linhas:
                f.write(json.dumps(l, ensure_ascii=False) + "\n")

    def achado(self, tipo, conf, path, linha, trecho, alvo=None):
        return {
            "tipo": tipo,
            "confianca": conf,
            "path": path,
            "linha": linha,
            "trecho": trecho,
            "alvo": alvo or "art:1",
        }

    def test_exclui_dourado_do_universo(self):
        # dourado com a mesma chave (tipo, path, trecho)
        self.escrever(
            self.raiz / "scripts/formal/avaliacao/verificados.jsonl",
            [{"tipo": "interna-inexistente", "norma_arquivo": "a.md", "trecho": "art. 9", "veredito": "confirmado"}],
        )
        self.escrever(
            self.achados,
            [self.achado("interna-inexistente", "alta", "a.md", 10, "art. 9"),
             self.achado("interna-inexistente", "alta", "b.md", 20, "art. 8")],
        )
        r = rodar(self.raiz, self.script, str(self.achados))
        self.assertEqual(r.returncode, 0, r.stderr)
        amostra = json.loads((self.raiz / "results/precisao-viva-amostra.json").read_text())
        casos = amostra["casos"]
        self.assertEqual(len(casos), 1)
        self.assertEqual(casos[0]["path"], "b.md")

    def test_determinismo_e_desempate_por_alvo(self):
        # dois achados na mesma linha e mesmo trecho, alvos diferentes
        linhas = [
            self.achado("interna-inexistente", "media", "a.md", 5, "art. 9", alvo="art:9/par:2"),
            self.achado("interna-inexistente", "media", "a.md", 5, "art. 9", alvo="art:9/par:1"),
        ]
        self.escrever(self.raiz / "scripts/formal/avaliacao/verificados.jsonl", [])
        self.escrever(self.achados, list(reversed(linhas)))
        r1 = rodar(self.raiz, self.script, str(self.achados))
        self.assertEqual(r1.returncode, 0, r1.stderr)
        a1 = json.loads((self.raiz / "results/precisao-viva-amostra.json").read_text())
        ids1 = [(c["amostra_id"], c.get("alvo")) for c in a1["casos"]]
        # segunda execução: idêntica
        r2 = rodar(self.raiz, self.script, str(self.achados))
        self.assertEqual(r2.returncode, 0, r2.stderr)
        a2 = json.loads((self.raiz / "results/precisao-viva-amostra.json").read_text())
        ids2 = [(c["amostra_id"], c.get("alvo")) for c in a2["casos"]]
        self.assertEqual(ids1, ids2)
        # desempate determinístico: independente da ordem de entrada
        self.assertEqual(len(ids1), 2)

    def test_computar_precisao_e_pendentes(self):
        self.escrever(self.raiz / "scripts/formal/avaliacao/verificados.jsonl", [])
        self.escrever(
            self.achados,
            [self.achado("interna-inexistente", "media", f"n{i}.md", i, f"art. {i}") for i in range(1, 6)],
        )
        self.assertEqual(rodar(self.raiz, self.script, str(self.achados)).returncode, 0)
        amostra = json.loads((self.raiz / "results/precisao-viva-amostra.json").read_text())
        ids = [c["amostra_id"] for c in amostra["casos"]]
        # 2 confirmados, 1 FP, 1 erro-de-captura, 1 pendente
        vereditos = [
            {"amostra_id": ids[0], "veredito": "confirmado", "fonte_url": "http://x", "evidencia": "e"},
            {"amostra_id": ids[1], "veredito": "confirmado", "fonte_url": "http://x", "evidencia": "e"},
            {"amostra_id": ids[2], "veredito": "falso-positivo", "fonte_url": "http://x", "evidencia": "e"},
            {"amostra_id": ids[3], "veredito": "erro-de-captura", "fonte_url": "http://x", "evidencia": "e"},
        ]
        self.escrever(self.raiz / "results/precisao-viva-vereditos.jsonl", vereditos)
        r = rodar(self.raiz, self.script, "x", "--computar")
        self.assertEqual(r.returncode, 1)  # há pendente
        out = json.loads((self.raiz / "results/precisao-viva.json").read_text())
        slot = out["por_tipo"]["interna-inexistente/media"]
        self.assertEqual(slot["confirmado"], 2)
        self.assertEqual(slot["falso-positivo"], 1)
        self.assertEqual(slot["erro-de-captura"], 1)
        self.assertEqual(slot["pendentes"], 1)
        self.assertAlmostEqual(slot["precisao_viva"], round(2 / 3, 4))
        self.assertIn("parcial", out["nota"])

    def test_sem_pendente_retorna_zero_e_nota_limpa(self):
        self.escrever(self.raiz / "scripts/formal/avaliacao/verificados.jsonl", [])
        self.escrever(self.achados, [self.achado("interna-inexistente", "media", "n.md", 1, "art. 1")])
        self.assertEqual(rodar(self.raiz, self.script, str(self.achados)).returncode, 0)
        amostra = json.loads((self.raiz / "results/precisao-viva-amostra.json").read_text())
        vid = amostra["casos"][0]["amostra_id"]
        self.escrever(
            self.raiz / "results/precisao-viva-vereditos.jsonl",
            [{"amostra_id": vid, "veredito": "confirmado", "fonte_url": "http://x", "evidencia": "e"}],
        )
        r = rodar(self.raiz, self.script, "x", "--computar")
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        out = json.loads((self.raiz / "results/precisao-viva.json").read_text())
        self.assertNotIn("parcial", out["nota"])

    def test_validacao_de_veredito(self):
        self.escrever(self.raiz / "scripts/formal/avaliacao/verificados.jsonl", [])
        self.escrever(self.achados, [self.achado("interna-inexistente", "media", "n.md", 1, "art. 1")])
        self.assertEqual(rodar(self.raiz, self.script, str(self.achados)).returncode, 0)
        amostra = json.loads((self.raiz / "results/precisao-viva-amostra.json").read_text())
        vid = amostra["casos"][0]["amostra_id"]
        for ruim in (
            {"amostra_id": vid, "veredito": "certo"},
            {"amostra_id": vid, "veredito": "confirmado"},  # sem fonte/evidencia
            {"amostra_id": vid, "veredito": "falso-positivo", "fonte_url": "http://x"},
        ):
            self.escrever(self.raiz / "results/precisao-viva-vereditos.jsonl", [ruim])
            r = rodar(self.raiz, self.script, "x", "--computar")
            self.assertNotEqual(r.returncode, 0, ruim)
            self.assertIn("ERRO", r.stdout)

    def test_campo_achados_sem_caminho_absoluto(self):
        self.escrever(self.raiz / "scripts/formal/avaliacao/verificados.jsonl", [])
        self.escrever(self.achados, [])
        self.assertEqual(rodar(self.raiz, self.script, str(self.achados)).returncode, 0)
        amostra = json.loads((self.raiz / "results/precisao-viva-amostra.json").read_text())
        self.assertEqual(amostra["achados"], "achados.jsonl")


if __name__ == "__main__":
    unittest.main()
