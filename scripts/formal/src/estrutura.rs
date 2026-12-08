//! Parser estrutural: quebra o corpo de uma norma em dispositivos
//! (art., §, inciso, alínea), cada um com um caminho estável
//! ("art:6/inc:13/ali:a"), e marca linhas que são texto citado de outra
//! norma (blocos de alteração entre aspas).

use regex::Regex;
use std::collections::{HashMap, HashSet};
use std::sync::LazyLock;

pub use crate::nucleo::romano;

pub const ORD: &str = r"\s*(?:º|°|ª|o\b)?";
/// "1.022" ou "1022". O ponto de milhar não é o ponto final de "Art. 1.".
const NUM_ART: &str = r"\d{1,3}(?:\.\d{3})+|\d+";

static LINK: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"\[([^\]]*)\]\([^)]*\)").unwrap());
static HTML: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"</?[a-zA-Z][^>]*>").unwrap());
static ESCAPE: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"\\([-.*_()\[\]#+!>|`])").unwrap());
static RE_FECHA_SUFIXO: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"(?i)\s*(?:\((?:NR|AC)\)|\(reda[çc][ãa]o\s+dada[^)]*\))\s*[.;]?\s*$").unwrap()
});
static RE_ART: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(&format!(r"^(?:Art\.|Artigo)\s*({NUM_ART}){ORD}(?:[-–]([A-Z]{{1,2}})\b)?")).unwrap()
});
static RE_ART_UNICO: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"^(?i:Artigo\s+único)").unwrap());
static RE_PAR: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(&format!(r"^§\s*(\d+){ORD}(?:[-–]([A-Z])\b)?")).unwrap());
static RE_PAR_UNICO: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"^(?i:par[áa]grafo\s+[úu]nico)").unwrap());
static RE_INC: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"^([IVXLC]+)(?:[-–]([A-Z]))?\s*(?:[-–—]\s*|\.\s+)\S").unwrap());
/// Frase que abre bloco de alteração de outra norma ("passa a vigorar com a seguinte redação:").
/// "acrescido" só conta se o objeto for dispositivo (artigo, parágrafo, inciso…);
/// "será acrescido das seguintes parcelas:" não abre bloco.
static RE_ALTERACAO: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(concat!(
        r"(?i)(?:vigorar|altera[çc][õo]es|modifica[çc][õo]es|reda[çc][ãa]o|",
        r"(?:acrescid[oa]s?|acrescentad[oa]s?|inclu[íi]d[oa]s?)\s+",
        r"(?:(?:d[eoa]|pel[oa])s?\s+|[oa]s?\s+)?(?:seguintes?\s+)?",
        r"(?:§§|§|artigos?|arts?\.|par[áa]grafos?|incisos?|al[íi]neas?|itens|item|dispositivos?|",
        r"cap[íi]tulos?|t[íi]tulos?|se[çc](?:[ãa]o|[õo]es))|",
        r"seguintes?\s+(?:artigos?|par[áa]grafos?|incisos?|al[íi]neas?|itens|item|dispositivos?))[^:]*:\s*$"
    ))
    .unwrap()
});
static RE_ANEXO: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"^ANEXO(?:\s+[IVXLC\d]+)?\b").unwrap());
static RE_ADCT: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"(?i)^(?:ADCT|ATO DAS DISPOSI[ÇC][ÕO]ES CONSTITUCIONAIS TRANSIT[ÓO]RIAS)\s*$").unwrap()
});
static RE_ALI: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"^([a-z])(?:[-–]([A-Z]))?[).]\s").unwrap());
static RE_REVOG: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"(?i)\(Revogad[oa]").unwrap());
static RE_VETADO: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"(?i)\(VETADO").unwrap());



/// "1.022" → 1022. "Art. 1." não entra aqui: o ponto final não faz parte do número.
pub fn sem_milhar(s: &str) -> u32 {
    s.chars().filter(|c| c.is_ascii_digit()).collect::<String>().parse().unwrap_or(0)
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
}

pub struct Dispositivo {
    pub caminho: String,
    pub seg: usize,
    /// Seção reconhecida pelo cabeçalho. Um reinício sem cabeçalho pode ser ambíguo.
    pub rotulo_segmento: Option<RotuloSegmento>,
    pub linha: usize,
    pub revogado: bool,
    /// "(VETADO)" — distinto de revogado (LC 95/1998).
    pub vetado: bool,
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
            // O preâmbulo YAML sai, mas as linhas ficam em branco: `linha` continua a do arquivo.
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
    let mut chars = s.chars();
    let Some(abre) = chars.next() else { return false };
    if !matches!(abre, '“' | '"' | '„' | '«') {
        return false;
    }
    // Definição: "Empresa": … ou "Empresa" — …  A aspa fecha na mesma linha, cedo.
    let resto = chars.as_str();
    if let Some(rel) = resto.find(['”', '"', '»']) {
        let fim = rel + resto[rel..].chars().next().map(|c| c.len_utf8()).unwrap_or(1);
        let depois = resto[fim..].trim_start();
        if rel <= 80 && depois.starts_with([':', '-', '–', '—']) {
            return false;
        }
    }
    true
}

fn fecha_citacao(s: &str) -> bool {
    let t = RE_FECHA_SUFIXO.replace(s.trim_end(), "");
    let t = t.trim_end_matches([' ', '.', ';', ',']);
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
                Some(c) => (sem_milhar(&c[1]), c.get(2).map(|m| m.as_str().to_string())),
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
    let corpo = tirar_nota(&corpo);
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
    let mut rotulo_segmento = Some(RotuloSegmento::Corpo);
    let mut proximo_rotulo = None;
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
        // (até dois números à frente, para um artigo vetado no meio) ou até "(NR)"/"(AC)".
        if em_alteracao && !citada {
            // O artigo seguinte desta norma. Janela de +2 cobre um número pulado
            // (artigo vetado); artigo muito à frente continua sendo o da norma alterada.
            let proprio = RE_ART.captures(&s).is_some_and(|c| {
                c.get(2).is_none()
                    && {
                        let n = sem_milhar(&c[1]);
                        n > ultimo_art && n <= ultimo_art.saturating_add(2)
                    }
            });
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
            if em_alteracao && (s.contains("(NR)") || s.contains("(AC)")) {
                em_alteracao = false;
            }
            n.corpo.push(s);
            continue;
        }
        alheio = Cursor::default();

        if n.linha_anexo.is_none() && cur.art.is_some() && RE_ANEXO.is_match(&s) {
            n.linha_anexo = Some(i);
        }
        if cur.art.is_some() && !riscada {
            let titulo = s.trim_start_matches('#').trim_start();
            if RE_ANEXO.is_match(titulo) {
                proximo_rotulo = Some(RotuloSegmento::Anexo);
            } else if RE_ADCT.is_match(titulo) {
                proximo_rotulo = Some(RotuloSegmento::Adct);
            }
        }
        let vetado = RE_VETADO.is_match(&s);
        let revogado = riscada || RE_REVOG.is_match(&s);
        let tinha_art = cur.art.is_some();

        if let Some((c, art_info)) = cur.ler(&s) {
            if let Some((num, sufixo)) = art_info {
                if num == 1 && !sufixo && ultimo_art >= 1 && tinha_art {
                    seg += 1;
                    n.caminhos.push(HashSet::new());
                    rotulo_segmento = proximo_rotulo.take();
                }
                if !sufixo {
                    ultimo_art = num;
                    if seg == 0 {
                        n.artigos_seq.push(num);
                    }
                }
            }
            n.caminhos[seg].insert(c.clone());
            n.dispositivos.push(Dispositivo { caminho: c, seg, rotulo_segmento, linha: i, revogado, vetado });
        } else if s.starts_with(['-', '–', '—']) && s.len() > 3 {
            // item enumerado sem rótulo: a fonte perdeu os numerais
            if let Some(b) = cur.base() {
                n.incertos.insert(b);
            }
        }
        if cur.art.is_some() && RE_ALTERACAO.is_match(&s) {
            em_alteracao = true;
        }
        if em_alteracao && (s.contains("(NR)") || s.contains("(AC)")) {
            em_alteracao = false;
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
    fn preserva_o_caminho_quando_a_numeracao_reinicia() {
        // estaduais/GO/br-go-norma-111000.md e federal/br-federal-constituicao-1988-10-05.md
        let n = parse(concat!(
            "Art. 1º Fica aprovado o Regulamento da Secretaria de Estado da Segurança Pública – SSP, constante do Anexo Único deste Decreto.\n",
            "ANEXO ÚNICO\n",
            "Art. 1º A Secretaria de Estado da Segurança Pública – SSP é um órgão da administração direta do Poder Executivo do Estado de Goiás.\n",
            "# ATO DAS DISPOSIÇÕES CONSTITUCIONAIS TRANSITÓRIAS\n",
            "Art. 1º O Presidente da República, o Presidente do Supremo Tribunal Federal e os membros do Congresso Nacional prestarão o compromisso de manter, defender e cumprir a Constituição, no ato e na data de sua promulgação.\n",
        ));
        use RotuloSegmento::*;
        let chaves: Vec<_> = n.dispositivos.iter().map(|d| (d.seg, d.rotulo_segmento, d.caminho.as_str())).collect();
        assert_eq!(chaves, [(0, Some(Corpo), "art:1"), (1, Some(Anexo), "art:1"), (2, Some(Adct), "art:1")]);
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

    #[test]
    fn artigo_com_ponto_de_milhar() {
        let t = "Art. 1. Texto curto.\n\nArt. 1.000. O contrato.\n\nArt. 1.022. Outro.\n";
        let n = parse(t);
        let c = &n.caminhos[0];
        assert!(c.contains("art:1") && c.contains("art:1000") && c.contains("art:1022"), "{c:?}");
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
        assert!(n.caminhos[0].contains("art:2") && !n.caminhos[0].contains("art:9"), "{:?}", n.caminhos[0]);

        let t = "Art. 1º Manda:\n\n“Art. 9º Citado.” (Redação dada pela Lei nº 1, de 2020).\n\nArt. 2º Próprio.\n";
        let n = parse(t);
        assert!(n.caminhos[0].contains("art:2") && !n.caminhos[0].contains("art:9"), "{:?}", n.caminhos[0]);

        let t = "Art. 1º Para os fins desta Lei:\n\n“Empresa”: a sociedade empresária.\n\nArt. 2º Segue.\n";
        let n = parse(t);
        assert!(n.caminhos[0].contains("art:1") && n.caminhos[0].contains("art:2"), "{:?}", n.caminhos[0]);
    }

    #[test]
    fn nr_encerra_bloco_e_vetado_nao_e_revogado() {
        let t = "Art. 1º Texto.\n\nArt. 2º A Lei passa a vigorar com a seguinte redação:\n\nArt. 9º Alheio. (NR)\n\nArt. 5º Próprio.\n";
        let n = parse(t);
        let c = &n.caminhos[0];
        assert!(c.contains("art:5") && !c.contains("art:9"), "{c:?}");

        let t = "Art. 1º (VETADO)\n\nArt. 2º (Revogado)\n\n~~Art. 3º antigo.~~\n";
        let n = parse(t);
        assert!(n.dispositivos[0].vetado && !n.dispositivos[0].revogado);
        assert!(n.dispositivos[1].revogado && !n.dispositivos[1].vetado);
        assert!(n.dispositivos[2].revogado && !n.dispositivos[2].vetado);
    }
}
