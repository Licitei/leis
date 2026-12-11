//! Grafo de vigência por dispositivo, inclusive medidas provisórias.
//!
//! No grafo, caducidade e rejeição encerram as versões originadas na MP no
//! intervalo semiaberto (encerramento em D vale até D inclusive e termina
//! em D + 1). A redação anterior reabre se era a última eficaz antes da MP,
//! preservando substituições posteriores independentes (como a da LC
//! 198/2023 sobre a MP 1.167/2023). Em conversão, a lei conversora sustenta
//! a redação a partir de sua vigência.

use crate::anotacoes::{mapa_linhas, LinhaAnotada, OperacaoAnotacao};
use crate::estrutura;
use crate::instrucoes;
use crate::nucleo;
use crate::remissoes::tipo_slug;
use crate::vigencia::{self, vigencia_padrao, DataJuridica, PrecisaoData, RegraVigencia};
use regex::Regex;
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, HashMap, HashSet};
use std::fs;
use std::io::{BufRead, BufReader, Write};
use std::path::{Path, PathBuf};
use std::sync::LazyLock;

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum EstadoDispositivo {
    Vigente,
    Revogado,
    Vetado,
    CaducadoMp,
    Renumerado,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum FonteEvidencia {
    TextoOriginal,
    AnotacaoPlanalto,
    AnotacaoCamara,
    InstrucaoAlteracao,
}

#[derive(Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum Confianca {
    Alta,
    Media,
    Baixa,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct RefAto {
    pub norma_id: String,
    pub rotulo: String,
    pub dispositivo: Option<String>,
    pub tipo_ato: String,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct VersaoDispositivo {
    pub versao_id: String,
    pub norma_id: String,
    pub dispositivo_id: String,
    pub caminho: String,
    pub estado: EstadoDispositivo,
    pub redacao: Option<String>,
    pub redacao_hash: Option<String>,
    pub vigencia_inicio: DataJuridica,
    pub vigencia_fim: Option<DataJuridica>,
    pub efeitos_inicio: Option<DataJuridica>,
    pub ato_origem: RefAto,
    pub ato_termino: Option<RefAto>,
    pub renumerado_de: Option<String>,
    pub fonte: FonteEvidencia,
    pub edicao_origem: String,
    pub confianca: Confianca,
    pub linha_fonte: usize,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct DivergenciaGrafo {
    pub tipo: String,
    pub norma_id: String,
    pub dispositivo_id: String,
    pub ato: String,
    pub detalhe: String,
    pub redacao_escolhida: String,
    pub redacao_divergente: String,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct FonteGrafo {
    pub path: String,
    pub len: u64,
    pub mtime: u64,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Grafo {
    pub versoes: Vec<VersaoDispositivo>,
    pub divergencias: Vec<DivergenciaGrafo>,
    pub fontes: Vec<FonteGrafo>,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct ConsultaTexto {
    pub norma_id: String,
    pub dispositivo_id: String,
    pub data_consulta: String,
    pub estado: String,
    pub redacao: Option<String>,
    pub ato_origem: Option<RefAto>,
    pub vigencia_inicio: Option<DataJuridica>,
    pub vigencia_fim: Option<DataJuridica>,
    pub efeitos_inicio: Option<DataJuridica>,
    pub fonte: Option<FonteEvidencia>,
    pub confianca: Option<Confianca>,
    pub proveniencia: Option<String>,
    pub alertas: Vec<String>,
    pub produz_efeitos: Option<bool>,
    pub vigencia_certificada: bool,
}

pub fn normalizar_redacao(s: &str) -> String {
    let mut out = String::new();
    for c in s.chars() {
        match c {
            '“' | '”' | '«' | '»' | '"' | '\'' | '’' | '‘' | '–' | '—' | '-' => {
                out.push(' ');
            }
            c if c.is_whitespace() => out.push(' '),
            c if c.is_alphanumeric() => out.extend(c.to_lowercase()),
            _ => out.push(' '),
        }
    }
    out.split_whitespace()
        .collect::<Vec<_>>()
        .join(" ")
        .trim()
        .to_string()
}

fn hash64(s: &str) -> String {
    let mut h = 0xcbf2_9ce4_8422_2325_u64;
    for b in s.as_bytes() {
        h ^= u64::from(*b);
        h = h.wrapping_mul(0x0100_0000_01b3);
    }
    format!("{h:016x}")
}

struct FonteNorma {
    norma_id: String,
    edicao_id: String,
    edicao_tipo: String,
    planalto: bool,
    linhas: BTreeMap<String, Vec<LinhaAnotada>>,
    regra: RegraVigencia,
}

fn base_id(base: &str) -> String {
    base.trim_end_matches("-consolidada")
        .trim_end_matches("-planalto")
        .to_string()
}

static RE_ART_SEM_PONTO: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"(?m)^Art (\d)"));

pub fn normalizar_fonte_para_grafo(texto: &str) -> std::borrow::Cow<'_, str> {
    RE_ART_SEM_PONTO.replace_all(texto, "Art. $1")
}

fn carregar_fonte(path: &Path) -> Option<FonteNorma> {
    let texto = fs::read_to_string(path).ok()?;
    let normalizado = normalizar_fonte_para_grafo(&texto);
    let norma = estrutura::parse_normativo(&normalizado);
    let base = path.file_stem()?.to_string_lossy().to_string();
    let norma_id = norma
        .meta
        .get("norma_id")
        .cloned()
        .unwrap_or_else(|| base_id(&base));
    let edicao_id = norma
        .meta
        .get("edicao_id")
        .cloned()
        .unwrap_or_else(|| base.clone());
    let edicao_tipo = norma.meta.get("edicao_tipo").cloned().unwrap_or_else(|| {
        if path.to_string_lossy().contains("/edicoes/") {
            "consolidada".into()
        } else {
            "original".into()
        }
    });
    let orgao = norma
        .meta
        .get("fonte_orgao")
        .cloned()
        .unwrap_or_default()
        .to_lowercase();
    let planalto =
        norma.meta.get("texto_riscado").is_some_and(|x| x == "true") || orgao.contains("planalto");
    let linhas = mapa_linhas(&texto, &norma);
    let mut meta = norma.meta;
    if !meta.contains_key("norma_data") {
        if let Some(c) = NOME_FEDERAL.captures(&base) {
            meta.insert(
                "norma_data".into(),
                format!("{}-{}-{}", &c[2], &c[3], &c[4]),
            );
        }
    }
    let regra = vigencia_padrao(&texto, &meta, Some(norma_id.as_str()));
    Some(FonteNorma {
        norma_id,
        edicao_id,
        edicao_tipo,
        planalto,
        linhas,
        regra,
    })
}

pub fn fontes_piloto(root: &Path) -> BTreeMap<String, Vec<PathBuf>> {
    let rel = |s: &str| root.join(s);
    let mut m: BTreeMap<String, Vec<PathBuf>> = BTreeMap::new();
    m.insert(
        "br-federal-constituicao-1988-10-05".into(),
        vec![rel("federal/br-federal-constituicao-1988-10-05.md")],
    );
    m.insert(
        "br-federal-lei-2021-04-01-14133".into(),
        vec![
            rel("federal/br-federal-lei-2021-04-01-14133.md"),
            rel("federal/edicoes/br-federal-lei-2021-04-01-14133-consolidada.md"),
        ],
    );
    m.insert(
        "br-federal-lei-complementar-2006-12-14-123".into(),
        vec![
            rel("federal/br-federal-lei-complementar-2006-12-14-123.md"),
            rel("federal/edicoes/br-federal-lei-complementar-2006-12-14-123-planalto.md"),
        ],
    );
    m.insert(
        "br-federal-lei-2018-08-14-13709".into(),
        vec![
            rel("federal/br-federal-lei-2018-08-14-13709.md"),
            rel("federal/edicoes/br-federal-lei-2018-08-14-13709-consolidada.md"),
        ],
    );
    m.insert(
        "br-federal-lei-1966-10-25-5172".into(),
        vec![rel("federal/br-federal-lei-1966-10-25-5172.md")],
    );
    m.insert(
        "br-federal-lei-1993-06-21-8666".into(),
        vec![rel("federal/br-federal-lei-1993-06-21-8666.md")],
    );
    m.insert(
        "br-federal-lei-2002-07-17-10520".into(),
        vec![rel("federal/br-federal-lei-2002-07-17-10520.md")],
    );
    m.insert(
        "br-federal-emenda-constitucional-2023-12-20-132".into(),
        vec![rel(
            "federal/br-federal-emenda-constitucional-2023-12-20-132.md",
        )],
    );
    m.insert(
        "br-federal-lei-complementar-2025-01-16-214".into(),
        vec![rel("federal/br-federal-lei-complementar-2025-01-16-214.md")],
    );
    m.insert(
        "br-federal-lei-complementar-2026-01-13-227".into(),
        vec![rel("federal/br-federal-lei-complementar-2026-01-13-227.md")],
    );
    m
}

static NOME_FEDERAL: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(
        r"^br-federal-(.+?)-(\d{4})-(\d{2})-(\d{2})-([^.]+?)(?:-consolidada|-planalto)?$",
    )
});

#[derive(Clone)]
struct AtoResolvido {
    norma_id: String,
    regra: RegraVigencia,
    instrucoes: Vec<instrucoes::Instrucao>,
}

static RE_NORMA_CITADA_META: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(concat!(
        r"(?i)(Lei\s+Complementar|Lei|Decreto-Lei|Decreto|Medida\s+Provis[óo]ria|Emenda\s+Constitucional)",
        r"\s+n[º°o.]?\s*([\d.]+)(?:\s*,\s*de\s*([^,;]+))?"
    ))
});

fn percorrer_json(v: &serde_json::Value, out: &mut HashMap<(String, String, u32), DataJuridica>) {
    match v {
        serde_json::Value::Object(m) => {
            let citada = m
                .get("origem")
                .and_then(|o| o.get("norma_citada"))
                .and_then(|x| x.as_str());
            let trecho = m
                .get("fonte")
                .and_then(|f| f.get("trecho"))
                .and_then(|x| x.as_str());
            if let (Some(citada), Some(trecho)) = (citada, trecho) {
                let lower = trecho.to_lowercase();
                if lower.contains("dou") {
                    if let Some(c) = RE_NORMA_CITADA_META.captures(citada) {
                        let ano = c.get(3).and_then(|x| {
                            x.as_str()
                                .split(|ch: char| !ch.is_ascii_digit())
                                .rfind(|p| p.len() == 4)
                                .and_then(|p| p.parse::<u32>().ok())
                        });
                        if let Some(ano) = ano {
                            if let Some(pos) = lower.find("dou") {
                                if let Some((dia, lit)) = vigencia::data_numerica(&trecho[pos..]) {
                                    out.insert(
                                        (tipo_slug(&c[1]), c[2].replace('.', ""), ano),
                                        DataJuridica::exata(
                                            dia,
                                            "dou-informado-em-metadados",
                                            Some(lit),
                                            None,
                                        ),
                                    );
                                }
                            }
                        }
                    }
                }
            }
            for x in m.values() {
                percorrer_json(x, out);
            }
        }
        serde_json::Value::Array(xs) => {
            for x in xs {
                percorrer_json(x, out);
            }
        }
        _ => {}
    }
}

fn publicacoes_em_metadados(root: &Path) -> HashMap<(String, String, u32), DataJuridica> {
    let mut out = HashMap::new();
    let dir = root.join("metadados");
    if let Ok(rd) = fs::read_dir(dir) {
        for e in rd.flatten() {
            let p = e.path();
            if p.extension().is_none_or(|x| x != "json") {
                continue;
            }
            if let Ok(texto) = fs::read_to_string(&p) {
                if let Ok(json) = serde_json::from_str::<serde_json::Value>(&texto) {
                    percorrer_json(&json, &mut out);
                }
            }
        }
    }
    out
}

type IndicePorNumero = HashMap<(String, String), Vec<(u32, String, PathBuf)>>;

struct IndiceAtos {
    por_numero: IndicePorNumero,
    publicacoes: HashMap<(String, String, u32), DataJuridica>,
    cache: HashMap<PathBuf, Option<AtoResolvido>>,
}

impl IndiceAtos {
    fn novo(root: &Path) -> Self {
        let mut por_numero: IndicePorNumero = HashMap::new();
        let dir = root.join("federal");
        if let Ok(rd) = fs::read_dir(dir) {
            for e in rd.flatten() {
                let p = e.path();
                if !p.is_file() || p.extension().is_none_or(|x| x != "md") {
                    continue;
                }
                let Some(stem) = p.file_stem().and_then(|x| x.to_str()) else {
                    continue;
                };
                let Some(c) = NOME_FEDERAL.captures(stem) else {
                    continue;
                };
                let tipo = c[1].to_string();
                let ano: u32 = c[2].parse().unwrap_or(0);
                let data = format!("{}-{}-{}", &c[2], &c[3], &c[4]);
                let numero = c[5].replace('.', "");
                por_numero
                    .entry((tipo, numero))
                    .or_default()
                    .push((ano, data, p));
            }
        }
        Self {
            por_numero,
            publicacoes: publicacoes_em_metadados(root),
            cache: HashMap::new(),
        }
    }

    fn localizar(
        &self,
        tipo: &str,
        numero: &str,
        ano: Option<u32>,
    ) -> Option<(u32, String, PathBuf)> {
        let numero = numero.replace('.', "");
        let cand = self.por_numero.get(&(tipo.into(), numero))?.clone();
        let escolhido = ano.map_or_else(
            || if cand.len() == 1 { cand.first() } else { None },
            |a| {
                cand.iter()
                    .find(|(aa, _, _)| *aa == a)
                    .or_else(|| cand.first())
            },
        )?;
        Some(escolhido.clone())
    }

    fn resolver(&mut self, tipo: &str, numero: &str, ano: Option<u32>) -> Option<AtoResolvido> {
        let numero = numero.replace('.', "");
        let (ano_real, data, path) = self.localizar(tipo, &numero, ano)?;
        if let Some(x) = self.cache.get(&path) {
            return x.clone();
        }
        let texto = fs::read_to_string(&path).ok()?;
        let mut meta = HashMap::new();
        meta.insert("norma_data".to_string(), data);
        let norma_id = path.file_stem()?.to_string_lossy().to_string();
        let mut regra = vigencia_padrao(&texto, &meta, Some(&norma_id));
        if regra.publicacao.precisao != PrecisaoData::Exata {
            if let Some(publi) = self
                .publicacoes
                .get(&(tipo.into(), numero, ano_real))
                .cloned()
            {
                regra = vigencia::recalcular_com_publicacao(&regra, publi);
            }
        }
        let instrucoes = instrucoes::extrair(&texto);
        let _ = ano_real;
        let out = Some(AtoResolvido {
            norma_id,
            regra,
            instrucoes,
        });
        self.cache.insert(path, out.clone());
        out
    }
}

#[derive(Clone)]
struct Evento {
    estado: EstadoDispositivo,
    redacao: Option<String>,
    inicio: DataJuridica,
    efeitos: Option<DataJuridica>,
    ato: RefAto,
    fonte: FonteEvidencia,
    edicao: String,
    confianca: Confianca,
    linha: usize,
    ordem: usize,
}

fn fonte_da_edicao(f: &FonteNorma) -> FonteEvidencia {
    if f.edicao_tipo == "historica" || f.edicao_tipo == "original" {
        FonteEvidencia::TextoOriginal
    } else if f.planalto {
        FonteEvidencia::AnotacaoPlanalto
    } else {
        FonteEvidencia::AnotacaoCamara
    }
}

const fn prioridade_fonte(f: &FonteEvidencia) -> u8 {
    match f {
        FonteEvidencia::InstrucaoAlteracao => 0,
        FonteEvidencia::AnotacaoPlanalto => 1,
        FonteEvidencia::AnotacaoCamara => 2,
        FonteEvidencia::TextoOriginal => 3,
    }
}

fn original_ref(norma_id: &str) -> RefAto {
    RefAto {
        norma_id: norma_id.into(),
        rotulo: "texto originário".into(),
        dispositivo: None,
        tipo_ato: "original".into(),
    }
}

fn data_ano_ou_desconhecida(ano: Option<u32>, origem: &str, bruto: &str) -> DataJuridica {
    ano.map_or_else(
        || DataJuridica::desconhecida("desconhecido"),
        |a| DataJuridica::ano(i64::from(a), origem, Some(bruto.into()), None),
    )
}

#[derive(Debug, Deserialize)]
struct LinhaMp {
    numero: String,
    ano: u32,
    desfecho: DesfechoMp,
    fonte: String,
    fonte_tramitacoes: String,
}

#[derive(Debug, Deserialize)]
struct DesfechoMp {
    tipo: String,
    data_encerramento: Option<String>,
    ato_declaratorio: Option<String>,
    lei_numero: Option<String>,
    lei_data: Option<String>,
    data: Option<String>,
}

const MPS_JSONL: &str = include_str!("../dados/mps.jsonl");

static MPS: LazyLock<Vec<LinhaMp>> = LazyLock::new(|| {
    MPS_JSONL
        .lines()
        .filter(|l| !l.trim().is_empty())
        .filter_map(|l| serde_json::from_str(l).ok())
        .collect()
});

fn mp_citada(ato: &crate::anotacoes::AtoCitado) -> Option<&'static LinhaMp> {
    if ato.tipo != "medida-provisoria" {
        return None;
    }
    MPS.iter()
        .find(|m| m.numero == ato.numero && Some(m.ano) == ato.ano)
}

fn termino_mp(ato: &crate::anotacoes::AtoCitado) -> Option<(i64, &'static str, String)> {
    let mp = mp_citada(ato)?;
    let d = &mp.desfecho;
    let (tipo, data) = match d.tipo.as_str() {
        "caducada" => ("caducidade-mp-adc", d.data_encerramento.as_deref()?),
        "rejeitada" => ("rejeicao-mp", d.data.as_deref()?),
        _ => return None,
    };
    let z = crate::vigencia::parse_iso(data)? + 1;
    let fonte = d.ato_declaratorio.as_deref().map_or_else(
        || format!("{tipo} em {data}; {}", mp.fonte_tramitacoes),
        |adc| {
            format!(
                "ADC nº {adc}: vigência encerrada em {data}; {}",
                mp.fonte_tramitacoes
            )
        },
    );
    Some((z, tipo, fonte))
}

fn conversao_mp(numero: &str, ano: u32) -> Option<(&'static LinhaMp, i64)> {
    let mp = MPS.iter().find(|m| m.numero == numero && m.ano == ano)?;
    if mp.desfecho.tipo != "convertida" {
        return None;
    }
    let data = mp.desfecho.lei_data.as_deref()?;
    Some((mp, crate::vigencia::parse_iso(data)?))
}

fn mp_do_norma_id(norma_id: &str) -> Option<(String, u32)> {
    let c = NOME_FEDERAL.captures(norma_id)?;
    if &c[1] != "medida-provisoria" {
        return None;
    }
    Some((c[5].replace('.', ""), c[2].parse().ok()?))
}

#[expect(
    clippy::too_many_lines,
    reason = "um laço sobre as linhas de cada fonte que classifica cada evento (redação, inclusão, revogação, veto) com estado compartilhado"
)]
fn coletar_eventos(
    fontes: &[FonteNorma],
    indice: &mut IndiceAtos,
) -> (BTreeMap<String, Vec<Evento>>, Vec<DivergenciaGrafo>) {
    let mut por_cam: BTreeMap<String, Vec<Evento>> = BTreeMap::new();
    let mut divergencias = Vec::new();
    let mut ordem = 0usize;
    let mut vistos = HashSet::new();
    let Some(primeira) = fontes.first() else {
        return (por_cam, divergencias);
    };
    let original_data = primeira.regra.inicio.clone();
    let norma_id = primeira.norma_id.clone();

    for f in fontes {
        let fonte_ev = fonte_da_edicao(f);
        for (cam, linhas) in &f.linhas {
            for ln in linhas {
                ordem += 1;
                let mut operacionais: Vec<_> = ln
                    .notas
                    .iter()
                    .filter(|n| {
                        matches!(
                            n.operacao,
                            OperacaoAnotacao::Redacao
                                | OperacaoAnotacao::Inclusao
                                | OperacaoAnotacao::Revogacao
                        ) && n.ato.is_some()
                    })
                    .collect();
                operacionais.sort_by_key(|n| n.ato.as_ref().and_then(|a| a.ano).unwrap_or(0));
                let mut empurrou = false;
                for nota in operacionais {
                    let Some(ato_c) = nota.ato.clone() else {
                        continue;
                    };
                    let (ato_ref, mut inicio, mut efeitos, achou, regra_resolvida) =
                        if let Some(r) = indice.resolver(&ato_c.tipo, &ato_c.numero, ato_c.ano) {
                            let rotulo = ato_c.bruto.clone();
                            (
                                RefAto {
                                    norma_id: r.norma_id.clone(),
                                    rotulo,
                                    dispositivo: None,
                                    tipo_ato: match nota.operacao {
                                        OperacaoAnotacao::Redacao => "nova_redacao",
                                        OperacaoAnotacao::Inclusao => "inclusao",
                                        OperacaoAnotacao::Revogacao => "revogacao",
                                        _ => "alteracao",
                                    }
                                    .into(),
                                },
                                r.regra.inicio.clone(),
                                r.regra.efeitos.clone(),
                                true,
                                Some(r.regra.clone()),
                            )
                        } else {
                            let data = ato_c
                                .data
                                .as_deref()
                                .and_then(crate::vigencia::parse_iso)
                                .map_or_else(
                                    || {
                                        data_ano_ou_desconhecida(
                                            ato_c.ano,
                                            "precisao-ano-anotacao",
                                            &ato_c.bruto,
                                        )
                                    },
                                    |d| {
                                        DataJuridica::exata(
                                            d,
                                            "literal-anotacao",
                                            ato_c.data.clone(),
                                            None,
                                        )
                                    },
                                );
                            (
                                RefAto {
                                    norma_id: format!(
                                        "br-federal-{}-desconhecido-{}",
                                        ato_c.tipo, ato_c.numero
                                    ),
                                    rotulo: ato_c.bruto.clone(),
                                    dispositivo: None,
                                    tipo_ato: "alteracao".into(),
                                },
                                data,
                                None,
                                false,
                                None,
                            )
                        };
                    let (pub_nota, efe_nota) =
                        crate::vigencia::datas_na_nota(&nota.texto, inicio.dia);
                    if let (Some(publi), Some(regra)) = (pub_nota, regra_resolvida) {
                        let corrigida = crate::vigencia::recalcular_com_publicacao(&regra, publi);
                        inicio = corrigida.inicio;
                        if corrigida.efeitos.is_some() {
                            efeitos = corrigida.efeitos;
                        }
                    }
                    if efeitos.is_none() {
                        efeitos = efe_nota;
                    }
                    let estado = if ln.vetado {
                        EstadoDispositivo::Vetado
                    } else if nota.operacao == OperacaoAnotacao::Revogacao {
                        EstadoDispositivo::Revogado
                    } else {
                        EstadoDispositivo::Vigente
                    };
                    if nota.operacao == OperacaoAnotacao::Revogacao && !ln.texto.is_empty() {
                        let anterior = Evento {
                            estado: EstadoDispositivo::Vigente,
                            redacao: Some(ln.texto.clone()),
                            inicio: original_data.clone(),
                            efeitos: None,
                            ato: original_ref(&norma_id),
                            fonte: fonte_ev.clone(),
                            edicao: f.edicao_id.clone(),
                            confianca: Confianca::Media,
                            linha: ln.linha,
                            ordem,
                        };
                        let chave_anterior = (
                            cam.clone(),
                            normalizar_redacao(&ln.texto),
                            format!("{:?}", EstadoDispositivo::Vigente),
                            norma_id.clone(),
                        );
                        if vistos.insert(chave_anterior) {
                            por_cam.entry(cam.clone()).or_default().push(anterior);
                        }
                    }
                    let redacao = if estado == EstadoDispositivo::Vigente {
                        Some(ln.texto.clone())
                    } else {
                        None
                    };
                    let chave = (
                        cam.clone(),
                        normalizar_redacao(redacao.as_deref().unwrap_or("")),
                        format!("{estado:?}"),
                        ato_ref.norma_id.clone(),
                    );
                    if vistos.insert(chave) {
                        por_cam.entry(cam.clone()).or_default().push(Evento {
                            estado,
                            redacao,
                            inicio: inicio.clone(),
                            efeitos: efeitos.clone(),
                            ato: ato_ref.clone(),
                            fonte: fonte_ev.clone(),
                            edicao: f.edicao_id.clone(),
                            confianca: if achou {
                                Confianca::Media
                            } else {
                                Confianca::Baixa
                            },
                            linha: ln.linha,
                            ordem,
                        });
                    }
                    if achou {
                        if let Some(resolvido) =
                            indice.resolver(&ato_c.tipo, &ato_c.numero, ato_c.ano)
                        {
                            if let Some(inst) = resolvido.instrucoes.iter().find(|x| {
                                instrucoes::alvo_casa_norma_id(&norma_id, &x.alvo)
                                    && x.dispositivos.iter().any(|d| d.caminho == *cam)
                            }) {
                                if let Some(d) =
                                    inst.dispositivos.iter().find(|d| d.caminho == *cam)
                                {
                                    if !d.reticencias && !d.vetado {
                                        let estado_inst = match inst.operacao {
                                            instrucoes::OperacaoInstrucao::Revogacao => {
                                                EstadoDispositivo::Revogado
                                            }
                                            _ if ln.vetado => EstadoDispositivo::Vetado,
                                            _ => EstadoDispositivo::Vigente,
                                        };
                                        let redacao_inst =
                                            if estado_inst == EstadoDispositivo::Vigente {
                                                Some(d.texto.clone())
                                            } else {
                                                None
                                            };
                                        let chave = (
                                            cam.clone(),
                                            normalizar_redacao(
                                                redacao_inst.as_deref().unwrap_or(""),
                                            ),
                                            format!("{estado_inst:?}"),
                                            format!("{}|instrucao", resolvido.norma_id),
                                        );
                                        if vistos.insert(chave) {
                                            por_cam.entry(cam.clone()).or_default().push(Evento {
                                                estado: estado_inst,
                                                redacao: redacao_inst,
                                                inicio: inicio.clone(),
                                                efeitos: efeitos.clone(),
                                                ato: RefAto {
                                                    norma_id: resolvido.norma_id.clone(),
                                                    rotulo: ato_c.bruto.clone(),
                                                    dispositivo: inst.artigo_pl.clone(),
                                                    tipo_ato: match inst.operacao {
                                                        instrucoes::OperacaoInstrucao::Acrescimo => "inclusao",
                                                        instrucoes::OperacaoInstrucao::NovaRedacao => "nova_redacao",
                                                        instrucoes::OperacaoInstrucao::Revogacao => "revogacao",
                                                        _ => "alteracao",
                                                    }
                                                    .into(),
                                                },
                                                fonte: FonteEvidencia::InstrucaoAlteracao,
                                                edicao: resolvido.norma_id.clone(),
                                                confianca: Confianca::Alta,
                                                linha: d.linha,
                                                ordem,
                                            });
                                        }
                                    }
                                }
                            }
                        }
                    }
                    if let Some((z, origem_fim, fonte_cad)) = termino_mp(&ato_c) {
                        let mut ato_cad = ato_ref.clone();
                        ato_cad.tipo_ato = origem_fim.into();
                        por_cam.entry(cam.clone()).or_default().push(Evento {
                            estado: EstadoDispositivo::CaducadoMp,
                            redacao: None,
                            inicio: DataJuridica::exata(
                                z,
                                origem_fim,
                                Some(fonte_cad),
                                Some(ato_c.bruto.clone()),
                            ),
                            efeitos: None,
                            ato: ato_cad,
                            fonte: fonte_ev.clone(),
                            edicao: f.edicao_id.clone(),
                            confianca: Confianca::Media,
                            linha: ln.linha,
                            ordem,
                        });
                    }
                    empurrou = true;
                }
                let promulgada = ln
                    .notas
                    .iter()
                    .any(|n| n.operacao == OperacaoAnotacao::PromulgacaoVeto);
                if !empurrou {
                    let deve_original = !ln.texto.is_empty() || ln.riscado || promulgada;
                    if deve_original {
                        let estado = if ln.vetado {
                            EstadoDispositivo::Vetado
                        } else {
                            EstadoDispositivo::Vigente
                        };
                        let redacao = Some(ln.texto.clone()).filter(|s| !s.is_empty());
                        let ato = original_ref(&norma_id);
                        let chave = (
                            cam.clone(),
                            normalizar_redacao(redacao.as_deref().unwrap_or("")),
                            format!("{estado:?}"),
                            ato.norma_id.clone(),
                        );
                        if vistos.insert(chave) {
                            por_cam.entry(cam.clone()).or_default().push(Evento {
                                estado,
                                redacao,
                                inicio: original_data.clone(),
                                efeitos: None,
                                ato,
                                fonte: fonte_ev.clone(),
                                edicao: f.edicao_id.clone(),
                                confianca: if promulgada {
                                    Confianca::Baixa
                                } else if f.edicao_tipo == "historica" {
                                    Confianca::Alta
                                } else {
                                    Confianca::Media
                                },
                                linha: ln.linha,
                                ordem,
                            });
                        }
                    }
                }
            }
        }
    }

    let publicacao_propria = primeira.regra.publicacao.clone();
    let artigos_com_clausula: HashSet<String> = por_cam
        .iter()
        .filter(|(cam, evs)| {
            !cam.contains('/')
                && evs.iter().any(|e| {
                    e.redacao.as_deref().is_some_and(|r| {
                        let low = r.to_lowercase();
                        low.contains("entra em vigor")
                            && !(low.contains("produz") && low.contains("efeitos"))
                    })
                })
        })
        .map(|(cam, _)| cam.clone())
        .collect();
    for (cam, evs) in &mut por_cam {
        let artigo = cam.split('/').next().unwrap_or(cam).to_string();
        if cam.contains('/') && artigos_com_clausula.contains(&artigo) {
            for e in evs.iter_mut() {
                let Some(redacao) = e.redacao.clone() else {
                    continue;
                };
                let lower = redacao.to_lowercase();
                let temporal = lower.contains("meses após")
                    || lower.contains("meses apos")
                    || lower.contains("dias após")
                    || lower.contains("dias apos")
                    || lower.contains("dia ");
                if !temporal {
                    continue;
                }
                let clausula = format!("entra em vigor {redacao}");
                let (calculado, _) = vigencia::calcular_inicio(
                    &publicacao_propria,
                    &clausula,
                    Some(norma_id.clone()),
                );
                if calculado.origem != "condicao-nao-computavel"
                    && calculado
                        .dia
                        .is_some_and(|d| e.inicio.dia.is_none_or(|atual| d > atual))
                {
                    e.inicio = calculado;
                }
            }
        }
    }

    for (cam, eventos) in &mut por_cam {
        let mut grupos: BTreeMap<(String, String, String), Vec<Evento>> = BTreeMap::new();
        for e in eventos.drain(..) {
            grupos
                .entry((
                    e.ato.norma_id.clone(),
                    e.ato.tipo_ato.clone(),
                    format!("{:?}", e.estado),
                ))
                .or_default()
                .push(e);
        }
        let mut finais = Vec::new();
        for ((ato, tipo, estado), mut grupo) in grupos {
            if grupo.len() > 1 {
                let redacao_base = normalizar_redacao(grupo[0].redacao.as_deref().unwrap_or(""));
                if grupo
                    .iter()
                    .any(|e| normalizar_redacao(e.redacao.as_deref().unwrap_or("")) != redacao_base)
                {
                    grupo.sort_by_key(|e| prioridade_fonte(&e.fonte));
                    let escolhido = grupo[0].clone();
                    for d in &grupo[1..] {
                        divergencias.push(DivergenciaGrafo {
                            tipo: if matches!(escolhido.fonte, FonteEvidencia::InstrucaoAlteracao) {
                                "redacao-consolidada-divergente".into()
                            } else {
                                "conflito-fontes-consolidadas".into()
                            },
                            norma_id: norma_id.clone(),
                            dispositivo_id: format!("{norma_id}#{cam}"),
                            ato: ato.clone(),
                            detalhe: format!("redações divergentes para a mesma operação ({tipo}, {estado}); a instrução oficial prevalece quando presente"),
                            redacao_escolhida: escolhido.redacao.clone().unwrap_or_default(),
                            redacao_divergente: d.redacao.clone().unwrap_or_default(),
                        });
                    }
                    finais.push(escolhido);
                    continue;
                }
            }
            grupo.sort_by_key(|e| prioridade_fonte(&e.fonte));
            finais.push(grupo[0].clone());
        }
        *eventos = finais;
    }
    (por_cam, divergencias)
}

static RE_ROTULO_PAR: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(r"(?i)^(?:par[áa]grafo\s+[úu]nico|§\s*\d+(?:º|°)?)\.?\s*")
});

fn sem_rotulo_paragrafo(s: &str) -> String {
    normalizar_redacao(RE_ROTULO_PAR.replace(s, "").as_ref())
}

#[expect(
    clippy::too_many_lines,
    reason = "linha do tempo de cada dispositivo montada em uma passada; as etapas dependem do mesmo estado acumulado"
)]
fn construir_versoes(
    norma_id: &str,
    eventos: BTreeMap<String, Vec<Evento>>,
) -> Vec<VersaoDispositivo> {
    let mut versoes = Vec::new();
    for (cam, mut evs) in eventos {
        evs.sort_by_key(|e| (e.inicio.dia.unwrap_or(i64::MAX), e.ordem));
        evs.dedup_by(|b, a| {
            a.estado == b.estado
                && normalizar_redacao(a.redacao.as_deref().unwrap_or(""))
                    == normalizar_redacao(b.redacao.as_deref().unwrap_or(""))
                && a.ato.norma_id == b.ato.norma_id
                && a.efeitos.as_ref().and_then(|e| e.dia) == b.efeitos.as_ref().and_then(|e| e.dia)
                && a.efeitos.as_ref().map(|e| e.origem.as_str())
                    == b.efeitos.as_ref().map(|e| e.origem.as_str())
        });
        for i in 0..evs.len() {
            let e = evs[i].clone();
            let prox = evs.get(i + 1);
            let fim = prox.map(|p| p.inicio.clone());
            let termo = prox.map(|p| {
                let mut x = p.ato.clone();
                x.tipo_ato = match p.estado {
                    EstadoDispositivo::Revogado => "revogado".into(),
                    EstadoDispositivo::Renumerado => "renumerado".into(),
                    _ => "substituido".into(),
                };
                x
            });
            let dispositivo_id = format!("{norma_id}#{cam}");
            let base = format!(
                "{dispositivo_id}|{}|{:?}|{:?}|{:?}",
                e.ato.norma_id, e.estado, e.inicio.dia, e.linha
            );
            let red_hash = e
                .redacao
                .as_deref()
                .map(normalizar_redacao)
                .map(|x| hash64(&x));
            versoes.push(VersaoDispositivo {
                versao_id: hash64(&base),
                norma_id: norma_id.into(),
                dispositivo_id,
                caminho: cam.clone(),
                estado: e.estado,
                redacao: e.redacao,
                redacao_hash: red_hash,
                vigencia_inicio: e.inicio,
                vigencia_fim: fim,
                efeitos_inicio: e.efeitos,
                ato_origem: e.ato,
                ato_termino: termo,
                renumerado_de: None,
                fonte: e.fonte,
                edicao_origem: e.edicao,
                confianca: e.confianca,
                linha_fonte: e.linha,
            });
        }
    }
    let mut restauradas = Vec::new();
    let mut remover = Vec::new();
    let mut reabrir = Vec::new();
    for (i, v) in versoes.iter().enumerate() {
        if v.estado != EstadoDispositivo::CaducadoMp {
            continue;
        }
        let Some(z) = v.vigencia_inicio.dia else {
            continue;
        };
        let imediato = versoes
            .iter()
            .filter(|x| {
                x.norma_id == v.norma_id
                    && x.caminho == v.caminho
                    && x.vigencia_inicio.dia.is_some_and(|d| d < z)
            })
            .max_by_key(|x| x.vigencia_inicio.dia.unwrap_or(i64::MIN));
        if imediato.is_none_or(|x| x.ato_origem.norma_id != v.ato_origem.norma_id) {
            reabrir.push((v.norma_id.clone(), v.caminho.clone(), z));
            remover.push(i);
            continue;
        }
        let anterior = versoes
            .iter()
            .filter(|x| {
                x.norma_id == v.norma_id
                    && x.caminho == v.caminho
                    && x.estado == EstadoDispositivo::Vigente
                    && x.ato_origem.norma_id != v.ato_origem.norma_id
                    && x.vigencia_inicio.dia.is_some_and(|d| d < z)
                    && x.vigencia_fim
                        .as_ref()
                        .and_then(|f| f.dia)
                        .is_some_and(|f| f <= z)
            })
            .max_by_key(|x| x.vigencia_inicio.dia.unwrap_or(i64::MIN))
            .cloned();
        if let Some(mut r) = anterior {
            r.versao_id = hash64(&format!(
                "{}|restabelecimento-caducidade|{}",
                r.versao_id, z
            ));
            r.vigencia_inicio = v.vigencia_inicio.clone();
            r.vigencia_fim.clone_from(&v.vigencia_fim);
            r.ato_termino = None;
            r.efeitos_inicio = None;
            r.linha_fonte = v.linha_fonte;
            restauradas.push(r);
            remover.push(i);
        }
    }
    for (norma, cam, z) in reabrir {
        for x in &mut versoes {
            if x.norma_id == norma
                && x.caminho == cam
                && x.vigencia_fim.as_ref().is_some_and(|f| {
                    f.dia == Some(z)
                        && matches!(f.origem.as_str(), "caducidade-mp-adc" | "rejeicao-mp")
                })
            {
                x.vigencia_fim = None;
                x.ato_termino = None;
            }
        }
    }
    for i in remover.into_iter().rev() {
        versoes.remove(i);
    }
    versoes.extend(restauradas);

    let mut divisoes = Vec::new();
    for (i, v) in versoes.iter().enumerate() {
        if v.estado != EstadoDispositivo::Vigente {
            continue;
        }
        let Some((numero, ano)) = mp_do_norma_id(&v.ato_origem.norma_id) else {
            continue;
        };
        let Some((mp, z)) = conversao_mp(&numero, ano) else {
            continue;
        };
        let atravessa = v.vigencia_inicio.dia.is_some_and(|ini| ini < z)
            && v.vigencia_fim
                .as_ref()
                .and_then(|f| f.dia)
                .is_none_or(|fim| fim > z);
        if atravessa {
            divisoes.push((i, mp, z));
        }
    }
    for (i, mp, z) in divisoes {
        let lei_numero = mp.desfecho.lei_numero.clone().unwrap_or_default();
        let lei_data = mp.desfecho.lei_data.clone().unwrap_or_default();
        let lei_id = format!("br-federal-lei-{lei_data}-{lei_numero}");
        let data_conv = DataJuridica::exata(
            z,
            "conversao-mp-lei",
            Some(format!(
                "MP {} convertida na Lei nº {lei_numero}; {}",
                mp.numero, mp.fonte_tramitacoes
            )),
            Some(mp.fonte.clone()),
        );
        let mut nova = versoes[i].clone();
        let fim_original = versoes[i].vigencia_fim.clone();
        let termino_original = versoes[i].ato_termino.clone();
        versoes[i].vigencia_fim = Some(data_conv.clone());
        versoes[i].ato_termino = Some(RefAto {
            norma_id: lei_id.clone(),
            rotulo: format!("conversão da MP {} em lei", mp.numero),
            dispositivo: None,
            tipo_ato: "convertida".into(),
        });
        nova.versao_id = hash64(&format!("{}|conversao-mp|{}", versoes[i].versao_id, z));
        nova.vigencia_inicio = data_conv;
        nova.vigencia_fim = fim_original;
        nova.ato_termino = termino_original;
        nova.ato_origem = RefAto {
            norma_id: lei_id.clone(),
            rotulo: format!("Lei nº {lei_numero}, conversão da MP {}", mp.numero),
            dispositivo: None,
            tipo_ato: "conversao-mp".into(),
        };
        nova.edicao_origem = lei_id;
        versoes.push(nova);
    }

    let mut renumeracoes = Vec::new();
    for (novo_i, novo) in versoes.iter().enumerate() {
        let Some(prefixo) = novo.caminho.strip_suffix("/par:1") else {
            continue;
        };
        let cam_unico = format!("{prefixo}/par:unico");
        let Some(red_novo) = novo.redacao.as_deref() else {
            continue;
        };
        for (velho_i, velho) in versoes.iter().enumerate() {
            if velho.caminho == cam_unico
                && velho.norma_id == novo.norma_id
                && velho.redacao.as_deref().is_some_and(|r| {
                    !sem_rotulo_paragrafo(r).is_empty()
                        && sem_rotulo_paragrafo(r) == sem_rotulo_paragrafo(red_novo)
                })
            {
                renumeracoes.push((velho_i, novo_i));
            }
        }
    }
    for (velho_i, novo_i) in renumeracoes {
        let inicio_novo = versoes[novo_i].vigencia_inicio.clone();
        let ato_novo = versoes[novo_i].ato_origem.clone();
        if versoes[velho_i].vigencia_fim.is_none() {
            versoes[velho_i].vigencia_fim = Some(inicio_novo);
            let mut termo = ato_novo;
            termo.tipo_ato = "renumerado".into();
            versoes[velho_i].ato_termino = Some(termo);
        }
    }
    versoes.sort_by(|a, b| {
        (
            &a.norma_id,
            &a.caminho,
            a.vigencia_inicio.dia.unwrap_or(i64::MAX),
            &a.versao_id,
        )
            .cmp(&(
                &b.norma_id,
                &b.caminho,
                b.vigencia_inicio.dia.unwrap_or(i64::MAX),
                &b.versao_id,
            ))
    });
    versoes
}

static RE_LEI_NOMEADA: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"(?i)\bLei\s+n[º°o.]?\s*([\d.]+)\s*,\s*de\s*([^;,]+)"));
static RE_FAIXA_ARTS_LEI: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(concat!(
        r"(?i)arts\.\s*(\d+)\s*a\s*(\d+)(?:-[A-Z])?\s+da\s+Lei\s+n[º°o.]?\s*([\d.]+)",
        r"\s*,\s*de\s*([^;,]+)"
    ))
});

fn ano_no_texto(s: &str) -> Option<u32> {
    s.split(|c: char| !c.is_ascii_digit())
        .rfind(|x| x.len() == 4)
        .and_then(|x| x.parse().ok())
}

fn coletar_revogacoes_diferidas(
    versoes: &[VersaoDispositivo],
) -> Vec<(instrucoes::NormaAlvo, i64, RefAto, String)> {
    let mut out = Vec::new();
    for inc in versoes {
        let Some(red_inc) = inc.redacao.as_deref() else {
            continue;
        };
        if !red_inc.to_lowercase().contains(" em ") || !red_inc.trim_end().ends_with(':') {
            continue;
        }
        let Some((z, _)) = vigencia::data_numerica(red_inc) else {
            continue;
        };
        let Some((artigo, _)) = inc.caminho.split_once("/inc:") else {
            continue;
        };
        let caput_revoga = versoes.iter().any(|x| {
            x.norma_id == inc.norma_id
                && x.caminho == artigo
                && x.redacao
                    .as_deref()
                    .is_some_and(|r| r.to_lowercase().contains("revog"))
                && x.vigencia_inicio
                    .dia
                    .is_some_and(|i| i <= inc.vigencia_inicio.dia.unwrap_or(i64::MAX))
                && x.vigencia_fim
                    .as_ref()
                    .and_then(|f| f.dia)
                    .is_none_or(|f| f > inc.vigencia_inicio.dia.unwrap_or(i64::MIN))
        });
        if !caput_revoga {
            continue;
        }
        let prefixo = format!("{}/ali:", inc.caminho);
        for ali in versoes.iter().filter(|x| {
            x.norma_id == inc.norma_id
                && x.caminho.starts_with(&prefixo)
                && x.ato_origem.norma_id == inc.ato_origem.norma_id
        }) {
            let Some(red) = ali.redacao.as_deref() else {
                continue;
            };
            for c in RE_LEI_NOMEADA.captures_iter(red) {
                let antes = &red[..c.get(0).map_or(0, |m| m.start())];
                let finalmente_integral = !antes
                    .chars()
                    .rev()
                    .take(45)
                    .collect::<String>()
                    .to_lowercase()
                    .contains("stra");
                if !finalmente_integral {
                    continue;
                }
                let Some(ano) = ano_no_texto(&c[2]) else {
                    continue;
                };
                out.push((
                    instrucoes::NormaAlvo {
                        tipo: "lei".into(),
                        numero: c[1].replace('.', ""),
                        ano: Some(ano),
                        data: None,
                        norma_id: None,
                    },
                    z,
                    inc.ato_origem.clone(),
                    inc.norma_id.clone(),
                ));
            }
        }
    }
    out
}

#[expect(
    clippy::too_many_lines,
    reason = "três passadas sobre as mesmas versões (faixas, restabelecimento, corte) que compartilham índices locais"
)]
fn aplicar_revogacoes_diferidas(versoes: &mut [VersaoDispositivo]) {
    let mut faixas = Vec::new();
    for inc in versoes.iter() {
        let Some(red) = inc.redacao.as_deref() else {
            continue;
        };
        if !red
            .to_lowercase()
            .contains("na data de publicação desta lei")
        {
            continue;
        }
        for c in RE_FAIXA_ARTS_LEI.captures_iter(red) {
            let (Ok(a), Ok(b)) = (c[1].parse::<u32>(), c[2].parse::<u32>()) else {
                continue;
            };
            let Some(ano) = ano_no_texto(&c[4]) else {
                continue;
            };
            let Some(z) = inc.vigencia_inicio.dia else {
                continue;
            };
            faixas.push((a, b, c[3].replace('.', ""), ano, z, inc.ato_origem.clone()));
        }
    }
    for (a, b, numero, ano, z, ato) in faixas {
        for v in versoes.iter_mut() {
            let Some(art) = v
                .caminho
                .strip_prefix("art:")
                .and_then(|x| x.split('/').next())
                .and_then(|x| x.split('-').next())
                .and_then(|x| x.parse::<u32>().ok())
            else {
                continue;
            };
            let alvo = instrucoes::NormaAlvo {
                tipo: "lei".into(),
                numero: numero.clone(),
                ano: Some(ano),
                data: None,
                norma_id: None,
            };
            if !(a..=b).contains(&art) || !instrucoes::alvo_casa_norma_id(&v.norma_id, &alvo) {
                continue;
            }
            let comecou = v.vigencia_inicio.dia.is_some_and(|i| i < z);
            let ainda_vivia = v
                .vigencia_fim
                .as_ref()
                .and_then(|f| f.dia)
                .is_none_or(|f| f > z);
            if v.estado == EstadoDispositivo::Vigente && comecou && ainda_vivia {
                v.vigencia_fim = Some(DataJuridica::exata(
                    z,
                    "revogacao-literal-em-faixa",
                    Some(nucleo::iso(z)),
                    Some(ato.rotulo.clone()),
                ));
                let mut termo = ato.clone();
                termo.tipo_ato = "revogado".into();
                v.ato_termino = Some(termo);
            }
        }
    }
    let acoes = coletar_revogacoes_diferidas(versoes);
    for (alvo, z, ato, hospedeira) in acoes {
        for v in versoes.iter_mut() {
            if !instrucoes::alvo_casa_norma_id(&v.norma_id, &alvo) {
                continue;
            }
            let comecou = v.vigencia_inicio.dia.is_some_and(|i| i < z);
            let ainda_vivia = v
                .vigencia_fim
                .as_ref()
                .and_then(|f| f.dia)
                .is_none_or(|f| f > z);
            if v.estado == EstadoDispositivo::Vigente && comecou && ainda_vivia {
                v.vigencia_fim = Some(DataJuridica::exata(
                    z,
                    "revogacao-diferida-literal",
                    Some(nucleo::iso(z)),
                    Some(ato.rotulo.clone()),
                ));
                let mut termo = ato.clone();
                termo.tipo_ato = "revogado".into();
                v.ato_termino = Some(termo);
            }
        }
        let mut deslocamentos = Vec::new();
        for (idx, v) in versoes.iter().enumerate() {
            if !instrucoes::alvo_casa_norma_id(&v.norma_id, &alvo) {
                continue;
            }
            if v.estado == EstadoDispositivo::Revogado
                && v.ato_origem.norma_id == hospedeira
                && v.vigencia_inicio.dia.is_some_and(|i| i < z)
            {
                deslocamentos.push((
                    idx,
                    v.vigencia_inicio.dia,
                    v.norma_id.clone(),
                    v.caminho.clone(),
                ));
            }
        }
        for (idx, antigo, norma, cam) in deslocamentos {
            versoes[idx].vigencia_inicio = DataJuridica::exata(
                z,
                "revogacao-diferida-literal",
                Some(nucleo::iso(z)),
                Some(ato.rotulo.clone()),
            );
            for x in versoes.iter_mut() {
                if x.norma_id == norma
                    && x.caminho == cam
                    && x.estado == EstadoDispositivo::Vigente
                    && x.vigencia_fim.as_ref().and_then(|f| f.dia) == antigo
                {
                    x.vigencia_fim = Some(DataJuridica::exata(
                        z,
                        "revogacao-diferida-literal",
                        Some(nucleo::iso(z)),
                        Some(ato.rotulo.clone()),
                    ));
                    let mut termo = ato.clone();
                    termo.tipo_ato = "revogado".into();
                    x.ato_termino = Some(termo);
                }
            }
        }
    }
}

fn fonte_cache(path: &Path) -> Option<FonteGrafo> {
    let m = fs::metadata(path).ok()?;
    let mtime = m
        .modified()
        .ok()?
        .duration_since(std::time::UNIX_EPOCH)
        .ok()?
        .as_secs();
    Some(FonteGrafo {
        path: path.to_string_lossy().into(),
        len: m.len(),
        mtime,
    })
}

fn fontes_da_norma(root: &Path, norma_id: &str) -> Vec<PathBuf> {
    let mut out = Vec::new();
    let principal = root.join("federal").join(format!("{norma_id}.md"));
    if principal.is_file() {
        out.push(principal);
    }
    let edicoes = root.join("federal").join("edicoes");
    if let Ok(rd) = fs::read_dir(edicoes) {
        let mut extras: Vec<PathBuf> = rd
            .flatten()
            .map(|e| e.path())
            .filter(|p| {
                p.is_file()
                    && p.extension().is_some_and(|x| x == "md")
                    && p.file_stem()
                        .and_then(|x| x.to_str())
                        .is_some_and(|x| base_id(x) == norma_id)
            })
            .collect();
        extras.sort();
        out.extend(extras);
    }
    out
}

pub fn ids_alvos(root: &Path, instrucoes: &[instrucoes::Instrucao]) -> Vec<String> {
    let indice = IndiceAtos::novo(root);
    let mut out = Vec::new();
    for instr in instrucoes {
        let mut id = instr.alvo.norma_id.clone().filter(|x| {
            root.join("federal").join(format!("{x}.md")).is_file()
                || !fontes_da_norma(root, x).is_empty()
        });
        if id.is_none() {
            id = indice
                .localizar(&instr.alvo.tipo, &instr.alvo.numero, instr.alvo.ano)
                .and_then(|(_, _, p)| p.file_stem().map(|x| x.to_string_lossy().to_string()));
        }
        if let Some(id) = id {
            if !out.contains(&id) {
                out.push(id);
            }
        }
    }
    out.sort();
    out
}

#[derive(Clone, Debug)]
struct AlvoEscalonado {
    caminho: String,
    apenas_exato: bool,
    excecoes: Vec<String>,
}

impl AlvoEscalonado {
    fn casa(&self, cam: &str) -> bool {
        if self.apenas_exato {
            return cam == self.caminho;
        }
        let dentro = cam == self.caminho
            || cam
                .strip_prefix(self.caminho.as_str())
                .is_some_and(|rest| rest.starts_with('/'));
        if !dentro {
            return false;
        }
        !self.excecoes.iter().any(|ex| {
            cam == ex
                || cam
                    .strip_prefix(ex.as_str())
                    .is_some_and(|rest| rest.starts_with('/'))
        })
    }
}

static RE_FAIXA_NUM_ESC: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(r"^\s*(\d+)(?:º|°)?\s*(?:a|ao|at[ée])\s*(\d+)(?:º|°)?\s*$")
});
static RE_UM_ART_ESC: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"^\s*(\d+)(?:º|°)?(?:[-–]([A-Z]{1,2}))?\s*$"));
static RE_NUM_PAR_ESC: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"\b(\d+)(?:º|°)?"));
static RE_SO_REVOGADO: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(
        r"(?i)^(?:Art\.|§|Par[áa]grafo|[IVXLCDM]+|[a-z][).])[^()]*\(Revogad[oa]\)\.?\s*$",
    )
});

fn numeros_paragrafos_esc(s: &str) -> Vec<u32> {
    RE_NUM_PAR_ESC
        .captures_iter(s)
        .filter_map(|c| c[1].parse::<u32>().ok())
        .collect()
}

fn extrair_lista_artigos_escalonados(texto: &str) -> Vec<AlvoEscalonado> {
    let lower = texto.to_lowercase();
    let Some(pos_art) = lower.find("arts.").or_else(|| lower.find("art.")) else {
        return Vec::new();
    };
    let mut corpo = texto[pos_art..].trim();
    if let Some(p) = corpo.find(char::is_whitespace) {
        corpo = corpo[p..].trim();
    }
    if let Some(p) = corpo.to_lowercase().find("desta ") {
        corpo = corpo[..p].trim();
    }
    if let Some((antes_pv, _)) = corpo.split_once(';') {
        corpo = antes_pv.trim();
    }
    corpo = corpo.trim_end_matches([';', '.', ' ']);

    let mut out: Vec<AlvoEscalonado> = Vec::new();
    for seg_virg in corpo.split(',') {
        let seg = seg_virg.trim();
        if seg.is_empty() {
            continue;
        }
        let seg_low = seg.to_lowercase();
        if seg_low == "caput" {
            if let Some(ult) = out.last_mut() {
                ult.apenas_exato = true;
            }
            continue;
        }
        if seg_low.starts_with("exceto") && seg.contains('§') {
            if let Some(ult) = out.last_mut() {
                let base = ult.caminho.clone();
                for n in numeros_paragrafos_esc(seg) {
                    ult.excecoes.push(format!("{base}/par:{n}"));
                }
            }
            continue;
        }
        if seg.trim_start().starts_with('§') {
            if let Some(ult) = out.pop() {
                let base = ult.caminho;
                for n in numeros_paragrafos_esc(seg) {
                    out.push(AlvoEscalonado {
                        caminho: format!("{base}/par:{n}"),
                        apenas_exato: false,
                        excecoes: Vec::new(),
                    });
                }
            }
            continue;
        }
        for parte in seg.split(" e ") {
            let p = parte.trim().trim_start_matches("e ").trim();
            if let Some(c) = RE_FAIXA_NUM_ESC.captures(p) {
                if let (Ok(a), Ok(b)) = (c[1].parse::<u32>(), c[2].parse::<u32>()) {
                    for k in a..=b {
                        out.push(AlvoEscalonado {
                            caminho: format!("art:{k}"),
                            apenas_exato: false,
                            excecoes: Vec::new(),
                        });
                    }
                }
            } else if let Some(c) = RE_UM_ART_ESC.captures(p) {
                if let Ok(n) = c[1].parse::<u32>() {
                    let cam = c.get(2).map_or_else(
                        || format!("art:{n}"),
                        |suf| format!("art:{n}-{}", suf.as_str()),
                    );
                    out.push(AlvoEscalonado {
                        caminho: cam,
                        apenas_exato: false,
                        excecoes: Vec::new(),
                    });
                }
            }
        }
    }
    out
}

fn parse_alvos_escalonados(texto: &str) -> Vec<AlvoEscalonado> {
    let lower = texto.to_lowercase();
    let trecho = lower
        .rfind("em relação")
        .or_else(|| lower.rfind("em relacao"))
        .map(|p| texto[p..].trim())
        .or_else(|| lower.rfind("quanto a").map(|p| texto[p..].trim()))
        .unwrap_or(texto)
        .trim();
    let trecho_low = trecho.to_lowercase();
    if trecho_low.contains("do art") || trecho_low.contains("da art") {
        let sub = instrucoes::caminhos_subitem_revogado(trecho);
        if !sub.is_empty() {
            return sub
                .into_iter()
                .map(|caminho| AlvoEscalonado {
                    caminho,
                    apenas_exato: false,
                    excecoes: Vec::new(),
                })
                .collect();
        }
    }
    extrair_lista_artigos_escalonados(trecho)
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum ModoEscalonado {
    Vigencia,
    Efeitos,
}

#[derive(Clone)]
struct RegraIncisoEscalonada {
    data: DataJuridica,
    alvos: Vec<AlvoEscalonado>,
    demais: bool,
}

#[derive(Clone)]
struct RegimeEscalonado {
    modo: ModoEscalonado,
    desde: i64,
    ato: RefAto,
    edicao: String,
    regras: Vec<RegraIncisoEscalonada>,
}

impl RegimeEscalonado {
    fn resolver(&self, cam: &str) -> Option<DataJuridica> {
        for r in &self.regras {
            if !r.demais && r.alvos.iter().any(|a| a.casa(cam)) {
                return Some(r.data.clone());
            }
        }
        self.regras
            .iter()
            .find(|r| r.demais)
            .map(|r| r.data.clone())
    }
}

fn regra_de_inciso_escalonado(
    norma_id: &str,
    publicacao: &DataJuridica,
    eventos: &BTreeMap<String, Vec<Evento>>,
    modo: ModoEscalonado,
    inc: &str,
    marco: i64,
) -> Option<RegraIncisoEscalonada> {
    let evs = eventos.get(inc)?;
    let ev_ativo = evs
        .iter()
        .filter(|e| e.inicio.dia.is_some_and(|d| d <= marco))
        .max_by_key(|e| (e.inicio.dia.unwrap_or(i64::MIN), e.ordem))?;
    let red_inc = ev_ativo.redacao.as_deref()?;
    let low = red_inc.to_lowercase();
    let demais = low.contains("demais dispositivos") || low.contains("demais artigos");
    let data = match modo {
        ModoEscalonado::Vigencia => {
            let (d, _) = vigencia::calcular_inicio(
                publicacao,
                &format!("entra em vigor {red_inc}"),
                Some(norma_id.to_string()),
            );
            d
        }
        ModoEscalonado::Efeitos => {
            vigencia::calcular_efeitos_clausula(publicacao, red_inc, Some(norma_id.to_string()))
        }
    };
    let mut alvos = if demais {
        Vec::new()
    } else {
        parse_alvos_escalonados(red_inc)
    };
    if !demais && alvos.is_empty() {
        let prefixo_ali = format!("{inc}/ali:");
        for (k_ali, evs_ali) in eventos {
            if !k_ali.starts_with(&prefixo_ali) {
                continue;
            }
            if let Some(r_ali) = evs_ali
                .iter()
                .filter(|e| e.inicio.dia.is_some_and(|d| d <= marco))
                .max_by_key(|e| (e.inicio.dia.unwrap_or(i64::MIN), e.ordem))
                .and_then(|e| e.redacao.as_deref())
            {
                alvos.extend(parse_alvos_escalonados(r_ali));
            }
        }
    }
    (demais || !alvos.is_empty()).then_some(RegraIncisoEscalonada {
        data,
        alvos,
        demais,
    })
}

fn coletar_regimes_escalonados(
    norma_id: &str,
    publicacao: &DataJuridica,
    eventos: &BTreeMap<String, Vec<Evento>>,
) -> Vec<RegimeEscalonado> {
    let mut artigo_clausula: Option<(String, ModoEscalonado)> = None;
    for (cam, evs) in eventos {
        if cam.contains('/') {
            continue;
        }
        let Some(red) = evs.iter().find_map(|e| e.redacao.as_deref()) else {
            continue;
        };
        let low = red.to_lowercase();
        if !low.contains("entra em vigor") {
            continue;
        }
        if low.contains("produz") && low.contains("efeitos") && red.trim_end().ends_with(':') {
            artigo_clausula = Some((cam.clone(), ModoEscalonado::Efeitos));
        } else if red.trim_end().ends_with(':') {
            artigo_clausula = Some((cam.clone(), ModoEscalonado::Vigencia));
        }
    }
    let Some((art_cam, modo)) = artigo_clausula else {
        return Vec::new();
    };
    let prefixo_inc = format!("{art_cam}/inc:");
    let incisos: Vec<&String> = eventos
        .keys()
        .filter(|k| k.starts_with(&prefixo_inc) && !k[prefixo_inc.len()..].contains('/'))
        .collect();
    if incisos.is_empty() {
        return Vec::new();
    }
    let mut datas_marcos: Vec<(i64, RefAto, String)> = Vec::new();
    for inc in &incisos {
        if let Some(evs) = eventos.get(*inc) {
            for e in evs {
                if let Some(d) = e.inicio.dia {
                    if !datas_marcos.iter().any(|(x, _, _)| *x == d) {
                        datas_marcos.push((d, e.ato.clone(), e.edicao.clone()));
                    }
                }
            }
        }
    }
    datas_marcos.sort_by_key(|(d, _, _)| *d);

    let mut regimes = Vec::new();
    for (marco, ato_marco, edicao_marco) in datas_marcos {
        let regras: Vec<_> = incisos
            .iter()
            .filter_map(|inc| {
                regra_de_inciso_escalonado(norma_id, publicacao, eventos, modo, inc, marco)
            })
            .collect();
        if !regras.is_empty() {
            regimes.push(RegimeEscalonado {
                modo,
                desde: marco,
                ato: ato_marco,
                edicao: edicao_marco,
                regras,
            });
        }
    }
    regimes
}

fn data_posterior(a: Option<DataJuridica>, b: Option<DataJuridica>) -> Option<DataJuridica> {
    match (a, b) {
        (None, x) | (x, None) => x,
        (Some(x), Some(y)) => {
            if x.precisao == PrecisaoData::Desconhecido {
                return Some(x);
            }
            if y.precisao == PrecisaoData::Desconhecido {
                return Some(y);
            }
            if y.dia.unwrap_or(i64::MIN) > x.dia.unwrap_or(i64::MIN) {
                Some(y)
            } else {
                Some(x)
            }
        }
    }
}

fn aplicar_clausulas_escalonadas(
    norma_id: &str,
    publicacao: &DataJuridica,
    eventos: &mut BTreeMap<String, Vec<Evento>>,
) {
    let regimes = coletar_regimes_escalonados(norma_id, publicacao, eventos);
    let Some(inicial) = regimes.first() else {
        return;
    };
    let mut ordem_extra = eventos
        .values()
        .flatten()
        .map(|e| e.ordem)
        .max()
        .unwrap_or(0);

    for (cam, evs) in eventos.iter_mut() {
        for e in evs.iter_mut() {
            if e.estado != EstadoDispositivo::Vigente {
                continue;
            }
            let dia_ev = e.inicio.dia.unwrap_or(inicial.desde);
            let regime = regimes
                .iter()
                .rev()
                .find(|r| r.desde <= dia_ev)
                .unwrap_or(inicial);
            let Some(data_reg) = regime.resolver(cam) else {
                continue;
            };
            match regime.modo {
                ModoEscalonado::Vigencia => {
                    if e.ato.norma_id == norma_id
                        && data_reg
                            .dia
                            .is_some_and(|d| e.inicio.dia.is_none_or(|atual| d > atual))
                    {
                        e.inicio = data_reg;
                    }
                }
                ModoEscalonado::Efeitos => {
                    if e.ato.norma_id == norma_id {
                        e.efeitos = Some(data_reg);
                    } else {
                        e.efeitos = data_posterior(e.efeitos.clone(), Some(data_reg));
                    }
                }
            }
        }
        for par in regimes.windows(2) {
            let (ant, prox) = (&par[0], &par[1]);
            if prox.modo != ModoEscalonado::Efeitos {
                continue;
            }
            let d_ant = ant.resolver(cam);
            let d_prox = prox.resolver(cam);
            if d_ant.as_ref().and_then(|d| d.dia) == d_prox.as_ref().and_then(|d| d.dia) {
                continue;
            }
            let Some(d_novo) = d_prox else {
                continue;
            };
            let ja_tem_no_marco = evs.iter().any(|e| e.inicio.dia == Some(prox.desde));
            if ja_tem_no_marco {
                continue;
            }
            let ultimo_antes = evs
                .iter()
                .filter(|e| e.inicio.dia.is_some_and(|d| d < prox.desde))
                .max_by_key(|e| (e.inicio.dia.unwrap_or(i64::MIN), e.ordem))
                .cloned();
            if let Some(mut base) = ultimo_antes {
                if base.estado == EstadoDispositivo::Vigente {
                    ordem_extra += 1;
                    base.inicio = DataJuridica::exata(
                        prox.desde,
                        "alteracao-clausula-efeitos",
                        Some(nucleo::iso(prox.desde)),
                        Some(prox.ato.rotulo.clone()),
                    );
                    base.efeitos = Some(d_novo);
                    base.ato = prox.ato.clone();
                    base.ato.tipo_ato = "alteracao-efeitos".into();
                    base.fonte = FonteEvidencia::InstrucaoAlteracao;
                    base.edicao.clone_from(&prox.edicao);
                    base.confianca = Confianca::Alta;
                    base.ordem = ordem_extra;
                    evs.push(base);
                }
            }
        }
    }
}

fn datas_artigo_modificador(
    eventos_mod: &BTreeMap<String, Vec<Evento>>,
    regra_mod: &RegraVigencia,
    artigo_pl: Option<&str>,
) -> (DataJuridica, Option<DataJuridica>) {
    if let Some(num) = artigo_pl {
        let cam = format!("art:{num}");
        if let Some(ev) = eventos_mod.get(&cam).and_then(|v| v.first()) {
            return (ev.inicio.clone(), ev.efeitos.clone());
        }
    }
    (regra_mod.inicio.clone(), regra_mod.efeitos.clone())
}

struct NormaModificadora {
    norma_id: String,
    regra: RegraVigencia,
    instrucoes: Vec<instrucoes::Instrucao>,
    eventos: BTreeMap<String, Vec<Evento>>,
}

fn propagar_revogacao_filhos(
    evs_alvo: &mut BTreeMap<String, Vec<Evento>>,
    raizes: &[String],
    mod_id: &str,
    inst: &instrucoes::Instrucao,
    inicio: &DataJuridica,
    efeitos: Option<&DataJuridica>,
    ordem: &mut usize,
) -> bool {
    let mut alterou = false;
    for raiz_rev in raizes {
        let prefixo = format!("{raiz_rev}/");
        let filhos: Vec<String> = evs_alvo
            .keys()
            .filter(|k| k.starts_with(&prefixo))
            .cloned()
            .collect();
        for filho in filhos {
            let ja_existe = evs_alvo.get(&filho).is_some_and(|v| {
                v.iter()
                    .any(|e| e.ato.norma_id == mod_id && e.estado == EstadoDispositivo::Revogado)
            });
            if !ja_existe {
                *ordem += 1;
                evs_alvo.entry(filho).or_default().push(Evento {
                    estado: EstadoDispositivo::Revogado,
                    redacao: None,
                    inicio: inicio.clone(),
                    efeitos: efeitos.cloned(),
                    ato: RefAto {
                        norma_id: mod_id.into(),
                        rotulo: mod_id.into(),
                        dispositivo: inst.artigo_pl.clone(),
                        tipo_ato: "revogacao".into(),
                    },
                    fonte: FonteEvidencia::InstrucaoAlteracao,
                    edicao: mod_id.into(),
                    confianca: Confianca::Alta,
                    linha: inst.linha,
                    ordem: *ordem,
                });
                alterou = true;
            }
        }
    }
    alterou
}

fn aplicar_instrucoes_entre_normas(
    modificadores: &[NormaModificadora],
    alvos_originais: &HashSet<String>,
    eventos_por_norma: &mut BTreeMap<String, BTreeMap<String, Vec<Evento>>>,
) -> HashSet<String> {
    let mut modificadas = HashSet::new();
    for m in modificadores {
        let mod_id = &m.norma_id;
        for inst in &m.instrucoes {
            for (alvo_id, evs_alvo) in eventos_por_norma.iter_mut() {
                if alvo_id == mod_id
                    || !alvos_originais.contains(alvo_id)
                    || !instrucoes::alvo_casa_norma_id(alvo_id, &inst.alvo)
                {
                    continue;
                }
                let (inicio, efeitos) =
                    datas_artigo_modificador(&m.eventos, &m.regra, inst.artigo_pl.as_deref());
                let mut ordem = evs_alvo
                    .values()
                    .flatten()
                    .map(|e| e.ordem)
                    .max()
                    .unwrap_or(0);
                let mut caminhos_revogados_raiz = Vec::new();
                for d in &inst.dispositivos {
                    if d.reticencias || d.caminho == "integral" {
                        continue;
                    }
                    let rev_em_texto = RE_SO_REVOGADO.is_match(d.texto.trim());
                    let estado = match inst.operacao {
                        instrucoes::OperacaoInstrucao::Revogacao => EstadoDispositivo::Revogado,
                        _ if d.vetado => EstadoDispositivo::Vetado,
                        _ if rev_em_texto => EstadoDispositivo::Revogado,
                        _ => EstadoDispositivo::Vigente,
                    };
                    let redacao = (estado == EstadoDispositivo::Vigente).then(|| d.texto.clone());
                    let tipo_ato = match estado {
                        EstadoDispositivo::Revogado => "revogacao",
                        _ => match inst.operacao {
                            instrucoes::OperacaoInstrucao::Acrescimo => "inclusao",
                            instrucoes::OperacaoInstrucao::NovaRedacao => "nova_redacao",
                            _ => "alteracao",
                        },
                    };
                    let ja_existe = evs_alvo.get(&d.caminho).is_some_and(|v| {
                        v.iter()
                            .any(|e| e.ato.norma_id == *mod_id && e.estado == estado)
                    });
                    if !ja_existe {
                        ordem += 1;
                        evs_alvo.entry(d.caminho.clone()).or_default().push(Evento {
                            estado: estado.clone(),
                            redacao,
                            inicio: inicio.clone(),
                            efeitos: efeitos.clone(),
                            ato: RefAto {
                                norma_id: mod_id.clone(),
                                rotulo: mod_id.clone(),
                                dispositivo: inst.artigo_pl.clone(),
                                tipo_ato: tipo_ato.into(),
                            },
                            fonte: FonteEvidencia::InstrucaoAlteracao,
                            edicao: mod_id.clone(),
                            confianca: Confianca::Alta,
                            linha: d.linha,
                            ordem,
                        });
                        modificadas.insert(alvo_id.clone());
                    }
                    if estado == EstadoDispositivo::Revogado && !d.caminho.contains('/') {
                        caminhos_revogados_raiz.push(d.caminho.clone());
                    }
                }
                if propagar_revogacao_filhos(
                    evs_alvo,
                    &caminhos_revogados_raiz,
                    mod_id,
                    inst,
                    &inicio,
                    efeitos.as_ref(),
                    &mut ordem,
                ) {
                    modificadas.insert(alvo_id.clone());
                }
            }
        }
    }
    modificadas
}

fn construir_normas_com_indice(root: &Path, normas: &[String], indice: &mut IndiceAtos) -> Grafo {
    let mut versoes = Vec::new();
    let mut divergencias = Vec::new();
    let mut metas = Vec::new();
    let mut eventos_por_norma: BTreeMap<String, BTreeMap<String, Vec<Evento>>> = BTreeMap::new();
    let mut regras_por_norma: HashMap<String, RegraVigencia> = HashMap::new();
    let mut alvos_originais: HashSet<String> = HashSet::new();
    let mut modificadores = Vec::new();

    for norma_id in normas {
        let paths = fontes_da_norma(root, norma_id);
        let fontes: Vec<_> = paths.iter().filter_map(|p| carregar_fonte(p)).collect();
        if fontes.is_empty() {
            continue;
        }
        if fontes.iter().all(|f| f.edicao_tipo == "original") {
            alvos_originais.insert(norma_id.clone());
        }
        for p in &paths {
            if let Some(f) = fonte_cache(p) {
                metas.push(f);
            }
        }
        let regra_prim = fontes[0].regra.clone();
        let (mut eventos, mut divs) = coletar_eventos(&fontes, indice);
        divergencias.append(&mut divs);
        aplicar_clausulas_escalonadas(norma_id, &regra_prim.publicacao, &mut eventos);
        let insts: Vec<instrucoes::Instrucao> = paths
            .first()
            .and_then(|p| fs::read_to_string(p).ok())
            .map(|t| instrucoes::extrair(&t))
            .unwrap_or_default();
        if !insts.is_empty() {
            modificadores.push(NormaModificadora {
                norma_id: norma_id.clone(),
                regra: regra_prim.clone(),
                instrucoes: insts,
                eventos: eventos.clone(),
            });
        }
        regras_por_norma.insert(norma_id.clone(), regra_prim);
        eventos_por_norma.insert(norma_id.clone(), eventos);
    }

    let modificadas =
        aplicar_instrucoes_entre_normas(&modificadores, &alvos_originais, &mut eventos_por_norma);
    for norma_id in modificadas {
        if let (Some(regra), Some(evs)) = (
            regras_por_norma.get(&norma_id),
            eventos_por_norma.get_mut(&norma_id),
        ) {
            aplicar_clausulas_escalonadas(&norma_id, &regra.publicacao, evs);
        }
    }

    for (norma_id, eventos) in eventos_por_norma {
        versoes.extend(construir_versoes(&norma_id, eventos));
    }
    aplicar_revogacoes_diferidas(&mut versoes);
    Grafo {
        versoes,
        divergencias,
        fontes: metas,
    }
}

pub fn construir_normas(root: &Path, normas: &[String]) -> Grafo {
    let mut indice = IndiceAtos::novo(root);
    construir_normas_com_indice(root, normas, &mut indice)
}

pub fn construir_piloto(root: &Path) -> Grafo {
    let pilotos = fontes_piloto(root);
    let normas: Vec<String> = pilotos.keys().cloned().collect();
    construir_normas(root, &normas)
}

fn escrever_jsonl<T: Serialize>(path: &Path, itens: &[T]) -> std::io::Result<()> {
    let mut w = std::io::BufWriter::new(fs::File::create(path)?);
    for x in itens {
        writeln!(
            w,
            "{}",
            serde_json::to_string(x).map_err(std::io::Error::other)?
        )?;
    }
    Ok(())
}

fn ler_jsonl<T: for<'de> Deserialize<'de>>(path: &Path) -> std::io::Result<Vec<T>> {
    let f = BufReader::new(fs::File::open(path)?);
    let mut out = Vec::new();
    for linha in f.lines() {
        let linha = linha?;
        if !linha.trim().is_empty() {
            out.push(serde_json::from_str(&linha).map_err(std::io::Error::other)?);
        }
    }
    Ok(out)
}

pub fn gravar(grafo: &Grafo, dir: &Path) -> std::io::Result<()> {
    fs::create_dir_all(dir)?;
    fs::write(dir.join("formato-v5"), b"5\n")?;
    escrever_jsonl(&dir.join("grafo-versoes.jsonl"), &grafo.versoes)?;
    escrever_jsonl(&dir.join("grafo-divergencias.jsonl"), &grafo.divergencias)?;
    escrever_jsonl(&dir.join("grafo-fontes.jsonl"), &grafo.fontes)?;
    fs::write(dir.join("grafo-mps.hash"), hash64(MPS_JSONL))?;
    Ok(())
}

pub fn carregar(dir: &Path) -> std::io::Result<Grafo> {
    if !dir.join("formato-v5").is_file() {
        return Err(std::io::Error::other("cache de formato anterior"));
    }
    let hash_mps = hash64(MPS_JSONL);
    if fs::read_to_string(dir.join("grafo-mps.hash"))
        .ok()
        .as_deref()
        != Some(hash_mps.as_str())
    {
        return Err(std::io::Error::other("tabela de MPs alterada"));
    }
    Ok(Grafo {
        versoes: ler_jsonl(&dir.join("grafo-versoes.jsonl"))?,
        divergencias: ler_jsonl(&dir.join("grafo-divergencias.jsonl")).unwrap_or_default(),
        fontes: ler_jsonl(&dir.join("grafo-fontes.jsonl")).unwrap_or_default(),
    })
}

fn fontes_frescas(grafo: &Grafo) -> bool {
    !grafo.versoes.is_empty()
        && grafo.fontes.iter().all(|f| {
            fonte_cache(Path::new(&f.path)).is_some_and(|a| a.len == f.len && a.mtime == f.mtime)
        })
}

pub fn carregar_ou_construir(root: &Path, dir: &Path) -> Grafo {
    if let Ok(g) = carregar(dir) {
        if fontes_frescas(&g) {
            return g;
        }
    }
    let g = construir_piloto(root);
    let _ = gravar(&g, dir);
    g
}

fn absorver(destino: &mut Grafo, origem: Grafo) {
    destino.versoes.extend(origem.versoes);
    destino.divergencias.extend(origem.divergencias);
    destino.fontes.extend(origem.fontes);
}

fn grafo_da_norma(g: &Grafo, norma: &str) -> Grafo {
    Grafo {
        versoes: g
            .versoes
            .iter()
            .filter(|v| v.norma_id == norma)
            .cloned()
            .collect(),
        divergencias: g
            .divergencias
            .iter()
            .filter(|d| d.norma_id == norma)
            .cloned()
            .collect(),
        fontes: g.fontes.clone(),
    }
}

pub fn carregar_ou_construir_normas(root: &Path, dir: &Path, normas: &[String]) -> Grafo {
    let mut out = Grafo {
        versoes: Vec::new(),
        divergencias: Vec::new(),
        fontes: Vec::new(),
    };
    if let Ok(g) = carregar(dir) {
        if fontes_frescas(&g) {
            absorver(&mut out, g);
        }
    }
    let presentes: HashSet<String> = out.versoes.iter().map(|v| v.norma_id.clone()).collect();
    let mut faltam = Vec::new();
    for norma in normas {
        if presentes.contains(norma) {
            continue;
        }
        let nd = dir.join("normas").join(norma);
        let mut ok = false;
        if let Ok(g) = carregar(&nd) {
            if fontes_frescas(&g) {
                absorver(&mut out, g);
                ok = true;
            }
        }
        if !ok {
            faltam.push(norma.clone());
        }
    }
    if !faltam.is_empty() {
        let pilotos = fontes_piloto(root);
        let mut a_construir = faltam.clone();
        if faltam.iter().any(|n| pilotos.contains_key(n)) {
            for p in pilotos.keys() {
                if !a_construir.contains(p) {
                    a_construir.push(p.clone());
                }
            }
        }
        let construido = construir_normas(root, &a_construir);
        for norma in &faltam {
            let parcial = grafo_da_norma(&construido, norma);
            if !parcial.versoes.is_empty() {
                let _ = gravar(&parcial, &dir.join("normas").join(norma));
                absorver(&mut out, parcial);
            }
        }
    }
    out.fontes.sort_by(|a, b| a.path.cmp(&b.path));
    out.fontes.dedup_by(|a, b| a.path == b.path);
    out
}

fn cabe(v: &VersaoDispositivo, z: i64) -> bool {
    let fim = v.vigencia_fim.as_ref().and_then(|f| f.dia);
    v.vigencia_inicio.dia.map_or_else(
        || fim.is_none_or(|f| z < f),
        |ini| nucleo::em_intervalo_half_open(ini, fim, z),
    )
}

fn revogacao_explicita_anterior(v: &VersaoDispositivo, z: i64) -> bool {
    // Versões revogadas fora de `InstrucaoAlteracao` só nascem de nota
    // operacional de revogação na linha do próprio dispositivo.
    let nota = v.fonte != FonteEvidencia::InstrucaoAlteracao;
    let ato_resolvido = v.ato_origem.tipo_ato == "revogacao";
    let data_da_nota = v.vigencia_inicio.origem == "literal-anotacao";
    let ini = &v.vigencia_inicio;
    v.estado == EstadoDispositivo::Revogado
        && nota
        && (ato_resolvido || data_da_nota)
        && ini.precisao == PrecisaoData::Exata
        && !ini.origem.contains("fallback")
        && ini.dia.is_some_and(|d| d < z)
}

fn prioridade_consulta(v: &VersaoDispositivo) -> (u8, u8, i64) {
    let conf = match v.confianca {
        Confianca::Alta => 0,
        Confianca::Media => 1,
        Confianca::Baixa => 2,
    };
    (
        prioridade_fonte(&v.fonte),
        conf,
        v.vigencia_inicio.dia.unwrap_or(i64::MIN).saturating_neg(),
    )
}

impl Grafo {
    pub fn normas(&self) -> BTreeMap<String, usize> {
        let mut m = BTreeMap::new();
        for v in &self.versoes {
            *m.entry(v.norma_id.clone()).or_insert(0) += 1;
        }
        m
    }

    pub fn versoes_do(&self, norma: &str, caminho: &str) -> Vec<&VersaoDispositivo> {
        self.versoes
            .iter()
            .filter(|v| v.norma_id == norma && v.caminho == caminho)
            .collect()
    }

    /// Versão revogada do dispositivo que vale em `z` e que vem de nota
    /// explícita no texto do acervo ("(Revogado pela Lei nº X, de ...)"),
    /// com data exata do ato revogador (resolvida pelo índice de atos e por
    /// `vigencia`, ou lida na própria nota) estritamente anterior a `z`.
    /// Fallbacks, datas estimadas ou só com ano não contam.
    pub fn revogacao_por_nota(
        &self,
        norma: &str,
        caminho: &str,
        z: i64,
    ) -> Option<&VersaoDispositivo> {
        let mut ativas: Vec<_> = self
            .versoes_do(norma, caminho)
            .into_iter()
            .filter(|v| cabe(v, z))
            .collect();
        ativas.sort_by_key(|v| prioridade_consulta(v));
        if ativas.first()?.estado != EstadoDispositivo::Revogado {
            return None;
        }
        ativas
            .into_iter()
            .find(|v| revogacao_explicita_anterior(v, z))
    }

    #[expect(
        clippy::too_many_lines,
        reason = "monta a resposta da consulta campo a campo, com cada estado de vigência tratado em sequência"
    )]
    pub fn consultar(&self, norma: &str, caminho: &str, z: i64) -> ConsultaTexto {
        let data = nucleo::iso(z);
        let id = format!("{norma}#{caminho}");
        let mut alertas = vec!["nao-modela-revogacao-tacita".to_string()];
        let vers = self.versoes_do(norma, caminho);
        if vers.is_empty() {
            return ConsultaTexto {
                norma_id: norma.into(),
                dispositivo_id: id,
                data_consulta: data,
                estado: "dispositivo-desconhecido-no-grafo".into(),
                redacao: None,
                ato_origem: None,
                vigencia_inicio: None,
                vigencia_fim: None,
                efeitos_inicio: None,
                fonte: None,
                confianca: None,
                proveniencia: None,
                alertas,
                produz_efeitos: None,
                vigencia_certificada: false,
            };
        }
        let mut ativas: Vec<_> = vers.iter().copied().filter(|v| cabe(v, z)).collect();
        ativas.sort_by_key(|v| prioridade_consulta(v));
        if let Some(v) = ativas.first() {
            if v.vigencia_inicio.origem.contains("fallback")
                || v.vigencia_inicio.precisao != PrecisaoData::Exata
            {
                alertas.push(format!("data-inicio-{}", v.vigencia_inicio.origem));
            }
            let produz_efeitos = if v.estado == EstadoDispositivo::Vigente {
                match &v.efeitos_inicio {
                    Some(e) if e.precisao == PrecisaoData::Desconhecido => {
                        alertas.push(format!("efeitos-{}", e.origem));
                        None
                    }
                    opt => {
                        let ef_dia = opt.as_ref().and_then(|e| e.dia);
                        let fim_dia = v.vigencia_fim.as_ref().and_then(|f| f.dia);
                        let pe = v.vigencia_inicio.dia.map_or_else(
                            || ef_dia.is_none_or(|e| z >= e),
                            |ini| nucleo::produz_efeitos_em(ini, fim_dia, ef_dia, z),
                        );
                        if !pe {
                            alertas.push("vigente-sem-efeitos-na-data".into());
                        }
                        Some(pe)
                    }
                }
            } else {
                None
            };
            let estado = match v.estado {
                EstadoDispositivo::Vigente => "vigente",
                EstadoDispositivo::Revogado => "revogado",
                EstadoDispositivo::Vetado => "vetado",
                EstadoDispositivo::CaducadoMp => "caducado-mp",
                EstadoDispositivo::Renumerado => "renumerado",
            };
            let meta = if v.estado == EstadoDispositivo::Vigente {
                v
            } else {
                vers.iter()
                    .copied()
                    .filter(|x| {
                        x.estado == EstadoDispositivo::Vigente
                            && x.vigencia_inicio.dia.is_some_and(|i| i <= z)
                    })
                    .max_by_key(|x| {
                        x.vigencia_fim
                            .as_ref()
                            .and_then(|f| f.dia)
                            .or(x.vigencia_inicio.dia)
                            .unwrap_or(i64::MIN)
                    })
                    .unwrap_or(v)
            };
            return ConsultaTexto {
                norma_id: norma.into(),
                dispositivo_id: id,
                data_consulta: data,
                estado: estado.into(),
                redacao: v.redacao.clone(),
                ato_origem: Some(meta.ato_origem.clone()),
                vigencia_inicio: Some(meta.vigencia_inicio.clone()),
                vigencia_fim: meta.vigencia_fim.clone(),
                efeitos_inicio: meta.efeitos_inicio.clone(),
                fonte: Some(meta.fonte.clone()),
                confianca: Some(meta.confianca.clone()),
                proveniencia: Some(format!("{}:linha {}", meta.edicao_origem, meta.linha_fonte)),
                alertas,
                produz_efeitos,
                vigencia_certificada: false,
            };
        }
        let primeiro = vers.iter().filter_map(|v| v.vigencia_inicio.dia).min();
        let ultimas_revogadas = vers.iter().rev().find(|v| {
            matches!(
                v.estado,
                EstadoDispositivo::Revogado | EstadoDispositivo::Vetado
            )
        });
        let encerrada_por_revogacao = vers.iter().any(|v| {
            v.ato_termino
                .as_ref()
                .is_some_and(|a| a.tipo_ato == "revogado")
                && v.vigencia_fim
                    .as_ref()
                    .and_then(|f| f.dia)
                    .is_some_and(|f| f <= z)
        });
        let encerramento_mp = |origem: &str| {
            vers.iter().any(|v| {
                v.vigencia_fim
                    .as_ref()
                    .is_some_and(|f| f.origem == origem && f.dia.is_some_and(|f| f <= z))
            })
        };
        let estado = if primeiro.is_some_and(|i| z < i) {
            "inexistente-na-data"
        } else if ultimas_revogadas.is_some_and(|v| v.estado == EstadoDispositivo::Vetado) {
            "vetado"
        } else if ultimas_revogadas.is_some()
            || encerrada_por_revogacao
            || encerramento_mp("rejeicao-mp")
        {
            "revogado"
        } else if encerramento_mp("caducidade-mp-adc") {
            "caducado-mp"
        } else {
            "desconhecido"
        };
        alertas.push("fora-dos-intervalos-comprobatórios-extraídos".into());
        let anterior = vers
            .iter()
            .filter(|v| {
                v.vigencia_inicio.dia.is_some_and(|i| i <= z)
                    || v.vigencia_fim
                        .as_ref()
                        .and_then(|f| f.dia)
                        .is_some_and(|f| f <= z)
            })
            .max_by_key(|v| {
                v.vigencia_fim
                    .as_ref()
                    .and_then(|f| f.dia)
                    .or(v.vigencia_inicio.dia)
                    .unwrap_or(i64::MIN)
            });
        ConsultaTexto {
            norma_id: norma.into(),
            dispositivo_id: id,
            data_consulta: data,
            estado: estado.into(),
            redacao: None,
            ato_origem: anterior.map(|v| v.ato_origem.clone()),
            vigencia_inicio: anterior.map(|v| v.vigencia_inicio.clone()),
            vigencia_fim: anterior.and_then(|v| v.vigencia_fim.clone()),
            efeitos_inicio: anterior.and_then(|v| v.efeitos_inicio.clone()),
            fonte: anterior.map(|v| v.fonte.clone()),
            confianca: anterior.map(|v| v.confianca.clone()),
            proveniencia: anterior.map(|v| format!("{}:linha {}", v.edicao_origem, v.linha_fonte)),
            alertas,
            produz_efeitos: None,
            vigencia_certificada: false,
        }
    }

    pub fn snapshot(
        &self,
        norma: &str,
        z: i64,
    ) -> (BTreeMap<String, VersaoDispositivo>, HashSet<String>) {
        let mut vigentes = BTreeMap::new();
        let mut historicos = HashSet::new();
        let mut cams: BTreeMap<&str, Vec<&VersaoDispositivo>> = BTreeMap::new();
        for v in self.versoes.iter().filter(|v| v.norma_id == norma) {
            if matches!(
                v.estado,
                EstadoDispositivo::Revogado | EstadoDispositivo::Vetado
            ) && v.vigencia_inicio.dia.is_some_and(|i| i <= z)
            {
                historicos.insert(v.caminho.clone());
            }
            cams.entry(v.caminho.as_str()).or_default().push(v);
        }
        for (cam, vs) in cams {
            let mut ativas: Vec<_> = vs.into_iter().filter(|v| cabe(v, z)).collect();
            ativas.sort_by_key(|v| prioridade_consulta(v));
            if let Some(v) = ativas.first() {
                if v.estado == EstadoDispositivo::Vigente {
                    vigentes.insert(cam.to_string(), (*v).clone());
                }
            }
        }
        (vigentes, historicos)
    }
}

pub fn caminho_consulta(s: &str) -> String {
    let t = s.trim();
    if t.contains(':') {
        return t.into();
    }
    let limpo = t
        .replace("artigo", "art.")
        .replace("Artigo", "art.")
        .replace("Art.", "art.");
    let limpo = limpo.replace("§", "§ ").replace(',', " ");
    let partes: Vec<_> = limpo.split_whitespace().collect();
    let mut out = String::new();
    let mut i = 0;
    while i < partes.len() {
        if partes[i] == "art." && i + 1 < partes.len() {
            out = format!("art:{}", partes[i + 1].trim_end_matches('.'));
            i += 2;
        } else if partes[i] == "§" && i + 1 < partes.len() {
            out.push_str("/par:");
            out.push_str(partes[i + 1].trim_end_matches(['º', '°', '.']));
            i += 2;
        } else if partes[i].eq_ignore_ascii_case("parágrafo")
            && i + 1 < partes.len()
            && partes[i + 1].eq_ignore_ascii_case("único")
        {
            out += "/par:unico";
            i += 2;
        } else {
            i += 1;
        }
    }
    if out.is_empty() {
        t.into()
    } else {
        out
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn normalizacao_tipografica() {
        assert_eq!(
            normalizar_redacao("Art. 10 – “X”  "),
            normalizar_redacao("art. 10 - \"x\"")
        );
    }

    #[test]
    fn caminho_legivel() {
        assert_eq!(caminho_consulta("art:79/par:1"), "art:79/par:1");
        assert_eq!(caminho_consulta("Art. 79, § 1º"), "art:79/par:1");
        assert_eq!(
            caminho_consulta("Art. 79, parágrafo único"),
            "art:79/par:unico"
        );
    }

    #[test]
    fn snapshot_com_data_desconhecida_nao_transborda() {
        let g = Grafo {
            versoes: vec![VersaoDispositivo {
                versao_id: "v".into(),
                norma_id: "n".into(),
                dispositivo_id: "n#art:1".into(),
                caminho: "art:1".into(),
                estado: EstadoDispositivo::Vigente,
                redacao: Some("Art. 1º Teste.".into()),
                redacao_hash: None,
                vigencia_inicio: DataJuridica::desconhecida("teste"),
                vigencia_fim: None,
                efeitos_inicio: None,
                ato_origem: RefAto {
                    norma_id: "n".into(),
                    rotulo: "teste".into(),
                    dispositivo: None,
                    tipo_ato: "original".into(),
                },
                ato_termino: None,
                renumerado_de: None,
                fonte: FonteEvidencia::TextoOriginal,
                edicao_origem: "teste".into(),
                confianca: Confianca::Baixa,
                linha_fonte: 1,
            }],
            divergencias: Vec::new(),
            fontes: Vec::new(),
        };
        let (vigentes, _) = g.snapshot("n", nucleo::dias(2025, 12, 1));
        assert!(vigentes.contains_key("art:1"));
    }
    fn versao(
        estado: EstadoDispositivo,
        inicio: DataJuridica,
        fim: Option<DataJuridica>,
        fonte: FonteEvidencia,
        tipo_ato: &str,
    ) -> VersaoDispositivo {
        VersaoDispositivo {
            versao_id: "v".into(),
            norma_id: "n".into(),
            dispositivo_id: "n#art:5".into(),
            caminho: "art:5".into(),
            estado,
            redacao: None,
            redacao_hash: None,
            vigencia_inicio: inicio,
            vigencia_fim: fim,
            efeitos_inicio: None,
            ato_origem: RefAto {
                norma_id: "r".into(),
                rotulo: "Lei nº 2, de 2000".into(),
                dispositivo: None,
                tipo_ato: tipo_ato.into(),
            },
            ato_termino: None,
            renumerado_de: None,
            fonte,
            edicao_origem: "teste".into(),
            confianca: Confianca::Media,
            linha_fonte: 1,
        }
    }

    fn grafo_revogado(revogacao: VersaoDispositivo) -> Grafo {
        let d0 = nucleo::dias(1990, 1, 1);
        let fim = revogacao.vigencia_inicio.clone();
        Grafo {
            versoes: vec![
                versao(
                    EstadoDispositivo::Vigente,
                    DataJuridica::exata(d0, "dou-publicacao", None, None),
                    Some(fim),
                    FonteEvidencia::AnotacaoPlanalto,
                    "original",
                ),
                revogacao,
            ],
            divergencias: Vec::new(),
            fontes: Vec::new(),
        }
    }

    #[test]
    fn revogacao_por_nota_exige_nota_data_exata_e_anterioridade() {
        let d = nucleo::dias(2000, 3, 1);
        let rev = |inicio: DataJuridica, fonte: FonteEvidencia, tipo: &str| {
            versao(EstadoDispositivo::Revogado, inicio, None, fonte, tipo)
        };
        let exata = DataJuridica::exata(d, "dou-publicacao", None, None);
        let g = grafo_revogado(rev(
            exata.clone(),
            FonteEvidencia::AnotacaoPlanalto,
            "revogacao",
        ));
        assert!(g.revogacao_por_nota("n", "art:5", d + 1).is_some());
        assert!(
            g.revogacao_por_nota("n", "art:5", d).is_none(),
            "revogação no mesmo dia da redação remetente não é anterior"
        );
        let literal = DataJuridica::exata(d, "literal-anotacao", None, None);
        let g = grafo_revogado(rev(literal, FonteEvidencia::AnotacaoCamara, "alteracao"));
        assert!(g.revogacao_por_nota("n", "art:5", d + 1).is_some());
        let g = grafo_revogado(rev(
            DataJuridica::exata(d, "data-sancao-fallback", None, None),
            FonteEvidencia::AnotacaoPlanalto,
            "revogacao",
        ));
        assert!(g.revogacao_por_nota("n", "art:5", d + 1).is_none());
        let mut ano = exata.clone();
        ano.precisao = PrecisaoData::Ano;
        let g = grafo_revogado(rev(ano, FonteEvidencia::AnotacaoPlanalto, "revogacao"));
        assert!(g.revogacao_por_nota("n", "art:5", d + 1).is_none());
        let g = grafo_revogado(rev(exata, FonteEvidencia::InstrucaoAlteracao, "revogacao"));
        assert!(
            g.revogacao_por_nota("n", "art:5", d + 1).is_none(),
            "sem nota no texto do alvo não há alta"
        );
    }

    fn mp(numero: &str, ano: u32) -> crate::anotacoes::AtoCitado {
        crate::anotacoes::AtoCitado {
            tipo: "medida-provisoria".into(),
            numero: numero.into(),
            ano: Some(ano),
            data: None,
            bruto: format!("Medida Provisória nº {numero}, de {ano}"),
        }
    }

    #[test]
    fn tabela_mp_fecha_1166_e_1167_nas_datas_dos_atos_declaratorios() {
        let (z1166, origem1166, fonte1166) = termino_mp(&mp("1166", 2023)).unwrap();
        assert_eq!(z1166, nucleo::dias(2023, 7, 21));
        assert_eq!(origem1166, "caducidade-mp-adc");
        assert!(fonte1166.contains("ADC nº 50"));
        let (z1167, _, fonte1167) = termino_mp(&mp("1167", 2023)).unwrap();
        assert_eq!(z1167, nucleo::dias(2023, 7, 29));
        assert!(fonte1167.contains("ADC nº 51"));
    }

    #[test]
    fn tabela_mp_reconhece_conversao_em_lei() {
        let (mp, z) = conversao_mp("869", 2018).unwrap();
        assert_eq!(mp.desfecho.lei_numero.as_deref(), Some("13853"));
        assert_eq!(z, nucleo::dias(2019, 7, 8));
    }

    #[test]
    fn tabela_mp_reconhece_rejeicao() {
        let (z, origem, _) = termino_mp(&mp("1045", 2021)).unwrap();
        assert_eq!(origem, "rejeicao-mp");
        assert_eq!(z, nucleo::dias(2021, 9, 23));
    }

    #[test]
    fn tabela_mp_tem_fonte_em_todas_as_linhas() {
        assert!(MPS.len() >= 1400);
        assert!(MPS
            .iter()
            .all(|m| !m.fonte.is_empty() && !m.fonte_tramitacoes.is_empty()));
    }

    #[test]
    fn reforma_tributaria_ec132_em_datas_marco() {
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
        let ec132 = "br-federal-emenda-constitucional-2023-12-20-132";
        let g = construir_normas(&root, &[ec132.into()]);
        let estado = |cam: &str, a: i64, m: i64, d: i64| {
            g.consultar(ec132, cam, nucleo::dias(a, m, d)).estado
        };
        assert_eq!(estado("art:1", 2023, 12, 20), "inexistente-na-data");
        assert_eq!(estado("art:1", 2023, 12, 21), "vigente");
        assert_eq!(estado("art:3", 2026, 1, 1), "inexistente-na-data");
        assert_eq!(estado("art:3", 2027, 1, 1), "vigente");
        assert_eq!(estado("art:11", 2026, 1, 14), "inexistente-na-data");
        assert_eq!(estado("art:11", 2027, 1, 1), "vigente");
        assert_eq!(estado("art:4", 2029, 1, 1), "inexistente-na-data");
        assert_eq!(estado("art:4", 2033, 1, 1), "vigente");
        assert_eq!(estado("art:5", 2029, 1, 1), "inexistente-na-data");
        assert_eq!(estado("art:5", 2033, 1, 1), "vigente");
    }

    #[test]
    fn reforma_tributaria_lc214_em_datas_marco() {
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
        let lc214 = "br-federal-lei-complementar-2025-01-16-214";
        let lc227 = "br-federal-lei-complementar-2026-01-13-227";
        let g = construir_normas(&root, &[lc214.into(), lc227.into()]);
        let efeitos = |cam: &str, a: i64, m: i64, d: i64| {
            g.consultar(lc214, cam, nucleo::dias(a, m, d))
                .produz_efeitos
        };

        assert_eq!(
            g.consultar(lc214, "art:1", nucleo::dias(2025, 1, 15))
                .estado,
            "inexistente-na-data"
        );
        let art1_2025 = g.consultar(lc214, "art:1", nucleo::dias(2025, 1, 16));
        assert_eq!(art1_2025.estado, "vigente");
        assert_eq!(art1_2025.produz_efeitos, Some(false));
        assert!(art1_2025
            .alertas
            .iter()
            .any(|a| a == "vigente-sem-efeitos-na-data"));
        assert_eq!(
            art1_2025
                .efeitos_inicio
                .as_ref()
                .and_then(|e| e.data.as_deref()),
            Some("2026-01-01")
        );
        assert_eq!(efeitos("art:1", 2026, 1, 1), Some(true));

        let art480_2025 = g.consultar(lc214, "art:480", nucleo::dias(2025, 1, 16));
        assert_eq!(art480_2025.produz_efeitos, Some(true));
        assert_eq!(
            art480_2025
                .efeitos_inicio
                .as_ref()
                .and_then(|e| e.data.as_deref()),
            Some("2025-01-01")
        );

        let art537_jan = g.consultar(lc214, "art:537", nucleo::dias(2025, 1, 16));
        assert_eq!(art537_jan.produz_efeitos, Some(false));
        assert_eq!(
            art537_jan
                .efeitos_inicio
                .as_ref()
                .and_then(|e| e.data.as_deref()),
            Some("2025-05-01")
        );
        assert_eq!(efeitos("art:537", 2025, 5, 1), Some(true));

        assert_eq!(efeitos("art:542", 2026, 1, 14), Some(false));
        assert_eq!(efeitos("art:542", 2027, 1, 1), Some(true));
        assert_eq!(efeitos("art:450", 2027, 1, 1), Some(true));
        assert_eq!(efeitos("art:450/par:1", 2027, 1, 1), Some(false));
        assert_eq!(efeitos("art:450/par:1", 2029, 1, 1), Some(true));
        assert_eq!(efeitos("art:446", 2027, 1, 1), Some(false));
        assert_eq!(efeitos("art:446", 2029, 1, 1), Some(true));
        assert_eq!(efeitos("art:543", 2029, 1, 1), Some(false));
        assert_eq!(efeitos("art:543", 2033, 1, 1), Some(true));
    }

    #[test]
    fn reforma_tributaria_lc227_alteracoes_revogacoes_e_efeitos() {
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
        let lc214 = "br-federal-lei-complementar-2025-01-16-214";
        let lc227 = "br-federal-lei-complementar-2026-01-13-227";
        let g = construir_normas(&root, &[lc214.into(), lc227.into()]);

        let d2026_01_01 = nucleo::dias(2026, 1, 1);
        let d2026_01_14 = nucleo::dias(2026, 1, 14);
        let d2027_01_01 = nucleo::dias(2027, 1, 1);

        assert_eq!(
            g.consultar(lc214, "art:348/par:3", d2026_01_01).estado,
            "inexistente-na-data"
        );
        let art348_p3 = g.consultar(lc214, "art:348/par:3", d2026_01_14);
        assert_eq!(art348_p3.estado, "vigente");
        assert_eq!(art348_p3.produz_efeitos, Some(true));
        assert!(art348_p3
            .redacao
            .as_deref()
            .is_some_and(|r| r.contains("60 (sessenta) dias")));

        assert_eq!(
            g.consultar(lc214, "art:7-A", d2026_01_01).estado,
            "inexistente-na-data"
        );
        assert_eq!(g.consultar(lc214, "art:7-A", d2026_01_14).estado, "vigente");

        let art350_antes = g.consultar(lc214, "art:350/par:3/inc:1", d2026_01_01);
        assert_eq!(art350_antes.estado, "vigente");
        assert_eq!(art350_antes.produz_efeitos, Some(true));
        assert_eq!(
            g.consultar(lc214, "art:350/par:3/inc:1", d2026_01_14)
                .estado,
            "revogado"
        );
        assert_eq!(g.consultar(lc214, "art:217", d2026_01_01).estado, "vigente");
        assert_eq!(
            g.consultar(lc214, "art:217", d2026_01_14).estado,
            "revogado"
        );

        let art444_jan1 = g.consultar(lc214, "art:444", d2026_01_01);
        assert_eq!(art444_jan1.produz_efeitos, Some(true));
        let art444_pos227 = g.consultar(lc214, "art:444", d2026_01_14);
        assert_eq!(art444_pos227.estado, "vigente");
        assert_eq!(art444_pos227.produz_efeitos, Some(false));
        assert_eq!(
            art444_pos227
                .efeitos_inicio
                .as_ref()
                .and_then(|e| e.data.as_deref()),
            Some("2027-01-01")
        );
        assert_eq!(
            g.consultar(lc214, "art:444", d2027_01_01).produz_efeitos,
            Some(true)
        );

        assert_eq!(
            g.consultar(lc227, "art:1", d2026_01_14).produz_efeitos,
            Some(true)
        );
        assert_eq!(
            g.consultar(lc227, "art:169", d2026_01_14).produz_efeitos,
            Some(false)
        );
        assert_eq!(
            g.consultar(lc227, "art:169", d2027_01_01).produz_efeitos,
            Some(true)
        );
        assert_eq!(
            g.consultar(lc227, "art:76/inc:2/ali:c", d2026_01_14)
                .produz_efeitos,
            Some(false)
        );
        assert_eq!(
            g.consultar(lc227, "art:76/inc:2/ali:c", d2027_01_01)
                .produz_efeitos,
            Some(true)
        );
        let art52_p4 = g.consultar(lc227, "art:52/par:4", d2026_01_14);
        assert_eq!(art52_p4.estado, "vigente");
        assert_eq!(art52_p4.produz_efeitos, None);
        assert!(art52_p4
            .alertas
            .iter()
            .any(|a| a == "efeitos-condicao-nao-computavel"));
    }

    #[test]
    fn carregar_ou_construir_normas_cache_frio_aplica_lc227_sobre_lc214() {
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
        let lc214 = "br-federal-lei-complementar-2025-01-16-214";
        let base_tmp = std::env::var_os("TMPDIR").map_or_else(std::env::temp_dir, PathBuf::from);
        let cache = base_tmp.join(format!("leis-grafo-frio-{}", std::process::id()));
        let _ = fs::remove_dir_all(&cache);
        let g = carregar_ou_construir_normas(&root, &cache, &[lc214.to_string()]);
        let d2026_02_01 = nucleo::dias(2026, 2, 1);
        assert_eq!(
            g.consultar(lc214, "art:217", d2026_02_01).estado,
            "revogado"
        );
        assert_eq!(
            g.consultar(lc214, "art:444", d2026_02_01).produz_efeitos,
            Some(false)
        );
        // Releitura a partir do cache por norma deve preservar o estado pós-LC 227.
        let g2 = carregar_ou_construir_normas(&root, &cache, &[lc214.to_string()]);
        assert_eq!(
            g2.consultar(lc214, "art:217", d2026_02_01).estado,
            "revogado"
        );
        let _ = fs::remove_dir_all(&cache);
    }
}
