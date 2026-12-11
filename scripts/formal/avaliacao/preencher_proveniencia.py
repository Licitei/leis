#!/usr/bin/env python3
"""Preenche proveniência e autoria das palavras no conjunto dourado.

Regras (nada é inferido sem nota oficial ou prova explícita na fonte/edição):

- Só registros `confirmado` recebem `introduzido_por`, `corrigido_depois` e
  `palavras_por`.
- `introduzido_por`: quando o campo está vazio e o dispositivo que contém o
  `trecho` (ou um ancestral estrutural que propaga autoria: inclusão do pai
  ou redação explícita da unidade inteira, nunca "Caput com redação dada" ou
  "Redação dada" genérica no caput) traz exatamente uma nota editorial oficial
  de redação/inclusão/alteração/renumeração no formato das compilações
  federais, estaduais e municipais:
  "(Redação dada/alterada/acrescentada pela ...)", "(Incluído pela ...)",
  "(Acrescido/Acrescentado/Inserido pela ...)", "(Alterado pela ...)",
  "(Renumerado/Transformado pela ...)", "(Artigo/Parágrafo/Inciso/Alínea com
  redação dada pelo ...)", inclusive com link Markdown dentro da nota ou
  quebra de linha interna. Valor existente nunca é sobrescrito. Se o próprio
  `trecho` estiver dentro da nota editorial (erro do portal na nota), a nota
  não é usada.
- `corrigido_depois`: quando o campo está vazio ou "desconhecido" e o
  dispositivo (ou o cabeçalho "Dispositivo revogado:" imediatamente acima)
  traz exatamente uma nota "(Revogado pela ...)". Vira
  "sim: revogado pela <ato>" (ou "pelo <ato>" conforme a preposição da nota).
- `origem`:
  - "captura" para veredito `erro-de-captura` (por definição do veredito);
  - "lei" para `confirmado` cuja evidência ou nota afirma que o erro está na
    publicação oficial ("publicação original/oficial", "texto original",
    "redação original", errata);
  - ausente nos demais casos.
- `palavras_por` (classificação explícita de qual ato escreveu as palavras do
  trecho, só para `confirmado`; valor existente nunca é sobrescrito; ausente
  quando indeterminado — contabilizado como `nao-determinado` em counts.json):
  - `"ato-alterador"`:
    1. há nota editorial de redação/inclusão/alteração aplicável ao dispositivo
       (próprio bloco, subdispositivo inline isolado ou ancestral propagador;
       não inclui pura renumeração/transformação) nomeando ato diferente da
       própria norma; OU
    2. `introduzido_por` já registrado no dourado nomeia ato diferente da
       própria norma cujo ano não é anterior ao da própria norma (evita
       confundir transcrição de atos anteriores em anexo com alteração
       posterior).
  - `"redacao-original"` (critério rigoroso de prova positiva — NUNCA inferido
    por ausência de nota em compilação nem atribuído a texto sem histórico):
    sem nota alteradora/renumeradora no dispositivo/ancestrais, sem o trecho
    dentro de nota editorial, e com pelo menos uma das provas positivas:
    1. edição oficial declaradamente original: URL `publicacaooriginal` da
       Câmara (`www2.camara.leg.br`), edição de Diário Oficial
       (`diariooficial.abc.go.gov.br/portal/edicoes/download/`), frontmatter
       com `edicao_tipo: original`/`publicacao-original` ou `edicao_id`
       terminado em `@original`, ou `nota-edicao` afirmando "Não incorpora
       alterações posteriores";
    2. `introduzido_por` já registrado no dourado identifica inequivocamente a
       própria norma (mesmo tipo, número, ano e — quando presente — data);
    3. `evidencia` ou `nota` afirma explicitamente tratar-se de "publicação
       original/oficial", "texto original" ou "redação original".
  - ausente (`nao-determinado`) em todos os demais casos (ex.: texto compilado
    sem prova positiva no próprio dispositivo, erro dentro da nota editorial,
    bloco com `(NR)` ou pura renumeração, notas conflitantes, ato embutido/
    ratificado de tipo distinto, trecho sintético não localizado no texto).
- `proveniencia_nota`: arquivo, linha exata do início da nota e texto da nota
  usada, para auditoria.

O script é idempotente. Linhas sem mudança são preservadas byte a byte.

Uso:
    preencher_proveniencia.py [--conferir]   # --conferir: falha se algo mudaria
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

RAIZ = Path(__file__).resolve().parents[3]
DOURADO = RAIZ / "scripts/formal/avaliacao/verificados.jsonl"

ESCOPO_PREFIXO = (
    r"(?:(?P<escopo>Artigo|Art\.?|Par[áa]grafo|Inciso|Al[íi]nea|Item|Caput|Subitem|"
    r"Tabela|Anexo|Dispositivo|Cap[íi]tulo|Se[çc][ãa]o|Subse[çc][ãa]o)\s+(?:com\s+)?)?"
)
ACAO_REDACAO = (
    r"(?:Nova\s+)?Reda[çc][ãa]o(?:\s+(?:dada|alterada|acrescentada|acrescida|"
    r"atualizada|conferida|modificada|estabelecida))?"
    r"|Inclu[íi]d[oa]|Acrescid[oa]|Acrescentad[oa]|Inserid[oa]|"
    r"Alterad[oa]|Modificad[oa]|Substitu[íi]d[oa]"
)
ACAO_RENUM = r"Renumerad[oa]|Transformad[oa]"
ACAO_REVOG = r"Revogad[oa]"

NOTA = re.compile(
    r"\(\s*("
    + ESCOPO_PREFIXO
    + r"(?P<acao>"
    + ACAO_REDACAO
    + "|"
    + ACAO_RENUM
    + "|"
    + ACAO_REVOG
    + r")\s+(?P<prep>pel[oa]s?)\s+"
    + r"(?:[^()]|\[[^\]\n]+\]\([^)\n]+\))+?"
    + r")\s*\)",
    re.I,
)
MD_LINK = re.compile(r"\[([^\]\n]+)\]\([^)\n]+\)")
NR_MARCADOR = re.compile(r"\(\s*NR\s*\)", re.I)

NIVEL_ART = re.compile(
    r"^\s*(?:\*\*|~~|#+|>|\"|“|\s)*(?:Art(?:igo)?\.?\s*\d|Artigo\s+[úu]nico|Cl[áa]usula\s+)",
    re.I,
)
NIVEL_PAR = re.compile(
    r"^\s*(?:\*\*|~~|>|\"|“|\s)*(?:§\s*\d|Par[áa]grafo\s+[úu]nico|Par[áa]grafo\s+\d)",
    re.I,
)
NIVEL_INC = re.compile(r"^\s*(?:\*\*|~~|>|\"|“|\s)*[IVXLC]+\s*[-–—.)]\s*")
NIVEL_ALI = re.compile(r"^\s*(?:\*\*|~~|>|\"|“|\s)*[a-z]\s*(?:\)|[-–—]\s)")
NIVEL_ITM = re.compile(r"^\s*(?:\*\*|~~|>|\"|“|\s)*\d+\s*(?:\\\.|\.|[\)])\s+")
ANEXO_CAB = re.compile(r"^\s*(?:\*\*|#+|>|\s)*ANEXO\b", re.I)
DISPOSITIVO_REVOGADO = re.compile(r"^\s*Dispositivo\s+revogado\s*:", re.I)

INLINE_MARCADOR = re.compile(
    r"(?:(?<=^)|(?<=\s)|(?<=\)))"
    r"(?:Art(?:igo)?\.?\s*\d+[º°o]?\.?|§\s*\d+[º°o]?\.?|Par[áa]grafo\s+[úu]nico\.?|"
    r"[IVXLC]+\s*[–—-]\s+|[a-z]\)\s+)"
)

LEI = re.compile(
    r"publica[çc][ãa]o (original|oficial)|texto original|reda[çc][ãa]o original|\berrata\b",
    re.I,
)
ORIG_EVIDENCIA = re.compile(
    r"publica[çc][ãa]o (original|oficial)|texto original|reda[çc][ãa]o original",
    re.I,
)
VAZIO_CORRIGIDO = {None, "", "desconhecido"}
MAX_TAM_NOTA = 280
MESES = {
    "janeiro": 1,
    "fevereiro": 2,
    "marco": 3,
    "março": 3,
    "abril": 4,
    "maio": 5,
    "junho": 6,
    "julho": 7,
    "agosto": 8,
    "setembro": 9,
    "outubro": 10,
    "novembro": 11,
    "dezembro": 12,
}
TIPO_ATO_RE = re.compile(
    r"\b("
    r"emenda\s+[àa]\s+constitui[çc][ãa]o|emenda\s+constitucional|ec(?=\s+n|\s+\d)"
    r"|lei\s+complementar|lcp(?=\s+n|\s+\d)"
    r"|lei\s+delegada|lei\s+ordin[áa]ria|lei\s+estadual|lei\s+municipal|lei\s+federal|lei"
    r"|decreto-lei|decreto\s+legislativo|decreto\s+estadual|decreto\s+municipal|decreto"
    r"|medida\s+provis[óo]ria|mp(?=\s+n|\s+\d)"
    r"|constitui[çc][ãa]o|conv[êe]nio|resolu[çc][ãa]o|portaria|ato\s+complementar|ato\s+institucional"
    r")\b",
    re.I,
)


def nivel_linha(linha: str) -> int | None:
    if NIVEL_ART.match(linha):
        return 0
    if NIVEL_PAR.match(linha):
        return 1
    if NIVEL_INC.match(linha):
        return 2
    if NIVEL_ALI.match(linha):
        return 3
    if NIVEL_ITM.match(linha):
        return 4
    return None


def tipo_acao(acao: str) -> str:
    a = acao.lower()
    if a.startswith("revogad"):
        return "revogado"
    if a.startswith(("renumerad", "transformad")):
        return "renumeracao"
    return "redacao"


def eh_inclusao(acao: str) -> bool:
    return acao.lower().startswith(("inclu", "acrescid", "acrescentad", "inserid"))


def limpar_links(texto: str) -> str:
    return MD_LINK.sub(r"\1", texto)


def ato_da_nota(nota: str) -> str:
    limpa = " ".join(limpar_links(nota).split())
    limpa = re.sub(
        r"^"
        + ESCOPO_PREFIXO
        + r"(?:"
        + ACAO_REDACAO
        + "|"
        + ACAO_RENUM
        + "|"
        + ACAO_REVOG
        + r")\s+pel[oa]s?\s+",
        "",
        limpa,
        flags=re.I,
    )
    return limpa.strip().rstrip(".;").strip()


def extrair_notas(bloco: str, linha_base: int = 1) -> list[dict]:
    """Notas editoriais distintas no bloco, preservando escopo, ação e linha 1-based exata."""
    norm = re.sub(r"(?<!\n)\n(?!\n)", " ", bloco)
    vistos: dict[str, dict] = {}
    for m in NOTA.finditer(norm):
        bruta = " ".join(limpar_links(m.group(1)).split())
        if len(bruta) > MAX_TAM_NOTA:
            continue
        ato = ato_da_nota(bruta)
        if len(ato) < 3:
            continue
        escopo = (m.group("escopo") or "").lower().rstrip(".")
        acao = m.group("acao")
        prep = m.group("prep").lower()
        linha = linha_base + bloco[: m.start()].count("\n")
        vistos.setdefault(
            bruta,
            {
                "tipo": tipo_acao(acao),
                "nota": bruta,
                "ato": ato,
                "escopo": escopo,
                "acao": acao,
                "prep": prep,
                "inclusao": eh_inclusao(acao),
                "linha": linha,
            },
        )
    return list(vistos.values())


def notas(bloco: str) -> list[tuple[str, str]]:
    """(tipo, nota) distintas no bloco; tipo é 'redacao', 'renumeracao' ou 'revogado'."""
    return [(n["tipo"], n["nota"]) for n in extrair_notas(bloco)]


def localizar_trecho(texto: str, trecho: str, contexto: str = "") -> tuple[int, int] | None:
    if not trecho:
        return None
    pre = r"(?<![0-9A-Za-zÀ-ÿ])" if trecho[0].isalnum() else ""
    pos = r"(?![0-9A-Za-zÀ-ÿ])" if trecho[-1].isalnum() else ""
    ms = list(re.finditer(pre + re.escape(trecho) + pos, texto))
    if not ms:
        partes = [re.escape(p) for p in trecho.split()]
        if partes:
            ms = list(re.finditer(pre + r"\s+".join(partes) + pos, texto))
    if not ms:
        i = texto.find(trecho)
        return (i, i + len(trecho)) if i >= 0 else None
    if len(ms) == 1 or not contexto:
        return ms[0].start(), ms[0].end()
    palavras = set(re.findall(r"[0-9A-Za-zÀ-ÿ]{3,}", contexto.lower()))
    melhor = ms[0]
    melhor_pontos = -1
    for m in ms:
        janela = texto[max(0, m.start() - 250) : min(len(texto), m.end() + 250)].lower()
        pontos = sum(1 for p in palavras if p in janela)
        if pontos > melhor_pontos:
            melhor_pontos = pontos
            melhor = m
    return melhor.start(), melhor.end()


def _fatia_bloco(linhas: list[str], inicio: int) -> str:
    fim = inicio + 1
    while fim < len(linhas) and fim < inicio + 20 and nivel_linha(linhas[fim]) is None:
        fim += 1
    return "\n".join(linhas[inicio:fim])


def bloco_do_trecho(texto: str, trecho: str, contexto: str = "") -> tuple[int, str] | None:
    """Linha (1-based) e texto do dispositivo que contém o trecho."""
    span = localizar_trecho(texto, trecho, contexto)
    if span is None:
        return None
    linhas = texto.split("\n")
    n = texto.count("\n", 0, span[0])
    inicio = n
    while inicio > 0 and nivel_linha(linhas[inicio]) is None and linhas[inicio - 1].strip():
        inicio -= 1
    return n + 1, _fatia_bloco(linhas, inicio)


def trecho_em_nota_editorial(bloco: str, trecho: str) -> bool:
    norm_bloco = re.sub(r"(?<!\n)\n(?!\n)", " ", bloco)
    norm_trecho = " ".join(trecho.split())
    if not norm_trecho:
        return False
    for m in NOTA.finditer(norm_bloco):
        bruta = " ".join(limpar_links(m.group(0)).split())
        if len(bruta) <= MAX_TAM_NOTA + 4 and norm_trecho in bruta:
            return True
    return False


def isolar_subdispositivo(bloco: str, trecho: str) -> str:
    """Quando um parágrafo achata vários dispositivos inline (ex.: PDF), isola o que contém o trecho."""
    norm_bloco = re.sub(r"\s*\n+\s*", " ", bloco)
    norm_trecho = " ".join(trecho.split())
    idx = norm_bloco.find(norm_trecho)
    if idx < 0:
        return bloco
    inicios = [m.start() for m in INLINE_MARCADOR.finditer(norm_bloco)]
    if len(inicios) < 2:
        return bloco
    lo, hi = 0, len(norm_bloco)
    for s in inicios:
        if s <= idx:
            lo = s
        elif s > idx + len(norm_trecho):
            hi = s
            break
    return norm_bloco[lo:hi]


def _escopo_bate_nivel(escopo: str, nivel: int) -> bool:
    if nivel == 0 and escopo in ("artigo", "art"):
        return True
    if nivel == 1 and escopo.startswith("par"):
        return True
    if nivel == 2 and escopo == "inciso":
        return True
    return False


def propaga_de_ancestral(nota: dict, nivel_ancestral: int) -> bool:
    """True só quando a nota no ancestral cobre inequivocamente todos os filhos."""
    if nota["tipo"] != "redacao":
        return False
    escopo = nota["escopo"]
    if escopo:
        return _escopo_bate_nivel(escopo, nivel_ancestral)
    return bool(nota["inclusao"])


def _notas_pos_descendentes(linhas: list[str], inicio_anc: int, lvl: int) -> list[dict]:
    """Notas de escopo explícito (ex.: '(Artigo com redação dada...)') colocadas após filhos (padrão ALMG)."""
    fim = inicio_anc + 1
    limite = min(len(linhas), inicio_anc + 120)
    while fim < limite:
        lv = nivel_linha(linhas[fim])
        if lv is not None and lv <= lvl:
            break
        fim += 1
    encontradas: list[dict] = []
    vistos: set[str] = set()
    i = inicio_anc + 1
    while i < fim:
        if nivel_linha(linhas[i]) is None and linhas[i].lstrip().startswith("("):
            j = i + 1
            while j < fim and j < i + 6 and nivel_linha(linhas[j]) is None and linhas[j].strip():
                j += 1
            trecho = "\n".join(linhas[i:j])
            for n in extrair_notas(trecho, linha_base=i + 1):
                if n["tipo"] == "redacao" and _escopo_bate_nivel(n["escopo"], lvl) and n["nota"] not in vistos:
                    vistos.add(n["nota"])
                    encontradas.append(n)
            i = j
            continue
        i += 1
    return encontradas


def nota_de_ancestral(linhas: list[str], inicio: int) -> tuple[int, dict] | None:
    """Sobe ancestrais estritos (ex.: alínea -> inciso -> parágrafo -> artigo) buscando nota propagável."""
    nivel_atual = nivel_linha(linhas[inicio])
    if nivel_atual is None or nivel_atual == 0:
        return None
    alvo = nivel_atual
    k = inicio - 1
    while k >= 0 and alvo > 0:
        lvl = nivel_linha(linhas[k])
        if lvl is not None and lvl < alvo:
            bloco_anc = _fatia_bloco(linhas, k)
            ns = extrair_notas(bloco_anc, linha_base=k + 1)
            propagaveis = [n for n in ns if propaga_de_ancestral(n, lvl)]
            vistos = {n["nota"] for n in propagaveis}
            for n in _notas_pos_descendentes(linhas, k, lvl):
                if n["nota"] not in vistos:
                    vistos.add(n["nota"])
                    propagaveis.append(n)
            if len(propagaveis) == 1:
                return propagaveis[0]["linha"], propagaveis[0]
            if len(propagaveis) > 1:
                return None
            alvo = lvl
        k -= 1
    return None


def nota_revogacao_cabecalho_almg(linhas: list[str], inicio: int) -> tuple[int, dict] | None:
    """Reconhece o padrão ALMG: 'Art. N - (Revogado pelo ...)' / 'Dispositivo revogado:' / '\"Art. N - ...'."""
    k = inicio - 1
    viu_rotulo = False
    while k >= max(0, inicio - 6):
        s = linhas[k].strip()
        if not s:
            k -= 1
            continue
        if DISPOSITIVO_REVOGADO.match(s):
            viu_rotulo = True
            k -= 1
            continue
        if viu_rotulo:
            revs = [n for n in extrair_notas(linhas[k], linha_base=k + 1) if n["tipo"] == "revogado"]
            if len(revs) == 1:
                return revs[0]["linha"], revs[0]
        break
    return None


def anexo_envolvente_tem_nota(linhas: list[str], linha_idx: int) -> bool:
    """Se o trecho está dentro de um ANEXO, confere se esse ANEXO traz nota de redação/inclusão."""
    k = linha_idx
    anexo_inicio = None
    while k >= 0:
        if ANEXO_CAB.match(linhas[k]):
            anexo_inicio = k
            break
        k -= 1
    if anexo_inicio is None:
        return False
    fim = linha_idx + 1
    while fim < len(linhas) and not ANEXO_CAB.match(linhas[fim]):
        fim += 1
    trecho_anexo = "\n".join(linhas[anexo_inicio:fim])
    for n in extrair_notas(trecho_anexo):
        if n["tipo"] in ("redacao", "renumeracao") and n["escopo"] in ("anexo", "tabela"):
            return True
    return False


def _extrair_numeros_e_anos(texto: str) -> tuple[list[str], list[str]]:
    nums = [n.replace(".", "") for n in re.findall(r"\b\d{1,3}(?:\.\d{3})+\b|\b\d+\b", texto)]
    anos = [a for a in nums if len(a) == 4 and 1800 <= int(a) <= 2030]
    return nums, anos


def _normalizar_tipo_ato(bruto: str) -> str:
    t = " ".join(bruto.lower().split())
    if t.startswith(("emenda", "ec")):
        return "emenda-constitucional"
    if t.startswith(("lei complementar", "lcp")):
        return "lei-complementar"
    if t.startswith("lei delegada"):
        return "lei-delegada"
    if t.startswith("lei"):
        return "lei"
    if t.startswith("decreto-lei"):
        return "decreto-lei"
    if t.startswith("decreto legislativo"):
        return "decreto-legislativo"
    if t.startswith("decreto"):
        return "decreto"
    if t.startswith(("medida provis", "mp")):
        return "medida-provisoria"
    if t.startswith("constitui"):
        return "constituicao"
    if t.startswith("conv"):
        return "convenio"
    if t.startswith("resolu"):
        return "resolucao"
    if t.startswith("portaria"):
        return "portaria"
    if t.startswith("ato complementar"):
        return "ato-complementar"
    if t.startswith("ato institucional"):
        return "ato-institucional"
    return t


def _extrair_data_iso(texto: str) -> str | None:
    m_ext = re.search(
        r"\b(\d{1,2})[º°o]?\s+de\s+([a-zA-ZçÇ]+)\s+de\s+(\d{4})\b",
        texto,
        re.I,
    )
    if m_ext:
        mes = MESES.get(m_ext.group(2).lower())
        if mes:
            return f"{int(m_ext.group(3)):04d}-{mes:02d}-{int(m_ext.group(1)):02d}"
    m_num = re.search(r"\b(\d{1,2})[/.](\d{1,2})[/.](\d{4})\b", texto)
    if m_num:
        return f"{int(m_num.group(3)):04d}-{int(m_num.group(2)):02d}-{int(m_num.group(1)):02d}"
    return None


def _identidade_de_stem(stem: str) -> tuple[str | None, str | None, str | None, str | None]:
    m = re.match(
        r"^br-(?:federal|[a-z]{2}|municipal-\d{7})-([a-z0-9-]+?)-(\d{4}-\d{2}-\d{2})-(\d+)",
        stem,
    )
    if m:
        tipo_slug = m.group(1)
        data_iso = m.group(2)
        num = m.group(3)
        return tipo_slug, num, data_iso[:4], data_iso
    m_const = re.match(r"^br-(?:federal|[a-z]{2}|municipal-\d{7})-constituicao-(\d{4})", stem)
    if m_const:
        return "constituicao", None, m_const.group(1), None
    return None, None, None, None


def _identidade_de_texto_ato(ato: str) -> tuple[str | None, str | None, str | None, str | None]:
    if ato.startswith("br-"):
        return _identidade_de_stem(ato)
    m_tipo = TIPO_ATO_RE.search(ato)
    tipo = _normalizar_tipo_ato(m_tipo.group(1)) if m_tipo else None
    trecho = ato[m_tipo.end() :] if m_tipo else ato
    data_iso = _extrair_data_iso(trecho)
    nums, anos = _extrair_numeros_e_anos(trecho)
    ano = data_iso[:4] if data_iso else (anos[-1] if anos else None)
    sem_ano = [n for n in nums if n != ano]
    num = sem_ano[0] if sem_ano else None
    return tipo, num, ano, data_iso


EDITORIAL_CAB_RE = re.compile(
    r"^\s*(?:modificad[oa]|alterad[oa]|revogad[oa]|texto\s+compilado|atualizad[oa]|vide\b|observa[çc][ãa]o|nota\b)",
    re.I,
)
URL_RE = re.compile(r"https?://\S+")


def _limpar_cabecalho_para_identidade(linha: str) -> str:
    s = limpar_links(linha)
    s = URL_RE.sub("", s)
    return re.sub(r"^[#>*\s_`-]+", "", s).strip()


def identidade_da_norma(r: dict, texto: str) -> tuple[str | None, str | None, str | None, str | None]:
    stem = Path(r["norma_arquivo"]).stem
    ident = _identidade_de_stem(stem)
    if ident[0] is not None:
        return ident
    candidatas: list[str] = []
    titulo = (r.get("norma_titulo") or "").strip()
    if titulo:
        candidatas.append(titulo)
    corpo = texto
    if corpo.startswith("---\n"):
        fim = corpo.find("\n---\n", 4)
        if fim > 0:
            corpo = corpo[fim + 5 :]
    candidatas.extend(l for l in corpo.splitlines()[:25] if l.strip())
    for bruta in candidatas:
        limpa = _limpar_cabecalho_para_identidade(bruta)
        if not limpa or EDITORIAL_CAB_RE.match(limpa):
            continue
        m_ini = TIPO_ATO_RE.match(limpa)
        if not m_ini:
            continue
        cand = _identidade_de_texto_ato(limpa)
        if cand[0] and cand[1] and cand[2]:
            return cand
    return None, None, None, None


def ato_eh_propria_norma(ato: str, r: dict, texto: str) -> bool | None:
    """True se `ato` identifica inequivocamente a própria norma, False se ato posterior distinto, None se ambíguo."""
    ato = ato.strip()
    if not ato:
        return None
    stem = Path(r["norma_arquivo"]).stem
    if ato == stem:
        return True
    ptipo, pnum, pano, pdata = identidade_da_norma(r, texto)
    atipo, anum, aano, adata = _identidade_de_texto_ato(ato)
    if ptipo and pano:
        if atipo == ptipo and pnum and anum == pnum and aano == pano:
            if pdata and adata and pdata != adata:
                return False if adata > pdata else None
            return True
        if atipo and atipo != ptipo:
            if aano and int(aano) > int(pano):
                return False
            return None
        if atipo == ptipo and aano:
            if int(aano) < int(pano):
                return None
            if pnum and anum and (anum != pnum or aano != pano):
                return False
    return None


def edicao_original_explicita(r: dict, texto: str) -> bool:
    """True apenas quando a fonte ou metadados declaram explicitamente edição original."""
    u = (r.get("fonte_url") or "").lower()
    host = urlparse(u).netloc
    if host == "www2.camara.leg.br" and "publicacaooriginal" in u:
        return True
    if host == "diariooficial.abc.go.gov.br" and "/edicoes/download/" in u:
        return True
    if texto.startswith("---\n"):
        fim = texto.find("\n---\n", 4)
        if fim > 0:
            fm = texto[4:fim]
            if re.search(r'^edicao_tipo:\s*["\']?(?:original|publicacao-original)["\']?\s*$', fm, re.M):
                return True
            if re.search(r'^edicao_id:\s*["\']?[^"\'\n]+@original["\']?\s*$', fm, re.M):
                return True
    if "<!-- nota-edicao:inicio -->" in texto:
        fim = texto.find("<!-- nota-edicao:fim -->")
        cab = texto[:fim] if fim > 0 else texto[:1200]
        if re.search(r"n[ãa]o incorpora altera[çc][õo]es posteriores", cab, re.I):
            return True
    return False


def preencher(r: dict, cache: dict[str, str], raiz: Path | None = None) -> dict:
    base = RAIZ if raiz is None else raiz
    novo = dict(r)
    ev_e_nota = f"{r.get('evidencia') or ''} {r.get('nota') or ''}"
    if r["veredito"] == "erro-de-captura":
        novo["origem"] = "captura"
    elif r["veredito"] == "confirmado" and LEI.search(ev_e_nota):
        novo["origem"] = "lei"

    if r["veredito"] != "confirmado":
        return novo

    chave_arq = r["norma_arquivo"]
    if chave_arq not in cache:
        caminho = base / chave_arq
        cache[chave_arq] = caminho.read_text(encoding="utf-8") if caminho.is_file() else ""
    texto = cache[chave_arq]

    span = localizar_trecho(texto, r["trecho"], r.get("contexto") or r.get("evidencia") or "")
    em_nota = False
    ns_bloco: list[dict] = []
    ancestral: tuple[int, dict] | None = None
    revog_almg: tuple[int, dict] | None = None
    tem_nr_bloco = False

    if span is not None:
        linhas = texto.split("\n")
        n_idx = texto.count("\n", 0, span[0])
        inicio = n_idx
        while inicio > 0 and nivel_linha(linhas[inicio]) is None and linhas[inicio - 1].strip():
            inicio -= 1
        bloco = _fatia_bloco(linhas, inicio)
        em_nota = trecho_em_nota_editorial(bloco, r["trecho"])
        if not em_nota:
            ns_bloco = extrair_notas(bloco, linha_base=inicio + 1)
            if len([n for n in ns_bloco if n["tipo"] == "redacao"]) > 1:
                sub = isolar_subdispositivo(bloco, r["trecho"])
                sub_ns = extrair_notas(sub, linha_base=inicio + 1)
                if sub_ns:
                    linhas_por_nota = {n["nota"]: n["linha"] for n in ns_bloco}
                    for sn in sub_ns:
                        sn["linha"] = linhas_por_nota.get(sn["nota"], inicio + 1)
                    ns_bloco = sub_ns
            tem_nr_bloco = bool(NR_MARCADOR.search(bloco))
            if not any(n["tipo"] in ("redacao", "renumeracao") for n in ns_bloco):
                ancestral = nota_de_ancestral(linhas, inicio)
            if not any(n["tipo"] == "revogado" for n in ns_bloco):
                revog_almg = nota_revogacao_cabecalho_almg(linhas, inicio)

    redacoes = [n for n in ns_bloco if n["tipo"] == "redacao"]
    renums = [n for n in ns_bloco if n["tipo"] == "renumeracao"]
    revogacoes = [n for n in ns_bloco if n["tipo"] == "revogado"]

    nota_redacao: dict | None = None
    linha_nota = 0
    if len(redacoes) == 1:
        nota_redacao = redacoes[0]
        linha_nota = nota_redacao["linha"]
    elif not redacoes and not renums and ancestral is not None:
        linha_nota, nota_redacao = ancestral

    usada: tuple[int, str] | None = None
    if not em_nota and not r.get("introduzido_por"):
        if nota_redacao is not None:
            novo["introduzido_por"] = nota_redacao["ato"]
            usada = (linha_nota, nota_redacao["nota"])
        elif len(renums) == 1 and not redacoes and not revogacoes:
            novo["introduzido_por"] = renums[0]["ato"]
            usada = (renums[0]["linha"], renums[0]["nota"])

    if not em_nota and r.get("corrigido_depois") in VAZIO_CORRIGIDO:
        if len(revogacoes) == 1 and not redacoes and not renums:
            novo["corrigido_depois"] = f"sim: revogado {revogacoes[0]['prep']} {revogacoes[0]['ato']}"
            usada = usada or (revogacoes[0]["linha"], revogacoes[0]["nota"])
        elif revog_almg is not None and not redacoes and not renums:
            l_rev, n_rev = revog_almg
            novo["corrigido_depois"] = f"sim: revogado {n_rev['prep']} {n_rev['ato']}"
            usada = usada or (l_rev, n_rev["nota"])

    if not r.get("palavras_por"):
        ip_existente = (r.get("introduzido_por") or "").strip()
        eh_original_explicito = edicao_original_explicita(r, texto) or (
            not tem_nr_bloco and bool(ORIG_EVIDENCIA.search(ev_e_nota))
        )
        if em_nota:
            pass
        elif nota_redacao is not None and ato_eh_propria_norma(nota_redacao["ato"], r, texto) is not True:
            novo["palavras_por"] = "ato-alterador"
            usada = usada or (linha_nota, nota_redacao["nota"])
        elif ip_existente:
            eh_prop = ato_eh_propria_norma(ip_existente, r, texto)
            if eh_prop is False and not eh_original_explicito:
                novo["palavras_por"] = "ato-alterador"
            elif eh_prop is True:
                novo["palavras_por"] = "redacao-original"
            # Se ip_existente indica ato diferente mas a fonte/evidência declara
            # publicação original, há conflito de provas -> permanece indeterminado.
        elif len(redacoes) > 1 or renums:
            pass
        elif edicao_original_explicita(r, texto):
            novo["palavras_por"] = "redacao-original"
        elif tem_nr_bloco:
            pass
        elif ORIG_EVIDENCIA.search(ev_e_nota):
            novo["palavras_por"] = "redacao-original"

    if usada and not r.get("proveniencia_nota"):
        novo["proveniencia_nota"] = {
            "arquivo": chave_arq,
            "linha": usada[0],
            "nota": usada[1],
        }
    return novo


def main(argv: list[str]) -> int:
    conferir = "--conferir" in argv
    linhas = DOURADO.read_text(encoding="utf-8").splitlines()
    cache: dict[str, str] = {}
    saida = []
    mudou = 0
    for linha in linhas:
        r = json.loads(linha)
        novo = preencher(r, cache)
        if novo == r:
            saida.append(linha)
        else:
            mudou += 1
            saida.append(json.dumps(novo, ensure_ascii=False))
    sem_fonte = [
        f"{r['tipo']}:{r.get('id')}"
        for r in map(json.loads, linhas)
        if r.get("veredito") == "confirmado"
        and not all(str(r.get(c) or "").strip() for c in ("fonte_url", "evidencia"))
    ]
    if conferir:
        if sem_fonte:
            print("confirmado(s) sem fonte_url ou evidencia: " + ", ".join(sem_fonte))
            return 1
        if mudou:
            print(
                f"{mudou} registro(s) do dourado sem a proveniência derivável; rode preencher_proveniencia.py"
            )
            return 1
        print("proveniência do dourado em dia")
        return 0
    if mudou:
        DOURADO.write_text("\n".join(saida) + "\n", encoding="utf-8")
    print(f"{mudou} registro(s) atualizado(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
