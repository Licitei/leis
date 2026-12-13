//! Representação de data gregoriana e conversões com o núcleo formal.

use core::fmt;
use serde::de::{self, Visitor};
use serde::{Deserialize, Deserializer, Serialize, Serializer};

/// Ano mínimo aceito por [`Data::nova`] (formato ISO `YYYY-MM-DD`).
pub const ANO_MIN_ISO: i64 = 1;
/// Ano máximo aceito por [`Data::nova`] (formato ISO `YYYY-MM-DD`).
pub const ANO_MAX_ISO: i64 = 9999;

/// Data gregoriana (`ano`, `mes` em `1..=12`, `dia` em `1..=31`).
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub struct Data {
    /// Ano gregoriano.
    pub ano: i64,
    /// Mês (`1..=12`).
    pub mes: u32,
    /// Dia do mês (`1..=31`).
    pub dia: u32,
}

const fn dois_digitos(a: u8, b: u8) -> Option<u32> {
    if a.is_ascii_digit() && b.is_ascii_digit() {
        Some(((a - b'0') as u32) * 10 + ((b - b'0') as u32))
    } else {
        None
    }
}

const fn quatro_digitos(a: u8, b: u8, c: u8, d: u8) -> Option<i64> {
    let (Some(hi), Some(lo)) = (dois_digitos(a, b), dois_digitos(c, d)) else {
        return None;
    };
    Some((hi as i64) * 100 + (lo as i64))
}

impl Data {
    /// Constrói uma data gregoriana válida no intervalo `0001-01-01`..=`9999-12-31`.
    #[must_use]
    pub const fn nova(ano: i64, mes: u32, dia: u32) -> Option<Self> {
        if ano < ANO_MIN_ISO || ano > ANO_MAX_ISO {
            return None;
        }
        #[expect(
            clippy::cast_possible_truncation,
            clippy::cast_sign_loss,
            reason = "ano verificado em 1..=9999"
        )]
        let ano_u32 = ano as u32;
        if nucleo_legal::data_valida(ano_u32, mes, dia) {
            Some(Self { ano, mes, dia })
        } else {
            None
        }
    }

    /// Faz o parsing estrito de uma string ISO `"YYYY-MM-DD"`.
    #[must_use]
    pub const fn de_iso(texto: &str) -> Option<Self> {
        let &[y0, y1, y2, y3, b'-', m0, m1, b'-', d0, d1] = texto.as_bytes() else {
            return None;
        };
        let (Some(ano), Some(mes), Some(dia)) = (
            quatro_digitos(y0, y1, y2, y3),
            dois_digitos(m0, m1),
            dois_digitos(d0, d1),
        ) else {
            return None;
        };
        Self::nova(ano, mes, dia)
    }

    /// Formata a data no padrão ISO `"YYYY-MM-DD"`.
    #[must_use]
    pub fn para_iso(self) -> String {
        format!("{:04}-{:02}-{:02}", self.ano, self.mes, self.dia)
    }

    /// Número de dias desde `1970-01-01` (via [`nucleo_legal::dias`]).
    #[must_use]
    pub const fn para_dias(self) -> i64 {
        nucleo_legal::dias(self.ano, self.mes as i64, self.dia as i64)
    }

    /// Converte dias desde `1970-01-01` para data civil (algoritmo de Howard Hinnant).
    #[must_use]
    pub const fn de_dias(z: i64) -> Self {
        let z_deslocado = z + 719_468;
        let era = nucleo_legal::div_euclid(z_deslocado, 146_097);
        let doe = z_deslocado - era * 146_097;
        let yoe = (doe - doe / 1460 + doe / 36_524 - doe / 146_096) / 365;
        let doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
        let mp = (5 * doy + 2) / 153;
        let d = doy - (153 * mp + 2) / 5 + 1;
        let m = if mp < 10 { mp + 3 } else { mp - 9 };
        let ano = if m <= 2 {
            yoe + era * 400 + 1
        } else {
            yoe + era * 400
        };
        #[expect(
            clippy::cast_possible_truncation,
            clippy::cast_sign_loss,
            reason = "m em 1..=12 e d em 1..=31 pelo algoritmo civil-from-days de Hinnant"
        )]
        Self {
            ano,
            mes: m as u32,
            dia: d as u32,
        }
    }

    /// Soma `delta` dias à data, garantindo resultado válido em `0001..=9999`.
    #[must_use]
    pub const fn somar_dias(self, delta: i64) -> Option<Self> {
        let Some(z) = self.para_dias().checked_add(delta) else {
            return None;
        };
        let d = Self::de_dias(z);
        Self::nova(d.ano, d.mes, d.dia)
    }

    /// Dia da semana: `0` = segunda .. `5` = sábado, `6` = domingo (via [`nucleo_legal::dia_semana`]).
    #[must_use]
    pub const fn dia_semana(self) -> u8 {
        let w = nucleo_legal::dia_semana(self.para_dias());
        #[expect(
            clippy::cast_possible_truncation,
            clippy::cast_sign_loss,
            reason = "nucleo_legal::dia_semana retorna sempre 0..=6"
        )]
        {
            w as u8
        }
    }

    /// Retorna `true` se a data cai em sábado (`5`) ou domingo (`6`).
    #[must_use]
    pub const fn eh_fim_de_semana(self) -> bool {
        let ds = self.dia_semana();
        ds == 5 || ds == 6
    }
}

impl fmt::Display for Data {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{:04}-{:02}-{:02}", self.ano, self.mes, self.dia)
    }
}

impl Serialize for Data {
    fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        serializer.serialize_str(&self.para_iso())
    }
}

struct DataVisitor;

impl Visitor<'_> for DataVisitor {
    type Value = Data;

    fn expecting(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str("uma data ISO no formato YYYY-MM-DD")
    }

    fn visit_str<E: de::Error>(self, v: &str) -> Result<Self::Value, E> {
        Data::de_iso(v)
            .ok_or_else(|| E::invalid_value(de::Unexpected::Str(v), &"data gregoriana YYYY-MM-DD"))
    }
}

impl<'de> Deserialize<'de> for Data {
    fn deserialize<D: Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        deserializer.deserialize_str(DataVisitor)
    }
}

#[cfg(kani)]
mod provas {
    use super::*;

    #[kani::proof]
    #[kani::solver(cadical)]
    fn de_dias_ida_e_volta() {
        let a: i64 = kani::any();
        let m: u32 = kani::any();
        let d: u32 = kani::any();
        kani::assume((1900..=2200).contains(&a));
        kani::assume((1..=12).contains(&m) && (1..=31).contains(&d));
        if let Some(data) = Data::nova(a, m, d) {
            assert_eq!(Data::de_dias(data.para_dias()), data);
        }
    }

    #[kani::proof]
    #[kani::solver(cadical)]
    fn dias_de_dias_ida_e_volta() {
        let z: i64 = kani::any();
        let min = nucleo_legal::dias(1900, 1, 1);
        let max = nucleo_legal::dias(2200, 12, 31);
        kani::assume((min..=max).contains(&z));
        let data = Data::de_dias(z);
        assert_eq!(data.para_dias(), z);
        assert!(Data::nova(data.ano, data.mes, data.dia).is_some());
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parse_e_formatacao_iso() {
        let d = Data::de_iso("2026-04-05").expect("data válida");
        assert_eq!(
            d,
            Data {
                ano: 2026,
                mes: 4,
                dia: 5
            }
        );
        assert_eq!(d.para_iso(), "2026-04-05");
        assert_eq!(d.to_string(), "2026-04-05");

        assert!(Data::de_iso("2024-02-29").is_some());
        assert!(Data::de_iso("2025-02-29").is_none());
        assert!(Data::de_iso("2025-04-31").is_none());
        assert!(Data::de_iso("2025-13-01").is_none());
        assert!(Data::de_iso("2025-00-10").is_none());
        assert!(Data::de_iso("2025-01-00").is_none());
        assert!(Data::de_iso("0000-01-01").is_none());
        assert!(Data::de_iso("2025/01/01").is_none());
        assert!(Data::de_iso("2025-1-1").is_none());
        assert!(Data::de_iso("abcd-01-01").is_none());
    }

    #[test]
    fn dias_e_dia_semana() {
        let epoch = Data::nova(1970, 1, 1).expect("epoch");
        assert_eq!(epoch.para_dias(), 0);
        assert_eq!(Data::de_dias(0), epoch);
        assert_eq!(epoch.dia_semana(), 3); // quinta-feira
        assert!(!epoch.eh_fim_de_semana());

        let sabado = Data::nova(2026, 4, 4).expect("sábado");
        let domingo = Data::nova(2026, 4, 5).expect("domingo");
        let segunda = Data::nova(2026, 4, 6).expect("segunda");
        assert_eq!(sabado.dia_semana(), 5);
        assert_eq!(domingo.dia_semana(), 6);
        assert_eq!(segunda.dia_semana(), 0);
        assert!(sabado.eh_fim_de_semana());
        assert!(domingo.eh_fim_de_semana());
        assert!(!segunda.eh_fim_de_semana());
    }

    #[test]
    fn serde_como_string_iso() {
        let d = Data::nova(2026, 11, 20).expect("data");
        let json = serde_json::to_string(&d).expect("serializa");
        assert_eq!(json, "\"2026-11-20\"");
        let lido: Data = serde_json::from_str(&json).expect("desserializa");
        assert_eq!(lido, d);
        assert!(serde_json::from_str::<Data>("\"2025-02-29\"").is_err());
    }
}
