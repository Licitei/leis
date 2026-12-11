use crate::estrutura::{chave, romano, sem_milhar};
use crate::nucleo;
use crate::remissoes::tipo_slug;
use crate::vigencia;
use regex::Regex;
use serde::{Deserialize, Serialize};
use std::fmt::Write as _;
use std::sync::LazyLock;

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum OperacaoInstrucao {
    NovaRedacao,
    Acrescimo,
    Revogacao,
    RenumeracaoImplicita,
    SubstituicaoTrecho,
    ReorganizacaoAgrupamentos,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct NormaAlvo {
    pub tipo: String,
    pub numero: String,
    pub ano: Option<u32>,
    pub data: Option<String>,
    pub norma_id: Option<String>,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct DispositivoInstrucao {
    pub caminho: String,
    pub texto: String,
    pub linha: usize,
    pub reticencias: bool,
    pub reticencias_apos: bool,
    pub vetado: bool,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Instrucao {
    pub ordem: usize,
    pub artigo_pl: Option<String>,
    pub operacao: OperacaoInstrucao,
    pub alvo: NormaAlvo,
    pub comando: String,
    pub dispositivos: Vec<DispositivoInstrucao>,
    pub linha: usize,
}

fn ruido_pdf(t: &str) -> bool {
    let x = t.trim();
    x.is_empty()
        || x.contains("Apresentação:")
        || x.contains("Para verificar a assinatura, acesse")
        || x.starts_with("Assinado eletronicamente")
        || (x.starts_with("*CD") && x.ends_with('*'))
        || x.starts_with("SF/")
        || x.chars().all(|c| c.is_ascii_digit())
        || (x.starts_with("PL n.") && x.len() < 30)
}

pub static RE_LINK_MD: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"\[([^\]]+)\]\([^)]+\)"));

static RE_INICIO_ART: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r#"^["“”]?\s*(?:Art\.|Ar\.|Artigo)\s*(?:\d|\.)"#));
static RE_INICIO_PAR: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r#"^["“”]?\s*(?:§\s*\d|Par[áa]grafo\s+[úÚ]nico)"#));
static RE_PAR_REMISSIVO: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(
        r#"^["“”]?\s*(?:§\s*\d+(?:º|°)?(?:[-–][A-Z])?|Par[áa]grafo\s+[úÚ]nico)\.?\s+(?:d[oa]\s+(?:art\.|artigo\b|Lei\b|Código\b|Decreto\b)|deste\s+artigo\b|desta\s+Lei\b)"#,
    )
});
static RE_INICIO_INC: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r#"^["“”]?\s*[IVXLC]{1,8}\s*[-–—]\s*"#));
static RE_INICIO_ALI: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r#"^["“”]?\s*[a-z][).]\s+"#));

fn inicio_estrutural(t: &str) -> bool {
    RE_INICIO_ART.is_match(t)
        || (RE_INICIO_PAR.is_match(t) && !RE_PAR_REMISSIVO.is_match(t))
        || RE_INICIO_INC.is_match(t)
        || RE_INICIO_ALI.is_match(t)
        || t.starts_with(['“', '‘'])
        || RE_CABECALHO_BLOCO.is_match(t)
}

fn linha_so_reticencias(t: &str) -> bool {
    t.matches("....").count() > 0 && t.chars().all(|c| c == '.' || c.is_whitespace())
}

fn linha_reticencias_fecho(t: &str) -> bool {
    let limpo = limpar_citado(t).replace(['’', '\''], "");
    linha_so_reticencias(limpo.trim())
}

pub fn juntar_linhas(texto: &str) -> Vec<String> {
    let mut out = Vec::new();
    let mut atual = String::new();
    let texto = RE_LINK_MD.replace_all(texto, "$1");
    for bruta in texto.replace('\x0c', "\n").lines() {
        let t = bruta.trim();
        if ruido_pdf(t) {
            continue;
        }
        if linha_so_reticencias(t) || linha_reticencias_fecho(t) {
            if !atual.trim().is_empty() {
                out.push(atual.trim().to_string());
            }
            out.push(t.to_string());
            atual.clear();
        } else if inicio_estrutural(t) {
            if !atual.trim().is_empty() {
                out.push(atual.trim().to_string());
            }
            atual = t.to_string();
        } else if atual.is_empty() {
            atual = t.to_string();
        } else {
            atual.push(' ');
            atual.push_str(t);
        }
    }
    if !atual.trim().is_empty() {
        out.push(atual.trim().to_string());
    }
    out
}

static RE_COMANDO: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(concat!(
        r"(?i)(?:^|\s)(?P<artigo>Art\.\s*\d+º)?.*?\b(?P<tipo>Lei\s+Complementar|Lei|Decreto-Lei|Decreto|Medida\s+Provis[óo]ria|Emenda\s+Constitucional)",
        r"\s+n[º°o.]?\s*(?P<num>[\d.]+)(?:\s*,\s*de\s+(?P<data>[^,]+?))?\s*,?\s+passa\s+a\s+vigorar\s+(?P<modo>[^:]*):"
    ))
});
static RE_ART_PL: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"(?i)^\s*Art\.\s*(\d+)(?:º|°)?"));
static RE_NOVO_BLOCO_ART: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r#"^["“”]\s*(?:Art\.|Ar\.)\s*(?:\d|\.)"#));

fn novo_bloco_art(s: &str) -> bool {
    RE_NOVO_BLOCO_ART.is_match(s) || (RE_ART_BLOCO.is_match(s) && s.contains("...."))
}

fn continua_bloco_citado(prox: &str, artigo_pl: Option<u32>) -> bool {
    if novo_bloco_art(prox)
        || prox.trim_start().starts_with(['“', '"', '‘'])
        || linha_so_reticencias(prox)
        || linha_reticencias_fecho(prox)
    {
        return true;
    }
    if RE_COMANDO.is_match(prox) {
        return false;
    }
    let low = prox.to_lowercase();
    if low.contains("entra em vigor")
        || low.contains("revogam-se")
        || low.contains("fica revogad")
        || low.contains("ficam revogad")
    {
        return false;
    }
    if let Some(c) = RE_ART_BLOCO.captures(prox) {
        let num = sem_milhar(&c[1]);
        if c.get(2).is_some() {
            return true;
        }
        if let Some(pl) = artigo_pl {
            return num != pl + 1 && num != pl;
        }
    }
    false
}
static RE_ART_BLOCO: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(
        r#"^["“”]?\s*(?:Art\.|Ar\.)\s*(\d{1,3}(?:\.\d{3})+|\d+)(?:º|°)?(?:[-–]\s*([A-Z]{1,2}))?\.?\s*(.*)$"#,
    )
});
static RE_ART_SEM_NUMERO: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r#"^["“”]?\s*Art\.\s*\.\s*"#));
static RE_PAR_BLOCO: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(r#"^["“”]?\s*§\s*(\d+)(?:º|°)?(?:[-–]([A-Z]))?\.?\s*(.*)$"#)
});
static RE_PARU_BLOCO: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r#"^["“”]?\s*Par[áa]grafo\s+[úÚ]nico\.?\s*(.*)$"#));
static RE_INC_BLOCO: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(r#"^["“”]?\s*([IVXLC]+)(?:[-–]([A-Z]))?\s*[-–—]\s*(.*)$"#)
});
static RE_ALI_BLOCO: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r#"^["“”]?\s*([a-z])(?:[-–]([A-Z]))?[).]\s*(.*)$"#));

#[derive(Default)]
struct CursorBloco {
    art: Option<String>,
    par: Option<String>,
    inc: Option<String>,
    sem_numero: usize,
}

impl CursorBloco {
    fn base(&self) -> Option<String> {
        let a = self.art.as_ref()?;
        Some(
            self.par
                .as_ref()
                .map_or_else(|| format!("art:{a}"), |p| format!("art:{a}/par:{p}")),
        )
    }

    fn ler(&mut self, s: &str) -> Option<String> {
        if let Some(c) = RE_ART_BLOCO.captures(s) {
            let a = chave(sem_milhar(&c[1]), c.get(2).map(|m| m.as_str()));
            let sem_numero = self.sem_numero;
            *self = Self {
                art: Some(a.clone()),
                par: None,
                inc: None,
                sem_numero,
            };
            return Some(format!("art:{a}"));
        }
        if RE_ART_SEM_NUMERO.is_match(s) {
            self.sem_numero += 1;
            let a = format!("sem-numero-{}", self.sem_numero);
            self.art = Some(a.clone());
            self.par = None;
            self.inc = None;
            return Some(format!("art:{a}"));
        }
        self.art.as_ref()?;
        if let Some(c) = RE_PAR_BLOCO.captures(s) {
            self.par = Some(chave(
                c[1].parse::<u32>().unwrap_or(0),
                c.get(2).map(|m| m.as_str()),
            ));
            self.inc = None;
            return self.base();
        }
        if RE_PARU_BLOCO.is_match(s) {
            self.par = Some("unico".into());
            self.inc = None;
            return self.base();
        }
        if let Some((c, r)) = RE_INC_BLOCO
            .captures(s)
            .and_then(|c| romano(&c[1]).map(|r| (c, r)))
        {
            let k = chave(r, c.get(2).map(|m| m.as_str()));
            let cam = format!("{}/inc:{k}", self.base()?);
            self.inc = Some(k);
            return Some(cam);
        }
        if let Some(c) = RE_ALI_BLOCO.captures(s) {
            let al = chave(&c[1], c.get(2).map(|m| m.as_str())).to_lowercase();
            let base = self.base()?;
            return Some(self.inc.as_ref().map_or_else(
                || format!("{base}/ali:{al}"),
                |k| format!("{base}/inc:{k}/ali:{al}"),
            ));
        }
        None
    }
}

fn limpar_citado(s: &str) -> String {
    let mut t = s.trim().to_string();
    for suf in ["(NR)", "(AC)"] {
        if let Some(pos) = t.find(suf) {
            t.truncate(pos);
        }
    }
    t = t
        .trim_end()
        .trim_end_matches(['”', '"'])
        .trim_end()
        .to_string();
    t = t
        .trim_start()
        .trim_start_matches(['“', '"'])
        .trim_start()
        .to_string();
    t.split_whitespace().collect::<Vec<_>>().join(" ")
}

static RE_CABECALHO_BLOCO: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(
        r#"^["“”]?\s*(?:ANEXO|CAP[ÍI]TULO|T[ÍI]TULO|SE[ÇC][ÃA]O|SUBSE[ÇC][ÃA]O|LIVRO)\b"#,
    )
});

pub fn parse_bloco(linhas: &[String], linha_base: usize) -> Vec<DispositivoInstrucao> {
    let mut cur = CursorBloco::default();
    let mut out: Vec<DispositivoInstrucao> = Vec::new();
    let mut em_citacao_aninhada = false;
    let mut em_cabecalho_agrupamento = false;
    for (j, bruta) in linhas.iter().enumerate() {
        let trim_bruta = bruta.trim();
        if trim_bruta.starts_with('‘') {
            em_citacao_aninhada = !trim_bruta.contains('’');
            continue;
        }
        if em_citacao_aninhada {
            if trim_bruta.contains('’') || trim_bruta.starts_with(['“', '"']) {
                em_citacao_aninhada = false;
                if !trim_bruta.starts_with(['“', '"']) {
                    continue;
                }
            } else {
                continue;
            }
        }
        let s = limpar_citado(bruta);
        if s.is_empty() {
            continue;
        }
        if linha_so_reticencias(&s) {
            if let Some(ult) = out.last_mut() {
                ult.reticencias_apos = true;
            }
            continue;
        }
        if RE_CABECALHO_BLOCO.is_match(&s) {
            cur = CursorBloco::default();
            em_cabecalho_agrupamento = true;
            continue;
        }
        let reticencias = s.matches("....").count() > 0;
        let vetado = s.to_uppercase().contains("(VETADO)");
        if let Some(cam) = cur.ler(&s) {
            em_cabecalho_agrupamento = false;
            out.push(DispositivoInstrucao {
                caminho: cam,
                texto: s,
                linha: linha_base + j,
                reticencias,
                reticencias_apos: false,
                vetado,
            });
        } else if !em_cabecalho_agrupamento {
            if let Some(ult) = out.last_mut() {
                if !ult.texto.is_empty() {
                    ult.texto.push(' ');
                }
                ult.texto.push_str(&s);
            }
        }
    }
    out
}

fn alvo(c: &regex::Captures) -> NormaAlvo {
    let tipo = tipo_slug(&c["tipo"]);
    let numero = c["num"].replace('.', "");
    let data_txt = c.name("data").map(|m| m.as_str());
    let data_z = data_txt.and_then(vigencia::data_numerica).map(|(z, _)| z);
    let data = data_z.map(nucleo::iso);
    let ano = data
        .as_ref()
        .and_then(|d| d.get(..4).and_then(|x| x.parse().ok()))
        .or_else(|| {
            data_txt
                .and_then(|x| {
                    x.split(|c: char| !c.is_ascii_digit())
                        .find(|p| p.len() == 4)
                })
                .and_then(|x| x.parse().ok())
        });
    let norma_id = data
        .as_ref()
        .map(|d| format!("br-federal-{tipo}-{d}-{numero}"));
    NormaAlvo {
        tipo,
        numero,
        ano,
        data,
        norma_id,
    }
}

fn operacao_modo(modo: &str) -> OperacaoInstrucao {
    let m = modo.to_lowercase();
    if m.contains("acrescid")
        || m.contains("acrescentad")
        || m.contains("incluíd")
        || m.contains("incluid")
    {
        OperacaoInstrucao::Acrescimo
    } else {
        OperacaoInstrucao::NovaRedacao
    }
}

static RE_REVOGA_ALVO: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(concat!(
        r"(?i)(?P<tipo>Lei\s+Complementar|Decreto-Lei|Medida\s+Provis[óo]ria|Emenda\s+Constitucional|Lei|Decreto)",
        r"\s+n[º°o.]?\s*(?P<num>[\d.]+)(?:\s*,\s*de\s+(?P<data>[^,\.;]+))?"
    ))
});
static RE_ART_REV: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(
        r"(?i)\bart(?:igo)?\.?\s*(\d{1,3}(?:\.\d{3})+|\d+)(?:º|°)?(?:[-–]([A-Z]{1,2}))?",
    )
});

static RE_NORMA_ID: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(r"^br-federal-(.+)-(\d{4})-(\d{2})-(\d{2})-(\d+(?:-\d+)?)$")
});

pub fn alvo_casa_norma_id(norma_id: &str, alvo: &NormaAlvo) -> bool {
    let Some(c) = RE_NORMA_ID.captures(norma_id) else {
        return alvo.norma_id.as_deref() == Some(norma_id);
    };
    if c[1] != alvo.tipo || c[5].replace('.', "") != alvo.numero.replace('.', "") {
        return false;
    }
    if let Some(data) = &alvo.data {
        return data == &format!("{}-{}-{}", &c[2], &c[3], &c[4]);
    }
    alvo.ano.is_none_or(|a| a.to_string() == c[2])
}

static RE_DISPO_QUALIFICADO: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(concat!(
        r"(?i)(?P<mod>par[áa]grafo\s+[úu]nico|§\s*\d+(?:º|°)?(?:[-–][A-Z])?|inciso\s+[IVXLCDM]+|al[íi]nea\s+[a-z])",
        r"\s+do\s+(?:caput\s+do\s+)?art\.?\s*(?P<num>\d{1,3}(?:\.\d{3})+|\d+)(?:º|°)?(?:[-–](?P<suf>[A-Z]{1,2}))?"
    ))
});
static RE_VERBO_REVOGA: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(r"(?i)\b(?:ficam\s+revogados|fica\s+revogad[ao]|revogam-se|revoga-se)\b")
});

fn caminho_revogado(prefixo: &str) -> Vec<String> {
    let mut out = Vec::new();
    for c in RE_DISPO_QUALIFICADO.captures_iter(prefixo) {
        let art = chave(sem_milhar(&c["num"]), c.name("suf").map(|m| m.as_str()));
        let m = c["mod"].to_lowercase();
        let mut cam = format!("art:{art}");
        if m.contains("único") || m.contains("unico") {
            cam.push_str("/par:unico");
        } else if m.trim_start().starts_with('§') {
            let n: String = m.chars().filter(char::is_ascii_digit).collect();
            if let Ok(n) = n.parse::<u32>() {
                let _ = write!(cam, "/par:{n}");
            }
        } else if m.starts_with("inciso") {
            let rom: String = m
                .to_uppercase()
                .chars()
                .filter(|x| "IVXLCDM".contains(*x))
                .collect();
            if let Some(n) = romano(&rom) {
                let _ = write!(cam, "/inc:{n}");
            }
        } else if m.starts_with("alínea") || m.starts_with("alinea") {
            if let Some(a) = m.chars().last().filter(char::is_ascii_lowercase) {
                let _ = write!(cam, "/ali:{a}");
            }
        }
        out.push(cam);
    }
    if out.is_empty() {
        for r in RE_ART_REV.captures_iter(prefixo) {
            let num = chave(sem_milhar(&r[1]), r.get(2).map(|m| m.as_str()));
            out.push(format!("art:{num}"));
        }
    }
    out.sort();
    out.dedup();
    out
}

static RE_ART_TOKEN_LISTA: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(r"(\d{1,3}(?:\.\d{3})+|\d+)(?:º|°)?(?:[-–]([A-Z]{1,2}))?")
});
static RE_ROMANO_TOKEN_LISTA: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"\b([IVXLCDM]{1,8})\b"));
static RE_NUMERO_TOKEN_LISTA: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"\b(\d{1,2})\s*(?:º|°)?"));

fn separador_e_faixa(sep: &str) -> bool {
    let x = sep.trim().to_lowercase();
    x == "a"
        || x == "ao"
        || x == "até"
        || x == "ate"
        || x.ends_with(" ao")
        || x.ends_with(" a")
        || x.ends_with(" até")
}

fn expandir_artigos_expr(expr: &str) -> Vec<String> {
    let mut out = Vec::new();
    let mut anterior: Option<(u32, Option<String>, usize)> = None;
    for c in RE_ART_TOKEN_LISTA.captures_iter(expr) {
        let Some(m0) = c.get(0) else {
            continue;
        };
        let n = sem_milhar(&c[1]);
        let suf = c.get(2).map(|m| m.as_str().to_string());
        let pos = m0.start();
        let mut incluir = true;
        if let Some((p, ps, fim)) = anterior {
            if suf.is_none() && ps.is_none() && n > p && separador_e_faixa(&expr[fim..pos]) {
                for k in p + 1..n {
                    let x = k.to_string();
                    if !out.contains(&x) {
                        out.push(x);
                    }
                }
            }
        }
        let x = chave(n, suf.as_deref());
        if incluir && !out.contains(&x) {
            out.push(x);
        }
        incluir = false;
        let _ = incluir;
        anterior = Some((n, suf, m0.end()));
    }
    out
}

fn expandir_romanos_lista(texto: &str) -> Vec<u32> {
    let mut out = Vec::new();
    let mut anterior: Option<(u32, usize)> = None;
    for c in RE_ROMANO_TOKEN_LISTA.captures_iter(texto) {
        let Some(m0) = c.get(0) else {
            continue;
        };
        let Some(n) = romano(&c[1]) else {
            continue;
        };
        let pos = m0.start();
        if let Some((p, fim)) = anterior {
            if n > p && separador_e_faixa(&texto[fim..pos]) {
                out.extend(p + 1..n);
            }
        }
        if !out.contains(&n) {
            out.push(n);
        }
        anterior = Some((n, m0.end()));
    }
    out
}

fn expandir_numeros_lista(texto: &str) -> Vec<u32> {
    let mut out = Vec::new();
    let mut anterior: Option<(u32, usize)> = None;
    for c in RE_NUMERO_TOKEN_LISTA.captures_iter(texto) {
        let Some(m0) = c.get(0) else {
            continue;
        };
        let Ok(n) = c[1].parse::<u32>() else {
            continue;
        };
        let pos = m0.start();
        if let Some((p, fim)) = anterior {
            if n > p && separador_e_faixa(&texto[fim..pos]) {
                out.extend(p + 1..n);
            }
        }
        if !out.contains(&n) {
            out.push(n);
        }
        anterior = Some((n, m0.end()));
    }
    out
}

fn limpar_segmento_revogado(s: &str) -> &str {
    s.trim()
        .trim_start_matches(|c: char| c.is_whitespace())
        .trim_start_matches("e ")
        .trim_end_matches(['.', ',', ' '])
}

fn caminhos_segmento_revogado(segmento: &str) -> Vec<String> {
    let segmento = limpar_segmento_revogado(segmento);
    if segmento.is_empty() {
        return Vec::new();
    }
    let (expr, qualificadores) = match segmento.split_once(',') {
        Some((a, b)) => (a, b),
        None => (segmento, ""),
    };
    let artigos = expandir_artigos_expr(expr);
    if artigos.is_empty() {
        return Vec::new();
    }
    if qualificadores.trim().is_empty() {
        return artigos.into_iter().map(|a| format!("art:{a}")).collect();
    }
    let lower = qualificadores.to_lowercase();
    let par_unico = lower.contains("parágrafo único") || lower.contains("paragrafo unico");
    let pos_par = lower.find('§');
    let pos_inc = lower.find("inciso");
    let pars = pos_par
        .map(|p| expandir_numeros_lista(&qualificadores[p..]))
        .unwrap_or_default();
    let incs = pos_inc
        .map(|p| expandir_romanos_lista(&qualificadores[p..]))
        .unwrap_or_default();
    let itens = lower
        .find("itens")
        .or_else(|| lower.find("item "))
        .map(|p| expandir_numeros_lista(&qualificadores[p..]))
        .unwrap_or_default();
    let mut out = Vec::new();
    for art in artigos {
        let base = format!("art:{art}");
        let mut adicionou = par_unico;
        if par_unico {
            out.push(format!("{base}/par:unico"));
        }
        for p in &pars {
            out.push(format!("{base}/par:{p}"));
            adicionou = true;
        }
        let inc_sob_par =
            pos_par.is_some_and(|pp| pos_inc.is_some_and(|pi| pp < pi)) && pars.len() == 1;
        let mut caminhos_inc = Vec::new();
        for i in &incs {
            if inc_sob_par {
                caminhos_inc.push(format!("{base}/par:{}/inc:{i}", pars[0]));
            } else {
                caminhos_inc.push(format!("{base}/inc:{i}"));
            }
        }
        if itens.is_empty() {
            for cam in caminhos_inc {
                out.push(cam);
                adicionou = true;
            }
        } else {
            for inc in caminhos_inc {
                for item in &itens {
                    out.push(format!("{inc}/item:{item}"));
                    adicionou = true;
                }
            }
        }
        if !adicionou {
            out.push(base);
        }
    }
    out
}

fn caminhos_revogados_multilinha(prefixo: &str) -> Vec<String> {
    let lower = prefixo.to_lowercase();
    let Some(pos) = lower.rfind("art.").or_else(|| lower.rfind("arts.")) else {
        return Vec::new();
    };
    let mut lista = &prefixo[pos..];
    if let Some(p) = lista.find(char::is_whitespace) {
        lista = &lista[p..];
    }
    let mut out = Vec::new();
    for parte in lista.split(';') {
        out.extend(caminhos_segmento_revogado(parte));
    }
    out.sort();
    out.dedup();
    out
}

static RE_SUBITEM_ART_FINAL: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(
        r"(?i)(?:,\s*ambos\s+)?d[oa]\s+(?:caput\s+d[oa]\s+)?art(?:igo)?\.?\s*(\d{1,3}(?:\.\d{3})+|\d+)(?:º|°)?(?:[-–]([A-Z]{1,2}))?",
    )
});
static RE_SUBITEM_SO_ART: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(
        r"(?i)\bart(?:igo)?\.?\s*(\d{1,3}(?:\.\d{3})+|\d+)(?:º|°)?(?:[-–]([A-Z]{1,2}))?",
    )
});
static RE_SUBITEM_ALINEA: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r#"(?i)\bal[íi]nea\s+[“"']?([a-z])[”"']?"#));
static RE_SPLIT_SUBCLAUSULA: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"(?i)\s+e\s+(?:os?|as?)\s+"));

fn caminhos_clausula_sob_artigo(base: &str, clausula: &str) -> Vec<String> {
    let lower = clausula.to_lowercase();
    let par_unico = lower.contains("parágrafo único") || lower.contains("paragrafo unico");
    let pos_par = lower.find('§');
    let pos_inc = lower.find("inciso");
    let pos_ali = lower.find("alínea").or_else(|| lower.find("alinea"));

    let pars: Vec<String> = if par_unico {
        vec!["unico".into()]
    } else if let Some(p) = pos_par {
        expandir_numeros_lista(&clausula[p..])
            .into_iter()
            .map(|n| n.to_string())
            .collect()
    } else {
        Vec::new()
    };

    let incs: Vec<u32> = pos_inc.map_or_else(Vec::new, |p| {
        let fim = pos_par.filter(|&pp| pp > p).unwrap_or(clausula.len());
        expandir_romanos_lista(&clausula[p..fim])
    });

    let alis: Vec<String> = if pos_ali.is_some() {
        RE_SUBITEM_ALINEA
            .captures_iter(clausula)
            .map(|c| c[1].to_lowercase())
            .collect()
    } else {
        Vec::new()
    };

    let mut bases = if pars.is_empty() {
        vec![base.to_string()]
    } else {
        pars.iter().map(|p| format!("{base}/par:{p}")).collect()
    };
    if !incs.is_empty() {
        let mut novos = Vec::new();
        for b in &bases {
            for i in &incs {
                novos.push(format!("{b}/inc:{i}"));
            }
        }
        bases = novos;
    }
    if !alis.is_empty() {
        let mut novos = Vec::new();
        for b in &bases {
            for a in &alis {
                novos.push(format!("{b}/ali:{a}"));
            }
        }
        bases = novos;
    }
    bases
}

pub fn caminhos_subitem_revogado(subitem: &str) -> Vec<String> {
    let t = subitem
        .trim()
        .trim_start_matches(|c: char| c.is_ascii_lowercase())
        .trim_start_matches([')', '.', ' '])
        .trim_end_matches([';', '.', ' ']);
    if t.to_lowercase().contains("anexo ") {
        return Vec::new();
    }
    if let Some(m) = RE_SUBITEM_ART_FINAL.captures_iter(t).last() {
        let Some(m0) = m.get(0) else {
            return Vec::new();
        };
        let art = chave(sem_milhar(&m[1]), m.get(2).map(|x| x.as_str()));
        let base = format!("art:{art}");
        let prefixo = t[..m0.start()].trim();
        let mut out = Vec::new();
        for parte in RE_SPLIT_SUBCLAUSULA.split(prefixo) {
            let p = parte.trim();
            if p.is_empty() {
                continue;
            }
            out.extend(caminhos_clausula_sob_artigo(&base, p));
        }
        return out;
    }
    if let Some(m) = RE_SUBITEM_SO_ART.captures(t) {
        let art = chave(sem_milhar(&m[1]), m.get(2).map(|x| x.as_str()));
        return vec![format!("art:{art}")];
    }
    Vec::new()
}

fn instrucao_revogacao_item(
    item: &str,
    linha: usize,
    ordem: usize,
    artigo_pl: Option<String>,
) -> Option<Instrucao> {
    if let Some((cabeca, corpo)) = item.split_once(':') {
        let lower_cab = cabeca.to_lowercase();
        if lower_cab.contains("seguintes dispositivos") {
            let a = RE_REVOGA_ALVO.captures_iter(cabeca).last()?;
            let alvo = alvo(&a);
            let mut cams = Vec::new();
            for sub in corpo.split(';') {
                let s = sub.trim();
                if s.is_empty() {
                    continue;
                }
                let s = s.strip_prefix("e ").unwrap_or(s);
                cams.extend(caminhos_subitem_revogado(s));
            }
            cams.sort();
            cams.dedup();
            if cams.is_empty() {
                return None;
            }
            let dispositivos = cams
                .into_iter()
                .map(|caminho| DispositivoInstrucao {
                    caminho,
                    texto: String::new(),
                    linha,
                    reticencias: false,
                    reticencias_apos: false,
                    vetado: false,
                })
                .collect();
            return Some(Instrucao {
                ordem,
                artigo_pl,
                operacao: OperacaoInstrucao::Revogacao,
                alvo,
                comando: item.trim().to_string(),
                dispositivos,
                linha,
            });
        }
    }
    let mut alvos = RE_REVOGA_ALVO.captures_iter(item).collect::<Vec<_>>();
    let a = alvos.pop()?;
    let alvo = alvo(&a);
    let ini = a.get(0).map_or(0, |m| m.start());
    let prefixo = &item[..ini];
    let mut cams = caminhos_revogados_multilinha(prefixo);
    if cams.is_empty() {
        if prefixo.to_lowercase().contains("art") {
            return None;
        }
        cams.push("integral".into());
    }
    let dispositivos = cams
        .into_iter()
        .map(|caminho| DispositivoInstrucao {
            caminho,
            texto: String::new(),
            linha,
            reticencias: false,
            reticencias_apos: false,
            vetado: false,
        })
        .collect::<Vec<_>>();
    Some(Instrucao {
        ordem,
        artigo_pl,
        operacao: OperacaoInstrucao::Revogacao,
        alvo,
        comando: item.trim().to_string(),
        dispositivos,
        linha,
    })
}

fn instrucao_agrupamentos(
    item: &str,
    linha: usize,
    ordem: usize,
    artigo_pl: Option<String>,
) -> Option<Instrucao> {
    let lower = item.to_lowercase();
    if !(lower.contains("agrupamentos de artigos") && lower.contains("livro iv")) {
        return None;
    }
    let a = RE_REVOGA_ALVO.captures_iter(item).last()?;
    Some(Instrucao {
        ordem,
        artigo_pl,
        operacao: OperacaoInstrucao::ReorganizacaoAgrupamentos,
        alvo: alvo(&a),
        comando: item.trim().to_string(),
        dispositivos: vec![DispositivoInstrucao {
            caminho: "livro:iv/agrupamentos".into(),
            texto: item.trim().to_string(),
            linha,
            reticencias: false,
            reticencias_apos: false,
            vetado: false,
        }],
        linha,
    })
}

fn revogacoes_multilinha(
    linhas: &[String],
    inicio: usize,
    ordem_base: usize,
) -> Option<(Vec<Instrucao>, usize)> {
    let ln = &linhas[inicio];
    if !ln.to_lowercase().contains("revogam-se:") {
        return None;
    }
    let artigo_pl = RE_ART_PL.captures(ln).map(|x| x[1].to_string());
    let mut itens = Vec::new();
    let mut j = inicio + 1;
    while j < linhas.len() {
        let x = &linhas[j];
        let lower = x.to_lowercase();
        if lower.starts_with("justificação") || RE_ART_PL.is_match(x) {
            break;
        }
        if RE_INICIO_INC.is_match(x)
            || lower.starts_with("parágrafo único")
            || lower.starts_with("paragrafo unico")
        {
            itens.push(x.clone());
        } else if let Some(ult) = itens.last_mut() {
            ult.push(' ');
            ult.push_str(x);
        }
        j += 1;
    }
    let mut out = Vec::new();
    for item in itens {
        let ordem = ordem_base + out.len() + 1;
        if let Some(x) = instrucao_agrupamentos(&item, inicio + 1, ordem, artigo_pl.clone()) {
            out.push(x);
        } else if let Some(x) =
            instrucao_revogacao_item(&item, inicio + 1, ordem, artigo_pl.clone())
        {
            out.push(x);
        }
    }
    Some((out, j))
}

fn revogacoes_na_linha(ln: &str, linha: usize, ordem_base: usize) -> Vec<Instrucao> {
    let Some(verbo) = RE_VERBO_REVOGA.find(ln) else {
        return Vec::new();
    };
    let depois = &ln[verbo.end()..];
    let desloc = verbo.end();
    let mut out = Vec::new();
    for a in RE_REVOGA_ALVO.captures_iter(depois) {
        let alvo = alvo(&a);
        let ini = a.get(0).map_or(0, |m| m.start());
        let prefixo = &depois[..ini];
        let mut cams = caminho_revogado(prefixo);
        if cams.is_empty() {
            cams.push("integral".into());
        }
        let dispositivos = cams
            .into_iter()
            .map(|caminho| DispositivoInstrucao {
                caminho,
                texto: String::new(),
                linha,
                reticencias: false,
                reticencias_apos: false,
                vetado: false,
            })
            .collect::<Vec<_>>();
        if dispositivos.is_empty() {
            continue;
        }
        out.push(Instrucao {
            ordem: ordem_base + out.len() + 1,
            artigo_pl: RE_ART_PL.captures(ln).map(|x| x[1].to_string()),
            operacao: OperacaoInstrucao::Revogacao,
            alvo,
            comando: ln[desloc..].trim().to_string(),
            dispositivos,
            linha,
        });
    }
    out
}

#[expect(
    clippy::too_many_lines,
    reason = "laço único sobre as linhas que alterna entre caput da instrução e bloco citado"
)]
pub fn extrair(texto: &str) -> Vec<Instrucao> {
    let linhas = juntar_linhas(texto);
    let mut out = Vec::new();
    let mut i = 0usize;
    while i < linhas.len() {
        let ln = &linhas[i];
        if ln.to_uppercase().starts_with("JUSTIFICAÇÃO") {
            break;
        }
        if let Some(c) = RE_COMANDO.captures(ln) {
            let alvo = alvo(&c);
            let modo = c.name("modo").map_or("", |m| m.as_str());
            let artigo_pl_num = c
                .name("artigo")
                .and_then(|m| RE_ART_PL.captures(m.as_str()))
                .or_else(|| RE_ART_PL.captures(ln))
                .and_then(|x| x[1].parse::<u32>().ok());
            let mut bloco = Vec::new();
            let mut j = i + 1;
            while j < linhas.len() {
                let b = linhas[j].clone();
                let fecha = b.contains("(NR)") || b.contains("(AC)") || b.trim_end().ends_with('”');
                bloco.push(b);
                j += 1;
                if fecha {
                    if j < linhas.len() && continua_bloco_citado(&linhas[j], artigo_pl_num) {
                        continue;
                    }
                    break;
                }
            }
            let artigo_pl = c
                .name("artigo")
                .and_then(|m| RE_ART_PL.captures(m.as_str()))
                .or_else(|| RE_ART_PL.captures(ln))
                .map(|x| x[1].to_string());
            let operacao = operacao_modo(modo);
            let dispositivos = parse_bloco(&bloco, i + 2);
            let mut artigos_renumera = Vec::new();
            if operacao == OperacaoInstrucao::NovaRedacao {
                for d in dispositivos
                    .iter()
                    .filter(|d| d.caminho.ends_with("/par:1"))
                {
                    if let Some(art) = d.caminho.split('/').next() {
                        let unico = format!("{art}/par:unico");
                        if !dispositivos.iter().any(|x| x.caminho == unico)
                            && !artigos_renumera.iter().any(|x| x == art)
                        {
                            artigos_renumera.push(art.to_string());
                        }
                    }
                }
            }
            let total_artigos = dispositivos
                .iter()
                .filter_map(|d| d.caminho.split('/').next())
                .collect::<std::collections::HashSet<_>>()
                .len();
            let renumera = !artigos_renumera.is_empty() && total_artigos <= 3;
            out.push(Instrucao {
                ordem: out.len() + 1,
                artigo_pl: artigo_pl.clone(),
                operacao: operacao.clone(),
                alvo: alvo.clone(),
                comando: ln.clone(),
                dispositivos,
                linha: i + 1,
            });
            if renumera {
                for art in artigos_renumera {
                    out.push(Instrucao {
                        ordem: out.len() + 1,
                        artigo_pl: artigo_pl.clone(),
                        operacao: OperacaoInstrucao::RenumeracaoImplicita,
                        alvo: alvo.clone(),
                        comando: ln.clone(),
                        dispositivos: vec![DispositivoInstrucao {
                            caminho: format!("{art}/par:unico"),
                            texto: "renumeração implícita para § 1º".into(),
                            linha: i + 1,
                            reticencias: false,
                            reticencias_apos: false,
                            vetado: false,
                        }],
                        linha: i + 1,
                    });
                }
            }
            i = j;
            continue;
        }
        let lower = ln.to_lowercase();
        if lower.contains("revog") && RE_ART_PL.is_match(ln) {
            if let Some((xs, j)) = revogacoes_multilinha(&linhas, i, out.len()) {
                out.extend(xs);
                i = j;
                continue;
            }
            out.extend(revogacoes_na_linha(ln, i + 1, out.len()));
        }
        i += 1;
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn pl_4315_acrescimo_art_102_a() {
        let t = "Art. 1º A Lei nº 14.133, de 1º de abril de 2021, passa a vigorar\nacrescida do art. 102-A:\n\"Art. 102-A. Nas contratações de obras:\nI – a transferência;\n§1º O valor da garantia.\n§ 2º Alternativamente.\n§4º O custo estimado vencedor.” (NR)\nArt. 2º Esta Lei entra em vigor na data de sua publicação.";
        let ins = extrair(t);
        assert_eq!(ins.len(), 1, "{ins:?}");
        let x = &ins[0];
        assert_eq!(x.operacao, OperacaoInstrucao::Acrescimo);
        assert_eq!(
            x.alvo.norma_id.as_deref(),
            Some("br-federal-lei-2021-04-01-14133")
        );
        let cams: Vec<_> = x.dispositivos.iter().map(|d| d.caminho.as_str()).collect();
        assert!(cams.contains(&"art:102-A"), "{cams:?}");
        assert!(cams.contains(&"art:102-A/inc:1"), "{cams:?}");
        assert!(cams.contains(&"art:102-A/par:1"), "{cams:?}");
        assert!(cams.contains(&"art:102-A/par:4"), "{cams:?}");
    }

    #[test]
    fn lei_15210_real_extrai_art_44_a() {
        let t = include_str!("../../../federal/br-federal-lei-2025-09-16-15210.md");
        let ins = extrair(t);
        assert!(!ins.is_empty(), "sem instruções");
        assert_eq!(
            ins[0].alvo.norma_id.as_deref(),
            Some("br-federal-lei-2021-04-01-14133"),
            "{:?}",
            ins[0].alvo
        );
        assert!(
            ins[0].dispositivos.iter().any(|d| d.caminho == "art:44-A"),
            "{ins:?}"
        );
    }

    #[test]
    fn comando_com_hierarquia_antes_da_lei() {
        let t = "Art. 1º A Subseção I da Seção IV do Capítulo II do Título II da [Lei nº 14.133, de 1º de abril de 2021](https://normas.leg.br/x) (Lei de Licitações), passa a vigorar acrescida do seguinte art. 44-A:\n\n“Art. 44-A. Texto.\n\n§ 5º (VETADO).”";
        let ins = extrair(t);
        assert_eq!(ins.len(), 1, "{ins:?}");
        assert_eq!(
            ins[0].alvo.norma_id.as_deref(),
            Some("br-federal-lei-2021-04-01-14133")
        );
        assert!(
            ins[0]
                .dispositivos
                .iter()
                .any(|d| d.caminho == "art:44-A/par:5"),
            "{:?}",
            ins[0].dispositivos
        );
    }

    #[test]
    fn reticencias_atualizam_contexto_sem_texto() {
        let b = vec![
            "“Art. 79. ........".into(),
            "§ 1º ..............".into(),
            "VII – texto novo.” (NR)".into(),
        ];
        let d = parse_bloco(&b, 1);
        assert_eq!(d.len(), 3);
        assert!(d[0].reticencias && d[1].reticencias && !d[2].reticencias);
        assert_eq!(d[2].caminho, "art:79/par:1/inc:7");
    }
    #[test]
    fn varios_blocos_nr_no_mesmo_artigo_sao_preservados() {
        let t15266 = include_str!("../../../federal/br-federal-lei-2025-11-21-15266.md");
        let ins = extrair(t15266);
        let arts: Vec<_> = ins[0]
            .dispositivos
            .iter()
            .filter(|d| d.caminho.matches('/').count() == 0)
            .map(|d| d.caminho.as_str())
            .collect();
        for esperado in ["art:79", "art:87", "art:174", "art:175"] {
            assert!(arts.contains(&esperado), "{esperado} ausente em {arts:?}");
        }

        let mp = include_str!("../../../federal/br-federal-medida-provisoria-2023-03-31-1167.md");
        let ins = extrair(mp);
        let caminhos: Vec<_> = ins
            .iter()
            .flat_map(|x| x.dispositivos.iter().map(|d| d.caminho.as_str()))
            .collect();
        assert!(caminhos.contains(&"art:191"), "{caminhos:?}");
        assert!(caminhos.contains(&"art:193"), "{caminhos:?}");
    }

    #[test]
    fn revogacoes_reconhecem_paragrafo_unico_e_lei_integral() {
        let mp = include_str!("../../../federal/br-federal-medida-provisoria-2023-03-31-1167.md");
        let ins = extrair(mp);
        let rev = ins
            .iter()
            .find(|x| x.operacao == OperacaoInstrucao::Revogacao);
        assert!(rev.is_some(), "{ins:?}");
        let rev = rev.unwrap();
        assert_eq!(rev.alvo.numero, "14133");
        assert_eq!(rev.alvo.ano, Some(2021));
        assert_eq!(
            rev.dispositivos[0].caminho, "art:191/par:unico",
            "{:?}",
            rev.dispositivos
        );

        let lei = include_str!("../../../federal/br-federal-lei-2026-06-26-15441.md");
        let ins = extrair(lei);
        assert!(
            ins.iter().any(|x| {
                x.operacao == OperacaoInstrucao::Revogacao
                    && x.alvo.numero == "11762"
                    && x.dispositivos.iter().any(|d| d.caminho == "integral")
            }),
            "{ins:?}"
        );

        let ins = extrair(
            "Art. 1º Fica revogado o § 1º do art. 65 da Lei nº 8.666, de 21 de junho de 1993.",
        );
        assert!(
            ins.iter().any(|x| {
                x.operacao == OperacaoInstrucao::Revogacao
                    && x.dispositivos.iter().any(|d| d.caminho == "art:65/par:1")
            }),
            "{ins:?}"
        );
    }

    #[test]
    fn artigo_sem_aspa_de_abertura_com_reticencias_continua_o_bloco() {
        let t = "Art. 2º A Lei nº 10.406, de 10 de janeiro de 2002, passa a vigorar com a seguinte redação:\n“Art. 532. Estipulado o pagamento.\nParágrafo único. Texto.”\nArt. 533. ..................................................................................\nII - é anulável a troca.”\n“Art. 538. Considera-se doação.”\nArt. 3º Esta Lei entra em vigor na data de sua publicação.";
        let ins = extrair(t);
        let cams: Vec<_> = ins[0]
            .dispositivos
            .iter()
            .map(|d| d.caminho.as_str())
            .collect();
        assert!(cams.contains(&"art:532"), "{cams:?}");
        assert!(cams.contains(&"art:533"), "{cams:?}");
        assert!(cams.contains(&"art:533/inc:2"), "{cams:?}");
        assert!(cams.contains(&"art:538"), "{cams:?}");
    }

    #[test]
    fn paragrafo_minusculo_em_continuacao_nao_abre_dispositivo() {
        let t = "Art. 2º A Lei nº 10.406, de 10 de janeiro de 2002, passa a vigorar com a seguinte redação:\n“Art. 1.363. ...............................................................................\n§ 1° O fiduciante responde pelos encargos, observado o\nparágrafo único do art. 1.368-B.\n§ 2° Caso o credor não consolide a propriedade.”\nArt. 3º Esta Lei entra em vigor na data de sua publicação.";
        let ins = extrair(t);
        let cams: Vec<_> = ins[0]
            .dispositivos
            .iter()
            .map(|d| d.caminho.as_str())
            .collect();
        assert!(cams.contains(&"art:1363/par:1"), "{cams:?}");
        assert!(cams.contains(&"art:1363/par:2"), "{cams:?}");
        assert!(!cams.contains(&"art:1363/par:unico"), "{cams:?}");
    }

    #[test]
    fn paragrafo_numerado_em_remissao_continua_o_texto_anterior() {
        let t = "Art. 2º A Lei nº 10.406, de 10 de janeiro de 2002, passa a vigorar com a seguinte redação:\n“Art. 55. Aos associados de uma mesma categoria deverão ser assegurados\npelo estatuto direitos iguais.\nParágrafo único. Admite-se peso diverso, ressalvado o disposto no\n§ 1º do art. 59 deste Código.”\n“Art. 59. ..................................................................................:\n§ 1º Para as deliberações a que se referem os incisos I e II deste artigo, os votos terão o mesmo peso.”\nArt. 3º Esta Lei entra em vigor na data de sua publicação.";
        let ins = extrair(t);
        let d = &ins[0].dispositivos;
        assert!(!d.iter().any(|x| x.caminho == "art:55/par:1"), "{d:?}");
        let paru = d
            .iter()
            .find(|x| x.caminho == "art:55/par:unico")
            .unwrap_or_else(|| panic!("{d:?}"));
        assert!(paru.texto.contains("§ 1º do art. 59"), "{paru:?}");
        assert!(d.iter().any(|x| x.caminho == "art:59/par:1"), "{d:?}");
    }

    #[test]
    fn reticencias_sozinhas_nao_contaminam_o_dispositivo_anterior() {
        let t = "Art. 2º A Lei nº 10.406, de 10 de janeiro de 2002, passa a vigorar com a seguinte redação:\n“Art. 1.548. É nulo o casamento contraído:\nI-A - por quem ainda não atingiu a idade núbil;\n..........................................................................................\nIII - por pessoas mencionadas no inciso II do art. 3º deste Código.”\nArt. 3º Esta Lei entra em vigor na data de sua publicação.";
        let ins = extrair(t);
        let d = &ins[0].dispositivos;
        let inc = d
            .iter()
            .find(|x| x.caminho == "art:1548/inc:1-A")
            .unwrap_or_else(|| panic!("{d:?}"));
        assert!(!inc.reticencias, "{inc:?}");
        assert!(inc.reticencias_apos, "{inc:?}");
        assert!(d.iter().any(|x| x.caminho == "art:1548/inc:3"), "{d:?}");
    }

    #[test]
    fn sufixo_de_artigo_com_espaco_apos_o_traco_e_preservado() {
        let t = "Art. 2º A Lei nº 10.406, de 10 de janeiro de 2002, passa a vigorar com a seguinte redação:\n“Art. 771. Sob pena de perder o direito à indenização, o segurado.\nParágrafo único. Texto.”\n“Art. 771- B. A provocação dolosa de sinistro gera a perda do direito à indenização.”\nArt. 3º Esta Lei entra em vigor na data de sua publicação.";
        let ins = extrair(t);
        let cams: Vec<_> = ins[0]
            .dispositivos
            .iter()
            .map(|d| d.caminho.as_str())
            .collect();
        assert!(cams.contains(&"art:771"), "{cams:?}");
        assert!(cams.contains(&"art:771-B"), "{cams:?}");
        assert_eq!(cams.iter().filter(|x| **x == "art:771").count(), 1);
    }

    #[test]
    fn paragrafo_unico_com_maiuscula_no_art_394_e_estrutural() {
        let t = "Art. 2º A Lei nº 10.406, de 10 de janeiro de 2002, passa a vigorar com a seguinte redação:\n“Art. 394. Considera-se em mora o devedor que não efetuar o pagamento e o credor que não o receber no tempo, lugar e forma que a lei ou a convenção estabelecer.\nParágrafo Único. Nas obrigações negativas, o devedor incorre em mora desde o dia em que executou o ato em que devia se abster.”\nArt. 3º Esta Lei entra em vigor na data de sua publicação.";
        let ins = extrair(t);
        let cams: Vec<_> = ins[0]
            .dispositivos
            .iter()
            .map(|d| d.caminho.as_str())
            .collect();
        assert!(cams.contains(&"art:394/par:unico"), "{cams:?}");
    }

    #[test]
    fn artigos_sem_numero_no_e_notariado_viram_limites_sinteticos() {
        let t = "Art. 2º A Lei nº 10.406, de 10 de janeiro de 2002, passa a vigorar com a seguinte redação:\n“Art. 2.027. A partilha sucessória é anulável.\nParágrafo único. Texto.”\n“Art. . Salvo disposição legal em sentido contrário, a validade depende de assinatura qualificada.”\n“Art. . Este Capítulo estabelece normas gerais.\nParágrafo único. Texto notarial.”\nArt. 3º Esta Lei entra em vigor na data de sua publicação.";
        let ins = extrair(t);
        let cams: Vec<_> = ins[0]
            .dispositivos
            .iter()
            .map(|d| d.caminho.as_str())
            .collect();
        assert!(cams.contains(&"art:2027"), "{cams:?}");
        assert!(cams.contains(&"art:sem-numero-1"), "{cams:?}");
        assert!(cams.contains(&"art:sem-numero-2"), "{cams:?}");
        assert!(cams.contains(&"art:sem-numero-2/par:unico"), "{cams:?}");
        assert_eq!(
            cams.iter().filter(|x| **x == "art:2027/par:unico").count(),
            1,
            "{cams:?}"
        );
    }

    #[test]
    fn ruido_de_paginacao_do_senado_nao_contamina_o_bloco() {
        let t = "Art. 2º A Lei nº 10.406, de 10 de janeiro de 2002, passa a vigorar com a seguinte redação:\n“Art. 4º Texto antes\nSF/25318.37245-03\nda quebra.”\nArt. 3º Esta Lei entra em vigor na data de sua publicação.";
        let ins = extrair(t);
        assert_eq!(ins.len(), 1, "{ins:?}");
        assert_eq!(ins[0].dispositivos.len(), 1, "{ins:?}");
        assert!(
            !ins[0].dispositivos[0].texto.contains("SF/25318"),
            "{:?}",
            ins[0].dispositivos[0].texto
        );
    }

    #[test]
    fn nova_redacao_com_paragrafo_primeiro_emite_renumeracao_implicita() {
        let t = "Art. 1º A Lei nº 14.133, de 1º de abril de 2021, passa a vigorar com a seguinte redação:\n“Art. 10. Texto.\n\n§ 1º Novo texto.\n\n§ 2º Outro.” (NR)";
        let ins = extrair(t);
        assert!(
            ins.iter().any(|x| {
                x.operacao == OperacaoInstrucao::RenumeracaoImplicita
                    && x.dispositivos[0].caminho == "art:10/par:unico"
            }),
            "{ins:?}"
        );
    }

    #[test]
    fn revogacao_multilinha_expande_normas_dispositivos_faixas_e_agrupamentos() {
        let t = "Art. 20. Revogam-se:\nI - a Lei nº 8.971, de 29 de dezembro de 1994;\nVII - os arts. 447, § 1º e incisos I, II, III e IV; 610; 639; 733; 734, §§ 1º, 2º e 3º; 760, incisos I e II e §§ 1º e 2º, todos da Lei nº 13.105, de 16 de março de 2015 (Código de Processo Civil);\nX - os arts. 181 e 182 do Decreto-Lei nº 2.848, de 7 de dezembro de 1940 (Código Penal); e\nXI - os arts. 1.039 ao 1.041; 1.783-A, §§ 4º ao 5; e 2.042, todos da Lei nº 10.406, de 10 de janeiro de 2002 (Código Civil).\nParágrafo único. Ficam suprimidos todos os agrupamentos de artigos do Livro IV da Parte Especial da Lei nº 10.406, de 10 de janeiro de 2002 (Código Civil), existentes até a vigência desta Lei, sejam Títulos, Subtítulos, Capítulos ou Seções, passando o referido Livro IV a vigorar com os agrupamentos constantes do art. 1º desta Lei.\nJUSTIFICAÇÃO";
        let ins = extrair(t);
        assert!(
            ins.iter().any(|x| x.alvo.numero == "8971"
                && x.dispositivos.iter().any(|d| d.caminho == "integral")),
            "{ins:?}"
        );
        let cpc = ins
            .iter()
            .find(|x| x.alvo.numero == "13105")
            .unwrap_or_else(|| panic!("{ins:?}"));
        let cams: Vec<_> = cpc
            .dispositivos
            .iter()
            .map(|d| d.caminho.as_str())
            .collect();
        for esperado in [
            "art:447/par:1",
            "art:447/par:1/inc:1",
            "art:610",
            "art:734/par:3",
            "art:760/inc:2",
            "art:760/par:2",
        ] {
            assert!(cams.contains(&esperado), "{esperado} ausente em {cams:?}");
        }
        let cp = ins
            .iter()
            .find(|x| x.alvo.numero == "2848")
            .unwrap_or_else(|| panic!("{ins:?}"));
        assert_eq!(cp.alvo.tipo, "decreto-lei", "{cp:?}");
        let cc = ins
            .iter()
            .rfind(|x| x.alvo.numero == "10406" && x.operacao == OperacaoInstrucao::Revogacao)
            .unwrap_or_else(|| panic!("{ins:?}"));
        let cams: Vec<_> = cc.dispositivos.iter().map(|d| d.caminho.as_str()).collect();
        for esperado in [
            "art:1039",
            "art:1040",
            "art:1041",
            "art:1783-A/par:4",
            "art:1783-A/par:5",
            "art:2042",
        ] {
            assert!(cams.contains(&esperado), "{esperado} ausente em {cams:?}");
        }
        assert!(
            ins.iter()
                .any(|x| x.operacao == OperacaoInstrucao::ReorganizacaoAgrupamentos),
            "{ins:?}"
        );
    }

    #[test]
    fn renumeracao_implicita_em_bloco_misto_acompanha_o_artigo_com_paragrafos() {
        let t = "Art. 1º A Lei nº 14.133, de 1º de abril de 2021, passa a vigorar com a seguinte redação:\n“Art. 5. Texto preservado.\nParágrafo único. Texto.”\n“Art. 10. Texto.\n§ 1º Novo texto.\n§ 2º Outro.” (NR)";
        let ins = extrair(t);
        assert!(
            ins.iter().any(|x| {
                x.operacao == OperacaoInstrucao::RenumeracaoImplicita
                    && x.dispositivos[0].caminho == "art:10/par:unico"
            }),
            "{ins:?}"
        );
        assert!(
            !ins.iter().any(|x| {
                x.operacao == OperacaoInstrucao::RenumeracaoImplicita
                    && x.dispositivos[0].caminho == "art:5/par:unico"
            }),
            "{ins:?}"
        );
    }

    #[test]
    fn lc227_extrai_alteracoes_e_revogacoes_sobre_lc214() {
        let t = include_str!("../../../federal/br-federal-lei-complementar-2026-01-13-227.md");
        let ins = extrair(t);
        let alt214 = ins
            .iter()
            .find(|x| {
                x.operacao == OperacaoInstrucao::NovaRedacao
                    && alvo_casa_norma_id("br-federal-lei-complementar-2025-01-16-214", &x.alvo)
            })
            .unwrap_or_else(|| panic!("alteração da LC 214 ausente"));
        let cams_alt: Vec<_> = alt214
            .dispositivos
            .iter()
            .filter(|d| !d.reticencias)
            .map(|d| d.caminho.as_str())
            .collect();
        for esperado in [
            "art:3/par:3",
            "art:7-A",
            "art:341-C",
            "art:344/par:unico/inc:4",
            "art:348/par:3",
            "art:348/par:4",
            "art:482-A",
            "art:544/inc:3",
        ] {
            assert!(
                cams_alt.contains(&esperado),
                "{esperado} ausente nas alterações da LC 227"
            );
        }
        let art544_iii = alt214
            .dispositivos
            .iter()
            .find(|d| d.caminho == "art:544/inc:3")
            .unwrap_or_else(|| panic!("art:544/inc:3 ausente"));
        assert!(
            art544_iii.texto.contains("168 a 171") && !art544_iii.texto.contains("ANEXO VII"),
            "{}",
            art544_iii.texto
        );

        let rev214 = ins
            .iter()
            .find(|x| {
                x.operacao == OperacaoInstrucao::Revogacao
                    && alvo_casa_norma_id("br-federal-lei-complementar-2025-01-16-214", &x.alvo)
            })
            .unwrap_or_else(|| panic!("revogação da LC 214 ausente"));
        let cams_rev: Vec<_> = rev214
            .dispositivos
            .iter()
            .map(|d| d.caminho.as_str())
            .collect();
        for esperado in [
            "art:11/par:8",
            "art:22/par:8",
            "art:22/par:9",
            "art:26/par:7",
            "art:64/par:5/inc:1/ali:b",
            "art:64/par:7",
            "art:201/inc:2/ali:c",
            "art:217",
            "art:350/par:3/inc:1",
            "art:481/par:3",
            "art:481/par:6",
            "art:481/par:10",
            "art:482/par:2/inc:1",
            "art:482/par:5",
            "art:542/inc:36/ali:i",
        ] {
            assert!(
                cams_rev.contains(&esperado),
                "{esperado} ausente em {cams_rev:?}"
            );
        }
    }
}
