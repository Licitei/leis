//! Motor executável de cálculo do IRPF (ano-calendário 2025 e ano-calendário 2026).
//!
//! Contraparte em Rust de `scripts/formal/lean/Formal/Irpf.lean`, verificada por testes
//! unitários e diferenciais contra o binário Lean (`irpf_vetores`) e contra o PGD IRPF 2026
//! oficial da Receita Federal (`benchmark/irpf/`).
//!
//! Nível de garantia em `NIVEIS.md`: `teste` (não é prova formal; as provas sobre o modelo
//! matemático ficam em `scripts/formal/lean/Formal/Irpf.lean`, nível `kernel-lean`).

pub mod ajuste;
pub mod tabelas;

pub use ajuste::{
    calcular_ajuste_2025, calcular_ajuste_2025_centavos, centavos_assinados_para_reais,
    centavos_para_reais, reais_para_centavos, CasoDeclaracao, Dependente, MesCarneLeao, Pagamento,
    RendimentoPj, RendimentoRra, ResultadoAjuste, ResultadoAjusteCentavos, ResumoCompleta,
    ResumoSimplificada,
};
pub use tabelas::{
    calcular_anual_2026, deducao_instrucao, deducao_pgbl, deducao_pgbl_condicionada,
    desconto_simplificado_2025, desconto_simplificado_2026, dividir_mil, imposto_anual_2025,
    imposto_anual_2025_pol, imposto_anual_2025_soma_literal, imposto_anual_2026,
    imposto_anual_2026_pol, imposto_mensal_2026, imposto_rra_2025_mai_dez, irrf_mensal_2026,
    reducao_anual_2026, reducao_mensal_2026, OpcaoDeclaracao, PoliticaArredondamento,
    ResultadoAnual2026, ResultadoMensal2026, SituacaoPrevidenciaria, DEDUCAO_DEPENDENTE_CENTAVOS,
    DESCONTO_SIMPLIFICADO_MENSAL_2026_CENTAVOS, LIMITE_INSTRUCAO_CENTAVOS,
    LIMITE_SIMPLIFICADO_2025_CENTAVOS, LIMITE_SIMPLIFICADO_2026_CENTAVOS, PGBL_MILESIMOS,
    SIMPLIFICADO_MILESIMOS,
};
