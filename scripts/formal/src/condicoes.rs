//! Condições e faixas (`condicao-impossivel`, `faixas-*`).
//!
//! Limites encadeados na mesma frase são intersectados, mantendo
//! contradições. O domínio inteiro usa centavos (`R$`), centésimos de ponto
//! percentual (`%`), centésimos de salário mínimo, dias desde 1970-01-01 ou
//! unidades inteiras homogêneas (dias, dias úteis, meses, anos) e rejeita
//! conversões que excedem `i64`. Dispositivos revogados, vetados e riscados
//! ficam fora. Uma partição candidata exige ao menos dois irmãos do mesmo
//! nível e segmento, cada qual iniciando com uma faixa da mesma grandeza e
//! qualificador. Pelo menos uma faixa tem dois limites, pontas sem limite só
//! ficam nos extremos e os limites são estritamente monótonos (crescentes ou
//! decrescentes) na ordem do texto. Cada par adjacente pode produzir uma
//! lacuna independente. Cada par de irmãos pode produzir sobreposição. A
//! testemunha é o menor ponto inteiro da lacuna ou interseção, com limites
//! estritos ajustados em um ponto para dentro do intervalo pelas funções puras
//! de `src/nucleo.rs`, e a fórmula `smt2` correspondente é validada pelo cvc5.
//! Lacunas ou sobreposições menores que uma unidade inteira (`R$ 1,00`, `1%`,
//! `1 salário mínimo`) ou de até 1 ponto nas grandezas discretas recebem
//! confiança média.

use crate::estrutura::{Norma, ORD};
use crate::nucleo::{
    civil, dias, escalar_centimos, formatar_decimal_br, formatar_reais, intervalo_buraco,
    intervalo_intersecao, intervalo_vazio, mais_restritivo, satisfaz_intervalo, Extremo, ANO_MAX,
    ANO_MIN,
};
use regex::Regex;
use std::collections::BTreeMap;
use std::sync::LazyLock;

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Grandeza {
    Valor,
    Data,
    Percentual,
    Dias,
    DiasUteis,
    Meses,
    Anos,
    SalariosMinimos,
}

impl Grandeza {
    const fn nome(self) -> &'static str {
        match self {
            Self::Valor => "valor",
            Self::Data => "data",
            Self::Percentual => "percentual",
            Self::Dias => "prazo em dias",
            Self::DiasUteis => "prazo em dias úteis",
            Self::Meses => "prazo em meses",
            Self::Anos => "tempo em anos",
            Self::SalariosMinimos => "valor em salários mínimos",
        }
    }
    const fn feminino(self) -> bool {
        matches!(self, Self::Data)
    }
    const fn artigo_indefinido(self) -> &'static str {
        if self.feminino() {
            "nenhuma"
        } else {
            "nenhum"
        }
    }
    const fn pronome_mesmo(self) -> &'static str {
        if self.feminino() {
            "a mesma"
        } else {
            "o mesmo"
        }
    }
    pub fn formatar(self, v: i64) -> String {
        match self {
            Self::Valor => formatar_reais(v),
            Self::Data => {
                let (a, m, d) = civil(v);
                format!("{d:02}/{m:02}/{a:04}")
            }
            Self::Percentual => format!("{}%", formatar_decimal_br(v)),
            Self::Dias => {
                if v == 1 {
                    "1 dia".into()
                } else {
                    format!("{v} dias")
                }
            }
            Self::DiasUteis => {
                if v == 1 {
                    "1 dia útil".into()
                } else {
                    format!("{v} dias úteis")
                }
            }
            Self::Meses => {
                if v == 1 {
                    "1 mês".into()
                } else {
                    format!("{v} meses")
                }
            }
            Self::Anos => {
                if v == 1 {
                    "1 ano".into()
                } else {
                    format!("{v} anos")
                }
            }
            Self::SalariosMinimos => {
                let num = formatar_decimal_br(v);
                if v.unsigned_abs() <= 100 {
                    format!("{num} salário mínimo")
                } else {
                    format!("{num} salários mínimos")
                }
            }
        }
    }
}

#[derive(Clone, Debug)]
struct Limite {
    ini: usize,
    fim: usize,
    fim_periodo: usize,
    g: Grandeza,
    min: Option<(i64, bool)>,
    max: Option<(i64, bool)>,
    curta_data: bool,
    periodo_antes: Option<&'static str>,
    periodo_depois: Option<&'static str>,
}

#[derive(Clone, Debug)]
pub struct Intervalo {
    pub ini: usize,
    pub fim: usize,
    fim_periodo: usize,
    pub g: Grandeza,
    pub min: Option<(i64, bool)>,
    pub max: Option<(i64, bool)>,
    pub n_limites: usize,
    curta_data: bool,
    periodo: Option<&'static str>,
    periodo_por_sufixo: bool,
}

#[derive(Debug)]
pub struct Achado {
    pub tipo: &'static str,
    pub linha: usize,
    pub caminho: String,
    pub trecho: String,
    pub grandeza: &'static str,
    pub testemunha: Option<String>,
    pub detalhe: String,
    pub smt2: String,
}

const MESES: &str =
    "janeiro|fevereiro|mar[çc]o|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro";
const ANTES_DA_DATA: &str = r"(?:(?:[oa]s?|d[oa]s?|a[oa]s?)\s+)?(?:(?:dias?|data\s+de)\s+)?";
const NUM_INT: &str = r"\d+(?:\.\d{3})*";
const NUM_DEC: &str = r"\d+(?:\.\d{3})*(?:,\d{1,2})?";
const PAREN: &str = r"(?:\s*\([^)]{0,120}\))?";

fn qty_unidade() -> String {
    let pct = format!(r"{NUM_DEC}{PAREN}\s*(?:%|por\s+cento\b){PAREN}");
    let sm = format!(r"{NUM_DEC}{PAREN}\s+sal[áa]rios?[\s-]+m[íi]nimos?{PAREN}\b");
    let tempo = format!(
        r"{NUM_INT}{PAREN}\s+(?:dias?(?:\s+(?:corridos?|consecutivos?|[úu]teis))?|m[êe]s(?:es)?|anos?)\b"
    );
    format!(r"(?:{pct}|{sm}|{tempo})")
}

fn qty_data_ext() -> String {
    format!(r"\d{{1,2}}{ORD}\s+de\s+(?:{MESES})\s+de\s+\d{{4}}")
}

fn qty() -> String {
    let escala = r"trilh(?:[ãa]o|[õo]es)|milh(?:[ãa]o|[õo]es)|bilh(?:[ãa]o|[õo]es)|mil";
    let valor = format!(r"R\$\s*[\d.]+(?:,\d+)?{PAREN}(?:\s*(?:{escala})\b)?");
    let data_ext = qty_data_ext();
    let data_num = format!(r"\d{{1,2}}{ORD}/\d{{1,2}}/\d{{4}}");
    let unidade = qty_unidade();
    format!(r"(?:{valor}|{data_ext}|{data_num}|{unidade})")
}

static RE_LIMITE: LazyLock<Regex> = LazyLock::new(|| {
    let q = qty();
    let qu = qty_unidade();
    let nb = format!(r"{NUM_DEC}{PAREN}");
    let dm_mes = format!(r"\d{{1,2}}{ORD}\s+de\s+(?:{MESES})");
    let data_ext = qty_data_ext();
    let p = ANTES_DA_DATA;
    let a = r"(?:a|aos?|às?)";
    let de = r"(?:de|d[oa]s?)";
    let sup = r"superior(?:es)?";
    let inf = r"inferior(?:es)?";
    let igual = r"igua(?:l|is)";
    crate::compilar_regex(&format!(
        r"(?ix)
            \bentre\s+{p}(?P<e1>{q})\s+e\s+{p}(?P<e2>{q})
          | \b{de}\s+{p}(?P<r1>{q})\s+(?:{a}|at[ée])\s+{p}(?P<r2>{q})
          | \bentre\s+{p}(?P<su_e1>{nb})\s+e\s+{p}(?P<su_e2>{qu})
          | \b{de}\s+{p}(?P<su_r1>{nb})\s+(?:{a}|at[ée])\s+{p}(?P<su_r2>{qu})
          | \bentre\s+{p}(?P<dy_e1>{dm_mes})\s+e\s+{p}(?P<dy_e2>{data_ext})
          | \b{de}\s+{p}(?P<dy_r1>{dm_mes})\s+(?:{a}|at[ée])\s+{p}(?P<dy_r2>{data_ext})
          | \bentre\s+{p}(?P<dm_e1>\d{{1,2}}{ORD})\s+e\s+{p}(?P<dm_e2>{data_ext})
          | \b{de}\s+{p}(?P<dm_r1>\d{{1,2}}{ORD})\s+(?:{a}|at[ée])\s+{p}(?P<dm_r2>{data_ext})
          | \b(?P<op>
                {igual}\s+ou\s+(?:{sup}|{inf}|posterior(?:es)?|anterior(?:es)?)\s+{a}
              | (?:{sup}|{inf}|posterior(?:es)?|anterior(?:es)?)\s+ou\s+{igual}\s+{a}
              | n[ãa]o\s+(?:{inf}|{sup})\s+{a}
              | n[ãa]o\s+excedente\s+(?:{a}|{de})
              | n[ãa]o\s+(?:exced[ae]r?|ultrapass[ae]r?)(?:\s+{a})?
              | (?:{sup}|{inf}|posterior(?:es)?|anterior(?:es)?|limitad[oa]s?)\s+{a}
              | (?:acima|abaixo|mais|menos|antes|depois|a\s+partir)\s+{de}
              | (?:maior(?:es)?|menor(?:es)?)\s+(?:do\s+)?que
              | desde|ap[óo]s|at[ée]\s+o\s+(?:limite|valor)\s+de|at[ée]
              | no\s+m[íi]nimo|no\s+m[áa]ximo|m[íi]nimo\s+de|m[áa]ximo\s+de
            )\s+{p}(?P<q>{q})"
    ))
});
static RE_VALOR: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(
        r"(?i)^R\$\s*(\d+(?:\.\d{3})*)(?:,(?P<virgula>\d{1,2})|\.(?P<ponto>\d{2}))?\.*(?:\s*\([^)]*\))?(?:\s*(?P<escala>trilh(?:[ãa]o|[õo]es)|milh(?:[ãa]o|[õo]es)|bilh(?:[ãa]o|[õo]es)|mil)\b)?$",
    )
});
static RE_DATA_EXT: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(&format!(
        r"(?i)^(\d{{1,2}}){ORD}\s+de\s+({MESES})\s+de\s+(\d{{4}})$"
    ))
});
static RE_DIA_MES: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(&format!(r"(?i)^(\d{{1,2}}){ORD}\s+de\s+({MESES})$")));
static RE_DIA_SO: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(&format!(r"(?i)^(\d{{1,2}}){ORD}$")));
static RE_DATA_NUM: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(&format!(r"^(\d{{1,2}}){ORD}/(\d{{1,2}})/(\d{{4}})$")));
static RE_PCT: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(&format!(
        r"(?i)^({NUM_INT})(?:,(\d{{1,2}}))?{PAREN}\s*(?:%|por\s+cento\b){PAREN}$"
    ))
});
static RE_SM: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(&format!(
        r"(?i)^({NUM_INT})(?:,(\d{{1,2}}))?{PAREN}\s+sal[áa]rios?[\s-]+m[íi]nimos?{PAREN}$"
    ))
});
static RE_TEMPO: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(&format!(
        r"(?i)^({NUM_INT}){PAREN}\s+(?P<un>dias?(?:\s+(?:corridos?|consecutivos?|[úu]teis))?|m[êe]s(?:es)?|anos?)$"
    ))
});
static RE_NUM_BRUTO: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(&format!(r"(?i)^({NUM_INT})(?:,(\d{{1,2}}))?{PAREN}$")));
static RE_ELO: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"(?i)^[\s,]*(?:e\s+)?[\s,]*$"));
static RE_ELO_E: LazyLock<Regex> = LazyLock::new(|| crate::compilar_regex(r"(?i)\be\b"));
static RE_QUALIFICADOR: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(r"(?i)\b(?:quando|para\s+(?:[oa]s?|pessoas?)|no\s+caso\s+de|aos|às)\s+")
});
static RE_QUALIFICADOR_ANTES: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"(?i)\b(?:quando|no\s+caso\s+de)\s+([^,;:.]+)"));
static RE_PERIODO_TAXA: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(
        r"(?i)^[\s,]*(?:(?:ao|por|a\s+cada)\s+(dia|semana|m[êe]s|bimestre|trimestre|quadrimestre|semestre|ano)\b|a\.(d|m|a)\.)",
    )
});
static RE_PERIODO_ANTES: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(
        r"(?i)\b(di[áa]ri[oa]s?|semanal(?:mente)?|semanais|mensal(?:mente)?|mensais|bimestral(?:mente)?|bimestrais|trimestral(?:mente)?|trimestrais|quadrimestral(?:mente)?|quadrimestrais|semestral(?:mente)?|semestrais|anual(?:mente)?|anuais)\b",
    )
});
static RE_DE_PROIBIDO_GERAL: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(
        r"(?i)\b(?:acima|abaixo|mais|menos|antes|depois|a\s+partir|partir|m[íi]nimo|m[áa]ximo|al[ée]m|cerca|perto|em\s+torno)\s+$",
    )
});
static RE_DE_PROIBIDO_COMPARTILHADO: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(
        r"(?i)\b(?:exerc[íi]cio(?:\s+fiscal|\s+financeiro)?|ano(?:\s+civil|\s+calend[áa]rio)?|or[çc]amento|loa|ldo|ppa|lei|decreto|portaria|resolu[çc][ãa]o|emenda|medida\s+provis[óo]ria|art\.?|artigo|inciso|par[áa]grafo|n[º°])\s+$",
    )
});
static RE_VERBO_VARIACAO: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(
        r"(?i)\b(?:reduz\w*|diminu\w*|baix\w*|pass(?:a|ou|ar[áa]?|ando|am|em)\w*|decresc\w*|cair?\w*|alter\w*|modific\w*|elev\w*|aument\w*|major\w*|ampli\w*|prorrog\w*|estend\w*|substitu\w*|reajust\w*|corrig\w*|atualiz\w*|varia[çc][ãa]o)\s+$",
    )
});
static RE_MULTA_APOS_DIAS: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"(?i)^(?:\s*-\s*multa\b|\s+(?:de\s+)?multa\b)"));
static RE_ANTES_APOS_TEMPO: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(r"(?i)^[\s,]*(?:antes\b|anteriores?\b|de\s+anteced[êe]ncia\b)")
});
static RE_INCOMPLETO: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"(?i)^[\s,]*(?:de\s+idade\s+)?incomplet[oa]s?\b"));
static RE_PENA_TEMPO: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(
        r"(?i)\b(?:pena|reclus[ãa]o|deten[çc][ãa]o|pris[ãa]o|condenad[oa]s?|incapacidade|suspens[ãa]o|impedimento|inidoneidade|interdi[çc][ãa]o)\b",
    )
});

fn parse_centimos(inteiro_s: &str, frac_s: Option<&str>, mult: i64) -> Option<i64> {
    let inteiro: i64 = inteiro_s.replace('.', "").parse().ok()?;
    let cent: i64 = match frac_s {
        Some(m) => format!("{m:0<2}").parse().ok()?,
        None => 0,
    };
    escalar_centimos(inteiro, cent, mult)
}

fn parse_data_ext_partes(q: &str) -> Option<(i64, i64, i64)> {
    let c = RE_DATA_EXT.captures(q)?;
    Some((
        c[1].parse::<i64>().ok()?,
        crate::vigencia::mes_num(&c[2])?,
        c[3].parse::<i64>().ok()?,
    ))
}

fn validar_data(a: i64, m: i64, d: i64) -> Option<i64> {
    let (Ok(au), Ok(mu), Ok(du)) = (u32::try_from(a), u32::try_from(m), u32::try_from(d)) else {
        return None;
    };
    if !crate::remissoes::data_valida(au, mu, du) || !(ANO_MIN..ANO_MAX).contains(&a) {
        return None;
    }
    Some(dias(a, m, d))
}

fn quantidade(q: &str) -> Option<(Grandeza, i64)> {
    if let Some(c) = RE_VALOR.captures(q) {
        let fracao = c
            .name("virgula")
            .or_else(|| c.name("ponto"))
            .map(|m| m.as_str());
        let mult: i64 = match c.name("escala").map(|m| m.as_str().to_lowercase()) {
            Some(m) if m == "mil" => 1_000,
            Some(m) if m.starts_with("milh") => 1_000_000,
            Some(m) if m.starts_with("bilh") => 1_000_000_000,
            Some(m) if m.starts_with("trilh") => 1_000_000_000_000,
            _ => 1,
        };
        let v = parse_centimos(&c[1], fracao, mult)?;
        return Some((Grandeza::Valor, v));
    }
    if let Some((d, m, a)) = parse_data_ext_partes(q) {
        return Some((Grandeza::Data, validar_data(a, m, d)?));
    }
    if let Some(c) = RE_DATA_NUM.captures(q) {
        let d: i64 = c[1].parse().ok()?;
        let m: i64 = c[2].parse().ok()?;
        let a: i64 = c[3].parse().ok()?;
        return Some((Grandeza::Data, validar_data(a, m, d)?));
    }
    if let Some(c) = RE_PCT.captures(q) {
        let v = parse_centimos(&c[1], c.get(2).map(|m| m.as_str()), 1)?;
        return Some((Grandeza::Percentual, v));
    }
    if let Some(c) = RE_SM.captures(q) {
        let v = parse_centimos(&c[1], c.get(2).map(|m| m.as_str()), 1)?;
        return Some((Grandeza::SalariosMinimos, v));
    }
    if let Some(c) = RE_TEMPO.captures(q) {
        let v: i64 = c[1].replace('.', "").parse().ok()?;
        let un = c.name("un")?.as_str().to_lowercase();
        let g = if un.starts_with("dia") {
            if un.contains("úte") || un.contains("ute") {
                Grandeza::DiasUteis
            } else {
                Grandeza::Dias
            }
        } else if un.starts_with("mê") || un.starts_with("me") {
            Grandeza::Meses
        } else {
            Grandeza::Anos
        };
        return Some((g, v));
    }
    None
}

fn parse_num_para_grandeza(s: &str, g: Grandeza) -> Option<i64> {
    let c = RE_NUM_BRUTO.captures(s)?;
    match g {
        Grandeza::Percentual | Grandeza::SalariosMinimos => {
            parse_centimos(&c[1], c.get(2).map(|m| m.as_str()), 1)
        }
        Grandeza::Dias | Grandeza::DiasUteis | Grandeza::Meses | Grandeza::Anos => {
            if c.get(2).is_some() {
                return None;
            }
            c[1].replace('.', "").parse().ok()
        }
        Grandeza::Valor | Grandeza::Data => None,
    }
}

fn normalizar_periodo(bruto: &str) -> Option<&'static str> {
    let t = bruto.to_lowercase();
    if t.starts_with("di") || t == "d" {
        Some("dia")
    } else if t.starts_with("seman") {
        Some("semana")
    } else if t.starts_with("mê") || t.starts_with("me") || t == "m" {
        Some("mes")
    } else if t.starts_with("bimestr") {
        Some("bimestre")
    } else if t.starts_with("trimestr") {
        Some("trimestre")
    } else if t.starts_with("quadrimestr") {
        Some("quadrimestre")
    } else if t.starts_with("semestr") {
        Some("semestre")
    } else if t.starts_with("an") || t == "a" {
        Some("ano")
    } else {
        None
    }
}

fn periodo_apos(s: &str, fim: usize) -> Option<(&'static str, usize)> {
    let c = RE_PERIODO_TAXA.captures(&s[fim..])?;
    let m0 = c.get(0)?;
    let tok = c.get(1).or_else(|| c.get(2))?.as_str();
    Some((normalizar_periodo(tok)?, fim + m0.end()))
}

fn periodo_antes_em(s: &str, ini: usize) -> Option<&'static str> {
    let pref = &s[..ini];
    let bytes = pref.as_bytes();
    let mut corte = 0;
    for (i, &b) in bytes.iter().enumerate() {
        let eh_sep = matches!(b, b';' | b':')
            || (matches!(b, b',' | b'.')
                && !(i > 0
                    && i + 1 < bytes.len()
                    && bytes[i - 1].is_ascii_digit()
                    && bytes[i + 1].is_ascii_digit()));
        if eh_sep {
            corte = i + 1;
        }
    }
    RE_PERIODO_ANTES
        .captures_iter(&pref[corte..])
        .last()
        .and_then(|c| normalizar_periodo(&c[1]))
}

fn moeda_ou_unidade_colada(s: &str, m: &regex::Match) -> bool {
    let texto = m.as_str();
    let desloc = texto.find(|c: char| !c.is_whitespace()).unwrap_or(0);
    let inicio = m.start() + desloc;
    let rest = s.get(inicio..).unwrap_or("");
    let b = rest.as_bytes();
    let antes = s[..inicio].chars().next_back();
    let depois = &s[m.end()..];
    if b.len() >= 2 && b[0].eq_ignore_ascii_case(&b'r') && b[1] == b'$' {
        return antes.is_some_and(char::is_alphabetic)
            || depois.chars().next().is_some_and(char::is_alphanumeric)
            || depois.trim_start().starts_with('/');
    }
    if antes.is_some_and(|c| {
        c.is_alphanumeric() || matches!(c, ',' | '.' | '/' | '$' | 'º' | '°' | 'ª')
    }) {
        return true;
    }
    if depois
        .chars()
        .next()
        .is_some_and(|c| c.is_alphanumeric() || c == '-')
        || depois.trim_start().starts_with('/')
    {
        return true;
    }
    if RE_MULTA_APOS_DIAS.is_match(depois) {
        return true;
    }
    false
}

fn de_invalido_antes(s: &str, pos: usize) -> bool {
    RE_DE_PROIBIDO_GERAL.is_match(&s[..pos])
}

fn de_compartilhado_invalido_antes(s: &str, pos: usize) -> bool {
    let pref = &s[..pos];
    RE_DE_PROIBIDO_GERAL.is_match(pref) || RE_DE_PROIBIDO_COMPARTILHADO.is_match(pref)
}

fn ignorar_inversao_de_faixa(s: &str, m0: &regex::Match, g: Grandeza, a: i64, b: i64) -> bool {
    if a <= b {
        return false;
    }
    if RE_VERBO_VARIACAO.is_match(&s[..m0.start()]) {
        return true;
    }
    matches!(
        g,
        Grandeza::Dias | Grandeza::DiasUteis | Grandeza::Meses | Grandeza::Anos
    ) && RE_ANTES_APOS_TEMPO.is_match(&s[m0.end()..])
}

#[expect(
    clippy::too_many_lines,
    reason = "despacho linear dos padrões capturados por RE_LIMITE em cada tipo de limite"
)]
fn limites(s: &str) -> Vec<Limite> {
    let mut out = Vec::new();
    for c in RE_LIMITE.captures_iter(s) {
        let Some(m0) = c.get(0) else { continue };
        let grupos = [
            "e1", "e2", "r1", "r2", "su_e1", "su_e2", "su_r1", "su_r2", "dy_e1", "dy_e2", "dy_r1",
            "dy_r2", "dm_e1", "dm_e2", "dm_r1", "dm_r2", "q",
        ];
        if grupos
            .iter()
            .any(|g| c.name(g).is_some_and(|m| moeda_ou_unidade_colada(s, &m)))
        {
            continue;
        }
        let par = |a: &str, b: &str| -> Option<(Grandeza, i64, i64)> {
            let (g1, v1) = quantidade(c.name(a)?.as_str())?;
            let (g2, v2) = quantidade(c.name(b)?.as_str())?;
            (g1 == g2).then_some((g1, v1, v2))
        };
        let max_inc = |fim: usize, g: Grandeza| -> bool {
            !(matches!(
                g,
                Grandeza::Anos | Grandeza::Meses | Grandeza::Dias | Grandeza::DiasUteis
            ) && RE_INCOMPLETO.is_match(&s[fim..]))
        };
        let push_limite = |out: &mut Vec<Limite>,
                           g: Grandeza,
                           min: Option<(i64, bool)>,
                           max: Option<(i64, bool)>,
                           curta_data: bool| {
            let (periodo_depois, fim_periodo) = match periodo_apos(s, m0.end()) {
                Some((p, fp)) => (Some(p), fp),
                None => (None, m0.end()),
            };
            out.push(Limite {
                ini: m0.start(),
                fim: m0.end(),
                fim_periodo,
                g,
                min,
                max,
                curta_data,
                periodo_antes: periodo_antes_em(s, m0.start()),
                periodo_depois,
            });
        };
        if let Some((g, a, b)) = par("e1", "e2") {
            if ignorar_inversao_de_faixa(s, &m0, g, a, b) {
                continue;
            }
            push_limite(
                &mut out,
                g,
                Some((a, true)),
                Some((b, max_inc(m0.end(), g))),
                false,
            );
            continue;
        }
        if let Some((g, a, b)) = par("r1", "r2") {
            if de_invalido_antes(s, m0.start()) || ignorar_inversao_de_faixa(s, &m0, g, a, b) {
                continue;
            }
            push_limite(
                &mut out,
                g,
                Some((a, true)),
                Some((b, max_inc(m0.end(), g))),
                false,
            );
            continue;
        }
        let par_su = |a: &str, b: &str| -> Option<(Grandeza, i64, i64)> {
            let (g, v2) = quantidade(c.name(b)?.as_str())?;
            let v1 = parse_num_para_grandeza(c.name(a)?.as_str(), g)?;
            Some((g, v1, v2))
        };
        if let Some((g, a, b)) = par_su("su_e1", "su_e2") {
            if ignorar_inversao_de_faixa(s, &m0, g, a, b) {
                continue;
            }
            push_limite(
                &mut out,
                g,
                Some((a, true)),
                Some((b, max_inc(m0.end(), g))),
                false,
            );
            continue;
        }
        if let Some((g, a, b)) = par_su("su_r1", "su_r2") {
            if de_compartilhado_invalido_antes(s, m0.start())
                || ignorar_inversao_de_faixa(s, &m0, g, a, b)
            {
                continue;
            }
            push_limite(
                &mut out,
                g,
                Some((a, true)),
                Some((b, max_inc(m0.end(), g))),
                false,
            );
            continue;
        }
        let par_mesmo_ano = |a: &str, b: &str| -> Option<(i64, i64)> {
            let c1 = RE_DIA_MES.captures(c.name(a)?.as_str())?;
            let d1: i64 = c1[1].parse().ok()?;
            let m1 = crate::vigencia::mes_num(&c1[2])?;
            let (d2, m2, a2) = parse_data_ext_partes(c.name(b)?.as_str())?;
            let z1 = validar_data(a2, m1, d1)?;
            let z2 = validar_data(a2, m2, d2)?;
            // Período que cruza a virada de ano ("de 20 de dezembro a 20 de janeiro de 2020")
            // omite o ano anterior e não é contradição.
            (z1 <= z2).then_some((z1, z2))
        };
        if let Some((a, b)) = par_mesmo_ano("dy_e1", "dy_e2").or_else(|| {
            (!de_invalido_antes(s, m0.start()))
                .then(|| par_mesmo_ano("dy_r1", "dy_r2"))
                .flatten()
        }) {
            push_limite(
                &mut out,
                Grandeza::Data,
                Some((a, true)),
                Some((b, true)),
                true,
            );
            continue;
        }
        let par_mesmo_mes = |a: &str, b: &str| -> Option<(i64, i64)> {
            let c1 = RE_DIA_SO.captures(c.name(a)?.as_str())?;
            let d1: i64 = c1[1].parse().ok()?;
            let (d2, m2, a2) = parse_data_ext_partes(c.name(b)?.as_str())?;
            let z1 = validar_data(a2, m2, d1)?;
            let z2 = validar_data(a2, m2, d2)?;
            Some((z1, z2))
        };
        if let Some((a, b)) = par_mesmo_mes("dm_e1", "dm_e2").or_else(|| {
            (!de_compartilhado_invalido_antes(s, m0.start()))
                .then(|| par_mesmo_mes("dm_r1", "dm_r2"))
                .flatten()
        }) {
            push_limite(
                &mut out,
                Grandeza::Data,
                Some((a, true)),
                Some((b, true)),
                true,
            );
            continue;
        }
        let (Some(op), Some(q)) = (c.name("op"), c.name("q")) else {
            continue;
        };
        let Some((g, v)) = quantidade(q.as_str()) else {
            continue;
        };
        let op = op.as_str().to_lowercase();
        let op = op.split_whitespace().collect::<Vec<_>>().join(" ");
        if op == "desde" && g != Grandeza::Data {
            continue;
        }
        let has = |w: &str| op.contains(w);
        let com_igual = has("igua");
        let (min, max) = if has("não superior")
            || has("nao superior")
            || has("exced")
            || has("ultrapass")
            || (com_igual && (has("inferior") || has("anterior")))
            || has("até")
            || has("ate")
            || has("máximo")
            || has("maximo")
            || has("limitad")
        {
            (None, Some((v, max_inc(m0.end(), g))))
        } else if has("não inferior")
            || has("nao inferior")
            || (com_igual && (has("superior") || has("posterior")))
            || has("a partir")
            || has("desde")
            || has("mínimo")
            || has("minimo")
        {
            (Some((v, true)), None)
        } else if has("superior")
            || has("acima")
            || has("mais ")
            || has("maior")
            || has("posterior")
            || has("após")
            || has("apos")
            || has("depois")
        {
            (Some((v, false)), None)
        } else {
            (None, Some((v, false)))
        };
        push_limite(&mut out, g, min, max, false);
    }
    out
}

pub fn intervalos(s: &str) -> Vec<Intervalo> {
    let mut out: Vec<Intervalo> = Vec::new();
    for l in limites(s) {
        let p_l = l.periodo_depois.or(l.periodo_antes);
        if let Some(u) = out.last_mut() {
            let elo = &s[u.fim_periodo.min(l.ini)..l.ini];
            let unilaterais = (u.n_limites > 1 || u.min.is_some() != u.max.is_some())
                && (l.min.is_some() != l.max.is_some());
            let pode_encadear = RE_ELO_E.is_match(elo)
                || (u.n_limites == 1
                    && u.min.is_some()
                    && u.max.is_none()
                    && l.min.is_none()
                    && l.max.is_some());
            // Só encadeia limites com a mesma periodicidade/taxa:
            // - se `l` traz sufixo explícito (ex.: "por ano"), exige igualdade com `u`;
            // - se `u` trouxe sufixo explícito (ex.: "ao mês"), exige que `l` coincida;
            // - se nenhum tem sufixo divergente, ambos herdam o prefixo da mesma oração.
            let periodo_compativel = if let Some(suf_l) = l.periodo_depois {
                u.periodo == Some(suf_l)
            } else if u.periodo_por_sufixo {
                u.periodo == p_l
            } else {
                p_l.is_none() || u.periodo == p_l
            };
            if u.g == l.g
                && periodo_compativel
                && unilaterais
                && RE_ELO.is_match(elo)
                && pode_encadear
            {
                u.fim = l.fim;
                u.fim_periodo = l.fim_periodo;
                u.n_limites += 1;
                u.min = mais_restritivo(u.min, l.min, Extremo::Inferior);
                u.max = mais_restritivo(u.max, l.max, Extremo::Superior);
                u.curta_data |= l.curta_data;
                continue;
            }
        }
        out.push(Intervalo {
            ini: l.ini,
            fim: l.fim,
            fim_periodo: l.fim_periodo,
            g: l.g,
            min: l.min,
            max: l.max,
            n_limites: 1,
            curta_data: l.curta_data,
            periodo: p_l,
            periodo_por_sufixo: l.periodo_depois.is_some(),
        });
    }
    out
}

fn smt_int(v: i64) -> String {
    if v < 0 {
        format!("(- {})", v.unsigned_abs())
    } else {
        v.to_string()
    }
}

fn smt_restricao(iv: &Intervalo) -> String {
    let mut cs = Vec::new();
    if let Some((v, inc)) = iv.min {
        let op = if inc { ">=" } else { ">" };
        cs.push(format!("({op} x {})", smt_int(v)));
    }
    if let Some((v, inc)) = iv.max {
        let op = if inc { "<=" } else { "<" };
        cs.push(format!("({op} x {})", smt_int(v)));
    }
    match cs.len() {
        0 => "true".to_string(),
        1 => cs.pop().unwrap_or_else(|| "true".to_string()),
        _ => format!("(and {})", cs.join(" ")),
    }
}

fn certificado(formula: &str, testemunha: Option<i64>, esperado: &str) -> String {
    let testemunha =
        testemunha.map_or_else(String::new, |w| format!("(assert (= x {}))\n", smt_int(w)));
    format!(
        "(set-logic QF_LIA)\n(declare-fun x () Int)\n(assert {formula})\n{testemunha}\
         (check-sat)\n; esperado: {esperado}\n"
    )
}

const fn fronteira(g: Grandeza, pontos: i64) -> bool {
    match g {
        Grandeza::Valor | Grandeza::Percentual | Grandeza::SalariosMinimos => pontos < 100,
        Grandeza::Data
        | Grandeza::Dias
        | Grandeza::DiasUteis
        | Grandeza::Meses
        | Grandeza::Anos => pontos <= 1,
    }
}

fn tamanho(g: Grandeza, pontos: i64) -> String {
    match g {
        Grandeza::Data if pontos == 1 => "1 dia".into(),
        Grandeza::Data => format!("{pontos} dias"),
        _ => g.formatar(pontos),
    }
}

fn descrever(iv: &Intervalo) -> String {
    let lo = iv
        .min
        .map(|(v, i)| format!("{}{}", if i { "≥ " } else { "> " }, iv.g.formatar(v)));
    let hi = iv
        .max
        .map(|(v, i)| format!("{}{}", if i { "≤ " } else { "< " }, iv.g.formatar(v)));
    [lo, hi]
        .into_iter()
        .flatten()
        .collect::<Vec<_>>()
        .join(" e ")
}

fn qualificador(s: &str, iv: &Intervalo) -> Option<String> {
    let antes = RE_QUALIFICADOR_ANTES
        .captures(&s[..iv.ini])
        .map(|c| c[1].to_lowercase());
    let depois = &s[iv.fim..];
    let taxa = iv.periodo.map(str::to_string);
    let depois = RE_QUALIFICADOR.find(depois).and_then(|m| {
        depois[..m.start()]
            .chars()
            .all(|c| c.is_whitespace() || c == ',')
            .then(|| {
                depois[m.end()..]
                    .split([',', ';', '.'])
                    .next()
                    .unwrap_or_default()
                    .trim()
                    .to_lowercase()
            })
    });
    let partes: Vec<String> = [antes, taxa, depois].into_iter().flatten().collect();
    (!partes.is_empty()).then(|| partes.join("; "))
}

fn estritamente_crescente(faixas: &[(&str, usize, Intervalo)]) -> bool {
    faixas.windows(2).all(|par| {
        let (ant, prox) = (&par[0].2, &par[1].2);
        let min_ok = match (ant.min, prox.min) {
            (Some(lo), Some(hi)) => lo.0 < hi.0,
            (None, Some(_)) => true,
            _ => false,
        };
        let max_ok = match (ant.max, prox.max) {
            (Some(lo), Some(hi)) => lo.0 < hi.0,
            (Some(_), None) => true,
            _ => false,
        };
        min_ok && max_ok
    })
}

#[expect(
    clippy::too_many_lines,
    reason = "varredura linear por dispositivo e agrupamento de faixas irmãs"
)]
pub fn analisar(n: &Norma) -> Vec<Achado> {
    let mut out = Vec::new();

    let mut por_disp = Vec::new();
    for d in &n.dispositivos {
        let Some(s) = n.corpo.get(d.linha - 1) else {
            continue;
        };
        if d.revogado
            || d.vetado
            || n.linhas_riscadas.contains(&d.linha)
            || n.linhas_citadas.contains(&d.linha)
        {
            continue;
        }
        let ivs = intervalos(s);
        for iv in &ivs {
            if iv.min.is_none() || iv.max.is_none() {
                continue;
            }
            if intervalo_vazio(iv.min, iv.max) {
                let formula = smt_restricao(iv);
                out.push(Achado {
                    smt2: certificado(&formula, None, "unsat"),
                    tipo: "condicao-impossivel",
                    linha: d.linha,
                    caminho: d.caminho.clone(),
                    trecho: s[iv.ini..iv.fim].to_string(),
                    grandeza: iv.g.nome(),
                    testemunha: None,
                    detalhe: format!(
                        "{} {} satisfaz {}",
                        iv.g.artigo_indefinido(),
                        iv.g.nome(),
                        descrever(iv)
                    ),
                });
            }
        }
        por_disp.push((d, ivs));
    }

    let mut grupos = BTreeMap::<_, Vec<(&str, usize, Intervalo)>>::new();
    for (d, ivs) in &por_disp {
        let (cam, linha) = (d.caminho.as_str(), d.linha);
        let Some((pai, ult)) = cam.rsplit_once('/') else {
            continue;
        };
        let nivel = ult.split(':').next().unwrap_or("");
        if nivel != "inc" && nivel != "ali" {
            continue;
        }
        let chave = (d.seg, pai, nivel);
        let s = &n.corpo[linha - 1];
        let inicio = s.char_indices().nth(90).map_or(s.len(), |(i, _)| i);
        let primeiro = ivs
            .iter()
            .find(|iv| iv.ini < inicio)
            .filter(|iv| ivs.iter().filter(|x| x.g == iv.g).count() == 1)
            .cloned();
        let iv = primeiro.unwrap_or(Intervalo {
            ini: 0,
            fim: 0,
            fim_periodo: 0,
            g: Grandeza::Valor,
            min: None,
            max: None,
            n_limites: 0,
            curta_data: false,
            periodo: None,
            periodo_por_sufixo: false,
        });
        grupos.entry(chave).or_default().push((cam, linha, iv));
    }
    for (_, v) in grupos {
        if v.len() < 2
            || v.iter()
                .any(|(_, _, iv)| iv.n_limites == 0 || iv.curta_data)
        {
            continue;
        }
        let g = v[0].2.g;
        let periodo0 = v[0].2.periodo;
        if v.iter()
            .any(|(_, _, iv)| iv.g != g || iv.periodo != periodo0)
        {
            continue;
        }
        if matches!(
            g,
            Grandeza::Dias | Grandeza::DiasUteis | Grandeza::Meses | Grandeza::Anos
        ) && v
            .iter()
            .any(|(_, linha, _)| RE_PENA_TEMPO.is_match(&n.corpo[*linha - 1]))
        {
            continue;
        }
        let qualificador_de =
            |(_, linha, iv): &(&str, usize, Intervalo)| qualificador(&n.corpo[*linha - 1], iv);
        let primeiro = qualificador_de(&v[0]);
        if v[1..]
            .iter()
            .any(|faixa| qualificador_de(faixa) != primeiro)
        {
            continue;
        }
        let consts: Vec<i64> = v
            .iter()
            .flat_map(|(_, _, iv)| [iv.min.map(|m| m.0), iv.max.map(|m| m.0)])
            .flatten()
            .collect();
        let (Some(&cmin), Some(&cmax)) = (consts.iter().min(), consts.iter().max()) else {
            continue;
        };
        if cmin == cmax {
            continue;
        }
        let bilaterais = v
            .iter()
            .filter(|(_, _, iv)| iv.min.is_some() && iv.max.is_some())
            .count();
        let pontas_ok = v.iter().all(|(_, _, iv)| match (iv.min, iv.max) {
            (Some(_), Some(_)) => true,
            (Some((m, _)), None) => m == cmax,
            (None, Some((m, _))) => m == cmin,
            (None, None) => false,
        });
        let v = if estritamente_crescente(&v) {
            v
        } else {
            let mut rev = v;
            rev.reverse();
            if estritamente_crescente(&rev) {
                rev
            } else {
                continue;
            }
        };
        if bilaterais == 0 || !pontas_ok {
            continue;
        }
        let fs: Vec<String> = v.iter().map(|(_, _, iv)| smt_restricao(iv)).collect();
        let linha = v.iter().map(|x| x.1).min().unwrap_or(v[0].1);
        let pai = v[0].0.rsplit_once('/').map_or("", |p| p.0).to_string();
        let resumo = v
            .iter()
            .map(|(c, _, iv)| format!("{}: {}", c.rsplit('/').next().unwrap_or(c), descrever(iv)))
            .collect::<Vec<_>>()
            .join("; ");

        let nenhum: Vec<String> = fs.iter().map(|f| format!("(not {f})")).collect();
        let nenhum_conj = format!("(and {})", nenhum.join(" "));
        for par in v.windows(2) {
            let Some((lo, hi)) = intervalo_buraco(par[0].2.max, par[1].2.min) else {
                continue;
            };
            if v.iter()
                .any(|(_, _, iv)| satisfaz_intervalo(lo, iv.min, iv.max))
            {
                continue;
            }
            let lacuna = format!(
                "(and (>= x {}) (<= x {}) {nenhum_conj})",
                smt_int(lo),
                smt_int(hi)
            );
            let w = Some(lo);
            let tam = hi.saturating_sub(lo).saturating_add(1);
            let descoberto = if g.feminino() { "coberta" } else { "coberto" };
            out.push(Achado {
                smt2: certificado(&lacuna, w, "sat"),
                tipo: if fronteira(g, tam) {
                    "faixas-lacuna-fronteira"
                } else {
                    "faixas-lacuna"
                },
                linha,
                caminho: pai.clone(),
                trecho: resumo.clone(),
                grandeza: g.nome(),
                testemunha: w.map(|w| g.formatar(w)),
                detalhe: format!(
                    "{} não {descoberto} por nenhuma faixa; tamanho da lacuna ≈ {}",
                    g.nome(),
                    tamanho(g, tam)
                ),
            });
        }
        for i in 0..fs.len() {
            for j in i + 1..fs.len() {
                let Some((lo, hi)) =
                    intervalo_intersecao(v[i].2.min, v[i].2.max, v[j].2.min, v[j].2.max)
                else {
                    continue;
                };
                let ambos = format!("(and {} {})", fs[i], fs[j]);
                let w = Some(lo);
                let tam = hi.saturating_sub(lo).saturating_add(1);
                out.push(Achado {
                    smt2: certificado(&ambos, w, "sat"),
                    tipo: if fronteira(g, tam) {
                        "faixas-sobreposicao-fronteira"
                    } else {
                        "faixas-sobreposicao"
                    },
                    linha: v[i].1,
                    caminho: format!("{} × {}", v[i].0, v[j].0),
                    trecho: resumo.clone(),
                    grandeza: g.nome(),
                    testemunha: w.map(|w| g.formatar(w)),
                    detalhe: format!(
                        "{} {} se enquadra em duas faixas; tamanho da sobreposição ≈ {}",
                        g.pronome_mesmo(),
                        g.nome(),
                        tamanho(g, tam)
                    ),
                });
            }
        }
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::estrutura::parse;

    #[test]
    fn faixas_certificam_a_menor_testemunha() {
        let norma = parse("Art. 1º Faixas de multa.\nI - de R$ 1,00 a R$ 10,00;\nII - superior a R$ 5,00 e até R$ 20,00;\nIII - de R$ 30,00 a R$ 40,00.");
        let achados = analisar(&norma);
        for (tipo, valor, centavos) in [
            ("faixas-lacuna", "R$ 20,01", 2001),
            ("faixas-sobreposicao", "R$ 5,01", 501),
        ] {
            let achado = achados.iter().find(|a| a.tipo == tipo).unwrap();
            assert_eq!(achado.testemunha.as_deref(), Some(valor));
            assert!(achado.smt2.contains(&format!("(assert (= x {centavos}))")));
        }
    }

    #[test]
    fn faixas_em_html_denso_no_decreto_goiano() {
        let texto = include_str!("../../../estaduais/GO/br-go-norma-105074.md");
        let denso: String = texto
            .lines()
            .filter(|l| !l.trim().is_empty())
            .flat_map(|l| ["<p>", l, "</p>"])
            .collect();
        let n = crate::estrutura::parse(&denso);
        assert!(!n.linhas_fonte.is_empty());
        let achados = analisar(&n);
        assert!(achados.iter().any(|a| a.caminho == "art:3"
            && a.tipo == "faixas-lacuna-fronteira"
            && n.linhas_fonte[a.linha - 1] == 1
            && a.trecho.contains("inc:4: > R$ 150.000,00")));
        let n = crate::estrutura::parse(texto);
        let linha_inc4 = texto
            .lines()
            .position(|l| l.starts_with("IV – superior a R$ 150.000,00"))
            .unwrap()
            + 1;
        assert!(analisar(&n).iter().any(|a| a.caminho == "art:3"
            && a.tipo == "faixas-lacuna-fronteira"
            && n.linhas_fonte.get(a.linha - 1).copied().unwrap_or(a.linha) <= linha_inc4
            && a.trecho.contains("inc:4: > R$ 150.000,00")));
    }

    #[test]
    fn condicao_impossivel_como_no_print() {
        let t = "Art. 1º Aplica-se o Formulário X se o exercício terminar em data posterior a 31 de dezembro de 1982 e anterior a 31 de dezembro de 1963.\n";
        let a = analisar(&parse(t));
        assert_eq!(a.len(), 1, "{a:?}");
        assert_eq!(a[0].tipo, "condicao-impossivel");
        assert!(a[0].detalhe.starts_with("nenhuma data"), "{}", a[0].detalhe);
        assert!(
            a[0].smt2.contains("(check-sat)") && a[0].smt2.contains("esperado: unsat"),
            "{}",
            a[0].smt2
        );
    }

    #[test]
    fn faixas() {
        let t = "Art. 1º A alíquota será:\n\nI - de 1% para receita até R$ 100.000,00;\n\nII - de 2% para receita superior a R$ 120.000,00 e até R$ 200.000,00;\n\nIII - de 3% para receita a partir de R$ 200.000,00.\n";
        let a = analisar(&parse(t));
        let tipos: Vec<_> = a.iter().map(|x| (x.tipo, x.testemunha.clone())).collect();
        assert!(
            tipos.iter().any(|(t, _)| *t == "faixas-lacuna"),
            "{tipos:?}"
        );
        assert!(
            tipos
                .iter()
                .any(|(t, w)| *t == "faixas-sobreposicao-fronteira"
                    && w.as_deref() == Some("R$ 200.000,00")),
            "{tipos:?}"
        );
    }

    #[test]
    fn lista_de_periodos_nao_e_contradicao() {
        let t = "Art. 1º Nos períodos de 12 de setembro de 2017 a 25 de outubro de 2017 e de 13 de novembro de 2017 a 15 de dezembro de 2017.\n";
        assert!(analisar(&parse(t)).is_empty());
    }

    #[test]
    fn lacuna_do_decreto_6819() {
        let t = "Art. 8º O valor será:\n\nI - até R$ 10.000,00: A;\n\nII - superior a R$ 10.000,00 e inferior a R$ 22.000,00: B;\n\nIII - superior a R$ 22.000,00 e inferior a R$ 60.000,00: C.\n";
        let a = analisar(&parse(t));
        assert!(
            a.iter().any(|x| x.tipo == "faixas-lacuna-fronteira"
                && x.testemunha.as_deref() == Some("R$ 22.000,00")),
            "{a:?}"
        );
    }

    #[test]
    fn incisos_do_anexo_nao_entram_na_faixa_do_corpo() {
        let t = concat!(
            "Art. 8o Serão beneficiários do PNHR os agricultores e trabalhadores rurais assim qualificados:\n",
            "I - Grupo 1: agricultores e trabalhadores rurais com renda bruta familiar anual de até R$ 10.000,00 (dez mil reais);\n",
            "II - Grupo 2: agricultores e trabalhadores rurais com renda bruta familiar anual superior a R$ 10.000,00 (dez mil reais) e inferior a R$ 22.000,00 (vinte e dois mil reais); e\n",
            "III - Grupo 3: agricultores e trabalhadores rurais com renda bruta familiar anual superior a R$ 22.000,00 (vinte e dois mil reais) e inferior a R$ 60.000,00 (sessenta mil reais).\n",
            "ANEXO ÚNICO\n",
            "Art. 1º A Secretaria de Estado da Segurança Pública – SSP é um órgão da administração direta do Poder Executivo do Estado de Goiás.\n",
            "Art. 8º Compete ao Conselho Estadual de Proteção a Vítimas e Testemunhas Ameaçadas no Estado de Goiás – CONDEL/PROVITA-GO.\n",
            "I – elaborar as diretrizes para a formulação, a implementação, a execução e a avaliação do Programa;\n",
        );
        let a = analisar(&parse(t));
        assert_eq!(a.len(), 1, "{a:?}");
        assert_eq!(a[0].tipo, "faixas-lacuna-fronteira");
        assert_eq!(a[0].testemunha.as_deref(), Some("R$ 22.000,00"));
    }

    #[test]
    fn faixas_corretas_nao_acusam() {
        let t = "Art. 1º A alíquota será:\n\nI - até R$ 100.000,00: 1%;\n\nII - acima de R$ 100.000,00 até R$ 200.000,00: 2%;\n\nIII - acima de R$ 200.000,00: 3%.\n";
        assert!(analisar(&parse(t)).is_empty());
    }

    #[test]
    fn milhoes_nao_vira_mil() {
        let ok = "Art. 1º Superior a R$ 500 mil e inferior a R$ 2 milhões.\n";
        assert!(
            analisar(&parse(ok))
                .iter()
                .all(|x| x.tipo != "condicao-impossivel"),
            "{:?}",
            analisar(&parse(ok))
        );
        let ruim = "Art. 1º Superior a R$ 2 milhões e inferior a R$ 500 mil.\n";
        let a = analisar(&parse(ruim));
        assert!(a.iter().any(|x| x.tipo == "condicao-impossivel"), "{a:?}");
        assert!(a[0].detalhe.starts_with("nenhum valor"), "{}", a[0].detalhe);
        assert_eq!(
            quantidade("R$ 1,5 milhão"),
            Some((Grandeza::Valor, 150_000_000))
        );
        assert_eq!(
            quantidade("R$ 2 milhões"),
            Some((Grandeza::Valor, 200_000_000))
        );
    }

    #[test]
    fn nao_superior_nao_inverte_o_sinal() {
        let t = "Art. 1º Não superior a R$ 10,00 e não inferior a R$ 20,00.\n";
        let a = analisar(&parse(t));
        assert!(a.iter().any(|x| x.tipo == "condicao-impossivel"), "{a:?}");
        let t = "Art. 1º Não superior a R$ 20,00 e não inferior a R$ 10,00.\n";
        assert!(analisar(&parse(t))
            .iter()
            .all(|x| x.tipo != "condicao-impossivel"));
    }

    #[test]
    fn limites_com_qualificadores_e_plurais() {
        let ivs = intervalos(
            "a vencer até o dia 31 de dezembro de 2030 deverão ser usufruídas até esta data",
        );
        assert_eq!(ivs[0].max, Some((dias(2030, 12, 31), true)));
        let ivs =
            intervalos("II - despesas de custeio não superiores a R$ 10.000,00 (dez mil reais)");
        assert_eq!(ivs[0].min, None);
        assert_eq!(ivs[0].max, Some((1_000_000, true)));
        for t in [
            "do dia 1º de janeiro de 2020 ao dia 10 de janeiro de 2020",
            "entre a data de 1º de janeiro de 2020 e o dia 10 de janeiro de 2020",
        ] {
            let ivs = intervalos(t);
            assert_eq!(ivs[0].min, Some((dias(2020, 1, 1), true)));
            assert_eq!(ivs[0].max, Some((dias(2020, 1, 10), true)));
        }
    }

    #[test]
    fn certifica_intervalo_bilateral_invertido() {
        let n = parse("Art. 2º\nV – o tempo de exercício na função de Supervisor Pedagógico e de Orientador Educacional prestado no órgão central ou regional de ensino no período de 1º de janeiro de 1997 a 31 de dezembro de 1979, desde que relacionado como integrante em projeto pedagógico;");
        let a = analisar(&n);
        assert_eq!(a.len(), 1, "{a:?}");
        assert_eq!(a[0].tipo, "condicao-impossivel");
        assert!(a[0].smt2.contains("esperado: unsat"));
        let t = "Art. 1º Valores de patrocínio entre R$ 5.000.001,00 (cinco milhões e um real) e R$ 10.000.00,00 (dez milhões de reais).";
        assert!(analisar(&parse(t)).is_empty());
    }

    #[test]
    fn mede_sobreposicao_acima_do_limite_anterior() {
        let a = intervalos("de R$ 1 trilhão a R$ 3 trilhões");
        let b = intervalos("superior a R$ 2 trilhões e inferior a R$ 4 trilhões");
        assert_eq!(
            intervalo_intersecao(a[0].min, a[0].max, b[0].min, b[0].max),
            Some((200_000_000_000_001, 300_000_000_000_000))
        );
        assert_eq!(tamanho(Grandeza::Data, 1), "1 dia");
        assert_eq!(tamanho(Grandeza::Data, 2), "2 dias");
    }

    #[test]
    fn operador_exige_fronteira_de_palavra() {
        let t = "Art. 1º Valores constantes de 1º de janeiro de 2020, abate R$ 10,00 e demais de R$ 5,00.\n";
        assert!(intervalos(t).is_empty(), "{:?}", intervalos(t));
        assert!(intervalos("Art. 1º Superior a CR$ 10,00 e a NCr$ 20,00.").is_empty());
        assert_eq!(intervalos("Art. 1º Superior a R$ 10,00.").len(), 1);
    }

    #[test]
    fn overflow_de_valor_nao_entra_em_panico() {
        assert_eq!(quantidade("R$ 99999999999999999,00"), None);
        assert_eq!(quantidade("R$ 100000 trilhões"), None);
        assert_eq!(
            quantidade("R$ 2 trilhões"),
            Some((Grandeza::Valor, 200_000_000_000_000))
        );
        let aberto = intervalos("superior a R$ 92.233.720.368.547.758,07");
        let fechado = intervalos("até R$ 92.233.720.368.547.758,07");
        assert_eq!(
            intervalo_intersecao(aberto[0].min, aberto[0].max, fechado[0].min, fechado[0].max),
            None
        );
    }

    #[test]
    fn ponto_decimal_e_unidade_composta() {
        assert_eq!(
            quantidade(
                "R$ 2.103.840.00 (dois milhões, cento e três mil, oitocentos e quarenta reais)"
            ),
            Some((Grandeza::Valor, 210_384_000))
        );
        assert_eq!(quantidade("R$ 10.000.00,00"), None);
        assert!(intervalos("até R$2.000/m²").is_empty());
        assert!(intervalos("até R$2.000 / m²").is_empty());
        assert!(intervalos("até R$2.000m²").is_empty());
        assert!(intervalos("até R$ 12,345").is_empty());
    }

    #[test]
    fn combina_todos_os_limites_unilaterais() {
        for op in [
            "inferior ou igual a",
            "não exceda",
            "não exceda a",
            "não exceder",
            "não ultrapasse",
            "não ultrapassar",
        ] {
            let ivs = intervalos(&format!(
                "superior ou igual a R$ 10 e {op} R$ 15 e superior a R$ 20 e inferior a R$ 30"
            ));
            assert_eq!(ivs.len(), 1, "{op}: {ivs:?}");
            assert_eq!(ivs[0].min, Some((2000, false)));
            assert_eq!(ivs[0].max, Some((1500, true)));
            assert_eq!(ivs[0].n_limites, 4);
        }
        let ivs = intervalos("superior a R$ 10 e superior a R$ 20 e inferior a R$ 15");
        assert_eq!(ivs[0].min, Some((2000, false)));
        assert_eq!(ivs[0].max, Some((1500, false)));
    }

    #[test]
    fn sujeitos_distintos_nao_formam_faixas_irmas() {
        for texto in [
            "Art. 1º A multa será:\nI - de R$ 1.000,00 a R$ 100.000,00, quando a infração for cometida por pessoa natural; ou\nII - de R$ 10.000,00 a R$ 10.000.000,00, quando a infração for cometida por pessoa jurídica.",
            "Art. 1º A multa será:\nI – de R$ 3.000,00 a R$ 5.000,00 aos infringentes primários;\nII – de R$ 5.000,00 a R$ 10.000,00 aos infringentes reincidentes.",
            "Art. 1º A multa será:\na) quando projeto de colonização, a multa simples variará de R$700,00 a R$1.400,00;\nb) quando projeto de loteamento, a multa simples variará de R$2.000,00 a R$4.000,00.",
        ] {
            assert!(analisar(&parse(texto)).is_empty(), "{texto}");
        }
    }

    #[test]
    fn niveis_da_mesma_escala_preservam_lacuna() {
        let t = "Art. 1º Multas:\nI – de R$ 1.000,00 até R$ 4.000,00, para infração de natureza leve;\nII – de R$ 4.001,00 até R$ 12.000,00, para infração de natureza grave; e\nIII – de R$ 12.001,00 até R$ 36.000,00, para infração de natureza gravíssima.";
        let a = analisar(&parse(t));
        assert_eq!(
            a.iter()
                .filter(|a| a.tipo == "faixas-lacuna-fronteira")
                .count(),
            2,
            "{a:?}"
        );
    }

    #[test]
    fn lacunas_adjacentes_sao_todas_reportadas() {
        let t = "Art. 1º A alíquota será:\n\nI - até R$ 10,00: A;\n\nII - superior a R$ 20,00 e até R$ 30,00: B;\n\nIII - a partir de R$ 50,00: C.\n";
        let a = analisar(&parse(t));
        let n = a.iter().filter(|x| x.tipo == "faixas-lacuna").count();
        assert_eq!(n, 2, "{a:?}");
    }

    #[test]
    fn ignora_revogado_e_agrupa_incisos_com_alinea() {
        let t = "Art. 1º Faixas:\n\nI - até R$ 100,00: A;\n\na) nota;\n\nII - superior a R$ 150,00 e até R$ 200,00: B;\n\nIII - a partir de R$ 200,00: C.\n";
        let a = analisar(&parse(t));
        assert!(a.iter().any(|x| x.tipo == "faixas-lacuna"), "{a:?}");

        let t = "Art. 1º Faixas:\n\nI - superior a R$ 0,00 e até R$ 100,00: A;\n\n~~II - superior a R$ 50,00 e até R$ 150,00: antigo;~~\n\nII - superior a R$ 100,00 e até R$ 200,00: B.\n";
        let a = analisar(&parse(t));
        assert!(a.iter().all(|x| !x.tipo.contains("sobreposicao")), "{a:?}");

        let t = "Art. 1º Faixas:\n\nI - superior a R$ 0,00 e até R$ 100,00: A;\n\nII - superior a R$ 50,00 e até R$ 150,00: (Revogado);\n\nIII - superior a R$ 100,00 e até R$ 200,00: B.\n";
        let a = analisar(&parse(t));
        assert!(a.iter().all(|x| !x.tipo.contains("sobreposicao")), "{a:?}");
    }

    #[test]
    fn percentuais_impossiveis_e_faixas() {
        let t = "Art. 1º Aplica-se quando o teor for superior a 50% e inferior a 20%.\n";
        let a = analisar(&parse(t));
        assert_eq!(a.len(), 1, "{a:?}");
        assert_eq!(a[0].tipo, "condicao-impossivel");
        assert_eq!(a[0].grandeza, "percentual");
        assert!(a[0].smt2.contains("(> x 5000)") && a[0].smt2.contains("(< x 2000)"));

        let t = "Art. 1º Alíquotas:\n\nI - até 10%: faixa A;\n\nII - de 15 a 30%: faixa B;\n\nIII - a partir de 30%: faixa C.\n";
        let a = analisar(&parse(t));
        assert!(
            a.iter()
                .any(|x| x.tipo == "faixas-lacuna" && x.testemunha.as_deref() == Some("10,01%")),
            "{a:?}"
        );
        assert!(
            a.iter().any(|x| x.tipo == "faixas-sobreposicao-fronteira"
                && x.testemunha.as_deref() == Some("30%")),
            "{a:?}"
        );
    }

    #[test]
    fn percentuais_cabecalho_tabela_e_taxas_distintas_nao_falsificam() {
        let t = "Art. 1º Tabela: Inferior a 40% Igual ou superior a 40% e inferior a 60% Igual ou superior a 60%.\n";
        assert!(analisar(&parse(t)).is_empty());

        let t = "Art. 1º A alíquota será reduzida de 20% a 10%.\n";
        assert!(analisar(&parse(t)).is_empty());

        let t = "Art. 1º Juros:\n\nI - de 1% a 2% ao mês;\n\nII - de 10% a 20% ao ano.\n";
        assert!(analisar(&parse(t)).is_empty());

        let t = "Art. 1º Taxa de até 10%/ano e superior a 20%/mês.\n";
        assert!(analisar(&parse(t)).is_empty());

        let t = "Art. 1º Bônus:\n\nI - para antecipações iguais ou superiores a 40% e inferiores a 60%: 30%;\n\nII - para antecipações iguais ou superiores a 60% e inferiores a 80%: 40%;\n\nIII - para antecipações iguais ou superiores a 80%: 50%.\n";
        assert!(analisar(&parse(t)).is_empty());
    }

    #[test]
    fn prazos_idades_e_salarios_minimos() {
        let t = "Art. 1º Prazo superior a 60 (sessenta) dias e inferior a 30 (trinta) dias.\n";
        let a = analisar(&parse(t));
        assert_eq!(a.len(), 1, "{a:?}");
        assert_eq!(a[0].tipo, "condicao-impossivel");
        assert_eq!(a[0].grandeza, "prazo em dias");
        assert!(a[0].smt2.contains("(> x 60)") && a[0].smt2.contains("(< x 30)"));

        let t = "Art. 1º Prazo:\n\nI - até 10 dias úteis: fase 1;\n\nII - de 15 a 30 dias úteis: fase 2;\n\nIII - acima de 30 dias úteis: fase 3.\n";
        let a = analisar(&parse(t));
        assert_eq!(a.len(), 1, "{a:?}");
        assert_eq!(a[0].tipo, "faixas-lacuna");
        assert_eq!(a[0].testemunha.as_deref(), Some("11 dias úteis"));

        let t = "Art. 1º Idades:\n\nI - até 12 anos: infantil;\n\nII - de 14 a 17 anos: juvenil;\n\nIII - acima de 17 anos: adulto.\n";
        let a = analisar(&parse(t));
        assert_eq!(a.len(), 1, "{a:?}");
        assert_eq!(a[0].tipo, "faixas-lacuna-fronteira");
        assert_eq!(a[0].testemunha.as_deref(), Some("13 anos"));

        let t = "Art. 1º Renda familiar:\n\nI - até 2 salários mínimos: isento;\n\nII - de 3 a 5 salários mínimos: reduzido;\n\nIII - acima de 5 salários mínimos: integral.\n";
        let a = analisar(&parse(t));
        assert_eq!(a.len(), 1, "{a:?}");
        assert_eq!(a[0].tipo, "faixas-lacuna-fronteira");
        assert_eq!(a[0].testemunha.as_deref(), Some("2,01 salários mínimos"));

        let t = "Art. 1º Renda superior a 5 salários-mínimos e inferior a 2 salários mínimos.\n";
        let a = analisar(&parse(t));
        assert_eq!(a.len(), 1, "{a:?}");
        assert_eq!(a[0].tipo, "condicao-impossivel");
        assert!(a[0].smt2.contains("(> x 500)") && a[0].smt2.contains("(< x 200)"));
    }

    #[test]
    fn prazos_filtros_de_falso_positivo() {
        for texto in [
            "Art. 1º Convocar de 45 a 30 dias antes do término do mandato.\n",
            "Art. 1º Despesas do exercício fiscal de 2027 até 30 dias da sanção.\n",
            "Art. 1º Acima de 30 Até 10 dias do auto.\n",
            "Art. 1º Pena de 30 a 10 dias-multa.\n",
            "Art. 1º Prazo superior a 10 dias úteis e inferior a 10 dias.\n",
            "Art. 1º Se da violência resulta:\nI - lesão grave, pena de reclusão de 7 a 18 anos;\nII - morte, pena de reclusão de 24 a 30 anos.\n",
            "Art. 1º Frequência escolar:\na) 60%, de 4 anos a 6 anos de idade incompletos;\nb) 75%, de 6 anos a 18 anos de idade incompletos.\n",
        ] {
            assert!(analisar(&parse(texto)).is_empty(), "{texto}");
        }
    }

    #[test]
    fn datas_mesmo_mes_mesmo_ano_e_virada() {
        let t = "Art. 1º No período entre os dias 25 e 10 de outubro de 2020.\n";
        let a = analisar(&parse(t));
        assert_eq!(a.len(), 1, "{a:?}");
        assert_eq!(a[0].tipo, "condicao-impossivel");
        assert_eq!(a[0].grandeza, "data");

        let t = "Art. 1º Vigente desde 1º/01/2021 até 31/12/2020.\n";
        let a = analisar(&parse(t));
        assert_eq!(a.len(), 1, "{a:?}");
        assert_eq!(a[0].tipo, "condicao-impossivel");

        let t = "Art. 1º Recesso de 20 de dezembro a 20 de janeiro de 2020.\n";
        assert!(analisar(&parse(t)).is_empty());

        let t = "Art. 1º Revezamento:\n\nI - a primeira de 19 a 23 de dezembro de 2016;\n\nII - a segunda de 26 a 30 de dezembro de 2016.\n";
        assert!(analisar(&parse(t)).is_empty());

        let t = "Art. 1º Contratos:\n\nI - no período de 20 de junho de 1995 a 31 de dezembro de 1997;\n\nII - no período de 2 de janeiro de 1998 a 30 de junho de 2000.\n";
        let a = analisar(&parse(t));
        assert_eq!(a.len(), 1, "{a:?}");
        assert_eq!(a[0].tipo, "faixas-lacuna-fronteira");
        assert_eq!(a[0].testemunha.as_deref(), Some("01/01/1998"));
    }

    #[test]
    fn faixas_decrescentes_e_consequencia_em_outra_grandeza() {
        let t = "Art. 1º Alíquota:\n\nI - acima de 50%: A;\n\nII - de 25% a 50%: B;\n\nIII - até 20%: C.\n";
        let a = analisar(&parse(t));
        assert_eq!(a.len(), 1, "{a:?}");
        assert_eq!(a[0].tipo, "faixas-lacuna");
        assert_eq!(a[0].testemunha.as_deref(), Some("20,01%"));

        let t = "Art. 1º Multas:\n\nI - até R$ 1.000,00, com prazo de até 30 dias;\n\nII - de R$ 2.000,00 a R$ 5.000,00, com prazo de até 60 dias;\n\nIII - acima de R$ 5.000,00, com prazo de até 90 dias.\n";
        let a = analisar(&parse(t));
        assert_eq!(a.len(), 1, "{a:?}");
        assert_eq!(a[0].tipo, "faixas-lacuna");
        assert_eq!(a[0].testemunha.as_deref(), Some("R$ 1.000,01"));
    }

    #[test]
    fn periodicidade_distinta_nao_gera_falso_positivo_e_mesma_periodicidade_detecta() {
        for texto in [
            "Art. 1º Férias:\n\nI - de 10 a 20 dias: A;\n\nII - de 25 a 30 dias por ano: B.\n",
            "Art. 1º Licença superior a 30 dias e inferior a 20 dias por ano.\n",
            "Art. 1º Juros:\n\nI - taxa mensal de 1% a 2%: A;\n\nII - taxa anual de 3% a 4%: B.\n",
            "Art. 1º Juros superiores a 5% ao mês e inferiores a 2% ao ano.\n",
        ] {
            assert!(
                analisar(&parse(texto)).is_empty(),
                "não deveria acusar periodicidades distintas: {texto}"
            );
        }

        // Mesma periodicidade explícita continua sendo detectada e certificada.
        let t_mesma_faixa =
            "Art. 1º Juros:\n\nI - taxa mensal de 1% a 2%: A;\n\nII - taxa mensal de 3% a 4%: B.\n";
        let a = analisar(&parse(t_mesma_faixa));
        assert_eq!(a.len(), 1, "{a:?}");
        assert_eq!(a[0].tipo, "faixas-lacuna-fronteira");
        assert_eq!(a[0].testemunha.as_deref(), Some("2,01%"));

        let t_mesma_cond = "Art. 1º Taxa mensal superior a 5% e inferior a 2%.\n";
        let a2 = analisar(&parse(t_mesma_cond));
        assert_eq!(a2.len(), 1, "{a2:?}");
        assert_eq!(a2[0].tipo, "condicao-impossivel");

        let t_mesmo_sufixo = "Art. 1º Juros superiores a 5% ao mês e inferiores a 2% ao mês.\n";
        let a3 = analisar(&parse(t_mesmo_sufixo));
        assert_eq!(a3.len(), 1, "{a3:?}");
        assert_eq!(a3[0].tipo, "condicao-impossivel");
    }
}
