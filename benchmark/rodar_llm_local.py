#!/usr/bin/env python3
"""Executor local para o conjunto de perguntas LLM em `benchmark/perguntas-llm.json`.

Suporta modos `sem_busca` e `com_busca` contra qualquer endpoint local ou configurado
compatível com `/v1/chat/completions` (ex.: Ollama, vLLM, llama.cpp server), gravando as
respostas brutas em JSONL conforme `schema_resposta_bruta`. Nunca sintetiza nem inventa
respostas de LLM.

Uso:
  python3 benchmark/rodar_llm_local.py --validar
  python3 benchmark/rodar_llm_local.py --listar
  python3 benchmark/rodar_llm_local.py --modo sem_busca --modelo qwen2.5:14b --dry-run
  python3 benchmark/rodar_llm_local.py --modo sem_busca --modelo qwen2.5:14b \\
      --endpoint http://127.0.0.1:11434/v1/chat/completions --saida ~/.cache/ci-tmp/respostas.jsonl
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
PERGUNTAS_PATH = REPO / "benchmark" / "perguntas-llm.json"
MODOS_VALIDOS = ("sem_busca", "com_busca")


def carregar_perguntas(caminho: Path = PERGUNTAS_PATH) -> dict[str, Any]:
    return json.loads(caminho.read_text(encoding="utf-8"))


def validar_conjunto_perguntas(doc: dict[str, Any], raiz: Path = REPO) -> list[str]:
    falhas: list[str] = []
    modos = doc.get("modos_suportados")
    if modos != list(MODOS_VALIDOS):
        falhas.append(f"modos_suportados deve ser {list(MODOS_VALIDOS)}, obtido {modos}")

    if doc.get("respostas_brutas") != []:
        falhas.append("respostas_brutas em perguntas-llm.json deve permanecer vazio (nunca inventar respostas)")

    schema = doc.get("schema_resposta_bruta", {})
    campos_obrig = schema.get("campos_obrigatorios", [])
    for esperado in (
        "pergunta_id",
        "modo",
        "modelo",
        "provedor",
        "executado_em",
        "resposta_bruta",
        "fontes_buscadas",
        "avaliacao_humana",
    ):
        if esperado not in campos_obrig:
            falhas.append(f"schema_resposta_bruta sem campo obrigatório {esperado!r}")

    perguntas = doc.get("perguntas", [])
    if not perguntas:
        falhas.append("nenhuma pergunta encontrada")

    ids_vistos: set[str] = set()
    tem_31_junho = False

    for p in perguntas:
        pid = p.get("id", "")
        if not pid or pid in ids_vistos:
            falhas.append(f"id inválido ou duplicado: {pid!r}")
        ids_vistos.add(pid)

        texto = p.get("pergunta", "")
        if "31 de junho de 2026" in texto.lower():
            tem_31_junho = True

        if not p.get("pontos_verificaveis"):
            falhas.append(f"{pid}: pontos_verificaveis vazio")

        for fonte in p.get("fontes_normativas", []):
            norma_rel = fonte.get("norma", "")
            norma_path = raiz / norma_rel
            if not norma_path.is_file():
                falhas.append(f"{pid}: norma ausente no repositório: {norma_rel}")
            trecho = fonte.get("trecho_literal")
            if not trecho or not str(trecho).strip():
                falhas.append(f"{pid}: trecho_literal obrigatório ausente em {norma_rel}")
            elif norma_path.is_file():
                linhas_norma = norma_path.read_text(encoding="utf-8").splitlines()
                linha_ini = int(fonte.get("linha_inicio") or fonte.get("linha") or 1)
                linha_fim = int(fonte.get("linha_fim") or (linha_ini + 4))
                lo = max(0, linha_ini - 1 - (0 if "linha_inicio" in fonte else 1))
                hi = min(len(linhas_norma), linha_fim)
                janela_txt = "\n".join(linhas_norma[lo:hi])
                janela_plana = _remover_links_md(janela_txt).replace("\\.", ".")
                if trecho not in janela_txt and trecho not in janela_plana:
                    falhas.append(
                        f"{pid}: trecho_literal não encontrado na janela L{lo + 1}..L{hi} de {norma_rel}"
                    )
            url = fonte.get("url", "")
            if not url.startswith("https://"):
                falhas.append(f"{pid}: url inválida {url!r}")

    if not tem_31_junho:
        falhas.append("falta pergunta explícita sobre o prazo '31 de junho de 2026' da LC 214/2025")

    return falhas


def _remover_links_md(texto: str) -> str:
    import re

    return re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", texto)


def recuperar_contexto_acervo(
    pergunta: dict[str, Any],
    repo_root: Path = REPO,
    janela_antes: int = 1,
    janela_depois: int = 4,
) -> tuple[list[dict[str, str]], list[str]]:
    """Recupera trechos literais do acervo local em `federal/` para o modo `com_busca`."""
    contextos: list[dict[str, str]] = []
    fontes: list[str] = []
    for fonte in pergunta.get("fontes_normativas", []):
        norma_rel = str(fonte.get("norma") or "").strip()
        linha_ini = int(fonte.get("linha_inicio") or fonte.get("linha") or 1)
        linha_fim = int(fonte.get("linha_fim") or (linha_ini + janela_depois))
        url = str(fonte.get("url") or "").strip()
        disp = str(fonte.get("dispositivo") or "").strip()
        arq = repo_root / norma_rel
        if not norma_rel or not arq.is_file():
            continue
        linhas = arq.read_text(encoding="utf-8").splitlines()
        lo = max(0, linha_ini - 1 - (0 if "linha_inicio" in fonte else janela_antes))
        hi = min(len(linhas), linha_fim)
        trecho = "\n".join(linhas[lo:hi]).strip()
        trecho_lit = fonte.get("trecho_literal")
        if not trecho_lit or not str(trecho_lit).strip():
            raise RuntimeError(
                f"trecho_literal obrigatório ausente para {norma_rel} ({pergunta.get('id')!r})"
            )
        trecho_plano = _remover_links_md(trecho).replace("\\.", ".")
        if trecho_lit not in trecho and trecho_lit not in trecho_plano:
            raise RuntimeError(
                f"trecho_literal ausente na janela L{lo + 1}..L{hi} de {norma_rel} ({pergunta.get('id')!r})"
            )
        span_txt = f"L{linha_ini}-{linha_fim}" if linha_fim != linha_ini else f"L{linha_ini}"
        rotulo = f"{norma_rel}:{span_txt} ({disp}; {url})" if disp else f"{norma_rel}:{span_txt} ({url})"
        contextos.append({"fonte": rotulo, "trecho": trecho})
        fontes.append(rotulo)
    if not contextos:
        raise RuntimeError(
            f"modo com_busca sem fontes recuperáveis no acervo para a pergunta {pergunta.get('id')!r}"
        )
    return contextos, fontes


def montar_payload_chat(
    pergunta: dict[str, Any],
    *,
    modo: str,
    modelo: str,
    instrucoes_sistema: dict[str, str],
    contexto_busca: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    if modo not in MODOS_VALIDOS:
        raise ValueError(f"modo inválido: {modo!r}")
    prompt_sistema = instrucoes_sistema[modo]
    prompt_usuario = pergunta["pergunta"]
    if modo == "com_busca":
        if not contexto_busca:
            raise ValueError("modo 'com_busca' exige contexto_busca não vazio")
        trechos = "\n\n".join(
            f"[Fonte: {c.get('fonte', 'desconhecida')}]\n{c.get('trecho', '')}"
            for c in contexto_busca
        )
        prompt_usuario = f"Contexto recuperado na busca:\n{trechos}\n\nPergunta:\n{prompt_usuario}"
    return {
        "model": modelo,
        "temperature": 0.0,
        "messages": [
            {"role": "system", "content": prompt_sistema},
            {"role": "user", "content": prompt_usuario},
        ],
    }


def chamar_endpoint_chat(
    endpoint: str,
    payload: dict[str, Any],
    *,
    api_key: str | None = None,
    timeout: float = 120.0,
) -> tuple[str | None, str | None, int]:
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    req = urllib.request.Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    inicio = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            latencia_ms = int((time.monotonic() - inicio) * 1000)
            body = json.loads(raw)
            conteudo = body["choices"][0]["message"]["content"]
            return str(conteudo), None, latencia_ms
    except (urllib.error.URLError, urllib.error.HTTPError, KeyError, IndexError, json.JSONDecodeError) as exc:
        latencia_ms = int((time.monotonic() - inicio) * 1000)
        return None, f"{type(exc).__name__}: {exc}", latencia_ms


def montar_registro_resposta(
    pergunta: dict[str, Any],
    *,
    modo: str,
    modelo: str,
    provedor: str,
    prompt_sistema: str,
    prompt_usuario: str,
    resposta_bruta: str | None,
    fontes_buscadas: list[str],
    latencia_ms: int,
    erro: str | None,
) -> dict[str, Any]:
    return {
        "pergunta_id": pergunta["id"],
        "modo": modo,
        "modelo": modelo,
        "provedor": provedor,
        "executado_em": dt.datetime.now(dt.timezone.utc).isoformat(),
        "prompt_sistema": prompt_sistema,
        "prompt_usuario": prompt_usuario,
        "resposta_bruta": resposta_bruta,
        "fontes_buscadas": fontes_buscadas,
        "latencia_ms": latencia_ms,
        "erro": erro,
        "avaliacao_humana": None,
    }


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--perguntas", type=Path, default=PERGUNTAS_PATH)
    parser.add_argument("--validar", action="store_true", help="Valida schema e referências em federal/")
    parser.add_argument("--listar", action="store_true", help="Lista IDs e temas das perguntas")
    parser.add_argument("--modo", choices=MODOS_VALIDOS, default="sem_busca")
    parser.add_argument("--modelo", default="local-nao-informado")
    parser.add_argument("--provedor", default="local-openai-compat")
    parser.add_argument("--endpoint", help="URL compatível com /v1/chat/completions")
    parser.add_argument("--api-key-env", help="Nome da variável de ambiente com a chave de API (opcional)")
    parser.add_argument("--saida", type=Path, help="Arquivo JSONL de saída (fora do repo, ex.: ~/.cache/ci-tmp/...)")
    parser.add_argument("--somente-id", help="Executa apenas a pergunta com este ID")
    parser.add_argument("--dry-run", action="store_true", help="Imprime os payloads sem chamar modelo nem inventar resposta")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    doc = carregar_perguntas(args.perguntas)

    if args.validar:
        falhas = validar_conjunto_perguntas(doc)
        for f in falhas:
            print(f"erro: {f}", file=sys.stderr)
        print(f"perguntas-llm: {len(doc.get('perguntas', []))} perguntas, {len(falhas)} problema(s)")
        return 1 if falhas else 0

    perguntas = doc["perguntas"]
    if args.somente_id:
        perguntas = [p for p in perguntas if p["id"] == args.somente_id]
        if not perguntas:
            print(f"erro: pergunta {args.somente_id!r} não encontrada", file=sys.stderr)
            return 1

    if args.listar:
        for p in perguntas:
            print(f"{p['id']}\t{p['tema']}\t{p['anos_cobertos']}")
        return 0

    instrucoes = doc["instrucoes_sistema_por_modo"]

    if args.dry_run:
        amostra = []
        for p in perguntas:
            ctx, fontes = recuperar_contexto_acervo(p) if args.modo == "com_busca" else (None, [])
            amostra.append(
                {
                    "pergunta_id": p["id"],
                    "modo": args.modo,
                    "fontes_buscadas": fontes,
                    "payload": montar_payload_chat(
                        p,
                        modo=args.modo,
                        modelo=args.modelo,
                        instrucoes_sistema=instrucoes,
                        contexto_busca=ctx,
                    ),
                }
            )
        print(json.dumps(amostra, ensure_ascii=False, indent=2))
        return 0

    if not args.endpoint or not args.saida:
        print("erro: informe --endpoint e --saida (ou use --dry-run / --validar / --listar)", file=sys.stderr)
        return 2

    api_key = os.environ.get(args.api_key_env) if args.api_key_env else None
    args.saida.parent.mkdir(parents=True, exist_ok=True)
    with args.saida.open("a", encoding="utf-8") as out:
        for p in perguntas:
            ctx, fontes = recuperar_contexto_acervo(p) if args.modo == "com_busca" else (None, [])
            payload = montar_payload_chat(
                p,
                modo=args.modo,
                modelo=args.modelo,
                instrucoes_sistema=instrucoes,
                contexto_busca=ctx,
            )
            resposta, erro, latencia_ms = chamar_endpoint_chat(args.endpoint, payload, api_key=api_key)
            registro = montar_registro_resposta(
                p,
                modo=args.modo,
                modelo=args.modelo,
                provedor=args.provedor,
                prompt_sistema=payload["messages"][0]["content"],
                prompt_usuario=payload["messages"][1]["content"],
                resposta_bruta=resposta,
                fontes_buscadas=fontes,
                latencia_ms=latencia_ms,
                erro=erro,
            )
            out.write(json.dumps(registro, ensure_ascii=False) + "\n")
    print(f"registradas {len(perguntas)} resposta(s) brutas em {args.saida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
