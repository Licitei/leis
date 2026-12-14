//! Regras processuais e administrativas de cálculo de prazos (CPC, CLT, JEC, CPP,
//! Lei nº 9.784/1999 e PAF Decreto nº 70.235/1972) sobre o motor base.

use core::fmt;

use serde::{Deserialize, Serialize};

use crate::calendario::{Calendario, FiltroAbrangencia};
use crate::data::Data;
use crate::motor::{calcular_prazo, ErroPrazo, Regime, ResultadoPrazo};
use crate::regimes_corridos::{
    avancar_n_uteis, calcular_corridos_sem_prorrogacao_comeco, calcular_cpp_798_a,
    calcular_paf_art_5, primeiro_dia_util_apos, PoliticaRecesso, SuspensaoRecesso798A,
};

/// Código normativo de referência da regra.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum CodigoNormativo {
    /// Código de Processo Civil (Lei nº 13.105/2015) e Lei nº 11.419/2006.
    Cpc,
    /// Consolidação das Leis do Trabalho (Decreto-Lei nº 5.452/1943).
    Clt,
    /// Juizados Especiais Cíveis (Lei nº 9.099/1995).
    Jec,
    /// Código de Processo Penal (Decreto-Lei nº 3.689/1941).
    Cpp,
    /// Processo Administrativo Federal (Lei nº 9.784/1999).
    #[serde(rename = "lei_9784")]
    Lei9784,
    /// Processo Administrativo Fiscal (Decreto nº 70.235/1972).
    Paf,
}

/// Modalidade do termo inicial prevista no art. 231, incisos I a IX, do CPC.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ModalidadeArt231 {
    /// Inciso I: data de juntada aos autos do aviso de recebimento (correio).
    JuntadaAr,
    /// Inciso II: data de juntada aos autos do mandado cumprido (oficial de justiça).
    JuntadaMandado,
    /// Inciso III: data de ocorrência da citação ou intimação por ato do escrivão.
    AtoEscrivao,
    /// Inciso IV: dia útil seguinte ao fim da dilação assinada pelo juiz (edital).
    EditalDilacao,
    /// Inciso V: dia útil seguinte à consulta eletrônica ou término do prazo de consulta.
    ConsultaEletronica,
    /// Inciso VI: data de juntada do comunicado do art. 232 ou da carta cumprida.
    JuntadaCarta,
    /// Inciso VII: data de publicação no Diário da Justiça impresso ou eletrônico.
    PublicacaoDje,
    /// Inciso VIII: dia da carga dos autos.
    CargaAutos,
    /// Inciso IX: quinto dia útil seguinte à confirmação da citação eletrônica (Lei nº 14.195/2021).
    CitacaoEletronicaConfirmada,
}

impl ModalidadeArt231 {
    /// Faz o parsing de identificadores da modalidade (nome `snake_case` ou inciso romano).
    #[must_use]
    pub fn de_str(valor: &str) -> Option<Self> {
        match valor.trim().to_ascii_lowercase().as_str() {
            "i" | "juntada_ar" | "juntada-ar" => Some(Self::JuntadaAr),
            "ii" | "juntada_mandado" | "juntada-mandado" => Some(Self::JuntadaMandado),
            "iii" | "ato_escrivao" | "ato-escrivao" => Some(Self::AtoEscrivao),
            "iv" | "edital_dilacao" | "edital-dilacao" => Some(Self::EditalDilacao),
            "v" | "consulta_eletronica" | "consulta-eletronica" => Some(Self::ConsultaEletronica),
            "vi" | "juntada_carta" | "juntada-carta" => Some(Self::JuntadaCarta),
            "vii" | "publicacao_dje" | "publicacao-dje" => Some(Self::PublicacaoDje),
            "viii" | "carga_autos" | "carga-autos" => Some(Self::CargaAutos),
            "ix" | "citacao_eletronica_confirmada" | "citacao-eletronica-confirmada" => {
                Some(Self::CitacaoEletronicaConfirmada)
            }
            _ => None,
        }
    }
}

/// Regra específica codificada no catálogo `regras-codigos.json`.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum CodigoRegra {
    /// Regra geral do CPC (arts. 219 e 224).
    #[serde(rename = "cpc-geral-dias-uteis")]
    CpcGeral,
    /// Litisconsortes com procuradores distintos em autos físicos (CPC art. 229).
    #[serde(rename = "cpc-art-229-dobra-litisconsortes")]
    CpcArt229Dobra,
    /// Prazo em dobro para o Ministério Público (CPC art. 180).
    #[serde(rename = "cpc-art-180-dobra-mp")]
    CpcArt180Dobra,
    /// Prazo em dobro para a Fazenda Pública (CPC art. 183).
    #[serde(rename = "cpc-art-183-dobra-fazenda")]
    CpcArt183Dobra,
    /// Prazo em dobro para a Defensoria Pública (CPC art. 186).
    #[serde(rename = "cpc-art-186-dobra-defensoria")]
    CpcArt186Dobra,
    /// Disponibilização no `DJe` → publicação no 1º útil seguinte (CPC art. 224 §§ 2º–3º).
    #[serde(rename = "cpc-art-224-par2-dje")]
    CpcDje,
    /// Disponibilização no `DJe` segundo Lei nº 11.419/2006 art. 4º §§ 3º–4º.
    #[serde(rename = "lei-11419-art-4-dje")]
    Lei11419Art4Dje,
    /// Termo inicial por modalidade de citação/intimação (CPC art. 231).
    #[serde(rename = "cpc-art-231-termo-inicial")]
    CpcArt231TermoInicial,
    /// Prazo recursal padrão de 15 dias úteis (CPC art. 1.003 § 5º).
    #[serde(rename = "cpc-art-1003-par5-recursos")]
    CpcArt1003Par5Recurso,
    /// Embargos de declaração em 5 dias úteis (CPC art. 1.023).
    #[serde(rename = "cpc-art-1023-embargos-declaracao")]
    CpcArt1023Embargos,
    /// CLT art. 775 (dias úteis).
    #[serde(rename = "clt-art-775-dias-uteis")]
    CltArt775,
    /// Juizados Especiais Cíveis — Lei nº 9.099/1995 art. 12-A (dias úteis).
    #[serde(rename = "jec-art-12-a-dias-uteis")]
    JecArt12A,
    /// CPP art. 798 (dias corridos contínuos com prorrogação apenas do vencimento).
    #[serde(rename = "cpp-art-798-dias-corridos")]
    CppArt798,
    /// CPP art. 798 c/c art. 798-A (dias corridos com suspensão 20/12–20/01, salvo exceções).
    #[serde(rename = "cpp-art-798-a-suspensao-recesso")]
    CppArt798A,
    /// Processo Administrativo Federal — Lei nº 9.784/1999 art. 66.
    #[serde(rename = "lei-9784-art-66-dias-corridos")]
    Lei9784Art66,
    /// PAF Tributário — Decreto nº 70.235/1972 art. 5º.
    #[serde(rename = "paf-dec-70235-art-5-dias-corridos")]
    PafDec70235Art5,
}

impl CodigoRegra {
    /// Identificador canônico da regra no catálogo `regras-codigos.json`.
    #[must_use]
    pub const fn id(self) -> &'static str {
        match self {
            Self::CpcGeral => "cpc-geral-dias-uteis",
            Self::CpcArt229Dobra => "cpc-art-229-dobra-litisconsortes",
            Self::CpcArt180Dobra => "cpc-art-180-dobra-mp",
            Self::CpcArt183Dobra => "cpc-art-183-dobra-fazenda",
            Self::CpcArt186Dobra => "cpc-art-186-dobra-defensoria",
            Self::CpcDje => "cpc-art-224-par2-dje",
            Self::Lei11419Art4Dje => "lei-11419-art-4-dje",
            Self::CpcArt231TermoInicial => "cpc-art-231-termo-inicial",
            Self::CpcArt1003Par5Recurso => "cpc-art-1003-par5-recursos",
            Self::CpcArt1023Embargos => "cpc-art-1023-embargos-declaracao",
            Self::CltArt775 => "clt-art-775-dias-uteis",
            Self::JecArt12A => "jec-art-12-a-dias-uteis",
            Self::CppArt798 => "cpp-art-798-dias-corridos",
            Self::CppArt798A => "cpp-art-798-a-suspensao-recesso",
            Self::Lei9784Art66 => "lei-9784-art-66-dias-corridos",
            Self::PafDec70235Art5 => "paf-dec-70235-art-5-dias-corridos",
        }
    }

    /// Código normativo correspondente.
    #[must_use]
    pub const fn codigo_normativo(self) -> CodigoNormativo {
        match self {
            Self::CpcGeral
            | Self::CpcArt229Dobra
            | Self::CpcArt180Dobra
            | Self::CpcArt183Dobra
            | Self::CpcArt186Dobra
            | Self::CpcDje
            | Self::Lei11419Art4Dje
            | Self::CpcArt231TermoInicial
            | Self::CpcArt1003Par5Recurso
            | Self::CpcArt1023Embargos => CodigoNormativo::Cpc,
            Self::CltArt775 => CodigoNormativo::Clt,
            Self::JecArt12A => CodigoNormativo::Jec,
            Self::CppArt798 | Self::CppArt798A => CodigoNormativo::Cpp,
            Self::Lei9784Art66 => CodigoNormativo::Lei9784,
            Self::PafDec70235Art5 => CodigoNormativo::Paf,
        }
    }

    /// Prazo padrão em dias previsto na norma, quando houver (`art. 1.003 § 5º` = 15; `art. 1.023` = 5).
    #[must_use]
    pub const fn prazo_padrao_dias(self) -> Option<u32> {
        match self {
            Self::CpcArt1003Par5Recurso => Some(15),
            Self::CpcArt1023Embargos => Some(5),
            _ => None,
        }
    }

    /// Faz o parsing de um identificador canônico ou alias curto de CLI.
    #[must_use]
    pub fn de_id(valor: &str) -> Option<(Self, Option<ModalidadeArt231>)> {
        let norm = valor.trim().to_ascii_lowercase();
        let direto = match norm.as_str() {
            "cpc-geral-dias-uteis" | "cpc-geral" | "cpc" => Some((Self::CpcGeral, None)),
            "cpc-art-229-dobra-litisconsortes" | "cpc-art-229" | "cpc-229" => {
                Some((Self::CpcArt229Dobra, None))
            }
            "cpc-art-180-dobra-mp" | "cpc-art-180" | "cpc-180" => {
                Some((Self::CpcArt180Dobra, None))
            }
            "cpc-art-183-dobra-fazenda" | "cpc-art-183" | "cpc-183" => {
                Some((Self::CpcArt183Dobra, None))
            }
            "cpc-art-186-dobra-defensoria" | "cpc-art-186" | "cpc-186" => {
                Some((Self::CpcArt186Dobra, None))
            }
            "cpc-art-224-par2-dje" | "cpc-dje" => Some((Self::CpcDje, None)),
            "lei-11419-art-4-dje" | "lei-11419-art-4" | "11419-dje" => {
                Some((Self::Lei11419Art4Dje, None))
            }
            "cpc-art-231-termo-inicial" | "cpc-art-231" | "cpc-231" => {
                Some((Self::CpcArt231TermoInicial, None))
            }
            "cpc-art-1003-par5-recursos" | "cpc-art-1003-par5" | "cpc-1003-5" => {
                Some((Self::CpcArt1003Par5Recurso, None))
            }
            "cpc-art-1023-embargos-declaracao" | "cpc-art-1023" | "cpc-1023" => {
                Some((Self::CpcArt1023Embargos, None))
            }
            "clt-art-775-dias-uteis" | "clt-art-775" | "clt-775" | "clt" => {
                Some((Self::CltArt775, None))
            }
            "jec-art-12-a-dias-uteis" | "jec-art-12-a" | "jec-12-a" | "jec" => {
                Some((Self::JecArt12A, None))
            }
            "cpp-art-798-dias-corridos" | "cpp-art-798" | "cpp-798" | "cpp" => {
                Some((Self::CppArt798, None))
            }
            "cpp-art-798-a-suspensao-recesso" | "cpp-art-798-a" | "cpp-798-a" => {
                Some((Self::CppArt798A, None))
            }
            "lei-9784-art-66-dias-corridos" | "lei-9784-art-66" | "lei-9784" | "9784" => {
                Some((Self::Lei9784Art66, None))
            }
            "paf-dec-70235-art-5-dias-corridos" | "paf-art-5" | "paf-70235" | "paf" => {
                Some((Self::PafDec70235Art5, None))
            }
            _ => None,
        };
        if direto.is_some() {
            return direto;
        }
        if let Some(sufixo) = norm.strip_prefix("cpc-art-231-") {
            if let Some(m) = ModalidadeArt231::de_str(sufixo) {
                return Some((Self::CpcArt231TermoInicial, Some(m)));
            }
        }
        None
    }
}

/// Opções complementares de aplicação da regra.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct OpcoesCodigo {
    /// Para `CpcArt229Dobra`: `true` aplica dobra (autos físicos); `false` afasta a dobra (§ 2º, autos eletrônicos).
    pub autos_fisicos: bool,
    /// Aplica dobra (2×) adicional (ex.: Fazenda/MP em recurso do art. 1.003 § 5º).
    pub dobra: bool,
    /// Disponibilização prévia no `DJe` (CPC art. 224 § 2º + Lei nº 11.419/2006 art. 4º §§ 3º–4º).
    pub disponibilizacao_dje: Option<Data>,
    /// Modalidade de termo inicial do art. 231 do CPC.
    pub modalidade_art231: Option<ModalidadeArt231>,
    /// Exceção do art. 798-A do CPP (réus presos, Lei Maria da Penha ou medidas urgentes): sem suspensão 20/12–20/01.
    pub excecao_cpp_798_a: bool,
}

impl Default for OpcoesCodigo {
    fn default() -> Self {
        Self {
            autos_fisicos: true,
            dobra: false,
            disponibilizacao_dje: None,
            modalidade_art231: None,
            excecao_cpp_798_a: false,
        }
    }
}

/// Resultado auditável de cálculo de prazo parametrizado por código/regra.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct ResultadoPrazoCodigo {
    /// Código normativo (`cpc`, `clt`, `jec`, `cpp`, `lei_9784`, `paf`).
    pub codigo: CodigoNormativo,
    /// Identificador canônico da regra aplicada.
    pub regra_aplicada: CodigoRegra,
    /// Data de disponibilização no `DJe`, quando aplicável.
    pub disponibilizacao_dje: Option<Data>,
    /// Data de publicação no `DJe` (1º dia útil seguinte à disponibilização), quando aplicável.
    pub data_publicacao: Option<Data>,
    /// Multiplicador aplicado (`1` ou `2`).
    pub multiplicador: u32,
    /// Quantidade efetiva de dias (`dias * multiplicador`).
    pub n_dias_efetivo: u32,
    /// Resultado detalhado do motor com trilha cronológica.
    pub resultado: ResultadoPrazo,
}

/// Erros específicos do cálculo por código normativo.
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum ErroPrazoCodigo {
    /// Erro propagado do motor de datas/calendário.
    Motor(ErroPrazo),
    /// A regra não possui prazo padrão e o chamador omitiu `dias`.
    DiasObrigatorio {
        /// Regra solicitada.
        regra: &'static str,
    },
    /// Identificador de regra desconhecido.
    RegraDesconhecida {
        /// Identificador informado.
        id: String,
    },
    /// Modalidade inválida para o art. 231 do CPC.
    ModalidadeInvalida {
        /// Valor informado.
        valor: String,
    },
    /// Multiplicação `dias * multiplicador` excedeu `u32::MAX`.
    EstouroDias {
        /// Dias base.
        dias: u32,
        /// Multiplicador.
        multiplicador: u32,
    },
}

impl From<ErroPrazo> for ErroPrazoCodigo {
    fn from(erro: ErroPrazo) -> Self {
        Self::Motor(erro)
    }
}

impl fmt::Display for ErroPrazoCodigo {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Motor(e) => write!(f, "{e}"),
            Self::DiasObrigatorio { regra } => {
                write!(f, "a regra '{regra}' exige --dias explícito")
            }
            Self::RegraDesconhecida { id } => write!(f, "código de regra desconhecido: '{id}'"),
            Self::ModalidadeInvalida { valor } => {
                write!(f, "modalidade do art. 231 inválida: '{valor}'")
            }
            Self::EstouroDias {
                dias,
                multiplicador,
            } => write!(f, "estouro ao multiplicar {dias} * {multiplicador}"),
        }
    }
}

impl std::error::Error for ErroPrazoCodigo {}

fn termo_inicial_art231(
    evento: Data,
    modalidade: ModalidadeArt231,
    calendario: &Calendario,
    filtro: &FiltroAbrangencia,
) -> Result<Data, ErroPrazo> {
    match modalidade {
        ModalidadeArt231::JuntadaAr
        | ModalidadeArt231::JuntadaMandado
        | ModalidadeArt231::AtoEscrivao
        | ModalidadeArt231::JuntadaCarta
        | ModalidadeArt231::PublicacaoDje
        | ModalidadeArt231::CargaAutos => Ok(evento),
        ModalidadeArt231::EditalDilacao | ModalidadeArt231::ConsultaEletronica => {
            primeiro_dia_util_apos(evento, calendario, filtro, PoliticaRecesso::IncluirCpc220)
        }
        ModalidadeArt231::CitacaoEletronicaConfirmada => {
            avancar_n_uteis(evento, 5, calendario, filtro)
        }
    }
}

const fn multiplicador_para_regra(regra: CodigoRegra, opcoes: OpcoesCodigo) -> u32 {
    match regra {
        CodigoRegra::CpcArt229Dobra => {
            if opcoes.autos_fisicos {
                2
            } else {
                1
            }
        }
        CodigoRegra::CpcArt180Dobra | CodigoRegra::CpcArt183Dobra | CodigoRegra::CpcArt186Dobra => {
            2
        }
        CodigoRegra::CpcGeral
        | CodigoRegra::CpcDje
        | CodigoRegra::Lei11419Art4Dje
        | CodigoRegra::CpcArt231TermoInicial
        | CodigoRegra::CpcArt1003Par5Recurso
        | CodigoRegra::CpcArt1023Embargos => {
            if opcoes.dobra {
                2
            } else {
                1
            }
        }
        CodigoRegra::CltArt775
        | CodigoRegra::JecArt12A
        | CodigoRegra::CppArt798
        | CodigoRegra::CppArt798A
        | CodigoRegra::Lei9784Art66
        | CodigoRegra::PafDec70235Art5 => 1,
    }
}

fn resolver_inicio_e_dje(
    regra: CodigoRegra,
    comeco_ou_evento: Data,
    opcoes: OpcoesCodigo,
    calendario: &Calendario,
    filtro: &FiltroAbrangencia,
) -> Result<(Option<Data>, Option<Data>, Data), ErroPrazo> {
    match regra {
        CodigoRegra::CpcDje | CodigoRegra::Lei11419Art4Dje => {
            let disp = opcoes.disponibilizacao_dje.unwrap_or(comeco_ou_evento);
            let pub_data =
                primeiro_dia_util_apos(disp, calendario, filtro, PoliticaRecesso::IncluirCpc220)?;
            Ok((Some(disp), Some(pub_data), pub_data))
        }
        CodigoRegra::CpcArt231TermoInicial => {
            let mod231 = opcoes
                .modalidade_art231
                .unwrap_or(ModalidadeArt231::PublicacaoDje);
            if let Some(disp) = opcoes.disponibilizacao_dje {
                let pub_data = primeiro_dia_util_apos(
                    disp,
                    calendario,
                    filtro,
                    PoliticaRecesso::IncluirCpc220,
                )?;
                let termo = termo_inicial_art231(pub_data, mod231, calendario, filtro)?;
                Ok((Some(disp), Some(pub_data), termo))
            } else {
                let termo = termo_inicial_art231(comeco_ou_evento, mod231, calendario, filtro)?;
                Ok((None, None, termo))
            }
        }
        CodigoRegra::CpcGeral
        | CodigoRegra::CpcArt229Dobra
        | CodigoRegra::CpcArt180Dobra
        | CodigoRegra::CpcArt183Dobra
        | CodigoRegra::CpcArt186Dobra
        | CodigoRegra::CpcArt1003Par5Recurso
        | CodigoRegra::CpcArt1023Embargos
        | CodigoRegra::CltArt775
        | CodigoRegra::JecArt12A => {
            if let Some(disp) = opcoes.disponibilizacao_dje {
                let pub_data = primeiro_dia_util_apos(
                    disp,
                    calendario,
                    filtro,
                    PoliticaRecesso::IncluirCpc220,
                )?;
                Ok((Some(disp), Some(pub_data), pub_data))
            } else {
                Ok((None, None, comeco_ou_evento))
            }
        }
        CodigoRegra::CppArt798
        | CodigoRegra::CppArt798A
        | CodigoRegra::Lei9784Art66
        | CodigoRegra::PafDec70235Art5 => Ok((None, None, comeco_ou_evento)),
    }
}

/// Calcula o prazo aplicando a regra normativa especificada, mantendo compatibilidade total
/// com [`calcular_prazo`].
///
/// # Errors
/// Retorna [`ErroPrazoCodigo`] se faltar `dias` para regra sem prazo padrão, houver estouro de
/// multiplicação ou o calendário exceder [`crate::motor::JANELA_MAX`] / intervalo de [`Data`].
pub fn calcular_prazo_codigo(
    regra: CodigoRegra,
    comeco_ou_evento: Data,
    dias: Option<u32>,
    opcoes: OpcoesCodigo,
    calendario: &Calendario,
    filtro: &FiltroAbrangencia,
) -> Result<ResultadoPrazoCodigo, ErroPrazoCodigo> {
    let Some(dias_base) = dias.or_else(|| regra.prazo_padrao_dias()) else {
        return Err(ErroPrazoCodigo::DiasObrigatorio { regra: regra.id() });
    };

    let multiplicador = multiplicador_para_regra(regra, opcoes);
    let n_dias_efetivo =
        dias_base
            .checked_mul(multiplicador)
            .ok_or(ErroPrazoCodigo::EstouroDias {
                dias: dias_base,
                multiplicador,
            })?;

    let (disponibilizacao_dje, data_publicacao, comeco_calculo) =
        resolver_inicio_e_dje(regra, comeco_ou_evento, opcoes, calendario, filtro)?;

    let resultado = match regra {
        CodigoRegra::CpcGeral
        | CodigoRegra::CpcArt229Dobra
        | CodigoRegra::CpcArt180Dobra
        | CodigoRegra::CpcArt183Dobra
        | CodigoRegra::CpcArt186Dobra
        | CodigoRegra::CpcDje
        | CodigoRegra::Lei11419Art4Dje
        | CodigoRegra::CpcArt231TermoInicial
        | CodigoRegra::CpcArt1003Par5Recurso
        | CodigoRegra::CpcArt1023Embargos
        | CodigoRegra::CltArt775
        | CodigoRegra::JecArt12A => calcular_prazo(
            comeco_calculo,
            n_dias_efetivo,
            Regime::Uteis,
            calendario,
            filtro,
        )?,
        CodigoRegra::CppArt798 | CodigoRegra::Lei9784Art66 => {
            calcular_corridos_sem_prorrogacao_comeco(
                comeco_calculo,
                n_dias_efetivo,
                calendario,
                filtro,
                PoliticaRecesso::IgnorarCpc220,
            )?
        }
        CodigoRegra::CppArt798A => calcular_cpp_798_a(
            comeco_calculo,
            n_dias_efetivo,
            if opcoes.excecao_cpp_798_a {
                SuspensaoRecesso798A::ExcecaoLegal
            } else {
                SuspensaoRecesso798A::Ativa
            },
            calendario,
            filtro,
        )?,
        CodigoRegra::PafDec70235Art5 => {
            calcular_paf_art_5(comeco_calculo, n_dias_efetivo, calendario, filtro)?
        }
    };

    Ok(ResultadoPrazoCodigo {
        codigo: regra.codigo_normativo(),
        regra_aplicada: regra,
        disponibilizacao_dje,
        data_publicacao,
        multiplicador,
        n_dias_efetivo,
        resultado,
    })
}
