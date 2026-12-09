import Init.Omega
import Lean.Elab.Tactic.Decide
import Formal.Auditoria
import Formal.Nucleo

/-!
Reforma tributária: Emenda Constitucional nº 132, de 20 de dezembro de 2023, e
Lei Complementar nº 214, de 16 de janeiro de 2025.

Textos no acervo: `federal/br-federal-emenda-constitucional-2023-12-20-132.md` e
`federal/br-federal-lei-complementar-2025-01-16-214.md`.

Alíquotas em milionésimos da base: 1% = 10_000. Assim, 0,1% = 1_000, 0,05% = 500
e 0,9% = 9_000. Um décimo de ponto percentual também vale 1_000, porque um ponto
percentual é 1% da base.
-/

namespace Formal.ReformaTributaria

open Formal.Nucleo

/-- Milionésimo da base de cálculo. -/
abbrev Milionesimo := Nat

/-! ## Alíquotas de teste -/

/-- EC nº 132/2023, ADCT, art. 125, caput: em 2026, IBS à alíquota estadual de 0,1%. -/
def ec132Art125IbsEstadual : Milionesimo := 1000

/-- LC nº 214/2025, art. 343, caput: em 2026, IBS à alíquota estadual de 0,1%. -/
def lc214Art343IbsEstadual : Milionesimo := 1000

/-- EC nº 132/2023, ADCT, art. 125, caput: em 2026, CBS à alíquota de 0,9%. -/
def ec132Art125Cbs : Milionesimo := 9000

/-- LC nº 214/2025, art. 346: em 2026, CBS à alíquota de 0,9%. -/
def lc214Art346Cbs : Milionesimo := 9000

/-- EC nº 132/2023, ADCT, art. 127, caput, e LC nº 214/2025, art. 344, caput:
    em 2027 e 2028, IBS à alíquota estadual de 0,05%. -/
def ibsEstadual2027e2028 : Milionesimo := 500

/-- EC nº 132/2023, ADCT, art. 127, caput, e LC nº 214/2025, art. 344, caput:
    em 2027 e 2028, IBS à alíquota municipal de 0,05%. -/
def ibsMunicipal2027e2028 : Milionesimo := 500

/-- EC nº 132/2023, ADCT, art. 127, parágrafo único, e LC nº 214/2025, art. 347, caput:
    em 2027 e 2028, a alíquota da CBS é reduzida em 0,1 ponto percentual.
    O valor de referência, do qual se desconta esse ponto, não é número fixo no texto. -/
def descontoCbs2027e2028 : Milionesimo := 1000

/-- Alíquota estadual de teste fixada no texto. Fora de 2026–2028 o IBS usa alíquota
    de referência, que o ADCT, art. 130, e a LC nº 214/2025, art. 349, remetem a
    resolução do Senado, sem número nesta formalização. -/
def ibsEstadualFixado (ano : Nat) : Option Milionesimo :=
  if ano == 2026 then some ec132Art125IbsEstadual
  else if ano == 2027 || ano == 2028 then some ibsEstadual2027e2028
  else none

/-- Alíquota municipal de teste. O art. 125 do ADCT e o art. 343 da LC nº 214/2025
    fixam, em 2026, só a alíquota estadual. -/
def ibsMunicipalFixado (ano : Nat) : Option Milionesimo :=
  if ano == 2027 || ano == 2028 then some ibsMunicipal2027e2028 else none

theorem fontes_concordam_aliquotas_de_teste :
    ec132Art125IbsEstadual = lc214Art343IbsEstadual ∧
    ec132Art125Cbs = lc214Art346Cbs := by
  decide +kernel

theorem ibs_2027_reparte_o_teste_estadual_de_2026 :
    ibsEstadual2027e2028 + ibsMunicipal2027e2028 = ec132Art125IbsEstadual ∧
    descontoCbs2027e2028 = ec132Art125IbsEstadual ∧
    ibsMunicipalFixado 2026 = none ∧
    ibsEstadualFixado 2029 = none ∧
    ibsEstadualFixado 2033 = none := by
  decide +kernel

/-! ## Calendário 2026–2033 -/

/-- Fase da transição dos arts. 125 a 129 do ADCT. -/
inductive Fase where
  | teste2026
  | teste2027
  | reducaoIcmsIss
  | pleno
  deriving DecidableEq

/-- EC nº 132/2023, ADCT, arts. 125 a 129, com as alíquotas de teste repetidas na
    LC nº 214/2025, arts. 343, 344 e 346. -/
def fase (ano : Nat) : Option Fase :=
  if ano == 2026 then some .teste2026
  else if ano == 2027 || ano == 2028 then some .teste2027
  else if 2029 ≤ ano ∧ ano ≤ 2032 then some .reducaoIcmsIss
  else if ano == 2033 then some .pleno
  else none

/-- Ordem dos arts. 125 a 129 do ADCT, para checar que o calendário não volta atrás. -/
def ordemFase : Fase → Nat
  | .teste2026 => 0
  | .teste2027 => 1
  | .reducaoIcmsIss => 2
  | .pleno => 3

/-- Anos cobertos pelos arts. 125 a 129 do ADCT. -/
def anosTransicao : List Nat := [2026, 2027, 2028, 2029, 2030, 2031, 2032, 2033]

/-- Passo entre dois anos dos arts. 125 a 129 do ADCT. -/
def passoNaoRegride (antes depois : Nat) : Bool :=
  match fase antes, fase depois with
  | some a, some b => decide (ordemFase a ≤ ordemFase b)
  | _, _ => false

theorem calendario_completo_2026_a_2033 :
    anosTransicao.all (fun ano => (fase ano).isSome) = true ∧
    fase 2025 = none ∧ fase 2034 = none := by
  decide +kernel

theorem fase_nao_regride :
    [(2026, 2027), (2027, 2028), (2028, 2029), (2029, 2030), (2030, 2031), (2031, 2032), (2032, 2033)].all
      (fun p => passoNaoRegride p.1 p.2) = true := by
  decide +kernel

/-- EC nº 132/2023, ADCT, art. 126, II: a partir de 2027 extinguem-se as contribuições
    do art. 195, I, "b", e IV, e a contribuição para o PIS do art. 239, desde que
    instituída a CBS. A LC nº 214/2025, art. 1º, II, institui a CBS. -/
def pisCofinsExtintas (ano : Nat) (cbsInstituida : Bool) : Bool :=
  cbsInstituida && decide (2027 ≤ ano)

/-- LC nº 214/2025, art. 1º, II. -/
def cbsInstituidaPelaLc214 : Bool := true

theorem pis_cofins_extintas_a_partir_de_2027 :
    pisCofinsExtintas 2026 cbsInstituidaPelaLc214 = false ∧
    pisCofinsExtintas 2027 cbsInstituidaPelaLc214 = true ∧
    pisCofinsExtintas 2033 cbsInstituidaPelaLc214 = true ∧
    pisCofinsExtintas 2027 false = false := by
  decide +kernel

/-- EC nº 132/2023, ADCT, art. 126, I, "b", e LC nº 214/2025, art. 409:
    o Imposto Seletivo, do art. 153, VIII, da Constituição, é cobrado a partir de 2027.
    As alíquotas numéricas ficam para lei ordinária (LC nº 214/2025, arts. 419, 421 e 422). -/
def impostoSeletivoCobrado (ano : Nat) : Bool :=
  decide (2027 ≤ ano)

/-- LC nº 214/2025, art. 410: incidência única, vedado o crédito. -/
def impostoSeletivoIncidenciaUnica : Bool := true

/-- LC nº 214/2025, art. 410: vedado o aproveitamento de crédito. -/
def impostoSeletivoCreditoVedado : Bool := true

theorem imposto_seletivo_a_partir_de_2027_sem_credito :
    impostoSeletivoCobrado 2026 = false ∧
    impostoSeletivoCobrado 2027 = true ∧
    impostoSeletivoIncidenciaUnica = true ∧
    impostoSeletivoCreditoVedado = true := by
  decide +kernel

/-! ## ICMS e ISS: proporção, redução e multiplicador -/

/-- EC nº 132/2023, ADCT, art. 128, I a IV: proporção das alíquotas de ICMS e de ISS
    que permanece (9/10, 8/10, 7/10 e 6/10). -/
def proporcaoAdct128 (ano : Nat) : Option (Nat × Nat) :=
  match ano with
  | 2029 => some (9, 10)
  | 2030 => some (8, 10)
  | 2031 => some (7, 10)
  | 2032 => some (6, 10)
  | _ => none

/-- LC nº 214/2025, art. 501 (LC nº 87/1996, art. 31-A) e art. 508 (LC nº 116/2003, art. 8º-B):
    redução das alíquotas, escrita como fração (10/100, 20/100, 30/100 e 40/100). -/
def reducaoLc214 (ano : Nat) : Option (Nat × Nat) :=
  match ano with
  | 2029 => some (10, 100)
  | 2030 => some (20, 100)
  | 2031 => some (30, 100)
  | 2032 => some (40, 100)
  | _ => none

/-- ADCT, art. 128, e LC nº 214/2025, arts. 501 e 508: a proporção que permanece
    e a redução somam 1 (`p/q + r/s = 1`). -/
def fechaProporcao (ano : Nat) : Bool :=
  match proporcaoAdct128 ano, reducaoLc214 ano with
  | some p, some r => p.1 * r.2 + r.1 * p.2 == p.2 * r.2
  | _, _ => false

/-- EC nº 132/2023, ADCT, art. 130, § 3º, V: multiplicador da Receita-Base dos entes
    subnacionais (10, 5, 10/3, 10/4 e, em 2033, 1). -/
def multiplicadorArt130 (ano : Nat) : Option (Nat × Nat) :=
  match ano with
  | 2029 => some (10, 1)
  | 2030 => some (5, 1)
  | 2031 => some (10, 3)
  | 2032 => some (10, 4)
  | 2033 => some (1, 1)
  | _ => none

/-- ADCT, art. 130, § 3º, V, diante do art. 128: o multiplicador reconstitui a fatia
    retirada da proporção (`(m/n) * (1 - p/q) = 1`). -/
def compensaReducao (ano : Nat) : Bool :=
  match proporcaoAdct128 ano, multiplicadorArt130 ano with
  | some p, some m => m.1 * (p.2 - p.1) == m.2 * p.2
  | _, _ => false

/-- ADCT, art. 128, I a IV: a proporção do ano seguinte não supera a do ano anterior. -/
def proporcaoNaoCresce (antes depois : Nat) : Bool :=
  match proporcaoAdct128 antes, proporcaoAdct128 depois with
  | some a, some b => decide (a.1 * b.2 ≥ b.1 * a.2)
  | _, _ => false

/-- EC nº 132/2023, ADCT, art. 129: ICMS e ISS extintos a partir de 2033. -/
def icmsIssExtinto (ano : Nat) : Bool :=
  decide (2033 ≤ ano)

theorem ec128_fecha_com_a_reducao_da_lc214 :
    ([2029, 2030, 2031, 2032] : List Nat).all fechaProporcao = true := by
  decide +kernel

theorem proporcoes_do_art128_nao_crescem :
    [(2029, 2030), (2030, 2031), (2031, 2032)].all
      (fun p => proporcaoNaoCresce p.1 p.2) = true := by
  decide +kernel

theorem multiplicador_do_art130_compensa_a_reducao :
    ([2029, 2030, 2031, 2032] : List Nat).all compensaReducao = true := by
  decide +kernel

/-- EC nº 132/2023, art. 12, caput: o fundo compensa benefícios entre 1º de janeiro de 2029
    e 31 de dezembro de 2032, os mesmos anos do art. 128 do ADCT. -/
def anoDoFundoArt12 (ano : Nat) : Bool :=
  decide (2029 ≤ ano ∧ ano ≤ 2032)

theorem pleno_em_2033 :
    fase 2033 = some .pleno ∧
    icmsIssExtinto 2033 = true ∧
    icmsIssExtinto 2032 = false ∧
    multiplicadorArt130 2033 = some (1, 1) ∧
    proporcaoAdct128 2033 = none ∧
    anoDoFundoArt12 2033 = false ∧
    ([2029, 2030, 2031, 2032] : List Nat).all anoDoFundoArt12 = true := by
  decide +kernel

/-! ## Regimes de alíquota reduzida -/

/-- Regime de alíquota em relação à de referência.
    `reducao30`: EC nº 132/2023, art. 9º, § 12, e LC nº 214/2025, art. 127.
    `reducao60`: EC nº 132/2023, art. 9º, § 1º, e LC nº 214/2025, art. 128, caput.
    `zero`: alíquota reduzida a zero, que o art. 8º, parágrafo único, e o art. 9º, § 3º, II,
    da EC escrevem também como redução de 100%; LC nº 214/2025, art. 125, caput. -/
inductive RegimeAliquota where
  | reducao30
  | reducao60
  | zero
  deriving DecidableEq

/-- Percentual de redução escrito no texto. -/
def percentualDeReducao : RegimeAliquota → Nat
  | .reducao30 => 30
  | .reducao60 => 60
  | .zero => 100

/-- Fração da alíquota de referência que permanece, sobre 100.
    LC nº 214/2025, art. 126, § 4º: a redução incide sobre a alíquota-padrão. -/
def fracaoResidual (r : RegimeAliquota) : Nat × Nat :=
  (100 - percentualDeReducao r, 100)

/-- EC nº 132/2023, art. 9º, § 2º: nas hipóteses do § 1º o percentual é o de 60%,
    não outro. O § 3º, II, é regra própria de redução de 100% para um subconjunto. -/
def percentualDoPar1 (percentual : Nat) : Bool :=
  percentual == 60

/-- EC nº 132/2023, art. 9º, § 9º: o Imposto Seletivo não incide sobre os bens e serviços
    cuja alíquota é reduzida nos termos do § 1º. -/
def impostoSeletivoExcluidoPeloPar9 (r : RegimeAliquota) : Bool :=
  r == .reducao60

/-- LC nº 214/2025, art. 126, § 4º, e art. 348, III, "a": aplica a fração residual
    sobre a alíquota de referência ou de teste. -/
def aplicarReducao (referencia : Milionesimo) (r : RegimeAliquota) : Milionesimo :=
  referencia * (fracaoResidual r).1 / (fracaoResidual r).2

theorem fracao_residual_no_intervalo (r : RegimeAliquota) :
    (fracaoResidual r).2 = 100 ∧ (fracaoResidual r).1 ≤ 100 := by
  cases r <;> decide

private theorem mul_div_cem_le (referencia k : Nat) (hk : k ≤ 100) :
    referencia * k / 100 ≤ referencia := by
  have hmul : referencia * k ≤ referencia * 100 := Nat.mul_le_mul_left _ hk
  have hdiv : referencia * k / 100 ≤ referencia * 100 / 100 := Nat.div_le_div_right hmul
  simpa [Nat.mul_div_left referencia (by decide : 0 < 100)] using hdiv

theorem reducao_aplicada_nao_excede_a_referencia (referencia : Nat) (r : RegimeAliquota) :
    aplicarReducao referencia r ≤ referencia := by
  have hintervalo := fracao_residual_no_intervalo r
  unfold aplicarReducao
  rw [hintervalo.1]
  exact mul_div_cem_le referencia (fracaoResidual r).1 hintervalo.2

theorem percentual_do_par1_e_sessenta :
    percentualDoPar1 (percentualDeReducao .reducao60) = true ∧
    percentualDoPar1 (percentualDeReducao .reducao30) = false ∧
    fracaoResidual .zero = (0, 100) ∧
    impostoSeletivoExcluidoPeloPar9 .reducao60 = true ∧
    impostoSeletivoExcluidoPeloPar9 .reducao30 = false ∧
    impostoSeletivoExcluidoPeloPar9 .zero = false := by
  decide +kernel

/-- LC nº 214/2025, art. 348, III, "a": em 2026 a alíquota de teste recebe a redução
    do regime diferenciado. Os produtos abaixo são exatos. -/
theorem teste_2026_com_regime_diferenciado :
    aplicarReducao ec132Art125IbsEstadual .reducao30 = 700 ∧
    aplicarReducao ec132Art125Cbs .reducao60 = 3600 ∧
    aplicarReducao ec132Art125Cbs .zero = 0 := by
  decide +kernel

/-! ## Prazos do art. 349 e defeitos do texto -/

/-- LC nº 214/2025, art. 349, § 5º, II, § 1º, I e II, e § 2º: no ano anterior ao da
    vigência, a proposta chega ao Tribunal de Contas da União até 31 de julho, o
    Tribunal envia o cálculo ao Senado até 15 de setembro, o Senado fixa as alíquotas
    até 31 de outubro, e 22 de dezembro é o marco do § 2º. -/
def prazosArt349Ordenados (ano : Int) : Bool :=
  decide (diasNucleo ano 7 31 < diasNucleo ano 9 15) &&
  decide (diasNucleo ano 9 15 < diasNucleo ano 10 31) &&
  decide (diasNucleo ano 10 31 < diasNucleo ano 12 22)

theorem prazos_do_art349_ordenados :
    ([2026, 2027, 2028, 2029, 2030, 2031, 2032, 2033, 2034] : List Int).all
      prazosArt349Ordenados = true := by
  decide +kernel

/-- LC nº 214/2025, art. 350, § 3º, I, escreve o prazo "31 de junho de 2026".
    Junho tem 30 dias. A LC nº 227/2026, art. 181, V, "l", revoga esse inciso;
    o texto da LC nº 214 no acervo conserva a data. -/
def fontePrazoImpossivel : Fonte := {
  norma := "federal/br-federal-lei-complementar-2025-01-16-214.md"
  dispositivo := "art. 350, § 3º, I"
  linhaInicio := 5599
  linhaFim := 5599
}

theorem trinta_e_um_de_junho_2026_nao_existe :
    fontePrazoImpossivel.dispositivo = "art. 350, § 3º, I" ∧
    diasNoMes 2026 6 = 30 ∧ diasNoMes 2026 6 < 31 := by
  decide +kernel

/-- LC nº 214/2025, art. 57, § 3º, IV, alíneas "a" a "g". O § 2º não tem incisos.
    O art. 238, parágrafo único, cita a alínea "f" do inciso IV do § 2º. -/
def art57Par3Inc4 (alinea : Char) : Bool :=
  alinea == 'a' || alinea == 'b' || alinea == 'c' || alinea == 'd' ||
  alinea == 'e' || alinea == 'f' || alinea == 'g'

/-- LC nº 214/2025, art. 57, § 2º: o parágrafo não enumera incisos. -/
def art57Par2TemInciso (_inciso : Nat) : Bool :=
  false

/-- LC nº 214/2025, art. 238, parágrafo único, que remete ao art. 57, § 2º, IV, "f". -/
def fonteRemissaoArt238 : Fonte := {
  norma := "federal/br-federal-lei-complementar-2025-01-16-214.md"
  dispositivo := "art. 238, parágrafo único"
  linhaInicio := 4137
  linhaFim := 4137
}

theorem remissao_art238_deslocada :
    fonteRemissaoArt238.dispositivo = "art. 238, parágrafo único" ∧
    art57Par2TemInciso 4 = false ∧
    art57Par3Inc4 'f' = true := by
  decide +kernel

/-- Data de promulgação no cabeçalho da EC nº 132/2023. -/
def dataPromulgacaoEc132 : Nat × Nat × Nat := (2023, 12, 20)

/-- Citações da EC nº 132 na LC nº 214/2025. Os arts. 392, § 12, e 395, § 10, dizem
    23 de dezembro de 2023; os arts. 125, 393, § 2º, 404 e 405 dizem 20 de dezembro. -/
inductive CitacaoEc132 where
  | art125
  | art393Par2
  | art404
  | art405
  | art392Par12
  | art395Par10
  deriving DecidableEq

/-- Data escrita em cada citação da EC nº 132 na LC nº 214/2025. -/
def dataCitada : CitacaoEc132 → Nat × Nat × Nat
  | .art125 | .art393Par2 | .art404 | .art405 => (2023, 12, 20)
  | .art392Par12 | .art395Par10 => (2023, 12, 23)

/-- LC nº 214/2025, art. 392, § 12: cita a EC nº 132 em 23 de dezembro de 2023. -/
def fonteCitacaoDivergente : Fonte := {
  norma := "federal/br-federal-lei-complementar-2025-01-16-214.md"
  dispositivo := "art. 392, § 12"
  linhaInicio := 6357
  linhaFim := 6357
}

theorem citacao_da_ec132_com_data_divergente :
    fonteCitacaoDivergente.dispositivo = "art. 392, § 12" ∧
    dataCitada .art392Par12 ≠ dataPromulgacaoEc132 ∧
    dataCitada .art395Par10 ≠ dataPromulgacaoEc132 ∧
    dataCitada .art125 = dataPromulgacaoEc132 ∧
    dataCitada .art393Par2 = dataPromulgacaoEc132 ∧
    dataCitada .art404 = dataPromulgacaoEc132 ∧
    dataCitada .art405 = dataPromulgacaoEc132 := by
  decide +kernel

#auditar_axiomas

end Formal.ReformaTributaria
