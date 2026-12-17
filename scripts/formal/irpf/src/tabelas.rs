//! Tabelas progressivas, deduções e reduções do IRPF (AC 2025 e AC 2026) em centavos inteiros.
//!
//! Contraparte executável em Rust de `scripts/formal/lean/Formal/Irpf.lean`.
//! Unidades: valores monetários em centavos (`u64`), alíquotas em milésimos (`u64`).
//! Multiplicações intermediárias usam `u128` para evitar overflow.

use serde::{Deserialize, Serialize};

/// Lei 9.250/1995, art. 8º, II, c, 9: R$ 2.275,08 por dependente.
pub const DEDUCAO_DEPENDENTE_CENTAVOS: u64 = 227_508;

/// Lei 9.250/1995, art. 8º, II, b, 10: R$ 3.561,50 por beneficiário.
pub const LIMITE_INSTRUCAO_CENTAVOS: u64 = 356_150;

/// Lei 9.250/1995, art. 10, IX: R$ 16.754,34 (até AC 2025).
pub const LIMITE_SIMPLIFICADO_2025_CENTAVOS: u64 = 1_675_434;

/// Lei 9.250/1995, art. 10, X (Lei 15.270/2025): R$ 17.640,00 (a partir de AC 2026).
pub const LIMITE_SIMPLIFICADO_2026_CENTAVOS: u64 = 1_764_000;

/// Lei 9.250/1995, art. 4º, § 2º: 25% da 1ª faixa mensal (R$ 2.428,80) = R$ 607,20.
pub const DESCONTO_SIMPLIFICADO_MENSAL_2026_CENTAVOS: u64 = 60_720;

/// Lei 9.532/1997, art. 11: limite de 12% para previdência complementar (PGBL/FAPI).
pub const PGBL_MILESIMOS: u64 = 120;

/// Lei 9.250/1995, art. 10: 20% dos rendimentos tributáveis no desconto simplificado.
pub const SIMPLIFICADO_MILESIMOS: u64 = 200;

/// Política de arredondamento para frações de centavo (milésimos de centavo → centavos).
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum PoliticaArredondamento {
    /// Truncamento (divisão natural), adotado pelo PGD IRPF 2026 (`IRPF2026-1.5`).
    Truncar,
    /// Arredondamento `HALF_EVEN` (ABNT NBR 5891).
    HalfEven,
}

/// Condição previdenciária para elegibilidade de PGBL (Lei 9.532/1997, art. 11, caput e § 5º).
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum SituacaoPrevidenciaria {
    ContribuinteAtivo,
    AposentadoOuPensionista,
}

/// Opção de tributação da Declaração de Ajuste Anual.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum OpcaoDeclaracao {
    Simplificada,
    Completa,
}

/// Resultado do cálculo mensal de IRRF 2026 (Lei 11.482 art. 1º XII + Lei 9.250 art. 3º-A).
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub struct ResultadoMensal2026 {
    pub base_calculo_centavos: u64,
    pub imposto_tabela_centavos: u64,
    pub reducao_centavos: u64,
    pub irrf_centavos: u64,
}

/// Resultado comparativo anual AC 2026 (exercício 2027, com redução da Lei 15.270/2025 art. 11-A).
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub struct ResultadoAnual2026 {
    pub imposto_completa_centavos: u64,
    pub imposto_simplificada_centavos: u64,
    pub imposto_escolhido_centavos: u64,
    pub melhor_opcao: OpcaoDeclaracao,
}

/// Divide `num` (em milésimos de centavo) por `1000` segundo a política escolhida.
#[must_use]
pub const fn dividir_mil(pol: PoliticaArredondamento, num: u128) -> u64 {
    let q = num / 1000;
    let r = num % 1000;
    let res = match pol {
        PoliticaArredondamento::Truncar => q,
        PoliticaArredondamento::HalfEven => {
            if r > 500 || (r == 500 && q % 2 == 1) {
                q + 1
            } else {
                q
            }
        }
    };
    #[expect(
        clippy::cast_possible_truncation,
        reason = "base em u64 * 275 / 1000 sempre cabe em u64"
    )]
    {
        res as u64
    }
}

/// Imposto pela tabela progressiva anual AC 2025 (4 meses tabela XI + 8 meses tabela XII;
/// parcelas por continuidade publicadas pela RFB), sob a política de arredondamento escolhida.
#[must_use]
pub const fn imposto_anual_2025_pol(pol: PoliticaArredondamento, base_centavos: u64) -> u64 {
    let b = base_centavos as u128;
    if base_centavos <= 2_846_720 {
        0
    } else if base_centavos <= 3_391_980 {
        dividir_mil(pol, (b * 75).saturating_sub(213_504 * 1000))
    } else if base_centavos <= 4_501_260 {
        dividir_mil(pol, (b * 150).saturating_sub(467_903 * 1000))
    } else if base_centavos <= 5_597_616 {
        dividir_mil(pol, (b * 225).saturating_sub(805_497 * 1000))
    } else {
        dividir_mil(pol, (b * 275).saturating_sub(1_085_378 * 1000))
    }
}

/// Imposto anual AC 2025 truncado (regra do PGD IRPF 2026).
#[must_use]
pub const fn imposto_anual_2025(base_centavos: u64) -> u64 {
    imposto_anual_2025_pol(PoliticaArredondamento::Truncar, base_centavos)
}

/// Variante com soma literal das parcelas mensais (4×XI + 8×XII), para análise de célula discutível.
#[must_use]
pub const fn imposto_anual_2025_soma_literal(
    pol: PoliticaArredondamento,
    base_centavos: u64,
) -> u64 {
    let b = base_centavos as u128;
    if base_centavos <= 2_846_720 {
        0
    } else if base_centavos <= 3_391_980 {
        dividir_mil(pol, (b * 75).saturating_sub(213_504 * 1000))
    } else if base_centavos <= 4_501_260 {
        dividir_mil(pol, (b * 150).saturating_sub(467_904 * 1000))
    } else if base_centavos <= 5_597_616 {
        dividir_mil(pol, (b * 225).saturating_sub(805_500 * 1000))
    } else {
        dividir_mil(pol, (b * 275).saturating_sub(1_085_384 * 1000))
    }
}

/// Imposto pela tabela progressiva anual AC 2026 (12 meses da tabela XII da Lei 11.482 art. 1º).
#[must_use]
pub const fn imposto_anual_2026_pol(pol: PoliticaArredondamento, base_centavos: u64) -> u64 {
    let b = base_centavos as u128;
    if base_centavos <= 2_914_560 {
        0
    } else if base_centavos <= 3_391_980 {
        dividir_mil(pol, (b * 75).saturating_sub(218_592 * 1000))
    } else if base_centavos <= 4_501_260 {
        dividir_mil(pol, (b * 150).saturating_sub(472_991 * 1000))
    } else if base_centavos <= 5_597_616 {
        dividir_mil(pol, (b * 225).saturating_sub(810_585 * 1000))
    } else {
        dividir_mil(pol, (b * 275).saturating_sub(1_090_466 * 1000))
    }
}

/// Imposto anual AC 2026 truncado.
#[must_use]
pub const fn imposto_anual_2026(base_centavos: u64) -> u64 {
    imposto_anual_2026_pol(PoliticaArredondamento::Truncar, base_centavos)
}

/// Tabela progressiva mensal vigente a partir de maio/2025 e durante 2026 (Lei 11.482 art. 1º XII).
#[must_use]
pub const fn imposto_mensal_2026(base_centavos: u64) -> u64 {
    let b = base_centavos as u128;
    if base_centavos <= 242_880 {
        0
    } else if base_centavos <= 282_665 {
        dividir_mil(
            PoliticaArredondamento::Truncar,
            (b * 75).saturating_sub(18_216 * 1000),
        )
    } else if base_centavos <= 375_105 {
        dividir_mil(
            PoliticaArredondamento::Truncar,
            (b * 150).saturating_sub(39_416 * 1000),
        )
    } else if base_centavos <= 466_468 {
        dividir_mil(
            PoliticaArredondamento::Truncar,
            (b * 225).saturating_sub(67_549 * 1000),
        )
    } else {
        dividir_mil(
            PoliticaArredondamento::Truncar,
            (b * 275).saturating_sub(90_873 * 1000),
        )
    }
}

/// Imposto exclusivo na fonte sobre RRA (Lei 7.713/1988, art. 12-A; tabela XII multiplicada por `nm`
/// com parcelas por continuidade exata conforme o PGD IRPF 2026).
///
/// Para `nm = 0`, aplica proteção de domínio com `m = 1` (espelhando `Formal.Irpf.impostoRRA2025MaiDez`).
#[must_use]
pub const fn imposto_rra_2025_mai_dez(base_centavos: u64, num_meses: u64) -> u64 {
    let m = if num_meses == 0 { 1 } else { num_meses } as u128;
    let b = base_centavos as u128;
    if b <= 242_880 * m {
        0
    } else if b <= 282_665 * m {
        dividir_mil(
            PoliticaArredondamento::Truncar,
            (b * 75).saturating_sub(18_216_000 * m),
        )
    } else if b <= 375_105 * m {
        dividir_mil(
            PoliticaArredondamento::Truncar,
            (b * 150).saturating_sub(39_415_875 * m),
        )
    } else if b <= 466_468 * m {
        dividir_mil(
            PoliticaArredondamento::Truncar,
            (b * 225).saturating_sub(67_548_750 * m),
        )
    } else {
        dividir_mil(
            PoliticaArredondamento::Truncar,
            (b * 275).saturating_sub(90_872_150 * m),
        )
    }
}

/// Desconto simplificado AC 2025 (Lei 9.250/1995 art. 10, IX): 20% limitado a R$ 16.754,34.
#[must_use]
pub const fn desconto_simplificado_2025(rend_centavos: u64) -> u64 {
    let vinte = ((rend_centavos as u128) * (SIMPLIFICADO_MILESIMOS as u128)) / 1000;
    let limite = LIMITE_SIMPLIFICADO_2025_CENTAVOS as u128;
    #[expect(
        clippy::cast_possible_truncation,
        reason = "resultado limitado por LIMITE_SIMPLIFICADO_2025_CENTAVOS (u64)"
    )]
    {
        if vinte < limite {
            vinte as u64
        } else {
            LIMITE_SIMPLIFICADO_2025_CENTAVOS
        }
    }
}

/// Desconto simplificado AC 2026 (Lei 9.250/1995 art. 10, X): 20% limitado a R$ 17.640,00.
#[must_use]
pub const fn desconto_simplificado_2026(rend_centavos: u64) -> u64 {
    let vinte = ((rend_centavos as u128) * (SIMPLIFICADO_MILESIMOS as u128)) / 1000;
    let limite = LIMITE_SIMPLIFICADO_2026_CENTAVOS as u128;
    #[expect(
        clippy::cast_possible_truncation,
        reason = "resultado limitado por LIMITE_SIMPLIFICADO_2026_CENTAVOS (u64)"
    )]
    {
        if vinte < limite {
            vinte as u64
        } else {
            LIMITE_SIMPLIFICADO_2026_CENTAVOS
        }
    }
}

/// Dedução de previdência complementar (PGBL/FAPI): teto de 12% dos rendimentos tributáveis.
#[must_use]
pub const fn deducao_pgbl(contrib_centavos: u64, rend_centavos: u64) -> u64 {
    let teto = ((rend_centavos as u128) * (PGBL_MILESIMOS as u128)) / 1000;
    let c = contrib_centavos as u128;
    #[expect(
        clippy::cast_possible_truncation,
        reason = "min(c, teto) <= contrib_centavos (u64)"
    )]
    {
        if c < teto {
            contrib_centavos
        } else {
            teto as u64
        }
    }
}

/// Dedução de PGBL com a condição legal do art. 11, caput e § 5º, da Lei 9.532/1997.
#[must_use]
pub const fn deducao_pgbl_condicionada(
    contrib_centavos: u64,
    rend_centavos: u64,
    prev_oficial_centavos: u64,
    situacao: SituacaoPrevidenciaria,
) -> u64 {
    match situacao {
        SituacaoPrevidenciaria::AposentadoOuPensionista => {
            deducao_pgbl(contrib_centavos, rend_centavos)
        }
        SituacaoPrevidenciaria::ContribuinteAtivo => {
            if prev_oficial_centavos > 0 {
                deducao_pgbl(contrib_centavos, rend_centavos)
            } else {
                0
            }
        }
    }
}

/// Dedução de instrução por beneficiário (teto individual de R$ 3.561,50).
#[must_use]
pub fn deducao_instrucao(gastos_por_pessoa: &[u64]) -> u64 {
    gastos_por_pessoa
        .iter()
        .map(|&g| g.min(LIMITE_INSTRUCAO_CENTAVOS))
        .fold(0u64, u64::saturating_add)
}

/// Redução mensal 2026 (Lei 9.250/1995 art. 3º-A, incluído pela Lei 15.270/2025).
/// Fração de centavo da redução truncada (floor), limitada ao imposto (§ 1º) e zero acima de R$ 7.350,00 (§ 2º).
#[must_use]
pub const fn reducao_mensal_2026(rend_centavos: u64, imposto_centavos: u64) -> u64 {
    if rend_centavos <= 500_000 {
        if 31_289 < imposto_centavos {
            31_289
        } else {
            imposto_centavos
        }
    } else if rend_centavos <= 735_000 {
        let num = (97_862u128 * 1_000_000).saturating_sub((rend_centavos as u128) * 133_145);
        #[expect(
            clippy::cast_possible_truncation,
            reason = "num / 1_000_000 <= 97_862 cabe em u64"
        )]
        let red = (num / 1_000_000) as u64;
        if red < imposto_centavos {
            red
        } else {
            imposto_centavos
        }
    } else {
        0
    }
}

/// Cálculo completo do IRRF mensal 2026 (escolhe o maior entre deduções legais e desconto simplificado mensal).
#[must_use]
pub const fn irrf_mensal_2026(
    salario_centavos: u64,
    deducoes_legais_centavos: u64,
) -> ResultadoMensal2026 {
    let ded = if deducoes_legais_centavos > DESCONTO_SIMPLIFICADO_MENSAL_2026_CENTAVOS {
        deducoes_legais_centavos
    } else {
        DESCONTO_SIMPLIFICADO_MENSAL_2026_CENTAVOS
    };
    let base = salario_centavos.saturating_sub(ded);
    let imp = imposto_mensal_2026(base);
    let red = reducao_mensal_2026(salario_centavos, imp);
    ResultadoMensal2026 {
        base_calculo_centavos: base,
        imposto_tabela_centavos: imp,
        reducao_centavos: red,
        irrf_centavos: imp.saturating_sub(red),
    }
}

/// Redução anual 2026 / exercício 2027 (Lei 9.250/1995 art. 11-A, incluído pela Lei 15.270/2025).
#[must_use]
pub const fn reducao_anual_2026(rend_centavos: u64, imposto_centavos: u64) -> u64 {
    if rend_centavos <= 6_000_000 {
        if 269_415 < imposto_centavos {
            269_415
        } else {
            imposto_centavos
        }
    } else if rend_centavos <= 8_820_000 {
        let num = (842_973u128 * 1_000_000).saturating_sub((rend_centavos as u128) * 95_575);
        #[expect(
            clippy::cast_possible_truncation,
            reason = "num / 1_000_000 <= 842_973 cabe em u64"
        )]
        let red = (num / 1_000_000) as u64;
        if red < imposto_centavos {
            red
        } else {
            imposto_centavos
        }
    } else {
        0
    }
}

/// Cálculo comparativo anual AC 2026 (completa, simplificada e opção escolhida).
#[must_use]
pub const fn calcular_anual_2026(rend_centavos: u64, deducoes_centavos: u64) -> ResultadoAnual2026 {
    let imp_completa_bruto = imposto_anual_2026(rend_centavos.saturating_sub(deducoes_centavos));
    let imp_completa =
        imp_completa_bruto.saturating_sub(reducao_anual_2026(rend_centavos, imp_completa_bruto));

    let desc_simplificado = desconto_simplificado_2026(rend_centavos);
    let imp_simplificada_bruto =
        imposto_anual_2026(rend_centavos.saturating_sub(desc_simplificado));
    let imp_simplificada = imp_simplificada_bruto
        .saturating_sub(reducao_anual_2026(rend_centavos, imp_simplificada_bruto));

    let (melhor_opcao, imposto_escolhido_centavos) = if imp_simplificada <= imp_completa {
        (OpcaoDeclaracao::Simplificada, imp_simplificada)
    } else {
        (OpcaoDeclaracao::Completa, imp_completa)
    };
    ResultadoAnual2026 {
        imposto_completa_centavos: imp_completa,
        imposto_simplificada_centavos: imp_simplificada,
        imposto_escolhido_centavos,
        melhor_opcao,
    }
}
