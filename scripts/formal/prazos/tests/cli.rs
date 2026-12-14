//! Testes de integração da CLI `prazos`.

use std::io::Write;
use std::process::{Command, Stdio};

use prazos::ResultadoPrazo;

const fn bin_path() -> &'static str {
    env!("CARGO_BIN_EXE_prazos")
}

#[test]
fn cli_calcular_e_lote() {
    let dir = std::env::temp_dir().join(format!("prazos-cli-{}", std::process::id()));
    std::fs::create_dir_all(&dir).expect("cria diretório temporário");
    let cal_path = dir.join("cal.json");
    let cal_json = r#"{
        "versao_schema": 1,
        "descricao": "Calendário CLI teste",
        "registros": [
            {
                "id": "tiradentes",
                "nome": "Tiradentes",
                "regra": {"tipo": "data_fixa", "mes": 4, "dia": 21},
                "abrangencia": {"escopo": "nacional", "codigo": "BR"},
                "tipo": "feriado",
                "norma": {
                    "urn_lexml": "urn:lex:br:federal:lei:1949-04-06;662",
                    "artigo": "art. 1º",
                    "link_oficial": "https://www.planalto.gov.br/ccivil_03/leis/l0662.htm",
                    "trecho": "21 de abril",
                    "sha256_trecho": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
                },
                "vigente_de": "1949-04-06",
                "vigente_ate": null
            }
        ]
    }"#;
    std::fs::write(&cal_path, cal_json).expect("grava calendário");

    let saida_calc = Command::new(bin_path())
        .args([
            "calcular",
            "--comeco",
            "2026-04-20",
            "--dias",
            "2",
            "--regime",
            "uteis",
            "--calendario",
        ])
        .arg(&cal_path)
        .output()
        .expect("executa prazos calcular");
    assert!(
        saida_calc.status.success(),
        "stderr: {}",
        String::from_utf8_lossy(&saida_calc.stderr)
    );
    let res_calc: ResultadoPrazo =
        serde_json::from_slice(&saida_calc.stdout).expect("JSON válido de ResultadoPrazo");
    assert_eq!(res_calc.inicio_contagem.para_iso(), "2026-04-22");
    assert_eq!(res_calc.vencimento.para_iso(), "2026-04-23");

    let mut child = Command::new(bin_path())
        .args(["lote", "--calendario"])
        .arg(&cal_path)
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .expect("inicia prazos lote");

    {
        let stdin = child.stdin.as_mut().expect("stdin aberto");
        writeln!(
            stdin,
            r#"{{"comeco":"2026-04-20","dias":2,"regime":"uteis","tribunais":[],"ufs":[],"municipios_ibge":[],"orgaos_comarcas":[]}}"#
        )
        .expect("escreve linha 1");
        writeln!(
            stdin,
            r#"{{"comeco":"2026-04-13","dias":8,"regime":"corridos"}}"#
        )
        .expect("escreve linha 2");
    }

    let saida_lote = child.wait_with_output().expect("aguarda prazos lote");
    assert!(
        saida_lote.status.success(),
        "stderr: {}",
        String::from_utf8_lossy(&saida_lote.stderr)
    );
    let stdout_str = String::from_utf8(saida_lote.stdout).expect("UTF-8");
    let linhas: Vec<&str> = stdout_str.lines().collect();
    assert_eq!(linhas.len(), 2);
    let r1: ResultadoPrazo = serde_json::from_str(linhas[0]).expect("JSONL linha 1");
    let r2: ResultadoPrazo = serde_json::from_str(linhas[1]).expect("JSONL linha 2");
    assert_eq!(r1.vencimento.para_iso(), "2026-04-23");
    assert_eq!(r2.vencimento.para_iso(), "2026-04-22");

    let _ = std::fs::remove_dir_all(&dir);
}

#[test]
fn cli_calendario_dir_e_multiplos_calendarios() {
    let cal_dir = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../dados/calendario");
    let nacionais = cal_dir.join("nacionais.json");
    let estaduais = cal_dir.join("estaduais.json");

    // --calendario-dir com UF SP (09/07/2026 = Data Magna SP, quinta-feira)
    let out_dir = Command::new(bin_path())
        .args([
            "calcular",
            "--comeco",
            "2026-07-08",
            "--dias",
            "2",
            "--regime",
            "uteis",
            "--uf",
            "SP",
            "--municipio",
            "3550308",
            "--tribunal",
            "TJSP",
            "--calendario-dir",
        ])
        .arg(&cal_dir)
        .output()
        .expect("executa calcular com --calendario-dir");
    assert!(
        out_dir.status.success(),
        "stderr: {}",
        String::from_utf8_lossy(&out_dir.stderr)
    );
    let res_dir: ResultadoPrazo =
        serde_json::from_slice(&out_dir.stdout).expect("JSON válido de ResultadoPrazo");
    assert_eq!(res_dir.inicio_contagem.para_iso(), "2026-07-10");
    assert_eq!(res_dir.vencimento.para_iso(), "2026-07-13");

    // Múltiplos --calendario (nacionais + estaduais)
    let out_multi = Command::new(bin_path())
        .args([
            "calcular",
            "--comeco",
            "2026-07-08",
            "--dias",
            "2",
            "--regime",
            "uteis",
            "--uf",
            "SP",
            "--calendario",
        ])
        .arg(&nacionais)
        .arg("--calendario")
        .arg(&estaduais)
        .output()
        .expect("executa calcular com múltiplos --calendario");
    assert!(
        out_multi.status.success(),
        "stderr: {}",
        String::from_utf8_lossy(&out_multi.stderr)
    );
    let res_multi: ResultadoPrazo = serde_json::from_slice(&out_multi.stdout).expect("JSON válido");
    assert_eq!(res_multi.vencimento.para_iso(), "2026-07-13");

    // Lote com --calendario-dir
    let mut child = Command::new(bin_path())
        .args(["lote", "--calendario-dir"])
        .arg(&cal_dir)
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()
        .expect("inicia prazos lote com --calendario-dir");
    {
        let stdin = child.stdin.as_mut().expect("stdin");
        writeln!(
            stdin,
            r#"{{"comeco":"2026-07-08","dias":2,"regime":"uteis","ufs":["SP"]}}"#
        )
        .expect("escreve lote");
    }
    let out_lote = child.wait_with_output().expect("aguarda lote");
    assert!(
        out_lote.status.success(),
        "stderr: {}",
        String::from_utf8_lossy(&out_lote.stderr)
    );
    let linha = String::from_utf8(out_lote.stdout).expect("UTF-8");
    let res_lote: ResultadoPrazo = serde_json::from_str(linha.trim()).expect("JSONL válido");
    assert_eq!(res_lote.vencimento.para_iso(), "2026-07-13");

    // Rejeita múltiplos --calendario com id duplicado
    let out_dup = Command::new(bin_path())
        .args([
            "calcular",
            "--comeco",
            "2026-07-08",
            "--dias",
            "1",
            "--regime",
            "uteis",
            "--calendario",
        ])
        .arg(&nacionais)
        .arg("--calendario")
        .arg(&nacionais)
        .output()
        .expect("executa calcular com id duplicado");
    assert!(!out_dup.status.success());
}
