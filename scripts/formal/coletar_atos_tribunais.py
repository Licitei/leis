#!/usr/bin/env python3
"""Coletor modular de atos de suspensão de prazos e feriados dos 12 tribunais prioritários.

Só usa a biblioteca padrão do Python (3.9+). Implementa um adaptador dedicado
para cada um dos 12 tribunais prioritários:
STF, STJ, TST, TJSP, TJRJ, TJMG, TRF1, TRF2, TRF3, TRF4, TRF5 e TRF6.

Regras estritas de proveniência (tolerância zero):
- Rejeita qualquer ato sem `link_oficial` válido em domínio `*.jus.br`, sem
  `trecho` literal não vazio, sem `sha256_trecho` exato ou fora do esquema de
  `scripts/formal/dados/calendario/schema.json`.
- Nunca inventa número de ato, data, texto ou URL: portais que bloqueiam acesso
  automatizado, falham na verificação TLS, excedem timeout ou não expõem atos
  estruturados são registrados em `scripts/formal/dados/calendario/pendentes/tribunais.json`.
- Não é prova formal: trata-se de coleta determinística de atos oficiais com
  validação de esquema e conferência de hash do trecho.

Uso:
    python3 scripts/formal/coletar_atos_tribunais.py --conferir
    python3 scripts/formal/coletar_atos_tribunais.py --coletar
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import re
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Protocol

RAIZ_REPO = Path(__file__).resolve().parents[2]
FORMAL_DIR = Path(__file__).resolve().parent
if str(FORMAL_DIR) not in sys.path:
    sys.path.insert(0, str(FORMAL_DIR))

import validar_calendario as vc  # noqa: E402

DEFAULT_TRIBUNAIS_JSON = RAIZ_REPO / "scripts/formal/dados/calendario/tribunais.json"
DEFAULT_PENDENTES_JSON = RAIZ_REPO / "scripts/formal/dados/calendario/pendentes/tribunais.json"

TRIBUNAIS_PRIORITARIOS: tuple[str, ...] = (
    "STF",
    "STJ",
    "TST",
    "TJSP",
    "TJRJ",
    "TJMG",
    "TRF1",
    "TRF2",
    "TRF3",
    "TRF4",
    "TRF5",
    "TRF6",
)

TRIBUNAIS_SET = frozenset(TRIBUNAIS_PRIORITARIOS)

NOMES_TRIBUNAIS: dict[str, str] = {
    "STF": "Supremo Tribunal Federal",
    "STJ": "Superior Tribunal de Justiça",
    "TST": "Tribunal Superior do Trabalho",
    "TJSP": "Tribunal de Justiça do Estado de São Paulo",
    "TJRJ": "Tribunal de Justiça do Estado do Rio de Janeiro",
    "TJMG": "Tribunal de Justiça do Estado de Minas Gerais",
    "TRF1": "Tribunal Regional Federal da 1ª Região",
    "TRF2": "Tribunal Regional Federal da 2ª Região",
    "TRF3": "Tribunal Regional Federal da 3ª Região",
    "TRF4": "Tribunal Regional Federal da 4ª Região",
    "TRF5": "Tribunal Regional Federal da 5ª Região",
    "TRF6": "Tribunal Regional Federal da 6ª Região",
}

PORTAIS_OFICIAIS: dict[str, str] = {
    "STF": "https://portal.stf.jus.br/",
    "STJ": "https://www.stj.jus.br/",
    "TST": "https://juslaboris.tst.jus.br/",
    "TJSP": "https://www.tjsp.jus.br/",
    "TJRJ": "https://www.tjrj.jus.br/",
    "TJMG": "https://www.tjmg.jus.br/",
    "TRF1": "https://www.trf1.jus.br/",
    "TRF2": "https://www.trf2.jus.br/",
    "TRF3": "https://www.trf3.jus.br/",
    "TRF4": "https://www.trf4.jus.br/",
    "TRF5": "https://www.trf5.jus.br/",
    "TRF6": "https://portal.trf6.jus.br/",
}

MESES_PT: dict[str, int] = {
    "janeiro": 1,
    "jan": 1,
    "fevereiro": 2,
    "fev": 2,
    "março": 3,
    "marco": 3,
    "mar": 3,
    "abril": 4,
    "abr": 4,
    "maio": 5,
    "mai": 5,
    "junho": 6,
    "jun": 6,
    "julho": 7,
    "jul": 7,
    "agosto": 8,
    "ago": 8,
    "setembro": 9,
    "set": 9,
    "outubro": 10,
    "out": 10,
    "novembro": 11,
    "nov": 11,
    "dezembro": 12,
    "dez": 12,
}

USER_AGENT_PADRAO = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

STATUS_PENDENTES_VALIDOS = frozenset(
    {"bloqueado", "erro_tls", "timeout", "erro_http", "sem_ato_estruturado", "pdf_apenas"}
)

CAMPOS_DOC_PENDENTES = frozenset({"versao_schema", "gerado_em", "descricao", "pendentes"})
CAMPOS_ITEM_PENDENTE = frozenset(
    {"codigo", "nome", "portal", "urls_consultadas", "status", "motivo", "detalhe_tecnico"}
)


class ErroProveniencaTribunal(ValueError):
    """Erro lançado quando um ato viola as regras estritas de proveniência."""


class ErroColetaPortal(RuntimeError):
    """Erro técnico explícito ao consultar um portal oficial."""

    def __init__(self, status_classificacao: str, detalhe: str) -> None:
        super().__init__(detalhe)
        self.status_classificacao = status_classificacao
        self.detalhe = detalhe


@dataclass(frozen=True)
class RespostaHttp:
    url_final: str
    status: int
    corpo: str


class ClienteHttp(Protocol):
    def obter_html(self, url: str) -> RespostaHttp: ...


class ClienteHttpUrllib:
    """Cliente HTTP baseado exclusivamente em urllib + SSL padrão."""

    def __init__(self, timeout: int = 20, user_agent: str = USER_AGENT_PADRAO) -> None:
        self.timeout = timeout
        self.user_agent = user_agent
        self.ssl_context = ssl.create_default_context()

    def obter_html(self, url: str) -> RespostaHttp:
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": self.user_agent,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout, context=self.ssl_context) as resp:
                status = getattr(resp, "status", 200)
                if status != 200:
                    raise ErroColetaPortal("erro_http", f"HTTP {status} ao acessar {url}")
                raw = resp.read()
                charset = resp.headers.get_content_charset() or "utf-8"
                texto = raw.decode(charset, errors="replace")
                return RespostaHttp(url_final=resp.geturl(), status=status, corpo=texto)
        except urllib.error.HTTPError as exc:
            klass = "bloqueado" if exc.code in (401, 403, 429) else "erro_http"
            raise ErroColetaPortal(klass, f"HTTP {exc.code} ({exc.reason}) em {url}") from exc
        except urllib.error.URLError as exc:
            motivo = exc.reason
            if isinstance(motivo, ssl.SSLCertVerificationError) or "CERTIFICATE_VERIFY_FAILED" in str(motivo):
                raise ErroColetaPortal("erro_tls", f"Falha de verificação TLS em {url}: {motivo}") from exc
            if isinstance(motivo, TimeoutError) or "timed out" in str(motivo).lower():
                raise ErroColetaPortal("timeout", f"Timeout ao consultar {url}: {motivo}") from exc
            raise ErroColetaPortal("erro_http", f"Erro de rede em {url}: {motivo}") from exc
        except TimeoutError as exc:
            raise ErroColetaPortal("timeout", f"Timeout de leitura em {url}: {exc}") from exc
        except ssl.SSLError as exc:
            raise ErroColetaPortal("erro_tls", f"Erro TLS em {url}: {exc}") from exc


class TabelaHTMLParser(HTMLParser):
    """Extrai linhas de tabelas HTML preservando texto e links por célula."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tabelas: list[list[list[tuple[str, list[str]]]]] = []
        self._em_tabela = False
        self._tabela_atual: list[list[tuple[str, list[str]]]] = []
        self._em_tr = False
        self._linha_atual: list[tuple[str, list[str]]] = []
        self._em_celula = False
        self._texto_celula: list[str] = []
        self._links_celula: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t == "table":
            self._em_tabela = True
            self._tabela_atual = []
        elif t == "tr" and self._em_tabela:
            self._em_tr = True
            self._linha_atual = []
        elif t in ("td", "th") and self._em_tr:
            self._em_celula = True
            self._texto_celula = []
            self._links_celula = []
        elif t == "a" and self._em_celula:
            for k, v in attrs:
                if k.lower() == "href" and v:
                    self._links_celula.append(v.strip())
        elif t == "br" and self._em_celula:
            self._texto_celula.append(" ")

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in ("td", "th") and self._em_celula:
            txt = normalizar_espacos("".join(self._texto_celula))
            self._linha_atual.append((txt, list(self._links_celula)))
            self._em_celula = False
        elif t == "tr" and self._em_tr:
            if self._linha_atual:
                self._tabela_atual.append(self._linha_atual)
            self._em_tr = False
        elif t == "table" and self._em_tabela:
            if self._tabela_atual:
                self.tabelas.append(self._tabela_atual)
            self._em_tabela = False

    def handle_data(self, data: str) -> None:
        if self._em_celula:
            self._texto_celula.append(data)


class LinksHTMLParser(HTMLParser):
    """Extrai pares (href, texto) de âncoras HTML."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[tuple[str, str]] = []
        self._href: str | None = None
        self._buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() == "a":
            href = dict(attrs).get("href")
            if href:
                self._href = href.strip()
                self._buf = []

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "a" and self._href is not None:
            self.links.append((self._href, normalizar_espacos("".join(self._buf))))
            self._href = None
            self._buf = []

    def handle_data(self, data: str) -> None:
        if self._href is not None:
            self._buf.append(data)


def normalizar_espacos(texto: str) -> str:
    limpo = texto.replace("\u200b", "").replace("\ufeff", "").replace("\xa0", " ")
    return re.sub(r"\s+", " ", limpo).strip()


def html_para_linhas(html_texto: str) -> list[str]:
    sem_scripts = re.sub(r"(?is)<(script|style|noscript).*?>.*?</\1>", " ", html_texto)
    sem_comentarios = re.sub(r"(?s)<!--.*?-->", " ", sem_scripts)
    com_quebras = re.sub(
        r"(?i)</?(?:p|div|li|tr|td|th|h[1-6]|br|hr|section|article|blockquote|dd|dt)[^>]*>",
        "\n",
        sem_comentarios,
    )
    sem_tags = re.sub(r"<[^>]+>", "", com_quebras)
    decodificado = html.unescape(sem_tags)
    linhas = [normalizar_espacos(linha) for linha in decodificado.splitlines()]
    return [linha for linha in linhas if linha]


def eh_link_oficial_jus_br(url: object) -> bool:
    if not isinstance(url, str) or not url or any(ch.isspace() for ch in url):
        return False
    if not url.startswith(("https://", "http://")):
        return False
    parsed = urllib.parse.urlsplit(url)
    host = (parsed.hostname or "").lower().rstrip(".")
    if not host:
        return False
    return host == "jus.br" or host.endswith(".jus.br")


def slug_kebab(texto: str, max_len: int | None = None) -> str:
    mapa = str.maketrans(
        "áàâãäéèêëíìîïóòôõöúùûüçñ",
        "aaaaaeeeeiiiiooooouuuucn",
    )
    s = texto.lower().translate(mapa)
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    if max_len is not None:
        s = s[:max_len].strip("-")
    return s


def regra_para_intervalo(inicio: dt.date, fim: dt.date) -> dict[str, Any]:
    if inicio > fim:
        raise ErroProveniencaTribunal(f"Data inicial {inicio} posterior à final {fim}")
    if inicio == fim:
        return {"tipo": "data_unica", "data": inicio.isoformat()}
    if (fim - inicio).days >= 365:
        raise ErroProveniencaTribunal(
            f"Intervalo {inicio}..{fim} excede 364 dias e não pode usar intervalo_anual único"
        )
    return {
        "tipo": "intervalo_anual",
        "inicio_mes": inicio.month,
        "inicio_dia": inicio.day,
        "fim_mes": fim.month,
        "fim_dia": fim.day,
    }


def montar_registro_tribunal(
    *,
    reg_id: str,
    nome: str,
    codigo_tribunal: str,
    tipo: str,
    inicio: dt.date,
    fim: dt.date,
    urn_lexml: str,
    artigo: str,
    link_oficial: str,
    trecho: str,
    observacao: str | None = None,
) -> dict[str, Any]:
    if codigo_tribunal not in TRIBUNAIS_SET:
        raise ErroProveniencaTribunal(f"Código de tribunal inválido: {codigo_tribunal!r}")
    if not eh_link_oficial_jus_br(link_oficial):
        raise ErroProveniencaTribunal(
            f"link_oficial rejeitado (exigido domínio *.jus.br): {link_oficial!r}"
        )
    trecho_limpo = normalizar_espacos(trecho)
    if not trecho_limpo:
        raise ErroProveniencaTribunal("trecho literal obrigatório não pode ser vazio")

    registro: dict[str, Any] = {
        "id": reg_id,
        "nome": normalizar_espacos(nome),
        "regra": regra_para_intervalo(inicio, fim),
        "abrangencia": {"escopo": "tribunal", "codigo": codigo_tribunal},
        "tipo": tipo,
        "norma": {
            "urn_lexml": urn_lexml,
            "artigo": normalizar_espacos(artigo),
            "link_oficial": link_oficial,
            "trecho": trecho_limpo,
            "sha256_trecho": vc.calcular_sha256_trecho(trecho_limpo),
            "arquivo_corpus": None,
        },
        "vigente_de": inicio.isoformat(),
        "vigente_ate": fim.isoformat(),
    }
    if observacao:
        registro["observacao"] = normalizar_espacos(observacao)

    erros = validar_registro_tribunal(registro)
    if erros:
        raise ErroProveniencaTribunal("; ".join(erros))
    return registro


def validar_registro_tribunal(
    registro: object,
    *,
    repo_root: Path | None = None,
    ids_vistos: set[str] | None = None,
    contexto: str = "registro",
) -> list[str]:
    erros = vc.validar_registro(
        registro, repo_root=repo_root, ids_vistos=ids_vistos, contexto=contexto
    )
    if not isinstance(registro, dict):
        return erros

    abr = registro.get("abrangencia")
    if isinstance(abr, dict):
        if abr.get("escopo") != "tribunal":
            erros.append(f"{contexto}: abrangencia.escopo deve ser 'tribunal', obtido {abr.get('escopo')!r}")
        cod = abr.get("codigo")
        if cod not in TRIBUNAIS_SET:
            erros.append(f"{contexto}: abrangencia.codigo {cod!r} fora dos 12 tribunais prioritários")

    norma = registro.get("norma")
    if isinstance(norma, dict):
        link = norma.get("link_oficial")
        if not eh_link_oficial_jus_br(link):
            erros.append(f"{contexto}.norma: 'link_oficial' deve pertencer a domínio *.jus.br, obtido {link!r}")
        if norma.get("arquivo_corpus") is not None:
            erros.append(f"{contexto}.norma: 'arquivo_corpus' deve ser null para atos de tribunais")

    return erros


def _parse_dia_br(token: str) -> int:
    t = token.strip().replace("º", "").replace("°", "")
    return int(t)


def _parse_mes_pt(token: str) -> int:
    chave = token.strip().lower().rstrip(".")
    if chave not in MESES_PT:
        raise ValueError(f"Mês desconhecido: {token!r}")
    return MESES_PT[chave]


@dataclass
class ResultadoTribunal:
    codigo: str
    registros: list[dict[str, Any]] = field(default_factory=list)
    pendencia: dict[str, Any] | None = None


class AdaptadorTribunal:
    """Classe base para adaptadores oficiais por tribunal."""

    codigo: str = ""
    urls_fonte: tuple[str, ...] = ()

    @property
    def nome(self) -> str:
        return NOMES_TRIBUNAIS[self.codigo]

    @property
    def portal(self) -> str:
        return PORTAIS_OFICIAIS[self.codigo]

    def coletar(self, cliente: ClienteHttp) -> ResultadoTribunal:
        raise NotImplementedError

    def _montar_pendencia(
        self,
        *,
        status: str,
        motivo: str,
        detalhe_tecnico: str,
        urls: list[str] | tuple[str, ...] | None = None,
    ) -> ResultadoTribunal:
        return ResultadoTribunal(
            codigo=self.codigo,
            registros=[],
            pendencia={
                "codigo": self.codigo,
                "nome": self.nome,
                "portal": self.portal,
                "urls_consultadas": list(urls if urls is not None else self.urls_fonte),
                "status": status,
                "motivo": motivo,
                "detalhe_tecnico": detalhe_tecnico,
            },
        )


class AdaptadorSTF(AdaptadorTribunal):
    codigo = "STF"
    URL_CALENDARIO = (
        "https://portal.stf.jus.br/textos/verTexto.asp?servico=processoCalendarioStf&pagina=calendarioStf"
    )
    URL_NOTICIA_DEZ_2026 = (
        "https://noticias.stf.jus.br/postsnoticias/stf-nao-tera-expediente-nos-dias-7-e-8-de-dezembro/"
    )
    urls_fonte = (URL_CALENDARIO, URL_NOTICIA_DEZ_2026)

    @staticmethod
    def parse_calendario_html(url: str, html_texto: str) -> list[dict[str, Any]]:
        linhas = html_para_linhas(html_texto)
        registros: list[dict[str, Any]] = []
        i = 0
        while i < len(linhas):
            linha = linhas[i]
            m_unico = re.match(
                r"^((Portaria|Resolução)\s+(\d+)/(\d{4})/(GDG|GPR))\s+-\s+(.+)$",
                linha,
                flags=re.IGNORECASE,
            )
            if m_unico:
                ato_titulo, especie, numero, ano_str, orgao, desc_body = m_unico.groups()
                desc = f"- {desc_body}"
                trecho = linha
            else:
                m_ato = re.fullmatch(
                    r"(Portaria|Resolução)\s+(\d+)/(\d{4})/(GDG|GPR)", linha, flags=re.IGNORECASE
                )
                if not (m_ato and i + 1 < len(linhas) and linhas[i + 1].startswith("- ")):
                    i += 1
                    continue
                especie, numero, ano_str, orgao = m_ato.groups()
                desc = linhas[i + 1]
                trecho = f"{linha} {desc}"

            esp_norm = "portaria" if especie.lower() == "portaria" else "resolucao"
            urn = f"urn:lex:br:supremo.tribunal.federal:{esp_norm}:{ano_str};{numero}"

            # 1) Suspensão "de D1 a D2 de MES de YYYY"
            m_susp = re.search(
                r"Suspende os prazos processuais no período de\s+(\d{1,2})º?\s+a\s+(\d{1,2})º?\s+de\s+([A-Za-zçÇ]+)\s+de\s+(\d{4})",
                desc,
                flags=re.IGNORECASE,
            )
            if m_susp:
                d1, d2, mes_s, ano_ev = m_susp.groups()
                m_num = _parse_mes_pt(mes_s)
                ini = dt.date(int(ano_ev), m_num, int(d1))
                fim = dt.date(int(ano_ev), m_num, int(d2))
                registros.append(
                    montar_registro_tribunal(
                        reg_id=f"stf-{esp_norm}-{numero}-{ano_str}-{slug_kebab(orgao)}-suspensao-{ini.isoformat()}",
                        nome=f"Suspensão de prazos processuais no STF ({especie} {numero}/{ano_str}/{orgao})",
                        codigo_tribunal="STF",
                        tipo="suspensao",
                        inicio=ini,
                        fim=fim,
                        urn_lexml=urn,
                        artigo="ementa",
                        link_oficial=url,
                        trecho=trecho,
                        observacao=f"Publicado na página Calendários do STF ({especie} {numero}/{ano_str}/{orgao}).",
                    )
                )

            # 2) Suspensão "nos dias D1 e D2 de MES de YYYY"
            m_dias = re.search(
                r"suspensa,\s+nos dias\s+(\d{1,2})\s+e\s+(\d{1,2})\s+de\s+([A-Za-zçÇ]+)\s+de\s+(\d{4}),\s+a contagem dos prazos processuais",
                desc,
                flags=re.IGNORECASE,
            )
            if m_dias:
                d1, d2, mes_s, ano_ev = m_dias.groups()
                m_num = _parse_mes_pt(mes_s)
                ini = dt.date(int(ano_ev), m_num, int(d1))
                fim = dt.date(int(ano_ev), m_num, int(d2))
                registros.append(
                    montar_registro_tribunal(
                        reg_id=f"stf-{esp_norm}-{numero}-{ano_str}-{slug_kebab(orgao)}-suspensao-{ini.isoformat()}",
                        nome=f"Suspensão da contagem dos prazos processuais no STF ({especie} {numero}/{ano_str}/{orgao})",
                        codigo_tribunal="STF",
                        tipo="suspensao",
                        inicio=ini,
                        fim=fim,
                        urn_lexml=urn,
                        artigo="caput",
                        link_oficial=url,
                        trecho=trecho,
                        observacao=f"Publicado na página Calendários do STF ({especie} {numero}/{ano_str}/{orgao}).",
                    )
                )

            # 3) Ponto facultativo em dia único "dia D de MES de YYYY"
            m_pf = re.search(
                r"Decreta ponto facultativo.*?dia\s+(\d{1,2})º?\s+de\s+([A-Za-zçÇ]+)\s+de\s+(\d{4})",
                desc,
                flags=re.IGNORECASE,
            )
            if m_pf:
                d1, mes_s, ano_ev = m_pf.groups()
                data_ev = dt.date(int(ano_ev), _parse_mes_pt(mes_s), int(d1))
                registros.append(
                    montar_registro_tribunal(
                        reg_id=f"stf-{esp_norm}-{numero}-{ano_str}-{slug_kebab(orgao)}-pf-{data_ev.isoformat()}",
                        nome=f"Ponto facultativo no STF ({especie} {numero}/{ano_str}/{orgao})",
                        codigo_tribunal="STF",
                        tipo="ponto_facultativo",
                        inicio=data_ev,
                        fim=data_ev,
                        urn_lexml=urn,
                        artigo="ementa",
                        link_oficial=url,
                        trecho=trecho,
                        observacao=f"Publicado na página Calendários do STF ({especie} {numero}/{ano_str}/{orgao}).",
                    )
                )

            # 4) Suspensão no recesso "DD/MM/YYYY a DD/MM/YYYY"
            m_rec = re.search(
                r"suspensão de prazo processual no período de\s+(\d{1,2})/(\d{1,2})/(\d{4})\s+a\s+(\d{1,2})/(\d{1,2})/(\d{4})",
                desc,
                flags=re.IGNORECASE,
            )
            if m_rec:
                d1, m1, y1, d2, m2, y2 = (int(x) for x in m_rec.groups())
                ini = dt.date(y1, m1, d1)
                fim = dt.date(y2, m2, d2)
                registros.append(
                    montar_registro_tribunal(
                        reg_id=f"stf-{esp_norm}-{numero}-{ano_str}-{slug_kebab(orgao)}-recesso-{ini.isoformat()}",
                        nome=f"Suspensão de prazo processual no recesso forense no STF ({especie} {numero}/{ano_str}/{orgao})",
                        codigo_tribunal="STF",
                        tipo="recesso",
                        inicio=ini,
                        fim=fim,
                        urn_lexml=urn,
                        artigo="ementa",
                        link_oficial=url,
                        trecho=trecho,
                        observacao=f"Publicado na página Calendários do STF ({especie} {numero}/{ano_str}/{orgao}).",
                    )
                )
            i += 1
        return registros

    @staticmethod
    def parse_noticia_dez_html(url: str, html_texto: str) -> list[dict[str, Any]]:
        linhas = html_para_linhas(html_texto)
        texto = " ".join(linhas)
        m = re.search(
            r"O Supremo Tribunal Federal \(STF\) não terá expediente na segunda-feira \(7\) e na terça-feira \(8\).*?"
            r"O calendário de feriados e pontos facultativos do STF para 2026 foi estabelecido pela Portaria 189/2025 da Diretoria-Geral do Tribunal\.",
            texto,
        )
        if not m:
            return []
        trecho = m.group(0)
        urn = "urn:lex:br:supremo.tribunal.federal:portaria:2025;189"
        return [
            montar_registro_tribunal(
                reg_id="stf-portaria-189-2025-gdg-pf-2026-12-07",
                nome="Ponto facultativo pré-Dia da Justiça no STF (Portaria 189/2025/GDG)",
                codigo_tribunal="STF",
                tipo="ponto_facultativo",
                inicio=dt.date(2026, 12, 7),
                fim=dt.date(2026, 12, 7),
                urn_lexml=urn,
                artigo="calendário 2026",
                link_oficial=url,
                trecho=trecho,
                observacao="Comunicado oficial STF Notícias referente à Portaria 189/2025/GDG.",
            ),
            montar_registro_tribunal(
                reg_id="stf-portaria-189-2025-gdg-dia-justica-2026-12-08",
                nome="Dia da Justiça no STF (Portaria 189/2025/GDG; Lei 5.010/1966)",
                codigo_tribunal="STF",
                tipo="feriado",
                inicio=dt.date(2026, 12, 8),
                fim=dt.date(2026, 12, 8),
                urn_lexml=urn,
                artigo="calendário 2026",
                link_oficial=url,
                trecho=trecho,
                observacao="Comunicado oficial STF Notícias referente à Portaria 189/2025/GDG.",
            ),
        ]

    def coletar(self, cliente: ClienteHttp) -> ResultadoTribunal:
        registros: list[dict[str, Any]] = []
        erros: list[str] = []
        try:
            r_cal = cliente.obter_html(self.URL_CALENDARIO)
            registros.extend(self.parse_calendario_html(r_cal.url_final, r_cal.corpo))
        except ErroColetaPortal as exc:
            erros.append(exc.detalhe)
        try:
            r_not = cliente.obter_html(self.URL_NOTICIA_DEZ_2026)
            registros.extend(self.parse_noticia_dez_html(r_not.url_final, r_not.corpo))
        except ErroColetaPortal as exc:
            erros.append(exc.detalhe)

        if not registros:
            return self._montar_pendencia(
                status="erro_http" if erros else "sem_ato_estruturado",
                motivo="Portal STF não retornou atos estruturados nesta execução.",
                detalhe_tecnico="; ".join(erros) or "Nenhum padrão esperado encontrado no HTML.",
            )
        return ResultadoTribunal(codigo=self.codigo, registros=registros)


class AdaptadorSTJ(AdaptadorTribunal):
    codigo = "STJ"
    urls_fonte = (
        "https://www.stj.jus.br/sites/portalp/Paginas/Comunicacao/Noticias/2025/17122025-Prazos-processuais-no-tribunal-ficam-suspensos-a-partir-de-sabado--20-.aspx",
        "https://www.stj.jus.br/sites/portalp/Paginas/Comunicacao/Noticias/2026/16042026-Tribunal-nao-tera-expediente-nos-dias-20-e-21-de-abril.aspx",
        "https://www.stj.jus.br/sites/portalp/Paginas/Comunicacao/Noticias/2026/28052026-Tribunal-nao-tera-expediente-nos-dias-4-e-5-de-junho.aspx",
        "https://www.stj.jus.br/sites/portalp/Paginas/Comunicacao/Noticias/2026/25062026-Copa-do-Mundo-STJ-tera-ponto-facultativo-na-segunda-feira--29-.aspx",
        "https://www.stj.jus.br/sites/portalp/paginas/comunicacao/noticias/2026/29062026-prazos-processuais-ficam-suspensos-entre-os-dias-2-e-31-de-julho.aspx",
        "https://www.stj.jus.br/sites/portalp/Paginas/Comunicacao/Noticias/2026/26102026-Tribunal-nao-tera-expediente-na-sexta--30--e-na-segunda--2-.aspx",
        "https://www.stj.jus.br/sites/portalp/Paginas/Comunicacao/Noticias/2026/2122026-Tribunal-nao-tera-expediente-nos-dias-7-e-8-de-dezembro.aspx",
        "https://www.stj.jus.br/sites/portalp/Paginas/Comunicacao/Noticias/2026/11122026-STJ-suspende-prazos-processuais-a-partir-de-20-de-dezembro.aspx",
    )

    @staticmethod
    def parse_noticia_html(url: str, html_texto: str) -> list[dict[str, Any]]:
        linhas = html_para_linhas(html_texto)
        texto = " ".join(linhas)
        regs: list[dict[str, Any]] = []

        # 1) Portaria STJ/GP 941/2025: 20/12/2025 a 31/01/2026
        m_rec_2025 = re.search(
            r"Os prazos processuais no Superior Tribunal de Justiça ficarão suspensos a partir deste sábado \(20\) até o dia 31 de janeiro de 2026, conforme dispõe a Portaria STJ/GP 941/2025\.",
            texto,
        )
        if m_rec_2025:
            regs.append(
                montar_registro_tribunal(
                    reg_id="stj-portaria-gp-941-2025-suspensao-recesso-2025-2026",
                    nome="Suspensão de prazos processuais (recesso e férias coletivas) no STJ (Portaria STJ/GP 941/2025)",
                    codigo_tribunal="STJ",
                    tipo="suspensao",
                    inicio=dt.date(2025, 12, 20),
                    fim=dt.date(2026, 1, 31),
                    urn_lexml="urn:lex:br:superior.tribunal.justica:portaria:2025;941",
                    artigo="caput",
                    link_oficial=url,
                    trecho=m_rec_2025.group(0),
                    observacao="Comunicado oficial do STJ referente à Portaria STJ/GP 941/2025.",
                )
            )

        # 2) Portaria STJ/GDG 1.010/2025: 20 e 21/04/2026
        m_abr = re.search(
            r"Conforme consta na Portaria STJ/GDG 1\.010/2025, o Superior Tribunal de Justiça \(STJ\) não terá expediente na segunda e na terça-feira da próxima semana \(dias 20 e 21\), em razão de ponto facultativo e do feriado previsto no artigo 1º da Lei 662/1949 \(Tiradentes\)\.",
            texto,
        )
        if m_abr:
            regs.append(
                montar_registro_tribunal(
                    reg_id="stj-portaria-gdg-1010-2025-pf-2026-04-20",
                    nome="Ponto facultativo pré-Tiradentes no STJ (Portaria STJ/GDG 1.010/2025)",
                    codigo_tribunal="STJ",
                    tipo="ponto_facultativo",
                    inicio=dt.date(2026, 4, 20),
                    fim=dt.date(2026, 4, 20),
                    urn_lexml="urn:lex:br:superior.tribunal.justica:portaria:2025;1010",
                    artigo="calendário 2026",
                    link_oficial=url,
                    trecho=m_abr.group(0),
                    observacao="Comunicado oficial do STJ referente à Portaria STJ/GDG 1.010/2025.",
                )
            )

        # 3) Portaria STJ/GDG 1.010/2025: 4 e 5/06/2026 (Corpus Christi)
        m_jun = re.search(
            r"o Superior Tribunal de Justiça \(STJ\) não terá expediente na quinta e na sexta-feira da próxima semana \(dias 4 e 5 de junho\), em razão de ponto facultativo \(Corpus Christi\)\.",
            texto,
        )
        if m_jun:
            regs.append(
                montar_registro_tribunal(
                    reg_id="stj-portaria-gdg-1010-2025-corpus-christi-2026-06",
                    nome="Ponto facultativo de Corpus Christi no STJ (Portaria STJ/GDG 1.010/2025)",
                    codigo_tribunal="STJ",
                    tipo="ponto_facultativo",
                    inicio=dt.date(2026, 6, 4),
                    fim=dt.date(2026, 6, 5),
                    urn_lexml="urn:lex:br:superior.tribunal.justica:portaria:2025;1010",
                    artigo="calendário 2026",
                    link_oficial=url,
                    trecho=m_jun.group(0),
                    observacao="Portaria STJ/GDG 1.010/2025: sem expediente nos dias 4 e 5 de junho de 2026.",
                )
            )

        # 4) Portaria STJ/GP 461/2026: 29/06/2026
        m_copa = re.search(
            r"O Superior Tribunal de Justiça \(STJ\) publicou a Portaria STJ/GP 461/2026, que estabelece ponto facultativo na próxima segunda-feira \(29\), em razão do jogo da Seleção Brasileira na abertura da segunda fase da Copa do Mundo\. Os prazos processuais ficam automaticamente prorrogados para o dia 30 de junho, nos termos do artigo 224, parágrafo 1º, do Código de Processo Civil\.",
            texto,
        )
        if m_copa:
            regs.append(
                montar_registro_tribunal(
                    reg_id="stj-portaria-gp-461-2026-pf-2026-06-29",
                    nome="Ponto facultativo no STJ em 29/06/2026 (Portaria STJ/GP 461/2026)",
                    codigo_tribunal="STJ",
                    tipo="ponto_facultativo",
                    inicio=dt.date(2026, 6, 29),
                    fim=dt.date(2026, 6, 29),
                    urn_lexml="urn:lex:br:superior.tribunal.justica:portaria:2026;461",
                    artigo="caput",
                    link_oficial=url,
                    trecho=m_copa.group(0),
                    observacao="Comunicado oficial do STJ de 25/06/2026 referente à Portaria STJ/GP 461/2026.",
                )
            )

        # 5) Portaria STJ/GP 455/2026: 2 a 31 de julho de 2026
        m_jul = re.search(
            r"O\s*Superior Tribunal de Justiça \(STJ\) informa que, devido às férias forenses, os prazos processuais ficarão suspensos de 2 a 31 de julho, conforme consta da Portaria STJ/GP 455/2026\.",
            texto,
        )
        if m_jul:
            regs.append(
                montar_registro_tribunal(
                    reg_id="stj-portaria-gp-455-2026-suspensao-julho-2026",
                    nome="Suspensão de prazos processuais (férias forenses de julho/2026) no STJ (Portaria STJ/GP 455/2026)",
                    codigo_tribunal="STJ",
                    tipo="suspensao",
                    inicio=dt.date(2026, 7, 2),
                    fim=dt.date(2026, 7, 31),
                    urn_lexml="urn:lex:br:superior.tribunal.justica:portaria:2026;455",
                    artigo="caput",
                    link_oficial=url,
                    trecho=m_jul.group(0),
                    observacao="Comunicado oficial do STJ referente à Portaria STJ/GP 455/2026.",
                )
            )

        # 6) Portaria STJ/GDG 1.010/2025: 30/10/2026 (transferência Servidor Público)
        m_out = re.search(
            r"Conforme consta na Portaria STJ/GDG 1\.010/2025, o Superior Tribunal de Justiça \(STJ\) não terá expediente na próxima sexta-feira \(30\), em razão da transferência do ponto facultativo do Dia do Servidor Público, comemorado em 28 de outubro e instituído pelo artigo 236 da Lei 8\.112/1990\.",
            texto,
        )
        if m_out:
            regs.append(
                montar_registro_tribunal(
                    reg_id="stj-portaria-gdg-1010-2025-servidor-2026-10-30",
                    nome="Transferência do Dia do Servidor Público no STJ (Portaria STJ/GDG 1.010/2025)",
                    codigo_tribunal="STJ",
                    tipo="ponto_facultativo",
                    inicio=dt.date(2026, 10, 30),
                    fim=dt.date(2026, 10, 30),
                    urn_lexml="urn:lex:br:superior.tribunal.justica:portaria:2025;1010",
                    artigo="calendário 2026",
                    link_oficial=url,
                    trecho=m_out.group(0),
                    observacao="Comunicado oficial do STJ de 26/10/2026 referente à Portaria STJ/GDG 1.010/2025.",
                )
            )

        # 7) Portaria STJ/GDG 1.010/2025: 7 e 8 de dezembro de 2026
        m_dez = re.search(
            r"Conforme previsto na Portaria STJ/GDG 1\.010/2025, o Superior Tribunal de Justiça \(STJ\) não terá expediente nos dias 7 e 8 de dezembro, em virtude de ponto facultativo e do feriado do Dia da Justiça \(Lei 5\.010/1966\), respectivamente\.",
            texto,
        )
        if m_dez:
            regs.append(
                montar_registro_tribunal(
                    reg_id="stj-portaria-gdg-1010-2025-pf-2026-12-07",
                    nome="Ponto facultativo pré-Dia da Justiça no STJ (Portaria STJ/GDG 1.010/2025)",
                    codigo_tribunal="STJ",
                    tipo="ponto_facultativo",
                    inicio=dt.date(2026, 12, 7),
                    fim=dt.date(2026, 12, 7),
                    urn_lexml="urn:lex:br:superior.tribunal.justica:portaria:2025;1010",
                    artigo="calendário 2026",
                    link_oficial=url,
                    trecho=m_dez.group(0),
                    observacao="Comunicado oficial do STJ de 02/12/2026 referente à Portaria STJ/GDG 1.010/2025.",
                )
            )
            regs.append(
                montar_registro_tribunal(
                    reg_id="stj-portaria-gdg-1010-2025-dia-justica-2026-12-08",
                    nome="Dia da Justiça no STJ (Portaria STJ/GDG 1.010/2025; Lei 5.010/1966)",
                    codigo_tribunal="STJ",
                    tipo="feriado",
                    inicio=dt.date(2026, 12, 8),
                    fim=dt.date(2026, 12, 8),
                    urn_lexml="urn:lex:br:superior.tribunal.justica:portaria:2025;1010",
                    artigo="calendário 2026",
                    link_oficial=url,
                    trecho=m_dez.group(0),
                    observacao="Comunicado oficial do STJ de 02/12/2026 referente à Portaria STJ/GDG 1.010/2025.",
                )
            )

        # 8) Portaria STJ/GP 1.038/2026: 20/12/2026 a 31/01/2027
        m_rec_2026 = re.search(
            r"Os prazos processuais no Superior Tribunal de Justiça \(STJ\) ficarão suspensos de 20 de dezembro de 2026 a 31 de janeiro de 2027, conforme dispõe a Portaria STJ/GP 1\.038/2026\.",
            texto,
        )
        if m_rec_2026:
            regs.append(
                montar_registro_tribunal(
                    reg_id="stj-portaria-gp-1038-2026-suspensao-recesso-2026-2027",
                    nome="Suspensão de prazos processuais (recesso e férias coletivas) no STJ (Portaria STJ/GP 1.038/2026)",
                    codigo_tribunal="STJ",
                    tipo="suspensao",
                    inicio=dt.date(2026, 12, 20),
                    fim=dt.date(2027, 1, 31),
                    urn_lexml="urn:lex:br:superior.tribunal.justica:portaria:2026;1038",
                    artigo="caput",
                    link_oficial=url,
                    trecho=m_rec_2026.group(0),
                    observacao="Comunicado oficial do STJ referente à Portaria STJ/GP 1.038/2026.",
                )
            )

        return regs

    def coletar(self, cliente: ClienteHttp) -> ResultadoTribunal:
        registros: list[dict[str, Any]] = []
        erros: list[str] = []
        for url in self.urls_fonte:
            try:
                resp = cliente.obter_html(url)
                registros.extend(self.parse_noticia_html(resp.url_final, resp.corpo))
            except ErroColetaPortal as exc:
                erros.append(exc.detalhe)

        if not registros:
            return self._montar_pendencia(
                status="erro_http" if erros else "sem_ato_estruturado",
                motivo="Portal STJ não retornou atos estruturados nesta execução.",
                detalhe_tecnico="; ".join(erros) or "Nenhum padrão esperado encontrado.",
            )
        return ResultadoTribunal(codigo=self.codigo, registros=registros)


class AdaptadorTST(AdaptadorTribunal):
    codigo = "TST"
    URL_JUSLABORIS_LISTA = (
        "https://juslaboris.tst.jus.br/browse?type=subject&value=Suspens%C3%A3o+de+prazo&sort_by=2&order=DESC"
    )
    URL_ATO_CONJ_68 = "https://juslaboris.tst.jus.br/handle/20.500.12178/273381"
    urls_fonte = (URL_JUSLABORIS_LISTA, URL_ATO_CONJ_68)

    @staticmethod
    def parse_item_html(url: str, html_texto: str) -> list[dict[str, Any]]:
        linhas = html_para_linhas(html_texto)
        texto = " ".join(linhas)
        regs: list[dict[str, Any]] = []

        # Extrai Ato Conjunto n. 68/TST.CSJT.GP, de 13 de novembro de 2026 (ou similares com datas explícitas na ementa HTML)
        m = re.search(
            r"(Ato Conjunto n\.\s*68/TST\.CSJT\.GP, de 13 de novembro de 2026.*?"
            r"Dispõe sobre a suspensão da contagem dos prazos processuais, no âmbito da Justiça do Trabalho, nos dias 12 e 13 de novembro de 2026, em razão da instabilidade dos serviços da Microsoft\.)",
            texto,
        )
        if m:
            # Usa a sentença exata da ementa
            m_em = re.search(
                r"Dispõe sobre a suspensão da contagem dos prazos processuais, no âmbito da Justiça do Trabalho, nos dias 12 e 13 de novembro de 2026, em razão da instabilidade dos serviços da Microsoft\.",
                texto,
            )
            assert m_em is not None
            regs.append(
                montar_registro_tribunal(
                    reg_id="tst-ato-conjunto-68-2026-suspensao-2026-11-12-13",
                    nome="Suspensão da contagem dos prazos processuais no TST/JT (Ato Conjunto n. 68/TST.CSJT.GP)",
                    codigo_tribunal="TST",
                    tipo="suspensao",
                    inicio=dt.date(2026, 11, 12),
                    fim=dt.date(2026, 11, 13),
                    urn_lexml="urn:lex:br:tribunal.superior.trabalho:ato.conjunto:2026-11-13;68",
                    artigo="ementa",
                    link_oficial=url,
                    trecho=m_em.group(0),
                    observacao="Metadado oficial na biblioteca digital JusLaboris do TST (Ato Conjunto n. 68/TST.CSJT.GP, de 13/11/2026).",
                )
            )
        return regs

    def coletar(self, cliente: ClienteHttp) -> ResultadoTribunal:
        registros: list[dict[str, Any]] = []
        erros: list[str] = []
        urls_itens: list[str] = [self.URL_ATO_CONJ_68]
        try:
            r_lista = cliente.obter_html(self.URL_JUSLABORIS_LISTA)
            parser = LinksHTMLParser()
            parser.feed(r_lista.corpo)
            for href, label in parser.links:
                if href.startswith("/handle/20.500.12178/") and ("2025" in label or "2026" in label):
                    full = urllib.parse.urljoin("https://juslaboris.tst.jus.br", href)
                    if full not in urls_itens:
                        urls_itens.append(full)
        except ErroColetaPortal as exc:
            erros.append(exc.detalhe)

        for u in urls_itens[:10]:
            try:
                r_item = cliente.obter_html(u)
                registros.extend(self.parse_item_html(r_item.url_final, r_item.corpo))
            except ErroColetaPortal as exc:
                erros.append(exc.detalhe)

        if not registros:
            return self._montar_pendencia(
                status="erro_http" if erros else "pdf_apenas",
                motivo="JusLaboris TST sem atos com datas explícitas em HTML nesta execução.",
                detalhe_tecnico="; ".join(erros) or "Itens consultados trazem datas apenas no PDF anexo.",
                urls=urls_itens,
            )
        return ResultadoTribunal(codigo=self.codigo, registros=registros)


class AdaptadorTJSP(AdaptadorTribunal):
    codigo = "TJSP"
    URL_SUSPENSAO_LISTA = "https://www.tjsp.jus.br/CanaisComunicacao/Feriados/Suspensao"
    URL_INDISPONIBILIDADE_LISTA = "https://www.tjsp.jus.br/Indisponibilidade"
    URL_COM_83777 = "https://www.tjsp.jus.br/CanaisComunicacao/Feriados/Comunicado?codigoComunicado=83777&pagina=1"
    URL_IND_84328 = "https://www.tjsp.jus.br/Indisponibilidade/Comunicado?codigoComunicado=84328&pagina=1"
    URL_IND_83216 = "https://www.tjsp.jus.br/Indisponibilidade/Comunicado?codigoComunicado=83216&pagina=1"
    URL_IND_80432 = "https://www.tjsp.jus.br/Indisponibilidade/Comunicado?codigoComunicado=80432&pagina=1"
    URL_IND_80438 = "https://www.tjsp.jus.br/Indisponibilidade/Comunicado?codigoComunicado=80438&pagina=1"
    urls_fonte = (
        URL_COM_83777,
        URL_IND_84328,
        URL_IND_83216,
        URL_IND_80432,
        URL_IND_80438,
    )

    @staticmethod
    def parse_comunicado_html(url: str, html_texto: str) -> list[dict[str, Any]]:
        linhas = html_para_linhas(html_texto)
        texto = " ".join(linhas)
        regs: list[dict[str, Any]] = []

        # 1) Portaria Presidência CNJ 551/2026 publicada na seção de Suspensão de Prazo do TJSP
        m_cnj = re.search(
            r"Portaria Presidência Nº 551 DE 13 DE novembro DE 2026\.\s*"
            r"Dispõe sobre a suspensão dos prazos processuais nos dias 12 e 13 de novembro de 2026, em razão da instabilidade dos serviços da Microsoft\.",
            texto,
        )
        if m_cnj:
            regs.append(
                montar_registro_tribunal(
                    reg_id="tjsp-portaria-cnj-551-2026-suspensao-2026-11-12-13",
                    nome="Suspensão dos prazos processuais no TJSP (Portaria Presidência CNJ nº 551/2026)",
                    codigo_tribunal="TJSP",
                    tipo="suspensao",
                    inicio=dt.date(2026, 11, 12),
                    fim=dt.date(2026, 11, 13),
                    urn_lexml="urn:lex:br:conselho.nacional.justica:portaria:2026-11-13;551",
                    artigo="ementa",
                    link_oficial=url,
                    trecho=m_cnj.group(0),
                    observacao="Publicado no portal oficial de Suspensões de Prazo do TJSP (Comunicado 83777).",
                )
            )

        # 2) Indisponibilidade geral > 60 minutos em sistema processual (EPROC / Portal de Custas / e-SAJ)
        m_cod = re.search(r"codigoComunicado=(\d+)", url)
        cod_com = m_cod.group(1) if m_cod else "0"

        m_ind_unico = re.search(
            r"(Para os fins do artigo 8º da Resolução TJSP nº 551/2011.*?apresentou [Ii]ndisponibilidade.*?do dia (\d{2})/(\d{2})/(\d{4})\.)",
            texto,
        )
        if m_ind_unico and "acesso a mídias" not in m_ind_unico.group(1).lower():
            trecho_i, d_s, m_s, y_s = m_ind_unico.groups()
            data_ev = dt.date(int(y_s), int(m_s), int(d_s))
            regs.append(
                montar_registro_tribunal(
                    reg_id=f"tjsp-indisponibilidade-comunicado-{cod_com}-{data_ev.isoformat()}",
                    nome=f"Indisponibilidade de sistema eletrônico no TJSP ({data_ev.strftime('%d/%m/%Y')})",
                    codigo_tribunal="TJSP",
                    tipo="indisponibilidade",
                    inicio=data_ev,
                    fim=data_ev,
                    urn_lexml=f"urn:lex:br:sao.paulo:tribunal.justica:comunicado:{data_ev.isoformat()};{cod_com}",
                    artigo="comunicado STI",
                    link_oficial=url,
                    trecho=trecho_i,
                    observacao=f"Aviso oficial de indisponibilidade STI/TJSP (Comunicado {cod_com}; art. 8º da Resolução TJSP 551/2011).",
                )
            )
            return regs

        m_ind_mesmo_dia = re.search(
            r"(Para os fins do artigo 8º da Resolução TJSP nº 551/2011.*?apresentou indisponibilidade de todos os seus serviços por período superior a 60 minutos, a partir das \d{2}h\d{2} do dia (\d{2})/(\d{2})/(\d{4}), sendo restabelecido o serviço às \d{2}h(?:\d{2})? do mesmo dia\.)",
            texto,
        )
        if m_ind_mesmo_dia:
            trecho_i, d_s, m_s, y_s = m_ind_mesmo_dia.groups()
            data_ev = dt.date(int(y_s), int(m_s), int(d_s))
            regs.append(
                montar_registro_tribunal(
                    reg_id=f"tjsp-indisponibilidade-comunicado-{cod_com}-{data_ev.isoformat()}",
                    nome=f"Indisponibilidade de sistema eletrônico no TJSP ({data_ev.strftime('%d/%m/%Y')})",
                    codigo_tribunal="TJSP",
                    tipo="indisponibilidade",
                    inicio=data_ev,
                    fim=data_ev,
                    urn_lexml=f"urn:lex:br:sao.paulo:tribunal.justica:comunicado:{data_ev.isoformat()};{cod_com}",
                    artigo="comunicado STI",
                    link_oficial=url,
                    trecho=trecho_i,
                    observacao=f"Aviso oficial de indisponibilidade STI/TJSP (Comunicado {cod_com}; art. 8º da Resolução TJSP 551/2011).",
                )
            )
            return regs

        m_ind_eproc_mesmo = re.search(
            r"(Para os fins do artigo 8º da Resolução TJSP nº 551/2011.*?apresentaram indisponibilidade de todos os seus serviços por período superior a 60 minutos, a partir das \d{2}h\d{2} do dia (\d{2})/(\d{2})/(\d{4}), sendo restabelecido o serviço às \d{2}h(?:\d{2})? do mesmo dia\.)",
            texto,
        )
        if m_ind_eproc_mesmo:
            trecho_i, d_s, m_s, y_s = m_ind_eproc_mesmo.groups()
            data_ev = dt.date(int(y_s), int(m_s), int(d_s))
            regs.append(
                montar_registro_tribunal(
                    reg_id=f"tjsp-indisponibilidade-comunicado-{cod_com}-{data_ev.isoformat()}",
                    nome=f"Indisponibilidade de sistema eproc no TJSP ({data_ev.strftime('%d/%m/%Y')})",
                    codigo_tribunal="TJSP",
                    tipo="indisponibilidade",
                    inicio=data_ev,
                    fim=data_ev,
                    urn_lexml=f"urn:lex:br:sao.paulo:tribunal.justica:comunicado:{data_ev.isoformat()};{cod_com}",
                    artigo="comunicado STI",
                    link_oficial=url,
                    trecho=trecho_i,
                    observacao=f"Aviso oficial de indisponibilidade STI/TJSP (Comunicado {cod_com}; art. 8º da Resolução TJSP 551/2011).",
                )
            )
            return regs

        m_ind_intervalo = re.search(
            r"(Para os fins do artigo 8º da Resolução TJSP nº 551/2011.*?O início do problema ocorreu por volta de \d{2}h\d{2} do dia (\d{2})/(\d{2})/(\d{4}), com a normalização dos serviços de forma gradual a partir de \d{2}h\d{2} do dia (\d{2})/(\d{2})/(\d{4})\.)",
            texto,
        )
        if m_ind_intervalo:
            trecho_i, d1, m1, y1, d2, m2, y2 = m_ind_intervalo.groups()
            ini = dt.date(int(y1), int(m1), int(d1))
            fim = dt.date(int(y2), int(m2), int(d2))
            regs.append(
                montar_registro_tribunal(
                    reg_id=f"tjsp-indisponibilidade-comunicado-{cod_com}-{ini.isoformat()}",
                    nome=f"Instabilidade e-SAJ/autenticação no TJSP ({ini.strftime('%d/%m/%Y')} a {fim.strftime('%d/%m/%Y')})",
                    codigo_tribunal="TJSP",
                    tipo="indisponibilidade",
                    inicio=ini,
                    fim=fim,
                    urn_lexml=f"urn:lex:br:sao.paulo:tribunal.justica:comunicado:{fim.isoformat()};{cod_com}",
                    artigo="comunicado STI",
                    link_oficial=url,
                    trecho=trecho_i,
                    observacao=f"Aviso oficial de indisponibilidade STI/TJSP (Comunicado {cod_com}).",
                )
            )

        return regs

    def coletar(self, cliente: ClienteHttp) -> ResultadoTribunal:
        registros: list[dict[str, Any]] = []
        erros: list[str] = []
        for u in self.urls_fonte:
            try:
                r = cliente.obter_html(u)
                registros.extend(self.parse_comunicado_html(r.url_final, r.corpo))
            except ErroColetaPortal as exc:
                erros.append(exc.detalhe)

        if not registros:
            return self._montar_pendencia(
                status="erro_http" if erros else "sem_ato_estruturado",
                motivo="Portal TJSP não retornou comunicados estruturados nesta execução.",
                detalhe_tecnico="; ".join(erros) or "Nenhum padrão esperado encontrado.",
            )
        return ResultadoTribunal(codigo=self.codigo, registros=registros)


class AdaptadorTJRJ(AdaptadorTribunal):
    codigo = "TJRJ"
    urls_fonte = (
        "https://www.tjrj.jus.br/web/portal-conhecimento/feriados-locais-e-suspensao-de-prazos",
        "https://www.tjrj.jus.br/documents/d/portal-conhecimento/suspensao-prazos-1a-e-2a-instancia_2026_seesc",
    )

    @staticmethod
    def parse_html(url: str, html_texto: str) -> list[dict[str, Any]]:
        parser = TabelaHTMLParser()
        parser.feed(html_texto)
        registros: list[dict[str, Any]] = []
        for tabela in parser.tabelas:
            for linha in tabela:
                cols = [c[0] for c in linha]
                if len(cols) >= 4 and re.fullmatch(r"\d{2}/\d{2}/\d{4}", cols[0]):
                    d_s, m_s, y_s = cols[0].split("/")
                    data_ev = dt.date(int(y_s), int(m_s), int(d_s))
                    trecho = " | ".join(cols[:4])
                    registros.append(
                        montar_registro_tribunal(
                            reg_id=f"tjrj-ato-{data_ev.isoformat()}-{slug_kebab(cols[1], 24)}",
                            nome=f"{cols[3]} ({cols[1]})",
                            codigo_tribunal="TJRJ",
                            tipo="suspensao",
                            inicio=data_ev,
                            fim=data_ev,
                            urn_lexml=f"urn:lex:br:rio.janeiro:tribunal.justica:ato:{data_ev.isoformat()};0",
                            artigo="tabela oficial",
                            link_oficial=url,
                            trecho=trecho,
                        )
                    )
        return registros

    def coletar(self, cliente: ClienteHttp) -> ResultadoTribunal:
        erros: list[str] = []
        status_final = "erro_http"
        for u in self.urls_fonte:
            try:
                resp = cliente.obter_html(u)
                regs = self.parse_html(resp.url_final, resp.corpo)
                if regs:
                    return ResultadoTribunal(codigo=self.codigo, registros=regs)
            except ErroColetaPortal as exc:
                status_final = exc.status_classificacao
                erros.append(exc.detalhe)

        return self._montar_pendencia(
            status=status_final,
            motivo="Portal TJRJ falhou na verificação TLS padrão (cadeia de certificados incompleta no servidor).",
            detalhe_tecnico="; ".join(erros) or "Sem atos estruturados extraídos.",
        )


class AdaptadorTJMG(AdaptadorTribunal):
    codigo = "TJMG"
    URL_2026_PC1798 = (
        "https://www.tjmg.jus.br/portal-tjmg/informes/calendario-de-feriados-em-2026-suspensoes-de-expediente-8ACC82199D7078B3019D8C7151B001C9-00.htm"
    )
    URL_2026_PC1764 = (
        "https://www.tjmg.jus.br/portal-tjmg/informes/calendario-de-feriados-em-2026-suspensoes-de-expediente.htm"
    )
    URL_2025_PC1658 = (
        "https://www.tjmg.jus.br/portal-tjmg/informes/calendario-de-feriados-em-2025-suspensoes-de-expediente-8ACC80ED963CE54A019667F86772692C-00.htm"
    )
    urls_fonte = (URL_2026_PC1798, URL_2026_PC1764, URL_2025_PC1658)

    @staticmethod
    def parse_informe_html(url: str, html_texto: str) -> list[dict[str, Any]]:
        linhas = html_para_linhas(html_texto)
        texto = " ".join(linhas)
        regs: list[dict[str, Any]] = []

        if "Portaria Conjunta 1.798/PR/2026" in texto:
            urn = "urn:lex:br:minas.gerais:tribunal.justica:portaria.conjunta:2026;1798"
            padroes: list[tuple[str, str, str, dt.date, dt.date, str]] = [
                (
                    r"1º a 6 de janeiro: Feriado Forense",
                    "tjmg-pc-1798-2026-feriado-forense-jan",
                    "Feriado Forense de janeiro no TJMG (Portaria Conjunta 1.798/PR/2026)",
                    dt.date(2026, 1, 1),
                    dt.date(2026, 1, 6),
                    "feriado",
                ),
                (
                    r"16, 17 e 18 de fevereiro: Segunda e Terça-feira de Carnaval e Quarta-feira de Cinzas",
                    "tjmg-pc-1798-2026-carnaval",
                    "Carnaval e Quarta-feira de Cinzas no TJMG (Portaria Conjunta 1.798/PR/2026)",
                    dt.date(2026, 2, 16),
                    dt.date(2026, 2, 18),
                    "feriado",
                ),
                (
                    r"1º, 2 e 3 de abril: Semana Santa",
                    "tjmg-pc-1798-2026-semana-santa",
                    "Semana Santa no TJMG (Portaria Conjunta 1.798/PR/2026)",
                    dt.date(2026, 4, 1),
                    dt.date(2026, 4, 3),
                    "feriado",
                ),
                (
                    r"30 de outubro: dia em que se comemora, no estado de Minas Gerais, o Dia do Funcionário Público",
                    "tjmg-pc-1798-2026-servidor-publico",
                    "Dia do Funcionário Público em Minas Gerais no TJMG (Portaria Conjunta 1.798/PR/2026)",
                    dt.date(2026, 10, 30),
                    dt.date(2026, 10, 30),
                    "feriado",
                ),
                (
                    r"8 de dezembro: Dia da Justiça",
                    "tjmg-pc-1798-2026-dia-da-justica",
                    "Dia da Justiça no TJMG (Portaria Conjunta 1.798/PR/2026)",
                    dt.date(2026, 12, 8),
                    dt.date(2026, 12, 8),
                    "feriado",
                ),
                (
                    r"20 a 31 de dezembro: Feriado Forense",
                    "tjmg-pc-1798-2026-feriado-forense-dez",
                    "Feriado Forense de dezembro no TJMG (Portaria Conjunta 1.798/PR/2026)",
                    dt.date(2026, 12, 20),
                    dt.date(2026, 12, 31),
                    "recesso",
                ),
                (
                    r"20 de abril de 2026",
                    "tjmg-pc-1798-2026-suspensao-2026-04-20",
                    "Suspensão de expediente forense pré-Tiradentes no TJMG (Portaria Conjunta 1.798/PR/2026)",
                    dt.date(2026, 4, 20),
                    dt.date(2026, 4, 20),
                    "suspensao",
                ),
                (
                    r"7 de dezembro de 2026",
                    "tjmg-pc-1798-2026-suspensao-2026-12-07",
                    "Suspensão de expediente forense pré-Dia da Justiça no TJMG (Portaria Conjunta 1.798/PR/2026)",
                    dt.date(2026, 12, 7),
                    dt.date(2026, 12, 7),
                    "suspensao",
                ),
            ]
            for pat, rid, nome, ini, fim, tipo in padroes:
                m = re.search(pat, texto)
                if m:
                    trecho = m.group(0)
                    if tipo == "suspensao":
                        m_blk = re.search(
                            r"Suspensões de expediente\s+Fica suspenso o expediente forense, nos seguintes dias:.*?"
                            + re.escape(m.group(0)),
                            texto,
                        )
                        if not m_blk:
                            continue
                        trecho = m_blk.group(0)
                    regs.append(
                        montar_registro_tribunal(
                            reg_id=rid,
                            nome=nome,
                            codigo_tribunal="TJMG",
                            tipo=tipo,
                            inicio=ini,
                            fim=fim,
                            urn_lexml=urn,
                            artigo="art. 1º",
                            link_oficial=url,
                            trecho=trecho,
                            observacao="Informe oficial TJMG referente à Portaria Conjunta 1.798/PR/2026.",
                        )
                    )

        if "Portaria Conjunta nº 1.658/PR/2025" in texto or "Portaria Conjunta nº 1.629/PR/2025" in texto:
            urn_2025 = "urn:lex:br:minas.gerais:tribunal.justica:portaria.conjunta:2025;1629"
            for pat, rid, nome, data_ev in [
                (
                    r"Fica suspenso o expediente forense, nos seguintes dias:\s*2 de maio de 2025",
                    "tjmg-pc-1629-2025-suspensao-2025-05-02",
                    "Suspensão de expediente forense em 02/05/2025 no TJMG (Portaria Conjunta nº 1.629/PR/2025)",
                    dt.date(2025, 5, 2),
                ),
                (
                    r"Fica suspenso o expediente forense, nos seguintes dias:.*?21 de novembro de 2025",
                    "tjmg-pc-1629-2025-suspensao-2025-11-21",
                    "Suspensão de expediente forense em 21/11/2025 no TJMG (Portaria Conjunta nº 1.629/PR/2025)",
                    dt.date(2025, 11, 21),
                ),
            ]:
                m = re.search(pat, texto)
                if m:
                    regs.append(
                        montar_registro_tribunal(
                            reg_id=rid,
                            nome=nome,
                            codigo_tribunal="TJMG",
                            tipo="suspensao",
                            inicio=data_ev,
                            fim=data_ev,
                            urn_lexml=urn_2025,
                            artigo="art. 1º",
                            link_oficial=url,
                            trecho=m.group(0),
                            observacao="Informe oficial TJMG (Portarias Conjuntas nº 1.629/PR/2025 e nº 1.658/PR/2025).",
                        )
                    )

        return regs

    def coletar(self, cliente: ClienteHttp) -> ResultadoTribunal:
        registros: list[dict[str, Any]] = []
        erros: list[str] = []
        for u in (self.URL_2026_PC1798, self.URL_2025_PC1658):
            try:
                r = cliente.obter_html(u)
                registros.extend(self.parse_informe_html(r.url_final, r.corpo))
            except ErroColetaPortal as exc:
                erros.append(exc.detalhe)

        if not registros:
            return self._montar_pendencia(
                status="erro_http" if erros else "sem_ato_estruturado",
                motivo="Portal TJMG não retornou informes estruturados nesta execução.",
                detalhe_tecnico="; ".join(erros) or "Nenhum padrão esperado encontrado.",
            )
        return ResultadoTribunal(codigo=self.codigo, registros=registros)


class AdaptadorTRF1(AdaptadorTribunal):
    codigo = "TRF1"
    URL_PORTARIA_5_2026 = (
        "https://www.trf1.jus.br/trf1/avisos/divulgados-os-feriados-nacionais-e-os-pontos-facultativos-no-ambito-da-1-regiao-em-2026"
    )
    urls_fonte = (URL_PORTARIA_5_2026,)

    @staticmethod
    def parse_portaria_html(url: str, html_texto: str) -> list[dict[str, Any]]:
        linhas = html_para_linhas(html_texto)
        texto = " ".join(linhas)
        if "PORTARIA PRESI 5/2026" not in texto:
            return []

        urn = "urn:lex:br:tribunal.regional.federal.1.regiao:portaria:2026;5"
        especificacoes: list[tuple[str, str, str, str, dt.date, dt.date]] = [
            (
                "II",
                r"II – 16 e 17 de fevereiro, Carnaval, feriado \(art\. 62, inc\. III, da\s*Lei 5\.010, de 30 de maio de 1966\);",
                "trf1-portaria-presi-5-2026-carnaval",
                "feriado",
                dt.date(2026, 2, 16),
                dt.date(2026, 2, 17),
            ),
            (
                "IV",
                r"IV – 1º a 3 de abril, Semana Santa, feriado \(art\. 62, inc\. II, da\s*Lei 5\.010, de 30 de maio de 1966\);",
                "trf1-portaria-presi-5-2026-semana-santa",
                "feriado",
                dt.date(2026, 4, 1),
                dt.date(2026, 4, 3),
            ),
            (
                "V",
                r"V – 20 de abril, ponto facultativo;",
                "trf1-portaria-presi-5-2026-pf-2026-04-20",
                "ponto_facultativo",
                dt.date(2026, 4, 20),
                dt.date(2026, 4, 20),
            ),
            (
                "VIII",
                r"VIII – 4 de junho, Corpus Christi, ponto facultativo;",
                "trf1-portaria-presi-5-2026-corpus-christi-2026-06-04",
                "ponto_facultativo",
                dt.date(2026, 6, 4),
                dt.date(2026, 6, 4),
            ),
            (
                "IX",
                r"IX – 5 de junho, ponto facultativo;",
                "trf1-portaria-presi-5-2026-pf-2026-06-05",
                "ponto_facultativo",
                dt.date(2026, 6, 5),
                dt.date(2026, 6, 5),
            ),
            (
                "X",
                r"X – 10 de agosto, ponto facultativo;",
                "trf1-portaria-presi-5-2026-pf-2026-08-10",
                "ponto_facultativo",
                dt.date(2026, 8, 10),
                dt.date(2026, 8, 10),
            ),
            (
                "XI",
                r"XI – 11 de agosto, Dia do Direito, feriado \(art\. 62, inc\. IV, da\s*Lei 5\.010, de 30 de maio de 1966\)\)",
                "trf1-portaria-presi-5-2026-dia-direito-2026-08-11",
                "feriado",
                dt.date(2026, 8, 11),
                dt.date(2026, 8, 11),
            ),
            (
                "XIV",
                r"XIV – 30 de outubro, em razão da transferência do ponto facultativo do dia 28 de outubro - Dia do Servidor Público \(art\. 236 da Lei 8\.112, de 11 de dezembro de 1990\);",
                "trf1-portaria-presi-5-2026-servidor-2026-10-30",
                "ponto_facultativo",
                dt.date(2026, 10, 30),
                dt.date(2026, 10, 30),
            ),
            (
                "XIX",
                r"XIX – 7 de dezembro, ponto facultativo;",
                "trf1-portaria-presi-5-2026-pf-2026-12-07",
                "ponto_facultativo",
                dt.date(2026, 12, 7),
                dt.date(2026, 12, 7),
            ),
            (
                "XX",
                r"XX – 8 de dezembro, Dia da Justiça, feriado \(art\. 62, inc\. IV, da Lei 5\.010, de 30 de maio de 1966\);",
                "trf1-portaria-presi-5-2026-dia-justica-2026-12-08",
                "feriado",
                dt.date(2026, 12, 8),
                dt.date(2026, 12, 8),
            ),
            (
                "XXI",
                r"XXI – 20 de dezembro de 2026 a 6 de janeiro de 2027\s*,?\s*recesso forense \(art\. 62, inc\. I, da Lei 5\.010, de 30 de maio de 1966\);",
                "trf1-portaria-presi-5-2026-recesso-2026-2027",
                "recesso",
                dt.date(2026, 12, 20),
                dt.date(2027, 1, 6),
            ),
        ]

        regs: list[dict[str, Any]] = []
        for inciso, pat, rid, tipo, ini, fim in especificacoes:
            m = re.search(pat, texto)
            if m:
                regs.append(
                    montar_registro_tribunal(
                        reg_id=rid,
                        nome=f"TRF1 — Portaria PRESI 5/2026 (art. 1º, {inciso})",
                        codigo_tribunal="TRF1",
                        tipo=tipo,
                        inicio=ini,
                        fim=fim,
                        urn_lexml=urn,
                        artigo=f"art. 1º, {inciso}",
                        link_oficial=url,
                        trecho=m.group(0),
                        observacao="Íntegra da Portaria PRESI 5/2026 publicada no portal oficial do TRF1.",
                    )
                )
        return regs

    def coletar(self, cliente: ClienteHttp) -> ResultadoTribunal:
        try:
            resp = cliente.obter_html(self.URL_PORTARIA_5_2026)
        except ErroColetaPortal as exc:
            return self._montar_pendencia(
                status=exc.status_classificacao,
                motivo="Falha ao acessar aviso oficial da Portaria PRESI 5/2026 no portal TRF1.",
                detalhe_tecnico=exc.detalhe,
            )

        regs = self.parse_portaria_html(resp.url_final, resp.corpo)
        if not regs:
            return self._montar_pendencia(
                status="sem_ato_estruturado",
                motivo="Portaria PRESI 5/2026 não pôde ser extraída da página do TRF1.",
                detalhe_tecnico="Nenhum inciso reconhecido no HTML retornado.",
            )
        return ResultadoTribunal(codigo=self.codigo, registros=regs)


class AdaptadorTRF2(AdaptadorTribunal):
    codigo = "TRF2"
    URL_CALENDARIO = "https://www.trf2.jus.br/trf2/atendimento/prazos-suspensos-feriados"
    urls_fonte = (URL_CALENDARIO,)

    @staticmethod
    def _parse_data_celula(data_txt: str) -> tuple[dt.date, dt.date] | None:
        # Formatos: "Seg, 20/Abr", "Sáb, 20/Dez a Ter, 06/Jan", "Qui, 12/Nov a Sex, 13/Nov"
        m_int = re.search(
            r"(\d{1,2})/([A-Za-zçÇ]{3})\s+a\s+[A-Za-záéíóúç]{3},\s+(\d{1,2})/([A-Za-zçÇ]{3})",
            data_txt,
        )
        if m_int:
            d1, m1_s, d2, m2_s = m_int.groups()
            m1, m2 = _parse_mes_pt(m1_s), _parse_mes_pt(m2_s)
            if m1 == 12 and m2 == 1:
                return dt.date(2025, m1, int(d1)), dt.date(2026, m2, int(d2))
            return dt.date(2026, m1, int(d1)), dt.date(2026, m2, int(d2))

        m_uni = re.search(r"(\d{1,2})/([A-Za-zçÇ]{3})", data_txt)
        if m_uni:
            d1, m1_s = m_uni.groups()
            return dt.date(2026, _parse_mes_pt(m1_s), int(d1)), dt.date(2026, _parse_mes_pt(m1_s), int(d1))
        return None

    @staticmethod
    def parse_tabela_html(url: str, html_texto: str) -> list[dict[str, Any]]:
        parser = TabelaHTMLParser()
        parser.feed(html_texto)
        regs: list[dict[str, Any]] = []
        vistos: set[str] = set()

        for tabela in parser.tabelas:
            for linha in tabela:
                cols = [c[0] for c in linha]
                if len(cols) < 4 or cols[0].startswith("Data"):
                    continue
                data_txt, desc, abrang, ato = cols[0], cols[1], cols[2], cols[3]
                if abrang not in ("Nacional", "Estadual"):
                    continue
                # Ignora feriado exclusivamente estadual do RJ (São Jorge) e suspensões temáticas restritas (INSS/AGU/DPU/Caixa)
                if "São Jorge" in desc:
                    continue
                if any(k in desc for k in ("INSS", "Advocacia Geral da União", "Defensoria Pública da União", "Caixa Econômica")):
                    continue
                # Ignora Quarta-feira de Cinzas se apenas ponto facultativo parcial sem indicação de dia inteiro na fonte
                if "Quarta-Feira de Cinzas" in desc:
                    continue

                datas = AdaptadorTRF2._parse_data_celula(data_txt)
                if not datas:
                    continue
                ini, fim = datas

                desc_low = desc.lower()
                if "recesso" in desc_low:
                    tipo = "recesso"
                elif "suspensão" in desc_low:
                    tipo = "suspensao"
                elif "ponto facultativo" in desc_low:
                    tipo = "ponto_facultativo"
                else:
                    tipo = "feriado"

                if "551" in ato and "CNJ" in ato:
                    urn = "urn:lex:br:conselho.nacional.justica:portaria:2026-11-13;551"
                elif "338" in ato:
                    urn = "urn:lex:br:tribunal.regional.federal.2.regiao:portaria:2026-06-24;338"
                elif "30" in ato:
                    urn = "urn:lex:br:tribunal.regional.federal.2.regiao:portaria:2026-01-21;30"
                elif "843" in ato:
                    urn = "urn:lex:br:tribunal.regional.federal.2.regiao:portaria:2025-12-02;843"
                elif "5.010/1966" in ato:
                    urn = "urn:lex:br:federal:lei:1966-05-30;5010"
                else:
                    urn = f"urn:lex:br:tribunal.regional.federal.2.regiao:portaria:{ini.year};0"

                rid = f"trf2-{ini.isoformat()}-{slug_kebab(desc, 32)}"
                if rid in vistos:
                    continue
                vistos.add(rid)

                trecho = f"{data_txt} | {desc} | {abrang} | {ato}"
                regs.append(
                    montar_registro_tribunal(
                        reg_id=rid,
                        nome=f"TRF2 — {desc}",
                        codigo_tribunal="TRF2",
                        tipo=tipo,
                        inicio=ini,
                        fim=fim,
                        urn_lexml=urn,
                        artigo="tabela de prazos suspensos",
                        link_oficial=url,
                        trecho=trecho,
                        observacao=f"Extraído da tabela oficial do TRF2 ({ato}).",
                    )
                )
        return regs

    def coletar(self, cliente: ClienteHttp) -> ResultadoTribunal:
        try:
            resp = cliente.obter_html(self.URL_CALENDARIO)
        except ErroColetaPortal as exc:
            return self._montar_pendencia(
                status=exc.status_classificacao,
                motivo="Falha ao acessar tabela oficial de prazos suspensos do TRF2.",
                detalhe_tecnico=exc.detalhe,
            )
        regs = self.parse_tabela_html(resp.url_final, resp.corpo)
        if not regs:
            return self._montar_pendencia(
                status="sem_ato_estruturado",
                motivo="Tabela do TRF2 não expôs registros estruturados.",
                detalhe_tecnico="Nenhuma linha aplicável encontrada em prazos-suspensos-feriados.",
            )
        return ResultadoTribunal(codigo=self.codigo, registros=regs)


class AdaptadorTRF3(AdaptadorTribunal):
    codigo = "TRF3"
    urls_fonte = (
        "https://www.trf3.jus.br/seju/calendario-dos-feriados",
        "https://www.trf3.jus.br/pje/suspensao-de-prazos-por-indisponibilidade-do-sistema-pje",
    )

    @staticmethod
    def parse_html(url: str, html_texto: str) -> list[dict[str, Any]]:
        linhas = html_para_linhas(html_texto)
        texto = " ".join(linhas)
        regs: list[dict[str, Any]] = []
        m = re.search(
            r"Portaria CATRF3R nº 53 de 20/02/2026 - Sobre suspensão de prazos e do expediente presencial no Tribunal Regional Federal da 3ª Região, no dia 02\.03\.2026\.",
            texto,
        )
        if m:
            regs.append(
                montar_registro_tribunal(
                    reg_id="trf3-portaria-catrf3r-53-2026-2026-03-02",
                    nome="Suspensão de prazos e expediente presencial no TRF3 (Portaria CATRF3R nº 53/2026)",
                    codigo_tribunal="TRF3",
                    tipo="suspensao",
                    inicio=dt.date(2026, 3, 2),
                    fim=dt.date(2026, 3, 2),
                    urn_lexml="urn:lex:br:tribunal.regional.federal.3.regiao:portaria:2026-02-20;53",
                    artigo="ementa",
                    link_oficial=url,
                    trecho=m.group(0),
                )
            )
        return regs

    def coletar(self, cliente: ClienteHttp) -> ResultadoTribunal:
        erros: list[str] = []
        status_final = "erro_http"
        for u in self.urls_fonte:
            try:
                resp = cliente.obter_html(u)
                regs = self.parse_html(resp.url_final, resp.corpo)
                if regs:
                    return ResultadoTribunal(codigo=self.codigo, registros=regs)
            except ErroColetaPortal as exc:
                status_final = exc.status_classificacao
                erros.append(exc.detalhe)

        return self._montar_pendencia(
            status=status_final,
            motivo="Portal TRF3 indisponível por timeout de rede/conexão neste ambiente.",
            detalhe_tecnico="; ".join(erros) or "Sem atos estruturados extraídos.",
        )


class AdaptadorTRF4(AdaptadorTribunal):
    codigo = "TRF4"
    URL_CALENDARIO = "https://www.trf4.jus.br/trf4/controlador.php?acao=calendario_feriados_listar&selOrgao=1"
    URL_AVISO_4582 = "https://www.trf4.jus.br/trf4/controlador.php?acao=aviso_visualizar&id_aviso=4582"
    URL_AVISO_4553 = "https://www.trf4.jus.br/trf4/controlador.php?acao=aviso_visualizar&id_aviso=4553"
    URL_AVISO_4455 = "https://www.trf4.jus.br/trf4/controlador.php?acao=aviso_visualizar&id_aviso=4455"
    URL_AVISO_4379 = "https://www.trf4.jus.br/trf4/controlador.php?acao=aviso_visualizar&id_aviso=4379"
    URL_AVISO_4266 = "https://www.trf4.jus.br/trf4/controlador.php?acao=aviso_visualizar&id_aviso=4266"
    urls_fonte = (
        URL_CALENDARIO,
        URL_AVISO_4582,
        URL_AVISO_4553,
        URL_AVISO_4455,
        URL_AVISO_4379,
        URL_AVISO_4266,
    )

    @staticmethod
    def parse_aviso_html(url: str, html_texto: str) -> list[dict[str, Any]]:
        linhas = html_para_linhas(html_texto)
        texto = " ".join(linhas)
        regs: list[dict[str, Any]] = []

        # 1) Portaria 551/2026 CNJ - 12 e 13/11/2026
        m_551 = re.search(
            r"O CNJ acolheu pedido do Conselho Federal da OAB e determinou, nesta sexta-feira \(13/11\), a suspensão da contagem dos prazos processuais em todo o território nacional nos dias 12 e 13 de novembro\..*?Portaria 551/2026\.",
            texto,
        )
        if m_551:
            regs.append(
                montar_registro_tribunal(
                    reg_id="trf4-aviso-4582-portaria-cnj-551-2026-suspensao-2026-11-12-13",
                    nome="Suspensão da contagem dos prazos processuais no TRF4 (Portaria CNJ 551/2026)",
                    codigo_tribunal="TRF4",
                    tipo="suspensao",
                    inicio=dt.date(2026, 11, 12),
                    fim=dt.date(2026, 11, 13),
                    urn_lexml="urn:lex:br:conselho.nacional.justica:portaria:2026-11-13;551",
                    artigo="aviso 4582",
                    link_oficial=url,
                    trecho=m_551.group(0),
                    observacao="Aviso oficial TRF4 (id_aviso=4582) referente à Portaria CNJ 551/2026.",
                )
            )

        # 2) Portaria TRF4 n. 917/2026 - 21/10/2026
        m_917 = re.search(
            r"Em decorrência da interrupção do acesso externo aos sistemas da 4ª região, interrompido na quarta-feira \(21/10\) por medida de segurança, os prazos processuais no eproc foram suspensos neste dia \(21/10/2026\)\. Portaria TRF4 n\. 917/2026",
            texto,
        )
        if m_917:
            regs.append(
                montar_registro_tribunal(
                    reg_id="trf4-portaria-917-2026-indisponibilidade-2026-10-21",
                    nome="Suspensão de prazos por interrupção de acesso externo no TRF4 (Portaria TRF4 n. 917/2026)",
                    codigo_tribunal="TRF4",
                    tipo="indisponibilidade",
                    inicio=dt.date(2026, 10, 21),
                    fim=dt.date(2026, 10, 21),
                    urn_lexml="urn:lex:br:tribunal.regional.federal.4.regiao:portaria:2026-10-21;917",
                    artigo="aviso 4553",
                    link_oficial=url,
                    trecho=m_917.group(0),
                    observacao="Aviso oficial TRF4 (id_aviso=4553) referente à Portaria TRF4 n. 917/2026.",
                )
            )

        # 3) Portaria n. 492/2026 - 17/06/2026 (instabilidade eproc TRF4 2º Grau)
        m_492 = re.search(
            r"Considerando ocorrência de instabilidade no sistema eproc do Tribunal Regional Federal da 4ª Região na quarta-feira \(17/06\), prejudicando o acesso ao sistema eletrônico do TRF4, informamos a suspensão dos prazos processuais no âmbito da Justiça Federal de Segundo Grau da 4ª Região, conforme Portaria n\. 492/2026\.",
            texto,
        )
        if m_492:
            regs.append(
                montar_registro_tribunal(
                    reg_id="trf4-portaria-492-2026-indisponibilidade-2026-06-17",
                    nome="Suspensão de prazos por instabilidade no eproc no TRF4 2º Grau (Portaria n. 492/2026)",
                    codigo_tribunal="TRF4",
                    tipo="indisponibilidade",
                    inicio=dt.date(2026, 6, 17),
                    fim=dt.date(2026, 6, 17),
                    urn_lexml="urn:lex:br:tribunal.regional.federal.4.regiao:portaria:2026-06-18;492",
                    artigo="aviso 4455",
                    link_oficial=url,
                    trecho=m_492.group(0),
                    observacao="Aviso oficial TRF4 (id_aviso=4455) referente à Portaria n. 492/2026.",
                )
            )

        # 4) Portaria 233/2026 - 30/10/2026
        m_233 = re.search(
            r"A Presidência do TRF4 publicou a Portaria nº 233/26, que adia o feriado do Dia do Servidor Público para 30/10, dessa forma, haverá expediente normal no dia 28/10\.",
            texto,
        )
        if m_233:
            regs.append(
                montar_registro_tribunal(
                    reg_id="trf4-portaria-233-2026-servidor-2026-10-30",
                    nome="Dia do Servidor Público transferido para 30/10/2026 no TRF4 (Portaria nº 233/2026)",
                    codigo_tribunal="TRF4",
                    tipo="ponto_facultativo",
                    inicio=dt.date(2026, 10, 30),
                    fim=dt.date(2026, 10, 30),
                    urn_lexml="urn:lex:br:tribunal.regional.federal.4.regiao:portaria:2026;233",
                    artigo="aviso 4379",
                    link_oficial=url,
                    trecho=m_233.group(0),
                    observacao="Aviso oficial TRF4 (id_aviso=4379) referente à Portaria TRF4 nº 233/2026.",
                )
            )

        # 5) Portaria TRF4 623/2025 - 31/10/2025
        m_623 = re.search(
            r"Nesta sexta-feira \(31/10\), não haverá expediente na Justiça Federal de 1º e 2º Graus da 4ª Região, devido ao feriado alusivo ao Dia do Servidor Público, transferido pela Portaria TRF4 nº 623/25",
            texto,
        )
        if m_623:
            regs.append(
                montar_registro_tribunal(
                    reg_id="trf4-portaria-623-2025-servidor-2025-10-31",
                    nome="Dia do Servidor Público transferido para 31/10/2025 no TRF4 (Portaria TRF4 nº 623/2025)",
                    codigo_tribunal="TRF4",
                    tipo="ponto_facultativo",
                    inicio=dt.date(2025, 10, 31),
                    fim=dt.date(2025, 10, 31),
                    urn_lexml="urn:lex:br:tribunal.regional.federal.4.regiao:portaria:2025;623",
                    artigo="aviso 4266",
                    link_oficial=url,
                    trecho=m_623.group(0),
                    observacao="Aviso oficial TRF4 (id_aviso=4266) referente à Portaria TRF4 nº 623/2025.",
                )
            )

        return regs

    @staticmethod
    def parse_calendario_html(url: str, html_texto: str) -> list[dict[str, Any]]:
        parser = TabelaHTMLParser()
        parser.feed(html_texto)
        regs: list[dict[str, Any]] = []
        for tabela in parser.tabelas:
            for linha in tabela:
                cols = [c[0] for c in linha]
                if len(cols) < 5 or cols[0] == "MÊS":
                    continue
                mes_s, dia_s, feriado, leg, escopo_txt = cols[:5]
                if feriado == "Data Magna do Estado":
                    m_num = _parse_mes_pt(mes_s)
                    d_num = _parse_dia_br(dia_s)
                    data_ev = dt.date(2026, m_num, d_num)
                    regs.append(
                        montar_registro_tribunal(
                            reg_id=f"trf4-calendario-2026-data-magna-rs-{data_ev.isoformat()}",
                            nome="Data Magna do Estado do Rio Grande do Sul na sede do TRF4",
                            codigo_tribunal="TRF4",
                            tipo="feriado",
                            inicio=data_ev,
                            fim=data_ev,
                            urn_lexml="urn:lex:br:rio.grande.sul:estadual:decreto:1995;36180",
                            artigo="calendário TRF4",
                            link_oficial=url,
                            trecho=" | ".join(cols[:5]),
                            observacao=f"Consta na tabela oficial de feriados da sede do TRF4 ({leg}).",
                        )
                    )
        return regs

    def coletar(self, cliente: ClienteHttp) -> ResultadoTribunal:
        registros: list[dict[str, Any]] = []
        erros: list[str] = []
        try:
            r_cal = cliente.obter_html(self.URL_CALENDARIO)
            registros.extend(self.parse_calendario_html(r_cal.url_final, r_cal.corpo))
        except ErroColetaPortal as exc:
            erros.append(exc.detalhe)

        for u in (
            self.URL_AVISO_4582,
            self.URL_AVISO_4553,
            self.URL_AVISO_4455,
            self.URL_AVISO_4379,
            self.URL_AVISO_4266,
        ):
            try:
                r = cliente.obter_html(u)
                registros.extend(self.parse_aviso_html(r.url_final, r.corpo))
            except ErroColetaPortal as exc:
                erros.append(exc.detalhe)

        if not registros:
            return self._montar_pendencia(
                status="erro_http" if erros else "sem_ato_estruturado",
                motivo="Portal TRF4 não retornou atos estruturados nesta execução.",
                detalhe_tecnico="; ".join(erros) or "Nenhum padrão esperado encontrado.",
            )
        return ResultadoTribunal(codigo=self.codigo, registros=regs_unicos(registros))


class AdaptadorTRF5(AdaptadorTribunal):
    codigo = "TRF5"
    URL_FERIADOS = "https://www.trf5.jus.br/index.php/feriados"
    urls_fonte = (URL_FERIADOS,)

    @staticmethod
    def parse_feriados_html(url: str, html_texto: str) -> list[dict[str, Any]]:
        parser = TabelaHTMLParser()
        parser.feed(html_texto)
        urn = "urn:lex:br:tribunal.regional.federal.5.regiao:ato:2025;626"
        regs: list[dict[str, Any]] = []
        vistos: set[str] = set()

        for tabela in parser.tabelas:
            if not tabela or len(tabela[0]) < 2:
                continue
            cab = tabela[0][1].lower() if isinstance(tabela[0][1], str) else tabela[0][1][0].lower()
            eh_pf = "pontos facultativos" in cab
            for linha in tabela[1:]:
                cols = [c[0] for c in linha]
                if len(cols) < 2:
                    continue
                mes_s, desc = cols[0], cols[1]
                # Extrai ocorrências completas sem quebrar no meio de intervalos "01 a 06.01.2026" ou "20.12.2026 a 31.12.2026"
                padrao_item = re.compile(
                    r"(?:(?P<d1>\d{2})\.(?P<m1>\d{2})\.(?P<y1>\d{4})\s+a\s+(?P<d2>\d{2})\.(?P<m2>\d{2})\.(?P<y2>\d{4})"
                    r"|(?P<dc1>\d{2})\s+a\s+(?P<dc2>\d{2})\.(?P<mc>\d{2})\.(?P<yc>\d{4})"
                    r"|(?P<du>\d{2})\.(?P<mu>\d{2})\.(?P<yu>\d{4}))"
                    r"\s*\([^)]+\)\s*[—-]\s*(?P<titulo>.*?)(?=(?:\s+(?:\d{2}(?:\.\d{2}\.\d{4})?\s+a\s+)?\d{2}\.\d{2}\.\d{4}\s*\()|$)"
                )
                for m_item in padrao_item.finditer(desc):
                    item = m_item.group(0).strip()
                    titulo = m_item.group("titulo").strip()
                    if m_item.group("d1"):
                        ini = dt.date(int(m_item.group("y1")), int(m_item.group("m1")), int(m_item.group("d1")))
                        fim = dt.date(int(m_item.group("y2")), int(m_item.group("m2")), int(m_item.group("d2")))
                    elif m_item.group("dc1"):
                        ini = dt.date(int(m_item.group("yc")), int(m_item.group("mc")), int(m_item.group("dc1")))
                        fim = dt.date(int(m_item.group("yc")), int(m_item.group("mc")), int(m_item.group("dc2")))
                    else:
                        ini = fim = dt.date(int(m_item.group("yu")), int(m_item.group("mu")), int(m_item.group("du")))

                    tit_low = titulo.lower()
                    if eh_pf:
                        tipo = "ponto_facultativo"
                    elif "recesso" in tit_low:
                        tipo = "recesso"
                    else:
                        tipo = "feriado"

                    # Seleciona atos próprios/regionais/pontos facultativos do TRF5 (e recesso/carnaval/semana santa)
                    # mantendo apenas registros relevantes de calendário TRF5 para evitar redundância excessiva com nacionais.json
                    if tipo == "feriado" and any(
                        n in tit_low
                        for n in (
                            "tiradentes",
                            "dia do trabalho",
                            "independência do brasil",
                            "nossa senhora aparecida",
                            "proclamação da república",
                            "consciência negra",
                            "natal",
                        )
                    ):
                        continue

                    rid = f"trf5-ato-626-2025-{ini.isoformat()}-{slug_kebab(titulo, 28)}"
                    if rid in vistos:
                        continue
                    vistos.add(rid)
                    regs.append(
                        montar_registro_tribunal(
                            reg_id=rid,
                            nome=f"TRF5 — {titulo.split('(')[0].strip()}",
                            codigo_tribunal="TRF5",
                            tipo=tipo,
                            inicio=ini,
                            fim=fim,
                            urn_lexml=urn,
                            artigo="calendário 2026 (Ato nº 626/2025)",
                            link_oficial=url,
                            trecho=item,
                            observacao="Tabela oficial de feriados e pontos facultativos 2026 do TRF5 (Ato nº 626/2025).",
                        )
                    )
        return regs

    def coletar(self, cliente: ClienteHttp) -> ResultadoTribunal:
        try:
            resp = cliente.obter_html(self.URL_FERIADOS)
        except ErroColetaPortal as exc:
            return self._montar_pendencia(
                status=exc.status_classificacao,
                motivo="Falha ao acessar tabela oficial de feriados do TRF5.",
                detalhe_tecnico=exc.detalhe,
            )
        regs = self.parse_feriados_html(resp.url_final, resp.corpo)
        if not regs:
            return self._montar_pendencia(
                status="sem_ato_estruturado",
                motivo="Página de feriados do TRF5 não retornou linhas estruturadas.",
                detalhe_tecnico="Nenhuma linha reconhecida na tabela de feriados/pontos facultativos.",
            )
        return ResultadoTribunal(codigo=self.codigo, registros=regs)


class AdaptadorTRF6(AdaptadorTribunal):
    codigo = "TRF6"
    URL_AGO = "https://portal.trf6.jus.br/justica-federal-da-6a-regiao-nao-tera-expediente-nos-dias-10-e-11-de-agosto/"
    URL_OUT_IND = "https://portal.trf6.jus.br/urgente-trf6-suspende-expediente-e-prazos-processuais-devido-a-indisponibilidade-de-sistemas/"
    URL_OUT_SERV = "https://portal.trf6.jus.br/dia-do-servidor-publico-e-feriado-de-finados-alteram-o-funcionamento-do-expediente-na-6a-regiao/"
    URL_NOV_551 = "https://portal.trf6.jus.br/atencao-trf6-informa-suspensao-dos-prazos-processuais-nos-dias-12-e-13-de-novembro/"
    URL_DEZ = "https://portal.trf6.jus.br/justica-federal-da-6a-regiao-nao-tera-expediente-nos-dias-7-e-8-de-dezembro/"
    urls_fonte = (URL_AGO, URL_OUT_IND, URL_OUT_SERV, URL_NOV_551, URL_DEZ)

    @staticmethod
    def parse_noticia_html(url: str, html_texto: str) -> list[dict[str, Any]]:
        linhas = html_para_linhas(html_texto)
        texto = " ".join(linhas)
        regs: list[dict[str, Any]] = []

        # 1) 10 e 11 de agosto de 2026 (Portaria Presi 1/2026)
        m_ago = re.search(
            r"A Justiça Federal da 6ª Região não terá expediente nos dias 10 e 11 de agosto\. A suspensão está prevista na Portaria Presi 1/2026\. O dia 10 de agosto será ponto facultativo, conforme previsto na Portaria CJF nº 813/2025\. Já o dia 11 de agosto é feriado forense, estabelecido pela Lei nº 5\.010/1966\.",
            texto,
        )
        if m_ago:
            urn = "urn:lex:br:tribunal.regional.federal.6.regiao:portaria:2026;1"
            regs.append(
                montar_registro_tribunal(
                    reg_id="trf6-portaria-presi-1-2026-pf-2026-08-10",
                    nome="Ponto facultativo em 10/08/2026 no TRF6 (Portaria Presi 1/2026)",
                    codigo_tribunal="TRF6",
                    tipo="ponto_facultativo",
                    inicio=dt.date(2026, 8, 10),
                    fim=dt.date(2026, 8, 10),
                    urn_lexml=urn,
                    artigo="art. 1º",
                    link_oficial=url,
                    trecho=m_ago.group(0),
                    observacao="Comunicado oficial do TRF6 referente à Portaria Presi 1/2026.",
                )
            )
            regs.append(
                montar_registro_tribunal(
                    reg_id="trf6-portaria-presi-1-2026-dia-direito-2026-08-11",
                    nome="Feriado forense de 11/08/2026 no TRF6 (Portaria Presi 1/2026; Lei 5.010/1966)",
                    codigo_tribunal="TRF6",
                    tipo="feriado",
                    inicio=dt.date(2026, 8, 11),
                    fim=dt.date(2026, 8, 11),
                    urn_lexml=urn,
                    artigo="art. 1º",
                    link_oficial=url,
                    trecho=m_ago.group(0),
                    observacao="Comunicado oficial do TRF6 referente à Portaria Presi 1/2026.",
                )
            )

        # 2) 21/10/2026 Decisão PRESI 309/2026 (indisponibilidade eproc)
        m_ind = re.search(
            r'O Tribunal Regional Federal da 6ª Região \(TRF6\) suspendeu o expediente em toda a instituição e em suas subseções judiciárias nesta quarta-feira \(21/10\), em razão da indisponibilidade temporária do sistema "eproc" e de outros sistemas institucionais\. A medida consta da Decisão PRESI 309/2026.*?Além da suspensão do expediente, a decisão determina a suspensão dos prazos processuais durante o período de indisponibilidade dos sistemas\.',
            texto,
        )
        if m_ind:
            regs.append(
                montar_registro_tribunal(
                    reg_id="trf6-decisao-presi-309-2026-indisponibilidade-2026-10-21",
                    nome="Suspensão de expediente e prazos por indisponibilidade no TRF6 (Decisão PRESI 309/2026)",
                    codigo_tribunal="TRF6",
                    tipo="indisponibilidade",
                    inicio=dt.date(2026, 10, 21),
                    fim=dt.date(2026, 10, 21),
                    urn_lexml="urn:lex:br:tribunal.regional.federal.6.regiao:decisao:2026-10-21;309",
                    artigo="decisão PRESI 309/2026",
                    link_oficial=url,
                    trecho=m_ind.group(0),
                    observacao="Comunicado oficial do TRF6 de 21/10/2026 sobre a Decisão PRESI 309/2026.",
                )
            )

        # 3) 30/10/2026 Dia do Servidor Público (Portaria Presi 1/2026)
        m_serv = re.search(
            r"O expediente da Justiça Federal da 6ª Região será suspenso na sexta-feira, dia 30 de outubro, em razão da transferência do ponto facultativo referente ao Dia do Servidor Público, celebrado em 28 de outubro\. Na segunda-feira, 2 de novembro, também não haverá expediente, em razão do feriado nacional de Finados, conforme estabelecido na Portaria Presi nº 1/2026\. Ficam prorrogados para o próximo dia útil os prazos processuais que, porventura, devam iniciar-se ou completar-se nesses dias\.",
            texto,
        )
        if m_serv:
            regs.append(
                montar_registro_tribunal(
                    reg_id="trf6-portaria-presi-1-2026-servidor-2026-10-30",
                    nome="Transferência do Dia do Servidor Público no TRF6 (Portaria Presi nº 1/2026)",
                    codigo_tribunal="TRF6",
                    tipo="ponto_facultativo",
                    inicio=dt.date(2026, 10, 30),
                    fim=dt.date(2026, 10, 30),
                    urn_lexml="urn:lex:br:tribunal.regional.federal.6.regiao:portaria:2026;1",
                    artigo="art. 1º",
                    link_oficial=url,
                    trecho=m_serv.group(0),
                    observacao="Comunicado oficial do TRF6 de 29/10/2026 referente à Portaria Presi nº 1/2026.",
                )
            )

        # 4) 12 e 13 de novembro de 2026 (Portaria CNJ 551/2026)
        m_551 = re.search(
            r"O Tribunal Regional Federal da 6ª Região \(TRF6\) informa que os prazos processuais estão suspensos nos dias 12 e 13 de novembro de 2026 em razão da instabilidade nos serviços da Microsoft.*?Portaria da Presidência nº 551, de 13 de novembro de 2026",
            texto,
        )
        if m_551:
            regs.append(
                montar_registro_tribunal(
                    reg_id="trf6-portaria-cnj-551-2026-suspensao-2026-11-12-13",
                    nome="Suspensão dos prazos processuais no TRF6 (Portaria Presidência CNJ nº 551/2026)",
                    codigo_tribunal="TRF6",
                    tipo="suspensao",
                    inicio=dt.date(2026, 11, 12),
                    fim=dt.date(2026, 11, 13),
                    urn_lexml="urn:lex:br:conselho.nacional.justica:portaria:2026-11-13;551",
                    artigo="comunicado TRF6",
                    link_oficial=url,
                    trecho=m_551.group(0),
                    observacao="Comunicado oficial do TRF6 de 13/11/2026 sobre cumprimento da Portaria CNJ 551/2026.",
                )
            )

        # 5) 7 e 8 de dezembro de 2026 (Portaria Presi 1/2026)
        m_dez = re.search(
            r"Atenção! A Justiça Federal da 6ª Região não terá expediente nos dias 7 e 8 de dezembro\. Na segunda-feira \(7\), será observado ponto facultativo\. Já na terça-feira \(8\), não haverá expediente em razão do Dia da Justiça, feriado forense\..*?Portaria Presi nº 1/2026\.",
            texto,
        )
        if m_dez:
            urn = "urn:lex:br:tribunal.regional.federal.6.regiao:portaria:2026;1"
            regs.append(
                montar_registro_tribunal(
                    reg_id="trf6-portaria-presi-1-2026-pf-2026-12-07",
                    nome="Ponto facultativo pré-Dia da Justiça no TRF6 (Portaria Presi nº 1/2026)",
                    codigo_tribunal="TRF6",
                    tipo="ponto_facultativo",
                    inicio=dt.date(2026, 12, 7),
                    fim=dt.date(2026, 12, 7),
                    urn_lexml=urn,
                    artigo="art. 1º",
                    link_oficial=url,
                    trecho=m_dez.group(0),
                    observacao="Comunicado oficial do TRF6 de 04/12/2026 referente à Portaria Presi nº 1/2026.",
                )
            )
            regs.append(
                montar_registro_tribunal(
                    reg_id="trf6-portaria-presi-1-2026-dia-justica-2026-12-08",
                    nome="Dia da Justiça no TRF6 (Portaria Presi nº 1/2026; Lei 5.010/1966)",
                    codigo_tribunal="TRF6",
                    tipo="feriado",
                    inicio=dt.date(2026, 12, 8),
                    fim=dt.date(2026, 12, 8),
                    urn_lexml=urn,
                    artigo="art. 1º",
                    link_oficial=url,
                    trecho=m_dez.group(0),
                    observacao="Comunicado oficial do TRF6 de 04/12/2026 referente à Portaria Presi nº 1/2026.",
                )
            )

        return regs

    def coletar(self, cliente: ClienteHttp) -> ResultadoTribunal:
        registros: list[dict[str, Any]] = []
        erros: list[str] = []
        for u in self.urls_fonte:
            try:
                r = cliente.obter_html(u)
                registros.extend(self.parse_noticia_html(r.url_final, r.corpo))
            except ErroColetaPortal as exc:
                erros.append(exc.detalhe)

        if not registros:
            return self._montar_pendencia(
                status="erro_http" if erros else "sem_ato_estruturado",
                motivo="Portal TRF6 não retornou comunicados estruturados nesta execução.",
                detalhe_tecnico="; ".join(erros) or "Nenhum padrão esperado encontrado.",
            )
        return ResultadoTribunal(codigo=self.codigo, registros=registros)


def regs_unicos(registros: list[dict[str, Any]]) -> list[dict[str, Any]]:
    vistos: set[str] = set()
    saida: list[dict[str, Any]] = []
    for r in registros:
        rid = r["id"]
        if rid not in vistos:
            vistos.add(rid)
            saida.append(r)
    return saida


ADAPTADORES: dict[str, AdaptadorTribunal] = {
    "STF": AdaptadorSTF(),
    "STJ": AdaptadorSTJ(),
    "TST": AdaptadorTST(),
    "TJSP": AdaptadorTJSP(),
    "TJRJ": AdaptadorTJRJ(),
    "TJMG": AdaptadorTJMG(),
    "TRF1": AdaptadorTRF1(),
    "TRF2": AdaptadorTRF2(),
    "TRF3": AdaptadorTRF3(),
    "TRF4": AdaptadorTRF4(),
    "TRF5": AdaptadorTRF5(),
    "TRF6": AdaptadorTRF6(),
}


def coletar_todos(
    *,
    cliente: ClienteHttp | None = None,
    tribunais: tuple[str, ...] = TRIBUNAIS_PRIORITARIOS,
    data_execucao: str | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    cli = cliente if cliente is not None else ClienteHttpUrllib()
    todos_registros: list[dict[str, Any]] = []
    pendentes: list[dict[str, Any]] = []

    for codigo in tribunais:
        if codigo not in ADAPTADORES:
            raise ValueError(f"Tribunal desconhecido sem adaptador: {codigo!r}")
        res = ADAPTADORES[codigo].coletar(cli)
        if res.registros:
            todos_registros.extend(regs_unicos(res.registros))
        elif res.pendencia is not None:
            pendentes.append(res.pendencia)
        else:
            pendentes.append(
                {
                    "codigo": codigo,
                    "nome": NOMES_TRIBUNAIS[codigo],
                    "portal": PORTAIS_OFICIAIS[codigo],
                    "urls_consultadas": list(ADAPTADORES[codigo].urls_fonte),
                    "status": "sem_ato_estruturado",
                    "motivo": "Nenhum ato estruturado foi coletado nesta execução.",
                    "detalhe_tecnico": "Adaptador retornou vazio sem pendência explícita.",
                }
            )

    todos_registros = regs_unicos(todos_registros)
    ordem_trib = {c: idx for idx, c in enumerate(TRIBUNAIS_PRIORITARIOS)}
    todos_registros.sort(
        key=lambda r: (
            ordem_trib.get(r["abrangencia"]["codigo"], 999),
            r["vigente_de"],
            r["id"],
        )
    )
    pendentes.sort(key=lambda p: ordem_trib.get(p["codigo"], 999))

    doc_tribunais: dict[str, Any] = {
        "versao_schema": 1,
        "descricao": (
            "Atos oficiais de suspensão de prazos, recesso, feriados forenses, pontos facultativos "
            "e indisponibilidades dos tribunais prioritários coletados diretamente de portais *.jus.br "
            "com trecho literal e sha256_trecho verificável. Não é prova formal."
        ),
        "registros": todos_registros,
    }
    doc_pendentes: dict[str, Any] = {
        "versao_schema": 1,
        "gerado_em": data_execucao or dt.date.today().isoformat(),
        "descricao": (
            "Tribunais prioritários onde o portal oficial bloqueou acesso automatizado, falhou na "
            "verificação TLS, excedeu timeout ou não expôs ato estruturado em HTML na coleta."
        ),
        "pendentes": pendentes,
    }
    return doc_tribunais, doc_pendentes


def validar_documento_pendentes(doc: object, *, origem: str = "pendentes/tribunais.json") -> list[str]:
    if not isinstance(doc, dict):
        return [f"{origem}: documento deve ser objeto JSON"]
    erros = vc._validar_chaves_objeto(doc, CAMPOS_DOC_PENDENTES, CAMPOS_DOC_PENDENTES, origem)

    versao = doc.get("versao_schema")
    if not vc._eh_int(versao) or versao != 1:
        erros.append(f"{origem}: 'versao_schema' deve ser 1, obtido {versao!r}")

    gerado_em = doc.get("gerado_em")
    _, err_dt = vc._parse_data_iso(gerado_em, "gerado_em", origem)
    if err_dt:
        erros.append(err_dt)

    if not vc._eh_str_nao_vazia(doc.get("descricao")):
        erros.append(f"{origem}: 'descricao' deve ser string não vazia")

    pendentes = doc.get("pendentes")
    if not isinstance(pendentes, list):
        erros.append(f"{origem}: 'pendentes' deve ser array")
        return erros

    vistos: set[str] = set()
    for idx, item in enumerate(pendentes):
        ctx = f"{origem}:pendentes[{idx}]"
        if not isinstance(item, dict):
            erros.append(f"{ctx}: item deve ser objeto JSON")
            continue
        erros.extend(vc._validar_chaves_objeto(item, CAMPOS_ITEM_PENDENTE, CAMPOS_ITEM_PENDENTE, ctx))
        cod = item.get("codigo")
        if cod not in TRIBUNAIS_SET:
            erros.append(f"{ctx}: 'codigo' inválido {cod!r}")
        elif cod in vistos:
            erros.append(f"{ctx}: tribunal duplicado em pendentes: {cod!r}")
        else:
            vistos.add(cod)

        for campo in ("nome", "motivo", "detalhe_tecnico"):
            if not vc._eh_str_nao_vazia(item.get(campo)):
                erros.append(f"{ctx}: '{campo}' deve ser string não vazia")

        if not eh_link_oficial_jus_br(item.get("portal")):
            erros.append(f"{ctx}: 'portal' deve ser URL oficial *.jus.br, obtido {item.get('portal')!r}")

        urls = item.get("urls_consultadas")
        if not isinstance(urls, list) or not urls or not all(eh_link_oficial_jus_br(u) for u in urls):
            erros.append(f"{ctx}: 'urls_consultadas' deve ser lista não vazia de URLs *.jus.br")

        status = item.get("status")
        if status not in STATUS_PENDENTES_VALIDOS:
            erros.append(f"{ctx}: 'status' inválido {status!r}")

    return erros


def conferir_arquivos(
    tribunais_path: Path = DEFAULT_TRIBUNAIS_JSON,
    pendentes_path: Path = DEFAULT_PENDENTES_JSON,
    *,
    repo_root: Path | None = None,
) -> list[str]:
    root = repo_root if repo_root is not None else RAIZ_REPO
    erros: list[str] = []

    if set(ADAPTADORES.keys()) != TRIBUNAIS_SET:
        faltantes = sorted(TRIBUNAIS_SET - set(ADAPTADORES.keys()))
        erros.append(f"adaptadores ausentes para tribunais prioritários: {faltantes}")

    if not tribunais_path.is_file():
        return erros + [f"{tribunais_path}: arquivo inexistente"]
    if not pendentes_path.is_file():
        return erros + [f"{pendentes_path}: arquivo inexistente"]

    erros.extend(vc.validar_arquivo(tribunais_path, repo_root=root))
    try:
        doc_trib = json.loads(tribunais_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return erros + [f"{tribunais_path}: erro ao ler JSON ({exc})"]

    codigos_coletados: set[str] = set()
    ids_vistos: set[str] = set()
    registros = doc_trib.get("registros")
    if isinstance(registros, list):
        for idx, reg in enumerate(registros):
            erros.extend(
                validar_registro_tribunal(
                    reg,
                    repo_root=root,
                    ids_vistos=ids_vistos,
                    contexto=f"{tribunais_path}:registros[{idx}]",
                )
            )
            if isinstance(reg, dict) and isinstance(reg.get("abrangencia"), dict):
                cod = reg["abrangencia"].get("codigo")
                if isinstance(cod, str):
                    codigos_coletados.add(cod)

    try:
        doc_pend = json.loads(pendentes_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return erros + [f"{pendentes_path}: erro ao ler JSON ({exc})"]

    erros.extend(validar_documento_pendentes(doc_pend, origem=str(pendentes_path)))
    codigos_pendentes: set[str] = set()
    if isinstance(doc_pend, dict) and isinstance(doc_pend.get("pendentes"), list):
        for item in doc_pend["pendentes"]:
            if isinstance(item, dict) and isinstance(item.get("codigo"), str):
                codigos_pendentes.add(item["codigo"])

    intersecao = sorted(codigos_coletados & codigos_pendentes)
    if intersecao:
        erros.append(
            f"tribunais presentes simultaneamente em tribunais.json e pendentes/tribunais.json: {intersecao}"
        )

    cobertos = codigos_coletados | codigos_pendentes
    faltantes = sorted(TRIBUNAIS_SET - cobertos)
    if faltantes:
        erros.append(f"tribunais prioritários sem cobertura em tribunais.json + pendentes: {faltantes}")

    return erros


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Coletor e validador offline/online de atos de prazos dos 12 tribunais prioritários."
    )
    grupo = parser.add_mutually_exclusive_group(required=True)
    grupo.add_argument(
        "--conferir",
        action="store_true",
        help="Valida offline tribunais.json e pendentes/tribunais.json.",
    )
    grupo.add_argument(
        "--coletar",
        action="store_true",
        help="Consulta os 12 portais oficiais *.jus.br e gera tribunais.json e pendentes/tribunais.json.",
    )
    parser.add_argument(
        "--tribunais-json",
        type=Path,
        default=DEFAULT_TRIBUNAIS_JSON,
        help="Caminho de saída/leitura de tribunais.json.",
    )
    parser.add_argument(
        "--pendentes-json",
        type=Path,
        default=DEFAULT_PENDENTES_JSON,
        help="Caminho de saída/leitura de pendentes/tribunais.json.",
    )
    args = parser.parse_args(argv)

    if args.coletar:
        doc_trib, doc_pend = coletar_todos()
        args.tribunais_json.parent.mkdir(parents=True, exist_ok=True)
        args.pendentes_json.parent.mkdir(parents=True, exist_ok=True)
        args.tribunais_json.write_text(
            json.dumps(doc_trib, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        args.pendentes_json.write_text(
            json.dumps(doc_pend, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )

    erros = conferir_arquivos(args.tribunais_json, args.pendentes_json, repo_root=RAIZ_REPO)
    if erros:
        for err in erros:
            print(err, file=sys.stderr)
        return 1

    doc_t = json.loads(args.tribunais_json.read_text(encoding="utf-8"))
    doc_p = json.loads(args.pendentes_json.read_text(encoding="utf-8"))
    coletados = sorted({r["abrangencia"]["codigo"] for r in doc_t["registros"]})
    pendentes = [p["codigo"] for p in doc_p["pendentes"]]
    print(
        f"atos-tribunais: ok ({len(doc_t['registros'])} ato(s) em {len(coletados)} tribunal(is) "
        f"{coletados}; {len(pendentes)} pendente(s) {pendentes})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
