import Init.Omega
import Lean.Elab.Tactic.Decide
import Formal.Auditoria
import Formal.Cond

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

def primeiroDiaMesSubsequente (a m meses : Int) : Int × Int × Int :=
  let total := (a * 12 + (m - 1)) + meses
  let na := total.ediv 12
  let nm := total.emod 12 + 1
  (na, nm, 1)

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

/-- Regra declarativa cuja condição é representada como AST `Cond` e que registra
explicitamente as cláusulas do dispositivo oficial deixadas de fora do modelo. -/
structure RegraCond (α β : Type) where
  id : String
  fonte : Fonte
  forca : ForcaNormativa
  cond : Formal.Cond.Cond α
  conclusao : β
  foraDoModelo : List Formal.Cond.ClausulaForaDoModelo

def RegraCond.paraRegra (r : RegraCond α β) : Regra α β := {
  id := r.id
  fonte := r.fonte
  forca := r.forca
  aplica := Formal.Cond.denota r.cond
  conclusao := fun _ => r.conclusao
}

/-- Equivalência extensional entre duas regras: mesmo identificador, mesma fonte,
mesma força normativa, mesma função de aplicabilidade em todo ponto e mesma conclusão em todo ponto. -/
def RegraEquiv (r₁ r₂ : Regra α β) : Prop :=
  r₁.id = r₂.id ∧ r₁.fonte = r₂.fonte ∧ r₁.forca = r₂.forca ∧
  (∀ x, r₁.aplica x = r₂.aplica x) ∧ (∀ x, r₁.conclusao x = r₂.conclusao x)

/-- Equivalência ponto a ponto entre duas listas de regras. -/
inductive RegrasEquiv : List (Regra α β) → List (Regra α β) → Prop where
  | nil : RegrasEquiv [] []
  | cons {r₁ r₂ : Regra α β} {t₁ t₂ : List (Regra α β)} :
      RegraEquiv r₁ r₂ → RegrasEquiv t₁ t₂ → RegrasEquiv (r₁ :: t₁) (r₂ :: t₂)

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

theorem dispararRegras_congr (rs₁ rs₂ : List (Regra α β))
    (h : RegrasEquiv rs₁ rs₂) (x : α) :
    dispararRegras rs₁ x = dispararRegras rs₂ x := by
  induction h with
  | nil => rfl
  | @cons r₁ r₂ t₁ t₂ hr _ ih =>
    rcases hr with ⟨hid, hfonte, _hforca, hap, hconc⟩
    simp only [dispararRegras, List.filterMap_cons, hap x, hid, hfonte, hconc x] at ih ⊢
    cases r₂.aplica x <;> simp [ih]

theorem aplicar_congr [DecidableEq β] (rs₁ rs₂ : List (Regra α β))
    (h : RegrasEquiv rs₁ rs₂) (x : α) :
    aplicar rs₁ x = aplicar rs₂ x := by
  unfold aplicar
  rw [dispararRegras_congr rs₁ rs₂ h x]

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

def emIntervaloHalfOpen (inicio : Int) (fim : Option Int) (dia : Int) : Bool :=
  decide (inicio ≤ dia) &&
  match fim with
  | none => true
  | some f => decide (dia < f)

/-- Decide se um dispositivo está em vigor (`inicio ≤ dia < fim`) e já iniciou a produção
de efeitos (`efeitosInicio ≤ dia`, quando distinto da vigência). -/
def produzEfeitosEm (vigenciaInicio : Int) (vigenciaFim efeitosInicio : Option Int) (dia : Int) : Bool :=
  emIntervaloHalfOpen vigenciaInicio vigenciaFim dia &&
  match efeitosInicio with
  | none => true
  | some e => decide (e ≤ dia)

/-- Garante que produzir efeitos em `dia` sempre implica vigência no intervalo semiaberto
`[vigenciaInicio, vigenciaFim)`; não garante fidelidade da leitura textual das cláusulas
de vigência e efeitos. -/
theorem produzEfeitosEm_implica_vigente
    (vigenciaInicio : Int) (vigenciaFim efeitosInicio : Option Int) (dia : Int)
    (h : produzEfeitosEm vigenciaInicio vigenciaFim efeitosInicio dia = true) :
    emIntervaloHalfOpen vigenciaInicio vigenciaFim dia = true := by
  unfold produzEfeitosEm at h
  exact (Bool.and_eq_true _ _ |>.mp h).1

/-- Garante que, quando a produção de efeitos é diferida (`vigenciaInicio ≤ dia < e`) e o
dispositivo ainda não terminou, ele vigora na data mas `produzEfeitosEm` devolve `false`. -/
theorem vigente_sem_efeitos_antes_efeitosInicio
    (vigenciaInicio e dia : Int) (vigenciaFim : Option Int)
    (hini : vigenciaInicio ≤ dia) (he : dia < e)
    (hfim : ∀ f, vigenciaFim = some f → dia < f) :
    emIntervaloHalfOpen vigenciaInicio vigenciaFim dia = true ∧
    produzEfeitosEm vigenciaInicio vigenciaFim (some e) dia = false := by
  have hnot : ¬ e ≤ dia := by omega
  cases vigenciaFim with
  | none => simp [emIntervaloHalfOpen, produzEfeitosEm, hini, hnot]
  | some f =>
    have hf := hfim f rfl
    simp [emIntervaloHalfOpen, produzEfeitosEm, hini, hf, hnot]

/-- Garante que, quando a norma prevê efeitos retroativos (`e ≤ vigenciaInicio`), o dispositivo
passa a produzir efeitos assim que entra em vigor (`vigenciaInicio ≤ dia`), mas continua sem
produzir efeitos antes de `vigenciaInicio`. -/
theorem produzEfeitosEm_com_efeitos_retroativos
    (vigenciaInicio e dia : Int) (vigenciaFim : Option Int)
    (hretro : e ≤ vigenciaInicio) :
    (dia < vigenciaInicio → produzEfeitosEm vigenciaInicio vigenciaFim (some e) dia = false) ∧
    (vigenciaInicio ≤ dia → (∀ f, vigenciaFim = some f → dia < f) →
      produzEfeitosEm vigenciaInicio vigenciaFim (some e) dia = true) := by
  constructor
  · intro hlt
    have hnot : ¬ vigenciaInicio ≤ dia := by omega
    simp [produzEfeitosEm, emIntervaloHalfOpen, hnot]
  · intro hge hfim
    have he : e ≤ dia := by omega
    cases vigenciaFim with
    | none => simp [produzEfeitosEm, emIntervaloHalfOpen, hge, he]
    | some f =>
      have hf := hfim f rfl
      simp [produzEfeitosEm, emIntervaloHalfOpen, hge, hf, he]

/-- Garante que, encerrada a vigência em `fim`, `produzEfeitosEm` devolve `false` para todo
`dia ≥ fim`, independentemente de `efeitosInicio`. -/
theorem produzEfeitosEm_false_a_partir_termino
    (vigenciaInicio fim dia : Int) (efeitosInicio : Option Int)
    (h : fim ≤ dia) :
    produzEfeitosEm vigenciaInicio (some fim) efeitosInicio dia = false := by
  have hnot : ¬ dia < fim := by omega
  simp [produzEfeitosEm, emIntervaloHalfOpen, hnot]

/-! ## Intervalos inteiros (`faixas-*` e `condicao-impossivel`) -/

inductive Extremo where
  | inferior
  | superior
  deriving DecidableEq

abbrev Lado := Option (Int × Bool)

def maisRestritivo (a b : Lado) (ext : Extremo) : Lado :=
  match a, b with
  | none, x => x
  | x, none => x
  | some (va, ia), some (vb, ib) =>
    let aGanha := match ext with
      | .inferior => decide (va > vb) || (decide (va = vb) && !ia)
      | .superior => decide (va < vb) || (decide (va = vb) && !ia)
    some (if aGanha then (va, ia) else (vb, ib))

def satisfaz (x : Int) (l : Lado) (ext : Extremo) : Bool :=
  match l, ext with
  | none, _ => true
  | some (v, true), .inferior => decide (x ≥ v)
  | some (v, true), .superior => decide (x ≤ v)
  | some (v, false), .inferior => decide (x > v)
  | some (v, false), .superior => decide (x < v)

def satisfazIntervalo (x : Int) (min max : Lado) : Bool :=
  satisfaz x min .inferior && satisfaz x max .superior

def intervaloVazio (min max : Lado) : Bool :=
  match min, max with
  | some (a, true), some (b, true) => decide (a > b)
  | some (a, true), some (b, false) => decide (a ≥ b)
  | some (a, false), some (b, true) => decide (a ≥ b)
  | some (a, false), some (b, false) => decide (a ≥ b) || decide (a + 1 = b)
  | _, _ => false

def intervaloIntersecao (minA maxA minB maxB : Lado) : Option (Int × Int) :=
  match maisRestritivo minA minB .inferior, maisRestritivo maxA maxB .superior with
  | some (loRaw, incLo), some (hiRaw, incHi) =>
    let lo := if incLo then loRaw else loRaw + 1
    let hi := if incHi then hiRaw else hiRaw - 1
    if lo ≤ hi then some (lo, hi) else none
  | _, _ => none

def intervaloBuraco (maxA minB : Lado) : Option (Int × Int) :=
  match maxA, minB with
  | some (va, incA), some (vb, incB) =>
    let lo := if incA then va + 1 else va
    let hi := if incB then vb - 1 else vb
    if lo ≤ hi then some (lo, hi) else none
  | _, _ => none

/-- Garante, para todo `x : Int`, limites `a`, `b` e extremo `ext`, que `maisRestritivo`
preserva exatamente a conjunção de `satisfaz`; não garante que o extrator textual de
`condicoes.rs` leu corretamente os operadores da norma. -/
theorem maisRestritivo_spec (x : Int) (a b : Lado) (ext : Extremo) :
    satisfaz x (maisRestritivo a b ext) ext = (satisfaz x a ext && satisfaz x b ext) := by
  cases a with
  | none => simp [maisRestritivo, satisfaz]
  | some p =>
    rcases p with ⟨va, ia⟩
    cases b with
    | none => simp [maisRestritivo, satisfaz]
    | some q =>
      rcases q with ⟨vb, ib⟩
      cases ext <;> cases ia <;> cases ib <;>
        dsimp only [maisRestritivo] <;>
        split <;>
        rename_i hcond <;>
        simp only [Bool.or_eq_true, Bool.not_true, Bool.not_false,
          decide_eq_true_eq, Bool.and_false, Bool.or_false, Bool.and_true] at hcond <;>
        rw [Bool.eq_iff_iff] <;>
        simp only [satisfaz, Bool.and_eq_true, decide_eq_true_eq] <;>
        omega

/-- Garante, para quaisquer limites `min` e `max`, que `intervaloVazio min max = true` sse
não existe nenhum inteiro `x` que satisfaça ambos os limites; não garante fidelidade da
extração textual em `condicoes.rs`. -/
theorem intervaloVazio_iff (min max : Lado) :
    intervaloVazio min max = true ↔ ∀ x : Int, satisfazIntervalo x min max = false := by
  cases min with
  | none =>
    cases max with
    | none =>
      simp only [intervaloVazio, satisfazIntervalo, satisfaz, Bool.and_self, Bool.false_eq_true,
        false_iff]
      intro h; exact Bool.noConfusion (h 0)
    | some q =>
      rcases q with ⟨b, ib⟩
      simp only [intervaloVazio, Bool.false_eq_true, false_iff]
      intro h
      have hx := h (b - 1)
      cases ib <;> simp [satisfazIntervalo, satisfaz] at hx <;> omega
  | some p =>
    rcases p with ⟨a, ia⟩
    cases max with
    | none =>
      simp only [intervaloVazio, Bool.false_eq_true, false_iff]
      intro h
      have hx := h (a + 1)
      cases ia <;> simp [satisfazIntervalo, satisfaz] at hx <;> omega
    | some q =>
      rcases q with ⟨b, ib⟩
      cases ia <;> cases ib <;> constructor
      · intro h x
        simp only [intervaloVazio, Bool.or_eq_true, decide_eq_true_eq] at h
        simp only [satisfazIntervalo, satisfaz, Bool.and_eq_false_iff, decide_eq_false_iff_not]
        omega
      · intro h
        have hx := h (a + 1)
        simp only [satisfazIntervalo, satisfaz, Bool.and_eq_false_iff, decide_eq_false_iff_not] at hx
        simp only [intervaloVazio, Bool.or_eq_true, decide_eq_true_eq]
        omega
      · intro h x
        simp only [intervaloVazio, decide_eq_true_eq] at h
        simp only [satisfazIntervalo, satisfaz, Bool.and_eq_false_iff, decide_eq_false_iff_not]
        omega
      · intro h
        have hx := h (a + 1)
        simp only [satisfazIntervalo, satisfaz, Bool.and_eq_false_iff, decide_eq_false_iff_not] at hx
        simp only [intervaloVazio, decide_eq_true_eq]
        omega
      · intro h x
        simp only [intervaloVazio, decide_eq_true_eq] at h
        simp only [satisfazIntervalo, satisfaz, Bool.and_eq_false_iff, decide_eq_false_iff_not]
        omega
      · intro h
        have hx := h a
        simp only [satisfazIntervalo, satisfaz, Bool.and_eq_false_iff, decide_eq_false_iff_not] at hx
        simp only [intervaloVazio, decide_eq_true_eq]
        omega
      · intro h x
        simp only [intervaloVazio, decide_eq_true_eq] at h
        simp only [satisfazIntervalo, satisfaz, Bool.and_eq_false_iff, decide_eq_false_iff_not]
        omega
      · intro h
        have hx := h a
        simp only [satisfazIntervalo, satisfaz, Bool.and_eq_false_iff, decide_eq_false_iff_not] at hx
        simp only [intervaloVazio, decide_eq_true_eq]
        omega

/-- Garante, para quaisquer limites `maxA` e `minB`, que `intervaloBuraco maxA minB = some (lo, hi)`
sse `lo ≤ hi` e o intervalo fechado `[lo, hi]` coincide exatamente com os inteiros fora de `maxA`
e fora de `minB` (lacuna entre faixas adjacentes); não garante fidelidade da extração textual. -/
theorem intervaloBuraco_iff (maxA minB : Lado) (lo hi : Int) :
    intervaloBuraco maxA minB = some (lo, hi) →
    lo ≤ hi ∧ ∀ x : Int, (lo ≤ x ∧ x ≤ hi) ↔
      (satisfaz x maxA .superior = false ∧ satisfaz x minB .inferior = false) := by
  intro h
  cases maxA with
  | none => simp [intervaloBuraco] at h
  | some p =>
    rcases p with ⟨va, ia⟩
    cases minB with
    | none => simp [intervaloBuraco] at h
    | some q =>
      rcases q with ⟨vb, ib⟩
      cases ia <;> cases ib <;>
        simp only [intervaloBuraco, Bool.false_eq_true, ↓reduceIte] at h <;> split at h
      all_goals try contradiction
      all_goals
        injection h with hpair
        injection hpair with hlo hhi
        subst hlo; subst hhi
        refine ⟨by assumption, fun x => ?_⟩
        simp [satisfaz]; try omega

/-- Completude de `intervaloBuraco`: quando ambos os limites são finitos, existe inteiro na lacuna
entre `maxA` e `minB` sse `intervaloBuraco maxA minB` devolve `some _`. -/
theorem intervaloBuraco_isSome_iff (va vb : Int) (ia ib : Bool) :
    (intervaloBuraco (some (va, ia)) (some (vb, ib))).isSome = true ↔
      ∃ x : Int, satisfaz x (some (va, ia)) .superior = false ∧
                 satisfaz x (some (vb, ib)) .inferior = false := by
  constructor
  · intro h
    cases hres : intervaloBuraco (some (va, ia)) (some (vb, ib)) with
    | none => rw [hres] at h; simp at h
    | some p =>
      rcases p with ⟨lo, hi⟩
      have ⟨hle, hiff⟩ := intervaloBuraco_iff _ _ lo hi hres
      exact ⟨lo, (hiff lo).mp ⟨Int.le_refl lo, hle⟩⟩
  · intro ⟨x, ha, hb⟩
    cases ia <;> cases ib <;> simp only [satisfaz, decide_eq_false_iff_not] at ha hb <;>
      simp only [intervaloBuraco, Bool.false_eq_true, ↓reduceIte] <;> split <;> first | (simp; done) | omega

/-- Correção de `intervaloIntersecao`: quando devolve `some (lo, hi)`, `lo ≤ hi` e o intervalo
fechado `[lo, hi]` coincide exatamente com os inteiros que satisfazem ambas as faixas; não garante
fidelidade da extração textual em `condicoes.rs`. -/
theorem intervaloIntersecao_correto (minA maxA minB maxB : Lado) (lo hi : Int) :
    intervaloIntersecao minA maxA minB maxB = some (lo, hi) →
    lo ≤ hi ∧ ∀ x : Int, (lo ≤ x ∧ x ≤ hi) ↔
      (satisfazIntervalo x minA maxA = true ∧ satisfazIntervalo x minB maxB = true) := by
  intro h
  unfold intervaloIntersecao at h
  cases hmin : maisRestritivo minA minB .inferior with
  | none => rw [hmin] at h; simp at h
  | some p =>
    rcases p with ⟨loRaw, incLo⟩
    cases hmax : maisRestritivo maxA maxB .superior with
    | none => rw [hmin, hmax] at h; simp at h
    | some q =>
      rcases q with ⟨hiRaw, incHi⟩
      rw [hmin, hmax] at h
      cases incLo <;> cases incHi <;>
        simp only [Bool.false_eq_true, ↓reduceIte] at h <;> split at h
      all_goals try contradiction
      all_goals
        injection h with hpair
        injection hpair with hlo hhi
        subst hlo; subst hhi
        refine ⟨by assumption, fun x => ?_⟩
        have h1 := maisRestritivo_spec x minA minB .inferior
        have h2 := maisRestritivo_spec x maxA maxB .superior
        rw [hmin] at h1
        rw [hmax] at h2
        simp only [satisfazIntervalo, Bool.and_eq_true]
        have h1' : (satisfaz x minA .inferior = true ∧ satisfaz x minB .inferior = true) ↔
            (satisfaz x minA .inferior && satisfaz x minB .inferior) = true := by
          rw [Bool.and_eq_true]
        have h2' : (satisfaz x maxA .superior = true ∧ satisfaz x maxB .superior = true) ↔
            (satisfaz x maxA .superior && satisfaz x maxB .superior) = true := by
          rw [Bool.and_eq_true]
        rw [← h1] at h1'
        rw [← h2] at h2'
        simp only [satisfaz, decide_eq_true_eq] at h1' h2'
        constructor
        · intro hx
          exact ⟨⟨(h1'.mpr (by omega)).1, (h2'.mpr (by omega)).1⟩,
                 ⟨(h1'.mpr (by omega)).2, (h2'.mpr (by omega)).2⟩⟩
        · intro hx
          have a := h1'.mp ⟨hx.1.1, hx.2.1⟩
          have b := h2'.mp ⟨hx.1.2, hx.2.2⟩
          omega

/-! ## Prorrogação de fim de semana (Lei 14.133/2021, art. 183, § 2º — modelo sem feriados) -/

def proximoDiaUtilFds (z : Int) : Int :=
  let w := diaSemana z
  if w == 5 then z + 2
  else if w == 6 then z + 1
  else z

def prazoCorridoFds (inicio prazoDias : Int) : Int :=
  proximoDiaUtilFds (inicio + prazoDias)

/-- Garante que prorrogar sábado/domingo para segunda-feira nunca antecipa a data;
não modela feriados nacionais/locais nem indisponibilidade eletrônica. -/
theorem proximoDiaUtilFds_ge (z : Int) :
    proximoDiaUtilFds z ≥ z := by
  dsimp only [proximoDiaUtilFds]
  split
  · omega
  · split <;> omega

/-- Garante que `proximoDiaUtilFds z` sempre cai em dia útil (segunda a sexta) quando
não há feriados; não modela feriados nem pontos facultativos. -/
theorem proximoDiaUtilFds_eh_dia_util (z : Int) :
    diaUtil (fun _ => false) (proximoDiaUtilFds z) = true := by
  unfold proximoDiaUtilFds diaUtil diaSemana
  have hdiv : 7 * ((z + 3).ediv 7) + (z + 3).emod 7 = z + 3 := Int.mul_ediv_add_emod (z + 3) 7
  by_cases h5 : (z + 3).emod 7 = 5
  · have h0 : (z + 2 + 3).emod 7 = 0 := by
      have heq : z + 2 + 3 = 7 * ((z + 3).ediv 7 + 1) := by rw [Int.mul_add]; omega
      rw [heq]; exact Int.mul_emod_right 7 _
    simp [h5, h0]
  · by_cases h6 : (z + 3).emod 7 = 6
    · have h0 : (z + 1 + 3).emod 7 = 0 := by
        have heq : z + 1 + 3 = 7 * ((z + 3).ediv 7 + 1) := by rw [Int.mul_add]; omega
        rw [heq]; exact Int.mul_emod_right 7 _
      simp [h6, h0]
    · simp [h5, h6]

/-- Garante que `prazoCorridoFds inicio n` nunca vence antes de `inicio + n`. -/
theorem prazoCorridoFds_ge_corrido (inicio n : Int) :
    prazoCorridoFds inicio n ≥ inicio + n :=
  proximoDiaUtilFds_ge (inicio + n)

#auditar_axiomas

end Formal.Nucleo
