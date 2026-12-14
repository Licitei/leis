//! Cálculo da Páscoa gregoriana pelo algoritmo anônimo (Meeus-Jones-Butcher).

use crate::data::Data;

/// Primeiro ano gregoriano suportado pelo algoritmo da Páscoa (`1583`, após a reforma de 1582).
pub const ANO_PASCOA_MIN: i64 = nucleo_legal::ANO_PASCOA_MIN;
/// Último ano suportado por [`pascoa_gregoriana`].
pub const ANO_PASCOA_MAX: i64 = nucleo_legal::ANO_PASCOA_MAX;

/// Calcula o Domingo de Páscoa no calendário gregoriano para `ano` em `1583..=4099`
/// (via [`nucleo_legal::pascoa_gregoriana`]).
#[must_use]
pub const fn pascoa_gregoriana(ano: i64) -> Option<Data> {
    let Some((a, mes, dia)) = nucleo_legal::pascoa_gregoriana(ano) else {
        return None;
    };
    Data::nova(a, mes, dia)
}

/// Retorna a data do Domingo de Páscoa em dias desde `1970-01-01` para `ano` em `1583..=4099`
/// (via [`nucleo_legal::pascoa_dias`]).
#[must_use]
pub const fn pascoa_dias(ano: i64) -> Option<i64> {
    nucleo_legal::pascoa_dias(ano)
}

#[cfg(kani)]
mod provas {
    use super::*;

    #[kani::proof]
    #[kani::solver(cadical)]
    fn pascoa_gregoriana_valida_e_domingo() {
        let ano: i64 = kani::any();
        kani::assume((1583..=2200).contains(&ano));
        let pascoa = pascoa_gregoriana(ano);
        assert!(pascoa.is_some());
        if let Some(d) = pascoa {
            assert_eq!(d.ano, ano);
            assert!(d.mes == 3 || d.mes == 4);
            if d.mes == 3 {
                assert!((22..=31).contains(&d.dia));
            } else {
                assert!((1..=25).contains(&d.dia));
            }
            assert_eq!(d.dia_semana(), 6);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn pascoas_historicas_2015_a_2026() {
        let esperadas = [
            (2015, "2015-04-05"),
            (2016, "2016-03-27"),
            (2017, "2017-04-16"),
            (2018, "2018-04-01"),
            (2019, "2019-04-21"),
            (2020, "2020-04-12"),
            (2021, "2021-04-04"),
            (2022, "2022-04-17"),
            (2023, "2023-04-09"),
            (2024, "2024-03-31"),
            (2025, "2025-04-20"),
            (2026, "2026-04-05"),
        ];
        for (ano, iso) in esperadas {
            let p = pascoa_gregoriana(ano).expect("ano na faixa gregoriana");
            assert_eq!(p.para_iso(), iso);
            assert_eq!(p.dia_semana(), 6);
            assert_eq!(pascoa_dias(ano), Some(p.para_dias()));
        }
    }

    #[test]
    fn limites_de_ano() {
        assert!(pascoa_gregoriana(1582).is_none());
        assert!(pascoa_gregoriana(1583).is_some());
        assert!(pascoa_gregoriana(4099).is_some());
        assert!(pascoa_gregoriana(4100).is_none());
    }

    #[test]
    fn datas_moveis_derivadas_2026() {
        let p = pascoa_dias(2026).expect("2026");
        // Carnaval (terça-feira, -47 dias): 2026-02-17
        assert_eq!(Data::de_dias(p - 47).para_iso(), "2026-02-17");
        // Sexta-feira Santa (-2 dias): 2026-04-03
        assert_eq!(Data::de_dias(p - 2).para_iso(), "2026-04-03");
        // Corpus Christi (+60 dias): 2026-06-04
        assert_eq!(Data::de_dias(p + 60).para_iso(), "2026-06-04");
    }
}
