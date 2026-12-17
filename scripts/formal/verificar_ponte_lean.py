import re
import sys
from pathlib import Path


REPO = Path(__file__).resolve().parents[2]
LEAN_DIR = REPO / "scripts/formal/lean/Formal"


def formatar_reais(centavos: int) -> str:
    reais, cents = divmod(centavos, 100)
    inteiro = f"{reais:,}".replace(",", ".")
    return f"R$ {inteiro},{cents:02d}"


def ler_linhas(relpath: str) -> list[str]:
    alvo = REPO / relpath
    if not alvo.is_file():
        raise SystemExit(f"ponte quebrada: norma inexistente {relpath}")
    return alvo.read_text(encoding="utf-8").splitlines()


def trecho_span(relpath: str, ini: int, fim: int) -> str:
    linhas = ler_linhas(relpath)
    if ini < 1 or fim < ini or fim > len(linhas):
        raise SystemExit(f"ponte quebrada: span {relpath}:{ini}-{fim} fora do arquivo (1..{len(linhas)})")
    return "\n".join(linhas[ini - 1 : fim])


def checar_fontes_em_modulos() -> int:
    padrao_direto = re.compile(r'⟨"(federal/[^"]+)",\s*"([^"]+)",\s*(\d+),\s*(\d+)⟩')
    padrao_14133 = re.compile(r'clausulaRegraArt55\s+"([^"]+)"\s+"([^"]+)"\s+(\d+)\s+(\d+)\s+\.\w+\s+(\d+)')
    total = 0
    for nome in (
        "Parametros14133.lean",
        "Licitacoes.lean",
        "DispensaMEEPP.lean",
        "ReformaTributaria.lean",
        "Lindb.lean",
        "CenariosReforma.lean",
        "Esferas.lean",
        "Prioridade.lean",
        "Prazos.lean",
        "PrazosCodigos.lean",
        "Irpf.lean",
        "ReformaTributariaDefinitiva.lean",
    ):
        texto = (LEAN_DIR / nome).read_text(encoding="utf-8")
        for m in padrao_direto.finditer(texto):
            rel, disp, ini, fim = m.group(1), m.group(2), int(m.group(3)), int(m.group(4))
            span = trecho_span(rel, ini, fim)
            if not span.strip():
                raise SystemExit(f"{nome}: span vazio em {rel}:{ini}-{fim} ({disp})")
            total += 1
        for m in padrao_14133.finditer(texto):
            regra_id, disp, ini, fim, dias = m.group(1), m.group(2), int(m.group(3)), int(m.group(4)), int(m.group(5))
            span = trecho_span("federal/edicoes/br-federal-lei-2021-04-01-14133-consolidada.md", ini, fim)
            esperado = f"{dias} ("
            if esperado not in span or "dias úteis" not in span:
                raise SystemExit(
                    f"{nome}: {regra_id} ({disp}) espera '{esperado}... dias úteis' em L{ini}-{fim}, obtido: {span!r}"
                )
            total += 1
    return total


def extrair_tabelas_centavos() -> dict[str, dict[str, int]]:
    texto = (LEAN_DIR / "Parametros14133.lean").read_text(encoding="utf-8")
    blocos = re.finditer(
        r"def\s+(tabela\w+)\s*:\s*TabelaValoresArt182\s*:=\s*\{(.*?)\}",
        texto,
        re.S,
    )
    out: dict[str, dict[str, int]] = {}
    for b in blocos:
        nome = b.group(1)
        campos: dict[str, int] = {}
        for c in re.finditer(r"(\w+)\s*:=\s*(?:some\s+)?(\d+)", b.group(2)):
            campos[c.group(1)] = int(c.group(2))
        out[nome] = campos
    return out


def checar_valores_art182() -> int:
    tabelas = extrair_tabelas_centavos()
    fontes_tabelas = {
        "tabelaLei14133Original": {
            "grandeVultoArt6XXII": ("federal/edicoes/br-federal-lei-2021-04-01-14133-consolidada.md", 216, 216),
            "art37Par2": ("federal/edicoes/br-federal-lei-2021-04-01-14133-consolidada.md", 942, 942),
            "art70III": ("federal/edicoes/br-federal-lei-2021-04-01-14133-consolidada.md", 1512, 1512),
            "art75I": ("federal/edicoes/br-federal-lei-2021-04-01-14133-consolidada.md", 1622, 1622),
            "art75II": ("federal/edicoes/br-federal-lei-2021-04-01-14133-consolidada.md", 1624, 1624),
            "art75IVc": ("federal/edicoes/br-federal-lei-2021-04-01-14133-consolidada.md", 1638, 1638),
            "art75Par7": ("federal/edicoes/br-federal-lei-2021-04-01-14133-consolidada.md", 1712, 1712),
            "art95Par2": ("federal/edicoes/br-federal-lei-2021-04-01-14133-consolidada.md", 2206, 2206),
        },
        "tabelaDecreto10922": ("federal/br-federal-decreto-2021-12-30-10922.md", 45, 52),
        "tabelaDecreto11317": ("federal/br-federal-decreto-2022-12-29-11317.md", 47, 54),
        "tabelaDecreto11871": ("federal/br-federal-decreto-2023-12-29-11871.md", 47, 54),
        "tabelaDecreto12343": ("federal/br-federal-decreto-2024-12-30-12343.md", 47, 55),
        "tabelaDecreto12807": ("federal/br-federal-decreto-2025-12-29-12807.md", 49, 57),
    }
    conferidos = 0
    for nome, alvo in fontes_tabelas.items():
        if nome not in tabelas:
            raise SystemExit(f"tabela ausente em Parametros14133.lean: {nome}")
        for campo, centavos in tabelas[nome].items():
            reais = formatar_reais(centavos)
            if isinstance(alvo, dict):
                rel, ini, fim = alvo[campo]
            else:
                rel, ini, fim = alvo
            span = trecho_span(rel, ini, fim)
            if reais not in span:
                raise SystemExit(
                    f"divergência de ponte: {nome}.{campo} = {centavos} ({reais}) ausente em {rel}:{ini}-{fim}"
                )
            conferidos += 1
    return conferidos


def checar_constantes_lc123_lc238() -> int:
    texto = (LEAN_DIR / "Parametros14133.lean").read_text(encoding="utf-8")
    m_me = re.search(r"def tetoReceitaMECentavos : Nat := (\d+)", texto)
    m_epp = re.search(r"def tetoReceitaEPPCentavos : Nat := (\d+)", texto)
    if not m_me or not m_epp:
        raise SystemExit("tetos ME/EPP ausentes em Parametros14133.lean")
    ancoras = [
        ("federal/edicoes/br-federal-lei-complementar-2006-12-14-123-planalto.md", 164, 164, formatar_reais(int(m_me.group(1)))),
        ("federal/edicoes/br-federal-lei-complementar-2006-12-14-123-planalto.md", 168, 168, formatar_reais(int(m_epp.group(1)))),
        ("federal/edicoes/br-federal-lei-complementar-2006-12-14-123-planalto.md", 1096, 1096, formatar_reais(8100000)),
        ("federal/edicoes/br-federal-lei-complementar-2006-12-14-123-planalto.md", 1986, 1986, formatar_reais(8000000)),
        ("federal/edicoes/br-federal-lei-complementar-2006-12-14-123-planalto.md", 2016, 2016, "arts. 24 e 25 da Lei nº 8.666"),
        ("federal/br-federal-lei-complementar-2026-10-21-238.md", 56, 56, formatar_reais(14000000)),
        ("federal/br-federal-lei-complementar-2026-10-21-238.md", 116, 116, "art. 75, caput, inciso I"),
        ("federal/br-federal-lei-complementar-2026-10-21-238.md", 120, 120, "metade do definido no"),
        ("federal/br-federal-lei-complementar-2026-10-21-238.md", 136, 136, "1º de janeiro de 2028"),
        ("federal/br-federal-lei-complementar-2026-10-21-238.md", 138, 138, "1º de janeiro de 2027"),
        ("federal/edicoes/br-federal-lei-2021-04-01-14133-consolidada.md", 3272, 3272, "Lei nº 8.666"),
        ("federal/br-federal-decreto-2025-12-29-12807.md", 33, 33, "1º de janeiro de 2026"),
    ]
    for rel, ini, fim, esperado in ancoras:
        span = trecho_span(rel, ini, fim)
        if esperado not in span:
            raise SystemExit(f"divergência de ponte: '{esperado}' ausente em {rel}:{ini}-{fim}")
    return len(ancoras)


EC132 = "federal/br-federal-emenda-constitucional-2023-12-20-132.md"
LC214 = "federal/br-federal-lei-complementar-2025-01-16-214.md"
LC227 = "federal/br-federal-lei-complementar-2026-01-13-227.md"


def exigir(rel: str, ini: int, fim: int, *esperados: str) -> None:
    span = trecho_span(rel, ini, fim)
    for esperado in esperados:
        if esperado not in span:
            raise SystemExit(f"ReformaTributaria.lean: '{esperado}' ausente em {rel}:{ini}-{fim}")


def percentual(centesimos: int) -> str:
    inteiro, resto = divmod(centesimos, 100)
    return f"{inteiro},{resto:02d}".rstrip("0") if resto else str(inteiro)


def checar_reforma_tributaria() -> int:
    texto = (LEAN_DIR / "ReformaTributaria.lean").read_text(encoding="utf-8")
    n = 0

    padrao = re.compile(
        r'regraTransicao "([^"]+)"\s*⟨"(federal/[^"]+)", "[^"]+", (\d+), (\d+)⟩\s*'
        r"\.(\w+) (\d+) (\d+) \(\.(fixa|referenciaMenos) (\d+)\)"
    )
    palavra = {"ibsEstadual": ("estadual",), "ibsMunicipal": ("municipal",), "cbs": ("195, V", "CBS")}
    regras = list(padrao.finditer(texto))
    if len(regras) != 10:
        raise SystemExit(f"ReformaTributaria.lean: esperadas 10 regras de transição, achadas {len(regras)}")
    for m in regras:
        rel, ini, fim = m.group(2), int(m.group(3)), int(m.group(4))
        trib, a0, a1, tipo, v = m.group(5), m.group(6), m.group(7), m.group(8), int(m.group(9))
        span = trecho_span(rel, ini, fim)
        valor = f"{percentual(v)}% (" if tipo == "fixa" else f"reduzida em {percentual(v)} (um décimo) ponto percentual"
        if valor not in span or a0 not in span or a1 not in span:
            raise SystemExit(f"ReformaTributaria.lean: {m.group(1)} espera '{valor}', {a0} e {a1} em {rel}:{ini}-{fim}")
        if not any(p in span for p in palavra[trib]):
            raise SystemExit(f"ReformaTributaria.lean: {m.group(1)} não menciona {palavra[trib]} em {rel}:{ini}-{fim}")
        n += 1
    exigir(LC214, 5439, 5439, "exceto em relação aos combustíveis sujeitos ao regime específico", "arts. 172 a 180")
    exigir(LC214, 5447, 5447, "§ 2º", "deduzido do montante da CBS")
    n += 2

    def tabela(nome: str) -> list[tuple[int, int, int]]:
        m = re.search(rf"def {nome} : List \(Int × Nat × Nat\) :=\s*\[(.*?)\]", texto, re.S)
        if not m:
            raise SystemExit(f"ReformaTributaria.lean: tabela {nome} ausente")
        return [tuple(map(int, t)) for t in re.findall(r"\((\d+), (\d+), (\d+)\)", m.group(1))]

    for ano, decimos, linha in tabela("tabelaADCT128"):
        exigir(EC132, linha, linha, f"{decimos}/10 (", f"em {ano}")
        n += 1
    exigir(EC132, 633, 633, "Art. 128", "De 2029 a 2032", "155, II, e 156, III")
    for nome, caput, art in (("tabelaLC87Art31A", 7953, "Art. 31-A"), ("tabelaLC116Art8B", 8021, "Art. 8º-B")):
        exigir(LC214, caput, caput, art, "de 1º de janeiro de 2029 a 31 de dezembro de 2032", "serão reduzidas")
        for ano, reducao, linha in tabela(nome):
            exigir(LC214, linha, linha, f"{reducao}% (", f"em {ano}")
            n += 1
    exigir(LC214, 7951, 7951, "Art. 501", "Lei Complementar nº 87")
    exigir(LC214, 8019, 8019, "Art. 508", "Lei Complementar nº 116")

    padrao_fonte = re.compile(
        r'def\s+(fonte\w+)\s*:\s*Fonte\s*:=\s*\n\s*⟨"(federal/[^"]+)",\s*"([^"]+)",\s*(\d+),\s*(\d+)⟩'
    )
    fontes = {
        m.group(1): (m.group(2), m.group(3), int(m.group(4)), int(m.group(5)))
        for m in padrao_fonte.finditer(texto)
    }
    ancoras_marcos: dict[str, tuple[str, tuple[str, ...]]] = {
        "fonteEC132ADCT129": (EC132, ("Art. 129", "Ficam extintos, a partir de 2033", "155, II", "156, III")),
        "fonteEC132Art22": (EC132, ("Art. 22. Revogam-se:", "em 2027", "em 2033")),
        "fonteEC132Art23": (EC132, ("Art. 23. Esta Emenda Constitucional entra em vigor:", "em 2027, em relação aos arts. 3º e 11", "em 2033, em relação aos arts. 4º e 5º", "na data de sua publicação, em relação aos demais dispositivos")),
        "fonteEC132DOU": (EC132, ("DOU 21.12.2023",)),
        "fonteLC214Art543": (LC214, ("Art. 543", "1º de janeiro de 2033", "Lei Complementar nº 87", "Lei Complementar nº 116")),
        "fonteLC214Art544": (LC214, ("Art. 544", "primeiro dia do quarto mês subsequente", "1º de janeiro de 2025", "1º de janeiro de 2027", "1º de janeiro de 2029", "1º de janeiro de 2033", "1º de janeiro de 2026")),
        "fonteLC227Art174Art348Par3e4": (LC227, ("Art. 348.", "§ 3º", "60 (sessenta) dias", "§ 4º", "extinção da penalidade")),
        "fonteLC227Art174Art544IncIII": (LC227, ("Art. 544.", "1º de janeiro de 2027", "168 a 171", "309 a 315", "444", "462")),
        "fonteLC227Art181IncV": (LC227, ("Lei Complementar nº 214, de 16 de janeiro de 2025", "art. 217", "inciso I do § 3º do art. 350")),
        "fonteLC227Art182": (LC227, ("Art. 182.", "1º de janeiro de 2027", "art. 76", "art. 169", "eleição do Presidente do CGIBS", "a partir da sua publicação, em relação aos demais dispositivos")),
        "fonteLC227DOU": (LC227, ("DOU de 14.1.2026",)),
    }
    if set(fontes) != set(ancoras_marcos):
        raise SystemExit(
            f"ReformaTributaria.lean: conjunto de fontes ({sorted(fontes)}) difere das âncoras ({sorted(ancoras_marcos)})"
        )
    for nome, (rel_esperado, trechos) in ancoras_marcos.items():
        rel, disp, ini, fim = fontes[nome]
        if rel != rel_esperado:
            raise SystemExit(f"ReformaTributaria.lean: {nome} aponta para {rel}, esperado {rel_esperado}")
        exigir(rel, ini, fim, *trechos)
        n += 1
    return n


def checar_lindb() -> int:
    texto = (LEAN_DIR / "Lindb.lean").read_text(encoding="utf-8")
    m_prazo = re.search(r"def prazoPadraoLindb : Int := (\d+)", texto)
    if not m_prazo or int(m_prazo.group(1)) != 45:
        raise SystemExit("Lindb.lean: prazoPadraoLindb deve ser 45 (LINDB art. 1º, caput)")
    m_ex = re.search(r"inicioVigenciaVacatio \(diasNucleo (\d+) (\d+) (\d+)\) (\d+)", texto)
    if not m_ex or (int(m_ex.group(1)), int(m_ex.group(2)), int(m_ex.group(3)), int(m_ex.group(4))) != (2019, 12, 24, 30):
        raise SystemExit("Lindb.lean: exemplo_vacatio_lei13964 deve usar publicação 24/12/2019 e vacatio de 30 dias")

    fontes = {
        m.group(1): (m.group(2), int(m.group(3)), int(m.group(4)))
        for m in re.finditer(
            r'def (fonte\w+) : Fonte :=\s*⟨"(federal/[^"]+)",\s*"[^"]+",\s*(\d+),\s*(\d+)⟩',
            texto,
        )
    }
    esperados: dict[str, tuple[str, ...]] = {
        "fonteLC95Art8Par1": (
            "inclusão da data da publicação e do último dia do prazo",
            "dia subseqüente à sua consumação integral",
        ),
        "fonteLindbArt1Caput": ("quarenta e cinco dias depois de oficialmente publicada",),
        "fonteLindbArt1Par3": (
            "antes de entrar a lei em vigor",
            "nova publicação de seu texto, destinada a correção",
            "começará a correr da nova publicação",
        ),
        "fonteLindbArt1Par4": ("As correções a texto de lei já em vigor consideram-se lei nova",),
        "fonteLindbArt2Caput": ("Não se destinando à vigência temporária", "modifique ou revogue"),
        "fonteLindbArt2Par2": ("disposições gerais ou especiais a par das já existentes, não revoga nem modifica a lei anterior",),
        "fonteLindbArt2Par3": ("Salvo disposição em contrário, a lei revogada não se restaura por ter a lei revogadora perdido a vigência",),
        "fonteLei13964Epigrafe": ("LEI Nº 13.964, DE 24 DE DEZEMBRO DE 2019",),
        "fonteLei13964Art20": ("após decorridos 30 (trinta) dias de sua publicação oficial",),
        "fonteLei13964DOU": ("Lei nº 13.964, de 24/12/2019, publicada na Edição Extra do DOU de 24/12/2019, em vigor 30 dias após a publicação",),
    }
    for nome, trechos in esperados.items():
        if nome not in fontes:
            raise SystemExit(f"Lindb.lean: fonte ausente {nome}")
        rel, ini, fim = fontes[nome]
        span = trecho_span(rel, ini, fim)
        for trecho in trechos:
            if trecho not in span:
                raise SystemExit(f"Lindb.lean: {nome} espera '{trecho}' em {rel}:{ini}-{fim}")
    return len(esperados)


def checar_cenarios_reforma() -> int:
    texto = (LEAN_DIR / "CenariosReforma.lean").read_text(encoding="utf-8")
    padrao_fonte = re.compile(
        r'def\s+(fonte\w+)\s*:\s*Fonte\s*:=\s*\n\s*⟨"(federal/[^"]+)",\s*"([^"]+)",\s*(\d+),\s*(\d+)⟩'
    )
    fontes = {
        m.group(1): (m.group(2), m.group(3), int(m.group(4)), int(m.group(5)))
        for m in padrao_fonte.finditer(texto)
    }
    ancoras: dict[str, tuple[str, tuple[str, ...]]] = {
        "fonteADCT125Par1e2": (EC132, ("§ 1º", "compensado", "§ 2º", "60 (sessenta) dias")),
        "fonteADCT125Par4": (EC132, ("§ 4º", "obrigações acessórias", "dispensados do seu recolhimento")),
        "fonteADCT126IncI": (EC132, ("Art. 126.", "A partir de 2027:", "art. 195, V")),
        "fonteADCT126IncII": (EC132, ("II -", "serão extintas", "art. 195, I", "art. 239")),
        "fonteADCT126IncIIIa": (EC132, ("art. 153, IV", "alíquotas reduzidas a zero", "Zona Franca de Manaus")),
        "fonteADCT130IncI": (EC132, ("Art. 130.", "Resolução do Senado Federal fixará", "alíquotas de referência", "2027 a 2033")),
        "fonteLC214Art348IncIeII": (LC214, ("Art. 348", "compensado", "60 (sessenta) dias")),
        "fonteLC214Art348IncIIIb": (LC214, ("exceto em relação aos combustíveis e biocombustíveis", "arts. 172 a 180")),
        "fonteLC214Art348IncIIIc": (LC214, ("Simples Nacional", "não serão aplicadas")),
        "fonteLC214Art348Par1e2": (LC214, ("§ 1º", "dispensado o recolhimento", "§ 2º", "pagamento integral")),
        "fonteLC214Art349IncI": (LC214, ("Art. 349", "resolução do Senado Federal fixará", "2027 a 2033", "alíquota de referência da CBS")),
        "fonteLC214Art454": (
            LC214,
            (
                "Art. 454",
                "1º de janeiro de 2027",
                "alíquotas do IPI ficam reduzidas a zero",
                "inferior a 6,5%",
                "Tipi vigente em 31 de dezembro de 2023",
                "industrializados na Zona Franca de Manaus no ano de 2024",
                "projeto técnico-econômico aprovado",
                "tecnologia da informação e comunicação",
                "O Poder Executivo da União divulgará a lista",
            ),
        ),
        "fonteLC214Art542": (LC214, ("Art. 542", "1º de janeiro de 2027", "Lei Complementar nº 7", "Lei Complementar nº 70")),
        "fonteLC214Art544IncIII": (LC214, ("Art. 544", "1º de janeiro de 2027", "542")),
    }
    if set(fontes) != set(ancoras):
        raise SystemExit(
            f"CenariosReforma.lean: conjunto de fontes ({sorted(fontes)}) difere das âncoras ({sorted(ancoras)})"
        )
    n = 0
    for nome, (rel_esperado, trechos) in ancoras.items():
        rel, disp, ini, fim = fontes[nome]
        if rel != rel_esperado:
            raise SystemExit(f"CenariosReforma.lean: {nome} aponta para {rel}, esperado {rel_esperado}")
        span = trecho_span(rel, ini, fim)
        for trecho in trechos:
            if trecho not in span:
                raise SystemExit(
                    f"CenariosReforma.lean: {nome} ({disp}) espera {trecho!r} em {rel}:{ini}-{fim}"
                )
        n += 1
    return n


def checar_esferas() -> int:
    texto = (LEAN_DIR / "Esferas.lean").read_text(encoding="utf-8")
    fontes = {
        m.group(1): (m.group(2), m.group(3), int(m.group(4)), int(m.group(5)))
        for m in re.finditer(
            r'def (fonte\w+) : Fonte :=\s*⟨"(federal/[^"]+)",\s*"([^"]+)",\s*(\d+),\s*(\d+)⟩',
            texto,
        )
    }
    esperados: dict[str, tuple[str, tuple[str, ...]]] = {
        "fonteCFArt18Caput": ("art. 18, caput", ("Art. 18.", "União, os Estados, o Distrito Federal e os Municípios")),
        "fonteCFArt22Caput": ("art. 22, caput", ("Art. 22.", "Compete privativamente à União legislar")),
        "fonteCFArt22PU": ("art. 22, parágrafo único", ("Parágrafo único", "Lei complementar poderá autorizar os Estados")),
        "fonteCFArt23Caput": ("art. 23, caput", ("Art. 23.", "competência comum da União, dos Estados, do Distrito Federal e dos Municípios")),
        "fonteCFArt23PU": ("art. 23, parágrafo único", ("Parágrafo único", "Leis complementares fixarão normas para a cooperação")),
        "fonteCFArt24Caput": ("art. 24, caput", ("Art. 24.", "legislar concorrentemente")),
        "fonteCFArt24Par1": ("art. 24, § 1º", ("§ 1º", "competência da União limitar-se-á a estabelecer normas gerais")),
        "fonteCFArt24Par2": ("art. 24, § 2º", ("§ 2º", "não exclui a competência suplementar dos Estados")),
        "fonteCFArt24Par3": ("art. 24, § 3º", ("§ 3º", "Inexistindo lei federal sobre normas gerais, os Estados exercerão a competência legislativa plena")),
        "fonteCFArt24Par4": ("art. 24, § 4º", ("§ 4º", "superveniência de lei federal sobre normas gerais suspende a eficácia da lei estadual, no que lhe for contrário")),
        "fonteCFArt25Caput": ("art. 25, caput", ("Art. 25.", "Os Estados organizam-se e regem-se")),
        "fonteCFArt25Par1": ("art. 25, § 1º", ("§ 1º", "São reservadas aos Estados as competências que não lhes sejam vedadas")),
        "fonteCFArt30Caput": ("art. 30, caput", ("Art. 30.", "Compete aos Municípios")),
        "fonteCFArt30I": ("art. 30, I", ("I -", "legislar sobre assuntos de interesse local")),
        "fonteCFArt30II": ("art. 30, II", ("II -", "suplementar a legislação federal e a estadual no que couber")),
        "fonteCFArt32Par1": ("art. 32, § 1º", ("§ 1º", "Ao Distrito Federal são atribuídas as competências legislativas reservadas aos Estados e Municípios")),
    }
    for nome, (rotulo_esperado, trechos) in esperados.items():
        if nome not in fontes:
            raise SystemExit(f"Esferas.lean: fonte ausente {nome}")
        rel, rotulo, ini, fim = fontes[nome]
        if rotulo != rotulo_esperado:
            raise SystemExit(f"Esferas.lean: {nome} espera rótulo '{rotulo_esperado}', obtido '{rotulo}'")
        span = trecho_span(rel, ini, fim)
        for trecho in trechos:
            if trecho not in span:
                raise SystemExit(f"Esferas.lean: {nome} espera '{trecho}' em {rel}:{ini}-{fim}")
    return len(esperados)


def checar_prioridade() -> tuple[int, int]:
    texto = (LEAN_DIR / "Prioridade.lean").read_text(encoding="utf-8")
    padrao_fonte = re.compile(
        r'def\s+(fonte\w+)\s*:\s*Fonte\s*:=\s*\n\s*⟨"(federal/[^"]+)",\s*"([^"]+)",\s*(\d+),\s*(\d+)⟩'
    )
    fontes = {
        m.group(1): (m.group(2), m.group(3), int(m.group(4)), int(m.group(5)))
        for m in padrao_fonte.finditer(texto)
    }
    lei14133 = "federal/edicoes/br-federal-lei-2021-04-01-14133-consolidada.md"
    lc123 = "federal/edicoes/br-federal-lei-complementar-2006-12-14-123-planalto.md"
    ancoras: dict[str, tuple[str, str, tuple[str, ...]]] = {
        "fonteEC132ADCT127PU": (
            EC132,
            "art. 2º (ADCT, art. 127, caput e parágrafo único)",
            ("Art. 127", "Em 2027 e 2028", "Parágrafo único", "reduzida em 0,1 (um décimo) ponto percentual"),
        ),
        "fonteLC214Art347Caput": (
            LC214,
            "art. 347, caput",
            (
                "Art. 347",
                "reduzida em 0,1 (um décimo) ponto percentual",
                "exceto em relação aos combustíveis sujeitos ao regime específico",
                "arts. 172 a 180",
            ),
        ),
        "fonteLei14133Art55Par1": (
            lei14133,
            "art. 55, § 1º",
            (
                "§ 1º",
                "modificações no edital implicarão nova divulgação",
                "exceto quando a alteração não comprometer a formulação das propostas",
            ),
        ),
        "fonteLC123Art48I": (
            lc123,
            "art. 48, I",
            ("I -", "deverá realizar processo licitatório destinado exclusivamente", "R$ 80.000,00"),
        ),
        "fonteLC123Art49CaputEIV": (
            lc123,
            "art. 49, caput e IV",
            (
                "Art. 49. Não se aplica o disposto nos arts. 47 e 48",
                "dispensável ou inexigível",
                "excetuando-se as dispensas tratadas pelos incisos I e II do art. 24",
                "aplicando-se o disposto no inciso I do art. 48",
            ),
        ),
        "fonteLC123Art49IVParteFinal": (
            lc123,
            "art. 49, IV (parte final)",
            (
                "excetuando-se as dispensas tratadas pelos incisos I e II do art. 24",
                "preferencialmente de microempresas e empresas de pequeno porte",
                "inciso I do art. 48",
            ),
        ),
    }
    if set(fontes) != set(ancoras):
        raise SystemExit(
            f"Prioridade.lean: conjunto de fontes ({sorted(fontes)}) difere das âncoras ({sorted(ancoras)})"
        )
    for nome, (rel_esperado, rotulo_esperado, trechos) in ancoras.items():
        rel, rotulo, ini, fim = fontes[nome]
        if rel != rel_esperado:
            raise SystemExit(f"Prioridade.lean: {nome} aponta para {rel}, esperado {rel_esperado}")
        if rotulo != rotulo_esperado:
            raise SystemExit(
                f"Prioridade.lean: {nome} espera rótulo '{rotulo_esperado}', obtido '{rotulo}'"
            )
        span = trecho_span(rel, ini, fim)
        for trecho in trechos:
            if trecho not in span:
                raise SystemExit(
                    f"Prioridade.lean: {nome} ({rotulo}) espera {trecho!r} em {rel}:{ini}-{fim}"
                )

    # Garante também a cláusula "Salvo disposição contrária" da LINDB art. 1º, caput (reutilizada em ExcecaoDe)
    span_lindb = trecho_span("federal/br-federal-decreto-lei-1942-09-04-4657.md", 7, 7)
    if "Salvo disposição contrária" not in span_lindb:
        raise SystemExit("Prioridade.lean: LINDB art. 1º, caput sem 'Salvo disposição contrária' em L7")

    fontes_oficiais_validas = set(fontes) | {
        "fonteCFArt22PU",
        "fonteCFArt24Par4",
        "fonteCFArt30II",
        "fonteCFArt25Par1",
        "fonteLindbArt1Caput",
        "fonteLindbArt1Par3",
        "fonteLindbArt2Caput",
        "fonteLindbArt2Par3",
    }
    excecoes_esperadas: set[tuple[str, str, str, str]] = {
        ("excecoesReformaLC214", "lc214-art347-exceto-combustivel", "lc214-art347-regra-geral", "fonteLC214Art347Caput"),
        ("excecoesArt55Par1", "art55-par1-exceto-sem-comprometimento", "art55-par1-regra-geral", "fonteLei14133Art55Par1"),
        ("excecoesArt49IV", "lc123-art49-IV-afasta-dispensa", "lc123-art48-I-regra-geral", "fonteLC123Art49CaputEIV"),
        ("excecoesArt49IV", "lc123-art49-IV-exceto-24IeII", "lc123-art49-IV-afasta-dispensa", "fonteLC123Art49IVParteFinal"),
        ("excecoesEsferas", "cf-art22-pu-delegacao-estado", "cf-art22-caput-nao-uniao", "fonteCFArt22PU"),
        ("excecoesEsferas", "cf-art24-par4-suspensao", "cf-art24-par3-plena-estadual", "fonteCFArt24Par4"),
        ("excecoesEsferas", "cf-art24-par4-suspensao", "cf-art24-par2-suplementar-contraria", "fonteCFArt24Par4"),
        ("excecoesEsferas", "cf-art30-II-cede-superior", "cf-art30-II-suplementar-municipal", "fonteCFArt30II"),
        ("excecoesEsferas", "cf-art25-par1-residual-vedada", "cf-art25-par1-residual-estado-df", "fonteCFArt25Par1"),
        ("excecoesLindbVacatio", "lindb-art1-caput-disposicao-contraria", "lindb-art1-caput-padrao-45", "fonteLindbArt1Caput"),
        ("excecoesLindbVacatio", "lindb-art1-par3-republicacao", "lindb-art1-caput-padrao-45", "fonteLindbArt1Par3"),
        ("excecoesLindbVacatio", "lindb-art1-par3-republicacao", "lindb-art1-caput-disposicao-contraria", "fonteLindbArt1Par3"),
        ("excecoesLindbVigencia", "lindb-art2-par3-revogada", "lindb-art2-caput-em-vigor", "fonteLindbArt2Caput"),
        ("excecoesLindbVigencia", "lindb-art2-par3-restauracao-expressa", "lindb-art2-par3-revogada", "fonteLindbArt2Par3"),
    }
    ids_declarados = set(re.findall(r'\bid\s*:=\s*"([^"]+)"', texto))

    # Captura a definicao inteira ate a proxima declaracao de topo para rejeitar concatenacoes como `[...] ++ [...]`
    item_re = re.compile(r'⟨"([^"]+)",\s*"([^"]+)",\s*([A-Za-z0-9_.]+)⟩')
    blocos_excecoes = list(
        re.finditer(
            r"^[ \t]*def\s+(excecoes\w+)\s*:\s*List\s+ExcecaoDe\s*:=(.*?)(?=^[ \t]*(?:def|private|theorem|lemma|structure|inductive|section|end|/-!|/--|#)|\Z)",
            texto,
            re.M | re.S,
        )
    )
    if not blocos_excecoes:
        raise SystemExit("Prioridade.lean: nenhuma definição `def excecoes* : List ExcecaoDe` encontrada")
    extraidas: list[tuple[str, str, str, str]] = []
    for bloco in blocos_excecoes:
        nome_bloco = bloco.group(1)
        expr_sem_coment = re.sub(r"--[^\n]*", "", bloco.group(2)).strip()
        if not (expr_sem_coment.startswith("[") and expr_sem_coment.endswith("]")):
            raise SystemExit(
                f"Prioridade.lean: bloco {nome_bloco} deve ser uma lista literal única `[...]` sem operadores externos"
            )
        corpo = expr_sem_coment[1:-1].strip()
        if "[" in corpo or "]" in corpo:
            raise SystemExit(
                f"Prioridade.lean: bloco {nome_bloco} contém colchetes aninhados/concatenação não permitida"
            )
        if not corpo:
            continue
        # Remove todas as entradas reconhecidas + vírgulas/espaços; qualquer sobra indica sintaxe não auditada
        restante = item_re.sub("", corpo)
        restante = re.sub(r"[\s,]+", "", restante)
        if restante:
            raise SystemExit(
                f"Prioridade.lean: bloco {nome_bloco} contém conteúdo não interpretado pela ponte: {restante!r}"
            )
        itens = list(item_re.finditer(corpo))
        for item in itens:
            esp, ger, fund = item.group(1), item.group(2), item.group(3).strip()
            if esp == ger:
                raise SystemExit(f"Prioridade.lean: {nome_bloco} tem exceção reflexiva {esp!r}")
            if fund not in fontes_oficiais_validas:
                raise SystemExit(
                    f"Prioridade.lean: {nome_bloco} ({esp} > {ger}) usa fundamento não ancorado em federal/: {fund!r}"
                )
            if esp not in ids_declarados or ger not in ids_declarados:
                raise SystemExit(
                    f"Prioridade.lean: {nome_bloco} ({esp} > {ger}) referencia ID de regra não declarado em Prioridade.lean"
                )
            extraidas.append((nome_bloco, esp, ger, fund))

    if len(extraidas) != len(set(extraidas)):
        raise SystemExit("Prioridade.lean: entradas ExcecaoDe duplicadas detectadas")
    if set(extraidas) != excecoes_esperadas:
        faltando = sorted(excecoes_esperadas - set(extraidas))
        sobrando = sorted(set(extraidas) - excecoes_esperadas)
        raise SystemExit(
            f"Prioridade.lean: conjunto fechado de ExcecaoDe divergiu (esperadas={len(excecoes_esperadas)}, "
            f"encontradas={len(extraidas)}): faltando={faltando}, sobrando={sobrando}"
        )
    return len(ancoras), len(extraidas)


def checar_prazos() -> int:
    texto = (LEAN_DIR / "Prazos.lean").read_text(encoding="utf-8")
    fontes = {
        m.group(1): (m.group(2), m.group(3), int(m.group(4)), int(m.group(5)))
        for m in re.finditer(
            r'def\s+(fonte\w+)\s*:\s*Fonte\s*:=\s*\n\s*⟨"(federal/[^"]+)",\s*"([^"]+)",\s*(\d+),\s*(\d+)⟩',
            texto,
        )
    }
    cpc = "federal/br-federal-lei-2015-03-16-13105.md"
    esperados: dict[str, tuple[str, tuple[str, ...]]] = {
        "fonteCpcArt219": ("art. 219, caput", ("Art. 219.", "computar-se-ão somente os dias úteis")),
        "fonteCpcArt220": ("art. 220, caput", ("Art. 220.", "20 de dezembro e 20 de janeiro, inclusive")),
        "fonteCpcArt224Caput": ("art. 224, caput", ("Art. 224.", "excluindo o dia do começo e incluindo o dia do vencimento")),
        "fonteCpcArt224Par1": ("art. 224, § 1º", ("§ 1º", "protraídos para o primeiro dia útil seguinte")),
        "fonteCpcArt224Par3": ("art. 224, § 3º", ("§ 3º", "primeiro dia útil que seguir ao da publicação")),
    }
    if set(fontes) != set(esperados):
        raise SystemExit(
            f"Prazos.lean: conjunto de fontes ({sorted(fontes)}) difere das âncoras ({sorted(esperados)})"
        )
    for nome, (rotulo_esperado, trechos) in esperados.items():
        rel, rotulo, ini, fim = fontes[nome]
        if rel != cpc:
            raise SystemExit(f"Prazos.lean: {nome} aponta para {rel}, esperado {cpc}")
        if rotulo != rotulo_esperado:
            raise SystemExit(f"Prazos.lean: {nome} espera rótulo '{rotulo_esperado}', obtido '{rotulo}'")
        span = trecho_span(rel, ini, fim)
        for trecho in trechos:
            if trecho not in span:
                raise SystemExit(f"Prazos.lean: {nome} ({rotulo}) espera {trecho!r} em {rel}:{ini}-{fim}")
    return len(esperados)


def checar_prazos_codigos() -> int:
    texto = (LEAN_DIR / "PrazosCodigos.lean").read_text(encoding="utf-8")
    fontes = {
        m.group(1): (m.group(2), m.group(3), int(m.group(4)), int(m.group(5)))
        for m in re.finditer(
            r'def\s+(fonte\w+)\s*:\s*Fonte\s*:=\s*\n\s*⟨"(federal/[^"]+)",\s*"([^"]+)",\s*(\d+),\s*(\d+)⟩',
            texto,
        )
    }
    cpc = "federal/br-federal-lei-2015-03-16-13105.md"
    l11419 = "federal/br-federal-lei-2006-12-19-11419.md"
    clt = "federal/br-federal-decreto-lei-1943-05-01-5452.md"
    jec = "federal/br-federal-lei-1995-09-26-9099.md"
    cpp = "federal/br-federal-decreto-lei-1941-10-03-3689.md"
    l14365 = "federal/br-federal-lei-2022-06-02-14365.md"
    l9784 = "federal/br-federal-lei-1999-01-29-9784.md"
    paf = "federal/br-federal-decreto-1972-03-06-70235.md"
    esperados: dict[str, tuple[str, str, tuple[str, ...]]] = {
        "fonteCpcArt180": (cpc, "art. 180, caput", ("Art. 180.", "prazo em dobro")),
        "fonteCpcArt183": (cpc, "art. 183, caput", ("Art. 183.", "prazo em dobro")),
        "fonteCpcArt186": (cpc, "art. 186, caput", ("Art. 186.", "prazo em dobro")),
        "fonteCpcArt224Par2": (cpc, "art. 224, § 2º", ("§ 2º", "Diário da Justiça eletrônico")),
        "fonteCpcArt229": (cpc, "art. 229, caput", ("Art. 229.", "prazos contados em dobro")),
        "fonteCpcArt229Par2": (cpc, "art. 229, § 2º", ("§ 2º", "autos eletrônicos")),
        "fonteCpcArt231": (cpc, "art. 231, caput e I a IX", ("Art. 231.", "dia do começo do prazo", "quinto dia útil seguinte")),
        "fonteCpcArt1003Par5": (cpc, "art. 1.003, § 5º", ("§ 5º", "15 (quinze) dias")),
        "fonteCpcArt1023": (cpc, "art. 1.023, caput", ("Art. 1.023.", "5 (cinco) dias")),
        "fonteLei11419Art4Par3e4": (l11419, "art. 4º, §§ 3º e 4º", ("§ 3º", "Diário da Justiça eletrônico", "§ 4º")),
        "fonteCltArt775": (clt, "art. 775, caput", ("Art. 775.", "dias úteis")),
        "fonteJecArt12A": (jec, "art. 12-A", ("Art. 12-A.", "somente os dias úteis")),
        "fonteCppArt798": (cpp, "art. 798, caput, §§ 1º e 3º", ("Art. 798.", "contínuos e peremptórios", "§ 3º", "domingo ou dia feriado")),
        "fonteCppArt798A": (l14365, "art. 4º (CPP, art. 798-A)", ("Art. 798-A.", "20 de dezembro e 20 de janeiro, inclusive")),
        "fonteLei9784Art66": (l9784, "art. 66, caput, §§ 1º e 2º", ("Art. 66.", "§ 1º", "§ 2º", "modo contínuo")),
        "fontePafDec70235Art5": (paf, "art. 5º, caput e parágrafo único", ("Art. 5º", "contínuos", "Parágrafo único.", "expediente normal")),
    }
    if set(fontes) != set(esperados):
        raise SystemExit(
            f"PrazosCodigos.lean: conjunto de fontes ({sorted(fontes)}) difere das âncoras ({sorted(esperados)})"
        )
    for nome, (rel_esperado, rotulo_esperado, trechos) in esperados.items():
        rel, rotulo, ini, fim = fontes[nome]
        if rel != rel_esperado:
            raise SystemExit(f"PrazosCodigos.lean: {nome} aponta para {rel}, esperado {rel_esperado}")
        if rotulo != rotulo_esperado:
            raise SystemExit(f"PrazosCodigos.lean: {nome} espera rótulo '{rotulo_esperado}', obtido '{rotulo}'")
        span = trecho_span(rel, ini, fim)
        for trecho in trechos:
            if trecho not in span:
                raise SystemExit(f"PrazosCodigos.lean: {nome} ({rotulo}) espera {trecho!r} em {rel}:{ini}-{fim}")
    return len(esperados)


def checar_irpf() -> int:
    texto = (LEAN_DIR / "Irpf.lean").read_text(encoding="utf-8")
    fontes = {
        m.group(1): (m.group(2), m.group(3), int(m.group(4)), int(m.group(5)))
        for m in re.finditer(
            r'def\s+(fonte\w+)\s*:\s*Fonte\s*:=\s*\n\s*⟨"(federal/[^"]+)",\s*"([^"]+)",\s*(\d+),\s*(\d+)⟩',
            texto,
        )
    }
    l7713 = "federal/br-federal-lei-1988-12-22-7713.md"
    l9250 = "federal/br-federal-lei-1995-12-26-9250.md"
    l9532 = "federal/br-federal-lei-1997-12-10-9532.md"
    l11482 = "federal/br-federal-lei-2007-05-31-11482.md"
    esperados: dict[str, tuple[str, tuple[str, ...]]] = {
        "fonteLei7713Art3": (l7713, ("Art. 3º", "rendimento bruto")),
        "fonteLei7713Art6": (l7713, ("Art. 6º", "isentos do imposto de renda")),
        "fonteLei7713Art8": (l7713, ("Art. 8º", "outra pessoa física")),
        "fonteLei7713Art12A": (l7713, ("Art. 12-A.", "rendimentos recebidos acumuladamente")),
        "fonteLei9250Art3A": (
            l9250,
            ("Art. 3º-A.", "5.000,00", "312,89", "7.350,00", "978,62", "0,133145", "§ 1º", "§ 2º"),
        ),
        "fonteLei9250Art4Par2": (l9250, ("§ 2º", "desconto simplificado mensal", "25%")),
        "fonteLei9250Art8Caput": (l9250, ("Art. 8º", "base de cálculo", "rendimentos percebidos")),
        "fonteLei9250Art8IIa": (l9250, ("médicos, dentistas, psicólogos",)),
        "fonteLei9250Art8Par2IV": (l9250, ("IV -", "despesas ressarcidas")),
        "fonteLei9250Art8IIb10": (l9250, ("despesas com instrução", "R$ 3.561,50")),
        "fonteLei9250Art8IIc9": (l9250, ("por dependente", "R$ 2.275,08")),
        "fonteLei9250Art8IId": (l9250, ("Previdência Social",)),
        "fonteLei9250Art8IIe": (l9250, ("entidades de previdência privada",)),
        "fonteLei9250Art8IIf": (l9250, ("pensão alimentícia", "decisão judicial", "escritura pública")),
        "fonteLei9250Art8IIg": (l9250, ("Livro Caixa",)),
        "fonteLei9250Art10": (l9250, ("Art. 10.", "20%", "R$ 16.754,34", "R$ 17.640,00")),
        "fonteLei9250Art11A": (
            l9250,
            ("Art. 11-A.", "60.000,00", "2.694,15", "88.200,00", "8.429,73", "0,095575", "§ 1º", "§ 2º"),
        ),
        "fonteLei9532Art11": (l9532, ("Art. 11.", "12% (doze por cento)")),
        "fonteLei11482Art1XI": (
            l11482,
            ("XI –", "2.259,20", "169,44", "381,44", "662,77", "896,00"),
        ),
        "fonteLei11482Art1XII": (
            l11482,
            ("XII –", "2.428,80", "182,16", "394,16", "675,49", "908,73"),
        ),
        "fonteLei11482Art1PU": (l11482, ("Parágrafo único.", "soma das tabelas progressivas mensais")),
    }
    if set(fontes) != set(esperados):
        raise SystemExit(
            f"Irpf.lean: conjunto de fontes ({sorted(fontes)}) difere das âncoras ({sorted(esperados)})"
        )
    for nome, (rel_esperado, trechos) in esperados.items():
        rel, rotulo, ini, fim = fontes[nome]
        if rel != rel_esperado:
            raise SystemExit(f"Irpf.lean: {nome} aponta para {rel}, esperado {rel_esperado}")
        span = trecho_span(rel, ini, fim)
        for trecho in trechos:
            if trecho not in span:
                raise SystemExit(f"Irpf.lean: {nome} ({rotulo}) espera {trecho!r} em {rel}:{ini}-{fim}")
    return len(esperados)


def checar_reforma_definitiva() -> int:
    texto = (LEAN_DIR / "ReformaTributariaDefinitiva.lean").read_text(encoding="utf-8")
    fontes = {
        m.group(1): (m.group(2), m.group(3), int(m.group(4)), int(m.group(5)))
        for m in re.finditer(
            r'def\s+(fonte\w+)\s*:\s*Fonte\s*:=\s*\n\s*⟨"(federal/[^"]+)",\s*"([^"]+)",\s*(\d+),\s*(\d+)⟩',
            texto,
        )
    }
    rsf61 = "federal/br-federal-resolucao-senado-federal-2026-12-10-61.md"
    esperados: dict[str, tuple[str, tuple[str, ...]]] = {
        "fonteRSF61Art1": (rsf61, ("Art. 1º", "10,5%", "2027")),
        "fonteRSF61Art2": (rsf61, ("Art. 2º", "39,7%", "2027", "art. 472")),
        "fonteRSF61Art3": (rsf61, ("Art. 3º", "entra em vigor na data de sua publicação")),
        "fonteEC132ADCT130Par3V": (EC132, ("Receita-Base Total", "em 2029", "em 2033")),
        "fonteEC132ADCT131Par1": (EC132, ("80%", "90%", "1/45")),
        "fonteLC214Art14": (LC214, ("Art. 14", "alíquotas da CBS e do IBS", "§ 3º", "alíquota de referência")),
        "fonteLC214Art15": (LC214, ("Art. 15", "Estado de destino", "Município de destino")),
        "fonteLC214Art18": (LC214, ("Art. 18", "resolução do Senado Federal", "2027 a 2035", "2029 a 2035", "após 2035")),
        "fonteLC214Art366": (LC214, ("Art. 366", "2034 e 2035", "2033")),
        "fonteLC214Art367IncV": (LC214, ("Receita-Base Total", "2029", "2033")),
        "fonteLC214Art472": (LC214, ("Art. 472", "administração pública direta", "redutor")),
        "fonteLC214Art473": (LC214, ("Art. 473", "ente federativo contratante", "redução a zero")),
        "fonteLC227Art51IncII": (LC227, ("2%", "1%", "0,67%", "0,5%")),
        "fonteLC227Art109": (LC227, ("Art. 109", "80%", "90%", "1/45")),
        "fonteLC227Art110": (LC227, ("Art. 110", "5%")),
        "fonteLC227Art174Art233": (LC227, ("Art. 233", "11,00%", "11,15%", "11,30%", "11,50%", "12,50%")),
    }
    if set(fontes) != set(esperados):
        raise SystemExit(
            f"ReformaTributariaDefinitiva.lean: conjunto de fontes ({sorted(fontes)}) difere das âncoras ({sorted(esperados)})"
        )
    for nome, (rel_esperado, trechos) in esperados.items():
        rel, rotulo, ini, fim = fontes[nome]
        if rel != rel_esperado:
            raise SystemExit(f"ReformaTributariaDefinitiva.lean: {nome} aponta para {rel}, esperado {rel_esperado}")
        span = trecho_span(rel, ini, fim)
        for trecho in trechos:
            if trecho not in span:
                raise SystemExit(
                    f"ReformaTributariaDefinitiva.lean: {nome} ({rotulo}) espera {trecho!r} em {rel}:{ini}-{fim}"
                )
    return len(esperados)


def main() -> None:
    fontes = checar_fontes_em_modulos()
    valores = checar_valores_art182()
    ancoras = checar_constantes_lc123_lc238()
    reforma = checar_reforma_tributaria()
    lindb = checar_lindb()
    cenarios = checar_cenarios_reforma()
    esferas = checar_esferas()
    prio_fontes, prio_excecoes = checar_prioridade()
    prazos = checar_prazos()
    prazos_codigos = checar_prazos_codigos()
    irpf = checar_irpf()
    reforma_def = checar_reforma_definitiva()
    print(
        f"ponte texto -> Lean ok: {fontes} fontes, {valores} valores art. 182, {ancoras} âncoras LC 123/LC 238, "
        f"{reforma} âncoras da reforma tributária, {lindb} âncoras LINDB/LC 95, "
        f"{cenarios} âncoras de cenários da reforma, {esferas} âncoras CF/88 esferas, "
        f"{prio_fontes} âncoras / {prio_excecoes} ExcecaoDe de prioridade, "
        f"{prazos} âncoras CPC/2015 de prazos, "
        f"{prazos_codigos} âncoras de PrazosCodigos, "
        f"{irpf} âncoras de Irpf e "
        f"{reforma_def} âncoras de ReformaTributariaDefinitiva conferidos contra o acervo"
    )


if __name__ == "__main__":
    main()
