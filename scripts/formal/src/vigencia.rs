//! Datas de publicação, vacatio e intervalos de vigência.
//!
//! A data comprovada de publicação usa a nota editorial de DOU, com
//! preferência pelo rodapé editorial. A data de sanção serve de estimativa
//! quando falta comprovação e continua identificada como tal. A cláusula de
//! vigência computável mais ao fim prevalece. Efeitos podem ter data
//! distinta. Na vacatio em dias, incluem-se a data da publicação e o último
//! dia do prazo, e a vigência começa no dia subsequente à consumação
//! integral (LC 95/1998, art. 8º, § 1º): publicação em P e prazo de N dias
//! dão vigência em P + N. Em meses, o prazo termina no dia de igual número
//! do mês final ou no primeiro dia do mês seguinte se aquele dia não
//! existir (Lei 810/1949, arts. 2º e 3º). A entrada em vigor no dia após o
//! vencimento aplica a LC 95 por analogia.
//!
//! Intervalos de vigência são semiabertos (incluem o início e excluem o
//! fim), e revogação diferida estende a versão vigente até a data diferida.

use crate::nucleo;
use regex::Regex;
use serde::{Deserialize, Serialize};
use std::collections::HashMap;
use std::sync::LazyLock;

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum PrecisaoData {
    Exata,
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
    let mut partes = s.split('-');
    let a = partes.next()?.parse().ok()?;
    let m = partes.next()?.parse().ok()?;
    let d = partes.next()?.parse().ok()?;
    if partes.next().is_some() || !nucleo::data_valida(a, m, d) {
        return None;
    }
    Some(nucleo::dias(i64::from(a), i64::from(m), i64::from(d)))
}

pub fn mes_num(s: &str) -> Option<i64> {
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
    .zip(1..)
    .find_map(|(m, n)| (*m == s).then_some(n))
}

static RE_DATA_NUM: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(r"(\d{1,2})(?:º|°)?\s*[\./]\s*(\d{1,2})\s*[\./]\s*(\d{4})")
});
static RE_DATA_EXT: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(r"(?i)(\d{1,2})(?:º|°)?\s+de\s+([[:alpha:]çÇ]+)\s+de\s+(\d{4})")
});
static RE_ENTRA: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"(?i)\bentra(?:rá)?\s+em\s+vigor\b"));
static RE_EFEITOS: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"(?i)\bproduz(?:irá)?\s+efeitos\b"));
static RE_N_DIAS: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(concat!(
        r"(?i)(?:(?:decorridos|após|apos)\s+(?:até\s+)?(\d+)\s*(?:\([^)]*\))?\s+dias",
        r"|(\d+)\s*(?:\([^)]*\))?\s+dias\s+(?:após|apos))"
    ))
});
static RE_N_MESES: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(concat!(
        r"(?i)(?:(?:decorridos|após|apos)\s+(?:até\s+)?(\d+)\s*(?:\([^)]*\))?\s+m[eê]s(?:es)?",
        r"|(\d+)\s*(?:\([^)]*\))?\s+m[eê]s(?:es)?\s+(?:após|apos))"
    ))
});
static RE_N_ANOS: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(concat!(
        r"(?i)(?:(?:decorridos|após|apos)\s+(?:até\s+)?(\d+)\s*(?:\([^)]*\))?\s+anos?",
        r"|(\d+)\s*(?:\([^)]*\))?\s+anos?\s+(?:após|apos))"
    ))
});
static RE_ANO_SO: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"(?i)\bem\s+(\d{4})\b"));
static RE_PRIMEIRO_DIA_MES_SUB: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(concat!(
        r"(?i)primeiro\s+dia\s+do\s+",
        r"(primeiro|segundo|terceiro|quarto|quinto|sexto|s[ée]timo|oitavo|nono|",
        r"d[ée]cimo\s+primeiro|d[ée]cimo\s+segundo|d[ée]cimo|\d+[º°]?)",
        r"\s+m[eê]s\s+subsequente\s+ao\s+da\s+(?:sua\s+)?publica[çc][ãa]o"
    ))
});
static RE_DIVISAO_EFEITOS: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"(?i)\bproduz(?:ir[áa]|indo)?\s+efeitos\b"));
static RE_FIM_TEMPORAL: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(
        r"(?i)(?:,\s*)?(?:\bem\s+rela[çc][ãa]o\b|\bquanto\s+a[os]?\b|\bprevist[oa]s?\s+n[oa]\b)",
    )
});

fn ordinal_mes(s: &str) -> Option<i64> {
    let t = s
        .to_lowercase()
        .replace('é', "e")
        .trim_end_matches(['º', '°'])
        .split_whitespace()
        .collect::<Vec<_>>()
        .join(" ");
    match t.as_str() {
        "primeiro" => Some(1),
        "segundo" => Some(2),
        "terceiro" => Some(3),
        "quarto" => Some(4),
        "quinto" => Some(5),
        "sexto" => Some(6),
        "setimo" => Some(7),
        "oitavo" => Some(8),
        "nono" => Some(9),
        "decimo" => Some(10),
        "decimo primeiro" => Some(11),
        "decimo segundo" => Some(12),
        outro => outro.parse::<i64>().ok().filter(|n| (1..=1200).contains(n)),
    }
}

fn trecho_demais(texto: &str) -> Option<&str> {
    let lower = texto.to_lowercase();
    let pos = lower
        .rfind("demais dispositivos")
        .or_else(|| lower.rfind("demais artigos"))?;
    if !texto.is_char_boundary(pos) {
        return None;
    }
    let antes = &texto[..pos];
    let ini = antes
        .rfind(';')
        .map(|i| i + 1)
        .or_else(|| antes.rfind(':').map(|i| i + 1))
        .unwrap_or(0);
    Some(texto[ini..].trim())
}

fn prefixo_temporal(texto: &str) -> &str {
    RE_FIM_TEMPORAL
        .find(texto)
        .map_or(texto, |m| texto[..m.start()].trim())
}

fn numero_capturado(c: &regex::Captures) -> Option<i64> {
    (1..=2).find_map(|i| c.get(i))?.as_str().parse().ok()
}

pub fn data_numerica(s: &str) -> Option<(i64, String)> {
    if let Some(c) = RE_DATA_NUM.captures(s) {
        let d: i64 = c[1].trim_end_matches(['º', '°']).trim().parse().ok()?;
        let m: i64 = c[2].parse().ok()?;
        let a: i64 = c[3].parse().ok()?;
        if data_valida_i64(a, m, d) {
            return Some((nucleo::dias(a, m, d), c[0].to_string()));
        }
    }
    if let Some(c) = RE_DATA_EXT.captures(s) {
        let d: i64 = c[1].parse().ok()?;
        let m = mes_num(&c[2])?;
        let a: i64 = c[3].parse().ok()?;
        if data_valida_i64(a, m, d) {
            return Some((nucleo::dias(a, m, d), c[0].to_string()));
        }
    }
    None
}

/// [`nucleo::data_valida`] para componentes lidos como `i64`; fora de `u32`
/// a data não existe.
fn data_valida_i64(a: i64, m: i64, d: i64) -> bool {
    match (u32::try_from(a), u32::try_from(m), u32::try_from(d)) {
        (Ok(a), Ok(m), Ok(d)) => nucleo::data_valida(a, m, d),
        _ => false,
    }
}

fn texto_sem_links(texto: &str) -> String {
    let sem_links = crate::instrucoes::RE_LINK_MD.replace_all(texto, "$1");
    crate::estrutura::ESCAPE
        .replace_all(&sem_links, "$1")
        .replace("\r\n", "\n")
}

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
            if let Some((dia, lit)) = data_numerica(&lower[pos..]) {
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
    let mut out = DataJuridica::exata(dia, &publi.origem, literal, fundamento);
    out.precisao = publi.precisao.clone();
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
        out = out.replace(&format!(" {extenso} "), &format!(" {n} "));
    }
    out
}

fn avaliar_data_clausula(
    publi: &DataJuridica,
    trecho: &str,
    literal: Option<String>,
    fundamento: Option<String>,
) -> DataJuridica {
    let Some(pub_dia) = publi.dia else {
        return DataJuridica::desconhecida("desconhecido");
    };
    let alvo = prefixo_temporal(trecho);
    let c = numerais_por_extenso(&alvo.to_lowercase());
    if let Some(m) = RE_PRIMEIRO_DIA_MES_SUB
        .captures(&c)
        .and_then(|cap| ordinal_mes(&cap[1]))
    {
        let dia = nucleo::primeiro_dia_mes_subsequente_dia(pub_dia, m);
        return calculada(publi, dia, literal, fundamento);
    }
    if c.contains("na data de sua publicação")
        || c.contains("na data da sua publicação")
        || c.contains("na data de publicação")
        || c.contains("a partir da sua publicação")
        || c.contains("a partir de sua publicação")
        || c.contains("a partir da data de sua publicação")
        || c.contains("a partir da data da sua publicação")
        || c.contains("a partir da publicação")
    {
        return calculada(publi, pub_dia, literal, fundamento);
    }
    if let Some(x) = RE_N_DIAS.captures(&c).and_then(|c| numero_capturado(&c)) {
        return calculada(publi, nucleo::vacatio_dias(pub_dia, x), literal, fundamento);
    }
    if let Some(x) = RE_N_MESES.captures(&c).and_then(|c| numero_capturado(&c)) {
        return calculada(
            publi,
            nucleo::inicio_apos_meses_dia(pub_dia, x),
            literal,
            fundamento,
        );
    }
    if let Some(x) = RE_N_ANOS.captures(&c).and_then(|c| numero_capturado(&c)) {
        return calculada(
            publi,
            nucleo::inicio_apos_anos_dia(pub_dia, x),
            literal,
            fundamento,
        );
    }
    if let Some((dia, _)) = data_numerica(&c) {
        return DataJuridica::exata(dia, "literal", literal, fundamento);
    }
    if let Some(a) = RE_ANO_SO
        .captures(&c)
        .and_then(|c| c[1].parse::<i64>().ok())
    {
        return DataJuridica::ano(a, "literal-ano", literal, fundamento);
    }
    let mut desc = DataJuridica::desconhecida("condicao-nao-computavel");
    desc.expressao_literal = literal;
    desc.fundamento = fundamento;
    desc
}

pub fn calcular_efeitos_clausula(
    publi: &DataJuridica,
    clausula: &str,
    fundamento: Option<String>,
) -> DataJuridica {
    avaliar_data_clausula(
        publi,
        clausula,
        Some(clausula.trim().to_string()),
        fundamento,
    )
}

pub fn calcular_inicio(
    publi: &DataJuridica,
    clausula: &str,
    fundamento: Option<String>,
) -> (DataJuridica, Option<DataJuridica>) {
    let Some(pub_dia) = publi.dia else {
        return (DataJuridica::desconhecida("desconhecido"), None);
    };
    let literal = Some(clausula.trim().to_string());
    let (parte_vig, parte_ef) = RE_DIVISAO_EFEITOS
        .find(clausula)
        .map_or((clausula, None), |m| {
            (clausula[..m.start()].trim(), Some(&clausula[m.start()..]))
        });
    let efeitos = parte_ef
        .and_then(|ef| calcular_efeitos(publi, ef, fundamento.clone()))
        .or_else(|| calcular_efeitos(publi, clausula, fundamento.clone()));
    if let Some(demais) = trecho_demais(parte_vig) {
        let d = avaliar_data_clausula(publi, demais, literal.clone(), fundamento.clone());
        if d.origem != "condicao-nao-computavel" {
            return (d, efeitos);
        }
    }
    let d = avaliar_data_clausula(publi, parte_vig, literal.clone(), fundamento.clone());
    if d.origem != "condicao-nao-computavel" {
        return (d, efeitos);
    }
    if parte_ef.is_some() {
        return (
            DataJuridica::exata(pub_dia, "literal", literal, fundamento),
            efeitos.or_else(|| Some(DataJuridica::desconhecida("condicao-nao-computavel"))),
        );
    }
    (d, None)
}

fn calcular_efeitos(
    publi: &DataJuridica,
    texto: &str,
    fundamento: Option<String>,
) -> Option<DataJuridica> {
    let lower = texto.to_lowercase();
    if !(lower.contains("produz") && lower.contains("efeitos")) {
        return None;
    }
    let _ = publi.dia?;
    let pos = lower.find("produz").unwrap_or(0);
    let trecho_ef = &texto[pos..];
    if let Some(demais) = trecho_demais(trecho_ef) {
        return Some(avaliar_data_clausula(
            publi,
            demais,
            Some(demais.to_string()),
            fundamento,
        ));
    }
    Some(avaliar_data_clausula(
        publi,
        trecho_ef,
        Some(texto.trim().to_string()),
        fundamento,
    ))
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

pub fn vigencia_padrao(
    texto: &str,
    meta: &HashMap<String, String>,
    fundamento: Option<&str>,
) -> RegraVigencia {
    let publicacao = data_publicacao(texto, meta);
    let candidatas = clausulas(texto, &RE_ENTRA);
    let mut clausula = None;
    let mut inicio = DataJuridica::desconhecida("condicao-nao-computavel");
    let mut efeitos = None;
    for c in candidatas.iter().rev() {
        let (x, e) = calcular_inicio(&publicacao, c, fundamento.map(str::to_owned));
        if clausula.is_none() {
            clausula = Some(c.clone());
            inicio = x.clone();
            efeitos.clone_from(&e);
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
                    fundamento.map(str::to_owned),
                );
                x.precisao = publicacao.precisao.clone();
                x
            }
            None => DataJuridica::desconhecida("desconhecido"),
        };
    }
    if efeitos.is_none() {
        for c in clausulas(texto, &RE_EFEITOS).iter().rev() {
            if let Some(e) = calcular_efeitos(&publicacao, c, fundamento.map(str::to_owned)) {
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
        if let Some((dia, lit)) = data_numerica(&lower[pos..]) {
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
        let trecho = &lower[gatilho..];
        let base = DataJuridica {
            dia: publi.as_ref().and_then(|p| p.dia).or(publicacao_padrao),
            data: None,
            precisao: publi
                .as_ref()
                .map_or(PrecisaoData::Estimada, |p| p.precisao.clone()),
            origem: publi
                .as_ref()
                .map_or_else(|| "publicacao-padrao-da-norma".into(), |p| p.origem.clone()),
            expressao_literal: None,
            fundamento: None,
        };
        efeitos = calcular_efeitos(&base, trecho, None);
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

    #[test]
    fn reforma_tributaria_vigencia_e_efeitos_padrao() {
        let ec132 =
            include_str!("../../../federal/br-federal-emenda-constitucional-2023-12-20-132.md");
        let r132 = vigencia_padrao(ec132, &meta("2023-12-20"), None);
        assert_eq!(r132.publicacao.data.as_deref(), Some("2023-12-21"));
        assert_eq!(r132.inicio.data.as_deref(), Some("2023-12-21"));

        let lc214 = include_str!("../../../federal/br-federal-lei-complementar-2025-01-16-214.md");
        let r214 = vigencia_padrao(lc214, &meta("2025-01-16"), None);
        assert_eq!(r214.inicio.data.as_deref(), Some("2025-01-16"));
        assert_eq!(
            r214.efeitos.as_ref().and_then(|e| e.data.as_deref()),
            Some("2026-01-01")
        );

        let lc227 = include_str!("../../../federal/br-federal-lei-complementar-2026-01-13-227.md");
        let r227 = vigencia_padrao(lc227, &meta("2026-01-13"), None);
        assert_eq!(r227.publicacao.data.as_deref(), Some("2026-01-14"));
        assert_eq!(r227.inicio.data.as_deref(), Some("2026-01-14"));
        assert_eq!(
            r227.efeitos.as_ref().and_then(|e| e.data.as_deref()),
            Some("2026-01-14")
        );

        let ef_i = calcular_efeitos_clausula(
            &r214.publicacao,
            "I – a partir do primeiro dia do quarto mês subsequente ao da sua publicação, em relação aos arts. 537 a 540;",
            None,
        );
        assert_eq!(ef_i.data.as_deref(), Some("2025-05-01"));

        let ef_cgibs = calcular_efeitos_clausula(
            &r227.publicacao,
            "II - a partir da data da eleição do Presidente do CGIBS, prevista no inciso III do § 1º do art. 483 da Lei Complementar nº 214, de 16 de janeiro de 2025, em relação aos §§ 4º e 5º do art. 52 desta Lei Complementar;",
            None,
        );
        assert_eq!(ef_cgibs.precisao, PrecisaoData::Desconhecido);
        assert_eq!(ef_cgibs.origem, "condicao-nao-computavel");
    }
}
