//! Cálculos auxiliares de regimes corridos especiais (CPP art. 798/798-A, Lei 9.784/1999
//! art. 66 e PAF Decreto 70.235/1972 art. 5º).

use crate::calendario::{intervalo_anual_contem, Calendario, FiltroAbrangencia};
use crate::data::Data;
use crate::motor::{
    motivos_nao_util, ErroPrazo, MotivoNaoUtil, PassoTrilha, Regime, ResultadoPrazo, JANELA_MAX,
};

const ID_RECESSO_CPC_220: &str = "cpc-art-220-suspensao-prazos-nacional";

#[derive(Clone, Copy)]
pub enum PoliticaRecesso {
    IncluirCpc220,
    IgnorarCpc220,
}

#[derive(Clone, Copy)]
pub enum SuspensaoRecesso798A {
    Ativa,
    ExcecaoLegal,
}

pub const fn proximo_dia(data: Data) -> Result<Data, ErroPrazo> {
    match data.somar_dias(1) {
        Some(prox) => Ok(prox),
        None => Err(ErroPrazo::DataForaDoIntervalo { data }),
    }
}

pub fn motivos_para_regra(
    dia: Data,
    calendario: &Calendario,
    filtro: &FiltroAbrangencia,
    politica: PoliticaRecesso,
) -> Vec<MotivoNaoUtil> {
    let mut motivos = motivos_nao_util(dia, calendario, filtro);
    if matches!(politica, PoliticaRecesso::IgnorarCpc220) {
        motivos.retain(|m| {
            !matches!(
                m,
                MotivoNaoUtil::NormaCalendario { id, .. } if id == ID_RECESSO_CPC_220
            )
        });
    }
    motivos
}

pub fn primeiro_dia_util_a_partir(
    referencia: Data,
    calendario: &Calendario,
    filtro: &FiltroAbrangencia,
    politica: PoliticaRecesso,
) -> Result<(Data, Vec<PassoTrilha>), ErroPrazo> {
    let mut cursor = referencia;
    let mut passos = Vec::new();
    let mut consec: u32 = 0;
    loop {
        let motivos = motivos_para_regra(cursor, calendario, filtro, politica);
        if motivos.is_empty() {
            return Ok((cursor, passos));
        }
        consec += 1;
        if consec >= JANELA_MAX {
            return Err(ErroPrazo::SemDiaUtilNaJanela {
                a_partir_de: referencia,
                janela: JANELA_MAX,
            });
        }
        passos.push(PassoTrilha::ProrrogacaoComeco {
            data: cursor,
            motivos,
        });
        cursor = proximo_dia(cursor)?;
    }
}

pub fn primeiro_dia_util_apos(
    referencia: Data,
    calendario: &Calendario,
    filtro: &FiltroAbrangencia,
    politica: PoliticaRecesso,
) -> Result<Data, ErroPrazo> {
    let mut cursor = proximo_dia(referencia)?;
    let mut consec: u32 = 0;
    loop {
        if motivos_para_regra(cursor, calendario, filtro, politica).is_empty() {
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

pub fn avancar_n_uteis(
    referencia: Data,
    n: u32,
    calendario: &Calendario,
    filtro: &FiltroAbrangencia,
) -> Result<Data, ErroPrazo> {
    let mut cursor = referencia;
    for _ in 0..n {
        cursor =
            primeiro_dia_util_apos(cursor, calendario, filtro, PoliticaRecesso::IncluirCpc220)?;
    }
    Ok(cursor)
}

fn prorrogar_vencimento(
    nominal: Data,
    calendario: &Calendario,
    filtro: &FiltroAbrangencia,
    politica: PoliticaRecesso,
) -> Result<(Data, Vec<PassoTrilha>), ErroPrazo> {
    let mut v = nominal;
    let mut passos = Vec::new();
    let mut consec: u32 = 0;
    loop {
        let motivos = motivos_para_regra(v, calendario, filtro, politica);
        if motivos.is_empty() {
            return Ok((v, passos));
        }
        consec += 1;
        if consec >= JANELA_MAX {
            return Err(ErroPrazo::SemDiaUtilNaJanela {
                a_partir_de: nominal,
                janela: JANELA_MAX,
            });
        }
        passos.push(PassoTrilha::ProrrogacaoVencimento { data: v, motivos });
        v = proximo_dia(v)?;
    }
}

pub fn calcular_corridos_sem_prorrogacao_comeco(
    comeco: Data,
    n_dias: u32,
    calendario: &Calendario,
    filtro: &FiltroAbrangencia,
    politica: PoliticaRecesso,
) -> Result<ResultadoPrazo, ErroPrazo> {
    let mut trilha = Vec::new();
    let inicio_contagem = proximo_dia(comeco)?;
    if n_dias == 0 {
        let (v, passos_v) = prorrogar_vencimento(comeco, calendario, filtro, politica)?;
        trilha.extend(passos_v);
        return Ok(ResultadoPrazo {
            publicacao_ou_comeco: comeco,
            comeco_efetivo: comeco,
            inicio_contagem,
            vencimento_nominal: Some(comeco),
            vencimento: v,
            regime: Regime::Corridos,
            n_dias,
            trilha,
        });
    }

    let mut dia_atual = comeco;
    for ordinal in 1..=n_dias {
        dia_atual = proximo_dia(dia_atual)?;
        let motivos = motivos_para_regra(dia_atual, calendario, filtro, politica);
        trilha.push(PassoTrilha::ContadoCorrido {
            data: dia_atual,
            ordinal,
            motivos_nao_util: motivos,
        });
    }
    let nominal = dia_atual;
    let (v, passos_v) = prorrogar_vencimento(nominal, calendario, filtro, politica)?;
    trilha.extend(passos_v);

    Ok(ResultadoPrazo {
        publicacao_ou_comeco: comeco,
        comeco_efetivo: comeco,
        inicio_contagem,
        vencimento_nominal: Some(nominal),
        vencimento: v,
        regime: Regime::Corridos,
        n_dias,
        trilha,
    })
}

pub fn calcular_cpp_798_a(
    comeco: Data,
    n_dias: u32,
    suspensao: SuspensaoRecesso798A,
    calendario: &Calendario,
    filtro: &FiltroAbrangencia,
) -> Result<ResultadoPrazo, ErroPrazo> {
    if matches!(suspensao, SuspensaoRecesso798A::ExcecaoLegal) {
        return calcular_corridos_sem_prorrogacao_comeco(
            comeco,
            n_dias,
            calendario,
            filtro,
            PoliticaRecesso::IgnorarCpc220,
        );
    }

    let mut trilha = Vec::new();
    let mut dia_atual = comeco;
    let mut contados: u32 = 0;
    let mut consec_susp: u32 = 0;
    let mut inicio_contagem: Option<Data> = None;

    while contados < n_dias {
        dia_atual = proximo_dia(dia_atual)?;
        if intervalo_anual_contem(12, 20, 1, 20, dia_atual.mes, dia_atual.dia) {
            consec_susp += 1;
            if consec_susp >= JANELA_MAX {
                return Err(ErroPrazo::SemDiaUtilNaJanela {
                    a_partir_de: dia_atual,
                    janela: JANELA_MAX,
                });
            }
            let mut motivos = motivos_para_regra(
                dia_atual,
                calendario,
                filtro,
                PoliticaRecesso::IncluirCpc220,
            );
            if motivos.is_empty() {
                motivos = motivos_nao_util(dia_atual, calendario, filtro);
            }
            trilha.push(PassoTrilha::Pulado {
                data: dia_atual,
                motivos,
            });
            continue;
        }
        consec_susp = 0;
        contados += 1;
        if inicio_contagem.is_none() {
            inicio_contagem = Some(dia_atual);
        }
        let motivos = motivos_para_regra(
            dia_atual,
            calendario,
            filtro,
            PoliticaRecesso::IgnorarCpc220,
        );
        trilha.push(PassoTrilha::ContadoCorrido {
            data: dia_atual,
            ordinal: contados,
            motivos_nao_util: motivos,
        });
    }

    let nominal = dia_atual;
    let mut v = nominal;
    let mut consec_venc: u32 = 0;
    loop {
        let em_recesso = intervalo_anual_contem(12, 20, 1, 20, v.mes, v.dia);
        let motivos = motivos_para_regra(v, calendario, filtro, PoliticaRecesso::IncluirCpc220);
        if !em_recesso && motivos.is_empty() {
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

    let inicio_ef = if let Some(d) = inicio_contagem {
        d
    } else {
        let mut d = proximo_dia(comeco)?;
        while intervalo_anual_contem(12, 20, 1, 20, d.mes, d.dia) {
            d = proximo_dia(d)?;
        }
        d
    };

    Ok(ResultadoPrazo {
        publicacao_ou_comeco: comeco,
        comeco_efetivo: comeco,
        inicio_contagem: inicio_ef,
        vencimento_nominal: Some(nominal),
        vencimento: v,
        regime: Regime::Corridos,
        n_dias,
        trilha,
    })
}

pub fn calcular_paf_art_5(
    comeco: Data,
    n_dias: u32,
    calendario: &Calendario,
    filtro: &FiltroAbrangencia,
) -> Result<ResultadoPrazo, ErroPrazo> {
    let (comeco_efetivo, mut trilha) =
        primeiro_dia_util_a_partir(comeco, calendario, filtro, PoliticaRecesso::IgnorarCpc220)?;
    let inicio_contagem = primeiro_dia_util_apos(
        comeco_efetivo,
        calendario,
        filtro,
        PoliticaRecesso::IgnorarCpc220,
    )?;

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

    let mut dia_atual = inicio_contagem;
    let motivos_primeiro = motivos_para_regra(
        dia_atual,
        calendario,
        filtro,
        PoliticaRecesso::IgnorarCpc220,
    );
    trilha.push(PassoTrilha::ContadoCorrido {
        data: dia_atual,
        ordinal: 1,
        motivos_nao_util: motivos_primeiro,
    });

    for ordinal in 2..=n_dias {
        dia_atual = proximo_dia(dia_atual)?;
        let motivos = motivos_para_regra(
            dia_atual,
            calendario,
            filtro,
            PoliticaRecesso::IgnorarCpc220,
        );
        trilha.push(PassoTrilha::ContadoCorrido {
            data: dia_atual,
            ordinal,
            motivos_nao_util: motivos,
        });
    }
    let nominal = dia_atual;
    let (v, passos_v) =
        prorrogar_vencimento(nominal, calendario, filtro, PoliticaRecesso::IgnorarCpc220)?;
    trilha.extend(passos_v);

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
