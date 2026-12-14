//! Motor de cálculo de prazos processuais do CPC com trilha auditável.

pub mod calendario;
pub mod data;
pub mod motor;
pub mod pascoa;
mod regimes_corridos;
pub mod regras;

pub use calendario::{
    Abrangencia, Calendario, DocumentoCalendario, ErroCalendario, FiltroAbrangencia, Norma,
    RegistroCalendario, RegraData, TipoEvento,
};
pub use data::Data;
pub use motor::{
    calcular_prazo, motivos_nao_util, ErroPrazo, MotivoNaoUtil, PassoTrilha, Regime,
    ResultadoPrazo, JANELA_MAX,
};
pub use pascoa::{pascoa_dias, pascoa_gregoriana};
pub use regras::{
    calcular_prazo_codigo, CodigoNormativo, CodigoRegra, ErroPrazoCodigo, ModalidadeArt231,
    OpcoesCodigo, ResultadoPrazoCodigo,
};
