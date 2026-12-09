#!/usr/bin/env python3
"""Liga ADI, ADC, ADPF e súmulas vinculantes do STF (repo Licitei/precedentes)
às normas do acervo (federal/, estaduais/, municipais/).

Uso:
    python3 scripts/acervo/cruzar_precedentes.py --precedentes CAMINHO [--acervo .] [--saida results]

Regra de ligação (conservadora):
  ADI/ADC/ADPF: a ficha do STF traz, na seção "Ato impugnado", o índice de
  legislação do tribunal (ex.: "LEG-FED LEI-008666 ANO-1993 ART-00001"). Uma
  entrada do índice só vira ligação quando
    1. o tipo tem equivalente no acervo (lei, lei complementar, decreto,
       decreto-lei, medida provisória, emenda constitucional, lei delegada,
       decreto legislativo, constituição estadual, lei orgânica);
    2. o texto da decisão ou da ementa cita a norma por tipo e número;
    3. tipo + número + ano (+ UF ou município) resolve para exatamente um
       arquivo do acervo.
  CF e ADCT federais são parâmetro de controle e ficam fora.
  Súmula vinculante: não tem índice; só liga citação federal com ano explícito
  no texto, e só se o texto não fala de norma estadual, distrital ou municipal.

Dispositivo: só sai quando o artigo vem colado à citação da norma no texto
("art. 5º da Lei nº ...", "Lei nº ..., art. 5º") e, havendo índice, o artigo
também consta do índice. Sem isso, a ligação é à norma inteira (dispositivo
vazio).

Saídas em --saida:
  precedentes-normas.jsonl         uma linha por ligação
  dispositivos-sem-marca.csv       dispositivos declarados inconstitucionais em
                                   ADI procedente cujo texto no acervo não traz
                                   marca (ADI, ADIN, ADPF, "inconstitucional",
                                   "execução suspensa", "Vide ADI ...")
  precedentes-normas-resumo.json   contagens por classe

Só biblioteca padrão.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
import unicodedata
from collections import Counter, defaultdict

CLASSES = {"adi": "ADI", "adc": "ADC", "adpf": "ADPF", "sv": "SV"}

UFS = (
    "AC AL AM AP BA CE DF ES GO MA MG MS MT PA PB PE PI PR RJ RN RO RR RS SC SE SP TO"
).split()

# Código IBGE da UF (2 primeiros dígitos do código do município).
UF_IBGE = {
    "11": "RO", "12": "AC", "13": "AM", "14": "RR", "15": "PA", "16": "AP", "17": "TO",
    "21": "MA", "22": "PI", "23": "CE", "24": "RN", "25": "PB", "26": "PE", "27": "AL",
    "28": "SE", "29": "BA", "31": "MG", "32": "ES", "33": "RJ", "35": "SP", "41": "PR",
    "42": "SC", "43": "RS", "50": "MS", "51": "MT", "52": "GO", "53": "DF",
}

# Código do índice do STF -> tipo no acervo.
CODIGO_TIPO = {
    "LEI": "lei",
    "LCP": "lei-complementar",
    "DEL": "decreto-lei",
    "DEC": "decreto",
    "MPR": "medida-provisoria",
    "EMC": "emenda-constitucional",
    "LDL": "lei-delegada",
    "DLG": "decreto-legislativo",
    "CES": "constituicao",
    "LOM": "lei-organica",
}
CODIGOS_PARAMETRO = {"CF", "ADCT"}

# Como cada tipo aparece no texto (já sem acento e em minúsculas).
TIPO_TEXTO = {
    "lei": r"lei(?!\s+(?:complementar|delegada|organica))",
    "lei-complementar": r"(?:lei\s+complementar|\blc\b)",
    "decreto-lei": r"(?:decreto[\s-]lei|\bdl\b)",
    "decreto": r"decreto(?![\s-]lei)(?!\s+legislativo)",
    "medida-provisoria": r"(?:medida\s+provisoria|\bmp\b)",
    "emenda-constitucional": r"(?:emenda\s+constitucional|emenda\s+a\s+constituicao|\bec\b)",
    "lei-delegada": r"lei\s+delegada",
    "decreto-legislativo": r"decreto\s+legislativo",
    "constituicao": r"(?:constituicao|carta)\s+(?:do\s+estado|estadual|politica\s+do\s+estado|paulista|mineira|fluminense|baiana|gaucha|catarinense|paranaense)",
    "lei-organica": r"lei\s+organica",
}
PALAVRAS_TIPO = re.compile(r"\b(?:lei|decreto|medida|emenda|constituicao|resolucao|portaria|instrucao)\b")

# Título no início do arquivo.
TITULO_TIPOS = [
    (r"LEI\s+COMPLEMENTAR", "lei-complementar"),
    (r"LEI\s+DELEGADA", "lei-delegada"),
    (r"LEI\s+ORG[AÂ]NICA", "lei-organica"),
    (r"DECRETO[\s-]+LEI", "decreto-lei"),
    (r"DECRETO\s+LEGISLATIVO", "decreto-legislativo"),
    (r"DECRETO", "decreto"),
    (r"MEDIDA\s+PROVIS[OÓ]RIA", "medida-provisoria"),
    (r"EMENDA\s+CONSTITUCIONAL|EMENDA\s+[AÀ]\s+CONSTITUI[CÇ][AÃ]O", "emenda-constitucional"),
    (r"LEI(?:\s+ORDIN[AÁ]RIA)?", "lei"),
]
RE_TITULO = re.compile(
    r"^(" + "|".join(p for p, _ in TITULO_TIPOS) + r")\s*(?:ESTADUAL\s*|MUNICIPAL\s*)?"
    r"N\s*[º°o]?\s*\.?\s*º?\s*([\d][\d.]*)\b(.*)$",
    re.I,
)
RE_ARQUIVO = re.compile(
    r"^br-(?:federal|[a-z]{2}|municipal-\d{7})-([a-z-]+?)-(\d{4})-\d{2}-\d{2}-(\d+)\.md$"
)
RE_CONSTITUICAO = re.compile(r"^br-(?:federal|[a-z]{2})-constituicao-(\d{4})(?:-\d{2}-\d{2})?\.md$")

RE_MARCA = re.compile(
    r"\b(?:adi|adin|adc|adpf)s?\b|inconstitucional|execucao\s+suspensa|suspens[ao]\s+pel[oa]\s+(?:stf|supremo|resolucao)",
)


def _letra_sem_acento(c: str) -> str:
    d = "".join(x for x in unicodedata.normalize("NFKD", c) if not unicodedata.combining(x)).lower()
    return d if len(d) == 1 else c.lower()[:1] or c


def sem_acento(texto: str) -> str:
    """Minúsculas sem acento, com o mesmo comprimento do original (as
    posições valem nos dois textos)."""
    if texto.isascii():
        return texto.lower()
    return "".join(_letra_sem_acento(c) for c in texto)


def numero_limpo(bruto: str) -> str:
    digitos = bruto.replace(".", "").lstrip("0")
    return digitos or "0"


# ---------------------------------------------------------------- acervo

def identidade_por_titulo(cabeca: str):
    """(tipo, numero, ano) a partir do título nas primeiras linhas, ou None."""
    linhas = 0
    for linha in cabeca.splitlines():
        limpa = re.sub(r"[*#_`>]", "", linha).strip()
        if not limpa or limpa == "---":
            continue
        linhas += 1
        if linhas > 6:
            break
        m = RE_TITULO.match(limpa)
        if not m:
            continue
        tipo = next(t for p, t in TITULO_TIPOS if re.fullmatch(p, m.group(1), re.I))
        anos = re.findall(r"\b(1[89]\d\d|20\d\d)\b", m.group(3))
        if not anos:
            return None
        return tipo, numero_limpo(m.group(2)), anos[0]
    return None


def identidade_por_frontmatter(cabeca: str):
    if not cabeca.startswith("---\n"):
        return None
    campos = dict(re.findall(r'^(norma_tipo|norma_numero|norma_data):\s*"([^"]*)"', cabeca, re.M))
    tipo, numero, data = campos.get("norma_tipo"), campos.get("norma_numero"), campos.get("norma_data")
    if not (tipo and numero and data and re.match(r"\d{4}", data)):
        return None
    if not re.fullmatch(r"[\d.]+", numero):
        return None
    return tipo, numero_limpo(numero), data[:4]


def nomes_municipios(raiz: str) -> dict:
    """Código IBGE -> nome do município, lido do próprio acervo (lei orgânica
    ou cabeçalhos "Município de X"). Só guarda nome único por código."""
    nomes = {}
    base = os.path.join(raiz, "municipais")
    if not os.path.isdir(base):
        return nomes
    for codigo in sorted(os.listdir(base)):
        pasta = os.path.join(base, codigo)
        if not os.path.isdir(pasta):
            continue
        achados = Counter()
        for nome in sorted(os.listdir(pasta)):
            if "lei-organica" not in nome:
                continue
            with open(os.path.join(pasta, nome), encoding="utf-8", errors="replace") as f:
                cabeca = sem_acento(f.read(4000))
            for m in re.finditer(r"municipio\s+d[eoa]s?\s+([a-z' -]{3,40}?)(?=\s*(?:[,.;:(\n-]|$|\s+(?:e|no|na|estado|que)\b))", cabeca):
                achados[m.group(1).strip()] += 1
        if achados:
            nome, _ = achados.most_common(1)[0]
            nomes[codigo] = nome
    return nomes


def indexar_acervo(raiz: str):
    """Mapa (esfera, local, tipo, numero, ano) -> [caminhos relativos]."""
    indice = defaultdict(list)
    for esfera in ("federal", "estaduais", "municipais"):
        base = os.path.join(raiz, esfera)
        if not os.path.isdir(base):
            continue
        for pasta, subpastas, arquivos in os.walk(base):
            rel = os.path.relpath(pasta, raiz).split(os.sep)
            # Edições e anexos não são a norma.
            subpastas[:] = sorted(s for s in subpastas if s not in ("edicoes", "anexos"))
            if esfera == "federal":
                local = ""
            else:
                if len(rel) < 2:
                    continue
                local = rel[1]
            for nome in sorted(arquivos):
                if not nome.endswith(".md") or nome.lower() == "readme.md":
                    continue
                caminho = os.path.join(pasta, nome)
                ident = None
                m = RE_ARQUIVO.match(nome)
                mc = RE_CONSTITUICAO.match(nome)
                if mc:
                    ident = ("constituicao", "", mc.group(1))
                elif m:
                    ident = (m.group(1), numero_limpo(m.group(3)), m.group(2))
                else:
                    with open(caminho, encoding="utf-8", errors="replace") as f:
                        cabeca = f.read(3000)
                    ident = identidade_por_frontmatter(cabeca) or identidade_por_titulo(cabeca)
                    if ident is None and "lei-organica" in nome:
                        anos = re.findall(r"(1[89]\d\d|20\d\d)", nome)
                        ident = ("lei-organica", "", anos[0] if anos else "")
                if ident is None:
                    continue
                tipo, numero, ano = ident
                if tipo == "lei-organica":
                    numero, ano = "", ""  # STF cita LOM só por ano; o acervo nem sempre tem o ano.
                indice[(esfera, local, tipo, numero, ano)].append(os.path.relpath(caminho, raiz))
    return indice


# ---------------------------------------------------------------- precedentes

def secoes(texto: str) -> dict:
    partes = {}
    atual = None
    for linha in texto.splitlines():
        if linha.startswith("## "):
            atual = linha[3:].strip()
            partes[atual] = []
        elif atual is not None:
            partes[atual].append(linha)
    return {k: "\n".join(v).strip() for k, v in partes.items()}


def campo(texto: str, nome: str):
    m = re.search(r"^- \*\*" + re.escape(nome) + r":\*\*\s*(.+)$", texto, re.M)
    return m.group(1).strip() if m else None


RE_SEGMENTO = re.compile(r"\bLEG-(FED|EST|DIS|MUN|IMP|INT|F)\s")


def segmentos_leg(indice_txt: str):
    """Quebra o índice de legislação do STF em entradas. O índice é o primeiro
    parágrafo da seção; o resto (link, aviso) fica fora."""
    indice_txt = re.split(r"\n\s*\n", indice_txt.strip(), maxsplit=1)[0]
    pos = [(m.start(), m.group(1)) for m in RE_SEGMENTO.finditer(indice_txt)]
    for i, (ini, esfera) in enumerate(pos):
        fim = pos[i + 1][0] if i + 1 < len(pos) else len(indice_txt)
        corpo = indice_txt[ini:fim]
        m = re.match(r"LEG-\w+\s+([A-Z]+)(?:-(\d+))?\b", corpo)
        if not m:
            continue
        ano = re.search(r"\bANO-(\d{4})\b", corpo)
        arts = []
        for a in re.findall(r"\bART-0*(\d+)\b", corpo):
            if a not in arts:
                arts.append(a)
        yield {
            "esfera_stf": esfera,
            "codigo": m.group(1),
            "numero": numero_limpo(m.group(2)) if m.group(2) else "",
            "ano": ano.group(1) if ano else "",
            "arts": arts,
            "texto": corpo.strip(),
        }


def uf_do_segmento(texto: str):
    achadas = set(re.findall(r"\((" + "|".join(UFS) + r")\)", texto))
    achadas |= set(re.findall(r"(?:,|-|\s)\s*(" + "|".join(UFS) + r")\s*\)?\s*[.,]?\s*$", texto))
    m = re.search(r"\bDO\s+ESTADO\s+D[EOA]\s+[A-ZÀ-Ú ]+?,\s*(" + "|".join(UFS) + r")\b", texto)
    if m:
        achadas.add(m.group(1))
    return achadas


def municipio_do_segmento(texto: str):
    m = re.search(r"MUNIC[IÍ]PIO\s+D[EOA]S?\s+([A-ZÀ-Ú' -]+?)\s*[,-]\s*(" + "|".join(UFS) + r")\b", texto)
    if not m:
        return None
    return sem_acento(m.group(1)).strip(), m.group(2)


def regex_numero(numero: str) -> str:
    n = int(numero)
    com_ponto = f"{n:,}".replace(",", ".")
    alternativas = {re.escape(com_ponto), str(n)}
    return r"(?<![\d.])0*(?:" + "|".join(sorted(alternativas, key=len, reverse=True)) + r")(?![\d])"


def citacoes_no_texto(texto_n: str, tipo: str, numero: str):
    """Posições (ini, fim) onde o texto normalizado cita tipo + número."""
    if tipo in ("constituicao", "lei-organica"):
        padrao = TIPO_TEXTO[tipo]
        return [(m.start(), m.end()) for m in re.finditer(padrao, texto_n)]
    padrao = re.compile(
        r"\b" + TIPO_TEXTO[tipo] + r"(?P<meio>[^\d;]{0,45}?)(?:n[o°]?s?\s*\.?\s*)?" + regex_numero(numero)
    )
    saida = []
    for m in padrao.finditer(texto_n):
        meio = m.group("meio")
        if PALAVRAS_TIPO.search(meio):
            continue
        saida.append((m.start(), m.end()))
    return saida


RE_ROTULO_ART = re.compile(r"\b(?:arts?\s*\.|artigos?\b)")
RE_TOKEN = re.compile(
    r"\s*(?:"
    r"(?P<num>\d+(?:\.\d{3})*)\s*(?:o|°|\.o)?(?:\s*-\s*[a-z]\b)?"
    r"|(?P<par>(?:§§|paragrafos)\s*\d+\s*(?:o|°)?(?:\s*(?:,|e|a)\s*\d+\s*(?:o|°))*"
    r"|(?:§|paragrafo)\s*(?:unico|\d+\s*(?:o|°)?))"
    r"|(?P<inc>(?:incisos?|inc\.|alineas?|al\.|itens?)\s*[\w,\s]{0,25}?(?=,|\s+e\s|\s+da\s|\s+do\s|$))"
    r"|(?P<rom>\b[ivxl]+\b)"
    r"|(?P<let>\b[a-z]\b\)?)"
    r"|(?P<sep>,|\be\b|\ba\b|\bcaput\b|\bunico\b|\bparagrafo\b|\(|\)|\")"
    r")"
)


def artigos_da_lista(trecho: str):
    """Números de artigo em "arts. 1º, 2º, § 3º, e 5º" (sem parágrafos)."""
    arts = []
    pos = 0
    while pos < len(trecho):
        m = RE_TOKEN.match(trecho, pos)
        if not m or m.end() == pos:
            break
        if m.group("num"):
            arts.append(numero_limpo(m.group("num")))
        pos = m.end()
        if re.match(r"\s*(?:,|e)?\s*(?:arts?\s*\.|artigos?\b)", trecho[pos:]):
            pos = re.match(r"\s*(?:,|e)?\s*(?:arts?\s*\.|artigos?\b)", trecho[pos:]).end() + pos
    return arts, pos


def artigos_colados(texto_n: str, ini: int, fim: int):
    """Artigos citados junto da citação da norma (antes: "art. X da Lei...";
    depois: "Lei ..., art. X")."""
    achados = []
    antes = texto_n[max(0, ini - 220):ini]
    for m in RE_ROTULO_ART.finditer(antes):
        arts, consumido = artigos_da_lista(antes[m.end():])
        resto = antes[m.end() + consumido:]
        # Entre a lista e a norma só pode haver conectivo curto ("da", "do", "todos da").
        if arts and re.fullmatch(r"[\s,]*(?:(?:todos|ambos)\s+)?(?:d[aoe]s?|na|no)?\s*", resto):
            achados.extend(arts)
    depois = texto_n[fim:fim + 120]
    m = re.match(r"\s*(?:,|\()?\s*(?:/\s*\d{2,4}\s*,?\s*)?(?:de\s+\d+[^,;]{0,30}?\d{4}\s*,?\s*)?(?:arts?\s*\.|artigos?\b)", depois)
    if m:
        arts, _ = artigos_da_lista(depois[m.end():])
        achados.extend(arts)
    unicos = []
    for a in achados:
        if a not in unicos:
            unicos.append(a)
    return unicos


def resultado_da_decisao(decisao: str):
    t = sem_acento(decisao)
    achados = []
    for m in re.finditer(r"julg\w*\s+(?:[\w,]+\s+){0,8}?(parcialmente\s+procedente|improcedente|procedentes?(?:,?\s+em\s+parte)?)", t):
        r = re.sub(r"\s+", " ", m.group(1))
        if "em parte" in r:
            r = "parcialmente procedente"
        r = r.replace("procedentes", "procedente")
        if r not in achados:
            achados.append(r)
    if not achados:
        for padrao, rotulo in (
            (r"nao\s+conhec", "não conhecida"),
            (r"prejudicad", "prejudicada"),
            (r"extint", "extinta"),
            (r"(?:deferi|concede|referend)\w*\s+(?:[\w,]+\s+){0,6}?(?:medida\s+)?cautelar", "cautelar deferida"),
            (r"indeferi\w*\s+(?:[\w,]+\s+){0,6}?(?:medida\s+)?cautelar", "cautelar indeferida"),
        ):
            if re.search(padrao, t):
                achados.append(rotulo)
                break
    if not achados:
        return None
    return achados[0] if len(achados) == 1 else "misto: " + "; ".join(achados)


# Fim de frase: ponto seguido de espaço, fora de abreviações comuns em decisões.
RE_FIM_FRASE = re.compile(
    r"(?<!\bart)(?<!\barts)(?<!\bn)(?<!\bnº)(?<!\bn°)(?<!\binc)(?<!\bal)(?<!\bmin)(?<!\bsr)(?<!\bsra)"
    r"(?<!\bfls)(?<!\bdr)(?<!\bdra)(?<!\brel)(?<!\bp)(?<!\bv)(?<!\bex)(?<!\bc)(?<!\bcf)(?<!\bdec)\.\s+",
    re.I,
)


def limites_da_frase(texto: str, ini: int, fim: int, antes: int, depois: int):
    a = 0
    for m in RE_FIM_FRASE.finditer(texto, max(0, ini - antes), ini):
        a = m.end()
    a = max(a, ini - antes, 0)
    m = RE_FIM_FRASE.search(texto, fim)
    b = m.start() + 1 if m else len(texto)
    return a, min(b, fim + depois)


def frase_em(texto: str, ini: int, fim: int) -> str:
    a, b = limites_da_frase(texto, ini, fim, 220, 220)
    return re.sub(r"\s+", " ", texto[a:b]).strip()


RE_DECLARA = re.compile(r"declar(?!ava)\w*\s+(?:a\s+|à\s+)?(?:\w+\s+){0,2}?inconstitucion\w*")
RE_VOTO_VENCIDO = re.compile(r"apos\s+os?\s+votos?|julgavam?\b|que\s+declarava")
# Palavras que, entre a declaração e a citação, mostram que a norma citada não é
# o objeto declarado (é parâmetro, fundamento, norma alteradora etc.).
RE_DESVIO = re.compile(
    r"\b(?:luz|termos|conforme|previst\w*|estabelecid\w*|disciplin\w*|dispost\w*|redacao|alter\w*|"
    r"violacao|ofensa|contrariedade|sob|tese|aplica\w*|editad\w*|promulgacao|publicacao|vigencia)\b"
)
RE_NORMA_ACESSORIA = re.compile(
    r"(?:redacao\s+(?:dada|conferida)|alterad[oa]s?|introduzid[oa]s?|acrescid[oa]s?|inserid[oa]s?|"
    r"incluid[oa]s?|nos\s+termos|com\s+base|previst[oa]s?|em\s+contrariedade|a\s+luz)\s+"
    r"(?:pel[oa]s?|n[oa]s?|d[oa]s?|a[os]?)?\s*(?:(?:arts?\s*\.|artigos?)\s*[\d\sº°o,e]*\s*(?:d[oa]s?)?\s*)?$"
)


def objeto_declarado(texto_n: str, len_decisao: int, ini: int):
    """Se a citação em `ini` é objeto de "declarar a inconstitucionalidade" na
    seção Decisão, devolve o trecho entre a declaração e a citação; senão None."""
    if ini >= len_decisao:
        return None
    melhor = None
    for m in RE_DECLARA.finditer(texto_n, max(0, ini - 400), ini):
        melhor = m
    if melhor is None:
        return None
    entre = texto_n[melhor.end():ini]
    if RE_FIM_FRASE.search(entre) or ";" in entre or RE_DESVIO.search(entre):
        return None
    a, _ = limites_da_frase(texto_n, melhor.start(), melhor.end(), 600, 0)
    if RE_VOTO_VENCIDO.search(texto_n[a:melhor.start()]):
        return None
    if RE_NORMA_ACESSORIA.search(texto_n[max(0, ini - 90):ini]):
        return None
    return entre


# ---------------------------------------------------------------- texto do acervo

def blocos_do_artigo(texto: str, art: str):
    linhas = texto.splitlines()
    # Linha citada entre aspas ("Art. 5º ... (NR)") é texto de norma alteradora, não o artigo.
    # Maiúscula obrigatória: "art. 37" no meio de linha quebrada não abre artigo.
    inicio_art = re.compile(r"^[^\w“\"'«]*(?:Art\.?|ART\.?|Artigo|ARTIGO)\s*(\d+(?:\.\d{3})*)\s*(?:o|°|º|\.o|\.º)?")
    blocos = []
    atual = None
    for linha in linhas:
        m = inicio_art.match(linha)
        if m:
            if atual is not None:
                blocos.append("\n".join(atual))
                atual = None
            if numero_limpo(m.group(1)) == art and not re.match(r"^[^\w“\"'«]*(?:Art|ART|Artigo|ARTIGO)\.?\s*\d+(?:\.\d{3})*\s*[ºo°]?\.?-[A-Z]\b", linha):
                atual = [linha]
        elif atual is not None:
            atual.append(linha)
    if atual is not None:
        blocos.append("\n".join(atual))
    return blocos


def marca_adi_especifica(texto_n: str, classe: str, numero: str) -> bool:
    sigla = {"ADI": r"(?:adi|adin)", "ADC": r"adc", "ADPF": r"adpf"}.get(classe)
    if not sigla:
        return False
    return re.search(r"\b" + sigla + r"s?\b[^\d]{0,20}?" + regex_numero(numero), texto_n) is not None


# ---------------------------------------------------------------- cruzamento

def cruzar(precedentes: str, acervo: str):
    indice = indexar_acervo(acervo)
    municipios = nomes_municipios(acervo)
    municipio_codigo = defaultdict(list)
    for codigo, nome in municipios.items():
        municipio_codigo[(nome, UF_IBGE.get(codigo[:2]))].append(codigo)

    ligacoes = []
    resumo = {}
    pendencias = []
    for pasta, classe in CLASSES.items():
        base = os.path.join(precedentes, "tribunais", "STF", pasta)
        c = Counter()
        if not os.path.isdir(base):
            resumo[classe] = dict(c)
            continue
        for nome in sorted(os.listdir(base)):
            if not nome.endswith(".md") or nome.lower() == "readme.md":
                continue
            c["arquivos"] += 1
            caminho = os.path.join(base, nome)
            with open(caminho, encoding="utf-8") as f:
                bruto = f.read()
            sec = secoes(bruto)
            numero = campo(bruto, "Número") or ""
            fonte = campo(bruto, "Fonte") or ""
            mf = re.search(r"\((https?://[^)]+)\)", fonte)
            decisao = sec.get("Decisão", "")
            texto = "\n\n".join(
                sec.get(k, "") for k in ("Decisão", "Ementa", "Questão submetida a julgamento", "Texto disponibilizado pela fonte")
                if sec.get(k)
            )
            texto_n = sem_acento(texto)
            len_decisao = len(decisao) if decisao else 0  # a Decisão vem primeiro em `texto`
            resultado = resultado_da_decisao(decisao) if classe != "SV" else None
            rel_prec = os.path.relpath(caminho, precedentes)
            base_registro = {
                "classe": classe,
                "numero": numero,
                "resultado": resultado,
                "precedente_path": rel_prec,
                "precedente_fonte_url": mf.group(1) if mf else None,
            }

            if classe == "SV":
                candidatos = citacoes_livres_sv(texto_n)
                origem = "texto"
            else:
                if "Ato impugnado" not in sec:
                    c["sem_indice_de_legislacao"] += 1
                    continue
                c["com_indice_de_legislacao"] += 1
                candidatos = list(entradas_do_indice(sec["Ato impugnado"], c))
                origem = "indice-stf+texto"

            ligou = False
            for cand in candidatos:
                c["entradas_consideradas"] += 1
                if cand.get("motivo"):
                    c[cand["motivo"]] += 1
                    continue
                tipo = cand["tipo"]
                if cand["esfera"] == "municipais":
                    mun = cand["municipio"]
                    codigos = municipio_codigo.get(mun, []) if mun else []
                    if len(codigos) != 1:
                        c["municipio_fora_do_acervo_ou_nao_identificado"] += 1
                        continue
                    local = codigos[0]
                else:
                    local = cand["local"]
                numero_n, ano = cand["numero"], cand["ano"]
                if tipo in ("constituicao",):
                    numero_n = ""
                if tipo == "lei-organica":
                    numero_n, ano = "", ""
                pos = cand.get("pos") or citacoes_no_texto(texto_n, tipo, cand["numero"] or "0")
                if not pos:
                    c["nao_citada_no_texto_da_decisao"] += 1
                    continue
                arquivos = indice.get((cand["esfera"], local, tipo, numero_n, ano), [])
                if not arquivos:
                    c["fora_do_acervo"] += 1
                    continue
                if len(arquivos) > 1:
                    c["ambiguas"] += 1
                    pendencias.append({
                        **base_registro, "motivo": "ambígua", "norma": norma_dict(cand, local),
                        "candidatos": arquivos,
                    })
                    continue
                c["ligacoes_norma"] += 1
                ligou = True
                ini, fim = pos[0]
                arts_texto = []
                for (i, j) in pos:
                    for a in artigos_colados(texto_n, i, j):
                        if a not in arts_texto:
                            arts_texto.append(a)
                    if arts_texto and (ini, fim) == pos[0]:
                        ini, fim = i, j
                arts_ok = [a for a in arts_texto if not cand.get("arts_indice") or a in cand["arts_indice"]]
                if cand.get("arts_indice") is not None and not cand["arts_indice"]:
                    arts_ok = []  # índice sem artigo: não dá para confirmar dispositivo
                c["ligacoes_com_dispositivo"] += 1 if arts_ok else 0
                registro = {
                    **base_registro,
                    "norma": norma_dict(cand, local),
                    "norma_arquivo": arquivos[0],
                    "origem": origem,
                }
                if arts_ok:
                    for a in arts_ok:
                        i, j = ponto_do_artigo(texto_n, pos, a)
                        objeto = objeto_declarado(texto_n, len_decisao, i)
                        ligacoes.append({**registro, "dispositivo": f"art. {a}", "trecho": frase_em(texto, i, j),
                                         "_objeto": objeto})
                else:
                    objeto = None
                    for (i, j) in pos:
                        objeto = objeto_declarado(texto_n, len_decisao, i)
                        if objeto is not None:
                            ini, fim = i, j
                            break
                    ligacoes.append({**registro, "dispositivo": None, "trecho": frase_em(texto, ini, fim),
                                     "_objeto": objeto, "_depois": texto_n[fim:fim + 80]})
            if ligou:
                c["precedentes_com_ligacao"] += 1
        resumo[classe] = dict(sorted(c.items()))
    return ligacoes, resumo, pendencias


def ponto_do_artigo(texto_n, pos, art):
    for (i, j) in pos:
        if art in artigos_colados(texto_n, i, j):
            return i, j
    return pos[0]


def norma_dict(cand, local):
    d = {"esfera": cand["esfera"], "tipo": cand["tipo"], "numero": cand["numero"], "ano": cand["ano"]}
    if cand["esfera"] == "estaduais":
        d["uf"] = local
    if cand["esfera"] == "municipais":
        d["municipio_ibge"] = local
    return d


def entradas_do_indice(indice_txt: str, c: Counter):
    for seg in segmentos_leg(indice_txt):
        cand = {"arts_indice": seg["arts"], "numero": seg["numero"], "ano": seg["ano"]}
        codigo = seg["codigo"]
        if seg["esfera_stf"] == "FED" and codigo in CODIGOS_PARAMETRO:
            continue  # parâmetro de controle, não conta
        if seg["esfera_stf"] in ("IMP", "INT", "F"):
            cand["motivo"] = "esfera_fora_do_acervo"
            yield cand
            continue
        tipo = CODIGO_TIPO.get(codigo)
        if not tipo:
            cand["motivo"] = "tipo_sem_equivalente_no_acervo"
            yield cand
            continue
        cand["tipo"] = tipo
        if tipo not in ("constituicao", "lei-organica") and not seg["numero"]:
            cand["motivo"] = "indice_sem_numero"
            yield cand
            continue
        if tipo != "lei-organica" and not seg["ano"]:
            cand["motivo"] = "indice_sem_ano"
            yield cand
            continue
        if seg["esfera_stf"] == "FED":
            if tipo in ("constituicao", "lei-organica"):
                cand["motivo"] = "tipo_sem_equivalente_no_acervo"
                yield cand
                continue
            cand.update(esfera="federal", local="")
        elif seg["esfera_stf"] in ("EST", "DIS"):
            if seg["esfera_stf"] == "DIS":
                ufs = {"DF"}
            else:
                ufs = uf_do_segmento(seg["texto"])
            if len(ufs) != 1:
                cand["motivo"] = "uf_ausente_ou_ambigua_no_indice"
                yield cand
                continue
            cand.update(esfera="estaduais", local=ufs.pop())
        elif seg["esfera_stf"] == "MUN":
            cand.update(esfera="municipais", local=None, municipio=municipio_do_segmento(seg["texto"]))
        yield cand


RE_CIT_LIVRE = re.compile(
    r"\b(?P<tipo>lei\s+complementar|decreto[\s-]lei|medida\s+provisoria|lei(?!\s+(?:complementar|delegada|organica))|decreto(?![\s-]lei))"
    r"\s*(?:federal\s*)?(?:n[o°]?s?\s*\.?\s*)?(?P<num>\d{1,3}(?:\.\d{3})*|\d+)"
    r"(?:\s*/\s*(?P<a1>\d{4}|\d{2})\b|\s*,\s*de\s+\d{1,2}\s*(?:o|°)?\s+de\s+[a-z]+\s+de\s+(?P<a2>\d{4}))"
)
TIPO_LIVRE = {"lei complementar": "lei-complementar", "decreto-lei": "decreto-lei", "decreto lei": "decreto-lei",
              "medida provisoria": "medida-provisoria", "lei": "lei", "decreto": "decreto"}


def citacoes_livres_sv(texto_n: str):
    if re.search(r"\b(?:estadua(?:l|is)|municipa(?:l|is)|distrita(?:l|is)|do estado|do municipio)\b", texto_n):
        if RE_CIT_LIVRE.search(texto_n):
            yield {"motivo": "sv_cita_norma_nao_federal_possivel"}
        return
    vistos = set()
    for m in RE_CIT_LIVRE.finditer(texto_n):
        tipo = TIPO_LIVRE[re.sub(r"\s+", " ", m.group("tipo")).replace("decreto lei", "decreto-lei")]
        ano = m.group("a2") or m.group("a1")
        if len(ano) == 2:
            # Ano de 2 dígitos: só aceita se o século não for ambíguo no acervo (resolvido adiante).
            ano = ("19" if int(ano) > 30 else "20") + ano
        chave = (tipo, numero_limpo(m.group("num")), ano)
        if chave in vistos:
            continue
        vistos.add(chave)
        yield {"tipo": tipo, "numero": chave[1], "ano": ano, "esfera": "federal", "local": "",
               "arts_indice": None, "pos": [(m.start(), m.end())]}


def dispositivos_sem_marca(ligacoes, acervo: str):
    linhas = []
    cache = {}
    c = Counter()
    for lig in ligacoes:
        if lig["classe"] != "ADI" or lig["resultado"] not in ("procedente", "parcialmente procedente"):
            continue
        objeto = lig["_objeto"]
        if objeto is None:
            continue
        if lig["dispositivo"] is None:
            # Norma inteira só quando a decisão é procedente sem ressalva e o
            # objeto declarado é a norma, não um artigo ou expressão dela.
            if lig["resultado"] != "procedente" or re.search(
                    r"(?:\barts?\s*\.|\bartigos?|§|\bexpress|\bincisos?\b|\bdispositiv|\bparagrafo|\balinea|\bsem\s+reducao|\binterpretacao)", objeto):
                continue
            depois = lig["_depois"]
            if re.search(r"\b(?:na\s+parte|no\s+ponto|na\s+redacao|quanto\s+a|apenas|que\s+(?:alter|acrescent|deu|conferiu))", depois):
                continue
            alvo = "norma inteira"
        else:
            alvo = lig["dispositivo"]
        c["candidatos"] += 1
        arq = lig["norma_arquivo"]
        if arq not in cache:
            with open(os.path.join(acervo, arq), encoding="utf-8", errors="replace") as f:
                cache[arq] = f.read()
        texto = cache[arq]
        texto_n = sem_acento(texto)
        if marca_adi_especifica(texto_n, lig["classe"], lig["numero"]):
            c["com_marca_da_propria_acao"] += 1
            continue
        revogado = False
        if alvo == "norma inteira":
            if RE_MARCA.search(texto_n):
                c["com_marca"] += 1
                continue
        else:
            blocos = blocos_do_artigo(texto, alvo.split()[1])
            if not blocos:
                c["artigo_nao_localizado_no_acervo"] += 1
                continue
            if any(RE_MARCA.search(sem_acento(b)) for b in blocos):
                c["com_marca"] += 1
                continue
            if all(re.fullmatch(r"[\W_]*art\w*\.?\s*\d+\S*\s*\(?\s*vetado\s*\)?[\W_]*", sem_acento(b).strip()) for b in blocos):
                c["artigo_vetado_no_acervo"] += 1
                continue
            revogado = all(re.search(r"\(revogad|~~", sem_acento(b)) for b in blocos)
        c["sem_marca"] += 1
        linhas.append({
            "bloco_menciona_revogacao": "sim" if revogado else "",
            "classe": lig["classe"],
            "numero": lig["numero"],
            "resultado": lig["resultado"],
            "norma_arquivo": arq,
            "dispositivo": alvo,
            "trecho_decisao": lig["trecho"],
            "precedente_path": lig["precedente_path"],
            "precedente_fonte_url": lig["precedente_fonte_url"],
        })
    return linhas, dict(sorted(c.items()))


def escrever(saida: str, ligacoes, resumo, sem_marca, c_sem_marca, pendencias, precedentes_rev):
    os.makedirs(saida, exist_ok=True)
    with open(os.path.join(saida, "precedentes-normas.jsonl"), "w", encoding="utf-8") as f:
        for lig in ligacoes:
            limpo = {k: v for k, v in lig.items() if not k.startswith("_")}
            f.write(json.dumps(limpo, ensure_ascii=False, sort_keys=True) + "\n")
    campos = ["classe", "numero", "resultado", "norma_arquivo", "dispositivo", "bloco_menciona_revogacao",
              "trecho_decisao", "precedente_path", "precedente_fonte_url"]
    with open(os.path.join(saida, "dispositivos-sem-marca.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        w.writerows(sem_marca)
    sem_marca_classe = Counter(l["classe"] for l in sem_marca)
    for classe in resumo:
        resumo[classe]["ligacoes_jsonl"] = sum(1 for l in ligacoes if l["classe"] == classe)
        resumo[classe]["dispositivos_sem_marca"] = sem_marca_classe.get(classe, 0)
    doc = {
        "precedentes_revisao": precedentes_rev,
        "por_classe": resumo,
        "dispositivos_sem_marca": c_sem_marca,
        "ambiguas": pendencias,
    }
    with open(os.path.join(saida, "precedentes-normas-resumo.json"), "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=2, sort_keys=True)
        f.write("\n")


LINHAS_TABELA = [
    ("arquivos (sem README)", "arquivos"),
    ("com índice de legislação", "com_indice_de_legislacao"),
    ("ligações a norma (resolvidas)", "ligacoes_norma"),
    ("ligações com dispositivo", "ligacoes_com_dispositivo"),
    ("linhas no JSONL (uma por dispositivo)", "ligacoes_jsonl"),
    ("ambíguas (não ligadas)", "ambiguas"),
    ("fora do acervo", "fora_do_acervo"),
    ("no índice, mas não citada no texto", "nao_citada_no_texto_da_decisao"),
    ("UF ausente ou ambígua no índice", "uf_ausente_ou_ambigua_no_indice"),
    ("dispositivos sem marca", "dispositivos_sem_marca"),
]
DOC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "PRECEDENTES.md")
INICIO, FIM = "<!-- contagens:inicio -->", "<!-- contagens:fim -->"


def tabela_contagens(doc) -> str:
    """Bloco de contagens do PRECEDENTES.md, gerado do resumo (nunca à mão)."""
    classes = sorted(doc["por_classe"])
    rev = doc.get("precedentes_revisao") or "revisão desconhecida"
    out = [f"Gerado de `results/precedentes-normas-resumo.json` (precedentes em `{rev}`).", "",
           "| contagem | " + " | ".join(classes) + " |",
           "|---|" + "---|" * len(classes)]
    for rotulo, chave in LINHAS_TABELA:
        out.append(f"| {rotulo} | " + " | ".join(str(doc["por_classe"][c].get(chave, 0)) for c in classes) + " |")
    return "\n".join(out)


def bloco_doc(texto: str, tabela: str) -> str:
    i, j = texto.index(INICIO), texto.index(FIM)
    return texto[: i + len(INICIO)] + "\n" + tabela + "\n" + texto[j:]


def atualizar_doc(saida: str, conferir: bool) -> int:
    with open(os.path.join(saida, "precedentes-normas-resumo.json"), encoding="utf-8") as f:
        doc = json.load(f)
    with open(DOC, encoding="utf-8") as f:
        atual = f.read()
    novo = bloco_doc(atual, tabela_contagens(doc))
    if conferir:
        if novo != atual:
            print("PRECEDENTES.md diverge de results/precedentes-normas-resumo.json; rode cruzar_precedentes.py --doc")
            return 1
        print("PRECEDENTES.md em dia com o resumo")
        return 0
    if novo != atual:
        with open(DOC, "w", encoding="utf-8") as f:
            f.write(novo)
    return 0


def revisao_git(caminho: str):
    cabeca = os.path.join(caminho, ".git")
    try:
        if os.path.isfile(cabeca):
            with open(cabeca) as f:
                cabeca = f.read().split("gitdir:", 1)[1].strip()
        with open(os.path.join(cabeca, "HEAD")) as f:
            ref = f.read().strip()
        if ref.startswith("ref:"):
            nome = ref.split(None, 1)[1]
            for base in (cabeca, os.path.join(cabeca, "..", "..")):
                alvo = os.path.join(base, nome)
                if os.path.isfile(alvo):
                    with open(alvo) as f:
                        return f.read().strip()
            return None
        return ref
    except (OSError, IndexError):
        return None


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--precedentes", help="checkout do Licitei/precedentes")
    p.add_argument("--acervo", default=".", help="raiz do Licitei/leis (padrão: .)")
    p.add_argument("--saida", default="results", help="pasta de saída (padrão: results)")
    p.add_argument("--doc", action="store_true", help="regrava a tabela do PRECEDENTES.md a partir do resumo (sozinho ou depois de cruzar)")
    p.add_argument("--conferir-doc", action="store_true", help="falha se a tabela do PRECEDENTES.md divergir do resumo")
    a = p.parse_args(argv)
    if a.conferir_doc:
        return atualizar_doc(a.saida, conferir=True)
    if not a.precedentes:
        if a.doc:
            return atualizar_doc(a.saida, conferir=False)
        p.error("--precedentes é obrigatório para cruzar")
    if not os.path.isdir(os.path.join(a.precedentes, "tribunais", "STF")):
        print(f"erro: {a.precedentes} não parece um checkout do precedentes (falta tribunais/STF)", file=sys.stderr)
        return 2
    ligacoes, resumo, pendencias = cruzar(a.precedentes, a.acervo)
    sem_marca, c_sem_marca = dispositivos_sem_marca(ligacoes, a.acervo)
    escrever(a.saida, ligacoes, resumo, sem_marca, c_sem_marca, pendencias, revisao_git(a.precedentes))
    for classe, c in resumo.items():
        print(f"{classe}: arquivos={c.get('arquivos', 0)} ligacoes_norma={c.get('ligacoes_norma', 0)} "
              f"ligacoes_jsonl={c.get('ligacoes_jsonl', 0)} ambiguas={c.get('ambiguas', 0)} "
              f"dispositivos_sem_marca={c.get('dispositivos_sem_marca', 0)}")
    print("dispositivos-sem-marca:", json.dumps(c_sem_marca, ensure_ascii=False))
    return atualizar_doc(a.saida, conferir=False) if a.doc else 0


if __name__ == "__main__":
    sys.exit(main())
