//! Binário CLI para cálculo unitário e em lote de prazos processuais do CPC.

use std::env;
use std::io::{self, BufRead, Write};
use std::path::PathBuf;
use std::process::ExitCode;

use serde::Deserialize;

use prazos::calendario::{Calendario, FiltroAbrangencia};
use prazos::data::Data;
use prazos::motor::{calcular_prazo, Regime};
use prazos::regras::{calcular_prazo_codigo, CodigoRegra, ModalidadeArt231, OpcoesCodigo};

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct RequisicaoLote {
    comeco: Data,
    dias: u32,
    regime: Regime,
    #[serde(default = "default_true")]
    incluir_nacional: bool,
    #[serde(default)]
    tribunais: Vec<String>,
    #[serde(default)]
    ufs: Vec<String>,
    #[serde(default)]
    municipios_ibge: Vec<String>,
    #[serde(default)]
    orgaos_comarcas: Vec<String>,
}

const fn default_true() -> bool {
    true
}

fn ler_calendario(caminho: Option<&PathBuf>) -> Result<Calendario, String> {
    caminho.map_or_else(
        || Ok(Calendario::vazio()),
        |p| Calendario::carregar_arquivo(p).map_err(|e| e.to_string()),
    )
}

fn proximo_valor(args: &mut impl Iterator<Item = String>, flag: &str) -> Result<String, String> {
    args.next()
        .ok_or_else(|| format!("flag '{flag}' exige um argumento"))
}

fn executar_calcular(args: &mut impl Iterator<Item = String>) -> Result<(), String> {
    let mut comeco: Option<Data> = None;
    let mut dias: Option<u32> = None;
    let mut regime: Option<Regime> = None;
    let mut codigo_arg: Option<(CodigoRegra, Option<ModalidadeArt231>)> = None;
    let mut opcoes = OpcoesCodigo::default();
    let mut calendario_path: Option<PathBuf> = None;
    let mut filtro = FiltroAbrangencia::nacional();

    while let Some(arg) = args.next() {
        match arg.as_str() {
            "--comeco" => {
                let valor = proximo_valor(args, "--comeco")?;
                comeco = Some(
                    Data::de_iso(&valor)
                        .ok_or_else(|| format!("data inválida em --comeco: '{valor}'"))?,
                );
            }
            "--dias" => {
                let valor = proximo_valor(args, "--dias")?;
                dias = Some(
                    valor
                        .parse::<u32>()
                        .map_err(|e| format!("inteiro inválido em --dias '{valor}': {e}"))?,
                );
            }
            "--regime" => {
                let valor = proximo_valor(args, "--regime")?;
                regime = Some(match valor.as_str() {
                    "uteis" => Regime::Uteis,
                    "corridos" => Regime::Corridos,
                    _ => return Err(format!("regime inválido '{valor}': use uteis ou corridos")),
                });
            }
            "--codigo" => {
                let valor = proximo_valor(args, "--codigo")?;
                let parsed = CodigoRegra::de_id(&valor)
                    .ok_or_else(|| format!("código de regra desconhecido: '{valor}'"))?;
                codigo_arg = Some(parsed);
            }
            "--modalidade" => {
                let valor = proximo_valor(args, "--modalidade")?;
                let mod231 = ModalidadeArt231::de_str(&valor)
                    .ok_or_else(|| format!("modalidade inválida para --modalidade: '{valor}'"))?;
                opcoes.modalidade_art231 = Some(mod231);
            }
            "--autos-eletronicos" => {
                opcoes.autos_fisicos = false;
            }
            "--dobra" => {
                opcoes.dobra = true;
            }
            "--dje" => {
                let valor = proximo_valor(args, "--dje")?;
                opcoes.disponibilizacao_dje = Some(
                    Data::de_iso(&valor)
                        .ok_or_else(|| format!("data inválida em --dje: '{valor}'"))?,
                );
            }
            "--excecao-798-a" => {
                opcoes.excecao_cpp_798_a = true;
            }
            "--calendario" => {
                calendario_path = Some(PathBuf::from(proximo_valor(args, "--calendario")?));
            }
            "--tribunal" => {
                filtro = filtro.com_tribunal(proximo_valor(args, "--tribunal")?);
            }
            "--uf" => {
                filtro = filtro.com_uf(proximo_valor(args, "--uf")?);
            }
            "--municipio" => {
                filtro = filtro.com_municipio_ibge(proximo_valor(args, "--municipio")?);
            }
            "--orgao" => {
                filtro = filtro.com_orgao_comarca(proximo_valor(args, "--orgao")?);
            }
            "--sem-nacional" => {
                filtro = filtro.sem_nacional();
            }
            outro => return Err(format!("argumento desconhecido em calcular: '{outro}'")),
        }
    }

    let comeco = comeco.ok_or_else(|| "argumento obrigatório ausente: --comeco".to_owned())?;
    let calendario = ler_calendario(calendario_path.as_ref())?;

    if let Some((regra, mod_embutida)) = codigo_arg {
        if opcoes.modalidade_art231.is_none() {
            opcoes.modalidade_art231 = mod_embutida;
        }
        let resultado = calcular_prazo_codigo(regra, comeco, dias, opcoes, &calendario, &filtro)
            .map_err(|e| e.to_string())?;
        let json = serde_json::to_string_pretty(&resultado).map_err(|e| e.to_string())?;
        println!("{json}");
        return Ok(());
    }

    let dias = dias.ok_or_else(|| "argumento obrigatório ausente: --dias".to_owned())?;
    let regime = regime.ok_or_else(|| "argumento obrigatório ausente: --regime".to_owned())?;

    let resultado =
        calcular_prazo(comeco, dias, regime, &calendario, &filtro).map_err(|e| e.to_string())?;
    let json = serde_json::to_string_pretty(&resultado).map_err(|e| e.to_string())?;
    println!("{json}");
    Ok(())
}

fn executar_lote(args: &mut impl Iterator<Item = String>) -> Result<(), String> {
    let mut calendario_path: Option<PathBuf> = None;

    while let Some(arg) = args.next() {
        match arg.as_str() {
            "--calendario" => {
                calendario_path = Some(PathBuf::from(proximo_valor(args, "--calendario")?));
            }
            outro => return Err(format!("argumento desconhecido em lote: '{outro}'")),
        }
    }

    let calendario = ler_calendario(calendario_path.as_ref())?;
    let stdin = io::stdin();
    let stdout = io::stdout();
    let mut out = io::BufWriter::new(stdout.lock());

    for (idx, linha_res) in stdin.lock().lines().enumerate() {
        let linha =
            linha_res.map_err(|e| format!("erro ao ler stdin na linha {}: {e}", idx + 1))?;
        let aparada = linha.trim();
        if aparada.is_empty() {
            continue;
        }
        let req: RequisicaoLote = serde_json::from_str(aparada)
            .map_err(|e| format!("JSONL inválido na linha {}: {e}", idx + 1))?;
        let filtro = FiltroAbrangencia {
            incluir_nacional: req.incluir_nacional,
            ufs: req.ufs,
            municipios_ibge: req.municipios_ibge,
            tribunais: req.tribunais,
            orgaos_comarcas: req.orgaos_comarcas,
        };
        let resultado = calcular_prazo(req.comeco, req.dias, req.regime, &calendario, &filtro)
            .map_err(|e| format!("erro no cálculo da linha {}: {e}", idx + 1))?;
        serde_json::to_writer(&mut out, &resultado)
            .map_err(|e| format!("erro ao serializar linha {}: {e}", idx + 1))?;
        out.write_all(b"\n")
            .map_err(|e| format!("erro ao escrever stdout: {e}"))?;
    }

    out.flush()
        .map_err(|e| format!("erro ao descarregar stdout: {e}"))?;
    Ok(())
}

const fn uso() -> &'static str {
    "Uso:
  prazos calcular --comeco YYYY-MM-DD [--dias N] [--regime uteis|corridos | --codigo REGRA] [--modalidade MOD] [--autos-eletronicos] [--dobra] [--dje YYYY-MM-DD] [--excecao-798-a] [--calendario PATH] [--tribunal COD] [--uf UF] [--municipio IBGE] [--orgao COD] [--sem-nacional]
  prazos lote [--calendario PATH]"
}

fn executar() -> Result<(), String> {
    let mut args = env::args().skip(1);
    let Some(subcomando) = args.next() else {
        return Err(uso().to_owned());
    };
    match subcomando.as_str() {
        "calcular" => executar_calcular(&mut args),
        "lote" => executar_lote(&mut args),
        "-h" | "--help" => {
            println!("{}", uso());
            Ok(())
        }
        outro => Err(format!("subcomando desconhecido '{outro}'\n\n{}", uso())),
    }
}

fn main() -> ExitCode {
    match executar() {
        Ok(()) => ExitCode::SUCCESS,
        Err(msg) => {
            eprintln!("erro: {msg}");
            ExitCode::FAILURE
        }
    }
}
