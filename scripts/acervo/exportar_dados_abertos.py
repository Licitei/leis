#!/usr/bin/env python3
"""Exporta o acervo para dados abertos em SQLite e Parquet de forma determinística.

Entradas:
- `results/normas.jsonl.gz` (metadados das normas, gerados por `scripts/acervo/indice.py`);
- JSONL/JSONL.GZ de dispositivos (opcional, gerado pelo binário Rust `dispositivos`);
- `scripts/formal/avaliacao/verificados.jsonl` (erros confirmados do conjunto dourado);
- `results/status-normas.json` (opcional, situação oficial das normas federais).

Saídas no diretório indicado por `--saida-dir`:
- `leis.sqlite`: banco SQLite normalizado e indexado (`normas`, `dispositivos`,
  `erros_confirmados`, `metadados`);
- `normas.parquet`, `dispositivos.parquet`, `erros_confirmados.parquet` (quando um
  backend Parquet — `pyarrow` ou `duckdb` — estiver disponível).

Uso:
    exportar_dados_abertos.py --saida-dir ~/.cache/ci-tmp/leis-dados-abertos
    exportar_dados_abertos.py --dispositivos dispositivos.jsonl --saida-dir out/
    exportar_dados_abertos.py --formato sqlite --saida-dir out/
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import importlib
import json
import os
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path
from typing import Any, Iterator

RAIZ = Path(__file__).resolve().parents[2]
PADRAO_NORMAS = RAIZ / "results" / "normas.jsonl.gz"
PADRAO_VERIFICADOS = RAIZ / "scripts" / "formal" / "avaliacao" / "verificados.jsonl"
PADRAO_STATUS = RAIZ / "results" / "status-normas.json"
PADRAO_SAIDA = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "ci-tmp" / "leis-dados-abertos"

METODOS_SMT = frozenset({
    "condicao-impossivel",
    "faixas-lacuna",
    "faixas-sobreposicao",
    "faixas-lacuna-fronteira",
    "faixas-sobreposicao-fronteira",
})

SCHEMA_VERSAO = "1"
LOTE_PADRAO = 50_000

COLUNAS_NORMAS = (
    "id", "caminho", "esfera", "uf", "ibge", "tipo", "numero", "data",
    "titulo", "urn", "urn_origem", "fonte_url", "situacao", "sha256", "bytes",
)

COLUNAS_DISPOSITIVOS = (
    "id", "norma_id", "norma_caminho", "esfera", "caminho", "tipo",
    "segmento", "rotulo_segmento", "ordem", "linha", "revogado", "vetado",
)

COLUNAS_ERROS = (
    "ref", "tipo", "esfera", "norma_id", "norma_arquivo", "norma_titulo",
    "caminho", "trecho", "contexto", "evidencia", "fonte_url",
    "introduzido_por", "corrigido_depois", "origem", "metodo", "status_norma", "nota",
)


def abrir_texto(caminho: Path):
    if caminho.suffix == ".gz":
        return gzip.open(caminho, "rt", encoding="utf-8")
    return caminho.open("r", encoding="utf-8")


def iterar_jsonl(caminho: Path) -> Iterator[dict[str, Any]]:
    with abrir_texto(caminho) as f:
        for num, linha in enumerate(f, 1):
            linha = linha.strip()
            if not linha:
                continue
            try:
                yield json.loads(linha)
            except json.JSONDecodeError as exc:
                raise SystemExit(f"{caminho}:{num}: JSON inválido: {exc}") from exc


def sha256_arquivo(caminho: Path) -> str:
    h = hashlib.sha256()
    with caminho.open("rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def limpar_texto(v: Any) -> str | None:
    if v is None:
        return None
    s = str(v).strip()
    return s if s else None


def carregar_normas(caminho: Path) -> list[dict[str, Any]]:
    if not caminho.is_file():
        raise SystemExit(f"arquivo de normas inexistente: {caminho}")
    regs: list[dict[str, Any]] = []
    for r in iterar_jsonl(caminho):
        regs.append({
            "id": str(r["id"]),
            "caminho": str(r["caminho"]),
            "esfera": str(r["esfera"]),
            "uf": r.get("uf"),
            "ibge": r.get("ibge"),
            "tipo": r.get("tipo"),
            "numero": r.get("numero"),
            "data": r.get("data"),
            "titulo": r.get("titulo"),
            "urn": r.get("urn"),
            "urn_origem": r.get("urn_origem"),
            "fonte_url": r.get("fonte_url"),
            "situacao": r.get("situacao"),
            "sha256": str(r["sha256"]),
            "bytes": int(r["bytes"]),
        })
    regs.sort(key=lambda r: r["id"])
    return regs


def carregar_status(caminho: Path | None) -> dict[str, str]:
    if caminho is None or not caminho.is_file():
        return {}
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    normas = dados.get("normas", {})
    return {k: str(v.get("situacao") or "nao-informada") for k, v in normas.items()}


def carregar_erros_confirmados(
    caminho: Path,
    caminho_para_id: dict[str, str],
    status: dict[str, str],
) -> list[dict[str, Any]]:
    if not caminho.is_file():
        raise SystemExit(f"arquivo de verificados inexistente: {caminho}")
    regs: list[dict[str, Any]] = []
    for r in iterar_jsonl(caminho):
        if r.get("veredito") != "confirmado":
            continue
        tipo = str(r["tipo"])
        norma_arquivo = str(r["norma_arquivo"])
        metodo = "SMT" if tipo in METODOS_SMT else "regex"
        regs.append({
            "ref": f"{tipo}:{r['id']}",
            "tipo": tipo,
            "esfera": str(r["esfera"]),
            "norma_id": caminho_para_id.get(norma_arquivo),
            "norma_arquivo": norma_arquivo,
            "norma_titulo": limpar_texto(r.get("norma_titulo")),
            "caminho": limpar_texto(r.get("caminho")),
            "trecho": str(r["trecho"]),
            "contexto": limpar_texto(r.get("contexto")),
            "evidencia": str(r.get("evidencia") or ""),
            "fonte_url": str(r.get("fonte_url") or ""),
            "introduzido_por": limpar_texto(r.get("introduzido_por")),
            "corrigido_depois": limpar_texto(r.get("corrigido_depois")),
            "origem": limpar_texto(r.get("origem")),
            "metodo": metodo,
            "status_norma": status.get(norma_arquivo, "nao-informada"),
            "nota": limpar_texto(r.get("nota")),
        })
    regs.sort(key=lambda r: r["ref"])
    return regs


def iterar_lotes_dispositivos(caminho: Path | None, lote: int) -> Iterator[list[dict[str, Any]]]:
    if caminho is None:
        return
    if not caminho.is_file():
        raise SystemExit(f"arquivo de dispositivos inexistente: {caminho}")
    buf: list[dict[str, Any]] = []
    for r in iterar_jsonl(caminho):
        buf.append({
            "id": str(r["id"]),
            "norma_id": str(r["norma_id"]),
            "norma_caminho": str(r["norma_caminho"]),
            "esfera": str(r["esfera"]),
            "caminho": str(r["caminho"]),
            "tipo": str(r["tipo"]),
            "segmento": int(r["segmento"]),
            "rotulo_segmento": r.get("rotulo_segmento"),
            "ordem": int(r["ordem"]),
            "linha": int(r["linha"]),
            "revogado": bool(r["revogado"]),
            "vetado": bool(r["vetado"]),
        })
        if len(buf) >= lote:
            yield buf
            buf = []
    if buf:
        yield buf


def contar_dispositivos(caminho: Path | None) -> int:
    if caminho is None:
        return 0
    if not caminho.is_file():
        raise SystemExit(f"arquivo de dispositivos inexistente: {caminho}")
    total = 0
    with abrir_texto(caminho) as f:
        for linha in f:
            if linha.strip():
                total += 1
    return total


def montar_metadados(
    normas_path: Path,
    dispositivos_path: Path | None,
    verificados_path: Path,
    status_path: Path | None,
    n_normas: int,
    n_dispositivos: int,
    n_erros: int,
) -> list[tuple[str, str]]:
    itens = [
        ("dispositivos_incluidos", "true" if dispositivos_path is not None else "false"),
        ("dispositivos_sha256", sha256_arquivo(dispositivos_path) if dispositivos_path is not None else ""),
        ("dispositivos_total", str(n_dispositivos)),
        ("erros_confirmados_total", str(n_erros)),
        ("normas_sha256", sha256_arquivo(normas_path)),
        ("normas_total", str(n_normas)),
        ("nota_erros", "Em erros_confirmados, apenas metodo='SMT' (condicao-impossivel e faixas-*) possui certificado cvc5 sobre a fórmula emitida; metodo='regex' apoia-se em regex/parser, testes e conferência manual na fonte oficial."),
        ("nota_estrutura", "Dispositivos extraídos pelo parser heurístico (scripts/formal/src/estrutura.rs); não constitui prova formal."),
        ("schema_versao", SCHEMA_VERSAO),
        ("status_normas_sha256", sha256_arquivo(status_path) if status_path is not None and status_path.is_file() else ""),
        ("verificados_sha256", sha256_arquivo(verificados_path)),
    ]
    itens.sort(key=lambda kv: kv[0])
    return itens


SQLITE_DDL = """
PRAGMA page_size = 4096;
PRAGMA journal_mode = DELETE;
PRAGMA synchronous = OFF;
PRAGMA foreign_keys = ON;

CREATE TABLE normas (
    id TEXT PRIMARY KEY,
    caminho TEXT NOT NULL UNIQUE,
    esfera TEXT NOT NULL,
    uf TEXT,
    ibge TEXT,
    tipo TEXT,
    numero TEXT,
    data TEXT,
    titulo TEXT,
    urn TEXT,
    urn_origem TEXT,
    fonte_url TEXT,
    situacao TEXT,
    sha256 TEXT NOT NULL,
    bytes INTEGER NOT NULL
);

CREATE TABLE dispositivos (
    id TEXT PRIMARY KEY,
    norma_id TEXT NOT NULL REFERENCES normas(id),
    norma_caminho TEXT NOT NULL,
    esfera TEXT NOT NULL,
    caminho TEXT NOT NULL,
    tipo TEXT NOT NULL,
    segmento INTEGER NOT NULL,
    rotulo_segmento TEXT,
    ordem INTEGER NOT NULL,
    linha INTEGER NOT NULL,
    revogado INTEGER NOT NULL CHECK (revogado IN (0, 1)),
    vetado INTEGER NOT NULL CHECK (vetado IN (0, 1))
);

CREATE TABLE erros_confirmados (
    ref TEXT PRIMARY KEY,
    tipo TEXT NOT NULL,
    esfera TEXT NOT NULL,
    norma_id TEXT REFERENCES normas(id),
    norma_arquivo TEXT NOT NULL,
    norma_titulo TEXT,
    caminho TEXT,
    trecho TEXT NOT NULL,
    contexto TEXT,
    evidencia TEXT NOT NULL,
    fonte_url TEXT NOT NULL,
    introduzido_por TEXT,
    corrigido_depois TEXT,
    origem TEXT,
    metodo TEXT NOT NULL,
    status_norma TEXT NOT NULL,
    nota TEXT
);

CREATE TABLE metadados (
    chave TEXT PRIMARY KEY,
    valor TEXT NOT NULL
);
"""

SQLITE_INDEXES = """
CREATE INDEX idx_normas_esfera ON normas(esfera);
CREATE INDEX idx_normas_uf ON normas(uf);
CREATE INDEX idx_normas_ibge ON normas(ibge);
CREATE INDEX idx_normas_tipo_numero_data ON normas(tipo, numero, data);
CREATE INDEX idx_normas_data ON normas(data);
CREATE INDEX idx_normas_urn ON normas(urn);

CREATE INDEX idx_dispositivos_norma_id ON dispositivos(norma_id);
CREATE INDEX idx_dispositivos_esfera ON dispositivos(esfera);
CREATE INDEX idx_dispositivos_tipo ON dispositivos(tipo);
CREATE INDEX idx_dispositivos_norma_caminho ON dispositivos(norma_id, segmento, caminho);

CREATE INDEX idx_erros_tipo ON erros_confirmados(tipo);
CREATE INDEX idx_erros_esfera ON erros_confirmados(esfera);
CREATE INDEX idx_erros_norma_id ON erros_confirmados(norma_id);
CREATE INDEX idx_erros_metodo ON erros_confirmados(metodo);
"""


def exportar_sqlite(
    destino: Path,
    normas: list[dict[str, Any]],
    dispositivos_path: Path | None,
    erros: list[dict[str, Any]],
    metadados: list[tuple[str, str]],
    lote: int,
) -> int:
    destino.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_nome = tempfile.mkstemp(prefix=".leis-", suffix=".sqlite.tmp", dir=str(destino.parent))
    os.close(fd)
    tmp = Path(tmp_nome)
    total_disp = 0
    try:
        con = sqlite3.connect(str(tmp))
        try:
            con.executescript(SQLITE_DDL)
            con.execute("BEGIN")
            con.executemany(
                f"INSERT INTO normas ({', '.join(COLUNAS_NORMAS)}) VALUES ({', '.join('?' for _ in COLUNAS_NORMAS)})",
                (tuple(r[c] for c in COLUNAS_NORMAS) for r in normas),
            )
            for bloco in iterar_lotes_dispositivos(dispositivos_path, lote):
                total_disp += len(bloco)
                con.executemany(
                    f"INSERT INTO dispositivos ({', '.join(COLUNAS_DISPOSITIVOS)}) VALUES ({', '.join('?' for _ in COLUNAS_DISPOSITIVOS)})",
                    (
                        (
                            r["id"], r["norma_id"], r["norma_caminho"], r["esfera"],
                            r["caminho"], r["tipo"], r["segmento"], r["rotulo_segmento"],
                            r["ordem"], r["linha"], int(r["revogado"]), int(r["vetado"]),
                        )
                        for r in bloco
                    ),
                )
            con.executemany(
                f"INSERT INTO erros_confirmados ({', '.join(COLUNAS_ERROS)}) VALUES ({', '.join('?' for _ in COLUNAS_ERROS)})",
                (tuple(r[c] for c in COLUNAS_ERROS) for r in erros),
            )
            con.executemany(
                "INSERT INTO metadados (chave, valor) VALUES (?, ?)",
                metadados,
            )
            con.executescript(SQLITE_INDEXES)
            con.commit()
        finally:
            con.close()
        os.replace(tmp, destino)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise
    return total_disp


def detectar_backend_parquet(preferido: str) -> str | None:
    if preferido == "nenhum":
        return None
    candidatos = [preferido] if preferido in ("pyarrow", "duckdb") else ["pyarrow", "duckdb"]
    for mod in candidatos:
        try:
            if mod == "pyarrow":
                importlib.import_module("pyarrow.parquet")
            else:
                importlib.import_module("duckdb")
            return mod
        except ImportError:
            continue
    return None


def _gravar_parquet_pyarrow(
    saida_dir: Path,
    normas: list[dict[str, Any]],
    dispositivos_path: Path | None,
    erros: list[dict[str, Any]],
    lote: int,
) -> dict[str, Path]:
    import pyarrow as pa
    import pyarrow.parquet as pq

    schema_normas = pa.schema([
        ("id", pa.string()),
        ("caminho", pa.string()),
        ("esfera", pa.string()),
        ("uf", pa.string()),
        ("ibge", pa.string()),
        ("tipo", pa.string()),
        ("numero", pa.string()),
        ("data", pa.string()),
        ("titulo", pa.string()),
        ("urn", pa.string()),
        ("urn_origem", pa.string()),
        ("fonte_url", pa.string()),
        ("situacao", pa.string()),
        ("sha256", pa.string()),
        ("bytes", pa.int64()),
    ])
    schema_disp = pa.schema([
        ("id", pa.string()),
        ("norma_id", pa.string()),
        ("norma_caminho", pa.string()),
        ("esfera", pa.string()),
        ("caminho", pa.string()),
        ("tipo", pa.string()),
        ("segmento", pa.int32()),
        ("rotulo_segmento", pa.string()),
        ("ordem", pa.int32()),
        ("linha", pa.int32()),
        ("revogado", pa.bool_()),
        ("vetado", pa.bool_()),
    ])
    schema_erros = pa.schema([(c, pa.string()) for c in COLUNAS_ERROS])

    saidas: dict[str, Path] = {}

    def escrever_tabela(nome: str, schema: Any, linhas: list[dict[str, Any]]) -> Path:
        destino = saida_dir / f"{nome}.parquet"
        tmp = saida_dir / f".{nome}.parquet.tmp"
        try:
            tabela = pa.Table.from_pylist(linhas, schema=schema)
            pq.write_table(tabela, tmp, compression="zstd")
            os.replace(tmp, destino)
        except Exception:
            tmp.unlink(missing_ok=True)
            raise
        return destino

    saidas["normas"] = escrever_tabela("normas", schema_normas, normas)
    saidas["erros_confirmados"] = escrever_tabela("erros_confirmados", schema_erros, erros)

    dest_disp = saida_dir / "dispositivos.parquet"
    tmp_disp = saida_dir / ".dispositivos.parquet.tmp"
    try:
        escreveu = False
        with pq.ParquetWriter(tmp_disp, schema_disp, compression="zstd") as writer:
            for bloco in iterar_lotes_dispositivos(dispositivos_path, lote):
                writer.write_table(pa.Table.from_pylist(bloco, schema=schema_disp))
                escreveu = True
            if not escreveu:
                writer.write_table(pa.Table.from_pylist([], schema=schema_disp))
        os.replace(tmp_disp, dest_disp)
    except Exception:
        tmp_disp.unlink(missing_ok=True)
        raise
    saidas["dispositivos"] = dest_disp
    return saidas


def _gravar_parquet_duckdb(
    saida_dir: Path,
    normas: list[dict[str, Any]],
    dispositivos_path: Path | None,
    erros: list[dict[str, Any]],
    lote: int,
) -> dict[str, Path]:
    import duckdb

    saidas: dict[str, Path] = {}
    db_tmp = saida_dir / ".exportar-parquet.duckdb.tmp"
    db_tmp.unlink(missing_ok=True)
    con = duckdb.connect(str(db_tmp))
    try:
        con.execute("SET threads = 1")
        con.execute("""
            CREATE TABLE normas (
                id VARCHAR, caminho VARCHAR, esfera VARCHAR, uf VARCHAR, ibge VARCHAR,
                tipo VARCHAR, numero VARCHAR, data VARCHAR, titulo VARCHAR,
                urn VARCHAR, urn_origem VARCHAR, fonte_url VARCHAR, situacao VARCHAR,
                sha256 VARCHAR, bytes BIGINT
            )
        """)
        if normas:
            con.executemany(
                f"INSERT INTO normas VALUES ({', '.join('?' for _ in COLUNAS_NORMAS)})",
                [tuple(r[c] for c in COLUNAS_NORMAS) for r in normas],
            )

        con.execute("""
            CREATE TABLE dispositivos (
                id VARCHAR, norma_id VARCHAR, norma_caminho VARCHAR, esfera VARCHAR,
                caminho VARCHAR, tipo VARCHAR, segmento INTEGER, rotulo_segmento VARCHAR,
                ordem INTEGER, linha INTEGER, revogado BOOLEAN, vetado BOOLEAN
            )
        """)
        for bloco in iterar_lotes_dispositivos(dispositivos_path, lote):
            con.executemany(
                f"INSERT INTO dispositivos VALUES ({', '.join('?' for _ in COLUNAS_DISPOSITIVOS)})",
                [tuple(r[c] for c in COLUNAS_DISPOSITIVOS) for r in bloco],
            )

        con.execute("""
            CREATE TABLE erros_confirmados (
                ref VARCHAR, tipo VARCHAR, esfera VARCHAR, norma_id VARCHAR,
                norma_arquivo VARCHAR, norma_titulo VARCHAR, caminho VARCHAR,
                trecho VARCHAR, contexto VARCHAR, evidencia VARCHAR, fonte_url VARCHAR,
                introduzido_por VARCHAR, corrigido_depois VARCHAR, origem VARCHAR,
                metodo VARCHAR, status_norma VARCHAR, nota VARCHAR
            )
        """)
        if erros:
            con.executemany(
                f"INSERT INTO erros_confirmados VALUES ({', '.join('?' for _ in COLUNAS_ERROS)})",
                [tuple(r[c] for c in COLUNAS_ERROS) for r in erros],
            )

        ordens = {
            "normas": "ORDER BY caminho, id",
            "dispositivos": "ORDER BY norma_caminho, ordem, id",
            "erros_confirmados": "ORDER BY ref",
        }
        for nome, order_by in ordens.items():
            destino = saida_dir / f"{nome}.parquet"
            tmp = saida_dir / f".{nome}.parquet.tmp"
            escaped = str(tmp).replace("'", "''")
            try:
                con.execute(
                    f"COPY (SELECT * FROM {nome} {order_by}) TO '{escaped}' "
                    "(FORMAT PARQUET, COMPRESSION ZSTD)"
                )
                os.replace(tmp, destino)
            except Exception:
                tmp.unlink(missing_ok=True)
                raise
            saidas[nome] = destino
    finally:
        con.close()
        db_tmp.unlink(missing_ok=True)
        Path(f"{db_tmp}.wal").unlink(missing_ok=True)
    return saidas


def exportar_parquet(
    saida_dir: Path,
    backend: str,
    normas: list[dict[str, Any]],
    dispositivos_path: Path | None,
    erros: list[dict[str, Any]],
    lote: int,
) -> dict[str, Path]:
    saida_dir.mkdir(parents=True, exist_ok=True)
    if backend == "pyarrow":
        return _gravar_parquet_pyarrow(saida_dir, normas, dispositivos_path, erros, lote)
    if backend == "duckdb":
        return _gravar_parquet_duckdb(saida_dir, normas, dispositivos_path, erros, lote)
    raise ValueError(f"backend Parquet desconhecido: {backend}")


def exportar(
    normas_path: Path,
    verificados_path: Path,
    saida_dir: Path,
    dispositivos_path: Path | None = None,
    status_path: Path | None = None,
    formato: str = "auto",
    backend_parquet: str = "auto",
    lote: int = LOTE_PADRAO,
) -> dict[str, Any]:
    normas = carregar_normas(normas_path)
    caminho_para_id = {r["caminho"]: r["id"] for r in normas}
    status = carregar_status(status_path)
    erros = carregar_erros_confirmados(verificados_path, caminho_para_id, status)
    n_dispositivos = contar_dispositivos(dispositivos_path)
    metadados = montar_metadados(
        normas_path, dispositivos_path, verificados_path, status_path,
        len(normas), n_dispositivos, len(erros),
    )

    quer_sqlite = formato in ("auto", "todos", "sqlite")
    quer_parquet = formato in ("auto", "todos", "parquet")
    backend = detectar_backend_parquet(backend_parquet) if quer_parquet else None

    if formato in ("todos", "parquet") and backend is None:
        raise SystemExit(
            "erro: nenhum backend Parquet disponível (instale `pyarrow` ou `duckdb`, "
            "ou use `--formato sqlite` / `--formato auto`)."
        )

    arquivos_gerados: dict[str, str] = {}
    sha256_gerados: dict[str, str] = {}
    avisos: list[str] = []

    if quer_sqlite:
        sqlite_path = saida_dir / "leis.sqlite"
        exportar_sqlite(sqlite_path, normas, dispositivos_path, erros, metadados, lote)
        arquivos_gerados["sqlite"] = str(sqlite_path)
        sha256_gerados["sqlite"] = sha256_arquivo(sqlite_path)
    else:
        (saida_dir / "leis.sqlite").unlink(missing_ok=True)

    if quer_parquet and backend is not None:
        pqs = exportar_parquet(saida_dir, backend, normas, dispositivos_path, erros, lote)
        for k, p in pqs.items():
            arquivos_gerados[f"parquet_{k}"] = str(p)
            sha256_gerados[f"parquet_{k}"] = sha256_arquivo(p)
    else:
        for nome in ("normas", "dispositivos", "erros_confirmados"):
            (saida_dir / f"{nome}.parquet").unlink(missing_ok=True)
        if quer_parquet:
            aviso = (
                "Parquet ignorado (fallback): nenhum backend (`pyarrow` ou `duckdb`) instalado. "
                "Instale `pyarrow` ou `duckdb` para gerar `*.parquet`."
            )
            avisos.append(aviso)
            print(aviso, file=sys.stderr)

    return {
        "schema_versao": SCHEMA_VERSAO,
        "formato": formato,
        "backend_parquet": backend,
        "dispositivos_incluidos": dispositivos_path is not None,
        "contagens": {
            "normas": len(normas),
            "dispositivos": n_dispositivos,
            "erros_confirmados": len(erros),
        },
        "arquivos": arquivos_gerados,
        "sha256": sha256_gerados,
        "avisos": avisos,
    }


def parse_args(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Exporta normas, dispositivos e erros confirmados para SQLite e Parquet.",
    )
    p.add_argument("--normas", type=Path, default=PADRAO_NORMAS, help="Caminho para normas.jsonl(.gz)")
    p.add_argument("--dispositivos", type=Path, default=None, help="JSONL(.gz) gerado pelo binário `dispositivos`")
    p.add_argument("--verificados", type=Path, default=PADRAO_VERIFICADOS, help="Caminho para verificados.jsonl")
    p.add_argument("--status-normas", type=Path, default=PADRAO_STATUS, help="Caminho para status-normas.json")
    p.add_argument("--sem-status-normas", action="store_true", help="Não lê status-normas.json")
    p.add_argument("--saida-dir", type=Path, default=PADRAO_SAIDA, help="Diretório de saída")
    p.add_argument(
        "--formato",
        choices=("auto", "todos", "sqlite", "parquet"),
        default="auto",
        help="Formatos a gerar (padrão: auto)",
    )
    p.add_argument(
        "--backend-parquet",
        choices=("auto", "pyarrow", "duckdb", "nenhum"),
        default="auto",
        help="Backend Parquet a usar (padrão: auto)",
    )
    p.add_argument("--lote", type=int, default=LOTE_PADRAO, help="Tamanho de lote para streaming de dispositivos")
    p.add_argument("--resumo", type=Path, default=None, help="Grava o resumo JSON neste caminho")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    status_path = None if args.sem_status_normas else (args.status_normas if args.status_normas.is_file() else None)
    resumo = exportar(
        normas_path=args.normas,
        verificados_path=args.verificados,
        saida_dir=args.saida_dir,
        dispositivos_path=args.dispositivos,
        status_path=status_path,
        formato=args.formato,
        backend_parquet=args.backend_parquet,
        lote=args.lote,
    )
    texto = json.dumps(resumo, ensure_ascii=False, indent=2) + "\n"
    if args.resumo is not None:
        args.resumo.parent.mkdir(parents=True, exist_ok=True)
        args.resumo.write_text(texto, encoding="utf-8")
    sys.stdout.write(texto)
    return 0


if __name__ == "__main__":
    sys.exit(main())
