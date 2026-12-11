#!/usr/bin/env python3
"""Demo reprodutível do verificador de Projetos de Lei (`formal lint-pl`).

AVISO: O Projeto de Lei usado nesta demonstração é 100% SINTÉTICO e FICTÍCIO,
construído apenas para fins didáticos sobre normas reais do acervo federal
(Lei nº 14.133/2021, LC nº 123/2006 e Lei nº 13.709/2018). Nenhum PL real
em tramitação é utilizado ou diagnosticado aqui.

Uso:
  python3 scripts/formal/demo_lint_pl.py
  python3 scripts/formal/demo_lint_pl.py --conferir
  python3 scripts/formal/demo_lint_pl.py --workdir "${TMPDIR:-$HOME/.cache/ci-tmp}/minha-demo"
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

RAIZ_PADRAO = Path(__file__).resolve().parents[2]
DATA_BASE_PADRAO = "2025-12-01"
ARQUIVO_PL_NOME = "pl-ficticio-demo.txt"

NORMAS_REVERSAS = (
    "br-federal-lei-2021-04-01-14133.md",
    "br-federal-lei-complementar-2006-12-14-123.md",
    "br-federal-lei-2018-08-14-13709.md",
    "br-federal-decreto-2022-10-27-11246.md",
    "br-federal-decreto-2024-01-09-11878.md",
    "br-federal-decreto-2019-10-09-10046.md",
)

PL_FICTICIO = """PROJETO DE LEI FICTÍCIO Nº 0000, DE 2026
(EXEMPLO SINTÉTICO DIDÁTICO — NÃO É PROPOSIÇÃO REAL)

Altera a Lei nº 14.133, de 1º de abril de 2021, a Lei Complementar nº 123, de 14 de dezembro de 2006, e a Lei nº 13.709, de 14 de agosto de 2018, para demonstração do verificador formal lint-pl.

Art. 1º A Lei nº 14.133, de 1º de abril de 2021, passa a vigorar acrescida do art. 75:

“Art. 75. Regra fictícia inserida em número já ocupado na lei vigente.”

Art. 2º A Lei nº 14.133, de 1º de abril de 2021, passa a vigorar com a seguinte redação:

“Art. 999. Alteração dirigida a dispositivo inexistente na norma vigente.”

Art. 3º A Lei nº 14.133, de 1º de abril de 2021, passa a vigorar acrescida do art. 102-A:

“Art. 102-A. Para contratos com valor superior a R$ 50.000,00 (cinquenta mil reais) e igual ou inferior a R$ 20.000,00 (vinte mil reais), aplica-se o disposto no art. 888 desta Lei e no art. 999 da Lei Complementar nº 123, de 14 de dezembro de 2006, com multa de R$ 10.000,00 (vinte mil reais).”

Art. 4º A Lei Complementar nº 123, de 14 de dezembro de 2006, passa a vigorar com a seguinte redação:

“Art. 42. Nas licitações públicas, aplica-se o disposto nesta Lei Complementar.”

Art. 5º Fica revogado o art. 79 da Lei nº 14.133, de 1º de abril de 2021.

Art. 6º Fica revogado o art. 23 da Lei nº 13.709, de 14 de agosto de 2018.

Art. 7º Revogam-se as disposições em contrário.
"""

ESPERADO = [
    {
        "ordem": 1,
        "artigo_pl": "1",
        "operacao": "acrescimo",
        "alvo_norma": "br-federal-lei-2021-04-01-14133",
        "dispositivo": "art:75",
        "status": "erro",
        "codigos": [
            "pl-acrescimo-colisao",
            "pl-tecnica-lc95",
            "pl-tecnica-lc95",
            "pl-tecnica-lc95",
        ],
    },
    {
        "ordem": 2,
        "artigo_pl": "2",
        "operacao": "nova-redacao",
        "alvo_norma": "br-federal-lei-2021-04-01-14133",
        "dispositivo": "art:999",
        "status": "erro",
        "codigos": ["pl-alvo-inexistente"],
    },
    {
        "ordem": 3,
        "artigo_pl": "3",
        "operacao": "acrescimo",
        "alvo_norma": "br-federal-lei-2021-04-01-14133",
        "dispositivo": "art:102-A",
        "status": "erro",
        "codigos": [
            "pl-remissao-interna-quebrada",
            "pl-remissao-externa-quebrada",
            "pl-extenso-divergente",
            "pl-condicao-ou-faixa-invalida",
        ],
    },
    {
        "ordem": 4,
        "artigo_pl": "4",
        "operacao": "nova-redacao",
        "alvo_norma": "br-federal-lei-complementar-2006-12-14-123",
        "dispositivo": "art:42",
        "status": "ok",
        "codigos": [],
    },
    {
        "ordem": 5,
        "artigo_pl": "5",
        "operacao": "revogacao",
        "alvo_norma": "br-federal-lei-2021-04-01-14133",
        "dispositivo": "art:79",
        "status": "erro",
        "codigos": ["pl-remissao-externa-quebrada"],
    },
    {
        "ordem": 6,
        "artigo_pl": "6",
        "operacao": "revogacao",
        "alvo_norma": "br-federal-lei-2018-08-14-13709",
        "dispositivo": "art:23",
        "status": "erro",
        "codigos": ["pl-remissao-externa-quebrada"],
    },
]


def encontrar_binario(raiz: Path, informado: str | None) -> Path:
    if informado:
        p = Path(informado).expanduser().resolve()
        if not p.is_file():
            raise SystemExit(f"erro: binário não encontrado: {p}")
        return p
    candidatos = [
        raiz / "scripts/formal/target/release/formal",
        raiz / "scripts/formal/target/debug/formal",
    ]
    for c in candidatos:
        if c.is_file():
            return c
    no_path = shutil.which("formal")
    if no_path:
        return Path(no_path)
    raise SystemExit(
        "erro: binário `formal` não encontrado em scripts/formal/target/{release,debug}/formal.\n"
        "Compile antes com:\n"
        "  cargo build --release --locked --manifest-path scripts/formal/Cargo.toml"
    )


def workdir_padrao() -> Path:
    base = os.environ.get("TMPDIR")
    raiz_tmp = Path(base) if base else Path.home() / ".cache/ci-tmp"
    return raiz_tmp / "leis-formal-demo-lint-pl"


def preparar_indice_reverso(formal: Path, raiz: Path, workdir: Path) -> Path:
    mini_fed = workdir / "mini-acervo/federal"
    mini_fed.mkdir(parents=True, exist_ok=True)
    for nome in NORMAS_REVERSAS:
        origem = raiz / "federal" / nome
        if not origem.is_file():
            raise SystemExit(f"erro: norma necessária para o índice reverso ausente: {origem}")
        destino = mini_fed / nome
        if destino.exists() or destino.is_symlink():
            destino.unlink()
        destino.symlink_to(origem)

    fake_home = workdir / "home"
    fake_home.mkdir(parents=True, exist_ok=True)
    scan_cwd = workdir / "scan-cwd"
    scan_cwd.mkdir(parents=True, exist_ok=True)
    scan_out = workdir / "mini-scan.jsonl"
    env = os.environ.copy()
    env["HOME"] = str(fake_home)
    proc = subprocess.run(
        [str(formal), str(scan_out), str(mini_fed)],
        cwd=scan_cwd,
        env=env,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise SystemExit(f"erro ao gerar índice reverso mínimo (exit {proc.returncode}): {proc.stderr.strip()}")
    reverso = fake_home / ".cache/ci-tmp/leis-formal/remissoes-reversas.jsonl"
    if not reverso.is_file():
        raise SystemExit(f"erro: índice reverso não gerado em {reverso}")
    return reverso


def executar_demo(
    formal: Path,
    raiz: Path,
    workdir: Path,
    em: str = DATA_BASE_PADRAO,
) -> tuple[Path, Path, Path]:
    workdir = workdir.resolve()
    workdir.mkdir(parents=True, exist_ok=True)
    pl_path = workdir / ARQUIVO_PL_NOME
    pl_path.write_text(PL_FICTICIO, encoding="utf-8")

    reverso = preparar_indice_reverso(formal, raiz, workdir)
    grafo_dir = workdir / "grafo"
    md_out = workdir / "relatorio.md"
    jsonl_out = workdir / "relatorio.jsonl"

    proc = subprocess.run(
        [
            str(formal),
            "lint-pl",
            ARQUIVO_PL_NOME,
            "--em",
            em,
            "--raiz",
            str(raiz),
            "--grafo",
            str(grafo_dir),
            "--indice-reverso",
            str(reverso),
            "--md",
            str(md_out),
            "--jsonl",
            str(jsonl_out),
        ],
        cwd=workdir,
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise SystemExit(f"erro ao rodar formal lint-pl (exit {proc.returncode}): {proc.stderr.strip()}")
    return pl_path, md_out, jsonl_out


def validar_resultados(md_texto: str, jsonl_texto: str) -> list[str]:
    falhas: list[str] = []
    linhas = [json.loads(l) for l in jsonl_texto.splitlines() if l.strip()]
    if len(linhas) != len(ESPERADO):
        falhas.append(f"esperadas {len(ESPERADO)} linhas JSONL, obtidas {len(linhas)}")
        return falhas

    for obtido, esp in zip(linhas, ESPERADO):
        for campo in ("ordem", "artigo_pl", "operacao", "alvo_norma", "dispositivo", "status"):
            if obtido.get(campo) != esp[campo]:
                falhas.append(
                    f"ordem {esp['ordem']} campo {campo}: esperado {esp[campo]!r}, obtido {obtido.get(campo)!r}"
                )
        codigos = [a["codigo"] for a in obtido.get("achados", [])]
        if codigos != esp["codigos"]:
            falhas.append(
                f"ordem {esp['ordem']} achados: esperado {esp['codigos']!r}, obtido {codigos!r}"
            )

    if "(vigencia_certificada: false)" not in md_texto:
        falhas.append("relatório Markdown não declara `vigencia_certificada: false`")
    if "br-federal-decreto-2024-01-09-11878" not in md_texto:
        falhas.append("relatório Markdown não cita impacto reverso em Decreto 11.878/2024")
    if "br-federal-decreto-2019-10-09-10046" not in md_texto:
        falhas.append("relatório Markdown não cita impacto reverso em Decreto 10.046/2019")
    return falhas


def conferir(formal: Path, raiz: Path, workdir: Path | None, em: str) -> int:
    if workdir is None:
        base_tmp = Path(os.environ.get("TMPDIR") or (Path.home() / ".cache/ci-tmp"))
        base_tmp.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="demo-lint-pl-check-", dir=base_tmp) as td:
            return _conferir_em(formal, raiz, Path(td).resolve(), em)
    return _conferir_em(formal, raiz, workdir.resolve(), em)


def _conferir_em(formal: Path, raiz: Path, workdir: Path, em: str) -> int:
    dir_a = workdir / "exec-a"
    dir_b = workdir / "exec-b"
    _, md_a1, jsonl_a1 = executar_demo(formal, raiz, dir_a, em=em)
    _, md_a2, jsonl_a2 = executar_demo(formal, raiz, dir_a, em=em)
    _, md_b, jsonl_b = executar_demo(formal, raiz, dir_b, em=em)

    falhas: list[str] = []
    if jsonl_a1.read_bytes() != jsonl_a2.read_bytes():
        falhas.append("JSONL divergiu entre cache frio e cache aquecido")
    if md_a1.read_bytes() != md_a2.read_bytes():
        falhas.append("Markdown divergiu entre cache frio e cache aquecido")
    if jsonl_a1.read_bytes() != jsonl_b.read_bytes():
        falhas.append("JSONL divergiu entre diretórios distintos")
    if md_a1.read_bytes() != md_b.read_bytes():
        falhas.append("Markdown divergiu entre diretórios distintos")

    falhas.extend(validar_resultados(md_b.read_text(encoding="utf-8"), jsonl_b.read_text(encoding="utf-8")))
    if falhas:
        for f in falhas:
            print(f"FALHA: {f}", file=sys.stderr)
        return 1
    print("ok: demo lint-pl determinística (cache frio/aquecido) e todos os achados esperados conferem")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Demo reprodutível do `formal lint-pl` com PL fictício.")
    p.add_argument("--raiz", type=Path, default=RAIZ_PADRAO, help="Raiz do repositório de leis")
    p.add_argument("--binario", default=None, help="Caminho do binário `formal`")
    p.add_argument("--workdir", type=Path, default=None, help="Diretório para cache mínimo e saídas")
    p.add_argument("--em", default=DATA_BASE_PADRAO, help="Data-base de vigência (AAAA-MM-DD)")
    p.add_argument("--formato", choices=("md", "jsonl", "resumo"), default="md", help="Saída impressa no stdout")
    p.add_argument("--conferir", action="store_true", help="Valida determinismo e achados esperados")
    args = p.parse_args(argv)

    raiz = args.raiz.resolve()
    formal = encontrar_binario(raiz, args.binario)

    if args.conferir:
        workdir_conf = args.workdir.resolve() if args.workdir is not None else None
        return conferir(formal, raiz, workdir_conf, args.em)

    workdir = (args.workdir or workdir_padrao()).resolve()
    pl_path, md_out, jsonl_out = executar_demo(formal, raiz, workdir, em=args.em)
    if args.formato == "md":
        print(md_out.read_text(encoding="utf-8"), end="")
    elif args.formato == "jsonl":
        print(jsonl_out.read_text(encoding="utf-8"), end="")
    else:
        linhas = [json.loads(l) for l in jsonl_out.read_text(encoding="utf-8").splitlines() if l.strip()]
        total_achados = sum(len(x["achados"]) for x in linhas)
        print(f"PL fictício: {pl_path}")
        print(f"Relatório Markdown: {md_out}")
        print(f"Relatório JSONL: {jsonl_out}")
        print(f"Instruções: {len(linhas)} | Achados: {total_achados}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
