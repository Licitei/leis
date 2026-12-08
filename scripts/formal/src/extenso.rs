//! Valor em algarismos × valor por extenso: "R$ 13.000,00 (treze milhões de reais)".
//! Também percentuais: "10% (dez por cento)".

use crate::estrutura::Norma;
use regex::Regex;
use std::collections::HashSet;
use std::sync::LazyLock;

static RE_REAIS: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"R\$\s*([\d.]+)(?:,(\d{1,2}))?\s*\(([^()]{3,250})\)").unwrap());
static RE_PCT: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"\b(\d{1,3})(?:,(\d{1,2}))?\s*%\s*\(([^()]{3,120})\)").unwrap());
static RE_MEIA_FRACAO: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"(?i)(?:\b(\d{1,3})\s+(?:e\s+)?)?\b1\s*/\s*$").unwrap());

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

/// Número por extenso -> inteiro. None se houver palavra desconhecida.
/// Dentro de um grupo (até 999) as palavras vêm em ordem decrescente:
/// "cento e vinte e cinco". "quarenta e sessenta" é lista de dois números -> None.
/// "doze e cinco" também: 10..=19 já fecham o grupo. "zero" só vale sozinho.
fn numero(tokens: &[&str]) -> Option<i64> {
    let (mut total, mut atual, mut viu) = (0i64, 0i64, false);
    let mut ultima = i64::MAX; // valor da última palavra do grupo
    let mut ultima_escala = i64::MAX;
    let mut viu_zero = false;
    for &t in tokens {
        if matches!(t, "e" | "de" | ",") {
            continue;
        }
        if let Some(escala) = escala_de(t) {
            if viu_zero {
                return None; // "zero mil"
            }
            if escala >= ultima_escala {
                return None; // "mil ... mil": escalas também decrescem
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
            return None; // nada depois de "zero" nem de 10..=19 na mesma classe
        }
        // dezena depois de unidade, centena depois de dezena etc.: não é um número só
        let ordem = |x: i64| if x >= 100 { 3 } else if x >= 10 { 2 } else { 1 };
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

/// "um milhão e quinhentos mil reais e dez centavos" -> 150.000.010 centavos.
fn reais_extenso(s: &str) -> Option<i64> {
    let t = tokens(s);
    let t: Vec<&str> = t.iter().map(String::as_str).collect();
    let pos_real = t.iter().position(|w| *w == "reais" || *w == "real");
    let pos_cent = t.iter().position(|w| *w == "centavos" || *w == "centavo");
    let (r, c) = match (pos_real, pos_cent) {
        (Some(pr), Some(pc)) if pc > pr && t[pc + 1..].iter().all(|w| *w == ",") => {
            let r = numero(&t[..pr])?;
            let c = numero(&t[pr + 1..pc])?;
            if c >= 100 {
                return None;
            }
            (r, c)
        }
        (Some(pr), None) if t[pr + 1..].iter().all(|w| *w == ",") => (numero(&t[..pr])?, 0),
        (None, Some(pc)) if t[pc + 1..].iter().all(|w| *w == ",") => {
            // "setecentos e vinte mil e um centavo": reais sem a palavra "reais".
            // Só separa se o lado dos reais tem escala (mil/milhão/bilhão/trilhão).
            // "cento e cinquenta centavos" é 150 centavos, não 100 reais e 50.
            let antes = &t[..pc];
            let corte = (0..antes.len()).rev().filter(|&k| antes[k] == "e").find_map(|k| {
                let esquerda = &antes[..k];
                let (r, c) = (numero(esquerda)?, numero(&antes[k + 1..])?);
                (tem_escala(esquerda) && r > 0 && c < 100).then_some((r, c))
            });
            match corte {
                Some(rc) => rc,
                _ => (0, numero(antes)?),
            }
        }
        _ => return None,
    };
    r.checked_mul(100)?.checked_add(c)
}

/// Parte depois de "vírgula", em centésimos. "cinco" = 50, "zero cinco" = 5.
/// d ≥ 100 ("duzentos e cinquenta") não é casa decimal.
fn centesimos(dec: &[&str]) -> Option<i64> {
    let mut i = 0;
    let mut zeros = 0i64;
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
        return Some(0);
    }
    let d = numero(&dec[i..])?;
    if d >= 100 {
        return None;
    }
    let palavras = dec[i..].iter().filter(|w| **w != "e" && **w != ",").count() as i64;
    let digitos = if d < 10 && palavras == 1 { 1 } else { 2 };
    let total = zeros + digitos;
    if total > 2 {
        return None;
    }
    Some(if total == 1 { d * 10 } else { d })
}

fn pct_extenso(s: &str) -> Option<i64> {
    // centésimos de ponto percentual: "dez vírgula cinco por cento" -> 1050
    let t = tokens(s);
    let t: Vec<&str> = t.iter().map(String::as_str).collect();
    let (p, fim) = (0..t.len()).find_map(|p| match &t[p..] {
        ["por", "cento", ..] => Some((p, p + 2)),
        ["porcento", ..] => Some((p, p + 1)),
        _ => None,
    })?;
    let corpo = &t[..p];
    let virgula = corpo.iter().position(|w| matches!(*w, "vírgula" | "virgula"));
    let resto = &t[fim..];
    let (inteiro, cent) = match (virgula, resto) {
        (None, ["vírgula" | "virgula", dec @ ..]) if !dec.is_empty() => (numero(corpo)?, centesimos(dec)?),
        (_, resto) if resto.iter().any(|w| *w != ",") => return None,
        (Some(v), _) => (numero(&corpo[..v])?, centesimos(&corpo[v + 1..])?),
        (None, _) => match corpo.strip_suffix(&["e", "meio"]) {
            Some(inteiro) => (numero(inteiro)?, 50),
            None => (numero(corpo)?, 0),
        },
    };
    inteiro.checked_mul(100)?.checked_add(cent)
}

#[derive(Debug)]
pub struct Divergencia {
    pub linha: usize,
    pub trecho: String,
    pub algarismos: i64,
    pub extenso: i64,
    pub tipo: &'static str, // reais | percentual
    pub redacao_historica: bool,
}

pub fn analisar(n: &Norma) -> Vec<Divergencia> {
    let inativos: HashSet<_> = n.dispositivos.iter().filter(|d| d.revogado || d.vetado).map(|d| d.linha).collect();
    let mut out = Vec::new();
    for (i0, s) in n.corpo.iter().enumerate() {
        let linha = i0 + 1;
        if !s.contains('(') {
            continue;
        }
        // Uma divergência textual pode ser confirmada mesmo em redação superada.
        let redacao_historica = n.linhas_riscadas.contains(&linha) || inativos.contains(&linha);
        for c in RE_REAIS.captures_iter(s) {
            let m = c.get(0).unwrap();
            // Em "CR$", o match de R$ começa depois de outra letra. "NCr$" não casa.
            if m.start() > 0 && s[..m.start()].chars().next_back().is_some_and(|ch| ch.is_alphabetic()) {
                continue;
            }
            // "R$ 2.807.000.00": ponto usado como vírgula decimal
            let bruto = c[1].trim_end_matches('.');
            let (bruto, cent_ponto) = match (c.get(2), bruto.rsplit_once('.')) {
                (None, Some((a, b))) if b.len() == 2 => (a.to_string(), b.parse::<i64>().ok()),
                _ => (bruto.to_string(), None),
            };
            let Ok(inteiro) = bruto.replace('.', "").parse::<i64>() else { continue };
            let cent: i64 = cent_ponto
                .or_else(|| c.get(2).map(|m| format!("{:0<2}", m.as_str()).parse::<i64>().unwrap_or(0)))
                .unwrap_or(0);
            let Some(num) = inteiro.checked_mul(100).and_then(|v| v.checked_add(cent)) else { continue };
            if let Some(ext) = reais_extenso(&c[3]) {
                if ext != num {
                    out.push(Divergencia { linha, trecho: c[0].to_string(), algarismos: num, extenso: ext, tipo: "reais", redacao_historica });
                }
            }
        }
        for c in RE_PCT.captures_iter(s) {
            // "0,032%": o match começou no meio de um número
            let prefixo = &s[..c.get(0).unwrap().start()];
            let antes = prefixo.chars().last();
            // "0,032%", "2 5 %" ou "1/2%": o match começou no meio de um número
            let antes_sem_espaco = prefixo.trim_end();
            let denominador = antes_sem_espaco.strip_suffix('/').is_some_and(|s| {
                s.trim_end().chars().next_back().is_some_and(|ch| ch.is_ascii_digit())
            });
            if antes.is_some_and(|ch| ch.is_ascii_digit() || ch == ',' || ch == '.')
                || antes_sem_espaco.chars().next_back().is_some_and(|ch| ch.is_ascii_digit())
            {
                continue;
            }
            let num = if denominador {
                if &c[1] != "2" || c.get(2).is_some() {
                    continue;
                }
                let Some(fracao) = RE_MEIA_FRACAO.captures(prefixo) else { continue };
                let inteiro = fracao.get(1).and_then(|m| m.as_str().parse::<i64>().ok()).unwrap_or(0);
                inteiro * 100 + 50
            } else {
                let Ok(inteiro) = c[1].parse::<i64>() else { continue };
                let dec = c.get(2).map(|m| format!("{:0<2}", m.as_str()).parse::<i64>().unwrap_or(0)).unwrap_or(0);
                inteiro * 100 + dec
            };
            if let Some(ext) = pct_extenso(&c[3]) {
                if ext != num {
                    // A parte já capturada da fração preserva a chave dos achados revisados.
                    out.push(Divergencia { linha, trecho: c[0].to_string(), algarismos: num, extenso: ext, tipo: "percentual", redacao_historica });
                }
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
        assert_eq!(reais_extenso("cento e cinquenta centavos"), Some(150));
        assert_eq!(reais_extenso("cem reais e cinquenta centavos por mês"), None);
        assert_eq!(reais_extenso("doze e cinco reais"), None);
        assert_eq!(reais_extenso("dez e cinco reais"), None);
        assert_eq!(reais_extenso("zero mil reais"), None);
        assert_eq!(reais_extenso("zero reais"), Some(0));
        assert_eq!(reais_extenso("vinte e cinco reais"), Some(2_500));
        assert_eq!(pct_extenso("dez vírgula zero cinco por cento"), Some(1_005));
        assert_eq!(pct_extenso("um vírgula duzentos e cinquenta por cento"), None);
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
        assert!(analisar(&parse("R$ 1.206,00 (cem reais e cinquenta centavos por mês)")).is_empty());
        let d = analisar(&parse("R$ 1.234,5 (mil reais)"));
        assert_eq!(d.len(), 1, "{d:?}");
        assert!(analisar(&parse("NCr$ 1.000,00 (um real)")).is_empty());
        assert!(analisar(&parse("R$ 99999999999999999,00 (um real)")).is_empty());
    }

    #[test]
    fn grafias_do_acervo() {
        // estaduais/MG/br-mg-decreto-1995-10-25-37457.md
        let d = analisar(&parse("R$ 425.738,00 (hum milhão cento e dez mil reais)"));
        assert_eq!(d[0].extenso, 111_000_000);
        // federal/br-federal-decreto-1958-03-26-43427.md
        let d = analisar(&parse("12,5 % (dois e meio por cento)"));
        assert_eq!(d[0].extenso, 250);
        // federal/br-federal-decreto-lei-1946-01-04-8554.md
        assert!(analisar(&parse("quando têm 1 1/2% ( um e meio por cento) sôbre os bens arrecadados")).is_empty());
        // federal/br-federal-decreto-1950-07-24-28412.md, art. 1º, alíneas c e d.
        assert!(analisar(&parse("c) para 6 1/2 % (seis e meio por cento)")).is_empty());
        let d = analisar(&parse("d) para 6 1/2 % (seis por cento)"));
        assert_eq!((d[0].trecho.as_str(), d[0].algarismos), ("2 % (seis por cento)", 650));
        assert_eq!(pct_extenso("dois vírgula cinco e meio por cento"), None);
        // federal/br-federal-decreto-1963-02-19-51726.md
        assert_eq!(pct_extenso("doze porcento"), Some(1200));
        // estaduais/PE/br-pe-norma-62450.md
        assert_eq!(pct_extenso("cento e dez por cento vírgula zero seis"), Some(11_006));
    }

    #[test]
    fn sinaliza_extenso_riscado_confirmado_no_acervo() {
        // estaduais/GO/br-go-norma-108381.md
        let linha = "II – FC Variável 2: frequência mensal maior ou igual a 85% (oitenta e seis por cento) e menor que 90% (noventa por cento); e";
        assert!(!analisar(&parse(linha))[0].redacao_historica);
        assert!(analisar(&parse(&format!("~~{linha}~~")))[0].redacao_historica);
    }
}
