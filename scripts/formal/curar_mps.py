#!/usr/bin/env python3
"""Cura a tabela dados/mps.jsonl de medidas provisórias.

`dados/mps.jsonl` é a tabela curada das medidas provisórias editadas desde a
EC 32/2001. Cada linha contém número, ano, data de edição, desfecho
(`convertida`, `caducada`, `rejeitada`, `revogada` ou `em-tramitacao`),
evidência textual e fonte. `curar_mps.py` reconstrói a tabela a partir do
acervo local, da API de proposições da Câmara e dos arquivos anuais de
tramitação de dados abertos, com cache em
`~/.cache/ci-tmp/leis-formal/mps/`. Não sobrescreva a tabela automaticamente
sem revisar as mudanças: a fonte oficial expõe arquivamento e tramitações
administrativas que não equivalem necessariamente a perda de eficácia.
Quando não há ato declaratório nem desfecho explícito localizado, o script
pode marcar `estimado: true` e calcular o prazo de 120 dias a partir da
apresentação/publicação; essa data é operacional para o grafo, mas não
substitui o ato declaratório. O cache do grafo guarda uma impressão da
tabela e é reconstruído quando ela muda.
"""

import argparse
import csv
import gzip
import json
import re
import shutil
import sys
import time
import urllib.error
import urllib.request
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

API = "https://dadosabertos.camara.leg.br/api/v2"
ARQUIVO = "https://dadosabertos.camara.leg.br/arquivos/proposicoesTramitacoes/csv/proposicoesTramitacoes-{ano}.csv"
UA = "leis-formal/0.1 (+https://github.com/Licitei/leis)"
MESES = {
    "janeiro": 1, "fevereiro": 2, "março": 3, "marco": 3, "abril": 4,
    "maio": 5, "junho": 6, "julho": 7, "agosto": 8, "setembro": 9,
    "outubro": 10, "novembro": 11, "dezembro": 12,
}
RE_CONV = re.compile(r"(?i)transformad[oa]\s+na\s+lei(?:\s+ordin[áa]ria)?\s*(?:n[º°o.]?\s*)?([\d.]+)(?:\s*/\s*(\d{2,4}))?")
RE_ATO = re.compile(r"(?i)ato\s+(?:declarat[óo]rio\s+)?n[º°o.]?\s*(\d+)(?:\s*,\s*de\s*(\d{1,2})/(\d{1,2})/(\d{4})|\s*,\s*de\s*(\d{1,2})\s+de\s+([a-zçãõé]+)\s+de\s+(\d{4}))?")
RE_ENC_EXPL = re.compile(r"(?i)no\s+dia\s+(\d{1,2})\s+de\s+([a-zçãõé]+)(?:\s+de\s+(\d{4})|\s+do\s+corrente\s+ano)")
RE_DATA_BR = re.compile(r"(\d{1,2})/(\d{1,2})/(\d{2,4})")
RE_MPV_NOME = re.compile(r"^br-federal-medida-provisoria-(\d{4})-(\d{2})-(\d{2})-([^.]+)\.md$")

def iso(a, m, d):
    return f"{int(a):04}-{int(m):02}-{int(d):02}"

def data_br_para_iso(d, m, a):
    a = int(a)
    if a < 100:
        a += 2000 if a < 50 else 1900
    return iso(a, m, d)

def mes_nome(s):
    return MESES.get(s.lower())

def normal_numero(s):
    return re.sub(r"\D", "", str(s or ""))

def baixar(url, destino, forcar=False):
    if destino.exists() and not forcar:
        return destino
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_suffix(destino.suffix + ".parcial")
    espera = 1.0
    for tentativa in range(4):
        try:
            time.sleep(espera)
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
            with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "wb") as w:
                shutil.copyfileobj(r, w, 1024 * 256)
            tmp.replace(destino)
            return destino
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or tentativa == 3:
                raise
            espera = max(5.0, float(e.headers.get("retry-after") or 10))
        except (urllib.error.URLError, TimeoutError):
            if tentativa == 3:
                raise
            espera *= 2
    raise RuntimeError(url)

def baixar_gzip(url, destino, forcar=False):
    if destino.exists() and not forcar:
        return destino
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_suffix(destino.suffix + ".parcial")
    espera = 1.0
    for tentativa in range(4):
        try:
            time.sleep(espera)
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
            with urllib.request.urlopen(req, timeout=180) as r, gzip.open(tmp, "wb", compresslevel=6) as w:
                shutil.copyfileobj(r, w, 1024 * 256)
            tmp.replace(destino)
            return destino
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or tentativa == 3:
                raise
            espera = max(5.0, float(e.headers.get("retry-after") or 10))
        except (urllib.error.URLError, TimeoutError):
            if tentativa == 3:
                raise
            espera *= 2
    raise RuntimeError(url)

def json_url(url, cache, nome, forcar=False):
    p = cache/nome
    if not p.exists() or forcar:
        time.sleep(0.35)
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=60) as r:
            p.write_bytes(r.read())
    return json.loads(p.read_text(encoding="utf-8"))

def listar_mps(ano, cache, forcar=False):
    url = f"{API}/proposicoes?siglaTipo=MPV&ano={ano}&itens=100&pagina=1"
    d = json_url(url, cache, f"proposicoes-mpv-{ano}.json", forcar)
    out = list(d.get("dados", []))
    pagina = 2
    while len(d.get("dados", [])) == 100:
        url = f"{API}/proposicoes?siglaTipo=MPV&ano={ano}&itens=100&pagina={pagina}"
        d = json_url(url, cache, f"proposicoes-mpv-{ano}-{pagina}.json", forcar)
        out.extend(d.get("dados", []))
        pagina += 1
    return out

def abrir_csv(cache, ano, forcar=False):
    bruto = cache/f"proposicoesTramitacoes-{ano}.csv"
    compacto = cache/f"proposicoesTramitacoes-{ano}.csv.gz"
    if bruto.exists() and not forcar:
        return open(bruto, encoding="utf-8-sig", newline="")
    if not compacto.exists() or forcar:
        baixar_gzip(ARQUIVO.format(ano=ano), compacto, forcar)
    return gzip.open(compacto, "rt", encoding="utf-8-sig", newline="")

def corpus_datas(raiz):
    out = {}
    federal = raiz/"federal"
    if not federal.is_dir():
        return out
    for p in federal.glob("br-federal-medida-provisoria-*.md"):
        m = RE_MPV_NOME.match(p.name)
        if m:
            a, mo, d, n = m.groups()
            out[(normal_numero(n), int(a))] = iso(a, mo, d)
    return out

def corpus_lei_data(raiz):
    out = {}
    federal = raiz/"federal"
    if not federal.is_dir():
        return out
    for p in federal.glob("br-federal-lei-*.md"):
        m = re.match(r"^br-federal-lei-(\d{4})-(\d{2})-(\d{2})-([^.]+)\.md$", p.name)
        if m:
            a, mo, d, n = m.groups()
            out.setdefault((normal_numero(n), int(a)), iso(a, mo, d))
    return out

def agrupar_tramitacoes(cache, anos, ids, forcar=False):
    grupos = defaultdict(list)
    alvo = set(ids)
    for ano_evento in anos:
        with abrir_csv(cache, ano_evento, forcar) as f:
            for row in csv.DictReader(f, delimiter=";"):
                pid = row.get("uriProposicao", "").rstrip("/").rsplit("/", 1)[-1]
                if pid in alvo:
                    row["_evento_arquivo_ano"] = str(ano_evento)
                    grupos[pid].append(row)
    for xs in grupos.values():
        xs.sort(key=lambda r: (r.get("dataHora", ""), int(r.get("sequencia") or 0)))
    return grupos

def primeira_data_hora(s):
    return (s or "")[:10]

def evento_texto(r):
    return " ".join([r.get("descricaoTramitacao", ""), r.get("despacho", "")])

def extrai_conversao(xs):
    for r in xs:
        texto = evento_texto(r)
        m = RE_CONV.search(texto)
        if not m:
            continue
        numero = normal_numero(m.group(1))
        ano = m.group(2)
        if ano:
            ano = int(ano)
            if ano < 100:
                ano += 2000 if ano < 50 else 1900
        else:
            ano = int((r.get("dataHora") or "0000")[:4] or 0)
        return {
            "tipo": "convertida",
            "lei_numero": numero,
            "lei_ano": ano,
            "lei_data": primeira_data_hora(r.get("dataHora")),
        }, r
    return None, None

def data_ato_do_texto(texto):
    m = re.search(r"(?i)ato\s+(?:declarat[óo]rio\s+)?n[º°o.]?\s*(\d+)\s*,\s*de\s*(\d{1,2})/(\d{1,2})/(\d{4})", texto)
    if m:
        return m.group(1), data_br_para_iso(m.group(2), m.group(3), m.group(4))
    m = re.search(r"(?i)ato\s+(?:declarat[óo]rio\s+)?n[º°o.]?\s*(\d+)\s*,\s*de\s*(\d{1,2})\s+de\s+([a-zçãõé]+)\s+de\s+(\d{4})", texto)
    if m:
        mes = mes_nome(m.group(3))
        if mes:
            return m.group(1), iso(m.group(4), mes, m.group(2))
    m = re.search(r"(?i)ato\s+(?:declarat[óo]rio\s+)?n[º°o.]?\s*(\d+)", texto)
    if m:
        return m.group(1), None
    return None, None

def extrai_encerramento(xs):
    candidatos = []
    for r in xs:
        texto = evento_texto(r)
        lower = texto.lower()
        if "encerramento do prazo de vigência" in lower or "encerramento da vigência" in lower or "perdeu a eficácia" in lower or "perda de eficácia" in lower:
            candidatos.append((r, texto))
    for r, texto in reversed(candidatos):
        if "encerramento" not in texto.lower():
            continue
        adc, data_adc = data_ato_do_texto(texto)
        m = RE_ENC_EXPL.search(texto)
        data = None
        if m:
            mes = mes_nome(m.group(2))
            ano = m.group(3)
            if not ano and data_adc:
                ano = data_adc[:4]
            if mes and ano:
                data = iso(ano, mes, m.group(1))
        if data:
            return {
                "tipo": "caducada",
                "data_encerramento": data,
                "ato_declaratorio": adc,
                "data_ato_declaratorio": data_adc,
            }, r
    for r, texto in reversed(candidatos):
        data = primeira_data_hora(r.get("dataHora"))
        if data:
            adc, data_adc = data_ato_do_texto(texto)
            return {
                "tipo": "caducada",
                "data_encerramento": data,
                "ato_declaratorio": adc,
                "data_ato_declaratorio": data_adc,
            }, r
    return None, None

def extrai_revogacao(xs):
    for r in reversed(xs):
        texto = evento_texto(r)
        lower = texto.lower()
        if "revogada pela medida provisória" in lower or "revogado pela medida provisória" in lower or "revogação da medida provisória" in lower or "revoga a medida provisória" in lower or "revoga a medida provisoria" in lower:
            return {"tipo": "revogada", "data": primeira_data_hora(r.get("dataHora")), "descricao": texto[:500]}, r
    return None, None

def rejeicao_explicita(lower):
    for m in re.finditer(r"rejeit(?:ou|ada|ado)", lower):
        seg = lower[m.end():m.end() + 180]
        pos = seg.find("medida provis")
        if pos < 0:
            continue
        prefixo = seg[:pos]
        if "veto" not in prefixo and "emenda" not in prefixo:
            return True
    return False

def extrai_rejeicao(xs):
    for r in reversed(xs):
        texto = evento_texto(r)
        lower = texto.lower()
        tram = r.get("descricaoTramitacao", "").lower()
        inadmissivel = "aprovado o parecer" in lower and "inadmissibilidade" in lower and "medida provisória" in lower
        if "rejeit" not in lower and not inadmissivel:
            continue
        rejeita_mp = rejeicao_explicita(lower)
        rejeita_proposicao = "rejeição de proposição" in tram and "emenda" not in lower and "veto" not in lower
        if rejeita_mp or rejeita_proposicao or inadmissivel:
            data = primeira_data_hora(r.get("dataHora"))
            m = re.search(r"(?i)dia\s+(\d{1,2})\s+de\s+([a-zçãõé]+)\s+de\s+(\d{4})", texto)
            if m:
                mes = mes_nome(m.group(2))
                if mes:
                    data = iso(m.group(3), mes, m.group(1))
            return {"tipo": "rejeitada", "data": data, "descricao": texto[:500]}, r
    return None, None

def classificar(xs):
    for fun in (extrai_conversao, extrai_revogacao, extrai_rejeicao, extrai_encerramento):
        d, r = fun(xs)
        if d:
            return d, r
    ultima = xs[-1] if xs else None
    return {"tipo": "em-tramitacao"}, ultima

def detalhe_mps(pid, cache, forcar=False):
    return json_url(f"{API}/proposicoes/{pid}", cache, f"proposicao-{pid}.json", forcar).get("dados", {})

def tramitacoes_mps(pid, cache, forcar=False):
    return json_url(f"{API}/proposicoes/{pid}/tramitacoes", cache, f"proposicao-{pid}-tramitacoes.json", forcar).get("dados", [])

def evento_status(status):
    return {
        "dataHora": status.get("dataHora", ""),
        "sequencia": str(status.get("sequencia") or 0),
        "descricaoTramitacao": status.get("descricaoSituacao") or status.get("descricaoTramitacao") or "",
        "despacho": status.get("despacho") or "",
        "_evento_arquivo_ano": (status.get("dataHora") or "")[:4],
    }

def fallback_caducidade(x):
    apresentacao = primeira_data_hora(x.get("dataApresentacao"))
    if not apresentacao:
        return None, None
    try:
        base = datetime.fromisoformat(apresentacao).date()
    except ValueError:
        return None, None
    fim = base + timedelta(days=119)
    if fim >= datetime.now().date():
        return None, None
    return {
        "tipo": "caducada",
        "data_encerramento": fim.isoformat(),
        "ato_declaratorio": None,
        "data_ato_declaratorio": None,
        "estimado": True,
    }, {
        "despacho": f"prazo de 120 dias calculado a partir da apresentação/publicação em {apresentacao}, sem conversão, rejeição ou revogação localizadas",
        "_evento_arquivo_ano": str(fim.year),
    }

def montar(raiz, cache, anos, forcar=False):
    mps = []
    for ano in anos:
        mps.extend(listar_mps(ano, cache, forcar))
    ids = {str(x["id"]): x for x in mps}
    grupos = agrupar_tramitacoes(cache, anos, ids, forcar)
    datas_mp = corpus_datas(raiz)
    datas_lei = corpus_lei_data(raiz)
    rows = []
    for x in sorted(mps, key=lambda z: (z.get("ano") or 0, z.get("numero") or 0)):
        pid = str(x["id"])
        xs = grupos.get(pid, [])
        desfecho, evidencia = classificar(xs)
        fonte_detalhada = None
        precisa_detalhe = (
            desfecho["tipo"] in {"em-tramitacao", "rejeitada"}
            or (desfecho["tipo"] == "caducada" and not desfecho.get("ato_declaratorio"))
        )
        if precisa_detalhe:
            ys = tramitacoes_mps(pid, cache, forcar)
            d2, r2 = classificar(ys)
            if d2["tipo"] != "em-tramitacao":
                desfecho, evidencia = d2, r2
                fonte_detalhada = f"{API}/proposicoes/{pid}/tramitacoes"
        detalhe = None
        if desfecho["tipo"] == "em-tramitacao":
            detalhe = detalhe_mps(pid, cache, forcar)
            status = detalhe.get("statusProposicao") or {}
            ev = evento_status(status)
            if ev["descricaoTramitacao"] or ev["despacho"]:
                for fun in (extrai_conversao, extrai_revogacao, extrai_rejeicao, extrai_encerramento):
                    d2, r2 = fun([ev])
                    if d2:
                        desfecho, evidencia = d2, r2
                        break
        if desfecho["tipo"] == "em-tramitacao":
            d2, r2 = fallback_caducidade(x)
            if d2:
                desfecho, evidencia = d2, r2
        if desfecho["tipo"] == "convertida":
            chave = (desfecho.get("lei_numero"), desfecho.get("lei_ano"))
            if chave in datas_lei:
                desfecho["lei_data"] = datas_lei[chave]
            desfecho.pop("lei_ano", None)
        numero = str(x.get("numero", ""))
        ano = int(x.get("ano") or 0)
        data_edicao = datas_mp.get((numero, ano)) or primeira_data_hora(x.get("dataApresentacao"))
        ano_evento = evidencia.get("_evento_arquivo_ano") if evidencia else str(ano)
        row = {
            "numero": numero,
            "ano": ano,
            "data_edicao": data_edicao,
            "desfecho": desfecho,
            "fonte": x.get("uri") or f"{API}/proposicoes/{pid}",
            "fonte_tramitacoes": ARQUIVO.format(ano=ano_evento),
            "evidencia": (evidencia or {}).get("despacho") or (evidencia or {}).get("descricaoTramitacao") or "sem tramitação terminal localizada",
        }
        if fonte_detalhada:
            row["fonte_tramitacoes_detalhadas"] = fonte_detalhada
        rows.append(row)
    return rows

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raiz", type=Path, default=Path("."))
    ap.add_argument("--cache", type=Path, default=Path.home()/".cache/ci-tmp/leis-formal/mps")
    ap.add_argument("--saida", type=Path, default=Path("scripts/formal/dados/mps.jsonl"))
    ap.add_argument("--ano-inicial", type=int, default=2001)
    ap.add_argument("--ano-final", type=int, default=datetime.now().year)
    ap.add_argument("--forcar", action="store_true")
    args = ap.parse_args()
    anos = list(range(args.ano_inicial, args.ano_final + 1))
    rows = montar(args.raiz, args.cache, anos, args.forcar)
    args.saida.parent.mkdir(parents=True, exist_ok=True)
    with args.saida.open("w", encoding="utf-8") as w:
        for row in rows:
            w.write(json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n")
    contagem = defaultdict(int)
    fontes = sum(1 for r in rows if r.get("fonte"))
    encerramentos = 0
    for r in rows:
        d = r["desfecho"]
        contagem[d["tipo"]] += 1
        if d["tipo"] == "caducada" and d.get("ato_declaratorio"):
            encerramentos += 1
    print(json.dumps({
        "total": len(rows),
        "por_desfecho": dict(sorted(contagem.items())),
        "com_fonte": fontes,
        "caducadas_com_ato_declaratorio": encerramentos,
        "saida": str(args.saida),
    }, ensure_ascii=False, sort_keys=True))

if __name__ == "__main__":
    sys.exit(main())
