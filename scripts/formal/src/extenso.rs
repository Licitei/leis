//! Valor em algarismos × valor por extenso: "R$ 13.000,00 (treze milhões de reais)".
//! Também percentuais: "10% (dez por cento)".

use regex::Regex;
use std::sync::LazyLock;

static RE_REAIS: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"R\$\s*([\d.]+)(?:,(\d{2}))?\s*\(([^()]{3,250})\)").unwrap());
static RE_PCT: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"\b(\d{1,3})(?:,(\d{1,2}))?\s*%\s*\(([^()]{3,120})\)").unwrap());

fn palavra(w: &str) -> Option<i64> {
    Some(match w {
        "zero" => 0,
        "um" | "uma" => 1,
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

/// Número por extenso -> inteiro. None se houver palavra desconhecida.
/// Dentro de um grupo (até 999) as palavras vêm em ordem decrescente:
/// "cento e vinte e cinco". "quarenta e sessenta" é lista de dois números -> None.
fn numero(tokens: &[&str]) -> Option<i64> {
    let (mut total, mut atual, mut viu) = (0i64, 0i64, false);
    let mut ultima = i64::MAX; // valor da última palavra do grupo
    let mut ultima_escala = i64::MAX;
    for &t in tokens {
        let escala = match t {
            "e" | "de" | "," => continue,
            "mil" => 1_000,
            "milhão" | "milhao" | "milhões" | "milhoes" => 1_000_000,
            "bilhão" | "bilhao" | "bilhões" | "bilhoes" => 1_000_000_000,
            w => {
                let v = palavra(w)?;
                // dezena depois de unidade, centena depois de dezena etc.: não é um número só
                let ordem = |x: i64| if x >= 100 { 3 } else if x >= 10 { 2 } else { 1 };
                if ultima != i64::MAX && ordem(v) >= ordem(ultima) {
                    return None;
                }
                atual += v;
                ultima = v;
                viu = true;
                continue;
            }
        };
        if escala >= ultima_escala {
            return None; // "mil ... mil": escalas também decrescem
        }
        total += atual.max(1) * escala;
        atual = 0;
        ultima = i64::MAX;
        ultima_escala = escala;
        viu = true;
    }
    viu.then_some(total + atual)
}

fn tokens(s: &str) -> Vec<String> {
    s.to_lowercase()
        .replace([',', ';', '.'], " , ")
        .split_whitespace()
        .map(String::from)
        .collect()
}

/// "um milhão e quinhentos mil reais e dez centavos" -> centavos
fn reais_extenso(s: &str) -> Option<i64> {
    let t = tokens(s);
    let t: Vec<&str> = t.iter().map(String::as_str).collect();
    let pos_real = t.iter().position(|w| *w == "reais" || *w == "real");
    let pos_cent = t.iter().position(|w| *w == "centavos" || *w == "centavo");
    let (r, c) = match (pos_real, pos_cent) {
        (Some(pr), Some(pc)) if pc > pr => (numero(&t[..pr])?, numero(&t[pr + 1..pc])?),
        (Some(pr), None) if t[pr + 1..].iter().all(|w| *w == ",") => (numero(&t[..pr])?, 0),
        (None, Some(pc)) if t[pc + 1..].iter().all(|w| *w == ",") => {
            // "setecentos e vinte mil e um centavo": reais sem a palavra "reais";
            // separa no último "e" cuja cauda é < 100 centavos
            let antes = &t[..pc];
            let corte = (0..antes.len()).rev().filter(|&k| antes[k] == "e").find_map(|k| {
                let (r, c) = (numero(&antes[..k])?, numero(&antes[k + 1..])?);
                (r > 0 && c < 100).then_some((r, c))
            });
            match corte {
                Some(rc) if numero(antes).is_none_or(|v| v >= 100) => rc,
                _ => (0, numero(antes)?),
            }
        }
        _ => return None,
    };
    Some(r * 100 + c)
}

fn pct_extenso(s: &str) -> Option<i64> {
    // centésimos de ponto percentual: "dez vírgula cinco por cento" -> 1050
    let t = tokens(s);
    let t: Vec<&str> = t.iter().map(String::as_str).collect();
    let p = t.windows(2).position(|w| w == ["por", "cento"])?;
    if t[p + 2..].iter().any(|w| *w != ",") {
        return None;
    }
    let corpo = &t[..p];
    if let Some(v) = corpo.iter().position(|w| *w == "vírgula" || *w == "virgula") {
        let inteiro = numero(&corpo[..v])?;
        let dec = &corpo[v + 1..];
        // "cinco" décimos ou "vinte e cinco" centésimos
        let d = numero(dec)?;
        let palavras = dec.iter().filter(|w| **w != "e" && **w != ",").count();
        let cent = if d < 10 && palavras == 1 { d * 10 } else { d };
        return Some(inteiro * 100 + cent);
    }
    Some(numero(corpo)? * 100)
}

#[derive(Debug)]
pub struct Divergencia {
    pub linha: usize,
    pub trecho: String,
    pub algarismos: i64,
    pub extenso: i64,
    pub tipo: &'static str, // reais | percentual
}

pub fn analisar(corpo: &[String]) -> Vec<Divergencia> {
    let mut out = Vec::new();
    for (i0, s) in corpo.iter().enumerate() {
        if !s.contains('(') {
            continue;
        }
        for c in RE_REAIS.captures_iter(s) {
            // "R$ 2.807.000.00": ponto usado como vírgula decimal
            let bruto = c[1].trim_end_matches('.');
            let (bruto, cent_ponto) = match (c.get(2), bruto.rsplit_once('.')) {
                (None, Some((a, b))) if b.len() == 2 => (a.to_string(), b.parse::<i64>().ok()),
                _ => (bruto.to_string(), None),
            };
            let Ok(inteiro) = bruto.replace('.', "").parse::<i64>() else { continue };
            let cent: i64 = cent_ponto.or_else(|| c.get(2).map(|m| m.as_str().parse().unwrap_or(0))).unwrap_or(0);
            let num = inteiro * 100 + cent;
            if let Some(ext) = reais_extenso(&c[3]) {
                if ext != num {
                    out.push(Divergencia { linha: i0 + 1, trecho: c[0].to_string(), algarismos: num, extenso: ext, tipo: "reais" });
                }
            }
        }
        for c in RE_PCT.captures_iter(s) {
            // "0,032%": o match começou no meio de um número
            let prefixo = &s[..c.get(0).unwrap().start()];
            let antes = prefixo.chars().last();
            // "0,032%" ou "2 5 %": o match começou no meio de um número
            let antes_sem_espaco = prefixo.trim_end().chars().last();
            if antes.is_some_and(|ch| ch.is_ascii_digit() || ch == ',' || ch == '.')
                || antes_sem_espaco.is_some_and(|ch| ch.is_ascii_digit())
            {
                continue;
            }
            let Ok(inteiro) = c[1].parse::<i64>() else { continue };
            let dec = c.get(2).map(|m| format!("{:0<2}", m.as_str()).parse::<i64>().unwrap_or(0)).unwrap_or(0);
            let num = inteiro * 100 + dec;
            if let Some(ext) = pct_extenso(&c[3]) {
                if ext != num {
                    out.push(Divergencia { linha: i0 + 1, trecho: c[0].to_string(), algarismos: num, extenso: ext, tipo: "percentual" });
                }
            }
        }
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;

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
        assert_eq!(pct_extenso("noventa e três vírgula e cinco por cento"), Some(9350));
        assert_eq!(reais_extenso("setecentos e vinte mil e um centavo"), Some(72_000_001));
        assert_eq!(
            reais_extenso("cento e cinquenta e cinco milhões, quatorze mil, quatrocentos e quarenta e oito reais"),
            Some(15_501_444_800)
        );
    }

    #[test]
    fn acha_divergencia() {
        let c = vec![
            "superior a R$ 1.440.000,00 (um milhão, quatrocentos e quarenta mil reais) e igual ou inferior a R$ 13.000,00 (treze milhões de reais)".to_string(),
            "alíquota de 12% (doze por cento) e 5% (seis por cento)".to_string(),
            "taxa de 0,032% (zero vírgula zero trinta e dois por cento) e R$ 2.807.000.00 (dois milhões, oitocentos e sete mil reais)".to_string(),
        ];
        let d = analisar(&c);
        assert_eq!(d.len(), 2, "{d:?}");
    }
}
