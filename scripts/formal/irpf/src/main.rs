//! CLI executável do motor de cálculo do IRPF (`irpf`).

use std::env;
use std::fs;
use std::io::{self, BufRead, Read, Write};
use std::process::ExitCode;

use irpf::{
    calcular_ajuste_2025, calcular_anual_2026, centavos_para_reais, imposto_anual_2025_pol,
    imposto_anual_2026_pol, imposto_rra_2025_mai_dez, irrf_mensal_2026, reais_para_centavos,
    CasoDeclaracao, PoliticaArredondamento,
};

fn ler_texto_ou_stdin(caminho: &str) -> Result<String, String> {
    if caminho == "-" {
        let mut buf = String::new();
        io::stdin()
            .read_to_string(&mut buf)
            .map_err(|e| format!("falha ao ler stdin: {e}"))?;
        Ok(buf)
    } else {
        fs::read_to_string(caminho).map_err(|e| format!("falha ao ler {caminho}: {e}"))
    }
}

fn parse_politica(s: &str) -> Result<PoliticaArredondamento, String> {
    match s {
        "trunc" | "truncar" => Ok(PoliticaArredondamento::Truncar),
        "half_even" | "half-even" => Ok(PoliticaArredondamento::HalfEven),
        _ => Err(format!("política de arredondamento inválida: {s}")),
    }
}

fn cmd_caso(args: &[String]) -> Result<(), String> {
    let mut caminho = None;
    let mut pol = PoliticaArredondamento::Truncar;
    let mut i = 0;
    while i < args.len() {
        if args[i] == "--arred" {
            let val = args.get(i + 1).ok_or("faltou valor após --arred")?;
            pol = parse_politica(val)?;
            i += 2;
        } else if caminho.is_none() {
            caminho = Some(args[i].as_str());
            i += 1;
        } else {
            return Err(format!("argumento inesperado: {}", args[i]));
        }
    }
    let alvo = caminho.ok_or("uso: irpf caso <arquivo.json|-> [--arred trunc|half_even]")?;
    let bruto = ler_texto_ou_stdin(alvo)?;
    let caso: CasoDeclaracao =
        serde_json::from_str(&bruto).map_err(|e| format!("JSON inválido: {e}"))?;
    let res = calcular_ajuste_2025(&caso, pol);
    let out = serde_json::to_string_pretty(&res).map_err(|e| format!("erro JSON: {e}"))?;
    println!("{out}");
    Ok(())
}

fn cmd_lote(args: &[String]) -> Result<(), String> {
    let mut caminho = None;
    let mut pol = PoliticaArredondamento::Truncar;
    let mut i = 0;
    while i < args.len() {
        if args[i] == "--arred" {
            let val = args.get(i + 1).ok_or("faltou valor após --arred")?;
            pol = parse_politica(val)?;
            i += 2;
        } else if caminho.is_none() {
            caminho = Some(args[i].as_str());
            i += 1;
        } else {
            return Err(format!("argumento inesperado: {}", args[i]));
        }
    }
    let alvo = caminho.ok_or("uso: irpf lote <entradas.json|-> [--arred trunc|half_even]")?;
    let bruto = ler_texto_ou_stdin(alvo)?;
    let casos: Vec<CasoDeclaracao> =
        serde_json::from_str(&bruto).map_err(|e| format!("JSON de lote inválido: {e}"))?;
    let stdout = io::stdout();
    let mut out = io::BufWriter::new(stdout.lock());
    for caso in &casos {
        let res = calcular_ajuste_2025(caso, pol);
        serde_json::to_writer(&mut out, &res).map_err(|e| format!("erro JSON: {e}"))?;
        writeln!(&mut out).map_err(|e| format!("erro stdout: {e}"))?;
    }
    Ok(())
}

fn cmd_tabela(args: &[String]) -> Result<(), String> {
    let mut ano = 2025u16;
    let mut pol = PoliticaArredondamento::Truncar;
    let mut i = 0;
    while i < args.len() {
        match args[i].as_str() {
            "--ano" => {
                let val = args.get(i + 1).ok_or("faltou valor após --ano")?;
                ano = val
                    .parse::<u16>()
                    .map_err(|_| format!("ano inválido: {val}"))?;
                if ano != 2025 && ano != 2026 {
                    return Err(format!("ano não suportado (use 2025 ou 2026): {ano}"));
                }
                i += 2;
            }
            "--arred" => {
                let val = args.get(i + 1).ok_or("faltou valor após --arred")?;
                pol = parse_politica(val)?;
                i += 2;
            }
            outro => return Err(format!("argumento inesperado: {outro}")),
        }
    }
    let stdin = io::stdin();
    let stdout = io::stdout();
    let mut out = io::BufWriter::new(stdout.lock());
    for line in stdin.lock().lines() {
        let l = line.map_err(|e| format!("erro stdin: {e}"))?;
        let trimmed = l.trim();
        if trimmed.is_empty() {
            continue;
        }
        let base = trimmed
            .parse::<u64>()
            .map_err(|_| format!("base em centavos inválida: {trimmed}"))?;
        let imp = if ano == 2025 {
            imposto_anual_2025_pol(pol, base)
        } else {
            imposto_anual_2026_pol(pol, base)
        };
        writeln!(&mut out, "{base} {imp}").map_err(|e| format!("erro stdout: {e}"))?;
    }
    Ok(())
}

fn parse_reais(tok: &str, nome: &str) -> Result<u64, String> {
    let v = tok
        .parse::<f64>()
        .map_err(|_| format!("{nome} inválido: {tok}"))?;
    if !v.is_finite() || v < 0.0 {
        return Err(format!("{nome} deve ser finito e não negativo: {tok}"));
    }
    Ok(reais_para_centavos(v))
}

fn cmd_mensal_2026(args: &[String]) -> Result<(), String> {
    if args.len() != 2 {
        return Err("uso: irpf mensal-2026 <salario_reais> <deducoes_reais>".to_owned());
    }
    let sal = parse_reais(&args[0], "salario")?;
    let ded = parse_reais(&args[1], "deducoes")?;
    let r = irrf_mensal_2026(sal, ded);
    let json = serde_json::json!({
        "base_calculo": centavos_para_reais(r.base_calculo_centavos),
        "imposto_tabela": centavos_para_reais(r.imposto_tabela_centavos),
        "reducao": centavos_para_reais(r.reducao_centavos),
        "irrf": centavos_para_reais(r.irrf_centavos),
    });
    println!("{json}");
    Ok(())
}

fn cmd_anual_2026(args: &[String]) -> Result<(), String> {
    if args.len() != 2 {
        return Err("uso: irpf anual-2026 <rendimento_reais> <deducoes_reais>".to_owned());
    }
    let rend = parse_reais(&args[0], "rendimento")?;
    let ded = parse_reais(&args[1], "deducoes")?;
    let r = calcular_anual_2026(rend, ded);
    let json = serde_json::json!({
        "imposto_completa": centavos_para_reais(r.imposto_completa_centavos),
        "imposto_simplificada": centavos_para_reais(r.imposto_simplificada_centavos),
        "imposto_escolhido": centavos_para_reais(r.imposto_escolhido_centavos),
        "melhor_opcao": r.melhor_opcao,
    });
    println!("{json}");
    Ok(())
}

fn cmd_rra(args: &[String]) -> Result<(), String> {
    if args.len() != 2 {
        return Err("uso: irpf rra <base_reais> <num_meses>".to_owned());
    }
    let base = parse_reais(&args[0], "base")?;
    let nm = args[1]
        .parse::<u64>()
        .map_err(|_| format!("num_meses inválido: {}", args[1]))?;
    let imp = imposto_rra_2025_mai_dez(base, nm);
    let json = serde_json::json!({
        "base_calculo": centavos_para_reais(base),
        "num_meses": nm,
        "imposto_devido": centavos_para_reais(imp),
    });
    println!("{json}");
    Ok(())
}

fn executar(args: &[String]) -> Result<(), String> {
    let sub = args.first().map_or("--help", String::as_str);
    match sub {
        "caso" => cmd_caso(&args[1..]),
        "lote" => cmd_lote(&args[1..]),
        "tabela" => cmd_tabela(&args[1..]),
        "mensal-2026" => cmd_mensal_2026(&args[1..]),
        "anual-2026" => cmd_anual_2026(&args[1..]),
        "rra" => cmd_rra(&args[1..]),
        "-h" | "--help" => {
            println!(
                "irpf — motor de cálculo do IRPF (AC 2025 e AC 2026)\n\
                 Subcomandos:\n\
                   irpf caso <arquivo.json|-> [--arred trunc|half_even]\n\
                   irpf lote <entradas.json|-> [--arred trunc|half_even]\n\
                   irpf tabela [--ano 2025|2026] [--arred trunc|half_even]\n\
                   irpf mensal-2026 <salario_reais> <deducoes_reais>\n\
                   irpf anual-2026 <rendimento_reais> <deducoes_reais>\n\
                   irpf rra <base_reais> <num_meses>"
            );
            Ok(())
        }
        outro => Err(format!("subcomando desconhecido: {outro} (use --help)")),
    }
}

fn main() -> ExitCode {
    let args: Vec<String> = env::args().skip(1).collect();
    match executar(&args) {
        Ok(()) => ExitCode::SUCCESS,
        Err(msg) => {
            eprintln!("erro: {msg}");
            ExitCode::FAILURE
        }
    }
}
