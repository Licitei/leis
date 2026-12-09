import Init.Omega
import Lean.Elab.Tactic.Decide
import Formal.Auditoria

namespace Formal.Nucleo

def bissexto (a : Int) : Bool :=
  (a % 4 == 0 && a % 100 != 0) || a % 400 == 0

def diasNoMes (a m : Int) : Int :=
  if m == 1 || m == 3 || m == 5 || m == 7 || m == 8 || m == 10 || m == 12 then 31
  else if m == 4 || m == 6 || m == 9 || m == 11 then 30
  else if m == 2 then if bissexto a then 29 else 28
  else 0

def diasNucleo (a m d : Int) : Int :=
  let a := if m ≤ 2 then a - 1 else a
  let era := a.ediv 400
  let yoe := a - era * 400
  let mp := (m + 9) % 12
  let doy := (153 * mp + 2) / 5 + d - 1
  let doe := yoe * 365 + yoe / 4 - yoe / 100 + doy
  era * 146097 + doe - 719468

def diaSemana (z : Int) : Int :=
  (z + 3).emod 7

def diaUtil (feriado : Int → Bool) (z : Int) : Bool :=
  let w := diaSemana z
  !(w == 5) && !(w == 6) && !feriado z

def buscarDiaUtil (feriado : Int → Bool) (passo : Int) (z : Int) : Nat → Int
  | 0 => z
  | fuel + 1 => if diaUtil feriado z then z else buscarDiaUtil feriado passo (z + passo) fuel

def avancarDiasUteis (feriado : Int → Bool) (inicio : Int) : Nat → Int
  | 0 => inicio
  | n + 1 => buscarDiaUtil feriado 1 (avancarDiasUteis feriado inicio n + 1) 14

def recuarDiasUteis (feriado : Int → Bool) (abertura : Int) : Nat → Int
  | 0 => abertura
  | n + 1 => buscarDiaUtil feriado (-1) (recuarDiasUteis feriado abertura n - 1) 14

def somarMesesArt183Par3 (a m d meses : Int) : Int × Int × Int :=
  let total := (a * 12 + (m - 1)) + meses
  let na := total.ediv 12
  let nm := total.emod 12 + 1
  let maxD := diasNoMes na nm
  (na, nm, if d ≤ maxD then d else maxD)

def somarMesesLei810 (a m d meses : Int) : Int × Int × Int :=
  let total := (a * 12 + (m - 1)) + meses
  let na := total.ediv 12
  let nm := total.emod 12 + 1
  let maxD := diasNoMes na nm
  if d ≤ maxD then (na, nm, d)
  else if nm == 12 then (na + 1, 1, 1)
  else (na, nm + 1, 1)

theorem buscarDiaUtil_avanca_ge (feriado : Int → Bool) (z : Int) (fuel : Nat) :
    buscarDiaUtil feriado 1 z fuel ≥ z := by
  induction fuel generalizing z with
  | zero => simp [buscarDiaUtil]
  | succ k ih =>
    simp only [buscarDiaUtil]
    split
    · omega
    · have h := ih (z + 1)
      omega

theorem buscarDiaUtil_recua_le (feriado : Int → Bool) (z : Int) (fuel : Nat) :
    buscarDiaUtil feriado (-1) z fuel ≤ z := by
  induction fuel generalizing z with
  | zero => simp [buscarDiaUtil]
  | succ k ih =>
    simp only [buscarDiaUtil]
    split
    · omega
    · have h := ih (z + -1)
      omega

theorem avancarDiasUteis_estritamente_crescente (feriado : Int → Bool) (inicio : Int) (n : Nat) :
    avancarDiasUteis feriado inicio (n + 1) > avancarDiasUteis feriado inicio n := by
  simp only [avancarDiasUteis]
  have h := buscarDiaUtil_avanca_ge feriado (avancarDiasUteis feriado inicio n + 1) 14
  omega

theorem recuarDiasUteis_estritamente_decrescente (feriado : Int → Bool) (abertura : Int) (n : Nat) :
    recuarDiasUteis feriado abertura (n + 1) < recuarDiasUteis feriado abertura n := by
  simp only [recuarDiasUteis]
  have h := buscarDiaUtil_recua_le feriado (recuarDiasUteis feriado abertura n - 1) 14
  omega

theorem avancarDiasUteis_ge_corridos (feriado : Int → Bool) (inicio : Int) (n : Nat) :
    avancarDiasUteis feriado inicio n ≥ inicio + n := by
  induction n with
  | zero => simp [avancarDiasUteis]
  | succ k ih =>
    have h := avancarDiasUteis_estritamente_crescente feriado inicio k
    omega

theorem divergencia_contagem_meses_lei810_vs_art183par3 :
    somarMesesArt183Par3 2025 1 31 1 = (2025, 2, 28) ∧
    somarMesesLei810 2025 1 31 1 = (2025, 3, 1) ∧
    somarMesesArt183Par3 2024 1 31 1 = (2024, 2, 29) ∧
    somarMesesLei810 2024 1 31 1 = (2024, 3, 1) := by
  decide +kernel

structure Fonte where
  norma : String
  dispositivo : String
  linhaInicio : Nat
  linhaFim : Nat
  deriving DecidableEq

inductive ForcaNormativa where
  | estrita
  | derrotavel
  deriving DecidableEq

structure Regra (α β : Type) where
  id : String
  fonte : Fonte
  forca : ForcaNormativa
  aplica : α → Bool
  conclusao : α → β

inductive Juizo (β : Type) where
  | vazio
  | unico (valor : β) (regraId : String) (fonte : Fonte)
  | confluencia (valor : β) (regras : List (String × Fonte))
  | conflito (disparos : List (String × Fonte × β))
  deriving DecidableEq

def dispararRegras (regras : List (Regra α β)) (x : α) : List (String × Fonte × β) :=
  regras.filterMap fun r =>
    if r.aplica x then some (r.id, r.fonte, r.conclusao x) else none

def classificarDisparos [DecidableEq β] : List (String × Fonte × β) → Juizo β
  | [] => .vazio
  | [(id, f, v)] => .unico v id f
  | (id, f, v) :: rest =>
    if rest.all (fun d => decide (d.2.2 = v)) then
      .confluencia v ((id, f) :: rest.map (fun d => (d.1, d.2.1)))
    else
      .conflito ((id, f, v) :: rest)

def aplicar [DecidableEq β] (regras : List (Regra α β)) (x : α) : Juizo β :=
  classificarDisparos (dispararRegras regras x)

theorem mem_dispararRegras_iff (regras : List (Regra α β)) (x : α) (d : String × Fonte × β) :
    d ∈ dispararRegras regras x ↔
      ∃ r ∈ regras, r.aplica x = true ∧ d = (r.id, r.fonte, r.conclusao x) := by
  simp only [dispararRegras, List.mem_filterMap]
  constructor
  · rintro ⟨r, hr, hsome⟩
    cases hap : r.aplica x
    · simp [hap] at hsome
    · simp [hap] at hsome
      exact ⟨r, hr, hap, hsome.symm⟩
  · rintro ⟨r, hr, hap, rfl⟩
    exact ⟨r, hr, by simp [hap]⟩

theorem aplicar_vazio_iff [DecidableEq β] (regras : List (Regra α β)) (x : α) :
    aplicar regras x = .vazio ↔ ∀ r ∈ regras, r.aplica x = false := by
  unfold aplicar
  cases hdisp : dispararRegras regras x with
  | nil =>
    simp only [classificarDisparos, true_iff]
    intro r hr
    cases hap : r.aplica x
    · rfl
    · have hmem : (r.id, r.fonte, r.conclusao x) ∈ dispararRegras regras x :=
        (mem_dispararRegras_iff regras x _).mpr ⟨r, hr, hap, rfl⟩
      rw [hdisp] at hmem
      cases hmem
  | cons a rest =>
    cases rest with
    | nil =>
      rcases a with ⟨id, f, v⟩
      constructor
      · intro h; simp [classificarDisparos] at h
      · intro hall
        have hmem : (id, f, v) ∈ dispararRegras regras x := by rw [hdisp]; exact List.mem_cons_self
        rcases (mem_dispararRegras_iff regras x _).mp hmem with ⟨r, hr, hap, _⟩
        have hfalse := hall r hr
        rw [hfalse] at hap
        cases hap
    | cons b rest' =>
      rcases a with ⟨id, f, v⟩
      have hne : classificarDisparos ((id, f, v) :: b :: rest') ≠ .vazio := by
        simp only [classificarDisparos]
        split <;> intro h <;> cases h
      constructor
      · intro h; exact absurd h hne
      · intro hall
        have hmem : (id, f, v) ∈ dispararRegras regras x := by rw [hdisp]; exact List.mem_cons_self
        rcases (mem_dispararRegras_iff regras x _).mp hmem with ⟨r, hr, hap, _⟩
        have hfalse := hall r hr
        rw [hfalse] at hap
        cases hap

theorem aplicar_conflito_se_valores_distintos [DecidableEq β]
    (regras : List (Regra α β)) (x : α)
    (r₁ r₂ : Regra α β) (h₁ : r₁ ∈ regras) (h₂ : r₂ ∈ regras)
    (ha₁ : r₁.aplica x = true) (ha₂ : r₂.aplica x = true)
    (hne : r₁.conclusao x ≠ r₂.conclusao x) :
    ∃ ds, aplicar regras x = .conflito ds ∧
      (r₁.id, r₁.fonte, r₁.conclusao x) ∈ ds ∧
      (r₂.id, r₂.fonte, r₂.conclusao x) ∈ ds := by
  have hm₁ : (r₁.id, r₁.fonte, r₁.conclusao x) ∈ dispararRegras regras x :=
    (mem_dispararRegras_iff regras x _).mpr ⟨r₁, h₁, ha₁, rfl⟩
  have hm₂ : (r₂.id, r₂.fonte, r₂.conclusao x) ∈ dispararRegras regras x :=
    (mem_dispararRegras_iff regras x _).mpr ⟨r₂, h₂, ha₂, rfl⟩
  unfold aplicar
  cases hdisp : dispararRegras regras x with
  | nil =>
    rw [hdisp] at hm₁
    cases hm₁
  | cons a rest =>
    rw [hdisp] at hm₁ hm₂
    cases rest with
    | nil =>
      have heq₁ : (r₁.id, r₁.fonte, r₁.conclusao x) = a := List.mem_singleton.mp hm₁
      have heq₂ : (r₂.id, r₂.fonte, r₂.conclusao x) = a := List.mem_singleton.mp hm₂
      have heq := heq₁.trans heq₂.symm
      exact absurd (congrArg (fun t => t.2.2) heq) hne
    | cons b rest' =>
      rcases a with ⟨id, f, v⟩
      have hallFalse : ((b :: rest').all (fun d => decide (d.2.2 = v))) = false := by
        cases hval : ((b :: rest').all (fun d => decide (d.2.2 = v)))
        · rfl
        · have hall := List.all_eq_true.mp hval
          have hv₁ : r₁.conclusao x = v := by
            rcases List.mem_cons.mp hm₁ with heq | htail
            · exact congrArg (fun t => t.2.2) heq
            · exact of_decide_eq_true (hall _ htail)
          have hv₂ : r₂.conclusao x = v := by
            rcases List.mem_cons.mp hm₂ with heq | htail
            · exact congrArg (fun t => t.2.2) heq
            · exact of_decide_eq_true (hall _ htail)
          exact absurd (hv₁.trans hv₂.symm) hne
      refine ⟨(id, f, v) :: b :: rest', ?_, hm₁, hm₂⟩
      simp [classificarDisparos, hallFalse]

private theorem existe_false_of_all_false {γ : Type} (p : γ → Bool) :
    ∀ xs : List γ, xs.all p = false → ∃ y ∈ xs, p y = false
  | [], h => by simp at h
  | y :: ys, h => by
    simp only [List.all_cons, Bool.and_eq_false_iff] at h
    rcases h with hy | hys
    · exact ⟨y, List.mem_cons_self, hy⟩
    · rcases existe_false_of_all_false p ys hys with ⟨z, hz, hfz⟩
      exact ⟨z, List.mem_cons_of_mem _ hz, hfz⟩

theorem aplicar_conflito_tem_par_distinto [DecidableEq β]
    (regras : List (Regra α β)) (x : α) (ds : List (String × Fonte × β))
    (h : aplicar regras x = .conflito ds) :
    ∃ d₁ ∈ ds, ∃ d₂ ∈ ds, d₁.2.2 ≠ d₂.2.2 := by
  unfold aplicar at h
  cases hdisp : dispararRegras regras x with
  | nil => rw [hdisp] at h; simp [classificarDisparos] at h
  | cons a rest =>
    rw [hdisp] at h
    cases rest with
    | nil =>
      rcases a with ⟨id, f, v⟩
      simp [classificarDisparos] at h
    | cons b rest' =>
      rcases a with ⟨id, f, v⟩
      simp only [classificarDisparos] at h
      cases hval : ((b :: rest').all (fun d => decide (d.2.2 = v)))
      · simp [hval] at h
        subst h
        rcases existe_false_of_all_false (fun d : String × Fonte × β => decide (d.2.2 = v))
            (b :: rest') hval with ⟨d₂, hd₂, hfd⟩
        refine ⟨(id, f, v), List.mem_cons_self, d₂, List.mem_cons_of_mem _ hd₂, ?_⟩
        intro heq
        have htr : decide (d₂.2.2 = v) = true := decide_eq_true heq.symm
        rw [htr] at hfd
        cases hfd
      · simp [hval] at h

structure Politica (β : Type) where
  nome : String
  fundamento : Fonte
  resolverConflito : List (String × Fonte × β) → Option β
  preencherLacuna : Option β

inductive Resultado (β : Type) where
  | determinado (valor : β) (fontes : List Fonte) (politicaAplicada : Option (String × Fonte))
  | indeterminado (juizo : Juizo β)
  deriving DecidableEq

def operacional (pol : Politica β) : Juizo β → Resultado β
  | .unico v _ f => .determinado v [f] none
  | .confluencia v rs => .determinado v (rs.map Prod.snd) none
  | .conflito ds =>
    match pol.resolverConflito ds with
    | some v => .determinado v (ds.map (fun d => d.2.1)) (some (pol.nome, pol.fundamento))
    | none => .indeterminado (.conflito ds)
  | .vazio =>
    match pol.preencherLacuna with
    | some v => .determinado v [] (some (pol.nome, pol.fundamento))
    | none => .indeterminado .vazio

def politicaNeutra (β : Type) : Politica β := {
  nome := "neutra"
  fundamento := ⟨"nucleo", "sem-discricionariedade", 0, 0⟩
  resolverConflito := fun _ => none
  preencherLacuna := none
}

theorem operacional_preserva_unico (pol : Politica β) (v : β) (id : String) (f : Fonte) :
    operacional pol (.unico v id f) = .determinado v [f] none :=
  rfl

theorem operacional_preserva_confluencia (pol : Politica β) (v : β) (rs : List (String × Fonte)) :
    operacional pol (.confluencia v rs) = .determinado v (rs.map Prod.snd) none :=
  rfl

theorem operacional_invariancia_entre_politicas_sem_indeterminacao
    (p₁ p₂ : Politica β) (j : Juizo β)
    (h : (∃ v id f, j = .unico v id f) ∨ (∃ v rs, j = .confluencia v rs)) :
    operacional p₁ j = operacional p₂ j := by
  rcases h with ⟨v, id, f, rfl⟩ | ⟨v, rs, rfl⟩ <;> rfl

theorem operacional_politica_neutra_expoe_indeterminacao
    (j : Juizo β) (h : (j = .vazio) ∨ (∃ ds, j = .conflito ds)) :
    operacional (politicaNeutra β) j = .indeterminado j := by
  rcases h with rfl | ⟨ds, rfl⟩ <;> rfl

structure VersaoParametro (α : Type) where
  atoId : String
  fonte : Fonte
  publicacao : Int
  vigenciaInicio : Int
  efeitosInicio : Int
  vigenciaFim : Option Int
  valor : α

def versaoVigenteEm (v : VersaoParametro α) (diaFato diaConsulta : Int) : Bool :=
  decide (v.publicacao ≤ diaConsulta) &&
  decide (v.efeitosInicio ≤ diaFato) &&
  match v.vigenciaFim with
  | none => true
  | some fim => decide (diaFato < fim)

def consultarParametro [DecidableEq α]
    (versoes : List (VersaoParametro α)) (diaFato diaConsulta : Int) : Juizo α :=
  let disparos := versoes.filterMap fun v =>
    if versaoVigenteEm v diaFato diaConsulta then
      some (v.atoId, v.fonte, v.valor)
    else none
  classificarDisparos disparos

theorem versao_invisivel_antes_publicacao
    (v : VersaoParametro α) (diaFato diaConsulta : Int)
    (h : diaConsulta < v.publicacao) :
    versaoVigenteEm v diaFato diaConsulta = false := by
  unfold versaoVigenteEm
  have hnot : ¬ v.publicacao ≤ diaConsulta := by omega
  simp [hnot]

theorem versao_inaplicavel_antes_efeitos
    (v : VersaoParametro α) (diaFato diaConsulta : Int)
    (h : diaFato < v.efeitosInicio) :
    versaoVigenteEm v diaFato diaConsulta = false := by
  unfold versaoVigenteEm
  have hnot : ¬ v.efeitosInicio ≤ diaFato := by omega
  simp [hnot]

theorem versao_inaplicavel_a_partir_termino
    (v : VersaoParametro α) (fim diaFato diaConsulta : Int)
    (hfim : v.vigenciaFim = some fim) (h : fim ≤ diaFato) :
    versaoVigenteEm v diaFato diaConsulta = false := by
  unfold versaoVigenteEm
  have hnot : ¬ diaFato < fim := by omega
  simp [hfim, hnot]

#auditar_axiomas

end Formal.Nucleo
