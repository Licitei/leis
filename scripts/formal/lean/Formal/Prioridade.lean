import Init.Omega
import Lean.Elab.Tactic.Decide
import Formal.Auditoria
import Formal.Nucleo
import Formal.Parametros14133
import Formal.ReformaTributaria
import Formal.Licitacoes
import Formal.DispensaMEEPP
import Formal.Esferas
import Formal.Lindb

namespace Formal.Prioridade

open Formal.Nucleo

/-! ## Relação explícita de regra geral e exceção com fundamento oficial -/

/-- Relação explícita de prioridade/exceção entre duas regras identificadas por `id`.
Cada exceção cita obrigatoriamente o dispositivo oficial (`fundamento : Fonte`) que a cria,
conferido contra o acervo em `federal/` por `scripts/formal/verificar_ponte_lean.py`. -/
structure ExcecaoDe where
  regraEspecifica : String
  regraGeral : String
  fundamento : Fonte
  deriving DecidableEq

/-- Nenhuma relação `ExcecaoDe` pode declarar uma regra como exceção de si mesma. -/
def ExcecoesIrreflexivas (excecoes : List ExcecaoDe) : Prop :=
  ∀ e ∈ excecoes, e.regraEspecifica ≠ e.regraGeral

/-- Fecho transitivo da relação `ExcecaoDe`: `a` derrota `b` diretamente ou por cadeia
de exceções declaradas. -/
inductive Alcancavel (excecoes : List ExcecaoDe) : String → String → Prop where
  | passo {a b : String} (e : ExcecaoDe) :
      e ∈ excecoes → e.regraEspecifica = a → e.regraGeral = b →
      Alcancavel excecoes a b
  | trans {a b c : String} :
      Alcancavel excecoes a b → Alcancavel excecoes b c →
      Alcancavel excecoes a c

/-- Aciclicidade de `excecoes`: nenhuma regra derrota a si mesma, direta ou indiretamente. -/
def ExcecoesAciclicas (excecoes : List ExcecaoDe) : Prop :=
  ∀ id, ¬ Alcancavel excecoes id id

/-- Verdadeiro se alguma regra específica presente em `disparos` derrota `idGeral` por meio
de uma `ExcecaoDe` declarada em `excecoes`. -/
def derrotadaEm (excecoes : List ExcecaoDe) (disparos : List (String × Fonte × β))
    (idGeral : String) : Bool :=
  excecoes.any fun e =>
    decide (e.regraGeral = idGeral) &&
    disparos.any fun d => decide (d.1 = e.regraEspecifica)

/-- Descarta de `disparos` apenas as regras gerais derrotadas por alguma exceção aplicável
declarada em `excecoes`. Regras sem exceção aplicável — inclusive pares conflitantes sem
prioridade declarada — permanecem intactas. -/
def filtrarDerrotadas (excecoes : List ExcecaoDe) (disparos : List (String × Fonte × β)) :
    List (String × Fonte × β) :=
  disparos.filter fun d => !derrotadaEm excecoes disparos d.1

/-- Aplica um conjunto de regras descartando regras gerais derrotadas por uma exceção
aplicável com `ExcecaoDe` declarada. Qualquer conflito sem prioridade declarada preserva
`Juizo.conflito`. -/
def aplicarComPrioridade [DecidableEq β] (regras : List (Regra α β))
    (excecoes : List ExcecaoDe) (x : α) : Juizo β :=
  classificarDisparos (filtrarDerrotadas excecoes (dispararRegras regras x))

def ehConflito : Juizo β → Bool
  | .conflito _ => true
  | _ => false

def valorDeterminado : Juizo β → Option β
  | .unico v _ _ => some v
  | .confluencia v _ => some v
  | _ => none

/-- Lista todos os pontos de um domínio finito nos quais `aplicarComPrioridade` ainda
produz `Juizo.conflito` (conflito real sem prioridade declarada). -/
def pontosEmConflito [DecidableEq β] (regras : List (Regra α β))
    (excecoes : List ExcecaoDe) (dominio : List α) : List α :=
  dominio.filter fun x => ehConflito (aplicarComPrioridade regras excecoes x)

/-! ## Teoremas gerais de sanidade no kernel -/

/-- Toda relação de exceções acíclica é irreflexiva. -/
theorem excecoesAciclicas_implica_irreflexivas (excecoes : List ExcecaoDe)
    (h : ExcecoesAciclicas excecoes) : ExcecoesIrreflexivas excecoes := by
  intro e he heq
  exact h e.regraEspecifica (.passo e he rfl heq.symm)

private theorem alcancavel_rank_gt (excecoes : List ExcecaoDe) (rank : String → Nat)
    (h : ∀ e ∈ excecoes, rank e.regraEspecifica > rank e.regraGeral)
    {a b : String} (halc : Alcancavel excecoes a b) : rank a > rank b := by
  induction halc with
  | passo e he ha hb =>
    subst ha; subst hb
    exact h e he
  | trans _ _ ih₁ ih₂ => omega

/-- Uma função de ordem estrita `rank : String → Nat` com `rank especifica > rank geral`
em toda aresta garante aciclicidade de `excecoes` (e, por corolário, irreflexividade). -/
theorem excecoesAciclicas_de_rank (excecoes : List ExcecaoDe) (rank : String → Nat)
    (h : ∀ e ∈ excecoes, rank e.regraEspecifica > rank e.regraGeral) :
    ExcecoesAciclicas excecoes := by
  intro id hciclo
  have hgt := alcancavel_rank_gt excecoes rank h hciclo
  omega

/-- A lista vazia de exceções é trivialmente acíclica. -/
theorem excecoesAciclicas_nil : ExcecoesAciclicas [] :=
  excecoesAciclicas_de_rank [] (fun _ => 0) (fun _ h => nomatch h)

/-- Sem exceções declaradas (`[]`), `aplicarComPrioridade` coincide com `aplicar`. -/
theorem aplicarComPrioridade_nil [DecidableEq β] (regras : List (Regra α β)) (x : α) :
    aplicarComPrioridade regras [] x = aplicar regras x := by
  unfold aplicarComPrioridade aplicar filtrarDerrotadas derrotadaEm
  simp only [List.any_nil, Bool.not_false]
  rw [List.filter_eq_self.mpr (fun _ _ => rfl)]

/-- Preservação por equivalência extensional de regras (`RegrasEquiv`). -/
theorem aplicarComPrioridade_congr [DecidableEq β] (rs₁ rs₂ : List (Regra α β))
    (excecoes : List ExcecaoDe) (h : RegrasEquiv rs₁ rs₂) (x : α) :
    aplicarComPrioridade rs₁ excecoes x = aplicarComPrioridade rs₂ excecoes x := by
  unfold aplicarComPrioridade
  rw [dispararRegras_congr rs₁ rs₂ h x]

theorem mem_filtrarDerrotadas_iff (excecoes : List ExcecaoDe)
    (ds : List (String × Fonte × β)) (d : String × Fonte × β) :
    d ∈ filtrarDerrotadas excecoes ds ↔ d ∈ ds ∧ derrotadaEm excecoes ds d.1 = false := by
  simp [filtrarDerrotadas]

/-- Se nenhuma regra disparada em `x` é derrotada por exceção aplicável, `aplicarComPrioridade`
coincide exatamente com `aplicar`. -/
theorem aplicarComPrioridade_eq_aplicar_sem_excecao_aplicavel [DecidableEq β]
    (regras : List (Regra α β)) (excecoes : List ExcecaoDe) (x : α)
    (h : ∀ d ∈ dispararRegras regras x, derrotadaEm excecoes (dispararRegras regras x) d.1 = false) :
    aplicarComPrioridade regras excecoes x = aplicar regras x := by
  unfold aplicarComPrioridade aplicar filtrarDerrotadas
  have hfilt : (dispararRegras regras x).filter
      (fun d => !derrotadaEm excecoes (dispararRegras regras x) d.1) = dispararRegras regras x := by
    rw [List.filter_eq_self]
    intro d hd
    simp [h d hd]
  rw [hfilt]

private theorem existe_max_rank {γ : Type} (f : γ → Nat) :
    ∀ xs : List γ, xs ≠ [] → ∃ m ∈ xs, ∀ y ∈ xs, f y ≤ f m
  | [], h => absurd rfl h
  | [a], _ => ⟨a, List.mem_cons_self, fun y hy => by
      have hy' := List.mem_singleton.mp hy
      subst hy'; exact Nat.le_refl _⟩
  | a :: b :: rest, _ => by
    have ⟨m, hm, hmax⟩ := existe_max_rank f (b :: rest) (by simp)
    by_cases hle : f a ≤ f m
    · refine ⟨m, List.mem_cons_of_mem _ hm, fun y hy => ?_⟩
      rcases List.mem_cons.mp hy with rfl | htail
      · exact hle
      · exact hmax y htail
    · refine ⟨a, List.mem_cons_self, fun y hy => ?_⟩
      rcases List.mem_cons.mp hy with rfl | htail
      · exact Nat.le_refl _
      · have hym := hmax y htail
        omega

/-- Sob uma hierarquia acíclica testemunhada por `rank`, `aplicarComPrioridade` nunca transforma
um disparo não vazio em lacuna (`.vazio`): pelo menos uma regra de rank máximo sobrevive. -/
theorem aplicarComPrioridade_nao_cria_lacuna_de_rank [DecidableEq β]
    (regras : List (Regra α β)) (excecoes : List ExcecaoDe) (x : α)
    (rank : String → Nat)
    (hrank : ∀ e ∈ excecoes, rank e.regraEspecifica > rank e.regraGeral)
    (hex : ∃ r ∈ regras, r.aplica x = true) :
    aplicarComPrioridade regras excecoes x ≠ .vazio := by
  rcases hex with ⟨r, hr, hap⟩
  have hmem : (r.id, r.fonte, r.conclusao x) ∈ dispararRegras regras x :=
    (mem_dispararRegras_iff regras x _).mpr ⟨r, hr, hap, rfl⟩
  have hne : dispararRegras regras x ≠ [] := by
    intro hempty; rw [hempty] at hmem; cases hmem
  rcases existe_max_rank (fun d : String × Fonte × β => rank d.1) (dispararRegras regras x) hne with
    ⟨dmax, hdmax, hmax⟩
  have hnaoDerrotada : derrotadaEm excecoes (dispararRegras regras x) dmax.1 = false := by
    unfold derrotadaEm
    rw [List.any_eq_false]
    intro e he
    simp only [Bool.and_eq_true, decide_eq_true_eq, not_and]
    intro hgeral
    rw [List.any_eq_true]
    rintro ⟨d', hd', hd'id⟩
    have hgt := hrank e he
    have hle := hmax d' hd'
    rw [of_decide_eq_true hd'id] at hle
    rw [hgeral] at hgt
    omega
  have hsurv : dmax ∈ filtrarDerrotadas excecoes (dispararRegras regras x) :=
    (mem_filtrarDerrotadas_iff _ _ _).mpr ⟨hdmax, hnaoDerrotada⟩
  unfold aplicarComPrioridade
  cases hf : filtrarDerrotadas excecoes (dispararRegras regras x) with
  | nil => rw [hf] at hsurv; cases hsurv
  | cons a rest =>
    cases rest with
    | nil => rcases a with ⟨id, f, v⟩; simp [classificarDisparos]
    | cons b rest' =>
      rcases a with ⟨id, f, v⟩
      simp only [classificarDisparos]
      split <;> intro h <;> cases h

/-- Propriedade de não ocultação de conflitos: se duas regras aplicáveis divergem na conclusão e
nenhuma delas é derrotada por exceção aplicável em `excecoes`, `aplicarComPrioridade` preserva
`.conflito` contendo ambos os disparos. -/
theorem aplicarComPrioridade_preserva_conflito_sem_prioridade [DecidableEq β]
    (regras : List (Regra α β)) (excecoes : List ExcecaoDe) (x : α)
    (r₁ r₂ : Regra α β) (h₁ : r₁ ∈ regras) (h₂ : r₂ ∈ regras)
    (ha₁ : r₁.aplica x = true) (ha₂ : r₂.aplica x = true)
    (hne : r₁.conclusao x ≠ r₂.conclusao x)
    (hnd₁ : derrotadaEm excecoes (dispararRegras regras x) r₁.id = false)
    (hnd₂ : derrotadaEm excecoes (dispararRegras regras x) r₂.id = false) :
    ∃ ds, aplicarComPrioridade regras excecoes x = .conflito ds ∧
      (r₁.id, r₁.fonte, r₁.conclusao x) ∈ ds ∧
      (r₂.id, r₂.fonte, r₂.conclusao x) ∈ ds := by
  have hm₁ : (r₁.id, r₁.fonte, r₁.conclusao x) ∈ filtrarDerrotadas excecoes (dispararRegras regras x) :=
    (mem_filtrarDerrotadas_iff _ _ _).mpr
      ⟨(mem_dispararRegras_iff regras x _).mpr ⟨r₁, h₁, ha₁, rfl⟩, hnd₁⟩
  have hm₂ : (r₂.id, r₂.fonte, r₂.conclusao x) ∈ filtrarDerrotadas excecoes (dispararRegras regras x) :=
    (mem_filtrarDerrotadas_iff _ _ _).mpr
      ⟨(mem_dispararRegras_iff regras x _).mpr ⟨r₂, h₂, ha₂, rfl⟩, hnd₂⟩
  unfold aplicarComPrioridade
  cases hf : filtrarDerrotadas excecoes (dispararRegras regras x) with
  | nil => rw [hf] at hm₁; cases hm₁
  | cons a rest =>
    rw [hf] at hm₁ hm₂
    cases rest with
    | nil =>
      have heq₁ := List.mem_singleton.mp hm₁
      have heq₂ := List.mem_singleton.mp hm₂
      exact absurd (congrArg (fun t => t.2.2) (heq₁.trans heq₂.symm)) hne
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

/-- Se uma regra específica `rEsp` aplica-se sem ser derrotada e toda regra sobrevivente após
`filtrarDerrotadas` conclui o mesmo valor `rEsp.conclusao x`, então `aplicarComPrioridade`
resolve o juízo sem conflito (`.unico` ou `.confluencia`) com valor `rEsp.conclusao x`. -/
theorem aplicarComPrioridade_resolve_com_conclusao_unica [DecidableEq β]
    (regras : List (Regra α β)) (excecoes : List ExcecaoDe) (x : α)
    (rEsp : Regra α β) (hEsp : rEsp ∈ regras) (haEsp : rEsp.aplica x = true)
    (hndEsp : derrotadaEm excecoes (dispararRegras regras x) rEsp.id = false)
    (huniq : ∀ d ∈ filtrarDerrotadas excecoes (dispararRegras regras x),
      d.2.2 = rEsp.conclusao x) :
    valorDeterminado (aplicarComPrioridade regras excecoes x) = some (rEsp.conclusao x) ∧
    ∀ ds, aplicarComPrioridade regras excecoes x ≠ .conflito ds := by
  have hmEsp : (rEsp.id, rEsp.fonte, rEsp.conclusao x) ∈
      filtrarDerrotadas excecoes (dispararRegras regras x) :=
    (mem_filtrarDerrotadas_iff _ _ _).mpr
      ⟨(mem_dispararRegras_iff regras x _).mpr ⟨rEsp, hEsp, haEsp, rfl⟩, hndEsp⟩
  unfold aplicarComPrioridade
  cases hf : filtrarDerrotadas excecoes (dispararRegras regras x) with
  | nil => rw [hf] at hmEsp; cases hmEsp
  | cons a rest =>
    rw [hf] at hmEsp huniq
    rcases a with ⟨id, f, v⟩
    have hv : v = rEsp.conclusao x := huniq (id, f, v) List.mem_cons_self
    cases rest with
    | nil =>
      subst hv
      exact ⟨rfl, fun _ h => by cases h⟩
    | cons b rest' =>
      subst hv
      have hall : (b :: rest').all (fun d => decide (d.2.2 = rEsp.conclusao x)) = true := by
        rw [List.all_eq_true]
        intro d hd
        exact decide_eq_true (huniq d (List.mem_cons_of_mem _ hd))
      simp only [classificarDisparos, hall, ↓reduceIte, valorDeterminado]
      exact ⟨trivial, fun _ h => by cases h⟩

/-- Caso canônico de par regra geral + exceção com `ExcecaoDe` declarada: sem prioridade o par
produz `.conflito`, e com prioridade resolve exatamente para `.unico` da regra específica. -/
theorem aplicarComPrioridade_resolve_par_geral_excecao [DecidableEq β]
    (rGeral rEsp : Regra α β) (fundamento : Fonte) (x : α)
    (hid : rEsp.id ≠ rGeral.id)
    (haG : rGeral.aplica x = true) (haE : rEsp.aplica x = true)
    (hne : rGeral.conclusao x ≠ rEsp.conclusao x) :
    (∃ ds, aplicar [rGeral, rEsp] x = .conflito ds) ∧
    aplicarComPrioridade [rGeral, rEsp] [⟨rEsp.id, rGeral.id, fundamento⟩] x =
      .unico (rEsp.conclusao x) rEsp.id rEsp.fonte := by
  constructor
  · rcases aplicar_conflito_se_valores_distintos [rGeral, rEsp] x rGeral rEsp
      List.mem_cons_self (List.mem_cons_of_mem _ List.mem_cons_self) haG haE hne with ⟨ds, hds, _, _⟩
    exact ⟨ds, hds⟩
  · have hneId : ¬ rGeral.id = rEsp.id := fun h => hid h.symm
    simp [aplicarComPrioridade, filtrarDerrotadas, derrotadaEm, dispararRegras,
      classificarDisparos, haG, haE, hneId]

/-- `pontosEmConflito` é vazio se e somente se nenhum ponto do domínio finito entra em `.conflito`. -/
theorem pontosEmConflito_nil_iff [DecidableEq β] (regras : List (Regra α β))
    (excecoes : List ExcecaoDe) (dominio : List α) :
    pontosEmConflito regras excecoes dominio = [] ↔
      ∀ x ∈ dominio, ∀ ds, aplicarComPrioridade regras excecoes x ≠ .conflito ds := by
  unfold pontosEmConflito
  rw [List.filter_eq_nil_iff]
  constructor
  · intro h x hx ds hconfl
    have hf := h x hx
    rw [hconfl] at hf
    exact hf rfl
  · intro h x hx
    cases hj : aplicarComPrioridade regras excecoes x with
    | conflito ds => exact absurd hj (h x hx ds)
    | vazio => simp [ehConflito]
    | unico _ _ _ => simp [ehConflito]
    | confluencia _ _ => simp [ehConflito]

/-! ## Fontes oficiais das exceções declaradas (conferidas contra `federal/` por `verificar_ponte_lean.py`) -/

def fonteEC132ADCT127PU : Fonte :=
  ⟨"federal/br-federal-emenda-constitucional-2023-12-20-132.md", "art. 2º (ADCT, art. 127, caput e parágrafo único)", 629, 631⟩

def fonteLC214Art347Caput : Fonte :=
  ⟨"federal/br-federal-lei-complementar-2025-01-16-214.md", "art. 347, caput", 5439, 5439⟩

def fonteLei14133Art55Par1 : Fonte :=
  ⟨"federal/edicoes/br-federal-lei-2021-04-01-14133-consolidada.md", "art. 55, § 1º", 1288, 1288⟩

def fonteLC123Art48I : Fonte :=
  ⟨"federal/edicoes/br-federal-lei-complementar-2006-12-14-123-planalto.md", "art. 48, I", 1986, 1986⟩

def fonteLC123Art49CaputEIV : Fonte :=
  ⟨"federal/edicoes/br-federal-lei-complementar-2006-12-14-123-planalto.md", "art. 49, caput e IV", 2004, 2016⟩

def fonteLC123Art49IVParteFinal : Fonte :=
  ⟨"federal/edicoes/br-federal-lei-complementar-2006-12-14-123-planalto.md", "art. 49, IV (parte final)", 2016, 2016⟩

/-! ## 1. ReformaTributaria: transição 2026–2028, redução 2029–2032 e tensão ADCT art. 127 p.ú. × LC 214 art. 347 -/

section ReformaTributariaPrioridade

open Formal.ReformaTributaria

private instance : DecidableEq FatoTransicao := fun a b =>
  match a, b with
  | ⟨t₁, a₁, c₁⟩, ⟨t₂, a₂, c₂⟩ =>
    if ht : t₁ = t₂ then
      if ha : a₁ = a₂ then
        if hc : c₁ = c₂ then
          isTrue (by subst ht; subst ha; subst hc; rfl)
        else isFalse (fun h => hc (by cases h; rfl))
      else isFalse (fun h => ha (by cases h; rfl))
    else isFalse (fun h => ht (by cases h; rfl))

def dominioTransicaoReforma : List FatoTransicao :=
  ([.ibsEstadual, .ibsMunicipal, .cbs] : List TributoTransicao).flatMap fun t =>
    ([(2025 : Int), 2026, 2027, 2028, 2029]).flatMap fun a =>
      ([false, true]).map fun c => ⟨t, a, c⟩

def dominioReducaoReforma : List (ImpostoSubstituido × Int) :=
  ([.icms, .iss] : List ImpostoSubstituido).flatMap fun imp =>
    ([(2028 : Int), 2029, 2030, 2031, 2032, 2033]).map fun a => (imp, a)

/-- Regra geral da CBS 2027–2028 na LC 214, art. 347, caput (1ª parte: redução de 0,1 p.p.). -/
def regraLC214Art347Geral : Regra FatoTransicao Aliquota := {
  id := "lc214-art347-regra-geral"
  fonte := fonteLC214Art347Caput
  forca := .estrita
  aplica := fun x => decide (x.tributo = .cbs) && decide (2027 ≤ x.ano) && decide (x.ano ≤ 2028)
  conclusao := fun _ => .referenciaMenos 10
}

/-- Exceção expressa da LC 214, art. 347, caput (parte final): combustíveis sujeitos ao
regime específico (arts. 172 a 180) ficam fora da redução de 0,1 p.p. na alíquota da CBS
(representada por `referenciaMenos 0`). -/
def regraLC214Art347ExcetoCombustivel : Regra FatoTransicao Aliquota := {
  id := "lc214-art347-exceto-combustivel"
  fonte := fonteLC214Art347Caput
  forca := .estrita
  aplica := fun x =>
    decide (x.tributo = .cbs) && decide (2027 ≤ x.ano) && decide (x.ano ≤ 2028) &&
      x.combustivelRegimeEspecifico
  conclusao := fun _ => .referenciaMenos 0
}

/-- Regra constitucional do ADCT, art. 127, parágrafo único (EC 132/2023): reduz em 0,1 p.p.
a alíquota da CBS em 2027–2028 sem exceção expressa para combustíveis. -/
def regraADCT127PU : Regra FatoTransicao Aliquota := {
  id := "ec132-adct127-pu-cbs"
  fonte := fonteEC132ADCT127PU
  forca := .estrita
  aplica := fun x => decide (x.tributo = .cbs) && decide (2027 ≤ x.ano) && decide (x.ano ≤ 2028)
  conclusao := fun _ => .referenciaMenos 10
}

def regrasLC214Art347Isoladas : List (Regra FatoTransicao Aliquota) :=
  [regraLC214Art347Geral, regraLC214Art347ExcetoCombustivel]

/-- Única prioridade legalmente declarada no art. 347, caput da LC 214: a exceção de combustíveis
derrota a regra geral do próprio art. 347, caput. Não existe `ExcecaoDe` constitucional
subordinando o ADCT art. 127, parágrafo único à LC 214. -/
def excecoesReformaLC214 : List ExcecaoDe := [
  ⟨"lc214-art347-exceto-combustivel", "lc214-art347-regra-geral", fonteLC214Art347Caput⟩
]

/-- Conjunto completo da transição 2026–2028 substituindo o filtro implícito de `lc214-art347`
pelo par explícito regra geral + exceção de combustíveis, mantendo intacto o ADCT art. 127 p.ú. -/
def regrasTransicaoComTensaoCombustivel : List (Regra FatoTransicao Aliquota) :=
  (regrasTransicao.filter fun r => r.id != "lc214-art347") ++
    [regraLC214Art347Geral, regraLC214Art347ExcetoCombustivel]

private def rankReformaLC214 : String → Nat
  | "lc214-art347-exceto-combustivel" => 1
  | _ => 0

theorem excecoesReformaLC214_aciclicas : ExcecoesAciclicas excecoesReformaLC214 := by
  apply excecoesAciclicas_de_rank _ rankReformaLC214
  intro e he
  simp only [excecoesReformaLC214, List.mem_singleton] at he
  subst he
  decide

/-- Nos conjuntos existentes `regrasTransicao` e `regrasReducao`, não há nenhum conflito no
domínio finito representativo (30 pontos de transição 2025–2029 e 12 pontos de redução 2028–2033). -/
theorem reforma_regras_existentes_sem_conflito_no_dominio :
    pontosEmConflito regrasTransicao [] dominioTransicaoReforma = [] ∧
    pontosEmConflito regrasReducao [] dominioReducaoReforma = [] := by
  decide +kernel

/-- Dentro da própria LC 214 (art. 347, caput), sem `excecoesReformaLC214` os combustíveis em
2027–2028 conflitam; com a `ExcecaoDe` ancorada no art. 347, caput, não resta conflito algum e
a exceção de combustíveis vence como `.unico`. -/
theorem reforma_lc214_art347_isolado_resolvido_por_excecao :
    pontosEmConflito regrasLC214Art347Isoladas [] dominioTransicaoReforma =
      [⟨.cbs, 2027, true⟩, ⟨.cbs, 2028, true⟩] ∧
    pontosEmConflito regrasLC214Art347Isoladas excecoesReformaLC214 dominioTransicaoReforma = [] ∧
    (∀ a ∈ [(2027 : Int), 2028],
      aplicarComPrioridade regrasLC214Art347Isoladas excecoesReformaLC214 ⟨.cbs, a, true⟩ =
        .unico (.referenciaMenos 0) "lc214-art347-exceto-combustivel" fonteLC214Art347Caput) := by
  decide +kernel

/-- Ao combinar EC 132 (ADCT, art. 127, p.ú.) e LC 214 (art. 347) com apenas a exceção legalmente
fundada (`excecoesReformaLC214`), `lc214-art347-regra-geral` é descartada em combustíveis 2027–2028,
mas o conflito constitucional × legal entre `ec132-adct127-pu-cbs` (`.referenciaMenos 10`) e
`lc214-art347-exceto-combustivel` (`.referenciaMenos 0`) permanece explícito em exatamente dois
pontos do domínio: `(cbs, 2027, true)` e `(cbs, 2028, true)`. O modelo não inventa prioridade nem
julga constitucionalidade. -/
theorem reforma_tensao_adct127_vs_lc214_art347_combustiveis_explicita :
    pontosEmConflito regrasTransicaoComTensaoCombustivel excecoesReformaLC214 dominioTransicaoReforma =
      [⟨.cbs, 2027, true⟩, ⟨.cbs, 2028, true⟩] ∧
    (∀ a ∈ [(2027 : Int), 2028],
      aplicarComPrioridade [regraADCT127PU, regraLC214Art347Geral, regraLC214Art347ExcetoCombustivel]
        excecoesReformaLC214 ⟨.cbs, a, true⟩ =
        .conflito [
          ("ec132-adct127-pu-cbs", fonteEC132ADCT127PU, .referenciaMenos 10),
          ("lc214-art347-exceto-combustivel", fonteLC214Art347Caput, .referenciaMenos 0)
        ]) := by
  decide +kernel

end ReformaTributariaPrioridade

/-! ## 2. Licitacoes: art. 55 (conflitos reais sem prioridade legal) e art. 55, § 1º (exceção expressa) -/

section LicitacoesPrioridade

open Formal.Licitacoes

def dominioLicitacoesAdmissiveis : List Licitacao :=
  todasLicitacoes.filter licitacaoAdmissivelBool

/-- O art. 55 da Lei 14.133/2021 não traz dispositivo legal de prioridade entre as cláusulas
colidentes dos incisos I, II e IV; políticas como maior prazo ou especialidade são doutrinárias,
não `ExcecaoDe` legal. -/
def excecoesArt55 : List ExcecaoDe := []

/-- Lista exaustiva dos 7 pontos admissíveis do art. 55 em que persiste conflito real sem
prioridade legal declarada. -/
def conflitosReaisArt55 : List Licitacao := [
  ⟨.concorrencia, .bemEspecialTIC, .tecnicaEPreco, .naoAplicavel⟩,
  ⟨.concorrencia, .obraOuServicoEspecialEngenharia, .menorPreco, .contratacaoIntegrada⟩,
  ⟨.concorrencia, .obraOuServicoEspecialEngenharia, .menorPreco, .contratacaoSemiIntegrada⟩,
  ⟨.concorrencia, .obraOuServicoEspecialEngenharia, .maiorDesconto, .contratacaoIntegrada⟩,
  ⟨.concorrencia, .obraOuServicoEspecialEngenharia, .maiorDesconto, .contratacaoSemiIntegrada⟩,
  ⟨.concorrencia, .obraOuServicoEspecialEngenharia, .melhorTecnicaOuArtistico, .contratacaoIntegrada⟩,
  ⟨.concorrencia, .obraOuServicoEspecialEngenharia, .tecnicaEPreco, .contratacaoIntegrada⟩
]

theorem licitacoes_art55_conflitos_sem_prioridade_exaustivos :
    ExcecoesAciclicas excecoesArt55 ∧
    pontosEmConflito regrasArt55 excecoesArt55 dominioLicitacoesAdmissiveis = conflitosReaisArt55 ∧
    conflitosReaisArt55.length = 7 ∧
    (∀ l : Licitacao, licitacaoAdmissivel l →
      (ehConflito (aplicarComPrioridade regrasArt55 excecoesArt55 l) = true ↔
        parConflitanteArt55 l)) := by
  refine ⟨excecoesAciclicas_nil, by decide +kernel, rfl, ?_⟩
  intro l h
  unfold excecoesArt55
  rw [aplicarComPrioridade_nil]
  have h1 := art55_nucleo_conflito_equiv_prazosDistintos l h
  have h2 := art55_classificacao_exaustiva_conflitos l h
  have hEq : ehConflito (aplicar regrasArt55 l) = juizoEhConflito (juizoPrazoArt55 l) := by
    unfold juizoPrazoArt55
    cases aplicar regrasArt55 l <;> rfl
  rw [hEq]
  exact h1.trans h2

inductive EfeitoModificacaoEdital where
  | republicarEReabrirPrazo
  | dispensadaReabertura
  deriving DecidableEq

structure FatoModificacaoEdital where
  houveModificacao : Bool
  comprometeFormulacaoPropostas : Bool
  deriving DecidableEq

def dominioModificacaoEdital : List FatoModificacaoEdital :=
  ([false, true]).flatMap fun m => ([false, true]).map fun c => ⟨m, c⟩

/-- Lei 14.133/2021, art. 55, § 1º: regra geral (nova divulgação e mesmos prazos) e exceção
expressa ("exceto quando a alteração não comprometer a formulação das propostas"). -/
def regrasArt55Par1 : List (Regra FatoModificacaoEdital EfeitoModificacaoEdital) := [
  {
    id := "art55-par1-regra-geral"
    fonte := fonteLei14133Art55Par1
    forca := .estrita
    aplica := fun x => x.houveModificacao
    conclusao := fun _ => .republicarEReabrirPrazo
  },
  {
    id := "art55-par1-exceto-sem-comprometimento"
    fonte := fonteLei14133Art55Par1
    forca := .estrita
    aplica := fun x => x.houveModificacao && !x.comprometeFormulacaoPropostas
    conclusao := fun _ => .dispensadaReabertura
  }
]

def excecoesArt55Par1 : List ExcecaoDe := [
  ⟨"art55-par1-exceto-sem-comprometimento", "art55-par1-regra-geral", fonteLei14133Art55Par1⟩
]

private def rankArt55Par1 : String → Nat
  | "art55-par1-exceto-sem-comprometimento" => 1
  | _ => 0

theorem excecoesArt55Par1_aciclicas : ExcecoesAciclicas excecoesArt55Par1 := by
  apply excecoesAciclicas_de_rank _ rankArt55Par1
  intro e he
  simp only [excecoesArt55Par1, List.mem_singleton] at he
  subst he
  decide

theorem licitacoes_art55_par1_excecao_resolve_sem_conflito :
    pontosEmConflito regrasArt55Par1 [] dominioModificacaoEdital = [⟨true, false⟩] ∧
    pontosEmConflito regrasArt55Par1 excecoesArt55Par1 dominioModificacaoEdital = [] ∧
    aplicarComPrioridade regrasArt55Par1 excecoesArt55Par1 ⟨true, false⟩ =
      .unico .dispensadaReabertura "art55-par1-exceto-sem-comprometimento" fonteLei14133Art55Par1 ∧
    aplicarComPrioridade regrasArt55Par1 excecoesArt55Par1 ⟨true, true⟩ =
      .unico .republicarEReabrirPrazo "art55-par1-regra-geral" fonteLei14133Art55Par1 := by
  decide +kernel

end LicitacoesPrioridade

/-! ## 3. DispensaMEEPP: colisão sem prioridade no art. 48 pós-LC 238 e cadeia geral → exceção → contra-exceção do art. 49, IV -/

section DispensaMEEPPPrioridade

open Formal.Parametros14133
open Formal.DispensaMEEPP

/-- Valores de fronteira representativos do Decreto 12.807/2025 para o art. 48 pós-LC 238:
zero, metade truncada do art. 75, II (`3274605`), metade arredondada para cima (`3274606`),
art. 75, II (`6549211`), art. 75, I (`13098420`) e acima do teto (`13098421`). -/
def dominioValoresArt48 : List Nat :=
  [0, 3274605, 3274606, 6549211, 13098420, 13098421]

/-- A LC 238/2026 não declara prioridade textual entre o art. 48, I ("deverá" ME/EPP) e o
art. 48, IV ("poderá" MEI). -/
def excecoesArt48PosLC238 : List ExcecaoDe := []

theorem dispensa_art48_lc238_conflitos_sem_prioridade_exatos :
    ExcecoesAciclicas excecoesArt48PosLC238 ∧
    pontosEmConflito (regrasArt48PosLC238 tabelaDecreto12807 .truncar)
      excecoesArt48PosLC238 dominioValoresArt48 = [0, 3274605] ∧
    pontosEmConflito (regrasArt48PosLC238 tabelaDecreto12807 .arredondarCima)
      excecoesArt48PosLC238 dominioValoresArt48 = [0, 3274605, 3274606] := by
  exact ⟨excecoesAciclicas_nil, by decide +kernel, by decide +kernel⟩

structure FatoArt49IV where
  dentroTetoArt48I : Bool
  origem : OrigemDispensaArt49IV
  dia : Int
  deriving DecidableEq

def dominioArt49IV : List FatoArt49IV :=
  ([true, false]).flatMap fun dt =>
    ([OrigemDispensaArt49IV.lei8666Art24IeII, .lei14133Art75IeII, .outraDispensaOuInexigibilidade]).flatMap fun orig =>
      ([diasNucleo 2023 6 1, diasNucleo 2026 6 1]).map fun d => ⟨dt, orig, d⟩

/-- Cadeia de três níveis da LC 123/2006 (arts. 48, I e 49, caput e IV):
1. Regra geral (`lc123-art48-I-regra-geral`): preferência/exclusividade ME/EPP dentro do teto
   (abstém-se em `.lei14133Art75IeII`, preservando como `.vazio` a lacuna da remissão congelada à
   Lei 8.666 já modelada em `DispensaMEEPP.lean`, sem assumir tacitamente o art. 189 da Lei 14.133).
2. Exceção (`lc123-art49-IV-afasta-dispensa`): art. 49, caput e IV afasta os arts. 47 e 48 na
   dispensa/inexigibilidade.
3. Contra-exceção (`lc123-art49-IV-exceto-24IeII`): parte final do art. 49, IV restaura a
   preferência ME/EPP nas dispensas da Lei 8.666, art. 24, I e II (antes da revogação em 30/12/2023). -/
def regrasArt49IVCadeia : List (Regra FatoArt49IV EfeitoArt49IV) := [
  {
    id := "lc123-art48-I-regra-geral"
    fonte := fonteLC123Art48I
    forca := .estrita
    aplica := fun x => x.dentroTetoArt48I && decide (x.origem ≠ .lei14133Art75IeII)
    conclusao := fun _ => .preferenciaMEEPP
  },
  {
    id := "lc123-art49-IV-afasta-dispensa"
    fonte := fonteLC123Art49CaputEIV
    forca := .estrita
    aplica := fun x =>
      match x.origem with
      | .outraDispensaOuInexigibilidade => true
      | .lei8666Art24IeII => decide (x.dia < dataRevogacaoLei8666)
      | .lei14133Art75IeII => false
    conclusao := fun _ => .afastaBeneficiosArts47e48
  },
  {
    id := "lc123-art49-IV-exceto-24IeII"
    fonte := fonteLC123Art49IVParteFinal
    forca := .estrita
    aplica := fun x =>
      match x.origem with
      | .lei8666Art24IeII => decide (x.dia < dataRevogacaoLei8666)
      | _ => false
    conclusao := fun _ => .preferenciaMEEPP
  }
]

def excecoesArt49IV : List ExcecaoDe := [
  ⟨"lc123-art49-IV-afasta-dispensa", "lc123-art48-I-regra-geral", fonteLC123Art49CaputEIV⟩,
  ⟨"lc123-art49-IV-exceto-24IeII", "lc123-art49-IV-afasta-dispensa", fonteLC123Art49IVParteFinal⟩
]

private def rankArt49IV : String → Nat
  | "lc123-art49-IV-exceto-24IeII" => 2
  | "lc123-art49-IV-afasta-dispensa" => 1
  | _ => 0

theorem excecoesArt49IV_aciclicas : ExcecoesAciclicas excecoesArt49IV := by
  apply excecoesAciclicas_de_rank _ rankArt49IV
  intro e he
  simp only [excecoesArt49IV, List.mem_cons, List.mem_nil_iff, or_false] at he
  rcases he with rfl | rfl <;> decide

theorem dispensa_art49_IV_cadeia_excecao_sem_conflito :
    pontosEmConflito regrasArt49IVCadeia [] dominioArt49IV ≠ [] ∧
    pontosEmConflito regrasArt49IVCadeia excecoesArt49IV dominioArt49IV = [] ∧
    aplicarComPrioridade regrasArt49IVCadeia excecoesArt49IV
      ⟨true, .lei8666Art24IeII, diasNucleo 2023 6 1⟩ =
      .unico .preferenciaMEEPP "lc123-art49-IV-exceto-24IeII" fonteLC123Art49IVParteFinal ∧
    aplicarComPrioridade regrasArt49IVCadeia excecoesArt49IV
      ⟨true, .outraDispensaOuInexigibilidade, diasNucleo 2026 6 1⟩ =
      .unico .afastaBeneficiosArts47e48 "lc123-art49-IV-afasta-dispensa" fonteLC123Art49CaputEIV ∧
    aplicarComPrioridade regrasArt49IVCadeia excecoesArt49IV
      ⟨true, .lei14133Art75IeII, diasNucleo 2026 6 1⟩ = .vazio ∧
    aplicarComPrioridade regrasArt49IVCadeia excecoesArt49IV
      ⟨false, .lei14133Art75IeII, diasNucleo 2026 6 1⟩ = .vazio := by
  decide +kernel

end DispensaMEEPPPrioridade

/-! ## 4. Esferas (CF/88 arts. 22, 24, 25 § 1º, 30 e 32 § 1º): regras e exceções federativas -/

section EsferasPrioridade

open Formal.Esferas

structure FatoEsfera where
  lei : Lei
  leis : List Lei
  data : Int
  deriving DecidableEq

def regrasEsferas : List (Regra FatoEsfera StatusEficacia) := [
  {
    id := "cf-art22-uniao-privativa"
    fonte := fonteCFArt22Caput
    forca := .estrita
    aplica := fun x =>
      ativaEm x.lei x.data &&
      decide (x.lei.materia.legislativa = some .privativaUniao) &&
      decide (x.lei.ente = .uniao)
    conclusao := fun _ => .eficaz
  },
  {
    id := "cf-art22-caput-nao-uniao"
    fonte := fonteCFArt22Caput
    forca := .estrita
    aplica := fun x =>
      ativaEm x.lei x.data &&
      decide (x.lei.materia.legislativa = some .privativaUniao) &&
      decide (x.lei.ente ≠ .uniao)
    conclusao := fun _ => .ineficaz
  },
  {
    id := "cf-art22-pu-delegacao-estado"
    fonte := fonteCFArt22PU
    forca := .estrita
    aplica := fun x =>
      ativaEm x.lei x.data &&
      decide (x.lei.materia.legislativa = some .privativaUniao) &&
      decide (x.lei.ente = .estado) &&
      x.lei.delegadaPorLC
    conclusao := fun _ => .eficaz
  },
  {
    id := "cf-art24-par1-uniao-geral"
    fonte := fonteCFArt24Par1
    forca := .estrita
    aplica := fun x =>
      ativaEm x.lei x.data &&
      decide (x.lei.materia.legislativa = some .concorrente) &&
      decide (x.lei.ente = .uniao) &&
      decide (x.lei.tipo = .normaGeral)
    conclusao := fun _ => .eficaz
  },
  {
    id := "cf-art24-par1-uniao-nao-geral"
    fonte := fonteCFArt24Par1
    forca := .estrita
    aplica := fun x =>
      ativaEm x.lei x.data &&
      decide (x.lei.materia.legislativa = some .concorrente) &&
      decide (x.lei.ente = .uniao) &&
      decide (x.lei.tipo ≠ .normaGeral)
    conclusao := fun _ => .ineficaz
  },
  {
    id := "cf-art24-par3-plena-estadual"
    fonte := fonteCFArt24Par3
    forca := .estrita
    aplica := fun x =>
      ativaEm x.lei x.data &&
      decide (x.lei.materia.legislativa = some .concorrente) &&
      (decide (x.lei.ente = .estado) || decide (x.lei.ente = .df)) &&
      decide (x.lei.tipo = .plena) &&
      x.lei.atendePeculiaridades &&
      !existeFederalGeralAnteriorAtivaNoTopico x.leis x.lei x.data
    conclusao := fun _ => .eficaz
  },
  {
    id := "cf-art24-par3-plena-invalida"
    fonte := fonteCFArt24Par3
    forca := .estrita
    aplica := fun x =>
      ativaEm x.lei x.data &&
      decide (x.lei.materia.legislativa = some .concorrente) &&
      (decide (x.lei.ente = .estado) || decide (x.lei.ente = .df)) &&
      decide (x.lei.tipo = .plena) &&
      (!x.lei.atendePeculiaridades ||
        (existeFederalGeralAnteriorAtivaNoTopico x.leis x.lei x.data &&
          !existeFederalGeralSupervenienteContraria x.leis x.lei x.data))
    conclusao := fun _ => .ineficaz
  },
  {
    id := "cf-art24-par2-suplementar-estadual"
    fonte := fonteCFArt24Par2
    forca := .estrita
    aplica := fun x =>
      ativaEm x.lei x.data &&
      decide (x.lei.materia.legislativa = some .concorrente) &&
      (decide (x.lei.ente = .estado) || decide (x.lei.ente = .df)) &&
      decide (x.lei.tipo = .suplementar) &&
      !existeFederalGeralContraria x.leis x.lei x.data
    conclusao := fun _ => .eficaz
  },
  {
    id := "cf-art24-par2-suplementar-contraria"
    fonte := fonteCFArt24Par2
    forca := .estrita
    aplica := fun x =>
      ativaEm x.lei x.data &&
      decide (x.lei.materia.legislativa = some .concorrente) &&
      (decide (x.lei.ente = .estado) || decide (x.lei.ente = .df)) &&
      decide (x.lei.tipo = .suplementar) &&
      existeFederalGeralContraria x.leis x.lei x.data
    conclusao := fun _ => .ineficaz
  },
  {
    id := "cf-art24-par4-suspensao"
    fonte := fonteCFArt24Par4
    forca := .estrita
    aplica := fun x =>
      ativaEm x.lei x.data &&
      decide (x.lei.materia.legislativa = some .concorrente) &&
      (decide (x.lei.ente = .estado) || decide (x.lei.ente = .df)) &&
      ((decide (x.lei.tipo = .plena) && x.lei.atendePeculiaridades) ||
        decide (x.lei.tipo = .suplementar)) &&
      existeFederalGeralSupervenienteContraria x.leis x.lei x.data
    conclusao := fun _ => .suspensa
  },
  {
    id := "cf-art30-I-local"
    fonte := fonteCFArt30I
    forca := .estrita
    aplica := fun x =>
      ativaEm x.lei x.data &&
      decide (x.lei.materia.legislativa = some .localMunicipal) &&
      (decide (x.lei.ente = .municipio) || decide (x.lei.ente = .df)) &&
      decide (x.lei.tipo = .local)
    conclusao := fun _ => .eficaz
  },
  {
    id := "cf-art30-II-suplementar-municipal"
    fonte := fonteCFArt30II
    forca := .estrita
    aplica := fun x =>
      ativaEm x.lei x.data &&
      (decide (x.lei.materia.legislativa = some .concorrente) ||
        decide (x.lei.materia.legislativa = some (.residualEstado false))) &&
      decide (x.lei.ente = .municipio) &&
      decide (x.lei.tipo = .suplementar) &&
      x.lei.noQueCouber
    conclusao := fun _ => .eficaz
  },
  {
    id := "cf-art30-II-suplementar-inadequada"
    fonte := fonteCFArt30II
    forca := .estrita
    aplica := fun x =>
      ativaEm x.lei x.data &&
      (decide (x.lei.materia.legislativa = some .concorrente) ||
        decide (x.lei.materia.legislativa = some (.residualEstado false))) &&
      decide (x.lei.ente = .municipio) &&
      decide (x.lei.tipo = .suplementar) &&
      !x.lei.noQueCouber
    conclusao := fun _ => .ineficaz
  },
  {
    id := "cf-art30-II-cede-superior"
    fonte := fonteCFArt30II
    forca := .estrita
    aplica := fun x =>
      ativaEm x.lei x.data &&
      (decide (x.lei.materia.legislativa = some .concorrente) ||
        decide (x.lei.materia.legislativa = some (.residualEstado false))) &&
      decide (x.lei.ente = .municipio) &&
      decide (x.lei.tipo = .suplementar) &&
      x.lei.noQueCouber &&
      existeSuperiorContraria x.leis x.lei x.data
    conclusao := fun _ => .ineficaz
  },
  {
    id := "cf-art25-par1-residual-estado-df"
    fonte := fonteCFArt25Par1
    forca := .estrita
    aplica := fun x =>
      ativaEm x.lei x.data &&
      (match x.lei.materia.legislativa with | some (.residualEstado _) => true | _ => false) &&
      (decide (x.lei.ente = .estado) || decide (x.lei.ente = .df))
    conclusao := fun _ => .eficaz
  },
  {
    id := "cf-art25-par1-residual-vedada"
    fonte := fonteCFArt25Par1
    forca := .estrita
    aplica := fun x =>
      ativaEm x.lei x.data &&
      decide (x.lei.materia.legislativa = some (.residualEstado true)) &&
      (decide (x.lei.ente = .estado) || decide (x.lei.ente = .df))
    conclusao := fun _ => .ineficaz
  }
]

def excecoesEsferas : List ExcecaoDe := [
  ⟨"cf-art22-pu-delegacao-estado", "cf-art22-caput-nao-uniao", fonteCFArt22PU⟩,
  ⟨"cf-art24-par4-suspensao", "cf-art24-par3-plena-estadual", fonteCFArt24Par4⟩,
  ⟨"cf-art24-par4-suspensao", "cf-art24-par2-suplementar-contraria", fonteCFArt24Par4⟩,
  ⟨"cf-art30-II-cede-superior", "cf-art30-II-suplementar-municipal", fonteCFArt30II⟩,
  ⟨"cf-art25-par1-residual-vedada", "cf-art25-par1-residual-estado-df", fonteCFArt25Par1⟩
]

private def rankEsferas : String → Nat
  | "cf-art22-pu-delegacao-estado" => 1
  | "cf-art24-par4-suspensao" => 1
  | "cf-art30-II-cede-superior" => 1
  | "cf-art25-par1-residual-vedada" => 1
  | _ => 0

theorem excecoesEsferas_aciclicas : ExcecoesAciclicas excecoesEsferas := by
  apply excecoesAciclicas_de_rank _ rankEsferas
  intro e he
  simp only [excecoesEsferas, List.mem_cons, List.mem_nil_iff, or_false] at he
  rcases he with rfl | rfl | rfl | rfl | rfl <;> decide

private def matPriv : Materia := ⟨"privativa", some .privativaUniao, false⟩
private def matConc : Materia := ⟨"concorrente", some .concorrente, false⟩
private def matLocal : Materia := ⟨"local", some .localMunicipal, false⟩
private def matResLivre : Materia := ⟨"res-livre", some (.residualEstado false), false⟩
private def matResVedada : Materia := ⟨"res-vedada", some (.residualEstado true), false⟩

private def leiFedConc2019 : Lei :=
  ⟨"fed-conc-2019", .uniao, matConc, .normaGeral, 2019, none, 1, 10, true, true, false⟩

private def leiFedConc2022 : Lei :=
  ⟨"fed-conc-2022", .uniao, matConc, .normaGeral, 2022, none, 1, 99, true, true, false⟩

private def leiEstPlena2020Top1 : Lei :=
  ⟨"est-plena-t1", .estado, matConc, .plena, 2020, none, 1, 10, true, true, false⟩

private def leiEstPlena2020Top2 : Lei :=
  ⟨"est-plena-t2", .estado, matConc, .plena, 2020, none, 2, 20, true, true, false⟩

private def leiEstPlena2020Compat : Lei :=
  ⟨"est-plena-compat", .estado, matConc, .plena, 2020, none, 1, 99, true, true, false⟩

private def leiEstSupl2020Contr : Lei :=
  ⟨"est-supl-contr", .estado, matConc, .suplementar, 2020, none, 1, 10, true, true, false⟩

private def leiEstSupl2022Compat : Lei :=
  ⟨"est-supl-compat", .estado, matConc, .suplementar, 2022, none, 1, 99, true, true, false⟩

private def leiMunSuplContr : Lei :=
  ⟨"mun-supl-contr", .municipio, matConc, .suplementar, 2023, none, 1, 10, true, true, false⟩

private def leiMunSuplCompat : Lei :=
  ⟨"mun-supl-compat", .municipio, matConc, .suplementar, 2023, none, 1, 99, true, true, false⟩

private def leiMunSuplFora : Lei :=
  ⟨"mun-supl-fora", .municipio, matConc, .suplementar, 2023, none, 1, 99, true, false, false⟩

private def ordenamentoConc : List Lei :=
  [leiFedConc2022, leiEstPlena2020Top1, leiEstPlena2020Top2, leiEstPlena2020Compat,
   leiEstSupl2020Contr, leiEstSupl2022Compat, leiMunSuplContr, leiMunSuplCompat, leiMunSuplFora]

/-- Domínio finito representativo de `Formal.Esferas` cobrindo os arts. 22 (caput e p.ú.),
24 (§§ 1º a 4º), 25 (§ 1º), 30 (I e II) e 32 (§ 1º) da CF/88. -/
def dominioEsferas : List FatoEsfera := [
  ⟨⟨"fed-priv", .uniao, matPriv, .normaGeral, 2020, none, 1, 1, true, true, false⟩, [], 2022⟩,
  ⟨⟨"est-priv-sem-lc", .estado, matPriv, .plena, 2020, none, 1, 1, true, true, false⟩, [], 2022⟩,
  ⟨⟨"est-priv-com-lc", .estado, matPriv, .plena, 2020, none, 1, 1, true, true, true⟩, [], 2022⟩,
  ⟨⟨"mun-priv-com-lc", .municipio, matPriv, .local, 2020, none, 1, 1, true, true, true⟩, [], 2022⟩,
  ⟨⟨"df-priv-com-lc", .df, matPriv, .plena, 2020, none, 1, 1, true, true, true⟩, [], 2022⟩,
  ⟨leiFedConc2022, ordenamentoConc, 2022⟩,
  ⟨leiEstPlena2020Top1, ordenamentoConc, 2022⟩,
  ⟨leiEstPlena2020Top2, ordenamentoConc, 2022⟩,
  ⟨leiEstPlena2020Compat, ordenamentoConc, 2022⟩,
  ⟨leiEstPlena2020Top1, [leiFedConc2019, leiFedConc2022, leiEstPlena2020Top1], 2022⟩,
  ⟨leiEstSupl2020Contr, ordenamentoConc, 2022⟩,
  ⟨leiEstSupl2022Compat, ordenamentoConc, 2022⟩,
  ⟨leiMunSuplContr, ordenamentoConc, 2023⟩,
  ⟨leiMunSuplCompat, ordenamentoConc, 2023⟩,
  ⟨leiMunSuplFora, ordenamentoConc, 2023⟩,
  ⟨⟨"mun-local", .municipio, matLocal, .local, 2020, none, 1, 1, true, true, false⟩, [], 2022⟩,
  ⟨⟨"df-local", .df, matLocal, .local, 2020, none, 1, 1, true, true, false⟩, [], 2022⟩,
  ⟨⟨"est-res-livre", .estado, matResLivre, .plena, 2020, none, 1, 1, true, true, false⟩, [], 2022⟩,
  ⟨⟨"df-res-livre", .df, matResLivre, .plena, 2020, none, 1, 1, true, true, false⟩, [], 2022⟩,
  ⟨⟨"est-res-vedada", .estado, matResVedada, .plena, 2020, none, 1, 1, true, true, false⟩, [], 2022⟩,
  ⟨⟨"df-res-vedada", .df, matResVedada, .plena, 2020, none, 1, 1, true, true, false⟩, [], 2022⟩
]

theorem esferas_prioridade_sem_conflito_e_coincide_eficaciaEm :
    pontosEmConflito regrasEsferas [] dominioEsferas ≠ [] ∧
    pontosEmConflito regrasEsferas excecoesEsferas dominioEsferas = [] ∧
    dominioEsferas.all (fun x =>
      valorDeterminado (aplicarComPrioridade regrasEsferas excecoesEsferas x) ==
        some (eficaciaEm x.lei x.leis x.data)) = true := by
  decide +kernel

end EsferasPrioridade

/-! ## 5. Lindb: vacatio (art. 1º, caput e § 3º) e vigência/revogação/restauração (art. 2º, caput e § 3º) -/

section LindbPrioridade

open Formal.Lindb

structure FatoVacatioLindb where
  publicacao : Int
  prazoExpresso : Option Int
  republicacao : Option Int
  deriving DecidableEq

def prazoEfetivoVacatio (x : FatoVacatioLindb) : Int :=
  x.prazoExpresso.getD prazoPadraoLindb

def regrasLindbVacatio : List (Regra FatoVacatioLindb Int) := [
  {
    id := "lindb-art1-caput-padrao-45"
    fonte := fonteLindbArt1Caput
    forca := .estrita
    aplica := fun _ => true
    conclusao := fun x => inicioVigenciaPadrao x.publicacao
  },
  {
    id := "lindb-art1-caput-disposicao-contraria"
    fonte := fonteLindbArt1Caput
    forca := .estrita
    aplica := fun x => x.prazoExpresso.isSome
    conclusao := fun x => inicioVigenciaVacatio x.publicacao (prazoEfetivoVacatio x)
  },
  {
    id := "lindb-art1-par3-republicacao"
    fonte := fonteLindbArt1Par3
    forca := .estrita
    aplica := fun x =>
      match x.republicacao with
      | none => false
      | some r => decide (r < inicioVigenciaVacatio x.publicacao (prazoEfetivoVacatio x))
    conclusao := fun x =>
      match x.republicacao with
      | none => inicioVigenciaVacatio x.publicacao (prazoEfetivoVacatio x)
      | some r => inicioVigenciaVacatio r (prazoEfetivoVacatio x)
  }
]

def excecoesLindbVacatio : List ExcecaoDe := [
  ⟨"lindb-art1-caput-disposicao-contraria", "lindb-art1-caput-padrao-45", fonteLindbArt1Caput⟩,
  ⟨"lindb-art1-par3-republicacao", "lindb-art1-caput-padrao-45", fonteLindbArt1Par3⟩,
  ⟨"lindb-art1-par3-republicacao", "lindb-art1-caput-disposicao-contraria", fonteLindbArt1Par3⟩
]

private def rankLindbVacatio : String → Nat
  | "lindb-art1-par3-republicacao" => 2
  | "lindb-art1-caput-disposicao-contraria" => 1
  | _ => 0

theorem excecoesLindbVacatio_aciclicas : ExcecoesAciclicas excecoesLindbVacatio := by
  apply excecoesAciclicas_de_rank _ rankLindbVacatio
  intro e he
  simp only [excecoesLindbVacatio, List.mem_cons, List.mem_nil_iff, or_false] at he
  rcases he with rfl | rfl | rfl <;> decide

def dominioLindbVacatio : List FatoVacatioLindb := [
  ⟨diasNucleo 2025 1 1, none, none⟩,
  ⟨diasNucleo 2025 1 1, none, some (diasNucleo 2025 1 20)⟩,
  ⟨diasNucleo 2025 1 1, none, some (diasNucleo 2025 3 1)⟩,
  ⟨diasNucleo 2019 12 24, some 30, none⟩,
  ⟨diasNucleo 2019 12 24, some 30, some (diasNucleo 2020 1 5)⟩,
  ⟨diasNucleo 2019 12 24, some 30, some (diasNucleo 2020 1 23)⟩
]

def inicioEsperadoVacatio (x : FatoVacatioLindb) : Int :=
  match x.republicacao with
  | none => inicioVigenciaVacatio x.publicacao (prazoEfetivoVacatio x)
  | some r => inicioVigenciaAposRepublicacao x.publicacao r (prazoEfetivoVacatio x)

theorem lindb_vacatio_sem_conflito_e_coincide_modelo :
    pontosEmConflito regrasLindbVacatio [] dominioLindbVacatio ≠ [] ∧
    pontosEmConflito regrasLindbVacatio excecoesLindbVacatio dominioLindbVacatio = [] ∧
    dominioLindbVacatio.all (fun x =>
      valorDeterminado (aplicarComPrioridade regrasLindbVacatio excecoesLindbVacatio x) ==
        some (inicioEsperadoVacatio x)) = true ∧
    valorDeterminado (aplicarComPrioridade regrasLindbVacatio excecoesLindbVacatio
      ⟨diasNucleo 2019 12 24, some 30, none⟩) = some (diasNucleo 2020 1 23) := by
  decide +kernel

structure FatoVigenciaLindb where
  norma : NormaId
  inicioVigencia : Int
  eventos : List EventoNormativo
  data : Int
  deriving DecidableEq

private def maxRevogacaoAte (norma : NormaId) (t : Int) : List EventoNormativo → Option Int
  | [] => none
  | .revogacao _ alvo d :: rest =>
    let tail := maxRevogacaoAte norma t rest
    if alvo = norma ∧ d ≤ t then
      match tail with
      | none => some d
      | some m => some (max d m)
    else tail
  | _ :: rest => maxRevogacaoAte norma t rest

private def maxRestauracaoAte (norma : NormaId) (t : Int) : List EventoNormativo → Option Int
  | [] => none
  | .restauracaoExpressa _ alvo d :: rest =>
    let tail := maxRestauracaoAte norma t rest
    if alvo = norma ∧ d ≤ t then
      match tail with
      | none => some d
      | some m => some (max d m)
    else tail
  | _ :: rest => maxRestauracaoAte norma t rest

def regrasLindbVigencia : List (Regra FatoVigenciaLindb Bool) := [
  {
    id := "lindb-art2-caput-em-vigor"
    fonte := fonteLindbArt2Caput
    forca := .estrita
    aplica := fun x => decide (x.inicioVigencia ≤ x.data)
    conclusao := fun _ => true
  },
  {
    id := "lindb-art2-par3-revogada"
    fonte := fonteLindbArt2Caput
    forca := .estrita
    aplica := fun x =>
      decide (x.inicioVigencia ≤ x.data) &&
      (maxRevogacaoAte x.norma x.data x.eventos).isSome
    conclusao := fun _ => false
  },
  {
    id := "lindb-art2-par3-restauracao-expressa"
    fonte := fonteLindbArt2Par3
    forca := .estrita
    aplica := fun x =>
      decide (x.inicioVigencia ≤ x.data) &&
      match maxRevogacaoAte x.norma x.data x.eventos, maxRestauracaoAte x.norma x.data x.eventos with
      | some dRev, some dRest => decide (dRev ≤ dRest)
      | _, _ => false
    conclusao := fun _ => true
  }
]

def excecoesLindbVigencia : List ExcecaoDe := [
  ⟨"lindb-art2-par3-revogada", "lindb-art2-caput-em-vigor", fonteLindbArt2Caput⟩,
  ⟨"lindb-art2-par3-restauracao-expressa", "lindb-art2-par3-revogada", fonteLindbArt2Par3⟩
]

private def rankLindbVigencia : String → Nat
  | "lindb-art2-par3-restauracao-expressa" => 2
  | "lindb-art2-par3-revogada" => 1
  | _ => 0

theorem excecoesLindbVigencia_aciclicas : ExcecoesAciclicas excecoesLindbVigencia := by
  apply excecoesAciclicas_de_rank _ rankLindbVigencia
  intro e he
  simp only [excecoesLindbVigencia, List.mem_cons, List.mem_nil_iff, or_false] at he
  rcases he with rfl | rfl <;> decide

def dominioLindbVigencia : List FatoVigenciaLindb := [
  ⟨"A", 100, [], 50⟩,
  ⟨"A", 100, [], 100⟩,
  ⟨"A", 100, [.disposicaoAPar "D" "A" 120], 150⟩,
  ⟨"A", 100, [.revogacao "B" "A" 120], 150⟩,
  ⟨"A", 100, [.revogacao "B" "A" 120, .revogacao "C" "B" 140], 150⟩,
  ⟨"A", 100, [.revogacao "B" "A" 120, .revogacao "C" "B" 140, .restauracaoExpressa "C" "A" 140], 150⟩,
  ⟨"A", 100, [.revogacao "B" "A" 120, .restauracaoExpressa "C" "A" 140, .revogacao "E" "A" 160], 170⟩
]

theorem lindb_vigencia_sem_conflito_e_coincide_vigenteEm :
    pontosEmConflito regrasLindbVigencia [] dominioLindbVigencia ≠ [] ∧
    pontosEmConflito regrasLindbVigencia excecoesLindbVigencia dominioLindbVigencia = [] ∧
    dominioLindbVigencia.all (fun x =>
      if x.inicioVigencia ≤ x.data then
        valorDeterminado (aplicarComPrioridade regrasLindbVigencia excecoesLindbVigencia x) ==
          some (vigenteEm x.norma x.inicioVigencia x.eventos x.data)
      else
        aplicarComPrioridade regrasLindbVigencia excecoesLindbVigencia x == .vazio) = true := by
  decide +kernel

end LindbPrioridade

/-! ## Auditoria consolidada dos cinco módulos jurídicos -/

/-- Resumo verificado pelo kernel Lean nos cinco módulos com conjuntos de regras:
- todas as listas de `ExcecaoDe` declaradas são acíclicas (logo irreflexivas);
- nos subconjuntos com exceção expressa em dispositivo oficial, não resta conflito algum no domínio
  finito verificado;
- nos três pontos onde o texto legal não declara prioridade (`ReformaTributaria`: ADCT art. 127 p.ú.
  vs LC 214 art. 347 em combustíveis 2027–2028; `Licitacoes`: 7 combinações admissíveis do art. 55;
  `DispensaMEEPP`: art. 48, I vs IV pós-LC 238 até o teto do MEI), todos os conflitos reais ficam
  explicitamente enumerados e preservados como `Juizo.conflito`. -/
theorem auditoria_prioridade_cinco_modulos :
    ExcecoesAciclicas excecoesReformaLC214 ∧
    ExcecoesAciclicas excecoesArt55 ∧
    ExcecoesAciclicas excecoesArt55Par1 ∧
    ExcecoesAciclicas excecoesArt48PosLC238 ∧
    ExcecoesAciclicas excecoesArt49IV ∧
    ExcecoesAciclicas excecoesEsferas ∧
    ExcecoesAciclicas excecoesLindbVacatio ∧
    ExcecoesAciclicas excecoesLindbVigencia ∧
    pontosEmConflito Formal.ReformaTributaria.regrasTransicao [] dominioTransicaoReforma = [] ∧
    pontosEmConflito Formal.ReformaTributaria.regrasReducao [] dominioReducaoReforma = [] ∧
    pontosEmConflito regrasLC214Art347Isoladas excecoesReformaLC214 dominioTransicaoReforma = [] ∧
    pontosEmConflito regrasTransicaoComTensaoCombustivel excecoesReformaLC214 dominioTransicaoReforma =
      [⟨.cbs, 2027, true⟩, ⟨.cbs, 2028, true⟩] ∧
    pontosEmConflito Formal.Licitacoes.regrasArt55 excecoesArt55 dominioLicitacoesAdmissiveis =
      conflitosReaisArt55 ∧
    pontosEmConflito regrasArt55Par1 excecoesArt55Par1 dominioModificacaoEdital = [] ∧
    pontosEmConflito (Formal.DispensaMEEPP.regrasArt48PosLC238 Formal.Parametros14133.tabelaDecreto12807 .truncar)
      excecoesArt48PosLC238 dominioValoresArt48 = [0, 3274605] ∧
    pontosEmConflito (Formal.DispensaMEEPP.regrasArt48PosLC238 Formal.Parametros14133.tabelaDecreto12807 .arredondarCima)
      excecoesArt48PosLC238 dominioValoresArt48 = [0, 3274605, 3274606] ∧
    pontosEmConflito regrasArt49IVCadeia excecoesArt49IV dominioArt49IV = [] ∧
    pontosEmConflito regrasEsferas excecoesEsferas dominioEsferas = [] ∧
    pontosEmConflito regrasLindbVacatio excecoesLindbVacatio dominioLindbVacatio = [] ∧
    pontosEmConflito regrasLindbVigencia excecoesLindbVigencia dominioLindbVigencia = [] := by
  exact ⟨
    excecoesReformaLC214_aciclicas,
    excecoesAciclicas_nil,
    excecoesArt55Par1_aciclicas,
    excecoesAciclicas_nil,
    excecoesArt49IV_aciclicas,
    excecoesEsferas_aciclicas,
    excecoesLindbVacatio_aciclicas,
    excecoesLindbVigencia_aciclicas,
    reforma_regras_existentes_sem_conflito_no_dominio.1,
    reforma_regras_existentes_sem_conflito_no_dominio.2,
    reforma_lc214_art347_isolado_resolvido_por_excecao.2.1,
    reforma_tensao_adct127_vs_lc214_art347_combustiveis_explicita.1,
    licitacoes_art55_conflitos_sem_prioridade_exaustivos.2.1,
    licitacoes_art55_par1_excecao_resolve_sem_conflito.2.1,
    dispensa_art48_lc238_conflitos_sem_prioridade_exatos.2.1,
    dispensa_art48_lc238_conflitos_sem_prioridade_exatos.2.2,
    dispensa_art49_IV_cadeia_excecao_sem_conflito.2.1,
    esferas_prioridade_sem_conflito_e_coincide_eficaciaEm.2.1,
    lindb_vacatio_sem_conflito_e_coincide_modelo.2.1,
    lindb_vigencia_sem_conflito_e_coincide_vigenteEm.2.1
  ⟩

#auditar_axiomas

end Formal.Prioridade
