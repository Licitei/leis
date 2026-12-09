#!/usr/bin/env python3
"""Medição não circular do piloto temporal.

(a) reconstrói uma aproximação do texto da Lei 14.133 usando a edição original e
    blocos de alteração das leis modificadoras, sem ler a consolidada; a
    consolidada é mantida fora do processo e usada só como gabarito;
(b) compara datas do grafo materializado com datas calculadas a partir da
    publicação no DOU comprovada nos metadados e da regra de prazos adotada.

A métrica textual é propositalmente estrita: compara o caput normalizado dos
artigos tocados. Ela mede o extrator independente deste script e o grafo temporal
em conjunto; números baixos não devem ser maquiados.
"""
import json
import re
import sys
import unicodedata
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
GRAFO = Path(sys.argv[2] if len(sys.argv) > 2 else Path.home()/".cache/ci-tmp/leis-formal/grafo-final")

def norm(s):
    s = unicodedata.normalize("NFC", s).lower().replace("\\", " ")
    s = re.sub(r"\[[^\]]*\]\([^)]*\)", " ", s)
    s = re.sub(r"\s+vig[êe]ncia\s*$", " ", s)
    s = re.sub(r"[^0-9a-zà-ÿ]+", " ", s)
    return " ".join(s.split())

def artigos(texto):
    linhas = texto.replace("\r\n", "\n").splitlines()
    out = {}
    atual = None
    partes = []
    def fecha():
        nonlocal atual, partes
        if atual:
            out.setdefault(atual, partes[0] if partes else "")
    for ln in linhas:
        t = ln.strip()
        m = re.match(r"^[“\"]?Art\.\s*(\d+(?:-[A-Z])?)", t)
        if m:
            fecha()
            atual = m.group(1)
            partes = [t]
        elif atual and (re.match(r"^[“\"]?(?:§|Parágrafo|[IVXLC]+\s*[-–]|[a-z][).])", t) or t.startswith("Art.")):
            # para a métrica de caput, o primeiro parágrafo basta; subdispositivos
            # entram apenas quando a alteração substitui o artigo inteiro
            pass
        elif atual and t and not t.startswith("~~"):
            partes.append(t)
    fecha()
    # A métrica declarada é de caput: partes[0] preserva só a primeira linha
    # física do artigo, sem incisos/parágrafos nem títulos de seção seguintes.
    return out

def texto_sem_markdown(s):
    return re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)

def blocos_nr(texto, apenas_lei_14133=False):
    # Blocos citados independentes, inclusive vários no mesmo artigo modificador.
    # Quando apenas_lei_14133 é verdadeiro, o bloco precisa estar em um artigo
    # modificador cujo comando remete expressamente à Lei 14.133/2021; sem esse
    # filtro, um texto como o art. 5º-A da LC 91 contaminaria o gabarito apenas
    # por estar na mesma LC 198/2023.
    pad = re.compile(r"“\s*(Art\..*?)(?:”\s*(?:\(NR\)|\(AC\))?)", re.S)
    externos = list(re.finditer(r"(?m)^Art\.\s*\d+º", texto))
    for m in pad.finditer(texto):
        corpo = m.group(1)
        a = re.match(r"Art\.\s*(\d+(?:-[A-Z])?)", corpo)
        if not a:
            continue
        if apenas_lei_14133:
            anterior = [x.start() for x in externos if x.start() < m.start()]
            if not anterior:
                continue
            ini = anterior[-1]
            comando = texto_sem_markdown(texto[ini:m.start()])
            if "14.133" not in comando:
                continue
        yield a.group(1), corpo

def construir_sem_consolidada():
    base = (ROOT/"federal/br-federal-lei-2021-04-01-14133.md").read_text()
    texto = artigos(base)
    modificadoras = [
        "federal/br-federal-medida-provisoria-2023-03-31-1167.md",
        "federal/br-federal-lei-complementar-2023-06-28-198.md",
        "federal/br-federal-lei-2023-12-22-14770.md",
        "federal/br-federal-lei-2025-09-16-15210.md",
        "federal/br-federal-lei-2025-11-21-15266.md",
    ]
    tocados = set()
    origem_caput = {}
    original = dict(texto)
    for rel in modificadoras:
        p = ROOT/rel
        if not p.exists():
            continue
        mod = p.read_text()
        fonte_mp_caduca = "medida-provisoria-2023-03-31-1167" in rel
        for art, corpo in blocos_nr(mod, apenas_lei_14133=True):
            caput = corpo.splitlines()[0].strip()
            miolo = re.sub(r"^Art\.\s*\d+(?:-[A-Z])?\.?", "", caput).replace("\\", "").strip().lstrip(".").strip()
            tocados.add(art)
            if re.fullmatch(r"\(?\s*VETADO\s*\)?\.?", miolo, re.I):
                # Veto presidencial não introduz texto novo nem revoga o caput anterior.
                continue
            # “Art. 105.........” preserva o caput anterior e altera apenas
            # dispositivos posteriores. Como esta métrica é de caput, manter a
            # redação base é a reconstrução correta; substituí-la pelas reticências
            # produziria divergência espúria.
            if not re.fullmatch(r"[.…\s]*", miolo):
                texto[art] = caput
                origem_caput[art] = "mp1167" if fonte_mp_caduca else rel
    # A MP 1.167/2023 caducou sem conversão (ADC 51); para o texto atual, seus
    # caputs são restabelecidos salvo se ato posterior já os substituiu. O loop
    # acima é cronológico e registra essa substituição em origem_caput.
    for art, origem in list(origem_caput.items()):
        if origem == "mp1167" and art in original:
            texto[art] = original[art]
    return texto, tocados

def metrica_texto():
    previsto, tocados = construir_sem_consolidada()
    consolidada = (ROOT/"federal/edicoes/br-federal-lei-2021-04-01-14133-consolidada.md").read_text()
    gabarito = artigos(consolidada)
    total = acertos = ausentes = 0
    divergentes = []
    for art in sorted(tocados):
        if art not in gabarito:
            ausentes += 1
            continue
        total += 1
        if norm(previsto.get(art, "")) == norm(gabarito[art]):
            acertos += 1
        else:
            divergentes.append(art)
    return {
        "artigos_tocados": len(tocados),
        "artigos_comparados": total,
        "caputs_exatos": acertos,
        "ausentes_no_gabarito": ausentes,
        "precisao_caput": (acertos/total if total else None),
        "divergentes": divergentes[:30],
    }

def dias(d):
    return date.fromisoformat(d)

def add_dias_publicacao(pub, n):
    # LC 95/1998, art. 8º: exclui-se o dia da publicação e inclui-se o do vencimento.
    return dias(pub) + timedelta(days=n)

def add_meses_publicacao(pub, meses):
    a, m, d = map(int, pub.split("-"))
    total = a * 12 + (m - 1) + meses
    na, nm0 = divmod(total, 12)
    nm = nm0 + 1
    dim = [31, 29 if na % 4 == 0 and (na % 100 != 0 or na % 400 == 0) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][nm-1]
    if d <= dim:
        termo = date(na, nm, d)
    elif nm == 12:
        termo = date(na + 1, 1, 1)
    else:
        termo = date(na, nm + 1, 1)
    return termo + timedelta(days=1)

def carregar_grafo():
    p = GRAFO/"grafo-versoes.jsonl"
    if not p.exists():
        return []
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()]

def metrica_datas():
    vs = carregar_grafo()
    esperado_44a = add_dias_publicacao("2025-09-17", 180).isoformat()
    esperado_lgpd = add_meses_publicacao("2018-08-15", 24).isoformat()
    checks = []
    def versoes(nfinal, cam):
        return [v for v in vs if v["norma_id"].endswith(nfinal) and v["caminho"] == cam]
    v44 = [v for v in versoes("14133", "art:44-A") if v["fonte"] == "instrucao-alteracao"]
    checks.append({
        "nome": "lei15210-art44a-inicio",
        "esperado": esperado_44a,
        "obtido": v44[-1]["vigencia_inicio"]["data"] if v44 else None,
    })
    vlg = versoes("13709", "art:65/inc:2")
    checks.append({
        "nome": "lgpd-art65-ii-inicio",
        "esperado": esperado_lgpd,
        "obtido": vlg[-1]["vigencia_inicio"]["data"] if vlg else None,
    })
    for lei, cam in [("8666", "art:23"), ("10520", "art:1")]:
        vv = versoes(lei, cam)
        checks.append({
            "nome": f"lei{lei}-revogacao-diferida-fim",
            "esperado": "2023-12-30",
            "obtido": (vv[-1].get("vigencia_fim") or {}).get("data") if vv else None,
        })
    for x in checks:
        x["correto"] = x["obtido"] == x["esperado"]
    return {
        "checks": checks,
        "corretos": sum(x["correto"] for x in checks),
        "total": len(checks),
        "precisao_datas": sum(x["correto"] for x in checks) / len(checks),
    }

if __name__ == "__main__":
    print(json.dumps({"texto_sem_consolidada": metrica_texto(), "datas": metrica_datas()}, ensure_ascii=False, indent=2))
