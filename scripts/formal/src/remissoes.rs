//! Remissões internas e externas (`interna-*`, `externa-inexistente`).
//!
//! O scanner distingue alvo inexistente, revogado, vetado, deslocado e com
//! marcador integral de inconstitucionalidade. O alvo deslocado conserva a
//! designação subordinada em outra parte do mesmo artigo. Homônimos em
//! outros segmentos, redações antigas, saltos na sequência e itens sem
//! rótulo reduzem a confiança. Remissões externas buscam atos federais do
//! acervo e exigem indicação federal explícita quando a origem é estadual
//! ou municipal. Uma edição sem consolidação pode anteceder a remissão e
//! limita a confiança a média. Listas ambíguas de subdispositivos exigem
//! contexto adicional.

use crate::estrutura::{chave, romano, sem_milhar, Norma, ORD};
pub use crate::nucleo::data_valida;
use crate::nucleo::{ANO_MAX, ANO_MIN};
use regex::{Captures, Regex};
use std::ops::Range;
use std::sync::LazyLock;

const ASPA: &str = r#"["“”'‘’]?"#;
const TIPOS: &str = r"(?i:Lei\s+Complementar|Lei\s+Delegada|Decret[or]{1,2}\s*[-–]\s*Lei|Decreto\s+Lei|Lei|Decreto\s+Legislativo|Decreto|Medida\s+Provis[óo]ria|MP|Emenda\s+Constitucional|EC)";
const CONSTITUICAO: &str = r"(?i:Constitui[çc][ãa]o)";
const MARCA_NUMERO: &str = r"(?i:(?:n[úu]mero\b|n(?:\s*[º°o.]){0,2}))\s*";
const NUMERO_NORMA: &str = r"\d+(?:\.\d{3})*(?:[-–](?:\d{1,2}|[A-Za-z]))?\b";
const SEPARADOR_LISTA: &str = r"\s*(?:,|(?i:e)\b)\s*";
const ROMANO_COM_SUFIXO: &str = r"[IVXLCDM]+(?:[-–][A-Z])?";
const SELF: &str = r"(?i:d[eê]st[ae]\s+(?:Lei(?:\s+(?:Complementar|Delegada))?|Medida\s+Provis[óo]ria|Decreto(?:-Lei|\s+Legislativo)?|C[óo]digo|Constitui[çc][ãa]o|Estatuto|Consolida[çc][ãa]o|Resolu[çc][ãa]o|Portaria|Instru[çc][ãa]o\s+Normativa|Emenda(?:\s+Constitucional)?))\b";
const ANEXO: &str = r"(?i:d[eê]st[ae]\s+(?:Regulamento|Anexo|Ato(?:\s+das\s+Disposi[çc][õo]es\s+Constitucionais\s+Transit[óo]rias)?))\b";

fn data_re() -> String {
    format!(
        r"(?i:(?P<virgula>,|\s+[-–—])?\s*de\s+(?P<dd>\d{{1,2}})(?-i:{ORD})\s+(?:(?P<de>de)\s+)?(?P<mm>\p{{L}}+)\s+de\s+(?P<aa>\d{{4}})\b|,?\s*de\s+(?P<a2>\d{{4}})\b|/(?P<a3>\d{{4}}|\d{{2}})\b)"
    )
}

fn alvo_re() -> String {
    format!(
        r"(?:,?\s*(?P<self>{SELF})|,?\s*(?P<anexo>{ANEXO})|,?\s*(?i:d[oa])\s+(?:(?P<xt>{TIPOS})(?P<fed>\s+(?i:federal))?\s+{MARCA_NUMERO}(?P<xn>{NUMERO_NORMA}){}?|(?P<cf>{CONSTITUICAO})(?P<cf_fed>\s+(?i:federal))?\b(?:\s+(?i:de)\s+(?P<cf_ano>\d{{4}})\b)?))",
        data_re()
    )
}

fn ali_inc() -> String {
    let lista = lista_incisos();
    format!(
        r"(?:(?i:al[íi]nea)\s+{ASPA}(?P<ali>[a-z]){ASPA}\s+d[oa]\s+)?(?:(?:(?i:inciso)\s+(?P<inc>{ROMANO_COM_SUFIXO})|{lista})\s+d[oa]s?\s+)?"
    )
}

fn lista_incisos() -> String {
    format!(
        r"(?i:incisos)\s+(?P<incs>{ROMANO_COM_SUFIXO}(?:{SEPARADOR_LISTA}{ROMANO_COM_SUFIXO})+)"
    )
}

fn parte() -> String {
    let par = format!(r"\d+{ORD}(?:[-–][A-Z]{{1,2}}\b)?");
    format!(
        r"(?:caput|§\s*(?P<par>{par})|(?:§§\s*|(?i:par[áa]grafos)\s+)(?P<pars>{par}(?:{SEPARADOR_LISTA}{par})+)|(?P<paru>(?i:(?:par[áa]grafo\s+|§\s*)[úu]nico)))(?:,\s*(?i:inciso)\s+(?P<inc_pos>{ROMANO_COM_SUFIXO}),?)?"
    )
}

static RE_ABS: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(&format!(
        r"{}(?:{}\s+d[oa]\s+)?\b(?i:art(?:igo|\.))\s*(?P<art>\d{{1,3}}(?:\.\d{{3}})+|\d+){ORD}(?:[-–](?P<arts>[A-Z]{{1,2}})\b)?{}",
        ali_inc(),
        parte(),
        alvo_re()
    ))
});
static RE_POS: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(&format!(
        r"\b(?i:art(?:igo|\.))\s*(?P<art>\d{{1,3}}(?:\.\d{{3}})+|\d+){ORD}(?:[-–](?P<arts>[A-Z]{{1,2}})\b)?\s*,\s*(?:{}|(?i:inciso)\s+(?P<inc>{ROMANO_COM_SUFIXO})){}?",
        parte(),
        alvo_re()
    ))
});
static RE_ARTS: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(&format!(
        r"\b(?i:arts\.)\s*(?P<lista>(?:(?:\d{{1,3}}(?:\.\d{{3}})+|\d+){ORD}(?:-[A-Z]{{1,2}})?\s*(?:,|e|a|até)\s*)+(?:\d{{1,3}}(?:\.\d{{3}})+|\d+){ORD}(?:-[A-Z]{{1,2}})?){}",
        alvo_re()
    ))
});
static RE_REL: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(&format!(
        r"{}{}\s+(?i:d[eê]ste\s+artigo)\b",
        ali_inc(),
        parte()
    ))
});
static RE_INC_REL: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(&format!(
        r"\b{}\s+(?i:d[eê]ste\s+artigo)\b",
        lista_incisos()
    ))
});
static RE_RUBRICA_ORCAMENTARIA: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(
        r"^(?:ANULAÇÃO|SUPLEMENTAÇÃO|CANCELAMENTO)\b.*\bDOTAÇ(?:ÃO|ÕES) ORÇAMENTÁRIA",
    )
});
static RE_CIT: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(&format!(
        r"\b(?P<xt>{TIPOS})(?P<fed>\s+(?i:federal))?\s+{MARCA_NUMERO}(?P<xn>{NUMERO_NORMA}){}",
        data_re()
    ))
});
static RE_DATA: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(&format!(
        r"\b(\d{{1,2}}){ORD}\s+de\s+(\p{{L}}+)\s+de\s+(\d{{4}})\b"
    ))
});
static RE_ANO_DE_NORMA: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"(?i)\bde\s+\d{4}\s*,\s*$"));

/// O parêntese em que a remissão aparece já cita outra norma (numerada ou
/// nomeada com ano) antes dela: é parêntese de proveniência de compilação,
/// padrão "(Lei nº X, de 1991, art. 12; e Regulamento Y, de 1999, art. 9º)".
/// A remissão ali remete à norma citada — numerada ou não — e nunca à norma
/// em edição. Como o parser de estrutura remove a sintaxe dos links markdown
/// antes da extração, o sinal é o próprio texto do parêntese.
fn em_parentese_de_citacao_externa(s: &str, pos: usize) -> bool {
    let antes = &s[..pos.min(s.len())];
    let Some(abertura) = antes.rfind('(') else {
        return false;
    };
    if antes.rfind(')').is_some_and(|f| f > abertura) {
        return false;
    }
    let dentro = &antes[abertura + 1..];
    RE_CIT.is_match(dentro) || RE_ANO_DE_NORMA.is_match(dentro)
}
static RE_DATA_NUMERICA: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"\b([0-9]{1,2})([./])([0-9]{1,2})([./])([0-9]{4})\b"));
static RE_DIA_MES: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(&format!(
        r"(?i)\b([0-9]{{1,2}}{ORD}|vinte\s+e\s+nove|trinta(?:\s+e\s+um)?)\s+(?:do\s+m[eê]s\s+)?de\s+(janeiro|fevereiro|mar[çc]o|abril|maio|junho|julho|ag[ôo]sto|setembro|outubro|novembro|dezembro)\b"
    ))
});
static RE_ANO_DATA: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(concat!(
        r"(?i)^\s+(?:de\s+)?([0-9]{4}|(?:mil|dois\s+mil)(?:\s+(?:e\s+)?(?:",
        r"novecentos|oitocentos|setecentos|seiscentos|quinhentos|quatrocentos|trezentos|duzentos|cento|cem|",
        r"noventa|oitenta|setenta|sessenta|cinquenta|cinqüenta|quarenta|trinta|vinte|",
        r"dezenove|dezoito|dezessete|dezesseis|quinze|quatorze|catorze|treze|doze|onze|dez|",
        r"nove|oito|sete|seis|cinco|quatro|tr[eê]s|dois|um))*)\b"
    ))
});
static RE_NUMERO_TRUNCADO: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"^(?:[.,]\s*\d|[-–]\w|\s+\d{3}\b)"));
static RE_ESFERA_LOCAL: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(concat!(
        r"(?i)^,?\s*(?:(?:decretad[ao] e )?promulgad[ao] pela assembl[ée]ia legislativa\s+|",
        r"d[oa] gov[êe]rno\s+|amb[oa]s\s+)?d[aeo]\s+(?:estado|munic[íi]pio|municipalidade|distrito\s+federal)\b"
    ))
});
static RE_CONSTITUICAO_LOCAL: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"(?i)^\s+(?:estadual\b|d[eo]\s+estado\b)"));
static RE_ITEM_ENUMERADO: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(r"(?i)^\s*(?:[ivxlcdm]+|\d+|[a-z])(?:\s*[-–—]|[.)])\s+")
});
static RE_INICIO_ESTRUTURAL: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"(?i)^\s*(?:art(?:igo)?\s*\.?|§|par[áa]grafo)"));
static RE_REVOGACAO: LazyLock<Regex> = LazyLock::new(|| crate::compilar_regex(r"(?i)revog"));
static RE_REDACAO_HISTORICA: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"(?i)^reda[çc][ãa]o\s+(?:original|anterior)\s*:"));
static RE_REDACAO_POSTERIOR: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(
        r"(?i)\(\s*(?:reda[çc][ãa]o dada|inclu[íi]d[oa]|acrescentad[oa]|inserid[oa])\s+pel[oa]\b",
    )
});
/// Linha isolada que abre o bloco de errata ("ONDE SE LÊ:"); todo o texto da
/// errata é citação do que foi publicado — o errado no bloco original e o
/// correto no bloco retificado — e nunca texto vivo da norma.
static RE_ONDE_SE_LE: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"(?i)^\s*onde\s+se\s+l[êe]\s*[:\-–.]?\s*$"));

#[derive(Debug)]
pub struct DataImpossivel {
    pub linha: usize,
    pub trecho: String,
    pub confianca: &'static str,
}

static RE_ITEM: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(&format!(
        r"(\d{{1,3}}(?:\.\d{{3}})+|\d+){ORD}(?:[-–]([A-Z]{{1,2}}))?"
    ))
});
static RE_ITEM_INC: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"([IVXLCDM]+)(?:[-–]([A-Z]))?"));

#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug)]
pub enum Escopo {
    Proprio,
    Anexo,
    Externo,
    Relativo,
}

impl Escopo {
    pub const fn nome(self) -> &'static str {
        match self {
            Self::Proprio => "self",
            Self::Anexo => "anexo",
            Self::Externo => "ext",
            Self::Relativo => "rel",
        }
    }
}

#[derive(Clone, Debug, Default)]
pub struct Externa {
    pub federal: bool,
    pub tipo: String,
    pub numero: String,
    pub ano: Option<AnoCitado>,
    pub data: Option<String>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub enum AnoCitado {
    Completo(u32),
    Abreviado(u32),
}

#[expect(
    clippy::struct_excessive_bools,
    reason = "marcas independentes de cada remissão, lidas uma a uma pelas checagens; não são estados exclusivos"
)]
#[derive(Clone, Debug)]
pub struct Remissao {
    pub linha: usize,
    pub trecho: String,
    pub origem: Option<String>,
    pub alvo: String,
    pub escopo: Escopo,
    pub ext: Option<Externa>,
    pub qualificador: Option<String>,
    pub riscada: bool,
    pub redacao_anterior: bool,
    pub redacao_posterior: bool,
    pub composta: bool,
    pub faixa: bool,
    pub transicao_historica: bool,
    pub em_revogacao: bool,
}

#[expect(
    clippy::struct_excessive_bools,
    reason = "marcas independentes de cada citação, lidas uma a uma pelas checagens; não são estados exclusivos"
)]
#[derive(Debug)]
pub struct Citacao {
    pub linha: usize,
    pub trecho: String,
    pub ext: Externa,
    pub data_calendario_invalida: Option<String>,
    pub no_cabecalho: bool,
    pub no_inicio_da_linha: bool,
    pub ano_no_numero: bool,
    pub data_sem_virgula: bool,
    pub data_sem_de: bool,
    pub esfera_local: bool,
}

impl Citacao {
    pub fn data_para_comparar(&self) -> Option<&str> {
        self.ext
            .data
            .as_deref()
            .or(self.data_calendario_invalida.as_deref())
    }
}

pub fn tipo_slug(t: &str) -> String {
    let t = t
        .replace('–', "-")
        .split_whitespace()
        .collect::<Vec<_>>()
        .join(" ")
        .to_lowercase();
    let t = if t.starts_with("decret") && t.ends_with("lei") {
        "decreto-lei".to_string()
    } else {
        t
    };
    match t.as_str() {
        "lei complementar" => "lei-complementar",
        "lei delegada" => "lei-delegada",
        "decreto legislativo" => "decreto-legislativo",
        "medida provisória" | "medida provisoria" | "mp" => "medida-provisoria",
        "emenda constitucional" | "ec" => "emenda-constitucional",
        "constituição" | "constituicao" => "constituicao",
        other => return other.to_string(),
    }
    .to_string()
}

fn mes(s: &str) -> Option<u32> {
    let s = s.to_lowercase();
    let v = [
        "janeiro",
        "fevereiro",
        "março",
        "abril",
        "maio",
        "junho",
        "julho",
        "agosto",
        "setembro",
        "outubro",
        "novembro",
        "dezembro",
    ];
    let nome = match s.as_str() {
        "agôsto" => "agosto",
        "marco" => "março",
        _ => &s,
    };
    v.iter()
        .zip(1..)
        .find_map(|(m, n)| (*m == nome).then_some(n))
}

pub fn normalizar_numero(s: &str) -> String {
    s.replace('.', "").replace('–', "-").to_ascii_lowercase()
}

fn numero_truncado(c: &Captures, linha: &str) -> bool {
    c.name("xn")
        .is_some_and(|m| RE_NUMERO_TRUNCADO.is_match(&linha[m.end()..]))
}

fn ano_citado(a: &str) -> Option<AnoCitado> {
    let v: u32 = a.parse().ok()?;
    match a.len() {
        4 => Some(AnoCitado::Completo(v)),
        2 => Some(AnoCitado::Abreviado(v)),
        _ => None,
    }
}

fn prefixo_de_numero(s: &str, start: usize) -> bool {
    let pre = s[..start].trim_end();
    let Some(last) = pre.chars().next_back() else {
        return false;
    };
    if last.is_ascii_digit() || matches!(last, '-' | '–' | '—' | '/' | '.') {
        return true;
    }
    let l = pre.to_lowercase();
    l.ends_with("nº")
        || l.ends_with("n°")
        || l.ends_with("n.")
        || l.ends_with("n.º")
        || l.ends_with("n.°")
        || matches!(l.split_whitespace().next_back(), Some("número" | "numero"))
}

fn data_impossivel_com_ano(ano: u32, mes: u32, dia: u32) -> bool {
    (ANO_MIN..ANO_MAX).contains(&i64::from(ano)) && !data_valida(ano, mes, dia)
}

fn data_numerica_invalida(s: &str, c: &Captures<'_>) -> Option<Range<usize>> {
    let trecho = c.get(0)?;
    let antes = s[..trecho.start()].chars().next_back();
    let depois = &s[trecho.end()..];
    if c[2] != c[4]
        || antes.is_some_and(|ch| matches!(ch, '/' | '.'))
        || depois.starts_with('/')
        || depois
            .strip_prefix('.')
            .is_some_and(|cauda| cauda.starts_with(|ch: char| ch.is_ascii_digit()))
    {
        return None;
    }
    let (dia, mes, ano) = (c[1].parse().ok()?, c[3].parse().ok()?, c[5].parse().ok()?);
    // Mês e dia com cara de data. Códigos numéricos e números de processo
    // também usam esses separadores.
    ((1..=31).contains(&dia) && (1..=12).contains(&mes) && data_impossivel_com_ano(ano, mes, dia))
        .then_some(trecho.range())
}

fn data_textual_invalida(s: &str, c: &Captures<'_>) -> Option<Range<usize>> {
    let trecho = c.get(0)?;
    let dia = c[1]
        .trim_end_matches(['º', '°', 'ª', 'o', 'O', '.'])
        .trim_end();
    let dia = dia
        .parse()
        .ok()
        .or_else(|| u32::try_from(crate::extenso::ler_cardinal(dia)?).ok())?;
    let mes = mes(&c[2])?;
    if (1..=28).contains(&dia) || prefixo_de_numero(s, trecho.start()) {
        return None;
    }
    let resto = &s[trecho.end()..];
    let (ano, fim) = if let Some(ano) = RE_ANO_DATA.captures(resto) {
        let valor = ano[1]
            .parse()
            .ok()
            .or_else(|| u32::try_from(crate::extenso::ler_cardinal(&ano[1])?).ok())?;
        (valor, trecho.end() + ano.get(0)?.end())
    } else {
        // Sem ano, um número acima de 31 também pode integrar um nome,
        // como "Esporte Clube 39 de Junho".
        if dia > 31
            && !s[..trecho.start()]
                .split_whitespace()
                .next_back()
                .is_some_and(|palavra| {
                    matches!(
                        palavra.to_lowercase().as_str(),
                        "até" | "dia" | "de" | "a" | "em" | "aos"
                    )
                })
        {
            return None;
        }
        // Sem ano, use um ano bissexto para testar o maior mês possível.
        (2000, trecho.end())
    };
    let faixa = trecho.start()..fim;
    (data_impossivel_com_ano(ano, mes, dia) && !RE_DATA.is_match(&s[faixa.clone()]))
        .then_some(faixa)
}

fn datas_invalidas(s: &str, linha: usize) -> impl Iterator<Item = DataImpossivel> + '_ {
    let legadas = RE_DATA.captures_iter(s).filter_map(move |c| {
        let (dia, mes, ano) = (c[1].parse().ok()?, mes(&c[2])?, c[3].parse().ok()?);
        let trecho = c.get(0)?;
        (data_impossivel_com_ano(ano, mes, dia) && !prefixo_de_numero(s, trecho.start()))
            .then_some(trecho.as_str())
    });
    let numericas = RE_DATA_NUMERICA
        .captures_iter(s)
        .filter_map(move |c| data_numerica_invalida(s, &c));
    let textuais = RE_DIA_MES
        .captures_iter(s)
        .filter_map(move |c| data_textual_invalida(s, &c));
    let legado = legadas.map(|trecho| (trecho, "alta"));
    let variantes = numericas.chain(textuais).map(move |faixa| {
        let confianca = if crate::anotacoes::em_nota_editorial(s, faixa.start, faixa.end) {
            "media"
        } else {
            "alta"
        };
        (&s[faixa], confianca)
    });
    legado
        .chain(variantes)
        .map(move |(trecho, confianca)| DataImpossivel {
            linha,
            trecho: trecho.to_owned(),
            confianca,
        })
}

fn data_completa(c: &Captures) -> Option<(u32, u32, u32)> {
    let a = c.name("aa")?.as_str().parse().ok()?;
    let m = mes(c.name("mm")?.as_str())?;
    let d = c.name("dd")?.as_str().parse().ok()?;
    Some((a, m, d))
}

fn externa(c: &Captures) -> Externa {
    let g = |k: &str| c.name(k).map(|m| m.as_str());
    let (mut ano, mut data) = (None, None);
    if let Some(a) = g("aa") {
        let a: u32 = a.parse().unwrap_or(0);
        ano = Some(AnoCitado::Completo(a));
        if let Some((a, m, d)) = data_completa(c) {
            if data_valida(a, m, d) {
                data = Some(format!("{a:04}-{m:02}-{d:02}"));
            }
        }
    } else if let Some(a) = g("a2") {
        ano = ano_citado(a);
    } else if let Some(a) = g("a3") {
        ano = ano_citado(a);
    } else if let Some(a) = g("cf_ano") {
        ano = ano_citado(a);
    }
    let tipo = tipo_slug(g("xt").or_else(|| g("cf")).unwrap_or(""));
    let mut numero = normalizar_numero(g("xn").unwrap_or(""));
    if tipo != "medida-provisoria" {
        if let Some((base, suf)) = numero.rsplit_once('-') {
            if let Some(abreviado @ AnoCitado::Abreviado(_)) = ano_citado(suf) {
                ano = ano.or(Some(abreviado));
                numero = base.to_string();
            }
        }
    }
    Externa {
        federal: g("fed").is_some() || g("cf_fed").is_some() || g("cf_ano") == Some("1988"),
        tipo,
        numero,
        ano,
        data,
    }
}

/// Se uma remissão sem norma nem artigo explícitos (`inciso II do § 1º`)
/// pode ser lida como interna ao próprio dispositivo.
#[derive(Clone, Copy, PartialEq, Eq)]
enum Implicito {
    Permitido,
    Proibido,
}

fn alvo(c: &Captures, linha: &str, implicito: Implicito) -> Option<(Escopo, Option<Externa>)> {
    let resto = &linha[c.get(0)?.end()..];
    if c.name("cf").is_some() && RE_CONSTITUICAO_LOCAL.is_match(resto) {
        return None;
    }
    Some(if c.name("self").is_some() {
        (Escopo::Proprio, None)
    } else if c.name("anexo").is_some() {
        (Escopo::Anexo, None)
    } else if c.name("xt").is_some() || c.name("cf").is_some() {
        (Escopo::Externo, Some(externa(c)))
    } else if implicito == Implicito::Permitido
        && c.name("par").is_some()
        && c.name("inc_pos").is_some()
        && (resto.trim().is_empty() || resto.trim_start().starts_with(['.', ';', ')', ':']))
    {
        (Escopo::Proprio, None)
    } else {
        return None;
    })
}

/// Norma citada antes do artigo no mesmo parêntese, como nos parênteses de
/// proveniência das compilações ("(Lei nº 8.212, de 1991, art. 12, ...)").
/// Vale a última norma nomeada dentro do parêntese desde que entre ela e o
/// artigo só haja separadores — um segundo artigo ou outro texto no meio
/// quebra a ligação.
fn norma_antes_do_artigo(prefixo: &str) -> Option<Externa> {
    let (_, dentro) = prefixo.rsplit_once('(')?;
    // O "(" só vale se ainda estiver aberto na posição da remissão: um ")"
    // depois dele fecha o parêntese antes do artigo.
    if dentro.contains(')') {
        return None;
    }
    let mut ultimo: Option<(usize, Externa)> = None;
    for c in RE_CIT.captures_iter(dentro) {
        let m = c.get(0)?;
        ultimo = Some((m.end(), externa(&c)));
    }
    let (fim, ext) = ultimo?;
    let gap = dentro[fim..].trim_matches(|ch| ch == ',' || ch == ';' || ch == ' ');
    (gap.is_empty() || gap == "e" || gap == "E").then_some(ext)
}

fn sub_caminhos(c: &Captures) -> Option<Vec<String>> {
    let g = |k: &str| c.name(k).map(|m| m.as_str());
    let pars = g("pars").or_else(|| g("par")).map_or_else(
        || {
            if g("paru").is_some() {
                vec!["/par:unico".into()]
            } else {
                vec![String::new()]
            }
        },
        |ps| {
            RE_ITEM
                .captures_iter(ps)
                .map(|m| {
                    format!(
                        "/par:{}",
                        chave(sem_milhar(&m[1]), m.get(2).map(|x| x.as_str()))
                    )
                })
                .collect::<Vec<_>>()
        },
    );
    let incs = if let Some(is) = g("incs").or_else(|| g("inc")).or_else(|| g("inc_pos")) {
        RE_ITEM_INC
            .captures_iter(is)
            .map(|m| {
                Some(format!(
                    "/inc:{}",
                    chave(romano(&m[1])?, m.get(2).map(|x| x.as_str()))
                ))
            })
            .collect::<Option<Vec<_>>>()?
    } else {
        vec![String::new()]
    };
    if pars.len() > 1 && incs.len() > 1 {
        return None;
    }
    let ali = g("ali")
        .map(|a| format!("/ali:{}", a.to_lowercase()))
        .unwrap_or_default();
    let mut caminhos = Vec::new();
    for p in &pars {
        for i in &incs {
            caminhos.push(format!("{p}{i}{ali}"));
        }
    }
    Some(caminhos)
}

fn contexto_revogacao(n: &Norma, i: usize, s: &str) -> bool {
    if RE_REVOGACAO.is_match(s) {
        return true;
    }
    if !RE_ITEM_ENUMERADO.is_match(s) {
        return false;
    }
    for j in (1..i).rev().take(200) {
        let t = n.corpo[j - 1].trim();
        if t.is_empty() {
            continue;
        }
        if RE_INICIO_ESTRUTURAL.is_match(t) {
            return RE_REVOGACAO.is_match(t);
        }
        if RE_REVOGACAO.is_match(t) && t.ends_with(':') {
            return true;
        }
    }
    false
}

fn alternativa_normativa_transitoria(s: &str) -> bool {
    let lower = s.to_lowercase();
    if !(lower.contains("licit") || lower.contains("contrat") || lower.contains("edital")) {
        return false;
    }
    if !(lower.contains(" ou ") || lower.contains("optar") || lower.contains("escolh")) {
        return false;
    }
    let mut normas = Vec::new();
    for c in RE_CIT.captures_iter(s) {
        let e = externa(&c);
        let id = (e.tipo, e.numero);
        if !id.1.is_empty() && !normas.contains(&id) {
            normas.push(id);
        }
    }
    normas.len() > 1
}

fn contexto_transicao_regime(n: &Norma, i: usize, s: &str) -> bool {
    if alternativa_normativa_transitoria(s) {
        return true;
    }
    let mut partes = vec![s.trim().to_lowercase()];
    let mut lidas = 0usize;
    for j in (1..i).rev() {
        let t = n.corpo[j - 1].trim();
        if t.is_empty() {
            continue;
        }
        let lower = t.to_lowercase();
        partes.push(lower.clone());
        lidas += 1;
        if lower.starts_with("art.") || lower.starts_with("artigo") || lidas >= 10 {
            break;
        }
    }
    let contexto = partes.join(" ");
    [
        "regime de transição",
        "regime de transicao",
        "regime transitório",
        "regime transitorio",
        "regra de transição",
        "regra de transicao",
        "regras de transição",
        "regras de transicao",
        "disposições transitórias",
        "disposições transitorias",
        "contratos celebrados",
        "contrato celebrado",
        "contratos em execução",
        "contratos em execucao",
        "contratos em curso",
        "contratos vigentes",
        "instrumento tenha sido assinado antes",
        "assinado antes da entrada em vigor",
        "continuarão regidos",
        "continuarao regidos",
        "continuarão a ser regidos",
        "continuam regidos",
        "continuará a ser regido",
        "continuará regido",
        "continua regido",
        "permanecem regidos",
        "permanecerão regidos",
        "permanece regido",
        "será regido pelas regras",
        "serao regidos pelas regras",
        "serão regidos pelas regras",
        "na vigência da lei",
        "na vigencia da lei",
        "na vigência da legislação",
        "na vigencia da legislacao",
        "sob a lei",
        "sob o regime",
        "legislação revogada",
        "legislacao revogada",
        "leis revogadas",
        "lei revogada",
        "regime anterior",
        "legislação anterior",
        "legislacao anterior",
        "até o decurso do prazo",
        "ate o decurso do prazo",
        "optar por licitar",
        "aplicação combinada",
        "aplicacao combinada",
    ]
    .iter()
    .any(|x| contexto.contains(x))
}

#[expect(
    clippy::too_many_lines,
    reason = "laço único sobre as linhas que compartilham o mesmo contexto para extrair remissões e citações"
)]
pub fn extrair(n: &Norma) -> (Vec<Remissao>, Vec<Citacao>, Vec<DataImpossivel>) {
    let mut por_linha: Vec<Option<&str>> = vec![None; n.corpo.len() + 2];
    let mut disp: Vec<_> = n.dispositivos.iter().collect();
    disp.sort_by_key(|d| d.linha);
    let (mut atual, mut idx) = (None, 0);
    for (i, slot) in por_linha
        .iter_mut()
        .enumerate()
        .take(n.corpo.len() + 1)
        .skip(1)
    {
        while idx < disp.len() && disp[idx].linha == i {
            atual = Some(disp[idx].caminho.as_str());
            idx += 1;
        }
        *slot = atual;
    }

    // A errata é matéria editorial terminal: tudo do "ONDE SE LÊ" ao fim do
    // documento é citação do texto publicado, não redação viva. Datas e
    // remissões externas ali continuam caracterizando erro efetivamente
    // publicado — a própria errata é a prova dele (ver data-impossivel:169
    // no dourado). Já a remissão INTERNA ("deste artigo", "desta Lei") não
    // tem como resolver na cauda editorial do documento: o contexto de
    // artigo que o extrator enxerga ali não é o do dispositivo retificado,
    // e o achado sai com alvo errado — falso positivo mesmo quando o texto
    // original continha de fato um erro de remissão.
    let errata = n
        .corpo
        .iter()
        .position(|s| RE_ONDE_SE_LE.is_match(s))
        .map(|p| p + 1);
    let (mut rems, mut cits, mut datas) = (Vec::new(), Vec::new(), Vec::new());
    for (i0, s) in n.corpo.iter().enumerate() {
        let i = i0 + 1;
        datas.extend(datas_invalidas(s, i));
        if s.is_empty() || n.linhas_citadas.contains(&i) {
            continue;
        }
        let lower = s.to_lowercase();
        let tem_art = lower.contains("art");
        let origem = por_linha[i];
        let riscada = n.linhas_riscadas.contains(&i);
        let redacao_anterior = RE_REDACAO_HISTORICA.is_match(s);
        let redacao_posterior = RE_REDACAO_POSTERIOR.is_match(s);
        let transicao_historica = [
            "revogad",
            "redacao anterior",
            "redação anterior",
            "ate a data",
            "até a data",
            "transicao",
            "transição",
            "celebrados sob",
        ]
        .iter()
        .any(|x| lower.contains(x))
            || contexto_transicao_regime(n, i, s);
        let em_revogacao = contexto_revogacao(n, i, s);

        if tem_art {
            // A redação citada no meio da linha remete aos dispositivos da norma
            // alterada, não ao artigo da emenda que a transcreve.
            let mascarado;
            let s = match n.citacoes_inline.get(&i) {
                Some(&(a, b)) => {
                    mascarado = format!("{}{}{}", &s[..a], " ".repeat(b - a), &s[b..]);
                    mascarado.as_str()
                }
                None => s.as_str(),
            };
            for (c, posposta) in RE_ABS
                .captures_iter(s)
                .map(|c| (c, false))
                .chain(RE_POS.captures_iter(s).map(|c| (c, true)))
            {
                if numero_truncado(&c, s) {
                    continue;
                }
                let art = chave(sem_milhar(&c["art"]), c.name("arts").map(|m| m.as_str()));
                let Some(subs) = sub_caminhos(&c) else {
                    continue;
                };
                let Some(m0) = c.get(0) else {
                    continue;
                };
                let prefixo = &s[..m0.start()];
                let externa_anteposta = posposta.then(|| norma_antes_do_artigo(prefixo)).flatten();
                let (escopo, ext) = if let Some(ext) = externa_anteposta {
                    (Escopo::Externo, Some(ext))
                } else {
                    // Sem norma externa identificável, a remissão dentro de
                    // parêntese de proveniência não é interna: ela remete à
                    // norma citada no parêntese, numerada ou não (ex.
                    // "Regulamento da Previdência Social"). Lê-la como interna
                    // fabrica alvo inexistente na norma em edição. Qualificador
                    // explícito ("desta Lei") vence a presunção.
                    if c.name("self").is_none()
                        && c.name("anexo").is_none()
                        && c.name("xt").is_none()
                        && c.name("cf").is_none()
                        && em_parentese_de_citacao_externa(s, m0.start())
                    {
                        continue;
                    }
                    let implicito = if posposta && origem.is_some() {
                        Implicito::Permitido
                    } else {
                        Implicito::Proibido
                    };
                    let Some(alvo) = alvo(&c, s, implicito) else {
                        continue;
                    };
                    alvo
                };
                if escopo == Escopo::Proprio
                    && posposta
                    && c.name("inc").is_some()
                    && n.linha_anexo.is_some_and(|anexo| i > anexo)
                    && RE_RUBRICA_ORCAMENTARIA.is_match(s)
                {
                    continue;
                }
                let qualificador = c
                    .name("self")
                    .or_else(|| c.name("anexo"))
                    .map(|m| m.as_str().to_lowercase());
                let composta = posposta || subs.len() > 1 || c.name("inc_pos").is_some();
                for sub in subs {
                    rems.push(Remissao {
                        linha: i,
                        trecho: c[0].to_string(),
                        origem: origem.map(String::from),
                        alvo: format!("art:{art}{sub}"),
                        escopo,
                        ext: ext.clone(),
                        qualificador: qualificador.clone(),
                        riscada,
                        redacao_anterior,
                        redacao_posterior,
                        composta,
                        faixa: false,
                        transicao_historica,
                        em_revogacao,
                    });
                }
            }
            for c in RE_ARTS.captures_iter(s) {
                if numero_truncado(&c, s) {
                    continue;
                }
                let lista = &c["lista"];
                let Some((escopo, ext)) = alvo(&c, s, Implicito::Proibido) else {
                    continue;
                };
                let qualificador = c
                    .name("self")
                    .or_else(|| c.name("anexo"))
                    .map(|m| m.as_str().to_lowercase());
                for (it, composta, faixa) in artigos_da_lista(lista) {
                    rems.push(Remissao {
                        linha: i,
                        trecho: c[0].to_string(),
                        origem: origem.map(String::from),
                        alvo: format!("art:{it}"),
                        escopo,
                        ext: ext.clone(),
                        qualificador: qualificador.clone(),
                        riscada,
                        redacao_anterior,
                        redacao_posterior,
                        composta,
                        faixa,
                        transicao_historica,
                        em_revogacao,
                    });
                }
            }
            if let Some(o) = origem {
                let art = o.split('/').next().unwrap_or(o);
                for c in RE_REL.captures_iter(s).chain(RE_INC_REL.captures_iter(s)) {
                    let Some(subs) = sub_caminhos(&c) else {
                        continue;
                    };
                    let composta = subs.len() > 1 || c.name("inc_pos").is_some();
                    for sub in subs.into_iter().filter(|sub| !sub.is_empty()) {
                        rems.push(Remissao {
                            linha: i,
                            trecho: c[0].to_string(),
                            origem: Some(o.to_string()),
                            alvo: format!("{art}{sub}"),
                            escopo: Escopo::Relativo,
                            ext: None,
                            qualificador: None,
                            riscada,
                            redacao_anterior,
                            redacao_posterior,
                            composta,
                            faixa: false,
                            transicao_historica,
                            em_revogacao,
                        });
                    }
                }
            }
        }

        for c in RE_CIT.captures_iter(s) {
            let Some(m0) = c.get(0) else {
                continue;
            };
            let prefixo = s[..m0.start()].trim_end();
            let mp_orgao = c["xt"].eq_ignore_ascii_case("MP")
                && (prefixo.ends_with('/')
                    || prefixo
                        .split_whitespace()
                        .next_back()
                        .is_some_and(|p| p.eq_ignore_ascii_case("portaria")));
            if prefixo.ends_with(['-', '–', '—']) || mp_orgao || numero_truncado(&c, s) {
                continue;
            }
            let pl = prefixo.to_lowercase();
            let mut palavras = pl.split_whitespace().rev();
            if matches!(palavras.next(), Some("de" | "da" | "do"))
                && palavras.next().is_some_and(|p| {
                    matches!(
                        p.trim_start_matches(|c: char| !c.is_alphabetic()),
                        "projeto" | "anteprojeto" | "proposta" | "minuta"
                    )
                })
            {
                continue;
            }
            let no_inicio_da_linha = prefixo
                .trim_matches(|c: char| matches!(c, '#' | '>' | '.' | '…') || c.is_whitespace())
                .is_empty();
            let no_cabecalho = origem.is_none() && no_inicio_da_linha;
            let data_sem_virgula = c.name("aa").is_some() && c.name("virgula").is_none();
            let esfera_local = RE_ESFERA_LOCAL.is_match(&s[m0.end()..]);
            let data_sem_de = c.name("aa").is_some() && c.name("de").is_none();
            let ext = externa(&c);
            let ano_no_numero = ext.numero != normalizar_numero(&c["xn"]);
            let data_calendario_invalida = if ext.data.is_none() {
                data_completa(&c)
                    .filter(|&(_, _, d)| (1..=31).contains(&d))
                    .map(|(a, m, d)| format!("{a:04}-{m:02}-{d:02}"))
            } else {
                None
            };
            cits.push(Citacao {
                linha: i,
                trecho: c[0].to_string(),
                ext,
                data_calendario_invalida,
                no_cabecalho,
                no_inicio_da_linha,
                ano_no_numero,
                data_sem_virgula,
                data_sem_de,
                esfera_local,
            });
        }
    }
    if let Some(e) = errata {
        rems.retain(|r| r.linha < e || r.ext.is_some());
    }
    (rems, cits, datas)
}

fn artigos_da_lista(lista: &str) -> Vec<(String, bool, bool)> {
    let mut itens: Vec<(String, bool, bool)> = Vec::new();
    let mut anterior = None;
    for m in RE_ITEM.captures_iter(lista) {
        let Some(m0) = m.get(0) else {
            continue;
        };
        let n = sem_milhar(&m[1]);
        let faixa = m0.range();
        let sufixo = m.get(2).map(|m| m.as_str());
        let mut composta = false;
        let mut em_faixa = false;
        if let Some((p, fim, None)) = anterior {
            if sufixo.is_none() && matches!(lista[fim..faixa.start].trim(), "a" | "até") && n > p {
                em_faixa = true;
                if let Some(item) = itens.last_mut() {
                    item.2 = true;
                }
                if n - p > 50 {
                    if let Some((_, inicio_composto, _)) = itens.last_mut() {
                        *inicio_composto = true;
                    }
                    composta = true;
                } else {
                    itens.extend((p + 1..n).map(|k: u32| (k.to_string(), false, true)));
                }
            }
        }
        anterior = Some((n, faixa.end, sufixo));
        itens.push((chave(n, sufixo), composta, em_faixa));
    }
    itens
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::estrutura::parse;

    #[test]
    fn datas_invalidas_em_formatos_do_acervo() {
        let entrada = "31.04.2010, 31/04/2010, 29/2/1900, dia 31 do mês de abril; \
                       30 de fevereiro; TRINTA E UM DE JUNHO; 31 de setembro 1991; \
                       vinte e nove de fevereiro de mil novecentos e noventa e nove";
        let trechos: Vec<_> = datas_invalidas(entrada, 1).map(|d| d.trecho).collect();
        assert_eq!(
            trechos,
            [
                "31.04.2010",
                "31/04/2010",
                "29/2/1900",
                "31 do mês de abril",
                "30 de fevereiro",
                "TRINTA E UM DE JUNHO",
                "31 de setembro 1991",
                "vinte e nove de fevereiro de mil novecentos e noventa e nove",
            ]
        );
    }

    #[test]
    fn datas_legadas_preservadas_e_formatos_ambiguos_ignorados() {
        let entrada = "31 de abril de 2010; 29 de fevereiro; 29/02/2000; 31/04.2010; \
                       1.31.04.2010; 31.04.2010.10; 31/04/2010/2; \
                       vinte e nove de fevereiro de dois mil e vinte e quatro; Esporte Clube 39 de Junho";
        let trechos: Vec<_> = datas_invalidas(entrada, 1).map(|d| d.trecho).collect();
        assert_eq!(trechos, ["31 de abril de 2010"]);
    }

    #[test]
    fn data_em_nota_editorial_nova_tem_confianca_media() {
        let achados: Vec<_> =
            datas_invalidas("Art. 1º - (Revogado pelo Decreto X, de 31/9/2003.)", 3)
                .map(|d| (d.trecho, d.confianca))
                .collect();
        assert_eq!(achados, [("31/9/2003".to_owned(), "media")]);
    }

    #[test]
    fn errata_suprime_so_remissoes_internas() {
        let n = parse(concat!(
            "Art. 1º - Esta Lei dispõe sobre o procedimento de alienação.\n",
            "§ 1º - A representação indicada no artigo 2º desta Lei será instruída.\n",
            "Art. 2º - Esta Lei entra em vigor na data de sua publicação.\n",
            "\n",
            "Retificada no DOE de 27.06.2015.\n",
            "\n",
            "ONDE SE LÊ:\n",
            "...§ 1º - A representação indicada no § 9º deste artigo deverá conter pedido...\n",
            "LEIA-SE:\n",
            "...§ 1º - A representação indicada no inciso IV do artigo 99 desta Lei, em 31 de abril de 2020...\n",
            "... nos termos do artigo 5º do Decreto nº 54.370, de 1964 ...\n",
        ));
        let (rems, _, datas) = extrair(&n);
        assert_eq!(rems.len(), 2, "{rems:?}");
        assert_eq!(rems[0].trecho, "artigo 2º desta Lei");
        // A remissão externa da errata é erro efetivamente publicado e segue
        // extraída (o "54.370" que a errata do Decreto 54.730 corrige).
        assert_eq!(rems[1].ext.as_ref().unwrap().numero, "54370");
        // A data impossível da errata é erro efetivamente publicado — a
        // própria errata é a prova — e segue extraída (data-impossivel:169).
        assert_eq!(datas.len(), 1, "{datas:?}");
        assert_eq!(datas[0].trecho, "31 de abril de 2020");
    }

    #[test]
    fn lote2_numero_inteiro_e_sufixo_literal() {
        let n = parse(concat!(
            "artigo 47 da Lei nº 5. 540, de 28 de novembro de 1968\n",
            "artigo 47 da Lei nº 5 540, de 28 de novembro de 1968\n",
            "artigo 16 da Lei nº 5,189\n",
            "art. 1º do Decreto nº 19.533-A, de 1945\n",
        ));
        let (rems, cits, _) = extrair(&n);
        assert_eq!(rems.len(), 1);
        assert_eq!(rems[0].ext.as_ref().unwrap().numero, "19533-a");
        assert_eq!(cits[0].ext.numero, "19533-a");
    }

    #[test]
    fn lote2_grafia_de_mes_e_qualificadores() {
        let (_, cits, _) = extrair(&parse("Decreto-lei nº 9.605, de 19 de Agôsto de 1946"));
        assert_eq!(cits[0].ext.data.as_deref(), Some("1946-08-19"));
        assert_eq!(mes("Fevereiro"), Some(2));
        let (rems, _, _) = extrair(&parse(
            "artigo 3º desta Lei Delegada\nartigo 1º deste Decreto Legislativo",
        ));
        assert_eq!(rems[0].qualificador.as_deref(), Some("desta lei delegada"));
        assert_eq!(
            rems[1].qualificador.as_deref(),
            Some("deste decreto legislativo")
        );
        let (_, cits, _) = extrair(&parse(concat!(
            "III – na Portaria MP nº 530, de 12 de dezembro de 2002\n",
            "MP nº 2.053, de 25 de janeiro de 2001\n",
        )));
        assert_eq!(cits.len(), 1);
        assert_eq!(cits[0].ext.numero, "2053");
    }

    #[test]
    fn lote2_redacao_original_e_historica() {
        let n = parse(include_str!("../../../estaduais/BA/br-ba-norma-112482.md"));
        let (rems, _, _) = extrair(&n);
        assert!(rems
            .iter()
            .any(|r| r.alvo == "art:67/par:1" && r.redacao_anterior && !r.riscada));
    }

    #[expect(
        clippy::many_single_char_names,
        reason = "teste: n, r, c e t seguem os nomes usados no código testado"
    )]
    #[test]
    fn extrai_formas() {
        let t = "Art. 1º Ver inciso II do caput do art. 3º desta Lei e alínea “a” do inciso I do art. 75 da Lei nº 14.133, de 1º de abril de 2021.\n\n§ 1º Conforme o inciso IV do caput deste artigo e arts. 5º a 7º desta Lei, e Lei nº 8.666/93.\n";
        let n = parse(t);
        let (r, c, _) = extrair(&n);
        let alvos: Vec<_> = r.iter().map(|x| (x.alvo.as_str(), x.escopo)).collect();
        assert!(
            alvos.contains(&("art:3/inc:2", Escopo::Proprio)),
            "{alvos:?}"
        );
        assert!(
            alvos.contains(&("art:75/inc:1/ali:a", Escopo::Externo)),
            "{alvos:?}"
        );
        assert!(
            alvos.contains(&("art:1/inc:4", Escopo::Relativo)),
            "{alvos:?}"
        );
        assert!(alvos.contains(&("art:6", Escopo::Proprio)), "{alvos:?}");
        let e = r
            .iter()
            .find(|x| x.escopo == Escopo::Externo)
            .unwrap()
            .ext
            .as_ref()
            .unwrap();
        assert_eq!(
            (e.tipo.as_str(), e.numero.as_str(), e.data.as_deref()),
            ("lei", "14133", Some("2021-04-01"))
        );
        assert!(c
            .iter()
            .any(|x| x.ext.numero == "8666" && x.ext.ano == Some(AnoCitado::Abreviado(93))));
    }

    #[test]
    fn datas() {
        assert!(!data_valida(1963, 2, 29) && data_valida(1964, 2, 29) && !data_valida(1900, 2, 29));
        assert!(!data_valida(2020, 4, 31) && data_valida(2000, 2, 29));
        let n = parse("Art. 1º Conforme Decreto nº 51.726, de 29 de fevereiro de 1963, e MP nº 2.186-16, de 23 de agosto de 2001.\n");
        let (_, c, d) = extrair(&n);
        assert_eq!(d.len(), 1);
        assert_eq!(d[0].confianca, "alta");
        assert!(c.iter().all(|x| x.ext.numero != "2186"));
    }

    #[test]
    fn artigo_milhar_e_data_que_e_numero_de_ato() {
        let t = "Art. 1.000. Ver o art. 1.022 desta Lei e arts. 1.000 a 1.002 deste Código.\n";
        let n = parse(t);
        assert!(n.caminhos[0].contains("art:1000"), "{:?}", n.caminhos[0]);
        let (r, _, _) = extrair(&n);
        let alvos: Vec<_> = r.iter().map(|x| x.alvo.as_str()).collect();
        assert!(alvos.contains(&"art:1022"), "{alvos:?}");
        assert!(alvos.contains(&"art:1001"), "{alvos:?}");

        let n = parse("Art. 1º Portaria nº 45 de abril de 2020 e MP nº 2.186-35 de agosto de 2001 e prazo até 31 de junho de 2020.\n");
        let (_, _, d) = extrair(&n);
        assert_eq!(d.len(), 1, "{d:?}");
        assert!(d[0].trecho.contains("31 de junho"));
        assert_eq!(d[0].confianca, "alta");

        let n = parse("Art. 1º Em 32 de janeiro de 2020, revogado o Decreto-lei nº 65, de 44 de dezembro de 1937.\n");
        let (_, _, d) = extrair(&n);
        assert_eq!(d.len(), 2, "{d:?}");
        assert!(d.iter().all(|x| x.confianca == "alta"));
    }

    #[test]
    fn ano_curto_e_projeto_nao_sao_citacao() {
        assert_eq!(ano_citado("00"), Some(AnoCitado::Abreviado(0)));
        assert_eq!(ano_citado("93"), Some(AnoCitado::Abreviado(93)));
        assert_eq!(ano_citado("1993"), Some(AnoCitado::Completo(1993)));
        assert_eq!(ano_citado("999"), None);

        let n = parse("Art. 1º Conforme o Projeto de Lei nº 1.234, de 1º de janeiro de 2020, a Proposta de Emenda Constitucional nº 6, de 1999, a Minuta de Decreto nº 9, de 2020, e a Lei nº 8.666, de 21 de junho de 1993.\n");
        let (_, c, _) = extrair(&n);
        assert!(c.iter().any(|x| x.ext.numero == "8666"));
        assert!(
            c.iter()
                .all(|x| x.ext.numero != "1234" && x.ext.numero != "6" && x.ext.numero != "9"),
            "{c:?}"
        );
    }

    #[test]
    fn extrai_variantes_de_citacao_do_acervo() {
        let n = parse(concat!(
            "às normas introduzidas pela Emenda Constitucional nº 41/03 e dá outras providências.\n",
            "de acordo com o que estabelece a Constituição Federal e a Lei n.° 4.320/64, como captador\n",
            "LEI Nº 5.043 DE 12 DE JUNHO DE 2026 Publicado no Diário Oficial nº 7.078, de 12/06/2026.\n",
            "Lei nº 7.790............................15/12/2025\n",
            "## (Projeto da lei n. 764/95, do deputado Fernando Cunha - PSDB)\n",
        ));
        let (_, c, _) = extrair(&n);
        assert_eq!(c.len(), 3, "{c:?}");
        assert_eq!(c[0].ext.ano, Some(AnoCitado::Abreviado(3)));
        assert_eq!(c[1].ext.numero, "4320");
        assert_eq!(c[2].ext.data.as_deref(), Some("2026-06-12"));
        assert!(c[2].no_cabecalho);
        assert!(c[2].data_sem_virgula);
        let (_, c, _) = extrair(&parse("EC nº 41/03 e Lei nº. 4.320/64"));
        assert_eq!(c[0].ext.tipo, "emenda-constitucional");
        assert_eq!(c[1].ext.numero, "4320");
    }

    #[test]
    fn extrai_um_alvo_por_item_e_constituicao_federal() {
        let n = parse(concat!(
            "Art. 5º\nI - ao Ministro de Estado competente, aqueles a que se referem os incisos I e II deste artigo;\n",
            "§§ 1º e 2º do art. 222 deste Código\n",
            "salvo na hipótese prevista no § 3, inciso II, do art. 29 desta Lei.\n",
            "art. 5º da Constituição Federal\n",
        ));
        let (r, _, _) = extrair(&n);
        let alvos: Vec<_> = r.iter().map(|x| x.alvo.as_str()).collect();
        assert_eq!(
            alvos,
            [
                "art:5/inc:1",
                "art:5/inc:2",
                "art:222/par:1",
                "art:222/par:2",
                "art:29/par:3/inc:2",
                "art:5"
            ]
        );
        let cf = r.last().unwrap().ext.as_ref().unwrap();
        assert!(cf.federal);
        assert_eq!(cf.tipo, "constituicao");
        let (r, _, _) = extrair(&parse("art. 5º da Constituição"));
        assert!(!r[0].ext.as_ref().unwrap().federal);
    }

    #[test]
    fn graficos_historicos_e_ordem_posposta() {
        let (rems, cits, _) = extrair(&parse(concat!(
            "Parágrafo único. Ver artigo 12 do Decreto nº 62.665-68 e Decreto-lei número 5.661, de 12 de julho de 1943.\n",
            "artigo 6.º da Lei Federal n.º 14.133, de 1.º de abril de 2021\n",
            "art. 2º dêste Decreto e art. 3º dêsta Lei\n",
            "art. 75, inciso VIII, da Lei nº 14.133/21\n",
            "art. 5º, § 2º, inciso CD desta Lei\n",
            "MP nº 2.186-16, de 23 de agosto de 2001 e Decreto numero 314-68, de 1º de abril de 1968\n",
        )));
        let alvos: Vec<_> = rems.iter().map(|r| r.alvo.as_str()).collect();
        assert_eq!(
            alvos,
            [
                "art:12",
                "art:6",
                "art:2",
                "art:3",
                "art:75/inc:8",
                "art:5/par:2/inc:400"
            ]
        );
        assert_eq!(
            rems[0].ext.as_ref().unwrap().ano,
            Some(AnoCitado::Abreviado(68))
        );
        assert_eq!(rems[0].ext.as_ref().unwrap().numero, "62665");
        assert_eq!(cits[0].ext.numero, "5661");
        assert_eq!(cits[1].ext.data.as_deref(), Some("2021-04-01"));
        assert_eq!(cits[3].ext.numero, "2186-16");
        assert_eq!(cits[4].ext.numero, "314");
    }

    #[test]
    fn expande_os_intervalos_no_meio_da_lista() {
        let (rems, _, _) = extrair(&parse("arts. 68 a 71 e 100, 101 e 104 desta Lei"));
        let alvos: Vec<_> = rems.iter().map(|r| r.alvo.as_str()).collect();
        assert_eq!(
            alvos,
            ["art:68", "art:69", "art:70", "art:71", "art:100", "art:101", "art:104"]
        );
        assert_eq!(
            artigos_da_lista("1 até 60"),
            [("1".into(), true, true), ("60".into(), true, true)]
        );
        assert_eq!(
            artigos_da_lista("1-A a 4"),
            [("1-A".into(), false, false), ("4".into(), false, false)]
        );
    }

    #[test]
    fn proveniencia_de_compilacao_com_link_nao_e_interna() {
        // Linha de compilação (padrão IN RFB 2.110/2022): os dispositivos
        // citados no parêntese de proveniência remetem às normas linkadas.
        let texto = "Art. 5º Teste.\n\nI - hipótese; ([Lei nº 8.212, de 1991](http://www.planalto.gov.br/ccivil_03/Leis/L8212cons.htm#art12), art. 12, § 10, inciso VI; e [Regulamento da Previdência Social, de 1999](http://www.planalto.gov.br/ccivil_03/decreto/D3048.htm#art9), art. 9º, § 8º, inciso VI)\n";
        let (rems, _, _) = extrair(&parse(texto));
        // A citação numerada liga como externa à Lei 8.212...
        let ext = rems
            .iter()
            .filter(|r| r.trecho.starts_with("art. 12"))
            .collect::<Vec<_>>();
        assert!(!ext.is_empty());
        assert!(ext
            .iter()
            .all(|r| r.escopo == Escopo::Externo
                && r.ext.as_ref().is_some_and(|e| e.numero == "8212")));
        // ...e a do Regulamento, que o extrator não sabe nomear, não vira
        // remissão interna ao art. 9º da própria norma em edição.
        assert!(rems
            .iter()
            .all(|r| !(r.trecho.starts_with("art. 9º") && r.escopo != Escopo::Externo)));
    }

    #[test]
    fn qualificador_explicito_vence_parentese_de_proveniencia() {
        // "deste Regulamento" dentro de parêntese que já citou norma: o
        // qualificador explícito mantém a leitura interna.
        let texto = "Art. 5º Teste.\n\nI - hipótese (Lei nº 8.212, de 1991, art. 12; conforme o art. 7º deste Regulamento)\n";
        let (rems, _, _) = extrair(&parse(texto));
        assert!(rems
            .iter()
            .any(|r| r.trecho.contains("art. 7º") && r.escopo != Escopo::Externo));
    }

    #[test]
    fn externa_explicita_sobrevive_a_parentese_com_outra_citacao() {
        // O próprio match já nomeia a norma ("da Lei nº 9.656"): não pode ser
        // descartado só porque o parêntese citou outra norma antes.
        let texto = "Art. 5º Teste.\n\nI - hipótese (Lei nº 8.212, de 1991, art. 12; ver também o art. 30 da Lei nº 9.656, de 1998)\n";
        let (rems, _, _) = extrair(&parse(texto));
        assert!(rems
            .iter()
            .any(|r| r.escopo == Escopo::Externo
                && r.ext.as_ref().is_some_and(|e| e.numero == "9656")));
    }

    #[test]
    fn parentese_fechado_nao_contamina_remissao_posterior() {
        // Depois do ")" o parêntese de proveniência não vale mais: a remissão
        // implícita posterior segue o fluxo normal.
        let texto = "Art. 5º Teste.\n\nI - hipótese (Lei nº 8.212, de 1991, art. 12) e o § 2º deste artigo\n";
        let (rems, _, _) = extrair(&parse(texto));
        assert!(rems
            .iter()
            .any(|r| r.trecho.contains("§ 2º") && r.escopo == Escopo::Relativo));
    }

    #[test]
    fn anteposta_exige_ligacao_direta_com_o_artigo() {
        // Um segundo artigo no meio do parêntese quebra a ligação: "art. 9º"
        // aqui não pode ser lido como externo à Lei 8.212.
        let texto =
            "Art. 5º Teste.\n\nI - hipótese (Lei nº 8.212, de 1991, art. 12; e art. 9º, § 8º)\n";
        let (rems, _, _) = extrair(&parse(texto));
        assert!(rems
            .iter()
            .all(|r| !(r.trecho.starts_with("art. 9º") && r.escopo == Escopo::Externo)));
    }

    #[test]
    fn inciso_posposto_respeita_a_norma_citada_no_ripi() {
        let texto = include_str!("../../../federal/br-federal-decreto-2010-06-15-7212.md");
        let (rems, _, _) = extrair(&parse(texto));
        let r = rems
            .iter()
            .filter(|r| r.trecho == "art. 33, § 2º, inciso III")
            .collect::<Vec<_>>();
        assert!(!r.is_empty());
        assert!(r.iter().all(|r| r.escopo == Escopo::Externo
            && r.ext.as_ref().is_some_and(|ext| ext.numero == "9430")));
    }

    #[test]
    fn rubrica_do_anexo_orcamentario_nao_exige_inciso() {
        let texto = include_str!("../../../estaduais/MG/br-mg-decreto-2001-05-03-41655.md");
        let (rems, _, _) = extrair(&parse(texto));
        assert!(rems
            .iter()
            .all(|r| !r.trecho.contains("ART. 2º, INCISO I, DESTE DECRETO")));
    }

    #[test]
    fn intervalo_largo_da_mp_627_so_consulta_extremos() {
        let texto = include_str!("../../../federal/br-federal-medida-provisoria-2013-11-11-627.md");
        let (rems, _, _) = extrair(&parse(texto));
        let alvos = rems
            .iter()
            .filter(|r| r.trecho.contains("arts. 1º a 66 desta Medida Provisória"))
            .map(|r| (r.alvo.as_str(), r.composta))
            .collect::<Vec<_>>();
        assert_eq!(alvos, [("art:1", true), ("art:66", true)]);
    }

    #[test]
    fn ordem_posposta_sem_qualificador_no_corpo() {
        let (r, _, _) = extrair(&parse(concat!(
            "Art. 1º Aplica-se o art. 5º, § 2º, inciso I.\n",
            "Aplica-se também o art. 3º, inciso II da Portaria nº 20.\n",
        )));
        assert_eq!(r.len(), 1, "{r:?}");
        assert_eq!(r[0].alvo, "art:5/par:2/inc:1");
        assert_eq!(r[0].escopo, Escopo::Proprio);
        assert!(r[0].composta);
    }

    #[test]
    fn marcador_de_transicao_usa_a_linha_completa() {
        let (r, _, _) = extrair(&parse(
            "Art. 1º Os contratos celebrados sob a Lei nº 8.666 continuam regidos pelo art. 5º da Lei nº 8.666, de 21 de junho de 1993.",
        ));
        assert!(r.iter().any(|x| x.transicao_historica), "{r:?}");
        let (r, _, _) = extrair(&parse(
            "Art. 1º Aplica-se o art. 5º da Lei nº 8.666, de 21 de junho de 1993.",
        ));
        assert!(r.iter().all(|x| !x.transicao_historica), "{r:?}");
    }

    #[test]
    fn contratos_em_execucao_no_regime_da_mp_1221_sao_transitorios() {
        let (r, _, _) = extrair(&parse(concat!(
            "Art. 16. Os contratos em execução na data de publicação do ato autorizativo específico de que trata o inciso II do § 1º do art. 1º desta Medida Provisória poderão ser alterados para enfrentamento das situações de calamidade de que trata o art. 1º:\n",
            "I - mediante justificativa;\n",
            "II - desde que haja a concordância do contratado;\n",
            "III - em percentual superior aos limites previstos no § 1º do art. 65 da Lei nº 8.666, de 1993, e no art. 125 da Lei nº 14.133, de 2021, limitado o acréscimo a cem por cento do valor inicialmente pactuado; e\n",
            "IV - desde que não transfigure o objeto da contratação.\n",
        )));
        let remissao = r
            .iter()
            .find(|x| x.alvo == "art:65/par:1")
            .unwrap_or_else(|| panic!("{r:?}"));
        assert!(remissao.transicao_historica, "{r:?}");
    }

    #[test]
    fn alternativa_entre_regimes_de_licitacao_e_transitoria() {
        let (r, _, _) = extrair(&parse(
            "Art. 10 § 3º A aprovação de programação orçamentária não constitui requisito para abertura de processo licitatório ou de contratação direta, observado o disposto no art. 14 da Lei Federal nº 8.666, de 21 de junho de 1993, ou no caput do art. 18 da Lei Federal nº 14.133, de 1º de abril de 2021.",
        ));
        let remissao = r
            .iter()
            .find(|x| x.alvo == "art:14")
            .unwrap_or_else(|| panic!("{r:?}"));
        assert!(remissao.transicao_historica, "{r:?}");
    }

    #[test]
    fn itens_de_clausula_revogatoria_sao_marcados() {
        use std::fmt::Write as _;
        let mut texto = String::from(
            "Art. 1º Revogam-se:\nI - o art. 5º da Lei nº 8.666, de 21 de junho de 1993;\n",
        );
        for k in 0..40 {
            let _ = writeln!(texto, "item de continuação {k}");
        }
        texto.push_str("II - o art. 6º da Lei nº 8.666, de 21 de junho de 1993.\nArt. 2º Aplica-se o art. 7º da Lei nº 8.666, de 21 de junho de 1993.\n");
        let (r, _, _) = extrair(&parse(&texto));
        assert!(
            r.iter()
                .filter(|x| x.alvo != "art:7")
                .all(|x| x.em_revogacao),
            "{r:?}"
        );
        assert!(
            r.iter().any(|x| x.alvo == "art:7" && !x.em_revogacao),
            "{r:?}"
        );
    }

    #[test]
    fn redacao_citada_no_meio_da_linha_nao_remete_ao_artigo_da_emenda() {
        let texto = "Art. 1º O art. 164 da Constituição passa a vigorar acrescido dos §§ 15 e 16, com as seguintes redações: “Art. 164 (...) § 15 As emendas observarão o § 16 deste artigo e a alínea “a” do inciso II do § 9º deste artigo. § 16 Vide o art. 2º desta Lei.” Conforme o § 3º deste artigo.\n";
        let (r, _, _) = extrair(&parse(texto));
        let alvos: Vec<_> = r.iter().map(|x| x.alvo.as_str()).collect();
        assert_eq!(alvos, ["art:164", "art:1/par:3"], "{r:?}");
    }
}
