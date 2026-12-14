#!/usr/bin/env python3
"""Testes reais (sem mocks) para prazos_mcp.py: biblioteca, CLI, MCP stdio e HTTP local.

Uso:
    python3 -m unittest scripts/formal/testes/test_prazos_mcp.py -v
"""

from __future__ import annotations

import json
import subprocess
import sys
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parents[3]
SCRIPTS_FORMAL = RAIZ / "scripts/formal"
SCRIPT_MCP = SCRIPTS_FORMAL / "prazos_mcp.py"
PENDENTES_DIR = SCRIPTS_FORMAL / "dados/calendario/pendentes"

if str(SCRIPTS_FORMAL) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_FORMAL))

import prazos_mcp as pm  # noqa: E402


def _ler_motivo_pendente(arquivo: str, chave: str, valor: str) -> str:
    doc = json.loads((PENDENTES_DIR / arquivo).read_text(encoding="utf-8"))
    for item in doc["pendentes"]:
        if item.get(chave) == valor:
            return str(item["motivo"])
    raise AssertionError(f"pendência {chave}={valor!r} não encontrada em {arquivo}")


def _extrair_ids_e_normas_trilha(trilha: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    encontrados: dict[str, dict[str, Any]] = {}
    for passo in trilha:
        for campo in ("motivos", "motivos_nao_util"):
            for mot in passo.get(campo, []):
                if mot.get("motivo") == "norma_calendario":
                    norma = mot["norma"]
                    for obg in ("urn_lexml", "artigo", "link_oficial", "sha256_trecho", "trecho"):
                        if not norma.get(obg):
                            raise AssertionError(f"norma sem campo obrigatório {obg}: {mot}")
                    encontrados[mot["id"]] = mot
    return encontrados


def _codificar_content_length(msg: dict[str, Any]) -> bytes:
    corpo = json.dumps(msg, ensure_ascii=False).encode("utf-8")
    return f"Content-Length: {len(corpo)}\r\n\r\n".encode("ascii") + corpo


def _ler_resposta_content_length(stream: Any) -> dict[str, Any]:
    headers: dict[str, str] = {}
    while True:
        linha = stream.readline()
        if not linha:
            raise AssertionError("EOF inesperado ao ler cabeçalho Content-Length")
        if linha in (b"\r\n", b"\n"):
            break
        nome, valor = linha.decode("ascii").split(":", 1)
        headers[nome.strip().lower()] = valor.strip()
    tamanho = int(headers["content-length"])
    corpo = stream.read(tamanho)
    if len(corpo) != tamanho:
        raise AssertionError(f"esperados {tamanho} bytes, lidos {len(corpo)}")
    return json.loads(corpo.decode("utf-8"))


class TestBibliotecaCalcularPrazo(unittest.TestCase):
    def _verificar_garantias_canonicas(self, res: dict[str, Any]) -> None:
        gar = res["garantias"]
        aviso = gar["aviso"]
        self.assertIn("NÃO prova que o prazo do caso concreto", aviso)
        self.assertTrue(gar["nao_eh_prova_formal_do_caso_concreto"])
        self.assertEqual(gar["referencia_niveis"], "NIVEIS.md")

        partes = gar["partes"]
        self.assertEqual(
            set(partes.keys()),
            {
                "aritmetica_calendario",
                "nucleo_contagem_cpc",
                "regras_outros_codigos",
                "calendario_dados",
                "parser_trilha_api_mcp",
            },
        )
        self.assertEqual(partes["aritmetica_calendario"]["niveis"], ["kernel-lean+aeneas", "kani"])
        self.assertTrue(partes["aritmetica_calendario"]["prova_formal"])
        self.assertIn("nucleo_legal", partes["aritmetica_calendario"]["modulo"])

        self.assertEqual(
            partes["nucleo_contagem_cpc"]["niveis"], ["kernel-lean", "kernel-lean+aeneas"]
        )
        self.assertTrue(partes["nucleo_contagem_cpc"]["prova_formal"])

        self.assertEqual(partes["regras_outros_codigos"]["niveis"], ["kernel-lean", "teste"])
        self.assertFalse(partes["regras_outros_codigos"]["prova_formal"])

        self.assertEqual(partes["calendario_dados"]["niveis"], ["dado-com-fonte", "teste"])
        self.assertFalse(partes["calendario_dados"]["prova_formal"])
        arquivos = [Path(a).name for a in partes["calendario_dados"]["arquivos_carregados"]]
        self.assertEqual(
            sorted(arquivos),
            ["estaduais.json", "municipais-capitais.json", "nacionais.json", "tribunais.json"],
        )

        self.assertEqual(partes["parser_trilha_api_mcp"]["niveis"], ["teste"])
        self.assertFalse(partes["parser_trilha_api_mcp"]["prova_formal"])

    def test_combinado_nacional_sp_3550308_tjsp(self) -> None:
        # 1) Feriado estadual 09/07 em SP (2026-07-09 é quinta-feira)
        res_est = pm.calcular_prazo(
            data="2026-07-08",
            n=2,
            regime="uteis",
            uf="SP",
            municipio_ibge="3550308",
            tribunal="TJSP",
        )
        self._verificar_garantias_canonicas(res_est)
        self.assertEqual(res_est["garantias"]["partes"]["calendario_dados"]["avisos_pendencia"], [])
        self.assertEqual(res_est["comeco_efetivo"], "2026-07-08")
        self.assertEqual(res_est["inicio_contagem"], "2026-07-10")
        self.assertEqual(res_est["vencimento"], "2026-07-13")
        normas_est = _extrair_ids_e_normas_trilha(res_est["trilha"])
        self.assertIn("sp-data-magna-9-julho", normas_est)

        # 2) Feriado municipal 25/01 em São Paulo (2024-01-25 é quinta-feira)
        res_mun = pm.calcular_prazo(
            data="2024-01-24",
            n=2,
            regime="uteis",
            uf="SP",
            municipio_ibge="3550308",
            tribunal="TJSP",
        )
        self._verificar_garantias_canonicas(res_mun)
        self.assertEqual(res_mun["inicio_contagem"], "2024-01-26")
        self.assertEqual(res_mun["vencimento"], "2024-01-29")
        normas_mun = _extrair_ids_e_normas_trilha(res_mun["trilha"])
        self.assertIn("sp-sao-paulo-aniversario", normas_mun)

        # 3) Ato TJSP (12 e 13/11/2026) + Feriado nacional (15/11) + Consciência Negra (20/11)
        res_comb = pm.calcular_prazo(
            data="2026-11-11",
            n=6,
            regime="uteis",
            uf="SP",
            municipio_ibge="3550308",
            tribunal="TJSP",
        )
        self._verificar_garantias_canonicas(res_comb)
        self.assertEqual(res_comb["inicio_contagem"], "2026-11-16")
        self.assertEqual(res_comb["vencimento"], "2026-11-24")
        normas_comb = _extrair_ids_e_normas_trilha(res_comb["trilha"])
        self.assertIn("tjsp-portaria-cnj-551-2026-suspensao-2026-11-12-13", normas_comb)
        self.assertIn("proclamacao-da-republica-nacional", normas_comb)
        self.assertIn("consciencia-negra-nacional", normas_comb)
        self.assertIn("sp-consciencia-negra", normas_comb)
        self.assertIn("sp-sao-paulo-consciencia-negra", normas_comb)

    def test_codigos_cpc_183_cpp_798_e_cpc_dje(self) -> None:
        # CPC art. 183 (Fazenda Pública - dobra)
        res_183 = pm.calcular_prazo(data="2026-04-06", n=5, codigo="cpc-art-183")
        self._verificar_garantias_canonicas(res_183)
        self.assertEqual(res_183["codigo"], "cpc")
        self.assertEqual(res_183["regra_aplicada"], "cpc-art-183-dobra-fazenda")
        self.assertEqual(res_183["multiplicador"], 2)
        self.assertEqual(res_183["n_dias_efetivo"], 10)
        self.assertEqual(res_183["vencimento"], "2026-04-20")

        # CPP art. 798 (dias corridos contínuos com prorrogação do vencimento)
        # 2026-04-16 + 5 dias corridos = 2026-04-21 (Tiradentes -> prorroga para 2026-04-22)
        res_cpp = pm.calcular_prazo(data="2026-04-16", n=5, codigo="cpp-art-798")
        self._verificar_garantias_canonicas(res_cpp)
        self.assertEqual(res_cpp["codigo"], "cpp")
        self.assertEqual(res_cpp["regra_aplicada"], "cpp-art-798-dias-corridos")
        self.assertEqual(res_cpp["regime"], "corridos")
        self.assertEqual(res_cpp["vencimento_nominal"], "2026-04-21")
        self.assertEqual(res_cpp["vencimento"], "2026-04-22")
        normas_cpp = _extrair_ids_e_normas_trilha(res_cpp["trilha"])
        self.assertIn("tiradentes-nacional", normas_cpp)

        # CPC art. 224 § 2º DJe (disponibilização 2026-04-10 sexta -> pub 2026-04-13 -> início 2026-04-14)
        res_dje = pm.calcular_prazo(data="2026-04-10", n=5, codigo="cpc-art-224-par2-dje")
        self._verificar_garantias_canonicas(res_dje)
        self.assertEqual(res_dje["codigo"], "cpc")
        self.assertEqual(res_dje["regra_aplicada"], "cpc-art-224-par2-dje")
        self.assertEqual(res_dje["disponibilizacao_dje"], "2026-04-10")
        self.assertEqual(res_dje["data_publicacao"], "2026-04-13")
        self.assertEqual(res_dje["comeco_efetivo"], "2026-04-13")
        self.assertEqual(res_dje["inicio_contagem"], "2026-04-14")
        self.assertEqual(res_dje["vencimento"], "2026-04-20")

    def test_avisos_pendencia_automaticos_bh_e_tjrj(self) -> None:
        motivo_bh = _ler_motivo_pendente("municipais-capitais.json", "ibge", "3106200")
        motivo_tjrj = _ler_motivo_pendente("tribunais.json", "codigo", "TJRJ")

        res_bh = pm.calcular_prazo(data="2026-04-06", n=5, uf="MG", municipio_ibge="3106200")
        avisos_bh = res_bh["garantias"]["partes"]["calendario_dados"]["avisos_pendencia"]
        self.assertEqual(len(avisos_bh), 1)
        self.assertEqual(avisos_bh[0]["escopo"], "municipio_ibge")
        self.assertEqual(avisos_bh[0]["codigo"], "3106200")
        self.assertEqual(avisos_bh[0]["motivo"], motivo_bh)

        res_tjrj = pm.calcular_prazo(data="2026-04-06", n=5, uf="RJ", tribunal="TJRJ")
        avisos_tjrj = res_tjrj["garantias"]["partes"]["calendario_dados"]["avisos_pendencia"]
        self.assertEqual(len(avisos_tjrj), 1)
        self.assertEqual(avisos_tjrj[0]["escopo"], "tribunal")
        self.assertEqual(avisos_tjrj[0]["codigo"], "TJRJ")
        self.assertEqual(avisos_tjrj[0]["motivo"], motivo_tjrj)


class TestCLISubprocesso(unittest.TestCase):
    def test_cli_calcular_cpc_183(self) -> None:
        proc = subprocess.run(
            [
                sys.executable,
                str(SCRIPT_MCP),
                "calcular",
                "--data",
                "2026-04-06",
                "--n",
                "5",
                "--codigo",
                "cpc-art-183",
                "--uf",
                "SP",
            ],
            capture_output=True,
            text=True,
            cwd=RAIZ,
            timeout=15,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        res = json.loads(proc.stdout)
        self.assertEqual(res["vencimento"], "2026-04-20")
        self.assertEqual(res["multiplicador"], 2)
        self.assertIn("garantias", res)

    def test_cli_http_recusa_host_nao_loopback(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(SCRIPT_MCP), "http", "--host", "0.0.0.0", "--port", "0"],
            capture_output=True,
            text=True,
            cwd=RAIZ,
            timeout=10,
        )
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("loopback", proc.stderr.lower())


class TestMCPStdioSubprocesso(unittest.TestCase):
    def test_mcp_stdio_ndjson_handshake_call_e_erro(self) -> None:
        proc = subprocess.Popen(
            [sys.executable, str(SCRIPT_MCP), "mcp"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=RAIZ,
        )
        try:
            assert proc.stdin is not None and proc.stdout is not None
            mensagens = [
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {"protocolVersion": "2024-11-05"},
                },
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
                {
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "tools/call",
                    "params": {
                        "name": "calcular_prazo",
                        "arguments": {
                            "data": "2026-07-08",
                            "n": 2,
                            "uf": "SP",
                            "municipio_ibge": "3550308",
                            "tribunal": "TJSP",
                        },
                    },
                },
                {
                    "jsonrpc": "2.0",
                    "id": 4,
                    "method": "tools/call",
                    "params": {
                        "name": "calcular_prazo",
                        "arguments": {"data": "2026-02-30", "n": 5},
                    },
                },
            ]
            entrada = "".join(json.dumps(m) + "\n" for m in mensagens).encode("utf-8")
            stdout_bytes, stderr_bytes = proc.communicate(entrada, timeout=15)
            self.assertEqual(proc.returncode, 0, stderr_bytes.decode("utf-8", errors="replace"))

            linhas = [json.loads(l) for l in stdout_bytes.decode("utf-8").splitlines() if l.strip()]
            self.assertEqual(len(linhas), 4)

            # id=1: initialize
            self.assertEqual(linhas[0]["id"], 1)
            self.assertEqual(linhas[0]["result"]["serverInfo"]["name"], "prazos-mcp")

            # notifications/initialized não gera resposta; próximo é id=2 (tools/list)
            self.assertEqual(linhas[1]["id"], 2)
            tools = linhas[1]["result"]["tools"]
            self.assertEqual(len(tools), 1)
            self.assertEqual(tools[0]["name"], "calcular_prazo")
            self.assertIn("inputSchema", tools[0])
            self.assertIn("municipio_ibge", tools[0]["inputSchema"]["properties"])

            # id=3: tools/call válido
            self.assertEqual(linhas[2]["id"], 3)
            self.assertFalse(linhas[2]["result"]["isError"])
            payload = linhas[2]["result"]["structuredContent"]
            self.assertEqual(payload["vencimento"], "2026-07-13")
            self.assertIn("garantias", payload)

            # id=4: argumentos inválidos -> erro JSON-RPC
            self.assertEqual(linhas[3]["id"], 4)
            self.assertIn("error", linhas[3])
            self.assertEqual(linhas[3]["error"]["code"], -32602)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=5)
            for stream in (proc.stdin, proc.stdout, proc.stderr):
                if stream is not None:
                    stream.close()

    def test_mcp_stdio_content_length_handshake_call_e_erro(self) -> None:
        proc = subprocess.Popen(
            [sys.executable, str(SCRIPT_MCP), "mcp"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=RAIZ,
        )
        try:
            assert proc.stdin is not None and proc.stdout is not None

            proc.stdin.write(
                _codificar_content_length(
                    {
                        "jsonrpc": "2.0",
                        "id": 10,
                        "method": "initialize",
                        "params": {"protocolVersion": "2024-11-05"},
                    }
                )
            )
            proc.stdin.flush()
            r_init = _ler_resposta_content_length(proc.stdout)
            self.assertEqual(r_init["id"], 10)
            self.assertIn("tools", r_init["result"]["capabilities"])

            proc.stdin.write(
                _codificar_content_length(
                    {"jsonrpc": "2.0", "method": "notifications/initialized"}
                )
            )
            proc.stdin.write(
                _codificar_content_length({"jsonrpc": "2.0", "id": 11, "method": "tools/list"})
            )
            proc.stdin.flush()
            r_list = _ler_resposta_content_length(proc.stdout)
            self.assertEqual(r_list["id"], 11)
            self.assertEqual(r_list["result"]["tools"][0]["name"], "calcular_prazo")

            proc.stdin.write(
                _codificar_content_length(
                    {
                        "jsonrpc": "2.0",
                        "id": 12,
                        "method": "tools/call",
                        "params": {
                            "name": "calcular_prazo",
                            "arguments": {"data": "2026-04-06", "n": 5, "tribunal": "TJRJ"},
                        },
                    }
                )
            )
            proc.stdin.flush()
            r_call = _ler_resposta_content_length(proc.stdout)
            self.assertEqual(r_call["id"], 12)
            dados = json.loads(r_call["result"]["content"][0]["text"])
            self.assertEqual(dados["vencimento"], "2026-04-13")
            avisos = dados["garantias"]["partes"]["calendario_dados"]["avisos_pendencia"]
            self.assertEqual(len(avisos), 1)
            self.assertEqual(avisos[0]["codigo"], "TJRJ")

            proc.stdin.write(
                _codificar_content_length(
                    {
                        "jsonrpc": "2.0",
                        "id": 13,
                        "method": "tools/call",
                        "params": {
                            "name": "calcular_prazo",
                            "arguments": {"data": "2026-04-06", "n": -1},
                        },
                    }
                )
            )
            proc.stdin.flush()
            r_err = _ler_resposta_content_length(proc.stdout)
            self.assertEqual(r_err["id"], 13)
            self.assertIn("error", r_err)
            self.assertEqual(r_err["error"]["code"], -32602)

            proc.stdin.close()
            rc = proc.wait(timeout=10)
            self.assertEqual(rc, 0)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=5)
            for stream in (proc.stdin, proc.stdout, proc.stderr):
                if stream is not None:
                    stream.close()


class TestServidorHTTPLocal(unittest.TestCase):
    def test_recusa_host_nao_loopback(self) -> None:
        for host in ("0.0.0.0", "::", "192.168.1.50", "8.8.8.8", "example.com"):
            with self.subTest(host=host):
                with self.assertRaises(ValueError):
                    pm.criar_servidor_http(host=host, port=0, quiet=True)

    def test_http_health_e_calcular_prazo_porta_efemera(self) -> None:
        srv = pm.criar_servidor_http(host="127.0.0.1", port=0, quiet=True)
        thread = threading.Thread(target=srv.serve_forever, daemon=True)
        thread.start()
        try:
            porta = srv.server_address[1]
            base = f"http://127.0.0.1:{porta}"

            # GET /health -> 200
            with urllib.request.urlopen(f"{base}/health", timeout=10) as resp:
                self.assertEqual(resp.status, 200)
                health = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(health["status"], "ok")
                self.assertTrue(health["binario_disponivel"])

            # POST /calcular_prazo válido -> 200
            req_ok = urllib.request.Request(
                f"{base}/calcular_prazo",
                data=json.dumps(
                    {
                        "data": "2026-07-08",
                        "n": 2,
                        "uf": "SP",
                        "municipio_ibge": "3550308",
                        "tribunal": "TJSP",
                    }
                ).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req_ok, timeout=10) as resp:
                self.assertEqual(resp.status, 200)
                body = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(body["vencimento"], "2026-07-13")
                self.assertTrue(body["trilha"])
                self.assertIn("garantias", body)

            # POST /calcular_prazo inválido -> 400
            for payload_inv in (
                b'{"data": "invalida", "n": 5}',
                b'{"data": "2026-04-06", "n": 5, "campo_extra": true}',
                b"{nao-json",
            ):
                with self.subTest(payload=payload_inv):
                    req_bad = urllib.request.Request(
                        f"{base}/calcular_prazo",
                        data=payload_inv,
                        headers={"Content-Type": "application/json"},
                        method="POST",
                    )
                    with self.assertRaises(urllib.error.HTTPError) as ctx:
                        urllib.request.urlopen(req_bad, timeout=10)
                    self.assertEqual(ctx.exception.code, 400)
                    err_json = json.loads(ctx.exception.read().decode("utf-8"))
                    self.assertIn("erro", err_json)
                    ctx.exception.close()
        finally:
            srv.shutdown()
            srv.server_close()
            thread.join(timeout=5)


if __name__ == "__main__":
    unittest.main()
