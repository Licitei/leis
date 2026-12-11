//! Aritmética pura do verificador. Calendário e vigência vêm de
//! `nucleo-legal`, cuja tradução para Lean pelo Aeneas é provada igual a
//! `lean/Formal/Nucleo.lean` e `lean/Formal/Lindb.lean` (ver
//! `lean-aeneas/Refinamento.lean`).

#[cfg(kani)]
use nucleo_legal::{bissexto, dias_no_mes, satisfaz, Lado};
pub use nucleo_legal::{
    data_valida, dias, em_intervalo_half_open, intervalo_buraco, intervalo_intersecao,
    intervalo_vazio, mais_restritivo, primeiro_dia_mes_subsequente, produz_efeitos_em,
    satisfaz_intervalo, somar_meses, vacatio_dias, Extremo, ANO_MAX, ANO_MIN,
};

pub const fn civil(z: i64) -> (i64, i64, i64) {
    let z = z + 719_468;
    let era = z.div_euclid(146_097);
    let doe = z - era * 146_097;
    let yoe = (doe - doe / 1460 + doe / 36_524 - doe / 146_096) / 365;
    let doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    let mp = (5 * doy + 2) / 153;
    let d = doy - (153 * mp + 2) / 5 + 1;
    let m = if mp < 10 { mp + 3 } else { mp - 9 };
    (
        if m <= 2 {
            yoe + era * 400 + 1
        } else {
            yoe + era * 400
        },
        m,
        d,
    )
}

const fn valor_romano(c: u8) -> Option<u32> {
    match c {
        b'I' => Some(1),
        b'V' => Some(5),
        b'X' => Some(10),
        b'L' => Some(50),
        b'C' => Some(100),
        b'D' => Some(500),
        b'M' => Some(1000),
        _ => None,
    }
}

const ROMANO_MAX: u32 = 3999;
const ROMANO_BUF: usize = 15;

pub fn para_romano_buf(mut n: u32, buf: &mut [u8; ROMANO_BUF]) -> usize {
    const T: [(u32, &[u8]); 13] = [
        (1000, b"M"),
        (900, b"CM"),
        (500, b"D"),
        (400, b"CD"),
        (100, b"C"),
        (90, b"XC"),
        (50, b"L"),
        (40, b"XL"),
        (10, b"X"),
        (9, b"IX"),
        (5, b"V"),
        (4, b"IV"),
        (1, b"I"),
    ];
    if n > ROMANO_MAX {
        return 0;
    }
    let mut k = 0;
    for (v, r) in T {
        for _ in 0..3 {
            if n < v {
                break;
            }
            buf[k..k + r.len()].copy_from_slice(r);
            k += r.len();
            n -= v;
        }
    }
    k
}

pub fn romano_bytes(s: &[u8]) -> Option<u32> {
    if s.is_empty() || s.len() > ROMANO_BUF {
        return None;
    }
    let (mut total, mut prev) = (0i64, 0i64);
    let mut i = s.len();
    while i > 0 {
        i -= 1;
        let v = i64::from(valor_romano(s[i])?);
        if v < prev {
            total -= v;
        } else {
            total += v;
        }
        if v > prev {
            prev = v;
        }
    }
    let n = u32::try_from(total)
        .ok()
        .filter(|&n| n > 0 && n <= ROMANO_MAX)?;
    let mut buf = [0; ROMANO_BUF];
    let k = para_romano_buf(n, &mut buf);
    (&buf[..k] == s).then_some(n)
}

pub fn romano(s: &str) -> Option<u32> {
    romano_bytes(s.as_bytes())
}

pub const fn escalar_centimos(inteiro: i64, centimos: i64, escala: i64) -> Option<i64> {
    if inteiro < 0 || centimos < 0 || centimos >= 100 || escala < 1 {
        return None;
    }
    let Some(base) = inteiro.checked_mul(100) else {
        return None;
    };
    let Some(total) = base.checked_add(centimos) else {
        return None;
    };
    total.checked_mul(escala)
}

fn centimos_digitos(mut valor: u64, saida: &mut [u8; 29]) -> usize {
    let mut inicio = saida.len() - 3;
    saida[inicio + 2] = b'0' + (valor % 10) as u8;
    valor /= 10;
    saida[inicio + 1] = b'0' + (valor % 10) as u8;
    valor /= 10;
    saida[inicio] = b',';
    for grupo in 0..6 {
        if grupo != 0 {
            inicio -= 1;
            saida[inicio] = b'.';
        }
        for _ in 0..3 {
            inicio -= 1;
            saida[inicio] = b'0' + (valor % 10) as u8;
            valor /= 10;
            if valor == 0 {
                break;
            }
        }
        if valor == 0 {
            break;
        }
    }
    inicio
}

pub fn formatar_reais(v: i64) -> String {
    let mut digitos = [0; 29];
    let inicio = reais_bytes(v, &mut digitos);
    digitos[inicio..].iter().map(|&b| char::from(b)).collect()
}

fn reais_bytes(v: i64, saida: &mut [u8; 29]) -> usize {
    let mut inicio = centimos_digitos(v.unsigned_abs(), saida);
    let prefixo: &[u8] = if v < 0 { b"-R$ " } else { b"R$ " };
    inicio -= prefixo.len();
    saida[inicio..inicio + prefixo.len()].copy_from_slice(prefixo);
    inicio
}

pub fn formatar_decimal_br(v: i64) -> String {
    let mut digitos = [0; 29];
    let (inicio, fim) = decimal_br_bytes(v, &mut digitos);
    digitos[inicio..fim]
        .iter()
        .map(|&b| char::from(b))
        .collect()
}

fn decimal_br_bytes(v: i64, saida: &mut [u8; 29]) -> (usize, usize) {
    let mut inicio = centimos_digitos(v.unsigned_abs(), saida);
    if v < 0 {
        inicio -= 1;
        saida[inicio] = b'-';
    }
    let len = saida.len();
    let fim = if saida[len - 2] == b'0' && saida[len - 1] == b'0' {
        len - 3
    } else if saida[len - 1] == b'0' {
        len - 1
    } else {
        len
    };
    (inicio, fim)
}

pub const fn somar_meses_dia(z: i64, meses: i64) -> i64 {
    let (a, m, d) = civil(z);
    let (a, m, d) = somar_meses(a, m, d, meses);
    dias(a, m, d)
}

pub const fn inicio_apos_meses_dia(z: i64, meses: i64) -> i64 {
    somar_meses_dia(z, meses) + 1
}

pub const fn inicio_apos_anos_dia(z: i64, anos: i64) -> i64 {
    inicio_apos_meses_dia(z, anos * 12)
}

pub const fn primeiro_dia_mes_subsequente_dia(z: i64, meses: i64) -> i64 {
    let (a, m, _) = civil(z);
    let (na, nm, nd) = primeiro_dia_mes_subsequente(a, m, meses);
    dias(na, nm, nd)
}

pub fn iso(z: i64) -> String {
    let (a, m, d) = civil(z);
    format!("{a:04}-{m:02}-{d:02}")
}

#[cfg(kani)]
mod provas {
    use super::*;

    /// Liga a divisão de `nucleo-legal` (que o Aeneas traduz e
    /// `lean-aeneas/Refinamento.lean` prova igual a `Int.ediv`/`Int.emod`)
    /// à semântica de `i64::div_euclid`/`rem_euclid` da biblioteca padrão.
    ///
    /// Cobertura das três harnesses `divisao_euclidiana_divisor_{7,12,400}`:
    /// todo `a: i64` com os divisores constantes que `nucleo-legal` usa —
    /// `7` (`dia_semana`), `12` (`somar_meses`) e `400` (`dias`). Como os
    /// divisores são positivos, a biblioteca padrão nunca entra em pânico e
    /// a comparação é total. O bitblasting das quatro redes de divisão de
    /// 64 bits domina o custo mesmo com divisor constante: cada harness
    /// fecha em poucos minutos com Kissat e não fecha em tempo útil com
    /// CaDiCaL; com divisor simbólico, mesmo restrito a `7 | 12 | 400` ou
    /// a `-1024..=1024`, nenhum solver medido fecha (EXPERIMENTOS.md).
    macro_rules! harness_divisor_constante {
        ($nome:ident, $b:literal) => {
            #[kani::proof]
            #[kani::solver(kissat)]
            fn $nome() {
                let a: i64 = kani::any();
                let b: i64 = $b;
                assert_eq!(nucleo_legal::div_euclid(a, b), a.div_euclid(b));
                assert_eq!(nucleo_legal::rem_euclid(a, b), a.rem_euclid(b));
            }
        };
    }
    harness_divisor_constante!(divisao_euclidiana_divisor_7, 7);
    harness_divisor_constante!(divisao_euclidiana_divisor_12, 12);
    harness_divisor_constante!(divisao_euclidiana_divisor_400, 400);

    /// Mesma comparação com divisor arbitrário, em faixa explícita e
    /// documentada: `a` em `-4096..=4096`, `b` em `-1024..=1024` com
    /// `b != 0` (a biblioteca padrão só entra em pânico em `i64::MIN / -1`,
    /// par que a faixa não contém). A faixa de `b` cobre com folga todos
    /// os divisores que aparecem no verificador; a de `a` é a que fecha em
    /// cerca de três minutos no CaDiCaL — com dividendo em `i64` integral e
    /// divisor simbólico, o bitblasting da divisão de 64 bits não fecha em
    /// tempo útil nem com `b` restrito (medições em EXPERIMENTOS.md). O que
    /// se verifica aqui é o ajuste euclidiano nos sinais e nas fronteiras
    /// de divisibilidade; a prova para todo `a: i64` e todo `b > 0` sem
    /// restrição de faixa já existe em `lean-aeneas/Refinamento.lean`
    /// (`div_euclid_spec`/`rem_euclid_spec`).
    #[kani::proof]
    #[kani::solver(kissat)]
    fn divisao_euclidiana_divisor_arbitrario_faixa() {
        let a: i64 = kani::any();
        let b: i64 = kani::any();
        kani::assume((-4096..=4096).contains(&a));
        kani::assume((-1024..=1024).contains(&b) && b != 0);
        assert_eq!(nucleo_legal::div_euclid(a, b), a.div_euclid(b));
        assert_eq!(nucleo_legal::rem_euclid(a, b), a.rem_euclid(b));
    }

    fn ano() -> i64 {
        let a: i64 = kani::any();
        kani::assume((ANO_MIN..ANO_MAX).contains(&a));
        a
    }

    #[kani::proof]
    #[kani::solver(cadical)]
    fn data_ida_e_volta() {
        let a = ano();
        let m: i64 = kani::any();
        let d: i64 = kani::any();
        kani::assume((1..=12).contains(&m) && (1..=31).contains(&d));
        kani::assume(data_valida(a as u32, m as u32, d as u32));
        assert_eq!(civil(dias(a, m, d)), (a, m, d));
    }

    #[kani::proof]
    #[kani::solver(cadical)]
    fn dia_ida_e_volta() {
        let z: i64 = kani::any();
        kani::assume((dias(ANO_MIN, 1, 1)..dias(ANO_MAX, 1, 1)).contains(&z));
        let (a, m, d) = civil(z);
        assert!(data_valida(a as u32, m as u32, d as u32));
        assert_eq!(dias(a, m, d), z);
    }

    #[kani::proof]
    #[kani::solver(cadical)]
    fn ordem_do_calendario() {
        let a = ano();
        let m: i64 = kani::any();
        kani::assume((1..=12).contains(&m));
        let ultimo = dias_no_mes(a as u32, m as u32) as i64;
        let (pa, pm) = if m == 12 { (a + 1, 1) } else { (a, m + 1) };
        assert_eq!(dias(a, m, ultimo) + 1, dias(pa, pm, 1));
    }

    #[kani::proof]
    #[kani::solver(cadical)]
    fn datas_impossiveis() {
        let a = ano() as u32;
        assert_eq!(data_valida(a, 2, 29), bissexto(a));
        let m: u32 = kani::any();
        kani::assume(m == 4 || m == 6 || m == 9 || m == 11);
        assert!(!data_valida(a, m, 31));
    }

    #[kani::proof]
    #[kani::solver(cadical)]
    fn intersecao_de_limites() {
        let extremo = if kani::any() {
            Extremo::Inferior
        } else {
            Extremo::Superior
        };
        let a: Lado = kani::any();
        let b: Lado = kani::any();
        let x: i64 = kani::any();
        let c = mais_restritivo(a, b, extremo);
        assert_eq!(
            satisfaz(x, c, extremo),
            satisfaz(x, a, extremo) && satisfaz(x, b, extremo)
        );
    }

    #[kani::proof]
    #[kani::solver(cadical)]
    fn intervalo_vazio_correto() {
        let min: Lado = kani::any();
        let max: Lado = kani::any();
        let x: i64 = kani::any();
        if intervalo_vazio(min, max) {
            assert!(!satisfaz_intervalo(x, min, max));
        } else if let (Some((a, inc_a)), Some(_)) = (min, max) {
            let lo = i128::from(a) + i128::from(!inc_a);
            if let Ok(w) = i64::try_from(lo) {
                assert!(satisfaz_intervalo(w, min, max));
            }
        }
    }

    #[kani::proof]
    #[kani::solver(cadical)]
    fn intersecao_intervalos_exata() {
        let min_a: Lado = kani::any();
        let max_a: Lado = kani::any();
        let min_b: Lado = kani::any();
        let max_b: Lado = kani::any();
        let x: i64 = kani::any();
        if let Some((lo, hi)) = intervalo_intersecao(min_a, max_a, min_b, max_b) {
            assert!(lo <= hi);
            assert_eq!(
                (lo..=hi).contains(&x),
                satisfaz_intervalo(x, min_a, max_a) && satisfaz_intervalo(x, min_b, max_b)
            );
        }
    }

    #[kani::proof]
    #[kani::solver(cadical)]
    fn buraco_intervalos_exato() {
        let max_a: Lado = kani::any();
        let min_b: Lado = kani::any();
        let x: i64 = kani::any();
        if let Some((lo, hi)) = intervalo_buraco(max_a, min_b) {
            assert!(lo <= hi);
            assert_eq!(
                (lo..=hi).contains(&x),
                !satisfaz(x, max_a, Extremo::Superior) && !satisfaz(x, min_b, Extremo::Inferior)
            );
        }
    }

    #[kani::proof]
    #[kani::solver(cadical)]
    #[kani::unwind(17)]
    fn romano_ida_e_volta() {
        let n: u32 = kani::any();
        kani::assume((1..=ROMANO_MAX).contains(&n));
        let mut buf = [0; ROMANO_BUF];
        let k = para_romano_buf(n, &mut buf);
        assert_eq!(romano_bytes(&buf[..k]), Some(n));
    }

    fn verificar_reais(v: i64, milhar: bool) {
        let mut saida = [0; 29];
        let inicio = reais_bytes(v, &mut saida);
        let prefixo = if v < 0 { "-R$ " } else { "R$ " };
        assert!(saida[inicio..].starts_with(prefixo.as_bytes()));
        let digitos = &saida[inicio + prefixo.len()..];
        assert_eq!(digitos[digitos.len() - 3], b',');
        assert_eq!(digitos.contains(&b'.'), milhar);
        let mut lido = 0;
        for &c in digitos {
            if !matches!(c, b'.' | b',') {
                assert!(c.is_ascii_digit());
                lido = lido * 10 + u64::from(c - b'0');
            }
        }
        assert_eq!(lido, v.unsigned_abs());
    }

    #[kani::proof]
    #[kani::solver(cadical)]
    #[kani::unwind(10)]
    fn reais_sem_milhar() {
        let v: i32 = kani::any();
        kani::assume((-99_999..=99_999).contains(&v));
        verificar_reais(i64::from(v), false);
    }

    #[kani::proof]
    #[kani::solver(cadical)]
    #[kani::unwind(10)]
    fn reais_com_milhar() {
        let v: i32 = kani::any();
        kani::assume((100_000..=999_999).contains(&v.unsigned_abs()));
        verificar_reais(i64::from(v), true);
    }

    #[derive(Clone, Copy)]
    enum Milhar {
        Sem,
        Com,
    }

    fn verificar_decimal_br(v: i64, milhar: Milhar) {
        let mut saida = [0; 29];
        let (inicio, fim) = decimal_br_bytes(v, &mut saida);
        let texto = &saida[inicio..fim];
        let digitos = if v < 0 {
            assert_eq!(texto[0], b'-');
            &texto[1..]
        } else {
            assert!(texto[0].is_ascii_digit());
            texto
        };
        assert_eq!(digitos.contains(&b'.'), matches!(milhar, Milhar::Com));
        let mut lido = 0u64;
        let mut apos_virgula = false;
        let mut casas = 0u32;
        for &c in digitos {
            if c == b',' {
                assert!(!apos_virgula);
                apos_virgula = true;
            } else if c != b'.' {
                assert!(c.is_ascii_digit());
                lido = lido * 10 + u64::from(c - b'0');
                if apos_virgula {
                    casas += 1;
                }
            }
        }
        if apos_virgula {
            assert!(casas == 1 || casas == 2);
            assert_ne!(digitos[digitos.len() - 1], b'0');
        } else {
            assert_eq!(casas, 0);
        }
        let escalado = match casas {
            0 => lido * 100,
            1 => lido * 10,
            _ => lido,
        };
        assert_eq!(escalado, v.unsigned_abs());
    }

    #[kani::proof]
    #[kani::solver(cadical)]
    #[kani::unwind(10)]
    fn decimal_br_sem_milhar() {
        let v: i32 = kani::any();
        kani::assume((-99_999..=99_999).contains(&v));
        verificar_decimal_br(i64::from(v), Milhar::Sem);
    }

    #[kani::proof]
    #[kani::solver(cadical)]
    #[kani::unwind(10)]
    fn decimal_br_com_milhar() {
        let v: i32 = kani::any();
        kani::assume((100_000..=999_999).contains(&v.unsigned_abs()));
        verificar_decimal_br(i64::from(v), Milhar::Com);
    }

    #[kani::proof]
    #[kani::solver(cadical)]
    fn escalar_centimos_constantes_exato() {
        let inteiro: i64 = kani::any();
        let centimos: i64 = kani::any();
        for escala in [1_i64, 1_000, 1_000_000, 1_000_000_000, 1_000_000_000_000] {
            let obtido = escalar_centimos(inteiro, centimos, escala);
            let esperado = if inteiro < 0 || !(0..100).contains(&centimos) {
                None
            } else {
                let exato = (i128::from(inteiro) * 100 + i128::from(centimos)) * i128::from(escala);
                i64::try_from(exato).ok()
            };
            assert_eq!(obtido, esperado);
        }
    }

    #[kani::proof]
    #[kani::solver(cadical)]
    fn vacatio_nunca_retrocede() {
        let z: i64 = kani::any();
        let n: i64 = kani::any();
        kani::assume((dias(ANO_MIN, 1, 1)..dias(ANO_MAX, 1, 1) - 40_000).contains(&z));
        kani::assume((0..=40_000).contains(&n));
        let v = vacatio_dias(z, n);
        assert_eq!(v, z + n);
        assert!(v >= z);
        let (a, m, d) = civil(v);
        assert!(data_valida(a as u32, m as u32, d as u32));
    }

    #[kani::proof]
    #[kani::solver(cadical)]
    fn soma_de_meses_e_monotona_e_valida() {
        let z: i64 = kani::any();
        let n: i64 = kani::any();
        kani::assume((dias(ANO_MIN, 1, 1)..dias(ANO_MAX - 201, 1, 1)).contains(&z));
        kani::assume((0..=2_400).contains(&n));
        let v = somar_meses_dia(z, n);
        assert!(v >= z);
        let (a, m, d) = civil(v);
        assert!(data_valida(a as u32, m as u32, d as u32));
    }

    #[kani::proof]
    #[kani::solver(cadical)]
    fn soma_meses_zero_e_identidade() {
        let a = ano();
        let m: i64 = kani::any();
        let d: i64 = kani::any();
        kani::assume((1..=12).contains(&m));
        kani::assume((1..=31).contains(&d) && data_valida(a as u32, m as u32, d as u32));
        assert_eq!(somar_meses(a, m, d, 0), (a, m, d));
    }

    #[kani::proof]
    #[kani::solver(cadical)]
    fn soma_meses_regra_lei_810() {
        assert_eq!(somar_meses(2021, 1, 31, 1), (2021, 3, 1));
        assert_eq!(somar_meses(2021, 1, 30, 1), (2021, 3, 1));
        assert_eq!(somar_meses(2021, 1, 28, 1), (2021, 2, 28));
        assert_eq!(somar_meses(2020, 1, 31, 1), (2020, 3, 1));
        assert_eq!(somar_meses(2020, 1, 29, 1), (2020, 2, 29));
    }

    #[kani::proof]
    #[kani::solver(cadical)]
    fn intervalos_half_open_disjuntos_nao_se_sobrepoem() {
        let z: i64 = kani::any();
        let a0: i64 = kani::any();
        let a1: i64 = kani::any();
        let b0: i64 = kani::any();
        let b1: i64 = kani::any();
        kani::assume(a0 < a1 && b0 == a1 && b0 < b1);
        assert!(
            !(em_intervalo_half_open(a0, Some(a1), z) && em_intervalo_half_open(b0, Some(b1), z))
        );
    }

    #[kani::proof]
    #[kani::solver(cadical)]
    fn fim_de_mes_e_consistente() {
        let a = ano();
        let m: i64 = kani::any();
        let d: i64 = kani::any();
        let n: i64 = kani::any();
        kani::assume((1..=12).contains(&m));
        kani::assume((1..=31).contains(&d) && data_valida(a as u32, m as u32, d as u32));
        kani::assume((0..=12).contains(&n));
        let (na, nm, nd) = somar_meses(a, m, d, n);
        kani::assume(na < ANO_MAX);
        assert!(data_valida(na as u32, nm as u32, nd as u32));
        assert!(nd <= dias_no_mes(na as u32, nm as u32) as i64);
        assert!(dias(na, nm, nd) >= dias(a, m, d));
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn divisao_euclidiana_igual_a_biblioteca_padrao() {
        let amostra = [
            i64::MIN,
            i64::MIN + 1,
            -146_097,
            -401,
            -400,
            -13,
            -12,
            -11,
            -1,
            0,
            1,
            11,
            12,
            13,
            399,
            400,
            719_468,
            i64::MAX - 1,
            i64::MAX,
        ];
        for &a in &amostra {
            for &b in &amostra {
                if b == 0 || (a == i64::MIN && b == -1) {
                    continue;
                }
                assert_eq!(nucleo_legal::div_euclid(a, b), a.div_euclid(b), "{a} / {b}");
                assert_eq!(nucleo_legal::rem_euclid(a, b), a.rem_euclid(b), "{a} % {b}");
            }
        }
    }

    #[test]
    fn romanos_ida_e_volta_exaustivo() {
        for n in 1..=ROMANO_MAX {
            let mut buf = [0; ROMANO_BUF];
            let k = para_romano_buf(n, &mut buf);
            assert_eq!(romano_bytes(&buf[..k]), Some(n), "{n}");
        }
    }

    #[test]
    fn romanos_so_canonicos_exaustivo() {
        const L: [u8; 7] = *b"IVXLCDM";
        let mut aceitas = 0;
        let base = u32::try_from(L.len()).unwrap();
        for len in 1..=6u32 {
            for mut code in 0..base.pow(len) {
                let mut s = [0u8; 6];
                for slot in s.iter_mut().take(len as usize) {
                    *slot = L[(code % base) as usize];
                    code /= base;
                }
                if let Some(n) = romano_bytes(&s[..len as usize]) {
                    let mut buf = [0; ROMANO_BUF];
                    let k = para_romano_buf(n, &mut buf);
                    assert_eq!(&buf[..k], &s[..len as usize]);
                    aceitas += 1;
                }
            }
        }
        let esperado = (1..=ROMANO_MAX)
            .filter(|&n| para_romano_buf(n, &mut [0; ROMANO_BUF]) <= 6)
            .count();
        assert_eq!(aceitas, esperado);
    }

    #[test]
    fn basico() {
        assert_eq!(romano("XIV"), Some(14));
        assert_eq!(romano("CIVIL"), None);
        assert_eq!(romano("IIII"), None);
        assert_eq!(romano("CD"), Some(400));
        assert_eq!(romano("CDLXXIX"), Some(479));
        assert_eq!(romano("DI"), Some(501));
        assert_eq!(romano("MMMDCCCLXXXVIII"), Some(3888));
        assert_eq!(romano("MMMCMXCIX"), Some(3999));
        assert_eq!(romano("MMMM"), None);
        assert!(!data_valida(1963, 2, 29) && data_valida(2000, 2, 29) && !data_valida(1900, 2, 29));
        assert_eq!(civil(dias(1982, 12, 31)), (1982, 12, 31));
        assert_eq!(dias(1970, 1, 1), 0);
        assert_eq!(somar_meses(2021, 1, 31, 1), (2021, 3, 1));
        assert_eq!(somar_meses_dia(dias(2021, 1, 31), 1), dias(2021, 3, 1));
        assert_eq!(
            inicio_apos_meses_dia(dias(2021, 1, 31), 1),
            dias(2021, 3, 2)
        );
        assert!(em_intervalo_half_open(10, Some(20), 10));
        assert!(!em_intervalo_half_open(10, Some(20), 20));
        assert!(em_intervalo_half_open(i64::MIN, Some(i64::MAX), i64::MIN));
        assert!(!em_intervalo_half_open(i64::MIN, Some(i64::MAX), i64::MAX));
        assert_eq!(formatar_reais(1_300_000_000), "R$ 13.000.000,00");
        assert_eq!(formatar_reais(i64::MIN), "-R$ 92.233.720.368.547.758,08");
        assert_eq!(formatar_reais(i64::MAX), "R$ 92.233.720.368.547.758,07");
        assert_eq!(formatar_reais(-1), "-R$ 0,01");
        assert_eq!(formatar_decimal_br(0), "0");
        assert_eq!(formatar_decimal_br(1), "0,01");
        assert_eq!(formatar_decimal_br(10), "0,1");
        assert_eq!(formatar_decimal_br(100), "1");
        assert_eq!(formatar_decimal_br(150), "1,5");
        assert_eq!(formatar_decimal_br(100_000), "1.000");
        assert_eq!(formatar_decimal_br(100_050), "1.000,5");
        assert_eq!(formatar_decimal_br(100_025), "1.000,25");
        assert_eq!(formatar_decimal_br(-1), "-0,01");
        assert_eq!(formatar_decimal_br(i64::MIN), "-92.233.720.368.547.758,08");
        assert_eq!(formatar_decimal_br(i64::MAX), "92.233.720.368.547.758,07");
        assert_eq!(escalar_centimos(1, 50, 1_000_000), Some(150_000_000));
        assert_eq!(escalar_centimos(12, 25, 1), Some(1_225));
        assert_eq!(escalar_centimos(-1, 0, 1), None);
        assert_eq!(escalar_centimos(1, 100, 1), None);
        assert_eq!(escalar_centimos(1, 0, 0), None);
        assert_eq!(escalar_centimos(i64::MAX, 0, 1), None);
    }

    #[test]
    fn intervalos_nucleo_fronteiras() {
        assert!(intervalo_vazio(Some((10, false)), Some((10, true))));
        assert!(intervalo_vazio(Some((10, false)), Some((11, false))));
        assert!(!intervalo_vazio(Some((10, true)), Some((10, true))));
        assert!(intervalo_vazio(
            Some((i64::MAX, false)),
            Some((i64::MAX, true))
        ));
        assert!(intervalo_vazio(
            Some((i64::MIN, true)),
            Some((i64::MIN, false))
        ));
        assert_eq!(
            intervalo_intersecao(
                Some((1, true)),
                Some((10, true)),
                Some((5, false)),
                Some((20, true))
            ),
            Some((6, 10))
        );
        assert_eq!(
            intervalo_intersecao(Some((i64::MAX, false)), None, None, Some((i64::MAX, true))),
            None
        );
        assert_eq!(
            intervalo_buraco(Some((10, true)), Some((20, false))),
            Some((11, 20))
        );
        assert_eq!(intervalo_buraco(Some((10, true)), Some((10, false))), None);
        assert!(satisfaz_intervalo(6, Some((5, false)), Some((10, true))));
        assert!(!satisfaz_intervalo(5, Some((5, false)), Some((10, true))));
        assert_eq!(primeiro_dia_mes_subsequente(2025, 1, 4), (2025, 5, 1));
        assert_eq!(primeiro_dia_mes_subsequente(2025, 10, 4), (2026, 2, 1));
        assert_eq!(
            primeiro_dia_mes_subsequente_dia(dias(2025, 1, 16), 4),
            dias(2025, 5, 1)
        );
        let pub_214 = dias(2025, 1, 16);
        let ef_2026 = dias(2026, 1, 1);
        let rev_227 = dias(2026, 1, 14);
        assert!(!produz_efeitos_em(
            pub_214,
            Some(rev_227),
            Some(ef_2026),
            pub_214
        ));
        assert!(produz_efeitos_em(
            pub_214,
            Some(rev_227),
            Some(ef_2026),
            ef_2026
        ));
        assert!(!produz_efeitos_em(
            pub_214,
            Some(rev_227),
            Some(ef_2026),
            rev_227
        ));
        assert!(produz_efeitos_em(
            pub_214,
            None,
            Some(dias(2025, 1, 1)),
            pub_214
        ));
        assert!(!produz_efeitos_em(
            pub_214,
            None,
            Some(dias(2025, 1, 1)),
            dias(2025, 1, 10)
        ));
    }
}
