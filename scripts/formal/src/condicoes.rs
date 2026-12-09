//! Condições e faixas (`condicao-impossivel`, `faixas-*`).
//!
//! Limites encadeados na mesma frase são intersectados, mantendo
//! contradições. O domínio usa centavos ou dias desde 1970-01-01 e rejeita
//! conversões que excedem o tipo inteiro. Dispositivos revogados, vetados e
//! riscados ficam fora. Uma partição candidata exige ao menos dois irmãos
//! do mesmo nível e segmento, cada qual iniciando com uma faixa da mesma
//! grandeza e qualificador. Pelo menos uma faixa tem dois limites, pontas
//! sem limite só ficam nos extremos e os limites crescem na ordem do texto.
//! Cada par adjacente pode produzir uma lacuna independente. Cada par de
//! irmãos pode produzir sobreposição. A testemunha é o menor ponto inteiro
//! da lacuna ou interseção, com limites estritos ajustados em um ponto para
//! dentro do intervalo pelas funções puras de `src/nucleo.rs`, e a fórmula
//! `smt2` correspondente é validada pelo cvc5. Menos de R$ 1,00 ou até um
//! dia recebe confiança média.

use crate::estrutura::{Norma, ORD};
use crate::nucleo::{
    civil, dias, formatar_reais, intervalo_buraco, intervalo_intersecao, intervalo_vazio,
    mais_restritivo, satisfaz_intervalo, ANO_MAX, ANO_MIN,
};
use regex::Regex;
use std::collections::BTreeMap;
use std::sync::LazyLock;

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Grandeza {
    Valor,
    Data,
}

impl Grandeza {
    fn nome(self) -> &'static str {
        match self {
            Grandeza::Valor => "valor",
            Grandeza::Data => "data",
        }
    }
    fn feminino(self) -> bool {
        matches!(self, Grandeza::Data)
    }
    fn artigo_indefinido(self) -> &'static str {
        if self.feminino() {
            "nenhuma"
        } else {
            "nenhum"
        }
    }
    fn pronome_mesmo(self) -> &'static str {
        if self.feminino() {
            "a mesma"
        } else {
            "o mesmo"
        }
    }
    pub fn formatar(self, v: i64) -> String {
        match self {
            Grandeza::Valor => formatar_reais(v),
            Grandeza::Data => {
                let (a, m, d) = civil(v);
                format!("{d:02}/{m:02}/{a:04}")
            }
        }
    }
}

#[derive(Clone, Debug)]
struct Limite {
    ini: usize,
    fim: usize,
    g: Grandeza,
    min: Option<(i64, bool)>,
    max: Option<(i64, bool)>,
}

#[derive(Clone, Debug)]
pub struct Intervalo {
    pub ini: usize,
    pub fim: usize,
    pub g: Grandeza,
    pub min: Option<(i64, bool)>,
    pub max: Option<(i64, bool)>,
    pub n_limites: usize,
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
const ANTES_DA_DATA: &str = r"(?:(?:[oa]s?|d[oa]s?|a[oa]s?)\s+)?(?:(?:dia|data\s+de)\s+)?";

fn qty() -> String {
    let escala = r"trilh(?:[ãa]o|[õo]es)|milh(?:[ãa]o|[õo]es)|bilh(?:[ãa]o|[õo]es)|mil";
    format!(
        r"(?:R\$\s*[\d.]+(?:,\d+)?(?:\s*\([^)]{{0,120}}\))?(?:\s*(?:{escala})\b)?|\d{{1,2}}{ORD}\s+de\s+(?:{MESES})\s+de\s+\d{{4}}|\d{{1,2}}/\d{{1,2}}/\d{{4}})"
    )
}

static RE_LIMITE: LazyLock<Regex> = LazyLock::new(|| {
    let q = qty();
    let p = ANTES_DA_DATA;
    let a = r"(?:a|aos?|às?)";
    let de = r"(?:de|d[oa]s?)";
    let sup = r"superior(?:es)?";
    let inf = r"inferior(?:es)?";
    crate::compilar_regex(&format!(
        r"(?ix)
            \bentre\s+{p}(?P<e1>{q})\s+e\s+{p}(?P<e2>{q})
          | \b{de}\s+{p}(?P<r1>{q})\s+(?:{a}|at[ée])\s+{p}(?P<r2>{q})
          | \b(?P<op>
                igual\s+ou\s+(?:{sup}|{inf}|posterior|anterior)\s+{a}
              | (?:{sup}|{inf}|posterior|anterior)\s+ou\s+igual\s+{a}
              | n[ãa]o\s+(?:{inf}|{sup})\s+{a}
              | n[ãa]o\s+excedente\s+(?:{a}|{de})
              | n[ãa]o\s+(?:exced[ae]r?|ultrapass[ae]r?)(?:\s+{a})?
              | (?:{sup}|{inf}|posterior|anterior|limitad[oa])\s+{a}
              | (?:acima|abaixo|mais|menos|antes|depois|a\s+partir)\s+{de}
              | (?:maior|menor)\s+(?:do\s+)?que
              | ap[óo]s|at[ée]\s+o\s+(?:limite|valor)\s+de|at[ée]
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
        r"(?i)^(\d{{1,2}}){ORD}\s+de\s+({MESES})\s+de\s+(\d{{4}})"
    ))
});
static RE_DATA_NUM: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"^(\d{1,2})/(\d{1,2})/(\d{4})"));
static RE_ELO: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"(?i)^[\s,]*(?:e\s+)?[\s,]*$"));
static RE_QUALIFICADOR: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(r"(?i)\b(?:quando|para\s+(?:[oa]s?|pessoas?)|no\s+caso\s+de|aos|às)\s+")
});
static RE_QUALIFICADOR_ANTES: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"(?i)\b(?:quando|no\s+caso\s+de)\s+([^,;:.]+)"));

fn mes(s: &str) -> Option<i64> {
    let s = s.to_lowercase().replace('ç', "c");
    let v = [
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
    ];
    v.iter().position(|m| *m == s).map(|p| p as i64 + 1)
}

fn quantidade(q: &str) -> Option<(Grandeza, i64)> {
    if let Some(c) = RE_VALOR.captures(q) {
        let inteiro: i64 = c[1].replace('.', "").parse().ok()?;
        let fracao = c.name("virgula").or_else(|| c.name("ponto"));
        let cent: i64 = match fracao {
            Some(m) => format!("{:0<2}", m.as_str()).parse().ok()?,
            None => 0,
        };
        let mult: i64 = match c.name("escala").map(|m| m.as_str().to_lowercase()) {
            Some(m) if m == "mil" => 1_000,
            Some(m) if m.starts_with("milh") => 1_000_000,
            Some(m) if m.starts_with("bilh") => 1_000_000_000,
            Some(m) if m.starts_with("trilh") => 1_000_000_000_000,
            _ => 1,
        };
        let base = inteiro.checked_mul(100)?.checked_add(cent)?;
        let v = if mult > 1 {
            base.checked_mul(mult)?
        } else {
            base
        };
        return Some((Grandeza::Valor, v));
    }
    let (d, m, a) = if let Some(c) = RE_DATA_EXT.captures(q) {
        (
            c[1].parse::<i64>().ok()?,
            mes(&c[2])?,
            c[3].parse::<i64>().ok()?,
        )
    } else {
        let c = RE_DATA_NUM.captures(q)?;
        (c[1].parse().ok()?, c[2].parse().ok()?, c[3].parse().ok()?)
    };
    if !crate::remissoes::data_valida(a as u32, m as u32, d as u32)
        || !(ANO_MIN..ANO_MAX).contains(&a)
    {
        return None;
    }
    Some((Grandeza::Data, dias(a, m, d)))
}

fn moeda_ou_unidade_colada(s: &str, m: &regex::Match) -> bool {
    let texto = m.as_str();
    let desloc = texto.find(|c: char| !c.is_whitespace()).unwrap_or(0);
    let inicio = m.start() + desloc;
    let rest = s.get(inicio..).unwrap_or("");
    let b = rest.as_bytes();
    if b.len() >= 2 && b[0].eq_ignore_ascii_case(&b'r') && b[1] == b'$' {
        let depois = &s[m.end()..];
        return s[..inicio]
            .chars()
            .next_back()
            .is_some_and(|c| c.is_alphabetic())
            || depois.chars().next().is_some_and(|c| c.is_alphanumeric())
            || depois.trim_start().starts_with('/');
    }
    false
}

fn limites(s: &str) -> Vec<Limite> {
    let mut out = Vec::new();
    for c in RE_LIMITE.captures_iter(s) {
        let Some(m0) = c.get(0) else { continue };
        if ["e1", "e2", "r1", "r2", "q"]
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
        if let Some((g, a, b)) = par("e1", "e2").or_else(|| par("r1", "r2")) {
            out.push(Limite {
                ini: m0.start(),
                fim: m0.end(),
                g,
                min: Some((a, true)),
                max: Some((b, true)),
            });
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
        let has = |w: &str| op.contains(w);
        let (min, max) = if has("não superior")
            || has("nao superior")
            || has("exced")
            || has("ultrapass")
            || has("igual ou inferior")
            || has("igual ou anterior")
            || has("inferior ou igual")
            || has("anterior ou igual")
            || has("até")
            || has("ate")
            || has("máximo")
            || has("maximo")
            || has("limitad")
        {
            (None, Some((v, true)))
        } else if has("não inferior")
            || has("nao inferior")
            || has("igual ou superior")
            || has("superior ou igual")
            || has("igual ou posterior")
            || has("posterior ou igual")
            || has("a partir")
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
        out.push(Limite {
            ini: m0.start(),
            fim: m0.end(),
            g,
            min,
            max,
        });
    }
    out
}

pub fn intervalos(s: &str) -> Vec<Intervalo> {
    let mut out: Vec<Intervalo> = Vec::new();
    for l in limites(s) {
        if let Some(u) = out.last_mut() {
            let elo = &s[u.fim.min(l.ini)..l.ini];
            let unilaterais = (u.n_limites > 1 || u.min.is_some() != u.max.is_some())
                && (l.min.is_some() != l.max.is_some());
            if u.g == l.g && unilaterais && RE_ELO.is_match(elo) {
                u.fim = l.fim;
                u.n_limites += 1;
                u.min = mais_restritivo(u.min, l.min, true);
                u.max = mais_restritivo(u.max, l.max, false);
                continue;
            }
        }
        out.push(Intervalo {
            ini: l.ini,
            fim: l.fim,
            g: l.g,
            min: l.min,
            max: l.max,
            n_limites: 1,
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
    let mut out = format!("(set-logic QF_LIA)\n(declare-fun x () Int)\n(assert {formula})\n");
    if let Some(w) = testemunha {
        out.push_str(&format!("(assert (= x {}))\n", smt_int(w)));
    }
    out.push_str(&format!("(check-sat)\n; esperado: {esperado}\n"));
    out
}

#[cfg(test)]
fn intersecao(a: &Intervalo, b: &Intervalo) -> Option<(i64, i64)> {
    intervalo_intersecao(a.min, a.max, b.min, b.max)
}

fn fronteira(g: Grandeza, pontos: i64) -> bool {
    match g {
        Grandeza::Valor => pontos < 100,
        Grandeza::Data => pontos <= 1,
    }
}

fn tamanho(g: Grandeza, pontos: i64) -> String {
    match g {
        Grandeza::Valor => g.formatar(pontos),
        Grandeza::Data if pontos == 1 => "1 dia".into(),
        Grandeza::Data => format!("{pontos} dias"),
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
    match (antes, depois) {
        (None, d) => d,
        (a, None) => a,
        (Some(a), Some(d)) => Some(format!("{a}; {d}")),
    }
}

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
            let (Some((min, _)), Some((max, _))) = (iv.min, iv.max) else {
                continue;
            };
            if iv.n_limites == 1 && min <= max {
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
        let inicio = s.char_indices().nth(90).map(|(i, _)| i).unwrap_or(s.len());
        let primeiro = ivs
            .iter()
            .find(|iv| iv.ini < inicio)
            .filter(|_| ivs.len() == 1)
            .cloned();
        let iv = primeiro.unwrap_or(Intervalo {
            ini: 0,
            fim: 0,
            g: Grandeza::Valor,
            min: None,
            max: None,
            n_limites: 0,
        });
        grupos.entry(chave).or_default().push((cam, linha, iv));
    }
    for (_, v) in grupos {
        if v.len() < 2 || v.iter().any(|(_, _, iv)| iv.n_limites == 0) {
            continue;
        }
        let g = v[0].2.g;
        if v.iter().any(|(_, _, iv)| iv.g != g) {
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
        let crescente = v.windows(2).all(|p| {
            let (a, b) = (&p[0].2, &p[1].2);
            let min_ok = match (a.min, b.min) {
                (Some(x), Some(y)) => x.0 < y.0,
                (None, Some(_)) => true,
                _ => false,
            };
            let max_ok = match (a.max, b.max) {
                (Some(x), Some(y)) => x.0 < y.0,
                (Some(_), None) => true,
                _ => false,
            };
            min_ok && max_ok
        });
        if bilaterais == 0 || !pontas_ok || !crescente {
            continue;
        }
        let fs: Vec<String> = v.iter().map(|(_, _, iv)| smt_restricao(iv)).collect();
        let linha = v[0].1;
        let pai = v[0]
            .0
            .rsplit_once('/')
            .map(|p| p.0)
            .unwrap_or("")
            .to_string();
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
            .map(|l| format!("<p>{l}</p>"))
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
    fn datas_civis() {
        assert_eq!(civil(dias(1982, 12, 31)), (1982, 12, 31));
        assert_eq!(dias(1970, 1, 1), 0);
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
            intersecao(&a[0], &b[0]),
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
        assert_eq!(intersecao(&aberto[0], &fechado[0]), None);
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
}
