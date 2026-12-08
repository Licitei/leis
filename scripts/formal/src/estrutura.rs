//! Parser estrutural: quebra o corpo de uma norma em dispositivos
//! (art., §, inciso, alínea), cada um com um caminho estável
//! ("art:6/inc:13/ali:a"), e marca linhas que são texto citado de outra
//! norma (blocos de alteração entre aspas).

use regex::Regex;
use std::collections::{HashMap, HashSet};
use std::sync::LazyLock;

pub use crate::nucleo::romano;

pub const ORD: &str = r"\s*(?:º|°|ª|o\b)?";

static LINK: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"\[([^\]]*)\]\([^)]*\)").unwrap());
static HTML: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"</?[a-zA-Z][^>]*>").unwrap());
static ESCAPE: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"\\([-.*_()\[\]#+!>|`])").unwrap());
static FECHA_NR:LazyLock<Regex> = LazyLock::new(|| Regex::new(r"\((?:NR|AC)\)\s*$").unwrap());
static RE_ART: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(&format!(r"^(?:Art\.|Artigo)\s*(\d+){ORD}(?:[-–]([A-Z]{{1,2}})\b)?")).unwrap()
});
static RE_ART_UNICO: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"^(?i:Artigo\s+único)").unwrap());
static RE_PAR: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(&format!(r"^§\s*(\d+){ORD}(?:[-–]([A-Z])\b)?")).unwrap());
static RE_PAR_UNICO: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"^(?i:par[áa]grafo\s+[úu]nico)").unwrap());
static RE_INC: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"^([IVXLC]+)(?:[-–]([A-Z]))?\s*(?:[-–—]\s*|\.\s+)\S").unwrap());
/// Frase que abre bloco de alteração de outra norma ("passa a vigorar com a seguinte redação:")
static RE_ALTERACAO: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"(?i)(?:vigorar|acrescid[oa]s?|acrescentad[oa]s?|inclu[íi]d[oa]s?|altera[çc][õo]es|modifica[çc][õo]es|reda[çc][ãa]o|seguintes?\s+(?:artigos?|par[áa]grafos?|incisos?|al[íi]neas?|itens|item|dispositivos?))[^:]*:\s*$").unwrap()
});
static RE_ANEXO: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"^ANEXO(?:\s+[IVXLC\d]+)?\b").unwrap());
static RE_ALI: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"^([a-z])(?:[-–]([A-Z]))?[).]\s").unwrap());
static RE_REVOG: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"(?i)\((?:Revogad[oa]|VETADO)").unwrap());



pub fn chave(num: impl std::fmt::Display, sufixo: Option<&str>) -> String {
    match sufixo {
        Some(s) if !s.is_empty() => format!("{num}-{}", s.to_uppercase()),
        _ => num.to_string(),
    }
}

pub struct Dispositivo {
    pub caminho: String,
    pub linha: usize,
    pub revogado: bool,
}

pub struct Norma {
    pub meta: HashMap<String, String>,
    pub dispositivos: Vec<Dispositivo>,
    /// segmento (numeração de artigos reinicia em anexos, ADCT) -> caminhos
    pub caminhos: Vec<HashSet<String>>,
    /// dispositivos lidos dentro de blocos de alteração/citação: não contam como
    /// estrutura própria, mas impedem acusar remissão quebrada por ambiguidade
    pub sombra: HashSet<String>,
    /// artigos/§ com itens sem rótulo (fonte perdeu os numerais): estrutura incerta
    pub incertos: HashSet<String>,
    pub linhas_citadas: HashSet<usize>,
    pub linhas_riscadas: HashSet<usize>,
    pub corpo: Vec<String>,
    pub artigos_seq: Vec<u32>,
    /// primeira linha "ANEXO" depois do texto articulado
    pub linha_anexo: Option<usize>,
}

impl Norma {
    pub fn contigua(&self) -> bool {
        let Some(&max) = self.artigos_seq.iter().max() else { return false };
        let set: HashSet<u32> = self.artigos_seq.iter().copied().collect();
        set.len() as u32 == max && (1..=max).all(|k| set.contains(&k))
    }
}

fn separar_front(texto: &str) -> (HashMap<String, String>, &str) {
    let mut meta = HashMap::new();
    if let Some(rest) = texto.strip_prefix("---\n") {
        if let Some(fim) = rest.find("\n---\n") {
            for ln in rest[..fim].lines() {
                if let Some((k, v)) = ln.split_once(':') {
                    meta.insert(k.trim().to_string(), v.trim().trim_matches('"').to_string());
                }
            }
            return (meta, &rest[fim + 5..]);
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
            format!("{}{}{}", &corpo[..a], "\n".repeat(nl), &corpo[b + FIM.len()..])
        }
        _ => corpo.to_string(),
    }
}

fn limpar(ln: &str) -> (String, bool) {
    let s = HTML.replace_all(ln, "");
    let s = LINK.replace_all(&s, "$1");
    let s = ESCAPE.replace_all(&s, "$1");
    let s = s.trim();
    let riscada = s.starts_with("~~") && s.ends_with("~~") && s.len() > 4;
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
    (s.trim().to_string(), riscada)
}

fn abre_citacao(s: &str) -> bool {
    s.starts_with(['“', '"', '„', '«'])
}

fn fecha_citacao(s: &str) -> bool {
    let t = FECHA_NR.replace(s, "");
    let t = t.trim_end_matches([' ', '.', ';']);
    t.ends_with(['”', '"', '“', '»'])
}

/// Estado de leitura: artigo/§/inciso correntes.
#[derive(Default, Clone)]
struct Cursor {
    art: Option<String>,
    par: Option<String>,
    inc: Option<String>,
    /// último inciso do caput (compilações inserem § no meio da lista do caput)
    ult_inc_caput: u32,
}

impl Cursor {
    fn base(&self) -> Option<String> {
        let a = self.art.as_ref()?;
        Some(match &self.par {
            Some(p) => format!("art:{a}/par:{p}"),
            None => format!("art:{a}"),
        })
    }

    /// Lê a linha; se for dispositivo, avança o cursor e devolve o caminho.
    /// Para artigo devolve também (número, tem_sufixo).
    fn ler(&mut self, s: &str) -> Option<(String, Option<(u32, bool)>)> {
        let m_art = RE_ART.captures(s);
        if m_art.is_some() || RE_ART_UNICO.is_match(s) {
            let (num, suf) = match &m_art {
                Some(c) => (c[1].parse::<u32>().unwrap_or(0), c.get(2).map(|m| m.as_str().to_string())),
                None => (1, None),
            };
            let a = chave(num, suf.as_deref());
            *self = Cursor { art: Some(a.clone()), par: None, inc: None, ult_inc_caput: 0 };
            return Some((format!("art:{a}"), Some((num, suf.is_some()))));
        }
        self.art.as_ref()?;
        if let Some(c) = RE_PAR.captures(s) {
            self.par = Some(chave(c[1].parse::<u32>().unwrap_or(0), c.get(2).map(|m| m.as_str())));
            self.inc = None;
            return Some((self.base()?, None));
        }
        if RE_PAR_UNICO.is_match(s) {
            self.par = Some("unico".into());
            self.inc = None;
            return Some((self.base()?, None));
        }
        if let Some((c, r)) = RE_INC.captures(s).and_then(|c| romano(&c[1]).map(|r| (c, r))) {
            // § sem incisos próprios seguido de "IV" quando o caput parou no III:
            // é a lista do caput continuando, não inciso do parágrafo
            if self.par.is_some() && self.inc.is_none() && r > 1 && r == self.ult_inc_caput + 1 {
                self.par = None;
            }
            if self.par.is_none() && c.get(2).is_none() {
                self.ult_inc_caput = r;
            }
            let k = chave(r, c.get(2).map(|m| m.as_str()));
            let cam = format!("{}/inc:{k}", self.base()?);
            self.inc = Some(k);
            return Some((cam, None));
        }
        if let Some(c) = RE_ALI.captures(s) {
            // alínea sob inciso, ou direto sob artigo/§ (comum em normas antigas)
            let al = chave(&c[1], c.get(2).map(|m| m.as_str())).to_lowercase();
            let base = self.base()?;
            return Some((
                match &self.inc {
                    Some(k) => format!("{base}/inc:{k}/ali:{al}"),
                    None => format!("{base}/ali:{al}"),
                },
                None,
            ));
        }
        None
    }
}

/// OCR: "Ill - ", "lI - " (l minúsculo no lugar de I) no rótulo do inciso.
fn corrigir_ocr_inciso(s: &mut String) {
    let tok: String = s.chars().take_while(|c| "IVXLCl".contains(*c)).collect();
    if tok.contains('l') && tok.len() < 8 {
        let resto = s[tok.len()..].trim_start();
        if resto.starts_with(['-', '–', '—']) {
            let novo = tok.replace('l', "I");
            s.replace_range(0..tok.len(), &novo);
        }
    }
}

pub fn parse(texto: &str) -> Norma {
    let (meta, corpo) = separar_front(texto);
    let corpo = tirar_nota(corpo);
    let mut n = Norma {
        meta,
        dispositivos: Vec::new(),
        caminhos: vec![HashSet::new()],
        sombra: HashSet::new(),
        incertos: HashSet::new(),
        linhas_citadas: HashSet::new(),
        linhas_riscadas: HashSet::new(),
        corpo: Vec::new(),
        artigos_seq: Vec::new(),
        linha_anexo: None,
    };

    let mut seg = 0usize;
    let mut cur = Cursor::default();
    let mut alheio = Cursor::default(); // cursor dentro de blocos de alteração
    let mut em_citacao = false;
    let mut em_alteracao = false;
    let mut ultimo_art = 0u32;

    for (i0, bruto) in corpo.lines().enumerate() {
        let i = i0 + 1;
        let (mut s, riscada) = limpar(bruto);
        if s.is_empty() {
            n.corpo.push(s);
            continue;
        }
        if riscada {
            n.linhas_riscadas.insert(i);
        }
        corrigir_ocr_inciso(&mut s);

        let citada = em_citacao || abre_citacao(&s);
        if citada {
            em_citacao = !fecha_citacao(&s);
        }
        // Bloco de alteração sem aspas: dura até o próximo artigo próprio
        // (número seguinte ao último artigo desta norma).
        if em_alteracao && !citada {
            let proprio = RE_ART
                .captures(&s)
                .is_some_and(|c| c.get(2).is_none() && c[1].parse::<u32>().ok() == Some(ultimo_art + 1));
            if proprio {
                em_alteracao = false;
            }
        }
        let fora = citada
            || em_alteracao
            || s.contains("(NR)")
            || s.contains("(AC)")
            || s.starts_with(['º', '°'])
            || s.len() > 4000;
        if fora {
            n.linhas_citadas.insert(i);
            // dispositivos alheios: ficam na sombra (com e sem as aspas iniciais)
            let t = s.trim_start_matches(['“', '"', '„', '«']).to_string();
            if alheio.art.is_none() {
                alheio = cur.clone();
            }
            if let Some((c, _)) = alheio.ler(&t) {
                n.sombra.insert(c);
            }
            n.corpo.push(s);
            continue;
        }
        alheio = Cursor::default();

        if n.linha_anexo.is_none() && cur.art.is_some() && RE_ANEXO.is_match(&s) {
            n.linha_anexo = Some(i);
        }
        let revogado = riscada || RE_REVOG.is_match(&s);
        let tinha_art = cur.art.is_some();

        if let Some((c, art_info)) = cur.ler(&s) {
            if let Some((num, sufixo)) = art_info {
                if num == 1 && !sufixo && ultimo_art >= 1 && tinha_art {
                    seg += 1;
                    n.caminhos.push(HashSet::new());
                }
                if !sufixo {
                    ultimo_art = num;
                    if seg == 0 {
                        n.artigos_seq.push(num);
                    }
                }
            }
            n.caminhos[seg].insert(c.clone());
            n.dispositivos.push(Dispositivo { caminho: c, linha: i, revogado });
        } else if s.starts_with(['-', '–', '—']) && s.len() > 3 {
            // item enumerado sem rótulo: a fonte perdeu os numerais
            if let Some(b) = cur.base() {
                n.incertos.insert(b);
            }
        }
        if cur.art.is_some() && RE_ALTERACAO.is_match(&s) {
            em_alteracao = true;
        }
        n.corpo.push(s);
    }
    n
}

#[cfg(test)]
mod tests {
    use super::*;


    #[test]
    fn estrutura_basica() {
        let t = "Art. 1º Texto.\n\nI - um;\n\na) x;\n\n§ 1º p.\n\nI - dois.\n\nArt. 2º-A. Outro.\n\nParágrafo único. P.\n\n“Art. 9º Citado.” (NR)\n";
        let n = parse(t);
        let c = &n.caminhos[0];
        for k in ["art:1", "art:1/inc:1", "art:1/inc:1/ali:a", "art:1/par:1", "art:1/par:1/inc:1", "art:2-A", "art:2-A/par:unico"] {
            assert!(c.contains(k), "falta {k}");
        }
        assert!(!c.contains("art:9"));
        assert!(n.contigua());
    }

    #[test]
    fn inciso_do_caput_depois_de_paragrafo() {
        let t = "Art. 6º Requisitos:\n\nI - um;\n\nII - dois;\n\nParágrafo único. Inserido.\n\nIII - três;\n\nc. alínea com ponto\n";
        let n = parse(t);
        let c = &n.caminhos[0];
        assert!(c.contains("art:6/inc:3") && !c.contains("art:6/par:unico/inc:3"), "{c:?}");
        assert!(c.contains("art:6/inc:3/ali:c"), "{c:?}");
    }

    #[test]
    fn travessao_nao_e_sufixo() {
        let t = "Art. 1º - A empresa.\n\n§ 1º - A definição.\n\na) direto no parágrafo;\n\nI – A primeira;\n\n„Art. 10. citado\n\n§ 3º também citado.“(NR)\n";
        let n = parse(t);
        let c = &n.caminhos[0];
        for k in ["art:1", "art:1/par:1", "art:1/par:1/ali:a", "art:1/par:1/inc:1"] {
            assert!(c.contains(k), "falta {k}: {c:?}");
        }
        assert!(!c.contains("art:1-A") && !c.contains("art:1/par:1-A") && !c.contains("art:1/par:3"));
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
}
