//! Núcleo de calendário e vigência compartilhado pelo verificador.
//!
//! Este arquivo é a entrada do Charon/Aeneas: `../lean-aeneas/gerar.py`
//! traduz cada função para `../lean-aeneas/NucleoLegal.lean`, e
//! `../lean-aeneas/Refinamento.lean` prova que a tradução coincide com as
//! definições escritas à mão em `../lean/Formal` (`Nucleo`, `Lindb`) e não
//! sofre overflow nas faixas indicadas em cada função.
//!
//! Restrições para o Aeneas: só inteiros, `bool`, `Option` e tuplas; sem
//! `std`, sem closures e sem métodos da biblioteca padrão que o Aeneas não
//! modela (`div_euclid`, `rem_euclid`, `is_none_or`).
#![no_std]

/// Primeiro ano aceito pelo verificador ao ler datas do acervo.
pub const ANO_MIN: i64 = 1500;
/// Ano limite (exclusivo) aceito pelo verificador ao ler datas do acervo.
pub const ANO_MAX: i64 = 2200;

/// Mesmo algoritmo de `i64::div_euclid`, escrito com `/` e `%` porque o
/// Aeneas não modela o método.
///
/// `Refinamento.div_euclid_spec`: igual a `Int.ediv` e sem overflow para todo
/// `a` e todo `b > 0`. O Kani (`../src/nucleo.rs`) confere a igualdade com a
/// biblioteca padrão para todo `a: i64` nos divisores constantes do núcleo
/// (7, 12 e 400) e numa faixa limitada de pares arbitrários; as faixas
/// exatas ficam na docstring das harnesses e em `../EXPERIMENTOS.md`.
#[must_use]
#[expect(
    clippy::arithmetic_side_effects,
    clippy::integer_division,
    clippy::modulo_arithmetic,
    reason = "sem overflow para b > 0: Refinamento.div_euclid_spec"
)]
pub const fn div_euclid(a: i64, b: i64) -> i64 {
    let q = a / b;
    if a % b < 0 {
        if b > 0 {
            q - 1
        } else {
            q + 1
        }
    } else {
        q
    }
}

/// Mesmo algoritmo de `i64::rem_euclid`, escrito com `%`.
///
/// `Refinamento.rem_euclid_spec`: igual a `Int.emod` para todo `a` e todo `b > 0`.
#[must_use]
#[expect(
    clippy::arithmetic_side_effects,
    clippy::modulo_arithmetic,
    reason = "sem overflow para b > 0: Refinamento.rem_euclid_spec"
)]
pub const fn rem_euclid(a: i64, b: i64) -> i64 {
    let r = a % b;
    if r < 0 {
        if b < 0 {
            r - b
        } else {
            r + b
        }
    } else {
        r
    }
}

/// Ano bissexto no calendário gregoriano.
///
/// `Refinamento.bissexto_spec`: igual a `Formal.Nucleo.bissexto` para todo `u32`.
#[must_use]
pub const fn bissexto(a: u32) -> bool {
    (a.is_multiple_of(4) && !a.is_multiple_of(100)) || a.is_multiple_of(400)
}

/// Dias do mês `m` do ano `a`; 0 para mês fora de 1..=12.
///
/// `Refinamento.dias_no_mes_spec`: igual a `Formal.Nucleo.diasNoMes` para todo
/// par de `u32`.
#[must_use]
pub const fn dias_no_mes(a: u32, m: u32) -> u32 {
    match m {
        1 | 3 | 5 | 7 | 8 | 10 | 12 => 31,
        4 | 6 | 9 | 11 => 30,
        2 => {
            if bissexto(a) {
                29
            } else {
                28
            }
        }
        _ => 0,
    }
}

/// Data existente no calendário (dia entre 1 e o último dia do mês).
#[must_use]
pub const fn data_valida(a: u32, m: u32, d: u32) -> bool {
    d >= 1 && d <= dias_no_mes(a, m)
}

/// Número de dias desde 1970-01-01 (calendário gregoriano proléptico).
///
/// `Refinamento.dias_spec`: igual a `Formal.Nucleo.diasNucleo` e sem overflow
/// para mês em 1..=12, dia em 1..=31 e `|a| ≤ 2^40`.
#[must_use]
#[expect(
    clippy::arithmetic_side_effects,
    clippy::integer_division,
    clippy::modulo_arithmetic,
    reason = "sem overflow para |a| ≤ 2^40, mês e dia em faixa: Refinamento.dias_spec"
)]
pub const fn dias(a: i64, m: i64, d: i64) -> i64 {
    let a = if m <= 2 { a - 1 } else { a };
    let era = div_euclid(a, 400);
    let yoe = a - era * 400;
    let mp = (m + 9) % 12;
    let doy = (153 * mp + 2) / 5 + d - 1;
    let doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
    era * 146_097 + doe - 719_468
}

/// Soma de meses pela regra da Lei 810/1949 (art. 2º): sem dia
/// correspondente no mês de chegada, o prazo vence no primeiro dia do mês
/// seguinte.
///
/// `Refinamento.somar_meses_spec`: igual a `Formal.Nucleo.somarMesesLei810` e
/// sem overflow para mês em 1..=12, `0 ≤ a ≤ 2^30`, `|meses| ≤ 2^30` e ano de
/// chegada não negativo. `Refinamento.somar_meses_segue_lei810_nao_art183par3`
/// registra que esta não é a regra do art. 183, § 3º, da Lei 14.133/2021.
#[must_use]
#[expect(
    clippy::arithmetic_side_effects,
    clippy::as_conversions,
    clippy::cast_possible_truncation,
    clippy::cast_sign_loss,
    reason = "ano de chegada em 0..2^32 e mês em 1..=12 sob as hipóteses de \
              Refinamento.somar_meses_spec; fora delas `as u32` dá a volta"
)]
pub const fn somar_meses(a: i64, m: i64, d: i64, meses: i64) -> (i64, i64, i64) {
    let total = (a * 12 + (m - 1)) + meses;
    let na = div_euclid(total, 12);
    let nm = rem_euclid(total, 12) + 1;
    if d <= dias_no_mes(na as u32, nm as u32) as i64 {
        (na, nm, d)
    } else if nm == 12 {
        (na + 1, 1, 1)
    } else {
        (na, nm + 1, 1)
    }
}

/// Primeiro dia do `meses`-ésimo mês subsequente ao mês `(a, m)` (como na
/// LC 214/2025, art. 544, I: "primeiro dia do quarto mês subsequente ao da sua
/// publicação").
///
/// `Refinamento.primeiro_dia_mes_subsequente_spec`: igual a
/// `Formal.Nucleo.primeiroDiaMesSubsequente` e sem overflow para mês em
/// `1..=12`, `0 ≤ a ≤ 2^30` e `|meses| ≤ 2^30`.
#[must_use]
#[expect(
    clippy::arithmetic_side_effects,
    reason = "sem overflow sob as hipóteses de Refinamento.primeiro_dia_mes_subsequente_spec"
)]
pub const fn primeiro_dia_mes_subsequente(a: i64, m: i64, meses: i64) -> (i64, i64, i64) {
    let total = (a * 12 + (m - 1)) + meses;
    let na = div_euclid(total, 12);
    let nm = rem_euclid(total, 12) + 1;
    (na, nm, 1)
}

/// Início da vigência após vacatio em dias (LC 95/1998, art. 8º, § 1º).
///
/// `Refinamento.vacatio_dias_spec`: igual a `Formal.Lindb.inicioVigenciaVacatio`
/// sempre que a soma cabe em `i64`.
#[must_use]
#[expect(
    clippy::arithmetic_side_effects,
    reason = "sem overflow quando a soma cabe em i64: Refinamento.vacatio_dias_spec"
)]
pub const fn vacatio_dias(publicacao: i64, prazo_dias: i64) -> i64 {
    publicacao + prazo_dias
}

/// `inicio <= dia < fim`, com `fim` ausente significando sem termo.
///
/// `Refinamento.em_intervalo_half_open_versaoVigenteEm`: decide o mesmo que
/// `Formal.Nucleo.versaoVigenteEm` para versão já publicada.
#[must_use]
pub const fn em_intervalo_half_open(inicio: i64, fim: Option<i64>, dia: i64) -> bool {
    dia >= inicio
        && match fim {
            None => true,
            Some(f) => dia < f,
        }
}

/// Decide se um dispositivo está vigente em `dia` (`vigencia_inicio <= dia < vigencia_fim`)
/// **e** já iniciou a produção de efeitos (`efeitos_inicio <= dia`, quando presente;
/// ausente significa produção de efeitos coincidente com a vigência).
///
/// `Refinamento.produz_efeitos_em_spec`: igual a `Formal.Nucleo.produzEfeitosEm`
/// para quaisquer entradas `i64`.
#[must_use]
pub const fn produz_efeitos_em(
    vigencia_inicio: i64,
    vigencia_fim: Option<i64>,
    efeitos_inicio: Option<i64>,
    dia: i64,
) -> bool {
    em_intervalo_half_open(vigencia_inicio, vigencia_fim, dia)
        && match efeitos_inicio {
            None => true,
            Some(e) => dia >= e,
        }
}

/// Extremo opcional de um intervalo inteiro: `Some((limite, inclusivo))` ou `None` (ilimitado).
pub type Lado = Option<(i64, bool)>;

/// Qual extremo do intervalo um [`Lado`] limita.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Extremo {
    /// Limite inferior do intervalo (`x >= v` ou `x > v`).
    Inferior,
    /// Limite superior do intervalo (`x <= v` ou `x < v`).
    Superior,
}

/// Retorna o mais restritivo entre dois limites do mesmo extremo.
///
/// `Refinamento.mais_restritivo_spec`: coincide com `Formal.Nucleo.maisRestritivo`.
#[must_use]
pub const fn mais_restritivo(a: Lado, b: Lado, extremo: Extremo) -> Lado {
    match (a, b) {
        (None, x) | (x, None) => x,
        (Some(x), Some(y)) => {
            let x_ganha = match extremo {
                Extremo::Inferior => x.0 > y.0 || (x.0 == y.0 && !x.1),
                Extremo::Superior => x.0 < y.0 || (x.0 == y.0 && !x.1),
            };
            Some(if x_ganha { x } else { y })
        }
    }
}

/// Verifica se `x` satisfaz o limite `l` no extremo indicado.
///
/// `Refinamento.satisfaz_spec`: coincide com `Formal.Nucleo.satisfaz`.
#[must_use]
pub const fn satisfaz(x: i64, l: Lado, extremo: Extremo) -> bool {
    match (l, extremo) {
        (None, _) => true,
        (Some((v, true)), Extremo::Inferior) => x >= v,
        (Some((v, true)), Extremo::Superior) => x <= v,
        (Some((v, false)), Extremo::Inferior) => x > v,
        (Some((v, false)), Extremo::Superior) => x < v,
    }
}

/// Verifica se `x` pertence ao intervalo definido por `min` e `max`.
///
/// `Refinamento.satisfaz_intervalo_spec`: coincide com `Formal.Nucleo.satisfazIntervalo`.
#[must_use]
pub const fn satisfaz_intervalo(x: i64, min: Lado, max: Lado) -> bool {
    satisfaz(x, min, Extremo::Inferior) && satisfaz(x, max, Extremo::Superior)
}

/// Decide se o intervalo `[min, max]` não contém nenhum inteiro.
///
/// `Refinamento.intervalo_vazio_spec`: coincide com `Formal.Nucleo.intervaloVazio`
/// para todo par de limites `i64` sem overflow.
#[must_use]
#[expect(
    clippy::arithmetic_side_effects,
    reason = "a + 1 só é avaliado quando a < b <= i64::MAX: Refinamento.intervalo_vazio_spec"
)]
pub const fn intervalo_vazio(min: Lado, max: Lado) -> bool {
    match (min, max) {
        (Some((a, true)), Some((b, true))) => a > b,
        (Some((a, true)), Some((b, false))) | (Some((a, false)), Some((b, true))) => a >= b,
        (Some((a, false)), Some((b, false))) => a >= b || a + 1 == b,
        _ => false,
    }
}

/// Calcula a interseção fechada `(lo, hi)` de dois intervalos quando ambos os
/// extremos combinados são finitos e não vazios.
///
/// `Refinamento.intervalo_intersecao_spec`: coincide com
/// `Formal.Nucleo.intervaloIntersecao` sob as hipóteses de fronteira em `i64`.
#[must_use]
#[expect(
    clippy::arithmetic_side_effects,
    reason = "lo_raw != i64::MAX e hi_raw != i64::MIN verificados antes de +/- 1"
)]
pub const fn intervalo_intersecao(
    min_a: Lado,
    max_a: Lado,
    min_b: Lado,
    max_b: Lado,
) -> Option<(i64, i64)> {
    let (lo_raw, inc_lo) = match mais_restritivo(min_a, min_b, Extremo::Inferior) {
        Some(v) => v,
        None => return None,
    };
    let (hi_raw, inc_hi) = match mais_restritivo(max_a, max_b, Extremo::Superior) {
        Some(v) => v,
        None => return None,
    };
    let lo = if inc_lo {
        lo_raw
    } else if lo_raw == i64::MAX {
        return None;
    } else {
        lo_raw + 1
    };
    let hi = if inc_hi {
        hi_raw
    } else if hi_raw == i64::MIN {
        return None;
    } else {
        hi_raw - 1
    };
    if lo <= hi {
        Some((lo, hi))
    } else {
        None
    }
}

/// Calcula a lacuna fechada `(lo, hi)` entre o limite superior `max_a` de uma
/// faixa e o limite inferior `min_b` da faixa seguinte.
///
/// `Refinamento.intervalo_buraco_spec`: coincide com `Formal.Nucleo.intervaloBuraco`
/// sob as hipóteses de fronteira em `i64`.
#[must_use]
#[expect(
    clippy::arithmetic_side_effects,
    reason = "v != i64::MAX e v != i64::MIN verificados antes de +/- 1"
)]
pub const fn intervalo_buraco(max_a: Lado, min_b: Lado) -> Option<(i64, i64)> {
    let lo = match max_a {
        Some((v, true)) => {
            if v == i64::MAX {
                return None;
            }
            v + 1
        }
        Some((v, false)) => v,
        None => return None,
    };
    let hi = match min_b {
        Some((v, true)) => {
            if v == i64::MIN {
                return None;
            }
            v - 1
        }
        Some((v, false)) => v,
        None => return None,
    };
    if lo <= hi {
        Some((lo, hi))
    } else {
        None
    }
}

/// Dia da semana de `z` (dias desde 1970-01-01): 0 = segunda .. 5 = sábado, 6 = domingo.
///
/// `Refinamento.dia_semana_spec`: igual a `Formal.Nucleo.diaSemana` para `z <= i64::MAX - 3`.
#[must_use]
#[expect(
    clippy::arithmetic_side_effects,
    reason = "sem overflow para z <= i64::MAX - 3: Refinamento.dia_semana_spec"
)]
pub const fn dia_semana(z: i64) -> i64 {
    rem_euclid(z + 3, 7)
}

/// Prorroga `z` para a segunda-feira seguinte se cair em sábado (5) ou domingo (6)
/// (Lei 14.133/2021, art. 183, § 2º, considerando apenas fins de semana).
///
/// `Refinamento.proximo_dia_util_fds_spec`: igual a `Formal.Nucleo.proximoDiaUtilFds`.
#[must_use]
#[expect(
    clippy::arithmetic_side_effects,
    reason = "sem overflow para z <= i64::MAX - 3: Refinamento.proximo_dia_util_fds_spec"
)]
pub const fn proximo_dia_util_fds(z: i64) -> i64 {
    let w = dia_semana(z);
    if w == 5 {
        z + 2
    } else if w == 6 {
        z + 1
    } else {
        z
    }
}

/// Vencimento em dias corridos (Lei 14.133/2021, art. 183, caput, I e § 2º):
/// exclui o dia do começo, inclui o do vencimento (`inicio + prazo_dias`) e
/// prorroga sábado/domingo para segunda-feira.
///
/// `Refinamento.prazo_corrido_fds_spec`: igual a `Formal.Nucleo.prazoCorridoFds`.
#[must_use]
#[expect(
    clippy::arithmetic_side_effects,
    reason = "sem overflow sob as hipóteses de Refinamento.prazo_corrido_fds_spec"
)]
pub const fn prazo_corrido_fds(inicio: i64, prazo_dias: i64) -> i64 {
    proximo_dia_util_fds(inicio + prazo_dias)
}
