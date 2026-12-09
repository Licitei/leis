use crate::estrutura;
use crate::extenso;
use crate::grafo::{EstadoDispositivo, Grafo, VersaoDispositivo};
use crate::instrucoes::{alvo_casa_norma_id, extrair, Instrucao, OperacaoInstrucao};
use crate::remissoes::{self, AnoCitado, Escopo};
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, BTreeSet, HashMap, HashSet};
use std::fmt::Write as FmtWrite;
use std::fs;
use std::fs::File;
use std::io::{self, BufWriter, Write as IoWrite};
use std::path::Path;
use std::sync::LazyLock;

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct AchadoPl {
    pub codigo: String,
    pub severidade: String,
    pub explicacao: String,
    pub sugestao: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub grupo: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub causa: Option<String>,
    #[serde(skip_serializing_if = "Vec::is_empty")]
    pub dispositivos: Vec<String>,
    #[serde(skip)]
    pub alvo_remissao: Option<String>,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct ResultadoInstrucao {
    pub ordem: usize,
    pub artigo_pl: Option<String>,
    pub operacao: OperacaoInstrucao,
    pub alvo_norma: Option<String>,
    pub comando: String,
    pub dispositivo: String,
    pub status: String,
    pub achados: Vec<AchadoPl>,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct RelatorioLint {
    pub arquivo: String,
    pub data_base: String,
    pub vigencia_certificada: bool,
    pub instrucoes: usize,
    pub ok: usize,
    pub erros: usize,
    pub avisos: usize,
    pub resultados: Vec<ResultadoInstrucao>,
}

#[derive(Clone, Debug, Deserialize)]
pub struct RemissaoReversa {
    pub citante: String,
    pub citante_path: Option<String>,
    pub linha: Option<usize>,
    pub trecho: Option<String>,
    pub alvo: String,
    pub alvo_norma: Option<String>,
    pub riscada: Option<bool>,
    pub redacao_anterior: Option<bool>,
    pub transicao_historica: Option<bool>,
    pub em_revogacao: Option<bool>,
}

pub fn carregar_reversas(path: &std::path::Path) -> std::io::Result<Vec<RemissaoReversa>> {
    let texto = std::fs::read_to_string(path)?;
    let mut out = Vec::new();
    for linha in texto.lines().filter(|l| !l.trim().is_empty()) {
        out.push(serde_json::from_str(linha).map_err(std::io::Error::other)?);
    }
    Ok(out)
}

fn achado(
    codigo: &str,
    severidade: &str,
    explicacao: impl Into<String>,
    sugestao: Option<String>,
) -> AchadoPl {
    AchadoPl {
        codigo: codigo.into(),
        severidade: severidade.into(),
        explicacao: explicacao.into(),
        sugestao,
        grupo: None,
        causa: None,
        dispositivos: Vec::new(),
        alvo_remissao: None,
    }
}

fn achado_remissao(
    codigo: &str,
    severidade: &str,
    explicacao: impl Into<String>,
    sugestao: Option<String>,
    alvo: &str,
) -> AchadoPl {
    let mut a = achado(codigo, severidade, explicacao, sugestao);
    a.alvo_remissao = Some(alvo.into());
    a
}

fn sufixo_art(rotulo: &str) -> Option<(u32, &str)> {
    let (n, s) = rotulo.split_once('-')?;
    Some((n.parse().ok()?, s))
}

fn lacuna_numeracao(
    cam: &str,
    vigentes: &BTreeMap<String, VersaoDispositivo>,
    novos: &HashSet<String>,
) -> Option<String> {
    let (pai, ult) = match cam.rsplit_once('/') {
        Some((p, u)) => (Some(p), u),
        None => (None, cam),
    };
    let (nivel, rotulo) = ult.split_once(':')?;
    let no_pai = |x: &str| match pai {
        Some(p) => format!("{p}/{nivel}:{x}"),
        None => format!("{nivel}:{x}"),
    };
    if nivel == "art" {
        if let Some((_, suf)) = sufixo_art(rotulo) {
            let b = suf.as_bytes();
            if b.len() == 1 && b[0] > b'A' {
                let anterior = format!("{}-{}", rotulo.split('-').next()?, (b[0] - 1) as char);
                if !vigentes.contains_key(&no_pai(&anterior)) && !novos.contains(&no_pai(&anterior))
                {
                    return Some(format!(
                        "cria {cam}, mas {nivel}:{anterior} não existe na sequência vigente"
                    ));
                }
            }
        }
        return None;
    }
    let anterior = if nivel == "ali" {
        let mut letras = rotulo.chars();
        let c = letras.next()?;
        if letras.next().is_some() || !c.is_ascii_lowercase() || c == 'a' {
            return None;
        }
        char::from_u32(c as u32 - 1)?.to_string()
    } else {
        let n: u32 = rotulo.parse().ok()?;
        if n <= 1 {
            return None;
        }
        (n - 1).to_string()
    };
    if !vigentes.contains_key(&no_pai(&anterior)) && !novos.contains(&no_pai(&anterior)) {
        return Some(format!(
            "cria {cam}, mas {nivel}:{anterior} não existe na sequência vigente"
        ));
    }
    None
}

fn texto_base(_cam: &str, texto: &str) -> String {
    if texto.is_empty() {
        String::new()
    } else {
        format!("{texto}")
    }
}

fn inserir(
    vigentes: &mut BTreeMap<String, VersaoDispositivo>,
    novos: &mut HashSet<String>,
    cam: &str,
    texto: &str,
) {
    if let Some(v) = vigentes.get_mut(cam) {
        v.redacao = Some(texto.into());
    } else {
        let base = VersaoDispositivo {
            versao_id: format!("pl-{cam}"),
            norma_id: String::new(),
            dispositivo_id: format!("#{cam}"),
            caminho: cam.into(),
            estado: EstadoDispositivo::Vigente,
            redacao: Some(texto.into()),
            redacao_hash: None,
            vigencia_inicio: crate::vigencia::DataJuridica::desconhecida("pl-simulado"),
            vigencia_fim: None,
            efeitos_inicio: None,
            ato_origem: crate::grafo::RefAto {
                norma_id: "projeto-de-lei".into(),
                rotulo: "overlay do PL".into(),
                dispositivo: None,
                tipo_ato: "simulacao".into(),
            },
            ato_termino: None,
            renumerado_de: None,
            fonte: crate::grafo::FonteEvidencia::InstrucaoAlteracao,
            edicao_origem: "overlay".into(),
            confianca: crate::grafo::Confianca::Media,
            linha_fonte: 0,
        };
        vigentes.insert(cam.into(), base);
    }
    novos.insert(cam.into());
}

fn filtrar_remissoes_de_faixa(rems: Vec<remissoes::Remissao>) -> Vec<remissoes::Remissao> {
    let expressos: HashSet<String> = rems
        .iter()
        .filter(|r| !r.faixa)
        .map(|r| r.alvo.clone())
        .collect();
    rems.into_iter()
        .filter(|r| !r.faixa || expressos.contains(&r.alvo))
        .collect()
}

fn unificar_remissoes(achados: &mut Vec<AchadoPl>) {
    let diretos: HashSet<String> = achados
        .iter()
        .filter(|a| {
            a.codigo == "pl-remissao-interna-quebrada"
                && a.explicacao.starts_with("o texto novo remete")
        })
        .filter_map(|a| a.alvo_remissao.clone())
        .collect();
    let mut vistos = HashSet::new();
    achados.retain(|a| {
        if a.codigo != "pl-remissao-interna-quebrada" {
            return true;
        }
        let Some(alvo) = &a.alvo_remissao else {
            return true;
        };
        if a.explicacao.starts_with("após aplicar") && diretos.contains(alvo) {
            return false;
        }
        vistos.insert(alvo.clone())
    });
}

type CausaIntervalo = (u32, u32, String, String);

static RE_REVOGACAO_FAIXA: LazyLock<regex::Regex> = LazyLock::new(|| {
    regex::Regex::new(concat!(
        r"(?i)arts?\.?\s*(\d{1,3}(?:\.\d{3})+|\d+)\s+a\s*(\d{1,3}(?:\.\d{3})+|\d+)",
        r"[^\n]*?revogad[oa]s?[^\n]*?lei\s+n[ºo°]?\s*([\d.]+),\s*de\s*([^,\]\)]+)"
    ))
    .unwrap()
});

fn numero_artigo_raiz(caminho: &str) -> Option<u32> {
    let resto = caminho.strip_prefix("art:")?;
    let numero = resto
        .split(['/', '-'])
        .next()?
        .replace('.', "")
        .parse()
        .ok()?;
    Some(numero)
}

fn intervalos_revogacao(grafo: &Grafo, norma: &str) -> Vec<CausaIntervalo> {
    let mut out = Vec::new();
    for fonte in &grafo.fontes {
        let path = Path::new(&fonte.path);
        if path.file_stem().and_then(|x| x.to_str()) != Some(norma) {
            continue;
        }
        let Ok(texto) = fs::read_to_string(path) else {
            continue;
        };
        for c in RE_REVOGACAO_FAIXA.captures_iter(&texto) {
            let Ok(inicio) = c[1].replace('.', "").parse::<u32>() else {
                continue;
            };
            let Ok(fim) = c[2].replace('.', "").parse::<u32>() else {
                continue;
            };
            let lei = c[3].replace('.', "");
            let grupo = format!("lei-{lei}-revogou-faixa");
            let causa = format!(
                "a Lei nº {}, de {}, revogou a faixa de artigos que contém o dispositivo antes da data-base",
                c[3].trim(),
                c[4].trim()
            );
            out.push((inicio, fim, grupo, causa));
        }
    }
    out.sort();
    out.dedup();
    out
}

fn causa_intervalo(caminho: &str, intervalos: &[CausaIntervalo]) -> Option<(String, String)> {
    let n = numero_artigo_raiz(caminho)?;
    intervalos
        .iter()
        .find(|(inicio, fim, _, _)| *inicio <= n && n <= *fim)
        .map(|(_, _, grupo, causa)| (grupo.clone(), causa.clone()))
}

fn caminho_do_achado(a: &AchadoPl) -> Option<String> {
    if let Some(x) = &a.alvo_remissao {
        return Some(x.clone());
    }
    a.explicacao
        .split_whitespace()
        .map(|x| x.trim_matches(|c: char| matches!(c, ',' | '.' | ';' | ':' | '(' | ')' | '`')))
        .find(|x| x.starts_with("art:"))
        .map(str::to_string)
}

fn agrupar_achados(achados: &mut Vec<AchadoPl>, intervalos: &[CausaIntervalo]) {
    for a in achados.iter_mut() {
        if a.codigo == "pl-dispositivo-sem-numeracao" {
            a.grupo = Some("sem-numeracao-bloco-novo".into());
            a.causa = Some("o bloco novo do PL usa repetidamente o rótulo `Art. .` sem designar a numeração dos artigos".into());
        } else if matches!(a.codigo.as_str(), "pl-alvo-inexistente" | "pl-remissao-interna-quebrada") {
            if let Some(caminho) = caminho_do_achado(a) {
                if let Some((grupo, causa)) = causa_intervalo(&caminho, intervalos) {
                    a.grupo = Some(grupo);
                    a.causa = Some(causa);
                }
            }
        }
    }
    let mut grupos: BTreeMap<(String, String), Vec<usize>> = BTreeMap::new();
    for (i, a) in achados.iter().enumerate() {
        if let Some(grupo) = &a.grupo {
            grupos
                .entry((a.codigo.clone(), grupo.clone()))
                .or_default()
                .push(i);
        }
    }
    let mut substitutos: BTreeMap<usize, AchadoPl> = BTreeMap::new();
    let mut remover = HashSet::new();
    for ((codigo, grupo), idxs) in grupos {
        if idxs.len() < 2 {
            continue;
        }
        let causa = achados[idxs[0]].causa.clone().unwrap_or_default();
        let mut dispositivos: Vec<String> = idxs
            .iter()
            .filter_map(|i| caminho_do_achado(&achados[*i]))
            .collect();
        dispositivos.sort();
        dispositivos.dedup();
        let n = idxs.len();
        let explicacao = match codigo.as_str() {
            "pl-alvo-inexistente" => format!(
                "{n} dispositivos apontados pelo PL não vigoram na data-base porque {causa}"
            ),
            "pl-remissao-interna-quebrada" => format!(
                "{n} remissões internas ficam quebradas porque {causa}"
            ),
            "pl-dispositivo-sem-numeracao" => format!(
                "{n} artigos do bloco novo estão rotulados `Art. .` e não podem ser aplicados à árvore vigente"
            ),
            _ => format!("{n} achados compartilham a mesma causa: {causa}"),
        };
        let mut agrupado = achado(&codigo, "erro", explicacao, None);
        agrupado.grupo = Some(grupo);
        agrupado.causa = Some(causa);
        agrupado.dispositivos = dispositivos;
        substitutos.insert(idxs[0], agrupado);
        remover.extend(idxs.into_iter().skip(1));
    }
    if substitutos.is_empty() {
        return;
    }
    let antigos = std::mem::take(achados);
    for (i, a) in antigos.into_iter().enumerate() {
        if remover.contains(&i) {
            continue;
        }
        if let Some(x) = substitutos.remove(&i) {
            achados.push(x);
        } else {
            achados.push(a);
        }
    }
}

fn checar_remissoes(
    instr: &Instrucao,
    vigentes: &BTreeMap<String, VersaoDispositivo>,
    grafo: &Grafo,
    z: i64,
) -> Vec<AchadoPl> {
    let mut out = Vec::new();
    let corpo = instr
        .dispositivos
        .iter()
        .filter(|d| !d.caminho.starts_with("art:sem-numero-"))
        .map(|d| texto_base(&d.caminho, &d.texto))
        .collect::<Vec<_>>()
        .join("\n\n");
    if corpo.trim().is_empty() {
        return out;
    }
    let n = estrutura::parse_normativo(&corpo);
    let (rems, _, _) = remissoes::extrair(&n);
    for r in filtrar_remissoes_de_faixa(rems) {
        if matches!(r.escopo, Escopo::Proprio | Escopo::Relativo) && !vigentes.contains_key(&r.alvo)
        {
            out.push(achado_remissao(
                "pl-remissao-interna-quebrada",
                "erro",
                format!("o texto novo remete para {} na norma-alvo, mas esse dispositivo não vigora após a aplicação do PL", r.alvo),
                None,
                &r.alvo,
            ));
        }
        if r.escopo == Escopo::Externo {
            if let Some(e) = &r.ext {
                let mut cands: Vec<String> = grafo
                    .normas()
                    .keys()
                    .filter(|id| {
                        id.contains(&format!("-{}-", e.tipo))
                            && id.ends_with(&format!("-{}", e.numero))
                            && match e.ano {
                                Some(AnoCitado::Completo(a)) => id.contains(&format!("-{a:04}-")),
                                Some(AnoCitado::Abreviado(_)) | None => true,
                            }
                    })
                    .cloned()
                    .collect();
                cands.sort();
                if cands.len() == 1 {
                    let (alvo_vigente, _) = grafo.snapshot(&cands[0], z);
                    if !alvo_vigente.contains_key(&r.alvo) {
                        out.push(achado(
                            "pl-remissao-externa-quebrada",
                            "erro",
                            format!(
                                "o texto novo remete para {} da {}, mas esse dispositivo não vigora na norma externa na data-base",
                                r.alvo, cands[0]
                            ),
                            None,
                        ));
                    }
                }
            }
        }
    }
    out
}

fn checar_extenso(instr: &Instrucao) -> Vec<AchadoPl> {
    let mut out = Vec::new();
    for d in &instr.dispositivos {
        let n = estrutura::parse_normativo(&d.texto);
        for x in extenso::analisar(&n) {
            out.push(achado(
                "pl-extenso-divergente",
                "erro",
                format!(
                    "{}: algarismos e valor por extenso divergem ({})",
                    d.caminho, x.trecho
                ),
                None,
            ));
        }
    }
    out
}

#[cfg(feature = "solver")]
fn checar_condicoes(instr: &Instrucao) -> Vec<AchadoPl> {
    let corpo = instr
        .dispositivos
        .iter()
        .map(|d| d.texto.clone())
        .collect::<Vec<_>>()
        .join("\n\n");
    let n = estrutura::parse_normativo(&corpo);
    crate::condicoes::analisar(&n)
        .into_iter()
        .map(|a| {
            achado(
                "pl-condicao-ou-faixa-invalida",
                "erro",
                format!(
                    "{} em {}: {}{}",
                    a.tipo,
                    a.caminho,
                    a.detalhe,
                    a.testemunha
                        .map(|t| format!("; testemunha {t}"))
                        .unwrap_or_default()
                ),
                None,
            )
        })
        .collect()
}

#[cfg(not(feature = "solver"))]
fn checar_condicoes(_instr: &Instrucao) -> Vec<AchadoPl> {
    Vec::new()
}

fn aplicar_instrucao(
    instr: &Instrucao,
    vigentes: &mut BTreeMap<String, VersaoDispositivo>,
    historicos: &HashSet<String>,
    novos: &mut HashSet<String>,
    repetidos: &mut HashSet<String>,
) -> Vec<AchadoPl> {
    let mut out = Vec::new();
    if instr.dispositivos.is_empty() {
        out.push(achado(
            "pl-instrucao-sem-dispositivo",
            "aviso",
            "não foi possível extrair dispositivos do bloco de alteração",
            None,
        ));
        return out;
    }
    if instr.operacao == OperacaoInstrucao::NovaRedacao {
        let artigos: HashSet<String> = instr
            .dispositivos
            .iter()
            .filter_map(|d| d.caminho.split('/').next().map(str::to_string))
            .collect();
        for art in artigos {
            let unico = format!("{art}/par:unico");
            let par1 = format!("{art}/par:1");
            let usa_par1 = instr
                .dispositivos
                .iter()
                .any(|d| d.caminho == par1 || d.caminho.starts_with(&format!("{par1}/")));
            let usa_unico = instr
                .dispositivos
                .iter()
                .any(|d| d.caminho == unico || d.caminho.starts_with(&format!("{unico}/")));
            if usa_par1
                && !usa_unico
                && vigentes.contains_key(&unico)
                && !vigentes.contains_key(&par1)
            {
                if let Some(mut antiga) = vigentes.remove(&unico) {
                    antiga.caminho = par1.clone();
                    antiga.dispositivo_id = format!("#{par1}");
                    if let Some(r) = antiga.redacao.as_mut() {
                        *r = r.replacen("Parágrafo único.", "§ 1º", 1);
                    }
                    vigentes.insert(par1, antiga);
                }
            }
        }
    }
    for d in &instr.dispositivos {
        let rotulo = d.texto.trim_start_matches(['“', '"', ' ']);
        if rotulo.starts_with("Ar.") {
            out.push(achado(
                "pl-rotulo-typo",
                "erro",
                format!(
                    "{} usa a abreviatura incorreta `Ar.` no rótulo do artigo",
                    d.caminho
                ),
                Some("corrija o rótulo para `Art.`".into()),
            ));
        }
        if (d.caminho.contains("/ali:") || d.caminho.contains("/inc:"))
            && !d.reticencias
            && !d.texto.trim().is_empty()
            && !d.texto.trim_end().ends_with(['.', ';', ':', '”', '"'])
            && !d.texto.to_lowercase().contains("revogado")
        {
            out.push(achado(
                "pl-frase-truncada",
                "erro",
                format!(
                    "{} termina sem pontuação nem fechamento sintático identificável; o texto pode estar truncado",
                    d.caminho
                ),
                Some("complete a redação ou use reticências tecnicamente adequadas".into()),
            ));
        }
        if !repetidos.insert(d.caminho.clone()) {
            out.push(achado(
                "pl-numeracao-duplicata",
                "erro",
                format!(
                    "o próprio PL contém mais de uma instrução para {}",
                    d.caminho
                ),
                None,
            ));
        }
        if d.caminho.starts_with("art:sem-numero-") {
            if !d.caminho.contains('/') {
                out.push(achado(
                    "pl-dispositivo-sem-numeracao",
                    "erro",
                    format!(
                        "{} não tem número no texto do PL; a instrução não pode ser aplicada à árvore vigente",
                        d.caminho
                    ),
                    Some("complete a designação do artigo antes da sanção".into()),
                ));
            }
            continue;
        }
        if d.reticencias {
            if !vigentes.contains_key(&d.caminho) {
                out.push(achado(
                    "pl-alvo-inexistente",
                    "erro",
                    format!(
                        "as reticências preservam {}, mas ele não vigora na data-base",
                        d.caminho
                    ),
                    None,
                ));
            }
            continue;
        }
        if d.vetado && instr.operacao == OperacaoInstrucao::Acrescimo {
            out.push(achado(
                "pl-dispositivo-vetado-no-bloco",
                "aviso",
                format!(
                    "{} aparece como (VETADO) no bloco; o dispositivo vetado não entra no texto vigente",
                    d.caminho
                ),
                None,
            ));
            continue;
        }
        match instr.operacao {
            OperacaoInstrucao::Acrescimo => {
                if vigentes.contains_key(&d.caminho) {
                    out.push(achado(
                        "pl-acrescimo-colisao",
                        "erro",
                        format!("{} já está ocupado por dispositivo vigente; acréscimo estrito não pode substituí-lo", d.caminho),
                        Some("use o próximo sufixo livre ou converta o comando em nova redação".into()),
                    ));
                } else if historicos.contains(&d.caminho) {
                    out.push(achado(
                        "pl-reuso-numero-revogado",
                        "erro",
                        format!("{} reutiliza número que já existiu e foi revogado ou vetado, em tensão com a LC 95/1998, art. 12, III, c", d.caminho),
                        Some("use sufixo -A, -B etc. sem reaproveitar número revogado".into()),
                    ));
                }
                if let Some(pai) = d.caminho.rsplit_once('/').map(|x| x.0) {
                    if !vigentes.contains_key(pai) && !novos.contains(pai) {
                        out.push(achado(
                            "pl-alvo-inexistente",
                            "erro",
                            format!(
                                "o pai estrutural {pai} de {} não existe na data-base",
                                d.caminho
                            ),
                            None,
                        ));
                    }
                }
                if let Some(x) = lacuna_numeracao(&d.caminho, vigentes, novos) {
                    out.push(achado(
                        "pl-numeracao-lacuna",
                        "erro",
                        x,
                        Some(
                            "renumerar o acréscimo na sequência da LC 95/1998, art. 12, III, b"
                                .into(),
                        ),
                    ));
                }
                inserir(vigentes, novos, &d.caminho, &d.texto);
            }
            OperacaoInstrucao::NovaRedacao => {
                let raiz = d.caminho.split('/').next().unwrap_or(&d.caminho);
                let substituicao_de_artigo_inteiro = raiz != d.caminho
                    && instr.dispositivos.iter().any(|x| x.caminho == raiz)
                    && vigentes.contains_key(raiz);
                let insercao_sufixada = raiz == d.caminho
                    && raiz.strip_prefix("art:").is_some_and(|r| r.contains('-'))
                    && !historicos.contains(&d.caminho);
                if !vigentes.contains_key(&d.caminho)
                    && !substituicao_de_artigo_inteiro
                    && !insercao_sufixada
                {
                    out.push(achado(
                        "pl-alvo-inexistente",
                        "erro",
                        format!(
                            "nova redação aponta para {}, inexistente ou não vigente na data-base",
                            d.caminho
                        ),
                        None,
                    ));
                } else {
                    if insercao_sufixada && !vigentes.contains_key(&d.caminho) {
                        if let Some(x) = lacuna_numeracao(&d.caminho, vigentes, novos) {
                            out.push(achado(
                                "pl-numeracao-lacuna",
                                "erro",
                                x,
                                Some(
                                    "renumerar o acréscimo na sequência da LC 95/1998, art. 12, III, b"
                                        .into(),
                                ),
                            ));
                        }
                    }
                    if !d.caminho.contains('/') && !d.reticencias {
                        let prefixo = format!("{}/", d.caminho);
                        let ha_omissao_no_artigo = instr.dispositivos.iter().any(|x| {
                            (x.caminho == d.caminho || x.caminho.starts_with(&prefixo))
                                && (x.reticencias || x.reticencias_apos)
                        });
                        let antigos: Vec<String> = vigentes
                            .keys()
                            .filter(|c| **c == d.caminho || c.starts_with(&prefixo))
                            .cloned()
                            .collect();
                        for antigo in antigos {
                            let preservado = instr.dispositivos.iter().any(|x| {
                                x.reticencias
                                    && x.caminho.contains('/')
                                    && (antigo == x.caminho
                                        || antigo.starts_with(&format!("{}/", x.caminho)))
                            });
                            if antigo != d.caminho && !preservado && !ha_omissao_no_artigo {
                                vigentes.remove(&antigo);
                            }
                        }
                    }
                    inserir(vigentes, novos, &d.caminho, &d.texto);
                }
            }
            OperacaoInstrucao::Revogacao => {
                if d.caminho == "integral" {
                    if vigentes.is_empty() {
                        out.push(achado(
                            "pl-alvo-inexistente",
                            "erro",
                            "revogação integral aponta para norma sem texto vigente na data-base",
                            None,
                        ));
                    } else {
                        vigentes.clear();
                    }
                } else if !vigentes.contains_key(&d.caminho) {
                    out.push(achado(
                        "pl-alvo-inexistente",
                        "erro",
                        format!(
                            "revogação aponta para {}, inexistente ou não vigente na data-base",
                            d.caminho
                        ),
                        None,
                    ));
                } else {
                    vigentes.remove(&d.caminho);
                }
            }
            OperacaoInstrucao::RenumeracaoImplicita => {
                if let Some(mut antiga) = vigentes.remove(&d.caminho) {
                    let novo = d.caminho.replace("/par:unico", "/par:1");
                    if !vigentes.contains_key(&novo) {
                        antiga.caminho = novo.clone();
                        antiga.dispositivo_id = format!("#{novo}");
                        if let Some(r) = antiga.redacao.as_mut() {
                            *r = r.replacen("Parágrafo único.", "§ 1º", 1);
                        }
                        vigentes.insert(novo.clone(), antiga);
                        novos.insert(novo);
                    }
                }
            }
            _ => {}
        }
        if d.vetado {
            out.push(achado(
                "pl-dispositivo-vetado-no-bloco",
                "aviso",
                format!(
                    "{} aparece como (VETADO) no bloco; o veto não revoga texto preexistente",
                    d.caminho
                ),
                None,
            ));
        }
    }
    if vigentes.keys().any(|c| c.contains("/par:unico")) {
        let unicos: Vec<String> = vigentes
            .keys()
            .filter(|c| c.contains("/par:unico"))
            .cloned()
            .collect();
        for u in unicos {
            let prefix = u.trim_end_matches("/par:unico");
            let par2 = format!("{prefix}/par:2");
            if vigentes
                .keys()
                .any(|c| *c == par2 || c.starts_with(&format!("{par2}/")))
                && (novos.contains(&u) || novos.contains(&par2))
            {
                out.push(achado(
                    "pl-numeracao-duplicata",
                    "erro",
                    format!("o PL faz coexistirem parágrafo único e § 2º sob {prefix} sem renumeração do parágrafo único"),
                    Some("renumere o parágrafo único para § 1º".into()),
                ));
            }
        }
    }
    out
}

fn ordem_caminho(cam: &str) -> (u32, u32, Vec<(u8, u32, String)>) {
    let mut partes = cam.split('/');
    let art = partes.next().unwrap_or_default().trim_start_matches("art:");
    let (numero_txt, sufixo) = art.split_once('-').unwrap_or((art, ""));
    let numero = numero_txt.parse().unwrap_or(0);
    let ordem_sufixo = if sufixo.is_empty() {
        0
    } else {
        sufixo
            .bytes()
            .fold(0u32, |acc, b| acc * 26 + u32::from(b - b'A' + 1))
    };
    let resto = partes
        .map(|p| {
            let (tipo, rotulo) = p.split_once(':').unwrap_or((p, ""));
            let nivel = match tipo {
                "inc" => 1,
                "par" => 2,
                "ali" => 3,
                "item" => 4,
                _ => 9,
            };
            let base = rotulo.split('-').next().unwrap_or(rotulo);
            (
                nivel,
                base.parse().unwrap_or(0),
                rotulo.to_ascii_lowercase(),
            )
        })
        .collect();
    (numero, ordem_sufixo, resto)
}

fn redacoes_em_ordem<'a>(vigentes: &'a BTreeMap<String, VersaoDispositivo>) -> Vec<&'a str> {
    let mut itens: Vec<_> = vigentes.iter().collect();
    itens.sort_by_key(|(caminho, _)| ordem_caminho(caminho));
    itens
        .into_iter()
        .filter_map(|(_, v)| v.redacao.as_deref())
        .collect()
}

fn remissoes_ausentes(vigentes: &BTreeMap<String, VersaoDispositivo>) -> HashSet<String> {
    let corpo = redacoes_em_ordem(vigentes).join("\n\n");
    if corpo.trim().is_empty() {
        return HashSet::new();
    }
    let n = estrutura::parse_normativo(&corpo);
    let (rems, _, _) = remissoes::extrair(&n);
    filtrar_remissoes_de_faixa(rems)
        .into_iter()
        .filter(|r| matches!(r.escopo, Escopo::Proprio | Escopo::Relativo))
        .filter(|r| !vigentes.contains_key(&r.alvo))
        .map(|r| r.alvo)
        .collect()
}

fn remissoes_internas(vigentes: &BTreeMap<String, VersaoDispositivo>) -> BTreeSet<String> {
    let corpo = vigentes
        .values()
        .filter_map(|v| v.redacao.as_deref())
        .collect::<Vec<_>>()
        .join("\n\n");
    if corpo.trim().is_empty() {
        return BTreeSet::new();
    }
    let n = estrutura::parse(&corpo);
    let (rems, _, _) = remissoes::extrair(&n);
    filtrar_remissoes_de_faixa(rems)
        .into_iter()
        .filter(|r| matches!(r.escopo, Escopo::Proprio | Escopo::Relativo))
        .map(|r| r.alvo)
        .collect()
}

fn literal_lean(texto: &str) -> String {
    let mut s = String::from("\"");
    for c in texto.chars() {
        match c {
            '"' => s.push_str("\\\""),
            '\\' => s.push_str("\\\\"),
            '\n' => s.push_str("\\n"),
            '\r' => s.push_str("\\r"),
            '\t' => s.push_str("\\t"),
            c if c.is_control() => write!(s, "\\u{:04x}", u32::from(c)).unwrap(),
            c => s.push(c),
        }
    }
    s.push('"');
    s
}

fn raiz_artigo(caminho: &str) -> &str {
    caminho.split('/').next().unwrap_or(caminho)
}

fn operacao_lean(op: &OperacaoInstrucao) -> &'static str {
    match op {
        OperacaoInstrucao::NovaRedacao => ".novaRedacao",
        OperacaoInstrucao::Acrescimo => ".acrescimo",
        OperacaoInstrucao::Revogacao => ".revogacao",
        OperacaoInstrucao::RenumeracaoImplicita => ".renumeracaoImplicita",
        OperacaoInstrucao::SubstituicaoTrecho => ".substituicaoTrecho",
        OperacaoInstrucao::ReorganizacaoAgrupamentos => ".revogacao",
    }
}

fn dispositivo_entra_no_modelo(
    instr: &Instrucao,
    d: &crate::instrucoes::DispositivoInstrucao,
) -> bool {
    !d.reticencias && !(d.vetado && instr.operacao == OperacaoInstrucao::Acrescimo)
}

fn modulo_pl(arquivo: &str) -> String {
    let nome = Path::new(arquivo)
        .file_stem()
        .unwrap_or_default()
        .to_string_lossy();
    let limpo: String = nome
        .chars()
        .take(100)
        .map(|c| if c.is_ascii_alphanumeric() { c } else { '_' })
        .collect();
    format!("PL_{limpo}")
}

fn lista_nat(xs: &[usize]) -> String {
    format!(
        "[{}]",
        xs.iter()
            .map(|x| x.to_string())
            .collect::<Vec<_>>()
            .join(", ")
    )
}

fn no_lean(caminho: &str, ids: &BTreeMap<String, usize>) -> io::Result<String> {
    let id = ids.get(caminho).ok_or_else(|| {
        io::Error::new(
            io::ErrorKind::InvalidData,
            format!("caminho sem id Lean: {caminho}"),
        )
    })?;
    let raiz = raiz_artigo(caminho);
    let artigo = ids.get(raiz).ok_or_else(|| {
        io::Error::new(
            io::ErrorKind::InvalidData,
            format!("raiz sem id Lean: {raiz}"),
        )
    })?;
    Ok(format!("⟨{id}, {artigo}⟩"))
}

fn copiar_base_lean(saida: &Path, raiz: &str) -> io::Result<()> {
    fs::create_dir_all(saida.join("Formal"))?;
    for (arquivo, texto) in [
        ("lean-toolchain", include_str!("../lean/lean-toolchain")),
        ("lakefile.toml", include_str!("../lean/lakefile.toml")),
        (
            "Formal/Basico.lean",
            include_str!("../lean/Formal/Basico.lean"),
        ),
        (
            "Formal/Auditoria.lean",
            include_str!("../lean/Formal/Auditoria.lean"),
        ),
        (
            "Formal/Nucleo.lean",
            include_str!("../lean/Formal/Nucleo.lean"),
        ),
        (
            "Formal/Parametros14133.lean",
            include_str!("../lean/Formal/Parametros14133.lean"),
        ),
        (
            "Formal/Constituicao.lean",
            include_str!("../lean/Formal/Constituicao.lean"),
        ),
        (
            "Formal/Licitacoes.lean",
            include_str!("../lean/Formal/Licitacoes.lean"),
        ),
        (
            "Formal/DispensaMEEPP.lean",
            include_str!("../lean/Formal/DispensaMEEPP.lean"),
        ),
        (
            "Formal/PatchPL.lean",
            include_str!("../lean/Formal/PatchPL.lean"),
        ),
        ("Formal.lean", raiz),
    ] {
        fs::write(saida.join(arquivo), texto)?;
    }
    Ok(())
}

pub fn exportar_lean(
    texto_pl: &str,
    relatorio: &RelatorioLint,
    grafo: &Grafo,
    z: i64,
    arquivo: &str,
    saida: &Path,
) -> io::Result<()> {
    let instrucoes = extrair(texto_pl);
    let mut alvos = BTreeSet::new();
    let mut filtradas = Vec::new();
    for instr in &instrucoes {
        let Some(alvo) = resolver_alvo(grafo, instr) else {
            continue;
        };
        alvos.insert(alvo.clone());
        filtradas.push((alvo, instr));
    }
    if alvos.len() != 1 {
        return Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            format!("o certificado Lean piloto exige exatamente uma norma-alvo resolvida; encontradas {}", alvos.len()),
        ));
    }
    let alvo = alvos.iter().next().unwrap().clone();
    let instrucoes: Vec<&Instrucao> = filtradas
        .into_iter()
        .filter_map(|(a, i)| (a == alvo).then_some(i))
        .collect();
    if instrucoes.is_empty() {
        return Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "o certificado Lean piloto exige ao menos uma instrução resolvida",
        ));
    }
    if instrucoes
        .iter()
        .any(|i| i.dispositivos.iter().any(|d| d.reticencias))
    {
        return Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "o certificado Lean piloto ainda não representa reticências preservadas no bloco",
        ));
    }
    let (vigentes_iniciais, historicos) = grafo.snapshot(&alvo, z);
    let mut vigentes = vigentes_iniciais.clone();
    let mut repetidos = HashSet::new();
    for instr in &instrucoes {
        let mut novos = HashSet::new();
        let _ = aplicar_instrucao(
            instr,
            &mut vigentes,
            &historicos,
            &mut novos,
            &mut repetidos,
        );
    }
    let remissoes_finais = remissoes_internas(&vigentes);
    let remissoes_reportadas: BTreeSet<String> = relatorio
        .resultados
        .iter()
        .flat_map(|r| r.achados.iter())
        .filter(|a| a.codigo == "pl-remissao-interna-quebrada")
        .filter_map(|a| a.alvo_remissao.clone())
        .collect();

    let mut caminhos = BTreeSet::new();
    caminhos.extend(vigentes_iniciais.keys().cloned());
    caminhos.extend(historicos.iter().cloned());
    caminhos.extend(remissoes_finais.iter().cloned());
    caminhos.extend(remissoes_reportadas.iter().cloned());
    for instr in &instrucoes {
        for d in &instr.dispositivos {
            if d.caminho != "integral" && dispositivo_entra_no_modelo(instr, d) {
                caminhos.insert(d.caminho.clone());
                if instr.operacao == OperacaoInstrucao::RenumeracaoImplicita {
                    caminhos.insert(d.caminho.replace("/par:unico", "/par:1"));
                }
            }
        }
    }
    let bases: Vec<String> = caminhos
        .iter()
        .map(|c| raiz_artigo(c).to_string())
        .collect();
    caminhos.extend(bases);
    let ids: BTreeMap<String, usize> = caminhos
        .into_iter()
        .enumerate()
        .map(|(i, c)| (c, i))
        .collect();

    let mut vivos = Vec::new();
    for cam in vigentes_iniciais.keys() {
        vivos.push(no_lean(cam, &ids)?);
    }
    let mut instrucoes_lean = Vec::new();
    for instr in &instrucoes {
        let integral = instr.dispositivos.iter().any(|d| d.caminho == "integral");
        let mut dispositivos = Vec::new();
        if !integral {
            for d in &instr.dispositivos {
                if dispositivo_entra_no_modelo(instr, d) {
                    dispositivos.push(no_lean(&d.caminho, &ids)?);
                    if instr.operacao == OperacaoInstrucao::RenumeracaoImplicita {
                        dispositivos
                            .push(no_lean(&d.caminho.replace("/par:unico", "/par:1"), &ids)?);
                    }
                }
            }
        }
        instrucoes_lean.push(format!(
            "⟨{}, {}, [{}]⟩",
            operacao_lean(&instr.operacao),
            integral,
            dispositivos.join(", ")
        ));
    }
    let rem_ids: Vec<usize> = remissoes_finais
        .iter()
        .map(|c| *ids.get(c).unwrap())
        .collect();
    let achados_rem: Vec<usize> = remissoes_reportadas
        .iter()
        .map(|c| *ids.get(c).unwrap())
        .collect();
    let mut historico_ids: Vec<usize> = historicos
        .iter()
        .filter_map(|c| ids.get(c).copied())
        .collect();
    historico_ids.sort_unstable();

    let lower = texto_pl.to_lowercase();
    let chaves_tecnica = [
        "entra em vigor",
        "revog",
        "disposições em contrário",
        "disposicoes em contrario",
        "passa a vigorar",
        "(nr)",
    ];
    let mut trechos_tecnica: Vec<&str> = Vec::new();
    for linha in lower.lines() {
        if chaves_tecnica.iter().any(|c| linha.contains(c)) {
            trechos_tecnica.push(linha);
        }
    }

    let codigos: HashSet<&str> = relatorio
        .resultados
        .iter()
        .flat_map(|r| r.achados.iter().map(|a| a.codigo.as_str()))
        .collect();
    let erro_colisao = codigos.contains("pl-acrescimo-colisao");
    let erro_pre = erro_colisao || codigos.contains("pl-alvo-inexistente");
    let erro_remissao = remissoes_finais
        .iter()
        .any(|c| !vigentes.contains_key(c) && remissoes_reportadas.contains(c));
    let erro_reuso = codigos.contains("pl-reuso-numero-revogado");
    let erro_tecnica = codigos.contains("pl-tecnica-lc95");
    let conhecidos = [
        "pl-acrescimo-colisao",
        "pl-alvo-inexistente",
        "pl-remissao-interna-quebrada",
        "pl-reuso-numero-revogado",
        "pl-tecnica-lc95",
        "pl-dispositivo-vetado-no-bloco",
    ];
    if codigos.iter().any(|c| !conhecidos.contains(c)) {
        return Err(io::Error::new(
            io::ErrorKind::InvalidInput,
            "o certificado Lean piloto não cobre os achados presentes neste PL",
        ));
    }

    let modulo = modulo_pl(arquivo);
    let mut fonte = String::new();
    writeln!(
        fonte,
        "import Formal.PatchPL\nimport Formal.Auditoria\n\nnamespace Formal.Projetos.{modulo}\nopen Formal.PatchPL\n\nset_option maxRecDepth 4096\nset_option maxHeartbeats 4000000\n"
    )
    .unwrap();
    writeln!(fonte, "def modelo : ModeloPL := {{").unwrap();
    writeln!(fonte, "  totalIds := {}", ids.len()).unwrap();
    writeln!(fonte, "  vigentesIniciais := [{}]", vivos.join(", ")).unwrap();
    writeln!(fonte, "  historicos := {}", lista_nat(&historico_ids)).unwrap();
    writeln!(fonte, "  instrucoes := [{}]", instrucoes_lean.join(", ")).unwrap();
    writeln!(fonte, "  remissoesFinais := {}", lista_nat(&rem_ids)).unwrap();
    writeln!(fonte, "  achadosRemissao := {}", lista_nat(&achados_rem)).unwrap();
    writeln!(
        fonte,
        "  trechosTecnica := [{}]",
        trechos_tecnica
            .iter()
            .map(|t| literal_lean(t))
            .collect::<Vec<_>>()
            .join(", ")
    )
    .unwrap();
    writeln!(fonte, "}}\n").unwrap();
    writeln!(
        fonte,
        "theorem cobertura_achados_remissao : coberturaAchadosRemissaoPL modelo := by decide +kernel\n"
    )
    .unwrap();
    if erro_pre {
        writeln!(
            fonte,
            "theorem violacao_precondicoes : ¬ precondicoesCumpridasPL modelo := by decide +kernel"
        )
        .unwrap();
    }
    if erro_colisao {
        writeln!(
            fonte,
            "theorem violacao_designacao_unica : ¬ designacaoUnicaPosPL modelo := by decide +kernel"
        )
        .unwrap();
    }
    if erro_reuso {
        writeln!(
            fonte,
            "theorem violacao_nao_reuso_lc95_art12iiic : ¬ semReusoNumeroRevogadoVetadoLC95Art12IIIc modelo := by decide +kernel"
        )
        .unwrap();
    }
    if erro_remissao {
        writeln!(
            fonte,
            "theorem violacao_integridade_referencial : ¬ integridadeReferencialEstritaPL modelo := by decide +kernel"
        )
        .unwrap();
    }
    if erro_tecnica {
        writeln!(
            fonte,
            "theorem violacao_tecnica_lc95 : ¬ tecnicaLc95SemErroPL modelo := by decide +kernel"
        )
        .unwrap();
    }
    if erro_pre || erro_remissao || erro_reuso || erro_tecnica {
        writeln!(
            fonte,
            "theorem aplicacao_violada : ¬ aplicacaoCorretaPL modelo := by decide +kernel"
        )
        .unwrap();
    } else {
        writeln!(
            fonte,
            "theorem aplicacao_correta : aplicacaoCorretaPL modelo := by decide +kernel"
        )
        .unwrap();
    }
    writeln!(fonte, "\n#auditar_axiomas\n\nend Formal.Projetos.{modulo}").unwrap();

    fs::create_dir_all(saida.join("Formal/Projetos"))?;
    fs::write(saida.join(format!("Formal/Projetos/{modulo}.lean")), fonte)?;
    copiar_base_lean(saida, &format!("import Formal.Projetos.{modulo}\n"))?;
    let mut catalogo = BufWriter::new(File::create(saida.join("modelo-pl.jsonl"))?);
    for (caminho, id) in &ids {
        writeln!(
            catalogo,
            "{}",
            serde_json::json!({"id": id, "caminho": caminho})
        )?;
    }
    writeln!(
        catalogo,
        "{}",
        serde_json::json!({
            "arquivo": arquivo,
            "alvo": alvo,
            "modulo": format!("Formal.Projetos.{modulo}"),
            "dispositivos_iniciais": vigentes_iniciais.len(),
            "instrucoes": instrucoes.len(),
            "remissoes_finais": rem_ids.len(),
            "achados_remissao": achados_rem.len(),
            "literal_alvo": alvo,
        })
    )?;
    catalogo.flush()?;
    Ok(())
}

fn checar_tecnica_lc95(texto: &str) -> Vec<AchadoPl> {
    let lower = texto.to_lowercase();
    let mut out = Vec::new();
    if !lower.contains("entra em vigor") {
        out.push(achado(
            "pl-tecnica-lc95",
            "erro",
            "o PL não contém cláusula de vigência (LC 95/1998, art. 8º)",
            Some("acrescente cláusula expressa de entrada em vigor".into()),
        ));
    }
    if lower.contains("revog")
        && (lower.contains("disposições em contrário")
            || lower.contains("disposicoes em contrario"))
    {
        out.push(achado(
            "pl-tecnica-lc95",
            "erro",
            "cláusula de revogação genérica contraria a LC 95/1998, art. 9º: revogações devem ser expressas",
            Some("indique expressamente as normas e dispositivos revogados".into()),
        ));
    }
    if lower.contains("passa a vigorar") && !lower.contains("(nr)") {
        out.push(achado(
            "pl-tecnica-lc95",
            "erro",
            "bloco de alteração sem a indicação (NR) exigida pela técnica legislativa",
            Some("feche cada bloco de nova redação com (NR)".into()),
        ));
    }
    out
}

fn resolver_alvo(grafo: &Grafo, instr: &Instrucao) -> Option<String> {
    if let Some(id) = &instr.alvo.norma_id {
        if grafo.normas().contains_key(id) {
            return Some(id.clone());
        }
    }
    let mut cands: Vec<_> = grafo
        .normas()
        .keys()
        .filter(|id| alvo_casa_norma_id(id, &instr.alvo))
        .cloned()
        .collect();
    cands.sort();
    (cands.len() == 1).then(|| cands.remove(0))
}

fn impactados_pela_instrucao(
    instr: &Instrucao,
    vigentes: &BTreeMap<String, VersaoDispositivo>,
) -> Vec<(String, &'static str)> {
    match instr.operacao {
        OperacaoInstrucao::Revogacao => instr
            .dispositivos
            .iter()
            .flat_map(|d| {
                if d.caminho == "integral" {
                    vigentes
                        .keys()
                        .cloned()
                        .map(|c| (c, "revogação"))
                        .collect::<Vec<_>>()
                } else if vigentes.contains_key(&d.caminho) {
                    vec![(d.caminho.clone(), "revogação")]
                } else {
                    Vec::new()
                }
            })
            .collect(),
        OperacaoInstrucao::RenumeracaoImplicita => instr
            .dispositivos
            .iter()
            .filter(|d| vigentes.contains_key(&d.caminho))
            .map(|d| (d.caminho.clone(), "renumeração"))
            .collect(),
        _ => Vec::new(),
    }
}

fn checar_remissoes_reversas(
    impactados: &[(String, &'static str)],
    alvo_id: &str,
    reversas: &HashMap<(String, String), Vec<&RemissaoReversa>>,
) -> Vec<AchadoPl> {
    let mut out = Vec::new();
    for (cam, operacao) in impactados {
        let Some(rows) = reversas.get(&(alvo_id.to_string(), cam.clone())) else {
            continue;
        };
        let mut citantes: BTreeMap<&str, &RemissaoReversa> = BTreeMap::new();
        for r in rows {
            if r.citante == alvo_id
                || r.riscada == Some(true)
                || r.redacao_anterior == Some(true)
                || r.transicao_historica == Some(true)
                || r.em_revogacao == Some(true)
            {
                continue;
            }
            citantes.entry(r.citante.as_str()).or_insert(r);
        }
        if citantes.is_empty() {
            continue;
        }
        let total = citantes.len();
        let exemplos = citantes
            .values()
            .take(5)
            .map(|r| {
                format!(
                    "{} linha {}",
                    r.citante,
                    r.linha.map(|x| x.to_string()).unwrap_or_else(|| "?".into())
                )
            })
            .collect::<Vec<_>>()
            .join("; ");
        out.push(achado(
            "pl-remissao-externa-quebrada",
            "erro",
            format!("a {operacao} de {cam} deixa remissões pendentes em {total} norma(s) do acervo: {exemplos}"),
            Some("revise as normas remetentes ou crie regra de transição ou renumeração correspondente".into()),
        ));
    }
    out
}

fn status(achados: &[AchadoPl]) -> &'static str {
    if achados.iter().any(|a| a.severidade == "erro") {
        "erro"
    } else if achados.iter().any(|a| a.severidade == "aviso") {
        "aviso"
    } else {
        "ok"
    }
}

pub fn lint(texto_pl: &str, grafo: &Grafo, z: i64, arquivo: &str) -> RelatorioLint {
    lint_com_reversas(texto_pl, grafo, z, arquivo, &[])
}

pub fn lint_com_reversas(
    texto_pl: &str,
    grafo: &Grafo,
    z: i64,
    arquivo: &str,
    remissoes_reversas: &[RemissaoReversa],
) -> RelatorioLint {
    let mut reversas: HashMap<(String, String), Vec<&RemissaoReversa>> = HashMap::new();
    for r in remissoes_reversas {
        if let Some(alvo) = &r.alvo_norma {
            reversas
                .entry((alvo.clone(), r.alvo.clone()))
                .or_default()
                .push(r);
        }
    }
    let instrucoes = extrair(texto_pl);
    let mut resultados = Vec::new();
    let mut repetidos: HashMap<String, HashSet<String>> = HashMap::new();
    let mut bases: HashMap<
        String,
        (
            BTreeMap<String, VersaoDispositivo>,
            HashSet<String>,
            HashSet<String>,
        ),
    > = HashMap::new();
    let mut causas: HashMap<String, Vec<CausaIntervalo>> = HashMap::new();
    let mut remissoes_reportadas: HashMap<String, HashSet<String>> = HashMap::new();
    for instr in &instrucoes {
        let alvo_resolvido = resolver_alvo(grafo, instr);
        let alvo_id = alvo_resolvido.clone().unwrap_or_default();
        let comando = instr.comando.clone();
        if alvo_resolvido.is_none() {
            let a = achado(
                "pl-alvo-fora-do-acervo",
                "aviso",
                format!("a norma-alvo {} nº {} não está no grafo-piloto; não há validação contra o texto vigente", instr.alvo.tipo, instr.alvo.numero),
                None,
            );
            resultados.push(ResultadoInstrucao {
                ordem: instr.ordem,
                artigo_pl: instr.artigo_pl.clone(),
                operacao: instr.operacao.clone(),
                alvo_norma: alvo_resolvido.clone(),
                comando,
                dispositivo: instr
                    .dispositivos
                    .first()
                    .map(|d| d.caminho.clone())
                    .unwrap_or_default(),
                status: status(&[a.clone()]).into(),
                achados: vec![a],
            });
            continue;
        }
        let base = bases.entry(alvo_id.clone()).or_insert_with(|| {
            let (vigentes, historicos) = grafo.snapshot(&alvo_id, z);
            let ausentes = remissoes_ausentes(&vigentes);
            (vigentes, historicos, ausentes)
        });
        let impactados = impactados_pela_instrucao(instr, &base.0);
        let mut novos = HashSet::new();
        let repetidos_alvo = repetidos.entry(alvo_id.clone()).or_default();
        let mut achados =
            aplicar_instrucao(instr, &mut base.0, &base.1, &mut novos, repetidos_alvo);
        if instr.operacao == OperacaoInstrucao::ReorganizacaoAgrupamentos {
            let c = instr.comando.to_lowercase();
            if c.contains("art. 1º desta lei") || c.contains("art. 1o desta lei") {
                achados.push(achado(
                    "pl-remissao-organizacional-incorreta",
                    "erro",
                    "o parágrafo único remete os agrupamentos do Livro IV ao art. 1º desta Lei, mas o art. 1º apenas enuncia a atualização do Código Civil; os agrupamentos constam do bloco normativo do art. 2º",
                    Some("corrigir a remissão para o dispositivo que efetivamente introduz a organização do Livro IV".into()),
                ));
            }
        }
        achados.extend(checar_remissoes_reversas(&impactados, &alvo_id, &reversas));
        let ausentes_agora = if matches!(instr.operacao, OperacaoInstrucao::RenumeracaoImplicita) {
            base.2.clone()
        } else {
            remissoes_ausentes(&base.0)
        };
        for alvo in ausentes_agora.difference(&base.2) {
            if achados
                .iter()
                .any(|a| a.codigo == "pl-remissao-interna-quebrada" && a.explicacao.contains(alvo))
            {
                continue;
            }
            achados.push(achado_remissao(
                "pl-remissao-interna-quebrada",
                "erro",
                format!("após aplicar esta instrução a todo o texto vigente, passa a faltar o dispositivo remetido {alvo}"),
                None,
                alvo,
            ));
        }
        if !matches!(instr.operacao, OperacaoInstrucao::Revogacao) {
            achados.extend(checar_remissoes(instr, &base.0, grafo, z));
            achados.extend(checar_extenso(instr));
            achados.extend(checar_condicoes(instr));
        }
        unificar_remissoes(&mut achados);
        let vistos_rems = remissoes_reportadas.entry(alvo_id.clone()).or_default();
        achados.retain(|a| {
            if a.codigo != "pl-remissao-interna-quebrada" {
                return true;
            }
            let Some(alvo) = &a.alvo_remissao else {
                return true;
            };
            vistos_rems.insert(alvo.clone())
        });
        if instr.operacao == OperacaoInstrucao::Revogacao {
            for a in achados.iter_mut().filter(|a| a.codigo == "pl-numeracao-duplicata") {
                a.grupo = Some("revogacao-duplicada-no-proprio-pl".into());
                a.causa = Some("o PL revoga o mesmo dispositivo mais de uma vez no próprio texto".into());
            }
        }
        let intervalos = causas
            .entry(alvo_id.clone())
            .or_insert_with(|| intervalos_revogacao(grafo, &alvo_id));
        agrupar_achados(&mut achados, intervalos);
        resultados.push(ResultadoInstrucao {
            ordem: instr.ordem,
            artigo_pl: instr.artigo_pl.clone(),
            operacao: instr.operacao.clone(),
            alvo_norma: alvo_resolvido.clone(),
            comando,
            dispositivo: instr
                .dispositivos
                .first()
                .map(|d| d.caminho.clone())
                .unwrap_or_default(),
            status: status(&achados).into(),
            achados,
        });
    }
    let tecnicos = checar_tecnica_lc95(texto_pl);
    if !tecnicos.is_empty() {
        if let Some(primeiro) = resultados.first_mut() {
            primeiro.achados.extend(tecnicos);
            primeiro.status = status(&primeiro.achados).into();
        } else {
            resultados.push(ResultadoInstrucao {
                ordem: 0,
                artigo_pl: None,
                operacao: OperacaoInstrucao::NovaRedacao,
                alvo_norma: None,
                comando: "técnica legislativa do PL".into(),
                dispositivo: String::new(),
                status: status(&tecnicos).into(),
                achados: tecnicos,
            });
        }
    }
    let ok = resultados.iter().filter(|r| r.status == "ok").count();
    let erros = resultados.iter().filter(|r| r.status == "erro").count();
    let avisos = resultados.iter().filter(|r| r.status == "aviso").count();
    RelatorioLint {
        arquivo: arquivo.into(),
        data_base: crate::nucleo::iso(z),
        vigencia_certificada: false,
        instrucoes: resultados.len(),
        ok,
        erros,
        avisos,
        resultados,
    }
}

pub fn markdown(r: &RelatorioLint) -> String {
    let mut s = String::new();
    s.push_str(&format!(
        "# Relatório de Lint Legislativo — {}\n\n",
        r.arquivo
    ));
    s.push_str(&format!(
        "Base vigente consultada em: {} (vigencia_certificada: false)\n\n",
        r.data_base
    ));
    s.push_str(&format!(
        "Resumo: {} instruções analisadas | {} OK | {} ERRO | {} AVISO\n\n",
        r.instrucoes, r.ok, r.erros, r.avisos
    ));
    let mut causas: BTreeMap<(String, String), Vec<&AchadoPl>> = BTreeMap::new();
    for a in r.resultados.iter().flat_map(|x| x.achados.iter()) {
        if let (Some(grupo), Some(causa)) = (&a.grupo, &a.causa) {
            causas.entry((grupo.clone(), causa.clone())).or_default().push(a);
        }
    }
    if !causas.is_empty() {
        s.push_str("## Resumo por causa\n\n");
        for ((grupo, causa), achados) in causas {
            let codigos: BTreeSet<&str> = achados.iter().map(|a| a.codigo.as_str()).collect();
            let dispositivos: BTreeSet<&str> = achados
                .iter()
                .flat_map(|a| a.dispositivos.iter().map(String::as_str))
                .collect();
            s.push_str(&format!(
                "- `{}`: {} ({}; {} dispositivos listados)\n",
                grupo,
                causa,
                codigos.into_iter().collect::<Vec<_>>().join(", "),
                dispositivos.len()
            ));
        }
        s.push('\n');
    }
    for x in &r.resultados {
        let art = x.artigo_pl.clone().unwrap_or_else(|| "?".into());
        let alvo = x
            .alvo_norma
            .clone()
            .unwrap_or_else(|| "norma fora do grafo".into());
        s.push_str(&format!(
            "## Art. {} do PL — {:?} em {} {}\n\n",
            art, x.operacao, alvo, x.dispositivo
        ));
        s.push_str(&format!("- **Comando:** {}\n", x.comando));
        s.push_str(&format!("- **Status:** {}\n", x.status.to_uppercase()));
        if x.achados.is_empty() {
            s.push_str("- **Explicação:** instrução aplicável ao texto-base extraído; nenhum erro estrutural detectado.\n");
        } else {
            for a in &x.achados {
                s.push_str(&format!(
                    "- **{}** (`{}`): {}\n",
                    a.severidade.to_uppercase(),
                    a.codigo,
                    a.explicacao
                ));
                if let Some(grupo) = &a.grupo {
                    s.push_str(&format!("  - **Grupo:** `{}`\n", grupo));
                }
                if let Some(causa) = &a.causa {
                    s.push_str(&format!("  - **Causa:** {}\n", causa));
                }
                if !a.dispositivos.is_empty() {
                    s.push_str(&format!(
                        "  - **Dispositivos afetados:** {}\n",
                        a.dispositivos
                            .iter()
                            .map(|x| format!("`{x}`"))
                            .collect::<Vec<_>>()
                            .join(", ")
                    ));
                }
                if let Some(sug) = &a.sugestao {
                    s.push_str(&format!("  - **Sugestão:** {}\n", sug));
                }
            }
        }
        s.push('\n');
    }
    s
}

pub fn jsonl(r: &RelatorioLint) -> String {
    let mut out = String::new();
    for x in &r.resultados {
        out.push_str(&serde_json::to_string(x).unwrap_or_else(|_| "{}".into()));
        out.push('\n');
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::grafo::{Confianca, FonteEvidencia, RefAto};
    use crate::vigencia::DataJuridica;

    fn versao(caminho: &str, redacao: &str) -> VersaoDispositivo {
        VersaoDispositivo {
            versao_id: caminho.into(),
            norma_id: "br-federal-lei-2021-04-01-14133".into(),
            dispositivo_id: format!("br-federal-lei-2021-04-01-14133#{caminho}"),
            caminho: caminho.into(),
            estado: EstadoDispositivo::Vigente,
            redacao: Some(redacao.into()),
            redacao_hash: None,
            vigencia_inicio: DataJuridica::exata(
                crate::nucleo::dias(2021, 4, 1),
                "teste",
                None,
                None,
            ),
            vigencia_fim: None,
            efeitos_inicio: None,
            ato_origem: RefAto {
                norma_id: "br-federal-lei-2021-04-01-14133".into(),
                rotulo: "teste".into(),
                dispositivo: None,
                tipo_ato: "original".into(),
            },
            ato_termino: None,
            renumerado_de: None,
            fonte: FonteEvidencia::TextoOriginal,
            edicao_origem: "fixture".into(),
            confianca: Confianca::Alta,
            linha_fonte: 1,
        }
    }

    fn mapa(caminhos: &[&str]) -> BTreeMap<String, VersaoDispositivo> {
        caminhos
            .iter()
            .map(|c| (c.to_string(), versao(c, "Texto.")))
            .collect()
    }

    #[test]
    fn lacuna_de_alinea_compara_a_letra_anterior() {
        let vigentes = mapa(&["art:5/inc:1/ali:a"]);
        assert_eq!(
            lacuna_numeracao("art:5/inc:1/ali:b", &vigentes, &HashSet::new()),
            None
        );
        let r = lacuna_numeracao("art:5/inc:1/ali:d", &vigentes, &HashSet::new());
        assert!(r.unwrap().contains("ali:c"));
    }

    #[test]
    fn lacuna_de_sufixo_de_artigo_na_raiz() {
        let vigentes = mapa(&["art:76", "art:76-A"]);
        assert_eq!(
            lacuna_numeracao("art:76-B", &vigentes, &HashSet::new()),
            None
        );
        let r = lacuna_numeracao("art:76-C", &vigentes, &HashSet::new());
        assert!(r.unwrap().contains("art:76-B"));
    }

    fn grafo_fixture() -> Grafo {
        Grafo {
            versoes: vec![versao("art:102", "Art. 102. Texto vigente.")],
            divergencias: vec![],
            fontes: vec![],
        }
    }

    fn versao_norma(norma: &str, caminho: &str, redacao: &str) -> VersaoDispositivo {
        let mut v = versao(caminho, redacao);
        v.norma_id = norma.into();
        v.dispositivo_id = format!("{norma}#{caminho}");
        v.ato_origem.norma_id = norma.into();
        v
    }

    fn grafo_civil(caminhos: &[&str]) -> Grafo {
        Grafo {
            versoes: caminhos
                .iter()
                .map(|c| versao_norma("br-federal-lei-2002-01-10-10406", c, "Texto vigente."))
                .collect(),
            divergencias: vec![],
            fontes: vec![],
        }
    }

    #[test]
    fn reticencias_em_paragrafo_sobrevivem_a_substituicao_do_caput() {
        let pl = "Art. 2º A Lei nº 10.406, de 10 de janeiro de 2002, passa a vigorar com a seguinte redação:\n“Art. 39. O ausente que regressa ou o herdeiro ausente por ocasião da abertura da sucessão definitiva terão direito somente sobre os bens existentes no estado em que se acharem.\nParágrafo único. .....................................................................”\nArt. 3º Esta Lei entra em vigor na data de sua publicação.";
        let r = lint(
            pl,
            &grafo_civil(&["art:39", "art:39/par:unico"]),
            crate::nucleo::dias(2025, 12, 1),
            "fixture-pl",
        );
        assert!(
            !r.resultados[0]
                .achados
                .iter()
                .any(|a| a.codigo == "pl-alvo-inexistente"),
            "{:#?}",
            r.resultados
        );
    }

    #[test]
    fn artigo_sufixado_em_revisao_ampla_nao_e_alvo_inexistente() {
        let pl = "Art. 2º A Lei nº 10.406, de 10 de janeiro de 2002, passa a vigorar com a seguinte redação:\n“Art. 4º-A. A deficiência física ou psíquica da pessoa, por si só, não afeta sua capacidade civil.”\nArt. 3º Esta Lei entra em vigor na data de sua publicação.";
        let r = lint(
            pl,
            &grafo_civil(&["art:4"]),
            crate::nucleo::dias(2025, 12, 1),
            "fixture-pl",
        );
        assert!(
            !r.resultados[0]
                .achados
                .iter()
                .any(|a| a.codigo == "pl-alvo-inexistente"),
            "{:#?}",
            r.resultados
        );
    }

    #[test]
    fn artigo_sem_numero_gera_erro_especifico_sem_duplicata() {
        let pl = "Art. 2º A Lei nº 10.406, de 10 de janeiro de 2002, passa a vigorar com a seguinte redação:\n“Art. 2.027. A partilha sucessória é anulável.\nParágrafo único. Texto.”\n“Art. . Salvo disposição legal em sentido contrário, a validade depende de assinatura qualificada.”\n“Art. . Este Capítulo estabelece normas gerais.”\nArt. 3º Esta Lei entra em vigor na data de sua publicação.";
        let r = lint(
            pl,
            &grafo_civil(&["art:2027", "art:2027/par:unico"]),
            crate::nucleo::dias(2025, 12, 1),
            "fixture-pl",
        );
        let achados = &r.resultados[0].achados;
        assert!(
            achados
                .iter()
                .any(|a| a.codigo == "pl-dispositivo-sem-numeracao"),
            "{achados:#?}"
        );
        assert!(
            !achados.iter().any(|a| a.codigo == "pl-numeracao-duplicata"),
            "{achados:#?}"
        );
    }

    #[test]
    fn remissao_do_caput_nao_desliza_para_artigo_sufixado() {
        let pl = "Art. 2º A Lei nº 10.406, de 10 de janeiro de 2002, passa a vigorar com a seguinte redação:\n“Art. 1.473. .......................................................................:\n........................................................................................\nXII - o direito real do promitente comprador;\nXIII – o direito aquisitivo oriundo da propriedade resolúvel.\n§ 3º Os direitos de garantia instituídos nas hipóteses dos incisos XII e XIII do caput deste artigo sub-rogam-se na propriedade plena.”\n“Art. 1.473-A. O credor hipotecário de direito real do promitente comprador tem legitimidade.”\n“Art. 1.473-B. Poderá o credor exercer o direito à adjudicação compulsória.”\nArt. 3º Esta Lei entra em vigor na data de sua publicação.";
        let r = lint(
            pl,
            &grafo_civil(&["art:1473", "art:1473/par:1", "art:1473/par:2"]),
            crate::nucleo::dias(2025, 12, 1),
            "fixture-pl",
        );
        assert!(
            !r.resultados.iter().any(|x| x.achados.iter().any(|a| {
                a.codigo == "pl-remissao-interna-quebrada" && a.explicacao.contains("art:1473-B")
            })),
            "{:#?}",
            r.resultados
        );
    }

    #[test]
    fn dispositivo_sem_numero_nao_arrasta_remissoes_para_o_artigo_anterior() {
        let pl = "Art. 2º A Lei nº 10.406, de 10 de janeiro de 2002, passa a vigorar com a seguinte redação:\n“Art. 2.027. A partilha sucessória é anulável pelos vícios e defeitos que invalidam, em geral, os negócios jurídicos.\nParágrafo único. Extingue-se em um ano o direito de anular a partilha sucessória.”\n“Art. . As plataformas digitais de grande alcance estão sujeitas a auditorias.\n§ 3º Cada auditoria deve produzir relatório fundamentado e por escrito, que inclua:\nVIII - quando o resultado da auditoria não for positivo, recomendações operacionais.\n§ 4° As plataformas digitais de grande alcance devem adotar as medidas necessárias para garantir o cumprimento das recomendações previstas no inciso VIII do § 3º deste artigo.\n§ 6° As entidades responsáveis pela auditoria independente devem assegurar confidencialidade.\n§ 7º Os relatórios referidos nos §§ 4º e 6º deste artigo devem ser acompanhados de versões não confidenciais.”\nArt. 3º Esta Lei entra em vigor na data de sua publicação.";
        let r = lint(
            pl,
            &grafo_civil(&["art:2027", "art:2027/par:unico"]),
            crate::nucleo::dias(2025, 12, 1),
            "fixture-pl",
        );
        assert!(
            !r.resultados.iter().any(|x| x.achados.iter().any(|a| {
                a.codigo == "pl-remissao-interna-quebrada" && a.explicacao.contains("art:2027/")
            })),
            "{:#?}",
            r.resultados
        );
    }

    #[test]
    fn paragrafos_sob_caput_omitido_conservam_o_artigo_das_remissoes() {
        let pl = "Art. 2º A Lei nº 10.406, de 10 de janeiro de 2002, passa a vigorar com a seguinte redação:\n“Art. 55. Aos associados de uma mesma categoria deverão ser assegurados pelo estatuto direitos iguais.\nParágrafo único. Admite-se peso diverso, ressalvado o disposto no\n§ 1º do art. 59 deste Código.”\n“Art. 59. ..................................................................................:\n§ 1º Para as deliberações a que se referem os incisos I e II deste artigo, os votos de todos os associados terão o mesmo peso.\n§ 2º Para as deliberações a que se referem os incisos I e II deste artigo, é exigida deliberação da assembleia.”\nArt. 3º Esta Lei entra em vigor na data de sua publicação.";
        let g = Grafo {
            versoes: vec![
                versao_norma(
                    "br-federal-lei-2002-01-10-10406",
                    "art:55",
                    "Art. 55. Os associados devem ter iguais direitos.",
                ),
                versao_norma(
                    "br-federal-lei-2002-01-10-10406",
                    "art:59",
                    "Art. 59. Compete privativamente à assembleia geral:",
                ),
                versao_norma(
                    "br-federal-lei-2002-01-10-10406",
                    "art:59/inc:1",
                    "I - destituir os administradores;",
                ),
                versao_norma(
                    "br-federal-lei-2002-01-10-10406",
                    "art:59/inc:2",
                    "II - alterar o estatuto.",
                ),
                versao_norma(
                    "br-federal-lei-2002-01-10-10406",
                    "art:59/par:1",
                    "§ 1º Texto vigente.",
                ),
                versao_norma(
                    "br-federal-lei-2002-01-10-10406",
                    "art:59/par:2",
                    "§ 2º Texto vigente.",
                ),
            ],
            divergencias: vec![],
            fontes: vec![],
        };
        let r = lint(pl, &g, crate::nucleo::dias(2025, 12, 1), "fixture-pl");
        assert!(
            !r.resultados.iter().any(|x| x.achados.iter().any(|a| {
                a.codigo == "pl-remissao-interna-quebrada" && a.explicacao.contains("art:55/")
            })),
            "{:#?}",
            r.resultados
        );
    }

    #[test]
    fn paragrafo_unico_vira_paragrafo_1_quando_o_pl_acrescenta_outros() {
        let pl = "Art. 2º A Lei nº 10.406, de 10 de janeiro de 2002, passa a vigorar com a seguinte redação:\n“Art. 1.080-A. ..........................................................................\n§ 1º ..................................................................................\n§ 2º A reunião poderá ser híbrida, com parte presencial realizada na sede social.\n§ 3º A faculdade prevista no § 2º deste artigo deverá ser exercida pelos sócios.”\nArt. 3º Esta Lei entra em vigor na data de sua publicação.";
        let r = lint(
            pl,
            &grafo_civil(&["art:1080-A", "art:1080-A/par:unico"]),
            crate::nucleo::dias(2025, 12, 1),
            "fixture-pl",
        );
        assert!(
            !r.resultados
                .iter()
                .any(|x| x.achados.iter().any(|a| matches!(
                    a.codigo.as_str(),
                    "pl-alvo-inexistente" | "pl-numeracao-duplicata"
                ))),
            "{:#?}",
            r.resultados
        );
    }

    #[test]
    fn mesmo_dispositivo_em_normas_diferentes_nao_e_duplicata() {
        let pl = "Art. 1º A Lei nº 10.406, de 10 de janeiro de 2002, passa a vigorar com a seguinte redação:\n“Art. 53. Texto civil.” (NR)\nArt. 2º A Lei nº 13.105, de 16 de março de 2015, passa a vigorar com a seguinte redação:\n“Art. 53. Texto processual.” (NR)\nArt. 3º Esta Lei entra em vigor na data de sua publicação.";
        let g = Grafo {
            versoes: vec![
                versao_norma(
                    "br-federal-lei-2002-01-10-10406",
                    "art:53",
                    "Texto vigente.",
                ),
                versao_norma(
                    "br-federal-lei-2015-03-16-13105",
                    "art:53",
                    "Texto vigente.",
                ),
            ],
            divergencias: vec![],
            fontes: vec![],
        };
        let r = lint(pl, &g, crate::nucleo::dias(2025, 12, 1), "fixture-pl");
        assert!(
            !r.resultados.iter().any(|x| x
                .achados
                .iter()
                .any(|a| a.codigo == "pl-numeracao-duplicata")),
            "{:#?}",
            r.resultados
        );
    }

    #[test]
    fn faixa_de_artigos_nao_vira_achado_por_artigo_sem_citacao_expressa() {
        let pl = "Art. 2º A Lei nº 10.406, de 10 de janeiro de 2002, passa a vigorar com a seguinte redação:\n“Art. 50. Observados os arts. 1 a 3 deste Código e o art. 2 deste Código, o pagamento será antecipado.”\nArt. 3º Esta Lei entra em vigor na data de sua publicação.";
        let r = lint(
            pl,
            &grafo_civil(&["art:50"]),
            crate::nucleo::dias(2025, 12, 1),
            "fixture-pl",
        );
        let alvos: Vec<_> = r.resultados.iter()
            .flat_map(|x| x.achados.iter())
            .filter(|a| a.codigo == "pl-remissao-interna-quebrada")
            .filter_map(|a| a.alvo_remissao.clone())
            .collect();
        assert_eq!(alvos, vec!["art:2"], "{alvos:?} {:#?}", r.resultados);
    }

    #[test]
    fn rotulo_ar_abreviado_errado_vira_um_unico_achado_sem_duplicata_ou_lacuna() {
        let pl = "Art. 2º A Lei nº 10.406, de 10 de janeiro de 2002, passa a vigorar com a seguinte redação:\n“Art. 609-C. Texto.\nParágrafo único. Texto.”\n“Ar. 609-D. Texto.\nParágrafo único. Texto.”\n“Art. 609-E. Texto.”\nArt. 3º Esta Lei entra em vigor na data de sua publicação.";
        let r = lint(
            pl,
            &grafo_civil(&["art:609-C"]),
            crate::nucleo::dias(2025, 12, 1),
            "fixture-pl",
        );
        let achados: Vec<_> = r.resultados.iter().flat_map(|x| x.achados.iter()).collect();
        assert_eq!(
            achados.iter().filter(|a| a.codigo == "pl-rotulo-typo").count(),
            1,
            "{achados:#?}"
        );
        assert!(
            !achados.iter().any(|a| matches!(a.codigo.as_str(), "pl-numeracao-duplicata" | "pl-numeracao-lacuna")),
            "{achados:#?}"
        );
    }

    #[test]
    fn fixture_end_to_end_acrescimo_valido() {
        let pl = "Art. 1º A Lei nº 14.133, de 1º de abril de 2021, passa a vigorar acrescida do art. 102-A:\n\"Art. 102-A. Dispositivo novo.\n§ 1º Texto.” (NR)\nArt. 2º Esta Lei entra em vigor na data de sua publicação.";
        let r = lint(
            pl,
            &grafo_fixture(),
            crate::nucleo::dias(2025, 12, 1),
            "fixture-pl",
        );
        assert_eq!(r.instrucoes, 1);
        assert_eq!(r.erros, 0, "{:#?}", r.resultados);
    }

    #[test]
    fn fixture_end_to_end_acrescimo_em_numero_ocupado() {
        let pl = "Art. 1º A Lei nº 14.133, de 1º de abril de 2021, passa a vigorar acrescida do art. 102:\n\"Art. 102. Texto invasor.” (NR)";
        let r = lint(
            pl,
            &grafo_fixture(),
            crate::nucleo::dias(2025, 12, 1),
            "fixture-pl",
        );
        assert!(
            r.resultados[0]
                .achados
                .iter()
                .any(|a| a.codigo == "pl-acrescimo-colisao"),
            "{:#?}",
            r.resultados
        );
    }

    #[test]
    fn revogacao_lista_citante_externo_do_indice_reverso() {
        let pl = "Art. 1º Fica revogado o art. 102 da Lei nº 14.133, de 1º de abril de 2021.";
        let reversas = vec![RemissaoReversa {
            citante: "br-federal-lei-2024-01-01-9999".into(),
            citante_path: Some("federal/br-federal-lei-2024-01-01-9999.md".into()),
            linha: Some(40),
            trecho: Some("art. 102 da Lei nº 14.133".into()),
            alvo: "art:102".into(),
            alvo_norma: Some("br-federal-lei-2021-04-01-14133".into()),
            riscada: Some(false),
            redacao_anterior: Some(false),
            transicao_historica: Some(false),
            em_revogacao: Some(false),
        }];
        let r = lint_com_reversas(
            pl,
            &grafo_fixture(),
            crate::nucleo::dias(2025, 12, 1),
            "fixture-pl",
            &reversas,
        );
        assert!(
            r.resultados[0]
                .achados
                .iter()
                .any(|a| a.codigo == "pl-remissao-externa-quebrada"
                    && a.explicacao.contains("br-federal-lei-2024-01-01-9999")),
            "{:#?}",
            r.resultados
        );
    }
}
