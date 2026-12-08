//! Valor em algarismos × valor por extenso: "R$ 13.000,00 (treze milhões de reais)".
//! Também percentuais: "10% (dez por cento)".

use crate::estrutura::Norma;
use regex::Regex;
use std::collections::HashSet;
use std::sync::LazyLock;

static RE_REAIS: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"R\$\s*([\d.]+(?:[ \u{a0}\u{202f}]\d{3}\b)*)(?:,(\d+))?\s*\(([^()]{3,250})\)").unwrap()
});
static RE_PCT: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"\b(\d{1,3})(?:,(\d+))?\s*%\s*\(([^()]{3,120})\)(?P<unidade>(?i:\s+por\s+cento\b))?").unwrap()
});
static RE_VIRGULA_ESPACADA: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"\b(\d{1,3}),\s+$").unwrap());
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
    let mut tokens = tokens.iter().copied().peekable();
    while let Some(t) = tokens.next() {
        if matches!(t, "e" | "de" | ",") {
            continue;
        }
        if let Some(mut escala) = escala_de(t) {
            // "mil milhões" é uma escala composta, também com coeficiente explícito.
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
            inteiro.checked_mul(10i64.checked_pow(escala)?)?.checked_add(fracao)?
        };
        Some(Self { unidades, escala })
    }

    fn ler(inteiro: i64, fracao: &str) -> Option<Self> {
        let fracao = fracao.trim_end_matches('0');
        Self::novo(inteiro, if fracao.is_empty() { 0 } else { fracao.parse().ok()? }, fracao.len() as u32)
    }

    #[cfg(test)]
    fn em_centesimos(self) -> Option<i64> {
        self.unidades.checked_mul(10i64.checked_pow(2u32.checked_sub(self.escala)?)?)
    }

    pub fn formatar(self, reais: bool) -> String {
        let digitos = self.unidades.to_string();
        let escala = self.escala as usize;
        let preenchido = format!("{digitos:0>largura$}", largura = escala + 1);
        let (inteiro, fracao) = preenchido.split_at(preenchido.len() - escala);
        let fracao = format!("{fracao:0<2}");
        if reais {
            let inteiro = inteiro.parse::<i64>().expect("parte inteira decimal");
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

/// Valor preferido e leitura alternativa quando o texto omite a unidade dos reais.
fn reais_extenso(s: &str) -> Option<(Decimal, Option<Decimal>)> {
    let t = tokens(s);
    let t: Vec<&str> = t.iter().map(String::as_str).collect();
    let t = aparar_pontuacao(&t);
    let pos_real = t.iter().position(|w| *w == "reais" || *w == "real");
    let pos_cent = t.iter().position(|w| *w == "centavos" || *w == "centavo");
    let (r, c, escala, alternativa) = match (pos_real, pos_cent) {
        (Some(pr), Some(pc)) if pc > pr && pc + 1 == t.len() => {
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
            // "setecentos e vinte mil e um centavo": reais sem a palavra "reais".
            // Só separa se o lado dos reais tem escala (mil/milhão/bilhão/trilhão).
            // "cento e cinquenta centavos" é 150 centavos, não 100 reais e 50.
            let antes = &t[..pc];
            let corte = (0..antes.len()).rev().filter(|&k| antes[k] == "e").find_map(|k| {
                let esquerda = &antes[..k];
                let (r, c) = (numero(esquerda)?, numero(&antes[k + 1..])?);
                (tem_escala(esquerda) && r > 0 && c < 100).then_some((r, c))
            });
            let centavos = numero(antes).and_then(|c| Decimal::novo(0, c, 2));
            match corte {
                Some((r, c)) => (r, c, 2, centavos),
                None => return Some((centavos?, None)),
            }
        }
        _ => return None,
    };
    r.checked_mul(100)?;
    Some((Decimal::novo(r, c, escala)?, alternativa))
}

fn aparar_pontuacao<'a, 's>(t: &'a [&'s str]) -> &'a [&'s str] {
    let fim = t.iter().rposition(|w| *w != ",").map_or(0, |i| i + 1);
    &t[..fim]
}

/// Parte depois de "vírgula": "cinco" (5, 1), "zero cinco" (5, 2).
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
    let d = numero(&dec[i..])?;
    if d >= 100 {
        return None;
    }
    let digitos = if d < 10 { 1 } else { 2 };
    Some((d, zeros + digitos))
}

fn pct_extenso(s: &str, unidade_fora: bool) -> Option<Decimal> {
    let t = tokens(s);
    let t: Vec<&str> = t.iter().map(String::as_str).collect();
    let t = aparar_pontuacao(&t);
    let (p, fim) = (0..t.len()).find_map(|p| match &t[p..] {
        ["por", "cento", ..] => Some((p, p + 2)),
        ["porcento", ..] => Some((p, p + 1)),
        _ => None,
    }).or_else(|| unidade_fora.then_some((t.len(), t.len())))?;
    let corpo = &t[..p];
    let virgula = corpo.iter().position(|w| matches!(*w, "vírgula" | "virgula"));
    let resto = &t[fim..];
    let (inteiro, (fracao, escala)) = match (virgula, resto) {
        (None, ["vírgula" | "virgula", dec @ ..]) => (numero(corpo)?, casas_decimais(dec)?),
        (_, resto) if resto.iter().any(|w| *w != ",") => return None,
        (Some(v), _) => (numero(&corpo[..v])?, casas_decimais(&corpo[v + 1..])?),
        (None, _) if matches!(corpo, [.., "e", "meio" | "meios"]) => (numero(&corpo[..corpo.len() - 2])?, (5, 1)),
        (None, _) => {
            if let Some(p) = corpo.iter().position(|w| matches!(*w, "inteiro" | "inteiros")) {
                let restante = corpo[p + 1..].strip_prefix(&["e"])?;
                (numero(&corpo[..p])?, fracao_extenso(restante)?)
            } else if let Some(f) = fracao_extenso(corpo) {
                (0, f)
            } else {
                (numero(corpo)?, (0, 0))
            }
        }
    };
    Decimal::novo(inteiro, fracao, escala)
}

#[derive(Debug)]
pub struct Divergencia {
    pub linha: usize,
    pub trecho: String,
    pub algarismos: Decimal,
    pub extenso: Decimal,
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
                (None, Some((a, b))) if b.len() == 2 => (a, Some(b)),
                _ => (bruto, None),
            };
            let Ok(inteiro) = bruto.replace(['.', ' ', '\u{a0}', '\u{202f}'], "").parse::<i64>() else { continue };
            if inteiro.checked_mul(100).is_none() {
                continue;
            }
            let fracao = cent_ponto.or_else(|| c.get(2).map(|m| m.as_str())).unwrap_or("");
            let Some(num) = Decimal::ler(inteiro, fracao) else { continue };
            if let Some((ext, alternativa)) = reais_extenso(&c[3]) {
                if ext != num && alternativa != Some(num) {
                    out.push(Divergencia { linha, trecho: c[0].to_string(), algarismos: num, extenso: ext, tipo: "reais", redacao_historica });
                }
            }
        }
        for c in RE_PCT.captures_iter(s) {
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
                Decimal::novo(inteiro, 5, 1)
            } else {
                let Ok(inteiro) = c[1].parse::<i64>() else { continue };
                Decimal::ler(inteiro, c.get(2).map(|m| m.as_str()).unwrap_or(""))
            };
            let Some(num) = num else { continue };
            let ext_interno = pct_extenso(&c[3], false);
            let extenso = ext_interno.or_else(|| c.name("unidade").and_then(|_| pct_extenso(&c[3], true)));
            if let Some(ext) = extenso {
                // "188, 37%" pode ser um decimal ou o fim de uma remissão seguido de 37%.
                let bate_decimal_espacado = c.get(2).is_none() && prefixo.trim_end().ends_with(',')
                    && RE_VIRGULA_ESPACADA.captures(prefixo)
                        .and_then(|p| Decimal::ler(p[1].parse().ok()?, &c[1])) == Some(ext);
                if ext != num && !bate_decimal_espacado {
                    // A parte já capturada da fração preserva a chave dos achados revisados.
                    let trecho = if ext_interno.is_some() {
                        &s[c.get(0).unwrap().start()..c.get(3).unwrap().end() + 1]
                    } else {
                        &c[0]
                    };
                    out.push(Divergencia { linha, trecho: trecho.to_string(), algarismos: num, extenso: ext, tipo: "percentual", redacao_historica });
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

    fn reais_extenso(s: &str) -> Option<i64> {
        super::reais_extenso(s)?.0.em_centesimos()
    }

    fn pct_extenso(s: &str) -> Option<i64> {
        super::pct_extenso(s, false)?.em_centesimos()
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
        assert_eq!(d[0].extenso.em_centesimos(), Some(111_000_000));
        // federal/br-federal-decreto-1958-03-26-43427.md
        let d = analisar(&parse("12,5 % (dois e meio por cento)"));
        assert_eq!(d[0].extenso.em_centesimos(), Some(250));
        // federal/br-federal-decreto-lei-1946-01-04-8554.md
        assert!(analisar(&parse("quando têm 1 1/2% ( um e meio por cento) sôbre os bens arrecadados")).is_empty());
        // federal/br-federal-decreto-1950-07-24-28412.md, art. 1º, alíneas c e d.
        assert!(analisar(&parse("c) para 6 1/2 % (seis e meio por cento)")).is_empty());
        let d = analisar(&parse("d) para 6 1/2 % (seis por cento)"));
        assert_eq!((d[0].trecho.as_str(), d[0].algarismos.em_centesimos()), ("2 % (seis por cento)", Some(650)));
        assert_eq!(pct_extenso("dois vírgula cinco e meio por cento"), None);
        // federal/br-federal-decreto-1963-02-19-51726.md
        assert_eq!(pct_extenso("doze porcento"), Some(1200));
        assert_eq!(pct_extenso("dois e meios por cento"), Some(250));
        // estaduais/PE/br-pe-norma-62450.md
        assert_eq!(pct_extenso("cento e dez por cento vírgula zero seis"), Some(11_006));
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
        let d = analisar(&parse("0,002% (um milésimo por cento) e R$ 0,0093 (noventa e quatro décimos de milésimos de real) e 31% (trinta) por cento"));
        assert_eq!(d.len(), 3, "{d:?}");
        assert_eq!(d[0].algarismos.formatar(true), "R$ 0,0093");
        assert_eq!(d[0].extenso.formatar(true), "R$ 0,0094");
        assert_eq!(d[1].extenso.formatar(false), "0,001%");
        assert_eq!(d[2].trecho, "31% (trinta) por cento");
    }

    #[test]
    fn sinaliza_extenso_riscado_confirmado_no_acervo() {
        // estaduais/GO/br-go-norma-108381.md
        let linha = "II – FC Variável 2: frequência mensal maior ou igual a 85% (oitenta e seis por cento) e menor que 90% (noventa por cento); e";
        assert!(!analisar(&parse(linha))[0].redacao_historica);
        assert!(analisar(&parse(&format!("~~{linha}~~")))[0].redacao_historica);
    }
}
