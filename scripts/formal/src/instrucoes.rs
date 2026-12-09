use crate::estrutura::{chave, romano, sem_milhar};
use crate::nucleo;
use crate::remissoes::tipo_slug;
use crate::vigencia;
use regex::Regex;
use serde::{Deserialize, Serialize};
use std::sync::LazyLock;

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum OperacaoInstrucao {
    NovaRedacao,
    Acrescimo,
    Revogacao,
    RenumeracaoImplicita,
    SubstituicaoTrecho,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct NormaAlvo {
    pub tipo: String,
    pub numero: String,
    pub ano: Option<u32>,
    pub data: Option<String>,
    pub norma_id: Option<String>,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct DispositivoInstrucao {
    pub caminho: String,
    pub texto: String,
    pub linha: usize,
    pub reticencias: bool,
    pub reticencias_apos: bool,
    pub vetado: bool,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub struct Instrucao {
    pub ordem: usize,
    pub artigo_pl: Option<String>,
    pub operacao: OperacaoInstrucao,
    pub alvo: NormaAlvo,
    pub comando: String,
    pub dispositivos: Vec<DispositivoInstrucao>,
    pub linha: usize,
}

fn ruido_pdf(t: &str) -> bool {
    let x = t.trim();
    x.is_empty()
        || x.contains("Apresentação:")
        || x.contains("Para verificar a assinatura, acesse")
        || x.starts_with("Assinado eletronicamente")
        || (x.starts_with("*CD") && x.ends_with('*'))
        || x.starts_with("SF/")
        || x.chars().all(|c| c.is_ascii_digit())
        || (x.starts_with("PL n.") && x.len() < 30)
}

static RE_LINK_MD: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"\[([^\]]+)\]\([^)]+\)").unwrap());

static RE_INICIO_ART: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r#"^["“”]?\s*(?:Art\.|Artigo)\s*(?:\d|\.)"#).unwrap());
static RE_INICIO_PAR: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r#"^["“”]?\s*(?:§\s*\d|Par[áa]grafo\s+[úÚ]nico)"#).unwrap());
static RE_PAR_REMISSIVO: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r#"^["“”]?\s*(?:§\s*\d+(?:º|°)?(?:[-–][A-Z])?|Par[áa]grafo\s+[úÚ]nico)\.?\s+(?:d[oa]\s+(?:art\.|artigo\b|Lei\b|Código\b|Decreto\b)|deste\s+artigo\b|desta\s+Lei\b)"#).unwrap()
});
static RE_INICIO_INC: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r#"^["“”]?\s*[IVXLC]{1,8}\s*[-–—]\s*"#).unwrap());
static RE_INICIO_ALI: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r#"^["“”]?\s*[a-z][).]\s+"#).unwrap());

fn inicio_estrutural(t: &str) -> bool {
    RE_INICIO_ART.is_match(t)
        || (RE_INICIO_PAR.is_match(t) && !RE_PAR_REMISSIVO.is_match(t))
        || RE_INICIO_INC.is_match(t)
        || RE_INICIO_ALI.is_match(t)
}

fn linha_so_reticencias(t: &str) -> bool {
    t.matches("....").count() > 0 && t.chars().all(|c| c == '.' || c.is_whitespace())
}

pub fn juntar_linhas(texto: &str) -> Vec<String> {
    let mut out = Vec::new();
    let mut atual = String::new();
    let texto = RE_LINK_MD.replace_all(texto, "$1");
    for bruta in texto.replace('\x0c', "\n").lines() {
        let t = bruta.trim();
        if ruido_pdf(t) {
            continue;
        }
        if linha_so_reticencias(t) {
            if !atual.trim().is_empty() {
                out.push(atual.trim().to_string());
            }
            out.push(t.to_string());
            atual.clear();
        } else if inicio_estrutural(t) {
            if !atual.trim().is_empty() {
                out.push(atual.trim().to_string());
            }
            atual = t.to_string();
        } else if atual.is_empty() {
            atual = t.to_string();
        } else {
            atual.push(' ');
            atual.push_str(t);
        }
    }
    if !atual.trim().is_empty() {
        out.push(atual.trim().to_string());
    }
    out
}

static RE_COMANDO: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(concat!(
        r"(?i)(?:^|\s)(?P<artigo>Art\.\s*\d+º)?.*?\b(?P<tipo>Lei\s+Complementar|Lei|Decreto-Lei|Decreto|Medida\s+Provis[óo]ria|Emenda\s+Constitucional)",
        r"\s+n[º°o.]?\s*(?P<num>[\d.]+)(?:\s*,\s*de\s+(?P<data>[^,]+?))?\s*,?\s+passa\s+a\s+vigorar\s+(?P<modo>[^:]*):"
    ))
    .unwrap()
});
static RE_ART_PL: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r#"(?i)^\s*Art\.\s*(\d+)(?:º|°)?"#).unwrap());
static RE_NOVO_BLOCO_ART: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r#"^["“”]\s*Art\.\s*(?:\d|\.)"#).unwrap());

fn novo_bloco_art(s: &str) -> bool {
    RE_NOVO_BLOCO_ART.is_match(s) || (RE_ART_BLOCO.is_match(s) && s.contains("...."))
}
static RE_ART_BLOCO: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(
        r#"^["“”]?\s*Art\.\s*(\d{1,3}(?:\.\d{3})+|\d+)(?:º|°)?(?:[-–]\s*([A-Z]{1,2}))?\.?\s*(.*)$"#,
    )
    .unwrap()
});
static RE_ART_SEM_NUMERO: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r#"^["“”]?\s*Art\.\s*\.\s*"#).unwrap());
static RE_PAR_BLOCO: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r#"^["“”]?\s*§\s*(\d+)(?:º|°)?(?:[-–]([A-Z]))?\.?\s*(.*)$"#).unwrap()
});
static RE_PARU_BLOCO: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r#"^["“”]?\s*Par[áa]grafo\s+[úÚ]nico\.?\s*(.*)$"#).unwrap());
static RE_INC_BLOCO: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r#"^["“”]?\s*([IVXLC]+)(?:[-–]([A-Z]))?\s*[-–—]\s*(.*)$"#).unwrap()
});
static RE_ALI_BLOCO: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r#"^["“”]?\s*([a-z])(?:[-–]([A-Z]))?[).]\s*(.*)$"#).unwrap());

#[derive(Default)]
struct CursorBloco {
    art: Option<String>,
    par: Option<String>,
    inc: Option<String>,
    sem_numero: usize,
}

impl CursorBloco {
    fn base(&self) -> Option<String> {
        let a = self.art.as_ref()?;
        Some(match &self.par {
            Some(p) => format!("art:{a}/par:{p}"),
            None => format!("art:{a}"),
        })
    }

    fn ler(&mut self, s: &str) -> Option<String> {
        if let Some(c) = RE_ART_BLOCO.captures(s) {
            let a = chave(sem_milhar(&c[1]), c.get(2).map(|m| m.as_str()));
            let sem_numero = self.sem_numero;
            *self = CursorBloco {
                art: Some(a.clone()),
                par: None,
                inc: None,
                sem_numero,
            };
            return Some(format!("art:{a}"));
        }
        if RE_ART_SEM_NUMERO.is_match(s) {
            self.sem_numero += 1;
            let a = format!("sem-numero-{}", self.sem_numero);
            self.art = Some(a.clone());
            self.par = None;
            self.inc = None;
            return Some(format!("art:{a}"));
        }
        self.art.as_ref()?;
        if let Some(c) = RE_PAR_BLOCO.captures(s) {
            self.par = Some(chave(
                c[1].parse::<u32>().unwrap_or(0),
                c.get(2).map(|m| m.as_str()),
            ));
            self.inc = None;
            return self.base();
        }
        if RE_PARU_BLOCO.is_match(s) {
            self.par = Some("unico".into());
            self.inc = None;
            return self.base();
        }
        if let Some((c, r)) = RE_INC_BLOCO
            .captures(s)
            .and_then(|c| romano(&c[1]).map(|r| (c, r)))
        {
            let k = chave(r, c.get(2).map(|m| m.as_str()));
            let cam = format!("{}/inc:{k}", self.base()?);
            self.inc = Some(k);
            return Some(cam);
        }
        if let Some(c) = RE_ALI_BLOCO.captures(s) {
            let al = chave(&c[1], c.get(2).map(|m| m.as_str())).to_lowercase();
            let base = self.base()?;
            return Some(match &self.inc {
                Some(k) => format!("{base}/inc:{k}/ali:{al}"),
                None => format!("{base}/ali:{al}"),
            });
        }
        None
    }
}

fn limpar_citado(s: &str) -> String {
    let mut t = s.trim().to_string();
    for suf in ["(NR)", "(AC)"] {
        if let Some(pos) = t.find(suf) {
            t.truncate(pos);
        }
    }
    t = t
        .trim_end()
        .trim_end_matches(['”', '"'])
        .trim_end()
        .to_string();
    t = t
        .trim_start()
        .trim_start_matches(['“', '"'])
        .trim_start()
        .to_string();
    t.split_whitespace().collect::<Vec<_>>().join(" ")
}

pub fn parse_bloco(linhas: &[String], linha_base: usize) -> Vec<DispositivoInstrucao> {
    let mut cur = CursorBloco::default();
    let mut out: Vec<DispositivoInstrucao> = Vec::new();
    for (j, bruta) in linhas.iter().enumerate() {
        let s = limpar_citado(bruta);
        if s.is_empty() {
            continue;
        }
        if linha_so_reticencias(&s) {
            if let Some(ult) = out.last_mut() {
                ult.reticencias_apos = true;
            }
            continue;
        }
        let reticencias = s.matches("....").count() > 0;
        let vetado = s.to_uppercase().contains("(VETADO)");
        if let Some(cam) = cur.ler(&s) {
            out.push(DispositivoInstrucao {
                caminho: cam,
                texto: s,
                linha: linha_base + j,
                reticencias,
                reticencias_apos: false,
                vetado,
            });
        } else if let Some(ult) = out.last_mut() {
            if !ult.texto.is_empty() {
                ult.texto.push(' ');
            }
            ult.texto.push_str(&s);
        }
    }
    out
}

fn alvo(c: &regex::Captures) -> NormaAlvo {
    let tipo = tipo_slug(&c["tipo"]);
    let numero = c["num"].replace('.', "");
    let data_txt = c.name("data").map(|m| m.as_str());
    let data_z = data_txt.and_then(vigencia::data_numerica).map(|(z, _)| z);
    let data = data_z.map(nucleo::iso);
    let ano = data
        .as_ref()
        .and_then(|d| d.get(..4).and_then(|x| x.parse().ok()))
        .or_else(|| {
            data_txt
                .and_then(|x| {
                    x.split(|c: char| !c.is_ascii_digit())
                        .find(|p| p.len() == 4)
                })
                .and_then(|x| x.parse().ok())
        });
    let norma_id = data
        .as_ref()
        .map(|d| format!("br-federal-{tipo}-{d}-{numero}"));
    NormaAlvo {
        tipo,
        numero,
        ano,
        data,
        norma_id,
    }
}

fn operacao_modo(modo: &str) -> OperacaoInstrucao {
    let m = modo.to_lowercase();
    if m.contains("acrescid")
        || m.contains("acrescentad")
        || m.contains("incluíd")
        || m.contains("incluid")
    {
        OperacaoInstrucao::Acrescimo
    } else {
        OperacaoInstrucao::NovaRedacao
    }
}

static RE_REVOGA_ALVO: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(concat!(
        r"(?i)(?P<tipo>Lei\s+Complementar|Lei|Decreto-Lei|Decreto|Medida\s+Provis[óo]ria|Emenda\s+Constitucional)",
        r"\s+n[º°o.]?\s*(?P<num>[\d.]+)(?:\s*,\s*de\s+(?P<data>[^,\.;]+))?"
    ))
    .unwrap()
});
static RE_ART_REV: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"(?i)\bart(?:igo)?\.?\s*(\d{1,3}(?:\.\d{3})+|\d+)(?:º|°)?(?:[-–]([A-Z]{1,2}))?")
        .unwrap()
});

static RE_NORMA_ID: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"^br-federal-(.+)-(\d{4})-(\d{2})-(\d{2})-(\d+(?:-\d+)?)$").unwrap()
});

pub fn alvo_casa_norma_id(norma_id: &str, alvo: &NormaAlvo) -> bool {
    let Some(c) = RE_NORMA_ID.captures(norma_id) else {
        return alvo.norma_id.as_deref() == Some(norma_id);
    };
    if c[1] != alvo.tipo || c[5].replace('.', "") != alvo.numero.replace('.', "") {
        return false;
    }
    if let Some(data) = &alvo.data {
        return data == &format!("{}-{}-{}", &c[2], &c[3], &c[4]);
    }
    alvo.ano.is_none_or(|a| a.to_string() == c[2])
}

static RE_DISPO_QUALIFICADO: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(concat!(
        r"(?i)\b(?P<mod>par[áa]grafo\s+[úu]nico|§\s*\d+(?:º|°)?(?:[-–][A-Z])?|inciso\s+[IVXLCDM]+|al[íi]nea\s+[a-z])",
        r"\s+do\s+(?:caput\s+do\s+)?art\.?\s*(?P<num>\d{1,3}(?:\.\d{3})+|\d+)(?:º|°)?(?:[-–](?P<suf>[A-Z]{1,2}))?"
    ))
    .unwrap()
});
static RE_VERBO_REVOGA: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"(?i)\b(?:ficam\s+revogados|fica\s+revogad[ao]|revogam-se|revoga-se)\b").unwrap()
});

fn caminho_revogado(prefixo: &str) -> Vec<String> {
    let mut out = Vec::new();
    for c in RE_DISPO_QUALIFICADO.captures_iter(prefixo) {
        let art = chave(sem_milhar(&c["num"]), c.name("suf").map(|m| m.as_str()));
        let m = c["mod"].to_lowercase();
        let mut cam = format!("art:{art}");
        if m.contains("único") || m.contains("unico") {
            cam.push_str("/par:unico");
        } else if m.trim_start().starts_with('§') {
            let n: String = m.chars().filter(|x| x.is_ascii_digit()).collect();
            if let Ok(n) = n.parse::<u32>() {
                cam.push_str(&format!("/par:{n}"));
            }
        } else if m.starts_with("inciso") {
            let rom: String = m
                .to_uppercase()
                .chars()
                .filter(|x| "IVXLCDM".contains(*x))
                .collect();
            if let Some(n) = romano(&rom) {
                cam.push_str(&format!("/inc:{n}"));
            }
        } else if m.starts_with("alínea") || m.starts_with("alinea") {
            if let Some(a) = m.chars().last().filter(|x| x.is_ascii_lowercase()) {
                cam.push_str(&format!("/ali:{a}"));
            }
        }
        out.push(cam);
    }
    if out.is_empty() {
        for r in RE_ART_REV.captures_iter(prefixo) {
            let num = chave(sem_milhar(&r[1]), r.get(2).map(|m| m.as_str()));
            out.push(format!("art:{num}"));
        }
    }
    out.sort();
    out.dedup();
    out
}

fn revogacoes_na_linha(ln: &str, linha: usize, ordem_base: usize) -> Vec<Instrucao> {
    let Some(verbo) = RE_VERBO_REVOGA.find(ln) else {
        return Vec::new();
    };
    let depois = &ln[verbo.end()..];
    let desloc = verbo.end();
    let mut out = Vec::new();
    for a in RE_REVOGA_ALVO.captures_iter(depois) {
        let alvo = alvo(&a);
        let ini = a.get(0).map(|m| m.start()).unwrap_or(0);
        let prefixo = &depois[..ini];
        let mut cams = caminho_revogado(prefixo);
        if cams.is_empty() {
            cams.push("integral".into());
        }
        let dispositivos = cams
            .into_iter()
            .map(|caminho| DispositivoInstrucao {
                caminho,
                texto: String::new(),
                linha,
                reticencias: false,
                reticencias_apos: false,
                vetado: false,
            })
            .collect::<Vec<_>>();
        if dispositivos.is_empty() {
            continue;
        }
        out.push(Instrucao {
            ordem: ordem_base + out.len() + 1,
            artigo_pl: RE_ART_PL.captures(ln).map(|x| x[1].to_string()),
            operacao: OperacaoInstrucao::Revogacao,
            alvo,
            comando: ln[desloc..].trim().to_string(),
            dispositivos,
            linha,
        });
    }
    out
}

pub fn extrair(texto: &str) -> Vec<Instrucao> {
    let linhas = juntar_linhas(texto);
    let mut out = Vec::new();
    let mut i = 0usize;
    while i < linhas.len() {
        let ln = &linhas[i];
        if ln.to_uppercase().starts_with("JUSTIFICAÇÃO") {
            break;
        }
        if let Some(c) = RE_COMANDO.captures(ln) {
            let alvo = alvo(&c);
            let modo = c.name("modo").map(|m| m.as_str()).unwrap_or("");
            let mut bloco = Vec::new();
            let mut j = i + 1;
            while j < linhas.len() {
                let b = linhas[j].clone();
                let fecha = b.contains("(NR)") || b.contains("(AC)") || b.trim_end().ends_with('”');
                bloco.push(b);
                j += 1;
                if fecha {
                    if j < linhas.len() && novo_bloco_art(&linhas[j]) {
                        continue;
                    }
                    break;
                }
            }
            let artigo_pl = c
                .name("artigo")
                .and_then(|m| RE_ART_PL.captures(m.as_str()))
                .or_else(|| RE_ART_PL.captures(ln))
                .map(|x| x[1].to_string());
            let operacao = operacao_modo(modo);
            let dispositivos = parse_bloco(&bloco, i + 2);
            let renumera = operacao == OperacaoInstrucao::NovaRedacao
                && dispositivos
                    .iter()
                    .any(|d| d.caminho.matches('/').count() == 0 && d.caminho.starts_with("art:"))
                && dispositivos.iter().any(|d| d.caminho.ends_with("/par:1"))
                && !dispositivos
                    .iter()
                    .any(|d| d.caminho.ends_with("/par:unico"));
            let artigo_renumera = dispositivos
                .iter()
                .find(|d| d.caminho.matches('/').count() == 0 && d.caminho.starts_with("art:"))
                .map(|d| d.caminho.clone());
            out.push(Instrucao {
                ordem: out.len() + 1,
                artigo_pl: artigo_pl.clone(),
                operacao: operacao.clone(),
                alvo: alvo.clone(),
                comando: ln.clone(),
                dispositivos,
                linha: i + 1,
            });
            if renumera {
                if let Some(art) = artigo_renumera {
                    out.push(Instrucao {
                        ordem: out.len() + 1,
                        artigo_pl,
                        operacao: OperacaoInstrucao::RenumeracaoImplicita,
                        alvo,
                        comando: ln.clone(),
                        dispositivos: vec![DispositivoInstrucao {
                            caminho: format!("{art}/par:unico"),
                            texto: "renumeração implícita para § 1º".into(),
                            linha: i + 1,
                            reticencias: false,
                            reticencias_apos: false,
                            vetado: false,
                        }],
                        linha: i + 1,
                    });
                }
            }
            i = j;
            continue;
        }
        let lower = ln.to_lowercase();
        if lower.contains("revog") && RE_ART_PL.is_match(ln) {
            out.extend(revogacoes_na_linha(ln, i + 1, out.len()));
        }
        i += 1;
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn pl_4315_acrescimo_art_102_a() {
        let t = "Art. 1º A Lei nº 14.133, de 1º de abril de 2021, passa a vigorar\nacrescida do art. 102-A:\n\"Art. 102-A. Nas contratações de obras:\nI – a transferência;\n§1º O valor da garantia.\n§ 2º Alternativamente.\n§4º O custo estimado vencedor.” (NR)\nArt. 2º Esta Lei entra em vigor na data de sua publicação.";
        let ins = extrair(t);
        assert_eq!(ins.len(), 1, "{ins:?}");
        let x = &ins[0];
        assert_eq!(x.operacao, OperacaoInstrucao::Acrescimo);
        assert_eq!(
            x.alvo.norma_id.as_deref(),
            Some("br-federal-lei-2021-04-01-14133")
        );
        let cams: Vec<_> = x.dispositivos.iter().map(|d| d.caminho.as_str()).collect();
        assert!(cams.contains(&"art:102-A"), "{cams:?}");
        assert!(cams.contains(&"art:102-A/inc:1"), "{cams:?}");
        assert!(cams.contains(&"art:102-A/par:1"), "{cams:?}");
        assert!(cams.contains(&"art:102-A/par:4"), "{cams:?}");
    }

    #[test]
    fn lei_15210_real_extrai_art_44_a() {
        let t = include_str!("../../../federal/br-federal-lei-2025-09-16-15210.md");
        let ins = extrair(t);
        assert!(!ins.is_empty(), "sem instruções");
        assert_eq!(
            ins[0].alvo.norma_id.as_deref(),
            Some("br-federal-lei-2021-04-01-14133"),
            "{:?}",
            ins[0].alvo
        );
        assert!(
            ins[0].dispositivos.iter().any(|d| d.caminho == "art:44-A"),
            "{:?}",
            ins
        );
    }

    #[test]
    fn comando_com_hierarquia_antes_da_lei() {
        let t = "Art. 1º A Subseção I da Seção IV do Capítulo II do Título II da [Lei nº 14.133, de 1º de abril de 2021](https://normas.leg.br/x) (Lei de Licitações), passa a vigorar acrescida do seguinte art. 44-A:\n\n“Art. 44-A. Texto.\n\n§ 5º (VETADO).”";
        let ins = extrair(t);
        assert_eq!(ins.len(), 1, "{ins:?}");
        assert_eq!(
            ins[0].alvo.norma_id.as_deref(),
            Some("br-federal-lei-2021-04-01-14133")
        );
        assert!(
            ins[0]
                .dispositivos
                .iter()
                .any(|d| d.caminho == "art:44-A/par:5"),
            "{:?}",
            ins[0].dispositivos
        );
    }

    #[test]
    fn reticencias_atualizam_contexto_sem_texto() {
        let b = vec![
            "“Art. 79. ........".into(),
            "§ 1º ..............".into(),
            "VII – texto novo.” (NR)".into(),
        ];
        let d = parse_bloco(&b, 1);
        assert_eq!(d.len(), 3);
        assert!(d[0].reticencias && d[1].reticencias && !d[2].reticencias);
        assert_eq!(d[2].caminho, "art:79/par:1/inc:7");
    }
    #[test]
    fn varios_blocos_nr_no_mesmo_artigo_sao_preservados() {
        let t15266 = include_str!("../../../federal/br-federal-lei-2025-11-21-15266.md");
        let ins = extrair(t15266);
        let arts: Vec<_> = ins[0]
            .dispositivos
            .iter()
            .filter(|d| d.caminho.matches('/').count() == 0)
            .map(|d| d.caminho.as_str())
            .collect();
        for esperado in ["art:79", "art:87", "art:174", "art:175"] {
            assert!(arts.contains(&esperado), "{esperado} ausente em {arts:?}");
        }

        let mp = include_str!("../../../federal/br-federal-medida-provisoria-2023-03-31-1167.md");
        let ins = extrair(mp);
        let caminhos: Vec<_> = ins
            .iter()
            .flat_map(|x| x.dispositivos.iter().map(|d| d.caminho.as_str()))
            .collect();
        assert!(caminhos.contains(&"art:191"), "{caminhos:?}");
        assert!(caminhos.contains(&"art:193"), "{caminhos:?}");
    }

    #[test]
    fn revogacoes_reconhecem_paragrafo_unico_e_lei_integral() {
        let mp = include_str!("../../../federal/br-federal-medida-provisoria-2023-03-31-1167.md");
        let ins = extrair(mp);
        let rev = ins
            .iter()
            .find(|x| x.operacao == OperacaoInstrucao::Revogacao);
        assert!(rev.is_some(), "{ins:?}");
        let rev = rev.unwrap();
        assert_eq!(rev.alvo.numero, "14133");
        assert_eq!(rev.alvo.ano, Some(2021));
        assert_eq!(
            rev.dispositivos[0].caminho, "art:191/par:unico",
            "{:?}",
            rev.dispositivos
        );

        let lei = include_str!("../../../federal/br-federal-lei-2026-06-26-15441.md");
        let ins = extrair(lei);
        assert!(
            ins.iter().any(|x| {
                x.operacao == OperacaoInstrucao::Revogacao
                    && x.alvo.numero == "11762"
                    && x.dispositivos.iter().any(|d| d.caminho == "integral")
            }),
            "{ins:?}"
        );
    }

    #[test]
    fn artigo_sem_aspa_de_abertura_com_reticencias_continua_o_bloco() {
        let t = "Art. 2º A Lei nº 10.406, de 10 de janeiro de 2002, passa a vigorar com a seguinte redação:\n“Art. 532. Estipulado o pagamento.\nParágrafo único. Texto.”\nArt. 533. ..................................................................................\nII - é anulável a troca.”\n“Art. 538. Considera-se doação.”\nArt. 3º Esta Lei entra em vigor na data de sua publicação.";
        let ins = extrair(t);
        let cams: Vec<_> = ins[0]
            .dispositivos
            .iter()
            .map(|d| d.caminho.as_str())
            .collect();
        assert!(cams.contains(&"art:532"), "{cams:?}");
        assert!(cams.contains(&"art:533"), "{cams:?}");
        assert!(cams.contains(&"art:533/inc:2"), "{cams:?}");
        assert!(cams.contains(&"art:538"), "{cams:?}");
    }

    #[test]
    fn paragrafo_minusculo_em_continuacao_nao_abre_dispositivo() {
        let t = "Art. 2º A Lei nº 10.406, de 10 de janeiro de 2002, passa a vigorar com a seguinte redação:\n“Art. 1.363. ...............................................................................\n§ 1° O fiduciante responde pelos encargos, observado o\nparágrafo único do art. 1.368-B.\n§ 2° Caso o credor não consolide a propriedade.”\nArt. 3º Esta Lei entra em vigor na data de sua publicação.";
        let ins = extrair(t);
        let cams: Vec<_> = ins[0]
            .dispositivos
            .iter()
            .map(|d| d.caminho.as_str())
            .collect();
        assert!(cams.contains(&"art:1363/par:1"), "{cams:?}");
        assert!(cams.contains(&"art:1363/par:2"), "{cams:?}");
        assert!(!cams.contains(&"art:1363/par:unico"), "{cams:?}");
    }

    #[test]
    fn paragrafo_numerado_em_remissao_continua_o_texto_anterior() {
        let t = "Art. 2º A Lei nº 10.406, de 10 de janeiro de 2002, passa a vigorar com a seguinte redação:\n“Art. 55. Aos associados de uma mesma categoria deverão ser assegurados\npelo estatuto direitos iguais.\nParágrafo único. Admite-se peso diverso, ressalvado o disposto no\n§ 1º do art. 59 deste Código.”\n“Art. 59. ..................................................................................:\n§ 1º Para as deliberações a que se referem os incisos I e II deste artigo, os votos terão o mesmo peso.”\nArt. 3º Esta Lei entra em vigor na data de sua publicação.";
        let ins = extrair(t);
        let d = &ins[0].dispositivos;
        assert!(!d.iter().any(|x| x.caminho == "art:55/par:1"), "{d:?}");
        let paru = d
            .iter()
            .find(|x| x.caminho == "art:55/par:unico")
            .unwrap_or_else(|| panic!("{d:?}"));
        assert!(paru.texto.contains("§ 1º do art. 59"), "{paru:?}");
        assert!(d.iter().any(|x| x.caminho == "art:59/par:1"), "{d:?}");
    }

    #[test]
    fn reticencias_sozinhas_nao_contaminam_o_dispositivo_anterior() {
        let t = "Art. 2º A Lei nº 10.406, de 10 de janeiro de 2002, passa a vigorar com a seguinte redação:\n“Art. 1.548. É nulo o casamento contraído:\nI-A - por quem ainda não atingiu a idade núbil;\n..........................................................................................\nIII - por pessoas mencionadas no inciso II do art. 3º deste Código.”\nArt. 3º Esta Lei entra em vigor na data de sua publicação.";
        let ins = extrair(t);
        let d = &ins[0].dispositivos;
        let inc = d
            .iter()
            .find(|x| x.caminho == "art:1548/inc:1-A")
            .unwrap_or_else(|| panic!("{d:?}"));
        assert!(!inc.reticencias, "{inc:?}");
        assert!(inc.reticencias_apos, "{inc:?}");
        assert!(d.iter().any(|x| x.caminho == "art:1548/inc:3"), "{d:?}");
    }

    #[test]
    fn sufixo_de_artigo_com_espaco_apos_o_traco_e_preservado() {
        let t = "Art. 2º A Lei nº 10.406, de 10 de janeiro de 2002, passa a vigorar com a seguinte redação:\n“Art. 771. Sob pena de perder o direito à indenização, o segurado.\nParágrafo único. Texto.”\n“Art. 771- B. A provocação dolosa de sinistro gera a perda do direito à indenização.”\nArt. 3º Esta Lei entra em vigor na data de sua publicação.";
        let ins = extrair(t);
        let cams: Vec<_> = ins[0]
            .dispositivos
            .iter()
            .map(|d| d.caminho.as_str())
            .collect();
        assert!(cams.contains(&"art:771"), "{cams:?}");
        assert!(cams.contains(&"art:771-B"), "{cams:?}");
        assert_eq!(cams.iter().filter(|x| **x == "art:771").count(), 1);
    }

    #[test]
    fn paragrafo_unico_com_maiuscula_no_art_394_e_estrutural() {
        let t = "Art. 2º A Lei nº 10.406, de 10 de janeiro de 2002, passa a vigorar com a seguinte redação:\n“Art. 394. Considera-se em mora o devedor que não efetuar o pagamento e o credor que não o receber no tempo, lugar e forma que a lei ou a convenção estabelecer.\nParágrafo Único. Nas obrigações negativas, o devedor incorre em mora desde o dia em que executou o ato em que devia se abster.”\nArt. 3º Esta Lei entra em vigor na data de sua publicação.";
        let ins = extrair(t);
        let cams: Vec<_> = ins[0]
            .dispositivos
            .iter()
            .map(|d| d.caminho.as_str())
            .collect();
        assert!(cams.contains(&"art:394/par:unico"), "{cams:?}");
    }

    #[test]
    fn artigos_sem_numero_no_e_notariado_viram_limites_sinteticos() {
        let t = "Art. 2º A Lei nº 10.406, de 10 de janeiro de 2002, passa a vigorar com a seguinte redação:\n“Art. 2.027. A partilha sucessória é anulável.\nParágrafo único. Texto.”\n“Art. . Salvo disposição legal em sentido contrário, a validade depende de assinatura qualificada.”\n“Art. . Este Capítulo estabelece normas gerais.\nParágrafo único. Texto notarial.”\nArt. 3º Esta Lei entra em vigor na data de sua publicação.";
        let ins = extrair(t);
        let cams: Vec<_> = ins[0]
            .dispositivos
            .iter()
            .map(|d| d.caminho.as_str())
            .collect();
        assert!(cams.contains(&"art:2027"), "{cams:?}");
        assert!(cams.contains(&"art:sem-numero-1"), "{cams:?}");
        assert!(cams.contains(&"art:sem-numero-2"), "{cams:?}");
        assert!(cams.contains(&"art:sem-numero-2/par:unico"), "{cams:?}");
        assert_eq!(
            cams.iter().filter(|x| **x == "art:2027/par:unico").count(),
            1,
            "{cams:?}"
        );
    }

    #[test]
    fn ruido_de_paginacao_do_senado_nao_contamina_o_bloco() {
        let t = "Art. 2º A Lei nº 10.406, de 10 de janeiro de 2002, passa a vigorar com a seguinte redação:\n“Art. 4º Texto antes\nSF/25318.37245-03\nda quebra.”\nArt. 3º Esta Lei entra em vigor na data de sua publicação.";
        let ins = extrair(t);
        assert_eq!(ins.len(), 1, "{ins:?}");
        assert_eq!(ins[0].dispositivos.len(), 1, "{ins:?}");
        assert!(
            !ins[0].dispositivos[0].texto.contains("SF/25318"),
            "{:?}",
            ins[0].dispositivos[0].texto
        );
    }

    #[test]
    fn nova_redacao_com_paragrafo_primeiro_emite_renumeracao_implicita() {
        let t = "Art. 1º A Lei nº 14.133, de 1º de abril de 2021, passa a vigorar com a seguinte redação:\n“Art. 10. Texto.\n\n§ 1º Novo texto.\n\n§ 2º Outro.” (NR)";
        let ins = extrair(t);
        assert!(
            ins.iter().any(|x| {
                x.operacao == OperacaoInstrucao::RenumeracaoImplicita
                    && x.dispositivos[0].caminho == "art:10/par:unico"
            }),
            "{ins:?}"
        );
    }
}
