//! Status por dispositivo extraído das marcas oficiais em textos compilados.
//!
//! Reaproveita [`crate::anotacoes`] e [`crate::estrutura`] para classificar cada
//! dispositivo de uma norma como `vigente`, `revogado`, `vetado` ou
//! `inconstitucional`, preservando `ato_alterador` e `data_alteracao` quando
//! constarem na nota editorial. Também oferece o filtro de contexto e a
//! avaliação de remissões para dispositivos revogados em normas fora do
//! grafo-piloto.
//!
//! Este módulo opera por parser e expressões regulares sobre o texto compilado
//! do acervo (não é prova formal nem substitui conferência na fonte oficial).

use crate::anotacoes::{self, AtoCitado, NotaEditorial, OperacaoAnotacao};
use crate::estrutura::{Dispositivo, Norma};
use crate::nucleo;
use crate::remissoes::Remissao;
use crate::vigencia::{self, DataJuridica, PrecisaoData, RegraVigencia};
use regex::Regex;
use serde::{Deserialize, Serialize};
use std::collections::{HashMap, HashSet};
use std::path::Path;
use std::sync::{LazyLock, Mutex};

/// Situação atual do dispositivo no texto compilado analisado.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum Status {
    Vigente,
    Revogado,
    Vetado,
    Inconstitucional,
}

/// Origem da marca que determinou o status do dispositivo.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum OrigemStatus {
    TextoVigente,
    NotaRevogacao,
    TextoRiscado,
    NotaVeto,
    DecisaoJudicial,
}

/// Registro do status de um dispositivo extraído do texto compilado.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct RegistroStatus {
    pub status: Status,
    pub origem: OrigemStatus,
    pub ato_alterador: Option<String>,
    pub ato_citado: Option<AtoCitado>,
    pub data_alteracao: Option<String>,
    pub ano_alteracao: Option<u32>,
    pub vigencia_diferida: bool,
    pub linha: usize,
    pub nota: Option<String>,
}

impl RegistroStatus {
    pub const fn revogacao_explicita(&self) -> bool {
        matches!(self.origem, OrigemStatus::NotaRevogacao)
    }
}

/// Informação de redação posterior extraída da linha de uma remissão citante.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct RedacaoCitante {
    pub ato_alterador: String,
    pub ato_citado: Option<AtoCitado>,
    pub data: Option<String>,
    pub ano: Option<u32>,
}

/// Contexto pré-calculado das remissões de uma norma para detecção de alvos revogados.
#[derive(Clone, Debug, Default)]
pub struct ContextoRemissoes {
    /// Índices em `Norma`/`Info::rems` que não devem gerar achado de remissão a revogado.
    pub suprimidas: HashSet<usize>,
    /// Redação posterior na linha citante, quando identificada em nota editorial.
    pub redacoes: HashMap<usize, RedacaoCitante>,
}

/// Vigência resolvida do ato revogador de um dispositivo.
#[derive(Clone, Debug)]
pub struct VigenciaRevogacao {
    pub dia: Option<i64>,
    pub data: Option<String>,
    pub ano: Option<u32>,
    pub precisao: PrecisaoData,
    pub origem: String,
    pub ato_rotulo: Option<String>,
    pub ato_norma_id: Option<String>,
    pub diferida_resolvida: bool,
    pub mp_nao_convertida: bool,
    pub mp_caducada: bool,
}

/// Achado de `remissao-nao-vigente` derivado do índice de status por dispositivo.
#[derive(Clone, Debug)]
pub struct AchadoRevogado {
    pub confianca: &'static str,
    pub z_referencia: i64,
    pub origem_data_referencia: &'static str,
    pub ato_alterador: Option<String>,
    pub ato_norma_id: Option<String>,
    pub data_alteracao: Option<String>,
    pub origem_data_revogacao: String,
    pub vigencia_exata_por_nota: bool,
    pub por_ancestral: Option<String>,
}

/// Entrada compacta de um ato federal disponível no índice do scanner.
#[derive(Clone, Copy)]
pub struct AtoFederal<'a> {
    pub id: &'a str,
    pub path: &'a str,
    pub data: &'a str,
}

/// Contexto da norma citante para avaliação de uma remissão.
pub struct ContextoCitante<'a> {
    pub esfera: &'a str,
    pub data_norma: &'a str,
    pub idx_remissao: usize,
    pub contexto: &'a ContextoRemissoes,
}

/// Resultado de resolução de uma medida provisória na tabela `dados/mps.jsonl`.
#[derive(Debug, Deserialize)]
struct LinhaMp {
    numero: String,
    ano: u32,
    desfecho: DesfechoMp,
}

#[derive(Debug, Deserialize)]
struct DesfechoMp {
    tipo: String,
    lei_numero: Option<String>,
    lei_data: Option<String>,
}

const MPS_JSONL: &str = include_str!("../dados/mps.jsonl");

static MPS: LazyLock<Vec<LinhaMp>> = LazyLock::new(|| {
    MPS_JSONL
        .lines()
        .filter(|l| !l.trim().is_empty())
        .filter_map(|l| serde_json::from_str(l).ok())
        .collect()
});

static RE_ROTULO_INICIO: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(concat!(
        r"(?i)^(?:art(?:igo|\.)\s*(?:[\d.]+\s*(?:\.?[º°]|ª|o\b)?(?:[-–][A-Z]{1,2}\b|\s*[-–—]\s*[A-Z]{1,2}\b)?|[úu]nico)",
        r"|§\s*(?:\d+\s*(?:\.?[º°]|ª|o\b)?(?:\s*[-–][A-Z]{1,2}\b)?|[úu]nico)",
        r"|par[áa]grafo\s+[úu]nico",
        r"|[IVXLCDM]+(?:\s*[-–][A-Z])?(?:\s*[-–—]|\.)",
        r"|[a-z](?:[-–][A-Z])?[).]",
        r"|\d+\))\s*[-–—.:]*\s*"
    ))
});

static RE_DATA_CURTA: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"\b(\d{1,2})[./](\d{1,2})[./](\d{2})\b"));

static RE_REVOG_STUB: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"(?i)^[\s(\[]*revogad[oa]s?[\s)\].,;:]*$"));

static RE_REVOG_BARE: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"(?i)^[\s(\[]*revogad[oa]\s+pel[ao]\b"));

static RE_VETO_STUB: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"(?i)^[\s(\[]*vetad[oa]s?[\s)\].,;:]*$"));

static RE_INDICIO_JUDICIAL: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(
        r"(?i)\b(?:inconstituciona(?:l|is)|suspensa|nao\s+recepcionad|n[ãa]o\s+recepcionad|adins?|adis?|adpfs?|adcs?)\b",
    )
});

static RE_DECISAO_INCONST: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(concat!(
        r"\bdeclarad[oa]s?\s+inconstituciona(?:l|is)\b",
        r"|\bexecucao\s+suspensa\b.*\bsenado\b",
        r"|\bnao\s+recepcionad[oa]s?\b",
        r"|\bdeclarou\s+a\s+inconstitucionalidade\b",
        r"|\bdeclarou\s+inconstituciona(?:l|is)\b",
    ))
});

static RE_NOTA_DECISAO: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(concat!(
        r"(?:^|[(\[])\s*(?:(?:(?P<nivel>artigo|paragrafo|inciso|alinea|item|dispositivo|caput)\s+)?",
        r"(?:declarad[oa]s?\s+inconstituciona(?:l|is)\b|(?:com\s+)?execucao\s+suspensa\b|nao\s+recepcionad[oa]s?\b)",
        r"|(?:a\s+)?(?:express(?:ao|oes)|clausula|vocabulo|trecho|parte)\b",
        r"|[^()]{0,120}\bdeclarad[oa]s?\s+inconstituciona(?:l|is)\b",
        r"|[^()]{0,120}\bnao\s+recepcionad[oa]s?\b",
        r"|[^()]{0,120}\bexecucao\s+suspensa\b)",
    ))
});

static RE_ACAO_JUDICIAL: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(
        r"(?i)\b((?:ADIN|ADI|ADPF|ADC)\s*(?:n[º°o.]*\s*)?[\d.]+(?:[-–/]\d+)?|Resolu[çc][ãa]o(?:\s+do\s+Senado\s+Federal)?\s+n[º°o.]*\s*[\d.]+(?:\s*,\s*de\s*\d{4})?)",
    )
});

static RE_EM_VIGOR_DATA: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(
        r"(?i)(?:em\s+vigor|revogad[oa]s?|produ[çc][ãa]o\s+de\s+efeitos?)\s+(?:a\s+partir\s+de|em|no\s+dia)\s+(\d{1,2}(?:º|°)?\s*(?:[\./]\s*\d{1,2}\s*[\./]\s*\d{4}|de\s+[[:alpha:]çÇ]+\s+de\s+\d{4}))",
    )
});

static RE_REVOG_PARCIAL: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(
        r"(?i)\b(?:revogad[oa]s?\s+parcialmente|parcialmente\s+revogad[oa]s?|revogad[oa]s?\s+na\s+parte\s+em\s+que)\b",
    )
});

static RE_REVOG_ATO_FLEX: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(concat!(
        r"(?i)revogad[oa]s?\b[^()]{0,90}?",
        r"(Lei\s+Complementar|Lcp|Lei|Emenda\s+Constitucional|Medida\s+Provis[óo]ria|Decreto-Lei|Decreto|Resolu[çc][ãa]o)",
        r"\s*n?[º°o.]?\s*([\d.]+(?:-\d+)?)(?:\s*,\s*de\s*([^\),;]+))?"
    ))
});

static RE_CONVERTIDA_LEI: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(
        r"(?i)convertid[oa]\s+na\s+Lei\s+n?[º°o.]?\s*([\d.]+)(?:\s*,\s*de\s*([^\),;]+))?",
    )
});

static RE_NIVEL_NOTA_REVOG: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(
        r"(?i)^\s*(artigo|par[áa]grafo|inciso|al[íi]nea|item|caput)\s+revogad[oa]\b",
    )
});

static RE_RESTABELECIDO: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(
        r"(?i)\b(?:restabelecid[oa]|revigorad[oa]|promulga[çc][ãa]o\s+partes\s+vetadas)\b",
    )
});

static RE_MP_ENCERRADA: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(
        r"(?i)\b(?:vig[êe]ncia\s+encerrada|sem\s+efic[áa]cia|perdeu\s+a\s+efic[áa]cia|prazo\s+encerrado|rejeitad[oa]\s+pel[oa]\s+congresso)\b",
    )
});

static RE_COMANDO_ALTERACAO: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(concat!(
        r"(?i)\b(?:passa(?:m)?\s+a\s+vigorar|passa(?:m)?\s+a\s+ter\s+a\s+seguinte\s+reda[çc][ãa]o",
        r"|com\s+a\s+seguinte\s+reda[çc][ãa]o|d[áa](?:o)?\s+nova\s+reda[çc][ãa]o",
        r"|nova\s+reda[çc][ãa]o\s+a(?:o|os|s)?\b",
        r"|fica(?:m)?\s+(?:alterad[oa]s?|acrescid[oa]s?|acrescentad[oa]s?|inclu[íi]d[oa]s?|restabelecid[oa]s?|revigorad[oa]s?|suprimid[oa]s?|renumerad[oa]s?)",
        r"|altera(?:m)?\s+(?:o|os|a|as)\s+(?:art|par[áa]grafo|inciso|al[íi]nea|dispositivo|caput)",
        r"|acrescenta(?:m)?\s+(?:o|os|a|as)\s+(?:art|par[áa]grafo|inciso|al[íi]nea|dispositivo)",
        r"|acresce(?:m)?\s+(?:o|os|a|as)\s+(?:art|par[áa]grafo|inciso|al[íi]nea)",
        r"|inclui(?:em)?\s+(?:o|os|a|as)\s+(?:art|par[áa]grafo|inciso|al[íi]nea)",
        r"|restabelece(?:m)?|revigora(?:m)?|suprime(?:m)?|renumera(?:m)?",
        r"|onde\s+se\s+l[êe]|leia-se|retifica[çc][ãa]o|raz[õo]es\s+de\s+veto|mensagem\s+de\s+veto)\b",
    ))
});

static RE_HISTORICO_EXTRA: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(concat!(
        r"(?i)\b(?:reda[çc][ãa]o\s+dada\s+pel[ao]|na\s+reda[çc][ãa]o\s+(?:da\s+lei|do\s+decreto|vigente|original|anterior)",
        r"|com\s+a\s+reda[çc][ãa]o\s+(?:vigente|original|anterior|dada)",
        r"|em\s+sua\s+reda[çc][ãa]o\s+original",
        r"|antes\s+da\s+(?:revoga[çc][ãa]o|entrada\s+em\s+vigor|vig[êe]ncia)",
        r"|anteriormente\s+(?:previst[oa]s?|estabelecid[oa]s?|definid[oa]s?|dispost[oa]s?)",
        r"|enquanto\s+(?:vigente|vigorar|em\s+vigor)",
        r"|at[ée]\s+a\s+(?:revoga[çc][ãa]o|entrada\s+em\s+vigor)",
        r"|durante\s+a\s+vig[êe]ncia",
        r"|vigentes?\s+(?:[àa]\s+[ée]poca|na\s+data|at[ée]|em\s+\d)",
        r"|em\s+vigor\s+(?:na\s+data|at[ée])",
        r"|fatos\s+geradores\s+ocorridos|opera[çc][õo]es\s+realizadas\s+antes",
        r"|benef[íi]cios\s+concedidos|aposentadorias\s+concedidas|pens[õo]es\s+concedidas",
        r"|direito\s+adquirido|atos\s+praticados\s+sob|processos\s+instaurados\s+antes",
        r"|s[úu]mula\s+vinculante|declara(?:m)?\s+inconstituciona(?:l|is)",
        r"|em\s+substitui[çc][ãa]o\s+a(?:o)?\b)\b",
    ))
});

static RE_FONTE_PARENTETICA: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(
        r"(?i)^\(\s*(?:Lei(?:\s+Complementar|\s+Delegada)?|Decreto-Lei|Decreto|Medida\s+Provis[óo]ria)\s+n?[º°o.]?\s*[\d.]+",
    )
});

static RE_EMENTA_ALTERADORA: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(
        r"(?i)^\s*(?:altera|revoga|modifica|acrescenta|restabelece|suprime|repristina|d[áa]\s+nova\s+reda[çc][ãa]o|convers[ãa]o\s+da\s+medida\s+provis[óo]ria)\b",
    )
});

fn fold(s: &str) -> String {
    crate::sem_acento(&s.to_lowercase())
}

fn nivel_caminho(caminho: &str) -> &str {
    caminho
        .rsplit('/')
        .next()
        .unwrap_or("")
        .split(':')
        .next()
        .unwrap_or("")
}

fn completar_data_ato(ato: &mut AtoCitado, texto_nota: &str) {
    // Corrige ano de 2 dígitos que `anotacoes::data_do_ato` formata como `0095-04-28`.
    if let Some(d_iso) = ato.data.clone() {
        if let Some((y_s, resto)) = d_iso.split_once('-') {
            if let Ok(aa) = y_s.parse::<u32>() {
                if aa < 100 {
                    let ano = if aa >= 30 { 1900 + aa } else { 2000 + aa };
                    ato.ano = Some(ano);
                    ato.data = Some(format!("{ano:04}-{resto}"));
                    return;
                }
            }
        }
        return;
    }
    if let Some((dia, _)) = vigencia::data_numerica(&ato.bruto) {
        let iso = nucleo::iso(dia);
        if ato.ano.is_none() {
            ato.ano = iso.get(..4).and_then(|y| y.parse().ok());
        }
        ato.data = Some(iso);
        return;
    }
    if let Some(c) = RE_DATA_CURTA.captures(&ato.bruto) {
        if let (Ok(d), Ok(m), Ok(aa)) = (
            c[1].parse::<u32>(),
            c[2].parse::<u32>(),
            c[3].parse::<u32>(),
        ) {
            let ano = if aa >= 30 { 1900 + aa } else { 2000 + aa };
            if nucleo::data_valida(ano, m, d) {
                ato.ano = Some(ano);
                ato.data = Some(format!("{ano:04}-{m:02}-{d:02}"));
                return;
            }
        }
    }
    if let Some((dia, _)) = vigencia::data_numerica(texto_nota) {
        if !texto_nota.to_lowercase().contains("dou")
            && !texto_nota.to_lowercase().contains("em vigor")
        {
            let iso = nucleo::iso(dia);
            if ato.ano.is_none() {
                ato.ano = iso.get(..4).and_then(|y| y.parse().ok());
            }
            ato.data = Some(iso);
        }
    }
}

fn tem_vigencia_diferida(bruto: &str, notas: &[NotaEditorial]) -> bool {
    let f = fold(bruto);
    if f.contains("vigencia encerrada") {
        return false;
    }
    if f.contains("(vigencia)")
        || f.contains("[vigencia]")
        || f.contains("producao de efeito")
        || f.contains("produzindo efeito")
        || f.contains("efeitos a partir")
        || f.contains("revogado a partir")
        || f.contains("revogada a partir")
        || f.contains("revogados a partir")
        || f.contains("revogadas a partir")
        || f.contains("em vigor a partir")
        || f.contains("em vigor apos")
        || f.contains("em vigor decorridos")
        || f.contains("em vigor em ")
    {
        return true;
    }
    notas.iter().any(|n| {
        let nf = fold(&n.texto);
        !nf.contains("vigencia encerrada")
            && (nf.contains("vigencia")
                || nf.contains("producao de efeito")
                || nf.contains("produzindo efeito")
                || nf.contains("efeitos a partir")
                || nf.contains("revogado a partir")
                || nf.contains("revogada a partir")
                || nf.contains("revogados a partir")
                || nf.contains("revogadas a partir")
                || nf.contains("em vigor"))
    })
}

fn extrair_inconstitucionalidade(
    s: &str,
    nivel: &str,
) -> Option<(Option<String>, Option<String>, String)> {
    if !RE_INDICIO_JUDICIAL.is_match(s) {
        return None;
    }
    let normalizado = fold(s);
    for c in RE_NOTA_DECISAO.captures_iter(&normalizado) {
        let nivel_nota = match c.name("nivel").map(|m| m.as_str()) {
            Some("artigo" | "caput") => "art",
            Some("paragrafo") => "par",
            Some("inciso") => "inc",
            Some("alinea") => "ali",
            Some("item") => "item",
            _ => nivel,
        };
        if nivel_nota != nivel {
            continue;
        }
        let Some(m0) = c.get(0) else { continue };
        let nota_norm = &normalizado[m0.start()..];
        let Some(decisao) = RE_DECISAO_INCONST.find(nota_norm) else {
            continue;
        };
        let parcial = [
            "express",
            "clausula",
            "vocabulo",
            "trecho",
            "parte",
            "em parte",
            "sem reducao de texto",
            "interpretacao conforme",
        ]
        .iter()
        .any(|p| nota_norm[..decisao.start()].contains(p) || nota_norm.contains("em parte"));
        if parcial {
            continue;
        }
        let ato = RE_ACAO_JUDICIAL
            .captures(s)
            .and_then(|ac| ac.get(1))
            .map(|m| m.as_str().trim().to_string());
        let (publi, _) = vigencia::datas_na_nota(s, None);
        let data = publi.and_then(|p| p.data);
        return Some((ato, data, s.trim().to_string()));
    }
    None
}

fn nota_revogacao_compativel_nivel(nota: &str, nivel: &str) -> bool {
    let Some(c) = RE_NIVEL_NOTA_REVOG.captures(nota) else {
        return true;
    };
    let nivel_nota = match fold(&c[1]).as_str() {
        "artigo" | "caput" => "art",
        "paragrafo" => "par",
        "inciso" => "inc",
        "alinea" => "ali",
        "item" => "item",
        _ => return true,
    };
    nivel_nota == nivel
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum Risco {
    Riscado,
    Normal,
}

fn nota_esta_no_final_ou_stub(texto_limpo: &str, nota_texto: &str, risco: Risco) -> bool {
    if risco == Risco::Riscado {
        return true;
    }
    let sem_rotulo = RE_ROTULO_INICIO.replace(texto_limpo, "");
    let corpo = sem_rotulo
        .trim()
        .trim_matches(|c: char| matches!(c, '.' | ';' | ':' | '-' | '–' | '—' | ' '));
    if corpo.is_empty() || RE_REVOG_STUB.is_match(corpo) || RE_REVOG_BARE.is_match(corpo) {
        return true;
    }
    // Se há texto normativo não riscado, exige que a nota seja editorial terminal
    // (ou seja, não esteja no meio da frase normativa) — garantido quando `separar_linha`
    // cortou a nota do final da linha e o texto restante não a contém.
    !texto_limpo.contains(nota_texto)
}

#[expect(
    clippy::too_many_lines,
    reason = "classifica uma ocorrência de dispositivo combinando veto, decisão judicial, revogação explícita, texto riscado e notas de redação"
)]
fn classificar_ocorrencia(
    d: &Dispositivo,
    bruto: &str,
    risco_estrutura: Risco,
    linhas_extras: &[&str],
) -> RegistroStatus {
    let (texto_limpo, mut notas, riscado_anot, vetado_anot) = anotacoes::separar_linha(bruto);
    let eh_riscado = risco_estrutura == Risco::Riscado || riscado_anot;
    let risco_efetivo = if eh_riscado {
        Risco::Riscado
    } else {
        Risco::Normal
    };
    let eh_vetado = d.vetado || vetado_anot;
    let mp_encerrada =
        RE_MP_ENCERRADA.is_match(bruto) || notas.iter().any(|n| n.mp_vigencia_encerrada);
    let nivel = nivel_caminho(&d.caminho);

    let sem_rotulo = RE_ROTULO_INICIO
        .replace(&texto_limpo, "")
        .trim()
        .to_string();

    // Captura revogação sem parênteses após o rótulo (ex.: `§ 1º [Revogado pela Lei nº 9.032, de 28.4.95.](...)`).
    if RE_REVOG_BARE.is_match(&sem_rotulo)
        && !notas
            .iter()
            .any(|n| n.operacao == OperacaoAnotacao::Revogacao)
    {
        let sintetico = format!("({})", sem_rotulo.trim_end_matches(['.', ';']));
        for nota in anotacoes::atos_em_nota(&sintetico) {
            notas.push(nota);
        }
    }

    // Captura notas editoriais de restabelecimento/revigoramento que `anotacoes::separar_linha`
    // não corta (ex.: `(Restabelecido com nova redação pela Lei nº 9.528, de 1997)`).
    if let Some(ab) = texto_limpo.rfind('(') {
        let fim = texto_limpo[ab..].trim_end_matches(['.', ';', ' ']);
        if fim.ends_with(')') && RE_RESTABELECIDO.is_match(fim) {
            let dentro = &fim[1..fim.len() - 1];
            for nota in anotacoes::atos_em_nota(dentro) {
                if !notas.iter().any(|x| x.texto == nota.texto) {
                    notas.push(nota);
                }
            }
        }
    }

    for nota in &mut notas {
        let texto_n = nota.texto.clone();
        if nota.operacao == OperacaoAnotacao::Revogacao && nota.ato.is_none() {
            if let Some(c) = RE_REVOG_ATO_FLEX.captures(&texto_n) {
                let tipo_raw = if c[1].eq_ignore_ascii_case("lcp") {
                    "lei complementar"
                } else {
                    &c[1]
                };
                let numero = c[2].replace('.', "");
                let bruto_m = c
                    .get(0)
                    .map_or_else(|| texto_n.clone(), |m| m.as_str().to_string());
                let ano = c.get(3).and_then(|m| {
                    m.as_str()
                        .split(|ch: char| !ch.is_ascii_digit())
                        .rfind(|x| x.len() == 4)
                        .and_then(|x| x.parse::<u32>().ok())
                });
                nota.ato = Some(AtoCitado {
                    tipo: crate::remissoes::tipo_slug(tipo_raw),
                    numero,
                    ano,
                    data: None,
                    bruto: bruto_m,
                });
            }
        }
        if let Some(ref mut ato) = nota.ato {
            completar_data_ato(ato, &texto_n);
        }
    }

    let vigencia_diferida = tem_vigencia_diferida(bruto, &notas);

    // 1. Veto sem texto normativo vivo (ex.: `Art. 23. (VETADO)` ou `§ 12. (VETADO) (Incluído pela Lei ...)`).
    let corpo_so_veto = sem_rotulo.is_empty() || RE_VETO_STUB.is_match(&sem_rotulo);
    if eh_vetado && corpo_so_veto {
        let nota_ato = notas.iter().rev().find(|n| n.ato.is_some());
        let ato_citado = nota_ato.and_then(|n| n.ato.clone());
        let ato_alterador = ato_citado.as_ref().map(|a| a.bruto.clone());
        let data_alteracao = ato_citado.as_ref().and_then(|a| a.data.clone());
        let ano_alteracao = ato_citado.as_ref().and_then(|a| a.ano);
        return RegistroStatus {
            status: Status::Vetado,
            origem: OrigemStatus::NotaVeto,
            ato_alterador,
            ato_citado,
            data_alteracao,
            ano_alteracao,
            vigencia_diferida,
            linha: d.linha,
            nota: nota_ato.map(|n| n.texto.clone()),
        };
    }

    // 2. Decisão judicial integral (ADI / ADIN / ADPF / execução suspensa pelo Senado).
    let judicial = notas
        .iter()
        .find_map(|n| extrair_inconstitucionalidade(&n.texto, nivel))
        .or_else(|| extrair_inconstitucionalidade(&sem_rotulo, nivel))
        .or_else(|| {
            linhas_extras
                .iter()
                .find_map(|extra| extrair_inconstitucionalidade(extra, nivel))
        });
    if let Some((ato_jud, data_jud, nota_jud)) = judicial {
        if !eh_riscado {
            let ano_jud = data_jud
                .as_deref()
                .and_then(|x| x.get(..4))
                .and_then(|y| y.parse().ok());
            return RegistroStatus {
                status: Status::Inconstitucional,
                origem: OrigemStatus::DecisaoJudicial,
                ato_alterador: ato_jud,
                ato_citado: None,
                data_alteracao: data_jud,
                ano_alteracao: ano_jud,
                vigencia_diferida: false,
                linha: d.linha,
                nota: Some(nota_jud),
            };
        }
    }

    // 3. Revogação explícita por nota editorial (ou stub `(Revogado)` + `(Redação dada pela ...)`).
    let operacionais: Vec<&NotaEditorial> = notas
        .iter()
        .filter(|n| {
            matches!(
                n.operacao,
                OperacaoAnotacao::Revogacao
                    | OperacaoAnotacao::Redacao
                    | OperacaoAnotacao::Inclusao
                    | OperacaoAnotacao::PromulgacaoVeto
            )
        })
        .collect();
    let ultima_op = operacionais.last().copied();
    let ultima_eh_revog = ultima_op.is_some_and(|n| {
        n.operacao == OperacaoAnotacao::Revogacao
            && !RE_REVOG_PARCIAL.is_match(&n.texto)
            && nota_revogacao_compativel_nivel(&n.texto, nivel)
            && nota_esta_no_final_ou_stub(&texto_limpo, &n.texto, risco_efetivo)
    });
    let corpo_so_revog = RE_REVOG_STUB.is_match(&sem_rotulo)
        || RE_REVOG_BARE.is_match(&sem_rotulo)
        || (sem_rotulo.is_empty()
            && notas.iter().any(|n| {
                n.operacao == OperacaoAnotacao::Revogacao && !RE_REVOG_PARCIAL.is_match(&n.texto)
            }));

    // Se a revogação foi por MP com vigência encerrada, não marca como NotaRevogacao ativa.
    if !mp_encerrada && (ultima_eh_revog || corpo_so_revog) {
        let nota_rev = if ultima_eh_revog {
            ultima_op
        } else {
            notas
                .iter()
                .rev()
                .find(|n| {
                    n.operacao == OperacaoAnotacao::Revogacao
                        && !RE_REVOG_PARCIAL.is_match(&n.texto)
                        && n.ato.is_some()
                })
                .or_else(|| notas.iter().rev().find(|n| n.ato.is_some()))
                .or_else(|| {
                    notas.iter().rev().find(|n| {
                        n.operacao == OperacaoAnotacao::Revogacao
                            && !RE_REVOG_PARCIAL.is_match(&n.texto)
                    })
                })
        };
        let ato_citado = nota_rev.and_then(|n| n.ato.clone());
        let ato_alterador = ato_citado.as_ref().map(|a| a.bruto.clone());
        let data_alteracao = ato_citado.as_ref().and_then(|a| a.data.clone());
        let ano_alteracao = ato_citado.as_ref().and_then(|a| a.ano);
        return RegistroStatus {
            status: Status::Revogado,
            origem: OrigemStatus::NotaRevogacao,
            ato_alterador,
            ato_citado,
            data_alteracao,
            ano_alteracao,
            vigencia_diferida,
            linha: d.linha,
            nota: nota_rev.map(|n| n.texto.clone()),
        };
    }

    // 4. Texto integralmente riscado (`~~...~~` ou `<del>`/`<s>`/`<revogado>`).
    // Nunca aproveita nota de `Inclusao`/`Redacao` como se fosse data de revogação.
    if eh_riscado {
        let nota_rev = (!mp_encerrada)
            .then(|| {
                notas.iter().rev().find(|n| {
                    n.operacao == OperacaoAnotacao::Revogacao
                        && !RE_REVOG_PARCIAL.is_match(&n.texto)
                        && n.ato.is_some()
                })
            })
            .flatten();
        let ato_citado = nota_rev.and_then(|n| n.ato.clone());
        let ato_alterador = ato_citado.as_ref().map(|a| a.bruto.clone());
        let data_alteracao = ato_citado.as_ref().and_then(|a| a.data.clone());
        let ano_alteracao = ato_citado.as_ref().and_then(|a| a.ano);
        return RegistroStatus {
            status: Status::Revogado,
            origem: OrigemStatus::TextoRiscado,
            ato_alterador,
            ato_citado,
            data_alteracao,
            ano_alteracao,
            vigencia_diferida,
            linha: d.linha,
            nota: nota_rev.map(|n| n.texto.clone()),
        };
    }

    // 5. Dispositivo vigente (inclusive nova redação, inclusão, restabelecimento ou promulgação de parte vetada).
    let nota_vig = notas
        .iter()
        .rev()
        .find(|n| n.ato.is_some() || RE_RESTABELECIDO.is_match(&n.texto));
    let ato_citado = nota_vig.and_then(|n| n.ato.clone());
    let ato_alterador = ato_citado.as_ref().map(|a| a.bruto.clone());
    let data_alteracao = ato_citado.as_ref().and_then(|a| a.data.clone());
    let ano_alteracao = ato_citado.as_ref().and_then(|a| a.ano);
    RegistroStatus {
        status: Status::Vigente,
        origem: OrigemStatus::TextoVigente,
        ato_alterador,
        ato_citado,
        data_alteracao,
        ano_alteracao,
        vigencia_diferida,
        linha: d.linha,
        nota: nota_vig.map(|n| n.texto.clone()),
    }
}

/// Prioridade para combinar múltiplas ocorrências do mesmo `(seg, caminho)` no texto compilado.
///
/// Qualquer ocorrência `Vigente` prevalece (reestabelecimento, nova redação após texto riscado,
/// promulgação de parte vetada ou MP com vigência encerrada). Sem ocorrência vigente, prefere
/// decisão judicial/veto ou nota explícita de revogação com ato identificado sobre mero texto riscado.
const fn prioridade_registro(r: &RegistroStatus) -> u8 {
    match (r.status, r.origem) {
        (Status::Vigente, _) => 5,
        (Status::Inconstitucional, _) => 4,
        (Status::Vetado, _) => 3,
        (Status::Revogado, OrigemStatus::NotaRevogacao) if r.ato_citado.is_some() => 2,
        (Status::Revogado, OrigemStatus::NotaRevogacao) => 1,
        (Status::Revogado, _) => 0,
    }
}

static RE_REVOG_CABECALHO: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(concat!(
        r"(?i)^[\s(\[]*(?:norma\s+|lei\s+|decreto\s+|medida\s+provis[óo]ria\s+)?revogad[oa]\s+pel[ao]\s+",
        r"(Lei\s+Complementar|Lcp|Lei|Emenda\s+Constitucional|Medida\s+Provis[óo]ria|Decreto-Lei|Decreto)",
        r"\s*n?[º°o.]?\s*([\d.]+(?:-\d+)?)(?:\s*,\s*de\s*([^\),;\]]+))?"
    ))
});

fn extrair_revogacao_cabecalho(norma: &Norma) -> Option<(AtoCitado, String, bool)> {
    let primeira_linha_disp = norma
        .dispositivos
        .first()
        .map_or(norma.corpo.len() + 1, |d| d.linha);
    for s in norma
        .corpo
        .iter()
        .take(primeira_linha_disp.saturating_sub(1))
    {
        let t = s.trim();
        if t.is_empty() {
            continue;
        }
        if let Some(c) = RE_REVOG_CABECALHO.captures(t) {
            let tipo_raw = if c[1].eq_ignore_ascii_case("lcp") {
                "lei complementar"
            } else {
                &c[1]
            };
            let numero = c[2].replace('.', "");
            let bruto_m = c
                .get(0)
                .map_or_else(|| t.to_string(), |m| m.as_str().to_string());
            let ano = c.get(3).and_then(|m| {
                m.as_str()
                    .split(|ch: char| !ch.is_ascii_digit())
                    .rfind(|x| x.len() == 4)
                    .and_then(|x| x.parse::<u32>().ok())
            });
            let mut ato = AtoCitado {
                tipo: crate::remissoes::tipo_slug(tipo_raw),
                numero,
                ano,
                data: None,
                bruto: bruto_m,
            };
            completar_data_ato(&mut ato, t);
            let diferida = tem_vigencia_diferida(t, &[]);
            return Some((ato, t.to_string(), diferida));
        }
    }
    None
}

/// Extrai o status de todos os dispositivos de uma norma (por segmento).
pub fn extrair(texto: &str, norma: &Norma) -> Vec<HashMap<String, RegistroStatus>> {
    let texto_sem_crlf = texto.replace("\r\n", "\n");
    let raw: Vec<&str> = texto_sem_crlf.lines().collect();
    let num_segs = norma.caminhos.len().max(1);
    let mut por_seg: Vec<HashMap<String, RegistroStatus>> =
        (0..num_segs).map(|_| HashMap::new()).collect();

    for (idx, d) in norma.dispositivos.iter().enumerate() {
        let linha_raw = norma
            .linhas_fonte
            .get(d.linha.saturating_sub(1))
            .copied()
            .unwrap_or(d.linha);
        let bruto = if norma.linhas_fonte.is_empty() {
            raw.get(linha_raw.saturating_sub(1))
                .copied()
                .unwrap_or_else(|| {
                    norma
                        .corpo
                        .get(d.linha.saturating_sub(1))
                        .map_or("", String::as_str)
                })
        } else {
            // Quando blocos HTML densos foram partidos em múltiplas linhas lógicas,
            // usa a linha já partida de `norma.corpo`.
            norma
                .corpo
                .get(d.linha.saturating_sub(1))
                .map_or("", String::as_str)
        };
        let prox_disp_linha = norma
            .dispositivos
            .get(idx + 1)
            .map_or(norma.corpo.len() + 1, |p| p.linha)
            .min(d.linha + 4);
        let extras: Vec<&str> = (d.linha + 1..prox_disp_linha)
            .filter(|i| !norma.linhas_citadas.contains(i))
            .filter_map(|i| norma.corpo.get(i.saturating_sub(1)).map(String::as_str))
            .filter(|s| !s.trim().is_empty())
            .collect();
        let risco = if norma.linhas_riscadas.contains(&d.linha) {
            Risco::Riscado
        } else {
            Risco::Normal
        };
        let reg = classificar_ocorrencia(d, bruto, risco, &extras);
        let mapa = &mut por_seg[d.seg];
        match mapa.get_mut(&d.caminho) {
            None => {
                mapa.insert(d.caminho.clone(), reg);
            }
            Some(atual) => {
                let p_novo = prioridade_registro(&reg);
                let p_atual = prioridade_registro(atual);
                if p_novo >= p_atual {
                    *atual = reg;
                }
            }
        }
    }

    // Norma integralmente revogada: se nenhum dispositivo do corpo principal está `Vigente`
    // e há nota explícita de revogação no cabeçalho antes do art. 1º (ex.: CPC/1973),
    // propaga o ato revogador aos dispositivos riscados sem nota própria.
    if let Some(corpo) = por_seg.first_mut() {
        if !corpo.is_empty() && !corpo.values().any(|r| r.status == Status::Vigente) {
            if let Some((ato, nota_cab, diferida)) = extrair_revogacao_cabecalho(norma) {
                for reg in corpo.values_mut() {
                    if reg.status == Status::Revogado
                        && reg.origem == OrigemStatus::TextoRiscado
                        && reg.ato_citado.is_none()
                    {
                        reg.origem = OrigemStatus::NotaRevogacao;
                        reg.ato_alterador = Some(ato.bruto.clone());
                        reg.data_alteracao.clone_from(&ato.data);
                        reg.ano_alteracao = ato.ano;
                        reg.ato_citado = Some(ato.clone());
                        reg.vigencia_diferida |= diferida;
                        reg.nota = Some(nota_cab.clone());
                    }
                }
            }
        }
    }

    por_seg
}

/// Versão compacta de [`extrair`] que mantém apenas dispositivos não vigentes
/// (`Revogado`, `Vetado`, `Inconstitucional`) para reduzir uso de memória na varredura completa.
pub fn extrair_nao_vigentes(texto: &str, norma: &Norma) -> Vec<HashMap<String, RegistroStatus>> {
    let mut por_seg = extrair(texto, norma);
    for mapa in &mut por_seg {
        mapa.retain(|_, r| r.status != Status::Vigente);
        mapa.shrink_to_fit();
    }
    por_seg
}

fn segmento_da_linha(norma: &Norma, linha: usize) -> usize {
    norma
        .dispositivos
        .iter()
        .rev()
        .find(|d| d.linha <= linha)
        .map_or(0, |d| d.seg)
}

fn em_fonte_consolidacao_parentetica(linha: &str, pos: usize, fim: usize) -> bool {
    let Some(ab) = linha[..pos].rfind('(') else {
        return false;
    };
    if linha[ab..pos].contains(')') {
        return false;
    }
    let Some(fe_rel) = linha[fim..].find(')') else {
        return false;
    };
    let fe = fim + fe_rel + 1;
    let resto = linha[fe..].trim_matches(|c: char| c.is_whitespace() || matches!(c, '.' | ';'));
    resto.is_empty() && RE_FONTE_PARENTETICA.is_match(&linha[ab..fe])
}

fn trecho_em_nota_editorial(linha: &str, trecho: &str) -> bool {
    let trimmed = linha.trim_start();
    if trimmed.starts_with('(') && trimmed.ends_with(')') {
        return true;
    }
    let mut inicio_busca = 0;
    let mut encontrou = false;
    while let Some(rel) = linha[inicio_busca..].find(trecho) {
        encontrou = true;
        let pos = inicio_busca + rel;
        let fim = pos + trecho.len();
        if !anotacoes::em_nota_editorial(linha, pos, fim)
            && !em_fonte_consolidacao_parentetica(linha, pos, fim)
        {
            return false;
        }
        inicio_busca = fim;
    }
    encontrou
}

fn contexto_linha_suprimido(norma: &Norma, linha: usize, origem: Option<&str>) -> bool {
    let s = norma
        .corpo
        .get(linha.saturating_sub(1))
        .map_or("", String::as_str);
    let (texto_sem_notas, _, _, _) = anotacoes::separar_linha(s);
    if RE_COMANDO_ALTERACAO.is_match(&texto_sem_notas)
        || RE_HISTORICO_EXTRA.is_match(&texto_sem_notas)
    {
        return true;
    }
    if origem.is_none() && RE_EMENTA_ALTERADORA.is_match(&texto_sem_notas) {
        return true;
    }
    // Se a linha é item/alínea/inciso subordinado, confere se o caput/enunciado imediato
    // do mesmo artigo é um comando de alteração ou contexto histórico.
    let mut lidas = 0usize;
    for j in (1..linha).rev() {
        let ant = norma
            .corpo
            .get(j.saturating_sub(1))
            .map_or("", String::as_str)
            .trim();
        if ant.is_empty() {
            continue;
        }
        lidas += 1;
        let (ant_sem_notas, _, _, _) = anotacoes::separar_linha(ant);
        if RE_COMANDO_ALTERACAO.is_match(&ant_sem_notas) && ant_sem_notas.ends_with(':') {
            return true;
        }
        let low = ant.to_lowercase();
        if low.starts_with("art.") || low.starts_with("artigo") || lidas >= 6 {
            break;
        }
    }
    false
}

fn extrair_redacao_citante(bruto: &str) -> Option<RedacaoCitante> {
    let (_, mut notas, _, _) = anotacoes::separar_linha(bruto);
    for nota in &mut notas {
        let texto_n = nota.texto.clone();
        if let Some(ref mut ato) = nota.ato {
            completar_data_ato(ato, &texto_n);
        }
    }
    let nota = notas.into_iter().rev().find(|n| {
        matches!(
            n.operacao,
            OperacaoAnotacao::Redacao | OperacaoAnotacao::Inclusao
        ) && n.ato.is_some()
    })?;
    let ato = nota.ato?;
    Some(RedacaoCitante {
        ato_alterador: ato.bruto.clone(),
        data: ato.data.clone(),
        ano: ato.ano,
        ato_citado: Some(ato),
    })
}

/// Analisa as remissões de uma norma enquanto o texto ainda está em memória,
/// identificando supressões de contexto e datas de redação posterior.
pub fn analisar_contexto_remissoes(
    texto: &str,
    norma: &Norma,
    rems: &[Remissao],
    nao_vigentes: &[HashMap<String, RegistroStatus>],
) -> ContextoRemissoes {
    if rems.is_empty() {
        return ContextoRemissoes::default();
    }
    let texto_sem_crlf = texto.replace("\r\n", "\n");
    let raw: Vec<&str> = texto_sem_crlf.lines().collect();
    let mut ctx = ContextoRemissoes::default();
    let mut linha_suprimida_cache: HashMap<usize, bool> = HashMap::new();

    for (idx, r) in rems.iter().enumerate() {
        if r.riscada || r.redacao_anterior || r.transicao_historica || r.em_revogacao || r.faixa {
            ctx.suprimidas.insert(idx);
            continue;
        }
        let linha_s = norma
            .corpo
            .get(r.linha.saturating_sub(1))
            .map_or("", String::as_str);
        if trecho_em_nota_editorial(linha_s, &r.trecho) {
            ctx.suprimidas.insert(idx);
            continue;
        }
        // Se o próprio dispositivo citante está revogado ou vetado no texto compilado, suprime.
        if let Some(orig) = r.origem.as_deref() {
            let seg = segmento_da_linha(norma, r.linha);
            if nao_vigentes
                .get(seg)
                .and_then(|m| m.get(orig))
                .is_some_and(|st| matches!(st.status, Status::Revogado | Status::Vetado))
            {
                ctx.suprimidas.insert(idx);
                continue;
            }
        }
        let sup_linha = *linha_suprimida_cache
            .entry(r.linha)
            .or_insert_with(|| contexto_linha_suprimido(norma, r.linha, r.origem.as_deref()));
        if sup_linha {
            ctx.suprimidas.insert(idx);
            continue;
        }
        let linha_raw = norma
            .linhas_fonte
            .get(r.linha.saturating_sub(1))
            .copied()
            .unwrap_or(r.linha);
        let bruto = raw
            .get(linha_raw.saturating_sub(1))
            .copied()
            .unwrap_or(linha_s);
        if r.redacao_posterior || bruto.contains('(') {
            if let Some(red) = extrair_redacao_citante(bruto) {
                ctx.redacoes.insert(idx, red);
            }
        }
    }
    ctx.suprimidas.shrink_to_fit();
    ctx.redacoes.shrink_to_fit();
    ctx
}

/// Indica se o ato revogador registrado é uma MP que comprovadamente caducou ou foi rejeitada.
pub fn mp_revogacao_caducada(reg: &RegistroStatus) -> bool {
    let Some(ato) = reg.ato_citado.as_ref() else {
        return false;
    };
    if ato.tipo != "medida-provisoria" {
        return false;
    }
    let nota_s = reg.nota.as_deref().unwrap_or("");
    let lower = nota_s.to_lowercase();
    let trecho_rev = lower
        .rfind("revogad")
        .map_or(lower.as_str(), |pos| &lower[pos..]);
    if RE_CONVERTIDA_LEI.is_match(trecho_rev) {
        return false;
    }
    ato.ano
        .and_then(|ano| consultar_mp(&ato.numero, ano))
        .is_some_and(|mp| matches!(mp.desfecho.tipo.as_str(), "caducada" | "rejeitada"))
}

fn consultar_mp(numero: &str, ano: u32) -> Option<&'static LinhaMp> {
    MPS.iter().find(|m| m.numero == numero && m.ano == ano)
}

fn data_explicita_em_vigor_na_nota(nota: &str) -> Option<(i64, String)> {
    let lower = nota.to_lowercase();
    let trecho = lower
        .rfind("revogad")
        .map_or(lower.as_str(), |pos| &lower[pos..]);
    if let Some(c) = RE_EM_VIGOR_DATA.captures(trecho) {
        if let Some((dia, _)) = vigencia::data_numerica(&c[1]) {
            return Some((dia, "em-vigor-literal-na-nota".into()));
        }
    }
    let (publi, efeitos) = vigencia::datas_na_nota(trecho, None);
    if let Some(ef) = efeitos {
        if ef.precisao == PrecisaoData::Exata {
            if let Some(dia) = ef.dia {
                return Some((dia, ef.origem));
            }
        }
    }
    if let Some(p) = publi {
        if let Some(pos) = trecho.find("em vigor") {
            let (calc, _) = vigencia::calcular_inicio(&p, &trecho[pos..], None);
            if calc.precisao == PrecisaoData::Exata {
                if let Some(dia) = calc.dia {
                    return Some((dia, "dou-vacatio-na-nota".into()));
                }
            }
        }
    }
    None
}

fn ler_regra_vigencia_cached(
    ato: AtoFederal<'_>,
    cache: &Mutex<HashMap<String, Option<RegraVigencia>>>,
) -> Option<RegraVigencia> {
    let cached = cache
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner)
        .get(ato.id)
        .cloned();
    if let Some(hit) = cached {
        return hit;
    }
    let texto = std::fs::read_to_string(Path::new(ato.path)).ok();
    let regra = texto.map(|t| {
        let mut meta = HashMap::new();
        if !ato.data.is_empty() {
            meta.insert("norma_data".to_string(), ato.data.to_string());
        }
        vigencia::vigencia_padrao(&t, &meta, Some(ato.id))
    });
    cache
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner)
        .insert(ato.id.to_string(), regra.clone());
    regra
}

fn efetivar_regra(
    regra: &RegraVigencia,
    nota_texto: Option<&str>,
) -> (Option<i64>, PrecisaoData, String) {
    let mut ajustada = regra.clone();
    if let Some(nota) = nota_texto {
        let (publi, _) = vigencia::datas_na_nota(nota, ajustada.inicio.dia);
        if let Some(p) = publi {
            if ajustada.publicacao.precisao != PrecisaoData::Exata {
                ajustada = vigencia::recalcular_com_publicacao(&ajustada, p);
            }
        }
    }
    let ini = &ajustada.inicio;
    let mut dia = ini.dia;
    let mut precisao = ini.precisao.clone();
    let mut origem = ini.origem.clone();
    // Sanidade: se `vigencia_padrao` leu uma data anterior à própria publicação/sanção do ato
    // revogador (por exemplo, data de norma citada na cláusula de revogação), descarta.
    if let (Some(d), Some(pub_d)) = (dia, ajustada.publicacao.dia) {
        if d < pub_d {
            dia = Some(pub_d);
            precisao = PrecisaoData::Estimada;
            origem = "publicacao-saneada".into();
        }
    }
    if let Some(ef) = &ajustada.efeitos {
        match ef.dia {
            Some(ed) => {
                if dia.is_none_or(|id| ed > id) {
                    dia = Some(ed);
                    precisao = ef.precisao.clone();
                    origem.clone_from(&ef.origem);
                }
            }
            None => {
                // Produção de efeitos condicional não computável impede promoção a exata.
                if precisao == PrecisaoData::Exata {
                    precisao = PrecisaoData::Estimada;
                }
            }
        }
    }
    (dia, precisao, origem)
}

/// Resolve a data de vigência de uma revogação registrada em [`RegistroStatus`].
#[expect(
    clippy::too_many_lines,
    reason = "resolve em sequência a nota editorial, conversão/caducidade de MP e vigência do ato no acervo"
)]
pub fn resolver_vigencia_revogacao<'a, F>(
    reg: &RegistroStatus,
    buscar_ato: &F,
    cache: &Mutex<HashMap<String, Option<RegraVigencia>>>,
) -> VigenciaRevogacao
where
    F: Fn(&str, &str, Option<u32>) -> Option<AtoFederal<'a>>,
{
    let mut mp_nao_convertida = false;
    let mut mp_caducada = false;
    let mut ato_alvo = reg.ato_citado.clone();

    if let Some(ato) = ato_alvo.clone() {
        if ato.tipo == "medida-provisoria" {
            let nota_s = reg.nota.as_deref().unwrap_or("");
            let lower = nota_s.to_lowercase();
            let trecho_rev = lower
                .rfind("revogad")
                .map_or(lower.as_str(), |pos| &lower[pos..]);
            if let Some(conv) = RE_CONVERTIDA_LEI.captures(trecho_rev) {
                let num_lei = conv[1].replace('.', "");
                let ano_lei = conv.get(2).and_then(|m| {
                    m.as_str()
                        .split(|c: char| !c.is_ascii_digit())
                        .rfind(|x| x.len() == 4)
                        .and_then(|x| x.parse::<u32>().ok())
                });
                ato_alvo = Some(AtoCitado {
                    tipo: "lei".into(),
                    numero: num_lei,
                    ano: ano_lei,
                    data: conv
                        .get(2)
                        .and_then(|m| vigencia::data_numerica(m.as_str()))
                        .map(|(d, _)| nucleo::iso(d)),
                    bruto: conv
                        .get(0)
                        .map_or_else(|| ato.bruto.clone(), |m| m.as_str().to_string()),
                });
            } else if let Some(ano) = ato.ano {
                if let Some(mp) = consultar_mp(&ato.numero, ano) {
                    match mp.desfecho.tipo.as_str() {
                        "caducada" | "rejeitada" => {
                            mp_caducada = true;
                        }
                        "convertida" => {
                            if let Some(lei_num) = mp.desfecho.lei_numero.as_deref() {
                                let lei_ano = mp
                                    .desfecho
                                    .lei_data
                                    .as_deref()
                                    .and_then(|d| d.get(..4))
                                    .and_then(|y| y.parse().ok());
                                ato_alvo = Some(AtoCitado {
                                    tipo: "lei".into(),
                                    numero: lei_num.replace('.', ""),
                                    ano: lei_ano,
                                    data: mp.desfecho.lei_data.clone(),
                                    bruto: ato.bruto.clone(),
                                });
                            }
                        }
                        _ => {
                            mp_nao_convertida = true;
                        }
                    }
                } else {
                    // MPs anteriores à EC 32/2001 (11/09/2001) permanecem em vigor por força do art. 2º da EC 32.
                    let pre_ec32 = ato.data.as_deref().is_some_and(|d| d <= "2001-09-11")
                        || ato.numero.contains('-') && ano <= 2001;
                    if !pre_ec32 {
                        mp_nao_convertida = true;
                    }
                }
            } else {
                mp_nao_convertida = true;
            }
        }
    }

    // 1. Data de entrada em vigor explícita e exata na própria nota editorial.
    if let Some(nota) = reg.nota.as_deref() {
        if let Some((dia, orig)) = data_explicita_em_vigor_na_nota(nota) {
            let ato_norma_id = ato_alvo
                .as_ref()
                .and_then(|a| buscar_ato(&a.tipo, &a.numero, a.ano))
                .map(|f| f.id.to_string());
            let data = nucleo::iso(dia);
            let ano = data.get(..4).and_then(|y| y.parse().ok());
            return VigenciaRevogacao {
                dia: Some(dia),
                data: Some(data),
                ano,
                precisao: PrecisaoData::Exata,
                origem: orig,
                ato_rotulo: reg.ato_alterador.clone(),
                ato_norma_id,
                diferida_resolvida: true,
                mp_nao_convertida,
                mp_caducada,
            };
        }
    }

    // 2. Resolução do ato revogador no índice federal do acervo via `vigencia_padrao`.
    if let Some(ato) = ato_alvo.as_ref() {
        if let Some(federal) = buscar_ato(&ato.tipo, &ato.numero, ato.ano) {
            if let Some(regra) = ler_regra_vigencia_cached(federal, cache) {
                let (dia, precisao, origem) = efetivar_regra(&regra, reg.nota.as_deref());
                let data = dia.map(nucleo::iso);
                let ano = data
                    .as_deref()
                    .and_then(|x| x.get(..4))
                    .and_then(|y| y.parse().ok())
                    .or(ato.ano);
                return VigenciaRevogacao {
                    dia,
                    data,
                    ano,
                    precisao,
                    origem,
                    ato_rotulo: reg
                        .ato_alterador
                        .clone()
                        .or_else(|| Some(ato.bruto.clone())),
                    ato_norma_id: Some(federal.id.to_string()),
                    diferida_resolvida: false,
                    mp_nao_convertida,
                    mp_caducada,
                };
            }
        }
    }

    // 3. Fallback: data literal ou ano extraído da nota editorial.
    if let Some(data_s) = reg.data_alteracao.as_deref() {
        if let Some(dia) = vigencia::parse_iso(data_s) {
            let ano = data_s.get(..4).and_then(|y| y.parse().ok());
            return VigenciaRevogacao {
                dia: Some(dia),
                data: Some(data_s.to_string()),
                ano,
                precisao: PrecisaoData::Estimada,
                origem: "data-literal-nota-sem-ato".into(),
                ato_rotulo: reg.ato_alterador.clone(),
                ato_norma_id: None,
                diferida_resolvida: false,
                mp_nao_convertida,
                mp_caducada,
            };
        }
    }

    if let Some(ano) = reg.ano_alteracao {
        let dj = DataJuridica::ano(i64::from(ano), "ano-nota", reg.ato_alterador.clone(), None);
        return VigenciaRevogacao {
            dia: dj.dia,
            data: dj.data,
            ano: Some(ano),
            precisao: PrecisaoData::Ano,
            origem: "ano-nota".into(),
            ato_rotulo: reg.ato_alterador.clone(),
            ato_norma_id: None,
            diferida_resolvida: false,
            mp_nao_convertida,
            mp_caducada,
        };
    }

    VigenciaRevogacao {
        dia: None,
        data: None,
        ano: None,
        precisao: PrecisaoData::Desconhecido,
        origem: "desconhecido".into(),
        ato_rotulo: reg.ato_alterador.clone(),
        ato_norma_id: None,
        diferida_resolvida: false,
        mp_nao_convertida,
        mp_caducada,
    }
}

fn buscar_status_alvo<'a>(
    alvo_nao_vigentes: &'a HashMap<String, RegistroStatus>,
    caminhos_alvo: &HashSet<String>,
    alvo: &str,
) -> Option<(&'a RegistroStatus, Option<String>)> {
    if let Some(reg) = alvo_nao_vigentes.get(alvo) {
        if reg.status == Status::Revogado {
            // Se o próprio dispositivo só está riscado sem nota, tenta herdar nota explícita de ancestral revogado.
            if !reg.revogacao_explicita() {
                for (fim, _) in alvo.rmatch_indices('/') {
                    let anc = &alvo[..fim];
                    if let Some(anc_reg) = alvo_nao_vigentes.get(anc) {
                        if anc_reg.status == Status::Revogado && anc_reg.revogacao_explicita() {
                            return Some((anc_reg, Some(anc.to_string())));
                        }
                    }
                }
            }
            return Some((reg, None));
        }
        return None;
    }
    // Se o dispositivo-alvo existe vivo no texto compilado, não está revogado.
    if caminhos_alvo.contains(alvo) {
        return None;
    }
    // Se o subdispositivo sumiu da compilação porque o artigo/parágrafo pai foi revogado,
    // sinaliza por ancestral revogado explicitamente.
    for (fim, _) in alvo.rmatch_indices('/') {
        let anc = &alvo[..fim];
        if let Some(anc_reg) = alvo_nao_vigentes.get(anc) {
            if anc_reg.status == Status::Revogado && anc_reg.revogacao_explicita() {
                return Some((anc_reg, Some(anc.to_string())));
            }
        }
    }
    None
}

fn data_citante<'a, F>(
    citante: &ContextoCitante<'_>,
    r: &Remissao,
    buscar_ato: &F,
) -> Option<(i64, &'static str, bool)>
where
    F: Fn(&str, &str, Option<u32>) -> Option<AtoFederal<'a>>,
{
    if let Some(red) = citante.contexto.redacoes.get(&citante.idx_remissao) {
        if let Some(data_s) = red.data.as_deref() {
            if let Some(z) = vigencia::parse_iso(data_s) {
                return Some((z, "redacao-nota", true));
            }
        }
        if let Some(ato) = red.ato_citado.as_ref() {
            if let Some(f) = buscar_ato(&ato.tipo, &ato.numero, ato.ano) {
                if let Some(z) = vigencia::parse_iso(f.data) {
                    return Some((z, "redacao-ato-acervo", true));
                }
            }
        }
        if let Some(ano) = red.ano {
            return Some((nucleo::dias(i64::from(ano), 1, 1), "redacao-ano", false));
        }
        if r.redacao_posterior {
            return None;
        }
    } else if r.redacao_posterior {
        return None;
    }
    let z = vigencia::parse_iso(citante.data_norma)?;
    Some((z, "data-norma", true))
}

/// Verifica se uma revogação explícita com cláusula de vigência diferida já tem data
/// de início resolvida na nota e anterior a `data_corte_iso` (usado em `interna-revogada`).
pub fn revogacao_interna_efetiva(reg: &RegistroStatus, data_corte_iso: &str) -> bool {
    if reg.status != Status::Revogado || !reg.revogacao_explicita() || mp_revogacao_caducada(reg) {
        return false;
    }
    if !reg.vigencia_diferida {
        return true;
    }
    let Some(corte) = vigencia::parse_iso(data_corte_iso) else {
        return false;
    };
    reg.nota
        .as_deref()
        .and_then(data_explicita_em_vigor_na_nota)
        .is_some_and(|(dia, _)| dia <= corte)
}

/// Avalia se uma remissão para um dispositivo marcado como `Revogado` constitui
/// `remissao-nao-vigente` na data da redação citante.
pub fn avaliar_remissao_revogada<'a, F>(
    citante: &ContextoCitante<'_>,
    r: &Remissao,
    alvo_nao_vigentes: &HashMap<String, RegistroStatus>,
    caminhos_alvo: &HashSet<String>,
    buscar_ato: &F,
    cache_vigencia: &Mutex<HashMap<String, Option<RegraVigencia>>>,
) -> Option<AchadoRevogado>
where
    F: Fn(&str, &str, Option<u32>) -> Option<AtoFederal<'a>>,
{
    if citante.contexto.suprimidas.contains(&citante.idx_remissao) {
        return None;
    }
    let (reg, por_ancestral) = buscar_status_alvo(alvo_nao_vigentes, caminhos_alvo, &r.alvo)?;
    let (z_cit, origem_data_ref, data_cit_exata) = data_citante(citante, r, buscar_ato)?;
    let vig = resolver_vigencia_revogacao(reg, buscar_ato, cache_vigencia);
    if vig.mp_caducada {
        return None;
    }
    let z_rev = vig.dia?;

    // Para precisão apenas de ano, exige ano estritamente anterior ao da norma citante.
    let ano_cit = nucleo::iso(z_cit)
        .get(..4)
        .and_then(|y| y.parse::<u32>().ok());
    let anterior = match vig.precisao {
        PrecisaoData::Ano => vig
            .ano
            .zip(ano_cit)
            .is_some_and(|(a_rev, a_cit)| a_rev < a_cit),
        PrecisaoData::Desconhecido => false,
        PrecisaoData::Exata | PrecisaoData::Estimada => z_rev < z_cit,
    };
    if !anterior {
        return None;
    }

    let vigencia_exata_por_nota = reg.revogacao_explicita()
        && vig.precisao == PrecisaoData::Exata
        && !vig.origem.contains("fallback")
        && (!reg.vigencia_diferida || vig.diferida_resolvida)
        && !vig.mp_nao_convertida
        && data_cit_exata;

    // Critério estrito para `alta`:
    // - norma citante federal;
    // - alvo direto (ou filho riscado cujo ancestral tem nota explícita — quando o filho
    //   nem consta nos caminhos do alvo, mantém em média para evitar confundir com erro de numeração);
    // - nota explícita de revogação + vigência exata estritamente anterior à data citante.
    let filho_ausente = por_ancestral.is_some() && !caminhos_alvo.contains(&r.alvo);
    let confianca = if citante.esfera == "federal" && vigencia_exata_por_nota && !filho_ausente {
        "alta"
    } else if citante.esfera == "federal"
        && reg.revogacao_explicita()
        && !reg.vigencia_diferida
        && !vig.mp_nao_convertida
        && data_cit_exata
        && z_rev + 365 < z_cit
    {
        "media"
    } else {
        "baixa"
    };

    Some(AchadoRevogado {
        confianca,
        z_referencia: z_cit,
        origem_data_referencia: origem_data_ref,
        ato_alterador: vig.ato_rotulo,
        ato_norma_id: vig.ato_norma_id,
        data_alteracao: vig.data,
        origem_data_revogacao: vig.origem,
        vigencia_exata_por_nota,
        por_ancestral,
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::estrutura::parse;
    use crate::remissoes;

    fn status_de(texto: &str) -> HashMap<String, RegistroStatus> {
        let n = parse(texto);
        extrair(texto, &n).into_iter().next().unwrap_or_default()
    }

    #[test]
    fn revogacao_simples_com_variantes_oficiais() {
        let texto = concat!(
            "Art. 1º Dispositivo vigente.\n",
            "Art. 2º (Revogado pela Lei nº 9.876, de 26 de novembro de 1999).\n",
            "Art. 3º [(Revogada pela Lei Complementar nº 155, de 2016)](https://www.planalto.gov.br/x.htm)\n",
            "Art. 4º Texto.\n",
            "§ 1º [Revogado pela Lei nº 9.032, de 28.4.95.](https://www.planalto.gov.br/y.htm)\n",
            "§ 2º (Revogado). [(Redação dada pela Lei nº 11.718, de 2008).](https://www.planalto.gov.br/z.htm)\n",
        );
        let mapa = status_de(texto);

        assert_eq!(mapa["art:1"].status, Status::Vigente);

        let a2 = &mapa["art:2"];
        assert_eq!(a2.status, Status::Revogado);
        assert!(a2.revogacao_explicita());
        assert_eq!(a2.data_alteracao.as_deref(), Some("1999-11-26"));
        assert_eq!(a2.ano_alteracao, Some(1999));
        assert!(a2.ato_alterador.as_deref().unwrap().contains("9.876"));

        let a3 = &mapa["art:3"];
        assert_eq!(a3.status, Status::Revogado);
        assert!(a3.revogacao_explicita());
        assert_eq!(a3.ano_alteracao, Some(2016));
        assert_eq!(
            a3.ato_citado
                .as_ref()
                .map(|a| (a.tipo.as_str(), a.numero.as_str())),
            Some(("lei-complementar", "155"))
        );

        let p1 = &mapa["art:4/par:1"];
        assert_eq!(p1.status, Status::Revogado);
        assert!(p1.revogacao_explicita());
        assert_eq!(p1.data_alteracao.as_deref(), Some("1995-04-28"));

        let p2 = &mapa["art:4/par:2"];
        assert_eq!(p2.status, Status::Revogado);
        assert!(p2.revogacao_explicita());
        assert_eq!(p2.ano_alteracao, Some(2008));
        assert_eq!(
            p2.ato_citado.as_ref().map(|a| a.numero.as_str()),
            Some("11718")
        );
    }

    #[test]
    fn reestabelecimento_nova_redacao_e_mp_expirada_ficam_vigentes() {
        let texto = concat!(
            "~~Art. 10. Texto antigo.~~\n",
            "Art. 10. Texto novo em vigor. (Redação dada pela Lei nº 12.345, de 2010)\n",
            "~~Art. 11. Texto revogado antes.~~ (Revogado pela Lei nº 8.000, de 1990)\n",
            "Art. 11. Texto restabelecido. (Restabelecido com nova redação pela Lei nº 9.528, de 1997)\n",
            "~~Art. 12. (VETADO).~~\n",
            "Art. 12. Texto promulgado após derrubada do veto. (Promulgação partes vetadas)\n",
            "Art. 13. Caput vigente.\n",
            "~~Parágrafo único. Texto. [(Revogado pela Medida Provisória nº 1.167, de 2023)](x)~~ [Vigência encerrada](y)\n",
            "Parágrafo único. Texto vigente após caducidade da MP.\n",
        );
        let mapa = status_de(texto);

        assert_eq!(mapa["art:10"].status, Status::Vigente);
        assert_eq!(mapa["art:10"].ano_alteracao, Some(2010));
        assert_eq!(mapa["art:11"].status, Status::Vigente);
        assert_eq!(mapa["art:11"].ano_alteracao, Some(1997));
        assert_eq!(mapa["art:12"].status, Status::Vigente);
        assert_eq!(mapa["art:13/par:unico"].status, Status::Vigente);
    }

    #[test]
    fn veto_e_texto_riscado() {
        let texto = concat!(
            "Art. 1º (VETADO)\n",
            "Art. 2º Caput.\n",
            "§ 1º [(VETADO)](https://x) [(Incluído pela Lei nº 10.170, de 2000).](https://y)\n",
            "~~Art. 3º Dispositivo inteiro riscado sem nota de revogação.~~\n",
            "Art. 4º Texto vigente ~~[(Vide Decreto nº 10.922, de 2021)](x)~~ [(Vide Decreto nº 12.343, de 2024)](y)\n",
            "~~Art. 5º Dispositivo riscado com nota.~~ [(Revogado pela Lei nº 13.874, de 20/9/2019)](z)\n",
        );
        let mapa = status_de(texto);

        assert_eq!(mapa["art:1"].status, Status::Vetado);
        assert_eq!(mapa["art:2/par:1"].status, Status::Vetado);
        assert_eq!(mapa["art:2/par:1"].ano_alteracao, Some(2000));

        assert_eq!(mapa["art:3"].status, Status::Revogado);
        assert_eq!(mapa["art:3"].origem, OrigemStatus::TextoRiscado);
        assert!(!mapa["art:3"].revogacao_explicita());

        assert_eq!(mapa["art:4"].status, Status::Vigente);

        assert_eq!(mapa["art:5"].status, Status::Revogado);
        assert!(mapa["art:5"].revogacao_explicita());
        assert_eq!(mapa["art:5"].data_alteracao.as_deref(), Some("2019-09-20"));
    }

    #[test]
    fn inconstitucionalidade_integral_versus_parcial_e_vide() {
        let texto = concat!(
            "Art. 1º Texto. [(Artigo declarado inconstitucional, em controle concentrado, pelo Supremo Tribunal Federal, pela ADI nº 5.322, publicada no DOU de 12/7/2023)](https://stf)\n",
            "Art. 2º Texto. (Expressão “tempo de espera” declarada inconstitucional, em controle concentrado, pelo STF, pela ADI nº 5.322, publicada no DOU de 12/7/2023)\n",
            "Art. 3º Texto. [(Vide ADPF 357)](https://stf)\n",
            "Art. 4º Texto. (Artigo com execução suspensa pelo Senado Federal, na forma do art. 52, X, da Constituição Federal, pela Resolução nº 28, de 2005)\n",
            "Art. 5º Texto. (Artigo não recepcionado pela Constituição de 1988, conforme ADPF nº 130, publicada no DOU de 6/11/2009)\n",
        );
        let mapa = status_de(texto);

        assert_eq!(mapa["art:1"].status, Status::Inconstitucional);
        assert_eq!(mapa["art:1"].data_alteracao.as_deref(), Some("2023-07-12"));
        assert!(mapa["art:1"]
            .ato_alterador
            .as_deref()
            .unwrap()
            .contains("ADI"));

        assert_eq!(mapa["art:2"].status, Status::Vigente);
        assert_eq!(mapa["art:3"].status, Status::Vigente);

        assert_eq!(mapa["art:4"].status, Status::Inconstitucional);
        assert!(mapa["art:4"]
            .ato_alterador
            .as_deref()
            .unwrap()
            .contains("28"));

        assert_eq!(mapa["art:5"].status, Status::Inconstitucional);
        assert_eq!(mapa["art:5"].data_alteracao.as_deref(), Some("2009-11-06"));
        assert!(mapa["art:5"]
            .ato_alterador
            .as_deref()
            .unwrap()
            .contains("ADPF"));
    }

    #[test]
    fn remissao_historica_revogadora_alteradora_e_em_nota_nao_disparam() {
        let alvo_txt = concat!(
            "Art. 1º Vigente.\n",
            "Art. 6º (Revogado pela Lei nº 9.876, de 26/11/1999, publicada no DOU de 29/11/1999, em vigor na data de sua publicação)\n",
        );
        let alvo_n = parse(alvo_txt);
        let alvo_st = extrair_nao_vigentes(alvo_txt, &alvo_n);

        let citante_txt = concat!(
            "Art. 1º Fica revogado o art. 6º da Lei nº 8.212, de 1991.\n",
            "Art. 2º O art. 6º da Lei nº 8.212, de 1991, passa a vigorar com a seguinte redação:\n",
            "Art. 3º Aplicam-se aos contratos celebrados na vigência da lei o art. 6º da Lei nº 8.212, de 1991.\n",
            "Art. 4º Benefícios concedidos com fundamento no art. 6º da Lei nº 8.212, de 1991 ficam mantidos.\n",
            "Art. 5º Regra geral vigente. (Vide art. 6º da Lei nº 8.212, de 1991)\n",
            "~~Art. 6º Texto riscado que cita o art. 6º da Lei nº 8.212, de 1991.~~\n",
            "Art. 7º Observado o disposto nos arts. 1º a 10 da Lei nº 8.212, de 1991.\n",
        );
        let cit_n = parse(citante_txt);
        let (rems, _, _) = remissoes::extrair(&cit_n);
        let cit_nv = extrair_nao_vigentes(citante_txt, &cit_n);
        let ctx = analisar_contexto_remissoes(citante_txt, &cit_n, &rems, &cit_nv);
        let cache = Mutex::new(HashMap::new());
        let sem_ato = |_: &str, _: &str, _: Option<u32>| None;

        for (idx, r) in rems.iter().enumerate() {
            let cit = ContextoCitante {
                esfera: "federal",
                data_norma: "2020-05-01",
                idx_remissao: idx,
                contexto: &ctx,
            };
            let achado = avaliar_remissao_revogada(
                &cit,
                r,
                &alvo_st[0],
                &alvo_n.caminhos[0],
                &sem_ato,
                &cache,
            );
            assert!(
                achado.is_none(),
                "não deveria disparar em linha {}: {} -> {:?}",
                r.linha,
                r.trecho,
                achado
            );
        }
    }

    #[test]
    fn remissao_real_a_dispositivo_revogado_dispara_com_confianca_adequada() {
        let alvo_txt = concat!(
            "Art. 1º Vigente.\n",
            "Art. 6º (Revogado pela Lei nº 13.146, de 6/7/2015, publicada no DOU de 7/7/2015, em vigor 180 dias após a publicação)\n",
            "Art. 7º (Revogado pela Lei nº 9.876, de 1999)\n",
        );
        let alvo_n = parse(alvo_txt);
        let alvo_st = extrair_nao_vigentes(alvo_txt, &alvo_n);

        let citante_txt = concat!(
            "Art. 1º A contribuição observará o disposto no art. 6º da Lei nº 8.212, de 1991.\n",
            "Art. 2º Aplica-se também o art. 7º da Lei nº 8.212, de 1991.\n",
        );
        let cit_n = parse(citante_txt);
        let (rems, _, _) = remissoes::extrair(&cit_n);
        let cit_nv = extrair_nao_vigentes(citante_txt, &cit_n);
        let ctx = analisar_contexto_remissoes(citante_txt, &cit_n, &rems, &cit_nv);
        let cache = Mutex::new(HashMap::new());
        let sem_ato = |_: &str, _: &str, _: Option<u32>| None;

        // 1. Citante em 2018-01-01 (após 2016-01-03 = DOU 7/7/2015 + 180 dias): deve sair em ALTA!
        let cit_2018 = ContextoCitante {
            esfera: "federal",
            data_norma: "2018-01-01",
            idx_remissao: 0,
            contexto: &ctx,
        };
        let a1 = avaliar_remissao_revogada(
            &cit_2018,
            &rems[0],
            &alvo_st[0],
            &alvo_n.caminhos[0],
            &sem_ato,
            &cache,
        )
        .expect("deve detectar remissão ao art. 6º revogado em 2016");
        assert_eq!(a1.confianca, "alta");
        assert!(a1.vigencia_exata_por_nota);
        assert_eq!(a1.data_alteracao.as_deref(), Some("2016-01-03"));

        // 2. Citante em 2015-10-01 (DURANTE a vacatio de 180 dias da Lei 13.146/2015!): NÃO deve disparar!
        let cit_vacatio = ContextoCitante {
            esfera: "federal",
            data_norma: "2015-10-01",
            idx_remissao: 0,
            contexto: &ctx,
        };
        assert!(
            avaliar_remissao_revogada(
                &cit_vacatio,
                &rems[0],
                &alvo_st[0],
                &alvo_n.caminhos[0],
                &sem_ato,
                &cache,
            )
            .is_none(),
            "durante a vacatio da revogação o dispositivo ainda vigorava"
        );

        // 3. Art. 7º revogado só com ano (1999), sem ato no índice: em 2018 sai em MEDIA (não ALTA).
        let cit_art7 = ContextoCitante {
            esfera: "federal",
            data_norma: "2018-01-01",
            idx_remissao: 1,
            contexto: &ctx,
        };
        let a2 = avaliar_remissao_revogada(
            &cit_art7,
            &rems[1],
            &alvo_st[0],
            &alvo_n.caminhos[0],
            &sem_ato,
            &cache,
        )
        .expect("deve detectar remissão ao art. 7º revogado em 1999");
        assert_eq!(a2.confianca, "media");
        assert!(!a2.vigencia_exata_por_nota);
    }

    #[test]
    fn remissao_interna_em_redacao_posterior_detecta_alvo_ja_revogado() {
        let texto = concat!(
            "Art. 1º (Revogado pela Lei nº 9.032, de 28/4/1995, publicada no DOU de 29/4/1995, em vigor na data de sua publicação)\n",
            "Art. 2º Aplica-se o disposto no art. 1º desta Lei. (Redação dada pela Lei nº 13.846, de 18/6/2019)\n",
            "Art. 3º Texto original de 1991 que cita o art. 1º desta Lei.\n",
        );
        let n = parse(texto);
        let (rems, _, _) = remissoes::extrair(&n);
        let nv = extrair_nao_vigentes(texto, &n);
        let ctx = analisar_contexto_remissoes(texto, &n, &rems, &nv);
        let cache = Mutex::new(HashMap::new());
        let sem_ato = |_: &str, _: &str, _: Option<u32>| None;

        // Art. 2º foi redigido em 2019 citando art. 1º revogado em 1995 -> ALTA!
        let r_art2 = rems
            .iter()
            .enumerate()
            .find(|(_, r)| r.origem.as_deref() == Some("art:2"))
            .unwrap();
        let cit2 = ContextoCitante {
            esfera: "federal",
            data_norma: "1991-07-24",
            idx_remissao: r_art2.0,
            contexto: &ctx,
        };
        let ach =
            avaliar_remissao_revogada(&cit2, r_art2.1, &nv[0], &n.caminhos[0], &sem_ato, &cache)
                .expect("redação de 2019 citando art. 1º revogado em 1995");
        assert_eq!(ach.confianca, "alta");
        assert_eq!(ach.origem_data_referencia, "redacao-nota");

        // Art. 3º é texto original de 1991 citando art. 1º revogado depois (1995) -> NÃO dispara!
        let r_art3 = rems
            .iter()
            .enumerate()
            .find(|(_, r)| r.origem.as_deref() == Some("art:3"))
            .unwrap();
        let cit3 = ContextoCitante {
            esfera: "federal",
            data_norma: "1991-07-24",
            idx_remissao: r_art3.0,
            contexto: &ctx,
        };
        assert!(avaliar_remissao_revogada(
            &cit3,
            r_art3.1,
            &nv[0],
            &n.caminhos[0],
            &sem_ato,
            &cache
        )
        .is_none());
    }

    #[test]
    fn extracao_em_leis_compiladas_reais_do_acervo() {
        let raiz = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
        let lei8212 =
            std::fs::read_to_string(raiz.join("federal/br-federal-lei-1991-07-24-8212.md"))
                .unwrap();
        let n = parse(&lei8212);
        let st = extrair(&lei8212, &n);
        assert_eq!(st[0]["art:1"].status, Status::Vigente);
        assert_eq!(st[0]["art:6"].status, Status::Revogado);
        assert!(st[0]["art:6"].revogacao_explicita());
        assert_eq!(st[0]["art:29"].status, Status::Revogado);
        assert_eq!(st[0]["art:29"].ano_alteracao, Some(1999));

        let cc = std::fs::read_to_string(raiz.join("federal/br-federal-lei-2002-01-10-10406.md"))
            .unwrap();
        let n_cc = parse(&cc);
        let st_cc = extrair(&cc, &n_cc);
        assert_eq!(st_cc[0]["art:3"].status, Status::Vigente);
        assert_eq!(st_cc[0]["art:3/inc:1"].status, Status::Revogado);
        assert!(st_cc[0]["art:3/inc:1"].revogacao_explicita());
        assert_eq!(
            st_cc[0]["art:3/inc:1"].data_alteracao.as_deref(),
            Some("2015-07-06")
        );
    }

    #[test]
    fn revogacao_plural_parcial_e_riscado_com_nota_de_inclusao() {
        let texto = concat!(
            "Art. 1º (Revogados pela Lei nº 4.589, de 11/12/1964)\n",
            "Art. 2º Texto vigente. (Revogado parcialmente na parte em que altera o art. 51-A pela Lei nº 14.301, de 2022)\n",
            "~~Art. 3º Texto incluído e depois riscado sem nota de revogação. (Incluído pela Lei nº 11.727, de 2008)~~\n",
            "Art. 4º (Revogado a partir de 31/12/2011, de acordo com inciso III do art. 13 da Lei nº 12.424, de 16/6/2011)\n",
            "Art. 5º (Parágrafo acrescido pela Medida Provisória nº 870, de 1º/1/2019, convertida na Lei nº 13.844, de 18/6/2019, e revogado pela Medida Provisória nº 1.042, de 14/4/2021, convertida na Lei nº 14.204, de 16/9/2021)\n",
        );
        let mapa = status_de(texto);

        assert_eq!(mapa["art:1"].status, Status::Revogado);
        assert!(mapa["art:1"].revogacao_explicita());
        assert_eq!(mapa["art:1"].data_alteracao.as_deref(), Some("1964-12-11"));

        // Revogação parcial não marca o dispositivo inteiro como revogado.
        assert_eq!(mapa["art:2"].status, Status::Vigente);

        // Texto riscado com nota de inclusão não usa a data de inclusão como data de revogação.
        assert_eq!(mapa["art:3"].status, Status::Revogado);
        assert_eq!(mapa["art:3"].origem, OrigemStatus::TextoRiscado);
        assert_eq!(mapa["art:3"].data_alteracao, None);
        assert_eq!(mapa["art:3"].ano_alteracao, None);

        // Revogado a partir de data literal explícita.
        assert_eq!(mapa["art:4"].status, Status::Revogado);
        assert!(mapa["art:4"].revogacao_explicita());
        let cache = Mutex::new(HashMap::new());
        let sem_ato = |_: &str, _: &str, _: Option<u32>| None;
        let vig4 = resolver_vigencia_revogacao(&mapa["art:4"], &sem_ato, &cache);
        assert_eq!(vig4.precisao, PrecisaoData::Exata);
        assert_eq!(vig4.data.as_deref(), Some("2011-12-31"));

        // Cadeia de MPs: deve usar a conversão da segunda MP (14.204/2021), não da primeira (13.844/2019).
        assert_eq!(mapa["art:5"].status, Status::Revogado);
        let vig5 = resolver_vigencia_revogacao(&mapa["art:5"], &sem_ato, &cache);
        assert_ne!(vig5.data.as_deref(), Some("2019-06-18"));
    }

    #[test]
    fn unicode_notas_compostas_revogacao_futura_e_comando_com_simbolo() {
        // 1. UTF-8 cujo to_lowercase() muda tamanho em bytes (İ) não entra em pânico.
        let nota_unicode = "(İncluído pela Lei nº 1, e revogado pela Medida Provisória nº 905, de 11/11/2019, publicada no DOU de 12/11/2019, em vigor em 1º/1/2020)";
        let _ = data_explicita_em_vigor_na_nota(nota_unicode);

        // 2. Nota composta não confunde DOU/em vigor da redação anterior com data da revogação.
        let nota_composta = "(Redação dada pela Lei nº 1.000, publicada no DOU de 10/1/2000, em vigor na data de sua publicação, e revogado pela Lei nº 2.000, de 2020)";
        assert_eq!(data_explicita_em_vigor_na_nota(nota_composta), None);

        // 3. "Revogado a partir de <data futura>" é tratado como vigência diferida e bloqueado antes do corte.
        let texto = "Art. 1º (Revogado a partir de 1º/1/2028 pela Lei nº 14.999, de 2024)\n";
        let mapa = status_de(texto);
        assert!(mapa["art:1"].vigencia_diferida);
        assert!(!revogacao_interna_efetiva(&mapa["art:1"], "2026-12-10"));
        assert!(revogacao_interna_efetiva(&mapa["art:1"], "2028-01-01"));

        // 4. RE_COMANDO_ALTERACAO casa verbos seguidos de § ou aspas.
        assert!(RE_COMANDO_ALTERACAO.is_match("Suprime § 1º do art. 2º."));
        assert!(RE_COMANDO_ALTERACAO.is_match("Restabelece \"art. 5º\" da Lei."));
    }
}
