import Init.Omega
import Lean.Elab.Tactic.Decide
import Formal.Auditoria
import Formal.Cond
import Formal.Nucleo
import Formal.ReformaTributaria

namespace Formal.IdaEVolta

open Formal.Cond
open Formal.Nucleo
open Formal.ReformaTributaria

/-! ## Núcleo finitário de condições sobre `FatoTransicao` e equivalência extensional decidível -/

inductive CampoFato where
  | tributo
  | ano
  | combustivel
  deriving DecidableEq

inductive ExprFato where
  | campo (c : CampoFato)
  | constante (v : Valor)
  deriving DecidableEq

inductive CondFato where
  | verdadeiro
  | falso
  | cmp (op : Op) (esq dir : ExprFato)
  | e (esq dir : CondFato)
  | ou (esq dir : CondFato)
  | nao (sub : CondFato)
  deriving DecidableEq

def campoFatoParaCampo : CampoFato → Campo FatoTransicao
  | .tributo => campoTributo
  | .ano => campoAno
  | .combustivel => campoCombustivel

def exprFatoParaExpr : ExprFato → Expr FatoTransicao
  | .campo c => .campo (campoFatoParaCampo c)
  | .constante v => .constante v

def condFatoParaCond : CondFato → Cond FatoTransicao
  | .verdadeiro => .verdadeiro
  | .falso => .falso
  | .cmp op esq dir => .cmp op (exprFatoParaExpr esq) (exprFatoParaExpr dir)
  | .e esq dir => .e (condFatoParaCond esq) (condFatoParaCond dir)
  | .ou esq dir => .ou (condFatoParaCond esq) (condFatoParaCond dir)
  | .nao sub => .nao (condFatoParaCond sub)

def lerCampoFato : CampoFato → FatoTransicao → Valor
  | .tributo, x => tributoValor x.tributo
  | .ano, x => .inteiro x.ano
  | .combustivel, x => .booleano x.combustivelRegimeEspecifico

def denotaExprFato : ExprFato → FatoTransicao → Valor
  | .campo c, x => lerCampoFato c x
  | .constante v, _ => v

def denotaFato : CondFato → FatoTransicao → Bool
  | .verdadeiro, _ => true
  | .falso, _ => false
  | .cmp op esq dir, x => cmpValor op (denotaExprFato esq x) (denotaExprFato dir x)
  | .e esq dir, x => denotaFato esq x && denotaFato dir x
  | .ou esq dir, x => denotaFato esq x || denotaFato dir x
  | .nao sub, x => !denotaFato sub x

theorem denota_condFatoParaCond (c : CondFato) (x : FatoTransicao) :
    denota (condFatoParaCond c) x = denotaFato c x := by
  induction c with
  | verdadeiro => rfl
  | falso => rfl
  | cmp op esq dir =>
    cases esq <;> cases dir
    · rename_i c1 c2
      cases c1 <;> cases c2 <;> rfl
    · rename_i c1 v2
      cases c1 <;> rfl
    · rename_i v1 c2
      cases c2 <;> rfl
    · rfl
  | e a b iha ihb => simp [condFatoParaCond, denota, denotaFato, iha, ihb]
  | ou a b iha ihb => simp [condFatoParaCond, denota, denotaFato, iha, ihb]
  | nao a iha => simp [condFatoParaCond, denota, denotaFato, iha]

def exprConstsInt : ExprFato → List Int
  | .constante (.inteiro k) => [k]
  | _ => []

def condConstsInt : CondFato → List Int
  | .verdadeiro => []
  | .falso => []
  | .cmp _ esq dir => exprConstsInt esq ++ exprConstsInt dir
  | .e a b => condConstsInt a ++ condConstsInt b
  | .ou a b => condConstsInt a ++ condConstsInt b
  | .nao a => condConstsInt a

def pontosAno (ks : List Int) : List Int :=
  0 :: ks ++ ks.map (· - 1) ++ ks.map (· + 1)

private def minLista (d : Int) : List Int → Int
  | [] => d
  | x :: xs => min x (minLista x xs)

private def maxLista (d : Int) : List Int → Int
  | [] => d
  | x :: xs => max x (maxLista x xs)

private theorem minLista_mem (d : Int) (xs : List Int) (h : xs ≠ []) :
    minLista d xs ∈ xs := by
  induction xs generalizing d with
  | nil => contradiction
  | cons y ys ih =>
    cases ys with
    | nil => simp [minLista]
    | cons z zs =>
      change min y (minLista y (z :: zs)) ∈ y :: z :: zs
      rcases Int.le_total y (minLista y (z :: zs)) with hle | hle
      · rw [Int.min_eq_left hle]; exact List.mem_cons_self
      · rw [Int.min_eq_right hle]
        exact List.mem_cons_of_mem y (ih y (by simp))

private theorem minLista_le (d : Int) (xs : List Int) :
    ∀ x ∈ xs, minLista d xs ≤ x := by
  induction xs generalizing d with
  | nil => intro x hx; cases hx
  | cons y ys ih =>
    intro x hx
    change min y (minLista y ys) ≤ x
    rcases List.mem_cons.mp hx with rfl | hmem
    · exact Int.min_le_left _ _
    · exact Int.le_trans (Int.min_le_right _ _) (ih y x hmem)

private theorem maxLista_mem (d : Int) (xs : List Int) (h : xs ≠ []) :
    maxLista d xs ∈ xs := by
  induction xs generalizing d with
  | nil => contradiction
  | cons y ys ih =>
    cases ys with
    | nil => simp [maxLista]
    | cons z zs =>
      change max y (maxLista y (z :: zs)) ∈ y :: z :: zs
      rcases Int.le_total (maxLista y (z :: zs)) y with hle | hle
      · rw [Int.max_eq_left hle]; exact List.mem_cons_self
      · rw [Int.max_eq_right hle]
        exact List.mem_cons_of_mem y (ih y (by simp))

private theorem le_maxLista (d : Int) (xs : List Int) :
    ∀ x ∈ xs, x ≤ maxLista d xs := by
  induction xs generalizing d with
  | nil => intro x hx; cases hx
  | cons y ys ih =>
    intro x hx
    change x ≤ max y (maxLista y ys)
    rcases List.mem_cons.mp hx with rfl | hmem
    · exact Int.le_max_left _ _
    · exact Int.le_trans (ih y x hmem) (Int.le_max_right _ _)

def representanteAno (ks : List Int) (a : Int) : Int :=
  if a ∈ ks then a
  else
    match ks.filter (fun k => decide (k < a)) with
    | x :: xs => maxLista 0 (x :: xs) + 1
    | [] =>
      match ks with
      | [] => 0
      | y :: ys => minLista 0 (y :: ys) - 1

private theorem representanteAno_mem_pontos (ks : List Int) (a : Int) :
    representanteAno ks a ∈ pontosAno ks := by
  unfold representanteAno pontosAno
  by_cases hmem : a ∈ ks
  · simp [hmem]
  · simp only [hmem, ↓reduceIte]
    cases hfil : ks.filter (fun k => decide (k < a)) with
    | cons x xs =>
      have hmemMax : maxLista 0 (x :: xs) ∈ x :: xs := maxLista_mem 0 (x :: xs) (by simp)
      have hfilMem : maxLista 0 (x :: xs) ∈ ks.filter (fun k => decide (k < a)) := by
        rw [hfil]; exact hmemMax
      have hks : maxLista 0 (x :: xs) ∈ ks := (List.mem_filter.mp hfilMem).1
      have hplus : maxLista 0 (x :: xs) + 1 ∈ ks.map (· + 1) :=
        List.mem_map.mpr ⟨maxLista 0 (x :: xs), hks, rfl⟩
      exact List.mem_cons_of_mem 0 (List.mem_append.mpr (Or.inr hplus))
    | nil =>
      cases hks : ks with
      | nil => exact List.mem_cons_self
      | cons y ys =>
        have hmin : minLista 0 (y :: ys) ∈ y :: ys := minLista_mem 0 (y :: ys) (by simp)
        have hminus : minLista 0 (y :: ys) - 1 ∈ (y :: ys).map (· - 1) :=
          List.mem_map.mpr ⟨minLista 0 (y :: ys), hmin, rfl⟩
        exact List.mem_cons_of_mem 0
          (List.mem_append.mpr (Or.inl (List.mem_append.mpr (Or.inr hminus))))

private theorem representanteAno_preserva_ordem (ks : List Int) (a : Int) :
    ∀ k ∈ ks, (a < k ↔ representanteAno ks a < k) ∧ (a = k ↔ representanteAno ks a = k) := by
  intro k hk
  unfold representanteAno
  by_cases hmem : a ∈ ks
  · simp [hmem]
  · simp only [hmem, ↓reduceIte]
    have hne : a ≠ k := fun h => hmem (h ▸ hk)
    cases hfil : ks.filter (fun z => decide (z < a)) with
    | cons x xs =>
      let m := maxLista 0 (x :: xs)
      have hm_mem : m ∈ ks.filter (fun z => decide (z < a)) := by
        rw [hfil]; exact maxLista_mem 0 (x :: xs) (by simp)
      have hm_lt : m < a := of_decide_eq_true (List.mem_filter.mp hm_mem).2
      rcases Int.lt_trichotomy a k with hak | rfl | hka
      · have hmk : m + 1 < k := by omega
        constructor <;> constructor <;> intro h <;> dsimp only at h ⊢ <;> omega
      · exact absurd rfl hne
      · have hk_fil : k ∈ ks.filter (fun z => decide (z < a)) :=
          List.mem_filter.mpr ⟨hk, decide_eq_true hka⟩
        have hk_le_m : k ≤ m := by
          rw [hfil] at hk_fil
          exact le_maxLista 0 (x :: xs) k hk_fil
        constructor <;> constructor <;> intro h <;> dsimp only at h ⊢ <;> omega
    | nil =>
      have hnotlt : ¬ k < a := by
        intro hlt
        have hk_fil : k ∈ ks.filter (fun z => decide (z < a)) :=
          List.mem_filter.mpr ⟨hk, decide_eq_true hlt⟩
        rw [hfil] at hk_fil
        cases hk_fil
      have hak : a < k := by omega
      cases hks : ks with
      | nil => rw [hks] at hk; cases hk
      | cons y ys =>
        have hk' : k ∈ y :: ys := hks ▸ hk
        have hmin_le : minLista 0 (y :: ys) ≤ k := minLista_le 0 (y :: ys) k hk'
        constructor <;> constructor <;> intro h <;> dsimp only at h ⊢ <;> omega

private theorem cmpValor_congr_ano (t : TributoTransicao) (b : Bool) (a a₀ : Int)
    (ks : List Int)
    (hord : ∀ k ∈ ks, (a < k ↔ a₀ < k) ∧ (a = k ↔ a₀ = k))
    (op : Op) (esq dir : ExprFato)
    (hesq : ∀ k ∈ exprConstsInt esq, k ∈ ks)
    (hdir : ∀ k ∈ exprConstsInt dir, k ∈ ks) :
    cmpValor op (denotaExprFato esq ⟨t, a, b⟩) (denotaExprFato dir ⟨t, a, b⟩) =
      cmpValor op (denotaExprFato esq ⟨t, a₀, b⟩) (denotaExprFato dir ⟨t, a₀, b⟩) := by
  cases esq with
  | campo ce =>
    cases ce with
    | tributo =>
      cases dir with
      | campo cd => cases cd <;> cases op <;> cases t <;> rfl
      | constante vd => cases vd <;> cases op <;> cases t <;> rfl
    | combustivel =>
      cases dir with
      | campo cd => cases cd <;> cases op <;> cases b <;> rfl
      | constante vd => cases vd <;> cases op <;> cases b <;> rfl
    | ano =>
      cases dir with
      | campo cd =>
        cases cd with
        | tributo => cases op <;> cases t <;> rfl
        | combustivel => cases op <;> cases b <;> rfl
        | ano =>
          cases op <;>
            simp only [denotaExprFato, lerCampoFato, cmpValor, valorEq] <;>
            (try rfl) <;>
            rw [Bool.eq_iff_iff] <;>
            simp only [decide_eq_true_eq] <;>
            omega
      | constante vd =>
        cases vd with
        | booleano _ => cases op <;> rfl
        | simbolo _ _ => cases op <;> rfl
        | inteiro k =>
          have hk := hord k (hdir k (by simp [exprConstsInt]))
          cases op <;>
            simp only [denotaExprFato, lerCampoFato, cmpValor, valorEq] <;>
            rw [Bool.eq_iff_iff] <;>
            simp only [Bool.not_eq_true', decide_eq_true_eq, decide_eq_false_iff_not] <;>
            omega
  | constante ve =>
    cases ve with
    | booleano _ =>
      cases dir with
      | campo cd => cases cd <;> cases op <;> cases t <;> cases b <;> rfl
      | constante vd => cases vd <;> cases op <;> rfl
    | simbolo _ _ =>
      cases dir with
      | campo cd => cases cd <;> cases op <;> cases t <;> cases b <;> rfl
      | constante vd => cases vd <;> cases op <;> rfl
    | inteiro k =>
      have hk := hord k (hesq k (by simp [exprConstsInt]))
      cases dir with
      | campo cd =>
        cases cd with
        | tributo => cases op <;> cases t <;> rfl
        | combustivel => cases op <;> cases b <;> rfl
        | ano =>
          cases op <;>
            simp only [denotaExprFato, lerCampoFato, cmpValor, valorEq] <;>
            rw [Bool.eq_iff_iff] <;>
            simp only [Bool.not_eq_true', decide_eq_true_eq, decide_eq_false_iff_not] <;>
            omega
      | constante vd => cases vd <;> cases op <;> rfl

private theorem denotaFato_congr_ano (c : CondFato) (t : TributoTransicao) (b : Bool)
    (a a₀ : Int) (ks : List Int)
    (hsub : ∀ k ∈ condConstsInt c, k ∈ ks)
    (hord : ∀ k ∈ ks, (a < k ↔ a₀ < k) ∧ (a = k ↔ a₀ = k)) :
    denotaFato c ⟨t, a, b⟩ = denotaFato c ⟨t, a₀, b⟩ := by
  induction c with
  | verdadeiro => rfl
  | falso => rfl
  | cmp op esq dir =>
    simp only [denotaFato]
    exact cmpValor_congr_ano t b a a₀ ks hord op esq dir
      (fun k hk => hsub k (List.mem_append.mpr (Or.inl hk)))
      (fun k hk => hsub k (List.mem_append.mpr (Or.inr hk)))
  | e c1 c2 ih1 ih2 =>
    simp only [denotaFato]
    rw [ih1 (fun k hk => hsub k (List.mem_append.mpr (Or.inl hk))),
        ih2 (fun k hk => hsub k (List.mem_append.mpr (Or.inr hk)))]
  | ou c1 c2 ih1 ih2 =>
    simp only [denotaFato]
    rw [ih1 (fun k hk => hsub k (List.mem_append.mpr (Or.inl hk))),
        ih2 (fun k hk => hsub k (List.mem_append.mpr (Or.inr hk)))]
  | nao c1 ih =>
    simp only [denotaFato]
    rw [ih hsub]

def tributosTodos : List TributoTransicao := [.ibsEstadual, .ibsMunicipal, .cbs]
def combustivelTodos : List Bool := [false, true]

def condFatoEquiv (c₁ c₂ : CondFato) : Bool :=
  let pontos := pontosAno (condConstsInt c₁ ++ condConstsInt c₂)
  tributosTodos.all fun t =>
    pontos.all fun a =>
      combustivelTodos.all fun b =>
        denotaFato c₁ ⟨t, a, b⟩ == denotaFato c₂ ⟨t, a, b⟩

/-- Teorema mestre de completude finitária: se `condFatoEquiv c₁ c₂ = true` (verificado por
`decide +kernel` nos pontos representativos), então `denotaFato c₁ x = denotaFato c₂ x` vale
para **todo** `x : FatoTransicao` (todo `t`, todo `b` e **todo `ano : Int`** sem restrição). -/
theorem condFatoEquiv_sound (c₁ c₂ : CondFato) (heq : condFatoEquiv c₁ c₂ = true) :
    ∀ x : FatoTransicao, denotaFato c₁ x = denotaFato c₂ x := by
  rintro ⟨t, a, b⟩
  let ks := condConstsInt c₁ ++ condConstsInt c₂
  let a₀ := representanteAno ks a
  have ha₀ : a₀ ∈ pontosAno ks := representanteAno_mem_pontos ks a
  have hord := representanteAno_preserva_ordem ks a
  have ht : t ∈ tributosTodos := by cases t <;> simp [tributosTodos]
  have hb : b ∈ combustivelTodos := by cases b <;> simp [combustivelTodos]
  dsimp only [condFatoEquiv] at heq
  have h1 := List.all_eq_true.mp heq t ht
  have h2 := List.all_eq_true.mp h1 a₀ ha₀
  have h3 := List.all_eq_true.mp h2 b hb
  have heqA0 : denotaFato c₁ ⟨t, a₀, b⟩ = denotaFato c₂ ⟨t, a₀, b⟩ := beq_iff_eq.mp h3
  have hc1 := denotaFato_congr_ano c₁ t b a a₀ ks
    (fun k hk => List.mem_append.mpr (Or.inl hk)) hord
  have hc2 := denotaFato_congr_ano c₂ t b a a₀ ks
    (fun k hk => List.mem_append.mpr (Or.inr hk)) hord
  rw [hc1, hc2, heqA0]

/-! ## Parser determinístico de português controlado (`results/regras-pt.md` → `CondFato` + `Aliquota`)

Constrói `CondFato` e `Aliquota` exclusivamente a partir dos bytes UTF-8 do texto em
português controlado, sem consultar `regrasTransicaoCond` nem `condTransicao`. -/

private def patSe : List UInt8 := "Se ".toByteArray.data.toList
private def patEntao : List UInt8 := ", então aplica-se ".toByteArray.data.toList
private def patE : List UInt8 := " e ".toByteArray.data.toList
private def patOu : List UInt8 := " ou ".toByteArray.data.toList
private def patNao : List UInt8 := "não (".toByteArray.data.toList
private def patVerd : List UInt8 := "sempre verdadeiro".toByteArray.data.toList
private def patFals : List UInt8 := "sempre falso".toByteArray.data.toList
private def patLe : List UInt8 := " é menor ou igual a ".toByteArray.data.toList
private def patLt : List UInt8 := " é menor que ".toByteArray.data.toList
private def patGe : List UInt8 := " é maior ou igual a ".toByteArray.data.toList
private def patGt : List UInt8 := " é maior que ".toByteArray.data.toList
private def patNe : List UInt8 := " é diferente de ".toByteArray.data.toList
private def patEq : List UInt8 := " é igual a ".toByteArray.data.toList
private def patComb : List UInt8 :=
  "a operação envolve combustível sujeito ao regime específico (LC 214, arts. 172 a 180)".toByteArray.data.toList
private def patAno : List UInt8 := "o ano do fato gerador".toByteArray.data.toList
private def patTrib : List UInt8 := "o tributo".toByteArray.data.toList
private def patIbsEst : List UInt8 := "IBS estadual".toByteArray.data.toList
private def patIbsMun : List UInt8 := "IBS municipal".toByteArray.data.toList
private def patCbs : List UInt8 := "CBS".toByteArray.data.toList
private def patBoolT : List UInt8 := "verdadeiro".toByteArray.data.toList
private def patBoolF : List UInt8 := "falso".toByteArray.data.toList

private def patAliqFixa : List UInt8 := "alíquota fixa de ".toByteArray.data.toList
private def patAliqPctParen : List UInt8 := "% (".toByteArray.data.toList
private def patAliqRef : List UInt8 := "alíquota de referência reduzida em ".toByteArray.data.toList
private def patAliqPpParen : List UInt8 := " ponto percentual (".toByteArray.data.toList
private def patCentesimosFim : List UInt8 := " centésimos de ponto percentual)".toByteArray.data.toList

private def stripB : List UInt8 → List UInt8 → Option (List UInt8)
  | [], rest => some rest
  | p1 :: p2 :: p3 :: p4 :: ps, r1 :: r2 :: r3 :: r4 :: rs =>
    if p1 == r1 && p2 == r2 && p3 == r3 && p4 == r4 then stripB ps rs else none
  | p :: ps, r :: rs => if p == r then stripB ps rs else none
  | _ :: _, [] => none

private def digB? : UInt8 → Option Nat
  | 48 => some 0 | 49 => some 1 | 50 => some 2 | 51 => some 3 | 52 => some 4
  | 53 => some 5 | 54 => some 6 | 55 => some 7 | 56 => some 8 | 57 => some 9
  | _ => none

private def lerNatB (acc : Nat) (ok : Bool) : List UInt8 → Option (Nat × List UInt8)
  | c :: cs =>
    match digB? c with
    | some d => lerNatB (acc * 10 + d) true cs
    | none => if ok then some (acc, c :: cs) else none
  | [] => if ok then some (acc, []) else none

private def lerIntB : List UInt8 → Option (Int × List UInt8)
  | 45 :: cs => (lerNatB 0 false cs).map fun (n, r) => (-(Int.ofNat n), r)
  | cs => (lerNatB 0 false cs).map fun (n, r) => (Int.ofNat n, r)

private def lerAteDelimB (delim : List UInt8) (acc : List UInt8) :
    List UInt8 → Option (List UInt8 × List UInt8)
  | [] => none
  | c :: cs =>
    match stripB delim (c :: cs) with
    | some rest => some (acc.reverse, rest)
    | none => lerAteDelimB delim (c :: acc) cs

def parseAliquotaBytes (bs : List UInt8) : Except String (Aliquota × List UInt8) :=
  match stripB patAliqFixa bs with
  | some rest =>
    match lerAteDelimB patAliqPctParen [] rest with
    | some (fmtBytes, rest1) =>
      match lerNatB 0 false rest1 with
      | some (c, rest2) =>
        match stripB patCentesimosFim rest2 with
        | some rest3 =>
          if (formatarPercentualCentesimos c).toByteArray.data.toList == fmtBytes then
            .ok (.fixa c, rest3)
          else
            .error s!"divergência entre percentual formatado e {c} centésimos"
        | none => .error "esperado ' centésimos de ponto percentual)'"
      | none => .error "esperado inteiro de centésimos em alíquota fixa"
    | none => .error "esperado '% (' em alíquota fixa"
  | none =>
  match stripB patAliqRef bs with
  | some rest =>
    match lerAteDelimB patAliqPpParen [] rest with
    | some (fmtBytes, rest1) =>
      match lerNatB 0 false rest1 with
      | some (c, rest2) =>
        match stripB patCentesimosFim rest2 with
        | some rest3 =>
          if (formatarPercentualCentesimos c).toByteArray.data.toList == fmtBytes then
            .ok (.referenciaMenos c, rest3)
          else
            .error s!"divergência entre percentual formatado e {c} centésimos"
        | none => .error "esperado ' centésimos de ponto percentual)'"
      | none => .error "esperado inteiro de centésimos em alíquota reduzida"
    | none => .error "esperado ' ponto percentual (' em alíquota reduzida"
  | none => .error "alíquota desconhecida em português controlado"

def parseAliquotaPt (txt : String) : Except String (Aliquota × List UInt8) :=
  parseAliquotaBytes txt.toByteArray.data.toList

inductive Tok where
  | verd | fals | naoL | lPar | rPar | kwE | kwOu
  | op (o : Op)
  | expr (e : ExprFato)

private def nextTokEspaco (bs : List UInt8) : Option (Tok × List UInt8) :=
  match stripB patE bs with
  | some r => some (.kwE, r)
  | none => match stripB patOu bs with
  | some r => some (.kwOu, r)
  | none => match stripB patLe bs with
  | some r => some (.op .le, r)
  | none => match stripB patLt bs with
  | some r => some (.op .lt, r)
  | none => match stripB patGe bs with
  | some r => some (.op .ge, r)
  | none => match stripB patGt bs with
  | some r => some (.op .gt, r)
  | none => match stripB patNe bs with
  | some r => some (.op .ne, r)
  | none => (stripB patEq bs).map fun r => (.op .eq, r)

private def nextTokB : List UInt8 → Option (Tok × List UInt8)
  | 32 :: r => nextTokEspaco (32 :: r)
  | 40 :: r => some (.lPar, r)
  | 41 :: r => some (.rPar, r)
  | 110 :: r => (stripB patNao (110 :: r)).map fun r' => (.naoL, r')
  | 115 :: r =>
    match stripB patVerd (115 :: r) with
    | some r' => some (.verd, r')
    | none => (stripB patFals (115 :: r)).map fun r' => (.fals, r')
  | 97 :: r => (stripB patComb (97 :: r)).map fun r' => (.expr (.campo .combustivel), r')
  | 111 :: r =>
    match stripB patAno (111 :: r) with
    | some r' => some (.expr (.campo .ano), r')
    | none => (stripB patTrib (111 :: r)).map fun r' => (.expr (.campo .tributo), r')
  | 73 :: r =>
    match stripB patIbsEst (73 :: r) with
    | some r' => some (.expr (.constante (.simbolo "ibs_estadual" "IBS estadual")), r')
    | none => (stripB patIbsMun (73 :: r)).map fun r' => (.expr (.constante (.simbolo "ibs_municipal" "IBS municipal")), r')
  | 67 :: r => (stripB patCbs (67 :: r)).map fun r' => (.expr (.constante (.simbolo "cbs" "CBS")), r')
  | 118 :: r => (stripB patBoolT (118 :: r)).map fun r' => (.expr (.constante (.booleano true)), r')
  | 102 :: r => (stripB patBoolF (102 :: r)).map fun r' => (.expr (.constante (.booleano false)), r')
  | bs => (lerIntB bs).map fun (n, r') => (.expr (.constante (.inteiro n)), r')

private def lexCondB : Nat → List UInt8 → List Tok → Except String (List Tok × List UInt8)
  | 0, _, _ => .error "limite de análise léxica excedido"
  | _, [], acc => .ok (acc.reverse, [])
  | f + 1, bs, acc =>
    match stripB patEntao bs with
    | some _ => .ok (acc.reverse, bs)
    | none =>
      match nextTokB bs with
      | some (t, r) => lexCondB f r (t :: acc)
      | none => .error "trecho desconhecido em português controlado"

private inductive Frame where
  | e (lhs : CondFato)
  | ou (lhs : CondFato)
  | lPar
  | naoLParen

private def collapseE (cur : CondFato) : List Frame → CondFato × List Frame
  | .e lhs :: st => collapseE (.e lhs cur) st
  | st => (cur, st)

private def collapseOu (cur : CondFato) : List Frame → CondFato × List Frame
  | .e lhs :: st => collapseOu (.e lhs cur) st
  | .ou lhs :: st => collapseOu (.ou lhs cur) st
  | st => (cur, st)

private def parseToksLoop (cur : Option CondFato) (st : List Frame) :
    List Tok → Except String CondFato
  | [] =>
    match cur with
    | none => .error "condição incompleta ao fim da sentença"
    | some c =>
      let (res, st') := collapseOu c st
      match st' with
      | [] => .ok res
      | _ => .error "parêntese não fechado na condição"
  | tok :: rest =>
    match cur with
    | none =>
      match tok, rest with
      | .verd, r => parseToksLoop (some .verdadeiro) st r
      | .fals, r => parseToksLoop (some .falso) st r
      | .lPar, r => parseToksLoop none (.lPar :: st) r
      | .naoL, r => parseToksLoop none (.naoLParen :: st) r
      | .expr esq, .op o :: .expr dir :: r =>
        parseToksLoop (some (.cmp o esq dir)) st r
      | _, _ => .error "átomo de condição inválido em português controlado"
    | some c =>
      match tok with
      | .kwE =>
        let (lhs, st') := collapseE c st
        parseToksLoop none (.e lhs :: st') rest
      | .kwOu =>
        let (lhs, st') := collapseOu c st
        parseToksLoop none (.ou lhs :: st') rest
      | .rPar =>
        let (inner, st') := collapseOu c st
        match st' with
        | .lPar :: st'' => parseToksLoop (some inner) st'' rest
        | .naoLParen :: st'' => parseToksLoop (some (.nao inner)) st'' rest
        | _ => .error "parêntese ')' sem abertura correspondente"
      | _ => .error "conectivo ou ')' esperado após subcondição"

def parseCondFatoPt (txt : String) : Except String CondFato := do
  let bs := txt.toByteArray.data.toList
  let (toks, rest) ← lexCondB (bs.length + 1) bs []
  if !rest.isEmpty then
    .error "sobra inesperada ao analisar condição"
  else
    parseToksLoop none [] toks

def parseCondPt (txt : String) : Except String (Cond FatoTransicao) :=
  (parseCondFatoPt txt).map condFatoParaCond

def parseRegraFatoPt (txt : String) : Except String (CondFato × Aliquota) := do
  let bs := txt.toByteArray.data.toList
  match stripB patSe bs with
  | none => .error "esperado prefixo 'Se '"
  | some rest0 =>
    let (toks, rest1) ← lexCondB (rest0.length + 1) rest0 []
    let cond ← parseToksLoop none [] toks
    match stripB patEntao rest1 with
    | none => .error "esperado ', então aplica-se '"
    | some rest2 =>
      let (aliq, rest3) ← parseAliquotaBytes rest2
      match rest3 with
      | [46] => .ok (cond, aliq)
      | _ => .error "esperado '.' final após alíquota"

def parseRegraTransicaoPt (txt : String) : Except String (Cond FatoTransicao × Aliquota) :=
  (parseRegraFatoPt txt).map fun (cf, a) => (condFatoParaCond cf, a)

/-! ## Textos literais em português controlado extraídos de `results/regras-pt.md` -/

def textosRegrasPt : List (String × String) := [
  ("ec132-adct125-ibs",
   "Se o tributo é igual a IBS estadual e o ano do fato gerador é igual a 2026, então aplica-se alíquota fixa de 0,1% (10 centésimos de ponto percentual)."),
  ("ec132-adct125-cbs",
   "Se o tributo é igual a CBS e o ano do fato gerador é igual a 2026, então aplica-se alíquota fixa de 0,9% (90 centésimos de ponto percentual)."),
  ("ec132-adct127-ibs-est",
   "Se o tributo é igual a IBS estadual e o ano do fato gerador é maior ou igual a 2027 e o ano do fato gerador é menor ou igual a 2028, então aplica-se alíquota fixa de 0,05% (5 centésimos de ponto percentual)."),
  ("ec132-adct127-ibs-mun",
   "Se o tributo é igual a IBS municipal e o ano do fato gerador é maior ou igual a 2027 e o ano do fato gerador é menor ou igual a 2028, então aplica-se alíquota fixa de 0,05% (5 centésimos de ponto percentual)."),
  ("ec132-adct127-pu-cbs",
   "Se o tributo é igual a CBS e o ano do fato gerador é maior ou igual a 2027 e o ano do fato gerador é menor ou igual a 2028, então aplica-se alíquota de referência reduzida em 0,1 ponto percentual (10 centésimos de ponto percentual)."),
  ("lc214-art343",
   "Se o tributo é igual a IBS estadual e o ano do fato gerador é igual a 2026, então aplica-se alíquota fixa de 0,1% (10 centésimos de ponto percentual)."),
  ("lc214-art344-est",
   "Se o tributo é igual a IBS estadual e o ano do fato gerador é maior ou igual a 2027 e o ano do fato gerador é menor ou igual a 2028, então aplica-se alíquota fixa de 0,05% (5 centésimos de ponto percentual)."),
  ("lc214-art344-mun",
   "Se o tributo é igual a IBS municipal e o ano do fato gerador é maior ou igual a 2027 e o ano do fato gerador é menor ou igual a 2028, então aplica-se alíquota fixa de 0,05% (5 centésimos de ponto percentual)."),
  ("lc214-art346",
   "Se o tributo é igual a CBS e o ano do fato gerador é igual a 2026, então aplica-se alíquota fixa de 0,9% (90 centésimos de ponto percentual)."),
  ("lc214-art347",
   "Se o tributo é igual a CBS e o ano do fato gerador é maior ou igual a 2027 e o ano do fato gerador é menor ou igual a 2028 e não (a operação envolve combustível sujeito ao regime específico (LC 214, arts. 172 a 180) é igual a verdadeiro), então aplica-se alíquota de referência reduzida em 0,1 ponto percentual (10 centésimos de ponto percentual).")
]

def textoPtPorId (id : String) : String :=
  match textosRegrasPt.find? (fun p => p.1 == id) with
  | some p => p.2
  | none => ""

def reconstruirCondFato (id : String) : CondFato :=
  match parseRegraFatoPt (textoPtPorId id) with
  | .ok (cf, _) => cf
  | .error _ => .falso

def reconstruirCond (id : String) : Cond FatoTransicao :=
  condFatoParaCond (reconstruirCondFato id)

def reconstruirAliquota (id : String) : Aliquota :=
  match parseRegraFatoPt (textoPtPorId id) with
  | .ok (_, a) => a
  | .error _ => .fixa 0

def reconstruirRegra (r : RegraCond FatoTransicao Aliquota) : Regra FatoTransicao Aliquota := {
  id := r.id
  fonte := r.fonte
  forca := r.forca
  aplica := denota (reconstruirCond r.id)
  conclusao := fun _ => reconstruirAliquota r.id
}

def regrasReconstruidas : List (Regra FatoTransicao Aliquota) :=
  regrasTransicaoCond.map reconstruirRegra

/-! ## Espelho finitário das condições originais de `regrasTransicaoCond` (provado idêntico por `rfl`) -/

def condTransicaoFato (t : TributoTransicao) (anoIni anoFim : Int)
    (excetoCombustivel : Bool := false) : CondFato :=
  let cTributo := CondFato.cmp .eq (.campo .tributo) (.constante (tributoValor t))
  let cAno :=
    if anoIni == anoFim then
      CondFato.cmp .eq (.campo .ano) (.constante (.inteiro anoIni))
    else
      CondFato.e
        (.cmp .ge (.campo .ano) (.constante (.inteiro anoIni)))
        (.cmp .le (.campo .ano) (.constante (.inteiro anoFim)))
  let base := CondFato.e cTributo cAno
  if excetoCombustivel then
    CondFato.e base (.nao (.cmp .eq (.campo .combustivel) (.constante (.booleano true))))
  else
    base

theorem condFatoParaCond_condTransicaoFato (t : TributoTransicao) (anoIni anoFim : Int)
    (excetoCombustivel : Bool) :
    condFatoParaCond (condTransicaoFato t anoIni anoFim excetoCombustivel) =
      condTransicao t anoIni anoFim excetoCombustivel := by
  unfold condTransicaoFato condTransicao
  split <;> split <;> rfl

def regrasTransicaoOrigFato : List (String × CondFato × Aliquota) := [
  ("ec132-adct125-ibs", condTransicaoFato .ibsEstadual 2026 2026, .fixa 10),
  ("ec132-adct125-cbs", condTransicaoFato .cbs 2026 2026, .fixa 90),
  ("ec132-adct127-ibs-est", condTransicaoFato .ibsEstadual 2027 2028, .fixa 5),
  ("ec132-adct127-ibs-mun", condTransicaoFato .ibsMunicipal 2027 2028, .fixa 5),
  ("ec132-adct127-pu-cbs", condTransicaoFato .cbs 2027 2028, .referenciaMenos 10),
  ("lc214-art343", condTransicaoFato .ibsEstadual 2026 2026, .fixa 10),
  ("lc214-art344-est", condTransicaoFato .ibsEstadual 2027 2028, .fixa 5),
  ("lc214-art344-mun", condTransicaoFato .ibsMunicipal 2027 2028, .fixa 5),
  ("lc214-art346", condTransicaoFato .cbs 2026 2026, .fixa 90),
  ("lc214-art347", condTransicaoFato .cbs 2027 2028 true, .referenciaMenos 10)
]

def origFatoPorId (id : String) : Option (CondFato × Aliquota) :=
  (regrasTransicaoOrigFato.find? (fun p => p.1 == id)).map Prod.snd

theorem origFato_eq_regrasTransicaoCond :
    regrasTransicaoCond.map (fun r => (r.id, r.conclusao, condParaPt r.cond)) =
      regrasTransicaoOrigFato.map (fun (id, cf, a) => (id, a, condParaPt (condFatoParaCond cf))) := by
  decide +kernel

private theorem len_regras : regrasTransicaoCond.length = 10 := rfl
private theorem len_orig : regrasTransicaoOrigFato.length = 10 := rfl
private theorem len_textos : textosRegrasPt.length = 10 := rfl

private theorem fin10_cases (P : Nat → Prop)
    (h0 : P 0) (h1 : P 1) (h2 : P 2) (h3 : P 3) (h4 : P 4)
    (h5 : P 5) (h6 : P 6) (h7 : P 7) (h8 : P 8) (h9 : P 9) :
    ∀ i, i < 10 → P i
  | 0, _ => h0 | 1, _ => h1 | 2, _ => h2 | 3, _ => h3 | 4, _ => h4
  | 5, _ => h5 | 6, _ => h6 | 7, _ => h7 | 8, _ => h8 | 9, _ => h9
  | _ + 10, h => by omega

theorem origFato_cond_eq_regrasTransicaoCond (i : Nat) (hi : i < 10) :
    (regrasTransicaoCond[i]'(by rw [len_regras]; exact hi)).id =
      (regrasTransicaoOrigFato[i]'(by rw [len_orig]; exact hi)).1 ∧
    (regrasTransicaoCond[i]'(by rw [len_regras]; exact hi)).conclusao =
      (regrasTransicaoOrigFato[i]'(by rw [len_orig]; exact hi)).2.2 ∧
    (regrasTransicaoCond[i]'(by rw [len_regras]; exact hi)).cond =
      condFatoParaCond (regrasTransicaoOrigFato[i]'(by rw [len_orig]; exact hi)).2.1 := by
  refine fin10_cases (fun k =>
    (hk : k < 10) →
    (regrasTransicaoCond[k]'(by rw [len_regras]; exact hk)).id =
      (regrasTransicaoOrigFato[k]'(by rw [len_orig]; exact hk)).1 ∧
    (regrasTransicaoCond[k]'(by rw [len_regras]; exact hk)).conclusao =
      (regrasTransicaoOrigFato[k]'(by rw [len_orig]; exact hk)).2.2 ∧
    (regrasTransicaoCond[k]'(by rw [len_regras]; exact hk)).cond =
      condFatoParaCond (regrasTransicaoOrigFato[k]'(by rw [len_orig]; exact hk)).2.1)
    ?_ ?_ ?_ ?_ ?_ ?_ ?_ ?_ ?_ ?_ i hi hi <;>
    (intro _; exact ⟨rfl, rfl, rfl⟩)

/-! ## Provas de ida e volta por `decide +kernel` + `condFatoEquiv_sound` -/

theorem ida_e_volta_parse_e_textos :
    regrasTransicaoCond.map (fun r => (r.id, regraTransicaoParaPt r)) = textosRegrasPt ∧
    textosRegrasPt.all (fun p => (parseRegraFatoPt p.2).isOk) = true := by
  decide +kernel

theorem ida_e_volta_equiv_decide :
    (regrasTransicaoOrigFato.zip textosRegrasPt).all (fun ((idO, cfO, aO), (idP, pt)) =>
      idO == idP &&
      match parseRegraFatoPt pt with
      | .ok (cfR, aR) =>
        condFatoEquiv cfO cfR &&
        decide (aO = aR) &&
        decide (condParaPt (condFatoParaCond cfO) = condParaPt (condFatoParaCond cfR))
      | .error _ => false) = true := by
  decide +kernel

private theorem equiv_de_indice (i : Nat) (hi : i < 10) :
    let r := regrasTransicaoCond[i]'(by rw [len_regras]; exact hi)
    let p := textosRegrasPt[i]'(by rw [len_textos]; exact hi)
    r.id = p.1 ∧
    (∃ cfR aR, parseRegraFatoPt p.2 = .ok (cfR, aR) ∧
      (∀ x : FatoTransicao, denota r.cond x = denota (condFatoParaCond cfR) x) ∧
      r.conclusao = aR ∧
      condParaPt r.cond = condParaPt (condFatoParaCond cfR)) := by
  intro r p
  have hOrig := origFato_cond_eq_regrasTransicaoCond i hi
  have hall := ida_e_volta_equiv_decide
  have hmem : ((regrasTransicaoOrigFato[i]'(by rw [len_orig]; exact hi)),
      (textosRegrasPt[i]'(by rw [len_textos]; exact hi))) ∈
      regrasTransicaoOrigFato.zip textosRegrasPt := by
    rcases (by omega : i = 0 ∨ i = 1 ∨ i = 2 ∨ i = 3 ∨ i = 4 ∨ i = 5 ∨ i = 6 ∨ i = 7 ∨ i = 8 ∨ i = 9) with
      rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl <;>
      (rw [Subsingleton.elim hi (by decide)]; decide +kernel)
  have hitem := List.all_eq_true.mp hall _ hmem
  dsimp only at hitem
  rw [Bool.and_eq_true] at hitem
  rcases hitem with ⟨hid, hmatch⟩
  have hparse : ∃ cfR aR, parseRegraFatoPt p.2 = .ok (cfR, aR) := by
    cases hres : parseRegraFatoPt p.2 with
    | error _ => rw [hres] at hmatch; simp at hmatch
    | ok pair => exact ⟨pair.1, pair.2, rfl⟩
  rcases hparse with ⟨cfR, aR, hparseEq⟩
  rw [hparseEq] at hmatch
  simp only [Bool.and_eq_true, decide_eq_true_eq] at hmatch
  rcases hmatch with ⟨⟨heqv, ha⟩, hpt⟩
  refine ⟨hOrig.1.trans (beq_iff_eq.mp hid), cfR, aR, hparseEq, ?_, hOrig.2.1.trans ha, ?_⟩
  · intro x
    rw [hOrig.2.2, denota_condFatoParaCond, denota_condFatoParaCond]
    exact condFatoEquiv_sound _ _ heqv x
  · rw [hOrig.2.2]
    exact hpt

/-- Garante, para cada uma das 10 regras de `regrasTransicaoCond` e para todo `x : FatoTransicao`
(sem limitação de ano), que a condição reconstruída exclusivamente a partir do português
controlado de `results/regras-pt.md` tem exatamente a mesma denotação, a mesma conclusão e a
mesma string `condParaPt` da regra original. -/
theorem ida_e_volta_por_regra :
    ∀ p ∈ textosRegrasPt,
      ∃ r ∈ regrasTransicaoCond,
        r.id = p.1 ∧
        (∃ c a, parseRegraTransicaoPt p.2 = .ok (c, a) ∧
          (∀ x : FatoTransicao, denota r.cond x = denota c x) ∧
          r.conclusao = a ∧
          condParaPt r.cond = condParaPt c) := by
  intro p hp
  rcases List.getElem_of_mem hp with ⟨i, hi, rfl⟩
  have hi10 : i < 10 := by rw [← len_textos]; exact hi
  rcases equiv_de_indice i hi10 with ⟨hid, cfR, aR, hparseF, hden, ha, hpt⟩
  have hparseT : parseRegraTransicaoPt (textosRegrasPt[i]'hi).2 = .ok (condFatoParaCond cfR, aR) := by
    unfold parseRegraTransicaoPt
    rw [hparseF]
    rfl
  exact ⟨regrasTransicaoCond[i]'(by rw [len_regras]; exact hi10), List.getElem_mem ..,
    hid, condFatoParaCond cfR, aR, hparseT, hden, ha, hpt⟩

private theorem textoPtPorId_indice (i : Nat) (hi : i < 10) :
    textoPtPorId (regrasTransicaoCond[i]'(by rw [len_regras]; exact hi)).id =
      (textosRegrasPt[i]'(by rw [len_textos]; exact hi)).2 := by
  rcases (by omega : i = 0 ∨ i = 1 ∨ i = 2 ∨ i = 3 ∨ i = 4 ∨ i = 5 ∨ i = 6 ∨ i = 7 ∨ i = 8 ∨ i = 9) with
    rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl <;>
    (rw [Subsingleton.elim hi (by decide)]; decide +kernel)

private theorem regra_equiv_indice (i : Nat) (hi : i < 10) :
    RegraEquiv
      (RegraCond.paraRegra (regrasTransicaoCond[i]'(by rw [len_regras]; exact hi)))
      (reconstruirRegra (regrasTransicaoCond[i]'(by rw [len_regras]; exact hi))) := by
  rcases equiv_de_indice i hi with ⟨_, cfR, aR, hparseF, hden, ha, _⟩
  have htxt := textoPtPorId_indice i hi
  refine ⟨rfl, rfl, rfl, ?_, ?_⟩
  · intro x
    dsimp [RegraCond.paraRegra, reconstruirRegra, reconstruirCond, reconstruirCondFato]
    rw [htxt, hparseF]
    exact hden x
  · intro _
    dsimp [RegraCond.paraRegra, reconstruirRegra, reconstruirAliquota]
    rw [htxt, hparseF]
    exact ha

private theorem regrasEquiv_de_indice :
    ∀ (k : Nat), k ≤ 10 →
      RegrasEquiv
        ((regrasTransicaoCond.drop (10 - k)).map RegraCond.paraRegra)
        ((regrasTransicaoCond.drop (10 - k)).map reconstruirRegra)
  | 0, _ => by
    rw [List.drop_of_length_le (by rw [len_regras]; omega)]
    exact RegrasEquiv.nil
  | k + 1, _ => by
    have hidx : 10 - (k + 1) < regrasTransicaoCond.length := by
      rw [len_regras]; omega
    have hdrop : regrasTransicaoCond.drop (10 - (k + 1)) =
        regrasTransicaoCond[10 - (k + 1)] :: regrasTransicaoCond.drop (10 - k) := by
      have hsub : 10 - (k + 1) + 1 = 10 - k := by omega
      rw [← hsub]
      exact List.drop_eq_getElem_cons hidx
    rw [hdrop, List.map_cons, List.map_cons]
    exact RegrasEquiv.cons (regra_equiv_indice (10 - (k + 1)) (by omega))
      (regrasEquiv_de_indice k (by omega))

/-- Garante equivalência extensional completa (`RegrasEquiv`) entre `regrasTransicao` e
`regrasReconstruidas` (regras reconstruídas unicamente a partir de `results/regras-pt.md`). -/
theorem regrasTransicao_equiv_reconstruidas :
    RegrasEquiv regrasTransicao regrasReconstruidas := by
  simpa [regrasTransicao, regrasReconstruidas] using regrasEquiv_de_indice 10 (Nat.le_refl 10)

/-- Garante que aplicar a lista original `regrasTransicao` ou a lista reconstruída exclusivamente
do português controlado produz exatamente o mesmo `Juizo Aliquota` para todo `x : FatoTransicao`. -/
theorem regrasTransicao_aplicar_eq_reconstruidas (x : FatoTransicao) :
    aplicar regrasTransicao x = aplicar regrasReconstruidas x :=
  aplicar_congr regrasTransicao regrasReconstruidas regrasTransicao_equiv_reconstruidas x

#auditar_axiomas

end Formal.IdaEVolta
