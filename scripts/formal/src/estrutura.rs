//! Parser da estrutura (artigos, parágrafos, incisos, alíneas) e das redações citadas.
//!
//! O parser mantém a linha original, inclusive após remover o preâmbulo
//! YAML ou dividir uma linha HTML com vários dispositivos. Artigos,
//! parágrafos, incisos e alíneas têm caminhos estáveis dentro de cada
//! segmento. Anexos e ADCT podem reiniciar a numeração. Itens sem rótulo
//! tornam a estrutura incerta. Uma lista do caput pode continuar após um
//! parágrafo sem lista própria quando a sequência e o início do texto
//! confirmam a retomada. A continuidade de alíneas pode desambiguar uma
//! letra que também é algarismo romano. Incisos e parágrafos embutidos em
//! uma mesma linha são separados quando a sequência ou a pontuação os
//! delimita; a normalização também recupera travessões preservados em
//! codificação Windows-1252. Um bloco riscado como redação anterior é
//! registrado como revogado, mas não move a posição hierárquica da redação
//! vigente intercalada.
//!
//! Redações citadas: Dispositivos de outra norma ficam separados da
//! estrutura própria e tornam incerta uma acusação de remissão quebrada. A
//! aspa encerra a citação. A alteração pode se estender até o próximo
//! artigo próprio, inclusive sem aspas. Em uma consolidação, `(NR)` e
//! `(AC)` registram proveniência. Histórico, veto e revogação são tratados
//! separadamente.

use regex::Regex;
use std::collections::{HashMap, HashSet};
use std::sync::LazyLock;

pub use crate::nucleo::romano;

pub const ORD: &str = r"\s*(?:\.?[º°]|ª|o\b)?";
const NUM_ART: &str = r"\d{1,3}(?:\.\d{3})+|\d+";

static LINK: LazyLock<Regex> = LazyLock::new(|| crate::compilar_regex(r"\[([^\]]*)\]\([^)]*\)"));
pub static HTML: LazyLock<Regex> = LazyLock::new(|| crate::compilar_regex(r"</?[a-zA-Z][^>]*>"));
static RE_FIM_BLOCO_HTML: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"(?i)</(?:p|li|div)>|<br\s*/?>"));
static RE_RISCO_EM_BLOCO_HTML: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"(?i)~~|</?(?:del|s|strike|revogado|vetado)\b"));
static RE_INCISOS_EM_LINHA: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"\b[IVXLCDM]+\s+[-–—]\s+"));
pub static ESCAPE: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"\\([-.*_()\[\]#+!>|`])"));
static RE_RISCO_HTML: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(r"(?i)^[\s*_]*(?:<[^>]+>[\s*_]*)*<(?:del|s|strike|revogado)\b[^>]*>")
});
static RE_TAG_VETO: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"(?i)<vetado\b[^>]*>"));
static RE_TAG_REVOG: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"(?i)<revogad[oa]\b[^>]*>"));
static RE_ROTULO_LETRA: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"(?i)^(?:[ivxlcdm]+|[a-z]|\d+)(?:[).]|\s*[-–—])$"));
static RE_PROVENIENCIA: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"(?i)\s*\((?:NR|AC)\)[\s.;]*$"));
static RE_ART: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(&format!(
        r"^(?:Art\.|ART\.|Artigo|ARTIGO)\s*({NUM_ART})(?:([A-Z]{{1,2}})(?:\s+[-–—]|\.(?:\s|$))|{ORD}(?:[-–]([A-Z]{{1,2}})\b|\s*[-–—]\s*([A-Z]{{1,2}})(?:\s*[-–—]|\.(?:\s|$)|\s*$))?)"
    ))
});
static RE_ART_REFERENCIA: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(r"(?i)^(?:d[aeo]\s+(?:lei|decreto|lc)\b|,\s*de\s+\d{4}\b)")
});
static RE_ART_UNICO: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"^(?i:Artigo\s+único)"));
static RE_PAR: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(&format!(r"^§\s*(\d+){ORD}(?:[-–]([A-Z]{{1,2}})\b)?")));
static RE_PAR_UNICO: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(r"^(?:P(?i:ar[áa]grafo\s+[úu]nico)\b|§\s*(?i:[úu]nico)\b)")
});
static RE_PAR_TRATADO: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"^(\d{1,3})(?:\.\s+|[º°]\s+)(\S)"));
static RE_ART_EXTENSO_LINHA: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"^(?:Artigo|ARTIGO)\s*\d"));
static RE_ART_ABREV_LINHA: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"^(?:Art\.|ART\.)\s*\d"));
static RE_PARAGRAFO_LINHA: LazyLock<Regex> = LazyLock::new(|| crate::compilar_regex(r"^§\s*\d"));
static RE_PAR_UNICO_LINHA: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"^(?i:Par[áa]grafo\s+[úu]nico|§\s*[úu]nico)\b"));
static RE_NUMERO_NU_LINHA: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"^\d{1,3}(?:\\?\.\s|[º°]\s)"));
static RE_REINICIO_TRATADO: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"^1(?:\\?\.\s|[º°]\s)"));
static RE_INC: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(r"^([IVXLCDMivxlcdm]+)(?:[-–]([A-Z]))?\s*(?:[-–—]\s*|\.\s+)(\S)")
});
static RE_INC_SOLTO: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"^([IVXLCDM]{1,6})\s+(\S)"));
static RE_INC_INLINE: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"(?:^|[^A-Za-z0-9])([IVXLCDM]{1,6})\s*[-–—]\s+"));
static RE_CITACAO_INLINE: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r#":\s*([“"])\s*(?:(?:Art\.|Artigo)\s*\d|§\s*\d)"#));
static RE_PAR_INLINE: LazyLock<Regex> = LazyLock::new(|| crate::compilar_regex(r"§\s*\d+\s*[º°]"));
static RE_ALTERACAO: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(concat!(
        r"(?i)(?:(?:acrescentad[oa]|acrescid[oa]|inclu[íi]d[oa])\s+[oa]\s+seguinte\s*|",
        r"(?:vigorar|altera[çc][õo]es|modifica[çc][õo]es|reda[çc][ãa]o|",
        r"(?:acrescid[oa]s?|acrescentad[oa]s?|inclu[íi]d[oa]s?)\s+",
        r"(?:(?:d[eoa]|pel[oa])s?\s+|[oa]s?\s+)?(?:seguintes?\s+)?",
        r"(?:§§|§|artigos?|arts?\.|par[áa]grafos?|incisos?|al[íi]neas?|itens|item|dispositivos?|",
        r"cap[íi]tulos?|t[íi]tulos?|se[çc](?:[ãa]o|[õo]es))|",
        r"seguintes?\s+(?:artigos?|par[áa]grafos?|incisos?|al[íi]neas?|itens|item|dispositivos?))[^:]*):\s*$"
    ))
});
static RE_ITEM_ALTERACAO: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(
        r#"(?i)^(?:[oa]s?|d[oa]s?)\s+(?:§|arts?\.|artigos?\b|incisos?\b|al[íi]neas?\b|["“]?caput\b)[^:]*:\s*$"#,
    )
});
static RE_ALTERACAO_MULTIPLA: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"(?i)\bseguintes\s+reda[çc][õo]es\s*:$"));
static RE_ANEXO: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(
        r"^ANEXOS?\b|(?i:^anexos?(?:\s*$|\s+(?:[ivxlcdm]+|\d+|único)\b|\s*[-–—:]))",
    )
});
static RE_ADCT: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(
        r"(?i)^(?:ADCT|ATO DAS DISPOSI[ÇC][ÕO]ES CONSTITUCIONAIS TRANSIT[ÓO]RIAS)\s*$",
    )
});
static RE_REGULAMENTO: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"(?i)^regulamento(?:\s*$|\s+d[aeo]s?\s+)"));
static RE_ALI: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(
        r"^([a-zA-Z])(?:[-–]([A-Z]))?(?:[).](?:\s+[-–—]?\s*|[-–—]\s*)|\s+[-–—]\s+)(\S)",
    )
});
static RE_ITEM: LazyLock<Regex> = LazyLock::new(|| crate::compilar_regex(r"^(\d+)\)\s*(\S)"));
static RE_REVOG: LazyLock<Regex> = LazyLock::new(|| crate::compilar_regex(r"(?i)\(Revogad[oa]"));
static RE_VETADO: LazyLock<Regex> = LazyLock::new(|| crate::compilar_regex(r"(?i)\(VETADO"));
static RE_SO_VETADO: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"(?i)^[\s.º°ª–—-]*vetad[oa][\s.:;]*$"));
pub fn sem_milhar(s: &str) -> u32 {
    s.chars()
        .filter(char::is_ascii_digit)
        .collect::<String>()
        .parse()
        .unwrap_or(0)
}

pub fn chave(num: impl std::fmt::Display, sufixo: Option<&str>) -> String {
    match sufixo {
        Some(s) if !s.is_empty() => format!("{num}-{}", s.to_uppercase()),
        _ => num.to_string(),
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum RotuloSegmento {
    Corpo,
    Adct,
    Anexo,
    Regulamento,
}

pub struct Dispositivo {
    pub caminho: String,
    pub seg: usize,
    pub rotulo_segmento: Option<RotuloSegmento>,
    pub linha: usize,
    pub revogado: bool,
    pub vetado: bool,
}

pub struct Norma {
    pub meta: HashMap<String, String>,
    pub dispositivos: Vec<Dispositivo>,
    pub caminhos: Vec<HashSet<String>>,
    pub sombra: HashSet<String>,
    pub incertos: HashSet<String>,
    pub linhas_citadas: HashSet<usize>,
    pub linhas_riscadas: HashSet<usize>,
    pub corpo: Vec<String>,
    pub linhas_fonte: Vec<usize>,
    pub artigos_seq: Vec<u32>,
    pub linha_anexo: Option<usize>,
    /// Trecho de redação citada aberto no meio da linha (`...redação: “Art. 164 ...`),
    /// em bytes de `corpo[linha - 1]`; vai até o fim da linha quando não fecha nela.
    pub citacoes_inline: HashMap<usize, (usize, usize)>,
}

impl Norma {
    pub fn contigua(&self) -> bool {
        let Some(&max) = self.artigos_seq.iter().max() else {
            return false;
        };
        let set: HashSet<u32> = self.artigos_seq.iter().copied().collect();
        u32::try_from(set.len()) == Ok(max) && (1..=max).all(|k| set.contains(&k))
    }
}

fn separar_front(texto: &str) -> (HashMap<String, String>, String) {
    let mut meta = HashMap::new();
    let texto = texto.replace("\r\n", "\n");
    if let Some(rest) = texto.strip_prefix("---\n") {
        if let Some(fim) = rest.find("\n---\n") {
            for ln in rest[..fim].lines() {
                if let Some((k, v)) = ln.split_once(':') {
                    meta.insert(k.trim().to_string(), v.trim().trim_matches('"').to_string());
                }
            }
            let prefixo = "---\n".len() + fim + "\n---\n".len();
            let nl = texto[..prefixo].matches('\n').count();
            let corpo = format!("{}{}", "\n".repeat(nl), &texto[prefixo..]);
            return (meta, corpo);
        }
    }
    (meta, texto)
}

fn tirar_nota(corpo: &str) -> String {
    const INI: &str = "<!-- nota-edicao:inicio -->";
    const FIM: &str = "<!-- nota-edicao:fim -->";
    match (corpo.find(INI), corpo.find(FIM)) {
        (Some(a), Some(b)) if b > a => {
            let nl = corpo[a..b].matches('\n').count();
            format!(
                "{}{}{}",
                &corpo[..a],
                "\n".repeat(nl),
                &corpo[b + FIM.len()..]
            )
        }
        _ => corpo.to_string(),
    }
}

fn risco_depois_do_rotulo(s: &str) -> bool {
    let Some((antes, depois)) = s.split_once("~~") else {
        return false;
    };
    let rotulo = antes.trim_matches(|c: char| c.is_whitespace() || matches!(c, '*' | '_'));
    let so_rotulo = [&*RE_ART, &*RE_PAR, &*RE_PAR_UNICO].iter().any(|re| {
        re.find(rotulo).is_some_and(|m| {
            rotulo[m.end()..]
                .trim_matches(|c: char| {
                    c.is_whitespace() || matches!(c, '-' | '–' | '—' | '.' | ':')
                })
                .is_empty()
        })
    }) || RE_ROTULO_LETRA.is_match(rotulo);
    let todo_miolo = depois.split_once("~~").is_none_or(|(_, fim)| {
        let fim = fim.trim_start_matches(|c: char| {
            c.is_whitespace() || matches!(c, '*' | '_' | '~' | '.' | ';')
        });
        fim.is_empty() || fim.starts_with(['(', '['])
    });
    so_rotulo && todo_miolo
}

fn limpar(ln: &str, em_riscado: &mut bool) -> (String, bool) {
    let s = HTML.replace_all(ln, "");
    let s = LINK.replace_all(&s, "$1");
    let s = ESCAPE.replace_all(&s, "$1");
    let s = s.trim();
    let inicio = s.trim_matches(['*', '_']);
    let mut riscada = *em_riscado || RE_RISCO_HTML.is_match(ln);
    let mut marcadores = inicio.match_indices("~~").peekable();
    while let Some((posicao, _)) = marcadores.next() {
        *em_riscado = !*em_riscado;
        riscada |= posicao == 0 || *em_riscado && marcadores.peek().is_none();
    }
    riscada |= risco_depois_do_rotulo(inicio);
    let s: String = s
        .replace("~~", "")
        .chars()
        .filter(|c| !matches!(c, '*' | '_'))
        .map(|c| match c {
            '\u{a0}' | '\u{2002}'..='\u{200a}' => ' ',
            '\u{2010}' | '\u{2011}' | '\u{2212}' => '-',
            '\u{96}' => '–',
            '\u{97}' => '—',
            c => c,
        })
        .collect();
    (s.trim().to_string(), riscada)
}

fn abre_citacao(s: &str) -> bool {
    let mut chars = s.chars();
    let Some(abre) = chars.next() else {
        return false;
    };
    let resto = chars.as_str();
    if matches!(abre, '\'' | '‘') {
        let inicio = resto.trim_start();
        return artigo(inicio).is_some()
            || inicio.starts_with('§')
            || RE_PAR_UNICO.is_match(inicio);
    }
    if !matches!(abre, '“' | '"' | '„' | '«' | '”') {
        return false;
    }
    if let Some(rel) = resto.find(['”', '"', '»']) {
        let fim = rel + resto[rel..].chars().next().map_or(1, char::len_utf8);
        let depois = resto[fim..].trim_start();
        if rel <= 80
            && depois.starts_with([':', ',', '-', '–', '—'])
            && !depois.contains(['“', '”', '"', '»'])
        {
            return false;
        }
    }
    true
}

/// O texto anterior encerra um dispositivo: termina em `.`/`;`, ou em `.`/`;`/`:`
/// seguido apenas de anotações como "(Acrescentado pela EC nº 92 ...)".
fn termina_dispositivo(s: &str) -> bool {
    let s = s.trim_end();
    if s.ends_with(['.', ';']) {
        return true;
    }
    let mut texto = s;
    while let Some(prefixo) = texto.strip_suffix(')') {
        let mut nivel = 1;
        let Some((inicio, _)) = prefixo.char_indices().rev().find(|&(_, c)| {
            nivel += i32::from(c == ')') - i32::from(c == '(');
            nivel == 0
        }) else {
            return false;
        };
        texto = prefixo[..inicio].trim_end();
    }
    texto.len() < s.len() && texto.ends_with(['.', ';', ':'])
}

/// Citação de redação aberta no meio da linha de um artigo, depois de um comando de
/// alteração (`Art. 1º O art. 164 passa a vigorar ... com a seguinte redação: “Art. 164 ...`). Devolve o início
/// da citação e o fim (exclusivo), ou `None` no fim quando ela segue nas próximas linhas.
fn citacao_inline(s: &str) -> Option<(usize, Option<usize>)> {
    let c = RE_CITACAO_INLINE.captures(s)?;
    let aspa = c.get(1)?;
    if !RE_ALTERACAO.is_match(&s[..aspa.start()]) {
        return None;
    }
    let abre = aspa.as_str().chars().next()?;
    let mut nivel = 0i32;
    for (k, ch) in s[aspa.start()..].char_indices() {
        let k = aspa.start() + k;
        let fecha = if abre == '“' {
            ch == '”'
        } else {
            ch == '"' && k > aspa.start()
        };
        if abre == '“' && ch == '“' {
            nivel += 1;
        } else if fecha {
            nivel -= 1;
            if abre == '"' || nivel == 0 {
                return Some((aspa.start(), Some(k + ch.len_utf8())));
            }
        }
    }
    Some((aspa.start(), None))
}

fn sem_anotacoes_finais(s: &str) -> &str {
    let aparar = |c: char| c.is_whitespace() || matches!(c, '.' | ';' | ',');
    let mut texto = s.trim_end_matches(aparar);
    while let Some(prefixo) = texto.strip_suffix(')') {
        let mut nivel = 1;
        let Some((inicio, _)) = prefixo.char_indices().rev().find(|&(_, c)| {
            nivel += i32::from(c == ')') - i32::from(c == '(');
            nivel == 0
        }) else {
            break;
        };
        texto = prefixo[..inicio].trim_end_matches(aparar);
    }
    texto
}

fn fecha_citacao(s: &str, abertura: char) -> bool {
    let fim = sem_anotacoes_finais(s);
    match abertura {
        '\'' | '‘' => fim.ends_with(['\'', '’']),
        _ => fim.ends_with(['”', '"', '“', '»']),
    }
}

fn item_de_alteracao(s: &str) -> bool {
    if !s.ends_with(':') {
        return false;
    }
    RE_INC
        .captures(s)
        .or_else(|| RE_ALI.captures(s))
        .is_some_and(|c| {
            c.get(3).is_some_and(|m| {
                let resto = &s[m.start()..];
                RE_ITEM_ALTERACAO.is_match(resto)
                    || resto
                        .get(..5)
                        .is_some_and(|p| p.eq_ignore_ascii_case("parte"))
                    || resto
                        .get(..5)
                        .is_some_and(|p| p.eq_ignore_ascii_case("anexo"))
            })
        })
}

fn primeira_palavra(s: &str) -> Option<String> {
    let palavras: Vec<String> = s
        .split_whitespace()
        .take(2)
        .filter_map(|p| {
            let p: String = p
                .trim_matches(|c: char| !c.is_alphanumeric() && c != '-')
                .chars()
                .flat_map(char::to_lowercase)
                .collect();
            (!p.is_empty()).then_some(p)
        })
        .collect();
    (!palavras.is_empty()).then_some(palavras.join(" "))
}

fn palavra_final(prefixo: &str) -> String {
    prefixo
        .trim_end_matches(|c: char| !c.is_alphabetic())
        .chars()
        .rev()
        .take_while(|c| c.is_alphabetic())
        .collect::<String>()
        .chars()
        .rev()
        .flat_map(char::to_lowercase)
        .collect()
}

fn partes_dispositivos_inline(s: &str) -> Vec<String> {
    let mut incisos = Vec::new();
    for c in RE_INC_INLINE.captures_iter(s) {
        let Some(m) = c.get(1) else { continue };
        let Some(valor) = romano(&c[1]) else { continue };
        let anterior = palavra_final(&s[..m.start()]);
        if matches!(
            anterior.as_str(),
            "anexo"
                | "inciso"
                | "artigo"
                | "art"
                | "parte"
                | "capitulo"
                | "capítulo"
                | "titulo"
                | "título"
                | "paragrafo"
                | "parágrafo"
        ) {
            continue;
        }
        let fim = s[..m.start()].trim_end().to_lowercase();
        let conjunto = fim.ends_with("; e") || fim.ends_with("; ou") || fim.ends_with(". e");
        incisos.push((m.start(), valor, conjunto));
    }
    let sequencial =
        incisos.len() > 1 && incisos.windows(2).all(|w| w[1].1 == w[0].1 + 1) && s.len() > 100;
    let mut posicoes: Vec<usize> = if sequencial {
        incisos.iter().map(|(p, _, _)| *p).collect()
    } else {
        incisos
            .iter()
            .filter(|(_, _, conjunto)| *conjunto)
            .map(|(p, _, _)| *p)
            .collect()
    };
    for m in RE_PAR_INLINE.find_iter(s) {
        if m.start() == 0 || !termina_dispositivo(&s[..m.start()]) {
            continue;
        }
        let depois = s[m.end()..].trim_start_matches([' ', '-', '–', '—']);
        if depois.chars().next().is_some_and(char::is_uppercase) {
            posicoes.push(m.start());
        }
    }
    posicoes.sort_unstable();
    posicoes.dedup();
    if posicoes.is_empty() {
        return vec![s.to_string()];
    }
    let mut out = Vec::new();
    let mut inicio = 0;
    for pos in posicoes {
        if pos > inicio && !s[inicio..pos].trim().is_empty() {
            out.push(s[inicio..pos].trim().to_string());
        }
        inicio = pos;
    }
    if !s[inicio..].trim().is_empty() {
        out.push(s[inicio..].trim().to_string());
    }
    if out.is_empty() {
        vec![s.to_string()]
    } else {
        out
    }
}

fn artigo(s: &str) -> Option<(u32, Option<&str>, &str)> {
    let c = RE_ART.captures(s)?;
    let rotulo = c.get(0)?.as_str();
    let resto = &s[rotulo.len()..];
    if rotulo.ends_with(|c: char| c.is_ascii_digit()) && resto.starts_with(char::is_alphanumeric)
        || RE_ART_REFERENCIA.is_match(resto.trim_start())
    {
        return None;
    }
    Some((
        sem_milhar(&c[1]),
        c.get(2)
            .or_else(|| c.get(3))
            .or_else(|| c.get(4))
            .map(|m| m.as_str()),
        resto,
    ))
}

#[derive(Default, Clone)]
struct Cursor {
    art: Option<String>,
    par: Option<String>,
    inc: Option<String>,
    ali: Option<String>,
    ult_inc_caput: u32,
    incipit_caput: Option<String>,
    tratado: bool,
}

type LeituraDispositivo<'a> = (String, Option<(u32, bool)>, &'a str);

impl Cursor {
    fn base(&self) -> Option<String> {
        let a = self.art.as_ref()?;
        Some(
            self.par
                .as_ref()
                .map_or_else(|| format!("art:{a}"), |p| format!("art:{a}/par:{p}")),
        )
    }

    fn ler<'a>(&mut self, s: &'a str) -> Option<LeituraDispositivo<'a>> {
        let m_art = artigo(s).or_else(|| RE_ART_UNICO.find(s).map(|m| (1, None, &s[m.end()..])));
        if let Some((num, suf, resto)) = m_art {
            let a = chave(num, suf);
            *self = Self {
                art: Some(a.clone()),
                tratado: self.tratado,
                ..Default::default()
            };
            return Some((format!("art:{a}"), Some((num, suf.is_some())), resto));
        }
        self.art.as_ref()?;
        if let Some(c) = RE_PAR.captures(s) {
            self.par = Some(chave(
                c[1].parse::<u32>().unwrap_or(0),
                c.get(2).map(|m| m.as_str()),
            ));
            self.inc = None;
            self.ali = None;
            return Some((self.base()?, None, &s[c.get(0)?.end()..]));
        }
        if let Some(m) = RE_PAR_UNICO.find(s) {
            self.par = Some("unico".into());
            self.inc = None;
            self.ali = None;
            return Some((self.base()?, None, &s[m.end()..]));
        }
        if let Some(leitura) = self.ler_paragrafo_de_tratado(s) {
            return Some(leitura);
        }
        let inciso = RE_INC
            .captures(s)
            .and_then(|c| {
                let rotulo = &c[1];
                let r = romano(&rotulo.to_ascii_uppercase())?;
                if rotulo.len() == 1 && rotulo.as_bytes()[0].is_ascii_lowercase() {
                    let anterior = self.inc.as_deref().and_then(|i| i.split('-').next());
                    let proximo = anterior.and_then(|i| i.parse::<u32>().ok()).unwrap_or(0) + 1;
                    let segue_alinea = self
                        .ali
                        .as_ref()
                        .is_some_and(|a| a.as_bytes()[0] + 1 == rotulo.as_bytes()[0]);
                    if r != proximo || segue_alinea {
                        return None;
                    }
                }
                Some((
                    c.get(2).map(|m| m.as_str().to_string()),
                    c.get(3)?.start(),
                    r,
                ))
            })
            .or_else(|| {
                let c = RE_INC_SOLTO.captures(s)?;
                let r = romano(&c[1])?;
                let anterior = self.inc.as_deref().and_then(|i| i.split('-').next());
                let proximo = anterior.and_then(|i| i.parse::<u32>().ok()).unwrap_or(0) + 1;
                (r == proximo)
                    .then(|| c.get(2).map(|m| (None, m.start(), r)))
                    .flatten()
            });
        if let Some((sufixo, inicio_resto, r)) = inciso {
            let resto = &s[inicio_resto..];
            let incipit = primeira_palavra(resto);
            if self.par.is_some()
                && r > 1
                && r == self.ult_inc_caput + 1
                && (self.inc.is_none()
                    || self
                        .incipit_caput
                        .as_deref()
                        .is_some_and(|caput| Some(caput) == incipit.as_deref()))
            {
                self.par = None;
            }
            if self.par.is_none() && sufixo.is_none() {
                self.ult_inc_caput = r;
                if incipit.is_some() {
                    self.incipit_caput = incipit;
                }
            }
            let k = chave(r, sufixo.as_deref());
            let cam = format!("{}/inc:{k}", self.base()?);
            self.inc = Some(k);
            self.ali = None;
            return Some((cam, None, resto));
        }
        if let Some(c) = RE_ALI.captures(s) {
            let al = chave(&c[1], c.get(2).map(|m| m.as_str())).to_lowercase();
            self.ali = Some(al);
            return Some((self.caminho_alinea()?, None, &s[c.get(3)?.start()..]));
        }
        let c = RE_ITEM.captures(s)?;
        let alinea = self.caminho_alinea()?;
        Some((
            format!("{alinea}/item:{}", sem_milhar(&c[1])),
            None,
            &s[c.get(2)?.start()..],
        ))
    }

    /// Parágrafo de tratado internacional: numerado sem o sinal de §
    /// ("1. Texto" ou "1º Texto"), em sequência dentro do artigo. Só é lido
    /// quando o documento inteiro foi classificado como tratado — ver
    /// `modo_tratado`.
    fn ler_paragrafo_de_tratado<'a>(&mut self, s: &'a str) -> Option<LeituraDispositivo<'a>> {
        if !self.tratado {
            return None;
        }
        let c = RE_PAR_TRATADO.captures(s)?;
        let n = c[1].parse::<u32>().unwrap_or(0);
        let esperado = self
            .par
            .as_deref()
            .and_then(|p| p.split('-').next().and_then(|v| v.parse::<u32>().ok()))
            .unwrap_or(0)
            .saturating_add(1);
        if n != esperado {
            return None;
        }
        self.par = Some(n.to_string());
        self.inc = None;
        self.ali = None;
        Some((self.base()?, None, &s[c.get(2)?.start()..]))
    }

    fn caminho_alinea(&self) -> Option<String> {
        let alinea = self.ali.as_ref()?;
        let base = self.base()?;
        Some(self.inc.as_ref().map_or_else(
            || format!("{base}/ali:{alinea}"),
            |inciso| format!("{base}/inc:{inciso}/ali:{alinea}"),
        ))
    }
}

fn corrigir_ocr_inciso(s: &mut String) {
    let tok: String = s.chars().take_while(|c| "IVXLCDMl".contains(*c)).collect();
    if tok.contains('l') && tok.len() > 1 && tok.len() < 8 {
        let resto = s[tok.len()..].trim_start();
        if resto.starts_with(['-', '–', '—']) {
            let novo = tok.replace('l', "I");
            s.replace_range(0..tok.len(), &novo);
        }
    }
}

fn separar_blocos_html(corpo: &str) -> (std::borrow::Cow<'_, str>, Vec<usize>) {
    if !corpo.lines().any(linha_html_densa) {
        return (std::borrow::Cow::Borrowed(corpo), Vec::new());
    }
    let mut separado = String::new();
    let mut linhas_fonte = Vec::new();
    for (idx, linha) in corpo.lines().enumerate() {
        if linha_html_densa(linha) {
            let linha = RE_FIM_BLOCO_HTML.replace_all(linha, "\n");
            for bloco in linha.split('\n') {
                separado.push_str(&bloco.replace("&nbsp;", " "));
                separado.push('\n');
                linhas_fonte.push(idx + 1);
            }
        } else {
            separado.push_str(linha);
            separado.push('\n');
            linhas_fonte.push(idx + 1);
        }
    }
    (std::borrow::Cow::Owned(separado), linhas_fonte)
}

fn linha_html_densa(linha: &str) -> bool {
    linha.len() > 4000
        && RE_FIM_BLOCO_HTML.find_iter(linha).nth(3).is_some()
        && !RE_RISCO_EM_BLOCO_HTML.is_match(linha)
        && RE_INCISOS_EM_LINHA
            .find_iter(&HTML.replace_all(linha, ""))
            .nth(2)
            .is_some()
}

/// Tratados internacionais promulgados por decreto numeram os parágrafos dos
/// artigos sem o sinal de § — "1. Texto", "2. Texto" ou "1º Texto" — e os
/// artigos por extenso ("Artigo 4º"). O formato é aceito só quando o documento
/// inteiro tem a cara de um tratado: artigos por extenso dominantes, quase
/// nenhum parágrafo com §, numeração que reinicia a cada artigo e na proporção
/// esperada de alguns parágrafos por artigo. As travas de proporção mantêm fora
/// leis comuns e documentos que são só listas numeradas longas (nomes, cargos).
fn modo_tratado(corpo: &str) -> bool {
    let mut extensos = 0usize;
    let mut abreviados = 0usize;
    let mut numeros_nus = 0usize;
    let mut reinicios = 0usize;
    let mut corpo_tratado = false;
    let mut paragrafos_no_tratado = 0usize;
    let mut unicos_no_tratado = 0usize;
    let mut em_citacao = false;
    let mut abertura = '“';
    for linha in corpo.lines() {
        let t = linha
            .trim_start_matches(|c: char| c.is_whitespace() || c == '#' || c == '*' || c == '_');
        // Texto citado (o decreto que altera outro entre aspas, por exemplo)
        // não conta em nenhuma das estatísticas: os números nus e os
        // parágrafos com § lá dentro pertencem à norma citada, não ao
        // documento. Sem isso, decretos de alteração que transcrevem
        // parágrafos com listas numeradas passam por tratados.
        let abre = !em_citacao && abre_citacao(t);
        if em_citacao || abre {
            if abre {
                abertura = t.chars().next().unwrap_or('“');
            }
            let texto = if em_citacao {
                t
            } else {
                &t[abertura.len_utf8().min(t.len())..]
            };
            em_citacao = !fecha_citacao(texto, abertura);
            continue;
        }
        let extenso = RE_ART_EXTENSO_LINHA.is_match(t);
        if extenso {
            extensos += 1;
            corpo_tratado = true;
        } else if RE_ART_ABREV_LINHA.is_match(t) {
            abreviados += 1;
        }
        if corpo_tratado {
            // O decreto que promulga usa "Parágrafo único"/§ nos próprios
            // artigos de promulgação, antes do texto do tratado; só o corpo
            // do tratado (do primeiro "Artigo" por extenso em diante) precisa
            // estar livre de parágrafos no estilo comum.
            if RE_PARAGRAFO_LINHA.is_match(t) {
                paragrafos_no_tratado += 1;
            }
            if RE_PAR_UNICO_LINHA.is_match(t) {
                unicos_no_tratado += 1;
            }
        }
        if RE_NUMERO_NU_LINHA.is_match(t) {
            numeros_nus += 1;
        }
        if RE_REINICIO_TRATADO.is_match(t) {
            reinicios += 1;
        }
    }
    extensos >= 3
        && extensos > abreviados
        && numeros_nus >= 5
        && reinicios >= 2
        && reinicios <= extensos + 2
        && numeros_nus <= 8 * extensos
        && paragrafos_no_tratado == 0
        && unicos_no_tratado == 0
}

pub fn parse(texto: &str) -> Norma {
    parse_com(texto, ArtigoEmAlteracao::Dispensado)
}

pub fn parse_normativo(texto: &str) -> Norma {
    parse_com(texto, ArtigoEmAlteracao::Exigido)
}

/// Se um bloco de alteração só é reconhecido quando a linha que o introduz
/// cita um artigo.
#[derive(Clone, Copy, PartialEq, Eq)]
enum ArtigoEmAlteracao {
    Dispensado,
    Exigido,
}

#[expect(
    clippy::too_many_lines,
    reason = "máquina de estados do parser: um laço sobre as linhas que compartilha cursor, citação e alteração em curso"
)]
fn parse_com(texto: &str, artigo_em_alteracao: ArtigoEmAlteracao) -> Norma {
    let (meta, corpo) = separar_front(texto);
    let corpo = tirar_nota(&corpo);
    let (corpo, linhas_fonte) = separar_blocos_html(&corpo);
    let mut n = Norma {
        meta,
        dispositivos: Vec::new(),
        caminhos: vec![HashSet::new()],
        sombra: HashSet::new(),
        incertos: HashSet::new(),
        linhas_citadas: HashSet::new(),
        linhas_riscadas: HashSet::new(),
        corpo: Vec::new(),
        linhas_fonte,
        artigos_seq: Vec::new(),
        linha_anexo: None,
        citacoes_inline: HashMap::new(),
    };

    let tratado = modo_tratado(&corpo);
    let mut seg = 0usize;
    let mut rotulo_segmento = Some(RotuloSegmento::Corpo);
    let mut proximo_rotulo = None;
    let mut cur = Cursor {
        tratado,
        ..Default::default()
    };
    let mut alheio = Cursor {
        tratado,
        ..Default::default()
    };
    let mut em_citacao = false;
    let mut abertura = '"';
    let mut citacao_multipla = false;
    let mut em_alteracao = false;
    let mut em_riscado = false;
    let mut cursor_vivo = None;
    let mut ultimo_art = 0u32;

    for (i0, bruto) in corpo.lines().enumerate() {
        let i = i0 + 1;
        let (mut s, riscada) = limpar(bruto, &mut em_riscado);
        if s.is_empty() {
            n.corpo.push(s);
            continue;
        }
        if riscada {
            n.linhas_riscadas.insert(i);
        }
        corrigir_ocr_inciso(&mut s);
        if riscada {
            if cursor_vivo.is_none() {
                cursor_vivo = Some(cur.clone());
            }
        } else if let Some(vivo) = cursor_vivo.take() {
            cur = vivo;
        }

        let citada = em_citacao || abre_citacao(&s);
        if citada {
            let texto = if em_citacao {
                &s
            } else if let Some(ch) = s.chars().next() {
                abertura = ch;
                citacao_multipla = abertura == '“'
                    && n.corpo
                        .iter()
                        .rev()
                        .find(|s| !s.is_empty())
                        .is_some_and(|anterior| RE_ALTERACAO_MULTIPLA.is_match(anterior));
                &s[ch.len_utf8()..]
            } else {
                &s
            };
            let fecha_apenas_trecho =
                citacao_multipla && sem_anotacoes_finais(texto).ends_with('"');
            em_citacao = !fecha_citacao(texto, abertura) || fecha_apenas_trecho;
        }
        if em_alteracao && !citada {
            let proprio = artigo(&s).is_some_and(|(num, suf, _)| {
                !riscada
                    && !s.contains("...")
                    && !s.contains('…')
                    && !RE_PROVENIENCIA.is_match(&s)
                    && suf.is_none()
                    && num > ultimo_art
                    && num <= ultimo_art.saturating_add(2)
            });
            if proprio {
                em_alteracao = false;
            }
        }
        let fora = citada
            || (em_alteracao && !item_de_alteracao(&s))
            || s.starts_with(['º', '°'])
            || (s.len() > 4000 && partes_dispositivos_inline(&s).len() == 1);
        if fora {
            n.linhas_citadas.insert(i);
            let t = s
                .trim_start_matches(['“', '"', '„', '«', '”', '\'', '‘'])
                .trim_start();
            if alheio.art.is_none() {
                alheio = cur.clone();
            }
            if let Some((c, _, _)) = alheio.ler(t) {
                n.sombra.insert(c);
            }
            n.corpo.push(s);
            continue;
        }
        alheio = Cursor {
            tratado,
            ..Default::default()
        };

        let texto = RE_PROVENIENCIA.replace(&s, "");
        let proprio: std::borrow::Cow<'_, str> =
            if let Some((inicio, fim)) = artigo(&texto).and_then(|_| citacao_inline(&texto)) {
                n.citacoes_inline
                    .insert(i, (inicio, fim.unwrap_or(s.len()).min(s.len())));
                let resto = fim.map_or("", |f| &texto[f..]);
                if fim.is_none() {
                    em_citacao = true;
                    if let Some(ch) = texto[inicio..].chars().next() {
                        abertura = ch;
                    }
                    citacao_multipla = false;
                }
                format!("{} {resto}", &texto[..inicio]).into()
            } else {
                texto.clone()
            };
        if cur.art.is_some() && !riscada {
            let titulo = texto.trim_start_matches('#').trim_start();
            if RE_ANEXO.is_match(titulo) {
                if RE_ANEXO.is_match(&texto) {
                    n.linha_anexo.get_or_insert(i);
                }
                proximo_rotulo = Some(RotuloSegmento::Anexo);
            } else if RE_ADCT.is_match(titulo) {
                proximo_rotulo = Some(RotuloSegmento::Adct);
            } else if !titulo.ends_with(['.', ';', ','])
                && RE_REGULAMENTO.is_match(titulo)
                && (texto.starts_with('#') || titulo == titulo.to_uppercase())
            {
                proximo_rotulo = Some(RotuloSegmento::Regulamento);
            }
        }
        let tinha_art = cur.art.is_some();

        let mut leu_algum = false;
        for parte in partes_dispositivos_inline(&proprio) {
            let parte = parte.trim();
            if parte.is_empty() {
                continue;
            }
            if let Some((c, art_info, resto)) = cur.ler(parte) {
                leu_algum = true;
                let vetado = RE_VETADO.is_match(parte)
                    || RE_SO_VETADO.is_match(resto)
                    || RE_TAG_VETO.is_match(bruto);
                let revogado = riscada || RE_REVOG.is_match(parte) || RE_TAG_REVOG.is_match(bruto);
                if let Some((num, sufixo)) = art_info {
                    if num == 1 && !sufixo && !revogado && !vetado && ultimo_art >= 1 && tinha_art {
                        seg += 1;
                        n.caminhos.push(HashSet::new());
                        rotulo_segmento = proximo_rotulo.take();
                    }
                    if !sufixo && !(num == 1 && (revogado || vetado) && tinha_art) {
                        ultimo_art = num;
                        if seg == 0 {
                            n.artigos_seq.push(num);
                        }
                    }
                }
                n.caminhos[seg].insert(c.clone());
                n.dispositivos.push(Dispositivo {
                    caminho: c,
                    seg,
                    rotulo_segmento,
                    linha: i,
                    revogado,
                    vetado,
                });
            }
        }
        if !leu_algum && s.starts_with(['-', '–', '—']) && s.len() > 3 {
            if let Some(b) = cur.base() {
                n.incertos.insert(b);
            }
        }
        let introduz_em_nivel_superior =
            !(RE_INC.is_match(&texto) || RE_ALI.is_match(&texto)) || item_de_alteracao(&texto);
        let fim = sem_anotacoes_finais(&texto);
        if cur.art.is_some()
            && texto.contains(':')
            && (artigo_em_alteracao == ArtigoEmAlteracao::Dispensado || artigo(&texto).is_some())
            && introduz_em_nivel_superior
            && (RE_ALTERACAO.is_match(fim) || RE_ALTERACAO_MULTIPLA.is_match(fim))
        {
            em_alteracao = true;
        }
        n.corpo.push(s);
    }
    n
}

#[cfg(test)]
mod tests {
    use super::*;

    fn acervo(path: &str) -> Norma {
        let raiz = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
        parse(&std::fs::read_to_string(raiz.join(path)).unwrap())
    }

    #[test]
    fn tratado_com_paragrafos_numerados_sem_sinal() {
        let n = acervo("federal/br-federal-decreto-2014-11-12-8335.md");
        // Artigo 4º do tratado tributário tem os parágrafos 1 a 3 como "1.", "2.", "3."
        for alvo in ["art:4/par:1", "art:4/par:2", "art:4/par:3"] {
            assert!(
                n.dispositivos.iter().any(|d| d.caminho == alvo),
                "{alvo} ausente"
            );
        }
    }

    #[test]
    fn ordinal_sem_sinal_fora_do_modo_tratado_nao_vira_paragrafo() {
        // um único artigo com ordinais nus não liga o modo tratado
        let texto = "Artigo 2º\n\nObjetivos\n\n1º promover a cooperação internacional;\n\n2º proporcionar um foro para consultas.\n";
        let n = parse(texto);
        assert!(!n.dispositivos.iter().any(|d| d.caminho.contains("par:")));
    }

    #[test]
    fn tratado_com_paragrafos_ordinais_sem_sinal() {
        // Convênio Internacional do Café: "1º promover...", "2º proporcionar..."
        let n = acervo("federal/br-federal-decreto-2002-01-15-4089.md");
        for alvo in ["art:2/par:1", "art:2/par:2", "art:3/par:1"] {
            assert!(
                n.dispositivos.iter().any(|d| d.caminho == alvo),
                "{alvo} ausente"
            );
        }
    }

    #[test]
    fn decreto_de_alteracao_com_citacoes_nao_vira_tratado() {
        // Decreto SP 62.710/2017: altera outro decreto transcrevendo
        // dispositivos entre aspas — as listas numeradas são da norma
        // citada e não ligam o modo tratado.
        let n = acervo("estaduais/SP/br-sp-norma-182500.md");
        assert!(!n
            .dispositivos
            .iter()
            .any(|d| d.caminho.contains("/par:1") && !d.caminho.contains("unico")));
    }

    #[test]
    fn lei_comum_com_lista_numerada_nao_vira_tratado() {
        // Artigos abreviados dominantes + lista numerada: fora do modo tratado
        let texto = "Art. 1º Fica criado o cadastro.\n\nArt. 2º Inscrevem-se:\n\n1. Abelardo Correia Machado\n\n2. Dalvo Augusto Jacinto\n\nArt. 3º Esta lei entra em vigor na data de sua publicação.\n";
        let n = parse(texto);
        assert!(!n.dispositivos.iter().any(|d| d.caminho.contains("/par:1")));
    }

    #[test]
    fn decreto_estadual_com_listas_e_paragrafo_unico_nao_vira_tratado() {
        // Decreto estadual com "Artigo" por extenso, listas numeradas nos
        // artigos e "Parágrafo único" no corpo: as listas não são parágrafos.
        let mut partes = Vec::new();
        for i in 1..=4 {
            partes.push(format!(
                "Artigo {i}º\n\nNo uso das atribuições:\n\n1. articular ações de eliminação;\n\n2. estimular a reciclagem;\n\nParágrafo único - Em casos de emergência, caberá ao Núcleo.\n"
            ));
        }
        let n = parse(&partes.join("\n"));
        assert!(!n.dispositivos.iter().any(|d| d.caminho.contains("/par:1")));
        assert!(n
            .dispositivos
            .iter()
            .any(|d| d.caminho == "art:1/par:unico"));
    }

    #[test]
    fn sequencia_quebrada_nao_vira_paragrafo() {
        // no modo tratado, "3." sem "1." e "2." antes não é parágrafo
        let mut partes = vec!["Artigo 1º\n\nCaput.\n\n3. fora de sequência\n".to_string()];
        for i in 2..=4 {
            partes.push(format!(
                "Artigo {i}º\n\nTexto.\n\n1. primeiro\n\n2. segundo\n"
            ));
        }
        let n = parse(&partes.join("\n"));
        assert!(!n.dispositivos.iter().any(|d| d.caminho == "art:1/par:3"));
        assert!(n.dispositivos.iter().any(|d| d.caminho == "art:2/par:1"));
        assert!(n.dispositivos.iter().any(|d| d.caminho == "art:2/par:2"));
    }

    #[test]
    fn artigos_de_redacao_ficam_na_sombra() {
        let n = acervo("federal/br-federal-decreto-2022-08-09-11165.md");
        for alvo in ["art:2", "art:3-A", "art:16", "art:33-A"] {
            assert!(n.sombra.contains(alvo), "{alvo}");
        }
        let proprio = n
            .dispositivos
            .iter()
            .filter(|d| d.caminho == "art:2")
            .collect::<Vec<_>>();
        assert_eq!(proprio.len(), 1);
        assert!(n.corpo[proprio[0].linha - 1].contains("processos disciplinares"));

        for (arquivo, alvo) in [
            ("decreto-2002-10-03-4405", "art:2"),
            ("decreto-1953-11-09-34500", "art:3"),
            ("decreto-2000-05-30-3495", "art:52"),
            ("medida-provisoria-2001-08-23-2161-35", "art:2"),
        ] {
            let n = acervo(&format!("federal/br-federal-{arquivo}.md"));
            assert!(n.sombra.contains(alvo), "{arquivo}: {alvo}");
        }
    }

    #[test]
    fn marcadores_isolados_nao_engolem_o_regulamento_do_parana() {
        let n = acervo("estaduais/PR/br-pr-ato-259084.md");
        for num in 728..=732 {
            let alvo = format!("art:{num}");
            assert!(
                n.dispositivos
                    .iter()
                    .any(|d| d.caminho == alvo && !d.revogado),
                "{alvo}"
            );
        }
        assert!(n
            .dispositivos
            .iter()
            .any(|d| d.caminho == "art:17-A" && !d.revogado));
    }

    #[test]
    fn redacoes_de_goias_e_sao_paulo_mantem_os_limites() {
        let n = acervo("estaduais/GO/br-go-norma-104289.md");
        assert!(n
            .dispositivos
            .iter()
            .any(|d| d.caminho == "art:32/par:unico" && d.revogado));
        let n = acervo("municipais/3550308/br-municipal-3550308-lei-2022-11-29-17853.md");
        assert!(n.dispositivos.iter().any(|d| d.revogado));
        assert!(n.dispositivos.iter().any(|d| !d.revogado && d.linha > 93));
    }

    #[test]
    fn ocr_e_continuacao_respeitam_a_hierarquia_do_acervo() {
        let n = acervo("estaduais/MG/br-mg-lei-1993-08-05-11175.md");
        let l = n
            .dispositivos
            .iter()
            .find(|d| n.corpo[d.linha - 1].starts_with("l - desenvolvimento"))
            .unwrap();
        let m = n
            .dispositivos
            .iter()
            .find(|d| n.corpo[d.linha - 1].starts_with("m) desenvolvimento"))
            .unwrap();
        assert_eq!(
            l.caminho.strip_suffix("/ali:l"),
            m.caminho.strip_suffix("/ali:m")
        );
        assert!(l.caminho.ends_with("/ali:l"));
        let n = acervo("municipais/5201405/br-municipal-5201405-norma-117047.md");
        assert!(!n.caminhos[0].contains("art:2/par:unico"));
        assert!(n.caminhos[0].contains("art:2/par:1"));
    }

    #[test]
    fn bloco_mineiro_preserva_a_redacao_do_artigo_8() {
        let n = acervo("estaduais/MG/br-mg-lei-delegada-2007-01-25-172.md");
        assert!(n.sombra.contains("art:8"));
        assert!(!n.caminhos[0].contains("art:8"));
        assert!(n
            .dispositivos
            .iter()
            .any(|d| d.caminho == "art:2" && n.corpo[d.linha - 1].contains("Revoga-se")));
    }

    #[test]
    fn fechamento_depende_da_aspa_de_abertura_e_ignora_tres_notas() {
        let linha = "” (Vide Decreto nº 10.468) (Vigência) (NR).";
        assert!(fecha_citacao(linha, '“'));
        assert!(!fecha_citacao("a palavra d’", '“'));
        assert!(fecha_citacao("Art. 2º citado.’", '‘'));
    }

    #[test]
    fn incisos_de_paragrafo_final_do_artigo_974_do_codigo_civil() {
        let raiz = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
        let texto =
            std::fs::read_to_string(raiz.join("federal/br-federal-lei-2002-01-10-10406.md"))
                .unwrap();
        let n = parse_normativo(&texto);
        for caminho in [
            "art:974/par:3",
            "art:974/par:3/inc:1",
            "art:974/par:3/inc:2",
            "art:974/par:3/inc:3",
        ] {
            assert!(n.caminhos[0].contains(caminho), "falta {caminho}");
        }
    }

    #[test]
    fn art_1636_sem_ponto_apos_art_no_codigo_civil() {
        let raiz = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
        let texto =
            std::fs::read_to_string(raiz.join("federal/br-federal-lei-2002-01-10-10406.md"))
                .unwrap();
        let normalizado = crate::grafo::normalizar_fonte_para_grafo(&texto);
        let n = parse(&normalizado);
        assert!(n.caminhos[0].contains("art:1636"));
    }

    #[test]
    fn constituicao_de_mato_grosso_resiste_a_cabecalho_e_emendas_anexadas() {
        let n = acervo("estaduais/MT/br-mt-constituicao-1989.md");
        let c = &n.caminhos[0];
        // § 1º depois de "(Acrescentado pela EC nº 92 ...)", com cabeçalho de página
        // entre os incisos II e III; "IV-" sem espaço antes do travessão.
        for k in [
            "art:140-A/par:1/inc:2",
            "art:140-A/par:1/inc:3",
            "art:248/inc:3",
            "art:248/inc:5",
        ] {
            assert!(c.contains(k), "falta {k}");
        }
        assert!(!c.contains("art:140-A/inc:3"));
        // EC nº 82 transcreve os §§ 15 a 20 do art. 164 no meio da linha do seu art. 1º.
        let (linha, _) = n
            .corpo
            .iter()
            .enumerate()
            .find(|(_, s)| s.starts_with("Art. 1º Fica alterado o art. 164"))
            .unwrap();
        let (inicio, fim) = n.citacoes_inline[&(linha + 1)];
        assert!(n.corpo[linha][inicio..fim].starts_with("“Art. 164"));
        assert!(n.corpo[linha + 1..]
            .iter()
            .find(|s| s.starts_with("IV - fiscalizada"))
            .is_some_and(|s| s.ends_with('”')));
        assert!(n.linhas_citadas.contains(&(linha + 5)));
    }

    #[test]
    fn estrutura_basica() {
        let t = "Art. 1º Texto.\n\nI - um;\n\na) x;\n\n§ 1º p.\n\nI - dois.\n\nArt. 2º-A. Outro.\n\nParágrafo único. P.\n\n“Art. 9º Citado.” (NR)\n";
        let n = parse(t);
        let c = &n.caminhos[0];
        for k in [
            "art:1",
            "art:1/inc:1",
            "art:1/inc:1/ali:a",
            "art:1/par:1",
            "art:1/par:1/inc:1",
            "art:2-A",
            "art:2-A/par:unico",
        ] {
            assert!(c.contains(k), "falta {k}");
        }
        assert!(!c.contains("art:9"));
        assert!(n.contigua());
    }

    #[test]
    fn preserva_o_caminho_quando_a_numeracao_reinicia() {
        use RotuloSegmento::*;
        let n = parse(concat!(
            "Art. 1º Fica aprovado o Regulamento da Secretaria de Estado da Segurança Pública – SSP, constante do Anexo Único deste Decreto.\n",
            "ANEXO ÚNICO\n",
            "Art. 1º A Secretaria de Estado da Segurança Pública – SSP é um órgão da administração direta do Poder Executivo do Estado de Goiás.\n",
            "# ATO DAS DISPOSIÇÕES CONSTITUCIONAIS TRANSITÓRIAS\n",
            "Art. 1º O Presidente da República, o Presidente do Supremo Tribunal Federal e os membros do Congresso Nacional prestarão o compromisso de manter, defender e cumprir a Constituição, no ato e na data de sua promulgação.\n",
        ));
        let chaves: Vec<_> = n
            .dispositivos
            .iter()
            .map(|d| (d.seg, d.rotulo_segmento, d.caminho.as_str()))
            .collect();
        assert_eq!(
            chaves,
            [
                (0, Some(Corpo), "art:1"),
                (1, Some(Anexo), "art:1"),
                (2, Some(Adct), "art:1")
            ]
        );
    }

    #[test]
    fn inciso_do_caput_depois_de_paragrafo() {
        let t = "Art. 6º Requisitos:\n\nI - um;\n\nII - dois;\n\nParágrafo único. Inserido.\n\nIII - três;\n\nc. alínea com ponto\n";
        let n = parse(t);
        let c = &n.caminhos[0];
        assert!(
            c.contains("art:6/inc:3") && !c.contains("art:6/par:unico/inc:3"),
            "{c:?}"
        );
        assert!(c.contains("art:6/inc:3/ali:c"), "{c:?}");
    }

    #[test]
    fn travessao_nao_e_sufixo() {
        let t = "Art. 1º - A empresa.\n\n§ 1º - A definição.\n\na) direto no parágrafo;\n\nI – A primeira;\n\n„Art. 10. citado\n\n§ 3º também citado.“(NR)\n";
        let n = parse(t);
        let c = &n.caminhos[0];
        for k in [
            "art:1",
            "art:1/par:1",
            "art:1/par:1/ali:a",
            "art:1/par:1/inc:1",
        ] {
            assert!(c.contains(k), "falta {k}: {c:?}");
        }
        assert!(
            !c.contains("art:1-A") && !c.contains("art:1/par:1-A") && !c.contains("art:1/par:3")
        );
    }

    #[test]
    fn alteracao_sem_aspas_e_ocr() {
        let t = "Art. 1º Texto:\n\nlI -20 itens;\n\nArt. 2º A Lei nº 1 passa a vigorar com a seguinte redação:\n\nArt. 7º Texto alheio.\n\n§ 9º Alheio.\n\nArt. 3º Próprio.\n\nANEXO I\n\ntabela\n";
        let n = parse(t);
        let c = &n.caminhos[0];
        assert!(c.contains("art:1/inc:2") && c.contains("art:3"), "{c:?}");
        assert!(!c.contains("art:7") && !c.contains("art:7/par:9"));
        assert!(n.contigua());
        assert_eq!(n.linha_anexo, Some(13));
    }

    #[test]
    fn artigo_com_ponto_de_milhar() {
        let t = "Art. 1. Texto curto.\n\nArt. 1.000. O contrato.\n\nArt. 1.022. Outro.\n";
        let n = parse(t);
        let c = &n.caminhos[0];
        assert!(
            c.contains("art:1") && c.contains("art:1000") && c.contains("art:1022"),
            "{c:?}"
        );
        assert!(!c.contains("art:1000-0"));
        assert_eq!(n.artigos_seq, vec![1, 1000, 1022]);
    }

    #[test]
    fn frontmatter_preserva_linha_e_crlf() {
        let t = "---\r\nid: abc\r\n---\r\nArt. 1º Texto.\r\n";
        let n = parse(t);
        assert_eq!(n.meta.get("id").map(String::as_str), Some("abc"));
        assert_eq!(n.dispositivos[0].linha, 4);
        let t = "---\nid: xyz\n---\n\nArt. 2º Texto.\n";
        let n = parse(t);
        assert_eq!(n.dispositivos[0].caminho, "art:2");
        assert_eq!(n.dispositivos[0].linha, 5);
    }

    #[test]
    fn parcelas_nao_abrem_alteracao_e_citacao_fecha() {
        let t = "Art. 1º O lucro será acrescido das seguintes parcelas:\n\nArt. 8º Desta lei.\n";
        let n = parse(t);
        assert!(n.caminhos[0].contains("art:8"), "{:?}", n.caminhos[0]);

        let t = "Art. 1º Manda:\n\n“Art. 9º Citado.” (NR).\n\nArt. 2º Próprio.\n";
        let n = parse(t);
        assert!(
            n.caminhos[0].contains("art:2") && !n.caminhos[0].contains("art:9"),
            "{:?}",
            n.caminhos[0]
        );

        let t = "Art. 1º Manda:\n\n“Art. 9º Citado.” (Redação dada pela Lei nº 1, de 2020).\n\nArt. 2º Próprio.\n";
        let n = parse(t);
        assert!(
            n.caminhos[0].contains("art:2") && !n.caminhos[0].contains("art:9"),
            "{:?}",
            n.caminhos[0]
        );

        let t = "Art. 1º Para os fins desta Lei:\n\n“Empresa”: a sociedade empresária.\n\nArt. 2º Segue.\n";
        let n = parse(t);
        assert!(
            n.caminhos[0].contains("art:1") && n.caminhos[0].contains("art:2"),
            "{:?}",
            n.caminhos[0]
        );
    }

    #[test]
    fn lote2_marcadores_nr_ac_em_alteracao_e_consolidacao() {
        let t = include_str!("../../../federal/br-federal-decreto-2000-05-30-3495.md");
        let n = parse(t);
        let c = &n.caminhos[0];
        assert!(c.contains("art:2") && !c.contains("art:52"), "{c:?}");
        assert!(n.sombra.contains("art:52/par:8"));
        let sem_aspas = t.replace(['“', '”'], "");
        let n = parse(&sem_aspas);
        assert!(n.caminhos[0].contains("art:2") && n.sombra.contains("art:52/par:8"));

        let n = parse(include_str!("../../../estaduais/PE/br-pe-norma-83530.md"));
        for c in ["art:15", "art:16/inc:1", "art:16/inc:3"] {
            assert!(!n.caminhos[0].contains(c) && n.sombra.contains(c), "{c}");
        }
        let n = parse(concat!(
            "Art. 15. A progressão horizontal ou vertical por avaliação de desempenho ocorrerá, após o cumprimento do estágio probatório, para o servidor que for considerado apto ao final do processo anual de avaliação do desempenho. (NR)\n",
            "Art. 16. A progressão anual, horizontal ou vertical, motivada, exclusivamente, por critérios de avaliação do desempenho, observará, ainda, os seguintes requisitos em relação ao servidor: (NR)\n",
            "I - encontrar-se em efetivo exercício; (AC)\n",
        ));
        for c in ["art:15", "art:16", "art:16/inc:1"] {
            assert!(n.caminhos[0].contains(c) && !n.sombra.contains(c), "{c}");
        }
    }

    #[test]
    fn lote2_limites_de_citacao() {
        let n = parse(include_str!(
            "../../../municipais/3550308/br-municipal-3550308-lei-2015-01-15-16122.md"
        ));
        assert!(n.sombra.contains("art:108-A"));
        assert!(n.caminhos[0].contains("art:109"));
        assert!(n.caminhos[0].contains("art:126"));
        assert!(!abre_citacao("“C = (B x Af) - (P x As)”, onde:"));
        let n = parse("“\n\nArt. 10.....................................................................\n” (Vide Decreto nº 10.468) (Vigência)\nArt. 2º Vigente.");
        assert!(n.sombra.contains("art:10") && n.caminhos[0].contains("art:2"));
        assert!(RE_ALTERACAO.is_match(
            "Art. 2º Ao artigo 3º do Decreto nº 47.491, de 24-12-59, é acrescentado o seguinte:"
        ));
        let texto = include_str!("../../../estaduais/SP/br-sp-norma-178582.md");
        let n = parse(texto);
        assert!(n.caminhos[0].contains("art:2/inc:2"));
        let citada = texto
            .lines()
            .position(|l| l.starts_with("“Artigo 2º - Para fins"))
            .unwrap()
            + 1;
        assert!(n.linhas_citadas.contains(&citada));
        let n = parse(include_str!(
            "../../../federal/br-federal-lei-2012-11-30-12734.md"
        ));
        assert!(n.sombra.contains("art:48/inc:2") && !n.caminhos[0].contains("art:48"));
    }

    #[test]
    fn lote2_dispositivos_revogados_e_vetados() {
        let n = parse("~~Art. 200 A estrutura, as paredes e os pavimentos da edificação deverão ser de material resistente a 4 (quatro) horas de fogo, no mínimo.<br>\nArt. 201 As aberturas para iluminação e ventilação dos compartimentos de trabalho ou atividade terão área correspondente a pelo menos 1/6 (um sexto) da área total.~~\nArt. 202 Vigente.");
        assert_eq!(n.linhas_riscadas, HashSet::from([1, 2]));
        assert_eq!(
            n.dispositivos
                .iter()
                .map(|d| d.revogado)
                .collect::<Vec<_>>(),
            [true, true, false]
        );
        let n = parse("a) ~~Atendente de Enfermagem;~~(Revogada pela Lei nº 11.511/1994)~~<br>\n~~\nArt. 32 – A Jornada de 24 (vinte e quatro) horas semanais.");
        assert!(!n.dispositivos[0].revogado);
        let n = parse(include_str!(
            "../../../estaduais/MS/br-ms-conleg-govato-fee15f28c468b1ab04256e450002eb3e.md"
        ));
        assert_eq!(
            n.dispositivos
                .iter()
                .filter(|d| d.caminho == "art:3")
                .map(|d| d.revogado)
                .collect::<Vec<_>>(),
            [true, false]
        );
        let n = parse("Art. 1º Processo disciplinar.\n**<REVOGADO>§ 1º** - Concluindo a comissão sindicante pela existência de fato sujeito à pena de advertência.");
        assert!(n.dispositivos[1].revogado);
        let n = parse(include_str!("../../../estaduais/SP/br-sp-norma-1164.md"));
        for c in ["art:2/inc:2", "art:3", "art:4", "art:4/par:unico"] {
            assert!(
                n.dispositivos
                    .iter()
                    .any(|d| d.caminho == c && d.vetado && !d.revogado),
                "{c}"
            );
        }
        let t = "Art. 1º (VETADO)\n\nArt. 2º (Revogado)\n\n~~Art. 3º antigo.~~\n";
        let n = parse(t);
        assert!(n.dispositivos[0].vetado && !n.dispositivos[0].revogado);
        assert!(n.dispositivos[1].revogado && !n.dispositivos[1].vetado);
        assert!(n.dispositivos[2].revogado && !n.dispositivos[2].vetado);
    }

    #[test]
    fn lote2_rotulos_e_falsos_artigos() {
        let n = parse(concat!(
            "Art. 1º Texto.\n",
            "Art. 1º do Decreto nº 21.716 de 08 de novembro de 2022: texto citado.\n",
            "Art. 15 da Lei nº 12.818, de 24 de maio de 2013: texto citado.\n",
            "ART. 3º - Este Decreto entrará em vigor na data de sua publicação.\n",
            "§ único - O Conselho, sem prejuízo da faculdade que lhe caba de examinar.\n",
            "**Art. 204A -** A investigação preliminar será realizada.\n",
            "Art. 204A acrescido pela Lei 14.803 de 26 de dezembro de 2024.\n",
        ));
        assert_eq!(
            n.dispositivos
                .iter()
                .map(|d| (d.seg, d.caminho.as_str()))
                .collect::<Vec<_>>(),
            [
                (0, "art:1"),
                (0, "art:3"),
                (0, "art:3/par:unico"),
                (0, "art:204-A")
            ]
        );
    }

    #[test]
    fn revogacao_em_tag_no_acervo_baiano() {
        for (arquivo, alvo) in [
            ("estaduais/BA/br-ba-norma-112482.md", "art:38-B"),
            ("estaduais/BA/br-ba-norma-119405.md", "art:92"),
        ] {
            let n = acervo(arquivo);
            assert!(
                n.dispositivos
                    .iter()
                    .any(|d| d.caminho == alvo && d.revogado),
                "{arquivo}: {alvo}"
            );
        }
    }

    #[test]
    fn revogacao_e_veto_em_tag_e_risco_depois_do_rotulo() {
        let n = parse(concat!(
            "**<Revogado> Art. 38-B** - Redação histórica.\n",
            "**<VETADO> Art. 39** - Dispositivo vetado.\n",
            "Art. 40 ~~Início da redação antiga.\n",
            "Continuação antiga.~~ (Redação original)\n",
            "Art. 41 Texto vigente com ~~expressão~~ parcial.\n",
        ));
        assert!(n.dispositivos[0].revogado);
        assert!(n.dispositivos[1].vetado);
        assert_eq!(n.linhas_riscadas, HashSet::from([1, 3, 4]));
        assert!(n.dispositivos[2].revogado && !n.dispositivos[3].revogado);
    }

    #[test]
    fn letra_l_isolada_e_paragrafo_em_continuacao() {
        let n = parse(concat!(
            "Art. 1º Texto.\nIV - medidas:\n",
            "j) consignação no orçamento do Ministério Público;\n",
            "l - desenvolvimento de uma política de adequação;\n",
            "m) desenvolvimento de recursos humanos;\n",
            "Art. 2º Observada a finalidade indicada no art. 1º e seu\n",
            "parágrafo único, fica o Poder Executivo autorizado.\n",
            "§ 1º A garantia é vinculada ao pagamento.\n",
        ));
        assert!(n.caminhos[0].contains("art:1/inc:4/ali:l"));
        assert!(n.caminhos[0].contains("art:1/inc:4/ali:m"));
        assert!(!n.caminhos[0].contains("art:2/par:unico"));
    }

    #[test]
    fn aspas_internas_nao_fecham_bloco_de_varias_redacoes() {
        let n = parse(include_str!(
            "../../../estaduais/MG/br-mg-lei-delegada-2007-01-25-172.md"
        ));
        assert!(n.linhas_citadas.contains(&13) && n.linhas_citadas.contains(&39));
        assert!(n.sombra.contains("art:2/par:5"));
        assert_eq!(
            n.dispositivos
                .iter()
                .filter(|d| d.caminho == "art:2")
                .count(),
            1
        );
    }

    #[test]
    fn lote2_alineas_itens_incisos_e_anexos() {
        let n = parse(include_str!(
            "../../../estaduais/MG/br-mg-decreto-1987-01-30-26539.md"
        ));
        assert!(n.caminhos[0].contains("art:3/inc:1/ali:d"));
        let n = parse(include_str!(
            "../../../estaduais/MT/br-mt-lei-complementar-bbdc289175a1561104256e15004bbc16.md"
        ));
        assert!(n.caminhos[0].contains("art:2/inc:4/ali:b/item:1"));
        let n = parse("Art. 1º Texto.\nA) gleba, com 49,92 ha.\nh - a expressão dos funcionários.\ni - a expressão Sede do Fundo.\n");
        assert!(n.caminhos[0].contains("art:1/ali:a") && n.caminhos[0].contains("art:1/ali:i"));
        let n = parse("Art. 1º Texto.\ni - recomendar, para aprovação do Presidente da República.\nii - segundo inciso.\n");
        assert!(n.caminhos[0].contains("art:1/inc:1") && n.caminhos[0].contains("art:1/inc:2"));
        assert!(RE_ANEXO.is_match("ANEXOS") && RE_ANEXO.is_match("Anexo I - Quadro"));
    }

    #[test]
    fn hierarquia_de_incisos_e_alineas_do_acervo_goiano() {
        let n = acervo("estaduais/GO/br-go-norma-104724.md");
        assert!(
            n.caminhos[0].contains("art:2/par:2/inc:3/ali:e"),
            "{:?}",
            n.caminhos[0]
        );
    }

    #[test]
    fn redacao_intercalada_preserva_alinea_do_acervo_paulista() {
        let n = acervo("municipais/3550308/br-municipal-3550308-lei-1977-11-21-8645.md");
        assert!(
            n.caminhos[0].contains("art:17/par:2/inc:2/ali:c"),
            "{:?}",
            n.caminhos[0]
                .iter()
                .filter(|c| c.starts_with("art:17"))
                .collect::<Vec<_>>()
        );
    }

    #[test]
    fn redacoes_plurais_ficam_na_sombra_e_lista_de_paragrafo_nao_volta_ao_caput() {
        let n = acervo("estaduais/BA/br-ba-norma-110334.md");
        assert!(n.sombra.contains("art:3/par:2"), "{:?}", n.sombra);
        assert!(!n.caminhos[0].contains("art:3/par:2"));
        let n = acervo("municipais/3550308/br-municipal-3550308-lei-2016-03-22-16402.md");
        assert!(n.caminhos[0].contains("art:149/par:3/inc:3"));
        assert!(!n.caminhos[0].contains("art:149/inc:3"));
    }
}
