use crate::estrutura::{Norma, RotuloSegmento};
use crate::remissoes::tipo_slug;
use regex::Regex;
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;
use std::sync::LazyLock;

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum OperacaoAnotacao {
    Redacao,
    Inclusao,
    Revogacao,
    PromulgacaoVeto,
    Judicial,
    Outra,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct AtoCitado {
    pub tipo: String,
    pub numero: String,
    pub ano: Option<u32>,
    pub data: Option<String>,
    pub bruto: String,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct NotaEditorial {
    pub operacao: OperacaoAnotacao,
    pub ato: Option<AtoCitado>,
    pub texto: String,
    pub link: Option<String>,
    pub mp_vigencia_encerrada: bool,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct LinhaAnotada {
    pub caminho: String,
    pub linha: usize,
    pub riscado: bool,
    pub vetado: bool,
    pub texto: String,
    pub bruto: String,
    pub notas: Vec<NotaEditorial>,
}

static LINK: LazyLock<Regex> = LazyLock::new(|| crate::compilar_regex(r"\[([^\]]*)\]\(([^)]*)\)"));
static PAREN: LazyLock<Regex> = LazyLock::new(|| crate::compilar_regex(r"\(([^()]*)\)"));
static ATO: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(concat!(
        r"(?i)(Lei\s+Complementar|Lcp|Lei|Emenda\s+Constitucional|Medida\s+Provis[óo]ria|Decreto-Lei|Decreto)",
        r"\s*n?[º°o.]?\s*([\d.]+(?:-\d+)?)(?:\s*,\s*de\s*([^\),;]+))?"
    ))
});
static OP_ATO: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(concat!(
        r"(?i)(reda[çc][ãa]o\s+dada|inclu[íi]d[oa]|acrescid[oa]|revogad[oa])",
        r"\s+pel[ao]\s+(Lei\s+Complementar|Lcp|Lei|Emenda\s+Constitucional|Medida\s+Provis[óo]ria|Decreto-Lei|Decreto)",
        r"\s*n?[º°o.]?\s*([\d.]+(?:-\d+)?)(?:\s*,\s*de\s*([^\),;]+))?"
    ))
});

fn editorial(s: &str) -> bool {
    let x = s.to_lowercase();
    [
        "redação dada",
        "redacao dada",
        "incluído",
        "incluido",
        "incluída",
        "incluida",
        "acrescido",
        "acrescida",
        "revogado",
        "revogada",
        "vide",
        "adi ",
        "adpf",
        "adc ",
        "declarado inconstitucional",
        "inconstitucionais",
        "promulgação partes vetadas",
        "promulgacao partes vetadas",
        "regulamento",
        "vigência",
        "vigencia",
        "produção de efeitos",
        "producao de efeitos",
    ]
    .iter()
    .any(|k| x.contains(k))
}

pub fn em_nota_editorial(s: &str, inicio: usize, fim: usize) -> bool {
    PAREN
        .find_iter(s)
        .any(|nota| nota.start() <= inicio && fim <= nota.end() && editorial(nota.as_str()))
        || s.trim_start().to_lowercase().starts_with("revogada pela ")
}

fn data_do_ato(s: Option<regex::Match>) -> (Option<u32>, Option<String>) {
    let Some(m) = s else { return (None, None) };
    let bruto = m.as_str().trim();
    let anos: Vec<u32> = bruto
        .split(|c: char| !c.is_ascii_digit())
        .filter(|x| x.len() == 4)
        .filter_map(|x| x.parse().ok())
        .collect();
    let ano = anos.last().copied();
    let mut data = None;
    let nums: Vec<u32> = bruto
        .split(|c: char| !c.is_ascii_digit())
        .filter(|x| !x.is_empty())
        .filter_map(|x| x.parse().ok())
        .collect();
    if nums.len() >= 3 {
        let (d, m, a) = (nums[0], nums[1], nums[2]);
        if crate::nucleo::data_valida(a, m, d) {
            data = Some(format!("{a:04}-{m:02}-{d:02}"));
        }
    }
    (ano, data)
}

fn ato(tipo: &str, numero: &str, data_s: Option<regex::Match>, bruto: String) -> AtoCitado {
    let (ano, data) = data_do_ato(data_s);
    let tipo: String = if tipo.eq_ignore_ascii_case("lcp") {
        "lei complementar".into()
    } else {
        tipo.into()
    };
    AtoCitado {
        tipo: tipo_slug(&tipo),
        numero: numero.replace('.', ""),
        ano,
        data,
        bruto,
    }
}

pub fn atos_em_nota(nota: &str) -> Vec<NotaEditorial> {
    let mut out = Vec::new();
    for c in OP_ATO.captures_iter(nota) {
        let op = c[1].to_lowercase();
        let operacao = if op.contains("reda") {
            OperacaoAnotacao::Redacao
        } else if op.contains("revog") {
            OperacaoAnotacao::Revogacao
        } else {
            OperacaoAnotacao::Inclusao
        };
        let Some(m0) = c.get(0) else {
            continue;
        };
        let bruto = m0.as_str().to_string();
        out.push(NotaEditorial {
            operacao,
            ato: Some(ato(&c[2], &c[3], c.get(4), bruto.clone())),
            texto: nota.trim().into(),
            link: None,
            mp_vigencia_encerrada: false,
        });
    }
    if out.is_empty() {
        let lower = nota.to_lowercase();
        let operacao = if lower.contains("promulgação partes vetadas")
            || lower.contains("promulgacao partes vetadas")
        {
            OperacaoAnotacao::PromulgacaoVeto
        } else if lower.contains("revogad") {
            OperacaoAnotacao::Revogacao
        } else if lower.contains("redação dada") || lower.contains("redacao dada") {
            OperacaoAnotacao::Redacao
        } else if lower.contains("incluíd")
            || lower.contains("incluid")
            || lower.contains("acrescid")
        {
            OperacaoAnotacao::Inclusao
        } else if lower.contains("adi")
            || lower.contains("adpf")
            || lower.contains("inconstitucional")
            || lower.contains("vide")
        {
            OperacaoAnotacao::Judicial
        } else {
            OperacaoAnotacao::Outra
        };
        let ato_encontrado = ATO.captures(nota).and_then(|c| {
            let bruto = c.get(0)?.as_str().to_string();
            Some(ato(&c[1], &c[2], c.get(3), bruto))
        });
        out.push(NotaEditorial {
            operacao,
            ato: ato_encontrado,
            texto: nota.trim().into(),
            link: None,
            mp_vigencia_encerrada: false,
        });
    }
    out
}

fn limpar_markdown(bruto: &str) -> (String, Vec<(String, String)>, bool) {
    let mut links = Vec::new();
    for c in LINK.captures_iter(bruto) {
        links.push((c[1].to_string(), c[2].to_string()));
    }
    let sem_html = crate::estrutura::HTML.replace_all(bruto, "");
    let com_links = LINK.replace_all(&sem_html, |c: &regex::Captures| c[1].to_string());
    let s = crate::estrutura::ESCAPE.replace_all(&com_links, "$1");
    let t = s.trim();
    let riscado = t.starts_with("~~") || t.starts_with("\"~~") || t.starts_with("“~~");
    let s: String = s
        .replace("~~", "")
        .chars()
        .filter(|c| !matches!(c, '*' | '_'))
        .map(|c| match c {
            '\u{a0}' | '\u{2002}'..='\u{200a}' => ' ',
            '\u{2010}' | '\u{2011}' | '\u{2212}' => '-',
            c => c,
        })
        .collect();
    let s = s.split_whitespace().collect::<Vec<_>>().join(" ");
    (s, links, riscado)
}

fn cortar_notas(mut s: String) -> (String, Vec<String>) {
    let mut notas = Vec::new();
    loop {
        let t = s
            .trim_end()
            .trim_end_matches(['.', ';'])
            .trim_end()
            .to_string();
        let mut cortou = false;
        if t.ends_with(')') {
            if let Some(ab) = t.rfind('(') {
                let dentro = &t[ab + 1..t.len() - 1];
                if editorial(dentro) {
                    notas.insert(0, dentro.trim().to_string());
                    s = t[..ab].trim_end().to_string();
                    cortou = true;
                }
            }
        }
        if !cortou {
            for bare in [
                "Vigência encerrada",
                "Vigencia encerrada",
                "Vigência",
                "Vigencia",
                "Produção de efeitos",
                "Producao de efeitos",
                "Regulamento",
            ] {
                if t.len() > bare.len() && t.ends_with(bare) {
                    notas.insert(0, bare.to_string());
                    s = t[..t.len() - bare.len()].trim_end().to_string();
                    cortou = true;
                    break;
                }
            }
        }
        if !cortou {
            break;
        }
    }
    for c in PAREN.captures_iter(&s) {
        if editorial(&c[1]) && !notas.iter().any(|n| n == &c[1]) {
            notas.push(c[1].trim().to_string());
        }
    }
    (s.trim().to_string(), notas)
}

pub fn separar_linha(bruto: &str) -> (String, Vec<NotaEditorial>, bool, bool) {
    let (limpo, links, riscado) = limpar_markdown(bruto);
    let mp_encerrada = bruto.to_lowercase().contains("vigência encerrada")
        || bruto.to_lowercase().contains("vigencia encerrada");
    let (texto, notas_brutas) = cortar_notas(limpo);
    let mut notas = Vec::new();
    for n in notas_brutas {
        let link = links
            .iter()
            .find(|(vis, _)| vis.contains(&n))
            .map(|(_, url)| url.clone());
        for mut nota in atos_em_nota(&n) {
            nota.link.clone_from(&link);
            nota.mp_vigencia_encerrada = mp_encerrada;
            if !notas.iter().any(|x: &NotaEditorial| {
                x.operacao == nota.operacao && x.ato == nota.ato && x.texto == nota.texto
            }) {
                notas.push(nota);
            }
        }
    }
    let vetado =
        texto.to_lowercase().contains("(vetado)") || bruto.to_lowercase().contains("(vetado)");
    (texto, notas, riscado, vetado)
}

pub fn mapa_linhas(texto: &str, n: &Norma) -> BTreeMap<String, Vec<LinhaAnotada>> {
    let texto_sem_crlf = texto.replace("\r\n", "\n");
    let raw: Vec<&str> = texto_sem_crlf.lines().collect();
    let mut mapa: BTreeMap<String, Vec<LinhaAnotada>> = BTreeMap::new();
    for d in &n.dispositivos {
        let Some(bruto) = raw.get(d.linha.saturating_sub(1)).copied() else {
            continue;
        };
        let (texto_limpo, notas, riscado, vetado) = separar_linha(bruto);
        let prefixo = match d.rotulo_segmento {
            Some(RotuloSegmento::Corpo) | None => String::new(),
            Some(RotuloSegmento::Adct) => "adct/".to_string(),
            Some(RotuloSegmento::Anexo | RotuloSegmento::Regulamento) => {
                format!("anexo:{}/", d.seg)
            }
        };
        let caminho = format!("{}{}", prefixo, d.caminho);
        mapa.entry(caminho.clone()).or_default().push(LinhaAnotada {
            caminho,
            linha: d.linha,
            riscado,
            vetado: vetado || d.vetado,
            texto: texto_limpo,
            bruto: bruto.into(),
            notas,
        });
    }
    mapa
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::estrutura::parse;

    #[test]
    fn planalto_incluido_e_riscado() {
        let bruto = "Art. 44-A. O processo licitatório. [(Incluído pela Lei nº 15.210, de 2025)](https://www.planalto.gov.br/x.htm#art1) [Vigência](https://www.planalto.gov.br/x.htm#art2)";
        let (texto, notas, riscado, vetado) = separar_linha(bruto);
        assert_eq!(texto, "Art. 44-A. O processo licitatório.");
        assert!(!riscado && !vetado);
        assert!(notas
            .iter()
            .any(|n| n.operacao == OperacaoAnotacao::Inclusao
                && n.ato.as_ref().is_some_and(|a| a.tipo == "lei"
                    && a.numero == "15210"
                    && a.ano == Some(2025))));

        let (texto, _, riscado, _) =
            separar_linha("~~Parágrafo único. Os procedimentos de credenciamento.~~");
        assert!(riscado);
        assert_eq!(
            texto,
            "Parágrafo único. Os procedimentos de credenciamento."
        );

        let (texto, _, _, _) = separar_linha("~~Art. 191. Texto. [(Redação dada pela Medida Provisória nº 1.167, de 2023)](x) Vigência encerrada~~");
        assert!(!texto.contains("Vigência encerrada"), "{texto}");
    }

    #[test]
    fn camara_cadeia_e_dou() {
        let bruto = "§ 1º Texto. [_(Parágrafo com redação dada pela Emenda Constitucional nº 102, de 2019, publicada no DOU de 27/9/2019, produzindo efeitos a partir da execução orçamentária do exercício financeiro subsequente)_](https://x)";
        let (texto, notas, _, _) = separar_linha(bruto);
        assert_eq!(texto, "§ 1º Texto.");
        let n = notas
            .iter()
            .find(|n| n.operacao == OperacaoAnotacao::Redacao)
            .unwrap();
        let a = n.ato.as_ref().unwrap();
        assert_eq!(
            (a.tipo.as_str(), a.numero.as_str(), a.ano),
            ("emenda-constitucional", "102", Some(2019))
        );
        assert!(n.texto.contains("DOU de 27/9/2019"));
    }

    #[test]
    fn mapa_usa_adct_depois_do_cabecalho() {
        let t = "Art. 80. Corpo.\n\nATO DAS DISPOSIÇÕES CONSTITUCIONAIS TRANSITÓRIAS\n\nArt. 1º ADCT.\n";
        let n = parse(t);
        let m = mapa_linhas(t, &n);
        assert!(
            m.contains_key("art:80") && m.contains_key("adct/art:1"),
            "{m:?}"
        );
    }
}
