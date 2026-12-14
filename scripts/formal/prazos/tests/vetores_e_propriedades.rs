//! Testes dos vetores reais 2015–2026 e propriedades determinísticas do motor CPC.

use std::collections::{BTreeSet, HashSet};
use std::fs;
use std::path::{Path, PathBuf};

use prazos::calendario::{
    Abrangencia, Calendario, DocumentoCalendario, FiltroAbrangencia, Norma, RegistroCalendario,
    RegraData, TipoEvento,
};
use prazos::data::Data;
use prazos::motor::{calcular_prazo, motivos_nao_util, MotivoNaoUtil, PassoTrilha, Regime};
use serde::Deserialize;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct ArquivoVetores {
    versao_schema: u32,
    #[expect(dead_code, reason = "campo descritivo presente no JSON de vetores")]
    descricao: String,
    calendario: String,
    vetores: Vec<VetorCaso>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct VetorCaso {
    id: String,
    #[expect(dead_code, reason = "campo descritivo presente no JSON de vetores")]
    descricao: String,
    comeco: Data,
    dias: u32,
    regime: Regime,
    incluir_nacional: bool,
    tribunais: Vec<String>,
    esperado: EsperadoVetor,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct EsperadoVetor {
    comeco_efetivo: Data,
    inicio_contagem: Data,
    vencimento: Data,
    ids_normas_puladas: Vec<String>,
}

fn dir_calendario() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR")).join("../dados/calendario")
}

fn carregar_nacionais() -> Result<Calendario, String> {
    let path = dir_calendario().join("nacionais.json");
    Calendario::carregar_arquivo(&path).map_err(|e| format!("erro ao carregar nacionais.json: {e}"))
}

fn filtro_de_vetor(v: &VetorCaso) -> FiltroAbrangencia {
    let mut filtro = if v.incluir_nacional {
        FiltroAbrangencia::nacional()
    } else {
        FiltroAbrangencia::nacional().sem_nacional()
    };
    for trib in &v.tribunais {
        filtro = filtro.com_tribunal(trib);
    }
    filtro
}

fn verificar_metadados_norma(id_vetor: &str, passo: &str, motivos: &[MotivoNaoUtil]) {
    for motivo in motivos {
        if let MotivoNaoUtil::NormaCalendario { id, norma, .. } = motivo {
            assert!(
                !norma.urn_lexml.trim().is_empty(),
                "{id_vetor} ({passo}, {id}): urn_lexml vazio"
            );
            assert!(
                !norma.artigo.trim().is_empty(),
                "{id_vetor} ({passo}, {id}): artigo vazio"
            );
            assert!(
                !norma.link_oficial.trim().is_empty(),
                "{id_vetor} ({passo}, {id}): link_oficial vazio"
            );
            assert!(
                !norma.sha256_trecho.trim().is_empty(),
                "{id_vetor} ({passo}, {id}): sha256_trecho vazio"
            );
        }
    }
}

#[test]
fn vetores_reais_2015_a_2026_contra_nacionais() -> Result<(), String> {
    let cal = carregar_nacionais()?;
    let vetores_path = dir_calendario().join("vetores-2015-2026.json");
    let conteudo = fs::read_to_string(&vetores_path)
        .map_err(|e| format!("falha ao ler {}: {e}", vetores_path.display()))?;
    let arquivo: ArquivoVetores = serde_json::from_str(&conteudo)
        .map_err(|e| format!("JSON inválido em vetores-2015-2026.json: {e}"))?;

    assert_eq!(arquivo.versao_schema, 1);
    assert_eq!(arquivo.calendario, "nacionais.json");
    assert!(
        arquivo.vetores.len() >= 30,
        "esperados ao menos 30 vetores, obtidos {}",
        arquivo.vetores.len()
    );

    let mut anos_cobertos = BTreeSet::new();
    let mut ids_unicos = HashSet::new();

    for v in &arquivo.vetores {
        assert!(
            ids_unicos.insert(v.id.clone()),
            "id de vetor duplicado: {}",
            v.id
        );
        anos_cobertos.insert(v.comeco.ano);
        anos_cobertos.insert(v.esperado.vencimento.ano);

        let filtro = filtro_de_vetor(v);
        let res = calcular_prazo(v.comeco, v.dias, v.regime, &cal, &filtro)
            .map_err(|e| format!("{}: erro de cálculo: {e}", v.id))?;

        assert_eq!(
            res.comeco_efetivo, v.esperado.comeco_efetivo,
            "{}: comeco_efetivo divergente",
            v.id
        );
        assert_eq!(
            res.inicio_contagem, v.esperado.inicio_contagem,
            "{}: inicio_contagem divergente",
            v.id
        );
        assert_eq!(
            res.vencimento, v.esperado.vencimento,
            "{}: vencimento divergente",
            v.id
        );

        let mut normas_na_trilha = BTreeSet::new();
        for passo in &res.trilha {
            match passo {
                PassoTrilha::ProrrogacaoComeco { motivos, .. } => {
                    verificar_metadados_norma(&v.id, "prorrogacao_comeco", motivos);
                    for m in motivos {
                        if let MotivoNaoUtil::NormaCalendario { id, .. } = m {
                            normas_na_trilha.insert(id.clone());
                        }
                    }
                }
                PassoTrilha::Pulado { motivos, .. } => {
                    verificar_metadados_norma(&v.id, "pulado", motivos);
                    for m in motivos {
                        if let MotivoNaoUtil::NormaCalendario { id, .. } = m {
                            normas_na_trilha.insert(id.clone());
                        }
                    }
                }
                PassoTrilha::ProrrogacaoVencimento { motivos, .. } => {
                    verificar_metadados_norma(&v.id, "prorrogacao_vencimento", motivos);
                    for m in motivos {
                        if let MotivoNaoUtil::NormaCalendario { id, .. } = m {
                            normas_na_trilha.insert(id.clone());
                        }
                    }
                }
                PassoTrilha::ContadoCorrido {
                    motivos_nao_util, ..
                } => {
                    verificar_metadados_norma(&v.id, "contado_corrido", motivos_nao_util);
                }
                PassoTrilha::ContadoUtil { .. } => {}
            }
        }

        for id_esp in &v.esperado.ids_normas_puladas {
            assert!(
                normas_na_trilha.contains(id_esp),
                "{}: norma esperada '{id_esp}' não apareceu na trilha (obtidas: {normas_na_trilha:?})",
                v.id
            );
        }
        let esperadas: BTreeSet<String> = v.esperado.ids_normas_puladas.iter().cloned().collect();
        assert_eq!(
            normas_na_trilha, esperadas,
            "{}: conjunto de normas puladas/prorrogadas difere do esperado",
            v.id
        );
    }

    for ano in 2015..=2026 {
        assert!(
            anos_cobertos.contains(&ano),
            "ano {ano} sem cobertura em vetores-2015-2026.json"
        );
    }

    Ok(())
}

/// PRNG determinístico xorshift64 sem dependências externas.
struct Xorshift64 {
    estado: u64,
}

impl Xorshift64 {
    const fn novo(semente: u64) -> Self {
        Self {
            estado: if semente == 0 {
                0x9E37_79B9_7F4A_7C15
            } else {
                semente
            },
        }
    }

    const fn proximo(&mut self) -> u64 {
        let mut x = self.estado;
        x ^= x << 13;
        x ^= x >> 7;
        x ^= x << 17;
        self.estado = x;
        x
    }

    const fn faixa_u32(&mut self, min_inc: u32, max_inc: u32) -> u32 {
        let span = (max_inc - min_inc) as u64 + 1;
        #[expect(
            clippy::cast_possible_truncation,
            reason = "módulo por span <= u32::MAX cabe em u32"
        )]
        let offset = (self.proximo() % span) as u32;
        min_inc + offset
    }

    const fn faixa_i64(&mut self, min_inc: i64, max_inc: i64) -> i64 {
        let span = min_inc.abs_diff(max_inc) + 1;
        #[expect(
            clippy::cast_possible_wrap,
            reason = "offset < span <= i64::MAX cabe em i64 quando faixa <= i64::MAX"
        )]
        let offset = (self.proximo() % span) as i64;
        min_inc + offset
    }
}

fn data_aleatoria_2015_2030(rng: &mut Xorshift64) -> Result<Data, String> {
    let min_z = Data::nova(2015, 1, 1)
        .ok_or_else(|| "data mínima inválida".to_owned())?
        .para_dias();
    let max_z = Data::nova(2030, 12, 31)
        .ok_or_else(|| "data máxima inválida".to_owned())?
        .para_dias();
    let z = rng.faixa_i64(min_z, max_z);
    Ok(Data::de_dias(z))
}

const fn norma_sintetica() -> Norma {
    Norma {
        urn_lexml: String::new(),
        artigo: String::new(),
        link_oficial: String::new(),
        trecho: String::new(),
        sha256_trecho: String::new(),
        arquivo_corpus: None,
    }
}

fn construir_norma_valida() -> Norma {
    let mut n = norma_sintetica();
    "urn:lex:br:federal:lei:2026;1".clone_into(&mut n.urn_lexml);
    "art. 1º".clone_into(&mut n.artigo);
    "https://www.planalto.gov.br/ccivil_03/leis/teste.htm".clone_into(&mut n.link_oficial);
    "Dia não útil sintético para teste de propriedade.".clone_into(&mut n.trecho);
    "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
        .clone_into(&mut n.sha256_trecho);
    n
}

fn adicionar_moveis_sinteticos(
    rng: &mut Xorshift64,
    indice: usize,
    norma: &Norma,
    vig_de: Data,
    registros: &mut Vec<RegistroCalendario>,
) -> Result<(), String> {
    if rng.proximo().is_multiple_of(2) {
        let desl = i32::try_from(rng.faixa_i64(-50, 70))
            .map_err(|e| format!("deslocamento inválido: {e}"))?;
        registros.push(RegistroCalendario {
            id: format!("sint-pascoa-{indice}"),
            nome: "Móvel Páscoa sintético".to_owned(),
            regra: RegraData::MovelPascoa {
                deslocamento_dias: desl,
            },
            abrangencia: Abrangencia::Tribunal("JF".to_owned()),
            tipo: TipoEvento::Feriado,
            norma: norma.clone(),
            vigente_de: vig_de,
            vigente_ate: None,
            observacao: None,
        });
    }

    if rng.proximo().is_multiple_of(3) {
        let ini = i32::try_from(rng.faixa_i64(-50, 20))
            .map_err(|e| format!("deslocamento inicial inválido: {e}"))?;
        let span = i32::try_from(rng.faixa_i64(1, 5)).map_err(|e| format!("span inválido: {e}"))?;
        registros.push(RegistroCalendario {
            id: format!("sint-pascoa-int-{indice}"),
            nome: "Intervalo Páscoa sintético".to_owned(),
            regra: RegraData::MovelPascoaIntervalo {
                deslocamento_inicio: ini,
                deslocamento_fim: ini + span,
            },
            abrangencia: Abrangencia::Nacional("BR".to_owned()),
            tipo: TipoEvento::PontoFacultativo,
            norma: norma.clone(),
            vigente_de: vig_de,
            vigente_ate: None,
            observacao: None,
        });
    }

    if rng.proximo().is_multiple_of(3) {
        let (im, id, fm, fd) = if rng.proximo().is_multiple_of(2) {
            (12, 20, 1, 20)
        } else {
            let m = rng.faixa_u32(2, 11);
            let d = rng.faixa_u32(1, 15);
            (m, d, m, d + rng.faixa_u32(1, 10))
        };
        registros.push(RegistroCalendario {
            id: format!("sint-recesso-{indice}"),
            nome: "Recesso sintético".to_owned(),
            regra: RegraData::IntervaloAnual {
                inicio_mes: im,
                inicio_dia: id,
                fim_mes: fm,
                fim_dia: fd,
            },
            abrangencia: Abrangencia::Nacional("BR".to_owned()),
            tipo: TipoEvento::Recesso,
            norma: norma.clone(),
            vigente_de: vig_de,
            vigente_ate: None,
            observacao: None,
        });
    }

    Ok(())
}

fn gerar_calendario_sintetico(rng: &mut Xorshift64, indice: usize) -> Result<Calendario, String> {
    let mut registros = Vec::new();
    let norma = construir_norma_valida();
    let vig_de = Data::nova(2014, 1, 1).ok_or_else(|| "vig_de inválida".to_owned())?;

    let qtd_fixos = rng.faixa_u32(0, 4);
    for j in 0..qtd_fixos {
        let mes = rng.faixa_u32(1, 12);
        let dia_max = nucleo_legal::dias_no_mes(2025, mes);
        let dia = rng.faixa_u32(1, dia_max);
        registros.push(RegistroCalendario {
            id: format!("sint-fixo-{indice}-{j}"),
            nome: format!("Feriado fixo sintético {j}"),
            regra: RegraData::DataFixa { mes, dia },
            abrangencia: Abrangencia::Nacional("BR".to_owned()),
            tipo: TipoEvento::Feriado,
            norma: norma.clone(),
            vigente_de: vig_de,
            vigente_ate: None,
            observacao: None,
        });
    }

    let qtd_unicos = rng.faixa_u32(0, 5);
    for j in 0..qtd_unicos {
        let data = data_aleatoria_2015_2030(rng)?;
        registros.push(RegistroCalendario {
            id: format!("sint-unico-{indice}-{j}"),
            nome: format!("Suspensão única sintética {j}"),
            regra: RegraData::DataUnica { data },
            abrangencia: if rng.proximo().is_multiple_of(2) {
                Abrangencia::Nacional("BR".to_owned())
            } else {
                Abrangencia::Tribunal("JF".to_owned())
            },
            tipo: TipoEvento::Suspensao,
            norma: norma.clone(),
            vigente_de: vig_de,
            vigente_ate: None,
            observacao: None,
        });
    }

    adicionar_moveis_sinteticos(rng, indice, &norma, vig_de, &mut registros)?;

    let doc = DocumentoCalendario {
        versao_schema: 1,
        descricao: format!("Calendário sintético {indice}"),
        registros,
    };
    let json = serde_json::to_string(&doc).map_err(|e| format!("erro serde: {e}"))?;
    Calendario::carregar_json_str(&json).map_err(|e| format!("calendário sintético inválido: {e}"))
}

fn contar_dias_uteis_no_intervalo(
    inicio_excl: Data,
    fim_incl: Data,
    cal: &Calendario,
    filtro: &FiltroAbrangencia,
) -> Result<u32, String> {
    let z_ini = inicio_excl.para_dias();
    let z_fim = fim_incl.para_dias();
    let mut total: u32 = 0;
    let mut z = z_ini + 1;
    while z <= z_fim {
        let d = Data::de_dias(z);
        if motivos_nao_util(d, cal, filtro).is_empty() {
            total = total
                .checked_add(1)
                .ok_or_else(|| "estouro ao contar dias úteis".to_owned())?;
        }
        z += 1;
    }
    Ok(total)
}

fn verificar_monotonicidade(
    cal: &Calendario,
    filtro: &FiltroAbrangencia,
    c1: Data,
    c2: Data,
    n1: u32,
    n2: u32,
) -> Result<(), String> {
    let util_base = calcular_prazo(c1, n1, Regime::Uteis, cal, filtro)
        .map_err(|e| format!("uteis(c1, n1) falhou: {e}"))?;
    let corrido_base = calcular_prazo(c1, n1, Regime::Corridos, cal, filtro)
        .map_err(|e| format!("corridos(c1, n1) falhou: {e}"))?;

    if n1 < n2 {
        let util_maior = calcular_prazo(c1, n2, Regime::Uteis, cal, filtro)
            .map_err(|e| format!("uteis(c1, n2) falhou: {e}"))?;
        let corrido_maior = calcular_prazo(c1, n2, Regime::Corridos, cal, filtro)
            .map_err(|e| format!("corridos(c1, n2) falhou: {e}"))?;
        assert!(
            util_base.vencimento < util_maior.vencimento,
            "monotonicidade estrita violada para Uteis: c={c1}, n1={n1}->{0}, n2={n2}->{1}",
            util_base.vencimento,
            util_maior.vencimento
        );
        assert!(
            corrido_base.vencimento <= corrido_maior.vencimento,
            "monotonicidade fraca violada para Corridos: c={c1}, n1={n1}->{0}, n2={n2}->{1}",
            corrido_base.vencimento,
            corrido_maior.vencimento
        );
    }

    let (data_menor, data_maior) = if c1 <= c2 { (c1, c2) } else { (c2, c1) };
    let util_inicio = calcular_prazo(data_menor, n1, Regime::Uteis, cal, filtro)
        .map_err(|e| format!("uteis(data_menor, n1) falhou: {e}"))?;
    let util_fim = calcular_prazo(data_maior, n1, Regime::Uteis, cal, filtro)
        .map_err(|e| format!("uteis(data_maior, n1) falhou: {e}"))?;
    assert!(
        util_inicio.vencimento <= util_fim.vencimento,
        "monotonicidade em comeco (Uteis) violada: {data_menor}->{0} > {data_maior}->{1}",
        util_inicio.vencimento,
        util_fim.vencimento
    );

    let corrido_inicio = calcular_prazo(data_menor, n1, Regime::Corridos, cal, filtro)
        .map_err(|e| format!("corridos(data_menor, n1) falhou: {e}"))?;
    let corrido_fim = calcular_prazo(data_maior, n1, Regime::Corridos, cal, filtro)
        .map_err(|e| format!("corridos(data_maior, n1) falhou: {e}"))?;
    assert!(
        corrido_inicio.vencimento <= corrido_fim.vencimento,
        "monotonicidade em comeco (Corridos) violada: {data_menor}->{0} > {data_maior}->{1}",
        corrido_inicio.vencimento,
        corrido_fim.vencimento
    );

    Ok(())
}

fn verificar_propriedades_amostra(
    cal: &Calendario,
    filtro: &FiltroAbrangencia,
    c1: Data,
    c2: Data,
    n1: u32,
    n2: u32,
) -> Result<(), String> {
    let res_util = calcular_prazo(c1, n1, Regime::Uteis, cal, filtro)
        .map_err(|e| format!("uteis(c1, n1) falhou: {e}"))?;
    let res_corrido = calcular_prazo(c1, n1, Regime::Corridos, cal, filtro)
        .map_err(|e| format!("corridos(c1, n1) falhou: {e}"))?;

    // (a) Vencimento sempre útil.
    assert!(
        motivos_nao_util(res_util.vencimento, cal, filtro).is_empty(),
        "vencimento útil {0} tem motivos não úteis",
        res_util.vencimento
    );
    assert!(
        motivos_nao_util(res_corrido.vencimento, cal, filtro).is_empty(),
        "vencimento corrido {0} tem motivos não úteis",
        res_corrido.vencimento
    );
    assert!(
        motivos_nao_util(res_util.comeco_efetivo, cal, filtro).is_empty(),
        "comeco_efetivo {0} deve ser útil",
        res_util.comeco_efetivo
    );
    assert!(
        motivos_nao_util(res_util.inicio_contagem, cal, filtro).is_empty(),
        "inicio_contagem {0} deve ser útil",
        res_util.inicio_contagem
    );

    // (b) Monotonicidade em n e em comeco.
    verificar_monotonicidade(cal, filtro, c1, c2, n1, n2)?;

    // (c) CPC art. 224: exclusão do começo, n dias úteis exatos em (comeco_efetivo, vencimento],
    // e exatamente n passos ContadoUtil na trilha.
    if n1 >= 1 {
        assert!(
            res_util.vencimento > res_util.comeco_efetivo,
            "exclusão do começo violada em Uteis: {} <= {}",
            res_util.vencimento,
            res_util.comeco_efetivo
        );
        assert!(
            res_corrido.vencimento > res_corrido.comeco_efetivo,
            "exclusão do começo violada em Corridos: {} <= {}",
            res_corrido.vencimento,
            res_corrido.comeco_efetivo
        );
    } else {
        assert_eq!(res_util.vencimento, res_util.comeco_efetivo);
        assert_eq!(res_corrido.vencimento, res_corrido.comeco_efetivo);
    }

    let uteis_contados_intervalo =
        contar_dias_uteis_no_intervalo(res_util.comeco_efetivo, res_util.vencimento, cal, filtro)?;
    assert_eq!(
        uteis_contados_intervalo, n1,
        "esperados {n1} dias úteis em ({}, {}], obtidos {uteis_contados_intervalo}",
        res_util.comeco_efetivo, res_util.vencimento
    );

    let mut passos_contados_util: u32 = 0;
    for passo in &res_util.trilha {
        if let PassoTrilha::ContadoUtil { ordinal, .. } = passo {
            passos_contados_util += 1;
            assert_eq!(*ordinal, passos_contados_util);
        }
    }
    assert_eq!(
        passos_contados_util, n1,
        "trilha deve conter exatamente {n1} passos ContadoUtil"
    );

    // (d) Dobra: calcular(calcular(c, n, Uteis).vencimento, n, Uteis) == calcular(c, 2*n, Uteis).
    let dobra_passo = calcular_prazo(res_util.vencimento, n1, Regime::Uteis, cal, filtro)
        .map_err(|e| format!("dobra passo 2 falhou: {e}"))?;
    let dobra_direta = calcular_prazo(c1, 2 * n1, Regime::Uteis, cal, filtro)
        .map_err(|e| format!("dobra direta falhou: {e}"))?;
    assert_eq!(
        dobra_passo.vencimento, dobra_direta.vencimento,
        "propriedade da dobra falhou para c={c1}, n={n1}"
    );

    // (e) Corridos vs úteis: relação com existência de dia não útil em (comeco_efetivo, comeco_efetivo + n].
    let ce_z = res_util.comeco_efetivo.para_dias();
    let limite_corrido_z = ce_z + i64::from(n1);
    let limite_corrido = Data::de_dias(limite_corrido_z);
    let existe_nao_util_no_intervalo = ((ce_z + 1)..=limite_corrido_z)
        .any(|z| !motivos_nao_util(Data::de_dias(z), cal, filtro).is_empty());

    if res_corrido.vencimento != res_util.vencimento {
        assert!(
            existe_nao_util_no_intervalo,
            "corridos ({}) != uteis ({}) sem dia não útil em ({}, {}]",
            res_corrido.vencimento, res_util.vencimento, res_util.comeco_efetivo, limite_corrido
        );
    }
    if !existe_nao_util_no_intervalo {
        assert_eq!(res_corrido.vencimento, res_util.vencimento);
        assert_eq!(res_util.vencimento, limite_corrido);
    }

    Ok(())
}

#[test]
fn propriedades_deterministicas_calendarios_sinteticos() -> Result<(), String> {
    let mut rng = Xorshift64::novo(0x2026_0405_1413_3224);
    let filtro_br = FiltroAbrangencia::nacional();
    let filtro_jf = FiltroAbrangencia::nacional().com_tribunal("JF");

    // 240 calendários sintéticos × 3 pares de entradas cada = 720 verificações completas.
    for idx in 0..240 {
        let cal = gerar_calendario_sintetico(&mut rng, idx)?;
        let filtro = if idx % 2 == 0 { &filtro_br } else { &filtro_jf };
        for _ in 0..3 {
            let c1 = data_aleatoria_2015_2030(&mut rng)?;
            let c2 = data_aleatoria_2015_2030(&mut rng)?;
            let a = rng.faixa_u32(0, 60);
            let b = rng.faixa_u32(0, 60);
            let (n1, n2) = match a.cmp(&b) {
                std::cmp::Ordering::Less => (a, b),
                std::cmp::Ordering::Greater => (b, a),
                std::cmp::Ordering::Equal => (a, (a + 1).min(60)),
            };
            verificar_propriedades_amostra(&cal, filtro, c1, c2, n1, n2)?;
        }
    }

    Ok(())
}

#[test]
fn propriedades_deterministicas_sobre_nacionais_2015_a_2030() -> Result<(), String> {
    let cal = carregar_nacionais()?;
    let mut rng = Xorshift64::novo(0x1310_5201_5203_0001);
    let filtro_br = FiltroAbrangencia::nacional();
    let filtro_jf = FiltroAbrangencia::nacional().com_tribunal("JF");

    // Amostra sistemática cobrindo cada ano de 2015 a 2030, incluindo dezembro/janeiro e Páscoa,
    // combinada com n em 0..=60.
    for ano in 2015_i64..=2030 {
        let datas_chave = [
            Data::nova(ano, 1, 1).ok_or_else(|| "jan 1 inválido".to_owned())?,
            Data::nova(ano, 2, 16).ok_or_else(|| "fev 16 inválido".to_owned())?,
            Data::nova(ano, 3, 29).ok_or_else(|| "mar 29 inválido".to_owned())?,
            Data::nova(ano, 4, 21).ok_or_else(|| "abr 21 inválido".to_owned())?,
            Data::nova(ano, 11, 20).ok_or_else(|| "nov 20 inválido".to_owned())?,
            Data::nova(ano, 12, 18).ok_or_else(|| "dez 18 inválido".to_owned())?,
            Data::nova(ano, 12, 25).ok_or_else(|| "dez 25 inválido".to_owned())?,
        ];
        for c1 in datas_chave {
            let c2 = data_aleatoria_2015_2030(&mut rng)?;
            let n1 = rng.faixa_u32(0, 60);
            let n2 = if n1 < 60 { n1 + 1 } else { 60 };
            verificar_propriedades_amostra(&cal, &filtro_br, c1, c2, n1, n2)?;
            verificar_propriedades_amostra(&cal, &filtro_jf, c1, c2, n1, n2)?;
        }
    }

    // Varredura exaustiva de n em 0..=60 para datas representativas em nacionais.json.
    let ancoras = [
        Data::nova(2015, 12, 18).ok_or_else(|| "2015-12-18 inválido".to_owned())?,
        Data::nova(2023, 11, 17).ok_or_else(|| "2023-11-17 inválido".to_owned())?,
        Data::nova(2024, 11, 19).ok_or_else(|| "2024-11-19 inválido".to_owned())?,
        Data::nova(2025, 4, 14).ok_or_else(|| "2025-04-14 inválido".to_owned())?,
        Data::nova(2025, 12, 22).ok_or_else(|| "2025-12-22 inválido".to_owned())?,
        Data::nova(2026, 3, 31).ok_or_else(|| "2026-03-31 inválido".to_owned())?,
    ];
    for c in ancoras {
        for n in 0..=60 {
            let n_prox = if n < 60 { n + 1 } else { 60 };
            let c_prox = c
                .somar_dias(1)
                .ok_or_else(|| "somar_dias falhou".to_owned())?;
            verificar_propriedades_amostra(&cal, &filtro_br, c, c_prox, n, n_prox)?;
            verificar_propriedades_amostra(&cal, &filtro_jf, c, c_prox, n, n_prox)?;
        }
    }

    Ok(())
}

#[test]
fn nucleo_legal_lista_equivale_ao_motor_sobre_vetores() -> Result<(), String> {
    let cal = carregar_nacionais()?;
    let vetores_path = dir_calendario().join("vetores-2015-2026.json");
    let conteudo = fs::read_to_string(&vetores_path)
        .map_err(|e| format!("falha ao ler {}: {e}", vetores_path.display()))?;
    let arquivo: ArquivoVetores = serde_json::from_str(&conteudo)
        .map_err(|e| format!("JSON inválido em vetores-2015-2026.json: {e}"))?;

    for v in &arquivo.vetores {
        let filtro = filtro_de_vetor(v);
        let res = calcular_prazo(v.comeco, v.dias, v.regime, &cal, &filtro)
            .map_err(|e| format!("{}: erro em calcular_prazo: {e}", v.id))?;
        let inicio_z = v.comeco.para_dias();
        let fim_z = res.vencimento.para_dias() + 64;
        let mut nao_uteis = Vec::new();
        for z in inicio_z..=fim_z {
            let d = Data::de_dias(z);
            if !cal.eventos_em(d, &filtro).is_empty() {
                nao_uteis.push(z);
            }
        }
        let janela = prazos::JANELA_MAX;
        let venc_z = match v.regime {
            Regime::Uteis => {
                let ce = res.comeco_efetivo.para_dias();
                let adv = nucleo_legal::avancar_uteis_lista(&nao_uteis, janela, ce, v.dias);
                assert_eq!(
                    adv,
                    res.vencimento.para_dias(),
                    "{}: avancar_uteis_lista",
                    v.id
                );
                nucleo_legal::vencimento_uteis_cpc_lista(&nao_uteis, janela, inicio_z, v.dias)
            }
            Regime::Corridos => nucleo_legal::vencimento_corridos_prorrogado_lista(
                &nao_uteis, janela, inicio_z, v.dias,
            ),
        };
        assert_eq!(
            venc_z,
            res.vencimento.para_dias(),
            "{}: divergência entre motor e nucleo_legal",
            v.id
        );
    }

    Ok(())
}
