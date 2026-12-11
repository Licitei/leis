import Aeneas
import NucleoLegal
import Formal.Nucleo
import Formal.Lindb

/-!
# Refinamento: o Rust de `nucleo-legal` calcula o que os modelos Lean dizem

`NucleoLegal.lean` é gerado pelo Aeneas a partir de `../nucleo-legal/src/lib.rs`
(`gerar.py`). Cada função vira uma função Lean no monad `Result`, em que
overflow, divisão por zero e cast fora de faixa são `fail`.

Os teoremas abaixo dizem, para todas as entradas que satisfazem as hipóteses,
que a função Rust termina sem pânico (`ok`) e devolve exatamente o valor da
definição escrita à mão em `../lean/Formal` (`Formal.Nucleo`, `Formal.Lindb`).
Os teoremas jurídicos já provados sobre essas definições passam assim a valer
para o código que a varredura executa.

O que fica fora: a fidelidade das definições Lean ao texto da lei (revisão
humana e `verificar_ponte_lean.py`), a correção do Charon, do Aeneas, do
`rustc` e do LLVM, e as funções de `src/nucleo.rs` que não estão em
`nucleo-legal` (`civil`, `iso`, romanos, reais, intervalos).
-/

open Aeneas Aeneas.Std Result

namespace Formal.Refinamento

open nucleo_legal

/-! ## Aritmética inteira auxiliar (sem Rust) -/

/-- Divisão euclidiana a partir da truncada, com divisor positivo. -/
theorem ediv_de_tdiv (a b : Int) (hb : 0 < b) :
    a / b = if a.tmod b < 0 then a.tdiv b - 1 else a.tdiv b := by
  have hdef := Int.tmod_def a b
  have hlo := Int.lt_tmod_of_pos a hb
  have hhi := Int.tmod_lt_of_pos a hb
  split
  · exact ((Int.ediv_emod_unique (a := a) (r := a.tmod b + b) (q := a.tdiv b - 1) hb).2
      ⟨by rw [Int.mul_sub]; omega, by omega, by omega⟩).1
  · exact ((Int.ediv_emod_unique (a := a) (r := a.tmod b) (q := a.tdiv b) hb).2
      ⟨by omega, by omega, by omega⟩).1

/-- Resto euclidiano a partir do truncado, com divisor positivo. -/
theorem emod_de_tmod (a b : Int) (hb : 0 < b) :
    a % b = if a.tmod b < 0 then a.tmod b + b else a.tmod b := by
  have hdef := Int.tmod_def a b
  have hlo := Int.lt_tmod_of_pos a hb
  have hhi := Int.tmod_lt_of_pos a hb
  split
  · exact ((Int.ediv_emod_unique (a := a) (r := a.tmod b + b) (q := a.tdiv b - 1) hb).2
      ⟨by rw [Int.mul_sub]; omega, by omega, by omega⟩).2
  · exact ((Int.ediv_emod_unique (a := a) (r := a.tmod b) (q := a.tdiv b) hb).2
      ⟨by omega, by omega, by omega⟩).2

theorem sem_overflow_ao_subtrair_um (a b t m : Int) (hb : 0 < b) (hm : m < 0)
    (ha : m ≤ a) (ht : m ≤ t) (hr : a - b * t < 0) : m ≤ t - 1 := by
  by_contra h
  have : t = m := by omega
  subst this
  nlinarith

/-! ## Divisão euclidiana -/

/-- `nucleo_legal::div_euclid` é `Int.ediv` para todo `i64` e divisor positivo. -/
@[step]
theorem div_euclid_spec (a b : Std.I64) (hb : 0 < b.val) :
    div_euclid a b ⦃ q => q.val = a.val / b.val ⦄ := by
  have hb' : b > 0#i64 := by scalar_tac
  have hmin : Std.I64.min ≤ a.val := by scalar_tac
  have key := ediv_de_tdiv a.val b.val hb
  have hdef := Int.tmod_def a.val b.val
  unfold div_euclid
  step*
  all_goals first
    | (simp only [Std.IScalar.lt_equiv, Std.IScalar.ofInt_val_eq] at *; scalar_tac)
    | (have := sem_overflow_ao_subtrair_um a.val b.val q.val Std.I64.min hb (by scalar_tac)
          hmin (by scalar_tac) (by simp_all)
       simp; omega)

/-- `nucleo_legal::rem_euclid` é `Int.emod` para todo `i64` e divisor positivo. -/
@[step]
theorem rem_euclid_spec (a b : Std.I64) (hb : 0 < b.val) :
    rem_euclid a b ⦃ r => r.val = a.val % b.val ⦄ := by
  have hb' : ¬ b < 0#i64 := by scalar_tac
  have key := emod_de_tmod a.val b.val hb
  have hlo := Int.lt_tmod_of_pos a.val hb
  have hhi := Int.tmod_lt_of_pos a.val hb
  unfold rem_euclid
  step*
  all_goals (rw [key]; split <;> scalar_tac)

/-! ## Calendário -/

/-- `nucleo_legal::bissexto` coincide com `Formal.Nucleo.bissexto` para todo `u32`. -/
@[step]
theorem bissexto_spec (a : Std.U32) :
    bissexto a ⦃ b => b = Formal.Nucleo.bissexto (a.val : Int) ⦄ := by
  unfold bissexto Formal.Nucleo.bissexto
  simp only [core.num.U32.is_multiple_of, Std.UScalar.is_multiple_of]
  have h4 : ((a.val : Int) % 4 == 0) = (a.val % 4 == 0) := by
    rw [Bool.eq_iff_iff]; simp only [beq_iff_eq]; omega
  have h100 : ((a.val : Int) % 100 != 0) = !(a.val % 100 == 0) := by
    rw [Bool.eq_iff_iff]; simp only [bne_iff_ne, ne_eq, Bool.not_eq_true', beq_eq_false_iff_ne]
    omega
  have h400 : ((a.val : Int) % 400 == 0) = (a.val % 400 == 0) := by
    rw [Bool.eq_iff_iff]; simp only [beq_iff_eq]; omega
  rw [h4, h100, h400]
  by_cases c4 : a.val % 4 = 0 <;> by_cases c100 : a.val % 100 = 0 <;>
    by_cases c400 : a.val % 400 = 0 <;> simp [c4, c100, c400]

/-- Valor de um literal `u32` em padrão de `match` gerado pelo Aeneas. -/
@[simp] theorem u32_lit_val (n : Nat) :
    (Std.UScalar.mk (ty := .U32) (BitVec.ofNat 32 n)).val = n % 2 ^ 32 := by
  simp [Std.UScalar.val]

/-- `nucleo_legal::dias_no_mes` coincide com `Formal.Nucleo.diasNoMes` para todo
par de `u32` (mês fora de 1..12 dá 0 nos dois). -/
@[step]
theorem dias_no_mes_spec (a m : Std.U32) :
    dias_no_mes a m ⦃ r => (r.val : Int) = Formal.Nucleo.diasNoMes (a.val : Int) (m.val : Int) ⦄ := by
  unfold dias_no_mes Formal.Nucleo.diasNoMes
  split
  all_goals try simp only [u32_lit_val] at *
  all_goals first
    | (simp; done)
    | (step with bissexto_spec as ⟨ b, hb ⟩; subst hb; split <;> simp_all)
    | (split_ifs <;> simp_all <;> omega)

/-! ## Vigência -/

/-- `nucleo_legal::vacatio_dias` é `Formal.Lindb.inicioVigenciaVacatio` (contagem da
LC 95/1998, art. 8º, § 1º) sempre que a soma cabe em `i64`. -/
@[step]
theorem vacatio_dias_spec (p n : Std.I64)
    (h : Std.I64.min ≤ p.val + n.val ∧ p.val + n.val ≤ Std.I64.max) :
    vacatio_dias p n ⦃ r => r.val = Formal.Lindb.inicioVigenciaVacatio p.val n.val ⦄ := by
  unfold vacatio_dias
  step*
  simp [Formal.Lindb.inicioVigenciaVacatio, Formal.Lindb.ultimoDiaVacatio]
  omega

/-- Transporte de `Formal.Lindb.vigencia_lc95_art8par1` para o Rust: a vigência começa
em `p + n`. -/
theorem vacatio_dias_lc95_art8par1 (p n : Std.I64)
    (h : Std.I64.min ≤ p.val + n.val ∧ p.val + n.val ≤ Std.I64.max) :
    vacatio_dias p n ⦃ r => r.val = p.val + n.val ⦄ := by
  apply Std.WP.spec_mono (vacatio_dias_spec p n h)
  intro r hr
  rw [hr, Formal.Lindb.vigencia_lc95_art8par1]

/-- Transporte de `Formal.Lindb.lindb_art1_padrao_45`: a chamada `vacatio_dias(d, 45)`
de `src/vigencia.rs` devolve o início de vigência padrão da LINDB, art. 1º. -/
theorem vacatio_dias_lindb_art1_padrao (p : Std.I64) (h : p.val + 45 ≤ Std.I64.max) :
    vacatio_dias p 45#i64 ⦃ r => r.val = Formal.Lindb.inicioVigenciaPadrao p.val ⦄ := by
  apply Std.WP.spec_mono (vacatio_dias_spec p 45#i64 (by scalar_tac))
  intro r hr
  rw [hr, Formal.Lindb.lindb_art1_padrao_45, Formal.Lindb.vigencia_lc95_art8par1]
  simp

/-- `nucleo_legal::em_intervalo_half_open` coincide com `Formal.Nucleo.emIntervaloHalfOpen`
para quaisquer entradas `i64` sem overflow. -/
@[step]
theorem em_intervalo_half_open_spec (inicio dia : Std.I64) (fim : Option Std.I64) :
    em_intervalo_half_open inicio fim dia
      ⦃ b => b = Formal.Nucleo.emIntervaloHalfOpen inicio.val (fim.map (·.val)) dia.val ⦄ := by
  unfold em_intervalo_half_open Formal.Nucleo.emIntervaloHalfOpen
  cases fim <;> step* <;> simp_all

/-- `nucleo_legal::em_intervalo_half_open`, usada em `src/grafo.rs` para decidir se
um dispositivo vigora num dia, decide o mesmo que `Formal.Nucleo.versaoVigenteEm`
(o modelo de parâmetros da Lei 14.133) para qualquer versão já publicada na data da
consulta, com início de efeitos e termo iguais aos passados ao Rust. -/
theorem em_intervalo_half_open_versaoVigenteEm {α : Type}
    (v : Formal.Nucleo.VersaoParametro α) (inicio dia : Std.I64) (fim : Option Std.I64)
    (diaConsulta : Int)
    (hini : v.efeitosInicio = inicio.val) (hfim : v.vigenciaFim = fim.map (·.val))
    (hpub : v.publicacao ≤ diaConsulta) :
    em_intervalo_half_open inicio fim dia
      ⦃ b => b = Formal.Nucleo.versaoVigenteEm v dia.val diaConsulta ⦄ := by
  unfold em_intervalo_half_open Formal.Nucleo.versaoVigenteEm
  rw [hini, hfim]
  cases fim <;> step* <;> simp_all

/-- `nucleo_legal::produz_efeitos_em`, usada em `src/grafo.rs` para distinguir vigência de
produção de efeitos (ex.: LC 214/2025 art. 544 e LC 227/2026 art. 182), coincide com
`Formal.Nucleo.produzEfeitosEm` para quaisquer entradas `i64` sem overflow. -/
@[step]
theorem produz_efeitos_em_spec (vigencia_inicio dia : Std.I64)
    (vigencia_fim efeitos_inicio : Option Std.I64) :
    produz_efeitos_em vigencia_inicio vigencia_fim efeitos_inicio dia
      ⦃ b => b = Formal.Nucleo.produzEfeitosEm vigencia_inicio.val
                   (vigencia_fim.map (·.val)) (efeitos_inicio.map (·.val)) dia.val ⦄ := by
  unfold produz_efeitos_em Formal.Nucleo.produzEfeitosEm
  step with em_intervalo_half_open_spec as ⟨ bv, hbv ⟩
  subst hbv
  cases hv : Formal.Nucleo.emIntervaloHalfOpen vigencia_inicio.val (vigencia_fim.map (·.val)) dia.val
  · simp
  · simp only [↓reduceIte, Bool.true_and]
    cases efeitos_inicio with
    | none => simp
    | some e =>
      simp only [Option.map_some, Std.WP.spec_ok]
      rw [Bool.eq_iff_iff]
      simp only [decide_eq_true_eq]
      constructor <;> intro h <;> scalar_tac

/-- Transporte de `Formal.Nucleo.produzEfeitosEm_implica_vigente` para o Rust:
se `produz_efeitos_em` devolve `true`, o dia está no intervalo de vigência. -/
theorem produz_efeitos_em_implica_half_open (vigencia_inicio dia : Std.I64)
    (vigencia_fim efeitos_inicio : Option Std.I64) :
    produz_efeitos_em vigencia_inicio vigencia_fim efeitos_inicio dia
      ⦃ b => b = true →
        Formal.Nucleo.emIntervaloHalfOpen vigencia_inicio.val
          (vigencia_fim.map (·.val)) dia.val = true ⦄ := by
  apply Std.WP.spec_mono (produz_efeitos_em_spec vigencia_inicio dia vigencia_fim efeitos_inicio)
  intro b hb htrue
  rw [hb] at htrue
  exact Formal.Nucleo.produzEfeitosEm_implica_vigente _ _ _ _ htrue

/-- `nucleo_legal::primeiro_dia_mes_subsequente` coincide com
`Formal.Nucleo.primeiroDiaMesSubsequente` e não sofre overflow para mês em `1..=12`,
`0 ≤ a ≤ 2^30` e `|meses| ≤ 2^30`. -/
@[step]
theorem primeiro_dia_mes_subsequente_spec (a m meses : Std.I64)
    (hm : 1 ≤ m.val ∧ m.val ≤ 12)
    (ha : 0 ≤ a.val ∧ a.val ≤ 2 ^ 30)
    (hmeses : -2 ^ 30 ≤ meses.val ∧ meses.val ≤ 2 ^ 30) :
    primeiro_dia_mes_subsequente a m meses ⦃ r =>
      (r.1.val, r.2.1.val, r.2.2.val) =
        Formal.Nucleo.primeiroDiaMesSubsequente a.val m.val meses.val ⦄ := by
  unfold primeiro_dia_mes_subsequente Formal.Nucleo.primeiroDiaMesSubsequente
  step*
  have e1 : (a.val * 12 + (m.val - 1) + meses.val).ediv 12 = na.val := by
    show (a.val * 12 + (m.val - 1) + meses.val) / 12 = na.val; omega
  have e2 : (a.val * 12 + (m.val - 1) + meses.val).emod 12 = nm.val - 1 := by
    show (a.val * 12 + (m.val - 1) + meses.val) % 12 = nm.val - 1; omega
  have l1 : (1#i64 : Std.I64).val = 1 := by decide
  simp only [l1, and_true]
  omega

/-- Transporte concreto para a LC 214/2025, art. 544, I ("primeiro dia do quarto mês
subsequente ao da sua publicação"): publicação em janeiro de 2025 produz efeitos a
partir de 1º de maio de 2025 no código Rust. -/
theorem primeiro_dia_mes_subsequente_lc214_art544_incI :
    primeiro_dia_mes_subsequente 2025#i64 1#i64 4#i64 ⦃ r =>
      (r.1.val, r.2.1.val, r.2.2.val) = (2025, 5, 1) ⦄ := by
  apply Std.WP.spec_mono
    (primeiro_dia_mes_subsequente_spec 2025#i64 1#i64 4#i64 (by decide) (by decide) (by decide))
  intro r hr
  simp only [Std.IScalar.ofInt_val_eq] at hr
  rw [hr]
  decide

/-! ## Dias desde a época -/

/-- Troca divisão e resto truncados (Rust) pelos euclidianos (Lean) quando o
dividendo é não negativo, e fecha com aritmética linear. -/
macro "para_inteiros" : tactic => `(tactic| (
  try simp only [← Int.div_def] at *
  iterate 4 (try simp (disch := omega) only
    [Int.tmod_eq_emod_of_nonneg, Int.tdiv_eq_ediv_of_nonneg] at *)
  first | omega | scalar_tac))

set_option maxHeartbeats 2000000 in
/-- `nucleo_legal::dias` coincide com `Formal.Nucleo.diasNucleo` (o calendário dos
modelos de `Parametros14133`, `Lindb`, `Licitacoes` e `DispensaMEEPP`) para mês e dia
em faixa e qualquer ano com módulo até `2^40`, muito além de `ANO_MIN..ANO_MAX`,
a faixa das provas Kani. Nessa faixa o Rust também não tem overflow. -/
@[step]
theorem dias_spec (a m d : Std.I64)
    (hm : 1 ≤ m.val ∧ m.val ≤ 12) (hd : 1 ≤ d.val ∧ d.val ≤ 31)
    (ha : -2 ^ 40 ≤ a.val ∧ a.val ≤ 2 ^ 40) :
    dias a m d ⦃ r => r.val = Formal.Nucleo.diasNucleo a.val m.val d.val ⦄ := by
  unfold dias Formal.Nucleo.diasNucleo
  by_cases hm2 : m.val ≤ 2
  · have hc : m ≤ 2#i64 := by scalar_tac
    simp only [hc, hm2, ite_true]
    step*
    all_goals para_inteiros
  · have hc : ¬ m ≤ 2#i64 := by scalar_tac
    simp only [hc, hm2, ite_false]
    step*
    all_goals para_inteiros

/-! ## Soma de meses (Lei 810/1949) -/

/-- `x as u32` preserva o valor quando ele cabe em `u32`. -/
theorem cast_i64_u32 (x : Std.I64) (h0 : 0 ≤ x.val) (h1 : x.val < 2 ^ 32) :
    (((Std.IScalar.hcast .U32 x).val : Nat) : Int) = x.val := by
  rw [Std.IScalar.hcast_val_eq]
  have : x.val % (2 ^ Std.UScalarTy.U32.numBits : Nat) = x.val :=
    Int.emod_eq_of_lt h0 (by simpa using h1)
  simp only [Nat.cast_pow, Nat.cast_ofNat] at this ⊢
  rw [this]; omega

/-- `x as i64` preserva o valor de qualquer `u32`. -/
theorem cast_u32_i64 (x : Std.U32) :
    (Std.UScalar.hcast .I64 x).val = ((x.val : Nat) : Int) := by
  rw [Std.UScalar.hcast_val_eq]
  have : x.val < 2 ^ 32 := by scalar_tac
  apply Int.bmod_eq_of_le <;> simp only [Std.IScalarTy.numBits] <;> omega

set_option maxRecDepth 8192 in
/-- `nucleo_legal::somar_meses` coincide com `Formal.Nucleo.somarMesesLei810`.

A hipótese de ano de chegada não negativo não é folga da prova: o Rust converte o
ano com `as u32`, que dá a volta para anos negativos, e aí `bissexto` deixa de
coincidir (no ano -100, por exemplo, o Rust trata fevereiro como de 29 dias). Para os
anos do acervo isso não ocorre. -/
@[step]
theorem somar_meses_spec (a m d meses : Std.I64)
    (hm : 1 ≤ m.val ∧ m.val ≤ 12)
    (ha : 0 ≤ a.val ∧ a.val ≤ 2 ^ 30) (hmeses : -2 ^ 30 ≤ meses.val ∧ meses.val ≤ 2 ^ 30)
    (hchegada : 0 ≤ a.val * 12 + (m.val - 1) + meses.val) :
    somar_meses a m d meses ⦃ r =>
      (r.1.val, r.2.1.val, r.2.2.val) =
        Formal.Nucleo.somarMesesLei810 a.val m.val d.val meses.val ⦄ := by
  unfold somar_meses Formal.Nucleo.somarMesesLei810
  step*
  all_goals first
    | (have h4 := cast_i64_u32 na (by omega) (by omega)
       have h5 := cast_i64_u32 nm (by omega) (by omega)
       have h7 := cast_u32_i64 i6
       subst i4_post i5_post i7_post
       rw [h4, h5] at i6_post
       have e1 : (a.val * 12 + (m.val - 1) + meses.val).ediv 12 = na.val := by
         show (a.val * 12 + (m.val - 1) + meses.val) / 12 = na.val; omega
       have e2 : (a.val * 12 + (m.val - 1) + meses.val).emod 12 = nm.val - 1 := by
         show (a.val * 12 + (m.val - 1) + meses.val) % 12 = nm.val - 1; omega
       rw [e1, e2, Int.sub_add_cancel, ← i6_post]
       clear e1 e2
       simp only [Std.IScalar.le_equiv] at *
       have l1 : (1#i64 : Std.I64).val = 1 := by decide
       have l12 : (12#i64 : Std.I64).val = 12 := by decide
       rw [h7] at *
       simp only [Std.IScalar.eq_equiv, l12] at *
       split_ifs <;> simp only [beq_iff_eq] at * <;> simp only [Prod.mk.injEq, l1, and_true, true_and] <;>
         omega)

/-- Transporte de `Formal.Nucleo.divergencia_contagem_meses_lei810_vs_art183par3`
para o Rust: somar um mês a 31/01/2025 dá 01/03/2025 no código da varredura, a regra
da Lei 810/1949, e não 28/02/2025, a do art. 183, § 3º, da Lei 14.133/2021. Quem usar
`somar_meses` para prazos de licitação herda essa escolha. -/
theorem somar_meses_segue_lei810_nao_art183par3 :
    somar_meses 2025#i64 1#i64 31#i64 1#i64 ⦃ r =>
      (r.1.val, r.2.1.val, r.2.2.val) = (2025, 3, 1) ∧
      (r.1.val, r.2.1.val, r.2.2.val) ≠ Formal.Nucleo.somarMesesArt183Par3 2025 1 31 1 ⦄ := by
  apply Std.WP.spec_mono (somar_meses_spec 2025#i64 1#i64 31#i64 1#i64
    (by decide) (by decide) (by decide) (by decide))
  intro r hr
  have h := Formal.Nucleo.divergencia_contagem_meses_lei810_vs_art183par3
  simp only [Std.IScalar.ofInt_val_eq] at hr
  refine ⟨?_, ?_⟩
  · rw [hr]; exact h.2.1
  · rw [hr, h.2.1, h.1]; decide

/-! ## Validação de data (`data-impossivel`) -/

/-- `nucleo_legal::data_valida` (chamada pelo detector `data-impossivel` em `remissoes.rs`)
devolve `true` sse `1 ≤ d ≤ Formal.Nucleo.diasNoMes a m` para quaisquer `a m d : u32`.
Não prova que o extrator textual de datas em `remissoes.rs` encontrou todas as datas nem
que filtrou todos os falsos positivos de contexto. -/
@[step]
theorem data_valida_spec (a m d : Std.U32) :
    data_valida a m d ⦃ r =>
      r = true ↔ (1 ≤ (d.val : Int) ∧ (d.val : Int) ≤ Formal.Nucleo.diasNoMes (a.val : Int) (m.val : Int)) ⦄ := by
  unfold data_valida
  split
  · rename_i hge
    step with dias_no_mes_spec as ⟨ dm, hdm ⟩
    simp only [decide_eq_true_eq]
    constructor <;> intro h <;> scalar_tac
  · rename_i hlt
    step*

/-- Para `d ≥ 1`, `nucleo_legal::data_valida` marca a data como inválida (`false`)
exatamente quando `d > Formal.Nucleo.diasNoMes a m`. -/
theorem data_valida_impossivel_iff (a m d : Std.U32) (hd : 1 ≤ d.val) :
    data_valida a m d ⦃ r =>
      r = false ↔ (d.val : Int) > Formal.Nucleo.diasNoMes (a.val : Int) (m.val : Int) ⦄ := by
  apply Std.WP.spec_mono (data_valida_spec a m d)
  intro r hr
  cases r
  · simp only [Bool.false_eq_true, false_iff, not_and, not_le] at hr
    exact ⟨fun _ => hr (by omega), fun _ => rfl⟩
  · simp only [true_iff, Bool.true_eq_false, false_iff, not_lt] at hr ⊢
    exact hr.2

/-! ## Intervalos inteiros (`faixas-*` e `condicao-impossivel`) -/

def extremoVal : Extremo → Formal.Nucleo.Extremo
  | .Inferior => .inferior
  | .Superior => .superior

def ladoVal : Option (Std.I64 × Bool) → Formal.Nucleo.Lado
  | none => none
  | some (v, inc) => some (v.val, inc)

def optPairVal : Option (Std.I64 × Std.I64) → Option (Int × Int)
  | none => none
  | some (lo, hi) => some (lo.val, hi.val)

/-- `nucleo_legal::mais_restritivo` coincide com `Formal.Nucleo.maisRestritivo` para todo par
de limites `i64` e extremo. -/
@[step]
theorem mais_restritivo_spec (a b : Option (Std.I64 × Bool)) (ext : Extremo) :
    mais_restritivo a b ext ⦃ r =>
      ladoVal r = Formal.Nucleo.maisRestritivo (ladoVal a) (ladoVal b) (extremoVal ext) ⦄ := by
  unfold mais_restritivo
  cases a with
  | none => simp [ladoVal, Formal.Nucleo.maisRestritivo]
  | some x =>
    rcases x with ⟨xa, ia⟩
    cases b with
    | none => simp [ladoVal, Formal.Nucleo.maisRestritivo]
    | some y =>
      rcases y with ⟨xb, ib⟩
      cases ext <;> cases ia <;> cases ib <;>
        simp only [ladoVal, extremoVal, Formal.Nucleo.maisRestritivo] <;>
        step* <;>
        (by_cases heq : xa = xb <;> simp [heq] <;> split <;> step*)

/-- `nucleo_legal::satisfaz` coincide com `Formal.Nucleo.satisfaz` para todo `x`, limite e extremo. -/
@[step]
theorem satisfaz_spec (x : Std.I64) (l : Option (Std.I64 × Bool)) (ext : Extremo) :
    satisfaz x l ext ⦃ r => r = Formal.Nucleo.satisfaz x.val (ladoVal l) (extremoVal ext) ⦄ := by
  unfold satisfaz
  cases l with
  | none => simp [ladoVal, Formal.Nucleo.satisfaz]
  | some p =>
    rcases p with ⟨v, inc⟩
    cases ext <;> cases inc <;>
      simp only [ladoVal, extremoVal, Formal.Nucleo.satisfaz] <;>
      step*

/-- `nucleo_legal::satisfaz_intervalo` coincide com `Formal.Nucleo.satisfazIntervalo`. -/
@[step]
theorem satisfaz_intervalo_spec (x : Std.I64) (min max : Option (Std.I64 × Bool)) :
    satisfaz_intervalo x min max ⦃ r =>
      r = Formal.Nucleo.satisfazIntervalo x.val (ladoVal min) (ladoVal max) ⦄ := by
  unfold satisfaz_intervalo Formal.Nucleo.satisfazIntervalo
  step with satisfaz_spec as ⟨ b, hb ⟩
  subst hb
  cases h : Formal.Nucleo.satisfaz x.val (ladoVal min) .inferior
  · simp [extremoVal, h]
  · simp only [extremoVal, h, ↓reduceIte, Bool.true_and]
    step with satisfaz_spec as ⟨ b2, hb2 ⟩
    exact hb2

/-- `nucleo_legal::intervalo_vazio` coincide com `Formal.Nucleo.intervaloVazio` para todo par
de limites `i64` sem overflow. -/
@[step]
theorem intervalo_vazio_spec (min max : Option (Std.I64 × Bool)) :
    intervalo_vazio min max ⦃ r =>
      r = Formal.Nucleo.intervaloVazio (ladoVal min) (ladoVal max) ⦄ := by
  unfold intervalo_vazio
  cases min with
  | none => simp [ladoVal, Formal.Nucleo.intervaloVazio]
  | some p =>
    rcases p with ⟨a, ia⟩
    cases max with
    | none => simp [ladoVal, Formal.Nucleo.intervaloVazio]
    | some q =>
      rcases q with ⟨b, ib⟩
      cases ia <;> cases ib <;>
        simp only [ladoVal, Formal.Nucleo.intervaloVazio] <;>
        step*

/-- Transporte de `Formal.Nucleo.intervaloVazio_iff` para o Rust: `intervalo_vazio`
retorna `true` sse nenhum inteiro satisfaz ambos os limites. -/
theorem intervalo_vazio_sem_solucao (min max : Option (Std.I64 × Bool)) :
    intervalo_vazio min max ⦃ r =>
      r = true ↔ ∀ x : Int, Formal.Nucleo.satisfazIntervalo x (ladoVal min) (ladoVal max) = false ⦄ := by
  apply Std.WP.spec_mono (intervalo_vazio_spec min max)
  intro r hr
  rw [hr]
  exact Formal.Nucleo.intervaloVazio_iff (ladoVal min) (ladoVal max)

/-- `nucleo_legal::intervalo_buraco` coincide com `Formal.Nucleo.intervaloBuraco` quando
os extremos não saturam `i64::MAX` / `i64::MIN` (para todo par sem overflow). -/
@[step]
theorem intervalo_buraco_spec (max_a min_b : Option (Std.I64 × Bool))
    (hmax : ∀ v, max_a = some (v, true) → v.val < Std.I64.max)
    (hmin : ∀ v, min_b = some (v, true) → Std.I64.min < v.val) :
    intervalo_buraco max_a min_b ⦃ r =>
      optPairVal r = Formal.Nucleo.intervaloBuraco (ladoVal max_a) (ladoVal min_b) ⦄ := by
  unfold intervalo_buraco
  cases max_a with
  | none => simp [optPairVal, ladoVal, Formal.Nucleo.intervaloBuraco]
  | some p =>
    rcases p with ⟨va, ia⟩
    cases min_b with
    | none =>
      cases ia
      · simp [optPairVal, ladoVal, Formal.Nucleo.intervaloBuraco]
      · have hva := hmax va rfl
        dsimp
        step* <;> simp [optPairVal, ladoVal, Formal.Nucleo.intervaloBuraco]
    | some q =>
      rcases q with ⟨vb, ib⟩
      cases ia <;> cases ib <;>
        simp only [ladoVal, Formal.Nucleo.intervaloBuraco]
      · dsimp
        step* <;> simp only [optPairVal] <;> split <;> first | rfl | scalar_tac
      · have hvb := hmin vb rfl
        dsimp
        step* <;> simp only [optPairVal] <;> split <;>
          first
          | rfl
          | (simp only [Option.some.injEq, Prod.mk.injEq]; scalar_tac)
          | (simp only [core.num.I64.MIN, Std.IScalar.ofInt_val_eq, Std.I64.rMin] at *; scalar_tac)
      · have hva := hmax va rfl
        dsimp
        step* <;> simp only [optPairVal] <;> split <;>
          first
          | rfl
          | (simp only [Option.some.injEq, Prod.mk.injEq]; scalar_tac)
          | (simp only [core.num.I64.MAX, Std.IScalar.ofInt_val_eq, Std.I64.rMax] at *; scalar_tac)
      · have hva := hmax va rfl
        have hvb := hmin vb rfl
        dsimp
        step* <;> simp only [optPairVal] <;> split <;>
          first
          | rfl
          | (simp only [Option.some.injEq, Prod.mk.injEq]; scalar_tac)
          | (simp only [core.num.I64.MAX, core.num.I64.MIN, Std.IScalar.ofInt_val_eq, Std.I64.rMax, Std.I64.rMin] at *; scalar_tac)

/-- `nucleo_legal::intervalo_intersecao` coincide com `Formal.Nucleo.intervaloIntersecao`
quando os extremos mais restritivos não saturam `i64::MAX` / `i64::MIN`. -/
@[step]
theorem intervalo_intersecao_spec (min_a max_a min_b max_b : Option (Std.I64 × Bool))
    (hlo : ∀ v, Formal.Nucleo.maisRestritivo (ladoVal min_a) (ladoVal min_b) .inferior = some (v, false) →
      v < Std.I64.max)
    (hhi : ∀ v, Formal.Nucleo.maisRestritivo (ladoVal max_a) (ladoVal max_b) .superior = some (v, false) →
      Std.I64.min < v) :
    intervalo_intersecao min_a max_a min_b max_b ⦃ r =>
      optPairVal r = Formal.Nucleo.intervaloIntersecao
        (ladoVal min_a) (ladoVal max_a) (ladoVal min_b) (ladoVal max_b) ⦄ := by
  unfold intervalo_intersecao Formal.Nucleo.intervaloIntersecao
  step with mais_restritivo_spec as ⟨ mlo, hmlo ⟩
  cases mlo with
  | none =>
    have hmlo' : Formal.Nucleo.maisRestritivo (ladoVal min_a) (ladoVal min_b) .inferior = none := hmlo.symm
    rw [hmlo']
    simp [optPairVal]
  | some plo =>
    rcases plo with ⟨loRaw, incLo⟩
    step with mais_restritivo_spec as ⟨ mhi, hmhi ⟩
    cases mhi with
    | none =>
      have hmlo' : Formal.Nucleo.maisRestritivo (ladoVal min_a) (ladoVal min_b) .inferior = some (loRaw.val, incLo) := hmlo.symm
      have hmhi' : Formal.Nucleo.maisRestritivo (ladoVal max_a) (ladoVal max_b) .superior = none := hmhi.symm
      rw [hmlo', hmhi']
      simp [optPairVal]
    | some phi =>
      rcases phi with ⟨hiRaw, incHi⟩
      have hmlo' : Formal.Nucleo.maisRestritivo (ladoVal min_a) (ladoVal min_b) .inferior = some (loRaw.val, incLo) := hmlo.symm
      have hmhi' : Formal.Nucleo.maisRestritivo (ladoVal max_a) (ladoVal max_b) .superior = some (hiRaw.val, incHi) := hmhi.symm
      rw [hmlo', hmhi']
      cases incLo <;> cases incHi
      · have hvlo := hlo loRaw.val hmlo'
        have hvhi := hhi hiRaw.val hmhi'
        dsimp
        step* <;> simp only [optPairVal] <;> split <;>
          first
          | rfl
          | (simp only [Option.some.injEq, Prod.mk.injEq]; scalar_tac)
          | (simp only [core.num.I64.MAX, core.num.I64.MIN, Std.IScalar.ofInt_val_eq, Std.I64.rMax, Std.I64.rMin] at *; scalar_tac)
      · have hvlo := hlo loRaw.val hmlo'
        dsimp
        step* <;> simp only [optPairVal] <;> split <;>
          first
          | rfl
          | (simp only [Option.some.injEq, Prod.mk.injEq]; scalar_tac)
          | (simp only [core.num.I64.MAX, Std.IScalar.ofInt_val_eq, Std.I64.rMax] at *; scalar_tac)
      · have hvhi := hhi hiRaw.val hmhi'
        dsimp
        step* <;> simp only [optPairVal] <;> split <;>
          first
          | rfl
          | (simp only [Option.some.injEq, Prod.mk.injEq]; scalar_tac)
          | (simp only [core.num.I64.MIN, Std.IScalar.ofInt_val_eq, Std.I64.rMin] at *; scalar_tac)
      · dsimp
        step* <;> simp only [optPairVal] <;> split <;> first | rfl | scalar_tac

/-! ## Prazos da Lei 14.133/2021, art. 183 (prorrogação de fim de semana) -/

/-- `nucleo_legal::dia_semana` coincide com `Formal.Nucleo.diaSemana` para `z ≤ i64::MAX - 3`. -/
@[step]
theorem dia_semana_spec (z : Std.I64) (hz : z.val + 3 ≤ Std.I64.max) :
    dia_semana z ⦃ r => r.val = Formal.Nucleo.diaSemana z.val ⦄ := by
  unfold dia_semana Formal.Nucleo.diaSemana
  step*
  rw [r_post, i_post]
  rfl

/-- `nucleo_legal::proximo_dia_util_fds` coincide com `Formal.Nucleo.proximoDiaUtilFds`
para `z ≤ i64::MAX - 3` (sem feriados; apenas sábado/domingo). -/
@[step]
theorem proximo_dia_util_fds_spec (z : Std.I64) (hz : z.val + 3 ≤ Std.I64.max) :
    proximo_dia_util_fds z ⦃ r => r.val = Formal.Nucleo.proximoDiaUtilFds z.val ⦄ := by
  unfold proximo_dia_util_fds Formal.Nucleo.proximoDiaUtilFds
  step with dia_semana_spec as ⟨ w, hw ⟩
  split
  · rename_i h5
    step*
  · split
    · rename_i h5 h6
      step*
    · rename_i h5 h6
      have h5' : ¬ Formal.Nucleo.diaSemana z.val = 5 := by scalar_tac
      have h6' : ¬ Formal.Nucleo.diaSemana z.val = 6 := by scalar_tac
      simp [h5', h6']

/-- `nucleo_legal::prazo_corrido_fds` coincide com `Formal.Nucleo.prazoCorridoFds`
quando `inicio + prazo_dias` cabe em `i64` com folga de 3 dias. -/
@[step]
theorem prazo_corrido_fds_spec (inicio prazo_dias : Std.I64)
    (h : Std.I64.min ≤ inicio.val + prazo_dias.val ∧
         inicio.val + prazo_dias.val + 3 ≤ Std.I64.max) :
    prazo_corrido_fds inicio prazo_dias ⦃ r =>
      r.val = Formal.Nucleo.prazoCorridoFds inicio.val prazo_dias.val ⦄ := by
  unfold prazo_corrido_fds Formal.Nucleo.prazoCorridoFds
  step*

/-! ## Auditoria de axiomas

Restrita aos teoremas deste arquivo: Mathlib e a biblioteca do Aeneas ficam fora
porque não são enunciados deste repositório. Falha se algum teorema daqui depender de
axioma além de `propext`, `Quot.sound` e `Classical.choice` (`sorryAx`, por exemplo). -/

open Lean Elab Command in
elab "#auditar_axiomas_refinamento" : command => do
  let env ← getEnv
  let nomes := env.constants.map₂.foldl (init := #[]) fun acc nome info =>
    match info with
    | .thmInfo _ =>
      if (`Formal.Refinamento).isPrefixOf nome && !nome.isInternal then acc.push nome else acc
    | _ => acc
  let permitidos := [`propext, `Quot.sound, `Classical.choice]
  let mut usados : NameSet := {}
  for nome in nomes do
    for ax in ← Lean.collectAxioms nome do
      usados := usados.insert ax
  let lista := usados.toArray.qsort Name.lt
  logInfo m!"Formal.Refinamento: {nomes.size} teorema(s), axiomas {lista.toList}"
  let proibidos := lista.filter (!permitidos.contains ·)
  unless proibidos.isEmpty do
    throwError m!"axiomas não permitidos: {proibidos.toList}"
  if nomes.isEmpty then
    throwError "nenhum teorema auditado"

#auditar_axiomas_refinamento

end Formal.Refinamento
