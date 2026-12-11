#!/usr/bin/env python3
"""Gera e confere o manifesto de replay determinístico para results/cenarios-reforma.json.

Modos:
    python3 scripts/formal/replay_cenarios.py --gerar
    python3 scripts/formal/replay_cenarios.py --conferir

Só usa biblioteca padrão do Python. Não grava timestamps voláteis nem caminhos
locais da máquina no manifesto `results/cenarios-reforma.replay.json`.
"""

from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

VERSAO_MANIFESTO = 1
MODULO_ALVO = "Formal"
EXECUTAVEL_CENARIOS = "cenarios"

ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
HOME_RE = re.compile(r"/(?:home|Users)/[^/\s:\"']+")
LAKE_PROGRESS_RE = re.compile(r"^(?:[✔ℹ]\s+\[\d+/\d+\]\s+(?:Built|Replayed)\b.*|info:\s+(?:formal:\s+no previous manifest.*|toolchain not updated;\s+already up-to-date))$")
LAKE_ERRO_RE = re.compile(r"(?:^✖\s|\berror:|\bwarning:|sorryAx|native_decide)", re.I)
LEANCHECKER_SAIDA_ESPERADA = f"replaying {MODULO_ALVO} with --fresh"
AXIOM_AUDIT_RE = re.compile(r"^info:\s+(Formal/[^\s:]+\.lean:\d+:\d+:\s+Formal\.[^\s:]+:\s+.+)$")

CHAVES_VOLATEIS_PROIBIDAS = {
    "timestamp",
    "timestamps",
    "generated_at",
    "gerado_em",
    "created_at",
    "data_hora",
    "elapsed",
    "elapsed_ms",
    "duration",
    "duration_ms",
    "duracao",
    "duracao_ms",
}


class ErroReplay(RuntimeError):
    """Erro determinístico de geração ou conferência do replay."""


def sha256_bytes(dados: bytes) -> dict[str, Any]:
    return {
        "sha256": hashlib.sha256(dados).hexdigest(),
        "bytes": len(dados),
    }


def sha256_arquivo(caminho: Path, raiz: Path) -> dict[str, Any]:
    if not caminho.is_file():
        raise ErroReplay(f"arquivo obrigatório ausente: {caminho.relative_to(raiz).as_posix()}")
    dados = caminho.read_bytes()
    return {
        "caminho": caminho.relative_to(raiz).as_posix(),
        **sha256_bytes(dados),
    }


def listar_modulos_lean(lean_dir: Path) -> list[Path]:
    arquivos: list[Path] = []
    for p in lean_dir.rglob("*.lean"):
        rel = p.relative_to(lean_dir)
        if ".lake" in rel.parts:
            continue
        if p.is_file():
            arquivos.append(p)
    arquivos.sort(key=lambda item: item.relative_to(lean_dir).as_posix())
    return arquivos


def coletar_entradas(raiz: Path, lean_dir: Path) -> tuple[dict[str, Any], str]:
    toolchain_path = lean_dir / "lean-toolchain"
    lakefile_path = lean_dir / "lakefile.toml"
    toolchain_info = sha256_arquivo(toolchain_path, raiz)
    lakefile_info = sha256_arquivo(lakefile_path, raiz)
    toolchain_texto = toolchain_path.read_text(encoding="utf-8").strip()

    modulos = [sha256_arquivo(p, raiz) for p in listar_modulos_lean(lean_dir)]
    modulos.sort(key=lambda item: item["caminho"])
    if not modulos:
        raise ErroReplay(f"nenhum módulo .lean encontrado em {lean_dir.relative_to(raiz).as_posix()}")

    entradas = {
        "lean_toolchain": toolchain_info,
        "lakefile_toml": lakefile_info,
        "modulos_lean": modulos,
    }
    return entradas, toolchain_texto


def localizar_lake() -> str:
    encontrado = shutil.which("lake")
    if encontrado:
        return encontrado
    elan_lake = Path.home() / ".elan/bin/lake"
    if elan_lake.is_file():
        return str(elan_lake)
    raise ErroReplay("executável `lake` não encontrado no PATH nem em ~/.elan/bin/lake")


def ambiente_lake(lake_bin: str) -> dict[str, str]:
    env = os.environ.copy()
    partes_path = [p for p in env.get("PATH", "").split(os.pathsep) if p]
    candidatos = [str(Path(lake_bin).resolve().parent), str(Path.home() / ".elan/bin")]
    for c in reversed(candidatos):
        if Path(c).is_dir() and c not in partes_path:
            partes_path.insert(0, c)
    env["PATH"] = os.pathsep.join(partes_path)
    return env


def normalizar_texto(texto: str, raiz: Path, lean_dir: Path) -> str:
    norm = texto.replace("\r\n", "\n").replace("\r", "\n")
    norm = ANSI_RE.sub("", norm)
    substituicoes = [
        (str(lean_dir.resolve()), lean_dir.relative_to(raiz).as_posix()),
        (str(lean_dir), lean_dir.relative_to(raiz).as_posix()),
        (str(raiz.resolve()), "<REPO>"),
        (str(raiz), "<REPO>"),
        (str(Path.home().resolve()), "<HOME>"),
        (str(Path.home()), "<HOME>"),
    ]
    for antigo, novo in sorted(substituicoes, key=lambda par: len(par[0]), reverse=True):
        if antigo:
            norm = norm.replace(antigo, novo)
    norm = HOME_RE.sub("<HOME>", norm)
    linhas = [linha.rstrip() for linha in norm.split("\n")]
    return "\n".join(linhas).strip()


def normalizar_saida_lake_build(stdout: str, stderr: str, raiz: Path, lean_dir: Path) -> str:
    combinado = "\n".join(parte for parte in (stdout, stderr) if parte.strip())
    norm = normalizar_texto(combinado, raiz, lean_dir)
    if not norm:
        return ""

    desdobradas: list[str] = []
    for linha in norm.split("\n"):
        if desdobradas and AXIOM_AUDIT_RE.match(desdobradas[-1]) and linha.startswith(" "):
            desdobradas[-1] = f"{desdobradas[-1]} {linha.strip()}"
        else:
            desdobradas.append(linha)

    auditorias: list[str] = []
    outras: list[str] = []
    for linha in desdobradas:
        if not linha:
            continue
        if LAKE_PROGRESS_RE.match(linha):
            continue
        if AXIOM_AUDIT_RE.match(linha):
            auditorias.append(linha)
        else:
            outras.append(linha)

    auditorias.sort()
    finais = [*auditorias, *outras]
    return "\n".join(finais)


def normalizar_saida_comando(stdout: str, stderr: str, raiz: Path, lean_dir: Path) -> str:
    combinado = "\n".join(parte for parte in (stdout, stderr) if parte.strip())
    return normalizar_texto(combinado, raiz, lean_dir)


def executar_comando(
    cmd: list[str], cwd: Path, env: dict[str, str], *, binario_modo: bool = False
) -> subprocess.CompletedProcess[Any]:
    return subprocess.run(
        cmd,
        cwd=cwd,
        env=env,
        capture_output=True,
        text=not binario_modo,
        encoding=None if binario_modo else "utf-8",
        errors=None if binario_modo else "replace",
        check=False,
    )


def verificar_sem_caminhos_ou_volatilidade(obj: Any, raiz: Path, caminho_json: str = "$") -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            if str(k).lower() in CHAVES_VOLATEIS_PROIBIDAS:
                raise ErroReplay(f"chave volátil proibida no manifesto ({caminho_json}.{k})")
            verificar_sem_caminhos_ou_volatilidade(v, raiz, f"{caminho_json}.{k}")
    elif isinstance(obj, list):
        for i, item in enumerate(obj):
            verificar_sem_caminhos_ou_volatilidade(item, raiz, f"{caminho_json}[{i}]")
    elif isinstance(obj, str):
        proibidos = ["/home/", "/Users/", "file://", str(raiz), str(raiz.resolve()), str(Path.home())]
        for p in proibidos:
            if p and p in obj:
                raise ErroReplay(f"caminho local proibido ({p!r}) encontrado em {caminho_json}: {obj!r}")
        if re.search(r"[A-Za-z]:\\", obj):
            raise ErroReplay(f"caminho Windows proibido encontrado em {caminho_json}: {obj!r}")


def construir_manifesto(raiz: Path) -> dict[str, Any]:
    lean_dir = raiz / "scripts/formal/lean"
    json_cenarios = raiz / "results/cenarios-reforma.json"

    if not json_cenarios.is_file():
        raise ErroReplay(f"arquivo versionado ausente: {json_cenarios.relative_to(raiz).as_posix()}")

    entradas, toolchain_texto = coletar_entradas(raiz, lean_dir)
    lake_bin = localizar_lake()
    env = ambiente_lake(lake_bin)

    build_proc = executar_comando([lake_bin, "build"], lean_dir, env)
    build_bruto = normalizar_saida_comando(build_proc.stdout, build_proc.stderr, raiz, lean_dir)
    if build_proc.returncode != 0:
        raise ErroReplay(f"`lake build` falhou (código {build_proc.returncode}):\n{build_bruto}")
    for linha in build_bruto.splitlines():
        if LAKE_ERRO_RE.search(linha):
            raise ErroReplay(f"`lake build` emitiu erro/aviso não permitido mesmo com código 0: {linha}")
    build_saida = normalizar_saida_lake_build(build_proc.stdout, build_proc.stderr, raiz, lean_dir)

    lc_cmd = [lake_bin, "env", "leanchecker", "--fresh", "--verbose", MODULO_ALVO]
    lc_proc = executar_comando(lc_cmd, lean_dir, env)
    lc_saida = normalizar_saida_comando(lc_proc.stdout, lc_proc.stderr, raiz, lean_dir)
    if lc_proc.returncode != 0:
        raise ErroReplay(
            f"`lake env leanchecker --fresh --verbose {MODULO_ALVO}` falhou "
            f"(código {lc_proc.returncode}):\n{lc_saida}"
        )
    if lc_saida != LEANCHECKER_SAIDA_ESPERADA:
        raise ErroReplay(
            f"`leanchecker` produziu saída inesperada: esperado {LEANCHECKER_SAIDA_ESPERADA!r}, "
            f"obtido {lc_saida!r}"
        )

    exe_cmd = [lake_bin, "exe", "--quiet", EXECUTAVEL_CENARIOS]
    exe_proc = executar_comando(exe_cmd, lean_dir, env, binario_modo=True)
    exe_stderr = normalizar_saida_comando(
        "",
        exe_proc.stderr.decode("utf-8", errors="replace"),
        raiz,
        lean_dir,
    )
    if exe_proc.returncode != 0:
        err = normalizar_saida_comando(
            exe_proc.stdout.decode("utf-8", errors="replace"),
            exe_proc.stderr.decode("utf-8", errors="replace"),
            raiz,
            lean_dir,
        )
        raise ErroReplay(f"`lake exe --quiet {EXECUTAVEL_CENARIOS}` falhou (código {exe_proc.returncode}):\n{err}")
    if exe_stderr:
        raise ErroReplay(
            f"`lake exe --quiet {EXECUTAVEL_CENARIOS}` emitiu stderr não vazio mesmo com código 0:\n{exe_stderr}"
        )

    gerado_bytes: bytes = exe_proc.stdout
    versionado_bytes = json_cenarios.read_bytes()
    try:
        json.loads(gerado_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ErroReplay(f"saída de `lake exe --quiet {EXECUTAVEL_CENARIOS}` não é JSON UTF-8 válido: {exc}") from exc

    if gerado_bytes != versionado_bytes:
        diff = "".join(
            difflib.unified_diff(
                versionado_bytes.decode("utf-8", errors="replace").splitlines(keepends=True),
                gerado_bytes.decode("utf-8", errors="replace").splitlines(keepends=True),
                fromfile="results/cenarios-reforma.json",
                tofile="lake exe --quiet cenarios",
                n=2,
            )
        )
        raise ErroReplay(
            "saída de `lake exe --quiet cenarios` divergiu byte a byte de results/cenarios-reforma.json:\n"
            + diff[:4000]
        )

    meta_cenarios = sha256_bytes(versionado_bytes)
    rel_lean = lean_dir.relative_to(raiz).as_posix()

    manifesto: dict[str, Any] = {
        "versao": VERSAO_MANIFESTO,
        "escopo": (
            "Replay determinístico dos módulos Lean experimentais em scripts/formal/lean "
            "e conferência byte a byte de results/cenarios-reforma.json."
        ),
        "ferramenta": {
            "lean_toolchain": toolchain_texto,
            "modulo_verificado": MODULO_ALVO,
            "executavel_cenarios": EXECUTAVEL_CENARIOS,
        },
        "entradas": entradas,
        "etapas": {
            "lake_build": {
                "comando": "lake build",
                "diretorio": rel_lean,
                "codigo_saida": build_proc.returncode,
                "saida_normalizada": build_saida,
            },
            "leanchecker": {
                "comando": f"lake env leanchecker --fresh --verbose {MODULO_ALVO}",
                "diretorio": rel_lean,
                "modulo": MODULO_ALVO,
                "codigo_saida": lc_proc.returncode,
                "saida_normalizada": lc_saida,
            },
            "cenarios_exe": {
                "comando": f"lake exe --quiet {EXECUTAVEL_CENARIOS}",
                "diretorio": rel_lean,
                "codigo_saida": exe_proc.returncode,
                **meta_cenarios,
            },
        },
        "saida_cenarios": {
            "caminho": "results/cenarios-reforma.json",
            **meta_cenarios,
            "igual_byte_a_byte": True,
        },
    }
    verificar_sem_caminhos_ou_volatilidade(manifesto, raiz)
    return manifesto


def serializar_manifesto(manifesto: dict[str, Any]) -> str:
    return json.dumps(manifesto, indent=2, ensure_ascii=False) + "\n"


def prevalidar_manifesto_contra_arquivos(manifesto: dict[str, Any], raiz: Path) -> None:
    lean_dir = raiz / "scripts/formal/lean"
    json_cenarios = raiz / "results/cenarios-reforma.json"

    verificar_sem_caminhos_ou_volatilidade(manifesto, raiz)
    entradas_atuais, _ = coletar_entradas(raiz, lean_dir)
    if manifesto.get("entradas") != entradas_atuais:
        raise ErroReplay(
            "entradas Lean divergiram do manifesto versionado "
            "(verifique lean-toolchain, lakefile.toml ou módulos .lean)"
        )
    if not json_cenarios.is_file():
        raise ErroReplay("arquivo versionado ausente: results/cenarios-reforma.json")
    atual_cenarios = {
        "caminho": "results/cenarios-reforma.json",
        **sha256_bytes(json_cenarios.read_bytes()),
        "igual_byte_a_byte": True,
    }
    if manifesto.get("saida_cenarios") != atual_cenarios:
        raise ErroReplay("SHA-256 ou tamanho de results/cenarios-reforma.json divergiu do manifesto versionado")


def gerar(raiz: Path) -> int:
    manifesto_path = raiz / "results/cenarios-reforma.replay.json"
    manifesto = construir_manifesto(raiz)
    texto = serializar_manifesto(manifesto)
    manifesto_path.parent.mkdir(parents=True, exist_ok=True)
    manifesto_path.write_text(texto, encoding="utf-8")
    print(
        f"replay gerado ok: {manifesto_path.relative_to(raiz).as_posix()} "
        f"(sha256 cenarios={manifesto['saida_cenarios']['sha256'][:12]}..., "
        f"{len(manifesto['entradas']['modulos_lean'])} módulos .lean)"
    )
    return 0


def conferir(raiz: Path) -> int:
    manifesto_path = raiz / "results/cenarios-reforma.replay.json"
    if not manifesto_path.is_file():
        raise ErroReplay(f"manifesto versionado ausente: {manifesto_path.relative_to(raiz).as_posix()}")

    esperado_texto = manifesto_path.read_text(encoding="utf-8")
    try:
        esperado_obj = json.loads(esperado_texto)
    except json.JSONDecodeError as exc:
        raise ErroReplay(f"manifesto JSON inválido ({manifesto_path.relative_to(raiz).as_posix()}): {exc}") from exc

    if not isinstance(esperado_obj, dict):
        raise ErroReplay("manifesto versionado não é um objeto JSON")

    prevalidar_manifesto_contra_arquivos(esperado_obj, raiz)

    atual_obj = construir_manifesto(raiz)
    atual_texto = serializar_manifesto(atual_obj)

    if atual_obj != esperado_obj or atual_texto != esperado_texto:
        diff = "".join(
            difflib.unified_diff(
                esperado_texto.splitlines(keepends=True),
                atual_texto.splitlines(keepends=True),
                fromfile="results/cenarios-reforma.replay.json",
                tofile="replay-atual",
                n=2,
            )
        )
        raise ErroReplay(
            "replay divergiu de results/cenarios-reforma.replay.json "
            "(regenere com: python3 scripts/formal/replay_cenarios.py --gerar):\n" + diff[:4000]
        )

    print(
        f"replay conferido ok: {manifesto_path.relative_to(raiz).as_posix()} "
        f"(sha256 cenarios={atual_obj['saida_cenarios']['sha256'][:12]}..., "
        f"{len(atual_obj['entradas']['modulos_lean'])} módulos .lean)"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    modo = parser.add_mutually_exclusive_group(required=True)
    modo.add_argument("--gerar", action="store_true", help="gera/atualiza results/cenarios-reforma.replay.json")
    modo.add_argument("--conferir", action="store_true", help="confere o manifesto versionado via replay")
    parser.add_argument(
        "--raiz",
        type=Path,
        default=Path(__file__).resolve().parents[2],
        help=argparse.SUPPRESS,
    )
    args = parser.parse_args(argv)

    try:
        if args.gerar:
            return gerar(args.raiz.resolve())
        return conferir(args.raiz.resolve())
    except ErroReplay as exc:
        print(f"erro de replay: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
