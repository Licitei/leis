//! Núcleo puro do verificador: calendário, algarismos romanos, interseção de
//! limites e formatação. Sem dependências externas, para que cada função seja
//! provada por Kani (`cargo kani --no-default-features`) ou verificada exaustivamente por teste.
#![allow(dead_code)]

/// Anos que o verificador considera: mínimo inclusivo, máximo exclusivo.
/// Datas fora disso são ignoradas. As provas Kani usam o mesmo intervalo.
pub const ANO_MIN: i64 = 1500;
pub const ANO_MAX: i64 = 2200;

/// Ano bissexto no calendário gregoriano.
pub fn bissexto(a: u32) -> bool {
    (a % 4 == 0 && a % 100 != 0) || a % 400 == 0
}

pub fn dias_no_mes(a: u32, m: u32) -> u32 {
    match m {
        1 | 3 | 5 | 7 | 8 | 10 | 12 => 31,
        4 | 6 | 9 | 11 => 30,
        2 if bissexto(a) => 29,
        2 => 28,
        _ => 0,
    }
}

pub fn data_valida(a: u32, m: u32, d: u32) -> bool {
    d >= 1 && d <= dias_no_mes(a, m)
}

/// Dias desde 1970-01-01 (days_from_civil, Howard Hinnant).
pub fn dias(a: i64, m: i64, d: i64) -> i64 {
    let a = if m <= 2 { a - 1 } else { a };
    let era = a.div_euclid(400);
    let yoe = a - era * 400;
    let mp = (m + 9) % 12;
    let doy = (153 * mp + 2) / 5 + d - 1;
    let doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
    era * 146097 + doe - 719468
}

/// Inversa de `dias`.
pub fn civil(z: i64) -> (i64, i64, i64) {
    let z = z + 719468;
    let era = z.div_euclid(146097);
    let doe = z - era * 146097;
    let yoe = (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365;
    let doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    let mp = (5 * doy + 2) / 153;
    let d = doy - (153 * mp + 2) / 5 + 1;
    let m = if mp < 10 { mp + 3 } else { mp - 9 };
    (if m <= 2 { yoe + era * 400 + 1 } else { yoe + era * 400 }, m, d)
}

fn valor_romano(c: u8) -> Option<u32> {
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
// MMMDCCCLXXXVIII é a representação mais longa no intervalo.
const ROMANO_BUF: usize = 15;

/// Algarismos romanos de 1 a 3999 (incisos), em bytes, sem alocação.
pub fn para_romano_buf(mut n: u32, buf: &mut [u8; ROMANO_BUF]) -> usize {
    if n > ROMANO_MAX {
        return 0;
    }
    const T: [(u32, &[u8]); 13] = [
        (1000, b"M"), (900, b"CM"), (500, b"D"), (400, b"CD"), (100, b"C"),
        (90, b"XC"), (50, b"L"), (40, b"XL"), (10, b"X"), (9, b"IX"),
        (5, b"V"), (4, b"IV"), (1, b"I"),
    ];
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

/// Valor de um romano; só aceita a forma canônica ("IIII", "CIVIL" -> None).
pub fn romano_bytes(s: &[u8]) -> Option<u32> {
    if s.is_empty() || s.len() > ROMANO_BUF {
        return None;
    }
    let (mut total, mut prev) = (0i64, 0i64);
    let mut i = s.len();
    while i > 0 {
        i -= 1;
        let v = valor_romano(s[i])? as i64;
        if v < prev { total -= v } else { total += v }
        if v > prev {
            prev = v;
        }
    }
    if total <= 0 || total > i64::from(ROMANO_MAX) {
        return None;
    }
    let n = total as u32;
    let mut buf = [0; ROMANO_BUF];
    let k = para_romano_buf(n, &mut buf);
    (&buf[..k] == s).then_some(n)
}

pub fn romano(s: &str) -> Option<u32> {
    romano_bytes(s.as_bytes())
}

/// Limite de um lado de um intervalo: (valor, inclusivo).
pub type Lado = Option<(i64, bool)>;

/// Conjunção de dois limites do mesmo lado: fica o mais restritivo.
/// `inferior` = limites de mínimo (x ≥/> v); senão, de máximo (x ≤/< v).
pub fn mais_restritivo(a: Lado, b: Lado, inferior: bool) -> Lado {
    match (a, b) {
        (None, x) | (x, None) => x,
        (Some(x), Some(y)) => {
            let x_ganha = if inferior {
                x.0 > y.0 || (x.0 == y.0 && !x.1)
            } else {
                x.0 < y.0 || (x.0 == y.0 && !x.1)
            };
            Some(if x_ganha { x } else { y })
        }
    }
}

/// x satisfaz o limite?
pub fn satisfaz(x: i64, l: Lado, inferior: bool) -> bool {
    match l {
        None => true,
        Some((v, true)) => if inferior { x >= v } else { x <= v },
        Some((v, false)) => if inferior { x > v } else { x < v },
    }
}

/// "R$ 1.234,56"
pub fn formatar_reais(v: i64) -> String {
    let mut digitos = [0; 29];
    let inicio = reais_bytes(v, &mut digitos);
    String::from_utf8(digitos[inicio..].to_vec()).expect("valor formatado em ASCII")
}

fn reais_bytes(v: i64, saida: &mut [u8; 29]) -> usize {
    let mut valor = v.unsigned_abs();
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
    let prefixo: &[u8] = if v < 0 { b"-R$ " } else { b"R$ " };
    inicio -= prefixo.len();
    saida[inicio..inicio + prefixo.len()].copy_from_slice(prefixo);
    inicio
}

pub fn vacatio_dias(publicacao: i64, prazo_dias: i64) -> i64 {
    publicacao + prazo_dias
}

/// Fim de um prazo em meses: dia de igual número no mês final (Lei 810/1949,
/// art. 2º). Se esse dia não existe, o termo final é o primeiro dia do mês
/// seguinte (art. 3º da mesma lei); não há retrocesso para o último dia do mês.
pub fn somar_meses(a: i64, m: i64, d: i64, meses: i64) -> (i64, i64, i64) {
    let total = (a * 12 + (m - 1)) + meses;
    let na = total.div_euclid(12);
    let nm = total.rem_euclid(12) + 1;
    if d <= dias_no_mes(na as u32, nm as u32) as i64 {
        (na, nm, d)
    } else if nm == 12 {
        (na + 1, 1, 1)
    } else {
        (na, nm + 1, 1)
    }
}

pub fn somar_anos(a: i64, m: i64, d: i64, anos: i64) -> (i64, i64, i64) {
    somar_meses(a, m, d, anos * 12)
}

pub fn somar_meses_dia(z: i64, meses: i64) -> i64 {
    let (a, m, d) = civil(z);
    let (a, m, d) = somar_meses(a, m, d, meses);
    dias(a, m, d)
}

pub fn somar_anos_dia(z: i64, anos: i64) -> i64 {
    somar_meses_dia(z, anos * 12)
}

/// Entrada em vigor após prazo em meses: o termo final é `somar_meses_dia` e a
/// vigência começa no dia subsequente à consumação do prazo (LC 95/1998,
/// art. 8º, § 1º, aplicado por analogia).
pub fn inicio_apos_meses_dia(z: i64, meses: i64) -> i64 {
    somar_meses_dia(z, meses) + 1
}

pub fn inicio_apos_anos_dia(z: i64, anos: i64) -> i64 {
    inicio_apos_meses_dia(z, anos * 12)
}

/// Pertence a um intervalo half-open [inicio, fim). `None` no fim é aberto.
pub fn em_intervalo_half_open(inicio: i64, fim: Option<i64>, dia: i64) -> bool {
    dia >= inicio && fim.is_none_or(|f| dia < f)
}

pub fn iso(z: i64) -> String {
    let (a, m, d) = civil(z);
    format!("{a:04}-{m:02}-{d:02}")
}

// ---------------------------------------------------------------------------
// Provas formais (Kani). Cada `#[kani::proof]` vale para TODOS os valores no
// domínio declarado, não para uma amostra.
// ---------------------------------------------------------------------------
#[cfg(kani)]
mod provas {
    use super::*;

    /// Ano dos dados: ANO_MIN..ANO_MAX (o verificador ignora datas fora disso).
    fn ano() -> i64 {
        let a: i64 = kani::any();
        kani::assume((ANO_MIN..ANO_MAX).contains(&a));
        a
    }

    /// Toda data válida vira um dia e volta à mesma data.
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

    /// Todo dia do intervalo vira uma data válida e volta ao mesmo dia.
    #[kani::proof]
    #[kani::solver(cadical)]
    fn dia_ida_e_volta() {
        let z: i64 = kani::any();
        kani::assume((dias(ANO_MIN, 1, 1)..dias(ANO_MAX, 1, 1)).contains(&z));
        let (a, m, d) = civil(z);
        assert!(data_valida(a as u32, m as u32, d as u32));
        assert_eq!(dias(a, m, d), z);
    }

    /// Dias consecutivos: o dia seguinte ao último do mês é o 1º do mês seguinte.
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

    /// 29 de fevereiro só existe em ano bissexto; 31 nunca existe em abr/jun/set/nov.
    #[kani::proof]
    #[kani::solver(cadical)]
    fn datas_impossiveis() {
        let a = ano() as u32;
        assert_eq!(data_valida(a, 2, 29), bissexto(a));
        let m: u32 = kani::any();
        kani::assume(m == 4 || m == 6 || m == 9 || m == 11);
        assert!(!data_valida(a, m, 31));
    }

    /// Encadear "superior a X e superior a Y" é exatamente a conjunção dos dois:
    /// um valor satisfaz o limite combinado se e só se satisfaz ambos.
    #[kani::proof]
    #[kani::solver(cadical)]
    fn intersecao_de_limites() {
        let inferior: bool = kani::any();
        let a: Lado = kani::any();
        let b: Lado = kani::any();
        let x: i64 = kani::any();
        let c = mais_restritivo(a, b, inferior);
        assert_eq!(satisfaz(x, c, inferior), satisfaz(x, a, inferior) && satisfaz(x, b, inferior));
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
        kani::assume((-100..=100).contains(&z));
        kani::assume((-100..=100).contains(&a0));
        kani::assume((-100..=100).contains(&a1));
        kani::assume((-100..=100).contains(&b0));
        kani::assume((-100..=100).contains(&b1));
        // Dois intervalos adjacentes produzidos por fronteiras ordenadas,
        // [a0,a1) e [a1,b1), não podem conter o mesmo dia. O caso crucial é
        // z == a1: pertence ao segundo, mas já está fora do primeiro.
        kani::assume(a0 < a1 && b0 == a1 && b0 < b1);
        assert!(!(em_intervalo_half_open(a0, Some(a1), z) && em_intervalo_half_open(b0, Some(b1), z)));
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

    /// Domínio finito: verificação exaustiva (prova completa, não amostra).
    /// Todo inciso de 1 a 3999 é escrito e lido de volta igual.
    #[test]
    fn romanos_ida_e_volta_exaustivo() {
        for n in 1..=ROMANO_MAX {
            let mut buf = [0; ROMANO_BUF];
            let k = para_romano_buf(n, &mut buf);
            assert_eq!(romano_bytes(&buf[..k]), Some(n), "{n}");
        }
    }

    /// Toda cadeia de 1 a 6 letras I/V/X/L/C/D/M que o leitor
    /// aceita é a grafia canônica do número; nenhuma grafia alternativa passa.
    #[test]
    fn romanos_so_canonicos_exaustivo() {
        const L: [u8; 7] = *b"IVXLCDM";
        let mut aceitas = 0;
        let base = L.len() as u32;
        for len in 1..=6u32 {
            for mut code in 0..base.pow(len) {
                let mut s = [0u8; 6];
                for i in 0..len as usize {
                    s[i] = L[(code % base) as usize];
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
        assert_eq!(somar_meses(2021, 1, 31, 1), (2021, 3, 1));
        assert_eq!(somar_meses_dia(dias(2021, 1, 31), 1), dias(2021, 3, 1));
        assert_eq!(inicio_apos_meses_dia(dias(2021, 1, 31), 1), dias(2021, 3, 2));
        assert!(em_intervalo_half_open(10, Some(20), 10));
        assert!(!em_intervalo_half_open(10, Some(20), 20));
        assert_eq!(formatar_reais(1_300_000_000), "R$ 13.000.000,00");
        assert_eq!(formatar_reais(i64::MIN), "-R$ 92.233.720.368.547.758,08");
        assert_eq!(formatar_reais(i64::MAX), "R$ 92.233.720.368.547.758,07");
        assert_eq!(formatar_reais(-1), "-R$ 0,01");
    }
}
