#!/usr/bin/env python3
"""Valida os casos de fronteira de scripts/formal/dados/fronteiras-lean.json contra o Lean real.

Regras estritas:
1. Todo caso de fronteira deve trazer `valor_esperado`, `fonte_url` oficial real e
   `trecho_oficial` literal presente no acervo (`federal/`), na faixa de linhas declarada.
2. Casos `cenarios_json` são conferidos contra a saída real de `lake exe --quiet cenarios`.
3. Casos `lean_eval` são avaliados em lote pelo Lean real (`lake env lean --stdin`) sobre
   os módulos compilados de `Formal`.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

REPO = Path(__file__).resolve().parents[3]
LEAN_DIR = REPO / "scripts/formal/lean"
FRONTEIRAS_JSON = REPO / "scripts/formal/dados/fronteiras-lean.json"

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mutacao_lean  # noqa: E402

DOMINIOS_OFICIAIS_PADRAO = frozenset(
    {
        "www.planalto.gov.br",
        "planalto.gov.br",
        "legislacao.planalto.gov.br",
        "www2.camara.leg.br",
        "normas.leg.br",
        "www.in.gov.br",
    }
)


def localizar_lake() -> str:
    encontrado = shutil.which("lake")
    if encontrado:
        return encontrado
    elan_lake = Path.home() / ".elan/bin/lake"
    if elan_lake.is_file():
        return str(elan_lake)
    raise AssertionError("executável `lake` não encontrado no PATH nem em ~/.elan/bin/lake")


def env_com_elan() -> dict[str, str]:
    env = os.environ.copy()
    elan_bin = str(Path.home() / ".elan/bin")
    if elan_bin not in env.get("PATH", "").split(os.pathsep):
        env["PATH"] = f"{elan_bin}{os.pathsep}{env.get('PATH', '')}"
    return env


def validar_caso_proveniencia(
    caso: dict[str, Any],
    repo: Path = REPO,
    dominios_permitidos: frozenset[str] = DOMINIOS_OFICIAIS_PADRAO,
) -> None:
    """Falha se faltar fonte_url oficial, trecho_oficial ou conferência literal em federal/."""
    cid = caso.get("id")
    if not isinstance(cid, str) or not cid.strip():
        raise ValueError("caso sem campo `id` não vazio")

    if "valor_esperado" not in caso:
        raise ValueError(f"{cid}: campo obrigatório `valor_esperado` ausente")

    fonte_url = caso.get("fonte_url")
    if not isinstance(fonte_url, str) or not fonte_url.strip():
        raise ValueError(f"{cid}: campo obrigatório `fonte_url` ausente ou vazio")
    parsed = urlparse(fonte_url.strip())
    if parsed.scheme != "https" or parsed.netloc not in dominios_permitidos:
        raise ValueError(
            f"{cid}: `fonte_url` deve usar https em domínio oficial permitido, obtido {fonte_url!r}"
        )

    trecho = caso.get("trecho_oficial")
    if not isinstance(trecho, str) or not trecho.strip():
        raise ValueError(f"{cid}: campo obrigatório `trecho_oficial` ausente ou vazio")

    norma_rel = caso.get("norma_arquivo")
    if not isinstance(norma_rel, str) or not norma_rel.startswith("federal/"):
        raise ValueError(f"{cid}: `norma_arquivo` deve apontar para arquivo sob federal/, obtido {norma_rel!r}")
    norma_path = repo / norma_rel
    if not norma_path.is_file():
        raise ValueError(f"{cid}: `norma_arquivo` inexistente no acervo: {norma_rel}")

    ini = caso.get("linha_inicio")
    fim = caso.get("linha_fim")
    if not isinstance(ini, int) or not isinstance(fim, int) or ini < 1 or fim < ini:
        raise ValueError(f"{cid}: faixa de linhas inválida ({ini}..{fim})")

    linhas = norma_path.read_text(encoding="utf-8").splitlines()
    if fim > len(linhas):
        raise ValueError(f"{cid}: linha_fim={fim} excede {len(linhas)} linhas em {norma_rel}")
    span = "\n".join(linhas[ini - 1 : fim])
    if trecho not in span:
        raise ValueError(
            f"{cid}: `trecho_oficial` não encontrado literalmente em {norma_rel}:{ini}-{fim}"
        )


def executar_cenarios_json() -> dict[str, Any]:
    lake = localizar_lake()
    proc = subprocess.run(
        [lake, "exe", "--quiet", "cenarios"],
        cwd=LEAN_DIR,
        env=env_com_elan(),
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise AssertionError(
            f"`lake exe --quiet cenarios` falhou ({proc.returncode}):\n{proc.stderr}"
        )
    return json.loads(proc.stdout)


def consultar_cenarios(dados_cenarios: dict[str, Any], consulta: dict[str, Any]) -> dict[str, Any]:
    secao = consulta["secao"]
    filtro = consulta["filtro"]
    itens = dados_cenarios.get(secao, [])
    matches = [item for item in itens if all(item.get(k) == v for k, v in filtro.items())]
    if len(matches) != 1:
        raise AssertionError(
            f"consulta em {secao} com filtro {filtro!r} retornou {len(matches)} item(ns), esperado 1"
        )
    alvo = matches[0]
    if "subobjeto" in consulta:
        alvo = alvo[consulta["subobjeto"]]
    return {campo: alvo[campo] for campo in consulta["campos"]}


def avaliar_expressoes_lean(casos_eval: list[dict[str, Any]]) -> dict[str, Any]:
    """Avalia todas as expressões `lean_eval` numa única invocação de `lake env lean --stdin`."""
    if not casos_eval:
        return {}

    linhas_lean = ["import Formal", "", "private def _emitirFronteiras : IO Unit := do"]
    for caso in casos_eval:
        cid = caso["id"]
        expr = caso["expr_lean"]
        esperado = caso["valor_esperado"]
        if isinstance(esperado, bool):
            val_code = f"if ({expr}) then \"true\" else \"false\""
            linhas_lean.append(f'  IO.println ("FRONTEIRA|" ++ {json.dumps(cid)} ++ "|bool|" ++ ({val_code}))')
        elif isinstance(esperado, int):
            linhas_lean.append(f'  IO.println ("FRONTEIRA|" ++ {json.dumps(cid)} ++ "|int|" ++ toString ({expr}))')
        elif isinstance(esperado, str):
            linhas_lean.append(f'  IO.println ("FRONTEIRA|" ++ {json.dumps(cid)} ++ "|str|" ++ ({expr}))')
        else:
            raise AssertionError(f"{cid}: tipo de valor_esperado não suportado em lean_eval: {type(esperado)}")
    linhas_lean.append("")
    linhas_lean.append("#eval _emitirFronteiras")
    codigo = "\n".join(linhas_lean) + "\n"

    lake = localizar_lake()
    proc = subprocess.run(
        [lake, "env", "lean", "--stdin"],
        input=codigo,
        cwd=LEAN_DIR,
        env=env_com_elan(),
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise AssertionError(
            f"`lake env lean --stdin` falhou ({proc.returncode}):\nstdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
        )

    resultados: dict[str, Any] = {}
    for linha in proc.stdout.splitlines():
        if not linha.startswith("FRONTEIRA|"):
            continue
        _, cid, tipo, bruto = linha.split("|", 3)
        if tipo == "bool":
            if bruto == "true":
                resultados[cid] = True
            elif bruto == "false":
                resultados[cid] = False
            else:
                raise AssertionError(f"{cid}: valor bool inesperado do Lean: {bruto!r}")
        elif tipo == "int":
            resultados[cid] = int(bruto)
        elif tipo == "str":
            resultados[cid] = bruto
    return resultados


class TestFidelidadeLean(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.dados = json.loads(FRONTEIRAS_JSON.read_text(encoding="utf-8"))
        cls.casos: list[dict[str, Any]] = cls.dados["casos"]
        cls.dominios = frozenset(cls.dados.get("dominios_oficiais_permitidos", DOMINIOS_OFICIAIS_PADRAO))

    def test_todos_casos_tem_fonte_url_e_trecho_oficial_no_acervo(self) -> None:
        self.assertGreaterEqual(len(self.casos), 20)
        ids_vistos: set[str] = set()
        categorias: set[str] = set()
        for caso in self.casos:
            validar_caso_proveniencia(caso, REPO, self.dominios)
            cid = caso["id"]
            self.assertNotIn(cid, ids_vistos, f"id duplicado: {cid}")
            ids_vistos.add(cid)
            categorias.add(caso["categoria"])
        self.assertTrue(
            {"reforma-tributaria", "me-epp-lc123-lc238", "lindb-lc95", "lei-14133"}.issubset(categorias),
            f"categorias obrigatórias ausentes; encontradas: {sorted(categorias)}",
        )

    def test_regra_estrita_rejeita_caso_sem_fonte_ou_sem_trecho(self) -> None:
        base = dict(self.casos[0])

        sem_url = dict(base)
        sem_url["fonte_url"] = ""
        with self.assertRaises(ValueError):
            validar_caso_proveniencia(sem_url, REPO, self.dominios)

        url_nao_oficial = dict(base)
        url_nao_oficial["fonte_url"] = "https://exemplo.invalido/lei.html"
        with self.assertRaises(ValueError):
            validar_caso_proveniencia(url_nao_oficial, REPO, self.dominios)

        sem_trecho = dict(base)
        sem_trecho["trecho_oficial"] = "   "
        with self.assertRaises(ValueError):
            validar_caso_proveniencia(sem_trecho, REPO, self.dominios)

        trecho_inventado = dict(base)
        trecho_inventado["trecho_oficial"] = "texto que não existe na norma oficial"
        with self.assertRaises(ValueError):
            validar_caso_proveniencia(trecho_inventado, REPO, self.dominios)

    def test_fronteiras_batem_com_execucao_real_do_lean(self) -> None:
        casos_cenarios = [c for c in self.casos if c["modo_execucao"] == "cenarios_json"]
        casos_eval = [c for c in self.casos if c["modo_execucao"] == "lean_eval"]
        self.assertEqual(
            len(casos_cenarios) + len(casos_eval),
            len(self.casos),
            "todos os casos devem usar modo_execucao 'cenarios_json' ou 'lean_eval'",
        )
        self.assertGreater(len(casos_cenarios), 0)
        self.assertGreater(len(casos_eval), 0)

        dados_cenarios = executar_cenarios_json()
        for caso in casos_cenarios:
            obtido = consultar_cenarios(dados_cenarios, caso["consulta_cenarios"])
            self.assertEqual(
                obtido,
                caso["valor_esperado"],
                f"divergência em {caso['id']} (cenarios_json): obtido={obtido!r}, esperado={caso['valor_esperado']!r}",
            )

        resultados_eval = avaliar_expressoes_lean(casos_eval)
        for caso in casos_eval:
            cid = caso["id"]
            self.assertIn(cid, resultados_eval, f"Lean não emitiu resultado para {cid}")
            self.assertEqual(
                resultados_eval[cid],
                caso["valor_esperado"],
                f"divergência em {cid} (lean_eval): obtido={resultados_eval[cid]!r}, esperado={caso['valor_esperado']!r}",
            )

    def test_mutacao_lean_coleta_deterministica_e_nunca_usa_tmp(self) -> None:
        mutantes = mutacao_lean.coletar_mutantes()
        self.assertGreaterEqual(len(mutantes), 100)
        modulos_encontrados = {m.modulo for m in mutantes}
        self.assertEqual(modulos_encontrados, set(mutacao_lean.MODULOS_ALVO))
        textos = {
            mod: (mutacao_lean.FORMAL_DIR / mod).read_text(encoding="utf-8")
            for mod in mutacao_lean.MODULOS_ALVO
        }
        for m in mutantes:
            mutado = mutacao_lean.aplicar_mutante_texto(textos[m.modulo], m)
            self.assertNotEqual(mutado, textos[m.modulo], f"mutante inerte: {m.id}")

        antigo = os.environ.get("TMPDIR")
        try:
            os.environ["TMPDIR"] = "/tmp"
            base = mutacao_lean.diretorio_temporario_base().resolve()
            self.assertFalse(
                base == Path("/tmp").resolve() or base.is_relative_to(Path("/tmp").resolve()),
                f"diretorio_temporario_base não pode apontar para /tmp: {base}",
            )
        finally:
            if antigo is None:
                os.environ.pop("TMPDIR", None)
            else:
                os.environ["TMPDIR"] = antigo


if __name__ == "__main__":
    unittest.main()
