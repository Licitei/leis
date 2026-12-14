//! Testes de leitura, validação e filtragem de calendário.

use prazos::calendario::{intervalo_anual_contem, Calendario, ErroCalendario, FiltroAbrangencia};
use prazos::data::Data;

const fn norma_exemplo() -> &'static str {
    r#"{
        "urn_lexml": "urn:lex:br:federal:lei:2015-03-16;13105",
        "artigo": "art. 220",
        "link_oficial": "https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2015/lei/l13105.htm",
        "trecho": "Suspende-se o curso do prazo processual nos dias compreendidos entre 20 de dezembro e 20 de janeiro, inclusive.",
        "sha256_trecho": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
        "arquivo_corpus": null
    }"#
}

fn doc_com_registros(registros_json: &str) -> String {
    format!(
        r#"{{
            "versao_schema": 1,
            "descricao": "Calendário de teste",
            "registros": [{registros_json}]
        }}"#
    )
}

#[test]
fn carrega_todas_regras_e_abrangencias() {
    let json = doc_com_registros(&format!(
        r#"
        {{
            "id": "natal",
            "nome": "Natal",
            "regra": {{"tipo": "data_fixa", "mes": 12, "dia": 25}},
            "abrangencia": {{"escopo": "nacional", "codigo": "BR"}},
            "tipo": "feriado",
            "norma": {norma},
            "vigente_de": "2000-01-01",
            "vigente_ate": null
        }},
        {{
            "id": "recesso-forense",
            "nome": "Recesso forense",
            "regra": {{"tipo": "intervalo_anual", "inicio_mes": 12, "inicio_dia": 20, "fim_mes": 1, "fim_dia": 20}},
            "abrangencia": {{"escopo": "nacional", "codigo": "BR"}},
            "tipo": "recesso",
            "norma": {norma},
            "vigente_de": "2016-03-18",
            "vigente_ate": null
        }},
        {{
            "id": "sexta-santa",
            "nome": "Sexta-feira Santa",
            "regra": {{"tipo": "movel_pascoa", "deslocamento_dias": -2}},
            "abrangencia": {{"escopo": "nacional", "codigo": "BR"}},
            "tipo": "feriado",
            "norma": {norma},
            "vigente_de": "2000-01-01",
            "vigente_ate": null
        }},
        {{
            "id": "carnaval-movel",
            "nome": "Recesso de Carnaval",
            "regra": {{"tipo": "movel_pascoa_intervalo", "deslocamento_inicio": -48, "deslocamento_fim": -47}},
            "abrangencia": {{"escopo": "tribunal", "codigo": "TJSP"}},
            "tipo": "ponto_facultativo",
            "norma": {norma},
            "vigente_de": "2000-01-01",
            "vigente_ate": null
        }},
        {{
            "id": "indisponibilidade-sp",
            "nome": "Indisponibilidade PJe",
            "regra": {{"tipo": "data_unica", "data": "2026-05-11"}},
            "abrangencia": {{"escopo": "uf", "codigo": "SP"}},
            "tipo": "indisponibilidade",
            "norma": {norma},
            "vigente_de": "2026-05-11",
            "vigente_ate": "2026-05-11",
            "observacao": "Certidão técnica"
        }}
        "#,
        norma = norma_exemplo()
    ));

    let cal = Calendario::carregar_json_str(&json).expect("calendário válido");
    assert_eq!(cal.registros().len(), 5);

    let filtro_br = FiltroAbrangencia::nacional();
    let ev_natal = cal.eventos_em(Data::nova(2026, 12, 25).expect("data"), &filtro_br);
    assert_eq!(ev_natal.len(), 2);

    let ev_jan = cal.eventos_em(Data::nova(2026, 1, 15).expect("data"), &filtro_br);
    assert_eq!(ev_jan.len(), 1);
    assert_eq!(ev_jan[0].id, "recesso-forense");

    let ev_jan_2016 = cal.eventos_em(Data::nova(2016, 1, 15).expect("data"), &filtro_br);
    assert!(ev_jan_2016.is_empty());

    let ev_sexta = cal.eventos_em(Data::nova(2026, 4, 3).expect("data"), &filtro_br);
    assert_eq!(ev_sexta.len(), 1);
    assert_eq!(ev_sexta[0].id, "sexta-santa");

    let filtro_tjsp = FiltroAbrangencia::nacional().com_tribunal("TJSP");
    assert_eq!(
        cal.eventos_em(Data::nova(2026, 2, 16).expect("data"), &filtro_tjsp)
            .len(),
        1
    );
    assert!(cal
        .eventos_em(Data::nova(2026, 2, 16).expect("data"), &filtro_br)
        .is_empty());

    let filtro_sp = FiltroAbrangencia::nacional().com_uf("SP");
    assert_eq!(
        cal.eventos_em(Data::nova(2026, 5, 11).expect("data"), &filtro_sp)
            .len(),
        1
    );
}

#[test]
fn rejeita_erros_de_schema_e_validacao() {
    let v2 = r#"{"versao_schema": 2, "descricao": "x", "registros": []}"#;
    assert!(matches!(
        Calendario::carregar_json_str(v2),
        Err(ErroCalendario::VersaoSchemaInvalida { obtida: 2 })
    ));

    let extra_doc = r#"{"versao_schema": 1, "descricao": "x", "registros": [], "extra": 1}"#;
    assert!(matches!(
        Calendario::carregar_json_str(extra_doc),
        Err(ErroCalendario::Json { .. })
    ));

    let norma_vazia = doc_com_registros(
        r#"{
            "id": "teste",
            "nome": "Teste",
            "regra": {"tipo": "data_fixa", "mes": 1, "dia": 1},
            "abrangencia": {"escopo": "nacional", "codigo": "BR"},
            "tipo": "feriado",
            "norma": {
                "urn_lexml": "urn:lex:br:federal:lei:2000;1",
                "artigo": "   ",
                "link_oficial": "https://www.planalto.gov.br/x",
                "trecho": "texto",
                "sha256_trecho": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
            },
            "vigente_de": "2000-01-01",
            "vigente_ate": null
        }"#,
    );
    assert!(matches!(
        Calendario::carregar_json_str(&norma_vazia),
        Err(ErroCalendario::CampoVazio {
            campo: "artigo",
            ..
        })
    ));

    let vigencia_inv = doc_com_registros(&format!(
        r#"{{
            "id": "teste",
            "nome": "Teste",
            "regra": {{"tipo": "data_fixa", "mes": 1, "dia": 1}},
            "abrangencia": {{"escopo": "nacional", "codigo": "BR"}},
            "tipo": "feriado",
            "norma": {norma},
            "vigente_de": "2026-12-31",
            "vigente_ate": "2026-01-01"
        }}"#,
        norma = norma_exemplo()
    ));
    assert!(matches!(
        Calendario::carregar_json_str(&vigencia_inv),
        Err(ErroCalendario::VigenciaInvalida { .. })
    ));
}

#[test]
fn rejeita_campos_desconhecidos_em_subobjetos() {
    let extra_regra = doc_com_registros(&format!(
        r#"{{
            "id": "teste",
            "nome": "Teste",
            "regra": {{"tipo": "data_fixa", "mes": 1, "dia": 1, "invalido": true}},
            "abrangencia": {{"escopo": "nacional", "codigo": "BR"}},
            "tipo": "feriado",
            "norma": {norma},
            "vigente_de": "2000-01-01",
            "vigente_ate": null
        }}"#,
        norma = norma_exemplo()
    ));
    assert!(matches!(
        Calendario::carregar_json_str(&extra_regra),
        Err(ErroCalendario::Json { .. })
    ));

    let extra_abr = doc_com_registros(&format!(
        r#"{{
            "id": "teste",
            "nome": "Teste",
            "regra": {{"tipo": "data_fixa", "mes": 1, "dia": 1}},
            "abrangencia": {{"escopo": "nacional", "codigo": "BR", "extra": 1}},
            "tipo": "feriado",
            "norma": {norma},
            "vigente_de": "2000-01-01",
            "vigente_ate": null
        }}"#,
        norma = norma_exemplo()
    ));
    assert!(matches!(
        Calendario::carregar_json_str(&extra_abr),
        Err(ErroCalendario::Json { .. })
    ));

    let extra_norma = doc_com_registros(
        r#"{
            "id": "teste",
            "nome": "Teste",
            "regra": {"tipo": "data_fixa", "mes": 1, "dia": 1},
            "abrangencia": {"escopo": "nacional", "codigo": "BR"},
            "tipo": "feriado",
            "norma": {
                "urn_lexml": "urn:lex:br:federal:lei:2000;1",
                "artigo": "art. 1º",
                "link_oficial": "https://www.planalto.gov.br/x",
                "trecho": "texto",
                "sha256_trecho": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
                "extra": 1
            },
            "vigente_de": "2000-01-01",
            "vigente_ate": null
        }"#,
    );
    assert!(matches!(
        Calendario::carregar_json_str(&extra_norma),
        Err(ErroCalendario::Json { .. })
    ));
}

#[test]
fn rejeita_abrangencia_invalida_e_id_duplicado() {
    let uf_inv = doc_com_registros(&format!(
        r#"{{
            "id": "teste",
            "nome": "Teste",
            "regra": {{"tipo": "data_fixa", "mes": 1, "dia": 1}},
            "abrangencia": {{"escopo": "uf", "codigo": "XX"}},
            "tipo": "feriado",
            "norma": {norma},
            "vigente_de": "2000-01-01",
            "vigente_ate": null
        }}"#,
        norma = norma_exemplo()
    ));
    assert!(matches!(
        Calendario::carregar_json_str(&uf_inv),
        Err(ErroCalendario::AbrangenciaInvalida { .. })
    ));

    let dup = doc_com_registros(&format!(
        r#"
        {{
            "id": "dup",
            "nome": "Um",
            "regra": {{"tipo": "data_fixa", "mes": 1, "dia": 1}},
            "abrangencia": {{"escopo": "nacional", "codigo": "BR"}},
            "tipo": "feriado",
            "norma": {norma},
            "vigente_de": "2000-01-01",
            "vigente_ate": null
        }},
        {{
            "id": "dup",
            "nome": "Dois",
            "regra": {{"tipo": "data_fixa", "mes": 1, "dia": 2}},
            "abrangencia": {{"escopo": "nacional", "codigo": "BR"}},
            "tipo": "feriado",
            "norma": {norma},
            "vigente_de": "2000-01-01",
            "vigente_ate": null
        }}
        "#,
        norma = norma_exemplo()
    ));
    assert!(matches!(
        Calendario::carregar_json_str(&dup),
        Err(ErroCalendario::IdDuplicado { .. })
    ));
}

#[test]
fn bissexto_e_virada_de_ano() {
    assert!(intervalo_anual_contem(12, 20, 1, 20, 12, 20));
    assert!(intervalo_anual_contem(12, 20, 1, 20, 12, 31));
    assert!(intervalo_anual_contem(12, 20, 1, 20, 1, 1));
    assert!(intervalo_anual_contem(12, 20, 1, 20, 1, 20));
    assert!(!intervalo_anual_contem(12, 20, 1, 20, 12, 19));
    assert!(!intervalo_anual_contem(12, 20, 1, 20, 1, 21));

    let json = doc_com_registros(&format!(
        r#"{{
            "id": "bissexto",
            "nome": "Dia bissexto",
            "regra": {{"tipo": "data_fixa", "mes": 2, "dia": 29}},
            "abrangencia": {{"escopo": "nacional", "codigo": "BR"}},
            "tipo": "feriado",
            "norma": {norma},
            "vigente_de": "2000-01-01",
            "vigente_ate": null
        }}"#,
        norma = norma_exemplo()
    ));
    let cal = Calendario::carregar_json_str(&json).expect("calendário válido");
    let filtro = FiltroAbrangencia::nacional();
    assert_eq!(
        cal.eventos_em(Data::nova(2024, 2, 29).expect("data"), &filtro)
            .len(),
        1
    );
    assert!(cal
        .eventos_em(Data::nova(2025, 2, 28).expect("data"), &filtro)
        .is_empty());
}

#[test]
fn carrega_municipais_capitais_reais() -> Result<(), String> {
    let path = std::path::Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../dados/calendario/municipais-capitais.json");
    let cal = Calendario::carregar_arquivo(&path)
        .map_err(|e| format!("erro ao carregar municipais-capitais.json: {e}"))?;
    assert!(
        cal.registros().len() >= 50,
        "esperados ao menos 50 registros municipais de capitais"
    );

    let filtro_sp = FiltroAbrangencia::nacional()
        .sem_nacional()
        .com_municipio_ibge("3550308");
    assert_eq!(
        cal.eventos_em(Data::nova(2026, 1, 25).expect("data"), &filtro_sp)
            .len(),
        1
    );
    assert_eq!(
        cal.eventos_em(Data::nova(2020, 11, 20).expect("data"), &filtro_sp)
            .len(),
        1
    );

    let filtro_rj = FiltroAbrangencia::nacional()
        .sem_nacional()
        .com_municipio_ibge("3304557");
    assert_eq!(
        cal.eventos_em(Data::nova(2026, 1, 20).expect("data"), &filtro_rj)
            .len(),
        1
    );
    assert_eq!(
        cal.eventos_em(Data::nova(2026, 4, 23).expect("data"), &filtro_rj)
            .len(),
        1
    );

    let filtro_df = FiltroAbrangencia::nacional()
        .sem_nacional()
        .com_municipio_ibge("5300108");
    assert_eq!(
        cal.eventos_em(Data::nova(2026, 11, 30).expect("data"), &filtro_df)
            .len(),
        1
    );

    let filtro_for = FiltroAbrangencia::nacional()
        .sem_nacional()
        .com_municipio_ibge("2304400");
    assert_eq!(
        cal.eventos_em(Data::nova(2026, 4, 13).expect("data"), &filtro_for)
            .len(),
        1
    );
    assert!(cal
        .eventos_em(Data::nova(2027, 4, 13).expect("data"), &filtro_for)
        .is_empty());

    Ok(())
}
