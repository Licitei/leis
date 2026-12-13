//! Motor de cálculo de prazos processuais do CPC (arts. 219 e 224) com trilha auditável.

use core::fmt;

use serde::{Deserialize, Serialize};

use crate::calendario::{Abrangencia, Calendario, FiltroAbrangencia, Norma, TipoEvento};
use crate::data::Data;

/// Limite máximo de dias não úteis consecutivos antes de abortar contra calendário patológico.
pub const JANELA_MAX: u32 = 400;

/// Regime de contagem do prazo.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Regime {
    /// Dias úteis (CPC art. 219).
    Uteis,
    /// Dias corridos (CPC art. 224 caput + § 1º).
    Corridos,
}

/// Motivo pelo qual um dia foi classificado como não útil.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "motivo", rename_all = "snake_case")]
#[expect(
    clippy::large_enum_variant,
    reason = "NormaCalendario mantém Norma por valor para API direta e serialização limpa"
)]
pub enum MotivoNaoUtil {
    /// Sábado (`5`) ou domingo (`6`).
    FimDeSemana {
        /// Dia da semana (`5` = sábado, `6` = domingo).
        dia_semana: u8,
    },
    /// Evento normativo registrado no calendário.
    NormaCalendario {
        /// Identificador do registro no calendário.
        id: String,
        /// Nome do evento.
        nome: String,
        /// Tipo do evento (feriado, recesso, suspensão etc.).
        tipo: TipoEvento,
        /// Abrangência territorial ou judiciária.
        abrangencia: Abrangencia,
        /// Norma jurídica de suporte.
        norma: Norma,
    },
}

/// Passo individual da trilha de auditoria do cálculo do prazo.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "passo", rename_all = "snake_case")]
pub enum PassoTrilha {
    /// Dia do começo/publicação protraído por não ser útil (CPC art. 224 § 1º).
    ProrrogacaoComeco {
        /// Data não útil protraída.
        data: Data,
        /// Motivos que impediram o expediente útil.
        motivos: Vec<MotivoNaoUtil>,
    },
    /// Dia não útil pulado durante a contagem em dias úteis (CPC art. 219).
    Pulado {
        /// Data pulada.
        data: Data,
        /// Motivos do dia não útil.
        motivos: Vec<MotivoNaoUtil>,
    },
    /// Dia útil contado no regime [`Regime::Uteis`].
    ContadoUtil {
        /// Data contada.
        data: Data,
        /// Posição ordinal (`1..=n_dias`).
        ordinal: u32,
    },
    /// Dia corrido contado no regime [`Regime::Corridos`].
    ContadoCorrido {
        /// Data contada.
        data: Data,
        /// Posição ordinal (`1..=n_dias`).
        ordinal: u32,
        /// Eventuais motivos de não utilidade nessa data (informativo).
        motivos_nao_util: Vec<MotivoNaoUtil>,
    },
    /// Dia do vencimento nominal protraído por não ser útil (CPC art. 224 § 1º).
    ProrrogacaoVencimento {
        /// Data não útil protraída.
        data: Data,
        /// Motivos que prorrogaram o vencimento.
        motivos: Vec<MotivoNaoUtil>,
    },
}

/// Resultado completo e auditável do cálculo de um prazo processual.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct ResultadoPrazo {
    /// Data original informada como publicação ou começo.
    pub publicacao_ou_comeco: Data,
    /// Primeiro dia útil a partir de `publicacao_ou_comeco` (CPC art. 224 § 1º).
    pub comeco_efetivo: Data,
    /// Primeiro dia útil estritamente após `comeco_efetivo` (CPC art. 224 § 3º).
    pub inicio_contagem: Data,
    /// Vencimento nominal em dias corridos (`comeco_efetivo + n_dias`), se aplicável.
    pub vencimento_nominal: Option<Data>,
    /// Data final do vencimento do prazo.
    pub vencimento: Data,
    /// Regime aplicado (`uteis` ou `corridos`).
    pub regime: Regime,
    /// Quantidade de dias do prazo.
    pub n_dias: u32,
    /// Trilha cronológica completa dos dias examinados.
    pub trilha: Vec<PassoTrilha>,
}

/// Erros possíveis no cálculo de prazo.
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum ErroPrazo {
    /// Janela de [`JANELA_MAX`] dias consecutivos sem nenhum dia útil.
    SemDiaUtilNaJanela {
        /// Data onde a janela foi excedida.
        a_partir_de: Data,
        /// Tamanho da janela máxima.
        janela: u32,
    },
    /// O cálculo ultrapassou os limites representáveis de [`Data`].
    DataForaDoIntervalo {
        /// Última data válida antes do estouro.
        data: Data,
    },
}

impl fmt::Display for ErroPrazo {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::SemDiaUtilNaJanela {
                a_partir_de,
                janela,
            } => write!(
                f,
                "nenhum dia útil encontrado na janela máxima de {janela} dias a partir de {a_partir_de}"
            ),
            Self::DataForaDoIntervalo { data } => {
                write!(f, "cálculo ultrapassou o intervalo válido de datas após {data}")
            }
        }
    }
}

impl std::error::Error for ErroPrazo {}

/// Lista todos os motivos pelos quais `dia` não é útil segundo `calendario` e `filtro`.
#[must_use]
pub fn motivos_nao_util(
    dia: Data,
    calendario: &Calendario,
    filtro: &FiltroAbrangencia,
) -> Vec<MotivoNaoUtil> {
    let mut motivos = Vec::new();
    if dia.eh_fim_de_semana() {
        motivos.push(MotivoNaoUtil::FimDeSemana {
            dia_semana: dia.dia_semana(),
        });
    }
    for reg in calendario.eventos_em(dia, filtro) {
        motivos.push(MotivoNaoUtil::NormaCalendario {
            id: reg.id.clone(),
            nome: reg.nome.clone(),
            tipo: reg.tipo,
            abrangencia: reg.abrangencia.clone(),
            norma: reg.norma.clone(),
        });
    }
    motivos
}

const fn proximo_dia(data: Data) -> Result<Data, ErroPrazo> {
    match data.somar_dias(1) {
        Some(prox) => Ok(prox),
        None => Err(ErroPrazo::DataForaDoIntervalo { data }),
    }
}

fn primeiro_dia_util_apos(
    referencia: Data,
    calendario: &Calendario,
    filtro: &FiltroAbrangencia,
) -> Result<Data, ErroPrazo> {
    let mut cursor = proximo_dia(referencia)?;
    let mut consec: u32 = 0;
    loop {
        if motivos_nao_util(cursor, calendario, filtro).is_empty() {
            return Ok(cursor);
        }
        consec += 1;
        if consec >= JANELA_MAX {
            return Err(ErroPrazo::SemDiaUtilNaJanela {
                a_partir_de: cursor,
                janela: JANELA_MAX,
            });
        }
        cursor = proximo_dia(cursor)?;
    }
}

/// Calcula o prazo processual conforme CPC arts. 219 e 224 com trilha auditável.
///
/// # Errors
/// Retorna [`ErroPrazo::SemDiaUtilNaJanela`] se houver [`JANELA_MAX`] dias
/// consecutivos não úteis, ou [`ErroPrazo::DataForaDoIntervalo`] se o prazo
/// exceder `9999-12-31`.
pub fn calcular_prazo(
    comeco: Data,
    n_dias: u32,
    regime: Regime,
    calendario: &Calendario,
    filtro: &FiltroAbrangencia,
) -> Result<ResultadoPrazo, ErroPrazo> {
    let mut trilha = Vec::new();
    let mut cursor = comeco;
    let mut consec_comeco: u32 = 0;

    loop {
        let motivos = motivos_nao_util(cursor, calendario, filtro);
        if motivos.is_empty() {
            break;
        }
        consec_comeco += 1;
        if consec_comeco >= JANELA_MAX {
            return Err(ErroPrazo::SemDiaUtilNaJanela {
                a_partir_de: comeco,
                janela: JANELA_MAX,
            });
        }
        trilha.push(PassoTrilha::ProrrogacaoComeco {
            data: cursor,
            motivos,
        });
        cursor = proximo_dia(cursor)?;
    }

    match regime {
        Regime::Uteis => calcular_uteis(comeco, cursor, n_dias, calendario, filtro, trilha),
        Regime::Corridos => calcular_corridos(comeco, cursor, n_dias, calendario, filtro, trilha),
    }
}

fn calcular_uteis(
    comeco: Data,
    comeco_efetivo: Data,
    n_dias: u32,
    calendario: &Calendario,
    filtro: &FiltroAbrangencia,
    mut trilha: Vec<PassoTrilha>,
) -> Result<ResultadoPrazo, ErroPrazo> {
    if n_dias == 0 {
        let inicio_contagem = primeiro_dia_util_apos(comeco_efetivo, calendario, filtro)?;
        return Ok(ResultadoPrazo {
            publicacao_ou_comeco: comeco,
            comeco_efetivo,
            inicio_contagem,
            vencimento_nominal: None,
            vencimento: comeco_efetivo,
            regime: Regime::Uteis,
            n_dias,
            trilha,
        });
    }

    let mut dia_atual = proximo_dia(comeco_efetivo)?;
    let mut contados: u32 = 0;
    let mut consec_nao_uteis: u32 = 0;
    let mut inicio_contagem: Option<Data> = None;
    let mut vencimento = comeco_efetivo;

    while contados < n_dias {
        let motivos = motivos_nao_util(dia_atual, calendario, filtro);
        if motivos.is_empty() {
            consec_nao_uteis = 0;
            contados += 1;
            if inicio_contagem.is_none() {
                inicio_contagem = Some(dia_atual);
            }
            trilha.push(PassoTrilha::ContadoUtil {
                data: dia_atual,
                ordinal: contados,
            });
            vencimento = dia_atual;
        } else {
            consec_nao_uteis += 1;
            if consec_nao_uteis >= JANELA_MAX {
                return Err(ErroPrazo::SemDiaUtilNaJanela {
                    a_partir_de: dia_atual,
                    janela: JANELA_MAX,
                });
            }
            trilha.push(PassoTrilha::Pulado {
                data: dia_atual,
                motivos,
            });
        }
        if contados < n_dias {
            dia_atual = proximo_dia(dia_atual)?;
        }
    }

    Ok(ResultadoPrazo {
        publicacao_ou_comeco: comeco,
        comeco_efetivo,
        inicio_contagem: inicio_contagem.unwrap_or(vencimento),
        vencimento_nominal: None,
        vencimento,
        regime: Regime::Uteis,
        n_dias,
        trilha,
    })
}

fn calcular_corridos(
    comeco: Data,
    comeco_efetivo: Data,
    n_dias: u32,
    calendario: &Calendario,
    filtro: &FiltroAbrangencia,
    mut trilha: Vec<PassoTrilha>,
) -> Result<ResultadoPrazo, ErroPrazo> {
    let inicio_contagem = primeiro_dia_util_apos(comeco_efetivo, calendario, filtro)?;
    if n_dias == 0 {
        return Ok(ResultadoPrazo {
            publicacao_ou_comeco: comeco,
            comeco_efetivo,
            inicio_contagem,
            vencimento_nominal: Some(comeco_efetivo),
            vencimento: comeco_efetivo,
            regime: Regime::Corridos,
            n_dias,
            trilha,
        });
    }

    let mut dia_atual = comeco_efetivo;
    for ordinal in 1..=n_dias {
        dia_atual = proximo_dia(dia_atual)?;
        let motivos = motivos_nao_util(dia_atual, calendario, filtro);
        trilha.push(PassoTrilha::ContadoCorrido {
            data: dia_atual,
            ordinal,
            motivos_nao_util: motivos,
        });
    }
    let nominal = dia_atual;

    let mut v = nominal;
    let mut consec_venc: u32 = 0;
    loop {
        let motivos = motivos_nao_util(v, calendario, filtro);
        if motivos.is_empty() {
            break;
        }
        consec_venc += 1;
        if consec_venc >= JANELA_MAX {
            return Err(ErroPrazo::SemDiaUtilNaJanela {
                a_partir_de: nominal,
                janela: JANELA_MAX,
            });
        }
        trilha.push(PassoTrilha::ProrrogacaoVencimento { data: v, motivos });
        v = proximo_dia(v)?;
    }

    Ok(ResultadoPrazo {
        publicacao_ou_comeco: comeco,
        comeco_efetivo,
        inicio_contagem,
        vencimento_nominal: Some(nominal),
        vencimento: v,
        regime: Regime::Corridos,
        n_dias,
        trilha,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    fn calendario_exemplo() -> Calendario {
        let json = r#"{
            "versao_schema": 1,
            "descricao": "Calendário de teste para motor CPC",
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
                        "trecho": "São feriados nacionais os dias 1º de janeiro, 21 de abril...",
                        "sha256_trecho": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
                    },
                    "vigente_de": "1949-04-06",
                    "vigente_ate": null
                },
                {
                    "id": "recesso-forense",
                    "nome": "Recesso forense",
                    "regra": {"tipo": "intervalo_anual", "inicio_mes": 12, "inicio_dia": 20, "fim_mes": 1, "fim_dia": 20},
                    "abrangencia": {"escopo": "nacional", "codigo": "BR"},
                    "tipo": "recesso",
                    "norma": {
                        "urn_lexml": "urn:lex:br:federal:lei:2015-03-16;13105",
                        "artigo": "art. 220",
                        "link_oficial": "https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2015/lei/l13105.htm",
                        "trecho": "Suspende-se o curso do prazo processual nos dias compreendidos entre 20 de dezembro e 20 de janeiro, inclusive.",
                        "sha256_trecho": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
                    },
                    "vigente_de": "2016-03-18",
                    "vigente_ate": null
                },
                {
                    "id": "suspensao-tjsp-teste",
                    "nome": "Suspensão de expediente TJSP",
                    "regra": {"tipo": "data_unica", "data": "2026-04-22"},
                    "abrangencia": {"escopo": "tribunal", "codigo": "TJSP"},
                    "tipo": "suspensao",
                    "norma": {
                        "urn_lexml": "urn:lex:br:estado.sp:tribunal.justica:provimento:2026;1",
                        "artigo": "art. 1º",
                        "link_oficial": "https://www.tjsp.jus.br/provimento/1",
                        "trecho": "Fica suspenso o expediente no dia 22 de abril de 2026.",
                        "sha256_trecho": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
                    },
                    "vigente_de": "2026-04-01",
                    "vigente_ate": "2026-04-30"
                }
            ]
        }"#;
        Calendario::carregar_json_str(json).expect("calendário válido")
    }

    #[test]
    fn uteis_com_prorrogacao_comeco_e_feriados() {
        let cal = calendario_exemplo();
        let filtro = FiltroAbrangencia::nacional().com_tribunal("TJSP");
        // Sábado 2026-04-18 -> prorrogado sábado 18 e domingo 19 -> começo efetivo segunda 2026-04-20.
        // 2026-04-21: Tiradentes (pulado)
        // 2026-04-22: Suspensão TJSP (pulado)
        // 1º dia útil = 2026-04-23 (qui), 2º = 2026-04-24 (sex),
        // 25/26 fds (pulados), 3º = 2026-04-27 (seg)
        let res = calcular_prazo(
            Data::nova(2026, 4, 18).unwrap(),
            3,
            Regime::Uteis,
            &cal,
            &filtro,
        )
        .expect("cálculo ok");

        assert_eq!(res.comeco_efetivo, Data::nova(2026, 4, 20).unwrap());
        assert_eq!(res.inicio_contagem, Data::nova(2026, 4, 23).unwrap());
        assert_eq!(res.vencimento_nominal, None);
        assert_eq!(res.vencimento, Data::nova(2026, 4, 27).unwrap());

        assert!(matches!(
            res.trilha[0],
            PassoTrilha::ProrrogacaoComeco { .. }
        ));
        assert!(matches!(
            res.trilha[1],
            PassoTrilha::ProrrogacaoComeco { .. }
        ));
        assert!(matches!(res.trilha[2], PassoTrilha::Pulado { .. }));
        assert!(matches!(res.trilha[3], PassoTrilha::Pulado { .. }));
        assert!(matches!(
            res.trilha[4],
            PassoTrilha::ContadoUtil { ordinal: 1, .. }
        ));
    }

    #[test]
    fn uteis_atravessa_recesso_forense() {
        let cal = calendario_exemplo();
        let filtro = FiltroAbrangencia::nacional();
        // Publicação em 2026-12-18 (sexta).
        // 19/12 sab, 20/12..20/01 recesso (32 dias corridos até 20/01).
        // 2027-01-21 é quinta-feira -> inicio_contagem e 1º dia útil;
        // 2027-01-22 é sexta-feira -> 2º dia útil (vencimento para n_dias=2).
        let res = calcular_prazo(
            Data::nova(2026, 12, 18).unwrap(),
            2,
            Regime::Uteis,
            &cal,
            &filtro,
        )
        .expect("cálculo ok");

        assert_eq!(res.comeco_efetivo, Data::nova(2026, 12, 18).unwrap());
        assert_eq!(res.inicio_contagem, Data::nova(2027, 1, 21).unwrap());
        assert_eq!(res.vencimento, Data::nova(2027, 1, 22).unwrap());
    }

    #[test]
    fn uteis_zero_e_um_dia() {
        let cal = Calendario::vazio();
        let filtro = FiltroAbrangencia::nacional();
        let seg = Data::nova(2026, 4, 6).unwrap();

        let r0 = calcular_prazo(seg, 0, Regime::Uteis, &cal, &filtro).unwrap();
        assert_eq!(r0.comeco_efetivo, seg);
        assert_eq!(r0.inicio_contagem, Data::nova(2026, 4, 7).unwrap());
        assert_eq!(r0.vencimento, seg);
        assert!(r0.trilha.is_empty());

        let r1 = calcular_prazo(seg, 1, Regime::Uteis, &cal, &filtro).unwrap();
        assert_eq!(r1.vencimento, r1.inicio_contagem);
        assert_eq!(r1.vencimento, Data::nova(2026, 4, 7).unwrap());
    }

    #[test]
    fn corridos_com_prorrogacao_vencimento() {
        let cal = calendario_exemplo();
        let filtro = FiltroAbrangencia::nacional();
        // Começo segunda 2026-04-13 + 8 dias corridos = terça 2026-04-21 (Tiradentes!)
        // Prorroga para quarta 2026-04-22.
        let res = calcular_prazo(
            Data::nova(2026, 4, 13).unwrap(),
            8,
            Regime::Corridos,
            &cal,
            &filtro,
        )
        .unwrap();

        assert_eq!(res.comeco_efetivo, Data::nova(2026, 4, 13).unwrap());
        assert_eq!(res.inicio_contagem, Data::nova(2026, 4, 14).unwrap());
        assert_eq!(
            res.vencimento_nominal,
            Some(Data::nova(2026, 4, 21).unwrap())
        );
        assert_eq!(res.vencimento, Data::nova(2026, 4, 22).unwrap());
        assert!(matches!(
            res.trilha.last(),
            Some(PassoTrilha::ProrrogacaoVencimento { .. })
        ));
    }

    #[test]
    fn calendario_patologico_aborta_sem_loop_infinito() {
        let json = r#"{
            "versao_schema": 1,
            "descricao": "Todos os dias não úteis",
            "registros": [
                {
                    "id": "ano-inteiro",
                    "nome": "Suspensão integral",
                    "regra": {"tipo": "intervalo_anual", "inicio_mes": 1, "inicio_dia": 1, "fim_mes": 12, "fim_dia": 31},
                    "abrangencia": {"escopo": "nacional", "codigo": "BR"},
                    "tipo": "suspensao",
                    "norma": {
                        "urn_lexml": "urn:lex:br:federal:lei:2026;1",
                        "artigo": "art. 1º",
                        "link_oficial": "https://www.planalto.gov.br/teste",
                        "trecho": "Suspensão integral.",
                        "sha256_trecho": "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
                    },
                    "vigente_de": "2026-01-01",
                    "vigente_ate": null
                }
            ]
        }"#;
        let cal = Calendario::carregar_json_str(json).unwrap();
        let filtro = FiltroAbrangencia::nacional();
        let err = calcular_prazo(
            Data::nova(2026, 5, 1).unwrap(),
            5,
            Regime::Uteis,
            &cal,
            &filtro,
        )
        .expect_err("deve abortar na janela máxima");
        assert!(matches!(
            err,
            ErroPrazo::SemDiaUtilNaJanela {
                janela: JANELA_MAX,
                ..
            }
        ));
    }
}
