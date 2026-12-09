//! Achados mecânicos da técnica legislativa da LC 95/1998, com a redação
//! da LC 107/2001. Cada achado cita o dispositivo no campo `fundamento`.
//!
//! Lacunas e duplicatas têm confiança média por ambiguidade editorial.
//! Parágrafos incompatíveis têm confiança baixa.
//!
//! - `designacao-duplicada` — o mesmo artigo vigente duas vezes, sem nota
//!   de redação (LC 95/1998, art. 10, I). Parágrafo, inciso e alínea ficam
//!   de fora: a lista recomeça sob cada rubrica e o parser não separa isso.
//! - `numeracao-lacuna` — um só artigo faltante na edição original, fora
//!   de veto, revogação e sufixo `-A` (art. 10, I; o sufixo é o art. 12,
//!   III, b, e o número vetado ou revogado continua ocupado pelo art. 12,
//!   III, c). Inciso e alínea não entram: a letra k é omitida de propósito,
//!   e lista que começa no II não é buraco. Inversão de ordem também não:
//!   na varredura, "art. 3 antes do art. 2" é o fecho da lei depois de
//!   artigos citados no bloco de alteração.
//! - `numero-reaproveitado` — o texto vigente do número é só o marcador
//!   "revogado", "vetado", "declarado inconstitucional" ou "execução
//!   suspensa", e o número volta com comando novo sem nota de inclusão ou
//!   de nova redação (art. 12, III, c). Redação anterior arquivada na
//!   compilação não conta. Confiança baixa: na amostra, metade era lista
//!   recomeçada ou "redação antrior" com erro de grafia.
//! - `remissao-anterior-seguinte` — "artigo anterior", "parágrafo seguinte"
//!   e equivalentes, só em norma posterior à LC 107/2001 (art. 11, II, g).
//!   Confiança baixa: é vício de estilo, não erro de remissão.
//! - `paragrafo-unico-com-irmaos` — "parágrafo único" e § numerado vivos
//!   no mesmo artigo (art. 10, III).
//! - `marcador-inconstitucional` — anotação informativa de declaração de
//!   inconstitucionalidade, execução suspensa pelo Senado ou nota de
//!   ADI/ADC (art. 12, III, c). Não é erro. Remissão interna a dispositivo
//!   com marcador integral sai como `interna-inconstitucional`.
//!
//! Fora deste módulo, por não serem checáveis com precisão: ordinal contra
//! cardinal (art. 10, I e III), articulação de itens em algarismos,
//! agrupamento em capítulos e títulos (art. 10, V a VIII) e as regras de
//! clareza e de ordem lógica que não são estruturais (art. 11, I e III).

use crate::estrutura::Norma;
use regex::Regex;
use std::collections::{HashMap, HashSet};
use std::sync::LazyLock;

const FUND_ART: &str = "LC 95/1998, art. 10, I";
const FUND_PAR: &str = "LC 95/1998, art. 10, III";
const FUND_INC: &str = "LC 95/1998, art. 10, IV";
const FUND_REAPROV: &str = "LC 95/1998, art. 12, III, c";
const FUND_VAGO: &str = "LC 95/1998, art. 11, II, g";

static RE_NOTA: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(concat!(
        r"(?i)(?:reda[çc][ãa]o\s+dada|inclu[íi]d[oa]\s+pel|renumerad[oa]\s+pel|",
        r"acrescid[oa]\s+pel|restabelecid|transformad[oa]\s+em\s+(?:§|par[áa]grafo)|",
        r"nova\s+reda[çc][ãa]o|reda[çc][ãa]o\s+(?:de\s+acordo|(?:na\s+versao\s+)?(?:anterior|antrior|origina\.?l)))"
    ))
    .unwrap()
});
static RE_ARQUIVO_MORTO: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"redacao\s+(?:na\s+versao\s+)?(?:anterior|antrior|origina\.?l|revogada)|dispositivo revogado").unwrap()
});
static RE_ROTULO: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(concat!(
        r"(?i)^(?:art(?:igo|\.)\s*[\d.]+\s*(?:\.?[º°]|ª)?(?:[-–][A-Z]{1,2}|\s*[-–—]\s*[A-Z]{1,2}\s*[-–—])?",
        r"|§\s*\d+\s*(?:\.?[º°]|ª)?(?:\s*[-–][A-Z]{1,2})?",
        r"|par[áa]grafo\s+[úu]nico",
        r"|[IVXLCDM]+\b(?:\s*[-–][A-Z]\b)?",
        r"|[a-z][).])\s*[-–—.]?\s*"
    ))
    .unwrap()
});
static RE_VAGO: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(concat!(
        r"(?i)\b(?:artigos?|par[áa]grafos?|incisos?|al[íi]neas?|item|itens)\s+",
        r"(?:anterior(?:es)?|seguintes?|precedentes?|subseq[uü]entes?)\b",
        r"|\b(?:anterior(?:es)?|seguintes?|precedentes?|subseq[uü]entes?)\s+",
        r"(?:artigos?|par[áa]grafos?|incisos?|al[íi]neas?|item|itens)\b"
    ))
    .unwrap()
});
static RE_DESIGNACAO_EXPLICITA: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"^\s+(?:\d+\b|[IVXLCDM]+\b)").unwrap());
static RE_ADI: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"\b(?:adins?|adis?|adcs?)\b.{0,40}\d").unwrap());
static RE_INDICIO_DECISAO: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"(?i)\b(?:inconstituciona(?:l|is)|suspensa|adins?|adis?|adcs?)\b").unwrap()
});
static RE_DECISAO: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"\bdeclarad[oa]s?\s+inconstituciona(?:l|is)\b|\bexecucao\s+suspensa\b.*\bsenado\b")
        .unwrap()
});
static RE_NOTA_DECISAO: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(concat!(
        r"(?:^|[(\[])\s*(?:(?:vide\s+)?(?:adins?|adis?|adcs?)\b",
        r"|(?:(?P<nivel>artigo|paragrafo|inciso|alinea|item|dispositivo|caput)\s+)?",
        r"(?:declarad[oa]s?\s+inconstituciona(?:l|is)\b|(?:com\s+)?execucao\s+suspensa\b)",
        r"|(?:a\s+)?(?:express(?:ao|oes)|clausula|vocabulo|trecho|parte)\b)"
    ))
    .unwrap()
});

#[derive(Clone, Debug)]
pub struct Achado {
    pub tipo: &'static str,
    pub confianca: &'static str,
    pub fundamento: &'static str,
    pub linha: usize,
    pub caminho: String,
    pub trecho: String,
    pub detalhe: String,
}

pub fn analisar(n: &Norma, edicao: &str, data: &str) -> (Vec<Achado>, HashSet<usize>) {
    let mut out = Vec::new();
    let bloqueados = marcadores(n, &mut out);
    let compilada = edicao == "consolidada"
        || (!n.meta.contains_key("edicao_tipo")
            && n.corpo
                .iter()
                .filter(|s| {
                    (s.contains("Reda") || s.contains("reda")) && (tem_nota(s) || arquivo_morto(s))
                })
                .take(2)
                .count()
                == 2);
    if !compilada {
        duplicidade(n, &mut out);
        numeracao(n, &mut out);
        paragrafo_unico(n, &mut out);
    }
    // LC 107/2001 é de 26/4/2001; a alínea g não vale para norma anterior.
    if data > "2001-04-26" {
        remissao_vaga(n, &mut out);
    }
    out.sort_by(|a, b| (a.linha, a.tipo).cmp(&(b.linha, b.tipo)));
    (out, bloqueados)
}

fn linha<'a>(n: &'a Norma, i: usize) -> &'a str {
    n.corpo
        .get(i.wrapping_sub(1))
        .map(String::as_str)
        .unwrap_or("")
}

fn trecho(s: &str) -> String {
    let mut t: String = s.chars().take(220).collect();
    if s.chars().count() > 220 {
        t.push('…');
    }
    t
}

fn letras(s: &str) -> usize {
    s.chars().filter(|c| c.is_alphabetic()).count()
}

fn fold(s: &str) -> String {
    crate::sem_acento(&s.to_lowercase())
}

fn tem_nota(s: &str) -> bool {
    RE_NOTA.is_match(&fold(s))
}

/// Nota de alteração na própria linha ou nas linhas seguintes, até o próximo dispositivo.
fn nota_no_bloco(n: &Norma, linha_ini: usize, linha_fim: usize) -> bool {
    let fim = linha_fim.max(linha_ini).min(n.corpo.len() + 1);
    (linha_ini..fim).any(|i| tem_nota(linha(n, i)))
}

fn eh_retificacao(s: &str) -> bool {
    let f = fold(s);
    f.contains("retifica")
        || f.contains("@@@ret")
        || f.contains("republicacao")
        || f.trim_end_matches(':').trim() == "onde se le"
        || f.trim_end_matches(':').trim() == "leia-se"
}

fn ha_retificacao(n: &Norma, a: usize, b: usize) -> bool {
    let (lo, hi) = if a < b { (a, b) } else { (b, a) };
    (lo + 1..hi).any(|i| eh_retificacao(linha(n, i)))
}

fn no_anexo(n: &Norma, linha: usize) -> bool {
    n.linha_anexo.is_some_and(|a| linha >= a)
}

/// Rótulo seguido só do parêntese de status, sem comando normativo antes.
/// "Art. 2º inciso II da Lei nº ..." é comentário, não dispositivo desta norma.
fn parece_remissao_solta(s: &str) -> bool {
    let depois = RE_ROTULO.replace_all(s, "");
    let f = fold(depois.trim());
    f.starts_with("inciso")
        || f.starts_with("paragrafo")
        || f.starts_with("alinea")
        || f.starts_with("caput")
        || f.starts_with("da lei")
        || f.starts_with("do decreto")
        || f.starts_with("da constituicao")
        || f.starts_with("deste")
        || f.starts_with("desta")
        || f.starts_with("regulamentado pelo")
        || f.starts_with("regulamentada pela")
}

fn arquivo_morto(s: &str) -> bool {
    RE_ARQUIVO_MORTO.is_match(&fold(s))
}

fn e_so_anotacao(s: &str) -> bool {
    let depois = RE_ROTULO.replace_all(s, "");
    let f = fold(
        depois
            .trim()
            .trim_start_matches(|c: char| matches!(c, '-' | '–' | '—' | '.' | ' ')),
    );
    f.starts_with("execucao suspensa")
        || f.starts_with("declarad")
        || f.starts_with("vetad")
        || f.starts_with("revogad")
}

fn status_puro(s: &str) -> Option<&'static str> {
    let antes = s.split('(').next().unwrap_or("");
    let resto = RE_ROTULO.replace_all(antes, "");
    let resto = resto
        .trim()
        .trim_matches(|c: char| matches!(c, '.' | '-' | '–' | '—' | ':' | ';' | ' '));
    if resto.chars().any(|c| c.is_alphabetic()) {
        return None;
    }
    let f = fold(s);
    if f.contains("declarad") && f.contains("inconstitucional") {
        return Some("inconstitucional");
    }
    if f.contains("execu") && f.contains("suspensa") && f.contains("senado") {
        return Some("suspensa");
    }
    if f.contains("revogad") {
        return Some("revogado");
    }
    if f.contains("vetad") {
        return Some("vetado");
    }
    None
}

fn fundamento_nivel(nivel: &str) -> &'static str {
    match nivel {
        "art" => FUND_ART,
        "par" => FUND_PAR,
        _ => FUND_INC,
    }
}

fn divisao(caminho: &str) -> (&str, &str, &str) {
    match caminho.rsplit_once('/') {
        Some((pai, ult)) => {
            let (nivel, rot) = ult.split_once(':').unwrap_or((ult, ""));
            (pai, nivel, rot)
        }
        None => {
            let (nivel, rot) = caminho.split_once(':').unwrap_or((caminho, ""));
            ("", nivel, rot)
        }
    }
}

fn primeiro_numero(s: &str) -> Option<u32> {
    let b = s.as_bytes();
    let mut i = 0;
    while i < b.len() && !b[i].is_ascii_digit() {
        i += 1;
    }
    let ini = i;
    while i < b.len() && (b[i].is_ascii_digit() || b[i] == b'.') {
        i += 1;
    }
    if ini == i {
        return None;
    }
    let digits: String = s[ini..i].chars().filter(|c| c.is_ascii_digit()).collect();
    digits.parse().ok()
}

/// "Art.. 3º" ou "2º Ficam" — o número está no texto, o rótulo é que quebrou.
fn rotulo_quebrado(s: &str, n: u32) -> bool {
    let t = s.trim();
    static PREFIXO_NOTA: LazyLock<Regex> =
        LazyLock::new(|| Regex::new(r"^\([^)]{0,300}\)\s*").unwrap());
    let t = PREFIXO_NOTA.find(t).map_or(t, |m| &t[m.end()..]);
    if t.is_empty() {
        return false;
    }
    let low = t.to_lowercase();
    let low = low
        .strip_prefix("revogado")
        .map_or(low.as_str(), str::trim_start);
    if let Some(resto) = low
        .strip_prefix("art.")
        .or_else(|| low.strip_prefix("artigo "))
    {
        let resto = resto.trim_start_matches([' ', '.']);
        return !resto.starts_with(|c: char| c.is_ascii_digit())
            || primeiro_numero(resto) == Some(n);
    }
    if let Some(resto) = ["art ", "ar.", "ari.", "art,", "art;"]
        .iter()
        .find_map(|prefixo| low.strip_prefix(prefixo))
    {
        return primeiro_numero(resto) == Some(n);
    }
    let num = n.to_string();
    t.starts_with(&format!("{num}º"))
        || t.starts_with(&format!("{num}°"))
        || t.starts_with(&format!("{num}o "))
}

struct Occ {
    linha: usize,
    puro: bool,
    nota: bool,
    vigente: bool,
    riscada: bool,
}

fn duplicidade(n: &Norma, out: &mut Vec<Achado>) {
    let mut prox: HashMap<usize, usize> = HashMap::new();
    let mut anterior = 0usize;
    for d in &n.dispositivos {
        if anterior != 0 {
            prox.insert(anterior, d.linha);
        }
        anterior = d.linha;
    }
    let fim_padrao = n.corpo.len() + 1;

    let mut grupos: HashMap<(usize, &str), Vec<Occ>> = HashMap::new();
    for d in &n.dispositivos {
        if no_anexo(n, d.linha) || n.linhas_citadas.contains(&d.linha) {
            continue;
        }
        let s = linha(n, d.linha);
        let proxima = prox.get(&d.linha).copied().unwrap_or(fim_padrao);
        grupos
            .entry((d.seg, d.caminho.as_str()))
            .or_default()
            .push(Occ {
                linha: d.linha,
                puro: status_puro(s).is_some(),
                nota: nota_no_bloco(n, d.linha, proxima),
                vigente: !d.revogado && !d.vetado,
                riscada: n.linhas_riscadas.contains(&d.linha),
            });
    }

    for ((_, caminho), occ) in grupos {
        if occ.len() < 2 {
            continue;
        }
        let (_, nivel, _) = divisao(caminho);
        let marcadores: Vec<&Occ> = occ.iter().filter(|o| o.puro).collect();
        let vivos: Vec<&Occ> = occ
            .iter()
            .filter(|o| {
                o.vigente
                    && !o.puro
                    && !parece_remissao_solta(linha(n, o.linha))
                    && !e_so_anotacao(linha(n, o.linha))
                    && letras(linha(n, o.linha)) >= 25
            })
            .collect();

        // "(Revogado)" vigente na lei entra; o mesmo marcador riscado é arquivo.
        let marcador = marcadores.iter().find(|m| !m.riscada && !m.nota).copied();
        let vivo = marcador.and_then(|m| {
            vivos
                .iter()
                .find(|v| v.vigente && v.linha > m.linha && !v.nota)
                .copied()
        });
        if let (Some(m), Some(v)) = (marcador, vivo) {
            if !ha_retificacao(n, m.linha, v.linha)
                && !e_so_anotacao(linha(n, v.linha))
                && !(m.linha..v.linha).any(|i| arquivo_morto(linha(n, i)))
            {
                let status = status_puro(linha(n, m.linha)).unwrap_or("revogado");
                out.push(Achado {
                    tipo: "numero-reaproveitado",
                    confianca: "baixa",
                    fundamento: FUND_REAPROV,
                    linha: v.linha,
                    caminho: caminho.to_string(),
                    trecho: trecho(linha(n, v.linha)),
                    detalhe: format!("número marcado como {status} na linha {} reutilizado sem nota de inclusão ou de nova redação", m.linha),
                });
            }
            continue;
        }

        // Só o artigo. Rubrica que recomeça e compilação com as duas notas
        // de redação (riscado perdido) não são duplicata vigente.
        if nivel != "art" {
            continue;
        }
        if vivos.len() < 2 {
            continue;
        }
        let (a, b) = (vivos[0], vivos[1]);
        if ha_retificacao(n, a.linha, b.linha) || no_anexo(n, b.linha) {
            continue;
        }
        let notas = vivos.iter().filter(|o| o.nota).count();
        if notas != 0 {
            continue;
        }
        // "passa a vigorar com a seguinte redação" e, em seguida, o artigo
        // da norma alterada com o mesmo número do fecho desta lei.
        let inicio = a.linha.saturating_sub(12);
        if (inicio..b.linha).any(|i| {
            let f = fold(linha(n, i));
            f.contains("passa a vigorar") || f.contains("seguinte redac")
        }) {
            continue;
        }
        let prefixo = |l| {
            fold(&RE_ROTULO.replace(linha(n, l), ""))
                .chars()
                .filter(|c| c.is_alphanumeric())
                .take(80)
                .collect::<String>()
        };
        out.push(Achado {
            tipo: "designacao-duplicada",
            confianca: if prefixo(a.linha) == prefixo(b.linha) { "baixa" } else { "media" },
            fundamento: fundamento_nivel(nivel),
            linha: b.linha,
            caminho: caminho.to_string(),
            trecho: trecho(linha(n, b.linha)),
            detalhe: format!(
                "o sistema de numeração prevê uma designação por artigo; {} ocorrências, primeira na linha {}",
                vivos.len(),
                a.linha
            ),
        });
    }
}

fn numeracao(n: &Norma, out: &mut Vec<Achado>) {
    let mut lisos = Vec::new();
    let mut presentes = std::collections::BTreeSet::new();
    for d in &n.dispositivos {
        if d.seg != 0 || no_anexo(n, d.linha) {
            continue;
        }
        let Some(rotulo) = d.caminho.strip_prefix("art:") else {
            continue;
        };
        if rotulo.contains('/') {
            continue;
        }
        let (base, sufixo) = rotulo.split_once('-').unwrap_or((rotulo, ""));
        let Ok(base) = base.parse::<u32>() else {
            continue;
        };
        presentes.insert(base);
        if sufixo.is_empty() {
            lisos.push((base, d));
        }
    }
    if lisos.len() < 3 || lisos.windows(2).any(|p| p[0].0 >= p[1].0) {
        return;
    }
    let liso_final = lisos.last().unwrap().0;
    let presentes = presentes.range(lisos[0].0..=liso_final);
    let mut lacunas = presentes
        .clone()
        .zip(presentes.skip(1))
        .filter(|&(&a, &b)| b - a > 1);
    let Some((&a, &b)) = lacunas.next() else {
        return;
    };
    if b - a != 2 || lacunas.next().is_some() {
        return;
    }
    let falta = a + 1;
    if n.sombra.contains(&format!("art:{falta}")) {
        return;
    }
    let alguns = lisos.windows(2).find(|p| p[0].0 < falta && falta < p[1].0);
    let Some(&[(num_antes, antes), (num_depois, depois)]) = alguns else {
        return;
    };
    if ha_retificacao(n, antes.linha, depois.linha)
        || (antes.linha + 1..depois.linha).any(|i| rotulo_quebrado(linha(n, i), falta))
    {
        return;
    }
    out.push(Achado {
        tipo: "numeracao-lacuna",
        confianca: "media",
        fundamento: FUND_ART,
        linha: depois.linha,
        caminho: antes.caminho.clone(),
        trecho: trecho(linha(n, depois.linha)),
        detalhe: format!(
            "na sequência numérica, falta art. {falta} entre art. {num_antes} e art. {num_depois}"
        ),
    });
}

static RE_ART_EMBUTIDO: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"(?i)[.!;]\s*art(?:igo|\.)\s*\d").unwrap());

/// Cláusula, capítulo ou artigo grudado na mesma linha: o § e o parágrafo
/// único não são do mesmo artigo.
fn divisor_entre(n: &Norma, a: usize, b: usize) -> bool {
    let (lo, hi) = if a < b { (a, b) } else { (b, a) };
    (lo..=hi).any(|i| {
        let s = linha(n, i);
        if RE_ART_EMBUTIDO.is_match(s) {
            return true;
        }
        if i == lo || i == hi {
            return false;
        }
        let low = s.trim().to_lowercase();
        if low.starts_with("art.") || low.starts_with("artigo") {
            return true;
        }
        let f = fold(s.trim().trim_start_matches(['#', '*', '_']).trim());
        let so_romano = {
            let t = s.trim();
            !t.is_empty() && t.chars().all(|c| "IVXLCDM".contains(c)) && t.len() <= 6
        };
        so_romano
            || f.starts_with("clausula")
            || f.starts_with("capitulo")
            || f.starts_with("secao")
            || f.starts_with("titulo")
            || f.starts_with("livro")
    })
}

fn paragrafo_unico(n: &Norma, out: &mut Vec<Achado>) {
    let mut por_art: HashMap<(usize, String), Vec<&crate::estrutura::Dispositivo>> = HashMap::new();
    for d in &n.dispositivos {
        if no_anexo(n, d.linha) || n.linhas_citadas.contains(&d.linha) {
            continue;
        }
        let (pai, nivel, _) = divisao(&d.caminho);
        if nivel != "par" {
            continue;
        }
        por_art.entry((d.seg, pai.to_string())).or_default().push(d);
    }
    for ((_, art), filhos) in por_art {
        let vivos: Vec<_> = filhos
            .iter()
            .copied()
            .filter(|d| !d.revogado && !d.vetado)
            .collect();
        let unico = vivos.iter().find(|d| d.caminho.ends_with("/par:unico"));
        let numerados: Vec<_> = vivos
            .iter()
            .filter(|d| !d.caminho.ends_with("/par:unico"))
            .collect();
        let Some(u) = unico else { continue };
        let Some(num) = numerados.first() else {
            continue;
        };
        let ini = u.linha.min(num.linha);
        let fim = u.linha.max(num.linha);
        if ha_retificacao(n, ini, fim)
            || divisor_entre(n, ini, fim)
            || (ini..=fim).any(|i| arquivo_morto(linha(n, i)))
        {
            continue;
        }
        if filhos.iter().any(|d| {
            let i = n.dispositivos.partition_point(|p| p.linha <= d.linha);
            let fim = n.dispositivos.get(i).map_or(n.corpo.len() + 1, |p| p.linha);
            nota_no_bloco(n, d.linha, fim)
        }) {
            continue;
        }
        let onde = u.linha.max(num.linha);
        out.push(Achado {
            tipo: "paragrafo-unico-com-irmaos",
            confianca: "baixa",
            fundamento: FUND_PAR,
            linha: onde,
            caminho: art,
            trecho: trecho(linha(n, onde)),
            detalhe: "parágrafo único e parágrafo numerado vigentes no mesmo artigo".into(),
        });
    }
}

fn remissao_vaga(n: &Norma, out: &mut Vec<Achado>) {
    let mut atual = String::new();
    let mut idx = 0;
    let mut disp: Vec<_> = n.dispositivos.iter().collect();
    disp.sort_by_key(|d| d.linha);
    for (i0, s) in n.corpo.iter().enumerate() {
        let i = i0 + 1;
        while idx < disp.len() && disp[idx].linha == i {
            atual = disp[idx].caminho.clone();
            idx += 1;
        }
        if s.is_empty()
            || s.starts_with('#')
            || n.linhas_citadas.contains(&i)
            || n.linhas_riscadas.contains(&i)
            || no_anexo(n, i)
        {
            continue;
        }
        for c in RE_VAGO.find_iter(s) {
            if s.trim_end_matches(['.', ':']).trim() == c.as_str()
                || s[c.end()..].trim_start().starts_with(':')
                || RE_DESIGNACAO_EXPLICITA.is_match(&s[c.end()..])
                || (!s.contains(|c: char| c.is_lowercase()) && s.chars().count() <= 120)
            {
                continue;
            }
            out.push(Achado {
                tipo: "remissao-anterior-seguinte",
                confianca: "baixa",
                fundamento: FUND_VAGO,
                linha: i,
                caminho: atual.clone(),
                trecho: trecho(c.as_str()),
                detalhe: "remissão por anterior ou seguinte, em vez do dispositivo expresso".into(),
            });
        }
    }
}

fn classificacao_da_nota(s: &str, nivel: &str) -> Option<(&'static str, bool)> {
    if !RE_INDICIO_DECISAO.is_match(s) {
        return None;
    }
    let normalizado = fold(s);
    let mut notas = RE_NOTA_DECISAO
        .captures_iter(&normalizado)
        .filter_map(|c| {
            let nivel_nota = match c.name("nivel").map(|m| m.as_str()) {
                Some("artigo" | "caput") => "art",
                Some("paragrafo") => "par",
                Some("inciso") => "inc",
                Some("alinea") => "ali",
                Some("item") => "item",
                _ => nivel,
            };
            if nivel_nota != nivel {
                return None;
            }
            let nota = &normalizado[c.get(0)?.start()..];
            if let Some(decisao) = RE_DECISAO.find(nota) {
                let parcial = ["express", "clausula", "vocabulo", "trecho", "parte"]
                    .iter()
                    .any(|p| nota[..decisao.start()].contains(p))
                    || nota.contains("em parte");
                let situacao = if decisao.as_str().starts_with("execucao") {
                    "execucao-suspensa"
                } else {
                    "inconstitucional"
                };
                Some((situacao, !parcial))
            } else if RE_ADI.is_match(nota) {
                Some(("adi-adc", false))
            } else {
                None
            }
        });
    notas.next()
}

fn marcadores(n: &Norma, out: &mut Vec<Achado>) -> HashSet<usize> {
    let mut bloqueados = HashSet::new();
    for (idx, d) in n.dispositivos.iter().enumerate() {
        if n.linhas_citadas.contains(&d.linha) || no_anexo(n, d.linha) {
            continue;
        }
        let fim = n
            .dispositivos
            .get(idx + 1)
            .map_or(n.corpo.len() + 1, |p| p.linha)
            .min(d.linha + 13);
        let nivel = d.caminho.rsplit('/').next().unwrap_or("").split(':').next().unwrap_or("");
        let texto = linha(n, d.linha);
        let na_linha = if RE_INDICIO_DECISAO.is_match(texto) {
            let corpo = RE_ROTULO.replace(texto, "");
            classificacao_da_nota(corpo.trim_start_matches([' ', '-', '–', '—', '.']), nivel)
        } else {
            None
        };
        let anotacao = na_linha.or_else(|| {
            (d.linha + 1..fim)
                .filter(|i| !n.linhas_citadas.contains(i) && !no_anexo(n, *i))
                .find_map(|i| classificacao_da_nota(linha(n, i), nivel))
        });
        let Some((anotacao, integral)) = anotacao else {
            continue;
        };
        if integral && (na_linha.is_some() || !n.linhas_riscadas.contains(&d.linha)) {
            bloqueados.insert(d.linha);
        }
        let alcance = if integral { "integral" } else { "parcial" };
        out.push(Achado {
            tipo: "marcador-inconstitucional",
            confianca: "informativa",
            fundamento: FUND_REAPROV,
            linha: d.linha,
            caminho: d.caminho.clone(),
            trecho: trecho(texto),
            detalhe: format!("{alcance}: {anotacao}"),
        });
    }
    bloqueados
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::estrutura::parse;

    fn achar(texto: &str, edicao: &str, data: &str) -> Vec<Achado> {
        let n = parse(texto);
        analisar(&n, edicao, data).0
    }

    fn tem(xs: &[Achado], tipo: &str) -> bool {
        xs.iter().any(|a| a.tipo == tipo)
    }

    #[test]
    fn notas_editoriais_e_rotulos_quebrados_do_acervo() {
        let ba = include_str!("../../../estaduais/BA/br-ba-norma-109895.md");
        assert!(ba.lines().any(|s| s.starts_with("Redação original:") && tem_nota(s)));
        let mt = include_str!("../../../estaduais/MT/br-mt-lei-complementar-1771a47fcb5373ad032567be006f019a.md");
        assert!(mt.lines().any(|s| s.contains("Redação antrior") && arquivo_morto(s) && tem_nota(s)));
        let mt = include_str!("../../../estaduais/MT/br-mt-lei-complementar-0df53d6a94cfea4e04257409004a5aaa.md");
        assert!(mt.lines().any(|s| s.contains("Redação origina.l") && arquivo_morto(s) && tem_nota(s)));
        let mg = include_str!("../../../estaduais/MG/br-mg-decreto-1998-11-24-40083.md");
        assert!(mg.lines().any(|s| s.starts_with("Art. Este Decreto") && rotulo_quebrado(s, 3)));
        let mg = include_str!("../../../estaduais/MG/br-mg-decreto-2006-06-14-44322.md");
        assert!(mg.lines().any(|s| s.starts_with("(Parágrafo acrescentado") && rotulo_quebrado(s, 3)));
        let federal = include_str!("../../../federal/br-federal-decreto-1965-05-24-56357.md");
        let n = parse(federal);
        assert!(n.corpo.iter().any(|s| s.starts_with("ONDE SE LÊ") && eh_retificacao(s)));
        assert!(n.corpo.iter().any(|s| s.starts_with("LEIA-SE") && eh_retificacao(s)));
    }

    #[test]
    fn notas_de_decisao_alcancam_o_dispositivo_do_mesmo_nivel() {
        let texto = include_str!("../../../estaduais/MG/br-mg-lei-2009-06-04-18185.md");
        let n = parse(texto);
        let (_, bloqueados) = analisar(&n, "consolidada", "2009-06-04");
        for rotulo in ["V – número de servidores", "VI – carência de pessoal", "a) as relacionadas à defesa"] {
            let d = n.dispositivos.iter().find(|d| linha(&n, d.linha).starts_with(rotulo)).unwrap();
            assert!(bloqueados.contains(&d.linha), "{rotulo}");
        }
        let nota = n.corpo.iter().find(|s| s.starts_with("(Alínea declarada")).unwrap();
        assert_eq!(classificacao_da_nota(nota, "inc"), None);
        assert_eq!(classificacao_da_nota(nota, "ali"), Some(("inconstitucional", true)));
    }

    #[test]
    fn designacao_duplicada_no_decreto_50293() {
        // federal/br-federal-decreto-1961-02-23-50293.md:57 e :59 — dois Art. 5º vigentes.
        let t = "\
Art. 5º As entidades culturais privadas do País, que o requeiram, poderão ser admitidas como instituições complementares do Conselho.

Art. 5º O Conselho Nacional de Cultura será integrado pelos Presidentes das Comissões a êle subordinadas, pelo seu Secretário Geral.

Art. 6º As Comissões são constituídas de cinco membros.
";
        let xs = achar(t, "original", "1961-02-23");
        let d = xs
            .iter()
            .find(|a| a.tipo == "designacao-duplicada")
            .expect("duplicata");
        assert_eq!(d.confianca, "media");
        assert_eq!(d.fundamento, FUND_ART);
        assert_eq!(d.caminho, "art:5");
    }

    #[test]
    fn regulamento_aprovado_reabre_segmento() {
        // federal/br-federal-decreto-1961-01-28-50223.md:11 e :27 — o regulamento recomeça no art. 1º.
        let t = "\
Art. 1º Fica aprovado o Regulamento do Serviço de Assistência, que com este baixa.

Art. 2º Este Decreto entrará em vigor na data de sua publicação.

Art. 1º O Serviço de Assistência tem personalidade jurídica e autonomia administrativa e patrimonial.

Art. 2º O Serviço concederá os seguintes benefícios assistenciais aos economiários inscritos.
";
        let xs = achar(t, "original", "1961-01-28");
        assert!(!tem(&xs, "designacao-duplicada"), "{xs:?}");
    }

    #[test]
    fn redacao_dada_e_riscado_nao_sao_duplicata() {
        // federal/br-federal-lei-1991-07-24-8213.md:1978 — redação velha riscada e a nova com nota.
        let t = "\
Art. 86. O auxílio-acidente será concedido ao segurado quando após a consolidação das lesões resultar sequela.

~~§ 2º O auxílio-acidente será devido a partir do dia seguinte ao da cessação do auxílio-doença.~~

§ 2º O auxílio-acidente será devido a partir do dia seguinte ao da cessação do auxílio-doença, vedada sua acumulação com qualquer aposentadoria. (Redação dada pela Lei nº 9.528, de 1997)
";
        let xs = achar(t, "original", "1991-07-24");
        assert!(
            !tem(&xs, "designacao-duplicada") && !tem(&xs, "numero-reaproveitado"),
            "{xs:?}"
        );
    }

    #[test]
    fn lacuna_de_artigo_no_decreto_59976() {
        // federal/br-federal-decreto-1967-01-10-59976.md — falta o art. 4º entre o 3º e o 5º.
        let t = "\
Art. 1º Fica autorizada a lavra de caolim na área delimitada neste decreto.

Art. 2º O concessionário fica obrigado a recolher os tributos devidos na forma da lei.

Art. 3º Se o concessionário não cumprir qualquer das obrigações, a autorização será declarada caduca.

Art. 5º O concessionário será fiscalizado pelo Departamento Nacional da Produção Mineral.

Art. 6º A autorização de lavra terá por título este Decreto.

Art. 7º Revogam-se as disposições em contrário.
";
        let xs = achar(t, "original", "1967-01-10");
        let d = xs
            .iter()
            .find(|a| a.tipo == "numeracao-lacuna")
            .expect("lacuna");
        assert_eq!(d.confianca, "media");
        assert_eq!(d.fundamento, FUND_ART);
        assert!(d.detalhe.contains("art. 4"), "{}", d.detalhe);
    }

    #[test]
    fn art_com_ponto_duplo_nao_e_lacuna() {
        // federal/br-federal-decreto-1986-08-18-93121.md:17 — "Art.. 3º", rótulo quebrado.
        let t = "\
Art. 1º - Fica declarada de utilidade pública a área de terra descrita neste decreto.

Art. 2º - A área de terra compreende a constante da planta aprovada no processo.

Art.. 3º - Fica autorizada a concessionária a promover a desapropriação da área.

Art. 4º - Este Decreto entra em vigor na data de sua publicação.

Art. 5º - Revogam-se as disposições em contrário.
";
        let xs = achar(t, "original", "1986-08-18");
        assert!(!tem(&xs, "numeracao-lacuna"), "{xs:?}");
    }

    #[test]
    fn artigo_sem_rotulo_nao_e_lacuna() {
        // federal/br-federal-decreto-lei-1941-12-08-3909.md:13 — "2º" sem "Art.".
        let t = "\
Art. 1º Ficam incorporadas aos vencimentos dos cargos de censor as quotas de censura.

2º Ficam alterados para N e M os padrões de vencimentos do cargo de censor.

Art. 3º Os decretos dos funcionários serão apostilados pelo chefe do serviço.

Art. 4º As rendas do serviço de censura serão incorporadas à receita da União.

Art. 5º O presente decreto-lei entrará em vigor na data de sua publicação.
";
        let xs = achar(t, "original", "1941-12-08");
        assert!(!tem(&xs, "numeracao-lacuna"), "{xs:?}");
    }

    #[test]
    fn retificacao_nao_e_fora_de_ordem() {
        // federal/br-federal-decreto-1960-08-12-48813.md:19 e :39 — o art. 3º veio na retificação.
        let t = "\
Art. 1º Fica autorizada a modificação de frequência das instalações de energia elétrica.

Art. 2º Caducará o presente título se a concessionária não submeter o programa no prazo.

Parágrafo único. O prazo referido neste artigo poderá ser prorrogado.

Art. 4º Revogam-se as disposições em contrário.

Retificação

Inclua-se, por haver sido omitido, o art. 3º como consta do original.

Art. 3º O presente Decreto entra em vigor na data de sua publicação.
";
        let xs = achar(t, "original", "1960-08-12");
        assert!(!tem(&xs, "numeracao-fora-de-ordem"), "{xs:?}");
        // Sem a palavra "Retificação" a série também não é reportada: na
        // varredura esse desenho é o fecho da lei depois de artigo citado.
        let sem = t.replace("Retificação\n\n", "");
        let xs = achar(&sem, "original", "1960-08-12");
        assert!(!tem(&xs, "numeracao-fora-de-ordem"), "{xs:?}");
    }

    #[test]
    fn veto_e_sufixo_nao_reaproveitam_o_numero() {
        // federal/br-federal-lei-2009-11-27-12101.md:345 — art. 23 vetado e art. 23-A acrescido.
        let t = "\
Art. 22. A entidade requererá a certificação no Ministério da área preponderante.

Parágrafo único. Considera-se área preponderante a atividade econômica principal no cadastro.

Art. 23. (VETADO)

Art. 23-A. As entidades serão certificadas exclusivamente pelo Ministério competente, dispensada a manifestação dos demais.

Art. 24. Esta Lei entra em vigor na data de sua publicação.
";
        let xs = achar(t, "original", "2009-11-27");
        assert!(!tem(&xs, "numero-reaproveitado"), "{xs:?}");
        assert!(!tem(&xs, "numeracao-lacuna"), "{xs:?}");
        assert!(!tem(&xs, "designacao-duplicada"), "{xs:?}");
    }

    #[test]
    fn inciso_revogado_do_paragrafo_seguinte_nao_e_reaproveitamento() {
        // federal/br-federal-decreto-lei-1940-12-07-2848.md:2172 e :2196 — inciso I do § 2º e do § 2º-A.
        let t = "\
Art. 157. Subtrair coisa móvel alheia, para si ou para outrem, mediante grave ameaça ou violência a pessoa.

§ 2º A pena aumenta-se de um terço até metade:

I - (Revogado pela Lei nº 13.654, de 23/4/2018)

II - se há o concurso de duas ou mais pessoas;

III - se a vítima está em serviço de transporte de valores e o agente conhece tal circunstância.

§ 2º\\-A. A pena aumenta-se de dois terços:

I - se a violência ou ameaça é exercida com emprego de arma de fogo;

II - se há destruição ou rompimento de obstáculo mediante o emprego de explosivo.
";
        let n = parse(t);
        assert!(
            n.caminhos[0].contains("art:157/par:2/inc:1"),
            "{:?}",
            n.caminhos[0]
        );
        assert!(
            n.caminhos[0].contains("art:157/par:2-A/inc:1"),
            "{:?}",
            n.caminhos[0]
        );
        let xs = analisar(&n, "original", "1940-12-07").0;
        assert!(!tem(&xs, "numero-reaproveitado"), "{xs:?}");
    }

    #[test]
    fn numero_reaproveitado_sem_nota() {
        // O corpus do CP mantém o inciso vivo no § 2º-A; aqui os dois ficam no mesmo § 2º.
        let t = "\
Art. 157. Subtrair coisa móvel alheia mediante grave ameaça ou violência a pessoa.

§ 2º A pena aumenta-se de um terço até metade:

I - (Revogado pela Lei nº 13.654, de 23/4/2018)

II - se há o concurso de duas ou mais pessoas;

I - se a violência ou ameaça é exercida com emprego de arma de fogo contra a vítima do roubo;

III - se a vítima está em serviço de transporte de valores.
";
        let xs = achar(t, "original", "1940-12-07");
        let d = xs
            .iter()
            .find(|a| a.tipo == "numero-reaproveitado")
            .expect("reaproveitado");
        assert_eq!(d.confianca, "baixa");
        assert_eq!(d.fundamento, FUND_REAPROV);
        assert_eq!(d.caminho, "art:157/par:2/inc:1");
    }

    #[test]
    fn paragrafo_unico_com_paragrafos_no_decreto_22535() {
        // federal/br-federal-decreto-1947-02-01-22535.md:83 a :89.
        let t = "\
Art. 9º Para a manutenção da integridade do patrimônio será criada uma reserva de renovação.

Parágrafo único. A constituição dessa reserva será realizada por cotas especiais que incidirão sobre as tarifas.

§ 1º Se o Estado não fizer uso do seu direito a essa reversão, a concessionária poderá requerer a renovação.

§ 2º Para os efeitos do parágrafo primeiro, a concessionária dará conhecimento da decisão ao Governo.
";
        let xs = achar(t, "original", "1947-02-01");
        let d = xs
            .iter()
            .find(|a| a.tipo == "paragrafo-unico-com-irmaos")
            .expect("único");
        assert_eq!(d.confianca, "baixa");
        assert_eq!(d.fundamento, FUND_PAR);
        assert_eq!(d.caminho, "art:9");
        assert!(!tem(&xs, "numeracao-lacuna"), "{xs:?}");
    }

    #[test]
    fn remissao_vaga_so_depois_da_lc_107() {
        // municipais/3550308/br-municipal-3550308-lei-2013-12-19-15928.md:369
        let t = "\
Art. 22. O empreendedor estará sujeito ao recolhimento do valor, nas seguintes hipóteses:

a) quando não for apresentada a prestação de contas dentro do prazo previsto;

b) não recolhimento aos cofres públicos das multas previstas no artigo anterior, no prazo de cinco dias.
";
        let xs = achar(t, "original", "2013-12-19");
        let d = xs
            .iter()
            .find(|a| a.tipo == "remissao-anterior-seguinte")
            .expect("vaga");
        assert_eq!(d.confianca, "baixa");
        assert_eq!(d.fundamento, FUND_VAGO);
        assert!(d.trecho.to_lowercase().contains("artigo anterior"));

        // Código Civil, art. 27, é de 2002 e entra; lei anterior à LC 107 não entra.
        let antes = achar(t, "original", "1991-07-24");
        assert!(!tem(&antes, "remissao-anterior-seguinte"));
        let no_dia = achar(t, "original", "2001-04-26");
        assert!(!tem(&no_dia, "remissao-anterior-seguinte"));
    }

    #[test]
    fn marcador_de_execucao_suspensa_e_adi() {
        // federal/br-federal-decreto-lei-1986-11-21-2295.md:17 — artigo com execução suspensa.
        let t = "\
Art. 1º Fica restabelecida a quota de contribuição sobre o café exportado, nos termos deste decreto-lei.

Art. 2º Nas exportações de café, volta a incidir a quota de contribuição instituída pela Instrução nº 205. (Artigo com execução suspensa pelo Senado Federal, na forma do art. 52, X, da Constituição Federal, pela Resolução nº 28, de 2005)

Parágrafo único. Em caso de urgência, o valor da quota poderá ser alterado. (Artigo com execução suspensa pelo Senado Federal, na forma do art. 52, X, da Constituição Federal)

Art. 3º O contribuinte observará o prazo do art. 2º deste Decreto-lei e o que constar de vide ADI nº 4277 em estudo interno sem parêntese.
";
        let n = parse(t);
        let (xs, bloqueados) = analisar(&n, "original", "1986-11-21");
        let arts: Vec<_> = xs
            .iter()
            .filter(|a| a.tipo == "marcador-inconstitucional")
            .collect();
        assert!(arts.iter().any(|a| a.caminho == "art:2"
            && a.detalhe.contains("execucao-suspensa")
            && a.confianca == "informativa"));
        let linha_do_artigo = |caminho| {
            n.dispositivos
                .iter()
                .find(|d| d.caminho == caminho)
                .unwrap()
                .linha
        };
        assert!(
            bloqueados.contains(&linha_do_artigo("art:2")),
            "{bloqueados:?}"
        );
        assert_eq!(arts.iter().next().unwrap().fundamento, FUND_REAPROV);
        // Menção a ADI fora de parêntese não vira anotação nem bloqueio.
        assert!(
            !bloqueados.contains(&linha_do_artigo("art:3")),
            "{bloqueados:?}"
        );
    }

    #[test]
    fn expressao_suspensa_nao_bloqueia_o_dispositivo() {
        // federal/br-federal-decreto-lei-1984-08-30-2159.md:19 — só uma cláusula.
        let t = "\
Art. 1º São transformados em cargos de provimento efetivo os atuais cargos em comissão de Subprocurador-Geral. (Cláusula com aproveitamento de seus ocupantes com execução suspensa pelo Senado Federal, na forma do art. 52, X, da Constituição Federal)
";
        let n = parse(t);
        let (xs, bloqueados) = analisar(&n, "original", "1984-08-30");
        assert!(xs.iter().any(|a| a.detalhe.starts_with("parcial")));
        assert!(bloqueados.is_empty(), "{bloqueados:?}");
    }

    #[test]
    fn consolidada_nao_acusa_lacuna() {
        let t = "\
Art. 1º Texto vigente da consolidação sobre o objeto da lei e seu âmbito.

Art. 2º Texto vigente da segunda disposição, com comando completo.

Art. 4º Texto vigente da quarta disposição, sem o artigo intermediário.

Art. 5º Texto vigente da quinta disposição, para fechar a série.
";
        assert!(!tem(
            &achar(t, "consolidada", "2002-01-10"),
            "numeracao-lacuna"
        ));
        assert!(tem(&achar(t, "original", "2002-01-10"), "numeracao-lacuna"));
    }

    #[test]
    fn sufixo_com_espaco_e_retificacao_nao_duplicam_artigo() {
        let original = "Art. 1º Dispõe sobre a estrutura administrativa desta organização.\nArt. 2º Institui as regras gerais para a organização da secretaria.";
        let sufixo = format!(
            "{original}\nArt. 2º – A – Institui normas específicas para a autarquia estadual."
        );
        let n = parse(&sufixo);
        assert!(n.caminhos[0].contains("art:2-A"));
        assert!(!tem(
            &analisar(&n, "original", "2002-01-10").0,
            "designacao-duplicada"
        ));
        let retificacao = format!("{original}\nLEIA-SE:\nArt. 2º A nova redação publicada corrige a estrutura da secretaria.");
        assert!(!tem(
            &achar(&retificacao, "original", "2002-01-10"),
            "designacao-duplicada"
        ));
        let repetido = format!(
            "{original}\nArt. 2º Institui as regras gerais para a organização da secretaria."
        );
        assert_eq!(
            achar(&repetido, "original", "2002-01-10")[0].confianca,
            "baixa"
        );
    }

    #[test]
    fn lacuna_abstem_se_o_rotulo_falha_na_transcricao() {
        for linha in [
            "Art. Este Decreto entra em vigor na data de sua publicação.",
            "(Parágrafo acrescentado pelo Decreto nº 44.399, de 24/10/2006.) Art. 3º - O pedido será instruído.",
            "Art 3º - O Poder Executivo fica autorizado a amortizar.",
            "Ar. 3º - O produto da arrecadação será empregado em ensino.",
            "Ari. 3º - O Secretário baixará as normas.",
            "Art, 3.º - Fica autorizado o Governo.",
            "Art; 3º O Poder Executivo poderá baixar normas.",
            "revogadoArt. 3º - Programa de financiamento.",
        ] {
            let t = format!("Art. 1º Texto.\nArt. 2º Texto.\n{linha}\nArt. 4º Texto.\nArt. 5º Texto.");
            assert!(!tem(&achar(&t, "original", "2002-01-10"), "numeracao-lacuna"));
        }
    }

    #[test]
    fn redacao_original_e_rubrica_nao_viram_achados() {
        let t = include_str!("../../../estaduais/MG/br-mg-lei-2000-07-13-13641.md");
        assert!(!tem(
            &achar(t, "", "2000-07-13"),
            "paragrafo-unico-com-irmaos"
        ));
        let t = "Art. 1º Preserva as autorizações anteriores.\n### Artigos anteriores deste Capítulo\nArtigos anteriores\nARTIGOS ANTERIORES DESTA LEI\nAplica-se o artigo anterior ao caso.\nAcrescentam-se os seguintes incisos IV e V:";
        let xs = achar(t, "original", "2010-01-01");
        assert_eq!(
            xs.iter()
                .filter(|a| a.tipo == "remissao-anterior-seguinte")
                .count(),
            1
        );
        assert!(arquivo_morto("(Parágrafo com redação na versão origina.l)"));
        assert!(arquivo_morto("(Redação antrior)"));
    }

    #[test]
    fn texto_normativo_e_marcador_de_outra_secao() {
        let n = parse(concat!(
            "Art. 1º Declarada, nestas ações, a inconstitucionalidade, a decisão será comunicada.\n",
            "Art. 2º Texto em vigor.\n",
            "REGULAMENTO DA LEI\n",
            "Art. 1º Texto suspenso neste segmento. (Artigo declarado inconstitucional pelo STF)\n",
            "Art. 2º Texto do regulamento. (Vide ADI nº 1234)\n",
        ));
        let (xs, bloqueados) = analisar(&n, "original", "2010-01-01");
        assert_eq!(bloqueados, HashSet::from([4]));
        assert_eq!(
            xs.iter()
                .filter(|a| a.tipo == "marcador-inconstitucional")
                .count(),
            2
        );
    }
}
