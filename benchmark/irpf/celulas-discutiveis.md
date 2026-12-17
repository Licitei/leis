# Células discutíveis do gabarito oficial IRPF (separadas do placar)

Este documento registra divergências e ambiguidades **reais e mensuráveis** entre a literalidade do texto legal em [`federal/`](../../federal/), materiais de orientação da Receita Federal e o cálculo executado pelo motor oficial PGD IRPF 2026 (`IRPF2026-1.5`).

Elas são mantidas **separadas do placar** em [`resumo-diferencial.json`](resumo-diferencial.json): no placar de [`executar.py`](executar.py), o gabarito segue exatamente a saída do PGD oficial; aqui ficam documentados os pontos em que a lei é omissa, ambígua ou aritmeticamente tensa.

---

## 1. Política de arredondamento: truncamento (PGD IRPF) vs. `HALF_EVEN` (ABNT NBR 5891)

- **Dispositivo legal:** [Lei nº 11.482/2007, art. 1º](../../federal/br-federal-lei-2007-05-31-11482.md) (tabelas progressivas) e [Lei nº 9.250/1995, art. 8º e art. 12](../../federal/br-federal-lei-1995-12-26-9250.md). **A lei do IRPF não fixa a regra de arredondamento** para frações de centavo no cálculo `base × alíquota − parcela`.
- **O que o PGD IRPF 2026 faz:** **trunca** o imposto para 2 casas decimais (divisão inteira natural, `PoliticaArredondamento.Truncar`).
- **O que a alternativa padrão (`HALF_EVEN`, ABNT NBR 5891 — usada pela Calculadora RTC de IBS/CBS) produz:**
  - Nos **42 casos originais da POC** (`c01`..`c42`): **31 de 42 casos** mudam em 1 centavo.
  - Nos **104 casos do benchmark** ([`resumo-diferencial.json`](resumo-diferencial.json)): **77 de 104 casos** mudam em 1 centavo (`strict` cai de `104/104` para `27/104`; `lenient` dentro de R$ 5,00 permanece `104/104`).
- **Propriedade provada em Lean (`kernel-lean`):** [`Formal.Irpf.dividirMil_truncar_le_halfEven_e_diff_le_1`](../../scripts/formal/lean/Formal/Irpf.lean) e `impostoAnual2025_truncar_vs_halfEven` provam que `truncar ≤ halfEven ≤ truncar + 1` para toda base em `Nat`.

## 2. Parcelas a deduzir da tabela anual AC 2025: continuidade arredondada vs. soma literal das mensais

- **Dispositivo legal:** [Lei nº 11.482/2007, art. 1º, incisos XI, XII e parágrafo único](../../federal/br-federal-lei-2007-05-31-11482.md) (linhas 312–348):
  > *"O imposto de renda anual devido incidente sobre os rendimentos de que trata o caput deste artigo será calculado de acordo com tabela progressiva anual **correspondente à soma das tabelas progressivas mensais** vigentes nos meses de cada ano-calendário."*
- **Divergência observada:**
  - Os **limites de faixa** da tabela anual AC 2025 publicada pela Receita Federal são literalmente `4 × tabela XI + 8 × tabela XII` (`28.467,20`, `33.919,80`, `45.012,60`, `55.976,16`).
  - Já as **parcelas a deduzir** publicadas e implementadas no PGD (`4.679,03`, `8.054,97`, `10.853,78`) **não** são a soma literal das parcelas mensais (`4×381,44 + 8×394,16 = 4.679,04`; `4×662,77 + 8×675,49 = 8.055,00`; `4×896,00 + 8×908,73 = 10.853,84`), diferindo em **R$ 0,01**, **R$ 0,03** e **R$ 0,06** respectivamente. Elas são obtidas impondo continuidade nas viradas de faixa e arredondando ao centavo.
- **Impacto medido nos casos:** **37 de 42** casos da POC e **94 de 104** casos do benchmark mudam entre 1 e 6 centavos se aplicada a soma literal das parcelas mensais.
- **Propriedade provada em Lean (`kernel-lean`):** `limites_sao_soma_das_mensais`, `parcelas_nao_sao_soma_literal` e `parcelas_por_continuidade` em [`Formal/Irpf.lean`](../../scripts/formal/lean/Formal/Irpf.lean).

## 3. Parcelas do RRA (art. 12-A da Lei 7.713/1988): continuidade exata vs. `NM × parcela mensal`

- **Dispositivo legal:** [Lei nº 7.713/1988, art. 12-A, caput e § 1º](../../federal/br-federal-lei-1988-12-22-7713.md) (linha 187), regulamentado pela IN RFB nº 1.500/2014 (art. 38): manda multiplicar os valores da tabela progressiva mensal pelo número de meses (`NM`).
- **O que o PGD IRPF 2026 faz (medido nos 7 casos de RRA exclusiva):** multiplica os **limites** da tabela XII por `NM`, mas usa parcelas por **continuidade exata** em milésimos de centavo (`18.216,000 × NM`, `39.415,875 × NM`, `67.548,750 × NM`, `90.872,150 × NM` centavos) em vez de multiplicar literalmente as parcelas mensais arredondadas (`394,16 × NM`, `675,49 × NM`, `908,73 × NM`).
- **Impacto observado:** em `c58-rra-exclusiva-24m` (R$ 100.000,00 em 24 meses), o PGD apura **R$ 6.288,30** em vez de **R$ 6.288,24** (+R$ 0,06); em `c60-rra-exclusiva-prev-pensao` (base R$ 150.000,00 em 36 meses), apura **R$ 9.432,45** em vez de **R$ 9.432,36** (+R$ 0,09). Em contrapartida, o uso das parcelas por continuidade exata elimina a descontinuidade de faixa e torna o RRA globalmente monótono na base (`Formal.Irpf.rra_mono_base`).

## 4. Tabela mensal da Lei 11.482/2007 (art. 1º, XII): queda de 1 centavo na virada de R$ 4.664,68

- **Dispositivo legal:** [Lei nº 11.482/2007, art. 1º, inciso XII](../../federal/br-federal-lei-2007-05-31-11482.md) (linhas 336–346, redação da [Lei nº 15.191/2025](../../federal/br-federal-lei-2025-08-11-15191.md)).
- **Anomalia aritmética:** a parcela a deduzir da 5ª faixa fixada em lei (`R$ 908,73`, contra o valor contínuo `R$ 908,724`) somada ao truncamento faz o imposto mensal **cair 1 centavo** ao passar de R$ 4.664,68 (imposto **R$ 374,06**) para R$ 4.664,69 (imposto **R$ 374,05**).
- **Propriedade provada em Lean (`kernel-lean`):** `impostoMensal2026_queda_1_centavo_virada_466468` e `impostoMensal2026_quase_mono` em [`Formal/Irpf.lean`](../../scripts/formal/lean/Formal/Irpf.lean).

## 5. Exemplo 1 oficial da Receita Federal para a Lei 15.270/2025 (`3.036,00 − 607,20`)

- **Dispositivo legal:** [Lei nº 9.250/1995, art. 4º, § 2º](../../federal/br-federal-lei-1995-12-26-9250.md) (linha 138: desconto simplificado mensal de 25% da 1ª faixa = `0,25 × 2.428,80 = R$ 607,20`) e [art. 3º-A](../../federal/br-federal-lei-1995-12-26-9250.md) (incluído pela [Lei nº 15.270/2025](../../federal/br-federal-lei-2025-11-26-15270.md)).
- **Erro no material ilustrativo:** o Exemplo 1 divulgado pela Receita Federal para a Lei 15.270/2025 apresenta `3.036,00 − 607,20 = 2.428,00`, quando a diferença aritmética exata é **R$ 2.428,80** (limite exato da faixa isenta da tabela XII).
- **Propriedade provada em Lean (`kernel-lean`):** `desconto_simplificado_mensal_25pct` e `exemplo1_receita_15270_divergencia` em [`Formal/Irpf.lean`](../../scripts/formal/lean/Formal/Irpf.lean).

## 6. Salto regressivo na virada dos R$ 60.000,00 na completa AC 2026 (art. 11-A da Lei 9.250)

- **Dispositivo legal:** [Lei nº 9.250/1995, art. 11-A](../../federal/br-federal-lei-1995-12-26-9250.md) (linhas 294–305, incluído pela [Lei nº 15.270/2025](../../federal/br-federal-lei-2025-11-26-15270.md)).
- **Anomalia na fórmula da 2ª faixa:** para rendimentos até R$ 60.000,00, o teto da redução é **R$ 2.694,15**; porém, em R$ 60.000,01, a fórmula linear `8.429,73 − 0,095575 × rendimento` produz **R$ 2.695,22** (truncado) / **R$ 2.695,23** (arredondado), valor **maior** que o teto da 1ª faixa.
  - Na declaração **completa isolada com dedução zero**, o imposto cai de R$ 2.901,19 (em R$ 60.000,00) para R$ 2.900,12 (em R$ 60.000,01).
  - Contudo, sob a **opção escolhida** (`min(completa, simplificada)`), o imposto é **globalmente monótono** em todo `Nat`, porque até R$ 60.000,00 a simplificada zera o imposto (`0`).
- **Propriedades provadas em Lean (`kernel-lean`):** `zero_ate_60mil_anual`, `completa_60mil_sem_deducao`, `salto_na_virada_dos_60mil` e `finalAnual2026Escolhido_mono` em [`Formal/Irpf.lean`](../../scripts/formal/lean/Formal/Irpf.lean).
