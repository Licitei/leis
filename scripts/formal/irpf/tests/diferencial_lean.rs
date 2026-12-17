//! Testes unitários, propriedades de fronteira e diferencial Rust × Lean (`irpf_vetores`).

use std::fmt::Write as _;
use std::io::Write as _;
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};

use irpf::{
    calcular_ajuste_2025, calcular_ajuste_2025_centavos, calcular_anual_2026, deducao_instrucao,
    deducao_pgbl, deducao_pgbl_condicionada, desconto_simplificado_2025,
    desconto_simplificado_2026, dividir_mil, imposto_anual_2025, imposto_anual_2025_pol,
    imposto_anual_2026, imposto_anual_2026_pol, imposto_mensal_2026, imposto_rra_2025_mai_dez,
    irrf_mensal_2026, reducao_anual_2026, reducao_mensal_2026, CasoDeclaracao, Dependente,
    MesCarneLeao, OpcaoDeclaracao, Pagamento, PoliticaArredondamento, RendimentoPj, RendimentoRra,
    SituacaoPrevidenciaria,
};

fn gerar_bases_diferenciais() -> Vec<u64> {
    let mut bases = Vec::with_capacity(20_500);
    let marcos: &[u64] = &[
        0, 1, 50, 100, 2_846_720, 2_914_560, 3_391_980, 4_501_260, 5_597_616, 6_000_000, 8_820_000,
        10_000_000,
    ];
    for &m in marcos {
        let lo = m.saturating_sub(50);
        let hi = m.saturating_add(50);
        for b in lo..=hi {
            bases.push(b);
        }
    }
    let mut s: u64 = 0x5EED_2026_1217;
    for _ in 0..20_000 {
        s = s
            .wrapping_mul(6_364_136_223_846_793_005)
            .wrapping_add(1_442_695_040_888_963_407);
        bases.push(s % 200_000_000);
    }
    bases.sort_unstable();
    bases.dedup();
    bases
}

fn executar_irpf_vetores(lean_bin: &Path, input: String) -> Result<String, String> {
    let mut child = Command::new(lean_bin)
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .map_err(|e| format!("falha ao iniciar irpf_vetores: {e}"))?;

    let writer = child
        .stdin
        .take()
        .map(|mut stdin| std::thread::spawn(move || stdin.write_all(input.as_bytes())));
    let output = child
        .wait_with_output()
        .map_err(|e| format!("falha ao aguardar irpf_vetores: {e}"))?;
    if let Some(handle) = writer {
        let write_res = handle
            .join()
            .map_err(|_| "thread de escrita stdin falhou".to_owned())?;
        write_res.map_err(|e| format!("falha ao escrever stdin de irpf_vetores: {e}"))?;
    }
    if !output.status.success() {
        return Err(format!(
            "irpf_vetores falhou: {}",
            String::from_utf8_lossy(&output.stderr)
        ));
    }
    Ok(String::from_utf8_lossy(&output.stdout).into_owned())
}

#[test]
fn propriedades_basicas_tabelas_e_arredondamento() {
    assert_eq!(imposto_anual_2025(0), 0);
    assert_eq!(imposto_anual_2025(2_846_720), 0);
    assert_eq!(imposto_anual_2025(6_000_000), 564_622);
    assert_eq!(imposto_anual_2026(2_914_560), 0);

    assert_eq!(imposto_mensal_2026(466_468), 37_406);
    assert_eq!(imposto_mensal_2026(466_469), 37_405);

    assert_eq!(irrf_mensal_2026(500_000, 0).irrf_centavos, 0);
    assert_eq!(reducao_mensal_2026(735_000, 100_000), 0);
    assert_eq!(reducao_mensal_2026(735_001, 100_000), 0);

    let r60 = calcular_anual_2026(6_000_000, 0);
    let r60_1 = calcular_anual_2026(6_000_001, 0);
    assert_eq!(r60.imposto_simplificada_centavos, 0);
    assert_eq!(r60.imposto_completa_centavos, 290_119);
    assert_eq!(r60_1.imposto_completa_centavos, 290_012);
    assert!(r60_1.imposto_completa_centavos < r60.imposto_completa_centavos);
    assert!(r60.imposto_escolhido_centavos <= r60_1.imposto_escolhido_centavos);
    assert_eq!(reducao_anual_2026(8_820_001, 1_000_000), 0);

    for b in gerar_bases_diferenciais() {
        let t = imposto_anual_2025_pol(PoliticaArredondamento::Truncar, b);
        let h = imposto_anual_2025_pol(PoliticaArredondamento::HalfEven, b);
        assert!(t <= h && h <= t + 1);
    }
    assert_eq!(dividir_mil(PoliticaArredondamento::HalfEven, 1500), 2);
    assert_eq!(dividir_mil(PoliticaArredondamento::HalfEven, 2500), 2);
    assert_eq!(dividir_mil(PoliticaArredondamento::Truncar, 2999), 2);
}

#[test]
fn deducoes_e_pgbl_condicionado() {
    assert_eq!(desconto_simplificado_2025(20_000_000), 1_675_434);
    assert_eq!(desconto_simplificado_2026(20_000_000), 1_764_000);
    assert_eq!(deducao_instrucao(&[2_400_000, 300_000]), 356_150 + 300_000);
    assert_eq!(deducao_pgbl(2_500_000, 14_400_000), 1_728_000);
    assert_eq!(
        deducao_pgbl_condicionada(
            1_000_000,
            10_000_000,
            0,
            SituacaoPrevidenciaria::ContribuinteAtivo
        ),
        0
    );
    assert_eq!(
        deducao_pgbl_condicionada(
            1_000_000,
            10_000_000,
            0,
            SituacaoPrevidenciaria::AposentadoOuPensionista
        ),
        1_000_000
    );
}

#[test]
fn ajuste_dependentes_com_renda_e_rra() {
    let caso = CasoDeclaracao {
        id: Some("dep-e-rra".to_owned()),
        rendimentos_pj: vec![RendimentoPj {
            rendimento: 120_000.0,
            prev_oficial: 10_000.0,
            irrf: 15_000.0,
            ..RendimentoPj::default()
        }],
        rendimentos_pj_dependentes: vec![RendimentoPj {
            dependente: Some("ANA".to_owned()),
            rendimento: 24_000.0,
            prev_oficial: 2_000.0,
            irrf: 500.0,
            ..RendimentoPj::default()
        }],
        carne_leao: vec![MesCarneLeao {
            mes: 1,
            alugueis: 3_000.0,
            livro_caixa: 500.0,
            darf_pago: 100.0,
            ..MesCarneLeao::default()
        }],
        dependentes: vec![Dependente {
            nome: "ANA".to_owned(),
            nascimento: Some("10/05/2003".to_owned()),
            codigo: Some("22".to_owned()),
        }],
        pagamentos: vec![
            Pagamento {
                codigo: "01".to_owned(),
                tipo: "D".to_owned(),
                beneficiario: "ANA".to_owned(),
                valor: 10_000.0,
                nao_dedutivel: 0.0,
            },
            Pagamento {
                codigo: "10".to_owned(),
                tipo: "T".to_owned(),
                beneficiario: String::new(),
                valor: 8_000.0,
                nao_dedutivel: 3_000.0,
            },
        ],
        rra: vec![RendimentoRra {
            opcao: "exclusiva".to_owned(),
            rendimento: 100_000.0,
            prev_oficial: 0.0,
            pensao: 0.0,
            irrf: 0.0,
            num_meses: 24,
            ..RendimentoRra::default()
        }],
        ..CasoDeclaracao::default()
    };

    let r = calcular_ajuste_2025_centavos(&caso, PoliticaArredondamento::Truncar);
    assert_eq!(r.total_rendimentos_tributaveis, 14_700_000);
    assert_eq!(r.previdencia_oficial, 1_200_000);
    assert_eq!(r.deducao_dependentes, 227_508);
    assert_eq!(r.despesas_instrucao, 356_150);
    assert_eq!(r.despesas_medicas, 500_000);
    assert_eq!(r.livro_caixa, 50_000);
    assert_eq!(r.imposto_pago, 1_560_000);
    assert_eq!(
        r.imposto_rra_exclusivo,
        imposto_rra_2025_mai_dez(10_000_000, 24)
    );
    assert_eq!(r.melhor_opcao, OpcaoDeclaracao::Completa);
    let out = calcular_ajuste_2025(&caso, PoliticaArredondamento::Truncar);
    assert_eq!(out.id.as_deref(), Some("dep-e-rra"));
}

#[test]
fn diferencial_tabelas_rust_contra_lean() {
    let lean_bin =
        PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../lean/.lake/build/bin/irpf_vetores");
    if !lean_bin.is_file() {
        return;
    }
    let bases = gerar_bases_diferenciais();
    assert!(bases.len() >= 20_400);

    let mut input = String::with_capacity(bases.len() * 48);
    for &b in &bases {
        let _ = writeln!(input, "tabela2025 {b}");
    }
    for &b in bases.iter().take(2_000) {
        let _ = writeln!(input, "tabela2026 {b}");
    }

    let stdout = match executar_irpf_vetores(&lean_bin, input) {
        Ok(s) => s,
        Err(msg) => {
            assert_eq!(msg, "");
            return;
        }
    };
    let mut lines = stdout.lines();

    for &b in &bases {
        let exp = format!(
            "{b} {} {}",
            imposto_anual_2025(b),
            imposto_anual_2025_pol(PoliticaArredondamento::HalfEven, b)
        );
        assert_eq!(lines.next().unwrap_or(""), exp, "base={b} (2025)");
    }
    for &b in bases.iter().take(2_000) {
        let exp = format!(
            "{b} {} {}",
            imposto_anual_2026(b),
            imposto_anual_2026_pol(PoliticaArredondamento::HalfEven, b)
        );
        assert_eq!(lines.next().unwrap_or(""), exp, "base={b} (2026)");
    }
    assert!(lines.next().is_none());
}

#[test]
fn diferencial_2026_e_rra_rust_contra_lean() {
    let lean_bin =
        PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../lean/.lake/build/bin/irpf_vetores");
    if !lean_bin.is_file() {
        return;
    }
    let mensal_casos: &[(u64, u64)] = &[
        (0, 0),
        (242_880, 0),
        (303_600, 0),
        (500_000, 0),
        (500_001, 0),
        (527_188, 0),
        (527_189, 0),
        (600_000, 64_960),
        (735_000, 0),
        (735_001, 0),
        (1_500_000, 90_000),
    ];
    let anual26_casos: &[(u64, u64)] = &[
        (0, 0),
        (6_000_000, 0),
        (6_000_001, 0),
        (6_000_000, 1_500_000),
        (7_500_000, 2_000_000),
        (8_820_000, 0),
        (8_820_001, 0),
        (15_000_000, 3_000_000),
    ];
    let rra_casos: &[(u64, u64)] = &[
        (0, 1),
        (500_000, 0),
        (2_428_800, 10),
        (10_000_000, 24),
        (50_000_000, 60),
    ];

    let mut input = String::new();
    for &(s, d) in mensal_casos {
        let _ = writeln!(input, "mensal2026 {s} {d}");
    }
    for &(r, d) in anual26_casos {
        let _ = writeln!(input, "anual2026 {r} {d}");
    }
    for &(b, m) in rra_casos {
        let _ = writeln!(input, "rra {b} {m}");
    }

    let stdout = match executar_irpf_vetores(&lean_bin, input) {
        Ok(s) => s,
        Err(msg) => {
            assert_eq!(msg, "");
            return;
        }
    };
    let mut lines = stdout.lines();

    for &(s, d) in mensal_casos {
        let r = irrf_mensal_2026(s, d);
        let exp = format!(
            "{} {} {} {}",
            r.base_calculo_centavos, r.imposto_tabela_centavos, r.reducao_centavos, r.irrf_centavos
        );
        assert_eq!(lines.next().unwrap_or(""), exp);
    }
    for &(rend, ded) in anual26_casos {
        let r = calcular_anual_2026(rend, ded);
        let exp = format!(
            "{} {} {}",
            r.imposto_completa_centavos,
            r.imposto_simplificada_centavos,
            r.imposto_escolhido_centavos
        );
        assert_eq!(lines.next().unwrap_or(""), exp);
    }
    for &(b, m) in rra_casos {
        assert_eq!(
            lines.next().unwrap_or(""),
            imposto_rra_2025_mai_dez(b, m).to_string()
        );
    }
    assert!(lines.next().is_none());
}

#[test]
fn diferencial_ajuste2025_rust_contra_lean() {
    let lean_bin =
        PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../lean/.lake/build/bin/irpf_vetores");
    if !lean_bin.is_file() {
        return;
    }
    let input =
        "ajuste2025 14400000 1076772 2500000 2 2400000,300000 800000 1200000 0 200000 2500000\n"
            .to_owned();
    let stdout = match executar_irpf_vetores(&lean_bin, input) {
        Ok(s) => s,
        Err(msg) => {
            assert_eq!(msg, "");
            return;
        }
    };
    let lean_json: serde_json::Value =
        serde_json::from_str(stdout.trim()).unwrap_or(serde_json::Value::Null);
    let caso = CasoDeclaracao {
        rendimentos_pj: vec![RendimentoPj {
            rendimento: 144_000.0,
            prev_oficial: 10_767.72,
            irrf: 25_000.0,
            ..RendimentoPj::default()
        }],
        carne_leao: vec![MesCarneLeao {
            mes: 1,
            livro_caixa: 2_000.0,
            ..MesCarneLeao::default()
        }],
        dependentes: vec![
            Dependente {
                nome: "A".to_owned(),
                ..Dependente::default()
            },
            Dependente {
                nome: "B".to_owned(),
                ..Dependente::default()
            },
        ],
        pagamentos: vec![
            Pagamento {
                codigo: "36".to_owned(),
                tipo: "T".to_owned(),
                beneficiario: String::new(),
                valor: 25_000.0,
                nao_dedutivel: 0.0,
            },
            Pagamento {
                codigo: "01".to_owned(),
                tipo: "D".to_owned(),
                beneficiario: "A".to_owned(),
                valor: 24_000.0,
                nao_dedutivel: 0.0,
            },
            Pagamento {
                codigo: "01".to_owned(),
                tipo: "D".to_owned(),
                beneficiario: "B".to_owned(),
                valor: 3_000.0,
                nao_dedutivel: 0.0,
            },
            Pagamento {
                codigo: "10".to_owned(),
                tipo: "T".to_owned(),
                beneficiario: String::new(),
                valor: 8_000.0,
                nao_dedutivel: 0.0,
            },
            Pagamento {
                codigo: "30".to_owned(),
                tipo: "A".to_owned(),
                beneficiario: "P".to_owned(),
                valor: 12_000.0,
                nao_dedutivel: 0.0,
            },
        ],
        ..CasoDeclaracao::default()
    };
    let rust_r = calcular_ajuste_2025_centavos(&caso, PoliticaArredondamento::Truncar);
    assert_eq!(lean_json["imposto_completa"], rust_r.imposto_completa);
    assert_eq!(
        lean_json["imposto_simplificada"],
        rust_r.imposto_simplificada
    );
    assert_eq!(lean_json["imposto_devido"], rust_r.imposto_devido);
    assert_eq!(lean_json["saldo"], rust_r.saldo);
}
