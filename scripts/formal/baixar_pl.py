#!/usr/bin/env python3
"""Baixa o inteiro teor de um projeto de lei.

`baixar_pl.py` recebe sigla, número, ano e casa, consulta as APIs abertas
da Câmara ou do Senado com espera por hospedeiro e novas tentativas, baixa o
inteiro teor e converte PDF, DOCX ou HTML para texto em
`~/.cache/ci-tmp/leis-formal/pl/<sigla-numero-ano>/`. A conversão preserva
quebras de linha e rótulos estruturais, mas não reconstrói numeração omitida
na fonte.
"""

import argparse
import html.parser
import json
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

UA = "leis-formal/0.1 (+https://github.com/Licitei/leis)"
ULTIMO = {}

class HtmlTexto(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.partes = []
        self.ignorar = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "noscript"}:
            self.ignorar += 1
        if tag in {"p", "br", "div", "tr", "li", "h1", "h2", "h3", "h4", "h5", "h6", "article", "section"}:
            self.partes.append("\n")

    def handle_endtag(self, tag):
        if tag in {"script", "style", "noscript"} and self.ignorar:
            self.ignorar -= 1
        if tag in {"p", "div", "tr", "li", "h1", "h2", "h3", "h4", "h5", "h6", "article", "section"}:
            self.partes.append("\n")

    def handle_data(self, data):
        if not self.ignorar:
            self.partes.append(data)

    def texto(self):
        bruto = "".join(self.partes).replace("\xa0", " ")
        linhas = []
        for ln in bruto.splitlines():
            x = re.sub(r"[ \t]+", " ", ln).strip()
            if x:
                linhas.append(x)
        return "\n".join(linhas) + "\n"

def esperar(host, intervalo):
    agora = time.monotonic()
    anterior = ULTIMO.get(host, 0.0)
    falta = intervalo - (agora - anterior)
    if falta > 0:
        time.sleep(falta)
    ULTIMO[host] = time.monotonic()

def baixar(url, destino=None, tentativas=5, intervalo=1.0):
    host = urllib.parse.urlsplit(url).netloc
    ultima = None
    for vez in range(tentativas):
        esperar(host, intervalo)
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                dados = r.read()
                tipo = r.headers.get("content-type", "").split(";")[0].strip().lower()
                final = r.url
            if destino:
                destino.parent.mkdir(parents=True, exist_ok=True)
                destino.write_bytes(dados)
            return dados, tipo, final
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError) as e:
            ultima = e
            codigo = getattr(e, "code", 0)
            if codigo in {401, 403, 404}:
                break
            time.sleep(min(2 ** vez, 20) + 0.3)
    raise SystemExit(f"falha ao baixar {url}: {ultima}")

def json_url(url, intervalo=1.0):
    dados, _, _ = baixar(url, intervalo=intervalo)
    return json.loads(dados.decode("utf-8"))

def converter_pdf(origem):
    try:
        r = subprocess.run(
            ["pdftotext", "-layout", "-enc", "UTF-8", str(origem), "-"],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=180,
        )
        return r.stdout.decode("utf-8", "replace")
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired):
        try:
            import pypdf
        except ImportError as e:
            raise SystemExit("PDF sem conversor disponível: instale poppler-utils ou pypdf") from e
        leitor = pypdf.PdfReader(str(origem))
        return "\n".join((p.extract_text() or "") for p in leitor.pages) + "\n"

def converter_docx(origem):
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    with zipfile.ZipFile(origem) as z:
        raiz = ET.fromstring(z.read("word/document.xml"))
    linhas = []
    for p in raiz.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p"):
        partes = []
        for no in p.iter():
            if no.tag == "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t" and no.text:
                partes.append(no.text)
            elif no.tag == "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}tab":
                partes.append(" ")
        x = "".join(partes).strip()
        if x:
            linhas.append(x)
    return "\n".join(linhas) + "\n"

def converter_html(dados):
    texto = dados.decode("utf-8", "replace")
    p = HtmlTexto()
    p.feed(texto)
    return p.texto()

def normalizar_texto(txt):
    txt = txt.replace("\r\n", "\n").replace("\r", "\n").replace("\x0c", "\n")
    linhas = []
    for bruta in txt.splitlines():
        ln = bruta.rstrip()
        ln = re.sub(r"[ \t]+", " ", ln).strip()
        if ln:
            linhas.append(ln)
    return "\n".join(linhas) + "\n"

def converter(dados, tipo, nome, bruto):
    low = nome.lower()
    if dados.startswith(b"%PDF") or tipo == "application/pdf" or low.endswith(".pdf"):
        return converter_pdf(bruto)
    if tipo in {"application/vnd.openxmlformats-officedocument.wordprocessingml.document", "application/msword"} or low.endswith(".docx"):
        return converter_docx(bruto)
    if "html" in tipo or low.endswith((".html", ".htm")) or dados.lstrip().lower().startswith((b"<!doctype html", b"<html")):
        return converter_html(dados)
    return normalizar_texto(dados.decode("utf-8", "replace"))

def extensao(tipo, url, dados):
    if dados.startswith(b"%PDF") or tipo == "application/pdf":
        return ".pdf"
    if tipo == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
        return ".docx"
    if "html" in tipo:
        return ".html"
    caminho = urllib.parse.urlsplit(url).path.lower()
    for ext in [".pdf", ".docx", ".doc", ".html", ".htm", ".txt"]:
        if caminho.endswith(ext):
            return ".pdf" if ext == ".pdf" else ".docx" if ext in {".docx", ".doc"} else ".html" if ext in {".html", ".htm"} else ".txt"
    return ".bin"

def lista_textos(x):
    if isinstance(x, list):
        return x
    if isinstance(x, dict):
        return [x]
    return []

def pontuacao_texto(t):
    tipo = (t.get("DescricaoTipoTexto") or "").lower()
    desc = (t.get("DescricaoTexto") or "").lower()
    corpo = tipo + " " + desc
    if any(x in corpo for x in ["emenda", "requerimento", "ata", "ofício", "oficio", "carta", "plano de trabalho", "listagem", "audiência", "audiencia", "ato "]):
        return -1
    if "texto final" in corpo or "texto aprovado" in corpo:
        return 130
    if "substitutivo" in corpo:
        return 120
    if "relatório legislativo" in corpo or "relatorio legislativo" in corpo:
        return 110
    if "projeto de lei" in corpo or "proposta de emenda" in corpo or "medida provisória" in corpo or "medida provisoria" in corpo:
        return 90
    if "avulso inicial" in corpo:
        return 80
    if "parecer" in corpo:
        return 40
    return 1

def escolher_texto(candidatos, versao):
    if versao not in {"original", "ultima"}:
        for _, _, t in candidatos:
            if str(t.get("CodigoTexto", "")) == versao:
                return t
        raise SystemExit(f"versão {versao} não encontrada entre os textos públicos da matéria")
    if versao == "original":
        iniciais = [x for x in candidatos if any(y in ((x[2].get("DescricaoTipoTexto") or "") + " " + (x[2].get("DescricaoTexto") or "")).lower() for y in ["projeto de lei", "proposta de emenda", "medida provisória", "medida provisoria", "avulso inicial"])]
        if not iniciais:
            raise SystemExit("não foi encontrado o texto original da proposição")
        return sorted(iniciais, key=lambda x: (x[1], -x[0]))[0][2]
    return sorted(candidatos, key=lambda x: (x[0], x[1]), reverse=True)[0][2]

def senado(sigla, numero, ano, intervalo, versao):
    base = "https://legis.senado.leg.br/dadosabertos"
    det = json_url(f"{base}/materia/{sigla}/{numero}/{ano}.json", intervalo)
    materia = det.get("DetalheMateria", {}).get("Materia", {})
    ident = materia.get("IdentificacaoMateria", {})
    codigo = ident.get("CodigoMateria")
    if not codigo:
        raise SystemExit(f"{sigla} {numero}/{ano} não encontrado no Senado")
    textos = json_url(f"{base}/materia/textos/{codigo}.json", intervalo)
    m2 = textos.get("TextoMateria", {}).get("Materia", {})
    itens = lista_textos(m2.get("Textos", {}).get("Texto"))
    candidatos = [(pontuacao_texto(t), t.get("DataTexto", ""), t) for t in itens]
    candidatos = [x for x in candidatos if x[0] > 0 and x[2].get("UrlTexto")]
    if not candidatos:
        raise SystemExit(f"{sigla} {numero}/{ano} sem texto público no Senado")
    escolhido = escolher_texto(candidatos, versao)
    meta = {"casa": "senado", "identificacao": ident, "textos": itens, "escolhido": escolhido}
    return escolhido["UrlTexto"], meta

def camara(sigla, numero, ano, intervalo):
    q = urllib.parse.urlencode({"siglaTipo": sigla, "numero": numero, "ano": ano})
    achados = json_url(f"https://dadosabertos.camara.leg.br/api/v2/proposicoes?{q}", intervalo).get("dados", [])
    if not achados:
        raise SystemExit(f"{sigla} {numero}/{ano} não encontrado na Câmara")
    uri = achados[0]["uri"]
    det = json_url(uri, intervalo).get("dados", {})
    url = det.get("urlInteiroTeor") or det.get("statusProposicao", {}).get("url")
    if not url:
        raise SystemExit(f"{sigla} {numero}/{ano} sem urlInteiroTeor na Câmara")
    return url, {"casa": "camara", "proposicao": det, "escolhido": {"UrlTexto": url, "DescricaoTipoTexto": "inteiro teor"}}

def parse_proposicao(s):
    m = re.fullmatch(r"\s*(PLP?|PEC|MPV)\s*(\d+)\s*/\s*(\d{4})\s*", s, re.I)
    if not m:
        raise SystemExit("uso de proposição: PL 4/2025, PLP 123/2024, PEC 45/2019 ou MPV 1167/2023")
    return m.group(1).upper(), str(int(m.group(2))), int(m.group(3))

def main():
    ap = argparse.ArgumentParser(description="baixa inteiro teor de proposição das APIs oficiais")
    ap.add_argument("proposicao", help="ex.: 'PL 4/2025'")
    ap.add_argument("--casa", choices=["senado", "camara", "auto"], default="auto")
    ap.add_argument("--cache", default=str(Path.home()/".cache/ci-tmp/leis-formal/pl"))
    ap.add_argument("--intervalo", type=float, default=1.0)
    ap.add_argument("--versao", default="ultima", help="original, ultima ou CodigoTexto do Senado")
    ap.add_argument("--forcar", action="store_true")
    args = ap.parse_args()
    sigla, numero, ano = parse_proposicao(args.proposicao)
    destino = Path(args.cache).expanduser()/f"{sigla.lower()}-{numero}-{ano}"
    erros = []
    casas = [args.casa] if args.casa != "auto" else ["senado", "camara"]
    url = meta = casa = None
    for c in casas:
        try:
            if c == "senado":
                url, meta = senado(sigla, numero, ano, args.intervalo, args.versao)
            else:
                url, meta = camara(sigla, numero, ano, args.intervalo)
            casa = c
            break
        except SystemExit as e:
            erros.append(str(e))
    if not url:
        raise SystemExit("; ".join(erros))
    escolhido = (meta or {}).get("escolhido", {})
    versao_id = str(escolhido.get("CodigoTexto") or ("camara" if casa == "camara" else args.versao))
    destino = destino/"versoes"/versao_id
    txt_final = destino/"inteiro-teor.txt"
    meta_final = destino/"metadados.json"
    if txt_final.is_file() and meta_final.is_file() and not args.forcar:
        print(txt_final)
        return
    dados, tipo, final = baixar(url, intervalo=args.intervalo)
    ext = extensao(tipo, final, dados)
    bruto = destino/f"inteiro-teor{ext}"
    destino.mkdir(parents=True, exist_ok=True)
    bruto.write_bytes(dados)
    texto = normalizar_texto(converter(dados, tipo, bruto.name, bruto))
    txt_final.write_text(texto, encoding="utf-8")
    meta = meta or {}
    meta.update({
        "proposicao": f"{sigla} {numero}/{ano}",
        "casa_escolhida": casa,
        "versao_solicitada": args.versao,
        "versao_id": versao_id,
        "versao_data": escolhido.get("DataTexto"),
        "versao_url": escolhido.get("UrlTexto") or url,
        "versao_tipo": escolhido.get("DescricaoTipoTexto"),
        "versao_descricao": escolhido.get("DescricaoTexto"),
        "url": url,
        "url_final": final,
        "content_type": tipo,
        "arquivo_bruto": bruto.name,
        "arquivo_texto": txt_final.name,
        "bytes": len(dados),
        "caracteres": len(texto),
    })
    meta_final.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(txt_final)

if __name__ == "__main__":
    main()
