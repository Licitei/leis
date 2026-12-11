#!/usr/bin/env python3
"""Publica os erros confirmados do conjunto dourado e as contagens públicas.

Gera, a partir de arquivos versionados:

- results/erros-confirmados.csv: um registro `confirmado` do dourado por linha;
- ERROS.md: precisão por tipo, método por tipo e a lista de erros confirmados;
- COBERTURA.md: contagem do acervo por esfera, UF e ano (scripts/acervo/cobertura.py);
- results/counts.json: todos os números citados nos READMEs.

Entradas:
- scripts/formal/avaliacao/verificados.jsonl (só leitura);
- results/status-normas.json (situação de cada norma federal na fonte oficial,
  gerado por status_normas.py; falha se faltar norma federal confirmada;
  estaduais e municipais ficam `nao-informada`);
- os arquivos do acervo, para as contagens.

Números nos READMEs: cada número público fica entre marcadores
`<!-- n:CHAVE -->valor<!-- /n -->`, em que CHAVE é um caminho pontuado em
counts.json (ex.: `acervo.normas_total`). `--conferir` regenera tudo em
memória e falha se algum arquivo gerado ou algum marcador divergir, ou se
um marcador apontar para chave inexistente.

Uso:
    exportar_erros.py              # grava os arquivos e preenche os marcadores
    exportar_erros.py --conferir   # só confere; rode antes do merge
"""

from __future__ import annotations

import csv
import io
import json
import re
import sys
from collections import Counter
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "scripts/acervo"))
import cobertura  # noqa: E402

DOURADO = RAIZ / "scripts/formal/avaliacao/verificados.jsonl"
STATUS = RAIZ / "results/status-normas.json"
SAIDA_CSV = RAIZ / "results/erros-confirmados.csv"
SAIDA_COUNTS = RAIZ / "results/counts.json"
SAIDA_ERROS = RAIZ / "ERROS.md"
SAIDA_COBERTURA = RAIZ / "COBERTURA.md"
READMES = [
    RAIZ / "README.md",
    RAIZ / "README.en.md",
    RAIZ / "scripts/formal/README.md",
    RAIZ / "scripts/formal/avaliacao/README.md",
]

VEREDITOS = ("confirmado", "falso-positivo", "erro-de-captura", "inconclusivo")
MARCADOR = re.compile(r"<!-- n:([\w.\-]+) -->(.*?)<!-- /n -->", re.S)

# Como cada tipo de achado é sustentado. "SMT": o Rust emite uma fórmula que o
# cvc5 certifica. "regex": parser e expressões regulares, com testes e
# conferência manual na fonte oficial (dourado). O alcance de cada camada
# (inclusive o que o Kani prova) está em scripts/formal/README.md; o Kani não
# prova nenhum achado, por isso não aparece como método.
METODO = {
    "condicao-impossivel": "SMT",
    "faixas-lacuna": "SMT",
    "faixas-sobreposicao": "SMT",
    "faixas-lacuna-fronteira": "SMT",
    "faixas-sobreposicao-fronteira": "SMT",
}
METODO_DESCRICAO = {
    "SMT": "certificado do cvc5 para a conta, mais conferência manual na fonte oficial",
    "regex": "regex/parser + testes + conferência manual na fonte oficial; sem certificado",
}
COLUNAS = [
    "ref", "tipo", "esfera", "norma", "trecho", "evidencia", "fonte_url",
    "introduzido_por", "palavras_por", "corrigido_depois", "origem", "metodo", "status_norma",
]


def metodo(tipo: str) -> str:
    return METODO.get(tipo, "regex")


def carregar_dourado() -> list[dict]:
    return [json.loads(l) for l in DOURADO.read_text(encoding="utf-8").splitlines() if l.strip()]


def carregar_status() -> dict[str, str]:
    normas = json.loads(STATUS.read_text(encoding="utf-8"))["normas"]
    return {k: v["situacao"] for k, v in normas.items()}


def preenchido(r: dict, campo: str) -> bool:
    v = r.get(campo)
    if isinstance(v, str):
        v = v.strip()
        return bool(v) and not (campo == "corrigido_depois" and v == "desconhecido")
    return v is not None


def contar(registros: list[dict], acervo: dict, status: dict[str, str]) -> dict:
    conf = [r for r in registros if r["veredito"] == "confirmado"]
    chave = lambda r: (r["tipo"], r["norma_arquivo"], r["trecho"])  # noqa: E731
    tipos = sorted({r["tipo"] for r in registros})
    por_tipo = {
        t: {v: sum(1 for r in registros if r["tipo"] == t and r["veredito"] == v) for v in VEREDITOS}
        for t in tipos
    }
    for t, d in por_tipo.items():
        d["total"] = sum(d[v] for v in VEREDITOS)
        d["confirmados_unicos"] = len({chave(r) for r in conf if r["tipo"] == t})
        d["metodo"] = metodo(t)
    campos = ["fonte_url", "evidencia", "introduzido_por", "palavras_por", "corrigido_depois", "origem"]
    return {
        "acervo": acervo,
        "dourado": {
            "registros": len(registros),
            "registros_unicos": len({chave(r) for r in registros}),
            "por_veredito": {v: sum(1 for r in registros if r["veredito"] == v) for v in VEREDITOS},
            "por_tipo": por_tipo,
        },
        "erros_confirmados": {
            "registros": len(conf),
            "unicos": len({chave(r) for r in conf}),
            "por_tipo": {t: por_tipo[t]["confirmado"] for t in tipos if por_tipo[t]["confirmado"]},
            "por_esfera": dict(sorted(Counter(r["esfera"] for r in conf).items())),
            "por_metodo": dict(sorted(Counter(metodo(r["tipo"]) for r in conf).items())),
            "por_origem": dict(sorted(Counter(r.get("origem") or "sem origem" for r in conf).items())),
            "por_palavras_por": dict(
                sorted(Counter(r.get("palavras_por") or "nao-determinado" for r in conf).items())
            ),
            "cobertura_campos": {c: sum(1 for r in conf if preenchido(r, c)) for c in campos},
            "status_norma": dict(
                sorted(Counter(status.get(r["norma_arquivo"], "nao-informada") for r in conf).items())
            ),
        },
    }


def linhas_csv(registros: list[dict], status: dict[str, str]) -> list[dict]:
    out = []
    for r in registros:
        if r["veredito"] != "confirmado":
            continue
        out.append({
            "ref": f"{r['tipo']}:{r['id']}",
            "tipo": r["tipo"],
            "esfera": r["esfera"],
            "norma": r["norma_arquivo"],
            "trecho": r["trecho"],
            "evidencia": r.get("evidencia") or "",
            "fonte_url": r.get("fonte_url") or "",
            "introduzido_por": r.get("introduzido_por") or "",
            "palavras_por": r.get("palavras_por") or "nao-determinado",
            "corrigido_depois": "" if r.get("corrigido_depois") in (None, "desconhecido") else r["corrigido_depois"],
            "origem": r.get("origem") or "",
            "metodo": metodo(r["tipo"]),
            "status_norma": status.get(r["norma_arquivo"], "nao-informada"),
        })
    return out


def gerar_csv(linhas: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLUNAS, lineterminator="\n")
    w.writeheader()
    w.writerows(linhas)
    return buf.getvalue()


fmt = cobertura.fmt


def celula(s: str, limite: int = 0) -> str:
    s = " ".join(str(s).split()).replace("|", "\\|")
    if limite and len(s) > limite:
        s = s[: limite - 1] + "…"
    return s


def gerar_erros_md(c: dict, linhas: list[dict]) -> str:
    d, e = c["dourado"], c["erros_confirmados"]
    pv = d["por_veredito"]
    out = [
        "# Erros confirmados no acervo",
        "",
        "<!-- Gerado por scripts/formal/exportar_erros.py. Não edite à mão. -->",
        "",
        "Erros que o verificador (`scripts/formal`) apontou e que foram conferidos à mão na",
        "fonte oficial. A fonte é o conjunto dourado",
        "[`scripts/formal/avaliacao/verificados.jsonl`](scripts/formal/avaliacao/verificados.jsonl);",
        "a mesma lista está em [`results/erros-confirmados.csv`](results/erros-confirmados.csv).",
        "",
        "## O que cada contagem significa",
        "",
        f"- **{fmt(d['registros'])} registros** no dourado: {fmt(pv['confirmado'])} confirmados, "
        f"{fmt(pv['falso-positivo'])} falsos positivos, {fmt(pv['erro-de-captura'])} erros de captura "
        f"(o erro está na cópia local, não na fonte) e {fmt(pv['inconclusivo'])} inconclusivos.",
        f"- **{fmt(e['registros'])} registros confirmados** correspondem a **{fmt(e['unicos'])} casos únicos** "
        "pela chave (tipo, arquivo, trecho), que é a contagem do `avaliar`.",
        "- A tabela de precisão mede só o dourado, uma amostra revisada; não é a precisão sobre todos os",
        "  achados da varredura.",
        "",
        "## Como cada tipo é sustentado",
        "",
    ]
    for m, desc in METODO_DESCRICAO.items():
        out.append(f"- **{m}**: {desc}.")
    out += [
        "",
        "O que cada camada prova e o que fica sem prova: "
        "[`scripts/formal/README.md`](scripts/formal/README.md#o-que-fica-sem-prova).",
    ]
    out += [
        "",
        "## Precisão por tipo no dourado",
        "",
        "| Tipo | Método | Confirmado | Falso positivo | Erro de captura | Inconclusivo | Total | Confirmado / (confirmado + falso positivo) |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for t, x in d["por_tipo"].items():
        decididos = x["confirmado"] + x["falso-positivo"]  # sem captura/inconclusivo
        taxa = f"{100 * x['confirmado'] / decididos:.0f}%" if decididos else ""
        out.append(
            f"| `{t}` | {x['metodo']} | {x['confirmado']} | {x['falso-positivo']} | "
            f"{x['erro-de-captura']} | {x['inconclusivo']} | {x['total']} | {taxa} |"
        )
    out.append(
        f"| **total** | | **{pv['confirmado']}** | **{pv['falso-positivo']}** | "
        f"**{pv['erro-de-captura']}** | **{pv['inconclusivo']}** | **{d['registros']}** | |"
    )
    out += [
        "",
        "A última coluna exclui erro de captura e inconclusivo: o erro de captura não diz se a regra",
        "acertou sobre a lei, só que a cópia local estava errada. Tipos sem registro decidido ficam vazios.",
        "",
        "## Proveniência",
        "",
        f"Cobertura dos campos nos {fmt(e['registros'])} registros confirmados:",
        "",
        "| Campo | Preenchido |",
        "|---|---:|",
    ]
    for campo, n in e["cobertura_campos"].items():
        out.append(f"| `{campo}` | {n} |")
    out += [
        "",
        "`introduzido_por` e `corrigido_depois` só são preenchidos a partir da fonte: de uma nota",
        "\"(Redação dada pela …)\" / \"(Revogado pela …)\" no próprio dispositivo ou da conferência",
        "registrada no dourado. Sem nota, ficam vazios. `origem` é `lei` quando a evidência afirma",
        "que o erro está na publicação oficial; fica vazio quando a fonte não permite saber. Erro de",
        "conversão (a cópia local errou e a fonte oficial não) não entra nesta lista: fica no dourado",
        f"com veredito `erro-de-captura` ({fmt(pv['erro-de-captura'])} registros).",
        "",
        "### Autoria das palavras (`palavras_por`)",
        "",
        "| Classificação | Registros confirmados |",
        "|---|---:|",
    ]
    for classe, n in e["por_palavras_por"].items():
        out.append(f"| `{classe}` | {n} |")
    out += [
        "",
        "`palavras_por` distingue quando as palavras do trecho vêm da `redacao-original` da própria norma",
        "(comprovada positivamente por publicação original, diário oficial, `introduzido_por` identificando",
        "inequivocamente a própria norma ou evidência explícita de texto/publicação original) ou de",
        "`ato-alterador` posterior (comprovado por nota editorial de redação/inclusão ou `introduzido_por`",
        "apontando para ato alterador sem conflito com prova de edição original). Casos sem prova positiva",
        "no próprio dispositivo/edição — inclusive compilações sem nota no dispositivo — ficam em",
        "`nao-determinado`.",
        "",
        "## Situação da norma",
        "",
        "`status_norma` vem de [`results/status-normas.json`](results/status-normas.json), gerado por",
        "`scripts/formal/status_normas.py` com a URL e a data de cada consulta. Federais: dados abertos do",
        "Senado; `revogada` quando o campo `situacao` é R (a declaração de revogação fica em `senado_vide`),",
        "`vigencia-encerrada` quando o Senado registra \"Declaração de Vigência Encerrada\",",
        "`sem-revogacao-expressa` quando não registra nenhum dos dois (o Senado não afirma vigência).",
        "Estaduais e municipais: `nao-informada`, sem consulta. Erro em norma revogada continua erro da fonte oficial.",
        "",
        "| Situação | Registros confirmados |",
        "|---|---:|",
    ]
    for s, n in e["status_norma"].items():
        out.append(f"| `{s}` | {n} |")
    out += [
        "",
        "## Lista",
        "",
        "| Ref | Tipo | Esfera | Norma | Trecho | Fonte | Introduzido por | Palavras por | Corrigido depois | Origem | Método | Status da norma |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for l in linhas:
        fonte = f"[fonte]({l['fonte_url']})" if l["fonte_url"] else ""
        out.append(
            f"| {l['ref']} | `{l['tipo']}` | {l['esfera']} | [{celula(Path(l['norma']).stem)}]({l['norma']}) | "
            f"{celula(l['trecho'], 160)} | {fonte} | {celula(l['introduzido_por'], 80)} | {l['palavras_por']} | "
            f"{celula(l['corrigido_depois'], 80)} | {l['origem']} | {l['metodo']} | {l['status_norma']} |"
        )
    out += ["", "A evidência completa de cada registro está no CSV e no dourado."]
    return "\n".join(out) + "\n"


def valor_da_chave(c: dict, chave: str):
    v = c
    for parte in chave.split("."):
        if not isinstance(v, dict) or parte not in v:
            raise KeyError(chave)
        v = v[parte]
    return v


def conferir_marcadores(c: dict) -> list[str]:
    problemas = []
    for readme in READMES:
        if not readme.is_file():
            continue
        texto = readme.read_text(encoding="utf-8")
        for m in MARCADOR.finditer(texto):
            chave, atual = m.group(1), m.group(2)
            try:
                v = valor_da_chave(c, chave)
            except KeyError:
                problemas.append(f"{readme.relative_to(RAIZ)}: chave inexistente em counts.json: {chave}")
                continue
            if not isinstance(v, int):
                problemas.append(f"{readme.relative_to(RAIZ)}: {chave} não é número")
                continue
            if atual not in (fmt(v), f"{v:,}", str(v)):
                problemas.append(
                    f"{readme.relative_to(RAIZ)}: {chave} diz {atual!r}, a contagem gerada dá {fmt(v)}"
                )
    return problemas


def preencher_marcadores(c: dict) -> None:
    """Reescreve o valor de cada marcador com a contagem gerada."""
    for readme in READMES:
        if not readme.is_file():
            continue
        texto = readme.read_text(encoding="utf-8")

        def troca(m: re.Match) -> str:
            try:
                v = valor_da_chave(c, m.group(1))
            except KeyError:
                return m.group(0)
            return f"<!-- n:{m.group(1)} -->{fmt(v) if isinstance(v, int) else m.group(2)}<!-- /n -->"

        novo = MARCADOR.sub(troca, texto)
        if novo != texto:
            readme.write_text(novo, encoding="utf-8")
            print(f"marcadores atualizados em {readme.relative_to(RAIZ)}")


def gerar() -> dict[Path, str]:
    registros = carregar_dourado()
    status = carregar_status()
    faltam = {r["norma_arquivo"] for r in registros if r["veredito"] == "confirmado"}
    faltam = sorted(n for n in faltam if n.startswith("federal/") and n not in status)
    if faltam:
        raise SystemExit(f"{STATUS.relative_to(RAIZ)} sem {', '.join(faltam)}; rode scripts/formal/status_normas.py")
    acervo = cobertura.contar_acervo(RAIZ)
    c = contar(registros, acervo, status)
    linhas = linhas_csv(registros, status)
    return {
        SAIDA_COUNTS: json.dumps(c, ensure_ascii=False, indent=2) + "\n",
        SAIDA_CSV: gerar_csv(linhas),
        SAIDA_ERROS: gerar_erros_md(c, linhas),
        SAIDA_COBERTURA: cobertura.renderizar(acervo),
    }


def main(argv: list[str]) -> int:
    arquivos = gerar()
    if "--conferir" in argv:
        problemas = []
        for p, conteudo in arquivos.items():
            if not p.is_file() or p.read_text(encoding="utf-8") != conteudo:
                problemas.append(f"{p.relative_to(RAIZ)} desatualizado; rode scripts/formal/exportar_erros.py")
        problemas += conferir_marcadores(json.loads(arquivos[SAIDA_COUNTS]))
        for x in problemas:
            print(x)
        print(f"contagens públicas: {len(problemas)} problema(s)")
        return 1 if problemas else 0
    for p, conteudo in arquivos.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(conteudo, encoding="utf-8")
        print(f"gravado {p.relative_to(RAIZ)}")
    preencher_marcadores(json.loads(arquivos[SAIDA_COUNTS]))
    problemas = conferir_marcadores(json.loads(arquivos[SAIDA_COUNTS]))
    for x in problemas:
        print(x)
    return 1 if problemas else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
