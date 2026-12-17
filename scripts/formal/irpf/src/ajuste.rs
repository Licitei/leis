//! Declaração de Ajuste Anual AC 2025 (exercício 2026) sobre JSON estruturado.
//!
//! Aceita o mesmo esquema de entrada dos casos do benchmark (`benchmark/irpf/`) e
//! produz saída exata ao centavo compatível com `Formal.Irpf.calcularAjuste2025` e com o
//! motor oficial PGD IRPF 2026 (`IRPF2026-1.5`).

use std::collections::BTreeMap;

use serde::{Deserialize, Serialize};

use crate::tabelas::{
    deducao_pgbl, desconto_simplificado_2025, imposto_anual_2025_pol, imposto_rra_2025_mai_dez,
    OpcaoDeclaracao, PoliticaArredondamento, DEDUCAO_DEPENDENTE_CENTAVOS,
    LIMITE_INSTRUCAO_CENTAVOS,
};

const CODIGOS_INSTRUCAO: &[&str] = &["01", "02"];
const CODIGOS_MEDICAS: &[&str] = &[
    "09", "10", "11", "12", "13", "14", "15", "16", "17", "18", "19", "20", "21", "22", "26",
];
const CODIGOS_PENSAO_JUDICIAL: &[&str] = &["30", "31"];
const CODIGOS_PENSAO_ESCRITURA: &[&str] = &["33", "34"];
const CODIGOS_PGBL: &[&str] = &["36"];

/// Converte valor em reais (`f64`, não negativo) para centavos inteiros.
#[must_use]
pub fn reais_para_centavos(reais: f64) -> u64 {
    if !reais.is_finite() || reais <= 0.0 {
        return 0;
    }
    #[expect(
        clippy::cast_possible_truncation,
        clippy::cast_sign_loss,
        reason = "valor finito positivo arredondado em centavos dentro do domínio monetário de u64"
    )]
    {
        (reais * 100.0).round() as u64
    }
}

/// Formata centavos inteiros sem sinal em reais com 2 casas decimais (`f64`).
#[must_use]
pub fn centavos_para_reais(centavos: u64) -> f64 {
    #[expect(
        clippy::cast_precision_loss,
        reason = "valores monetários de IRPF (< 10^13 centavos) são exatos em f64"
    )]
    let v = (centavos as f64) / 100.0;
    v
}

/// Formata centavos inteiros com sinal em reais com 2 casas decimais (`f64`).
#[must_use]
pub fn centavos_assinados_para_reais(centavos: i64) -> f64 {
    #[expect(
        clippy::cast_precision_loss,
        reason = "valores monetários de IRPF (< 10^13 centavos) são exatos em f64"
    )]
    let v = (centavos as f64) / 100.0;
    v
}

/// Rendimento recebido de Pessoa Jurídica (titular ou dependente).
#[derive(Debug, Clone, Default, Deserialize, Serialize)]
pub struct RendimentoPj {
    #[serde(default)]
    pub cnpj: Option<String>,
    #[serde(default)]
    pub dependente: Option<String>,
    pub rendimento: f64,
    #[serde(default)]
    pub prev_oficial: f64,
    #[serde(default)]
    pub irrf: f64,
    #[serde(default)]
    pub decimo_terceiro: f64,
    #[serde(default)]
    pub irrf_13: f64,
}

/// Lançamento mensal de Carnê-Leão / rendimentos de PF ou exterior (titular ou dependente).
#[derive(Debug, Clone, Default, Deserialize, Serialize)]
pub struct MesCarneLeao {
    pub mes: u8,
    #[serde(default)]
    pub dependente: Option<String>,
    #[serde(default)]
    pub pessoa_fisica: f64,
    #[serde(default)]
    pub alugueis: f64,
    #[serde(default)]
    pub outros: f64,
    #[serde(default)]
    pub previdencia: f64,
    #[serde(default)]
    pub livro_caixa: f64,
    #[serde(default)]
    pub darf_pago: f64,
}

/// Dependente informado na declaração.
#[derive(Debug, Clone, Default, Deserialize, Serialize)]
pub struct Dependente {
    pub nome: String,
    #[serde(default)]
    pub nascimento: Option<String>,
    #[serde(default)]
    pub codigo: Option<String>,
}

/// Pagamento dedutível efetuado no ano-calendário.
#[derive(Debug, Clone, Default, Deserialize, Serialize)]
pub struct Pagamento {
    pub codigo: String,
    #[serde(default = "tipo_titular_padrao")]
    pub tipo: String,
    #[serde(default)]
    pub beneficiario: String,
    pub valor: f64,
    #[serde(default)]
    pub nao_dedutivel: f64,
}

fn tipo_titular_padrao() -> String {
    "T".to_owned()
}

/// Rendimento Recebido Acumuladamente (RRA — Lei 7.713/1988, art. 12-A).
#[derive(Debug, Clone, Default, Deserialize, Serialize)]
pub struct RendimentoRra {
    #[serde(default)]
    pub cnpj: Option<String>,
    /// `"exclusiva"` (padrão art. 12-A, caput) ou `"ajuste"` (opção irretratável do § 5º).
    #[serde(default = "opcao_rra_padrao")]
    pub opcao: String,
    pub rendimento: f64,
    #[serde(default)]
    pub prev_oficial: f64,
    #[serde(default)]
    pub pensao: f64,
    #[serde(default)]
    pub irrf: f64,
    #[serde(default = "meses_rra_padrao")]
    pub num_meses: u64,
}

fn opcao_rra_padrao() -> String {
    "exclusiva".to_owned()
}

const fn meses_rra_padrao() -> u64 {
    1
}

/// Entrada completa de um caso de Declaração de Ajuste Anual AC 2025.
#[derive(Debug, Clone, Default, Deserialize, Serialize)]
pub struct CasoDeclaracao {
    #[serde(default)]
    pub id: Option<String>,
    #[serde(default)]
    pub rendimentos_pj: Vec<RendimentoPj>,
    #[serde(default)]
    pub rendimentos_pj_dependentes: Vec<RendimentoPj>,
    #[serde(default)]
    pub carne_leao: Vec<MesCarneLeao>,
    #[serde(default)]
    pub carne_leao_dependentes: Vec<MesCarneLeao>,
    #[serde(default)]
    pub dependentes: Vec<Dependente>,
    #[serde(default)]
    pub pagamentos: Vec<Pagamento>,
    #[serde(default)]
    pub rra: Vec<RendimentoRra>,
}

/// Resumo da opção por deduções legais (Completa).
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ResumoCompleta {
    pub previdencia_oficial: f64,
    pub previdencia_complementar: f64,
    pub deducao_dependentes: f64,
    pub despesas_instrucao: f64,
    pub despesas_medicas: f64,
    pub pensao_alimenticia: f64,
    pub pensao_escritura: f64,
    pub livro_caixa: f64,
    pub total_deducoes: f64,
    pub base_calculo: f64,
    pub imposto_devido: f64,
}

/// Resumo da opção por desconto simplificado (Simplificada).
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ResumoSimplificada {
    pub desconto_simplificado: f64,
    pub base_calculo: f64,
    pub imposto_devido: f64,
}

/// Resultado completo do ajuste anual AC 2025, compatível com `pontuar.py`.
#[derive(Debug, Clone, PartialEq, Serialize, Deserialize)]
pub struct ResultadoAjuste {
    #[serde(skip_serializing_if = "Option::is_none")]
    pub id: Option<String>,
    pub total_rendimentos_tributaveis: f64,
    pub completa: ResumoCompleta,
    pub simplificada: ResumoSimplificada,
    pub imposto_pago: f64,
    pub imposto_rra_exclusivo: f64,
    pub melhor_opcao: OpcaoDeclaracao,
    /// `> 0` a pagar, `< 0` a restituir.
    pub saldo: f64,
}

/// Resultado em centavos inteiros (para conferência exata Rust × Lean).
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub struct ResultadoAjusteCentavos {
    pub total_rendimentos_tributaveis: u64,
    pub previdencia_oficial: u64,
    pub previdencia_complementar: u64,
    pub deducao_dependentes: u64,
    pub despesas_instrucao: u64,
    pub despesas_medicas: u64,
    pub pensao_alimenticia: u64,
    pub pensao_escritura: u64,
    pub livro_caixa: u64,
    pub total_deducoes: u64,
    pub base_completa: u64,
    pub imposto_completa: u64,
    pub desconto_simplificado: u64,
    pub base_simplificada: u64,
    pub imposto_simplificada: u64,
    pub imposto_devido: u64,
    pub imposto_pago: u64,
    pub imposto_rra_exclusivo: u64,
    pub melhor_opcao: OpcaoDeclaracao,
    pub saldo_pagar: u64,
    pub saldo_restituir: u64,
    pub saldo: i64,
}

struct AcumuladoRendimentos {
    rend: u64,
    prev_of: u64,
    pago: u64,
    livro: u64,
    pensao_jud: u64,
    imposto_rra_exclusivo: u64,
    irrf_rra_exclusivo: u64,
}

fn acumular_rendimentos(caso: &CasoDeclaracao) -> AcumuladoRendimentos {
    let mut acc = AcumuladoRendimentos {
        rend: 0,
        prev_of: 0,
        pago: 0,
        livro: 0,
        pensao_jud: 0,
        imposto_rra_exclusivo: 0,
        irrf_rra_exclusivo: 0,
    };

    for r in caso
        .rendimentos_pj
        .iter()
        .chain(caso.rendimentos_pj_dependentes.iter())
    {
        acc.rend = acc.rend.saturating_add(reais_para_centavos(r.rendimento));
        acc.prev_of = acc
            .prev_of
            .saturating_add(reais_para_centavos(r.prev_oficial));
        acc.pago = acc.pago.saturating_add(reais_para_centavos(r.irrf));
    }

    for m in caso
        .carne_leao
        .iter()
        .chain(caso.carne_leao_dependentes.iter())
    {
        acc.rend = acc
            .rend
            .saturating_add(reais_para_centavos(m.pessoa_fisica))
            .saturating_add(reais_para_centavos(m.alugueis))
            .saturating_add(reais_para_centavos(m.outros));
        acc.prev_of = acc
            .prev_of
            .saturating_add(reais_para_centavos(m.previdencia));
        acc.livro = acc.livro.saturating_add(reais_para_centavos(m.livro_caixa));
        acc.pago = acc.pago.saturating_add(reais_para_centavos(m.darf_pago));
    }

    for rra in &caso.rra {
        let r_rend = reais_para_centavos(rra.rendimento);
        let r_prev = reais_para_centavos(rra.prev_oficial);
        let r_pensao = reais_para_centavos(rra.pensao);
        let r_irrf = reais_para_centavos(rra.irrf);
        if rra.opcao.eq_ignore_ascii_case("ajuste") {
            acc.rend = acc.rend.saturating_add(r_rend);
            acc.prev_of = acc.prev_of.saturating_add(r_prev);
            acc.pensao_jud = acc.pensao_jud.saturating_add(r_pensao);
            acc.pago = acc.pago.saturating_add(r_irrf);
        } else {
            let base_rra = r_rend.saturating_sub(r_prev).saturating_sub(r_pensao);
            let imp_rra = imposto_rra_2025_mai_dez(base_rra, rra.num_meses);
            acc.imposto_rra_exclusivo = acc.imposto_rra_exclusivo.saturating_add(imp_rra);
            acc.irrf_rra_exclusivo = acc.irrf_rra_exclusivo.saturating_add(r_irrf);
        }
    }

    acc
}

struct AcumuladoPagamentos {
    instrucao: u64,
    medicas: u64,
    pensao_jud: u64,
    pensao_esc: u64,
    pgbl_bruto: u64,
}

fn acumular_pagamentos(pagamentos: &[Pagamento]) -> AcumuladoPagamentos {
    let mut instrucao_por_benef: BTreeMap<(&str, &str), u64> = BTreeMap::new();
    let mut medicas = 0u64;
    let mut pensao_jud = 0u64;
    let mut pensao_esc = 0u64;
    let mut pgbl_bruto = 0u64;

    for p in pagamentos {
        let cod = p.codigo.as_str();
        let val = reais_para_centavos(p.valor);
        let nao_ded = reais_para_centavos(p.nao_dedutivel);
        let liq = val.saturating_sub(nao_ded);
        if CODIGOS_INSTRUCAO.contains(&cod) {
            let chave = (p.tipo.as_str(), p.beneficiario.as_str());
            let entry = instrucao_por_benef.entry(chave).or_insert(0);
            *entry = entry.saturating_add(liq);
        } else if CODIGOS_MEDICAS.contains(&cod) {
            medicas = medicas.saturating_add(liq);
        } else if CODIGOS_PENSAO_JUDICIAL.contains(&cod) {
            pensao_jud = pensao_jud.saturating_add(val);
        } else if CODIGOS_PENSAO_ESCRITURA.contains(&cod) {
            pensao_esc = pensao_esc.saturating_add(val);
        } else if CODIGOS_PGBL.contains(&cod) {
            pgbl_bruto = pgbl_bruto.saturating_add(val);
        }
    }

    let instrucao = instrucao_por_benef
        .values()
        .map(|&v| v.min(LIMITE_INSTRUCAO_CENTAVOS))
        .fold(0u64, u64::saturating_add);

    AcumuladoPagamentos {
        instrucao,
        medicas,
        pensao_jud,
        pensao_esc,
        pgbl_bruto,
    }
}

/// Calcula a Declaração de Ajuste Anual AC 2025 em centavos inteiros.
#[must_use]
pub fn calcular_ajuste_2025_centavos(
    caso: &CasoDeclaracao,
    pol: PoliticaArredondamento,
) -> ResultadoAjusteCentavos {
    let acc = acumular_rendimentos(caso);
    let pag = acumular_pagamentos(&caso.pagamentos);

    let n_dep = u64::try_from(caso.dependentes.len()).unwrap_or(u64::MAX);
    let ded_dep = n_dep.saturating_mul(DEDUCAO_DEPENDENTE_CENTAVOS);
    let pensao_jud = acc.pensao_jud.saturating_add(pag.pensao_jud);
    let pgbl = deducao_pgbl(pag.pgbl_bruto, acc.rend);

    let total_ded = acc
        .prev_of
        .saturating_add(pgbl)
        .saturating_add(ded_dep)
        .saturating_add(pag.instrucao)
        .saturating_add(pag.medicas)
        .saturating_add(pensao_jud)
        .saturating_add(pag.pensao_esc)
        .saturating_add(acc.livro);

    let base_c = acc.rend.saturating_sub(total_ded);
    let imp_c = imposto_anual_2025_pol(pol, base_c);

    let desc_s = desconto_simplificado_2025(acc.rend);
    let base_s = acc.rend.saturating_sub(desc_s);
    let imp_s = imposto_anual_2025_pol(pol, base_s);

    let (melhor_opcao, devido) = if imp_s <= imp_c {
        (OpcaoDeclaracao::Simplificada, imp_s)
    } else {
        (OpcaoDeclaracao::Completa, imp_c)
    };
    let devido_total = devido.saturating_add(acc.imposto_rra_exclusivo);
    let pago_total = acc.pago.saturating_add(acc.irrf_rra_exclusivo);
    let saldo_pagar = devido_total.saturating_sub(pago_total);
    let saldo_restituir = pago_total.saturating_sub(devido_total);
    let saldo = i64::try_from(saldo_pagar).unwrap_or(i64::MAX)
        - i64::try_from(saldo_restituir).unwrap_or(i64::MAX);

    ResultadoAjusteCentavos {
        total_rendimentos_tributaveis: acc.rend,
        previdencia_oficial: acc.prev_of,
        previdencia_complementar: pgbl,
        deducao_dependentes: ded_dep,
        despesas_instrucao: pag.instrucao,
        despesas_medicas: pag.medicas,
        pensao_alimenticia: pensao_jud,
        pensao_escritura: pag.pensao_esc,
        livro_caixa: acc.livro,
        total_deducoes: total_ded,
        base_completa: base_c,
        imposto_completa: imp_c,
        desconto_simplificado: desc_s,
        base_simplificada: base_s,
        imposto_simplificada: imp_s,
        imposto_devido: devido,
        imposto_pago: acc.pago,
        imposto_rra_exclusivo: acc.imposto_rra_exclusivo,
        melhor_opcao,
        saldo_pagar,
        saldo_restituir,
        saldo,
    }
}

/// Calcula a Declaração de Ajuste Anual AC 2025 em reais (formato compatível com `pontuar.py`).
#[must_use]
pub fn calcular_ajuste_2025(caso: &CasoDeclaracao, pol: PoliticaArredondamento) -> ResultadoAjuste {
    let r = calcular_ajuste_2025_centavos(caso, pol);
    ResultadoAjuste {
        id: caso.id.clone(),
        total_rendimentos_tributaveis: centavos_para_reais(r.total_rendimentos_tributaveis),
        completa: ResumoCompleta {
            previdencia_oficial: centavos_para_reais(r.previdencia_oficial),
            previdencia_complementar: centavos_para_reais(r.previdencia_complementar),
            deducao_dependentes: centavos_para_reais(r.deducao_dependentes),
            despesas_instrucao: centavos_para_reais(r.despesas_instrucao),
            despesas_medicas: centavos_para_reais(r.despesas_medicas),
            pensao_alimenticia: centavos_para_reais(r.pensao_alimenticia),
            pensao_escritura: centavos_para_reais(r.pensao_escritura),
            livro_caixa: centavos_para_reais(r.livro_caixa),
            total_deducoes: centavos_para_reais(r.total_deducoes),
            base_calculo: centavos_para_reais(r.base_completa),
            imposto_devido: centavos_para_reais(r.imposto_completa),
        },
        simplificada: ResumoSimplificada {
            desconto_simplificado: centavos_para_reais(r.desconto_simplificado),
            base_calculo: centavos_para_reais(r.base_simplificada),
            imposto_devido: centavos_para_reais(r.imposto_simplificada),
        },
        imposto_pago: centavos_para_reais(r.imposto_pago),
        imposto_rra_exclusivo: centavos_para_reais(r.imposto_rra_exclusivo),
        melhor_opcao: r.melhor_opcao,
        saldo: centavos_assinados_para_reais(r.saldo),
    }
}
