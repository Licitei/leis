#!/usr/bin/env python3
"""Gera e confere o catálogo de níveis de garantia por afirmação (NIVEIS.md e results/niveis.json).

Lê diretamente os arquivos reais do repositório (Lean, Aeneas/Refinamento,
Kani em Rust, contagens e tabela do verificador, conjunto dourado e revisões de IA
quando existirem) e aplica guardas contra superdeclaração de prova ou confusão
entre revisão por IA e prova / revisão humana ou jurídica.

Uso:
    python3 scripts/formal/gerar_niveis.py
    python3 scripts/formal/gerar_niveis.py --conferir
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
SAIDA_MD = Path("NIVEIS.md")
SAIDA_JSON = Path("results/niveis.json")

CATALOGO_NIVEIS: tuple[dict[str, object], ...] = (
    {
        "id": "kernel-lean",
        "ordem": 1,
        "prova": True,
        "titulo": "Kernel Lean 4 (modelos escritos à mão)",
        "garantia": (
            "Dedução checada pelo kernel do Lean 4 sobre modelos escritos à mão em "
            "`scripts/formal/lean/Formal/*.lean` (sem `sorry` nem `native_decide`). "
            "Não prova que o modelo corresponde ao texto legal."
        ),
    },
    {
        "id": "kernel-lean+aeneas",
        "ordem": 2,
        "prova": True,
        "titulo": "Kernel Lean 4 + Aeneas (refinamento Rust -> Lean)",
        "garantia": (
            "Dedução no kernel do Lean 4 sobre a tradução Charon/Aeneas de "
            "`scripts/formal/nucleo-legal/src/lib.rs` em `Refinamento.lean` "
            "(incluindo os teoremas de refinamento e os lemas auxiliares do arquivo): "
            "prova que as funções puras traduzidas terminam sem overflow e coincidem "
            "com as definições de `Formal.Nucleo` e `Formal.Lindb` nas faixas declaradas. "
            "Confia em Charon, Aeneas, rustc e LLVM, e não cobre a fidelidade do modelo ao texto."
        ),
    },
    {
        "id": "cvc5",
        "ordem": 3,
        "prova": True,
        "titulo": "Solver SMT cvc5 (certificado QF_LIA)",
        "garantia": (
            "Fórmula SMT-LIB 2 (`QF_LIA`) emitida pelo Rust para `condicao-impossivel` "
            "(`unsat`) e `faixas-*` (`sat` com testemunha) e revalidada pelo `cvc5`. "
            "Certifica a conta emitida, não a extração ou leitura do texto."
        ),
    },
    {
        "id": "kani",
        "ordem": 4,
        "prova": True,
        "titulo": "Model checker Kani (aritmética e faixas em Rust)",
        "garantia": (
            "Harnesses `#[kani::proof]` em `scripts/formal/src/nucleo.rs` para aritmética "
            "de datas, algarismos romanos, reais e intervalos dentro dos domínios "
            "assumidos em cada harness. Não prova regexes, parsers nem leitura de texto."
        ),
    },
    {
        "id": "conferido-na-fonte",
        "ordem": 5,
        "prova": False,
        "titulo": "Conferido na fonte oficial (conjunto dourado)",
        "garantia": (
            "Não é prova formal: detecção por regex/parser com casos confirmados "
            "manualmente na fonte oficial em `scripts/formal/avaliacao/verificados.jsonl`. "
            "A cobertura fora dos casos conferidos não é garantida."
        ),
    },
    {
        "id": "teste",
        "ordem": 6,
        "prova": False,
        "titulo": "Suíte de testes e checagens mecânicas",
        "garantia": (
            "Não é prova formal: sustentado por testes automatizados, fixtures e "
            "checagens determinísticas, ainda sem registros `confirmado` no conjunto dourado."
        ),
    },
    {
        "id": "revisado-por-ia",
        "ordem": 7,
        "prova": False,
        "titulo": "Revisado por IA (duas leituras independentes A e B conforme)",
        "garantia": (
            "Não é prova formal e não é revisão humana nem revisão jurídica: exige duas "
            "leituras independentes (`A` e `B`) com veredito `conforme` registradas em "
            "`scripts/formal/avaliacao/revisoes.jsonl`. Sem as duas leituras `conforme`, "
            "nenhum item recebe este nível."
        ),
    },
)

NIVEIS_VALIDOS = frozenset(str(c["id"]) for c in CATALOGO_NIVEIS)
NIVEIS_PROVA = frozenset(str(c["id"]) for c in CATALOGO_NIVEIS if c["prova"])
NIVEIS_NAO_PROVA = NIVEIS_VALIDOS - NIVEIS_PROVA

RE_TEOREMA_LEAN = re.compile(
    r"^[ \t]*(?:@\[[^\]]*\]\s*)*(?:(private|protected)[ \t]+)?(theorem|lemma)[ \t]+([A-Za-z0-9_.']+)",
    re.M,
)
RE_KANI_PROOF_FN = re.compile(
    r"#\[kani::proof\](?:\s*#\[[^\]]+\])*\s*(?:pub\s+)?(?:const\s+)?fn\s+([A-Za-z0-9_]+)"
)
RE_KANI_MACRO_DEF = re.compile(
    r"macro_rules!\s+([A-Za-z0-9_]+)\s*\{(.*?)\n\s*\}",
    re.S,
)
RE_BACKTICK = re.compile(r"`([a-z0-9][a-z0-9-]*)`")
RE_PROVA_PALAVRA = re.compile(
    r"\b(prova|provas|provam|provamos|provado|provada|provados|provadas|proof|proofs|proved|proven|provable|proves|prove)\b",
    re.I,
)
RE_REV_HUMANA_JURIDICA = re.compile(
    r"\b(revis[aã]o\s+humana|revis[aã]o\s+jur[ií]dica|human\s+review|legal\s+review|parecer\s+jur[ií]dico)\b",
    re.I,
)
RE_NEGACAO = re.compile(
    r"\b(n[aã]o|nem|nunca|jamais|sem|not|never|neither|nor|no|without|fora\s+de|exclu\w*)\b",
    re.I,
)
RE_TIERS_PROVA_CANONICOS = re.compile(
    r"\b(kernel-lean\+aeneas|kernel-lean|cvc5|kani)\b",
    re.I,
)
RE_TIERS_PROVA_TEXTO = re.compile(
    r"\b(kernel-lean\+aeneas|kernel-lean|kernel|lean\s*4?|aeneas|cvc5|kani)\b",
    re.I,
)
RE_CODIGO_PL = re.compile(r'"(pl-[a-z0-9-]+)"')
RE_META_NEGADO = re.compile(
    r"\bwhat\s+is\s+and\s+is\s+not\s+proved\b",
    re.I,
)
RE_NAO_PROVA_ENTIDADES_BASE = (
    "conferido-na-fonte",
    "teste",
    "revisado-por-ia",
    "revisado por ia",
    "revisão por ia",
    "revisao por ia",
    "regex",
    "expressões regulares",
    "expressoes regulares",
    "regular expressions",
    "parser",
    "conjunto dourado",
    "dourado",
    "golden set",
    "conferência manual",
    "conferencia manual",
    "conferência na fonte",
    "conferencia na fonte",
    "checked by hand",
    "manual check",
)


def remover_comentarios_lean(texto: str) -> str:
    """Remove comentários de bloco aninhados (/- ... -/), linha (--) e strings em Lean, preservando quebras de linha."""
    out: list[str] = []
    i = 0
    n = len(texto)
    depth = 0
    in_str = False
    while i < n:
        if depth > 0:
            if texto[i : i + 2] == "/-":
                depth += 1
                i += 2
            elif texto[i : i + 2] == "-/":
                depth -= 1
                i += 2
            else:
                if texto[i] == "\n":
                    out.append("\n")
                i += 1
        elif in_str:
            if texto[i] == "\\" and i + 1 < n:
                if texto[i + 1] == "\n":
                    out.append("\n")
                i += 2
            elif texto[i] == '"':
                in_str = False
                i += 1
            else:
                if texto[i] == "\n":
                    out.append("\n")
                i += 1
        else:
            if texto[i : i + 2] == "/-":
                depth = 1
                i += 2
            elif texto[i : i + 2] == "--":
                while i < n and texto[i] != "\n":
                    i += 1
            elif texto[i] == '"':
                in_str = True
                i += 1
            else:
                out.append(texto[i])
                i += 1
    return "".join(out)


def extrair_teoremas_lean(arquivo: Path, raiz: Path, nivel: str, categoria: str) -> list[dict[str, object]]:
    if not arquivo.is_file():
        return []
    limpo = remover_comentarios_lean(arquivo.read_text(encoding="utf-8"))
    rel = arquivo.relative_to(raiz).as_posix()
    itens: list[dict[str, object]] = []
    for m in RE_TEOREMA_LEAN.finditer(limpo):
        vis = m.group(1) or "public"
        nome = m.group(3)
        linha = limpo[: m.start(2)].count("\n") + 1
        item: dict[str, object] = {
            "id": f"{arquivo.stem}.{nome}",
            "nome": nome,
            "categoria": categoria,
            "nivel": nivel,
            "prova": nivel in NIVEIS_PROVA,
            "fonte": f"{rel}:{linha}",
            "visibilidade": vis,
        }
        itens.append(item)
    return itens


def extrair_harnesses_kani(arquivo: Path, raiz: Path) -> list[dict[str, object]]:
    if not arquivo.is_file():
        return []
    texto = arquivo.read_text(encoding="utf-8")
    rel = arquivo.relative_to(raiz).as_posix()

    # Identifica macros definidas com #[kani::proof] no corpo
    macros_kani: list[str] = []
    spans_macro: list[tuple[int, int]] = []
    for m in RE_KANI_MACRO_DEF.finditer(texto):
        spans_macro.append((m.start(), m.end()))
        if "#[kani::proof]" in m.group(2):
            macros_kani.append(m.group(1))

    def dentro_de_macro(pos: int) -> bool:
        return any(ini <= pos < fim for ini, fim in spans_macro)

    achados: list[tuple[int, str]] = []
    for m in RE_KANI_PROOF_FN.finditer(texto):
        if dentro_de_macro(m.start()):
            continue
        linha = texto[: m.start()].count("\n") + 1
        achados.append((linha, m.group(1)))

    for macro_nome in macros_kani:
        re_inv = re.compile(rf"\b{re.escape(macro_nome)}!\(\s*([A-Za-z0-9_]+)\b")
        for m in re_inv.finditer(texto):
            if dentro_de_macro(m.start()):
                continue
            linha = texto[: m.start()].count("\n") + 1
            achados.append((linha, m.group(1)))

    achados.sort(key=lambda x: (x[0], x[1]))
    return [
        {
            "id": nome,
            "nome": nome,
            "categoria": "harness-kani",
            "nivel": "kani",
            "prova": True,
            "fonte": f"{rel}:{linha}",
        }
        for linha, nome in achados
    ]


def extrair_tipos_readme_formal(readme_formal: Path) -> dict[str, int]:
    """Extrai os tipos de achado da tabela 'O que é checado' de scripts/formal/README.md."""
    tipos: dict[str, int] = {}
    if not readme_formal.is_file():
        return tipos
    linhas = readme_formal.read_text(encoding="utf-8").splitlines()
    em_tabela = False
    for num, linha in enumerate(linhas, 1):
        if linha.startswith("## O que é checado"):
            em_tabela = True
            continue
        if em_tabela and linha.startswith("## "):
            break
        if not em_tabela or not linha.startswith("|"):
            continue
        colunas = [c.strip() for c in linha.strip("|").split("|")]
        if len(colunas) < 2 or colunas[0].startswith("---") or colunas[0] == "O que aponta":
            continue
        for tipo in RE_BACKTICK.findall(colunas[1]):
            tipos.setdefault(tipo, num)
    return tipos


def carregar_confirmados_por_tipo(raiz: Path) -> tuple[set[str], set[str]]:
    """Retorna (todos_tipos_em_counts_e_dourado, tipos_com_confirmados)."""
    todos: set[str] = set()
    confirmados: set[str] = set()

    counts_path = raiz / "results/counts.json"
    if counts_path.is_file():
        counts = json.loads(counts_path.read_text(encoding="utf-8"))
        for t, info in counts.get("dourado", {}).get("por_tipo", {}).items():
            todos.add(t)
            if isinstance(info, dict) and int(info.get("confirmado", 0)) > 0:
                confirmados.add(t)
        for t, n in counts.get("erros_confirmados", {}).get("por_tipo", {}).items():
            todos.add(t)
            if int(n) > 0:
                confirmados.add(t)

    dourado_path = raiz / "scripts/formal/avaliacao/verificados.jsonl"
    if dourado_path.is_file():
        for linha in dourado_path.read_text(encoding="utf-8").splitlines():
            if not linha.strip():
                continue
            reg = json.loads(linha)
            t = reg.get("tipo")
            if t:
                todos.add(t)
                if reg.get("veredito") == "confirmado":
                    confirmados.add(t)

    return todos, confirmados


def extrair_codigos_lint_pl(raiz: Path) -> list[dict[str, object]]:
    """Extrai códigos de diagnóstico `pl-*` de scripts/formal/src/lint_pl.rs (nível 'teste')."""
    arq = raiz / "scripts/formal/src/lint_pl.rs"
    if not arq.is_file():
        return []
    linhas = arq.read_text(encoding="utf-8").splitlines()
    primeira_linha: dict[str, int] = {}
    for num, linha in enumerate(linhas, 1):
        if re.match(r"^\s*mod\s+tests\b", linha):
            break
        for m in RE_CODIGO_PL.finditer(linha):
            primeira_linha.setdefault(m.group(1), num)
    return [
        {
            "id": cod,
            "nome": cod,
            "categoria": "tipo-achado",
            "nivel": "teste",
            "prova": False,
            "fonte": f"scripts/formal/src/lint_pl.rs:{linha}",
        }
        for cod, linha in sorted(primeira_linha.items())
    ]


def extrair_ferramentas(raiz: Path) -> list[dict[str, object]]:
    """Descobre binários e scripts centrais de verificação em scripts/formal/ (nível 'teste')."""
    candidatos = [
        ("formal", raiz / "scripts/formal/src/main.rs"),
        ("lint-pl", raiz / "scripts/formal/src/lint_pl.rs"),
        ("dispositivos", raiz / "scripts/formal/src/bin/dispositivos.rs"),
        ("avaliar", raiz / "scripts/formal/src/bin/avaliar.rs"),
        ("revalidar_smt2.py", raiz / "scripts/formal/revalidar_smt2.py"),
        ("exportar_erros.py", raiz / "scripts/formal/exportar_erros.py"),
        ("verificar_ponte_lean.py", raiz / "scripts/formal/verificar_ponte_lean.py"),
        ("lean-aeneas/gerar.py", raiz / "scripts/formal/lean-aeneas/gerar.py"),
        ("conferir_revisoes.py", raiz / "scripts/formal/avaliacao/conferir_revisoes.py"),
        ("preencher_proveniencia.py", raiz / "scripts/formal/avaliacao/preencher_proveniencia.py"),
        ("gerar_niveis.py", raiz / "scripts/formal/gerar_niveis.py"),
        ("gerar_regras_pt.py", raiz / "scripts/formal/gerar_regras_pt.py"),
        ("demo_lint_pl.py", raiz / "scripts/formal/demo_lint_pl.py"),
        ("conferir_docs.py", raiz / "scripts/formal/testes/conferir_docs.py"),
    ]
    out: list[dict[str, object]] = []
    for nome, arq in candidatos:
        if arq.is_file():
            out.append(
                {
                    "id": nome,
                    "nome": nome,
                    "categoria": "ferramenta",
                    "nivel": "teste",
                    "prova": False,
                    "fonte": arq.relative_to(raiz).as_posix(),
                }
            )
    return out


def _familia_modelo(modelo: str) -> str:
    s = modelo.strip().lower()
    if "/" in s:
        s = s.rsplit("/", 1)[-1]
    s = re.split(r"[#:]", s, maxsplit=1)[0].strip()
    for pref, fam in (
        ("gpt", "openai"),
        ("openai", "openai"),
        ("deepseek", "deepseek"),
        ("gemini", "gemini"),
        ("claude", "claude"),
        ("anthropic", "claude"),
        ("grok", "grok"),
        ("llama", "llama"),
        ("qwen", "qwen"),
        ("mistral", "mistral"),
    ):
        if s == pref or re.match(rf"^{re.escape(pref)}(?:[-_.\d]|$)", s):
            return fam
    return re.split(r"[-_.\s]+", s, maxsplit=1)[0] if s else ""


def carregar_revisoes_ia(path: Path) -> dict[str, dict[str, object]]:
    """Carrega revisoes.jsonl e avalia quais itens têm duas leituras independentes A e B conforme.

    Independência exige evidência explícita em ambas as leituras A e B:
    - `reviewer_model` (ou `modelo`) informado em A e B com modelos e famílias distintas
      entre si (e fora da família autoral `gemini`), OU
    - `sessao`/`execucao` distintos e não vazios em A e B (quando presente, ainda
      rejeitando sobreposição ou modelos da mesma família / `gemini`).
    Leituras sem nenhum identificador de independência (sem `reviewer_model` e sem
    `sessao`/`execucao`) NUNCA qualificam `revisado-por-ia`.
    """
    por_item: dict[str, dict[str, object]] = {}
    if not path.is_file():
        return por_item

    linhas = path.read_text(encoding="utf-8").splitlines()
    for num, raw in enumerate(linhas, 1):
        if not raw.strip():
            continue
        reg = json.loads(raw)
        item = reg.get("id_regra") or reg.get("item") or reg.get("id") or reg.get("regra")
        if not item or not isinstance(item, str):
            continue
        estado = por_item.setdefault(
            item,
            {
                "A": [],
                "B": [],
                "sessoes_A": set(),
                "sessoes_B": set(),
                "modelos_A": set(),
                "modelos_B": set(),
                "familias_A": set(),
                "familias_B": set(),
                "independente_invalida": False,
                "linhas": [],
            },
        )
        estado["linhas"].append(num)

        leituras_obj = reg.get("leituras")
        if isinstance(leituras_obj, dict):
            pares = [
                (k, v if isinstance(v, dict) else {"veredito": v})
                for k, v in leituras_obj.items()
            ]
        else:
            pares = [(reg.get("leitura"), reg)]

        for papel, dados in pares:
            if papel not in ("A", "B"):
                continue
            veredito = str(dados.get("veredito", "")).strip()
            estado[papel].append(veredito)
            if dados.get("independente") is False or reg.get("independente") is False:
                estado["independente_invalida"] = True
            rtype = dados.get("reviewer_type") or reg.get("reviewer_type")
            if rtype is not None and rtype != "ia":
                estado["independente_invalida"] = True
            sessao = dados.get("sessao") or dados.get("execucao")
            modelo = dados.get("reviewer_model") or dados.get("modelo")
            if sessao and isinstance(sessao, str) and sessao.strip():
                estado[f"sessoes_{papel}"].add(sessao.strip())
            if modelo and isinstance(modelo, str) and modelo.strip():
                m_str = modelo.strip().lower()
                fam = _familia_modelo(m_str)
                estado[f"modelos_{papel}"].add(m_str)
                if fam:
                    estado[f"familias_{papel}"].add(fam)
                    if fam == "gemini":
                        estado["independente_invalida"] = True
            if not (sessao and str(sessao).strip()) and not (modelo and str(modelo).strip()):
                estado["independente_invalida"] = True

    resultado: dict[str, dict[str, object]] = {}
    for item, est in sorted(por_item.items()):
        leituras_a = est["A"]
        leituras_b = est["B"]
        sessoes_a = est["sessoes_A"]
        sessoes_b = est["sessoes_B"]
        modelos_a = est["modelos_A"]
        modelos_b = est["modelos_B"]
        familias_a = est["familias_A"]
        familias_b = est["familias_B"]
        sobreposicao_sessao = bool(sessoes_a & sessoes_b)
        sobreposicao_modelo = bool(modelos_a & modelos_b) or bool(familias_a & familias_b)
        tem_evidencia_indep = (
            (bool(modelos_a) and bool(modelos_b) and not sobreposicao_modelo)
            or (bool(sessoes_a) and bool(sessoes_b) and not sobreposicao_sessao and not sobreposicao_modelo)
        )
        qualificado = (
            bool(leituras_a)
            and bool(leituras_b)
            and all(v == "conforme" for v in leituras_a)
            and all(v == "conforme" for v in leituras_b)
            and not est["independente_invalida"]
            and not sobreposicao_sessao
            and not sobreposicao_modelo
            and tem_evidencia_indep
        )
        resultado[item] = {
            "item": item,
            "qualificado": qualificado,
            "leituras_A": leituras_a,
            "leituras_B": leituras_b,
            "linhas": est["linhas"],
        }
    return resultado


def nivel_tipo_achado(tipo: str, tipos_confirmados: set[str]) -> str:
    if tipo == "condicao-impossivel" or tipo.startswith("faixas-"):
        return "cvc5"
    if tipo in tipos_confirmados:
        return "conferido-na-fonte"
    return "teste"


def coletar_inventario(raiz: Path = RAIZ) -> dict[str, object]:
    itens: list[dict[str, object]] = []

    # 1. Teoremas Lean em Formal/*.lean -> kernel-lean
    formal_dir = raiz / "scripts/formal/lean/Formal"
    if formal_dir.is_dir():
        for arq in sorted(formal_dir.glob("*.lean")):
            itens.extend(extrair_teoremas_lean(arq, raiz, "kernel-lean", "teorema-lean"))

    # 2. Teoremas de refinamento Aeneas -> kernel-lean+aeneas
    ref_arq = raiz / "scripts/formal/lean-aeneas/Refinamento.lean"
    itens.extend(extrair_teoremas_lean(ref_arq, raiz, "kernel-lean+aeneas", "teorema-refinamento"))

    # 3. Harnesses Kani em scripts/formal/src/nucleo.rs -> kani
    nucleo_rs = raiz / "scripts/formal/src/nucleo.rs"
    itens.extend(extrair_harnesses_kani(nucleo_rs, raiz))

    # 4. Tipos de achado em results/counts.json e scripts/formal/README.md
    readme_formal = raiz / "scripts/formal/README.md"
    linhas_readme = extrair_tipos_readme_formal(readme_formal)
    todos_counts, tipos_confirmados = carregar_confirmados_por_tipo(raiz)
    todos_tipos = sorted(set(linhas_readme.keys()) | todos_counts)
    for tipo in todos_tipos:
        nivel = nivel_tipo_achado(tipo, tipos_confirmados)
        fontes: list[str] = []
        if tipo in todos_counts and (raiz / "results/counts.json").is_file():
            fontes.append("results/counts.json")
        if tipo in linhas_readme:
            fontes.append(f"scripts/formal/README.md:{linhas_readme[tipo]}")
        itens.append(
            {
                "id": tipo,
                "nome": tipo,
                "categoria": "tipo-achado",
                "nivel": nivel,
                "prova": nivel in NIVEIS_PROVA,
                "fonte": ", ".join(fontes) if fontes else "results/counts.json",
            }
        )

    # 4b. Códigos de diagnóstico pl-* em scripts/formal/src/lint_pl.rs -> teste
    itens.extend(extrair_codigos_lint_pl(raiz))

    # 5. Ferramentas (binários e scripts de verificação) -> teste
    itens.extend(extrair_ferramentas(raiz))

    # 6. Revisões por IA em scripts/formal/avaliacao/revisoes.jsonl (quando existir)
    revisoes_path = raiz / "scripts/formal/avaliacao/revisoes.jsonl"
    revisoes = carregar_revisoes_ia(revisoes_path)
    ids_existentes = {str(i["id"]) for i in itens}
    for item_id, info in revisoes.items():
        if not info["qualificado"]:
            continue
        if item_id in ids_existentes:
            continue
        linhas_str = ",".join(str(n) for n in info["linhas"])
        itens.append(
            {
                "id": item_id,
                "nome": item_id,
                "categoria": "revisao-ia",
                "nivel": "revisado-por-ia",
                "prova": False,
                "fonte": f"scripts/formal/avaliacao/revisoes.jsonl:{linhas_str}",
                "leituras": {"A": info["leituras_A"], "B": info["leituras_B"]},
            }
        )

    por_nivel = {str(c["id"]): 0 for c in CATALOGO_NIVEIS}
    for it in itens:
        por_nivel[str(it["nivel"])] += 1

    return {
        "catalogo": list(CATALOGO_NIVEIS),
        "regras_criticas": {
            "niveis_prova": sorted(NIVEIS_PROVA),
            "revisado_por_ia_eh_prova": False,
            "revisado_por_ia_eh_revisao_humana_ou_juridica": False,
            "revisado_por_ia_exige_leituras_independentes": ["A", "B"],
            "revisado_por_ia_veredito_exigido": "conforme",
        },
        "resumo": {
            "por_nivel": por_nivel,
            "total_itens": len(itens),
        },
        "itens": itens,
    }


def renderizar_niveis_json(inventario: dict[str, object]) -> str:
    return json.dumps(inventario, ensure_ascii=False, indent=2) + "\n"


def renderizar_niveis_md(inventario: dict[str, object]) -> str:
    resumo = inventario["resumo"]
    por_nivel: dict[str, int] = resumo["por_nivel"]  # type: ignore[assignment]
    itens: list[dict[str, object]] = inventario["itens"]  # type: ignore[assignment]

    out: list[str] = [
        "# Níveis de garantia por afirmação",
        "",
        "<!-- Gerado por scripts/formal/gerar_niveis.py. Não edite à mão. -->",
        "",
        "Este documento classifica cada teorema Lean, harness Kani, tipo de achado",
        "(incluindo os códigos `pl-*` de `lint_pl.rs`) e ferramenta central de verificação",
        "em `scripts/formal/` em exatamente um dos **7 níveis canônicos de garantia**.",
        "",
        "## Regras críticas",
        "",
        "- **O que é prova:** apenas `kernel-lean`, `kernel-lean+aeneas`, `cvc5` e `kani`",
        "  produzem prova ou certificado formal dentro do escopo explícito de cada camada.",
        "- **O que não é prova:** `conferido-na-fonte`, `teste` e `revisado-por-ia`",
        "  **não são prova formal** e nunca podem ser descritos como provados.",
        "- **Regra de `revisado-por-ia`:** nenhum item recebe `revisado-por-ia` sem",
        "  **duas leituras independentes (`A` e `B`) com veredito `conforme`** registradas",
        "  em `scripts/formal/avaliacao/revisoes.jsonl`. `revisado-por-ia` **não é prova**",
        "  e **não é revisão humana nem revisão jurídica** (nem substitui conferência",
        "  humana na fonte oficial ou parecer jurídico).",
        "",
        "## Catálogo dos 7 níveis",
        "",
        "| Nível | É prova? | Itens | O que garante e o que fica fora |",
        "|---|---|---:|---|",
    ]

    for cat in CATALOGO_NIVEIS:
        cid = str(cat["id"])
        qtd = por_nivel[cid]
        if cid == "revisado-por-ia":
            eh_prova_txt = "Não (não é prova nem revisão humana ou jurídica)"
        elif cat["prova"]:
            eh_prova_txt = "Sim"
        else:
            eh_prova_txt = "Não"
        out.append(f"| `{cid}` | {eh_prova_txt} | {qtd} | {cat['garantia']} |")

    out += [
        "",
        f"Total inventariado: **{resumo['total_itens']}** itens.",
        "",
        "## Tipos de achado e ferramentas",
        "",
        "| Item | Categoria | Nível | Origem |",
        "|---|---|---|---|",
    ]
    tipos_e_ferramentas = [
        it for it in itens if it["categoria"] in ("tipo-achado", "ferramenta")
    ]
    tipos_e_ferramentas.sort(key=lambda x: (str(x["categoria"]), str(x["id"])))
    for it in tipos_e_ferramentas:
        cat_label = "tipo de achado" if it["categoria"] == "tipo-achado" else "ferramenta"
        out.append(f"| `{it['id']}` | {cat_label} | `{it['nivel']}` | `{it['fonte']}` |")

    harnesses = [it for it in itens if it["categoria"] == "harness-kani"]
    out += [
        "",
        f"## Harnesses Kani ({len(harnesses)})",
        "",
        "| Harness | Nível | Origem |",
        "|---|---|---|",
    ]
    for it in harnesses:
        out.append(f"| `{it['nome']}` | `{it['nivel']}` | `{it['fonte']}` |")

    refs = [it for it in itens if it["categoria"] == "teorema-refinamento"]
    out += [
        "",
        f"## Teoremas de refinamento Aeneas ({len(refs)})",
        "",
        "| Teorema | Nível | Origem |",
        "|---|---|---|",
    ]
    for it in refs:
        out.append(f"| `{it['nome']}` | `{it['nivel']}` | `{it['fonte']}` |")

    leans = [it for it in itens if it["categoria"] == "teorema-lean"]
    out += [
        "",
        f"## Teoremas Lean em modelos ({len(leans)})",
        "",
        "| Módulo | Teorema | Visibilidade | Nível | Origem |",
        "|---|---|---|---|---|",
    ]
    for it in leans:
        modulo = str(it["id"]).split(".", 1)[0]
        out.append(
            f"| `{modulo}` | `{it['nome']}` | {it['visibilidade']} | `{it['nivel']}` | `{it['fonte']}` |"
        )

    ias = [it for it in itens if it["categoria"] == "revisao-ia"]
    out += [
        "",
        f"## Itens com nível `revisado-por-ia` ({len(ias)})",
        "",
    ]
    if not ias:
        out.append(
            "Nenhum item possui o nível `revisado-por-ia` hoje (`scripts/formal/avaliacao/revisoes.jsonl` "
            "ausente ou sem item com duas leituras independentes `A` e `B` em veredito `conforme`)."
        )
    else:
        out.extend([
            "| Item | Leituras | Nível | Origem |",
            "|---|---|---|---|",
        ])
        for it in ias:
            leituras = it.get("leituras", {})
            resumo_l = (
                f"A={','.join(leituras.get('A', []))}; B={','.join(leituras.get('B', []))}"  # type: ignore[union-attr]
                if isinstance(leituras, dict)
                else ""
            )
            out.append(
                f"| `{it['id']}` | {resumo_l} | `{it['nivel']}` | `{it['fonte']}` |"
            )

    out += [
        "",
        "## Reprodução e conferência",
        "",
        "```sh",
        "python3 scripts/formal/gerar_niveis.py --conferir",
        "```",
        "",
        "Detalhes de cada camada: [`scripts/formal/README.md`](scripts/formal/README.md).",
    ]
    return "\n".join(out) + "\n"


def _clausula_negada(clausula: str) -> bool:
    return bool(RE_NEGACAO.search(clausula))


def _dividir_clausulas(texto: str) -> list[str]:
    # Quebra em fronteiras fortes de cláusula (ponto, ponto e vírgula, pipe, parêntese,
    # conjunções adversativas), SEM quebrar sujeito copulativo em "e é/são" que ocultaria
    # um sujeito não-prova na oração anterior.
    partes = re.split(
        r"(?:\s*[;|()]\s*|(?<!\d)\.(?!\d)\s*"
        r"|,\s+(?:mas|por[ée]m|contudo|entretanto|todavia|enquanto|but|however|whereas|while)\b)",
        texto,
        flags=re.I,
    )
    return [p.strip() for p in partes if p and p.strip()]


def _dividir_subclausulas_revisao_ia(frase: str) -> list[str]:
    # Em frases sobre revisado-por-ia, reinicia o escopo de negação após vírgulas e
    # conjunções ("e", "mas", "and", "but") para impedir falso negativo do tipo
    # "`revisado-por-ia` não é prova e pode fundamentar parecer jurídico".
    partes = re.split(
        r"(?:\s*[;,|()]\s*|\s+(?:e|mas|por[ée]m|and|but|however)\s+)",
        frase,
        flags=re.I,
    )
    return [p.strip() for p in partes if p and p.strip()]


def _linha_catalogo_revisado_por_ia(linha: str) -> bool:
    if not linha.lstrip().startswith("|"):
        return False
    cols = [c.strip().strip("`") for c in linha.strip().strip("|").split("|")]
    return bool(cols) and cols[0] == "revisado-por-ia"


def _itens_nao_prova(inventario: dict[str, object]) -> tuple[set[str], set[str]]:
    """Retorna (ids_livres_hifenizados, ids_so_em_backtick) para itens sem prova."""
    itens = inventario.get("itens", [])
    livres: set[str] = set()
    backtick: set[str] = set()
    for it in itens:  # type: ignore[union-attr]
        if it.get("nivel") not in NIVEIS_PROVA:
            for k in (str(it["id"]).lower(), str(it["nome"]).lower()):
                if "-" in k or "." in k:
                    livres.add(k)
                else:
                    backtick.add(k)
    return livres, backtick


def _blocos_markdown(linhas: list[str]) -> list[tuple[int, str, bool]]:
    """Agrupa linhas contínuas de parágrafo/item de lista em blocos (linha_inicio, texto, eh_tabela)."""
    blocos: list[tuple[int, str, bool]] = []
    em_codigo = False
    buf: list[str] = []
    ini_buf = 0

    def flush() -> None:
        nonlocal buf, ini_buf
        if buf:
            blocos.append((ini_buf, " ".join(buf), False))
            buf = []
            ini_buf = 0

    for num, linha in enumerate(linhas, 1):
        stripped = linha.strip()
        if stripped.startswith("```"):
            flush()
            em_codigo = not em_codigo
            continue
        if em_codigo or stripped.startswith("<!--"):
            flush()
            continue
        if not stripped:
            flush()
            continue
        if stripped.startswith("|"):
            flush()
            blocos.append((num, stripped, True))
            continue
        if stripped.startswith("#") or re.match(r"^(?:[-*+]|\d+\.)\s+", stripped):
            flush()
            ini_buf = num
            buf = [stripped]
            continue
        if not buf:
            ini_buf = num
        buf.append(stripped)
    flush()
    return blocos


def verificar_texto_documentos(raiz: Path, inventario: dict[str, object]) -> list[str]:
    """Verifica README.md, README.en.md e NIVEIS.md contra superdeclarações de prova e uso indevido de revisado-por-ia."""
    falhas: list[str] = []
    nao_prova_livres, nao_prova_bt = _itens_nao_prova(inventario)
    entidades_livres = tuple(
        sorted((set(RE_NAO_PROVA_ENTIDADES_BASE) - {"teste"}) | nao_prova_livres, key=len, reverse=True)
    )
    nao_prova_bt = nao_prova_bt | {"teste"}
    partes_re = [
        r"(?<![a-z0-9-])(?:" + "|".join(re.escape(e) for e in entidades_livres) + r")(?![a-z0-9-])",
        r"`(?:" + "|".join(re.escape(e) for e in sorted(nao_prova_bt, key=len, reverse=True)) + r")`",
    ]
    re_nao_prova = re.compile("|".join(partes_re), re.I)

    docs = [raiz / "README.md", raiz / "README.en.md", raiz / "NIVEIS.md"]
    for doc in docs:
        if not doc.is_file():
            continue
        nome_doc = doc.name
        linhas = doc.read_text(encoding="utf-8").splitlines()
        for num, bloco, eh_tabela in _blocos_markdown(linhas):
            bloco_limpo = bloco.replace("#[kani::proof]", "#[kani::attr]")
            # Checa tabela Markdown especificamente
            if eh_tabela:
                celulas = [c.strip() for c in bloco_limpo.strip("|").split("|")]
                if not celulas or all(set(c) <= {"-", ":"} for c in celulas if c):
                    continue
                linha_tem_nao_prova = bool(re_nao_prova.search(bloco_limpo))
                if linha_tem_nao_prova:
                    for celula in celulas:
                        if celula.strip("? ").lower() in ("é prova", "prova"):
                            continue
                        for m in RE_PROVA_PALAVRA.finditer(celula):
                            antes = re.split(r",\s*", celula[: m.start()])[-1]
                            if not _clausula_negada(antes):
                                falhas.append(
                                    f"{nome_doc}:{num}: linha com item/nível sem prova afirma '{celula}'"
                                )
                                break
                if nome_doc == "NIVEIS.md" and len(celulas) >= 2:
                    c0 = celulas[0].strip("` ").lower()
                    c1 = celulas[1].strip("` ").lower()
                    if c0 in NIVEIS_NAO_PROVA and c1.startswith("sim"):
                        falhas.append(
                            f"{nome_doc}:{num}: nível '{c0}' marcado como prova ('{celulas[1]}')"
                        )

            # Checa afirmações de prova em prosa (bloco não tabular)
            if not eh_tabela and RE_PROVA_PALAVRA.search(bloco_limpo):
                frases = re.split(r"(?<!\d)\.(?!\d)\s+", bloco_limpo)
                for frase in frases:
                    if not RE_PROVA_PALAVRA.search(frase):
                        continue
                    if RE_META_NEGADO.search(frase):
                        continue
                    clausulas = _dividir_clausulas(frase)
                    for clausula in clausulas:
                        if not RE_PROVA_PALAVRA.search(clausula):
                            continue
                        afirmativas = [
                            m
                            for m in RE_PROVA_PALAVRA.finditer(clausula)
                            if not _clausula_negada(
                                re.split(
                                    r"(?:,\s*|\s+(?:e|and|mas|por[ée]m|but|however)\s+)",
                                    clausula[: m.start()],
                                    flags=re.I,
                                )[-1]
                            )
                        ]
                        if not afirmativas:
                            continue
                        re_tier = RE_TIERS_PROVA_CANONICOS if nome_doc == "NIVEIS.md" else RE_TIERS_PROVA_TEXTO
                        tem_tier_prova = bool(re_tier.search(clausula)) or bool(
                            re_tier.search(frase)
                        )
                        if not tem_tier_prova:
                            falhas.append(
                                f"{nome_doc}:{num}: afirmação de prova sem camada de prova (kernel-*, cvc5 ou kani): '{clausula}'"
                            )
                            continue
                        if re_nao_prova.search(clausula):
                            falhas.append(
                                f"{nome_doc}:{num}: afirmação de prova associada a item/nível sem prova: '{clausula}'"
                            )

            # Regra específica de revisado-por-ia: nunca prova e nunca revisão humana/jurídica.
            # Analisa frase a frase para não gerar falso positivo em frases seguintes que
            # não tratam de `revisado-por-ia`, e divide subcláusulas dentro da frase para
            # impedir negação anterior de mascarar afirmação após "e"/"mas".
            if re.search(r"revisad[oa][- ]por[- ]ia|revis[aã]o[- ]por[- ]ia", bloco, re.I):
                frases_ia = re.split(r"(?<!\d)\.(?!\d)\s+", bloco)
                for frase_ia in frases_ia:
                    if not re.search(r"revisad[oa][- ]por[- ]ia|revis[aã]o[- ]por[- ]ia", frase_ia, re.I):
                        continue
                    for subclausula in _dividir_subclausulas_revisao_ia(frase_ia):
                        for regex_proibido, rotulo in (
                            (RE_PROVA_PALAVRA, "prova"),
                            (RE_REV_HUMANA_JURIDICA, "revisão humana ou jurídica"),
                        ):
                            for m in regex_proibido.finditer(subclausula):
                                trecho_antes = subclausula[: m.start()]
                                if not _clausula_negada(trecho_antes):
                                    if m.group(0).strip().lower() == "prova" and subclausula.strip("? ").lower() in ("é prova?", "é prova"):
                                        continue
                                    falhas.append(
                                        f"{nome_doc}:{num}: 'revisado-por-ia' associado sem negação a {rotulo}: '{subclausula}'"
                                    )
    return falhas


def verificar_revisoes_ia(raiz: Path) -> list[str]:
    """Falha se qualquer item aparecer como revisado-por-ia sem A e B conforme em revisoes.jsonl."""
    falhas: list[str] = []
    revisoes = carregar_revisoes_ia(raiz / "scripts/formal/avaliacao/revisoes.jsonl")
    qualificados = {k for k, v in revisoes.items() if v["qualificado"]}

    niveis_json = raiz / SAIDA_JSON
    if niveis_json.is_file():
        dados = json.loads(niveis_json.read_text(encoding="utf-8"))
        for it in dados.get("itens", []):
            if it.get("nivel") == "revisado-por-ia" and it.get("id") not in qualificados:
                falhas.append(
                    f"results/niveis.json: item '{it.get('id')}' marcado como 'revisado-por-ia' "
                    "sem leituras independentes A e B com veredito 'conforme' em revisoes.jsonl"
                )

    niveis_md = raiz / SAIDA_MD
    if niveis_md.is_file():
        for num, linha in enumerate(niveis_md.read_text(encoding="utf-8").splitlines(), 1):
            if not linha.lstrip().startswith("|"):
                continue
            if _linha_catalogo_revisado_por_ia(linha):
                continue
            celulas = [c.strip().strip("`") for c in linha.strip().strip("|").split("|")]
            if len(celulas) >= 2 and "revisado-por-ia" in celulas[1:]:
                item_id = celulas[0]
                if item_id in ("Item", "Nível", "---") or set(item_id) <= {"-", ":"}:
                    continue
                if item_id not in qualificados:
                    falhas.append(
                        f"NIVEIS.md:{num}: item '{item_id}' marcado como 'revisado-por-ia' "
                        "sem leituras independentes A e B com veredito 'conforme' em revisoes.jsonl"
                    )
    return falhas


def verificar_arquivos_gerados(raiz: Path, inventario: dict[str, object]) -> list[str]:
    falhas: list[str] = []
    md_esperado = renderizar_niveis_md(inventario)
    json_esperado = renderizar_niveis_json(inventario)

    md_path = raiz / SAIDA_MD
    if not md_path.is_file():
        falhas.append(f"{SAIDA_MD}: arquivo ausente; rode scripts/formal/gerar_niveis.py")
    elif md_path.read_text(encoding="utf-8") != md_esperado:
        falhas.append(f"{SAIDA_MD}: diverge da saída determinística de gerar_niveis.py")

    json_path = raiz / SAIDA_JSON
    if not json_path.is_file():
        falhas.append(f"{SAIDA_JSON}: arquivo ausente; rode scripts/formal/gerar_niveis.py")
    elif json_path.read_text(encoding="utf-8") != json_esperado:
        falhas.append(f"{SAIDA_JSON}: diverge da saída determinística de gerar_niveis.py")

    return falhas


def verificar_guardas(raiz: Path = RAIZ, *, conferir_gerados: bool = True) -> list[str]:
    """Executa todas as guardas verificáveis e retorna a lista de falhas."""
    inventario = coletar_inventario(raiz)
    falhas: list[str] = []
    if conferir_gerados:
        falhas.extend(verificar_arquivos_gerados(raiz, inventario))
    falhas.extend(verificar_revisoes_ia(raiz))
    falhas.extend(verificar_texto_documentos(raiz, inventario))
    return falhas


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Gera e confere NIVEIS.md e results/niveis.json.")
    parser.add_argument(
        "--conferir",
        action="store_true",
        help="Não grava arquivos; falha se NIVEIS.md/results/niveis.json divergirem ou alguma guarda falhar.",
    )
    parser.add_argument(
        "--raiz",
        type=Path,
        default=RAIZ,
        help="Raiz do repositório (padrão: raiz detectada automaticamente).",
    )
    args = parser.parse_args(argv)
    raiz: Path = args.raiz.resolve()

    inventario = coletar_inventario(raiz)
    if not args.conferir:
        md_path = raiz / SAIDA_MD
        json_path = raiz / SAIDA_JSON
        json_path.parent.mkdir(parents=True, exist_ok=True)
        md_path.write_text(renderizar_niveis_md(inventario), encoding="utf-8")
        json_path.write_text(renderizar_niveis_json(inventario), encoding="utf-8")

    falhas = verificar_guardas(raiz, conferir_gerados=True)
    for f in falhas:
        print(f"ERRO: {f}", file=sys.stderr)
    resumo = inventario["resumo"]["por_nivel"]  # type: ignore[index]
    print(
        "níveis: "
        + ", ".join(f"{k}={v}" for k, v in resumo.items())  # type: ignore[union-attr]
        + f" (total={inventario['resumo']['total_itens']}, falhas={len(falhas)})"  # type: ignore[index]
    )
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
