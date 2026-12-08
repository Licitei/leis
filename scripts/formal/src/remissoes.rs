//! Extrai remissões explícitas e de alta precisão:
//!
//! - internas absolutas: "... do art. 6º desta Lei" (deste Decreto, deste Código...)
//! - internas relativas: "inciso II do caput deste artigo", "§ 2º deste artigo"
//! - externas: "... do art. 75 da Lei nº 14.133, de 1º de abril de 2021"
//! - citações de norma com data: "Lei nº 8.666, de 21 de junho de 1993"
//!
//! Linhas de texto citado (blocos de alteração de outra norma) são ignoradas.

use crate::estrutura::{chave, romano, Norma, ORD};
pub use crate::nucleo::data_valida;
use regex::{Captures, Regex};
use std::sync::LazyLock;

const ASPA: &str = r#"["“”'‘’]?"#;
const TIPOS: &str = r"(?i:Lei\s+Complementar|Lei\s+Delegada|Decret[or]{1,2}\s*[-–]\s*Lei|Decreto\s+Lei|Lei|Decreto\s+Legislativo|Decreto|Medida\s+Provis[óo]ria|Emenda\s+Constitucional)";
const SELF: &str = r"(?i:dest[ae]\s+(?:Lei(?:\s+Complementar)?|Medida\s+Provis[óo]ria|Decreto(?:-Lei)?|C[óo]digo|Constitui[çc][ãa]o|Estatuto|Consolida[çc][ãa]o|Resolu[çc][ãa]o|Portaria|Instru[çc][ãa]o\s+Normativa|Emenda(?:\s+Constitucional)?))\b";
const ANEXO: &str = r"(?i:dest[ae]\s+(?:Regulamento|Anexo|Ato))\b";

fn data_re() -> String {
    format!(
        r"(?:,\s*de\s+(?P<dd>\d{{1,2}}){ORD}\s+de\s+(?P<mm>\p{{L}}+)\s+de\s+(?P<aa>\d{{4}})|,\s*de\s+(?P<a2>\d{{4}})|/(?P<a3>\d{{2,4}})\b)"
    )
}

fn alvo_re() -> String {
    format!(
        r"(?:,?\s*(?P<self>{SELF})|,?\s*(?P<anexo>{ANEXO})|,?\s*(?P<ext>(?i:d[oa])\s+(?P<xt>{TIPOS})(?P<fed>\s+(?i:federal))?\s+(?i:n)[º°o.]?\s*(?P<xn>[\d.]*\d(?:-\d{{1,2}}\b)?){}?))",
        data_re()
    )
}

fn ali_inc() -> String {
    format!(
        r"(?:(?i:al[íi]nea)\s+{ASPA}(?P<ali>[a-z]){ASPA}\s+d[oa]\s+)?(?:(?i:inciso)\s+(?P<inc>[IVXLC]+)(?:[-–](?P<incs>[A-Z]))?\s+d[oa]\s+)?"
    )
}

fn parte() -> String {
    format!(
        r"(?:(?P<caput>caput)|§\s*(?P<par>\d+){ORD}(?:[-–](?P<pars>[A-Z])\b)?|(?P<paru>(?i:par[áa]grafo\s+[úu]nico)))"
    )
}

static RE_ABS: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(&format!(
        r"{}(?:{}\s+d[oa]\s+)?\b(?i:art(?:igo|\.))\s*(?P<art>\d+){ORD}(?:[-–](?P<arts>[A-Z]{{1,2}})\b)?{}",
        ali_inc(),
        parte(),
        alvo_re()
    ))
    .unwrap()
});
static RE_ARTS: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(&format!(
        r"\b(?i:arts\.)\s*(?P<lista>(?:\d+{ORD}(?:-[A-Z]{{1,2}})?\s*(?:,|e|a|até)\s*)+\d+{ORD}(?:-[A-Z]{{1,2}})?){}",
        alvo_re()
    ))
    .unwrap()
});
static RE_REL: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(&format!(r"{}{}\s+(?i:deste\s+artigo)\b", ali_inc(), parte())).unwrap()
});
static RE_CIT: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(&format!(r"\b(?P<xt>{TIPOS})(?P<fed>\s+(?i:federal))?\s+(?i:n)[º°o.]?\s*(?P<xn>[\d.]*\d(?:-\d{{1,2}}\b)?){}", data_re())).unwrap()
});
static RE_DATA: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(&format!(r"\b(\d{{1,2}}){ORD}\s+de\s+(\p{{L}}+)\s+de\s+(\d{{4}})\b")).unwrap()
});


/// Data por extenso que não existe no calendário ("29 de fevereiro de 1963").
#[derive(Debug)]
pub struct DataImpossivel {
    pub linha: usize,
    pub trecho: String,
}

static RE_ITEM: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(&format!(r"(\d+){ORD}(?:-([A-Z]{{1,2}}))?")).unwrap());
static RE_INTERVALO: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"\b(?:a|até)\b").unwrap());

#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug)]
pub enum Escopo {
    Proprio,
    Anexo,
    Externo,
    Relativo,
}

impl Escopo {
    pub fn nome(self) -> &'static str {
        match self {
            Escopo::Proprio => "self",
            Escopo::Anexo => "anexo",
            Escopo::Externo => "ext",
            Escopo::Relativo => "rel",
        }
    }
}

#[derive(Clone, Debug, Default)]
pub struct Externa {
    /// texto diz "Lei Federal nº ..." (necessário para resolver a partir de norma não federal)
    pub federal: bool,
    pub tipo: String,
    pub numero: String,
    pub ano: Option<u32>,
    pub data: Option<String>,
}

#[derive(Debug)]
pub struct Remissao {
    pub linha: usize,
    pub trecho: String,
    pub origem: Option<String>,
    pub alvo: String,
    pub escopo: Escopo,
    pub ext: Option<Externa>,
    /// texto do qualificador próprio ("desta Lei", "deste Decreto")
    pub qualificador: Option<String>,
    /// linha inteira riscada na fonte (redação superada)
    pub riscada: bool,
}

#[derive(Debug)]
pub struct Citacao {
    pub linha: usize,
    pub trecho: String,
    pub ext: Externa,
}

pub fn tipo_slug(t: &str) -> String {
    let t = t.replace('–', "-").split_whitespace().collect::<Vec<_>>().join(" ").to_lowercase();
    let t = if t.starts_with("decret") && t.ends_with("lei") { "decreto-lei".to_string() } else { t };
    match t.as_str() {
        "lei complementar" => "lei-complementar",
        "lei delegada" => "lei-delegada",
        "decreto legislativo" => "decreto-legislativo",
        "medida provisória" | "medida provisoria" => "medida-provisoria",
        "emenda constitucional" => "emenda-constitucional",
        other => return other.to_string(),
    }
    .to_string()
}

fn mes(s: &str) -> Option<u32> {
    let s = s.to_lowercase();
    let v = [
        "janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
        "novembro", "dezembro",
    ];
    v.iter().position(|m| *m == s).map(|p| p as u32 + 1).or((s == "marco").then_some(3))
}

fn externa(c: &Captures) -> Externa {
    let g = |k: &str| c.name(k).map(|m| m.as_str());
    let (mut ano, mut data) = (None, None);
    if let Some(a) = g("aa") {
        let a: u32 = a.parse().unwrap_or(0);
        ano = Some(a);
        if let (Some(m), Some(d)) = (g("mm").and_then(mes), g("dd").and_then(|d| d.parse::<u32>().ok())) {
            data = Some(format!("{a:04}-{m:02}-{d:02}"));
        }
    } else if let Some(a) = g("a2") {
        ano = a.parse().ok();
    } else if let Some(a) = g("a3") {
        let mut v: u32 = a.parse().unwrap_or(0);
        if a.len() == 2 {
            v += if v > 30 { 1900 } else { 2000 };
        }
        ano = Some(v);
    }
    Externa {
        federal: g("fed").is_some(),
        tipo: tipo_slug(g("xt").unwrap_or("")),
        numero: g("xn").unwrap_or("").replace('.', ""),
        ano,
        data,
    }
}

fn alvo(c: &Captures) -> (Escopo, Option<Externa>) {
    if c.name("self").is_some() {
        (Escopo::Proprio, None)
    } else if c.name("anexo").is_some() {
        (Escopo::Anexo, None)
    } else {
        (Escopo::Externo, Some(externa(c)))
    }
}

/// Monta o sufixo "/par:../inc:../ali:.." a partir dos grupos do prefixo.
fn sub_caminho(c: &Captures) -> Option<String> {
    let g = |k: &str| c.name(k).map(|m| m.as_str());
    let mut s = String::new();
    if let Some(p) = g("par") {
        s += &format!("/par:{}", chave(p.parse::<u32>().ok()?, g("pars")));
    } else if g("paru").is_some() {
        s += "/par:unico";
    }
    if let Some(i) = g("inc") {
        s += &format!("/inc:{}", chave(romano(&i.to_uppercase())?, g("incs")));
    }
    if let Some(a) = g("ali") {
        s += &format!("/ali:{}", a.to_lowercase());
    }
    Some(s)
}

pub fn extrair(n: &Norma) -> (Vec<Remissao>, Vec<Citacao>, Vec<DataImpossivel>) {
    // dispositivo corrente por linha
    let mut por_linha: Vec<Option<&str>> = vec![None; n.corpo.len() + 2];
    let mut disp: Vec<_> = n.dispositivos.iter().collect();
    disp.sort_by_key(|d| d.linha);
    let (mut atual, mut idx) = (None, 0);
    for i in 1..=n.corpo.len() {
        while idx < disp.len() && disp[idx].linha == i {
            atual = Some(disp[idx].caminho.as_str());
            idx += 1;
        }
        por_linha[i] = atual;
    }

    let (mut rems, mut cits, mut datas) = (Vec::new(), Vec::new(), Vec::new());
    for (i0, s) in n.corpo.iter().enumerate() {
        let i = i0 + 1;
        // datas: em todo o texto, inclusive blocos citados (é texto oficial desta norma)
        for c in RE_DATA.captures_iter(s) {
            let (Ok(d), Some(m), Ok(a)) = (c[1].parse::<u32>(), mes(&c[2]), c[3].parse::<u32>()) else { continue };
            if (1500..2100).contains(&a) && !data_valida(a, m, d) {
                datas.push(DataImpossivel { linha: i, trecho: c[0].to_string() });
            }
        }
        if s.is_empty() || n.linhas_citadas.contains(&i) {
            continue;
        }
        let lower = s.to_lowercase();
        let tem_art = lower.contains("art");
        let origem = por_linha[i];
        let riscada = n.linhas_riscadas.contains(&i);

        if tem_art {
            for c in RE_ABS.captures_iter(s) {
                let art = chave(c["art"].parse::<u32>().unwrap_or(0), c.name("arts").map(|m| m.as_str()));
                let Some(sub) = sub_caminho(&c) else { continue };
                let (escopo, ext) = alvo(&c);
                rems.push(Remissao {
                    linha: i,
                    trecho: c[0].to_string(),
                    origem: origem.map(String::from),
                    alvo: format!("art:{art}{sub}"),
                    escopo,
                    ext,
                    qualificador: c.name("self").map(|m| m.as_str().to_lowercase()),
                    riscada,
                });
            }
            for c in RE_ARTS.captures_iter(s) {
                let lista = &c["lista"];
                let nums: Vec<(u32, Option<String>)> = RE_ITEM
                    .captures_iter(lista)
                    .map(|m| (m[1].parse().unwrap_or(0), m.get(2).map(|x| x.as_str().to_string())))
                    .collect();
                let mut itens: Vec<String> = nums.iter().map(|(k, s)| chave(k, s.as_deref())).collect();
                if RE_INTERVALO.is_match(lista) && nums.len() == 2 && nums.iter().all(|(_, s)| s.is_none()) {
                    let (lo, hi) = (nums[0].0, nums[1].0);
                    if hi > lo && hi - lo <= 50 {
                        itens = (lo..=hi).map(|k| k.to_string()).collect();
                    }
                }
                let (escopo, ext) = alvo(&c);
                let qualificador = c.name("self").map(|m| m.as_str().to_lowercase());
                for it in itens {
                    rems.push(Remissao {
                        linha: i,
                        trecho: c[0].to_string(),
                        origem: origem.map(String::from),
                        alvo: format!("art:{it}"),
                        escopo,
                        ext: ext.clone(),
                        qualificador: qualificador.clone(),
                        riscada,
                    });
                }
            }
            if let Some(o) = origem {
                let art = o.split('/').next().unwrap_or(o);
                for c in RE_REL.captures_iter(s) {
                    let Some(sub) = sub_caminho(&c) else { continue };
                    if sub.is_empty() {
                        continue; // "caput deste artigo": sempre existe
                    }
                    rems.push(Remissao {
                        linha: i,
                        trecho: c[0].to_string(),
                        origem: Some(o.to_string()),
                        alvo: format!("{art}{sub}"),
                        escopo: Escopo::Relativo,
                        ext: None,
                        qualificador: None,
                        riscada,
                    });
                }
            }
        }

        for c in RE_CIT.captures_iter(s) {
            // "Decreto- Lei nº" com espaço/erro: "Lei" logo após hífen não é o tipo
            if s[..c.get(0).unwrap().start()].trim_end().ends_with(['-', '–']) {
                continue;
            }
            cits.push(Citacao { linha: i, trecho: c[0].to_string(), ext: externa(&c) });
        }
    }
    (rems, cits, datas)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::estrutura::parse;

    #[test]
    fn extrai_formas() {
        let t = "Art. 1º Ver inciso II do caput do art. 3º desta Lei e alínea “a” do inciso I do art. 75 da Lei nº 14.133, de 1º de abril de 2021.\n\n§ 1º Conforme o inciso IV do caput deste artigo e arts. 5º a 7º desta Lei, e Lei nº 8.666/93.\n";
        let n = parse(t);
        let (r, c, _) = extrair(&n);
        let alvos: Vec<_> = r.iter().map(|x| (x.alvo.as_str(), x.escopo)).collect();
        assert!(alvos.contains(&("art:3/inc:2", Escopo::Proprio)), "{alvos:?}");
        assert!(alvos.contains(&("art:75/inc:1/ali:a", Escopo::Externo)), "{alvos:?}");
        assert!(alvos.contains(&("art:1/inc:4", Escopo::Relativo)), "{alvos:?}");
        assert!(alvos.contains(&("art:6", Escopo::Proprio)), "{alvos:?}");
        let e = r.iter().find(|x| x.escopo == Escopo::Externo).unwrap().ext.as_ref().unwrap();
        assert_eq!((e.tipo.as_str(), e.numero.as_str(), e.data.as_deref()), ("lei", "14133", Some("2021-04-01")));
        assert!(c.iter().any(|x| x.ext.numero == "8666" && x.ext.ano == Some(1993)));
    }

    #[test]
    fn datas() {
        assert!(!data_valida(1963, 2, 29) && data_valida(1964, 2, 29) && !data_valida(1900, 2, 29));
        assert!(!data_valida(2020, 4, 31) && data_valida(2000, 2, 29));
        let n = parse("Art. 1º Conforme Decreto nº 51.726, de 29 de fevereiro de 1963, e MP nº 2.186-16, de 23 de agosto de 2001.\n");
        let (_, c, d) = extrair(&n);
        assert_eq!(d.len(), 1);
        assert!(c.iter().all(|x| x.ext.numero != "2186") );
    }
}
