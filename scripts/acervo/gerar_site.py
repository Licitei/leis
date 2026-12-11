#!/usr/bin/env python3
"""Gera a página estática de exploração dos erros confirmados em `site/`.

Lê os dados canônicos do projeto (`scripts/formal/avaliacao/verificados.jsonl`,
`results/counts.json` e `results/status-normas.json`) — ou, opcionalmente, um
arquivo CSV (`--csv`) ou banco SQLite (`--sqlite`) produzido pelo exportador de
dados abertos — e grava:

- `site/dados.json`: dados normalizados e contagens derivadas (sempre dos dados);
- `site/index.html`: página estática autossuficiente (sem dependências externas
  nem CDN, pronta para uso offline ou publicação em GitHub Pages).

Separação metodológica:
- Apenas `condicao-impossivel` e `faixas-*` têm certificado `cvc5` (fórmula
  SMT-LIB 2 `QF_LIA` emitida pelo Rust e validada no `cvc5`, certificando a
  conta da fórmula emitida, não a leitura do texto).
- Os demais tipos são detectados por `regex`/parser + testes e confirmados
  manualmente na fonte oficial, sem certificado formal.

Uso:
    gerar_site.py                          # gera site/index.html e site/dados.json
    gerar_site.py --conferir               # falha se site/ estiver desatualizado
    gerar_site.py --csv caminho.csv        # lê registros de um CSV aberto
    gerar_site.py --sqlite caminho.sqlite  # lê registros de um SQLite aberto
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sqlite3
import sys
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "scripts/acervo"))
import cobertura  # noqa: E402

DOURADO_PADRAO = RAIZ / "scripts/formal/avaliacao/verificados.jsonl"
COUNTS_PADRAO = RAIZ / "results/counts.json"
STATUS_PADRAO = RAIZ / "results/status-normas.json"
SAIDA_PADRAO = RAIZ / "site"
REPO_URL_PADRAO = "https://github.com/Licitei/leis/blob/main"

SMT_TIPOS = frozenset({
    "condicao-impossivel",
    "faixas-lacuna",
    "faixas-sobreposicao",
    "faixas-lacuna-fronteira",
    "faixas-sobreposicao-fronteira",
})

TIPOS_META = {
    "extenso-divergente": {
        "rotulo": "Extenso divergente",
        "descricao": "Divergência entre algarismos e valor por extenso (reais, percentuais ou quantidades).",
        "metodo": "regex",
    },
    "citacao-data": {
        "rotulo": "Citação com data errada",
        "descricao": "Citação de outro ato normativo com data diferente da data oficial do ato no acervo.",
        "metodo": "regex",
    },
    "data-impossivel": {
        "rotulo": "Data impossível",
        "descricao": "Data inexistente no calendário (ex.: 31 de abril, 31 de junho, 29 de fevereiro em ano não bissexto).",
        "metodo": "regex",
    },
    "interna-inexistente": {
        "rotulo": "Remissão interna inexistente",
        "descricao": "Remissão a dispositivo da própria norma que não existe no texto.",
        "metodo": "regex",
    },
    "faixas-lacuna-fronteira": {
        "rotulo": "Lacuna de fronteira em faixas",
        "descricao": "Faixas irmãs com lacuna na fronteira entre intervalos (ex.: até R$ 5.000,00 e a partir de R$ 5.001,00).",
        "metodo": "SMT",
    },
    "interna-deslocada": {
        "rotulo": "Remissão interna deslocada",
        "descricao": "Remissão a inciso/alínea que existe, mas em outro ponto do mesmo artigo.",
        "metodo": "regex",
    },
    "conflito-constitucional": {
        "rotulo": "Conflito constitucional",
        "descricao": "Texto estadual ou municipal incompatível com a Constituição Federal emendada.",
        "metodo": "regex",
    },
    "remissao-nao-vigente": {
        "rotulo": "Remissão a dispositivo não vigente",
        "descricao": "Remissão a dispositivo de norma federal que já não vigorava na data.",
        "metodo": "regex",
    },
    "condicao-impossivel": {
        "rotulo": "Condição impossível",
        "descricao": "Condição numérica ou temporal que nenhum valor satisfaz (ex.: superior a X e igual ou inferior a Y com X >= Y).",
        "metodo": "SMT",
    },
    "faixas-lacuna": {
        "rotulo": "Lacuna em faixas",
        "descricao": "Faixas irmãs com intervalo sem cobertura entre limites.",
        "metodo": "SMT",
    },
    "faixas-sobreposicao": {
        "rotulo": "Sobreposição em faixas",
        "descricao": "Faixas irmãs com valores cobertos simultaneamente por mais de uma faixa.",
        "metodo": "SMT",
    },
    "faixas-sobreposicao-fronteira": {
        "rotulo": "Sobreposição de fronteira em faixas",
        "descricao": "Faixas irmãs que incluem o mesmo valor exatamente na fronteira.",
        "metodo": "SMT",
    },
}

ESFERA_ROTULO = {
    "federal": "Federal",
    "estadual": "Estadual",
    "municipal": "Municipal",
}

STATUS_ROTULO = {
    "revogada": "Revogada",
    "sem-revogacao-expressa": "Sem revogação expressa",
    "vigencia-encerrada": "Vigência encerrada",
    "nao-informada": "Não informada",
}


def metodo_do_tipo(tipo: str) -> str:
    return "SMT" if tipo in SMT_TIPOS else "regex"


def rotulo_metodo(metodo: str) -> str:
    if metodo == "SMT":
        return "Certificado cvc5"
    return "Conferido na fonte (regex/parser)"


def limpar_titulo(titulo: str | None, norma_arquivo: str) -> str:
    texto = str(titulo or "").strip()
    texto = re.sub(r"^\s*(?:>+|#+)\s*", "", texto)
    texto = " ".join(texto.split())
    return texto or Path(norma_arquivo).stem


def extrair_uf(norma_arquivo: str) -> str:
    parts = Path(norma_arquivo).parts
    if not parts:
        return ""
    if parts[0] == "estaduais" and len(parts) > 1:
        return parts[1]
    if parts[0] == "municipais" and len(parts) > 1:
        return cobertura.UF_IBGE.get(parts[1][:2], "")
    return ""


def normalizar_corrigido_depois(valor: object) -> str:
    if valor is None:
        return ""
    s = " ".join(str(valor).split())
    return "" if s in ("", "desconhecido") else s


def preenchido(r: dict, campo: str) -> bool:
    v = r.get(campo)
    if isinstance(v, str):
        v = v.strip()
        return (
            bool(v)
            and not (campo == "corrigido_depois" and v == "desconhecido")
            and not (campo == "palavras_por" and v == "nao-determinado")
        )
    return v is not None


def carregar_status(caminho: Path | None) -> dict[str, str]:
    if caminho is None or not caminho.is_file():
        return {}
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    normas = dados.get("normas", {})
    return {k: v.get("situacao", "nao-informada") for k, v in normas.items()}


def carregar_counts(caminho: Path | None) -> dict:
    if caminho is None or not caminho.is_file():
        return {}
    return json.loads(caminho.read_text(encoding="utf-8"))


def normalizar_registro(bruto: dict, status_map: dict[str, str]) -> dict:
    tipo = str(bruto.get("tipo") or "").strip()
    norma_arquivo = str(bruto.get("norma_arquivo") or bruto.get("norma") or "").strip()
    trecho = str(bruto.get("trecho") or "").strip()
    esfera = str(bruto.get("esfera") or "").strip()
    ref = str(bruto.get("ref") or "").strip()
    reg_id = bruto.get("id")
    if reg_id is None or reg_id == "":
        if ":" in ref:
            reg_id = ref.split(":", 1)[1]
        else:
            reg_id = ""
    if not ref:
        ref = f"{tipo}:{reg_id}" if reg_id != "" else tipo

    metodo = metodo_do_tipo(tipo)
    status_norma = str(bruto.get("status_norma") or "").strip()
    if not status_norma:
        status_norma = status_map.get(norma_arquivo, "nao-informada")

    origem_bruta = str(bruto.get("origem") or "").strip()
    origem = origem_bruta if origem_bruta else ""

    uf = str(bruto.get("uf") or "").strip() or extrair_uf(norma_arquivo)
    caminho = str(bruto.get("caminho") or "").strip()
    alvo = str(bruto.get("alvo") or "").strip()
    introduzido_por = " ".join(str(bruto.get("introduzido_por") or "").split())
    palavras_por_bruto = str(bruto.get("palavras_por") or "").strip()
    palavras_por = "" if palavras_por_bruto in ("", "nao-determinado") else palavras_por_bruto
    corrigido_depois = normalizar_corrigido_depois(bruto.get("corrigido_depois"))
    evidencia = " ".join(str(bruto.get("evidencia") or "").split())
    fonte_url = str(bruto.get("fonte_url") or "").strip()
    nota = " ".join(str(bruto.get("nota") or "").split())
    detalhe = " ".join(str(bruto.get("detalhe") or "").split())
    testemunha = " ".join(str(bruto.get("testemunha") or "").split())
    norma_titulo = limpar_titulo(bruto.get("norma_titulo"), norma_arquivo)

    return {
        "ref": ref,
        "id": reg_id,
        "tipo": tipo,
        "metodo": metodo,
        "metodo_rotulo": rotulo_metodo(metodo),
        "esfera": esfera,
        "uf": uf,
        "norma_arquivo": norma_arquivo,
        "norma_titulo": norma_titulo,
        "caminho": caminho,
        "alvo": alvo,
        "trecho": trecho,
        "evidencia": evidencia,
        "fonte_url": fonte_url,
        "introduzido_por": introduzido_por,
        "palavras_por": palavras_por,
        "corrigido_depois": corrigido_depois,
        "origem": origem,
        "status_norma": status_norma,
        "nota": nota,
        "detalhe": detalhe,
        "testemunha": testemunha,
    }


def chave_ordenacao(r: dict) -> tuple:
    reg_id = r.get("id")
    try:
        id_ord = (0, int(reg_id))
    except (TypeError, ValueError):
        id_ord = (1, str(reg_id))
    return (r["tipo"], r["esfera"], r["norma_arquivo"], id_ord, r["trecho"])


def carregar_de_dourado(caminho: Path, status_map: dict[str, str]) -> list[dict]:
    registros = []
    for linha in caminho.read_text(encoding="utf-8").splitlines():
        if not linha.strip():
            continue
        bruto = json.loads(linha)
        if bruto.get("veredito") != "confirmado":
            continue
        registros.append(normalizar_registro(bruto, status_map))
    registros.sort(key=chave_ordenacao)
    return registros


def carregar_de_csv(caminho: Path, status_map: dict[str, str]) -> list[dict]:
    registros = []
    with caminho.open("r", encoding="utf-8", newline="") as f:
        leitor = csv.DictReader(f)
        for linha in leitor:
            veredito = (linha.get("veredito") or "").strip()
            if veredito and veredito != "confirmado":
                continue
            registros.append(normalizar_registro(linha, status_map))
    registros.sort(key=chave_ordenacao)
    return registros


def escolher_tabela_sqlite(conn: sqlite3.Connection) -> str:
    cur = conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
    )
    tabelas = [row[0] for row in cur.fetchall()]
    preferidas = ["erros_confirmados", "erros", "achados", "verificados"]
    ordenadas = [t for t in preferidas if t in tabelas] + [t for t in tabelas if t not in preferidas]
    for tabela in ordenadas:
        cols = {
            row[1]
            for row in conn.execute(f'PRAGMA table_info("{tabela.replace(chr(34), chr(34) * 2)}")')
        }
        if "tipo" in cols and "trecho" in cols and ("norma_arquivo" in cols or "norma" in cols):
            return tabela
    raise ValueError(f"Nenhuma tabela de erros compatível encontrada em SQLite ({tabelas})")


def carregar_de_sqlite(caminho: Path, status_map: dict[str, str]) -> list[dict]:
    conn = sqlite3.connect(f"file:{caminho.resolve()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        tabela = escolher_tabela_sqlite(conn)
        tabela_q = tabela.replace('"', '""')
        cols = {row[1] for row in conn.execute(f'PRAGMA table_info("{tabela_q}")')}
        sql = f'SELECT * FROM "{tabela_q}"'
        if "veredito" in cols:
            sql += " WHERE veredito = 'confirmado'"
        registros = [normalizar_registro(dict(row), status_map) for row in conn.execute(sql)]
    finally:
        conn.close()
    registros.sort(key=chave_ordenacao)
    return registros


def resumir_confirmados(registros: list[dict]) -> dict:
    chave = lambda r: (r["tipo"], r["norma_arquivo"], r["trecho"])  # noqa: E731
    tipos = sorted({r["tipo"] for r in registros})
    por_tipo = {t: sum(1 for r in registros if r["tipo"] == t) for t in tipos}
    campos = ["fonte_url", "evidencia", "introduzido_por", "palavras_por", "corrigido_depois", "origem"]
    return {
        "registros": len(registros),
        "unicos": len({chave(r) for r in registros}),
        "por_tipo": por_tipo,
        "por_esfera": dict(sorted(Counter(r["esfera"] for r in registros).items())),
        "por_metodo": dict(sorted(Counter(r["metodo"] for r in registros).items())),
        "por_origem": dict(sorted(Counter(r["origem"] or "sem origem" for r in registros).items())),
        "por_palavras_por": dict(
            sorted(Counter(r.get("palavras_por") or "nao-determinado" for r in registros).items())
        ),
        "cobertura_campos": {c: sum(1 for r in registros if preenchido(r, c)) for c in campos},
        "status_norma": dict(sorted(Counter(r["status_norma"] for r in registros).items())),
    }


def montar_dados(
    registros: list[dict],
    counts: dict,
    repo_url: str,
    verificar_counts: bool,
) -> dict:
    confirmados_resumo = resumir_confirmados(registros)
    if verificar_counts and counts.get("erros_confirmados"):
        esperado = counts["erros_confirmados"]
        if confirmados_resumo != esperado:
            raise ValueError(
                "Contagens calculadas dos registros confirmados divergem de results/counts.json; "
                "rode python3 scripts/formal/exportar_erros.py"
            )

    acervo_raw = counts.get("acervo", {})
    acervo_resumo = {
        "normas_total": acervo_raw.get("normas_total", 0),
        "normas_por_esfera": acervo_raw.get("normas_por_esfera", {}),
        "ufs_estaduais_com_normas": acervo_raw.get("ufs_estaduais_com_normas", 0),
        "municipios_com_normas": acervo_raw.get("municipios_com_normas", 0),
    }

    dourado_raw = counts.get("dourado", {})
    dourado_resumo = {
        "registros": dourado_raw.get("registros", 0),
        "registros_unicos": dourado_raw.get("registros_unicos", 0),
        "por_veredito": dourado_raw.get("por_veredito", {}),
        "por_tipo": dourado_raw.get("por_tipo", {}),
    }

    tipos_presentes = sorted({r["tipo"] for r in registros})
    tipos_meta = {}
    for tipo in tipos_presentes:
        meta = TIPOS_META.get(tipo, {
            "rotulo": tipo,
            "descricao": "",
            "metodo": metodo_do_tipo(tipo),
        })
        tipos_meta[tipo] = {
            "rotulo": meta["rotulo"],
            "descricao": meta["descricao"],
            "metodo": metodo_do_tipo(tipo),
            "metodo_rotulo": rotulo_metodo(metodo_do_tipo(tipo)),
        }

    return {
        "versao": 1,
        "repo_url": repo_url.rstrip("/"),
        "resumo": {
            "acervo": acervo_resumo,
            "dourado": dourado_resumo,
            "erros_confirmados": confirmados_resumo,
        },
        "rotulos": {
            "esfera": ESFERA_ROTULO,
            "status_norma": STATUS_ROTULO,
        },
        "tipos_meta": tipos_meta,
        "registros": registros,
    }


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Explorador de Erros Normativos Confirmados — Acervo Legislativo Brasileiro</title>
  <style>
    :root {
      --bg: #f8f6f1;
      --surface: #ffffff;
      --surface-alt: #f1ede4;
      --ink: #171a1f;
      --ink-muted: #4c5563;
      --border: #ddd7ca;
      --accent: #1d3c60;
      --accent-soft: #e7eef6;
      --smt-bg: #e3f3eb;
      --smt-fg: #0e5a3b;
      --smt-bd: #a3d7be;
      --regex-bg: #eef1f5;
      --regex-fg: #334155;
      --regex-bd: #cbd5e1;
      --warn-bg: #fdf3e1;
      --warn-fg: #7c4a03;
      --warn-bd: #f0cf95;
      --rev-bg: #fbeaea;
      --rev-fg: #8c2222;
      --rev-bd: #eab7b7;
      --quote-bg: #fbfaf7;
      --shadow: 0 1px 2px rgba(15, 23, 42, 0.05);
      --mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      --sans: system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
      --serif: Georgia, "Liberation Serif", "Times New Roman", serif;
    }

    @media (prefers-color-scheme: dark) {
      :root:not([data-tema="claro"]) {
        --bg: #111418;
        --surface: #181c22;
        --surface-alt: #20262f;
        --ink: #eef1f5;
        --ink-muted: #a6b0bf;
        --border: #2c3440;
        --accent: #8cb8eb;
        --accent-soft: #1b2a3d;
        --smt-bg: #112d21;
        --smt-fg: #7de0b2;
        --smt-bd: #1f5c41;
        --regex-bg: #222833;
        --regex-fg: #cbd5e1;
        --regex-bd: #394455;
        --warn-bg: #332510;
        --warn-fg: #f3c46b;
        --warn-bd: #604519;
        --rev-bg: #35181a;
        --rev-fg: #f39c9c;
        --rev-bd: #6b292d;
        --quote-bg: #14181d;
        --shadow: 0 1px 3px rgba(0, 0, 0, 0.35);
      }
    }

    :root[data-tema="escuro"] {
      --bg: #111418;
      --surface: #181c22;
      --surface-alt: #20262f;
      --ink: #eef1f5;
      --ink-muted: #a6b0bf;
      --border: #2c3440;
      --accent: #8cb8eb;
      --accent-soft: #1b2a3d;
      --smt-bg: #112d21;
      --smt-fg: #7de0b2;
      --smt-bd: #1f5c41;
      --regex-bg: #222833;
      --regex-fg: #cbd5e1;
      --regex-bd: #394455;
      --warn-bg: #332510;
      --warn-fg: #f3c46b;
      --warn-bd: #604519;
      --rev-bg: #35181a;
      --rev-fg: #f39c9c;
      --rev-bd: #6b292d;
      --quote-bg: #14181d;
      --shadow: 0 1px 3px rgba(0, 0, 0, 0.35);
    }

    * { box-sizing: border-box; }
    body {
      margin: 0;
      background: var(--bg);
      color: var(--ink);
      font-family: var(--sans);
      line-height: 1.55;
      -webkit-font-smoothing: antialiased;
    }

    a {
      color: var(--accent);
      text-decoration: underline;
      text-underline-offset: 2px;
    }
    a:hover { opacity: 0.86; }
    a:focus-visible, button:focus-visible, input:focus-visible, select:focus-visible, summary:focus-visible {
      outline: 2px solid var(--accent);
      outline-offset: 2px;
    }

    .container {
      max-width: 1180px;
      margin: 0 auto;
      padding: 1.5rem 1.25rem 3rem;
    }

    .topbar {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: flex-start;
      gap: 1rem;
      border-bottom: 1px solid var(--border);
      padding-bottom: 1.25rem;
      margin-bottom: 1.25rem;
    }

    .eyebrow {
      font-size: 0.78rem;
      letter-spacing: 0.06em;
      text-transform: uppercase;
      color: var(--ink-muted);
      font-weight: 600;
      margin: 0 0 0.35rem;
    }

    h1 {
      font-family: var(--serif);
      font-size: clamp(1.5rem, 2.7vw, 2.15rem);
      line-height: 1.2;
      margin: 0 0 0.45rem;
      font-weight: 700;
    }

    .subtitulo {
      margin: 0;
      max-width: 72ch;
      color: var(--ink-muted);
      font-size: 0.96rem;
    }

    .acoes-topo {
      display: flex;
      flex-wrap: wrap;
      gap: 0.5rem;
      align-items: center;
    }

    .btn {
      appearance: none;
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--ink);
      border-radius: 6px;
      padding: 0.48rem 0.8rem;
      font-size: 0.85rem;
      font-weight: 600;
      cursor: pointer;
      text-decoration: none;
      display: inline-flex;
      align-items: center;
      gap: 0.35rem;
    }
    .btn:hover { background: var(--surface-alt); }
    .btn-secundario { background: var(--surface-alt); }

    .kpis {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(185px, 1fr));
      gap: 0.75rem;
      margin-bottom: 1.25rem;
    }

    .kpi {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 0.9rem 1rem;
      box-shadow: var(--shadow);
    }

    .kpi-label {
      font-size: 0.78rem;
      color: var(--ink-muted);
      font-weight: 600;
      margin-bottom: 0.25rem;
    }

    .kpi-valor {
      font-size: 1.45rem;
      font-weight: 700;
      letter-spacing: -0.02em;
      line-height: 1.2;
    }

    .kpi-detalhe {
      font-size: 0.78rem;
      color: var(--ink-muted);
      margin-top: 0.25rem;
    }

    .transparencia {
      background: var(--surface);
      border: 1px solid var(--border);
      border-left: 4px solid var(--accent);
      border-radius: 8px;
      padding: 0.95rem 1.15rem;
      margin-bottom: 1.35rem;
      box-shadow: var(--shadow);
    }

    .transparencia summary {
      cursor: pointer;
      font-weight: 700;
      font-size: 0.95rem;
      list-style-position: outside;
    }

    .transparencia-corpo {
      margin-top: 0.7rem;
      font-size: 0.9rem;
      color: var(--ink-muted);
    }

    .transparencia-corpo ul {
      margin: 0.45rem 0 0;
      padding-left: 1.2rem;
    }

    .transparencia-corpo li { margin-bottom: 0.35rem; }
    .transparencia-corpo strong { color: var(--ink); }

    .painel-filtros {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 1rem 1.1rem;
      margin-bottom: 1rem;
      box-shadow: var(--shadow);
    }

    .busca-linha {
      display: flex;
      flex-wrap: wrap;
      gap: 0.65rem;
      margin-bottom: 0.85rem;
      align-items: flex-end;
    }

    .campo-busca {
      flex: 1 1 300px;
    }

    label {
      display: block;
      font-size: 0.78rem;
      font-weight: 600;
      color: var(--ink-muted);
      margin-bottom: 0.28rem;
    }

    input[type="search"], select {
      width: 100%;
      border: 1px solid var(--border);
      border-radius: 6px;
      background: var(--bg);
      color: var(--ink);
      padding: 0.52rem 0.7rem;
      font-size: 0.9rem;
      font-family: inherit;
    }

    .filtros-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
      gap: 0.65rem;
      align-items: end;
    }

    .barra-status {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 0.75rem;
      margin: 1rem 0 0.85rem;
      font-size: 0.9rem;
    }

    .resumo-filtrado { font-weight: 600; }
    .resumo-filtrado span.mudo { font-weight: 400; color: var(--ink-muted); }

    .chips-resumo {
      display: flex;
      flex-wrap: wrap;
      gap: 0.4rem;
      margin-bottom: 1rem;
    }

    .chip {
      font-size: 0.76rem;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 999px;
      padding: 0.2rem 0.6rem;
      color: var(--ink-muted);
    }

    .lista {
      display: grid;
      gap: 0.9rem;
    }

    .card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 1rem 1.15rem;
      box-shadow: var(--shadow);
    }

    .card-topo {
      display: flex;
      flex-wrap: wrap;
      gap: 0.4rem;
      align-items: center;
      margin-bottom: 0.6rem;
    }

    .badge {
      display: inline-flex;
      align-items: center;
      gap: 0.25rem;
      border-radius: 5px;
      padding: 0.16rem 0.52rem;
      font-size: 0.75rem;
      font-weight: 600;
      border: 1px solid var(--border);
      background: var(--surface-alt);
      color: var(--ink);
    }

    .badge-ref {
      font-family: var(--mono);
      font-size: 0.73rem;
      color: var(--ink-muted);
    }

    .badge-smt {
      background: var(--smt-bg);
      color: var(--smt-fg);
      border-color: var(--smt-bd);
    }

    .badge-regex {
      background: var(--regex-bg);
      color: var(--regex-fg);
      border-color: var(--regex-bd);
    }

    .badge-revogada {
      background: var(--rev-bg);
      color: var(--rev-fg);
      border-color: var(--rev-bd);
    }

    .badge-aviso {
      background: var(--warn-bg);
      color: var(--warn-fg);
      border-color: var(--warn-bd);
    }

    .badge-tipo {
      background: var(--accent-soft);
      color: var(--accent);
      border-color: transparent;
    }

    .card-titulo {
      font-family: var(--serif);
      font-size: 1.07rem;
      font-weight: 700;
      margin: 0 0 0.2rem;
      line-height: 1.35;
    }

    .card-caminho-arquivo {
      font-family: var(--mono);
      font-size: 0.78rem;
      color: var(--ink-muted);
      margin: 0 0 0.7rem;
      word-break: break-all;
    }

    .bloco-trecho {
      margin: 0 0 0.65rem;
      font-size: 0.92rem;
    }

    .rotulo-inline {
      font-weight: 700;
      color: var(--ink-muted);
      font-size: 0.8rem;
      text-transform: uppercase;
      letter-spacing: 0.03em;
      margin-right: 0.35rem;
    }

    .mono {
      font-family: var(--mono);
      font-size: 0.83rem;
    }

    .evidencia {
      margin: 0.55rem 0 0.75rem;
      padding: 0.65rem 0.85rem;
      background: var(--quote-bg);
      border-left: 3px solid var(--border);
      border-radius: 0 6px 6px 0;
      font-size: 0.9rem;
    }

    .meta-lista {
      display: grid;
      gap: 0.3rem;
      margin: 0 0 0.8rem;
      font-size: 0.86rem;
      color: var(--ink-muted);
    }

    .meta-lista strong { color: var(--ink); }

    .card-links {
      display: flex;
      flex-wrap: wrap;
      gap: 0.85rem;
      align-items: center;
      padding-top: 0.65rem;
      border-top: 1px solid var(--border);
      font-size: 0.86rem;
      font-weight: 600;
    }

    .paginacao {
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 0.75rem;
      margin-top: 1.25rem;
      padding-top: 1rem;
      border-top: 1px solid var(--border);
    }

    .vazio {
      background: var(--surface);
      border: 1px dashed var(--border);
      border-radius: 8px;
      padding: 2rem 1.25rem;
      text-align: center;
      color: var(--ink-muted);
    }

    footer {
      margin-top: 2.5rem;
      padding-top: 1.25rem;
      border-top: 1px solid var(--border);
      font-size: 0.84rem;
      color: var(--ink-muted);
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      gap: 0.75rem;
    }

    .sr-only {
      position: absolute;
      width: 1px;
      height: 1px;
      padding: 0;
      margin: -1px;
      overflow: hidden;
      clip: rect(0, 0, 0, 0);
      border: 0;
    }
  </style>
</head>
<body>
  <div class="container">
    <header class="topbar">
      <div>
        <p class="eyebrow">Acervo Legislativo Brasileiro · Conjunto Dourado</p>
        <h1>Explorador de Erros Normativos Confirmados</h1>
        <p class="subtitulo">
          Cada registro listado abaixo foi apontado pelo verificador estático e conferido manualmente na fonte oficial,
          com link público e trecho literal de evidência.
        </p>
      </div>
      <div class="acoes-topo">
        <a class="btn" href="dados.json" download="dados.json">Baixar dados.json</a>
        <button type="button" class="btn btn-secundario" id="btn-tema" aria-pressed="false">Alternar tema</button>
      </div>
    </header>

    <section class="kpis" aria-label="Resumo quantitativo">
      <div class="kpi">
        <div class="kpi-label">Normas no acervo</div>
        <div class="kpi-valor" id="kpi-acervo">—</div>
        <div class="kpi-detalhe" id="kpi-acervo-detalhe">Carregando contagens…</div>
      </div>
      <div class="kpi">
        <div class="kpi-label">Registros confirmados</div>
        <div class="kpi-valor" id="kpi-confirmados">—</div>
        <div class="kpi-detalhe" id="kpi-confirmados-detalhe">Carregando contagens…</div>
      </div>
      <div class="kpi">
        <div class="kpi-label">Certificado cvc5 (SMT)</div>
        <div class="kpi-valor" id="kpi-smt">—</div>
        <div class="kpi-detalhe">Fórmula QF_LIA validada + fonte</div>
      </div>
      <div class="kpi">
        <div class="kpi-label">Conferido na fonte (regex/parser)</div>
        <div class="kpi-valor" id="kpi-regex">—</div>
        <div class="kpi-detalhe">Sem certificado formal</div>
      </div>
      <div class="kpi">
        <div class="kpi-label">Origem na publicação oficial</div>
        <div class="kpi-valor" id="kpi-origem-lei">—</div>
        <div class="kpi-detalhe" id="kpi-origem-detalhe">Erros de captura excluídos</div>
      </div>
    </section>

    <details class="transparencia" open>
      <summary>Nota de transparência e alcance metodológico (nível alegado)</summary>
      <div class="transparencia-corpo">
        <ul>
          <li>
            <strong>O que o verificador faz:</strong> confere referências internas e externas, datas de calendário,
            divergências entre algarismos e extenso e intervalos numéricos ou temporais. O programa não interpreta o sentido jurídico da lei.
          </li>
          <li>
            <strong>Certificado <code>cvc5</code> vs. <code>regex</code>/parser:</strong> apenas os tipos
            <code>condicao-impossivel</code> e <code>faixas-*</code> emitem fórmula SMT-LIB 2 (<code>QF_LIA</code>)
            validada no solver <code>cvc5</code> (certifica a conta da fórmula emitida, não a leitura do texto).
            Os demais tipos usam expressões regulares/parser e testes, sustentados exclusivamente por conferência humana na fonte oficial.
          </li>
          <li>
            <strong>Conjunto dourado e erros de captura:</strong> todos os casos exibidos têm veredito
            <code>confirmado</code>, com <code>fonte_url</code> e <code>evidencia</code> literal. Defeitos exclusivos da
            nossa cópia local (<code>erro-de-captura</code>) ficam fora desta lista.
          </li>
          <li>
            <strong>Proveniência e situação da norma:</strong> <code>introduzido_por</code>, <code>corrigido_depois</code> e
            <code>origem</code> só são preenchidos quando explícitos na fonte oficial. Em normas federais,
            <code>status_norma</code> reflete os dados abertos do Senado Federal; estaduais e municipais permanecem como
            <code>nao-informada</code>. Erro em norma revogada permanece registrado como defeito histórico da publicação oficial.
          </li>
        </ul>
      </div>
    </details>

    <section class="painel-filtros" aria-label="Busca e filtros">
      <div class="busca-linha">
        <div class="campo-busca">
          <label for="busca">Busca instantânea (texto, norma, dispositivo, evidência ou ato introdutor)</label>
          <input id="busca" type="search" placeholder="Ex.: 31 de junho, Lei 8.666, art:4/inc:3, ALMG, MP 2.021…" autocomplete="off">
        </div>
        <div>
          <label for="ordenacao">Ordenar por</label>
          <select id="ordenacao">
            <option value="padrao">Padrão (tipo, esfera, norma)</option>
            <option value="norma">Norma (A–Z)</option>
            <option value="tipo">Tipo de erro (A–Z)</option>
            <option value="esfera">Esfera (A–Z)</option>
          </select>
        </div>
        <div>
          <button type="button" class="btn btn-secundario" id="limpar-filtros">Limpar filtros</button>
        </div>
      </div>

      <div class="filtros-grid">
        <div>
          <label for="filtro-tipo">Tipo de erro</label>
          <select id="filtro-tipo">
            <option value="">Todos os tipos</option>
          </select>
        </div>
        <div>
          <label for="filtro-esfera">Esfera</label>
          <select id="filtro-esfera">
            <option value="">Todas as esferas</option>
          </select>
        </div>
        <div>
          <label for="filtro-metodo">Método</label>
          <select id="filtro-metodo">
            <option value="">Todos os métodos</option>
          </select>
        </div>
        <div>
          <label for="filtro-status">Status da norma</label>
          <select id="filtro-status">
            <option value="">Todos os status</option>
          </select>
        </div>
        <div>
          <label for="filtro-origem">Origem</label>
          <select id="filtro-origem">
            <option value="">Todas as origens</option>
          </select>
        </div>
      </div>
    </section>

    <div class="barra-status" aria-live="polite">
      <div class="resumo-filtrado" id="contagem-resultados">Carregando registros…</div>
      <div class="acoes-topo">
        <label for="por-pagina" class="sr-only">Itens por página</label>
        <select id="por-pagina" aria-label="Itens por página">
          <option value="25">25 por página</option>
          <option value="50" selected>50 por página</option>
          <option value="100">100 por página</option>
          <option value="0">Mostrar todos</option>
        </select>
      </div>
    </div>

    <div class="chips-resumo" id="chips-resumo" aria-label="Distribuição do recorte atual"></div>

    <main id="lista-resultados" class="lista">
      <noscript>
        <div class="vazio">
          Ative o JavaScript para usar a busca instantânea e os filtros interativos, ou baixe diretamente o arquivo
          <a href="dados.json">dados.json</a>.
        </div>
      </noscript>
    </main>

    <nav class="paginacao" id="paginacao" aria-label="Paginação" hidden>
      <div id="paginacao-info"></div>
      <div class="acoes-topo">
        <button type="button" class="btn" id="btn-anterior">Anterior</button>
        <button type="button" class="btn" id="btn-proxima">Próxima</button>
      </div>
    </nav>

    <footer>
      <span>Repositório: <a href="https://github.com/Licitei/leis" target="_blank" rel="noopener noreferrer">Licitei/leis</a> · Dados canônicos em <code>scripts/formal/avaliacao/verificados.jsonl</code> e <code>results/counts.json</code></span>
      <span>Código sob licença MIT · Atos oficiais sem proteção autoral (Lei 9.610/1998, art. 8º, IV)</span>
    </footer>
  </div>

  <script id="dados-embutidos" type="application/json">__DADOS_JSON__</script>
  <script>
    (function () {
      "use strict";

      function formatarNumero(n) {
        return Number(n || 0).toLocaleString("pt-BR");
      }

      function normalizarTexto(s) {
        return String(s || "")
          .normalize("NFD")
          .replace(/[\\u0300-\\u036f]/g, "")
          .toLowerCase();
      }

      function escaparHtml(s) {
        return String(s || "")
          .replace(/&/g, "&amp;")
          .replace(/</g, "&lt;")
          .replace(/>/g, "&gt;")
          .replace(/"/g, "&quot;")
          .replace(/'/g, "&#39;");
      }

      function urlSegura(url) {
        var s = String(url || "").trim();
        return /^https?:\\/\\//i.test(s) ? s : "";
      }

      var rawJson = document.getElementById("dados-embutidos").textContent;
      var dados = JSON.parse(rawJson);
      var registros = dados.registros || [];
      var resumo = dados.resumo || {};
      var acervo = resumo.acervo || {};
      var conf = resumo.erros_confirmados || {};
      var dourado = resumo.dourado || {};
      var tiposMeta = dados.tipos_meta || {};
      var rotulos = dados.rotulos || {};
      var repoUrl = String(dados.repo_url || "https://github.com/Licitei/leis/blob/main").replace(/\\/+$/, "");

      registros.forEach(function (r, idx) {
        r._ordem = idx;
        r._busca = normalizarTexto([
          r.ref,
          r.tipo,
          (tiposMeta[r.tipo] && tiposMeta[r.tipo].rotulo) || "",
          r.esfera,
          r.uf,
          r.norma_titulo,
          r.norma_arquivo,
          r.caminho,
          r.alvo,
          r.trecho,
          r.evidencia,
          r.introduzido_por,
          r.corrigido_depois,
          r.nota,
          r.detalhe,
          r.testemunha,
          r.status_norma,
          r.origem || "sem origem"
        ].join(" "));
      });

      function preencherKpis() {
        var esf = acervo.normas_por_esfera || {};
        document.getElementById("kpi-acervo").textContent = formatarNumero(acervo.normas_total || 0);
        document.getElementById("kpi-acervo-detalhe").textContent =
          formatarNumero(esf.federal || 0) + " fed. · " +
          formatarNumero(esf.estaduais || 0) + " est. · " +
          formatarNumero(esf.municipais || 0) + " mun.";

        document.getElementById("kpi-confirmados").textContent = formatarNumero(conf.registros || registros.length);
        document.getElementById("kpi-confirmados-detalhe").textContent =
          formatarNumero(conf.unicos || registros.length) + " casos únicos · " +
          formatarNumero(dourado.registros || conf.registros || registros.length) + " no dourado";

        var porMetodo = conf.por_metodo || {};
        document.getElementById("kpi-smt").textContent = formatarNumero(porMetodo.SMT || 0);
        document.getElementById("kpi-regex").textContent = formatarNumero(porMetodo.regex || 0);

        var porOrigem = conf.por_origem || {};
        var vereditos = dourado.por_veredito || {};
        document.getElementById("kpi-origem-lei").textContent = formatarNumero(porOrigem.lei || 0);
        document.getElementById("kpi-origem-detalhe").textContent =
          formatarNumero(porOrigem["sem origem"] || 0) + " sem origem · " +
          formatarNumero(vereditos["erro-de-captura"] || 0) + " erros de captura fora";
      }

      function preencherSelect(id, itens, formatarRotulo) {
        var sel = document.getElementById(id);
        itens.forEach(function (item) {
          var opt = document.createElement("option");
          opt.value = item.valor;
          opt.textContent = formatarRotulo(item);
          sel.appendChild(opt);
        });
      }

      function contarValores(chave, padraoVazio) {
        var mapa = {};
        registros.forEach(function (r) {
          var v = r[chave] || padraoVazio;
          mapa[v] = (mapa[v] || 0) + 1;
        });
        return Object.keys(mapa).sort().map(function (k) {
          return { valor: k, total: mapa[k] };
        });
      }

      preencherKpis();

      preencherSelect("filtro-tipo", contarValores("tipo", ""), function (x) {
        var meta = tiposMeta[x.valor];
        var nome = meta ? meta.rotulo + " (" + x.valor + ")" : x.valor;
        return nome + " — " + formatarNumero(x.total);
      });

      preencherSelect("filtro-esfera", contarValores("esfera", ""), function (x) {
        var nome = (rotulos.esfera && rotulos.esfera[x.valor]) || x.valor;
        return nome + " — " + formatarNumero(x.total);
      });

      preencherSelect("filtro-metodo", contarValores("metodo", ""), function (x) {
        var nome = x.valor === "SMT" ? "Certificado cvc5 (SMT)" : "Conferido na fonte (regex/parser)";
        return nome + " — " + formatarNumero(x.total);
      });

      preencherSelect("filtro-status", contarValores("status_norma", "nao-informada"), function (x) {
        var nome = (rotulos.status_norma && rotulos.status_norma[x.valor]) || x.valor;
        return nome + " — " + formatarNumero(x.total);
      });

      preencherSelect("filtro-origem", contarValores("origem", "sem origem"), function (x) {
        var nome = x.valor === "lei" ? "Publicação oficial (lei)" : "Sem origem informada";
        return nome + " — " + formatarNumero(x.total);
      });

      var elBusca = document.getElementById("busca");
      var elTipo = document.getElementById("filtro-tipo");
      var elEsfera = document.getElementById("filtro-esfera");
      var elMetodo = document.getElementById("filtro-metodo");
      var elStatus = document.getElementById("filtro-status");
      var elOrigem = document.getElementById("filtro-origem");
      var elOrd = document.getElementById("ordenacao");
      var elPorPagina = document.getElementById("por-pagina");
      var elLista = document.getElementById("lista-resultados");
      var elContagem = document.getElementById("contagem-resultados");
      var elChips = document.getElementById("chips-resumo");
      var elPag = document.getElementById("paginacao");
      var elPagInfo = document.getElementById("paginacao-info");
      var btnAnt = document.getElementById("btn-anterior");
      var btnProx = document.getElementById("btn-proxima");

      var paginaAtual = 1;

      function filtrar() {
        var termos = normalizarTexto(elBusca.value).split(/\\s+/).filter(Boolean);
        var fTipo = elTipo.value;
        var fEsfera = elEsfera.value;
        var fMetodo = elMetodo.value;
        var fStatus = elStatus.value;
        var fOrigem = elOrigem.value;

        var lista = registros.filter(function (r) {
          if (fTipo && r.tipo !== fTipo) return false;
          if (fEsfera && r.esfera !== fEsfera) return false;
          if (fMetodo && r.metodo !== fMetodo) return false;
          if (fStatus && r.status_norma !== fStatus) return false;
          if (fOrigem && (r.origem || "sem origem") !== fOrigem) return false;
          for (var i = 0; i < termos.length; i++) {
            if (r._busca.indexOf(termos[i]) === -1) return false;
          }
          return true;
        });

        var ord = elOrd.value;
        if (ord === "norma") {
          lista.sort(function (a, b) {
            return a.norma_titulo.localeCompare(b.norma_titulo, "pt-BR") || (a._ordem - b._ordem);
          });
        } else if (ord === "tipo") {
          lista.sort(function (a, b) {
            return a.tipo.localeCompare(b.tipo, "pt-BR") || (a._ordem - b._ordem);
          });
        } else if (ord === "esfera") {
          lista.sort(function (a, b) {
            return a.esfera.localeCompare(b.esfera, "pt-BR") || (a._ordem - b._ordem);
          });
        }
        return lista;
      }

      function badgeStatus(status) {
        var texto = (rotulos.status_norma && rotulos.status_norma[status]) || status;
        var cls = "badge";
        if (status === "revogada") cls += " badge-revogada";
        else if (status === "vigencia-encerrada") cls += " badge-aviso";
        return '<span class="' + cls + '">Norma: ' + escaparHtml(texto) + "</span>";
      }

      function renderizarCard(r) {
        var metodoCls = r.metodo === "SMT" ? "badge badge-smt" : "badge badge-regex";
        var esferaTxt = (rotulos.esfera && rotulos.esfera[r.esfera]) || r.esfera;
        if (r.uf) esferaTxt += " · " + r.uf;
        var origemTxt = r.origem === "lei" ? "Origem: lei (fonte oficial)" : "Origem: não informada";
        var dispositivo = r.caminho || r.alvo || "";
        var repoHref = repoUrl + "/" + r.norma_arquivo.replace(/^\\/+/, "");

        var extras = [];
        if (r.testemunha) {
          extras.push('<div><strong>Testemunha cvc5:</strong> <span class="mono">' + escaparHtml(r.testemunha) + "</span></div>");
        }
        if (r.detalhe) {
          extras.push("<div><strong>Detalhe:</strong> " + escaparHtml(r.detalhe) + "</div>");
        }
        if (r.introduzido_por) {
          extras.push("<div><strong>Introduzido por:</strong> " + escaparHtml(r.introduzido_por) + "</div>");
        }
        if (r.corrigido_depois) {
          extras.push("<div><strong>Situação posterior:</strong> " + escaparHtml(r.corrigido_depois) + "</div>");
        }
        if (r.nota) {
          extras.push("<div><strong>Nota da conferência:</strong> " + escaparHtml(r.nota) + "</div>");
        }

        var fonteHref = urlSegura(r.fonte_url);
        var repoSeguro = urlSegura(repoHref);

        return (
          '<article class="card">' +
            '<div class="card-topo">' +
              '<span class="badge badge-ref">' + escaparHtml(r.ref) + "</span>" +
              '<span class="badge badge-tipo">' + escaparHtml(r.tipo) + "</span>" +
              '<span class="' + metodoCls + '">' + escaparHtml(r.metodo_rotulo) + "</span>" +
              '<span class="badge">' + escaparHtml(esferaTxt) + "</span>" +
              badgeStatus(r.status_norma) +
              '<span class="badge">' + escaparHtml(origemTxt) + "</span>" +
            "</div>" +
            '<h2 class="card-titulo">' + escaparHtml(r.norma_titulo) + "</h2>" +
            '<p class="card-caminho-arquivo">' + escaparHtml(r.norma_arquivo) + "</p>" +
            (dispositivo
              ? '<div class="bloco-trecho"><span class="rotulo-inline">Dispositivo:</span><span class="mono">' + escaparHtml(dispositivo) + "</span></div>"
              : "") +
            '<div class="bloco-trecho"><span class="rotulo-inline">Trecho:</span>' + escaparHtml(r.trecho) + "</div>" +
            '<blockquote class="evidencia"><span class="rotulo-inline">Evidência oficial:</span>' + escaparHtml(r.evidencia) + "</blockquote>" +
            (extras.length ? '<div class="meta-lista">' + extras.join("") + "</div>" : "") +
            '<div class="card-links">' +
              (fonteHref
                ? '<a href="' + escaparHtml(fonteHref) + '" target="_blank" rel="noopener noreferrer">Fonte oficial &#8599;</a>'
                : '<span>Fonte oficial indisponível</span>') +
              (repoSeguro
                ? '<a href="' + escaparHtml(repoSeguro) + '" target="_blank" rel="noopener noreferrer">Arquivo Markdown no repositório &#8599;</a>'
                : '<span>' + escaparHtml(r.norma_arquivo) + "</span>") +
            "</div>" +
          "</article>"
        );
      }

      function atualizar(resetarPagina) {
        if (resetarPagina) paginaAtual = 1;
        var lista = filtrar();
        var total = lista.length;
        var smtCount = 0;
        var porEsfera = {};
        lista.forEach(function (r) {
          if (r.metodo === "SMT") smtCount++;
          porEsfera[r.esfera] = (porEsfera[r.esfera] || 0) + 1;
        });
        var regexCount = total - smtCount;

        elContagem.innerHTML =
          "Mostrando " + formatarNumero(total) + " de " + formatarNumero(registros.length) +
          ' registros confirmados <span class="mudo">(' +
          formatarNumero(smtCount) + " com certificado cvc5 · " +
          formatarNumero(regexCount) + " conferidos na fonte)</span>";

        var chips = [];
        ["federal", "estadual", "municipal"].forEach(function (e) {
          if (porEsfera[e]) {
            var nome = (rotulos.esfera && rotulos.esfera[e]) || e;
            chips.push('<span class="chip">' + escaparHtml(nome) + ": " + formatarNumero(porEsfera[e]) + "</span>");
          }
        });
        elChips.innerHTML = chips.join("");

        var porPagina = parseInt(elPorPagina.value, 10);
        if (!total) {
          elLista.innerHTML =
            '<div class="vazio">' +
              "<p>Nenhum registro confirmado corresponde aos filtros selecionados.</p>" +
              '<button type="button" class="btn" id="btn-vazio-limpar">Limpar filtros</button>' +
            "</div>";
          var bvl = document.getElementById("btn-vazio-limpar");
          if (bvl) bvl.addEventListener("click", limparFiltros);
          elPag.hidden = true;
          return;
        }

        var inicio = 0;
        var fim = total;
        var totalPaginas = 1;
        if (porPagina > 0) {
          totalPaginas = Math.max(1, Math.ceil(total / porPagina));
          if (paginaAtual > totalPaginas) paginaAtual = totalPaginas;
          inicio = (paginaAtual - 1) * porPagina;
          fim = Math.min(total, inicio + porPagina);
        }

        var htmlCards = [];
        for (var i = inicio; i < fim; i++) {
          htmlCards.push(renderizarCard(lista[i]));
        }
        elLista.innerHTML = htmlCards.join("");

        if (porPagina > 0 && totalPaginas > 1) {
          elPag.hidden = false;
          elPagInfo.textContent =
            "Página " + formatarNumero(paginaAtual) + " de " + formatarNumero(totalPaginas) +
            " (" + formatarNumero(inicio + 1) + "–" + formatarNumero(fim) + " de " + formatarNumero(total) + ")";
          btnAnt.disabled = paginaAtual <= 1;
          btnProx.disabled = paginaAtual >= totalPaginas;
        } else {
          elPag.hidden = true;
        }
      }

      function limparFiltros() {
        elBusca.value = "";
        elTipo.value = "";
        elEsfera.value = "";
        elMetodo.value = "";
        elStatus.value = "";
        elOrigem.value = "";
        elOrd.value = "padrao";
        atualizar(true);
      }

      elBusca.addEventListener("input", function () { atualizar(true); });
      [elTipo, elEsfera, elMetodo, elStatus, elOrigem, elOrd, elPorPagina].forEach(function (el) {
        el.addEventListener("change", function () { atualizar(true); });
      });
      document.getElementById("limpar-filtros").addEventListener("click", limparFiltros);
      btnAnt.addEventListener("click", function () {
        if (paginaAtual > 1) {
          paginaAtual--;
          atualizar(false);
          window.scrollTo({ top: 0, behavior: "smooth" });
        }
      });
      btnProx.addEventListener("click", function () {
        paginaAtual++;
        atualizar(false);
        window.scrollTo({ top: 0, behavior: "smooth" });
      });

      var btnTema = document.getElementById("btn-tema");
      btnTema.addEventListener("click", function () {
        var root = document.documentElement;
        var atual = root.getAttribute("data-tema");
        var prefereEscuro = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
        var proximo;
        if (atual === "escuro") proximo = "claro";
        else if (atual === "claro") proximo = "escuro";
        else proximo = prefereEscuro ? "claro" : "escuro";
        root.setAttribute("data-tema", proximo);
        btnTema.setAttribute("aria-pressed", proximo === "escuro" ? "true" : "false");
        btnTema.textContent = proximo === "escuro" ? "Tema claro" : "Tema escuro";
      });

      atualizar(true);
    })();
  </script>
</body>
</html>
"""


def renderizar_arquivos(dados: dict) -> dict[str, str]:
    dados_json = json.dumps(dados, ensure_ascii=False, indent=2) + "\n"
    dados_inline = json.dumps(dados, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html_texto = HTML_TEMPLATE.replace("__DADOS_JSON__", dados_inline)
    return {
        "dados.json": dados_json,
        "index.html": html_texto,
    }


def gerar_arquivos(
    *,
    dourado: Path = DOURADO_PADRAO,
    counts_path: Path | None = COUNTS_PADRAO,
    status_path: Path | None = STATUS_PADRAO,
    csv_path: Path | None = None,
    sqlite_path: Path | None = None,
    repo_url: str = REPO_URL_PADRAO,
) -> dict[str, str]:
    status_map = carregar_status(status_path)
    counts = carregar_counts(counts_path)
    verificar_counts = False
    if csv_path is not None:
        registros = carregar_de_csv(csv_path, status_map)
    elif sqlite_path is not None:
        registros = carregar_de_sqlite(sqlite_path, status_map)
    else:
        registros = carregar_de_dourado(dourado, status_map)
        verificar_counts = counts_path is not None and counts_path.is_file()
    dados = montar_dados(registros, counts, repo_url, verificar_counts=verificar_counts)
    return renderizar_arquivos(dados)


def parse_args(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Gera site estático de erros confirmados.")
    p.add_argument("--dourado", type=Path, default=DOURADO_PADRAO, help="Caminho para verificados.jsonl")
    p.add_argument("--counts", type=Path, default=COUNTS_PADRAO, help="Caminho para results/counts.json")
    p.add_argument("--status", type=Path, default=STATUS_PADRAO, help="Caminho para results/status-normas.json")
    p.add_argument("--csv", type=Path, default=None, help="CSV do exportador de dados abertos (opcional)")
    p.add_argument("--sqlite", type=Path, default=None, help="SQLite do exportador de dados abertos (opcional)")
    p.add_argument("--saida", type=Path, default=SAIDA_PADRAO, help="Diretório de saída (padrão: site/)")
    p.add_argument("--repo-url", default=REPO_URL_PADRAO, help="URL base para arquivos Markdown no repositório")
    p.add_argument("--conferir", action="store_true", help="Confere se a saída em disco bate exatamente com a gerada")
    return p.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    if args.csv is not None and args.sqlite is not None:
        raise SystemExit("Use apenas um entre --csv e --sqlite")
    arquivos = gerar_arquivos(
        dourado=args.dourado,
        counts_path=args.counts,
        status_path=args.status,
        csv_path=args.csv,
        sqlite_path=args.sqlite,
        repo_url=args.repo_url,
    )
    if args.conferir:
        problemas = []
        for nome, conteudo in sorted(arquivos.items()):
            destino = args.saida / nome
            if not destino.is_file() or destino.read_text(encoding="utf-8") != conteudo:
                problemas.append(f"{destino} desatualizado ou ausente; rode scripts/acervo/gerar_site.py")
        for problema in problemas:
            print(problema)
        print(f"site estático: {len(problemas)} problema(s)")
        return 1 if problemas else 0

    args.saida.mkdir(parents=True, exist_ok=True)
    for nome, conteudo in sorted(arquivos.items()):
        destino = args.saida / nome
        destino.write_text(conteudo, encoding="utf-8")
        print(f"gravado {destino}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
