import Aeneas
import NucleoLegal
import Formal.Nucleo
import Formal.Lindb
import Formal.Prazos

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

/-! ## Prazos do CPC (`de_dias`, `pascoa`, regras de calendário e contagem em lista) -/

private theorem hinnant_doy_bounds (doe : Int) (h0 : 0 ≤ doe) (h1 : doe < 146097) :
    let yoe := (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365
    let doy := doe - (365 * yoe + yoe / 4 - yoe / 100)
    0 ≤ doy ∧ doy ≤ 366 := by
  have hi3_le_i1 : doe / 36524 ≤ doe / 1460 := by omega
  have hi6_le_doe : doe - doe / 1460 + doe / 36524 - doe / 146096 ≤ doe := by omega
  have hi8_le_i1 : (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365 / 4 ≤ doe / 1460 := by
    omega
  have hi10_le_i3 : (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365 / 100 ≤ doe / 36524 := by
    by_cases h4 : doe = 146096
    · subst h4; decide
    · have hc : doe / 36524 = 0 ∨ doe / 36524 = 1 ∨ doe / 36524 = 2 ∨ doe / 36524 = 3 := by omega
      rcases hc with h | h | h | h <;> omega
  have hi3_le_i10 : doe / 36524 - doe / 146096 ≤
      (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365 / 100 := by
    by_cases h4 : doe = 146096
    · subst h4; decide
    · have hc : doe / 36524 = 0 ∨ doe / 36524 = 1 ∨ doe / 36524 = 2 ∨ doe / 36524 = 3 := by omega
      rcases hc with h | h | h | h <;> omega
  have hi1_le_hi8 : doe / 1460 ≤ (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365 / 4 + 1 := by
    omega
  omega

/-- `nucleo_legal::de_dias` coincide com `Formal.Prazos.deDias` e não sofre overflow
nem truncamento de cast para `|z| ≤ 2^40`. -/
@[step]
theorem de_dias_spec (z : Std.I64)
    (hz : -2 ^ 40 ≤ z.val ∧ z.val ≤ 2 ^ 40) :
    de_dias z ⦃ r =>
      (r.1.val, (r.2.1.val : Int), (r.2.2.val : Int)) = Formal.Prazos.deDias z.val ⦄ := by
  unfold de_dias
  step as ⟨z_desl, hz_desl⟩
  step with div_euclid_spec as ⟨era, hera⟩
  have hera_bnd : -2 ^ 30 ≤ era.val ∧ era.val ≤ 2 ^ 30 := by
    rw [hera, hz_desl]; omega
  step as ⟨i, hi⟩
  step as ⟨doe, hdoe⟩
  have hdoe_bnd : 0 ≤ doe.val ∧ doe.val < 146097 := by
    rw [hdoe, hi, hera, hz_desl]; omega
  have hdoe_eq : doe.val = (z.val + 719468) - (z.val + 719468).ediv 146097 * 146097 := by
    rw [hdoe, hi, hera, hz_desl]; rfl
  have hera_eq : (z.val + 719468).ediv 146097 = era.val := by
    rw [hera, hz_desl]; rfl
  clear hi hdoe hera hz_desl hz
  step as ⟨i1, hi1⟩
  rw [Int.tdiv_eq_ediv_of_nonneg (by clear * - hdoe_bnd; omega)] at hi1
  have hi1_bnd : 0 ≤ i1.val ∧ i1.val ≤ 100 := by clear * - hdoe_bnd hi1; omega
  step as ⟨i2, hi2⟩
  step as ⟨i3, hi3⟩
  rw [Int.tdiv_eq_ediv_of_nonneg (by clear * - hdoe_bnd; omega)] at hi3
  have hi3_bnd : 0 ≤ i3.val ∧ i3.val ≤ 4 := by clear * - hdoe_bnd hi3; omega
  step as ⟨i4, hi4⟩
  step as ⟨i5, hi5⟩
  rw [Int.tdiv_eq_ediv_of_nonneg (by clear * - hdoe_bnd; omega)] at hi5
  have hi5_bnd : 0 ≤ i5.val ∧ i5.val ≤ 1 := by clear * - hdoe_bnd hi5; omega
  step as ⟨i6, hi6⟩
  have hi6_bnd : 0 ≤ i6.val ∧ i6.val ≤ 145999 := by
    clear * - hdoe_bnd hi1 hi2 hi3 hi4 hi5 hi6; omega
  step as ⟨yoe, hyoe⟩
  rw [Int.tdiv_eq_ediv_of_nonneg (by clear * - hi6_bnd; omega)] at hyoe
  have hyoe_bnd : 0 ≤ yoe.val ∧ yoe.val ≤ 399 := by clear * - hi6_bnd hyoe; omega
  step as ⟨i7, hi7⟩
  step as ⟨i8, hi8⟩
  rw [Int.tdiv_eq_ediv_of_nonneg (by clear * - hyoe_bnd; omega)] at hi8
  have hi8_bnd : 0 ≤ i8.val ∧ i8.val ≤ 99 := by clear * - hyoe_bnd hi8; omega
  step as ⟨i9, hi9⟩
  step as ⟨i10, hi10⟩
  rw [Int.tdiv_eq_ediv_of_nonneg (by clear * - hyoe_bnd; omega)] at hi10
  have hi10_bnd : 0 ≤ i10.val ∧ i10.val ≤ 3 := by clear * - hyoe_bnd hi10; omega
  step as ⟨i11, hi11⟩
  step as ⟨doy, hdoy⟩
  have hdoy_bnd : 0 ≤ doy.val ∧ doy.val ≤ 366 := by
    have hb := hinnant_doy_bounds doe.val hdoe_bnd.1 hdoe_bnd.2
    dsimp only at hb
    rw [hdoy, hi11, hi10, hi9, hi8, hi7, hyoe, hi6, hi5, hi4, hi3, hi2, hi1]
    exact hb
  step as ⟨i12, hi12⟩
  step as ⟨i13, hi13⟩
  have hi13_bnd : 2 ≤ i13.val ∧ i13.val ≤ 1832 := by
    clear * - hdoy_bnd hi12 hi13; omega
  step as ⟨mp, hmp⟩
  rw [Int.tdiv_eq_ediv_of_nonneg (by clear * - hi13_bnd; omega)] at hmp
  have hmp_bnd : 0 ≤ mp.val ∧ mp.val ≤ 11 := by clear * - hi13_bnd hmp; omega
  step as ⟨i14, hi14⟩
  step as ⟨i15, hi15⟩
  have hi15_bnd : 2 ≤ i15.val ∧ i15.val ≤ 1685 := by
    clear * - hmp_bnd hi14 hi15; omega
  step as ⟨i16, hi16⟩
  rw [Int.tdiv_eq_ediv_of_nonneg (by clear * - hi15_bnd; omega)] at hi16
  have hi16_bnd : 0 ≤ i16.val ∧ i16.val ≤ 337 := by clear * - hi15_bnd hi16; omega
  step as ⟨i17, hi17⟩
  step as ⟨d, hd⟩
  have hd_bnd : 1 ≤ d.val ∧ d.val ≤ 31 := by
    clear * - hdoy_bnd hmp_bnd hi12 hi13 hmp hi14 hi15 hi16 hi17 hd; omega
  have hm_spec : (if mp < 10#i64 then mp + 3#i64 else mp - 9#i64)
      ⦃ m => m.val = if mp.val < 10 then mp.val + 3 else mp.val - 9 ⦄ := by
    split
    · step as ⟨m, hm⟩
      have hlt : mp.val < 10 := by scalar_tac
      simp [hm, hlt]
    · step as ⟨m, hm⟩
      have hge : ¬ mp.val < 10 := by scalar_tac
      simp [hm, hge]
  step with hm_spec as ⟨m, hm⟩
  have hm_bnd : 1 ≤ m.val ∧ m.val ≤ 12 := by
    clear * - hmp_bnd hm; rw [hm]; split <;> omega
  have hano_spec : (if m ≤ 2#i64 then do
        let i18 ← era * 400#i64; let i19 ← yoe + i18; i19 + 1#i64
      else do
        let i18 ← era * 400#i64; yoe + i18)
      ⦃ ano => ano.val = if m.val ≤ 2 then yoe.val + era.val * 400 + 1 else yoe.val + era.val * 400 ⦄ := by
    split
    · step as ⟨i18, hi18⟩
      step as ⟨i19, hi19⟩
      step as ⟨ano, hano⟩
      have hle : m.val ≤ 2 := by scalar_tac
      simp [hano, hi19, hi18, hle]
    · step as ⟨i18, hi18⟩
      step as ⟨ano, hano⟩
      have hgt : ¬ m.val ≤ 2 := by scalar_tac
      simp [hano, hi18, hgt]
  step with hano_spec as ⟨ano, hano⟩
  have hm_cast := cast_i64_u32 m (by omega) (by omega)
  have hd_cast := cast_i64_u32 d (by omega) (by omega)
  step*
  unfold Formal.Prazos.deDias
  dsimp only
  rw [i18_post, i19_post, hm_cast, hd_cast]
  have hdoy_eq : doy.val = doe.val - (365 * yoe.val + yoe.val / 4 - yoe.val / 100) := by
    rw [hdoy, hi11, hi10, hi9, hi8, hi7]
  have hyoe_eq : yoe.val = (doe.val - doe.val / 1460 + doe.val / 36524 - doe.val / 146096) / 365 := by
    rw [hyoe, hi6, hi5, hi4, hi3, hi2, hi1]
  have hmp_eq : mp.val = (5 * doy.val + 2) / 153 := by
    rw [hmp, hi13, hi12]
  have hd_eq : d.val = doy.val - (153 * mp.val + 2) / 5 + 1 := by
    rw [hd, hi17, hi16, hi15, hi14]
  rw [hano, hm, hd_eq, hmp_eq, hdoy_eq, hyoe_eq, ← hera_eq, ← hdoe_eq]

/-- `nucleo_legal::pascoa_gregoriana` coincide com `Formal.Prazos.pascoaGregoriana`
para todo `ano : i64`. -/
@[step]
theorem pascoa_gregoriana_spec (ano : Std.I64) :
    pascoa_gregoriana ano ⦃ o =>
      (o.map fun t => (t.1.val, (t.2.1.val : Int), (t.2.2.val : Int))) =
        Formal.Prazos.pascoaGregoriana ano.val ⦄ := by
  unfold pascoa_gregoriana Formal.Prazos.pascoaGregoriana
  simp only [ANO_PASCOA_MIN, ANO_PASCOA_MAX]
  by_cases hlo : ano.val < 1583
  · have hlo' : ano < 1583#i64 := by scalar_tac
    simp only [hlo', ite_true, Std.WP.spec_ok, Option.map_none]
    have hcond : (ano.val < 1583 || ano.val > 4099) = true := by simp [hlo]
    simp [hcond]
  · have hlo' : ¬ ano < 1583#i64 := by scalar_tac
    simp only [hlo', ite_false]
    by_cases hhi : ano.val > 4099
    · have hhi' : ano > 4099#i64 := by scalar_tac
      simp only [hhi', ite_true, Std.WP.spec_ok, Option.map_none]
      have hcond : (ano.val < 1583 || ano.val > 4099) = true := by simp [hhi]
      simp [hcond]
    · have hhi' : ¬ ano > 4099#i64 := by scalar_tac
      simp only [hhi', ite_false]
      have hcond : (ano.val < 1583 || ano.val > 4099) = false := by simp [hlo, hhi]
      simp only [hcond, Bool.false_eq_true, ↓reduceIte]
      have ha_bnd : 1583 ≤ ano.val ∧ ano.val ≤ 4099 := by omega
      step as ⟨cm, hcm⟩
      rw [Int.tmod_eq_emod_of_nonneg (by clear * - ha_bnd; omega)] at hcm
      have hcm_bnd : 0 ≤ cm.val ∧ cm.val < 19 := by clear * - ha_bnd hcm; omega
      step as ⟨sec, hsec⟩
      rw [Int.tdiv_eq_ediv_of_nonneg (by clear * - ha_bnd; omega)] at hsec
      have hsec_bnd : 15 ≤ sec.val ∧ sec.val ≤ 40 := by clear * - ha_bnd hsec; omega
      step as ⟨asec, hasec⟩
      rw [Int.tmod_eq_emod_of_nonneg (by clear * - ha_bnd; omega)] at hasec
      have hasec_bnd : 0 ≤ asec.val ∧ asec.val < 100 := by clear * - ha_bnd hasec; omega
      step as ⟨sec4, hsec4⟩
      rw [Int.tdiv_eq_ediv_of_nonneg (by clear * - hsec_bnd; omega)] at hsec4
      have hsec4_bnd : 3 ≤ sec4.val ∧ sec4.val ≤ 10 := by clear * - hsec_bnd hsec4; omega
      step as ⟨secm4, hsecm4⟩
      rw [Int.tmod_eq_emod_of_nonneg (by clear * - hsec_bnd; omega)] at hsecm4
      have hsecm4_bnd : 0 ≤ secm4.val ∧ secm4.val < 4 := by clear * - hsec_bnd hsecm4; omega
      step as ⟨i, hi⟩
      have hi_bnd : 23 ≤ i.val ∧ i.val ≤ 48 := by clear * - hsec_bnd hi; omega
      step as ⟨cf, hcf⟩
      rw [Int.tdiv_eq_ediv_of_nonneg (by clear * - hi_bnd; omega)] at hcf
      have hcf_bnd : 0 ≤ cf.val ∧ cf.val ≤ 1 := by clear * - hi_bnd hcf; omega
      step as ⟨i1, hi1⟩
      step as ⟨i2, hi2⟩
      have hi2_bnd : 15 ≤ i2.val ∧ i2.val ≤ 41 := by clear * - hsec_bnd hcf_bnd hi1 hi2; omega
      step as ⟨cg, hcg⟩
      rw [Int.tdiv_eq_ediv_of_nonneg (by clear * - hi2_bnd; omega)] at hcg
      have hcg_bnd : 5 ≤ cg.val ∧ cg.val ≤ 13 := by clear * - hi2_bnd hcg; omega
      step as ⟨i3, hi3⟩
      step as ⟨i4, hi4⟩
      step as ⟨i5, hi5⟩
      step as ⟨i6, hi6⟩
      step as ⟨i7, hi7⟩
      have hi7_bnd : 0 ≤ i7.val ∧ i7.val ≤ 500 := by
        clear * - hcm_bnd hsec_bnd hsec4_bnd hcg_bnd hi3 hi4 hi5 hi6 hi7; omega
      step as ⟨ep, hep⟩
      rw [Int.tmod_eq_emod_of_nonneg (by clear * - hi7_bnd; omega)] at hep
      have hep_bnd : 0 ≤ ep.val ∧ ep.val < 30 := by clear * - hi7_bnd hep; omega
      step as ⟨ad4, had4⟩
      rw [Int.tdiv_eq_ediv_of_nonneg (by clear * - hasec_bnd; omega)] at had4
      have had4_bnd : 0 ≤ ad4.val ∧ ad4.val ≤ 24 := by clear * - hasec_bnd had4; omega
      step as ⟨am4, ham4⟩
      rw [Int.tmod_eq_emod_of_nonneg (by clear * - hasec_bnd; omega)] at ham4
      have ham4_bnd : 0 ≤ am4.val ∧ am4.val < 4 := by clear * - hasec_bnd ham4; omega
      step as ⟨i8, hi8⟩
      step as ⟨i9, hi9⟩
      step as ⟨i10, hi10⟩
      step as ⟨i11, hi11⟩
      step as ⟨i12, hi12⟩
      step as ⟨i13, hi13⟩
      have hi13_bnd : 0 ≤ i13.val ∧ i13.val ≤ 100 := by
        clear * - hsecm4_bnd had4_bnd hep_bnd ham4_bnd hi8 hi9 hi10 hi11 hi12 hi13; omega
      step as ⟨rs, hrs⟩
      rw [Int.tmod_eq_emod_of_nonneg (by clear * - hi13_bnd; omega)] at hrs
      have hrs_bnd : 0 ≤ rs.val ∧ rs.val < 7 := by clear * - hi13_bnd hrs; omega
      step as ⟨i14, hi14⟩
      step as ⟨i15, hi15⟩
      step as ⟨i16, hi16⟩
      step as ⟨i17, hi17⟩
      have hi17_bnd : 0 ≤ i17.val ∧ i17.val ≤ 500 := by
        clear * - hcm_bnd hep_bnd hrs_bnd hi14 hi15 hi16 hi17; omega
      step as ⟨am, ham⟩
      rw [Int.tdiv_eq_ediv_of_nonneg (by clear * - hi17_bnd; omega)] at ham
      have ham_bnd : 0 ≤ am.val ∧ am.val ≤ 1 := by clear * - hi17_bnd ham; omega
      step as ⟨i18, hi18⟩
      step as ⟨i19, hi19⟩
      step as ⟨i20, hi20⟩
      step as ⟨sn, hsn⟩
      have hsn_bnd : 107 ≤ sn.val ∧ sn.val ≤ 149 := by
        clear * - hep_bnd hrs_bnd ham_bnd hi18 hi19 hi20 hsn; omega
      step as ⟨mes, hmes⟩
      rw [Int.tdiv_eq_ediv_of_nonneg (by clear * - hsn_bnd; omega)] at hmes
      have hmes_bnd : 3 ≤ mes.val ∧ mes.val ≤ 4 := by clear * - hsn_bnd hmes; omega
      step as ⟨i21, hi21⟩
      rw [Int.tmod_eq_emod_of_nonneg (by clear * - hsn_bnd; omega)] at hi21
      have hi21_bnd : 0 ≤ i21.val ∧ i21.val < 31 := by clear * - hsn_bnd hi21; omega
      step as ⟨dia, hdia⟩
      have hdia_bnd : 1 ≤ dia.val ∧ dia.val ≤ 31 := by clear * - hi21_bnd hdia; omega
      have hm_cast := cast_i64_u32 mes (by omega) (by omega)
      have hd_cast := cast_i64_u32 dia (by omega) (by omega)
      step*
      simp only [Option.map_some, Option.some.injEq, Prod.mk.injEq]
      rw [i22_post, i23_post, hm_cast, hd_cast]
      have hdia_eq : dia.val = sn.val % 31 + 1 := by rw [hdia, hi21]
      have hsn_eq : sn.val = ep.val + rs.val - 7 * am.val + 114 := by
        rw [hsn, hi20, hi19, hi18]
      have ham_eq : am.val = (cm.val + 11 * ep.val + 22 * rs.val) / 451 := by
        rw [ham, hi17, hi16, hi15, hi14]
      have hrs_eq : rs.val = (32 + 2 * secm4.val + 2 * ad4.val - ep.val - am4.val) % 7 := by
        rw [hrs, hi13, hi12, hi11, hi10, hi9, hi8]
      have hep_eq : ep.val = (19 * cm.val + sec.val - sec4.val - cg.val + 15) % 30 := by
        rw [hep, hi7, hi6, hi5, hi4, hi3]
      have hcg_eq : cg.val = (sec.val - cf.val + 1) / 3 := by rw [hcg, hi2, hi1]
      have hcf_eq : cf.val = (sec.val + 8) / 25 := by rw [hcf, hi]
      rw [hmes, hdia_eq, hsn_eq, ham_eq, hrs_eq, hep_eq, hcg_eq, hcf_eq, had4, ham4, hsec4, hsecm4, hcm, hsec, hasec]
      simp

/-- Limites de componentes retornados por `Formal.Prazos.pascoaGregoriana`. -/
private theorem pascoaGregoriana_bounds {ano a m d : Int}
    (h : Formal.Prazos.pascoaGregoriana ano = some (a, m, d)) :
    1583 ≤ a ∧ a ≤ 4099 ∧ a = ano ∧ (m = 3 ∨ m = 4) ∧ 1 ≤ d ∧ d ≤ 31 := by
  unfold Formal.Prazos.pascoaGregoriana at h
  split at h
  · cases h
  · rename_i hcond
    have ha : 1583 ≤ ano ∧ ano ≤ 4099 := by
      simp only [Bool.or_eq_true, decide_eq_true_eq, not_or, not_lt] at hcond
      omega
    simp only [Option.some.injEq, Prod.mk.injEq] at h
    rcases h with ⟨ha', hm', hd'⟩
    subst ha' hm' hd'
    refine ⟨ha.1, ha.2, rfl, ?_, ?_, ?_⟩ <;> omega

/-- `nucleo_legal::pascoa_dias` coincide com `Formal.Prazos.pascoaDias` para todo `ano : i64`. -/
@[step]
theorem pascoa_dias_spec (ano : Std.I64) :
    pascoa_dias ano ⦃ o =>
      (o.map (·.val)) = Formal.Prazos.pascoaDias ano.val ⦄ := by
  unfold pascoa_dias Formal.Prazos.pascoaDias
  step with pascoa_gregoriana_spec as ⟨ opt, hopt ⟩
  cases opt with
  | none =>
    have hnone : Formal.Prazos.pascoaGregoriana ano.val = none := hopt.symm
    rw [hnone]
    simp
  | some t =>
    rcases t with ⟨a, m, d⟩
    have hsome : Formal.Prazos.pascoaGregoriana ano.val = some (a.val, (m.val : Int), (d.val : Int)) :=
      hopt.symm
    rw [hsome]
    have hb := pascoaGregoriana_bounds hsome
    have hm64 := cast_u32_i64 m
    have hd64 := cast_u32_i64 d
    step as ⟨im, him⟩
    step as ⟨id, hid⟩
    have hm_bnd : 1 ≤ im.val ∧ im.val ≤ 12 := by rw [him, hm64]; omega
    have hd_bnd : 1 ≤ id.val ∧ id.val ≤ 31 := by rw [hid, hd64]; omega
    have ha_bnd : -2 ^ 40 ≤ a.val ∧ a.val ≤ 2 ^ 40 := by omega
    step with dias_spec as ⟨i2, hi2⟩
    simp only [Option.map_some, Option.some.injEq]
    rw [hi2, him, hid, hm64, hd64]

/-- Para qualquer ano gregoriano em `1583..=4099`, `pascoa_dias` devolve um domingo (`diaSemana = 6`). -/
theorem pascoa_dias_domingo (ano : Std.I64) (hlo : 1583 ≤ ano.val) (hhi : ano.val ≤ 4099) :
    pascoa_dias ano ⦃ o => ∃ p, o = some p ∧ Formal.Nucleo.diaSemana p.val = 6 ⦄ := by
  apply Std.WP.spec_mono (pascoa_dias_spec ano)
  intro o ho
  have hcond : (ano.val < 1583 || ano.val > 4099) = false := by
    simp [show ¬ ano.val < 1583 by omega, show ¬ ano.val > 4099 by omega]
  unfold Formal.Prazos.pascoaDias Formal.Prazos.pascoaGregoriana at ho
  simp only [hcond, Bool.false_eq_true, ↓reduceIte] at ho
  cases o with
  | none => simp at ho
  | some p =>
    refine ⟨p, rfl, ?_⟩
    simp only [Option.map_some, Option.some.injEq] at ho
    rw [ho]
    clear ho
    let cm := ano.val % 19
    let sec := ano.val / 100
    let asec := ano.val % 100
    let s4 := sec / 4
    let c := sec % 4
    let cf := (sec + 8) / 25
    let cg := (sec - cf + 1) / 3
    let ep := (19 * cm + sec - s4 - cg + 15) % 30
    let q := asec / 4
    let r := asec % 4
    let rs := (32 + 2 * c + 2 * q - ep - r) % 7
    let am := (cm + 11 * ep + 22 * rs) / 451
    let sn := ep + rs - 7 * am + 114
    let mes := sn / 31
    let dia := (sn % 31) + 1
    change Formal.Nucleo.diaSemana (Formal.Nucleo.diasNucleo ano.val mes dia) = 6
    have hc_bnd : 0 ≤ c ∧ c < 4 := by clear * -; omega
    have hq_bnd : 0 ≤ q ∧ q < 25 := by clear * - hlo hhi; omega
    have hr_bnd : 0 ≤ r ∧ r < 4 := by clear * -; omega
    have hep_bnd : 0 ≤ ep ∧ ep < 30 := by
      have hcm : 0 ≤ cm ∧ cm < 19 := by clear * -; omega
      have hsec : 15 ≤ sec ∧ sec ≤ 40 := by clear * - hlo hhi; omega
      have hs4 : 3 ≤ s4 ∧ s4 ≤ 10 := by clear * - hsec; omega
      have hcf : 0 ≤ cf ∧ cf ≤ 1 := by clear * - hsec; omega
      have hcg : 5 ≤ cg ∧ cg ≤ 13 := by clear * - hsec hcf; omega
      clear * - hcm hsec hs4 hcg
      omega
    have hrs_bnd : 0 ≤ rs ∧ rs < 7 := by clear * - hc_bnd hq_bnd hr_bnd hep_bnd; omega
    have ham_bnd : 0 ≤ am ∧ am ≤ 1 := by
      have hcm : 0 ≤ cm ∧ cm < 19 := by clear * -; omega
      clear * - hcm hep_bnd hrs_bnd; omega
    have hsn_bnd : 107 ≤ sn ∧ sn ≤ 149 := by clear * - hep_bnd hrs_bnd ham_bnd; omega
    have hmes : mes = 3 ∨ mes = 4 := by clear * - hsn_bnd; omega
    have hdias_eq : Formal.Nucleo.diasNucleo ano.val mes dia =
        Formal.Nucleo.diasNucleo ano.val 3 1 + (sn - 93) := by
      unfold Formal.Nucleo.diasNucleo
      have hm2 : ¬ mes ≤ 2 := by clear * - hmes; omega
      have h32 : ¬ (3 : Int) ≤ 2 := by omega
      simp only [hm2, h32, ↓reduceIte]
      rcases hmes with hm3 | hm4
      · have : dia = sn - 92 := by clear * - hsn_bnd hm3; omega
        simp [hm3, this]; omega
      · have : dia = sn - 123 := by clear * - hsn_bnd hm4; omega
        simp [hm4, this]; omega
    have hano_eq : ano.val = 400 * s4 + (100 * c + asec) := by clear * - hlo hhi; omega
    have hasec_bnd : 0 ≤ asec ∧ asec < 100 := by clear * -; omega
    have hdias31 : Formal.Nucleo.diasNucleo ano.val 3 1 =
        s4 * 146097 + (100 * c + asec) * 365 +
        (100 * c + asec) / 4 - (100 * c + asec) / 100 - 719468 := by
      unfold Formal.Nucleo.diasNucleo
      have h32 : ¬ (3 : Int) ≤ 2 := by omega
      simp only [h32, ↓reduceIte]
      have hera : ano.val.ediv 400 = s4 := by
        show ano.val / 400 = s4; clear * - hano_eq hc_bnd hasec_bnd; omega
      have hyoe : ano.val - s4 * 400 = 100 * c + asec := by
        clear * - hano_eq; omega
      rw [hera, hyoe]
      have hmp : ((3 : Int) + 9) % 12 = 0 := by decide
      rw [hmp]
      omega
    have hdiv4 : (100 * c + asec) / 4 = 25 * c + q := by clear * - hasec_bnd; omega
    have hdiv100 : (100 * c + asec) / 100 = c := by clear * - hasec_bnd; omega
    have hasec_eq : asec = 4 * q + r := by clear * -; omega
    have hmod7 : (ep + rs) % 7 = (32 + 2 * c + 2 * q - r) % 7 := by
      have hnn : 0 ≤ 32 + 2 * c + 2 * q - ep - r := by
        clear * - hc_bnd hq_bnd hr_bnd hep_bnd; omega
      have h1 : rs = (32 + 2 * c + 2 * q - ep - r) % 7 := rfl
      clear * - hnn h1
      omega
    have hsoma : sn - 93 = ep + rs - 7 * am + 21 := by clear * -; omega
    have hdiv_ep : ep + rs = 7 * ((ep + rs) / 7) +
        ((32 + 2 * c + 2 * q - r) - 7 * ((32 + 2 * c + 2 * q - r) / 7)) := by
      have h1 : (ep + rs) = 7 * ((ep + rs) / 7) + (ep + rs) % 7 := by clear * -; omega
      have h2 : (32 + 2 * c + 2 * q - r) % 7 =
          (32 + 2 * c + 2 * q - r) - 7 * ((32 + 2 * c + 2 * q - r) / 7) := by clear * -; omega
      conv_lhs => rw [h1]
      rw [hmod7, h2]
    unfold Formal.Nucleo.diaSemana
    rw [hdias_eq, hdias31, hdiv4, hdiv100, hasec_eq, hsoma, hdiv_ep]
    have hmul7 :
        s4 * 146097 + (100 * c + (4 * q + r)) * 365 + (25 * c + q) - c - 719468 +
          (7 * ((ep + rs) / 7) + (32 + 2 * c + 2 * q - r - 7 * ((32 + 2 * c + 2 * q - r) / 7)) - 7 * am + 21) + 3 =
        7 * (s4 * 20871 + 5218 * c + 209 * q + 52 * r + (ep + rs) / 7 -
              (32 + 2 * c + 2 * q - r) / 7 - am - 102774) + 6 := by
      ring
    rw [hmul7]
    rw [show ∀ x : Int, x.emod 7 = x % 7 from fun _ => rfl]
    rw [Int.mul_add_emod_self_left]
    decide

/-- `nucleo_legal::md_le` coincide com `Formal.Prazos.mdLe`. -/
@[step]
theorem md_le_spec (m1 d1 m2 d2 : Std.U32) :
    md_le m1 d1 m2 d2 ⦃ b =>
      b = Formal.Prazos.mdLe (m1.val : Int) (d1.val : Int) (m2.val : Int) (d2.val : Int) ⦄ := by
  unfold md_le Formal.Prazos.mdLe
  step*

/-- `nucleo_legal::intervalo_anual_contem` coincide com `Formal.Prazos.intervaloAnualContem`. -/
@[step]
theorem intervalo_anual_contem_spec (im id fm fd m d : Std.U32) :
    intervalo_anual_contem im id fm fd m d ⦃ b =>
      b = Formal.Prazos.intervaloAnualContem
        (im.val : Int) (id.val : Int) (fm.val : Int) (fd.val : Int) (m.val : Int) (d.val : Int) ⦄ := by
  unfold intervalo_anual_contem Formal.Prazos.intervaloAnualContem
  step with md_le_spec as ⟨ b, hb ⟩
  subst hb
  cases h : Formal.Prazos.mdLe (im.val : Int) (id.val : Int) (fm.val : Int) (fd.val : Int)
  · simp only [↓reduceIte, Bool.false_eq_true]
    step with md_le_spec as ⟨ b1, hb1 ⟩
    subst hb1
    cases h1 : Formal.Prazos.mdLe (im.val : Int) (id.val : Int) (m.val : Int) (d.val : Int)
    · simp only [↓reduceIte, Bool.false_eq_true, Bool.false_or]
      step with md_le_spec as ⟨ b2, hb2 ⟩
      exact hb2
    · simp
  · simp only [↓reduceIte]
    step with md_le_spec as ⟨ b1, hb1 ⟩
    subst hb1
    cases h1 : Formal.Prazos.mdLe (im.val : Int) (id.val : Int) (m.val : Int) (d.val : Int)
    · simp
    · simp only [↓reduceIte, Bool.true_and]
      step with md_le_spec as ⟨ b2, hb2 ⟩
      exact hb2

def regraVal : RegraCalendarioPura → Formal.Prazos.RegraCalendarioPura
  | .DataFixa m d => .dataFixa (m.val : Int) (d.val : Int)
  | .DataUnica a m d => .dataUnica a.val (m.val : Int) (d.val : Int)
  | .MovelPascoa desl => .movelPascoa desl.val
  | .MovelPascoaIntervalo dIni dFim => .movelPascoaIntervalo dIni.val dFim.val
  | .IntervaloAnual im id fm fd => .intervaloAnual (im.val : Int) (id.val : Int) (fm.val : Int) (fd.val : Int)

private theorem pascoaDias_bounds {ano p : Int} (h : Formal.Prazos.pascoaDias ano = some p) :
    -2 ^ 20 ≤ p ∧ p ≤ 2 ^ 20 := by
  unfold Formal.Prazos.pascoaDias at h
  cases hp : Formal.Prazos.pascoaGregoriana ano with
  | none => rw [hp] at h; cases h
  | some t =>
    rcases t with ⟨a, m, d⟩
    rw [hp] at h
    simp only [Option.some.injEq] at h
    subst h
    have hb := pascoaGregoriana_bounds hp
    unfold Formal.Nucleo.diasNucleo
    have hera : a.ediv 400 = a / 400 := rfl
    have hm2 : ¬ m ≤ 2 := by omega
    simp only [hm2, ↓reduceIte, hera]
    omega

/-- `nucleo_legal::regra_aplica_em` coincide com `Formal.Prazos.regraAplicaEm` para
toda regra e qualquer data `(ano, mes, dia, z)`. -/
@[step]
theorem regra_aplica_em_spec (regra : RegraCalendarioPura) (ano : Std.I64)
    (mes dia : Std.U32) (z : Std.I64) :
    regra_aplica_em regra ano mes dia z ⦃ b =>
      b = Formal.Prazos.regraAplicaEm (regraVal regra) ano.val (mes.val : Int) (dia.val : Int) z.val ⦄ := by
  unfold regra_aplica_em
  cases regra with
  | DataFixa m d =>
    simp only [regraVal, Formal.Prazos.regraAplicaEm]
    step*
  | DataUnica a m d =>
    simp only [regraVal, Formal.Prazos.regraAplicaEm]
    step*
  | MovelPascoa desl =>
    simp only [regraVal, Formal.Prazos.regraAplicaEm]
    step with pascoa_dias_spec as ⟨ opt, hopt ⟩
    cases opt with
    | none =>
      have hnone : Formal.Prazos.pascoaDias ano.val = none := hopt.symm
      rw [hnone]; simp
    | some pascoa =>
      have hsome : Formal.Prazos.pascoaDias ano.val = some pascoa.val := hopt.symm
      rw [hsome]
      have hb := pascoaDias_bounds hsome
      have hi : (Std.IScalar.cast .I64 desl).val = desl.val := by scalar_tac
      step*
  | MovelPascoaIntervalo dIni dFim =>
    simp only [regraVal, Formal.Prazos.regraAplicaEm]
    step with pascoa_dias_spec as ⟨ opt, hopt ⟩
    cases opt with
    | none =>
      have hnone : Formal.Prazos.pascoaDias ano.val = none := hopt.symm
      rw [hnone]; simp
    | some pascoa =>
      have hsome : Formal.Prazos.pascoaDias ano.val = some pascoa.val := hopt.symm
      rw [hsome]
      have hb := pascoaDias_bounds hsome
      have hi1 : (Std.IScalar.cast .I64 dIni).val = dIni.val := by scalar_tac
      have hi2 : (Std.IScalar.cast .I64 dFim).val = dFim.val := by scalar_tac
      step*
      · rw [Bool.eq_iff_iff]; simp only [Bool.and_eq_true, decide_eq_true_eq]; scalar_tac
  | IntervaloAnual im id fm fd =>
    simp only [regraVal, Formal.Prazos.regraAplicaEm]
    step with intervalo_anual_contem_spec as ⟨ b, hb ⟩
    exact hb

/-- Predicado de pertinência em `nao_uteis : Slice Std.I64`. -/
def naoUtilLista (nao_uteis : Slice Std.I64) (z : Int) : Bool :=
  (nao_uteis.val.map (·.val)).contains z

private theorem contains_iff_exists_getElem (l : List Std.I64) (z : Int) :
    (l.map (·.val)).contains z = decide (∃ j : Nat, ∃ hj : j < l.length, (l[j]'hj).val = z) := by
  rw [Bool.eq_iff_iff, decide_eq_true_eq, List.contains_iff_mem, List.mem_map]
  constructor
  · rintro ⟨x, hx, hxz⟩
    rcases List.mem_iff_getElem.mp hx with ⟨j, hj, hxj⟩
    exact ⟨j, hj, by rw [hxj]; exact hxz⟩
  · rintro ⟨j, hj, hjz⟩
    exact ⟨l[j]'hj, List.getElem_mem hj, hjz⟩

/-- `nucleo_legal::contem_dia` decide `naoUtilLista nao_uteis z.val` para todo slice e `z : i64`. -/
@[step]
theorem contem_dia_spec (nao_uteis : Slice Std.I64) (z : Std.I64) :
    contem_dia nao_uteis z ⦃ b => b = naoUtilLista nao_uteis z.val ⦄ := by
  unfold contem_dia contem_dia_loop naoUtilLista
  rw [contains_iff_exists_getElem]
  let inv : Std.Usize → Prop := fun i =>
    i.val ≤ nao_uteis.length ∧
    ∀ j (hj : j < nao_uteis.length), j < i.val → (nao_uteis.val[j]'hj).val ≠ z.val
  let post : Bool → Prop := fun b =>
    b = decide (∃ j : Nat, ∃ hj : j < nao_uteis.length, (nao_uteis.val[j]'hj).val = z.val)
  apply loop.spec_decr_nat (fun i => nao_uteis.length - i.val) inv post
  · intro i ⟨hi, hprev⟩
    unfold contem_dia_loop.body
    by_cases hlt : i.val < nao_uteis.length
    · have hlt' : i < Slice.len nao_uteis := by scalar_tac
      simp only [hlt', ite_true]
      have hlen_bound := nao_uteis.property
      step with Slice.index_usize_spec as ⟨ elem, helem ⟩
      by_cases heq : elem.val = z.val
      · have heq' : elem = z := by scalar_tac
        simp only [heq', ite_true, Std.WP.spec_ok]
        dsimp only [post]
        refine Eq.symm (decide_eq_true ⟨i.val, hlt, ?_⟩)
        rw [← helem]
        exact heq
      · have heq' : ¬ elem = z := by scalar_tac
        simp only [heq', ite_false]
        step*
        refine ⟨⟨by omega, fun j hj hjl => ?_⟩, by omega⟩
        by_cases hji : j = i.val
        · subst hji; rw [← helem]; exact heq
        · exact hprev j hj (by omega)
    · have hge' : ¬ i < Slice.len nao_uteis := by scalar_tac
      simp only [hge', ite_false, Std.WP.spec_ok]
      dsimp only [post]
      have heq_len : i.val = nao_uteis.length := by omega
      apply Eq.symm
      rw [decide_eq_false_iff_not]
      rintro ⟨j, hj, hjz⟩
      exact hprev j hj (by omega) hjz
  · exact ⟨by scalar_tac, fun j _ hj => by scalar_tac⟩

/-- `nucleo_legal::dia_util_lista` coincide com `Formal.Prazos.diaUtilCalendario (naoUtilLista nao_uteis)`
para `z ≤ i64::MAX - 3`. -/
@[step]
theorem dia_util_lista_spec (nao_uteis : Slice Std.I64) (z : Std.I64)
    (hz : z.val + 3 ≤ Std.I64.max) :
    dia_util_lista nao_uteis z ⦃ b =>
      b = Formal.Prazos.diaUtilCalendario (naoUtilLista nao_uteis) z.val ⦄ := by
  unfold dia_util_lista Formal.Prazos.diaUtilCalendario
  step with dia_semana_spec as ⟨ w, hw ⟩
  by_cases h5 : w.val = 5
  · have h5' : ¬ w != 5#i64 := by scalar_tac
    simp only [h5']
    have hds5 : Formal.Nucleo.diaSemana z.val = 5 := by omega
    simp [hds5]
  · have h5' : w != 5#i64 := by scalar_tac
    simp only [h5', ite_true]
    have hds5 : (Formal.Nucleo.diaSemana z.val == 5) = false := by
      rw [beq_eq_false_iff_ne]; omega
    by_cases h6 : w.val = 6
    · have h6' : ¬ w != 6#i64 := by scalar_tac
      simp only [h6']
      have hds6 : Formal.Nucleo.diaSemana z.val = 6 := by omega
      simp [hds6]
    · have h6' : w != 6#i64 := by scalar_tac
      simp only [h6', ite_true]
      have hds6 : (Formal.Nucleo.diaSemana z.val == 6) = false := by
        rw [beq_eq_false_iff_ne]; omega
      step with contem_dia_spec as ⟨ c, hc ⟩
      simp [hds5, hds6, hc]

private theorem proximoUtil_le (util : Int → Bool) (z : Int) (fuel : Nat) :
    Formal.Prazos.proximoUtil util z fuel ≤ z + fuel := by
  induction fuel generalizing z with
  | zero => simp [Formal.Prazos.proximoUtil]
  | succ f ih =>
    simp only [Formal.Prazos.proximoUtil]
    split
    · omega
    · have h := ih (z + 1)
      omega

/-- `nucleo_legal::proximo_util_lista` coincide com `Formal.Prazos.proximoUtil (naoUtilLista nao_uteis)`
sem overflow quando `z` cabe em `i64` com folga de `janela + 3` dias. -/
@[step]
theorem proximo_util_lista_spec (nao_uteis : Slice Std.I64) (z : Std.I64) (janela : Std.U32)
    (hlo : Std.I64.min ≤ z.val)
    (hhi : z.val + (janela.val : Int) + 3 ≤ Std.I64.max) :
    proximo_util_lista nao_uteis z janela ⦃ r =>
      r.val = Formal.Prazos.proximoUtil
        (Formal.Prazos.diaUtilCalendario (naoUtilLista nao_uteis)) z.val janela.val ⦄ := by
  unfold proximo_util_lista proximo_util_lista_loop
  let util := naoUtilLista nao_uteis
  let inv : Std.I64 × Std.U32 → Prop := fun (cur, rest) =>
    Std.I64.min ≤ cur.val ∧
    cur.val + (rest.val : Int) + 3 ≤ Std.I64.max ∧
    Formal.Prazos.proximoUtil (Formal.Prazos.diaUtilCalendario util) cur.val rest.val =
      Formal.Prazos.proximoUtil (Formal.Prazos.diaUtilCalendario util) z.val janela.val
  let post : Std.I64 → Prop := fun r =>
    r.val = Formal.Prazos.proximoUtil (Formal.Prazos.diaUtilCalendario util) z.val janela.val
  apply loop.spec_decr_nat (fun p => p.2.val) inv post
  · intro ⟨cur, rest⟩ ⟨hcur_lo, hcur_hi, hcur_eq⟩
    unfold proximo_util_lista_loop.body
    by_cases hpos : rest.val > 0
    · have hpos' : rest > 0#u32 := by scalar_tac
      simp only [hpos', ite_true]
      step with dia_util_lista_spec as ⟨ du, hdu ⟩
      cases hdu_val : Formal.Prazos.diaUtilCalendario util cur.val
      · have hdu' : du = false := by rw [hdu, hdu_val]
        simp only [hdu', Bool.false_eq_true, ite_false]
        step*
        refine ⟨⟨by omega, by omega, ?_⟩, by omega⟩
        have hrest_eq : rest.val = rest1.val + 1 := by omega
        have heq_step : Formal.Prazos.proximoUtil (Formal.Prazos.diaUtilCalendario util) cur.val rest.val =
            Formal.Prazos.proximoUtil (Formal.Prazos.diaUtilCalendario util) (cur.val + 1) rest1.val := by
          rw [hrest_eq]
          simp [Formal.Prazos.proximoUtil, hdu_val]
        rw [← hcur_eq, heq_step, cur1_post]
      · have hdu' : du = true := by rw [hdu, hdu_val]
        simp only [hdu', ite_true, Std.WP.spec_ok]
        dsimp only [post]
        have hk : ∃ k, rest.val = k + 1 := ⟨rest.val - 1, by omega⟩
        rcases hk with ⟨k, hk⟩
        rw [← hcur_eq, hk]
        simp [Formal.Prazos.proximoUtil, hdu_val]
    · have hpos' : ¬ rest > 0#u32 := by scalar_tac
      simp only [hpos', ite_false, Std.WP.spec_ok]
      dsimp only [post]
      have hr0 : rest.val = 0 := by omega
      rw [← hcur_eq, hr0]
      simp [Formal.Prazos.proximoUtil]
  · exact ⟨hlo, hhi, rfl⟩

/-- `nucleo_legal::avancar_uteis_lista` coincide com `Formal.Prazos.avancarUteis`
sem overflow quando `comeco + n * (janela + 1) + 3` cabe em `i64`. -/
@[step]
theorem avancar_uteis_spec (nao_uteis : Slice Std.I64) (janela : Std.U32)
    (comeco : Std.I64) (n : Std.U32)
    (hlo : Std.I64.min ≤ comeco.val)
    (hhi : comeco.val + (n.val : Int) * ((janela.val : Int) + 1) + 3 ≤ Std.I64.max) :
    avancar_uteis_lista nao_uteis janela comeco n ⦃ r =>
      r.val = Formal.Prazos.avancarUteis
        (Formal.Prazos.diaUtilCalendario (naoUtilLista nao_uteis)) janela.val comeco.val n.val ⦄ := by
  unfold avancar_uteis_lista avancar_uteis_lista_loop
  let util := Formal.Prazos.diaUtilCalendario (naoUtilLista nao_uteis)
  let inv : Std.I64 × Std.U32 → Prop := fun (cur, i) =>
    i.val ≤ n.val ∧
    Std.I64.min ≤ cur.val ∧
    cur.val + ((n.val : Int) - (i.val : Int)) * ((janela.val : Int) + 1) + 3 ≤ Std.I64.max ∧
    Formal.Prazos.avancarUteis util janela.val cur.val (n.val - i.val) =
      Formal.Prazos.avancarUteis util janela.val comeco.val n.val
  let post : Std.I64 → Prop := fun r =>
    r.val = Formal.Prazos.avancarUteis util janela.val comeco.val n.val
  apply loop.spec_decr_nat (fun p => n.val - p.2.val) inv post
  · intro ⟨cur, i⟩ ⟨hi_le, hcur_lo, hcur_hi, hcur_eq⟩
    unfold avancar_uteis_lista_loop.body
    by_cases hlt : i.val < n.val
    · have hlt' : i < n := by scalar_tac
      simp only [hlt', ite_true]
      have hrem_pos : 1 ≤ (n.val : Int) - (i.val : Int) := by omega
      have hmul_ge : ((janela.val : Int) + 1) ≤
          ((n.val : Int) - (i.val : Int)) * ((janela.val : Int) + 1) := by
        nlinarith
      have hmul_rem : ((n.val : Int) - (i.val : Int)) * ((janela.val : Int) + 1) =
          ((janela.val : Int) + 1) +
            ((n.val : Int) - ((i.val : Int) + 1)) * ((janela.val : Int) + 1) := by
        ring
      step as ⟨i1, hi1⟩
      step with proximo_util_lista_spec as ⟨cur1, hcur1⟩
      have hcur1' : cur1.val = Formal.Prazos.proximoUtil util (cur.val + 1) janela.val := by
        rw [hi1] at hcur1; exact hcur1
      have hge := Formal.Prazos.proximoUtil_ge util (cur.val + 1) janela.val
      have hle := proximoUtil_le util (cur.val + 1) janela.val
      step as ⟨i2, hi2⟩
      have hl : ((n.val : Int) - (i2.val : Int)) * ((janela.val : Int) + 1) =
          ((n.val : Int) - ((i.val : Int) + 1)) * ((janela.val : Int) + 1) := by
        rw [hi2]; simp
      refine ⟨⟨by omega, by omega, by rw [hl, hcur1']; omega, ?_⟩, by omega⟩
      have hstep1 : Formal.Prazos.avancarUteis util janela.val cur.val 1 = cur1.val := by
        simp [Formal.Prazos.avancarUteis, hcur1']
      have hadd := Formal.Prazos.avancarUteis_add util janela.val cur.val 1 (n.val - (i.val + 1))
      have hexp : 1 + (n.val - (i.val + 1)) = n.val - i.val := by omega
      rw [hi2, ← hcur_eq, ← hexp, ← hadd, hstep1]
    · have hlt' : ¬ i < n := by scalar_tac
      simp only [hlt', ite_false, Std.WP.spec_ok]
      dsimp only [post]
      have heq : i.val = n.val := by omega
      rw [← hcur_eq, heq, Nat.sub_self]
      rfl
  · exact ⟨by scalar_tac, hlo, by simpa using hhi, by simp⟩

/-- `nucleo_legal::vencimento_uteis_cpc_lista` coincide com `Formal.Prazos.vencimentoUteisCpc`
sem overflow quando `comeco + (n + 1) * (janela + 1) + 3` cabe em `i64`. -/
@[step]
theorem vencimento_uteis_cpc_spec (nao_uteis : Slice Std.I64) (janela : Std.U32)
    (comeco : Std.I64) (n : Std.U32)
    (hlo : Std.I64.min ≤ comeco.val)
    (hhi : comeco.val + ((n.val : Int) + 1) * ((janela.val : Int) + 1) + 3 ≤ Std.I64.max) :
    vencimento_uteis_cpc_lista nao_uteis janela comeco n ⦃ r =>
      r.val = Formal.Prazos.vencimentoUteisCpc
        (Formal.Prazos.diaUtilCalendario (naoUtilLista nao_uteis)) janela.val comeco.val n.val ⦄ := by
  unfold vencimento_uteis_cpc_lista Formal.Prazos.vencimentoUteisCpc Formal.Prazos.diaComecoEfetivo
  have hmul_ge : (janela.val : Int) + 1 ≤
      ((n.val : Int) + 1) * ((janela.val : Int) + 1) := by
    nlinarith
  step with proximo_util_lista_spec as ⟨ ce, hce ⟩
  have hge := Formal.Prazos.proximoUtil_ge
    (Formal.Prazos.diaUtilCalendario (naoUtilLista nao_uteis)) comeco.val janela.val
  have hle := proximoUtil_le
    (Formal.Prazos.diaUtilCalendario (naoUtilLista nao_uteis)) comeco.val janela.val
  have hexp : ((n.val : Int) + 1) * ((janela.val : Int) + 1) =
      ((janela.val : Int) + 1) + (n.val : Int) * ((janela.val : Int) + 1) := by
    ring
  step with avancar_uteis_spec as ⟨ venc, hvenc ⟩
  rw [hvenc, hce]

/-- `nucleo_legal::vencimento_corridos_prorrogado_lista` coincide com
`Formal.Prazos.vencimentoCorridosProrrogado` sem overflow quando `comeco + 2 * janela + n + 3`
cabe em `i64`. -/
@[step]
theorem vencimento_corridos_prorrogado_spec (nao_uteis : Slice Std.I64) (janela : Std.U32)
    (comeco : Std.I64) (n : Std.U32)
    (hlo : Std.I64.min ≤ comeco.val)
    (hhi : comeco.val + 2 * (janela.val : Int) + (n.val : Int) + 3 ≤ Std.I64.max) :
    vencimento_corridos_prorrogado_lista nao_uteis janela comeco n ⦃ r =>
      r.val = Formal.Prazos.vencimentoCorridosProrrogado
        (Formal.Prazos.diaUtilCalendario (naoUtilLista nao_uteis)) janela.val comeco.val n.val ⦄ := by
  unfold vencimento_corridos_prorrogado_lista Formal.Prazos.vencimentoCorridosProrrogado
    Formal.Prazos.diaComecoEfetivo
  step with proximo_util_lista_spec as ⟨ ce, hce ⟩
  have hn64 := cast_u32_i64 n
  have hge := Formal.Prazos.proximoUtil_ge
    (Formal.Prazos.diaUtilCalendario (naoUtilLista nao_uteis)) comeco.val janela.val
  have hle := proximoUtil_le
    (Formal.Prazos.diaUtilCalendario (naoUtilLista nao_uteis)) comeco.val janela.val
  step as ⟨i, hi⟩
  step as ⟨i1, hi1⟩
  step with proximo_util_lista_spec as ⟨r, hr⟩
  rw [hr, hi1, hi, hce, hn64]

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
