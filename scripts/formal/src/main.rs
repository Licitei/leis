//! formal — varre o acervo, monta a estrutura de cada norma, resolve
//! remissões e aponta erros lógicos.
//!
//! Uso: formal SAIDA.jsonl [DIR ...]   (padrão: federal estaduais municipais)
//!
//! Tipos de achado:
//!   interna-inexistente   remissão "desta Lei"/"deste artigo" a dispositivo que não existe
//!   interna-revogada      remissão a dispositivo que só existe revogado/vetado
//!   externa-inexistente   remissão a dispositivo inexistente de outra norma do acervo
//!   citacao-data          norma citada com número que não bate com a data

#[cfg(feature = "solver")]
mod condicoes;
mod estrutura;
mod extenso;
mod nucleo;
mod remissoes;

use rayon::prelude::*;
use regex::Regex;
use remissoes::{Citacao, Escopo, Remissao};
use serde_json::{json, Value};
use std::collections::{BTreeMap, HashMap, HashSet};
use std::io::{BufWriter, Write};
use std::path::{Path, PathBuf};
use std::sync::LazyLock;

static NOME: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"^br-(federal|municipal-\d+|[a-z]{2})-(.+?)-(\d{4}-\d{2}-\d{2})-(.+)$").unwrap());

struct Info {
    id: String,
    path: String,
    tipo: String,
    numero: String,
    data: String,
    esfera: String,
    edicao: String,
    titulo: String,
    contigua: bool,
    max_art: u32,
    linha_anexo: Option<usize>,
    caminhos: HashSet<String>,
    sombra: HashSet<String>,
    incertos: HashSet<String>,
    so_revogados: HashSet<String>,
    rems: Vec<Remissao>,
    cits: Vec<Citacao>,
    datas: Vec<remissoes::DataImpossivel>,
    #[cfg(feature = "solver")]
    condicoes: Vec<condicoes::Achado>,
    extensos: Vec<extenso::Divergencia>,
}

fn processar(path: &Path) -> Option<Info> {
    let texto = std::fs::read_to_string(path).ok()?;
    let n = estrutura::parse(&texto);
    let (rems, cits, datas) = remissoes::extrair(&n);
    #[cfg(feature = "solver")]
    let conds = condicoes::analisar(&n);
    let extensos = extenso::analisar(&n.corpo);

    let base = path.file_stem()?.to_string_lossy().to_string();
    let path_s = path.to_string_lossy().to_string();
    let mut m = n.meta.clone();
    let esfera_dir = if path_s.starts_with("federal") || path_s.contains("/federal/") {
        "federal"
    } else if path_s.contains("municipais") {
        "municipal"
    } else {
        "estadual"
    };
    m.entry("esfera".into()).or_insert(esfera_dir.into());
    if let Some(c) = NOME.captures(&base) {
        let esfera = match &c[1] {
            "federal" => "federal",
            e if e.starts_with("municipal") => "municipal",
            _ => "estadual",
        };
        let numero = c[4].trim_end_matches("-consolidada").trim_end_matches("-planalto").to_string();
        m.entry("esfera".into()).or_insert(esfera.into());
        m.entry("norma_tipo".into()).or_insert(c[2].into());
        m.entry("norma_data".into()).or_insert(c[3].into());
        m.entry("norma_numero".into()).or_insert(numero);
        let ed = if path_s.contains("/edicoes/") { "consolidada" } else { "original" };
        m.entry("edicao_tipo".into()).or_insert(ed.into());
    }
    let titulo = m.get("titulo").cloned().unwrap_or_else(|| {
        n.corpo
            .iter()
            .find(|s| s.len() > 10 && s.contains(" DE ") && *s == &s.to_uppercase())
            .cloned()
            .unwrap_or_else(|| base.clone())
    });

    let mut vivos = HashSet::new();
    let mut revog = HashSet::new();
    for d in &n.dispositivos {
        if d.revogado { revog.insert(d.caminho.clone()) } else { vivos.insert(d.caminho.clone()) };
    }
    let so_revogados = revog.difference(&vivos).cloned().collect();
    let get = |k: &str| m.get(k).cloned().unwrap_or_default();

    Some(Info {
        id: m.get("id").cloned().unwrap_or(base),
        path: path_s,
        tipo: get("norma_tipo"),
        numero: get("norma_numero").replace('.', ""),
        data: get("norma_data"),
        esfera: get("esfera"),
        edicao: get("edicao_tipo"),
        titulo,
        contigua: n.contigua(),
        max_art: n.artigos_seq.iter().copied().max().unwrap_or(0),
        linha_anexo: n.linha_anexo,
        caminhos: n.caminhos.into_iter().flatten().collect(),
        sombra: n.sombra,
        incertos: n.incertos,
        so_revogados,
        rems,
        cits,
        datas,
        #[cfg(feature = "solver")]
        condicoes: conds,
        extensos,
    })
}

fn arquivos(dir: &Path, out: &mut Vec<PathBuf>) {
    let Ok(rd) = std::fs::read_dir(dir) else { return };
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

/// Prefixo mais curto do alvo que não existe (onde a remissão quebra).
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

fn filhos(caminhos: &HashSet<String>, pai: &str, nivel: &str) -> Vec<String> {
    let pre = format!("{pai}/{nivel}:");
    let mut v: Vec<String> = caminhos
        .iter()
        .filter_map(|c| c.strip_prefix(&pre).filter(|r| !r.contains('/')).map(String::from))
        .collect();
    v.sort_by_key(|s| {
        let (n, suf) = s.split_once('-').unwrap_or((s, ""));
        (n.parse::<u32>().unwrap_or(u32::MAX), suf.to_string(), s.clone())
    });
    v
}

fn art_num(alvo: &str) -> (String, Option<u32>, bool) {
    let art = alvo.split('/').next().unwrap_or("").to_string();
    let k = art.trim_start_matches("art:");
    (art.clone(), k.parse().ok(), k.contains('-'))
}

/// alta: estrutura lida sem buracos e erro inequívoco.
fn confianca(i: &Info, alvo: &str, quebra: &str) -> &'static str {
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
    let Some((pai, ult)) = quebra.rsplit_once('/') else { return "media" };
    if i.incertos.contains(pai) {
        return "baixa"; // itens sem rótulo na fonte
    }
    // buraco na sequência de irmãos (tem II e IV, falta III) = parse duvidoso
    let (nivel, rotulo) = ult.split_once(':').unwrap_or((ult, ""));
    let irmaos = filhos(&i.caminhos, pai, nivel);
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

/// O alvo não existe onde foi apontado, mas a mesma cauda (inciso/alínea) existe
/// sob outra parte do mesmo artigo: "inciso I do caput" quando o inciso está no § 1º.
fn deslocamento(caminhos: &HashSet<String>, alvo: &str) -> Option<String> {
    let mut partes = alvo.split('/');
    let art = partes.next()?;
    let cauda: Vec<&str> = partes.filter(|p| !p.starts_with("par:")).collect();
    if cauda.is_empty() {
        return None;
    }
    let cauda = cauda.join("/");
    let mut achados: Vec<&String> = caminhos
        .iter()
        .filter(|c| {
            c.strip_prefix(art)
                .and_then(|r| r.strip_prefix('/'))
                .is_some_and(|r| r.ends_with(&cauda) && r.len() > cauda.len() && r[..r.len() - cauda.len()].starts_with("par:"))
        })
        .collect();
    achados.sort();
    (achados.len() == 1).then(|| achados[0].clone())
}

/// "desta Lei" num decreto aponta para outra norma; só vale o qualificador compatível.
fn qualificador_compativel(tipo: &str, q: &str) -> bool {
    let q = q.split_whitespace().skip(1).collect::<Vec<_>>().join(" ");
    let lei = q.starts_with("lei") || q.starts_with("código") || q.starts_with("codigo")
        || q.starts_with("estatuto") || q.starts_with("consolida");
    match tipo {
        "lei" | "lei-complementar" | "lei-delegada" | "lei-ordinaria" => lei,
        "decreto" | "decreto-lei" => !q.starts_with("lei") && !q.starts_with("medida") && !q.starts_with("emenda"),
        "medida-provisoria" => q.starts_with("medida") || q.starts_with("lei"),
        "emenda-constitucional" => q.starts_with("emenda"),
        "constituicao" => q.starts_with("constitui"),
        _ => true,
    }
}

const TIPOS_NUMERADOS: [&str; 6] =
    ["lei", "lei-complementar", "decreto-lei", "medida-provisoria", "emenda-constitucional", "decreto"];

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let Some(saida) = args.first() else {
        eprintln!("uso: formal SAIDA.jsonl [DIR ...]");
        std::process::exit(2);
    };
    let dirs: Vec<String> = if args.len() > 1 {
        args[1..].to_vec()
    } else {
        ["federal", "estaduais", "municipais"].map(String::from).to_vec()
    };

    let mut paths = Vec::new();
    for d in &dirs {
        arquivos(Path::new(d), &mut paths);
    }
    paths.sort();
    eprintln!("{} arquivos", paths.len());

    let normas: Vec<Info> = paths.par_iter().filter_map(|p| processar(p)).collect();
    eprintln!("{} normas lidas", normas.len());

    // índice federal por (tipo, número)
    let mut federais: HashMap<(&str, &str), Vec<&Info>> = HashMap::new();
    for n in &normas {
        if n.esfera == "federal" && !n.tipo.is_empty() && !n.numero.is_empty() {
            federais.entry((n.tipo.as_str(), n.numero.as_str())).or_default().push(n);
        }
    }
    for v in federais.values_mut() {
        v.sort_by_key(|c| (c.edicao != "consolidada", c.path.clone()));
    }
    let alvo_ext = |tipo: &str, numero: &str, ano: Option<u32>| -> Option<&Info> {
        let cands = federais.get(&(tipo, numero))?;
        cands.iter().copied().find(|c| ano.is_none_or(|a| c.data.starts_with(&a.to_string())))
    };

    let resultados: Vec<(Vec<Value>, BTreeMap<String, u64>)> = normas
        .par_iter()
        .map(|n| {
            let mut out = Vec::new();
            let mut st: BTreeMap<String, u64> = BTreeMap::new();
            st.insert("dispositivos".into(), n.caminhos.len() as u64);
            let mut conta = |k: String| *st.entry(k).or_default() += 1;
            conta("normas".into());
            let base = |tipo: &str, conf: &str| {
                json!({"tipo": tipo, "confianca": conf, "norma": n.id, "path": n.path, "titulo": n.titulo,
                       "esfera": n.esfera, "data_norma": n.data})
            };
            let mut vistos = HashSet::new();

            for r in &n.rems {
                conta("remissoes".into());
                conta(format!("remissoes_{}", r.escopo.nome()));
                let xn = r.ext.as_ref().map(|e| e.numero.as_str()).unwrap_or("");
                if !vistos.insert((r.linha, r.alvo.as_str(), r.escopo, xn)) {
                    continue;
                }
                match r.escopo {
                    Escopo::Proprio | Escopo::Relativo => {
                        if r.qualificador.as_deref().is_some_and(|q| !qualificador_compativel(&n.tipo, q)) {
                            conta("self_qualificador_incompativel".into());
                            continue;
                        }
                        if n.sombra.contains(&r.alvo) {
                            conta("resolvida_na_sombra".into());
                            continue;
                        }
                        if let Some(q) = falta(&n.caminhos, &r.alvo) {
                            let conf = if n.linha_anexo.is_some_and(|a| r.linha >= a) {
                                "baixa" // remissão dentro de anexo/tabela: "desta Lei" pode ser outra norma
                            } else {
                                match confianca(n, &r.alvo, &q) {
                                    "alta" if r.riscada => "media",
                                    c => c,
                                }
                            };
                            let existentes = q.rsplit_once('/').map(|(pai, ult)| {
                                filhos(&n.caminhos, pai, ult.split(':').next().unwrap_or(""))
                            });
                            let deslocada = deslocamento(&n.caminhos, &r.alvo);
                            let tipo = if deslocada.is_some() { "interna-deslocada" } else { "interna-inexistente" };
                            let mut v = base(tipo, conf);
                            v["encontrado_em"] = json!(deslocada);
                            v["linha"] = json!(r.linha);
                            v["trecho"] = json!(r.trecho);
                            v["origem"] = json!(r.origem);
                            v["alvo"] = json!(r.alvo);
                            v["quebra"] = json!(q);
                            v["existentes"] = json!(existentes);
                            conta(format!("{tipo}/{conf}"));
                            out.push(v);
                        } else if n.so_revogados.contains(&r.alvo) {
                            let mut v = base("interna-revogada", "media");
                            v["linha"] = json!(r.linha);
                            v["trecho"] = json!(r.trecho);
                            v["origem"] = json!(r.origem);
                            v["alvo"] = json!(r.alvo);
                            conta("interna-revogada/media".into());
                            out.push(v);
                        }
                    }
                    Escopo::Externo => {
                        let Some(e) = &r.ext else { continue };
                        if n.esfera != "federal" && !e.federal {
                            conta("ext_ambigua_local".into()); // pode ser norma estadual/municipal
                            continue;
                        }
                        let Some(a) = alvo_ext(&e.tipo, &e.numero, e.ano) else {
                            conta("ext_fora_do_acervo".into());
                            continue;
                        };
                        conta("ext_resolvidas".into());
                        let Some(q) = falta(&a.caminhos, &r.alvo) else { continue };
                        let (art, num, sufixo) = art_num(&r.alvo);
                        let conf = if q == art {
                            let certo = a.contigua && !sufixo && num.is_some_and(|k| k > a.max_art);
                            match (certo, a.edicao == "consolidada") {
                                (true, true) => "alta",
                                (true, false) => "media",
                                _ => "baixa",
                            }
                        } else if a.contigua && a.edicao == "consolidada" {
                            "alta"
                        } else {
                            "media"
                        };
                        let mut v = base("externa-inexistente", conf);
                        v["linha"] = json!(r.linha);
                        v["trecho"] = json!(r.trecho);
                        v["origem"] = json!(r.origem);
                        v["alvo"] = json!(r.alvo);
                        v["quebra"] = json!(q);
                        v["alvo_norma"] = json!(a.id);
                        v["alvo_titulo"] = json!(a.titulo);
                        conta(format!("externa-inexistente/{conf}"));
                        out.push(v);
                    }
                    Escopo::Anexo => {}
                }
            }

            for c in &n.cits {
                conta("citacoes".into());
                let e = &c.ext;
                let Some(d) = &e.data else { continue };
                if !TIPOS_NUMERADOS.contains(&e.tipo.as_str()) || (n.esfera != "federal" && !e.federal) {
                    continue;
                }
                let Some(cands) = federais.get(&(e.tipo.as_str(), e.numero.as_str())) else { continue };
                conta("citacoes_resolvidas".into());
                let datas: Vec<&str> = {
                    let mut v: Vec<&str> = cands.iter().map(|x| x.data.as_str()).filter(|x| !x.is_empty()).collect();
                    v.sort();
                    v.dedup();
                    v
                };
                if datas.is_empty() || datas.contains(&d.as_str()) {
                    continue;
                }
                // a própria norma citando a si mesma: divergência é do metadado, não da lei
                if n.esfera == "federal" && n.tipo == e.tipo && n.numero == e.numero {
                    continue;
                }
                let mesmo_ano = datas.iter().any(|x| x[..4] == d[..4]);
                // numeração reiniciou várias vezes (leis em 1946, decretos-lei em 1965,
                // decretos em 1991, ECs em 1992): ano diferente só conta dentro da série atual
                // série de numeração em vigor na data (None = não comparável entre anos)
                let serie = |data: &str| -> Option<u8> {
                    match e.tipo.as_str() {
                        "lei" => (data >= "1946").then_some(1),
                        "lei-complementar" => (data >= "1967").then_some(1),
                        "emenda-constitucional" => (data >= "1992").then_some(1),
                        "medida-provisoria" => Some(if data < "2001-09-12" { 1 } else { 2 }),
                        _ => None, // decreto, decreto-lei: só com mesmo ano
                    }
                };
                let comparavel = serie(d).is_some() && datas.iter().all(|x| serie(x) == serie(d));
                if !mesmo_ano && !comparavel {
                    continue;
                }
                let conf = if mesmo_ano || datas.len() == 1 { "alta" } else { "media" };
                let mut v = base("citacao-data", conf);
                v["linha"] = json!(c.linha);
                v["trecho"] = json!(c.trecho);
                v["citada"] = json!(format!("{} {}", e.tipo, e.numero));
                v["data_citada"] = json!(d);
                v["datas_reais"] = json!(datas);
                conta(format!("citacao-data/{conf}"));
                out.push(v);
            }
            #[cfg(feature = "solver")]
            for c in &n.condicoes {
                // faixas: média até revisão (irmãos nem sempre são faixas excludentes)
                let conf = match c.tipo {
                    "condicao-impossivel" | "faixas-lacuna" | "faixas-sobreposicao" => "alta",
                    _ => "media", // fronteira: diferença de 1 centavo/1 dia
                };
                let mut v = base(c.tipo, conf);
                v["linha"] = json!(c.linha);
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
                let mut v = base("extenso-divergente", "alta");
                v["linha"] = json!(d.linha);
                v["trecho"] = json!(d.trecho);
                v["grandeza"] = json!(d.tipo);
                let fmt = |x: i64| if d.tipo == "reais" {
                    nucleo::formatar_reais(x)
                } else {
                    format!("{},{:02}%", x / 100, x % 100)
                };
                v["algarismos"] = json!(fmt(d.algarismos));
                v["extenso"] = json!(fmt(d.extenso));
                conta("extenso-divergente/alta".into());
                out.push(v);
            }
            for d in &n.datas {
                let mut v = base("data-impossivel", "alta");
                v["linha"] = json!(d.linha);
                v["trecho"] = json!(d.trecho);
                conta("data-impossivel/alta".into());
                out.push(v);
            }
            (out, st)
        })
        .collect();

    let mut stats: BTreeMap<String, u64> = BTreeMap::new();
    let f = std::fs::File::create(saida).expect("criar saída");
    let mut w = BufWriter::new(f);
    for (achados, st) in resultados {
        for a in achados {
            writeln!(w, "{a}").unwrap();
        }
        for (k, v) in st {
            *stats.entry(k).or_default() += v;
        }
    }
    w.flush().unwrap();
    println!("{}", serde_json::to_string_pretty(&stats).unwrap());
}
