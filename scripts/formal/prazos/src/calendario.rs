//! Leitura, validação estrita e consulta do calendário de dias não úteis.

use core::fmt;
use std::collections::HashSet;
use std::fs;
use std::path::Path;

use serde::{Deserialize, Serialize};

use crate::data::Data;

const VERSAO_SCHEMA_ESPERADA: u32 = 1;
const DESLOCAMENTO_PASCOA_MIN: i32 = -60;
const DESLOCAMENTO_PASCOA_MAX: i32 = 120;

const UFS_VALIDAS: [&str; 27] = [
    "AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS", "MG", "PA", "PB", "PR",
    "PE", "PI", "RJ", "RN", "RS", "RO", "RR", "SC", "SP", "SE", "TO",
];

/// Documento JSON de calendário aderente a `scripts/formal/dados/calendario/schema.json`.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct DocumentoCalendario {
    /// Versão do esquema (atualmente `1`).
    pub versao_schema: u32,
    /// Descrição do arquivo de calendário.
    pub descricao: String,
    /// Registros de dias não úteis ou suspensões.
    pub registros: Vec<RegistroCalendario>,
}

/// Registro individual de feriado, ponto facultativo, suspensão, recesso ou indisponibilidade.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct RegistroCalendario {
    /// Identificador slug kebab-case único.
    pub id: String,
    /// Nome legível do evento.
    pub nome: String,
    /// Regra de ocorrência no calendário.
    pub regra: RegraData,
    /// Abrangência territorial ou institucional.
    pub abrangencia: Abrangencia,
    /// Natureza do evento.
    pub tipo: TipoEvento,
    /// Norma jurídica de fundamento.
    pub norma: Norma,
    /// Data de início da vigência (inclusive).
    pub vigente_de: Data,
    /// Data de término da vigência (inclusive), ou `None` se vigente.
    pub vigente_ate: Option<Data>,
    /// Observação opcional.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub observacao: Option<String>,
}

/// Regra de ocorrência de um evento no calendário.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "tipo", rename_all = "snake_case", deny_unknown_fields)]
pub enum RegraData {
    /// Todo ano em `(mes, dia)` fixos (ex.: 25/12, 20/11).
    DataFixa {
        /// Mês (`1..=12`).
        mes: u32,
        /// Dia (`1..=31`).
        dia: u32,
    },
    /// Ocorrência única em uma data específica.
    DataUnica {
        /// Data exata do evento.
        data: Data,
    },
    /// Data móvel relativa ao Domingo de Páscoa (`deslocamento_dias` em `-60..=120`).
    MovelPascoa {
        /// Deslocamento em dias relativo ao Domingo de Páscoa.
        deslocamento_dias: i32,
    },
    /// Intervalo móvel relativo ao Domingo de Páscoa.
    MovelPascoaIntervalo {
        /// Deslocamento inicial relativo ao Domingo de Páscoa.
        deslocamento_inicio: i32,
        /// Deslocamento final relativo ao Domingo de Páscoa.
        deslocamento_fim: i32,
    },
    /// Intervalo anual recorrente de `(inicio_mes, inicio_dia)` até `(fim_mes, fim_dia)`.
    /// Suporta virada de ano quando `inicio > fim` (ex.: recesso forense 20/12 a 20/01).
    IntervaloAnual {
        /// Mês de início (`1..=12`).
        inicio_mes: u32,
        /// Dia de início (`1..=31`).
        inicio_dia: u32,
        /// Mês de término (`1..=12`).
        fim_mes: u32,
        /// Dia de término (`1..=31`).
        fim_dia: u32,
    },
}

/// Abrangência territorial ou judiciária do evento.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(
    tag = "escopo",
    content = "codigo",
    rename_all = "snake_case",
    deny_unknown_fields
)]
pub enum Abrangencia {
    /// Todo o território nacional (`"BR"`).
    Nacional(String),
    /// Unidade federativa (sigla de 2 letras maiúsculas).
    Uf(String),
    /// Município por código IBGE de 7 dígitos.
    MunicipioIbge(String),
    /// Tribunal (ex.: `"TJSP"`, `"TRF3"`, `"STJ"`).
    Tribunal(String),
    /// Órgão ou comarca específica.
    OrgaoComarca(String),
}

/// Natureza do evento não útil.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum TipoEvento {
    /// Feriado nacional, estadual ou municipal.
    Feriado,
    /// Ponto facultativo.
    PontoFacultativo,
    /// Suspensão de expediente ou de prazos processuais.
    Suspensao,
    /// Recesso forense (ex.: CPC art. 220).
    Recesso,
    /// Indisponibilidade de sistema eletrônico (CPC art. 224 § 1º).
    Indisponibilidade,
}

/// Referência normativa verificável para um registro de calendário.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Norma {
    /// URN `LexML` da norma (`urn:lex:br:...`).
    pub urn_lexml: String,
    /// Dispositivo da norma (ex.: `"art. 1º"`).
    pub artigo: String,
    /// URL oficial da publicação (`http://` ou `https://`).
    pub link_oficial: String,
    /// Trecho literal que fundamenta o registro.
    pub trecho: String,
    /// SHA-256 hexadecimal minúsculo (64 caracteres) do trecho em UTF-8.
    pub sha256_trecho: String,
    /// Caminho relativo ao repositório no corpus local, se houver.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub arquivo_corpus: Option<String>,
}

/// Filtro de abrangência aplicado durante o cálculo de prazos.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct FiltroAbrangencia {
    /// Indica se eventos de escopo `"nacional"` devem ser considerados.
    pub incluir_nacional: bool,
    /// Siglas de UFs incluídas.
    pub ufs: Vec<String>,
    /// Códigos IBGE de municípios incluídos.
    pub municipios_ibge: Vec<String>,
    /// Siglas de tribunais incluídos.
    pub tribunais: Vec<String>,
    /// Identificadores de órgãos/comarcas incluídos.
    pub orgaos_comarcas: Vec<String>,
}

impl FiltroAbrangencia {
    /// Filtro padrão considerando apenas feriados e suspensões nacionais (`BR`).
    #[must_use]
    pub const fn nacional() -> Self {
        Self {
            incluir_nacional: true,
            ufs: Vec::new(),
            municipios_ibge: Vec::new(),
            tribunais: Vec::new(),
            orgaos_comarcas: Vec::new(),
        }
    }

    /// Desativa a inclusão de eventos nacionais neste filtro.
    #[must_use]
    pub const fn sem_nacional(mut self) -> Self {
        self.incluir_nacional = false;
        self
    }

    /// Adiciona uma UF ao filtro.
    #[must_use]
    pub fn com_uf(mut self, uf: impl Into<String>) -> Self {
        self.ufs.push(uf.into());
        self
    }

    /// Adiciona um código IBGE de município ao filtro.
    #[must_use]
    pub fn com_municipio_ibge(mut self, municipio: impl Into<String>) -> Self {
        self.municipios_ibge.push(municipio.into());
        self
    }

    /// Adiciona um tribunal ao filtro.
    #[must_use]
    pub fn com_tribunal(mut self, tribunal: impl Into<String>) -> Self {
        self.tribunais.push(tribunal.into());
        self
    }

    /// Adiciona um órgão ou comarca ao filtro.
    #[must_use]
    pub fn com_orgao_comarca(mut self, orgao: impl Into<String>) -> Self {
        self.orgaos_comarcas.push(orgao.into());
        self
    }
}

impl Default for FiltroAbrangencia {
    fn default() -> Self {
        Self::nacional()
    }
}

/// Erros de leitura e validação de calendário.
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum ErroCalendario {
    /// Falha ao ler arquivo do disco.
    Io {
        /// Caminho do arquivo.
        caminho: String,
        /// Mensagem do erro de I/O.
        detalhe: String,
    },
    /// JSON inválido ou incompatível com o esquema (`deny_unknown_fields`).
    Json {
        /// Descrição do erro de desserialização.
        detalhe: String,
    },
    /// Campo `versao_schema` diferente de `1`.
    VersaoSchemaInvalida {
        /// Valor encontrado no JSON.
        obtida: u32,
    },
    /// Campo textual obrigatório vazio ou apenas espaços em branco.
    CampoVazio {
        /// Contexto do registro ou documento.
        contexto: String,
        /// Nome do campo.
        campo: &'static str,
    },
    /// Campo com formato sintático inválido.
    FormatoInvalido {
        /// Contexto do registro.
        contexto: String,
        /// Nome do campo.
        campo: &'static str,
        /// Valor inválido recebido.
        valor: String,
    },
    /// Dois registros com o mesmo `id`.
    IdDuplicado {
        /// Identificador duplicado.
        id: String,
    },
    /// `vigente_de` posterior a `vigente_ate`.
    VigenciaInvalida {
        /// Identificador do registro.
        id: String,
        /// Data de início da vigência.
        vigente_de: Data,
        /// Data de fim da vigência.
        vigente_ate: Data,
    },
    /// Regra de data com parâmetros inválidos.
    RegraInvalida {
        /// Identificador do registro.
        id: String,
        /// Detalhe da violação.
        detalhe: String,
    },
    /// Abrangência com código inválido para o escopo.
    AbrangenciaInvalida {
        /// Identificador do registro.
        id: String,
        /// Detalhe da violação.
        detalhe: String,
    },
}

impl fmt::Display for ErroCalendario {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Io { caminho, detalhe } => write!(f, "erro ao ler '{caminho}': {detalhe}"),
            Self::Json { detalhe } => write!(f, "JSON de calendário inválido: {detalhe}"),
            Self::VersaoSchemaInvalida { obtida } => {
                write!(f, "versao_schema esperada 1, obtida {obtida}")
            }
            Self::CampoVazio { contexto, campo } => {
                write!(f, "{contexto}: campo obrigatório '{campo}' vazio")
            }
            Self::FormatoInvalido {
                contexto,
                campo,
                valor,
            } => write!(f, "{contexto}: formato inválido em '{campo}': {valor:?}"),
            Self::IdDuplicado { id } => write!(f, "id de registro duplicado: '{id}'"),
            Self::VigenciaInvalida {
                id,
                vigente_de,
                vigente_ate,
            } => write!(
                f,
                "registro '{id}': vigente_de ({vigente_de}) posterior a vigente_ate ({vigente_ate})"
            ),
            Self::RegraInvalida { id, detalhe } => {
                write!(f, "registro '{id}': regra inválida ({detalhe})")
            }
            Self::AbrangenciaInvalida { id, detalhe } => {
                write!(f, "registro '{id}': abrangência inválida ({detalhe})")
            }
        }
    }
}

impl std::error::Error for ErroCalendario {}

/// Calendário validado pronto para consulta em cálculos de prazos.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Calendario {
    documento: DocumentoCalendario,
}

impl Calendario {
    /// Cria um calendário vazio (sem feriados ou suspensões além de fins de semana).
    #[must_use]
    pub fn vazio() -> Self {
        Self {
            documento: DocumentoCalendario {
                versao_schema: VERSAO_SCHEMA_ESPERADA,
                descricao: "Calendário vazio".to_owned(),
                registros: Vec::new(),
            },
        }
    }

    /// Carrega e valida um calendário a partir de uma string JSON.
    ///
    /// # Errors
    /// Retorna [`ErroCalendario`] se o JSON for inválido, contiver campos
    /// desconhecidos ou violar regras do esquema.
    pub fn carregar_json_str(conteudo: &str) -> Result<Self, ErroCalendario> {
        let documento: DocumentoCalendario =
            serde_json::from_str(conteudo).map_err(|erro| ErroCalendario::Json {
                detalhe: erro.to_string(),
            })?;
        validar_documento(&documento)?;
        Ok(Self { documento })
    }

    /// Carrega e valida um calendário a partir de um arquivo JSON no disco.
    ///
    /// # Errors
    /// Retorna [`ErroCalendario`] em falha de leitura, JSON ou validação.
    pub fn carregar_arquivo(caminho: &Path) -> Result<Self, ErroCalendario> {
        let conteudo = fs::read_to_string(caminho).map_err(|erro| ErroCalendario::Io {
            caminho: caminho.display().to_string(),
            detalhe: erro.to_string(),
        })?;
        Self::carregar_json_str(&conteudo)
    }

    /// Documento subjacente validado.
    #[must_use]
    pub const fn documento(&self) -> &DocumentoCalendario {
        &self.documento
    }

    /// Lista dos registros carregados.
    #[must_use]
    pub fn registros(&self) -> &[RegistroCalendario] {
        &self.documento.registros
    }

    /// Retorna todos os registros vigentes e aplicáveis a `dia` segundo `filtro`.
    #[must_use]
    pub fn eventos_em(&self, dia: Data, filtro: &FiltroAbrangencia) -> Vec<&RegistroCalendario> {
        self.documento
            .registros
            .iter()
            .filter(|reg| {
                reg.vigente_de <= dia
                    && reg.vigente_ate.is_none_or(|fim| dia <= fim)
                    && abrangencia_casa(&reg.abrangencia, filtro)
                    && regra_aplica_em(reg.regra, dia)
            })
            .collect()
    }
}

impl Default for Calendario {
    fn default() -> Self {
        Self::vazio()
    }
}

/// Verifica se `(mes, dia)` pertence ao intervalo anual `[inicio, fim]`
/// (via [`nucleo_legal::intervalo_anual_contem`]).
///
/// Trata intervalos no mesmo ano civil e intervalos com virada de ano
/// (quando `inicio > fim`, ex.: recesso forense `20/12` a `20/01`).
#[must_use]
pub const fn intervalo_anual_contem(
    inicio_mes: u32,
    inicio_dia: u32,
    fim_mes: u32,
    fim_dia: u32,
    mes: u32,
    dia: u32,
) -> bool {
    nucleo_legal::intervalo_anual_contem(inicio_mes, inicio_dia, fim_mes, fim_dia, mes, dia)
}

const fn para_regra_pura(regra: RegraData) -> nucleo_legal::RegraCalendarioPura {
    match regra {
        RegraData::DataFixa { mes, dia } => {
            nucleo_legal::RegraCalendarioPura::DataFixa { mes, dia }
        }
        RegraData::DataUnica { data } => nucleo_legal::RegraCalendarioPura::DataUnica {
            ano: data.ano,
            mes: data.mes,
            dia: data.dia,
        },
        RegraData::MovelPascoa { deslocamento_dias } => {
            nucleo_legal::RegraCalendarioPura::MovelPascoa { deslocamento_dias }
        }
        RegraData::MovelPascoaIntervalo {
            deslocamento_inicio,
            deslocamento_fim,
        } => nucleo_legal::RegraCalendarioPura::MovelPascoaIntervalo {
            deslocamento_inicio,
            deslocamento_fim,
        },
        RegraData::IntervaloAnual {
            inicio_mes,
            inicio_dia,
            fim_mes,
            fim_dia,
        } => nucleo_legal::RegraCalendarioPura::IntervaloAnual {
            inicio_mes,
            inicio_dia,
            fim_mes,
            fim_dia,
        },
    }
}

const fn regra_aplica_em(regra: RegraData, dia: Data) -> bool {
    nucleo_legal::regra_aplica_em(
        para_regra_pura(regra),
        dia.ano,
        dia.mes,
        dia.dia,
        dia.para_dias(),
    )
}

fn abrangencia_casa(abrangencia: &Abrangencia, filtro: &FiltroAbrangencia) -> bool {
    match abrangencia {
        Abrangencia::Nacional(_) => filtro.incluir_nacional,
        Abrangencia::Uf(uf) => filtro.ufs.iter().any(|item| item == uf),
        Abrangencia::MunicipioIbge(mun) => filtro.municipios_ibge.iter().any(|item| item == mun),
        Abrangencia::Tribunal(trib) => filtro.tribunais.iter().any(|item| item == trib),
        Abrangencia::OrgaoComarca(org) => filtro.orgaos_comarcas.iter().any(|item| item == org),
    }
}

fn id_slug_valido(id: &str) -> bool {
    if id.is_empty() {
        return false;
    }
    let mut anterior_hifen = true;
    for b in id.bytes() {
        if b == b'-' {
            if anterior_hifen {
                return false;
            }
            anterior_hifen = true;
        } else if b.is_ascii_lowercase() || b.is_ascii_digit() {
            anterior_hifen = false;
        } else {
            return false;
        }
    }
    !anterior_hifen
}

fn sha256_valido(sha: &str) -> bool {
    sha.len() == 64 && sha.bytes().all(|b| matches!(b, b'0'..=b'9' | b'a'..=b'f'))
}

fn url_oficial_valida(url: &str) -> bool {
    if url.is_empty() || url.bytes().any(|b| b.is_ascii_whitespace()) {
        return false;
    }
    let resto = if let Some(r) = url.strip_prefix("https://") {
        r
    } else if let Some(r) = url.strip_prefix("http://") {
        r
    } else {
        return false;
    };
    let host = resto.split('/').next().unwrap_or("");
    !host.is_empty()
}

const fn mes_dia_valido(mes: u32, dia: u32) -> bool {
    mes >= 1 && mes <= 12 && dia >= 1 && dia <= 31 && nucleo_legal::data_valida(2024, mes, dia)
}

fn validar_documento(doc: &DocumentoCalendario) -> Result<(), ErroCalendario> {
    if doc.versao_schema != VERSAO_SCHEMA_ESPERADA {
        return Err(ErroCalendario::VersaoSchemaInvalida {
            obtida: doc.versao_schema,
        });
    }
    if doc.descricao.trim().is_empty() {
        return Err(ErroCalendario::CampoVazio {
            contexto: "documento".to_owned(),
            campo: "descricao",
        });
    }

    let mut ids_vistos = HashSet::with_capacity(doc.registros.len());
    for reg in &doc.registros {
        if !id_slug_valido(&reg.id) {
            return Err(ErroCalendario::FormatoInvalido {
                contexto: "registro".to_owned(),
                campo: "id",
                valor: reg.id.clone(),
            });
        }
        if !ids_vistos.insert(reg.id.as_str()) {
            return Err(ErroCalendario::IdDuplicado { id: reg.id.clone() });
        }
        if reg.nome.trim().is_empty() {
            return Err(ErroCalendario::CampoVazio {
                contexto: format!("registro '{}'", reg.id),
                campo: "nome",
            });
        }
        if let Some(ate) = reg.vigente_ate {
            if reg.vigente_de > ate {
                return Err(ErroCalendario::VigenciaInvalida {
                    id: reg.id.clone(),
                    vigente_de: reg.vigente_de,
                    vigente_ate: ate,
                });
            }
        }
        validar_regra(&reg.id, reg.regra)?;
        validar_abrangencia(&reg.id, &reg.abrangencia)?;
        validar_norma(&reg.id, &reg.norma)?;
    }

    Ok(())
}

fn validar_regra(id: &str, regra: RegraData) -> Result<(), ErroCalendario> {
    match regra {
        RegraData::DataFixa { mes, dia } => {
            if !mes_dia_valido(mes, dia) {
                return Err(ErroCalendario::RegraInvalida {
                    id: id.to_owned(),
                    detalhe: format!("data_fixa inválida: mês {mes}, dia {dia}"),
                });
            }
        }
        RegraData::DataUnica { .. } => {}
        RegraData::MovelPascoa { deslocamento_dias } => {
            if !(DESLOCAMENTO_PASCOA_MIN..=DESLOCAMENTO_PASCOA_MAX).contains(&deslocamento_dias) {
                return Err(ErroCalendario::RegraInvalida {
                    id: id.to_owned(),
                    detalhe: format!(
                        "deslocamento_dias ({deslocamento_dias}) fora de {DESLOCAMENTO_PASCOA_MIN}..={DESLOCAMENTO_PASCOA_MAX}"
                    ),
                });
            }
        }
        RegraData::MovelPascoaIntervalo {
            deslocamento_inicio,
            deslocamento_fim,
        } => {
            if !(DESLOCAMENTO_PASCOA_MIN..=DESLOCAMENTO_PASCOA_MAX).contains(&deslocamento_inicio)
                || !(DESLOCAMENTO_PASCOA_MIN..=DESLOCAMENTO_PASCOA_MAX).contains(&deslocamento_fim)
            {
                return Err(ErroCalendario::RegraInvalida {
                    id: id.to_owned(),
                    detalhe: format!(
                        "deslocamento fora de {DESLOCAMENTO_PASCOA_MIN}..={DESLOCAMENTO_PASCOA_MAX}"
                    ),
                });
            }
            if deslocamento_inicio > deslocamento_fim {
                return Err(ErroCalendario::RegraInvalida {
                    id: id.to_owned(),
                    detalhe: format!(
                        "deslocamento_inicio ({deslocamento_inicio}) > deslocamento_fim ({deslocamento_fim})"
                    ),
                });
            }
        }
        RegraData::IntervaloAnual {
            inicio_mes,
            inicio_dia,
            fim_mes,
            fim_dia,
        } => {
            if !mes_dia_valido(inicio_mes, inicio_dia) || !mes_dia_valido(fim_mes, fim_dia) {
                return Err(ErroCalendario::RegraInvalida {
                    id: id.to_owned(),
                    detalhe: format!(
                        "intervalo_anual inválido: {inicio_mes:02}/{inicio_dia:02}..{fim_mes:02}/{fim_dia:02}"
                    ),
                });
            }
        }
    }
    Ok(())
}

fn validar_abrangencia(id: &str, abrangencia: &Abrangencia) -> Result<(), ErroCalendario> {
    match abrangencia {
        Abrangencia::Nacional(cod) => {
            if cod != "BR" {
                return Err(ErroCalendario::AbrangenciaInvalida {
                    id: id.to_owned(),
                    detalhe: format!("escopo nacional exige codigo 'BR', obtido '{cod}'"),
                });
            }
        }
        Abrangencia::Uf(uf) => {
            if !UFS_VALIDAS.contains(&uf.as_str()) {
                return Err(ErroCalendario::AbrangenciaInvalida {
                    id: id.to_owned(),
                    detalhe: format!("sigla de UF inválida: '{uf}'"),
                });
            }
        }
        Abrangencia::MunicipioIbge(cod) => {
            if cod.len() != 7 || !cod.bytes().all(|b| b.is_ascii_digit()) {
                return Err(ErroCalendario::AbrangenciaInvalida {
                    id: id.to_owned(),
                    detalhe: format!("código IBGE inválido: '{cod}'"),
                });
            }
        }
        Abrangencia::Tribunal(cod) => {
            if !(2..=20).contains(&cod.len())
                || !cod
                    .bytes()
                    .all(|b| b.is_ascii_uppercase() || b.is_ascii_digit() || b == b'_' || b == b'-')
            {
                return Err(ErroCalendario::AbrangenciaInvalida {
                    id: id.to_owned(),
                    detalhe: format!("código de tribunal inválido: '{cod}'"),
                });
            }
        }
        Abrangencia::OrgaoComarca(cod) => {
            if !(2..=80).contains(&cod.len())
                || !cod.bytes().all(|b| {
                    b.is_ascii_alphanumeric() || matches!(b, b'.' | b'_' | b':' | b'/' | b'-')
                })
            {
                return Err(ErroCalendario::AbrangenciaInvalida {
                    id: id.to_owned(),
                    detalhe: format!("código de orgao_comarca inválido: '{cod}'"),
                });
            }
        }
    }
    Ok(())
}

fn validar_norma(id: &str, norma: &Norma) -> Result<(), ErroCalendario> {
    let contexto = format!("registro '{id}'.norma");
    if norma.urn_lexml.trim().is_empty() {
        return Err(ErroCalendario::CampoVazio {
            contexto,
            campo: "urn_lexml",
        });
    }
    if !norma.urn_lexml.starts_with("urn:lex:br:")
        || norma.urn_lexml.len() <= "urn:lex:br:".len()
        || norma.urn_lexml.bytes().any(|b| b.is_ascii_whitespace())
    {
        return Err(ErroCalendario::FormatoInvalido {
            contexto,
            campo: "urn_lexml",
            valor: norma.urn_lexml.clone(),
        });
    }
    if norma.artigo.trim().is_empty() {
        return Err(ErroCalendario::CampoVazio {
            contexto,
            campo: "artigo",
        });
    }
    if norma.link_oficial.trim().is_empty() {
        return Err(ErroCalendario::CampoVazio {
            contexto,
            campo: "link_oficial",
        });
    }
    if !url_oficial_valida(&norma.link_oficial) {
        return Err(ErroCalendario::FormatoInvalido {
            contexto,
            campo: "link_oficial",
            valor: norma.link_oficial.clone(),
        });
    }
    if norma.trecho.trim().is_empty() {
        return Err(ErroCalendario::CampoVazio {
            contexto,
            campo: "trecho",
        });
    }
    if norma.sha256_trecho.trim().is_empty() {
        return Err(ErroCalendario::CampoVazio {
            contexto,
            campo: "sha256_trecho",
        });
    }
    if !sha256_valido(&norma.sha256_trecho) {
        return Err(ErroCalendario::FormatoInvalido {
            contexto,
            campo: "sha256_trecho",
            valor: norma.sha256_trecho.clone(),
        });
    }
    if let Some(ref corpus) = norma.arquivo_corpus {
        if corpus.trim().is_empty() {
            return Err(ErroCalendario::CampoVazio {
                contexto,
                campo: "arquivo_corpus",
            });
        }
    }
    Ok(())
}

#[cfg(kani)]
mod provas {
    use super::*;

    #[kani::proof]
    #[kani::solver(cadical)]
    fn intervalo_anual_contem_extremos() {
        let im: u32 = kani::any();
        let id: u32 = kani::any();
        let fm: u32 = kani::any();
        let fd: u32 = kani::any();
        kani::assume(nucleo_legal::data_valida(2024, im, id));
        kani::assume(nucleo_legal::data_valida(2024, fm, fd));
        assert!(intervalo_anual_contem(im, id, fm, fd, im, id));
        assert!(intervalo_anual_contem(im, id, fm, fd, fm, fd));
    }
}

impl Calendario {
    /// Combina múltiplos calendários validados garantindo unicidade global de `id`.
    ///
    /// # Errors
    /// Retorna [`ErroCalendario::IdDuplicado`] se dois registros compartilharem o mesmo `id`.
    pub fn combinar(calendarios: Vec<Self>) -> Result<Self, ErroCalendario> {
        let mut iter = calendarios.into_iter();
        let Some(primeiro) = iter.next() else {
            return Ok(Self::vazio());
        };
        let restantes: Vec<Self> = iter.collect();
        if restantes.is_empty() {
            return Ok(primeiro);
        }

        let total_arquivos = 1 + restantes.len();
        let total_registros: usize = primeiro.documento.registros.len()
            + restantes
                .iter()
                .map(|c| c.documento.registros.len())
                .sum::<usize>();
        let mut ids_vistos = HashSet::with_capacity(total_registros);
        let mut registros = Vec::with_capacity(total_registros);

        for cal in std::iter::once(primeiro).chain(restantes) {
            for reg in cal.documento.registros {
                if !ids_vistos.insert(reg.id.clone()) {
                    return Err(ErroCalendario::IdDuplicado { id: reg.id });
                }
                registros.push(reg);
            }
        }

        Ok(Self {
            documento: DocumentoCalendario {
                versao_schema: VERSAO_SCHEMA_ESPERADA,
                descricao: format!("Calendário combinado ({total_arquivos} fonte(s))"),
                registros,
            },
        })
    }

    /// Carrega e valida múltiplos arquivos JSON de calendário garantindo unicidade global de `id`.
    ///
    /// # Errors
    /// Retorna [`ErroCalendario`] em falha de leitura, JSON, validação ou `id` duplicado.
    pub fn carregar_arquivos<P: AsRef<Path>>(caminhos: &[P]) -> Result<Self, ErroCalendario> {
        let mut carregados = Vec::with_capacity(caminhos.len());
        for caminho in caminhos {
            carregados.push(Self::carregar_arquivo(caminho.as_ref())?);
        }
        Self::combinar(carregados)
    }

    /// Carrega e valida todos os arquivos de dados JSON de um diretório de calendário
    /// (ex.: `nacionais.json`, `estaduais.json`, `municipais-capitais.json`, `tribunais.json`),
    /// ignorando esquemas (`schema.json`, `regras-schema.json`, `regras-codigos.json`) e vetores
    /// (`vetores-*.json`), com unicidade global de `id`.
    ///
    /// # Errors
    /// Retorna [`ErroCalendario`] se o diretório não existir, não contiver arquivos de
    /// calendário ou se algum arquivo falhar na validação / tiver `id` duplicado.
    pub fn carregar_diretorio(diretorio: &Path) -> Result<Self, ErroCalendario> {
        let entradas = fs::read_dir(diretorio).map_err(|erro| ErroCalendario::Io {
            caminho: diretorio.display().to_string(),
            detalhe: erro.to_string(),
        })?;

        let mut caminhos = Vec::new();
        for entrada_res in entradas {
            let entrada = entrada_res.map_err(|erro| ErroCalendario::Io {
                caminho: diretorio.display().to_string(),
                detalhe: erro.to_string(),
            })?;
            let path = entrada.path();
            if !path.is_file() {
                continue;
            }
            if path.extension().and_then(|s| s.to_str()) != Some("json") {
                continue;
            }
            let nome = path.file_name().and_then(|s| s.to_str()).unwrap_or("");
            if matches!(
                nome,
                "schema.json" | "regras-schema.json" | "regras-codigos.json"
            ) || nome.starts_with("vetores-")
            {
                continue;
            }
            caminhos.push(path);
        }

        caminhos.sort();
        if caminhos.is_empty() {
            return Err(ErroCalendario::Io {
                caminho: diretorio.display().to_string(),
                detalhe: "nenhum arquivo JSON de calendário encontrado no diretório".to_owned(),
            });
        }

        Self::carregar_arquivos(&caminhos)
    }
}
