//! Técnica legislativa da LC 95/1998.
//!
//! Os achados mecânicos da LC 95/1998 citam o dispositivo em `fundamento`.
//!
//! `designacao-duplicada` aponta dois artigos vigentes com a mesma
//! designação e sem nota de redação (art. 10, I). O parser não trata
//! reinícios de parágrafos, incisos ou alíneas sob rubricas como
//! duplicatas. Repetições com conteúdo distinto saem em `media` (na
//! amostra revisada, parte era reinício em disposições transitórias,
//! decreto citado lido como artigo próprio, colagem ou número trocado com o
//! vizinho); repetições com o mesmo prefixo textual saem em `baixa` por
//! indicarem duplicação da conversão.
//!
//! `numeracao-lacuna` aponta um artigo faltante na edição original. Veto e
//! revogação mantêm a designação ocupada. Acréscimos usam sufixos (art. 12,
//! III, b e c). Retificações, rótulos danificados, inversões de ordem e
//! listas subordinadas ficam fora da regra. Permanece em `media`: a
//! reamostra revisada encontrou rótulos de artigo embutidos ou perdidos na
//! transcrição.
//!
//! `numero-reaproveitado` aponta comando novo com designação antes ocupada
//! por marcador integral de veto, revogação, inconstitucionalidade ou
//! suspensão, sem nota de acréscimo ou nova redação. Redações arquivadas
//! são excluídas. A confiança é baixa.
//!
//! `paragrafo-unico-com-irmaos` aponta parágrafo único vigente ao lado de
//! parágrafo numerado vigente no mesmo artigo (art. 10, III), com confiança
//! baixa.
//!
//! `remissao-anterior-seguinte` aponta referências sem designação expressa
//! (art. 11, II, g) em atos posteriores à LC 107/2001, de 26 de abril. É um
//! achado de estilo com confiança baixa.
//!
//! `marcador-inconstitucional` registra anotação de inconstitucionalidade,
//! suspensão pelo Senado ou referência editorial a ADI/ADC (art. 12, III,
//! c). Um marcador integral também pode resultar em
//! `interna-inconstitucional` quando citado.
//!
//! A verificação de técnica legislativa deixa de fora a escolha entre
//! ordinal e cardinal, a grafia dos itens, o agrupamento em capítulos e
//! títulos e as regras de clareza e ordem lógica dependentes de
//! interpretação.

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
    crate::compilar_regex(concat!(
        r"(?i)(?:reda[çc][ãa]o\s+dada|inclu[íi]d[oa]\s+pel|renumerad[oa]\s+pel|",
        r"acrescid[oa]\s+pel|restabelecid|transformad[oa]\s+em\s+(?:§|par[áa]grafo)|",
        r"nova\s+reda[çc][ãa]o|reda[çc][ãa]o\s+(?:de\s+acordo|(?:na\s+versao\s+)?(?:anterior|antrior|origina\.?l)))"
    ))
});
static RE_ARQUIVO_MORTO: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(
        r"redacao\s+(?:na\s+versao\s+)?(?:anterior|antrior|origina\.?l|revogada)|dispositivo revogado",
    )
});
static RE_ROTULO: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(concat!(
        r"(?i)^(?:art(?:igo|\.)\s*[\d.]+\s*(?:\.?[º°]|ª)?(?:[-–][A-Z]{1,2}|\s*[-–—]\s*[A-Z]{1,2}\s*[-–—])?",
        r"|§\s*\d+\s*(?:\.?[º°]|ª)?(?:\s*[-–][A-Z]{1,2})?",
        r"|par[áa]grafo\s+[úu]nico",
        r"|[IVXLCDM]+\b(?:\s*[-–][A-Z]\b)?",
        r"|[a-z][).])\s*[-–—.]?\s*"
    ))
});
static RE_VAGO: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(concat!(
        r"(?i)\b(?:artigos?|par[áa]grafos?|incisos?|al[íi]neas?|item|itens)\s+",
        r"(?:anterior(?:es)?|seguintes?|precedentes?|subseq[uü]entes?)\b",
        r"|\b(?:anterior(?:es)?|seguintes?|precedentes?|subseq[uü]entes?)\s+",
        r"(?:artigos?|par[áa]grafos?|incisos?|al[íi]neas?|item|itens)\b"
    ))
});
static RE_DESIGNACAO_EXPLICITA: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"^\s+(?:\d+\b|[IVXLCDM]+\b)"));
static RE_ADI: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"\b(?:adins?|adis?|adcs?)\b.{0,40}\d"));
static RE_INDICIO_DECISAO: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(r"(?i)\b(?:inconstituciona(?:l|is)|suspensa|adins?|adis?|adcs?)\b")
});
static RE_DECISAO: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(
        r"\bdeclarad[oa]s?\s+inconstituciona(?:l|is)\b|\bexecucao\s+suspensa\b.*\bsenado\b",
    )
});
static RE_NOTA_DECISAO: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(concat!(
        r"(?:^|[(\[])\s*(?:(?:vide\s+)?(?:adins?|adis?|adcs?)\b",
        r"|(?:(?P<nivel>artigo|paragrafo|inciso|alinea|item|dispositivo|caput)\s+)?",
        r"(?:declarad[oa]s?\s+inconstituciona(?:l|is)\b|(?:com\s+)?execucao\s+suspensa\b)",
        r"|(?:a\s+)?(?:express(?:ao|oes)|clausula|vocabulo|trecho|parte)\b)"
    ))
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
    if data > "2001-04-26" {
        remissao_vaga(n, &mut out);
    }
    out.sort_by(|a, b| (a.linha, a.tipo).cmp(&(b.linha, b.tipo)));
    (out, bloqueados)
}

fn linha(n: &Norma, i: usize) -> &str {
    n.corpo.get(i.wrapping_sub(1)).map_or("", String::as_str)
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
    let f = fold(depois.trim().trim_start_matches(['-', '–', '—', '.', ' ']));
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
    if resto.chars().any(char::is_alphabetic) {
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
    if let Some((pai, ult)) = caminho.rsplit_once('/') {
        let (nivel, rot) = ult.split_once(':').unwrap_or((ult, ""));
        (pai, nivel, rot)
    } else {
        let (nivel, rot) = caminho.split_once(':').unwrap_or((caminho, ""));
        ("", nivel, rot)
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
    let digits: String = s[ini..i].chars().filter(char::is_ascii_digit).collect();
    digits.parse().ok()
}

fn rotulo_quebrado(s: &str, n: u32) -> bool {
    static PREFIXO_NOTA: LazyLock<Regex> =
        LazyLock::new(|| crate::compilar_regex(r"^\([^)]{0,300}\)\s*"));
    let t = s.trim();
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

#[expect(
    clippy::struct_excessive_bools,
    reason = "marcas independentes de cada ocorrência de rótulo, combinadas livremente na regra de duplicidade"
)]
struct Occ {
    linha: usize,
    puro: bool,
    nota: bool,
    vigente: bool,
    riscada: bool,
}

#[expect(
    clippy::too_many_lines,
    reason = "agrupa ocorrências e decide cada caso de duplicidade em sequência sobre o mesmo índice de linhas"
)]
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
    let Some(&(liso_final, _)) = lisos.last() else {
        return;
    };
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
        || reinicio_de_paragrafo_no_miolo(n, antes.linha, depois.linha)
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
    LazyLock::new(|| crate::compilar_regex(r"(?i)[.!;]\s*art(?:igo|\.)\s*\d"));
static RE_PAR_NUMERADO: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"^\s*§\s*(\d+)\s*(?:\.?[º°]|ª)?\b"));

fn reinicio_de_paragrafo_no_miolo(n: &Norma, a: usize, b: usize) -> bool {
    let mut maiores = 0u32;
    for i in a + 1..b {
        if n.linhas_citadas.contains(&i) {
            continue;
        }
        let Some(cap) = RE_PAR_NUMERADO.captures(linha(n, i)) else {
            continue;
        };
        let Ok(num) = cap[1].parse::<u32>() else {
            continue;
        };
        if num == 1 && maiores > 1 {
            return true;
        }
        maiores = maiores.max(num);
    }
    false
}

fn divisor_entre(n: &Norma, linha_a: usize, linha_b: usize) -> bool {
    let (lo, hi) = if linha_a < linha_b {
        (linha_a, linha_b)
    } else {
        (linha_b, linha_a)
    };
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
            atual.clone_from(&disp[idx].caminho);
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
    let mut notas = RE_NOTA_DECISAO.captures_iter(&normalizado).filter_map(|c| {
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
        let Some(decisao) = RE_DECISAO.find(nota) else {
            return RE_ADI.is_match(nota).then_some(("adi-adc", false));
        };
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
        let nivel = d
            .caminho
            .rsplit('/')
            .next()
            .unwrap_or("")
            .split(':')
            .next()
            .unwrap_or("");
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
        assert!(ba
            .lines()
            .any(|s| s.starts_with("Redação original:") && tem_nota(s)));
        let mt = include_str!(
            "../../../estaduais/MT/br-mt-lei-complementar-1771a47fcb5373ad032567be006f019a.md"
        );
        assert!(mt
            .lines()
            .any(|s| s.contains("Redação antrior") && arquivo_morto(s) && tem_nota(s)));
        let mt = include_str!(
            "../../../estaduais/MT/br-mt-lei-complementar-0df53d6a94cfea4e04257409004a5aaa.md"
        );
        assert!(mt
            .lines()
            .any(|s| s.contains("Redação origina.l") && arquivo_morto(s) && tem_nota(s)));
        let mg = include_str!("../../../estaduais/MG/br-mg-decreto-1998-11-24-40083.md");
        assert!(mg
            .lines()
            .any(|s| s.starts_with("Art. Este Decreto") && rotulo_quebrado(s, 3)));
        let mg = include_str!("../../../estaduais/MG/br-mg-decreto-2006-06-14-44322.md");
        assert!(mg
            .lines()
            .any(|s| s.starts_with("(Parágrafo acrescentado") && rotulo_quebrado(s, 3)));
        let federal = include_str!("../../../federal/br-federal-decreto-1965-05-24-56357.md");
        let n = parse(federal);
        assert!(n
            .corpo
            .iter()
            .any(|s| s.starts_with("ONDE SE LÊ") && eh_retificacao(s)));
        assert!(n
            .corpo
            .iter()
            .any(|s| s.starts_with("LEIA-SE") && eh_retificacao(s)));
    }

    #[test]
    fn notas_de_decisao_alcancam_o_dispositivo_do_mesmo_nivel() {
        let texto = include_str!("../../../estaduais/MG/br-mg-lei-2009-06-04-18185.md");
        let n = parse(texto);
        let (_, bloqueados) = analisar(&n, "consolidada", "2009-06-04");
        for rotulo in [
            "V – número de servidores",
            "VI – carência de pessoal",
            "a) as relacionadas à defesa",
        ] {
            let d = n
                .dispositivos
                .iter()
                .find(|d| linha(&n, d.linha).starts_with(rotulo))
                .unwrap();
            assert!(bloqueados.contains(&d.linha), "{rotulo}");
        }
        let nota = n
            .corpo
            .iter()
            .find(|s| s.starts_with("(Alínea declarada"))
            .unwrap();
        assert_eq!(classificacao_da_nota(nota, "inc"), None);
        assert_eq!(
            classificacao_da_nota(nota, "ali"),
            Some(("inconstitucional", true))
        );
    }

    #[test]
    fn designacao_duplicada_no_decreto_50293() {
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
        let sem = t.replace("Retificação\n\n", "");
        let xs = achar(&sem, "original", "1960-08-12");
        assert!(!tem(&xs, "numeracao-fora-de-ordem"), "{xs:?}");
    }

    #[test]
    fn veto_e_sufixo_nao_reaproveitam_o_numero() {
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

        let antes = achar(t, "original", "1991-07-24");
        assert!(!tem(&antes, "remissao-anterior-seguinte"));
        let no_dia = achar(t, "original", "2001-04-26");
        assert!(!tem(&no_dia, "remissao-anterior-seguinte"));
    }

    #[test]
    fn marcador_de_execucao_suspensa_e_adi() {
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
        assert_eq!(arts.first().unwrap().fundamento, FUND_REAPROV);
        assert!(
            !bloqueados.contains(&linha_do_artigo("art:3")),
            "{bloqueados:?}"
        );
    }

    #[test]
    fn expressao_suspensa_nao_bloqueia_o_dispositivo() {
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
    fn reinicio_de_paragrafo_indica_rotulo_de_artigo_perdido() {
        let t = include_str!("../../../federal/br-federal-medida-provisoria-1999-07-28-1910-8.md");
        assert!(!tem(
            &achar(t, "original", "1999-07-28"),
            "numeracao-lacuna"
        ));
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
