//! Testes dos vetores de regras por código (`vetores-codigos.json`), catálogo
//! `regras-codigos.json` e CLI `prazos calcular --codigo`.

use std::collections::HashSet;
use std::fs;
use std::path::{Path, PathBuf};
use std::process::Command;

use prazos::calendario::{Calendario, FiltroAbrangencia};
use prazos::data::Data;
use prazos::regras::{
    calcular_prazo_codigo, CodigoNormativo, CodigoRegra, ErroPrazoCodigo, ModalidadeArt231,
    OpcoesCodigo, ResultadoPrazoCodigo,
};
use serde::Deserialize;

const fn bin_path() -> &'static str {
    env!("CARGO_BIN_EXE_prazos")
}

fn dir_calendario() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR")).join("../dados/calendario")
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct ArquivoVetoresCodigos {
    versao_schema: u32,
    #[expect(dead_code, reason = "campo descritivo do JSON")]
    descricao: String,
    calendario: String,
    vetores: Vec<VetorCodigo>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct VetorCodigo {
    id: String,
    #[expect(dead_code, reason = "campo descritivo do JSON")]
    descricao: String,
    regra: CodigoRegra,
    comeco: Data,
    dias: Option<u32>,
    opcoes: OpcoesVetor,
    esperado: EsperadoCodigo,
}

#[derive(Default, Deserialize)]
#[serde(deny_unknown_fields)]
struct OpcoesVetor {
    autos_fisicos: Option<bool>,
    dobra: Option<bool>,
    disponibilizacao_dje: Option<Data>,
    modalidade_art231: Option<ModalidadeArt231>,
    excecao_cpp_798_a: Option<bool>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct EsperadoCodigo {
    codigo: CodigoNormativo,
    multiplicador: u32,
    n_dias_efetivo: u32,
    disponibilizacao_dje: Option<Data>,
    data_publicacao: Option<Data>,
    comeco_efetivo: Data,
    inicio_contagem: Data,
    vencimento: Data,
}

#[derive(Deserialize)]
struct CatalogoRegras {
    versao_schema: u32,
    regras: Vec<ItemRegraCatalogo>,
}

#[derive(Deserialize)]
struct ItemRegraCatalogo {
    id: String,
    codigo: CodigoNormativo,
    prazo_padrao_dias: Option<u32>,
}

#[test]
fn vetores_codigos_reais_contra_nacionais() -> Result<(), String> {
    let cal_dir = dir_calendario();
    let cal = Calendario::carregar_arquivo(&cal_dir.join("nacionais.json"))
        .map_err(|e| format!("falha ao carregar nacionais.json: {e}"))?;
    let bruto = fs::read_to_string(cal_dir.join("vetores-codigos.json"))
        .map_err(|e| format!("falha ao ler vetores-codigos.json: {e}"))?;
    let doc: ArquivoVetoresCodigos =
        serde_json::from_str(&bruto).map_err(|e| format!("JSON inválido: {e}"))?;

    assert_eq!(doc.versao_schema, 1);
    assert_eq!(doc.calendario, "nacionais.json");
    assert!(
        doc.vetores.len() >= 25,
        "esperados ao menos 25 vetores, obtidos {}",
        doc.vetores.len()
    );

    let filtro = FiltroAbrangencia::nacional();
    let mut ids = HashSet::new();
    let mut regras_cobertas = HashSet::new();

    for v in &doc.vetores {
        assert!(ids.insert(v.id.clone()), "id duplicado: {}", v.id);
        regras_cobertas.insert(v.regra.id());

        let opcoes = OpcoesCodigo {
            autos_fisicos: v.opcoes.autos_fisicos.unwrap_or(true),
            dobra: v.opcoes.dobra.unwrap_or(false),
            disponibilizacao_dje: v.opcoes.disponibilizacao_dje,
            modalidade_art231: v.opcoes.modalidade_art231,
            excecao_cpp_798_a: v.opcoes.excecao_cpp_798_a.unwrap_or(false),
        };

        let res = calcular_prazo_codigo(v.regra, v.comeco, v.dias, opcoes, &cal, &filtro)
            .map_err(|e| format!("{}: erro no cálculo: {e}", v.id))?;

        assert_eq!(res.codigo, v.esperado.codigo, "{}: codigo", v.id);
        assert_eq!(res.regra_aplicada, v.regra, "{}: regra_aplicada", v.id);
        assert_eq!(
            res.multiplicador, v.esperado.multiplicador,
            "{}: multiplicador",
            v.id
        );
        assert_eq!(
            res.n_dias_efetivo, v.esperado.n_dias_efetivo,
            "{}: n_dias_efetivo",
            v.id
        );
        assert_eq!(
            res.disponibilizacao_dje, v.esperado.disponibilizacao_dje,
            "{}: disponibilizacao_dje",
            v.id
        );
        assert_eq!(
            res.data_publicacao, v.esperado.data_publicacao,
            "{}: data_publicacao",
            v.id
        );
        assert_eq!(
            res.resultado.comeco_efetivo, v.esperado.comeco_efetivo,
            "{}: comeco_efetivo",
            v.id
        );
        assert_eq!(
            res.resultado.inicio_contagem, v.esperado.inicio_contagem,
            "{}: inicio_contagem",
            v.id
        );
        assert_eq!(
            res.resultado.vencimento, v.esperado.vencimento,
            "{}: vencimento",
            v.id
        );
    }

    assert!(
        regras_cobertas.len() >= 14,
        "cobertura de regras insuficiente: {regras_cobertas:?}"
    );
    Ok(())
}

#[test]
fn catalogo_regras_codigos_bate_com_enum_rust() -> Result<(), String> {
    let bruto = fs::read_to_string(dir_calendario().join("regras-codigos.json"))
        .map_err(|e| format!("falha ao ler regras-codigos.json: {e}"))?;
    let cat: CatalogoRegras =
        serde_json::from_str(&bruto).map_err(|e| format!("JSON inválido: {e}"))?;
    assert_eq!(cat.versao_schema, 1);

    for item in &cat.regras {
        let (regra, _) = CodigoRegra::de_id(&item.id)
            .ok_or_else(|| format!("regra do catálogo ausente em CodigoRegra: {}", item.id))?;
        assert_eq!(regra.id(), item.id);
        assert_eq!(regra.codigo_normativo(), item.codigo);
        assert_eq!(regra.prazo_padrao_dias(), item.prazo_padrao_dias);
    }
    Ok(())
}

#[test]
fn erro_quando_dias_omitido_sem_prazo_padrao() {
    let cal = Calendario::vazio();
    let filtro = FiltroAbrangencia::nacional();
    let seg = Data::nova(2026, 4, 6).expect("data válida");

    let err = calcular_prazo_codigo(
        CodigoRegra::CltArt775,
        seg,
        None,
        OpcoesCodigo::default(),
        &cal,
        &filtro,
    )
    .expect_err("CLT art. 775 sem --dias deve falhar");
    assert!(matches!(err, ErroPrazoCodigo::DiasObrigatorio { .. }));
}

#[test]
fn cli_calcular_com_codigo_e_opcoes() {
    let cal_path = dir_calendario().join("nacionais.json");

    // CPC art. 1.003 § 5º sem --dias (usa 15 padrão) e --dobra
    let out_rec = Command::new(bin_path())
        .args([
            "calcular",
            "--codigo",
            "cpc-art-1003-par5",
            "--comeco",
            "2026-04-06",
            "--dobra",
            "--calendario",
        ])
        .arg(&cal_path)
        .output()
        .expect("executa cli cpc-art-1003-par5");
    assert!(
        out_rec.status.success(),
        "stderr: {}",
        String::from_utf8_lossy(&out_rec.stderr)
    );
    let res_rec: ResultadoPrazoCodigo =
        serde_json::from_slice(&out_rec.stdout).expect("JSON válido ResultadoPrazoCodigo");
    assert_eq!(res_rec.multiplicador, 2);
    assert_eq!(res_rec.n_dias_efetivo, 30);
    assert_eq!(res_rec.resultado.vencimento.para_iso(), "2026-05-20");

    // CPC art. 229 com --autos-eletronicos (sem dobra)
    let out_elet = Command::new(bin_path())
        .args([
            "calcular",
            "--codigo",
            "cpc-art-229",
            "--comeco",
            "2026-04-06",
            "--dias",
            "15",
            "--autos-eletronicos",
            "--calendario",
        ])
        .arg(&cal_path)
        .output()
        .expect("executa cli cpc-art-229 autos eletronicos");
    assert!(out_elet.status.success());
    let res_elet: ResultadoPrazoCodigo =
        serde_json::from_slice(&out_elet.stdout).expect("JSON válido");
    assert_eq!(res_elet.multiplicador, 1);
    assert_eq!(res_elet.resultado.vencimento.para_iso(), "2026-04-28");

    // CPP art. 798-A com e sem --excecao-798-a
    let out_cpp_susp = Command::new(bin_path())
        .args([
            "calcular",
            "--codigo",
            "cpp-art-798-a",
            "--comeco",
            "2025-12-18",
            "--dias",
            "5",
            "--calendario",
        ])
        .arg(&cal_path)
        .output()
        .expect("executa cli cpp-art-798-a");
    assert!(out_cpp_susp.status.success());
    let res_cpp_susp: ResultadoPrazoCodigo =
        serde_json::from_slice(&out_cpp_susp.stdout).expect("JSON válido");
    assert_eq!(res_cpp_susp.resultado.vencimento.para_iso(), "2026-01-26");

    let out_cpp_exc = Command::new(bin_path())
        .args([
            "calcular",
            "--codigo",
            "cpp-art-798-a",
            "--comeco",
            "2025-12-18",
            "--dias",
            "5",
            "--excecao-798-a",
            "--calendario",
        ])
        .arg(&cal_path)
        .output()
        .expect("executa cli cpp-art-798-a excecao");
    assert!(out_cpp_exc.status.success());
    let res_cpp_exc: ResultadoPrazoCodigo =
        serde_json::from_slice(&out_cpp_exc.stdout).expect("JSON válido");
    assert_eq!(res_cpp_exc.resultado.vencimento.para_iso(), "2025-12-23");
}
