//! Extrator de dispositivos do acervo com IDs estáveis e contagem reprodutível.
//!
//! Usa exatamente o parser de [`estrutura`] sem alterar a lógica de detecção.
//! Cada dispositivo recebe um ID estável (`<norma_id>#<caminho>`, com prefixo
//! `seg:<N>/` em segmentos auxiliares e sufixo `@<k>` quando o mesmo caminho
//! reaparece no mesmo segmento, por exemplo em redação anterior riscada).

#[expect(
    dead_code,
    unused_imports,
    reason = "módulo compartilhado com o binário principal `formal`"
)]
#[path = "../nucleo.rs"]
mod nucleo;

#[cfg_attr(
    not(test),
    expect(
        dead_code,
        reason = "módulo compartilhado com o binário principal `formal`"
    )
)]
#[path = "../estrutura.rs"]
mod estrutura;

#[cfg(test)]
mod grafo {
    use regex::Regex;
    use std::borrow::Cow;
    use std::sync::LazyLock;

    static RE_ART_SEM_PONTO: LazyLock<Regex> =
        LazyLock::new(|| crate::compilar_regex(r"(?m)^Art (\d)"));

    pub fn normalizar_fonte_para_grafo(texto: &str) -> Cow<'_, str> {
        RE_ART_SEM_PONTO.replace_all(texto, "Art. $1")
    }
}

use estrutura::RotuloSegmento;
use rayon::prelude::*;
use regex::Regex;
use serde::Serialize;
use std::collections::{BTreeMap, BTreeSet, HashMap, HashSet};
use std::fs::File;
use std::io::{BufWriter, Write};
use std::path::{Path, PathBuf};

const ESFERAS_PADRAO: [&str; 3] = ["federal", "estaduais", "municipais"];
const TAMANHO_LOTE: usize = 2048;

pub(crate) fn compilar_regex(pat: &str) -> Regex {
    match Regex::new(pat) {
        Ok(re) => re,
        Err(e) => {
            eprintln!("regex inválida: {e}");
            std::process::exit(2);
        }
    }
}

#[derive(Debug)]
enum Cli {
    Ajuda,
    Executar {
        raiz: PathBuf,
        dirs: Vec<PathBuf>,
        saida: Option<PathBuf>,
        resumo: Option<PathBuf>,
    },
}

#[derive(Serialize)]
struct RegistroDispositivo<'a> {
    id: &'a str,
    norma_id: &'a str,
    norma_caminho: &'a str,
    esfera: &'a str,
    caminho: &'a str,
    tipo: &'static str,
    segmento: usize,
    rotulo_segmento: Option<&'static str>,
    ordem: usize,
    linha: usize,
    revogado: bool,
    vetado: bool,
}

struct ItemDispositivo {
    id: String,
    caminho: String,
    tipo: &'static str,
    segmento: usize,
    rotulo_segmento: Option<&'static str>,
    ordem: usize,
    linha: usize,
    revogado: bool,
    vetado: bool,
}

#[derive(Debug, Default, Serialize)]
struct ResumoContagens {
    normas_total: usize,
    normas_com_estrutura: usize,
    normas_sem_estrutura: usize,
    normas_por_esfera: BTreeMap<String, usize>,
    normas_com_estrutura_por_esfera: BTreeMap<String, usize>,
    normas_sem_estrutura_por_esfera: BTreeMap<String, usize>,
    dispositivos_total: usize,
    dispositivos_unicos_por_segmento: usize,
    dispositivos_por_esfera: BTreeMap<String, usize>,
    dispositivos_por_tipo: BTreeMap<String, usize>,
    dispositivos_revogados: usize,
    dispositivos_vetados: usize,
    dispositivos_em_segmentos_auxiliares: usize,
    nota_metodo: &'static str,
}

struct NormaExtraida {
    norma_id: String,
    norma_caminho: String,
    esfera: String,
    dispositivos: Vec<ItemDispositivo>,
    unicos_por_segmento: usize,
}

const fn uso() -> &'static str {
    "uso: dispositivos [OPÇÕES] [DIR ...]\n\
     percorre DIR (padrão: federal estaduais municipais sob --raiz) usando o parser\n\
     de `estrutura.rs` e emite dispositivos em JSONL + resumo exato em JSON no stdout.\n\n\
     opções:\n\
       --saida ARQ     grava os dispositivos em JSONL\n\
       --resumo ARQ    grava também o resumo de contagens em JSON\n\
       --raiz DIR      raiz do acervo (padrão: '.')\n\
       -h, --help      mostra este uso"
}

fn interpretar(args: &[String]) -> Result<Cli, (i32, String)> {
    if args.iter().any(|a| a == "-h" || a == "--help") {
        return Ok(Cli::Ajuda);
    }
    let mut raiz = PathBuf::from(".");
    let mut saida = None;
    let mut resumo = None;
    let mut dirs = Vec::new();
    let mut i = 0;
    while i < args.len() {
        match args[i].as_str() {
            "--raiz" => {
                i += 1;
                let Some(v) = args.get(i) else {
                    return Err((2, "--raiz exige um diretório".into()));
                };
                raiz = PathBuf::from(v);
            }
            "--saida" => {
                i += 1;
                let Some(v) = args.get(i) else {
                    return Err((2, "--saida exige um arquivo".into()));
                };
                saida = Some(PathBuf::from(v));
            }
            "--resumo" => {
                i += 1;
                let Some(v) = args.get(i) else {
                    return Err((2, "--resumo exige um arquivo".into()));
                };
                resumo = Some(PathBuf::from(v));
            }
            a if a.starts_with('-') => return Err((2, format!("opção desconhecida: {a}"))),
            a => dirs.push(PathBuf::from(a)),
        }
        i += 1;
    }
    if dirs.is_empty() {
        dirs = ESFERAS_PADRAO.iter().map(PathBuf::from).collect();
    }
    for d in &dirs {
        let existe = if d.is_absolute() {
            d.is_dir()
        } else {
            raiz.join(d).is_dir()
        };
        if !existe {
            let completo = if d.is_absolute() {
                d.display().to_string()
            } else {
                raiz.join(d).display().to_string()
            };
            return Err((1, format!("diretório inexistente: {completo}")));
        }
    }
    Ok(Cli::Executar {
        raiz,
        dirs,
        saida,
        resumo,
    })
}

fn coletar_arquivos(dir: &Path, out: &mut Vec<PathBuf>) -> Result<(), String> {
    let rd =
        std::fs::read_dir(dir).map_err(|e| format!("erro ao listar {}: {e}", dir.display()))?;
    for entry in rd {
        let entry = entry.map_err(|e| format!("erro ao ler entrada em {}: {e}", dir.display()))?;
        let p = entry.path();
        let nome = entry.file_name();
        let nome = nome.to_string_lossy();
        if nome.starts_with('.') || nome == "target" {
            continue;
        }
        if p.is_dir() {
            coletar_arquivos(&p, out)?;
        } else if nome.ends_with(".md") && nome != "README.md" {
            out.push(p);
        }
    }
    Ok(())
}

fn caminho_relativo(raiz_canon: &Path, path_canon: &Path) -> Result<String, String> {
    let rel = path_canon.strip_prefix(raiz_canon).map_err(|_| {
        format!(
            "arquivo {} está fora da raiz {}",
            path_canon.display(),
            raiz_canon.display()
        )
    })?;
    Ok(rel.to_string_lossy().replace('\\', "/"))
}

fn detectar_esfera(norma_caminho: &str, norma_id: &str) -> String {
    let primeiro = norma_caminho.split('/').next().unwrap_or("");
    if ESFERAS_PADRAO.contains(&primeiro) {
        return primeiro.to_string();
    }
    for seg in norma_caminho.split('/') {
        if ESFERAS_PADRAO.contains(&seg) {
            return seg.to_string();
        }
    }
    if norma_id.starts_with("br-federal-") {
        "federal".to_string()
    } else if norma_id.starts_with("br-municipal-") {
        "municipais".to_string()
    } else if norma_id.starts_with("br-") {
        "estaduais".to_string()
    } else {
        "desconhecida".to_string()
    }
}

fn tipo_dispositivo(caminho: &str) -> &'static str {
    let ultimo = caminho.rsplit('/').next().unwrap_or(caminho);
    if ultimo.starts_with("art:") {
        "artigo"
    } else if ultimo.starts_with("par:") {
        "paragrafo"
    } else if ultimo.starts_with("inc:") {
        "inciso"
    } else if ultimo.starts_with("ali:") {
        "alinea"
    } else if ultimo.starts_with("item:") {
        "item"
    } else {
        "desconhecido"
    }
}

const fn rotulo_segmento_str(r: Option<RotuloSegmento>) -> Option<&'static str> {
    match r {
        Some(RotuloSegmento::Corpo) => Some("corpo"),
        Some(RotuloSegmento::Adct) => Some("adct"),
        Some(RotuloSegmento::Anexo) => Some("anexo"),
        Some(RotuloSegmento::Regulamento) => Some("regulamento"),
        None => None,
    }
}

fn montar_id_estavel(norma_id: &str, seg: usize, caminho: &str, ocorrencia: usize) -> String {
    let base = if seg == 0 {
        format!("{norma_id}#{caminho}")
    } else {
        format!("{norma_id}#seg:{seg}/{caminho}")
    };
    if ocorrencia <= 1 {
        base
    } else {
        format!("{base}@{ocorrencia}")
    }
}

fn extrair_norma(raiz_canon: &Path, path_canon: &Path) -> Result<NormaExtraida, String> {
    let texto = std::fs::read_to_string(path_canon)
        .map_err(|e| format!("erro ao ler {}: {e}", path_canon.display()))?;
    let norma = estrutura::parse(&texto);
    let norma_id = path_canon
        .file_stem()
        .map(|s| s.to_string_lossy().into_owned())
        .ok_or_else(|| format!("caminho sem file_stem: {}", path_canon.display()))?;
    let norma_caminho = caminho_relativo(raiz_canon, path_canon)?;
    let esfera = detectar_esfera(&norma_caminho, &norma_id);

    let mut ocorrencias: HashMap<(usize, String), usize> = HashMap::new();
    let mut dispositivos = Vec::with_capacity(norma.dispositivos.len());

    for (idx, d) in norma.dispositivos.into_iter().enumerate() {
        let occ = {
            let chave = (d.seg, d.caminho.clone());
            let entry = ocorrencias.entry(chave).or_insert(0);
            *entry += 1;
            *entry
        };
        let id = montar_id_estavel(&norma_id, d.seg, &d.caminho, occ);
        let tipo = tipo_dispositivo(&d.caminho);
        let linha_fonte = norma
            .linhas_fonte
            .get(d.linha.saturating_sub(1))
            .copied()
            .unwrap_or(d.linha);
        dispositivos.push(ItemDispositivo {
            id,
            caminho: d.caminho,
            tipo,
            segmento: d.seg,
            rotulo_segmento: rotulo_segmento_str(d.rotulo_segmento),
            ordem: idx + 1,
            linha: linha_fonte,
            revogado: d.revogado,
            vetado: d.vetado,
        });
    }

    Ok(NormaExtraida {
        norma_id,
        norma_caminho,
        esfera,
        dispositivos,
        unicos_por_segmento: ocorrencias.len(),
    })
}

fn abrir_saida(path: &Path) -> Result<BufWriter<File>, String> {
    if let Some(pai) = path.parent() {
        if !pai.as_os_str().is_empty() {
            std::fs::create_dir_all(pai)
                .map_err(|e| format!("erro ao criar diretório {}: {e}", pai.display()))?;
        }
    }
    let f = File::create(path).map_err(|e| format!("erro ao criar {}: {e}", path.display()))?;
    Ok(BufWriter::with_capacity(1 << 20, f))
}

fn incrementar_chave(mapa: &mut BTreeMap<String, usize>, chave: &str, qtd: usize) {
    if let Some(v) = mapa.get_mut(chave) {
        *v += qtd;
    } else {
        mapa.insert(chave.to_string(), qtd);
    }
}

fn registrar_no_resumo(resumo: &mut ResumoContagens, item: &NormaExtraida) {
    resumo.normas_total += 1;
    incrementar_chave(&mut resumo.normas_por_esfera, &item.esfera, 1);
    if item.dispositivos.is_empty() {
        resumo.normas_sem_estrutura += 1;
        incrementar_chave(&mut resumo.normas_sem_estrutura_por_esfera, &item.esfera, 1);
    } else {
        resumo.normas_com_estrutura += 1;
        incrementar_chave(&mut resumo.normas_com_estrutura_por_esfera, &item.esfera, 1);
    }
    resumo.dispositivos_unicos_por_segmento += item.unicos_por_segmento;
    resumo.dispositivos_total += item.dispositivos.len();
    if !item.dispositivos.is_empty() {
        incrementar_chave(
            &mut resumo.dispositivos_por_esfera,
            &item.esfera,
            item.dispositivos.len(),
        );
    }
    for d in &item.dispositivos {
        incrementar_chave(&mut resumo.dispositivos_por_tipo, d.tipo, 1);
        if d.revogado {
            resumo.dispositivos_revogados += 1;
        }
        if d.vetado {
            resumo.dispositivos_vetados += 1;
        }
        if d.segmento > 0 {
            resumo.dispositivos_em_segmentos_auxiliares += 1;
        }
    }
}

fn executar(
    raiz: &Path,
    dirs: &[PathBuf],
    saida: Option<&Path>,
    resumo_path: Option<&Path>,
) -> Result<ResumoContagens, String> {
    let raiz_canon = std::fs::canonicalize(raiz)
        .map_err(|e| format!("erro ao resolver raiz {}: {e}", raiz.display()))?;
    let mut brutos = Vec::new();
    for d in dirs {
        if d.is_absolute() {
            coletar_arquivos(d, &mut brutos)?;
        } else {
            coletar_arquivos(&raiz_canon.join(d), &mut brutos)?;
        }
    }
    let mut unicos: BTreeSet<(String, PathBuf)> = BTreeSet::new();
    for p in brutos {
        let canon = std::fs::canonicalize(&p)
            .map_err(|e| format!("erro ao resolver {}: {e}", p.display()))?;
        let rel = caminho_relativo(&raiz_canon, &canon)?;
        unicos.insert((rel, canon));
    }
    let mut stems_vistos: HashMap<String, String> = HashMap::with_capacity(unicos.len());
    let mut paths: Vec<PathBuf> = Vec::with_capacity(unicos.len());
    for (rel, canon) in unicos {
        let stem = canon
            .file_stem()
            .map(|s| s.to_string_lossy().into_owned())
            .ok_or_else(|| format!("caminho sem file_stem: {}", canon.display()))?;
        if let Some(anterior) = stems_vistos.insert(stem.clone(), rel.clone()) {
            return Err(format!(
                "colisão de norma_id `{stem}` entre `{anterior}` e `{rel}`"
            ));
        }
        paths.push(canon);
    }

    let mut writer = saida.map(abrir_saida).transpose()?;
    let mut resumo = ResumoContagens {
        nota_metodo: "Contagem extraída pelo parser heurístico de estrutura (scripts/formal/src/estrutura.rs); não constitui prova formal.",
        ..Default::default()
    };

    for lote in paths.chunks(TAMANHO_LOTE) {
        let extraidos: Vec<NormaExtraida> = lote
            .par_iter()
            .map(|p| extrair_norma(&raiz_canon, p))
            .collect::<Result<Vec<_>, _>>()?;
        for item in &extraidos {
            let mut ids_norma: HashSet<&str> = HashSet::with_capacity(item.dispositivos.len());
            for d in &item.dispositivos {
                if !ids_norma.insert(d.id.as_str()) {
                    return Err(format!("colisão de id de dispositivo `{}`", d.id));
                }
            }
            registrar_no_resumo(&mut resumo, item);
            if let Some(w) = writer.as_mut() {
                for d in &item.dispositivos {
                    let reg = RegistroDispositivo {
                        id: &d.id,
                        norma_id: &item.norma_id,
                        norma_caminho: &item.norma_caminho,
                        esfera: &item.esfera,
                        caminho: &d.caminho,
                        tipo: d.tipo,
                        segmento: d.segmento,
                        rotulo_segmento: d.rotulo_segmento,
                        ordem: d.ordem,
                        linha: d.linha,
                        revogado: d.revogado,
                        vetado: d.vetado,
                    };
                    serde_json::to_writer(&mut *w, &reg)
                        .map_err(|e| format!("erro ao serializar registro: {e}"))?;
                    w.write_all(b"\n")
                        .map_err(|e| format!("erro ao gravar JSONL: {e}"))?;
                }
            }
        }
    }

    if let Some(mut w) = writer {
        w.flush()
            .map_err(|e| format!("erro ao finalizar gravação JSONL: {e}"))?;
    }

    if let Some(p) = resumo_path {
        if let Some(pai) = p.parent() {
            if !pai.as_os_str().is_empty() {
                std::fs::create_dir_all(pai)
                    .map_err(|e| format!("erro ao criar diretório {}: {e}", pai.display()))?;
            }
        }
        let json = serde_json::to_string_pretty(&resumo)
            .map_err(|e| format!("erro ao serializar resumo: {e}"))?;
        std::fs::write(p, format!("{json}\n"))
            .map_err(|e| format!("erro ao gravar {}: {e}", p.display()))?;
    }

    Ok(resumo)
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let cli = match interpretar(&args) {
        Ok(c) => c,
        Err((code, msg)) => {
            eprintln!("{msg}");
            std::process::exit(code);
        }
    };
    let (raiz, dirs, saida, resumo_path) = match cli {
        Cli::Ajuda => {
            println!("{}", uso());
            return;
        }
        Cli::Executar {
            raiz,
            dirs,
            saida,
            resumo,
        } => (raiz, dirs, saida, resumo),
    };
    match executar(&raiz, &dirs, saida.as_deref(), resumo_path.as_deref()) {
        Ok(resumo) => match serde_json::to_string_pretty(&resumo) {
            Ok(json) => println!("{json}"),
            Err(e) => {
                eprintln!("erro ao serializar resumo: {e}");
                std::process::exit(1);
            }
        },
        Err(e) => {
            eprintln!("{e}");
            std::process::exit(1);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::time::{SystemTime, UNIX_EPOCH};

    fn dir_temp(nome: &str) -> PathBuf {
        let ns = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_or(0, |d| d.as_nanos());
        let p = std::env::temp_dir().join(format!("leis-dispositivos-{nome}-{ns}"));
        std::fs::create_dir_all(&p).unwrap();
        p
    }

    #[test]
    fn ids_estaveis_tipos_e_segmentos() {
        let base = dir_temp("ids");
        let fed = base.join("federal");
        let est = base.join("estaduais/MG");
        let mun = base.join("municipais/3550308");
        std::fs::create_dir_all(&fed).unwrap();
        std::fs::create_dir_all(&est).unwrap();
        std::fs::create_dir_all(&mun).unwrap();

        std::fs::write(
            fed.join("br-federal-lei-2026-01-01-1.md"),
            concat!(
                "---\ntitulo: \"Lei 1\"\n---\n",
                "Art. 1º Caput.\n",
                "§ 1º Parágrafo.\n",
                "I - inciso;\n",
                "a) alínea;\n",
                "1) item.\n",
                "ANEXO ÚNICO\n",
                "Art. 1º Anexo.\n",
            ),
        )
        .unwrap();

        std::fs::write(
            est.join("br-mg-lei-2026-01-02-2.md"),
            concat!(
                "~~Art. 1º Antigo.~~\n",
                "Art. 1º Vigente.\n",
                "Art. 2º (VETADO)\n",
            ),
        )
        .unwrap();

        std::fs::write(
            mun.join("br-municipal-3550308-lei-2026-01-03-3.md"),
            "Ementa sem artigos.\n",
        )
        .unwrap();

        std::fs::write(fed.join("README.md"), "# Ignorar\nArt. 99. Ignorado.\n").unwrap();

        let saida_a = base.join("a.jsonl");
        let saida_b = base.join("b.jsonl");
        let dirs: Vec<PathBuf> = ESFERAS_PADRAO.iter().map(PathBuf::from).collect();
        let resumo_a = executar(&base, &dirs, Some(&saida_a), None).unwrap();
        let resumo_b = executar(&base, &dirs, Some(&saida_b), None).unwrap();

        let txt_a = std::fs::read_to_string(&saida_a).unwrap();
        let txt_b = std::fs::read_to_string(&saida_b).unwrap();
        assert_eq!(txt_a, txt_b, "saída deve ser determinística");

        assert_eq!(resumo_a.normas_total, 3);
        assert_eq!(resumo_a.normas_com_estrutura, 2);
        assert_eq!(resumo_a.normas_sem_estrutura, 1);
        assert_eq!(resumo_a.dispositivos_total, 9);
        assert_eq!(resumo_a.dispositivos_unicos_por_segmento, 8);
        assert_eq!(resumo_a.dispositivos_revogados, 1);
        assert_eq!(resumo_a.dispositivos_vetados, 1);
        assert_eq!(resumo_a.dispositivos_em_segmentos_auxiliares, 1);
        assert_eq!(resumo_a.dispositivos_por_esfera.get("federal"), Some(&6));
        assert_eq!(resumo_a.dispositivos_por_esfera.get("estaduais"), Some(&3));
        assert_eq!(resumo_a.dispositivos_por_tipo.get("artigo"), Some(&5));
        assert_eq!(resumo_a.dispositivos_por_tipo.get("paragrafo"), Some(&1));
        assert_eq!(resumo_a.dispositivos_por_tipo.get("inciso"), Some(&1));
        assert_eq!(resumo_a.dispositivos_por_tipo.get("alinea"), Some(&1));
        assert_eq!(resumo_a.dispositivos_por_tipo.get("item"), Some(&1));
        assert_eq!(resumo_b.dispositivos_total, 9);

        let linhas: Vec<serde_json::Value> = txt_a
            .lines()
            .map(|l| serde_json::from_str(l).unwrap())
            .collect();
        let ids: Vec<&str> = linhas.iter().map(|v| v["id"].as_str().unwrap()).collect();
        assert_eq!(
            ids,
            vec![
                "br-mg-lei-2026-01-02-2#art:1",
                "br-mg-lei-2026-01-02-2#art:1@2",
                "br-mg-lei-2026-01-02-2#art:2",
                "br-federal-lei-2026-01-01-1#art:1",
                "br-federal-lei-2026-01-01-1#art:1/par:1",
                "br-federal-lei-2026-01-01-1#art:1/par:1/inc:1",
                "br-federal-lei-2026-01-01-1#art:1/par:1/inc:1/ali:a",
                "br-federal-lei-2026-01-01-1#art:1/par:1/inc:1/ali:a/item:1",
                "br-federal-lei-2026-01-01-1#seg:1/art:1",
            ]
        );
        assert_eq!(linhas[3]["linha"], 4);
        assert_eq!(linhas[8]["rotulo_segmento"], "anexo");

        std::fs::remove_dir_all(&base).unwrap();
    }

    #[test]
    fn falha_em_colisao_de_norma_id() {
        let base = dir_temp("colisao");
        let fed = base.join("federal");
        let est = base.join("estaduais/MG");
        std::fs::create_dir_all(&fed).unwrap();
        std::fs::create_dir_all(&est).unwrap();
        std::fs::write(fed.join("x.md"), "Art. 1º Federal.\n").unwrap();
        std::fs::write(est.join("x.md"), "Art. 1º Estadual.\n").unwrap();

        let dirs = vec![PathBuf::from("federal"), PathBuf::from("estaduais")];
        let err = executar(&base, &dirs, None, None).unwrap_err();
        assert!(
            err.contains("colisão de norma_id `x`"),
            "erro inesperado: {err}"
        );
        std::fs::remove_dir_all(&base).unwrap();
    }

    #[test]
    fn deduplica_diretorios_repetidos_e_normaliza_caminho_absoluto() {
        let base = dir_temp("dedup");
        let fora = dir_temp("fora");
        let fed = base.join("federal");
        std::fs::create_dir_all(&fed).unwrap();
        std::fs::write(
            fed.join("br-federal-lei-2026-01-01-9.md"),
            "Art. 1º Único.\n",
        )
        .unwrap();
        std::fs::write(
            fora.join("br-federal-lei-2026-01-01-8.md"),
            "Art. 1º Fora.\n",
        )
        .unwrap();

        let saida = base.join("out.jsonl");
        let dirs = vec![PathBuf::from("federal"), fed, PathBuf::from("federal")];
        let resumo = executar(&base, &dirs, Some(&saida), None).unwrap();
        assert_eq!(resumo.normas_total, 1);
        assert_eq!(resumo.dispositivos_total, 1);
        let linha: serde_json::Value =
            serde_json::from_str(std::fs::read_to_string(&saida).unwrap().trim()).unwrap();
        assert_eq!(
            linha["norma_caminho"],
            "federal/br-federal-lei-2026-01-01-9.md"
        );

        let err_fora = executar(&base, std::slice::from_ref(&fora), None, None).unwrap_err();
        assert!(
            err_fora.contains("está fora da raiz"),
            "erro inesperado: {err_fora}"
        );

        std::fs::remove_dir_all(&base).unwrap();
        std::fs::remove_dir_all(&fora).unwrap();
    }
}
