use crate::nucleo;
use regex::Regex;
use serde::{Deserialize, Serialize};
use std::collections::HashMap;
use std::sync::LazyLock;

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum PrecisaoData {
    Exata,
    /// Dia calculado a partir da data de sanção porque a publicação no DOU não
    /// está comprovada no texto. O dia existe, mas não é uma data oficial exata.
    Estimada,
    Ano,
    Desconhecido,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct DataJuridica {
    pub dia: Option<i64>,
    pub data: Option<String>,
    pub precisao: PrecisaoData,
    pub origem: String,
    pub expressao_literal: Option<String>,
    pub fundamento: Option<String>,
}

impl DataJuridica {
    pub fn desconhecida(origem: &str) -> Self {
        Self {
            dia: None,
            data: None,
            precisao: PrecisaoData::Desconhecido,
            origem: origem.into(),
            expressao_literal: None,
            fundamento: None,
        }
    }

    pub fn exata(
        dia: i64,
        origem: &str,
        expressao: Option<String>,
        fundamento: Option<String>,
    ) -> Self {
        Self {
            dia: Some(dia),
            data: Some(nucleo::iso(dia)),
            precisao: PrecisaoData::Exata,
            origem: origem.into(),
            expressao_literal: expressao,
            fundamento,
        }
    }

    pub fn estimada(
        dia: i64,
        origem: &str,
        expressao: Option<String>,
        fundamento: Option<String>,
    ) -> Self {
        Self {
            dia: Some(dia),
            data: Some(nucleo::iso(dia)),
            precisao: PrecisaoData::Estimada,
            origem: origem.into(),
            expressao_literal: expressao,
            fundamento,
        }
    }

    pub fn ano(
        ano: i64,
        origem: &str,
        expressao: Option<String>,
        fundamento: Option<String>,
    ) -> Self {
        let dia = nucleo::dias(ano, 1, 1);
        Self {
            dia: Some(dia),
            data: Some(nucleo::iso(dia)),
            precisao: PrecisaoData::Ano,
            origem: origem.into(),
            expressao_literal: expressao,
            fundamento,
        }
    }
}

pub fn parse_iso(s: &str) -> Option<i64> {
    let mut p = s.split('-');
    let a = p.next()?.parse().ok()?;
    let m = p.next()?.parse().ok()?;
    let d = p.next()?.parse().ok()?;
    if p.next().is_some() || !nucleo::data_valida(a, m, d) {
        return None;
    }
    Some(nucleo::dias(a as i64, m as i64, d as i64))
}

fn mes_num(s: &str) -> Option<i64> {
    let s = s.to_lowercase().replace('ç', "c");
    [
        "janeiro",
        "fevereiro",
        "marco",
        "abril",
        "maio",
        "junho",
        "julho",
        "agosto",
        "setembro",
        "outubro",
        "novembro",
        "dezembro",
    ]
    .iter()
    .position(|m| *m == s)
    .map(|p| p as i64 + 1)
}

static RE_DATA_NUM: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"(\d{1,2})(?:º|°)?\s*[\./]\s*(\d{1,2})\s*[\./]\s*(\d{4})").unwrap()
});
static RE_DATA_EXT: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"(?i)(\d{1,2})(?:º|°)?\s+de\s+([[:alpha:]çÇ]+)\s+de\s+(\d{4})").unwrap()
});
static RE_LINK_MD: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"\[([^\]]+)\]\([^)]+\)").unwrap());
static RE_ENTRA: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"(?i)\bentra(?:rá)?\s+em\s+vigor\b").unwrap());
static RE_EFEITOS: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"(?i)\bproduz(?:irá)?\s+efeitos\b").unwrap());
static RE_N_DIAS: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(concat!(
        r"(?i)(?:(?:decorridos|após|apos)\s+(?:até\s+)?(\d+)\s*(?:\([^)]*\))?\s+dias",
        r"|(\d+)\s*(?:\([^)]*\))?\s+dias\s+(?:após|apos))"
    ))
    .unwrap()
});
static RE_N_MESES: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(concat!(
        r"(?i)(?:(?:decorridos|após|apos)\s+(?:até\s+)?(\d+)\s*(?:\([^)]*\))?\s+m[eê]s(?:es)?",
        r"|(\d+)\s*(?:\([^)]*\))?\s+m[eê]s(?:es)?\s+(?:após|apos))"
    ))
    .unwrap()
});
static RE_N_ANOS: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(concat!(
        r"(?i)(?:(?:decorridos|após|apos)\s+(?:até\s+)?(\d+)\s*(?:\([^)]*\))?\s+anos?",
        r"|(\d+)\s*(?:\([^)]*\))?\s+anos?\s+(?:após|apos))"
    ))
    .unwrap()
});
static RE_ANO_SO: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"(?i)\bem\s+(\d{4})\b").unwrap());

fn numero_capturado(c: &regex::Captures) -> Option<i64> {
    (1..=2)
        .filter_map(|i| c.get(i))
        .next()?
        .as_str()
        .parse()
        .ok()
}

pub fn data_numerica(s: &str) -> Option<(i64, String)> {
    if let Some(c) = RE_DATA_NUM.captures(s) {
        let d: i64 = c[1].trim_end_matches(['º', '°']).trim().parse().ok()?;
        let m: i64 = c[2].parse().ok()?;
        let a: i64 = c[3].parse().ok()?;
        if nucleo::data_valida(a as u32, m as u32, d as u32) {
            return Some((nucleo::dias(a, m, d), c[0].to_string()));
        }
    }
    if let Some(c) = RE_DATA_EXT.captures(s) {
        let d: i64 = c[1].parse().ok()?;
        let m = mes_num(&c[2])?;
        let a: i64 = c[3].parse().ok()?;
        if nucleo::data_valida(a as u32, m as u32, d as u32) {
            return Some((nucleo::dias(a, m, d), c[0].to_string()));
        }
    }
    None
}

fn texto_sem_links(texto: &str) -> String {
    RE_LINK_MD.replace_all(texto, "$1").replace("\r\n", "\n")
}

/// Publicação oficial do ato. O primeiro "DOU de" do arquivo costuma pertencer
/// a uma nota de veto ou alteração; só vale a linha editorial de publicação,
/// preferindo o rodapé "este texto não substitui o publicado no DOU". Sem essa
/// prova, a data da sanção é uma estimativa e nunca é rotulada como DOU.
pub fn data_publicacao(texto: &str, meta: &HashMap<String, String>) -> DataJuridica {
    let limpo = texto_sem_links(texto);
    let mut linhas: Vec<&str> = limpo.lines().collect();
    linhas.reverse();
    for ln in linhas {
        let lower = ln.to_lowercase();
        if !lower.contains("dou") {
            continue;
        }
        let nota_de_alteracao = [
            "redação dada",
            "redacao dada",
            "incluído",
            "incluido",
            "acrescido",
            "revogado",
            "vetado",
            "convertida",
        ]
        .iter()
        .any(|x| lower.contains(x));
        let rodape = lower.contains("não substitui") || lower.contains("nao substitui");
        let publicacao_simples = lower.contains("publicado no dou")
            || lower.contains("publicada no dou")
            || lower.trim_start().starts_with("dou de");
        if !(rodape || (publicacao_simples && !nota_de_alteracao)) {
            continue;
        }
        if let Some(pos) = lower.find("dou") {
            if let Some((dia, lit)) = data_numerica(&ln[pos..]) {
                return DataJuridica::exata(dia, "dou-publicacao", Some(lit), None);
            }
        }
    }
    if let Some(d) = meta.get("norma_data").and_then(|s| parse_iso(s)) {
        return DataJuridica::estimada(
            d,
            "estimada-sancao-sem-dou",
            meta.get("norma_data").cloned(),
            None,
        );
    }
    DataJuridica::desconhecida("desconhecido")
}

#[derive(Clone, Debug)]
pub struct RegraVigencia {
    pub publicacao: DataJuridica,
    pub inicio: DataJuridica,
    pub efeitos: Option<DataJuridica>,
    pub clausula: Option<String>,
}

fn calculada(
    publi: &DataJuridica,
    dia: i64,
    literal: Option<String>,
    fundamento: Option<String>,
) -> DataJuridica {
    let mut out = DataJuridica::exata(dia, &publi.origem.clone(), literal, fundamento);
    out.precisao = publi.precisao.clone();
    if publi.precisao != PrecisaoData::Exata {
        out.origem = publi.origem.clone();
    } else {
        out.origem = publi.origem.clone();
    }
    out
}

fn numerais_por_extenso(s: &str) -> String {
    let mut out = s.to_string();
    for (extenso, n) in [
        ("vinte e quatro", "24"),
        ("vinte e três", "23"),
        ("vinte e dois", "22"),
        ("vinte e um", "21"),
        ("vinte", "20"),
        ("dezoito", "18"),
        ("dezessete", "17"),
        ("dezesseis", "16"),
        ("quinze", "15"),
        ("catorze", "14"),
        ("treze", "13"),
        ("doze", "12"),
        ("onze", "11"),
        ("dez", "10"),
        ("nove", "9"),
        ("oito", "8"),
        ("sete", "7"),
        ("seis", "6"),
        ("cinco", "5"),
        ("quatro", "4"),
        ("três", "3"),
        ("dois", "2"),
        ("um", "1"),
    ] {
        // Quando o numeral já vem em algarismos seguido de parênteses —
        // "1 (um) mês" — preservar o extenso evita duplicar o número antes do
        // regex. A conversão serve à forma inteiramente por extenso, como
        // "vinte e quatro meses".
        out = out.replace(&format!(" {extenso} "), &format!(" {n} "));
    }
    out
}

fn calcular_inicio(
    publi: &DataJuridica,
    clausula: &str,
    fundamento: Option<String>,
) -> (DataJuridica, Option<DataJuridica>) {
    let Some(pub_dia) = publi.dia else {
        return (DataJuridica::desconhecida("desconhecido"), None);
    };
    let c = numerais_por_extenso(&clausula.to_lowercase());
    let literal = Some(clausula.trim().to_string());
    if c.contains("na data de sua publicação")
        || c.contains("na data da sua publicação")
        || c.contains("na data de publicação")
    {
        return (
            DataJuridica::exata(pub_dia, "literal", literal, fundamento),
            calcular_efeitos(publi, clausula, None),
        );
    }
    if let Some(x) = RE_N_DIAS.captures(&c).and_then(|c| numero_capturado(&c)) {
        let ini = nucleo::vacatio_dias(pub_dia, x);
        return (
            calculada(publi, ini, literal, fundamento),
            calcular_efeitos(publi, clausula, None),
        );
    }
    if let Some(x) = RE_N_MESES.captures(&c).and_then(|c| numero_capturado(&c)) {
        let ini = nucleo::inicio_apos_meses_dia(pub_dia, x);
        return (
            calculada(publi, ini, literal, fundamento),
            calcular_efeitos(publi, clausula, None),
        );
    }
    if let Some(x) = RE_N_ANOS.captures(&c).and_then(|c| numero_capturado(&c)) {
        let ini = nucleo::inicio_apos_anos_dia(pub_dia, x);
        return (
            calculada(publi, ini, literal, fundamento),
            calcular_efeitos(publi, clausula, None),
        );
    }
    if let Some((dia, _)) = data_numerica(&c) {
        return (
            DataJuridica::exata(dia, "literal", literal, fundamento),
            calcular_efeitos(publi, clausula, None),
        );
    }
    if let Some(a) = RE_ANO_SO
        .captures(&c)
        .and_then(|c| c[1].parse::<i64>().ok())
    {
        return (
            DataJuridica::ano(a, "literal-ano", literal, fundamento),
            calcular_efeitos(publi, clausula, None),
        );
    }
    if c.contains("produz") && c.contains("efeitos") {
        return (
            DataJuridica::exata(pub_dia, "literal", literal.clone(), fundamento.clone()),
            Some(DataJuridica::desconhecida("condicao-nao-computavel")),
        );
    }
    (DataJuridica::desconhecida("condicao-nao-computavel"), None)
}

fn calcular_efeitos(
    publi: &DataJuridica,
    texto: &str,
    fundamento: Option<String>,
) -> Option<DataJuridica> {
    let lower = numerais_por_extenso(&texto.to_lowercase());
    if !(lower.contains("produz") && lower.contains("efeitos")) {
        return None;
    }
    let pub_dia = publi.dia?;
    let literal = Some(texto.trim().to_string());
    if let Some(x) = RE_N_DIAS
        .captures(&lower)
        .and_then(|c| numero_capturado(&c))
    {
        return Some(calculada(
            publi,
            nucleo::vacatio_dias(pub_dia, x),
            literal,
            fundamento,
        ));
    }
    if let Some(x) = RE_N_MESES
        .captures(&lower)
        .and_then(|c| numero_capturado(&c))
    {
        return Some(calculada(
            publi,
            nucleo::inicio_apos_meses_dia(pub_dia, x),
            literal,
            fundamento,
        ));
    }
    if let Some(x) = RE_N_ANOS
        .captures(&lower)
        .and_then(|c| numero_capturado(&c))
    {
        return Some(calculada(
            publi,
            nucleo::inicio_apos_anos_dia(pub_dia, x),
            literal,
            fundamento,
        ));
    }
    let pos = lower.find("produz").unwrap_or(0);
    if let Some((dia, lit)) = data_numerica(&lower[pos..]) {
        return Some(DataJuridica::exata(dia, "literal", Some(lit), fundamento));
    }
    if let Some(a) = RE_ANO_SO
        .captures(&lower[pos..])
        .and_then(|c| c[1].parse::<i64>().ok())
    {
        return Some(DataJuridica::ano(a, "literal-ano", literal, fundamento));
    }
    Some(DataJuridica::desconhecida("condicao-nao-computavel"))
}

fn janela_depois_da_linha(linhas: &[&str], i: usize) -> String {
    let mut out = Vec::new();
    for (j, ln) in linhas.iter().enumerate().skip(i) {
        let t = ln.trim();
        if j > i
            && (t.to_lowercase().starts_with("brasília")
                || t.to_lowercase().starts_with("brasilia")
                || t.starts_with("Art.")
                || t.starts_with("Artigo"))
        {
            break;
        }
        out.push(t);
    }
    out.join(" ")
}

fn clausulas(texto: &str, re: &LazyLock<Regex>) -> Vec<String> {
    let limpo = texto_sem_links(texto);
    let linhas: Vec<&str> = limpo.lines().collect();
    let mut out = Vec::new();
    for (i, ln) in linhas.iter().enumerate() {
        if re.is_match(ln) {
            let janela = janela_depois_da_linha(&linhas, i);
            if !janela.trim().is_empty() {
                out.push(janela);
            }
        }
    }
    out
}

pub fn inicio_de_clausula(
    publi: &DataJuridica,
    clausula: &str,
    fundamento: Option<String>,
) -> DataJuridica {
    calcular_inicio(publi, clausula, fundamento).0
}

pub fn vigencia_padrao(
    texto: &str,
    meta: &HashMap<String, String>,
    fundamento: Option<String>,
) -> RegraVigencia {
    let publicacao = data_publicacao(texto, meta);
    let candidatas = clausulas(texto, &RE_ENTRA);
    let mut clausula = None;
    let mut inicio = DataJuridica::desconhecida("condicao-nao-computavel");
    let mut efeitos = None;
    // Todas as ocorrências são candidatas. Escolhe-se a primeira computável de
    // trás para frente (a cláusula final da própria norma), sem descartar as
    // anteriores nem exigir espaço depois de "em vigor" — incisos vêm após ':'.
    for c in candidatas.iter().rev() {
        let (x, e) = calcular_inicio(&publicacao, c, fundamento.clone());
        if clausula.is_none() {
            clausula = Some(c.clone());
            inicio = x.clone();
            efeitos = e.clone();
        }
        if x.origem != "condicao-nao-computavel" {
            clausula = Some(c.clone());
            inicio = x;
            efeitos = e;
            break;
        }
    }
    if candidatas.is_empty() {
        inicio = match publicacao.dia {
            Some(d) => {
                let mut x = DataJuridica::estimada(
                    nucleo::vacatio_dias(d, 45),
                    "lindb-art1-padrao",
                    None,
                    fundamento.clone(),
                );
                x.precisao = publicacao.precisao.clone();
                x
            }
            None => DataJuridica::desconhecida("desconhecido"),
        };
    }
    if efeitos.is_none() {
        for c in clausulas(texto, &RE_EFEITOS).iter().rev() {
            if let Some(e) = calcular_efeitos(&publicacao, c, fundamento.clone()) {
                efeitos = Some(e);
                break;
            }
        }
    }
    RegraVigencia {
        publicacao,
        inicio,
        efeitos,
        clausula,
    }
}

/// Recalcula uma regra cuja publicação foi comprovada por nota da consolidação
/// (por exemplo, "publicada no DOU de 17/9/2025"), mantendo a cláusula original.
pub fn recalcular_com_publicacao(regra: &RegraVigencia, publicacao: DataJuridica) -> RegraVigencia {
    let mut nova = regra.clone();
    nova.publicacao = publicacao;
    if let Some(c) = regra.clausula.clone() {
        let fundamento = regra.inicio.fundamento.clone();
        let (inicio, efeitos) = calcular_inicio(&nova.publicacao, &c, fundamento);
        nova.inicio = inicio;
        if efeitos.is_some() {
            nova.efeitos = efeitos;
        }
    }
    nova
}

pub fn datas_na_nota(
    nota: &str,
    publicacao_padrao: Option<i64>,
) -> (Option<DataJuridica>, Option<DataJuridica>) {
    let limpo = texto_sem_links(nota);
    let lower = limpo.to_lowercase();
    let mut publi = None;
    let mut efeitos = None;
    if let Some(pos) = lower.find("dou") {
        if let Some((dia, lit)) = data_numerica(&limpo[pos..]) {
            publi = Some(DataJuridica::exata(
                dia,
                "dou-informado-na-consolidacao",
                Some(lit),
                None,
            ));
        }
    }
    let gatilho = lower
        .find("produz")
        .or_else(|| lower.find("em vigor"))
        .unwrap_or(0);
    if (lower.contains("produz") && lower.contains("efeitos")) || lower.contains("em vigor") {
        let trecho = &limpo[gatilho..];
        let base = DataJuridica {
            dia: publi.as_ref().and_then(|p| p.dia).or(publicacao_padrao),
            data: None,
            precisao: publi
                .as_ref()
                .map(|p| p.precisao.clone())
                .unwrap_or(PrecisaoData::Estimada),
            origem: publi
                .as_ref()
                .map(|p| p.origem.clone())
                .unwrap_or_else(|| "publicacao-padrao-da-norma".into()),
            expressao_literal: None,
            fundamento: None,
        };
        if let Some(mut e) = calcular_efeitos(&base, trecho, None) {
            if e.origem == "condicao-nao-computavel" {
                e.origem = "condicao-nao-computavel".into();
            }
            efeitos = Some(e);
        } else if lower.contains("em vigor") {
            let mut regra = RegraVigencia {
                publicacao: base,
                inicio: DataJuridica::desconhecida("desconhecido"),
                efeitos: None,
                clausula: Some(trecho.into()),
            };
            let (x, e) = calcular_inicio(&regra.publicacao, trecho, None);
            regra.inicio = x;
            regra.efeitos = e;
            let _ = regra;
        }
    }
    (publi, efeitos)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn meta(data: &str) -> HashMap<String, String> {
        HashMap::from([("norma_data".into(), data.into())])
    }

    #[test]
    fn vacatio_em_dias_fallback_e_marcado_como_estimado() {
        let texto = "Art. 2º Esta Lei entra em vigor após decorridos 180 (cento e oitenta) dias de sua publicação oficial.";
        let r = vigencia_padrao(texto, &meta("2025-09-16"), None);
        assert_eq!(r.publicacao.data.as_deref(), Some("2025-09-16"));
        assert_eq!(r.publicacao.precisao, PrecisaoData::Estimada);
        assert_eq!(r.inicio.data.as_deref(), Some("2026-03-15"));
        assert_eq!(r.inicio.origem, "estimada-sancao-sem-dou");
    }

    #[test]
    fn dou_do_rodape_vence_e_dou_de_nota_e_ignorado() {
        let texto = "Art. 1º X. [(Inciso acrescido pela Lei nº 1, vetado e publicado no DOU de 20/12/2019)](x)\nArt. 2º Esta Lei entra em vigor na data de sua publicação.\nEste texto não substitui o publicado no DOU de 1º.4.2021 - Edição extra-F";
        let r = vigencia_padrao(texto, &meta("2021-04-01"), None);
        assert_eq!(r.publicacao.origem, "dou-publicacao");
        assert_eq!(r.publicacao.data.as_deref(), Some("2021-04-01"));
        assert_eq!(r.inicio.data.as_deref(), Some("2021-04-01"));
    }

    #[test]
    fn dois_pontos_incisos_e_meses_seguem_lei_810_e_lc95() {
        let texto = "Art. 65. Esta Lei entra em vigor:\n\nI - dia 28 de dezembro de 2018, quanto aos arts. 55-A e 55-B; e\n\nII - 24 (vinte e quatro) meses após a data de sua publicação, quanto aos demais artigos.\n\nBrasília, 14 de agosto de 2018.";
        let r = vigencia_padrao(texto, &meta("2018-08-14"), None);
        assert_eq!(r.inicio.data.as_deref(), Some("2020-08-15"));
        assert_ne!(r.inicio.origem, "lindb-art1-padrao");
    }

    #[test]
    fn mes_sem_dia_igual_termina_no_primeiro_do_mes_seguinte_e_vigor_depois() {
        // Lei 810/1949, arts. 2º e 3º; LC 95/1998, art. 8º, §1º por analogia.
        let texto = "Art. 3º Esta Lei entra em vigor após decorridos 1 (um) mês da data de sua publicação oficial.";
        let r = vigencia_padrao(texto, &meta("2021-01-31"), None);
        assert_eq!(r.inicio.data.as_deref(), Some("2021-03-02"));
    }

    #[test]
    fn lindb_so_sem_clausula_de_vigencia_e_ano_solto_tem_precisao_de_ano() {
        let r = vigencia_padrao("Art. 1º Texto.", &meta("2020-01-01"), None);
        assert_eq!(r.inicio.data.as_deref(), Some("2020-02-15"));
        assert_eq!(r.inicio.origem, "lindb-art1-padrao");
        let r = vigencia_padrao(
            "Art. 9º Esta Lei entra em vigor em 2027.",
            &meta("2026-01-01"),
            None,
        );
        assert_eq!(r.inicio.precisao, PrecisaoData::Ano);
    }

    #[test]
    fn efeitos_em_frase_separada_da_clausula_de_vigencia() {
        let texto = "Art. 8º Esta Lei entra em vigor na data de sua publicação.\nArt. 9º Esta Lei produz efeitos após decorridos 180 (cento e oitenta) dias de sua publicação oficial.";
        let r = vigencia_padrao(texto, &meta("2025-09-16"), None);
        assert_eq!(r.inicio.data.as_deref(), Some("2025-09-16"));
        assert_eq!(
            r.efeitos.as_ref().and_then(|e| e.data.as_deref()),
            Some("2026-03-15")
        );
    }

    #[test]
    fn nota_separa_dou_e_efeitos() {
        let (p, e) = datas_na_nota(
            "Caput acrescido pela Lei nº 15.210, de 16/9/2025, publicada no DOU de 17/9/2025, produzindo efeitos após 180 dias da publicação",
            None,
        );
        assert_eq!(p.unwrap().data.as_deref(), Some("2025-09-17"));
        assert_eq!(e.unwrap().data.as_deref(), Some("2026-03-16"));
    }
}
