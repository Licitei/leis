//! Leitura de valores por extenso (`extenso-divergente`).
//! Regras e limites da leitura: doc do crate em `main.rs`, seção "Extenso".

use crate::estrutura::Norma;
use regex::Regex;
use std::collections::HashSet;
use std::sync::LazyLock;

static RE_REAIS: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(
        r"R\$\s*([\d.]+(?:[ \u{a0}\u{202f}]\d{3}\b)*)(?:,(\d+))?\s*\(([^()]{3,250})\)",
    )
});
static RE_PCT: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(
        r"\b(\d{1,3})(?:,(\d+))?\s*%\s*\(([^()]{3,120})\)(?P<unidade>(?i:\s+por\s+cento\b))?",
    )
});
static RE_VIRGULA_ESPACADA: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"\b(\d{1,3}),\s+$"));
static RE_PERCENTUAL_ANTERIOR: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"(?i)\d\s*%\s*(?:e|a|até|[-–—]|,)\s*$"));
static RE_MEIA_FRACAO: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"(?i)(?:\b(\d{1,3})\s+(?:e\s+)?)?\b1\s*/\s*$"));
static RE_QUANTIDADE: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(concat!(
        r"(?i)\b([0-9]{1,3}(?:\.[0-9]{3})+|[0-9]+)\s*\(([\p{L}\s]{2,70})\)\s+",
        r"(?:dias?|mês|meses|anos?|horas?|minutos?|segundos?|membros?|vagas?|",
        r"servidores?|cargos?|pessoas?|parcelas?|vez(?:es)?)\b"
    ))
});

fn palavra(w: &str) -> Option<i64> {
    Some(match w {
        "zero" => 0,
        "um" | "uma" | "hum" => 1,
        "dois" | "duas" => 2,
        "três" | "tres" => 3,
        "quatro" => 4,
        "cinco" => 5,
        "seis" => 6,
        "sete" => 7,
        "oito" => 8,
        "nove" => 9,
        "dez" => 10,
        "onze" => 11,
        "doze" => 12,
        "treze" => 13,
        "quatorze" | "catorze" => 14,
        "quinze" => 15,
        "dezesseis" | "dezasseis" => 16,
        "dezessete" | "dezassete" => 17,
        "dezoito" => 18,
        "dezenove" | "dezanove" => 19,
        "vinte" => 20,
        "trinta" => 30,
        "quarenta" => 40,
        "cinquenta" | "cinqüenta" => 50,
        "sessenta" => 60,
        "setenta" => 70,
        "oitenta" => 80,
        "noventa" => 90,
        "cem" | "cento" => 100,
        "duzentos" | "duzentas" => 200,
        "trezentos" | "trezentas" => 300,
        "quatrocentos" | "quatrocentas" => 400,
        "quinhentos" | "quinhentas" => 500,
        "seiscentos" | "seiscentas" => 600,
        "setecentos" | "setecentas" => 700,
        "oitocentos" | "oitocentas" => 800,
        "novecentos" | "novecentas" => 900,
        _ => return None,
    })
}

fn escala_de(t: &str) -> Option<i64> {
    Some(match t {
        "mil" => 1_000,
        "milhão" | "milhao" | "milhões" | "milhoes" => 1_000_000,
        "bilhão" | "bilhao" | "bilhões" | "bilhoes" => 1_000_000_000,
        "trilhão" | "trilhao" | "trilhões" | "trilhoes" => 1_000_000_000_000,
        _ => return None,
    })
}

fn tem_escala(toks: &[&str]) -> bool {
    toks.iter().any(|w| escala_de(w).is_some())
}

fn numero(tokens: &[&str]) -> Option<i64> {
    let (mut total, mut atual, mut viu) = (0i64, 0i64, false);
    let mut ultima = i64::MAX;
    let mut ultima_escala = i64::MAX;
    let mut viu_zero = false;
    let mut tokens = tokens.iter().copied().peekable();
    while let Some(t) = tokens.next() {
        if matches!(t, "e" | "de" | ",") {
            continue;
        }
        if let Some(mut escala) = escala_de(t) {
            if t == "mil" && matches!(tokens.peek().copied(), Some("milhões" | "milhoes")) {
                tokens.next();
                escala = 1_000_000_000;
            } else if atual == 0 && t != "mil" {
                return None;
            }
            if viu_zero {
                return None;
            }
            if escala >= ultima_escala {
                return None;
            }
            let parcela = atual.max(1).checked_mul(escala)?;
            total = total.checked_add(parcela)?;
            atual = 0;
            ultima = i64::MAX;
            ultima_escala = escala;
            viu = true;
            continue;
        }
        let v = palavra(t)?;
        if v == 0 {
            if viu {
                return None;
            }
            viu_zero = true;
        } else if viu_zero || (10..20).contains(&ultima) {
            return None;
        }
        let ordem = |x: i64| {
            if x >= 100 {
                3
            } else if x >= 10 {
                2
            } else {
                1
            }
        };
        if ultima != i64::MAX && ordem(v) >= ordem(ultima) {
            return None;
        }
        atual = atual.checked_add(v)?;
        ultima = v;
        viu = true;
    }
    viu.then(|| total.checked_add(atual)).flatten()
}

fn tokens(s: &str) -> Vec<String> {
    s.to_lowercase()
        .replace([',', ';', '.'], " , ")
        .split_whitespace()
        .map(String::from)
        .collect()
}

pub fn ler_cardinal(s: &str) -> Option<i64> {
    let ts = tokens(s);
    let palavras = ts.iter().map(String::as_str).collect::<Vec<_>>();
    numero(&palavras)
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Decimal {
    unidades: i64,
    escala: u32,
}

impl Decimal {
    fn novo(inteiro: i64, mut fracao: i64, mut escala: u32) -> Option<Self> {
        while escala > 0 && fracao % 10 == 0 {
            fracao /= 10;
            escala -= 1;
        }
        let unidades = if inteiro == 0 {
            fracao
        } else {
            inteiro
                .checked_mul(10i64.checked_pow(escala)?)?
                .checked_add(fracao)?
        };
        Some(Self { unidades, escala })
    }

    fn ler(inteiro: i64, fracao: &str) -> Option<Self> {
        let fracao = fracao.trim_end_matches('0');
        Self::novo(
            inteiro,
            if fracao.is_empty() {
                0
            } else {
                fracao.parse().ok()?
            },
            u32::try_from(fracao.len()).ok()?,
        )
    }

    #[cfg(test)]
    fn em_centesimos(self) -> Option<i64> {
        self.unidades
            .checked_mul(10i64.checked_pow(2u32.checked_sub(self.escala)?)?)
    }

    pub fn formatar(self, unidade: Unidade) -> String {
        let digitos = self.unidades.to_string();
        if unidade == Unidade::Quantidade && self.escala == 0 {
            return digitos;
        }
        let escala = self.escala as usize;
        let preenchido = format!("{digitos:0>largura$}", largura = escala + 1);
        let (inteiro, fracao) = preenchido.split_at(preenchido.len() - escala);
        let fracao = format!("{fracao:0<2}");
        if unidade == Unidade::Reais {
            let inteiro = inteiro.parse::<i64>().unwrap_or(0);
            let agrupado = crate::nucleo::formatar_reais(inteiro * 100);
            format!("{},{fracao}", agrupado.trim_end_matches(",00"))
        } else {
            format!("{inteiro},{fracao}%")
        }
    }
}

fn fracao_extenso(t: &[&str]) -> Option<(i64, u32)> {
    let (t, escala_extra) = match t {
        [t @ .., "de", "milésimo" | "milésimos" | "milesimo" | "milesimos"] => (t, 3),
        _ => (t, 0),
    };
    let (ordem, n) = t.split_last()?;
    let escala = match *ordem {
        "décimo" | "décimos" | "decimo" | "decimos" => 1,
        "centésimo" | "centésimos" | "centesimo" | "centesimos" => 2,
        "milésimo" | "milésimos" | "milesimo" | "milesimos" => 3,
        _ => return None,
    };
    Some((numero(n)?, escala + escala_extra))
}

fn reais_extenso(s: &str) -> Option<(Decimal, Option<Decimal>, bool)> {
    let t = tokens(s);
    let t: Vec<&str> = t.iter().map(String::as_str).collect();
    let t = aparar_pontuacao(&t);
    let pos_real = t.iter().position(|w| *w == "reais" || *w == "real");
    let pos_cent = t.iter().position(|w| *w == "centavos" || *w == "centavo");
    let (r, c, escala, alternativa) = match (pos_real, pos_cent) {
        (Some(pr), Some(pc)) if pc > pr && matches!(&t[pc + 1..], [] | ["de", "real"]) => {
            let r = numero(&t[..pr])?;
            let c = numero(&t[pr + 1..pc])?;
            if c >= 100 {
                return None;
            }
            (r, c, 2, None)
        }
        (Some(pr), None) if pr + 1 == t.len() => {
            if let Some((fracao, escala)) = t[..pr].strip_suffix(&["de"]).and_then(fracao_extenso) {
                (0, fracao, escala, None)
            } else {
                (numero(&t[..pr])?, 0, 0, None)
            }
        }
        (_, Some(pc)) if matches!(&t[pc + 1..], [] | ["de", "real"]) => {
            let antes = &t[..pc];
            let corte = (0..antes.len())
                .rev()
                .filter(|&k| antes[k] == "e")
                .find_map(|k| {
                    let esquerda = &antes[..k];
                    let (r, c) = (numero(esquerda)?, numero(&antes[k + 1..])?);
                    (tem_escala(esquerda) && r > 0 && c < 100).then_some((r, c))
                });
            let centavos = numero(antes).and_then(|c| Decimal::novo(0, c, 2));
            match corte {
                Some((r, c)) => (r, c, 2, centavos),
                None => return Some((centavos?, None, false)),
            }
        }
        _ => return None,
    };
    r.checked_mul(100)?;
    Some((
        Decimal::novo(r, c, escala)?,
        alternativa,
        pos_real.is_none() && r > 0,
    ))
}

fn aparar_pontuacao<'a, 's>(t: &'a [&'s str]) -> &'a [&'s str] {
    let fim = t.iter().rposition(|w| *w != ",").map_or(0, |i| i + 1);
    &t[..fim]
}

fn casas_decimais(dec: &[&str]) -> Option<(i64, u32)> {
    let mut i = 0;
    let mut zeros = 0;
    while i < dec.len() {
        match dec[i] {
            "e" | "," => i += 1,
            "zero" => {
                zeros += 1;
                i += 1;
            }
            _ => break,
        }
    }
    if i >= dec.len() {
        return (zeros > 0).then_some((0, zeros));
    }
    let digitos_isolados =
        dec[i..]
            .iter()
            .filter(|&&w| w != ",")
            .try_fold((0i64, zeros), |(valor, casas), w| {
                let digito = palavra(w).filter(|&d| d < 10)?;
                Some((valor.checked_mul(10)?.checked_add(digito)?, casas + 1))
            });
    if digitos_isolados.is_some() {
        return digitos_isolados;
    }
    let d = numero(&dec[i..])?;
    Some((d, zeros + d.checked_ilog10().map_or(1, |n| n + 1)))
}

/// Onde fica o "por cento" de um percentual por extenso.
#[derive(Clone, Copy, PartialEq, Eq)]
enum PorCento {
    /// Precisa aparecer no próprio trecho.
    NoTrecho,
    /// Já foi lido fora do trecho; o trecho inteiro é o número.
    Fora,
}

fn pct_extenso(s: &str, por_cento: PorCento) -> Option<Decimal> {
    let t = tokens(s);
    let t: Vec<&str> = t.iter().map(String::as_str).collect();
    let t = aparar_pontuacao(&t);
    let (p, fim) = (0..t.len())
        .find_map(|p| match &t[p..] {
            ["por", "cento", ..] => Some((p, p + 2)),
            ["porcento", ..] => Some((p, p + 1)),
            _ => None,
        })
        .or_else(|| (por_cento == PorCento::Fora).then_some((t.len(), t.len())))?;
    let corpo = &t[..p];
    let virgula = corpo
        .iter()
        .position(|w| matches!(*w, "vírgula" | "virgula"));
    let resto = &t[fim..];
    let (inteiro, (fracao, escala)) = match (virgula, resto) {
        (None, ["vírgula" | "virgula", dec @ ..]) => (numero(corpo)?, casas_decimais(dec)?),
        (_, resto) if resto.iter().any(|w| *w != ",") => return None,
        (Some(v), _) => (numero(&corpo[..v])?, casas_decimais(&corpo[v + 1..])?),
        (None, _) if matches!(corpo, [.., "e", "meio" | "meios"]) => {
            (numero(&corpo[..corpo.len() - 2])?, (5, 1))
        }
        (None, _) => {
            if let Some(p) = corpo
                .iter()
                .position(|w| matches!(*w, "inteiro" | "inteiros"))
            {
                let restante = corpo[p + 1..].strip_prefix(&["e"])?;
                // "um inteiro e setenta e três décimos" só é coerente lido como
                // centésimos: dez ou mais décimos excederiam a unidade já dita.
                let fracao = match fracao_extenso(restante)? {
                    (n, 1) if (10..100).contains(&n) => (n, 2),
                    f => f,
                };
                (numero(&corpo[..p])?, fracao)
            } else if let Some(f) = fracao_extenso(corpo) {
                (0, f)
            } else {
                (numero(corpo)?, (0, 0))
            }
        }
    };
    Decimal::novo(inteiro, fracao, escala)
}

fn extenso_numerico(s: &str, unidades: &[&str]) -> bool {
    let t = tokens(s);
    t.iter()
        .enumerate()
        .any(|(i, w)| palavra(w).is_some() && !(w == "cento" && i > 0 && t[i - 1] == "por"))
        && t.iter().all(|w| {
            palavra(w).is_some()
                || escala_de(w).is_some()
                || unidades.contains(&w.as_str())
                || matches!(w.as_str(), "e" | "de" | "," | "vírgula" | "virgula")
        })
}

fn mil_repetido(s: &str, algarismos: Decimal) -> bool {
    let mut t = tokens(s);
    let Some(i) = t.iter().rposition(|w| w == "mil") else {
        return false;
    };
    if !t[..i].iter().any(|w| w == "mil")
        || !matches!(
            t.get(i + 1).map(String::as_str),
            Some("de" | "real" | "reais")
        )
    {
        return false;
    }
    t.remove(i);
    reais_extenso(&t.join(" ")).is_some_and(|(valor, _, _)| valor == algarismos)
}

#[derive(Debug)]
pub struct Divergencia {
    pub linha: usize,
    pub trecho: String,
    pub algarismos: Decimal,
    pub extenso: Option<Decimal>,
    pub motivo: Option<&'static str>,
    pub tipo: &'static str,
    pub redacao_historica: bool,
}

/// Como um [`Decimal`] é escrito de volta: em reais ou em percentual.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Unidade {
    Reais,
    Percentual,
    Quantidade,
}

impl Divergencia {
    pub fn unidade(&self) -> Unidade {
        match self.tipo {
            "reais" => Unidade::Reais,
            "quantidade" => Unidade::Quantidade,
            _ => Unidade::Percentual,
        }
    }
}

fn quantidades(s: &str) -> impl Iterator<Item = (&str, i64, i64)> {
    RE_QUANTIDADE.captures_iter(s).filter_map(move |c| {
        let trecho = c.get(0)?;
        let prefixo = &s[..trecho.start()];
        // Depois de um separador numérico, seria só o final de um decimal,
        // horário, razão ou grupo de milhares.
        if prefixo
            .strip_suffix(['.', ',', ':', '/'])
            .is_some_and(|p| p.ends_with(|ch: char| ch.is_ascii_digit()))
        {
            return None;
        }
        let algarismos = c[1].replace('.', "").parse().ok()?;
        let extenso = ler_cardinal(&c[2])?;
        (algarismos != extenso).then_some((trecho.as_str(), algarismos, extenso))
    })
}

#[expect(
    clippy::too_many_lines,
    reason = "varredura linear por linha com reais, percentuais e quantidades lado a lado"
)]
pub fn analisar(n: &Norma) -> Vec<Divergencia> {
    let inativos: HashSet<_> = n
        .dispositivos
        .iter()
        .filter(|d| d.revogado || d.vetado)
        .map(|d| d.linha)
        .collect();
    let mut out = Vec::new();
    for (i0, s) in n.corpo.iter().enumerate() {
        let linha = i0 + 1;
        if !s.contains('(') {
            continue;
        }
        let redacao_historica = n.linhas_riscadas.contains(&linha) || inativos.contains(&linha);
        out.extend(
            quantidades(s).map(|(trecho, algarismos, extenso)| Divergencia {
                linha,
                trecho: trecho.to_owned(),
                algarismos: Decimal {
                    unidades: algarismos,
                    escala: 0,
                },
                extenso: Some(Decimal {
                    unidades: extenso,
                    escala: 0,
                }),
                motivo: None,
                tipo: "quantidade",
                redacao_historica,
            }),
        );
        for c in RE_REAIS.captures_iter(s) {
            let Some(m) = c.get(0) else { continue };
            if m.start() > 0
                && s[..m.start()]
                    .chars()
                    .next_back()
                    .is_some_and(char::is_alphabetic)
            {
                continue;
            }
            let bruto = c[1].trim_end_matches('.');
            let (bruto, cent_ponto) = match (c.get(2), bruto.rsplit_once('.')) {
                (None, Some((a, b))) if b.len() == 2 => (a, Some(b)),
                _ => (bruto, None),
            };
            let Ok(inteiro) = bruto
                .replace(['.', ' ', '\u{a0}', '\u{202f}'], "")
                .parse::<i64>()
            else {
                continue;
            };
            if inteiro.checked_mul(100).is_none() {
                continue;
            }
            let fracao = cent_ponto
                .or_else(|| c.get(2).map(|m| m.as_str()))
                .unwrap_or("");
            let Some(num) = Decimal::ler(inteiro, fracao) else {
                continue;
            };
            let (extenso, motivo) = match reais_extenso(&c[3]) {
                Some((ext, alternativa, sem_reais)) if ext != num && alternativa != Some(num) => {
                    (Some(ext), sem_reais.then_some("unidade-reais-omitida"))
                }
                Some((ext, None, true)) if ext == num => (None, Some("unidade-reais-omitida")),
                None if extenso_numerico(&c[3], &["real", "reais", "centavo", "centavos"])
                    && tokens(&c[3]).iter().any(|w| {
                        matches!(w.as_str(), "real" | "reais" | "centavo" | "centavos")
                    }) =>
                {
                    (
                        None,
                        Some(if mil_repetido(&c[3], num) {
                            "mil-repetido"
                        } else {
                            "extenso-malformado"
                        }),
                    )
                }
                _ => continue,
            };
            out.push(Divergencia {
                linha,
                trecho: c[0].to_string(),
                algarismos: num,
                extenso,
                motivo,
                tipo: "reais",
                redacao_historica,
            });
        }
        for c in RE_PCT.captures_iter(s) {
            let Some(m0) = c.get(0) else { continue };
            let prefixo = &s[..m0.start()];
            let antes = prefixo.chars().last();
            let antes_sem_espaco = prefixo.trim_end();
            let denominador = antes_sem_espaco.strip_suffix('/').is_some_and(|s| {
                s.trim_end()
                    .chars()
                    .next_back()
                    .is_some_and(|ch| ch.is_ascii_digit())
            });
            let apos_ponto_e_virgula = prefixo
                .strip_suffix(';')
                .is_some_and(|p| p.ends_with(|ch: char| ch.is_ascii_digit()));
            if apos_ponto_e_virgula
                || antes.is_some_and(|ch| ch.is_ascii_digit() || ch == ',' || ch == '.')
                || antes_sem_espaco
                    .chars()
                    .next_back()
                    .is_some_and(|ch| ch.is_ascii_digit())
            {
                continue;
            }
            let num = if denominador {
                if &c[1] != "2" || c.get(2).is_some() {
                    continue;
                }
                let Some(fracao) = RE_MEIA_FRACAO.captures(prefixo) else {
                    continue;
                };
                let inteiro = fracao
                    .get(1)
                    .and_then(|m| m.as_str().parse::<i64>().ok())
                    .unwrap_or(0);
                Decimal::novo(inteiro, 5, 1)
            } else {
                let Ok(inteiro) = c[1].parse::<i64>() else {
                    continue;
                };
                Decimal::ler(inteiro, c.get(2).map_or("", |m| m.as_str()))
            };
            let Some(num) = num else { continue };
            let ext_interno = pct_extenso(&c[3], PorCento::NoTrecho);
            let extenso = ext_interno.or_else(|| {
                c.name("unidade")
                    .and_then(|_| pct_extenso(&c[3], PorCento::Fora))
            });
            if let Some(ext) = extenso {
                let bate_decimal_espacado = c.get(2).is_none()
                    && prefixo.trim_end().ends_with(',')
                    && RE_VIRGULA_ESPACADA
                        .captures(prefixo)
                        .and_then(|p| Decimal::ler(p[1].parse().ok()?, &c[1]))
                        == Some(ext);
                if ext != num && !bate_decimal_espacado {
                    let trecho = if ext_interno.is_some() {
                        c.get(3).map_or(&c[0], |m3| &s[m0.start()..=m3.end()])
                    } else {
                        &c[0]
                    };
                    out.push(Divergencia {
                        linha,
                        trecho: trecho.to_string(),
                        algarismos: num,
                        extenso: Some(ext),
                        motivo: None,
                        tipo: "percentual",
                        redacao_historica,
                    });
                }
            } else if !RE_PERCENTUAL_ANTERIOR.is_match(prefixo)
                && (c.name("unidade").is_some()
                    || c[3].trim_end().to_lowercase().ends_with("por cento"))
                && extenso_numerico(&c[3], &["por", "cento", "porcento"])
            {
                out.push(Divergencia {
                    linha,
                    trecho: c[0].to_string(),
                    algarismos: num,
                    extenso: None,
                    motivo: Some("extenso-malformado"),
                    tipo: "percentual",
                    redacao_historica,
                });
            }
        }
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::estrutura::parse;

    #[test]
    fn quantidades_inteiras_com_extenso_divergente() {
        let entrada = "30 (quarenta) dias; 5 (seis) anos; 1.000 (novecentas) vagas";
        let achados = analisar(&parse(entrada));
        let trechos: Vec<_> = achados.iter().map(|d| d.trecho.as_str()).collect();
        assert_eq!(
            trechos,
            [
                "30 (quarenta) dias",
                "5 (seis) anos",
                "1.000 (novecentas) vagas"
            ]
        );
        assert!(achados
            .iter()
            .all(|d| d.linha == 1 && d.tipo == "quantidade"));
        assert_eq!(achados[2].algarismos.formatar(Unidade::Quantidade), "1000");
    }

    #[test]
    fn quantidades_ignoram_glosas_decimais_fracoes_e_horarios() {
        let entrada = "30 (trinta) dias; 30 (prazo máximo) dias; 0,5 (cinco) horas; \
                       18:00 (dezoito) horas; 1/4 (um quarto) de hora; 3/4 (cinco) vezes";
        assert!(analisar(&parse(entrada)).is_empty());
    }
    fn reais_extenso(s: &str) -> Option<i64> {
        super::reais_extenso(s)?.0.em_centesimos()
    }

    fn pct_extenso(s: &str) -> Option<i64> {
        super::pct_extenso(s, super::PorCento::NoTrecho)?.em_centesimos()
    }

    #[test]
    fn extenso() {
        assert_eq!(reais_extenso("treze milhões de reais"), Some(1_300_000_000));
        assert_eq!(
            reais_extenso("um milhão, quatrocentos e quarenta mil reais"),
            Some(144_000_000)
        );
        assert_eq!(reais_extenso("dez reais e cinquenta centavos"), Some(1050));
        assert_eq!(pct_extenso("dez vírgula cinco por cento"), Some(1050));
        assert_eq!(pct_extenso("dois inteiros"), None);
        assert_eq!(pct_extenso("quarenta e sessenta por cento"), None);
        assert_eq!(
            pct_extenso("noventa e três vírgula e cinco por cento"),
            Some(9350)
        );
        assert_eq!(
            reais_extenso("setecentos e vinte mil e um centavo"),
            Some(72_000_001)
        );
        assert_eq!(reais_extenso("cento e cinquenta centavos"), Some(150));
        assert_eq!(
            reais_extenso("cem reais e cinquenta centavos por mês"),
            None
        );
        assert_eq!(reais_extenso("doze e cinco reais"), None);
        assert_eq!(reais_extenso("dez e cinco reais"), None);
        assert_eq!(reais_extenso("zero mil reais"), None);
        assert_eq!(reais_extenso("zero reais"), Some(0));
        assert_eq!(reais_extenso("vinte e cinco reais"), Some(2_500));
        assert_eq!(pct_extenso("dez vírgula zero cinco por cento"), Some(1_005));
        assert_eq!(
            pct_extenso("um vírgula duzentos e cinquenta por cento"),
            Some(125)
        );
        assert_eq!(
            reais_extenso("cento e cinquenta e cinco milhões, quatorze mil, quatrocentos e quarenta e oito reais"),
            Some(15_501_444_800)
        );
    }

    #[test]
    fn acha_divergencia() {
        let c = [
            "superior a R$ 1.440.000,00 (um milhão, quatrocentos e quarenta mil reais) e igual ou inferior a R$ 13.000,00 (treze milhões de reais)".to_string(),
            "alíquota de 12% (doze por cento) e 5% (seis por cento)".to_string(),
            "taxa de 0,032% (zero vírgula zero trinta e dois por cento) e R$ 2.807.000.00 (dois milhões, oitocentos e sete mil reais)".to_string(),
        ];
        let d = analisar(&parse(&c.join("\n")));
        assert_eq!(d.len(), 2, "{d:?}");
    }

    #[test]
    fn centavos_e_casa_decimal() {
        assert!(analisar(&parse("R$ 1,50 (cento e cinquenta centavos)")).is_empty());
        assert!(analisar(&parse(
            "R$ 1.206,00 (cem reais e cinquenta centavos por mês)"
        ))
        .is_empty());
        let d = analisar(&parse("R$ 1.234,5 (mil reais)"));
        assert_eq!(d.len(), 1, "{d:?}");
        assert!(analisar(&parse("NCr$ 1.000,00 (um real)")).is_empty());
        assert!(analisar(&parse("R$ 99999999999999999,00 (um real)")).is_empty());
    }

    #[test]
    fn grafias_do_acervo() {
        let d = analisar(&parse("R$ 425.738,00 (hum milhão cento e dez mil reais)"));
        assert_eq!(d[0].extenso.unwrap().em_centesimos(), Some(111_000_000));
        let d = analisar(&parse("12,5 % (dois e meio por cento)"));
        assert_eq!(d[0].extenso.unwrap().em_centesimos(), Some(250));
        assert!(analisar(&parse(
            "quando têm 1 1/2% ( um e meio por cento) sôbre os bens arrecadados"
        ))
        .is_empty());
        assert!(analisar(&parse("c) para 6 1/2 % (seis e meio por cento)")).is_empty());
        let d = analisar(&parse("d) para 6 1/2 % (seis por cento)"));
        assert_eq!(
            (d[0].trecho.as_str(), d[0].algarismos.em_centesimos()),
            ("2 % (seis por cento)", Some(650))
        );
        assert_eq!(pct_extenso("dois vírgula cinco e meio por cento"), None);
        assert_eq!(pct_extenso("doze porcento"), Some(1200));
        assert_eq!(pct_extenso("dois e meios por cento"), Some(250));
        assert_eq!(
            pct_extenso("cento e dez por cento vírgula zero seis"),
            Some(11_006)
        );
    }

    #[test]
    fn le_fracoes_e_centavos_sem_perder_precisao() {
        for trecho in [
            "0,4% (quatro décimos por cento)",
            "1,5% (um inteiro e cinco décimos por cento)",
            "4,26% (quatro inteiros e vinte e seis centésimos por cento)",
            "0,25% (vinte e cinco centésimos por cento)",
            "0,043% (quarenta e três milésimos por cento)",
            "0,1526% (mil quinhentos e vinte e seis décimos de milésimo por cento)",
            "0,0041% (zero vírgula zero zero quarenta e um por cento)",
            "188, 37% (cento e oitenta e oito inteiros e trinta e sete centésimos por cento)",
            "1,73% (um inteiro e setenta e três décimos por cento)",
            "2,50% (dois inteiros e cinqüenta décimos por cento)",
            "R$ 0,0094 (noventa e quatro décimos de milésimos de real)",
            "R$ 3.039.000,000 (três milhões e trinta e nove mil reais)",
            "R$ 10,50 (mil e cinquenta centavos)",
            "R$ 1.000,50 (mil e cinquenta centavos)",
            "R$ 0,30 (trinta centavos de real)",
            "30% (trinta) por cento",
            "R$547 563,62 (quinhentos e quarenta e sete mil quinhentos e sessenta e três reais e sessenta e dois centavos)",
            "R$ 300 000,00 (trezentos mil reais)",
            "R$ 1.000.000.000 (mil milhões de reais)",
            "R$ 1 (milhões de reais)",
        ] {
            assert!(analisar(&parse(trecho)).is_empty(), "{trecho}");
        }
        // Menos de dez décimos continua sendo décimos; a releitura como
        // centésimos não esconde divergência real nos algarismos.
        for (trecho, lido) in [
            ("3,04% (três inteiros e quatro décimos por cento)", 340),
            ("1,37% (um inteiro e setenta e três décimos por cento)", 173),
        ] {
            let d = analisar(&parse(trecho));
            assert_eq!(d.len(), 1, "{trecho}");
            assert_eq!(
                d[0].extenso.unwrap().em_centesimos(),
                Some(lido),
                "{trecho}"
            );
        }
        let d = analisar(&parse("0,002% (um milésimo por cento) e R$ 0,0093 (noventa e quatro décimos de milésimos de real) e 31% (trinta) por cento"));
        assert_eq!(d.len(), 3, "{d:?}");
        assert_eq!(d[0].algarismos.formatar(Unidade::Reais), "R$ 0,0093");
        assert_eq!(d[0].extenso.unwrap().formatar(Unidade::Reais), "R$ 0,0094");
        assert_eq!(
            d[1].extenso.unwrap().formatar(Unidade::Percentual),
            "0,001%"
        );
        assert_eq!(d[2].trecho, "31% (trinta) por cento");
    }

    #[test]
    fn extensos_malformados_e_unidade_omitida_no_acervo() {
        let raiz = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
        for (arquivo, trecho, ambiguo) in [
            ("estaduais/AC/br-ac-norma-138.md", "R$ 16.597.795,04 (dezesseis milhões, quinhentos e nove e sete mil, setecentos e noventa e cinco reais e quatro centavos)", false),
            ("estaduais/GO/br-go-norma-113486.md", "R$ 228.627.321,80 (duzentos e vinte e oitenta milhões seiscentos e vinte e sete mil trezentos e vinte e um reais e oito centavos)", false),
            ("estaduais/MG/br-mg-decreto-1970-04-29-12603.md", "25,6% (vinte e cinco e seis por cento)", false),
            ("estaduais/MG/br-mg-decreto-1994-11-29-36444.md", "R$37.820.000,00 (trinta e sete milhões, oitocentos e vinte milhões de reais)", false),
            ("estaduais/MG/br-mg-decreto-1996-12-04-38488.md", "R$183.043.08 (Cento e oitenta e cinco três, quarenta e três reais e oito centavos)", false),
            ("estaduais/MG/br-mg-decreto-2002-10-21-42955.md", "R$ 2.076.308,00 (dois milhões e setenta e seis e trezentos e oito reais)", false),
            ("estaduais/MG/br-mg-decreto-2003-05-20-43332.md", "R$10.898,48 (dez mil oitocentos e novecentos e oito reais e quarenta e oito centavos)", false),
            ("estaduais/MG/br-mg-decreto-2003-05-20-43332.md", "R$ 10.908,85 (dez mil novecentos e oito e oitenta e cinco centavos)", true),
            ("estaduais/MG/br-mg-decreto-2005-12-23-44184.md", "15% (quinze e cinco por cento)", false),
            ("estaduais/SP/br-sp-norma-1074.md", "R$ 105,50 (cento e cinco e cinco reais e cinqüenta centavos)", false),
            ("estaduais/SP/br-sp-norma-185026.md", "R$ 20.149,32 (vinte mil, cento e quarenta e nove reais e vinte e trinta e dois centavos)", false),
            ("municipais/3550308/br-municipal-3550308-lei-2001-06-22-13151.md", "105,62% (cento e cinco e sessenta e dois por cento)", false),
            ("municipais/5218805/br-municipal-5218805-norma-115605.md", "0,33% (zero, trinta e três por cento)", false),
            ("municipais/5218805/br-municipal-5218805-norma-115745.md", "0,33% (zero, trinta e três por cento)", false),
        ] {
            let texto = std::fs::read_to_string(raiz.join(arquivo)).unwrap();
            let achados = analisar(&parse(&texto));
            assert!(achados.iter().any(|d| d.trecho == trecho && (d.motivo == Some("unidade-reais-omitida")) == ambiguo && d.extenso.is_none()), "{arquivo}: {trecho}");
        }
    }

    #[test]
    fn distingue_glossas_e_casas_decimais_no_acervo() {
        let raiz = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
        for (arquivo, trecho) in [
            (
                "federal/br-federal-decreto-1969-08-27-65065.md",
                "50% (quinze e cinqüenta por cento)",
            ),
            (
                "federal/br-federal-decreto-1950-07-24-28412.md",
                "8% (cinco oito por cento)",
            ),
            (
                "estaduais/MG/br-mg-lei-1967-05-26-4477.md",
                "60% (quarenta e sessenta por cento)",
            ),
            (
                "estaduais/BA/br-ba-norma-109884.md",
                "0,10354% (zero vírgula dez mil trezentos e cinqüenta e quatro por cento)",
            ),
            (
                "estaduais/MG/br-mg-decreto-2000-06-14-41123.md",
                "11,3866% (onze vírgula três, oito, seis, seis por cento)",
            ),
            (
                "federal/br-federal-decreto-2026-04-15-12930.md",
                "R$ 1,20 (um real e vinte centavos de real)",
            ),
        ] {
            let texto = std::fs::read_to_string(raiz.join(arquivo)).unwrap();
            assert!(texto.contains(trecho), "{arquivo}: {trecho}");
            assert!(
                analisar(&parse(&texto)).iter().all(|d| d.trecho != trecho),
                "{arquivo}: {trecho}"
            );
        }
    }

    #[test]
    fn repeticao_de_mil_com_leitura_recuperavel_no_acervo() {
        let texto =
            include_str!("../../../federal/br-federal-medida-provisoria-2000-11-09-2054-3.md");
        assert!(analisar(&parse(texto))
            .iter()
            .any(|d| d.motivo == Some("mil-repetido")));
    }

    #[test]
    fn ponto_e_virgula_nao_captura_apenas_os_centesimos() {
        let texto = include_str!("../../../estaduais/BA/br-ba-norma-116975.md");
        assert!(texto.contains("0;31% (trinta e um centésimos por cento)"));
        assert!(analisar(&parse(texto))
            .iter()
            .all(|d| d.trecho != "31% (trinta e um centésimos por cento)"));
    }

    #[test]
    fn sinaliza_extenso_riscado_confirmado_no_acervo() {
        let linha = "II – FC Variável 2: frequência mensal maior ou igual a 85% (oitenta e seis por cento) e menor que 90% (noventa por cento); e";
        assert!(!analisar(&parse(linha))[0].redacao_historica);
        assert!(analisar(&parse(&format!("~~{linha}~~")))[0].redacao_historica);
        let texto = include_str!(
            "../../../municipais/3550308/br-municipal-3550308-lei-2009-09-11-14977.md"
        );
        let achados = analisar(&parse(texto));
        assert!(achados.iter().any(|d| d.redacao_historica
            && d.trecho == "3,103% (três inteiros e cento e três centésimos por cento)"));
    }
}
