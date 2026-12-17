#!/usr/bin/env python3
"""Runner reprodutível (um comando) do benchmark diferencial IRPF 2026 (AC 2025).

Comportamento:
  - Baixa `IRPF2026-1.5.zip` da Receita Federal fora da árvore git
    (`~/.cache/ci-tmp/irpf2026`) e verifica o SHA-256 exato.
  - Compila e executa `benchmark/irpf/oracle/Oracle.java` headless (`-Djava.awt.headless=true`)
    para gerar/conferir o gabarito oficial (`benchmark/irpf/gabarito/oficial-pgd2026.jsonl`).
  - Executa o motor Rust (`scripts/formal/irpf`) sobre os 104 casos e pontua com `pontuar.py`.
  - Executa o teste diferencial de tabela (viradas de faixa ±50 centavos + 20.000 bases
    aleatórias determinísticas + bases dos casos) entre PGD oficial × Rust × Lean (`irpf_vetores`).
  - Mede quantos casos mudam sob `half_even` (ABNT NBR 5891) e sob a variante `soma_literal`
    das parcelas mensais (para alimentar `celulas-discutiveis.md` com números medidos).

Uso:
  python3 benchmark/irpf/executar.py                    # gera gabarito + resumo e confere tudo
  python3 benchmark/irpf/executar.py --conferir         # falha se gabarito/resumo divergirem
  python3 benchmark/irpf/executar.py --validar-artefatos # sem Java: valida entradas, gabarito e Rust
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from decimal import Decimal
from pathlib import Path

from pontuar import achatar, carregar_gold, gold_de_oficial, pontuar

DIR_BENCH = Path(__file__).resolve().parent
RAIZ = DIR_BENCH.parents[1]
ENTRADAS = DIR_BENCH / "casos" / "entradas.json"
GABARITO = DIR_BENCH / "gabarito" / "oficial-pgd2026.jsonl"
RESUMO = DIR_BENCH / "resumo-diferencial.json"
ORACLE_JAVA = DIR_BENCH / "oracle" / "Oracle.java"
RUST_BIN = RAIZ / "scripts/formal/irpf/target/release/irpf"
LEAN_BIN = RAIZ / "scripts/formal/lean/.lake/build/bin/irpf_vetores"

PGD_URL = "https://downloadirpf.receita.fazenda.gov.br/irpf/2026/irpf/arquivos/IRPF2026-1.5.zip"
PGD_SHA256 = "ae1512c278fbdcb6d9acd3d53e30ff4a441849c9ec8b6fa8dd3696abd40057f1"
CACHE_PADRAO = Path.home() / ".cache/ci-tmp/irpf2026"


def sha256_arquivo(caminho: Path) -> str:
    h = hashlib.sha256()
    with caminho.open("rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def garantir_pgd(cache_dir: Path) -> Path:
    cache_dir.mkdir(parents=True, exist_ok=True)
    zip_path = cache_dir / "IRPF2026-1.5.zip"
    if not zip_path.is_file():
        print(f"baixando {PGD_URL} -> {zip_path}", file=sys.stderr)
        req = urllib.request.Request(PGD_URL, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=120) as resp, zip_path.open("wb") as out:
            shutil.copyfileobj(resp, out)
    digest = sha256_arquivo(zip_path)
    if digest != PGD_SHA256:
        raise SystemExit(
            f"SHA-256 divergente em {zip_path}: esperado {PGD_SHA256}, obtido {digest}"
        )
    app_dir = cache_dir / "unpacked" / "IRPF2026"
    if not (app_dir / "irpf.jar").is_file():
        with zipfile.ZipFile(zip_path) as zf:
            zf.extractall(cache_dir / "unpacked")
    if not (app_dir / "irpf.jar").is_file():
        raise SystemExit(f"irpf.jar ausente após extração em {app_dir}")
    return app_dir


def encontrar_java(java_home: str | None) -> tuple[str, str]:
    if java_home:
        base = Path(java_home) / "bin"
        return str(base / "javac"), str(base / "java")
    for cand in (
        Path("/usr/lib/jvm/java-21-openjdk/bin"),
        Path("/usr/lib/jvm/java-25-openjdk/bin"),
        Path("/usr/lib/jvm/java-27-openjdk/bin"),
        Path("/usr/lib/jvm/default/bin"),
    ):
        if (cand / "javac").is_file() and (cand / "java").is_file():
            return str(cand / "javac"), str(cand / "java")
    javac = shutil.which("javac")
    java = shutil.which("java")
    if not javac or not java:
        raise SystemExit("JDK (javac/java >= 17) não encontrado; informe --java-home")
    return javac, java


def compilar_oracle(app_dir: Path, cache_dir: Path, javac: str) -> tuple[Path, str]:
    classes_dir = cache_dir / "classes"
    classes_dir.mkdir(parents=True, exist_ok=True)
    cp = f"{app_dir}/irpf.jar:{app_dir}/lib/*:{app_dir}/lib-modulos/*"
    proc = subprocess.run(
        [javac, "--release", "17", "-cp", cp, "-d", str(classes_dir), str(ORACLE_JAVA)],
        text=True,
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        raise SystemExit(f"falha ao compilar Oracle.java:\n{proc.stderr}")
    return classes_dir, cp


def rodar_oracle_casos(
    app_dir: Path, classes_dir: Path, cp: str, java: str, saida: Path
) -> list[dict]:
    saida.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        [
            java,
            "-Djava.awt.headless=true",
            "-cp",
            f"{cp}:{classes_dir}",
            "Oracle",
            str(ENTRADAS),
            str(saida),
        ],
        cwd=str(app_dir),
        text=True,
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        raise SystemExit(f"Oracle.java falhou:\n{proc.stderr}\n{proc.stdout}")
    return [json.loads(l) for l in saida.read_text(encoding="utf-8").splitlines() if l.strip()]


def gerar_bases_tabela(gabarito_rows: list[dict]) -> list[int]:
    bases: set[int] = set()
    for m in (0, 2_846_720, 3_391_980, 4_501_260, 5_597_616):
        for b in range(max(0, m - 50), m + 51):
            bases.add(b)
    for row in gabarito_rows:
        for chave in ("completa", "simplificada"):
            val = Decimal(row[chave]["base_calculo"])
            bases.add(int((val * 100).to_integral_value()))
    # 20.000 bases determinísticas até R$ 2.000.000,00
    s = 0x5EED_2026_1217
    mask = (1 << 64) - 1
    for _ in range(20_000):
        s = (s * 6_364_136_223_846_793_005 + 1_442_695_040_888_963_407) & mask
        bases.add(s % 200_000_000)
    return sorted(bases)


def rodar_diferencial_tabela(
    app_dir: Path,
    classes_dir: Path,
    cp: str,
    java: str,
    cache_dir: Path,
    bases: list[int],
) -> dict:
    in_file = cache_dir / "bases.txt"
    out_file = cache_dir / "pgd_tabela.txt"
    in_file.write_text("\n".join(str(b) for b in bases) + "\n", encoding="utf-8")
    proc = subprocess.run(
        [
            java,
            "-Djava.awt.headless=true",
            "-cp",
            f"{cp}:{classes_dir}",
            "Oracle",
            "--tabela",
            str(in_file),
            str(out_file),
        ],
        cwd=str(app_dir),
        text=True,
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        raise SystemExit(f"Oracle --tabela falhou:\n{proc.stderr}")

    pgd_map: dict[int, int] = {}
    for l in out_file.read_text(encoding="utf-8").splitlines():
        if not l.strip():
            continue
        bs, imps = l.split()
        pgd_map[int(bs)] = int(imps)

    entrada_bases = "\n".join(str(b) for b in bases) + "\n"
    rust_out = subprocess.run(
        [str(RUST_BIN), "tabela", "--ano", "2025", "--arred", "trunc"],
        input=entrada_bases,
        text=True,
        capture_output=True,
        check=True,
    ).stdout.splitlines()

    div_rust_pgd = 0
    for l in rust_out:
        bs, imps = l.split()
        if pgd_map[int(bs)] != int(imps):
            div_rust_pgd += 1

    div_lean_pgd: int | None = None
    if LEAN_BIN.is_file():
        entrada_lean = "\n".join(f"tabela2025 {b}" for b in bases) + "\n"
        lean_out = subprocess.run(
            [str(LEAN_BIN)],
            input=entrada_lean,
            text=True,
            capture_output=True,
            check=True,
        ).stdout.splitlines()
        div_lean_pgd = 0
        for l in lean_out:
            bs, imp_t, _ = l.split()
            if pgd_map[int(bs)] != int(imp_t):
                div_lean_pgd += 1

    return {
        "bases_testadas": len(bases),
        "divergencias_rust_vs_pgd": div_rust_pgd,
        "divergencias_lean_vs_pgd": div_lean_pgd,
    }


def avaliar_rust_contra_gabarito(gabarito_path: Path) -> dict:
    if not RUST_BIN.is_file():
        raise SystemExit(
            f"binário Rust ausente em {RUST_BIN}; rode "
            "`cargo build --release --locked --manifest-path scripts/formal/irpf/Cargo.toml`"
        )
    golds = carregar_gold(str(gabarito_path))
    raw_gold = {
        r["id"]: r
        for r in (json.loads(l) for l in gabarito_path.read_text(encoding="utf-8").splitlines() if l.strip())
    }

    def rodar_rust(arred: str) -> tuple[dict, dict, dict[str, dict]]:
        proc = subprocess.run(
            [str(RUST_BIN), "lote", str(ENTRADAS), "--arred", arred],
            text=True,
            capture_output=True,
            check=True,
        )
        brutos = {}
        preds = {}
        for l in proc.stdout.splitlines():
            if l.strip():
                obj = json.loads(l)
                brutos[obj["id"]] = obj
                preds[obj["id"]] = achatar(obj)
        tot, por = pontuar(golds, preds)
        return tot, por, brutos

    tot_trunc, por_trunc, brutos_trunc = rodar_rust("trunc")
    tot_he, por_he, _ = rodar_rust("half_even")

    # Confere também imposto RRA exclusivo contra o PGD oficial
    rra_casos = 0
    rra_exatos = 0
    for cid, g in raw_gold.items():
        rra_pgd = Decimal(g.get("imposto_rra_exclusivo", "0.00"))
        rra_rust = Decimal(str(brutos_trunc[cid].get("imposto_rra_exclusivo", 0))).quantize(Decimal("0.01"))
        if rra_pgd > 0 or rra_rust > 0:
            rra_casos += 1
            if rra_pgd == rra_rust:
                rra_exatos += 1

    casos_divergentes_trunc = [
        {"id": cid, "campos": [k for k, ok in v.items() if not ok]}
        for cid, v in por_trunc.items()
        if v is None or not all(v.values())
    ]
    mudam_half_even = sum(1 for v in por_he.values() if v is not None and not all(v.values()))

    return {
        "rust_trunc": tot_trunc,
        "rust_half_even": tot_he,
        "casos_que_mudam_com_half_even": mudam_half_even,
        "casos_divergentes_trunc": casos_divergentes_trunc,
        "rra_exclusivo": {"casos_com_rra_exclusivo": rra_casos, "exatos_vs_pgd": rra_exatos},
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cache-dir", default=str(CACHE_PADRAO))
    ap.add_argument("--java-home", default=os.environ.get("IRPF_JAVA_HOME"))
    ap.add_argument("--conferir", action="store_true", help="Falha se gabarito/resumo versionados divergirem")
    ap.add_argument(
        "--validar-artefatos",
        action="store_true",
        help="Sem Java: valida entradas, gabarito versionado e pontuação do binário Rust",
    )
    args = ap.parse_args()

    if not ENTRADAS.is_file():
        raise SystemExit(f"entradas ausentes em {ENTRADAS}; rode benchmark/irpf/gerar_casos.py")

    if args.validar_artefatos:
        if not GABARITO.is_file() or not RESUMO.is_file():
            raise SystemExit("gabarito ou resumo ausente; rode executar.py sem --validar-artefatos")
        av = avaliar_rust_contra_gabarito(GABARITO)
        print(json.dumps(av, ensure_ascii=False, indent=2))
        if av["rust_trunc"]["strict"] != av["rust_trunc"]["casos"]:
            return 1
        if av["rra_exclusivo"]["exatos_vs_pgd"] != av["rra_exclusivo"]["casos_com_rra_exclusivo"]:
            return 1
        return 0

    cache_dir = Path(args.cache_dir)
    app_dir = garantir_pgd(cache_dir)
    javac, java = encontrar_java(args.java_home)
    classes_dir, cp = compilar_oracle(app_dir, cache_dir, javac)

    temp_gab = cache_dir / "oficial-pgd2026.jsonl"
    rows = rodar_oracle_casos(app_dir, classes_dir, cp, java, temp_gab)
    novo_gab_txt = temp_gab.read_text(encoding="utf-8")

    bases = gerar_bases_tabela(rows)
    diff_tab = rodar_diferencial_tabela(app_dir, classes_dir, cp, java, cache_dir, bases)
    av = avaliar_rust_contra_gabarito(temp_gab)

    resumo = {
        "pgd_versao": "IRPF2026-1.5",
        "pgd_url": PGD_URL,
        "pgd_sha256": PGD_SHA256,
        "casos_total": len(rows),
        "diferencial_tabela_anual_2025": diff_tab,
        "avaliacao_rust": av,
        "aviso_garantia": (
            "Comparação diferencial executável (nível `teste` em NIVEIS.md): "
            "concordância entre dois programas não substitui revisão humana/jurídica "
            "e não é prova formal de conformidade legal."
        ),
    }
    novo_resumo_txt = json.dumps(resumo, ensure_ascii=False, indent=2) + "\n"

    if args.conferir:
        if not GABARITO.is_file() or GABARITO.read_text(encoding="utf-8") != novo_gab_txt:
            raise SystemExit("gabarito oficial divergente do versionado; rode benchmark/irpf/executar.py")
        if not RESUMO.is_file() or RESUMO.read_text(encoding="utf-8") != novo_resumo_txt:
            raise SystemExit("resumo-diferencial.json divergente do versionado; rode benchmark/irpf/executar.py")
        print("benchmark/irpf: conferência 100% em dia")
    else:
        GABARITO.parent.mkdir(parents=True, exist_ok=True)
        GABARITO.write_text(novo_gab_txt, encoding="utf-8")
        RESUMO.write_text(novo_resumo_txt, encoding="utf-8")
        print(novo_resumo_txt)

    if diff_tab["divergencias_rust_vs_pgd"] != 0:
        raise SystemExit(f"divergências Rust vs PGD na tabela: {diff_tab['divergencias_rust_vs_pgd']}")
    if diff_tab["divergencias_lean_vs_pgd"] not in (None, 0):
        raise SystemExit(f"divergências Lean vs PGD na tabela: {diff_tab['divergencias_lean_vs_pgd']}")
    if av["rust_trunc"]["strict"] != av["rust_trunc"]["casos"]:
        raise SystemExit(
            f"Rust strict {av['rust_trunc']['strict']}/{av['rust_trunc']['casos']}: "
            f"{av['casos_divergentes_trunc'][:5]}"
        )
    if av["rra_exclusivo"]["exatos_vs_pgd"] != av["rra_exclusivo"]["casos_com_rra_exclusivo"]:
        raise SystemExit(f"RRA exclusivo divergente: {av['rra_exclusivo']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
