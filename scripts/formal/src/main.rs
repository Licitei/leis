//! Varredura do acervo e emissão dos achados em JSONL.
//!
//! Citações e datas: A comparação observa as séries históricas de leis
//! (1946), decretos-leis (1965), leis complementares (1967), decretos
//! (1991), emendas constitucionais (1992) e medidas provisórias (2001). Ano
//! abreviado é resolvido pelo índice entre 19xx e 20xx. Uma MP sem sufixo
//! exige reedição única na data ou ano indicado. A esfera no nome do
//! arquivo prevalece sobre a do diretório. Em casos de reutilização de
//! número ou possível citação local, o índice pode não identificar o ato
//! pretendido. Uma data exata com número vizinho sugere troca do número,
//! mas o índice não distingue erro do texto de erro do metadado. Datas
//! impossíveis são checadas também nos blocos citados. Número de ato
//! imediatamente antes da data não é dia do mês.
//!
//! Origem provável de captura: Divergências por extenso e faixas em medidas
//! provisórias federais de 1999–2000, incluindo reedições, saem em
//! confiança média com `origem_provavel: "captura"`. Esse bloco do acervo
//! concentra transcrições republicadas com perda sistemática de dígitos e
//! quebras; a marcação evita apresentar esses artefatos como erro da lei.
//! Datas impossíveis e divergências de citação permanecem como erro
//! potencial da norma porque o mesmo bloco também contém casos confirmados
//! na fonte oficial.
//!
//! Remissões reversas: A varredura grava
//! `~/.cache/ci-tmp/leis-formal/remissoes-reversas.jsonl`. Cada linha
//! registra quem cita cada dispositivo: citante, arquivo, linha, trecho,
//! alvo canônico, norma-alvo resolvida no acervo, escopo e marcadores de
//! texto riscado ou redação anterior/posterior. O arquivo é um artefato de
//! varredura, não uma fonte versionada; ele é recriado a cada execução
//! completa e serve ao `lint-pl` por `--indice-reverso`.
//!
//! `remissao-nao-vigente` usa o
//! grafo-piloto quando a norma citada faz parte dele. Ele aponta uma
//! remissão de texto vigente para alvo que, na data da redação remetente
//! (ou, na falta dessa reconstrução, na data da norma), já estava revogado
//! ou caducado. Alvos anteriores à primeira redação conhecida do grafo não
//! viram achado: fontes consolidadas começam em uma redação posterior e não
//! comprovam que o dispositivo faltava na data remetente. Referências
//! riscadas, de redação anterior/posterior ou acompanhadas de marcadores
//! transitórios como “revogado”, “redação anterior” e “transição” são
//! suprimidas. Também são suprimidas remissões dentro de cláusulas de
//! transição ou de escolha de regime, inclusive contextos como “contratos
//! celebrados”, “contratos em execução”, “continuarão regidos”, “permanecem
//! regidos”, “na vigência da Lei”, regras no estilo dos arts. 190 e 191 da
//! Lei nº 14.133 e alternância expressa entre a Lei nº 8.666 e a Lei nº
//! 14.133 para licitações ou contratos. Nessas cláusulas a referência à
//! norma revogada costuma ser a regra de transição pretendida, não um erro
//! de vigência. Remissões que formam a própria cláusula revogatória da
//! norma citante também não viram achado, inclusive itens enumerados abaixo
//! de um caput como “Revogam-se”. O que resta é emitido em `baixa`, salvo
//! quando o alvo traz nota explícita de revogação no próprio texto e a data
//! em que essa revogação passou a valer é exata e anterior à redação
//! remetente: aí o achado sai em `alta`, com o campo `revogacao_por_nota`.
//! Regras e casos conferidos em
//! `scripts/formal/avaliacao/README.md` (seção "Tetos de confiança por tipo").
//!
//! Extenso (`src/extenso.rs`): Grupos de até 999 e escalas usam ordem decrescente. Zero vale
//! isoladamente e 10 a 19 encerram o grupo. A leitura aceita escalas
//! compostas históricas e reconhece o ponto decimal em agrupamentos
//! válidos. Depois de "inteiros", dez a noventa e nove "décimos" são lidos
//! como centésimos ("um inteiro e setenta e três décimos" = 1,73), única
//! leitura que não excede a unidade. Valores em cruzeiros ficam fora da
//! leitura de reais. Glosas, frações capturadas parcialmente e percentuais
//! junto a remissões exigem cautela. Em achados já revisados, a chave
//! mantém o trecho capturado.
//!
//! `extenso-divergente` também cobre um número por extenso malformado
//! quando o parêntese só contém vocabulário numérico e a unidade esperada.
//! Nesse caso, `motivo` é `extenso-malformado` e `extenso` é nulo. Redações
//! históricas e leituras ambíguas por omissão da unidade monetária saem com
//! confiança média, assim como um `mil` duplicado cuja remoção recupera o
//! valor em algarismos. No conjunto dourado, um confirmado com
//! `confianca_minima: "media"` continua sujeito à catraca se desaparecer ou
//! cair abaixo de média. Esse campo registra a expectativa das redações
//! históricas revisadas.

mod anotacoes;
mod condicoes;
mod constituicao;
mod estrutura;
mod extenso;
mod grafo;
mod instrucoes;
mod lint_pl;
mod nucleo;
mod remissoes;
mod status_dispositivo;
mod tecnica;
mod vigencia;

use estrutura::RotuloSegmento;
use rayon::prelude::*;
use regex::Regex;
use remissoes::{AnoCitado, Citacao, Escopo, Externa, Remissao};
use serde_json::{json, Value};
use std::collections::{BTreeMap, HashMap, HashSet};
use std::fs::File;
use std::hash::Hash;
use std::io::{BufWriter, Write};
use std::path::{Path, PathBuf};
use std::sync::{LazyLock, Mutex};

pub(crate) fn compilar_regex(pat: &str) -> Regex {
    match Regex::new(pat) {
        Ok(re) => re,
        Err(e) => {
            eprintln!("regex inválida: {e}");
            std::process::exit(2);
        }
    }
}

static RE_NUMERO_CONSULTA: LazyLock<Regex> = LazyLock::new(|| compilar_regex(r"\d+"));
static NOME: LazyLock<Regex> = LazyLock::new(|| {
    compilar_regex(r"^br-(federal|municipal-\d+|[a-z]{2})-(.+?)-(\d{4}-\d{2}-\d{2})-(.+)$")
});

struct Info {
    id: String,
    path: String,
    tipo: String,
    numero: String,
    data: String,
    data_cabecalho: Option<String>,
    esfera: String,
    edicao: String,
    titulo: String,
    contigua: bool,
    max_art: u32,
    linha_anexo: Option<usize>,
    linhas_fonte: Vec<usize>,
    caminhos_unificados: Option<HashSet<String>>,
    segmentos: Vec<Segmento>,
    status_dispositivos: Vec<HashMap<String, status_dispositivo::RegistroStatus>>,
    contexto_remissoes: status_dispositivo::ContextoRemissoes,
    sombra: HashSet<String>,
    incertos: HashSet<String>,
    rems: Vec<Remissao>,
    cits: Vec<Citacao>,
    datas: Vec<remissoes::DataImpossivel>,
    condicoes: Vec<condicoes::Achado>,
    extensos: Vec<extenso::Divergencia>,
    tecnicos: Vec<tecnica::Achado>,
    constitucionais: Vec<constituicao::Achado>,
}

#[derive(Default)]
struct Segmento {
    inicio: usize,
    rotulo: Option<RotuloSegmento>,
    caminhos: HashSet<String>,
    estados: HashMap<String, EstadoDispositivo>,
}

#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
enum EstadoDispositivo {
    Revogado,
    Vetado,
    Inconstitucional,
    Vivo,
}

impl Info {
    fn caminhos(&self) -> &HashSet<String> {
        self.caminhos_unificados
            .as_ref()
            .unwrap_or(&self.segmentos[0].caminhos)
    }

    fn segmento_de(&self, linha: usize) -> usize {
        self.segmentos
            .partition_point(|s| s.inicio <= linha)
            .saturating_sub(1)
    }

    fn segmento_anexo(&self, r: &Remissao) -> Option<usize> {
        let origem = self.segmento_de(r.linha);
        let rotulo = self.segmentos[origem].rotulo?;
        let nome = r.qualificador.as_deref()?.split_whitespace().nth(1)?;
        match (nome, rotulo) {
            ("regulamento", RotuloSegmento::Regulamento | RotuloSegmento::Anexo)
            | ("anexo", RotuloSegmento::Anexo)
            | ("ato", RotuloSegmento::Adct) => Some(origem),
            _ => None,
        }
    }
}

fn processar(path: &Path) -> Option<Info> {
    let texto = std::fs::read_to_string(path).ok()?;
    processar_norma(path, &texto, estrutura::parse(&texto))
}

fn construir_segmentos(
    caminhos: Vec<HashSet<String>>,
    dispositivos: &[estrutura::Dispositivo],
    inconstitucionais: &HashSet<usize>,
) -> Vec<Segmento> {
    let mut segmentos: Vec<_> = caminhos
        .into_iter()
        .map(|caminhos| Segmento {
            caminhos,
            ..Default::default()
        })
        .collect();
    for d in dispositivos {
        let segmento = &mut segmentos[d.seg];
        if segmento.inicio == 0 {
            segmento.inicio = d.linha;
            segmento.rotulo = d.rotulo_segmento;
        }
        let estado = if d.vetado {
            EstadoDispositivo::Vetado
        } else if inconstitucionais.contains(&d.linha) {
            EstadoDispositivo::Inconstitucional
        } else if d.revogado {
            EstadoDispositivo::Revogado
        } else {
            EstadoDispositivo::Vivo
        };
        let registrado = segmento.estados.entry(d.caminho.clone()).or_insert(estado);
        *registrado = (*registrado).max(estado);
    }
    for segmento in &mut segmentos {
        segmento
            .estados
            .retain(|_, estado| *estado != EstadoDispositivo::Vivo);
        segmento.estados.shrink_to_fit();
    }
    segmentos
}

fn processar_norma(path: &Path, texto: &str, n: estrutura::Norma) -> Option<Info> {
    let (rems, cits, datas) = remissoes::extrair(&n);
    let status_dispositivos = status_dispositivo::extrair_nao_vigentes(texto, &n);
    let contexto_remissoes =
        status_dispositivo::analisar_contexto_remissoes(texto, &n, &rems, &status_dispositivos);
    let conds = condicoes::analisar(&n);
    let extensos = extenso::analisar(&n);

    let base = path.file_stem()?.to_string_lossy().to_string();
    let path_s = path.to_string_lossy().to_string();
    let mut m = n.meta.clone();
    completar_meta(&mut m, &base, &path_s);
    let titulo = m.get("titulo").cloned().unwrap_or_else(|| {
        n.corpo
            .iter()
            .find(|s| s.len() > 10 && s.contains(" DE ") && *s == &s.to_uppercase())
            .cloned()
            .unwrap_or_else(|| base.clone())
    });

    let contigua = n.contigua();
    let get = |k: &str| m.get(k).cloned().unwrap_or_default();
    let edicao = get("edicao_tipo");
    let edicao_tecnica = if edicao.is_empty() && base.contains("-conleg-") {
        "consolidada"
    } else {
        &edicao
    };
    let (tecnicos, inconstitucionais) = tecnica::analisar(&n, edicao_tecnica, &get("norma_data"));
    let constitucionais = if matches!(get("esfera").as_str(), "estadual" | "municipal") {
        constituicao::analisar(&n, &get("norma_tipo"), &get("norma_data"), &base)
    } else {
        Vec::new()
    };
    let segmentos = construir_segmentos(n.caminhos, &n.dispositivos, &inconstitucionais);
    let caminhos_unificados = (segmentos.len() > 1).then(|| {
        segmentos
            .iter()
            .flat_map(|s| s.caminhos.iter().cloned())
            .collect()
    });
    let tipo = get("norma_tipo");
    let numero = remissoes::normalizar_numero(&get("norma_numero"));
    let data_cabecalho = cits.iter().find_map(|c| {
        (c.no_cabecalho && c.ext.tipo == tipo && c.ext.numero == numero)
            .then(|| c.ext.data.clone())
            .flatten()
    });

    Some(Info {
        id: m.get("id").cloned().unwrap_or(base),
        path: path_s,
        tipo,
        numero,
        data: get("norma_data"),
        data_cabecalho,
        esfera: get("esfera"),
        edicao,
        titulo,
        contigua,
        max_art: n.artigos_seq.iter().copied().max().unwrap_or(0),
        linha_anexo: n.linha_anexo,
        linhas_fonte: n.linhas_fonte,
        caminhos_unificados,
        segmentos,
        status_dispositivos,
        contexto_remissoes,
        sombra: n.sombra,
        incertos: n.incertos,
        rems,
        cits,
        datas,
        condicoes: conds,
        extensos,
        tecnicos,
        constitucionais,
    })
}

fn completar_meta(m: &mut HashMap<String, String>, base: &str, path_s: &str) {
    if let Some(c) = NOME.captures(base) {
        let esfera = match &c[1] {
            "federal" => "federal",
            e if e.starts_with("municipal") => "municipal",
            _ => "estadual",
        };
        let numero = c[4]
            .trim_end_matches("-consolidada")
            .trim_end_matches("-planalto")
            .to_string();
        m.entry("esfera".into()).or_insert_with(|| esfera.into());
        m.entry("norma_tipo".into()).or_insert_with(|| c[2].into());
        m.entry("norma_data".into()).or_insert_with(|| c[3].into());
        m.entry("norma_numero".into()).or_insert(numero);
        let ed = if path_s.contains("/edicoes/") {
            "consolidada"
        } else {
            "original"
        };
        m.entry("edicao_tipo".into()).or_insert_with(|| ed.into());
    } else if base == "br-federal-constituicao-1988-10-05" {
        m.entry("esfera".into()).or_insert_with(|| "federal".into());
        m.entry("norma_tipo".into())
            .or_insert_with(|| "constituicao".into());
        m.entry("norma_data".into())
            .or_insert_with(|| "1988-10-05".into());
    }
    let esfera_dir = if path_s.starts_with("federal") || path_s.contains("/federal/") {
        "federal"
    } else if path_s.contains("municipais") {
        "municipal"
    } else {
        "estadual"
    };
    m.entry("esfera".into())
        .or_insert_with(|| esfera_dir.into());
}

fn arquivos(dir: &Path, out: &mut Vec<PathBuf>) {
    let Ok(rd) = std::fs::read_dir(dir) else {
        return;
    };
    for e in rd.flatten() {
        let p = e.path();
        let nome = e.file_name();
        let nome = nome.to_string_lossy();
        if nome.starts_with('.') || nome == "target" {
            continue;
        }
        if p.is_dir() {
            arquivos(&p, out);
        } else if nome.ends_with(".md") && nome != "README.md" {
            out.push(p);
        }
    }
}

fn falta(caminhos: &HashSet<String>, alvo: &str) -> Option<String> {
    let mut acc = String::new();
    for p in alvo.split('/') {
        if !acc.is_empty() {
            acc.push('/');
        }
        acc.push_str(p);
        if !caminhos.contains(&acc) {
            return Some(acc);
        }
    }
    None
}

fn paragrafo_renumerado(caminhos: &HashSet<String>, alvo: &str, quebra: &str) -> bool {
    let Some((art, par)) = quebra.split_once('/') else {
        return false;
    };
    let outro = match par {
        "par:1" => "par:unico",
        "par:unico" => "par:1",
        _ => return false,
    };
    caminhos.contains(&format!("{art}/{outro}{}", &alvo[quebra.len()..]))
}

fn paragrafo_unico_renumerado_no_alvo(caminhos: &HashSet<String>, alvo: &str) -> bool {
    let trocado = if alvo.contains("/par:unico") {
        alvo.replacen("/par:unico", "/par:1", 1)
    } else if alvo.contains("/par:1/") || alvo.ends_with("/par:1") {
        alvo.replacen("/par:1", "/par:unico", 1)
    } else {
        return false;
    };
    caminhos.contains(&trocado)
}

fn ancestral_extinto(i: &Info, quebra: &str) -> bool {
    quebra.match_indices('/').any(|(fim, _)| {
        i.segmentos.iter().any(|s| {
            matches!(
                s.estados.get(&quebra[..fim]),
                Some(EstadoDispositivo::Revogado | EstadoDispositivo::Vetado)
            )
        })
    })
}

fn filhos(caminhos: &HashSet<String>, pai: &str, nivel: &str) -> Vec<String> {
    let pre = format!("{pai}/{nivel}:");
    let mut v: Vec<String> = caminhos
        .iter()
        .filter_map(|c| {
            c.strip_prefix(&pre)
                .filter(|r| !r.contains('/'))
                .map(String::from)
        })
        .collect();
    v.sort_by_key(|s| {
        let (n, suf) = s.split_once('-').unwrap_or((s, ""));
        (
            n.parse::<u32>().unwrap_or(u32::MAX),
            suf.to_string(),
            s.clone(),
        )
    });
    v
}

fn art_num(alvo: &str) -> (String, Option<u32>, bool) {
    let art = alvo.split('/').next().unwrap_or("").to_string();
    let k = art.trim_start_matches("art:");
    (art.clone(), k.parse().ok(), k.contains('-'))
}

fn confianca(i: &Info, caminhos: &HashSet<String>, alvo: &str, quebra: &str) -> &'static str {
    if !i.contigua {
        return "baixa";
    }
    let (art, num, sufixo) = art_num(alvo);
    if quebra == art {
        return match num {
            Some(k) if !sufixo && k > i.max_art => "alta",
            _ => "media",
        };
    }
    let Some((pai, ult)) = quebra.rsplit_once('/') else {
        return "media";
    };
    if quebra
        .match_indices('/')
        .any(|(fim, _)| i.incertos.contains(&quebra[..fim]))
    {
        return "baixa";
    }
    let (nivel, rotulo) = ult.split_once(':').unwrap_or((ult, ""));
    let irmaos = filhos(caminhos, pai, nivel);
    let ordem = |r: &str| -> Option<u32> {
        if r.contains('-') {
            return None;
        }
        match nivel {
            "ali" => r.chars().next().map(|c| c as u32 - 'a' as u32 + 1),
            _ => r.parse().ok(),
        }
    };
    let max_irmao = irmaos.iter().filter_map(|r| ordem(r)).max();
    match (ordem(rotulo), max_irmao) {
        (Some(k), Some(m)) if k < m => "media",
        (None, _) => "media",
        _ => "alta",
    }
}

fn deslocamento(caminhos: &HashSet<String>, alvo: &str) -> Option<String> {
    let mut partes = alvo.split('/');
    let art = partes.next()?;
    let citados: Vec<&str> = partes.collect();
    let tem_par = citados.iter().any(|p| p.starts_with("par:"));
    let cauda: Vec<&str> = citados
        .into_iter()
        .filter(|p| !p.starts_with("par:"))
        .collect();
    if cauda.is_empty() {
        return None;
    }
    let mut achados: Vec<&String> = caminhos
        .iter()
        .filter(|c| {
            if c.as_str() == alvo {
                return false;
            }
            let Some(rest) = c.strip_prefix(art).and_then(|r| r.strip_prefix('/')) else {
                return false;
            };
            let segs: Vec<&str> = rest.split('/').filter(|p| !p.starts_with("par:")).collect();
            if segs != cauda {
                return false;
            }
            let achado_tem_par = rest.split('/').any(|p| p.starts_with("par:"));
            achado_tem_par != tem_par || achado_tem_par
        })
        .collect();
    achados.sort();
    if achados.len() > 1 && tem_par {
        let em_par: Vec<&String> = achados
            .iter()
            .copied()
            .filter(|c| c.split('/').any(|p| p.starts_with("par:")))
            .collect();
        if em_par.len() == 1 {
            return Some(em_par[0].clone());
        }
    }
    (achados.len() == 1).then(|| achados[0].clone())
}

fn sem_acento(s: &str) -> String {
    s.chars()
        .map(|c| match c {
            'á' | 'à' | 'â' | 'ã' | 'ä' => 'a',
            'é' | 'è' | 'ê' | 'ë' => 'e',
            'í' | 'ì' | 'î' | 'ï' => 'i',
            'ó' | 'ò' | 'ô' | 'õ' | 'ö' => 'o',
            'ú' | 'ù' | 'û' | 'ü' => 'u',
            'ç' => 'c',
            c => c,
        })
        .collect()
}

fn qualificador_compativel(tipo: &str, q: &str) -> bool {
    let q = q.split_whitespace().skip(1).collect::<Vec<_>>().join(" ");
    let q = sem_acento(&q);
    let codigo = matches!(q.as_str(), "codigo" | "estatuto" | "consolidacao");
    match tipo {
        "lei" | "lei-ordinaria" => q == "lei" || codigo,
        "lei-complementar" => q == "lei complementar" || q == "lei" || codigo,
        "lei-delegada" => q == "lei delegada" || q == "lei" || codigo,
        "decreto" => q == "decreto",
        "decreto-lei" => q == "lei" || q == "decreto-lei" || q == "decreto lei" || codigo,
        "decreto-legislativo" => q == "decreto legislativo",
        "medida-provisoria" => q == "medida provisoria",
        "emenda-constitucional" => q == "emenda" || q == "emenda constitucional",
        "constituicao" => q == "constituicao",
        "resolucao" => q == "resolucao",
        "portaria" => q == "portaria",
        "instrucao-normativa" => q == "instrucao normativa",
        _ => true,
    }
}

enum QuebraInterna {
    Ausente {
        prefixo: String,
        deslocada: Option<String>,
        renumerado: bool,
    },
    Revogada,
    Vetada,
}

impl QuebraInterna {
    const fn tipo(&self) -> &'static str {
        match self {
            Self::Ausente {
                deslocada: Some(_), ..
            } => "interna-deslocada",
            Self::Ausente { .. } => "interna-inexistente",
            Self::Revogada => "interna-revogada",
            Self::Vetada => "interna-vetada",
        }
    }
}

enum Interna {
    QualificadorIncompativel,
    Sombra,
    Resolvida {
        segmento: usize,
    },
    Quebrada {
        segmento: usize,
        quebra: QuebraInterna,
        confianca: &'static str,
    },
}

fn chave_remissao(r: &Remissao) -> impl Eq + Hash + '_ {
    let externa = identidade_externa(r);
    (r.linha, r.alvo.as_str(), r.escopo, externa)
}

#[expect(
    clippy::too_many_lines,
    reason = "classifica a remissão interna caso a caso (qualificador, segmento, anexo, renumeração) com retorno antecipado em cada um"
)]
fn remissao_interna(n: &Info, r: &Remissao) -> Interna {
    if r.escopo == Escopo::Proprio
        && r.qualificador
            .as_deref()
            .is_some_and(|q| !qualificador_compativel(&n.tipo, q))
    {
        return Interna::QualificadorIncompativel;
    }
    let origem = if r.escopo == Escopo::Anexo {
        let Some(segmento) = n.segmento_anexo(r) else {
            return Interna::QualificadorIncompativel;
        };
        segmento
    } else {
        n.segmento_de(r.linha)
    };
    let anexo_em_texto_simples = n.linha_anexo.is_some_and(|a| r.linha >= a);
    let no_anexo = matches!(
        n.segmentos[origem].rotulo,
        Some(RotuloSegmento::Anexo | RotuloSegmento::Adct | RotuloSegmento::Regulamento)
    ) || anexo_em_texto_simples;
    let art = r.alvo.split('/').next().unwrap_or_default();
    let aponta_corpo =
        no_anexo && r.escopo == Escopo::Proprio && n.segmentos[0].caminhos.contains(art);
    let segmento = if aponta_corpo { 0 } else { origem };
    let caminhos = &n.segmentos[segmento].caminhos;

    if let Some(prefixo) = falta(caminhos, &r.alvo) {
        if n.sombra.contains(&r.alvo) {
            return Interna::Sombra;
        }
        let renumerado = (prefixo.ends_with("/par:unico") || r.riscada || r.redacao_anterior)
            && paragrafo_renumerado(caminhos, &r.alvo, &prefixo);
        let confianca = if anexo_em_texto_simples
            || (no_anexo && !aponta_corpo)
            || renumerado
            || n.caminhos().contains(&r.alvo)
        {
            "baixa"
        } else {
            match confianca(n, caminhos, &r.alvo, &prefixo) {
                "alta"
                    if r.composta
                        || r.trecho.contains(".º")
                        || r.trecho.contains(".°")
                        || r.trecho.to_lowercase().contains("dêst")
                        || (n.tipo == "decreto-lei"
                            && r.qualificador.as_deref() == Some("desta lei")) =>
                {
                    "media"
                }
                c => c,
            }
        };
        let ancestral_revogado = {
            let mut acc = String::new();
            let mut encontrou = false;
            let partes: Vec<&str> = prefixo.split('/').collect();
            for parte in partes.iter().take(partes.len().saturating_sub(1)) {
                if !acc.is_empty() {
                    acc.push('/');
                }
                acc.push_str(parte);
                if n.segmentos[segmento].estados.get(&acc) == Some(&EstadoDispositivo::Revogado) {
                    encontrou = true;
                    break;
                }
            }
            encontrou
        };
        let confianca = if ancestral_revogado {
            "baixa"
        } else {
            confianca
        };
        let deslocada = deslocamento(caminhos, &r.alvo);
        let quebra = QuebraInterna::Ausente {
            prefixo,
            deslocada,
            renumerado,
        };
        return Interna::Quebrada {
            segmento,
            quebra,
            confianca: rebaixar_riscada(confianca, r),
        };
    }

    let quebra = match n.segmentos[segmento].estados.get(&r.alvo) {
        Some(EstadoDispositivo::Vetado) => QuebraInterna::Vetada,
        Some(EstadoDispositivo::Revogado) => QuebraInterna::Revogada,
        Some(EstadoDispositivo::Vivo | EstadoDispositivo::Inconstitucional) | None => {
            return Interna::Resolvida { segmento }
        }
    };
    let confianca = if no_anexo
        || r.riscada
        || (r.redacao_anterior && matches!(quebra, QuebraInterna::Revogada))
    {
        "baixa"
    } else {
        "media"
    };
    Interna::Quebrada {
        segmento,
        quebra,
        confianca,
    }
}

fn serie_numeracao(tipo: &str, data: &str) -> Option<u8> {
    match tipo {
        "lei" => (data >= "1946").then_some(1),
        "lei-complementar" => (data >= "1967").then_some(1),
        "emenda-constitucional" => (data >= "1992").then_some(1),
        "decreto-lei" => Some(if data < "1965-11-13" { 1 } else { 2 }),
        "decreto" => Some(if data < "1991-01-11" { 1 } else { 2 }),
        "lei-delegada" => Some(1),
        "medida-provisoria" => Some(if data < "2001-09-12" { 1 } else { 2 }),
        _ => None,
    }
}

fn mesmo_ano(datas: &[&str], d: &str) -> bool {
    d.get(..4)
        .is_some_and(|ano| datas.iter().any(|x| x.get(..4) == Some(ano)))
}

fn datas_da_serie<'a>(tipo: &str, citada: &str, reais: &[&'a str]) -> Vec<&'a str> {
    let s = serie_numeracao(tipo, citada);
    if s.is_none() {
        return Vec::new();
    }
    reais
        .iter()
        .copied()
        .filter(|d| serie_numeracao(tipo, d) == s)
        .collect()
}

fn indice_candidato(datas: &[&str], ano: Option<AnoCitado>) -> Option<usize> {
    if let Some(AnoCitado::Completo(a)) = ano {
        let s = format!("{a:04}");
        return datas.iter().position(|d| d.get(..4) == Some(s.as_str()));
    }
    let mut compativeis = datas.iter().enumerate().filter_map(|(i, d)| {
        let y = d.get(..4)?;
        if let Some(AnoCitado::Abreviado(a)) = ano {
            let y = y.parse::<u32>().ok()?;
            if y != 1900 + a && y != 2000 + a {
                return None;
            }
        }
        Some((i, y))
    });
    match compativeis.next() {
        Some((i, ano)) if compativeis.all(|(_, y)| y == ano) => Some(i),
        None if ano.is_none() && datas.len() == 1 => Some(0),
        _ => None,
    }
}

fn cabe_na_data_da_remissao(citada: &str, citante: &str, r: &Remissao) -> bool {
    r.redacao_posterior || citada.is_empty() || citante.is_empty() || citada <= citante
}

fn pode_ser_constituicao_de_1988(e: &Externa, citante: &str) -> bool {
    match e.ano {
        Some(AnoCitado::Completo(1988)) => true,
        None => citante >= "1988-10-05",
        _ => false,
    }
}

fn identidade_externa(r: &Remissao) -> Option<(&str, &str, Option<AnoCitado>, bool)> {
    r.ext
        .as_ref()
        .map(|e| (e.tipo.as_str(), e.numero.as_str(), e.ano, e.federal))
}

/// Confiança de uma remissão; uma linha riscada perde um nível.
fn rebaixar_riscada(conf: &'static str, r: &Remissao) -> &'static str {
    if r.riscada {
        rebaixar(conf)
    } else {
        conf
    }
}

fn rebaixar(conf: &'static str) -> &'static str {
    match conf {
        "alta" => "media",
        "media" => "baixa",
        _ => conf,
    }
}

fn captura_de_mp_reeditada(n: &Info) -> bool {
    n.esfera == "federal"
        && n.tipo == "medida-provisoria"
        && n.data.as_str() >= "1998-12-01"
        && n.data.as_str() <= "2000-12-31"
}

fn reedicao_mp<'a>(candidatos: &'a [&Info], e: &Externa) -> Option<&'a [&'a Info]> {
    let data_exata = e
        .data
        .as_deref()
        .filter(|d| candidatos.iter().any(|n| n.data == *d));
    let mut compativeis = candidatos.iter().enumerate().filter(|(_, n)| {
        if let Some(data) = data_exata {
            return n.data == data;
        }
        indice_candidato(&[&n.data], e.ano).is_some()
    });
    let (i, primeiro) = compativeis.next()?;
    compativeis
        .all(|(_, n)| n.numero == primeiro.numero)
        .then(|| &candidatos[i..=i])
}

fn decreto_de_outra_data(tipo: &str, data: &str, datas: &[&str]) -> bool {
    tipo == "decreto"
        && !mesmo_ano(datas, data)
        && !datas.iter().any(|d| d.get(5..) == data.get(5..))
}

fn diverge_um_digito(a: &str, b: &str) -> bool {
    a.len() == b.len()
        && a.bytes().all(|c| c.is_ascii_digit())
        && b.bytes().all(|c| c.is_ascii_digit())
        && a.bytes().zip(b.bytes()).filter(|(x, y)| x != y).count() == 1
}

fn transpoe_digitos(um: &str, outro: &str) -> bool {
    if um.len() != outro.len() || !um.bytes().chain(outro.bytes()).all(|c| c.is_ascii_digit()) {
        return false;
    }
    let mut diferentes = um.bytes().zip(outro.bytes()).filter(|(x, y)| x != y);
    match (diferentes.next(), diferentes.next(), diferentes.next()) {
        (Some(primeira), Some(segunda), None) => primeira.0 == segunda.1 && primeira.1 == segunda.0,
        _ => false,
    }
}

fn numero_alternativo<'a>(
    citado: &str,
    proprio: Option<&'a str>,
    numeros: &[&'a str],
) -> Option<&'a str> {
    let vizinho = |numero| diverge_um_digito(numero, citado) || transpoe_digitos(numero, citado);
    if let Some(numero) = proprio.filter(|n| vizinho(n)) {
        return Some(numero);
    }
    let mut vizinhos = numeros.iter().copied().filter(|n| vizinho(n));
    let primeiro = vizinhos.next()?;
    vizinhos.all(|n| n == primeiro).then_some(primeiro)
}

fn id_base(id: &str) -> &str {
    id.trim_end_matches("-consolidada")
        .trim_end_matches("-planalto")
}

fn linha_fonte_info(n: &Info, linha: usize) -> usize {
    n.linhas_fonte
        .get(linha.saturating_sub(1))
        .copied()
        .unwrap_or(linha)
}

fn reverso_json(n: &Info, r: &Remissao, alvo_resolvido: Option<&Info>) -> Value {
    let mut reverso = json!({
        "tipo_alvo": if r.escopo == Escopo::Externo { "externa" } else { "interna" },
        "citante": id_base(&n.id),
        "citante_edicao": n.edicao,
        "citante_path": n.path,
        "citante_titulo": n.titulo,
        "data_norma": n.data,
        "linha": linha_fonte_info(n, r.linha),
        "trecho": r.trecho,
        "origem": r.origem,
        "alvo": r.alvo,
        "escopo": r.escopo.nome(),
        "riscada": r.riscada,
        "redacao_anterior": r.redacao_anterior,
        "redacao_posterior": r.redacao_posterior,
        "transicao_historica": r.transicao_historica,
        "em_revogacao": r.em_revogacao,
    });
    if r.escopo == Escopo::Externo {
        if let Some(e) = &r.ext {
            reverso["alvo_tipo"] = json!(e.tipo);
            reverso["alvo_numero"] = json!(e.numero);
            reverso["alvo_data"] = json!(e.data);
            reverso["alvo_ano"] = json!(e.ano.map(|a| match a {
                AnoCitado::Completo(x) | AnoCitado::Abreviado(x) => x,
            }));
            if let Some(a) = alvo_resolvido {
                reverso["alvo_norma"] = json!(id_base(&a.id));
                reverso["alvo_titulo"] = json!(a.titulo);
            }
        }
    } else {
        reverso["alvo_norma"] = json!(id_base(&n.id));
        reverso["alvo_titulo"] = json!(n.titulo);
    }
    reverso
}

fn data_referencia_remissao(
    grafo: Option<&grafo::Grafo>,
    n: &Info,
    r: &Remissao,
) -> Option<(i64, &'static str)> {
    if let (Some(g), Some(origem)) = (grafo, r.origem.as_deref()) {
        let needle = grafo::normalizar_redacao(&r.trecho);
        if !needle.is_empty() {
            let mut encontradas: Vec<i64> = g
                .versoes_do(id_base(&n.id), origem)
                .into_iter()
                .filter(|v| {
                    v.redacao
                        .as_deref()
                        .is_some_and(|x| grafo::normalizar_redacao(x).contains(&needle))
                })
                .filter_map(|v| v.vigencia_inicio.dia)
                .collect();
            encontradas.sort_unstable();
            if let Some(z) = encontradas.first() {
                return Some((*z, "redacao-grafo"));
            }
        }
    }
    vigencia::parse_iso(&n.data).map(|z| (z, "data-norma"))
}

#[expect(
    clippy::many_single_char_names,
    reason = "g, n, r e z seguem a convenção do crate: grafo, norma, remissão e dia"
)]
fn consulta_nao_vigente(
    g: &grafo::Grafo,
    normas_grafo: &HashSet<String>,
    n: &Info,
    r: &Remissao,
    alvo_norma: &str,
) -> Option<NaoVigente> {
    if !normas_grafo.contains(alvo_norma)
        || r.riscada
        || r.redacao_anterior
        || r.redacao_posterior
        || r.transicao_historica
        || r.em_revogacao
    {
        return None;
    }
    let (z, origem_data) = data_referencia_remissao(Some(g), n, r)?;
    let c = g.consultar(alvo_norma, &r.alvo, z);
    if !matches!(c.estado.as_str(), "revogado" | "caducado-mp") {
        return None;
    }
    let nota = (c.estado == "revogado")
        .then(|| g.revogacao_por_nota(alvo_norma, &r.alvo, z))
        .flatten()
        .map(|v| RevogacaoPorNota {
            rotulo: v.ato_origem.rotulo.clone(),
            norma: v.ato_origem.norma_id.clone(),
            data: v.vigencia_inicio.data.clone(),
            origem_data: v.vigencia_inicio.origem.clone(),
        });
    let conf = if nota.is_some() { "alta" } else { "baixa" };
    Some(NaoVigente {
        consulta: c,
        z,
        origem_data,
        conf,
        nota,
    })
}

struct RevogacaoPorNota {
    rotulo: String,
    norma: String,
    data: Option<String>,
    origem_data: String,
}

struct NaoVigente {
    consulta: grafo::ConsultaTexto,
    z: i64,
    origem_data: &'static str,
    conf: &'static str,
    nota: Option<RevogacaoPorNota>,
}

fn json_nao_vigente(v: &mut Value, nv: &NaoVigente) {
    v["estado_alvo"] = json!(nv.consulta.estado);
    v["data_referencia"] = json!(nucleo::iso(nv.z));
    v["origem_data_referencia"] = json!(nv.origem_data);
    v["vigencia_inicio_alvo"] = json!(nv.consulta.vigencia_inicio);
    v["vigencia_fim_alvo"] = json!(nv.consulta.vigencia_fim);
    if let Some(nota) = &nv.nota {
        v["revogacao_por_nota"] = json!({
            "ato": nota.rotulo,
            "norma": nota.norma,
            "data": nota.data,
            "origem_data": nota.origem_data,
        });
    }
}

fn json_achado_revogado(v: &mut Value, ach: &status_dispositivo::AchadoRevogado) {
    v["estado_alvo"] = json!("revogado");
    v["data_referencia"] = json!(nucleo::iso(ach.z_referencia));
    v["origem_data_referencia"] = json!(ach.origem_data_referencia);
    v["origem_deteccao"] = json!("status-dispositivo");
    if let Some(ato) = &ach.ato_alterador {
        v["ato_alterador"] = json!(ato);
    }
    if let Some(data) = &ach.data_alteracao {
        v["data_alteracao"] = json!(data);
    }
    if let Some(anc) = &ach.por_ancestral {
        v["revogado_por_ancestral"] = json!(anc);
    }
    if ach.vigencia_exata_por_nota {
        v["revogacao_por_nota"] = json!({
            "ato": ach.ato_alterador,
            "norma": ach.ato_norma_id,
            "data": ach.data_alteracao,
            "origem_data": ach.origem_data_revogacao,
        });
    }
}

/// Confiança de uma citação com data divergente. O chamador já rebaixa para
/// `media` a citação do próprio cabeçalho e a reedição inferida.
fn confianca_citacao(c: &Citacao, datas: &[&str], da_serie: &[&str]) -> &'static str {
    let e = &c.ext;
    let Some(data) = c.data_para_comparar() else {
        return "media";
    };
    let mesmo = mesmo_ano(datas, data);
    let serie_unica = da_serie.len() == 1 && datas.len() == 1;
    let ambigua_sem_virgula = c.data_sem_virgula && !mesmo && !e.federal;
    let decreto_entre_anos = e.tipo == "decreto" && !mesmo;
    let decreto_lei_entre_anos =
        e.tipo == "decreto-lei" && !mesmo && !da_serie.iter().any(|d| d.get(5..) == data.get(5..));
    let marcador_extenso = c
        .trecho
        .split_whitespace()
        .any(|p| matches!(p.to_lowercase().as_str(), "número" | "numero"));
    if !ambigua_sem_virgula
        && !c.data_sem_de
        && !decreto_entre_anos
        && !decreto_lei_entre_anos
        && !marcador_extenso
        && (!c.ano_no_numero || mesmo || e.federal)
        && (!c.esfera_local || e.federal)
        && (mesmo || serie_unica)
    {
        "alta"
    } else {
        "media"
    }
}

const TIPOS_NUMERADOS: [&str; 7] = [
    "lei",
    "lei-complementar",
    "lei-delegada",
    "decreto-lei",
    "medida-provisoria",
    "emenda-constitucional",
    "decreto",
];

#[derive(Debug)]
enum Cli {
    Ajuda,
    Varrer {
        saida: PathBuf,
        dirs: Vec<String>,
    },
    Texto {
        em: String,
        z: i64,
        norma: String,
        dispositivo: Option<String>,
        raiz: PathBuf,
        grafo: PathBuf,
        formato: Formato,
    },
    LintPl {
        arquivo: PathBuf,
        z: i64,
        raiz: PathBuf,
        grafo: PathBuf,
        md: Option<PathBuf>,
        jsonl: Option<PathBuf>,
        indice_reverso: Option<PathBuf>,
    },
}

const fn uso() -> &'static str {
    "uso: formal SAÍDA.jsonl [DIR ...]\n\
     varre DIR (padrão: federal estaduais municipais, a partir do diretório atual)\n\
     e grava os achados em SAÍDA.jsonl. O diretório pai da saída é criado se faltar.\n\
     uso: formal lint-pl <arquivo-do-PL> --em AAAA-MM-DD [--raiz DIR] [--grafo DIR] [--md SAIDA] [--jsonl SAIDA] [--indice-reverso ARQ]"
}

fn cache_formal(nome: &str) -> PathBuf {
    let home = std::env::var("HOME").unwrap_or_else(|_| ".".into());
    PathBuf::from(home).join(format!(".cache/ci-tmp/leis-formal/{nome}"))
}

fn valor_flag(args: &[String], flag: &str) -> Option<String> {
    args.iter()
        .position(|a| a == flag)
        .and_then(|i| args.get(i + 1))
        .cloned()
}

fn ler_em(args: &[String], uso: &str) -> Result<(String, i64), (i32, String)> {
    let em = valor_flag(args, "--em").ok_or_else(|| (2, uso.to_string()))?;
    let z = vigencia::parse_iso(&em).ok_or_else(|| (2, format!("data inválida em --em: {em}")))?;
    Ok((em, z))
}

fn raiz_e_grafo(args: &[String]) -> (PathBuf, PathBuf) {
    let raiz = valor_flag(args, "--raiz").unwrap_or_else(|| ".".into());
    let grafo = valor_flag(args, "--grafo").map(PathBuf::from);
    (raiz.into(), grafo.unwrap_or_else(|| cache_formal("grafo")))
}

fn interpretar_texto(args: &[String]) -> Result<Cli, (i32, String)> {
    let (em, z) = ler_em(args, "uso: formal texto --em AAAA-MM-DD <norma> [dispositivo] [--raiz DIR] [--grafo DIR] [--json]")?;
    let mut livres = Vec::new();
    let mut i = 1;
    while i < args.len() {
        if matches!(args[i].as_str(), "--em" | "--raiz" | "--grafo") {
            i += 2;
        } else if args[i] == "--json" {
            i += 1;
        } else if args[i].starts_with("--") {
            return Err((2, format!("opção desconhecida: {}", args[i])));
        } else {
            livres.push(args[i].clone());
            i += 1;
        }
    }
    let Some(norma) = livres.first().cloned() else {
        return Err((
            2,
            "uso: formal texto --em AAAA-MM-DD <norma> [dispositivo]".into(),
        ));
    };
    let (raiz, grafo) = raiz_e_grafo(args);
    Ok(Cli::Texto {
        em,
        z,
        norma,
        dispositivo: livres.get(1).cloned(),
        raiz,
        grafo,
        formato: if args.iter().any(|a| a == "--json") {
            Formato::Json
        } else {
            Formato::Texto
        },
    })
}

fn interpretar_lint(args: &[String]) -> Result<Cli, (i32, String)> {
    let (_, z) = ler_em(args, "uso: formal lint-pl <arquivo-do-PL> --em AAAA-MM-DD [--raiz DIR] [--grafo DIR] [--md SAIDA] [--jsonl SAIDA] [--indice-reverso ARQ]")?;
    let arquivo = args
        .get(1)
        .filter(|a| !a.starts_with("--"))
        .ok_or_else(|| {
            (
                2,
                "uso: formal lint-pl <arquivo-do-PL> --em AAAA-MM-DD".into(),
            )
        })?;
    if !Path::new(arquivo).is_file() {
        return Err((1, format!("arquivo do PL inexistente: {arquivo}")));
    }
    let (raiz, grafo) = raiz_e_grafo(args);
    Ok(Cli::LintPl {
        arquivo: PathBuf::from(arquivo),
        z,
        raiz,
        grafo,
        md: valor_flag(args, "--md").map(PathBuf::from),
        jsonl: valor_flag(args, "--jsonl").map(PathBuf::from),
        indice_reverso: valor_flag(args, "--indice-reverso").map(PathBuf::from),
    })
}

fn interpretar(args: &[String]) -> Result<Cli, (i32, String)> {
    if args.iter().any(|a| a == "-h" || a == "--help") {
        return Ok(Cli::Ajuda);
    }
    if args.first().is_some_and(|a| a == "texto") {
        return interpretar_texto(args);
    }
    if args.first().is_some_and(|a| a == "lint-pl") {
        return interpretar_lint(args);
    }
    let Some(saida) = args.first() else {
        return Err((2, uso().to_string()));
    };
    let dirs: Vec<String> = if args.len() > 1 {
        args[1..].to_vec()
    } else {
        ["federal", "estaduais", "municipais"]
            .map(String::from)
            .to_vec()
    };
    for d in &dirs {
        if !Path::new(d).is_dir() {
            return Err((1, format!("diretório inexistente: {d}")));
        }
    }
    Ok(Cli::Varrer {
        saida: PathBuf::from(saida),
        dirs,
    })
}

fn abrir_saida(path: &Path) -> std::io::Result<File> {
    if let Some(pai) = path.parent() {
        if !pai.as_os_str().is_empty() {
            std::fs::create_dir_all(pai)?;
        }
    }
    File::create(path)
}

fn carregar_grafo(raiz: &Path, dir: &Path) -> grafo::Grafo {
    grafo::carregar_ou_construir(raiz, dir)
}

fn resolver_norma(g: &grafo::Grafo, consulta: &str) -> Result<String, String> {
    let normas = g.normas();
    resolver_id_norma(&normas.keys().map(String::as_str), consulta)
}

/// Resolve a consulta para um id do grafo. Um id completo (`br-...`) só
/// casa com ele mesmo: a busca aproximada por número é para consultas
/// livres como "lei 14133" e, aplicada a um id, pegava grupos como o mês
/// "05" e devolvia outra norma.
fn resolver_id_norma<'a>(
    ids: &(impl Iterator<Item = &'a str> + Clone),
    consulta: &str,
) -> Result<String, String> {
    if ids.clone().any(|id| id == consulta) {
        return Ok(consulta.into());
    }
    let disponiveis = || ids.clone().collect::<Vec<_>>().join(", ");
    if consulta.starts_with("br-") {
        return Err(format!(
            "norma {consulta} fora do grafo-piloto; disponíveis: {}",
            disponiveis()
        ));
    }
    let q = consulta.to_lowercase().replace('.', "");
    let grupos: Vec<&str> = RE_NUMERO_CONSULTA
        .find_iter(&q)
        .map(|m| m.as_str())
        .collect();
    let numero = grupos
        .iter()
        .copied()
        .find(|x| x.len() != 4)
        .or_else(|| grupos.first().copied())
        .unwrap_or(q.as_str())
        .to_string();
    let tipo = if q.contains("complementar") || q.starts_with("lc ") || q.starts_with("lc-") {
        Some("lei-complementar")
    } else if q.contains("emenda") || q.starts_with("ec ") || q.starts_with("ec-") {
        Some("emenda-constitucional")
    } else if q.contains("constitu") {
        Some("constituicao")
    } else if q.contains("lei") {
        Some("lei")
    } else {
        None
    };
    let mut cands: Vec<String> = ids
        .clone()
        .filter(|id| id.ends_with(&format!("-{numero}")) && tipo.is_none_or(|t| id.contains(t)))
        .map(str::to_string)
        .collect();
    cands.sort();
    match cands.len() {
        0 => Err(format!(
            "norma {consulta} fora do grafo-piloto; disponíveis: {}",
            disponiveis()
        )),
        1 => Ok(cands.remove(0)),
        _ => Err(format!("consulta ambígua {consulta}: {}", cands.join(", "))),
    }
}

/// Saída do comando `texto`: legível ou JSON (`--json`).
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum Formato {
    Texto,
    Json,
}

fn imprimir_consulta(c: &grafo::ConsultaTexto, formato: Formato) {
    if formato == Formato::Json {
        match serde_json::to_string_pretty(c) {
            Ok(s) => println!("{s}"),
            Err(e) => {
                eprintln!("erro ao serializar consulta: {e}");
                std::process::exit(1);
            }
        }
        return;
    }
    println!("# {} — texto em {}", c.dispositivo_id, c.data_consulta);
    println!("estado: {}", c.estado);
    println!();
    if let Some(r) = &c.redacao {
        println!("{r}");
    } else {
        println!("(sem redação comprovada na data)");
    }
    println!();
    if let Some(a) = &c.ato_origem {
        println!("ato de origem: {} — {}", a.rotulo, a.norma_id);
    }
    if let Some(v) = &c.vigencia_inicio {
        println!(
            "início: {} ({})",
            v.data.clone().unwrap_or_else(|| "desconhecido".into()),
            v.origem
        );
    }
    if let Some(f) = &c.vigencia_fim {
        println!(
            "fim: {} ({})",
            f.data.clone().unwrap_or_else(|| "desconhecido".into()),
            f.origem
        );
    }
    if let Some(e) = &c.efeitos_inicio {
        println!(
            "efeitos: {} ({})",
            e.data.clone().unwrap_or_else(|| "desconhecido".into()),
            e.origem
        );
    }
    if let Some(pe) = c.produz_efeitos {
        println!("produz_efeitos: {pe}");
    }
    if let Some(p) = &c.proveniencia {
        println!("proveniência: {p}");
    }
    if let Some(f) = &c.fonte {
        println!("fonte: {f:?}");
    }
    if let Some(x) = &c.confianca {
        println!("confiança: {x:?}");
    }
    for a in &c.alertas {
        println!("alerta: {a}");
    }
    println!("vigencia_certificada: {}", c.vigencia_certificada);
}

fn comando_texto(
    em: &str,
    z: i64,
    consulta_norma: &str,
    dispositivo: Option<&str>,
    raiz: &Path,
    cache: &Path,
    formato: Formato,
) {
    let g = carregar_grafo(raiz, cache);
    let norma = match resolver_norma(&g, consulta_norma) {
        Ok(x) => x,
        Err(e) => {
            eprintln!("{e}");
            std::process::exit(1);
        }
    };
    if let Some(d) = dispositivo {
        let cam = grafo::caminho_consulta(d);
        imprimir_consulta(&g.consultar(&norma, &cam, z), formato);
        return;
    }
    let (vigentes, _) = g.snapshot(&norma, z);
    println!("# {norma} — texto vigente em {em}");
    println!("vigencia_certificada: false");
    println!();
    for (cam, v) in vigentes {
        if let Some(r) = v.redacao {
            println!("{r}");
            println!(
                "  [fonte: {}; ato: {}; linha {}]",
                v.edicao_origem, v.ato_origem.rotulo, v.linha_fonte
            );
            println!();
        } else {
            println!("[{cam}: dispositivo sem redação textual extraída]");
        }
    }
}

fn comando_lint(
    arquivo: &Path,
    z: i64,
    raiz: &Path,
    cache: &Path,
    md: Option<&Path>,
    jsonl_out: Option<&Path>,
    indice_reverso: Option<&Path>,
) {
    let texto = match std::fs::read_to_string(arquivo) {
        Ok(x) => x,
        Err(e) => {
            eprintln!("não foi possível ler {}: {e}", arquivo.display());
            std::process::exit(1);
        }
    };
    let instrucoes_pl = instrucoes::extrair(&texto);
    let alvos = grafo::ids_alvos(raiz, &instrucoes_pl);
    let g = grafo::carregar_ou_construir_normas(raiz, cache, &alvos);
    let reversas = indice_reverso
        .map(|p| match lint_pl::carregar_reversas(p) {
            Ok(x) => x,
            Err(e) => {
                eprintln!("não foi possível ler índice reverso {}: {e}", p.display());
                std::process::exit(1);
            }
        })
        .unwrap_or_default();
    let rel = lint_pl::lint_com_reversas(&texto, &g, z, &arquivo.to_string_lossy(), &reversas);
    let markdown = lint_pl::markdown(&rel);
    let jsonl = lint_pl::jsonl(&rel);
    match md {
        Some(p) => gravar(p, &markdown),
        None => print!("{markdown}"),
    }
    if let Some(p) = jsonl_out {
        gravar(p, &jsonl);
    }
}

fn gravar(p: &Path, conteudo: &str) {
    if let Some(pai) = p.parent().filter(|x| !x.as_os_str().is_empty()) {
        if let Err(e) = std::fs::create_dir_all(pai) {
            eprintln!("não foi possível criar diretório {}: {e}", pai.display());
            std::process::exit(1);
        }
    }
    if let Err(e) = std::fs::write(p, conteudo) {
        eprintln!("não foi possível gravar {}: {e}", p.display());
        std::process::exit(1);
    }
}

#[expect(
    clippy::too_many_lines,
    clippy::many_single_char_names,
    reason = "roteiro da varredura: despacho da CLI e um laço paralelo por norma que emite cada tipo de achado; n, r, c, e, a seguem a convenção do crate (norma, remissão, citação, externa, alvo)"
)]
fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let cli = match interpretar(&args) {
        Ok(c) => c,
        Err((code, msg)) => {
            eprintln!("{msg}");
            std::process::exit(code);
        }
    };
    let (saida, dirs) = match cli {
        Cli::Ajuda => {
            println!("{}", uso());
            return;
        }
        Cli::Varrer { saida, dirs } => (saida, dirs),
        Cli::Texto {
            em,
            z,
            norma,
            dispositivo,
            raiz,
            grafo,
            formato,
        } => {
            comando_texto(
                &em,
                z,
                &norma,
                dispositivo.as_deref(),
                &raiz,
                &grafo,
                formato,
            );
            return;
        }
        Cli::LintPl {
            arquivo,
            z,
            raiz,
            grafo,
            md,
            jsonl,
            indice_reverso,
        } => {
            comando_lint(
                &arquivo,
                z,
                &raiz,
                &grafo,
                md.as_deref(),
                jsonl.as_deref(),
                indice_reverso.as_deref(),
            );
            return;
        }
    };
    let f = match abrir_saida(&saida) {
        Ok(f) => f,
        Err(e) => {
            eprintln!("não foi possível criar {}: {e}", saida.display());
            std::process::exit(1);
        }
    };

    let mut paths = Vec::new();
    for d in &dirs {
        arquivos(Path::new(d), &mut paths);
    }
    paths.sort();
    eprintln!("{} arquivos", paths.len());

    let normas: Vec<Info> = paths.par_iter().filter_map(|p| processar(p)).collect();
    eprintln!("{} normas lidas", normas.len());

    let mut federais_por_data = HashMap::<(&str, &str), Vec<&str>>::new();
    let mut federais: HashMap<&str, HashMap<&str, Vec<&Info>>> = HashMap::new();
    for n in &normas {
        if n.esfera == "federal"
            && !n.tipo.is_empty()
            && (!n.numero.is_empty() || n.tipo == "constituicao")
        {
            federais_por_data
                .entry((&n.tipo, &n.data))
                .or_default()
                .push(&n.numero);
            federais
                .entry(&n.tipo)
                .or_default()
                .entry(&n.numero)
                .or_default()
                .push(n);
        }
    }
    for normas in federais.values_mut() {
        for v in normas.values_mut() {
            v.sort_by_key(|c| (c.edicao != "consolidada", c.path.as_str()));
        }
    }
    let mut reedicoes: HashMap<&str, Vec<&Info>> = HashMap::new();
    if let Some(mps) = federais.get("medida-provisoria") {
        for (numero, normas) in mps {
            if let Some((base, suf)) = numero.split_once('-') {
                if suf.bytes().all(|c| c.is_ascii_digit()) {
                    reedicoes.entry(base).or_default().extend(normas);
                }
            }
        }
    }
    for v in reedicoes.values_mut() {
        v.sort_by_key(|c| (c.edicao != "consolidada", c.path.as_str()));
    }
    let candidatos = |e: &Externa| -> Option<&[&Info]> {
        if let Some(exatos) = federais
            .get(e.tipo.as_str())
            .and_then(|tipo| tipo.get(e.numero.as_str()))
        {
            return Some(exatos);
        }
        if e.tipo == "medida-provisoria" {
            return reedicao_mp(reedicoes.get(e.numero.as_str())?, e);
        }
        None
    };
    let alvo_ext = |e: &Externa, citante: &Info, r: &Remissao| -> Option<&Info> {
        let cands = candidatos(e)?;
        if e.tipo == "constituicao" {
            return pode_ser_constituicao_de_1988(e, &citante.data).then_some(*cands.first()?);
        }
        let elegiveis: Vec<_> = cands
            .iter()
            .copied()
            .filter(|c| cabe_na_data_da_remissao(&c.data, &citante.data, r))
            .collect();
        let datas: Vec<_> = elegiveis.iter().map(|c| c.data.as_str()).collect();
        e.data
            .as_deref()
            .and_then(|data| elegiveis.iter().find(|c| c.data == data).copied())
            .or_else(|| indice_candidato(&datas, e.ano).map(|i| elegiveis[i]))
    };
    let grafo_scan = grafo::carregar_ou_construir(Path::new("."), &cache_formal("grafo"));
    let normas_grafo: HashSet<String> = grafo_scan.normas().into_keys().collect();
    let buscar_ato_federal = |tipo: &str,
                              numero: &str,
                              ano: Option<u32>|
     -> Option<status_dispositivo::AtoFederal<'_>> {
        let cands = federais.get(tipo)?.get(numero)?;
        let escolhido = ano.map_or_else(
            || (cands.len() == 1).then(|| cands[0]),
            |a| {
                let ano_s = format!("{a:04}");
                cands.iter().find(|c| c.data.starts_with(&ano_s)).copied()
            },
        )?;
        Some(status_dispositivo::AtoFederal {
            id: id_base(&escolhido.id),
            path: &escolhido.path,
            data: &escolhido.data,
        })
    };
    let cache_vigencia: Mutex<HashMap<String, Option<vigencia::RegraVigencia>>> =
        Mutex::new(HashMap::new());

    let w_scan = Mutex::new(BufWriter::new(f));
    let stats_scan = Mutex::new(BTreeMap::<String, u64>::new());
    normas.par_iter().for_each(|n| {
            let mut out = Vec::new();
            let mut st: BTreeMap<String, u64> = BTreeMap::new();
            st.insert("dispositivos".into(), n.caminhos().len() as u64);
            let mut conta = |k: String| *st.entry(k).or_default() += 1;
            conta("normas".into());
            let base = |tipo: &str, conf: &str| {
                json!({"tipo": tipo, "confianca": conf, "norma": n.id, "path": n.path, "titulo": n.titulo,
                       "esfera": n.esfera, "data_norma": n.data})
            };
            let linha_fonte = |linha: usize| n.linhas_fonte.get(linha.saturating_sub(1)).copied().unwrap_or(linha);
            let mut vistos = HashSet::new();

            for (idx_rem, r) in n.rems.iter().enumerate() {
                conta("remissoes".into());
                conta(format!("remissoes_{}", r.escopo.nome()));
                if !vistos.insert(chave_remissao(r)) {
                    continue;
                }
                match r.escopo {
                    Escopo::Proprio | Escopo::Relativo | Escopo::Anexo => {
                        let base_id_n = id_base(&n.id);
                        if normas_grafo.contains(base_id_n) {
                            if let Some(nv) =
                                consulta_nao_vigente(&grafo_scan, &normas_grafo, n, r, base_id_n)
                            {
                                let mut v = base("remissao-nao-vigente", nv.conf);
                                v["linha"] = json!(linha_fonte(r.linha));
                                v["trecho"] = json!(r.trecho);
                                v["origem"] = json!(r.origem);
                                v["alvo"] = json!(r.alvo);
                                v["alvo_norma"] = json!(base_id_n);
                                json_nao_vigente(&mut v, &nv);
                                conta(format!("remissao-nao-vigente/{}", nv.conf));
                                out.push(v);
                            }
                        } else if n.esfera == "federal" {
                            let seg = if r.escopo == Escopo::Anexo {
                                n.segmento_anexo(r)
                            } else {
                                Some(n.segmento_de(r.linha))
                            };
                            if let Some(seg) = seg {
                                if let (Some(st_alvo), Some(seg_info)) = (
                                    n.status_dispositivos.get(seg),
                                    n.segmentos.get(seg),
                                ) {
                                    let cit = status_dispositivo::ContextoCitante {
                                        esfera: &n.esfera,
                                        data_norma: &n.data,
                                        idx_remissao: idx_rem,
                                        contexto: &n.contexto_remissoes,
                                    };
                                    if let Some(ach) = status_dispositivo::avaliar_remissao_revogada(
                                        &cit,
                                        r,
                                        st_alvo,
                                        &seg_info.caminhos,
                                        &buscar_ato_federal,
                                        &cache_vigencia,
                                    ) {
                                        let mut v = base("remissao-nao-vigente", ach.confianca);
                                        v["linha"] = json!(linha_fonte(r.linha));
                                        v["trecho"] = json!(r.trecho);
                                        v["origem"] = json!(r.origem);
                                        v["alvo"] = json!(r.alvo);
                                        v["alvo_norma"] = json!(base_id_n);
                                        json_achado_revogado(&mut v, &ach);
                                        conta(format!("remissao-nao-vigente/{}", ach.confianca));
                                        out.push(v);
                                    }
                                }
                            }
                        }
                        match remissao_interna(n, r) {
                        Interna::QualificadorIncompativel => conta("self_qualificador_incompativel".into()),
                        Interna::Sombra => conta("resolvida_na_sombra".into()),
                        Interna::Resolvida { segmento } => {
                            if !r.riscada && n.segmentos[segmento].estados.get(&r.alvo) == Some(&EstadoDispositivo::Inconstitucional) {
                                let mut v = base("interna-inconstitucional", "baixa");
                                v["linha"] = json!(linha_fonte(r.linha));
                                v["trecho"] = json!(r.trecho);
                                v["origem"] = json!(r.origem);
                                v["alvo"] = json!(r.alvo);
                                conta("interna-inconstitucional/baixa".into());
                                out.push(v);
                            }
                        }
                        Interna::Quebrada { segmento, quebra, mut confianca } => {
                            let tipo = quebra.tipo();
                            let mut ato_rev_int: Option<&status_dispositivo::RegistroStatus> = None;
                            if matches!(quebra, QuebraInterna::Revogada) {
                                let par_unico_renumerado = r
                                    .alvo
                                    .strip_suffix("/par:unico")
                                    .is_some_and(|art| {
                                        let par1 = format!("{art}/par:1");
                                        n.segmentos[segmento].caminhos.contains(&par1)
                                            && !n.segmentos[segmento].estados.contains_key(&par1)
                                    });
                                if n.contexto_remissoes.suprimidas.contains(&idx_rem)
                                    || par_unico_renumerado
                                {
                                    confianca = "baixa";
                                } else if confianca == "media" && n.esfera == "federal" {
                                    if let Some(reg) = n
                                        .status_dispositivos
                                        .get(segmento)
                                        .and_then(|m| m.get(&r.alvo))
                                    {
                                        if status_dispositivo::revogacao_interna_efetiva(
                                            reg,
                                            "2026-01-01",
                                        ) {
                                            confianca = "alta";
                                            ato_rev_int = Some(reg);
                                        }
                                    }
                                }
                            }
                            let mut v = base(tipo, confianca);
                            v["linha"] = json!(linha_fonte(r.linha));
                            v["trecho"] = json!(r.trecho);
                            v["origem"] = json!(r.origem);
                            v["alvo"] = json!(r.alvo);
                            if let Some(reg) = ato_rev_int {
                                v["origem_deteccao"] = json!("status-dispositivo");
                                if let Some(ato) = &reg.ato_alterador {
                                    v["ato_alterador"] = json!(ato);
                                }
                                if let Some(data) = &reg.data_alteracao {
                                    v["data_alteracao"] = json!(data);
                                }
                            }
                            if let QuebraInterna::Ausente { prefixo, deslocada, renumerado } = quebra {
                                if renumerado {
                                    conta("paragrafo_renumerado".into());
                                }
                                let existentes = prefixo.rsplit_once('/').map(|(pai, ult)| {
                                    filhos(&n.segmentos[segmento].caminhos, pai, ult.split(':').next().unwrap_or(""))
                                });
                                v["encontrado_em"] = json!(deslocada);
                                v["quebra"] = json!(prefixo);
                                v["existentes"] = json!(existentes);
                            }
                            conta(format!("{tipo}/{confianca}"));
                            out.push(v);
                        }
                        }
                    },
                    Escopo::Externo => {
                        let Some(e) = &r.ext else { continue };
                        if n.esfera != "federal" && !e.federal {
                            conta("ext_ambigua_local".into());
                            continue;
                        }
                        let Some(a) = alvo_ext(e, n, r) else {
                            conta("ext_fora_do_acervo".into());
                            continue;
                        };
                        conta("ext_resolvidas".into());
                        let base_id_a = id_base(&a.id);
                        if normas_grafo.contains(base_id_a) {
                            if let Some(nv) =
                                consulta_nao_vigente(&grafo_scan, &normas_grafo, n, r, base_id_a)
                            {
                                let mut v = base("remissao-nao-vigente", nv.conf);
                                v["linha"] = json!(linha_fonte(r.linha));
                                v["trecho"] = json!(r.trecho);
                                v["origem"] = json!(r.origem);
                                v["alvo"] = json!(r.alvo);
                                v["alvo_norma"] = json!(base_id_a);
                                v["alvo_titulo"] = json!(a.titulo);
                                json_nao_vigente(&mut v, &nv);
                                conta(format!("remissao-nao-vigente/{}", nv.conf));
                                out.push(v);
                            }
                        } else if a.esfera == "federal" {
                            if let (Some(st_alvo), Some(seg_info)) = (
                                a.status_dispositivos.first(),
                                a.segmentos.first(),
                            ) {
                                let cit = status_dispositivo::ContextoCitante {
                                    esfera: &n.esfera,
                                    data_norma: &n.data,
                                    idx_remissao: idx_rem,
                                    contexto: &n.contexto_remissoes,
                                };
                                if let Some(ach) = status_dispositivo::avaliar_remissao_revogada(
                                    &cit,
                                    r,
                                    st_alvo,
                                    &seg_info.caminhos,
                                    &buscar_ato_federal,
                                    &cache_vigencia,
                                ) {
                                    let mut v = base("remissao-nao-vigente", ach.confianca);
                                    v["linha"] = json!(linha_fonte(r.linha));
                                    v["trecho"] = json!(r.trecho);
                                    v["origem"] = json!(r.origem);
                                    v["alvo"] = json!(r.alvo);
                                    v["alvo_norma"] = json!(base_id_a);
                                    v["alvo_titulo"] = json!(a.titulo);
                                    json_achado_revogado(&mut v, &ach);
                                    conta(format!("remissao-nao-vigente/{}", ach.confianca));
                                    out.push(v);
                                }
                            }
                        }
                        let caminhos = if a.tipo == "constituicao" {
                            &a.segmentos[0].caminhos
                        } else {
                            a.caminhos()
                        };
                        let Some(q) = falta(caminhos, &r.alvo) else { continue };
                        if a.sombra.contains(&r.alvo) {
                            conta("resolvida_na_sombra".into());
                            continue;
                        }
                        let renumerado = paragrafo_renumerado(caminhos, &r.alvo, &q)
                            || paragrafo_unico_renumerado_no_alvo(caminhos, &r.alvo);
                        if renumerado {
                            conta("paragrafo_renumerado".into());
                        }
                        let extinto = ancestral_extinto(a, &q);
                        if extinto {
                            conta("ext_ancestral_extinto".into());
                        }
                        let mut conf = if renumerado || extinto {
                            "baixa"
                        } else {
                            confianca(a, caminhos, &r.alvo, &q)
                        };
                        if r.faixa && conf == "alta" {
                            conf = "media";
                        }
                        if a.edicao != "consolidada" && conf == "alta" {
                            conf = "media";
                        }
                        if r.composta && conf == "alta" {
                            conf = "media";
                        }
                        let conf = rebaixar_riscada(conf, r);
                        let mut v = base("externa-inexistente", conf);
                        v["linha"] = json!(linha_fonte(r.linha));
                        v["trecho"] = json!(r.trecho);
                        v["origem"] = json!(r.origem);
                        v["alvo"] = json!(r.alvo);
                        v["quebra"] = json!(q);
                        v["alvo_norma"] = json!(a.id);
                        v["alvo_titulo"] = json!(a.titulo);
                        conta(format!("externa-inexistente/{conf}"));
                        out.push(v);
                    }
                }
            }

            for c in &n.cits {
                conta("citacoes".into());
                let e = &c.ext;
                let Some(d) = c.data_para_comparar() else { continue };
                if !TIPOS_NUMERADOS.contains(&e.tipo.as_str()) || (n.esfera != "federal" && !e.federal) {
                    continue;
                }
                let Some(cands) = candidatos(e) else { continue };
                conta("citacoes_resolvidas".into());
                let datas: Vec<&str> = {
                    let mut v: Vec<&str> = cands.iter().map(|x| x.data.as_str()).filter(|x| !x.is_empty()).collect();
                    v.sort_unstable();
                    v.dedup();
                    v
                };
                if datas.is_empty() || datas.contains(&d) {
                    continue;
                }
                if n.esfera == "federal" && n.tipo == e.tipo && n.numero == e.numero {
                    continue;
                }
                let mesmo = mesmo_ano(&datas, d);
                let da_serie = datas_da_serie(&e.tipo, d, &datas);
                if (!mesmo && (da_serie.is_empty() || c.data_calendario_invalida.is_some()))
                    || decreto_de_outra_data(&e.tipo, d, &datas)
                {
                    continue;
                }
                let numero_no_proprio_cabecalho = c.no_inicio_da_linha && n.tipo == e.tipo
                    && (n.data == *d || n.data_cabecalho.as_deref() == Some(d));
                let bate_cabecalho_citado = cands.iter().any(|a| a.data_cabecalho.as_deref() == Some(d));
                let proprio_cabecalho = numero_no_proprio_cabecalho || (c.no_inicio_da_linha && bate_cabecalho_citado);
                let reedicao_inferida = cands[0].numero != e.numero;
                let conf = if proprio_cabecalho || reedicao_inferida {
                    "media"
                } else {
                    confianca_citacao(c, &datas, &da_serie)
                };
                let numeros = federais_por_data.get(&(e.tipo.as_str(), d)).map_or(&[][..], Vec::as_slice);
                let proprio = (numero_no_proprio_cabecalho && n.data == d).then_some(n.numero.as_str());
                let numero_proximo = numero_alternativo(&e.numero, proprio, numeros);
                let mut v = base("citacao-data", conf);
                if let Some(numero) = numero_proximo {
                    v["erro_em"] = json!("numero");
                    v["numero_alternativo"] = json!(numero);
                }
                v["linha"] = json!(linha_fonte(c.linha));
                v["trecho"] = json!(c.trecho);
                v["citada"] = json!(format!("{} {}", e.tipo, e.numero));
                v["data_citada"] = json!(d);
                v["datas_reais"] = json!(datas);
                if bate_cabecalho_citado {
                    v["data_no_cabecalho_citado"] = json!(true);
                }
                conta(format!("citacao-data/{conf}"));
                out.push(v);
            }
            for c in &n.condicoes {
                let captura = matches!(c.tipo, "faixas-lacuna" | "faixas-sobreposicao") && captura_de_mp_reeditada(n);
                let conf = if captura {
                    "media"
                } else {
                    match c.tipo {
                        "condicao-impossivel" | "faixas-lacuna" | "faixas-sobreposicao" => "alta",
                        _ => "media",
                    }
                };
                let mut v = base(c.tipo, conf);
                if captura {
                    v["origem_provavel"] = json!("captura");
                }
                v["linha"] = json!(linha_fonte(c.linha));
                v["caminho"] = json!(c.caminho);
                v["trecho"] = json!(c.trecho);
                v["grandeza"] = json!(c.grandeza);
                v["testemunha"] = json!(c.testemunha);
                v["detalhe"] = json!(c.detalhe);
                v["smt2"] = json!(c.smt2);
                conta(format!("{}/{conf}", c.tipo));
                out.push(v);
            }
            for d in &n.extensos {
                let captura = captura_de_mp_reeditada(n);
                let conf = if captura || d.redacao_historica || matches!(d.motivo, Some("unidade-reais-omitida" | "mil-repetido")) { "media" } else { "alta" };
                let mut v = base("extenso-divergente", conf);
                if captura {
                    v["origem_provavel"] = json!("captura");
                }
                v["linha"] = json!(linha_fonte(d.linha));
                v["trecho"] = json!(d.trecho);
                v["grandeza"] = json!(d.tipo);
                if d.redacao_historica {
                    v["redacao_historica"] = json!(true);
                }
                v["algarismos"] = json!(d.algarismos.formatar(d.unidade()));
                v["extenso"] = json!(d.extenso.map(|ext| ext.formatar(d.unidade())));
                if let Some(motivo) = d.motivo {
                    v["motivo"] = json!(motivo);
                }
                conta(format!("extenso-divergente/{conf}"));
                out.push(v);
            }
            for d in &n.datas {
                let mut v = base("data-impossivel", d.confianca);
                v["linha"] = json!(linha_fonte(d.linha));
                v["trecho"] = json!(d.trecho);
                conta(format!("data-impossivel/{}", d.confianca));
                out.push(v);
            }
            for a in &n.tecnicos {
                let mut v = base(a.tipo, a.confianca);
                v["fundamento"] = json!(a.fundamento);
                v["linha"] = json!(linha_fonte(a.linha));
                v["caminho"] = json!(a.caminho);
                v["trecho"] = json!(a.trecho);
                v["detalhe"] = json!(a.detalhe);
                conta(format!("{}/{}", a.tipo, a.confianca));
                out.push(v);
            }
            for a in &n.constitucionais {
                let ancora = constituicao::ANCORAS.iter().find(|x| x.id == a.ancora);
                let mut v = base("conflito-constitucional", a.confianca);
                v["ancora"] = json!(a.ancora);
                v["fonte"] = json!(ancora.map(|x| x.fonte.as_str()));
                v["fonte_url"] = json!(ancora.map(|x| x.fonte_url.as_str()));
                v["dispositivo_cf"] = json!(ancora.map(|x| x.dispositivo_cf.as_str()));
                v["linha"] = json!(linha_fonte(a.linha));
                v["caminho"] = json!(a.caminho);
                v["trecho"] = json!(a.trecho);
                v["detalhe"] = json!(a.detalhe);
                v["anotado"] = json!(a.anotado);
                conta(format!("conflito-constitucional/{}/{}", a.ancora, a.confianca));
                out.push(v);
            }
            {
                let mut w = w_scan.lock().unwrap_or_else(std::sync::PoisonError::into_inner);
                for a in out {
                    if let Err(e) = writeln!(w, "{a}") {
                        eprintln!("erro ao escrever {}: {e}", saida.display());
                        std::process::exit(1);
                    }
                }
            }
            {
                let mut stats = stats_scan.lock().unwrap_or_else(std::sync::PoisonError::into_inner);
                for (k, v) in st {
                    *stats.entry(k).or_default() += v;
                }
            }
        });

    let indice_reverso = cache_formal("remissoes-reversas.jsonl");
    let f_reverso = match abrir_saida(&indice_reverso) {
        Ok(f) => f,
        Err(e) => {
            eprintln!("não foi possível criar {}: {e}", indice_reverso.display());
            std::process::exit(1);
        }
    };
    let mut w_reverso = BufWriter::new(f_reverso);
    let stats = std::mem::take(
        &mut *stats_scan
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner),
    );
    for n in &normas {
        let mut vistos = HashSet::new();
        for r in &n.rems {
            if !vistos.insert(chave_remissao(r)) {
                continue;
            }
            let alvo = r.ext.as_ref().and_then(|e| alvo_ext(e, n, r));
            let reverso = reverso_json(n, r, alvo);
            if let Err(e) = writeln!(w_reverso, "{reverso}") {
                eprintln!("erro ao escrever {}: {e}", indice_reverso.display());
                std::process::exit(1);
            }
        }
    }
    if let Err(e) = w_reverso.flush() {
        eprintln!("erro ao escrever {}: {e}", indice_reverso.display());
        std::process::exit(1);
    }
    let escrita = w_scan
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner)
        .flush();
    if let Err(e) = escrita {
        eprintln!("erro ao escrever {}: {e}", saida.display());
        std::process::exit(1);
    }
    match serde_json::to_string_pretty(&stats) {
        Ok(s) => println!("{s}"),
        Err(e) => {
            eprintln!("erro ao serializar resumo: {e}");
            std::process::exit(1);
        }
    }
}

#[cfg(test)]
mod tests {
    #[test]
    fn id_completo_fora_do_grafo_nao_casa_por_numero_parcial() {
        let ids = [
            "br-federal-constituicao-1988-10-05",
            "br-federal-lei-2021-04-01-14133",
        ];
        let r = super::resolver_id_norma(&ids.iter().copied(), "br-mg-decreto-1957-05-11-5264");
        assert!(r.is_err(), "{r:?}");
        assert_eq!(
            super::resolver_id_norma(&ids.iter().copied(), "br-federal-lei-2021-04-01-14133")
                .unwrap(),
            "br-federal-lei-2021-04-01-14133"
        );
        assert_eq!(
            super::resolver_id_norma(&ids.iter().copied(), "lei 14.133").unwrap(),
            "br-federal-lei-2021-04-01-14133"
        );
        let ids_reforma = [
            "br-federal-emenda-constitucional-2023-12-20-132",
            "br-federal-lei-complementar-2025-01-16-214",
            "br-federal-lei-complementar-2026-01-13-227",
        ];
        assert_eq!(
            super::resolver_id_norma(&ids_reforma.iter().copied(), "EC 132").unwrap(),
            "br-federal-emenda-constitucional-2023-12-20-132"
        );
        assert_eq!(
            super::resolver_id_norma(&ids_reforma.iter().copied(), "LC 214").unwrap(),
            "br-federal-lei-complementar-2025-01-16-214"
        );
        assert_eq!(
            super::resolver_id_norma(&ids_reforma.iter().copied(), "LC 227").unwrap(),
            "br-federal-lei-complementar-2026-01-13-227"
        );
    }

    use super::*;
    use remissoes::{Escopo, Externa, Remissao};

    fn norma_do_acervo(path: &str) -> Info {
        processar(
            &Path::new(env!("CARGO_MANIFEST_DIR"))
                .join("../..")
                .join(path),
        )
        .unwrap()
    }

    #[test]
    fn inciso_deslocado_da_lei_paulista_15684() {
        let n = norma_do_acervo("estaduais/SP/br-sp-norma-173975.md");
        let r = n
            .rems
            .iter()
            .find(|r| r.trecho == "inciso II do § 4° deste artigo")
            .unwrap();
        assert!(matches!(
            remissao_interna(&n, r),
            Interna::Quebrada {
                quebra: QuebraInterna::Ausente { deslocada: Some(ref alvo), .. },
                confianca: "alta",
                ..
            } if alvo == "art:14/inc:2"
        ));
    }

    #[test]
    fn duplicata_revogada_do_artigo_1_nao_abre_segmento() {
        let n = norma_do_acervo("municipais/5201405/br-municipal-5201405-norma-111780.md");
        let remissao = n
            .rems
            .iter()
            .find(|r| r.alvo == "art:1" && r.escopo == Escopo::Proprio && !r.riscada)
            .unwrap();
        assert!(matches!(
            remissao_interna(&n, remissao),
            Interna::Resolvida { segmento: 0 }
        ));
    }

    #[test]
    fn remissao_a_revogado_em_redacao_original_rebaixa_confianca() {
        let mut n = norma_do_acervo("estaduais/BA/br-ba-norma-119405.md");
        let r = n
            .rems
            .iter()
            .find(|r| r.redacao_anterior && r.alvo == "art:253/inc:4")
            .unwrap();
        let segmento = n.segmento_de(r.linha);
        n.segmentos[segmento]
            .estados
            .insert(r.alvo.clone(), EstadoDispositivo::Revogado);
        assert!(matches!(
            remissao_interna(&n, r),
            Interna::Quebrada {
                quebra: QuebraInterna::Revogada,
                confianca: "baixa",
                ..
            }
        ));
    }

    #[test]
    fn decreto_com_outra_data_na_serie_antiga() {
        let n = norma_do_acervo("federal/br-federal-decreto-1946-12-10-22247.md");
        let cod_aguas = n
            .cits
            .iter()
            .find(|c| c.ext.tipo == "decreto" && c.ext.numero == "24643")
            .unwrap();
        let outro = norma_do_acervo("federal/br-federal-decreto-1948-03-09-24643.md");
        let data = cod_aguas.data_para_comparar().unwrap();
        assert!(decreto_de_outra_data("decreto", data, &[&outro.data]));
        assert!(!decreto_de_outra_data(
            "decreto",
            "1934-03-09",
            &[&outro.data]
        ));
        assert!(!decreto_de_outra_data("decreto-lei", data, &[&outro.data]));
    }

    #[test]
    fn numeros_vizinhos_com_data_exata_no_acervo() {
        for (citante, citado, numero) in [
            (
                "decreto-1967-03-03-60294",
                "decreto-1960-08-13-48861",
                "48361",
            ),
            (
                "decreto-1964-08-20-54155",
                "decreto-1964-08-20-54155",
                "54115",
            ),
            (
                "decreto-1960-06-17-48293",
                "decreto-lei-1946-08-19-9605",
                "9065",
            ),
        ] {
            let n = norma_do_acervo(&format!("federal/br-federal-{citante}.md"));
            let real = norma_do_acervo(&format!("federal/br-federal-{citado}.md"));
            let c = n.cits.iter().find(|c| c.ext.numero == numero).unwrap();
            assert_eq!(c.data_para_comparar(), Some(real.data.as_str()));
            let proprio =
                (citante == citado && c.no_inicio_da_linha).then_some(real.numero.as_str());
            let numeros = [real.numero.as_str(), "54110"];
            assert_eq!(
                numero_alternativo(&c.ext.numero, proprio, &numeros),
                Some(real.numero.as_str())
            );
        }
    }

    #[test]
    fn esfera_do_nome_vence_a_do_diretorio() {
        let mut m = HashMap::new();
        completar_meta(
            &mut m,
            "br-federal-lei-1990-06-21-8078",
            "estaduais/sp/br-federal-lei-1990-06-21-8078.md",
        );
        assert_eq!(m.get("esfera").map(String::as_str), Some("federal"));
        assert_eq!(m.get("norma_numero").map(String::as_str), Some("8078"));
        let mut m = HashMap::new();
        m.insert("esfera".into(), "municipal".into());
        completar_meta(&mut m, "br-federal-lei-1990-06-21-8078", "federal/x.md");
        assert_eq!(m.get("esfera").map(String::as_str), Some("municipal"));
        let mut m = HashMap::new();
        completar_meta(&mut m, "sem-padrao", "municipais/3550308/ato.md");
        assert_eq!(m.get("esfera").map(String::as_str), Some("municipal"));
    }

    #[test]
    fn deslocamento_caput_e_paragrafo() {
        let mut c = HashSet::new();
        c.insert("art:5/inc:1".into());
        assert_eq!(
            deslocamento(&c, "art:5/par:1/inc:1").as_deref(),
            Some("art:5/inc:1")
        );
        c.clear();
        c.insert("art:5/par:1/inc:1".into());
        assert_eq!(
            deslocamento(&c, "art:5/inc:1").as_deref(),
            Some("art:5/par:1/inc:1")
        );
        c.clear();
        c.insert("art:5/par:1/inc:10".into());
        assert_eq!(deslocamento(&c, "art:5/inc:1"), None);
        assert_eq!(
            deslocamento(&c, "art:5/inc:10").as_deref(),
            Some("art:5/par:1/inc:10")
        );
        c.clear();
        c.insert("art:190-A/inc:1".into());
        c.insert("art:190-A/par:2/inc:1".into());
        assert_eq!(
            deslocamento(&c, "art:190-A/par:1/inc:1").as_deref(),
            Some("art:190-A/par:2/inc:1")
        );
    }

    #[test]
    fn qualificador_e_lista_branca() {
        assert!(qualificador_compativel("lei", "desta lei"));
        assert!(!qualificador_compativel("lei", "desta lei complementar"));
        assert!(qualificador_compativel(
            "lei-complementar",
            "desta lei complementar"
        ));
        assert!(qualificador_compativel("lei", "deste código"));
        assert!(!qualificador_compativel("decreto", "desta constituição"));
        assert!(qualificador_compativel("decreto-lei", "dêsta lei"));
        assert!(!qualificador_compativel("decreto", "deste código"));
        assert!(!qualificador_compativel("decreto", "desta resolução"));
        assert!(!qualificador_compativel("decreto", "deste decreto-lei"));
        assert!(qualificador_compativel("decreto", "deste decreto"));
        assert!(qualificador_compativel("decreto-lei", "deste decreto-lei"));
        assert!(qualificador_compativel("decreto-lei", "deste código"));
        assert!(!qualificador_compativel("medida-provisoria", "desta lei"));
        assert!(qualificador_compativel(
            "medida-provisoria",
            "desta medida provisória"
        ));
    }

    #[test]
    fn serie_e_candidato_sem_ano() {
        let datas = ["1988-10-05", "1998-03-01"];
        let da = datas_da_serie("emenda-constitucional", "1999-01-01", &datas);
        assert_eq!(da, vec!["1998-03-01"]);
        assert!(!mesmo_ano(&datas, "1999-01-01"));
        assert!(!mesmo_ano(&["93"], "1993-01-01"));
        assert!(mesmo_ano(&["1993-06-21"], "1993-01-01"));
        assert_eq!(indice_candidato(&["1990-01-01", "2020-01-01"], None), None);
        assert_eq!(
            indice_candidato(&["2020-01-01", "2020-06-01"], None),
            Some(0)
        );
        assert_eq!(
            indice_candidato(
                &["1990-01-01", "1993-04-01"],
                Some(AnoCitado::Completo(1993))
            ),
            Some(1)
        );
        let curto = Some(AnoCitado::Abreviado(3));
        assert_eq!(
            indice_candidato(&["1988-10-05", "2003-12-19"], curto),
            Some(1)
        );
        assert_eq!(indice_candidato(&["1903-12-19", "2003-12-19"], curto), None);
        assert_eq!(indice_candidato(&["1988-10-05"], curto), None);
        let curto = Some(AnoCitado::Abreviado(25));
        assert_eq!(indice_candidato(&["1925-12-31", "2025-01-01"], curto), None);
        assert_eq!(indice_candidato(&["2024-12-31"], curto), None);
        assert_eq!(
            indice_candidato(&["1925-12-31", "2024-12-31"], curto),
            Some(0)
        );
    }

    #[test]
    fn lote2_series_e_confianca_das_citacoes() {
        let n = norma_do_acervo("federal/br-federal-decreto-1946-04-15-20985.md");
        let c = n.cits.iter().find(|c| c.ext.numero == "466").unwrap();
        let datas = ["1938-06-04", "1969-02-13"];
        let da_serie = datas_da_serie(&c.ext.tipo, c.ext.data.as_deref().unwrap(), &datas);
        assert_eq!(da_serie, ["1969-02-13"]);
        assert_eq!(confianca_citacao(c, &datas, &da_serie), "media");
        assert_eq!(
            datas_da_serie("decreto", "1991-01-18", &["1852-03-06", "1992-01-18"]),
            ["1992-01-18"]
        );
        let n = norma_do_acervo("federal/br-federal-decreto-1982-11-23-87862.md");
        let c = n.cits.iter().find(|c| c.ext.numero == "174").unwrap();
        assert_eq!(
            confianca_citacao(c, &["1947-12-16"], &["1947-12-16"]),
            "media"
        );
        let n = norma_do_acervo("federal/br-federal-decreto-1983-12-07-89133.md");
        let c = n
            .cits
            .iter()
            .find(|c| c.ext.numero == "60897" && c.ext.data.as_deref() == Some("1967-07-11"))
            .unwrap();
        assert_eq!(
            confianca_citacao(c, &["1967-06-23"], &["1967-06-23"]),
            "alta"
        );
        let n = norma_do_acervo("federal/br-federal-decreto-1984-06-14-89799.md");
        let c = n.cits.iter().find(|c| c.ext.numero == "24643").unwrap();
        assert_eq!(
            confianca_citacao(c, &["1948-03-09"], &["1948-03-09"]),
            "media"
        );
    }

    #[test]
    fn series_historicas_e_lei_delegada() {
        assert_ne!(
            serie_numeracao("decreto-lei", "1965-11-12"),
            serie_numeracao("decreto-lei", "1965-11-13")
        );
        assert_ne!(
            serie_numeracao("decreto", "1991-01-10"),
            serie_numeracao("decreto", "1991-01-11")
        );
        for (path, tipo, numero, citada, real) in [
            (
                "federal/br-federal-decreto-1969-12-30-66019.md",
                "decreto-lei",
                "318",
                "1966-03-14",
                "1967-03-14",
            ),
            (
                "federal/br-federal-decreto-1969-10-10-65331.md",
                "decreto-lei",
                "20",
                "1969-09-14",
                "1966-09-14",
            ),
            (
                "federal/br-federal-decreto-1994-06-14-1155.md",
                "decreto",
                "772",
                "1992-03-16",
                "1993-03-16",
            ),
            (
                "federal/br-federal-decreto-1963-12-11-53180.md",
                "lei-delegada",
                "7",
                "1963-09-26",
                "1962-09-26",
            ),
        ] {
            let n = norma_do_acervo(path);
            assert!(TIPOS_NUMERADOS.contains(&tipo));
            assert!(
                n.cits.iter().any(|c| c.ext.tipo == tipo
                    && c.ext.numero == numero
                    && c.ext.data.as_deref() == Some(citada)),
                "{path}"
            );
            assert_eq!(datas_da_serie(tipo, citada, &[real]), [real]);
        }
    }

    #[test]
    fn citacao_com_marcador_por_extenso_tem_confianca_media() {
        let n = norma_do_acervo("federal/br-federal-decreto-1971-04-06-68484.md");
        let c = n.cits.iter().find(|c| c.ext.numero == "35835").unwrap();
        assert_eq!(
            confianca_citacao(c, &["1954-07-14"], &["1954-07-14"]),
            "media"
        );
        let n = norma_do_acervo("federal/br-federal-decreto-1970-05-14-66574.md");
        let c = n.cits.iter().find(|c| c.ext.numero == "770").unwrap();
        assert!(c.ano_no_numero);
        assert_eq!(
            confianca_citacao(c, &["1949-07-21"], &["1949-07-21"]),
            "media"
        );
        let n = crate::estrutura::parse(concat!(
            "Art. 1º - Autoriza a lavra de diamante no município de Itupiranga.\n",
            "Decreto nº 54.370, de 30 de outubro de 1964 regula a matéria no território nacional.\n",
        ));
        let (_, cits, _) = crate::remissoes::extrair(&n);
        let c = cits.iter().find(|c| c.ext.numero == "54370").unwrap();
        assert!(c.no_inicio_da_linha && !c.no_cabecalho);
    }

    #[test]
    fn lote2_reedicao_de_mp_exige_candidato_unico() {
        let jan = norma_do_acervo("federal/br-federal-medida-provisoria-2001-01-25-2053-35.md");
        let dez = norma_do_acervo("federal/br-federal-medida-provisoria-2000-12-27-2053-34.md");
        let nov = norma_do_acervo("federal/br-federal-medida-provisoria-2000-11-30-2053-33.md");
        let cands = [&jan, &dez, &nov];
        let mut e = Externa {
            ano: Some(AnoCitado::Completo(2001)),
            ..Externa::default()
        };
        assert_eq!(reedicao_mp(&cands, &e).unwrap()[0].numero, "2053-35");
        e.ano = Some(AnoCitado::Completo(2000));
        assert!(reedicao_mp(&cands, &e).is_none());
        e.data = Some("2000-12-27".into());
        assert_eq!(reedicao_mp(&cands, &e).unwrap()[0].numero, "2053-34");
    }

    #[test]
    fn externa_rebaixa_ancestral_extinto_e_paragrafo_renumerado() {
        let lei = norma_do_acervo("federal/br-federal-lei-1991-07-24-8212.md");
        assert!(ancestral_extinto(&lei, "art:55/inc:2"));
        assert!(!ancestral_extinto(&lei, "art:56/par:9"));
        let lc = norma_do_acervo("federal/edicoes/br-federal-lei-2021-04-01-14133-consolidada.md");
        assert!(paragrafo_unico_renumerado_no_alvo(
            lc.caminhos(),
            "art:79/par:unico/inc:3"
        ));
        assert!(!paragrafo_unico_renumerado_no_alvo(
            lc.caminhos(),
            "art:79/par:unico/inc:99"
        ));
    }

    #[test]
    fn lote2_remissao_usa_segmento_e_considera_renumeracao() {
        let n = norma_do_acervo("federal/br-federal-decreto-1991-01-18-12.md");
        assert_eq!(
            n.segmentos[n.segmento_de(15)].rotulo,
            Some(RotuloSegmento::Corpo)
        );
        assert_eq!(
            falta(&n.segmentos[n.segmento_de(15)].caminhos, "art:2/inc:1").as_deref(),
            Some("art:2/inc:1")
        );
        assert_eq!(
            n.segmentos[n.segmento_de(43)].rotulo,
            Some(RotuloSegmento::Anexo)
        );
        assert!(falta(&n.segmentos[n.segmento_de(43)].caminhos, "art:2/inc:1").is_none());
        let n = norma_do_acervo("federal/br-federal-medida-provisoria-2000-06-29-2052.md");
        let c = &n.segmentos[n.segmento_de(113)].caminhos;
        assert!(paragrafo_renumerado(
            c,
            "art:16/par:unico",
            "art:16/par:unico"
        ));
        assert!(!paragrafo_renumerado(
            c,
            "art:16/par:unico/inc:99",
            "art:16/par:unico"
        ));
        assert!(paragrafo_renumerado(
            &HashSet::from(["art:16/par:unico".into()]),
            "art:16/par:1",
            "art:16/par:1"
        ));
    }

    #[test]
    fn alvo_proprio_revogado_coexiste_com_sombra() {
        let n = estrutura::parse(
            "Art. 1º Aplica-se o art. 2º desta Lei.\n“Art. 2º Texto citado.”\nArt. 2º (Revogado)",
        );
        assert!(n.sombra.contains("art:2"));
        assert!(falta(&n.caminhos[0], "art:2").is_none());
        assert!(n
            .dispositivos
            .iter()
            .any(|d| d.caminho == "art:2" && d.revogado));
    }

    #[test]
    fn visto_externo_distingue_tipo_ano_e_esfera() {
        let a = Remissao {
            linha: 1,
            trecho: String::new(),
            origem: None,
            alvo: "art:5".into(),
            escopo: Escopo::Externo,
            ext: Some(Externa {
                tipo: "lei".into(),
                numero: "100".into(),
                ano: Some(AnoCitado::Completo(1990)),
                ..Externa::default()
            }),
            qualificador: None,
            riscada: false,
            redacao_anterior: false,
            redacao_posterior: false,
            composta: false,
            faixa: false,
            transicao_historica: false,
            em_revogacao: false,
        };
        let mut b = a.clone();
        b.ext.as_mut().unwrap().tipo = "decreto".into();
        b.ext.as_mut().unwrap().ano = Some(AnoCitado::Completo(1991));
        assert_ne!(identidade_externa(&a), identidade_externa(&b));
        let mut b = a.clone();
        b.ext.as_mut().unwrap().federal = true;
        assert_ne!(identidade_externa(&a), identidade_externa(&b));
    }

    #[test]
    fn remissao_respeita_a_data_da_redacao() {
        let n = norma_do_acervo("federal/br-federal-decreto-1949-03-30-26533.md");
        let r = n
            .rems
            .iter()
            .find(|r| r.ext.as_ref().is_some_and(|e| e.numero == "2281"))
            .unwrap();
        assert_eq!(r.ext.as_ref().unwrap().data.as_deref(), Some("1940-06-05"));
        assert!(!cabe_na_data_da_remissao("1986-12-16", &n.data, r));
        let (r, _, _) = remissoes::extrair(&estrutura::parse(
            "Art. 1º Ver o art. 10 da Lei nº 100/2000. (Redação dada pela Lei nº 200/2001)",
        ));
        assert!(cabe_na_data_da_remissao("2000-01-01", "1999-01-01", &r[0]));
    }

    #[test]
    fn constituicao_citada_e_data_impressa_do_ato() {
        let (_, _, datas) = remissoes::extrair(&estrutura::parse(
            "Decreto-lei n º 227, de 38 de fevereiro de 1967",
        ));
        assert_eq!(datas.len(), 1);
        let (_, cits, _) = remissoes::extrair(&estrutura::parse(
            "Decreto-lei n º 227, de 38 de fevereiro de 1967",
        ));
        assert!(cits[0].ext.data.is_none());
        assert!(cits[0].data_para_comparar().is_none());
        let (_, cits, _) = remissoes::extrair(&estrutura::parse(
            "Decreto nº 51.726, de 29 de fevereiro de 1963",
        ));
        assert!(cits[0].ext.data.is_none());
        assert_eq!(cits[0].data_para_comparar(), Some("1963-02-29"));
        let (r, _, _) = remissoes::extrair(&estrutura::parse(concat!(
            "artigo 87 da Constituição\n",
            "artigo 5º da Constituição de 1988\n",
            "artigo 6º da Constituição Estadual e art. 7º da Constituição do Estado\n",
        )));
        assert_eq!(r.len(), 2);
        assert!(!pode_ser_constituicao_de_1988(
            r[0].ext.as_ref().unwrap(),
            "1948-04-15"
        ));
        assert!(pode_ser_constituicao_de_1988(
            r[1].ext.as_ref().unwrap(),
            "1988-10-04"
        ));
        let real = norma_do_acervo("federal/br-federal-decreto-1971-04-25-68540.md");
        assert_eq!(real.data_cabecalho.as_deref(), Some("1971-04-26"));
        let outro = norma_do_acervo("federal/br-federal-decreto-1971-04-26-68546.md");
        let linha = include_str!("../../../federal/br-federal-decreto-1971-04-26-68546.md")
            .lines()
            .enumerate()
            .skip(1)
            .find(|(_, l)| l.starts_with("DECRETO Nº 68.540"))
            .unwrap()
            .0
            + 1;
        let republicado = outro.cits.iter().find(|c| c.linha == linha).unwrap();
        assert!(republicado.no_inicio_da_linha && !republicado.no_cabecalho);
    }

    #[test]
    fn remissao_resolve_regulamento_e_adct_no_segmento() {
        for (path, rotulo, alvo) in [
            (
                "federal/br-federal-decreto-1950-10-30-28805.md",
                RotuloSegmento::Regulamento,
                "art:9/par:2",
            ),
            (
                "federal/br-federal-constituicao-1988-10-05.md",
                RotuloSegmento::Adct,
                "art:33",
            ),
        ] {
            let n = norma_do_acervo(path);
            let r = n
                .rems
                .iter()
                .find(|r| r.escopo == Escopo::Anexo && r.alvo == alvo)
                .unwrap();
            let s = &n.segmentos[n.segmento_anexo(r).unwrap()];
            assert_eq!(s.rotulo, Some(rotulo));
            assert!(s.caminhos.contains(alvo));
        }
    }

    #[test]
    fn remissao_riscada_e_ancestral_incerto_rebaixam_confianca() {
        assert_eq!(rebaixar("alta"), "media");
        assert_eq!(rebaixar("media"), "baixa");
        assert_eq!(rebaixar("baixa"), "baixa");
        let mut n = norma_do_acervo("federal/br-federal-decreto-1991-01-18-12.md");
        let alvo = "art:2/par:3/inc:1";
        n.contigua = true;
        n.incertos = HashSet::from(["art:2".into()]);
        let caminhos = HashSet::from([
            "art:2".into(),
            "art:2/par:3".into(),
            "art:2/par:3/inc:2".into(),
        ]);
        assert_eq!(confianca(&n, &caminhos, alvo, alvo), "baixa");
        n.incertos = HashSet::from(["art:2/par:31".into()]);
        assert_ne!(confianca(&n, &caminhos, alvo, alvo), "baixa");
    }

    #[test]
    fn cli_ajuda_diretorio_e_saida() {
        assert!(matches!(interpretar(&["--help".into()]), Ok(Cli::Ajuda)));
        assert!(matches!(interpretar(&["-h".into()]), Ok(Cli::Ajuda)));
        assert!(interpretar(&[]).is_err());
        let err = interpretar(&[
            "saida.jsonl".into(),
            "/caminho/que/nao/existe-leis-formal".into(),
        ])
        .unwrap_err();
        assert!(err.1.contains("inexistente"), "{}", err.1);

        let home = std::env::var("HOME").unwrap_or_else(|_| ".".into());
        let dir = PathBuf::from(home)
            .join(".cache/ci-tmp/leis-formal/teste-saida")
            .join(std::process::id().to_string());
        let arq = dir.join("sub").join("achados.jsonl");
        let f = abrir_saida(&arq).unwrap();
        drop(f);
        assert!(arq.is_file());
        let _ = std::fs::remove_dir_all(&dir);
    }
}
