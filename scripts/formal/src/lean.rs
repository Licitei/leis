//! Exporta dados da extração e provas avaliadas pelo kernel Lean.

use crate::estrutura::{self, Dispositivo, RotuloSegmento};
use crate::remissoes::Escopo;
use crate::{
    chave_remissao, processar_norma, remissao_interna, EstadoDispositivo, Interna, QuebraInterna,
};
use serde_json::json;
use std::collections::{BTreeMap, HashSet};
use std::fmt::Write as _;
use std::fs::{self, File};
use std::io::{self, BufWriter, Write};
use std::path::{Path, PathBuf};

const REMISSOES_POR_BLOCO: usize = 32;

fn literal(texto: &str) -> String {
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

/// Separa o artigo das designações subordinadas, preservando números e sufixos.
fn caminho(texto: &str) -> io::Result<(&str, String)> {
    let mut partes = texto.split('/');
    let artigo = partes.next().unwrap_or_default();
    let partes = partes
        .map(|parte| {
            let Some((tipo @ ("par" | "inc" | "ali" | "item"), rotulo)) = parte.split_once(':') else {
                return Err(io::Error::new(io::ErrorKind::InvalidData, format!("designação inválida: {parte}")));
            };
            Ok(format!(".{tipo} {}", literal(rotulo)))
        })
        .collect::<io::Result<Vec<_>>>()?;
    Ok((artigo, format!("[{}]", partes.join(", "))))
}

fn dispositivo_id(segmento: usize, texto: &str) -> io::Result<String> {
    let (artigo, partes) = caminho(texto)?;
    Ok(format!("⟨{segmento}, {}, {partes}⟩", literal(artigo)))
}

impl EstadoDispositivo {
    fn construtor_lean(self) -> &'static str {
        match self {
            Self::Vivo | Self::Inconstitucional => ".vivo",
            Self::Revogado => ".revogado",
            Self::Vetado => ".vetado",
        }
    }
}

fn nome_modulo(indice: usize, path: &Path) -> String {
    let nome = path.file_stem().unwrap_or_default().to_string_lossy();
    let sufixo: String = nome
        .chars()
        .take(120)
        .map(|c| if c.is_ascii_alphanumeric() { c } else { '_' })
        .collect();
    format!("Norma{indice:03}_{sufixo}")
}

fn exportar_norma(arq: &Path, nome: &str, dir: &Path, catalogo: &mut impl Write) -> io::Result<()> {
    let texto = fs::read_to_string(arq)?;
    let extraida = estrutura::parse(&texto);
    let mut grupos = vec![BTreeMap::<&str, Vec<&Dispositivo>>::new(); extraida.caminhos.len()];
    for d in &extraida.dispositivos {
        let artigo = d.caminho.split('/').next().unwrap_or_default();
        grupos[d.seg].entry(artigo).or_default().push(d);
    }

    let mut fonte = BufWriter::new(File::create(dir.join(format!("{nome}.lean")))?);
    writeln!(
        fonte,
        "import Formal.Basico\nimport Formal.Auditoria\n\nnamespace Formal.Normas.{nome}\n"
    )?;
    writeln!(
        fonte,
        "set_option maxRecDepth 4096\nset_option maxHeartbeats 2000000\n"
    )?;
    // Os dados só são reduzidos em provas. Não é necessário gerar código executável.
    writeln!(
        fonte,
        "private noncomputable def segmentos : Array Segmento := #["
    )?;
    for (i, artigos) in grupos.iter().enumerate() {
        let rotulo = match artigos.values().next().and_then(|ds| ds[0].rotulo_segmento) {
            Some(RotuloSegmento::Corpo) => "some .corpo",
            Some(RotuloSegmento::Adct) => "some .adct",
            Some(RotuloSegmento::Anexo | RotuloSegmento::Regulamento) => "some .anexo",
            None if i == 0 => "some .corpo",
            None => "none",
        };
        writeln!(fonte, "  ⟨{rotulo}, [")?;
        for (artigo, dispositivos) in artigos {
            writeln!(fonte, "    ⟨{}, [", literal(artigo))?;
            for d in dispositivos {
                let (_, partes) = caminho(&d.caminho)?;
                let estado = EstadoDispositivo::from(*d).construtor_lean();
                writeln!(fonte, "      ⟨{partes}, {estado}, {}⟩,", d.linha)?;
            }
            writeln!(fonte, "    ]⟩,")?;
        }
        writeln!(fonte, "  ]⟩,")?;
    }
    writeln!(fonte, "]\n")?;

    let qtd_dispositivos = extraida.dispositivos.len();
    let info = processar_norma(arq, extraida)
        .ok_or_else(|| io::Error::new(io::ErrorKind::InvalidInput, "arquivo sem nome de norma"))?;
    writeln!(fonte, "noncomputable def norma : Norma := {{")?;
    writeln!(
        fonte,
        "  id := {}\n  arquivo := {}",
        literal(&info.id),
        literal(&info.path)
    )?;
    writeln!(fonte, "  segmentos := segmentos\n  remissoes := [")?;

    let mut teoremas = String::new();
    let mut chaves = HashSet::new();
    let mut estatisticas = BTreeMap::new();
    let mut omitidas = BTreeMap::new();
    let mut indice = 0;
    for r in &info.rems {
        if !matches!(r.escopo, Escopo::Proprio | Escopo::Relativo | Escopo::Anexo)
            || !chaves.insert(chave_remissao(r))
        {
            continue;
        }
        let (segmento, quebra, confianca) = match remissao_interna(&info, r) {
            Interna::Resolvida { segmento } => (segmento, None, None),
            Interna::Quebrada {
                segmento, quebra, confianca
            } => (segmento, Some(quebra), Some(confianca)),
            Interna::Sombra => {
                *omitidas.entry("sombra").or_insert(0) += 1;
                continue;
            }
            Interna::QualificadorIncompativel => {
                *omitidas.entry("qualificador_incompativel").or_insert(0) += 1;
                continue;
            }
        };
        let origem = match &r.origem {
            Some(o) => format!("some {}", dispositivo_id(info.segmento_de(r.linha), o)?),
            None => "none".to_string(),
        };
        let alvo = dispositivo_id(segmento, &r.alvo)?;
        let bloco = indice / REMISSOES_POR_BLOCO;
        let item = indice % REMISSOES_POR_BLOCO;
        if item == 0 {
            writeln!(fonte, "    [")?;
        }
        writeln!(
            fonte,
            "      ⟨{}, {origem}, {alvo}, {}⟩,",
            r.linha,
            literal(&r.trecho)
        )?;
        if item + 1 == REMISSOES_POR_BLOCO {
            writeln!(fonte, "    ],")?;
        }

        let mut encontrado = None;
        let mut prefixo = None;
        let teorema = format!("remissao_l{}_{indice}", r.linha);
        let tipo = if let Some(quebra) = quebra {
            let tipo = quebra.tipo();
            let construtor = match quebra {
                QuebraInterna::Ausente {
                    prefixo: q,
                    deslocada,
                    ..
                } => {
                    prefixo = Some(q);
                    encontrado = deslocada;
                    match &encontrado {
                        Some(outro) => format!("(.deslocada {})", dispositivo_id(segmento, outro)?),
                        None => ".inexistente".to_string(),
                    }
                }
                QuebraInterna::Revogada => ".revogada".to_string(),
                QuebraInterna::Vetada => ".vetada".to_string(),
            };
            writeln!(teoremas, "theorem {teorema} : remissao_quebrada norma ⟨{bloco}, {item}⟩ {construtor} := by decide +kernel").unwrap();
            tipo
        } else {
            writeln!(
                teoremas,
                "theorem {teorema} : remissao_resolve norma ⟨{bloco}, {item}⟩ := by decide +kernel"
            )
            .unwrap();
            "resolvida"
        };
        *estatisticas.entry(tipo).or_insert(0) += 1;
        let registro = json!({
            "path": info.path, "linha": r.linha, "trecho": r.trecho, "origem": r.origem,
            "alvo": r.alvo, "segmento": segmento, "tipo": tipo, "quebra": prefixo,
            "encontrado_em": encontrado, "confianca": confianca, "bloco": bloco, "item": item, "teorema": format!("Formal.Normas.{nome}.{teorema}"),
        });
        writeln!(catalogo, "{registro}")?;
        indice += 1;
    }
    if indice % REMISSOES_POR_BLOCO != 0 {
        writeln!(fonte, "    ],")?;
    }
    writeln!(
        fonte,
        "  ]\n}}\n\n{teoremas}#auditar_axiomas\n\nend Formal.Normas.{nome}"
    )?;
    fonte.flush()?;
    println!(
        "{}",
        json!({
            "path": info.path, "modulo": format!("Formal.Normas.{nome}"),
            "dispositivos": qtd_dispositivos, "segmentos": info.segmentos.len(),
            "remissoes": indice, "teoremas": estatisticas, "omitidas": omitidas,
        })
    );
    Ok(())
}

pub fn exportar(saida: &Path, normas: &[PathBuf]) -> io::Result<()> {
    let dir = saida.join("Formal/Normas");
    fs::create_dir_all(&dir)?;
    let mut raiz = String::new();
    let mut catalogo = BufWriter::new(File::create(saida.join("certificados.jsonl"))?);
    for (i, arq) in normas.iter().enumerate() {
        let nome = nome_modulo(i + 1, arq);
        exportar_norma(arq, &nome, &dir, &mut catalogo)
            .map_err(|e| io::Error::new(e.kind(), format!("{}: {e}", arq.display())))?;
        writeln!(raiz, "import Formal.Normas.{nome}").unwrap();
    }
    catalogo.flush()?;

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
        ("Formal.lean", &raiz),
    ] {
        fs::write(saida.join(arquivo), texto)?;
    }
    Ok(())
}
