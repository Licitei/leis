import Init.Omega
import Formal.Auditoria
import Formal.Nucleo
import Formal.Prazos

/-!
# Modelo formal universal de regras de prazos por código normativo

Estende `Formal.Prazos` com modelos e teoremas **universais** (`∀ util, ∀ janela, ∀ data, ∀ n`)
para:
- **CPC (Lei nº 13.105/2015):** dobras de prazo (arts. 229, 180, 183 e 186, com restrição
  expressa de autos físicos no art. 229, § 2º), disponibilização no DJe (art. 224, §§ 2º e 3º,
  c/c Lei nº 11.419/2006, art. 4º, §§ 3º e 4º), termo inicial por modalidade (art. 231,
  incisos I a IX) e prazos recursais típicos (art. 1.003, § 5º — 15 dias; art. 1.023 — 5 dias);
- **CLT (Decreto-Lei nº 5.452/1943, art. 775)** e **JEC (Lei nº 9.099/1995, art. 12-A)**
  (contagem em dias úteis);
- **CPP (Decreto-Lei nº 3.689/1941, art. 798 e art. 798-A via Lei nº 14.365/2022):** regime
  corrido contínuo com prorrogação apenas do vencimento e suspensão opcional de recesso 20/12–20/01;
- **Processo Administrativo Federal (Lei nº 9.784/1999, art. 66)** e **PAF Tributário
  (Decreto nº 70.235/1972, art. 5º):** regimes corridos com prorrogação.

Zero `sorry`, zero `native_decide`, zero `decide` em caso fixo, axiomas restritos a
`[propext, Classical.choice, Quot.sound]` via `#auditar_axiomas`.
Não prova correspondência automática entre texto legal e modelo nem refinamento Aeneas.
-/

namespace Formal.PrazosCodigos

open Formal.Nucleo
open Formal.Prazos

/-! ## Âncoras no corpus `federal/` -/

def fonteCpcArt180 : Fonte :=
  ⟨"federal/br-federal-lei-2015-03-16-13105.md", "art. 180, caput", 2013, 2013⟩

def fonteCpcArt183 : Fonte :=
  ⟨"federal/br-federal-lei-2015-03-16-13105.md", "art. 183, caput", 2035, 2035⟩

def fonteCpcArt186 : Fonte :=
  ⟨"federal/br-federal-lei-2015-03-16-13105.md", "art. 186, caput", 2057, 2057⟩

def fonteCpcArt224Par2 : Fonte :=
  ⟨"federal/br-federal-lei-2015-03-16-13105.md", "art. 224, § 2º", 2391, 2391⟩

def fonteCpcArt229 : Fonte :=
  ⟨"federal/br-federal-lei-2015-03-16-13105.md", "art. 229, caput", 2427, 2427⟩

def fonteCpcArt229Par2 : Fonte :=
  ⟨"federal/br-federal-lei-2015-03-16-13105.md", "art. 229, § 2º", 2431, 2431⟩

def fonteCpcArt231 : Fonte :=
  ⟨"federal/br-federal-lei-2015-03-16-13105.md", "art. 231, caput e I a IX", 2439, 2457⟩

def fonteCpcArt1003Par5 : Fonte :=
  ⟨"federal/br-federal-lei-2015-03-16-13105.md", "art. 1.003, § 5º", 10737, 10737⟩

def fonteCpcArt1023 : Fonte :=
  ⟨"federal/br-federal-lei-2015-03-16-13105.md", "art. 1.023, caput", 11021, 11021⟩

def fonteLei11419Art4Par3e4 : Fonte :=
  ⟨"federal/br-federal-lei-2006-12-19-11419.md", "art. 4º, §§ 3º e 4º", 105, 107⟩

def fonteCltArt775 : Fonte :=
  ⟨"federal/br-federal-decreto-lei-1943-05-01-5452.md", "art. 775, caput", 5662, 5662⟩

def fonteJecArt12A : Fonte :=
  ⟨"federal/br-federal-lei-1995-09-26-9099.md", "art. 12-A", 163, 163⟩

def fonteCppArt798 : Fonte :=
  ⟨"federal/br-federal-decreto-lei-1941-10-03-3689.md", "art. 798, caput, §§ 1º e 3º", 4813, 4819⟩

def fonteCppArt798A : Fonte :=
  ⟨"federal/br-federal-lei-2022-06-02-14365.md", "art. 4º (CPP, art. 798-A)", 267, 275⟩

def fonteLei9784Art66 : Fonte :=
  ⟨"federal/br-federal-lei-1999-01-29-9784.md", "art. 66, caput, §§ 1º e 2º", 505, 509⟩

def fontePafDec70235Art5 : Fonte :=
  ⟨"federal/br-federal-decreto-1972-03-06-70235.md", "art. 5º, caput e parágrafo único", 31, 33⟩

/-! ## Lemas auxiliares universais sobre `proximoUtil` e `avancarUteis` -/

theorem proximoUtil_le_de_util (util : Int → Bool) (janela : Nat) (z d : Int)
    (hzd : z ≤ d) (hd : util d = true) :
    proximoUtil util z janela ≤ d := by
  by_cases hlt : d < proximoUtil util z janela
  · have hfalse : util d = false := proximoUtil_nenhum_antes util z janela d hzd hlt
    rw [hd] at hfalse
    cases hfalse
  · omega

theorem avancarUteis_ge_corridos (util : Int → Bool) (janela : Nat) (comeco : Int) (n : Nat) :
    avancarUteis util janela comeco n ≥ comeco + n := by
  induction n with
  | zero => simp [avancarUteis]
  | succ k ih =>
    have hgt := avancarUteis_succ_gt util janela comeco k
    omega

/-! ## 1. Dobras no CPC (arts. 229, 180, 183 e 186) e prazos recursais -/

/-- Prazo dobrado em dias úteis no CPC (`2 * n` dias úteis). -/
def prazoDobradoCpc (util : Int → Bool) (janela : Nat) (comeco : Int) (n : Nat) : Int :=
  vencimentoUteisCpc util janela comeco (2 * n)

/-- Multiplicador do art. 229 do CPC: dobra apenas com procuradores distintos em autos físicos (§ 2º). -/
def multiplicadorArt229 (procuradoresDistintos autosFisicos : Bool) : Nat :=
  if procuradoresDistintos && autosFisicos then 2 else 1

def vencimentoArt229 (util : Int → Bool) (janela : Nat) (comeco : Int) (n : Nat)
    (procuradoresDistintos autosFisicos : Bool) : Int :=
  vencimentoUteisCpc util janela comeco (multiplicadorArt229 procuradoresDistintos autosFisicos * n)

/-- Art. 180 do CPC: prazo em dobro para o Ministério Público. -/
def vencimentoArt180 (util : Int → Bool) (janela : Nat) (comeco : Int) (n : Nat) : Int :=
  prazoDobradoCpc util janela comeco n

/-- Art. 183 do CPC: prazo em dobro para a Fazenda Pública. -/
def vencimentoArt183 (util : Int → Bool) (janela : Nat) (comeco : Int) (n : Nat) : Int :=
  prazoDobradoCpc util janela comeco n

/-- Art. 186 do CPC: prazo em dobro para a Defensoria Pública. -/
def vencimentoArt186 (util : Int → Bool) (janela : Nat) (comeco : Int) (n : Nat) : Int :=
  prazoDobradoCpc util janela comeco n

def prazoRecursoCpc : Nat := 15
def prazoEmbargosCpc : Nat := 5

theorem prazoDobradoCpc_eq_2n (util : Int → Bool) (janela : Nat) (comeco : Int) (n : Nat) :
    prazoDobradoCpc util janela comeco n = vencimentoUteisCpc util janela comeco (2 * n) :=
  rfl

theorem prazoDobradoCpc_eq_composicao (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (comeco : Int) (n : Nat) :
    prazoDobradoCpc util janela comeco n =
      vencimentoUteisCpc util janela (vencimentoUteisCpc util janela comeco n) n :=
  (vencimentoUteisCpc_dobra util janela hVivo comeco n).symm

theorem prazoDobradoCpc_eh_dia_util (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (comeco : Int) (n : Nat) :
    util (prazoDobradoCpc util janela comeco n) = true :=
  vencimentoUteisCpc_eh_dia_util util janela hVivo comeco (2 * n)

theorem prazoDobradoCpc_monotono_n (util : Int → Bool) (janela : Nat)
    (comeco : Int) (n₁ n₂ : Nat) (h : n₁ ≤ n₂) :
    prazoDobradoCpc util janela comeco n₁ ≤ prazoDobradoCpc util janela comeco n₂ :=
  vencimentoUteisCpc_monotono_n util janela comeco (2 * n₁) (2 * n₂) (by omega)

theorem prazoDobradoCpc_monotono_data (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (c₁ c₂ : Int) (n : Nat) (h : c₁ ≤ c₂) :
    prazoDobradoCpc util janela c₁ n ≤ prazoDobradoCpc util janela c₂ n :=
  vencimentoUteisCpc_monotono_data util janela hVivo c₁ c₂ (2 * n) h

theorem prazoDobradoCpc_ge_simples (util : Int → Bool) (janela : Nat)
    (comeco : Int) (n : Nat) :
    vencimentoUteisCpc util janela comeco n ≤ prazoDobradoCpc util janela comeco n :=
  vencimentoUteisCpc_monotono_n util janela comeco n (2 * n) (by omega)

theorem vencimentoArt229_autos_fisicos_eq_dobra (util : Int → Bool) (janela : Nat)
    (comeco : Int) (n : Nat) (hProc : procuradoresDistintos = true) (hFis : autosFisicos = true) :
    vencimentoArt229 util janela comeco n procuradoresDistintos autosFisicos =
      prazoDobradoCpc util janela comeco n := by
  simp [vencimentoArt229, multiplicadorArt229, prazoDobradoCpc, hProc, hFis]

theorem vencimentoArt229_autos_fisicos_eq_composicao (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (comeco : Int) (n : Nat)
    (hProc : procuradoresDistintos = true) (hFis : autosFisicos = true) :
    vencimentoArt229 util janela comeco n procuradoresDistintos autosFisicos =
      vencimentoUteisCpc util janela (vencimentoUteisCpc util janela comeco n) n := by
  rw [vencimentoArt229_autos_fisicos_eq_dobra util janela comeco n hProc hFis]
  exact prazoDobradoCpc_eq_composicao util janela hVivo comeco n

theorem vencimentoArt229_autos_eletronicos_sem_dobra (util : Int → Bool) (janela : Nat)
    (comeco : Int) (n : Nat) (procuradoresDistintos : Bool) (hElet : autosFisicos = false) :
    vencimentoArt229 util janela comeco n procuradoresDistintos autosFisicos =
      vencimentoUteisCpc util janela comeco n := by
  simp [vencimentoArt229, multiplicadorArt229, hElet]

theorem vencimentoArt229_eh_dia_util (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (comeco : Int) (n : Nat)
    (procuradoresDistintos autosFisicos : Bool) :
    util (vencimentoArt229 util janela comeco n procuradoresDistintos autosFisicos) = true :=
  vencimentoUteisCpc_eh_dia_util util janela hVivo comeco _

theorem vencimentoArt229_monotono_n (util : Int → Bool) (janela : Nat)
    (comeco : Int) (n₁ n₂ : Nat) (procuradoresDistintos autosFisicos : Bool) (h : n₁ ≤ n₂) :
    vencimentoArt229 util janela comeco n₁ procuradoresDistintos autosFisicos ≤
      vencimentoArt229 util janela comeco n₂ procuradoresDistintos autosFisicos := by
  simp only [vencimentoArt229]
  apply vencimentoUteisCpc_monotono_n
  exact Nat.mul_le_mul_left _ h

theorem vencimentoArt229_monotono_data (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (c₁ c₂ : Int) (n : Nat)
    (procuradoresDistintos autosFisicos : Bool) (h : c₁ ≤ c₂) :
    vencimentoArt229 util janela c₁ n procuradoresDistintos autosFisicos ≤
      vencimentoArt229 util janela c₂ n procuradoresDistintos autosFisicos :=
  vencimentoUteisCpc_monotono_data util janela hVivo c₁ c₂ _ h

theorem vencimentoArt180_eq_2n (util : Int → Bool) (janela : Nat) (comeco : Int) (n : Nat) :
    vencimentoArt180 util janela comeco n = vencimentoUteisCpc util janela comeco (2 * n) := rfl

theorem vencimentoArt180_eq_composicao (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (comeco : Int) (n : Nat) :
    vencimentoArt180 util janela comeco n =
      vencimentoUteisCpc util janela (vencimentoUteisCpc util janela comeco n) n :=
  prazoDobradoCpc_eq_composicao util janela hVivo comeco n

theorem vencimentoArt180_eh_dia_util (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (comeco : Int) (n : Nat) :
    util (vencimentoArt180 util janela comeco n) = true :=
  prazoDobradoCpc_eh_dia_util util janela hVivo comeco n

theorem vencimentoArt180_monotono_n (util : Int → Bool) (janela : Nat)
    (comeco : Int) (n₁ n₂ : Nat) (h : n₁ ≤ n₂) :
    vencimentoArt180 util janela comeco n₁ ≤ vencimentoArt180 util janela comeco n₂ :=
  prazoDobradoCpc_monotono_n util janela comeco n₁ n₂ h

theorem vencimentoArt180_monotono_data (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (c₁ c₂ : Int) (n : Nat) (h : c₁ ≤ c₂) :
    vencimentoArt180 util janela c₁ n ≤ vencimentoArt180 util janela c₂ n :=
  prazoDobradoCpc_monotono_data util janela hVivo c₁ c₂ n h

theorem vencimentoArt183_eq_2n (util : Int → Bool) (janela : Nat) (comeco : Int) (n : Nat) :
    vencimentoArt183 util janela comeco n = vencimentoUteisCpc util janela comeco (2 * n) := rfl

theorem vencimentoArt183_eq_composicao (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (comeco : Int) (n : Nat) :
    vencimentoArt183 util janela comeco n =
      vencimentoUteisCpc util janela (vencimentoUteisCpc util janela comeco n) n :=
  prazoDobradoCpc_eq_composicao util janela hVivo comeco n

theorem vencimentoArt183_eh_dia_util (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (comeco : Int) (n : Nat) :
    util (vencimentoArt183 util janela comeco n) = true :=
  prazoDobradoCpc_eh_dia_util util janela hVivo comeco n

theorem vencimentoArt183_monotono_n (util : Int → Bool) (janela : Nat)
    (comeco : Int) (n₁ n₂ : Nat) (h : n₁ ≤ n₂) :
    vencimentoArt183 util janela comeco n₁ ≤ vencimentoArt183 util janela comeco n₂ :=
  prazoDobradoCpc_monotono_n util janela comeco n₁ n₂ h

theorem vencimentoArt183_monotono_data (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (c₁ c₂ : Int) (n : Nat) (h : c₁ ≤ c₂) :
    vencimentoArt183 util janela c₁ n ≤ vencimentoArt183 util janela c₂ n :=
  prazoDobradoCpc_monotono_data util janela hVivo c₁ c₂ n h

theorem vencimentoArt186_eq_2n (util : Int → Bool) (janela : Nat) (comeco : Int) (n : Nat) :
    vencimentoArt186 util janela comeco n = vencimentoUteisCpc util janela comeco (2 * n) := rfl

theorem vencimentoArt186_eq_composicao (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (comeco : Int) (n : Nat) :
    vencimentoArt186 util janela comeco n =
      vencimentoUteisCpc util janela (vencimentoUteisCpc util janela comeco n) n :=
  prazoDobradoCpc_eq_composicao util janela hVivo comeco n

theorem vencimentoArt186_eh_dia_util (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (comeco : Int) (n : Nat) :
    util (vencimentoArt186 util janela comeco n) = true :=
  prazoDobradoCpc_eh_dia_util util janela hVivo comeco n

theorem vencimentoArt186_monotono_n (util : Int → Bool) (janela : Nat)
    (comeco : Int) (n₁ n₂ : Nat) (h : n₁ ≤ n₂) :
    vencimentoArt186 util janela comeco n₁ ≤ vencimentoArt186 util janela comeco n₂ :=
  prazoDobradoCpc_monotono_n util janela comeco n₁ n₂ h

theorem vencimentoArt186_monotono_data (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (c₁ c₂ : Int) (n : Nat) (h : c₁ ≤ c₂) :
    vencimentoArt186 util janela c₁ n ≤ vencimentoArt186 util janela c₂ n :=
  prazoDobradoCpc_monotono_data util janela hVivo c₁ c₂ n h

theorem embargos_lt_recurso_cpc (util : Int → Bool) (janela : Nat) (comeco : Int) :
    vencimentoUteisCpc util janela comeco prazoEmbargosCpc <
      vencimentoUteisCpc util janela comeco prazoRecursoCpc :=
  avancarUteis_estritamente_crescente_n util janela (diaComecoEfetivo util janela comeco)
    prazoEmbargosCpc prazoRecursoCpc (by unfold prazoEmbargosCpc prazoRecursoCpc; omega)

/-! ## 2. Regime corrido do CPP (art. 798 caput, §§ 1º e 3º; art. 798-A) -/

/-- Vencimento no CPP art. 798 caput, §§ 1º e 3º: prazo contínuo e peremptório, exclui o começo,
inclui o vencimento e prorroga apenas o termo final se não útil. -/
def vencimentoCpp798 (util : Int → Bool) (janela : Nat) (comeco : Int) (n : Nat) : Int :=
  proximoUtil util (comeco + n) janela

theorem vencimentoCpp798_eh_dia_util (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (comeco : Int) (n : Nat) :
    util (vencimentoCpp798 util janela comeco n) = true :=
  proximoUtil_eh_util_de_testemunha util (comeco + n) janela (hVivo (comeco + n))

theorem vencimentoCpp798_ge_nominal (util : Int → Bool) (janela : Nat) (comeco : Int) (n : Nat) :
    vencimentoCpp798 util janela comeco n ≥ comeco + n :=
  proximoUtil_ge util (comeco + n) janela

theorem vencimentoCpp798_exclui_comeco (util : Int → Bool) (janela : Nat)
    (comeco : Int) (n : Nat) (hn : n ≥ 1) :
    vencimentoCpp798 util janela comeco n > comeco := by
  have hge := vencimentoCpp798_ge_nominal util janela comeco n
  omega

theorem vencimentoCpp798_monotono_n (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (comeco : Int) (n₁ n₂ : Nat) (h : n₁ ≤ n₂) :
    vencimentoCpp798 util janela comeco n₁ ≤ vencimentoCpp798 util janela comeco n₂ := by
  simp only [vencimentoCpp798]
  apply proximoUtil_monotono_data util janela hVivo
  omega

theorem vencimentoCpp798_monotono_data (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (c₁ c₂ : Int) (n : Nat) (h : c₁ ≤ c₂) :
    vencimentoCpp798 util janela c₁ n ≤ vencimentoCpp798 util janela c₂ n := by
  simp only [vencimentoCpp798]
  apply proximoUtil_monotono_data util janela hVivo
  omega

theorem vencimentoCpp798_le_vencimentoUteisCpc (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (comeco : Int) (n : Nat) :
    vencimentoCpp798 util janela comeco n ≤ vencimentoUteisCpc util janela comeco n := by
  have hce : comeco ≤ diaComecoEfetivo util janela comeco :=
    proximoUtil_ge util comeco janela
  have hge : diaComecoEfetivo util janela comeco + n ≤ vencimentoUteisCpc util janela comeco n :=
    avancarUteis_ge_corridos util janela (diaComecoEfetivo util janela comeco) n
  have hutil : util (vencimentoUteisCpc util janela comeco n) = true :=
    vencimentoUteisCpc_eh_dia_util util janela hVivo comeco n
  exact proximoUtil_le_de_util util janela (comeco + n) (vencimentoUteisCpc util janela comeco n)
    (by omega) hutil

theorem vencimentoCpp798_eq_nominal_se_termo_util (util : Int → Bool) (janela : Nat)
    (hJanela : janela ≥ 1) (comeco : Int) (n : Nat) (hTermo : util (comeco + n) = true) :
    vencimentoCpp798 util janela comeco n = comeco + n :=
  proximoUtil_eq_self_se_util util (comeco + n) janela hJanela hTermo

/-- Avanço de `n` dias corridos pulando exclusivamente dias em `suspenso` (CPP art. 798-A). -/
def avancarCpp798A (suspenso : Int → Bool) (janela : Nat) (comeco : Int) : Nat → Int
  | 0 => comeco
  | n + 1 => proximoUtil (fun d => !suspenso d) (avancarCpp798A suspenso janela comeco n + 1) janela

/-- Vencimento no CPP art. 798 c/c art. 798-A: avança dias não suspensos e prorroga o termo final
para dia útil se não útil. -/
def vencimentoCpp798A (util suspenso : Int → Bool) (janela : Nat) (comeco : Int) (n : Nat) : Int :=
  proximoUtil util (avancarCpp798A suspenso janela comeco n) janela

theorem avancarCpp798A_ge_corridos (suspenso : Int → Bool) (janela : Nat)
    (comeco : Int) (n : Nat) :
    avancarCpp798A suspenso janela comeco n ≥ comeco + n := by
  induction n with
  | zero => simp [avancarCpp798A]
  | succ k ih =>
    simp only [avancarCpp798A]
    have h := proximoUtil_ge (fun d => !suspenso d) (avancarCpp798A suspenso janela comeco k + 1) janela
    omega

theorem avancarCpp798A_eq_corridos_sem_suspensao (suspenso : Int → Bool) (janela : Nat)
    (hJanela : janela ≥ 1) (comeco : Int) (n : Nat)
    (hSem : ∀ d : Int, suspenso d = false) :
    avancarCpp798A suspenso janela comeco n = comeco + n := by
  induction n with
  | zero => simp [avancarCpp798A]
  | succ k ih =>
    simp only [avancarCpp798A, ih]
    have hns : !suspenso (comeco + (k : Int) + 1) = true := by
      simp [hSem]
    rw [proximoUtil_eq_self_se_util (fun d => !suspenso d) _ janela hJanela hns]
    omega

theorem vencimentoCpp798A_eq_cpp798_sem_suspensao (util suspenso : Int → Bool) (janela : Nat)
    (hJanela : janela ≥ 1) (comeco : Int) (n : Nat)
    (hSem : ∀ d : Int, suspenso d = false) :
    vencimentoCpp798A util suspenso janela comeco n = vencimentoCpp798 util janela comeco n := by
  simp [vencimentoCpp798A, vencimentoCpp798,
    avancarCpp798A_eq_corridos_sem_suspensao suspenso janela hJanela comeco n hSem]

theorem vencimentoCpp798A_eh_dia_util (util suspenso : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (comeco : Int) (n : Nat) :
    util (vencimentoCpp798A util suspenso janela comeco n) = true :=
  proximoUtil_eh_util_de_testemunha util _ janela (hVivo _)

theorem vencimentoCpp798A_exclui_comeco (util suspenso : Int → Bool) (janela : Nat)
    (comeco : Int) (n : Nat) (hn : n ≥ 1) :
    vencimentoCpp798A util suspenso janela comeco n > comeco := by
  have h1 := avancarCpp798A_ge_corridos suspenso janela comeco n
  have h2 := proximoUtil_ge util (avancarCpp798A suspenso janela comeco n) janela
  change proximoUtil util (avancarCpp798A suspenso janela comeco n) janela > comeco
  omega

theorem vencimentoCpp798_le_vencimentoCpp798A (util suspenso : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (comeco : Int) (n : Nat) :
    vencimentoCpp798 util janela comeco n ≤ vencimentoCpp798A util suspenso janela comeco n := by
  have hge := avancarCpp798A_ge_corridos suspenso janela comeco n
  exact proximoUtil_monotono_data util janela hVivo (comeco + n) _ hge

private theorem avancarCpp798A_le_avancarUteis (util suspenso : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela)
    (hSub : ∀ d : Int, util d = true → suspenso d = false)
    (comeco : Int) (n : Nat) :
    avancarCpp798A suspenso janela comeco n ≤ avancarUteis util janela comeco n := by
  have hVivoS : CalendarioVivo (fun d => !suspenso d) janela := by
    intro z
    rcases hVivo z with ⟨k, hk, hu⟩
    refine ⟨k, hk, ?_⟩
    simp [hSub (z + k) hu]
  induction n with
  | zero => simp [avancarCpp798A, avancarUteis]
  | succ k ih =>
    simp only [avancarCpp798A, avancarUteis]
    have hmono : proximoUtil (fun d => !suspenso d) (avancarCpp798A suspenso janela comeco k + 1) janela ≤
        proximoUtil (fun d => !suspenso d) (avancarUteis util janela comeco k + 1) janela :=
      proximoUtil_monotono_data (fun d => !suspenso d) janela hVivoS _ _ (by omega)
    have hu : util (proximoUtil util (avancarUteis util janela comeco k + 1) janela) = true :=
      proximoUtil_eh_util_de_testemunha util _ janela (hVivo _)
    have hns : !suspenso (proximoUtil util (avancarUteis util janela comeco k + 1) janela) = true := by
      simp [hSub _ hu]
    have hge : avancarUteis util janela comeco k + 1 ≤
        proximoUtil util (avancarUteis util janela comeco k + 1) janela :=
      proximoUtil_ge util _ janela
    have hle := proximoUtil_le_de_util (fun d => !suspenso d) janela
      (avancarUteis util janela comeco k + 1) _ hge hns
    omega

theorem vencimentoCpp798A_le_vencimentoUteisCpc (util suspenso : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela)
    (hSub : ∀ d : Int, util d = true → suspenso d = false)
    (comeco : Int) (n : Nat) :
    vencimentoCpp798A util suspenso janela comeco n ≤ vencimentoUteisCpc util janela comeco n := by
  have hce : comeco ≤ diaComecoEfetivo util janela comeco :=
    proximoUtil_ge util comeco janela
  have hVivoS : CalendarioVivo (fun d => !suspenso d) janela := by
    intro z
    rcases hVivo z with ⟨k, hk, hu⟩
    exact ⟨k, hk, by simp [hSub (z + k) hu]⟩
  have h1 : avancarCpp798A suspenso janela comeco n ≤ avancarUteis util janela comeco n :=
    avancarCpp798A_le_avancarUteis util suspenso janela hVivo hSub comeco n
  have h2 : avancarUteis util janela comeco n ≤
      avancarUteis util janela (diaComecoEfetivo util janela comeco) n :=
    avancarUteis_monotono_data util janela hVivo comeco (diaComecoEfetivo util janela comeco) n hce
  have hutil : util (vencimentoUteisCpc util janela comeco n) = true :=
    vencimentoUteisCpc_eh_dia_util util janela hVivo comeco n
  change proximoUtil util (avancarCpp798A suspenso janela comeco n) janela ≤
    avancarUteis util janela (diaComecoEfetivo util janela comeco) n
  exact proximoUtil_le_de_util util janela _ _ (by omega) hutil

theorem vencimentoCpp798A_monotono_n (util suspenso : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (comeco : Int) (n₁ n₂ : Nat) (h : n₁ ≤ n₂) :
    vencimentoCpp798A util suspenso janela comeco n₁ ≤
      vencimentoCpp798A util suspenso janela comeco n₂ := by
  have hStep : ∀ k : Nat, avancarCpp798A suspenso janela comeco k ≤
      avancarCpp798A suspenso janela comeco (k + 1) := by
    intro k
    simp only [avancarCpp798A]
    have hge := proximoUtil_ge (fun d => !suspenso d) (avancarCpp798A suspenso janela comeco k + 1) janela
    omega
  have hAv : avancarCpp798A suspenso janela comeco n₁ ≤ avancarCpp798A suspenso janela comeco n₂ := by
    induction n₂ with
    | zero =>
      have h0 : n₁ = 0 := by omega
      subst h0
      exact Int.le_refl _
    | succ k ih =>
      by_cases hle : n₁ ≤ k
      · have ihk := ih hle
        have hsk := hStep k
        omega
      · have heq : n₁ = k + 1 := by omega
        subst heq
        exact Int.le_refl _
  exact proximoUtil_monotono_data util janela hVivo _ _ hAv

theorem vencimentoCpp798A_monotono_data (util suspenso : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela)
    (hSub : ∀ d : Int, util d = true → suspenso d = false)
    (c₁ c₂ : Int) (n : Nat) (h : c₁ ≤ c₂) :
    vencimentoCpp798A util suspenso janela c₁ n ≤
      vencimentoCpp798A util suspenso janela c₂ n := by
  have hVivoS : CalendarioVivo (fun d => !suspenso d) janela := by
    intro z
    rcases hVivo z with ⟨k, hk, hu⟩
    exact ⟨k, hk, by simp [hSub (z + k) hu]⟩
  have hAv : avancarCpp798A suspenso janela c₁ n ≤ avancarCpp798A suspenso janela c₂ n := by
    induction n with
    | zero => exact h
    | succ k ih =>
      simp only [avancarCpp798A]
      exact proximoUtil_monotono_data (fun d => !suspenso d) janela hVivoS _ _ (by omega)
  exact proximoUtil_monotono_data util janela hVivo _ _ hAv

/-! ## 3. DJe (CPC art. 224 §§ 2º–3º + Lei 11.419/2006 art. 4º §§ 3º–4º) e art. 231 -/

/-- Data da publicação no DJe: primeiro dia útil seguinte ao da disponibilização (`disp`). -/
def publicacaoDje (util : Int → Bool) (janela : Nat) (disp : Int) : Int :=
  proximoUtil util (disp + 1) janela

/-- Vencimento em `n` dias úteis após disponibilização no DJe. -/
def vencimentoDjeCpc (util : Int → Bool) (janela : Nat) (disp : Int) (n : Nat) : Int :=
  vencimentoUteisCpc util janela (publicacaoDje util janela disp) n

theorem publicacaoDje_eh_dia_util (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (disp : Int) :
    util (publicacaoDje util janela disp) = true :=
  proximoUtil_eh_util_de_testemunha util (disp + 1) janela (hVivo (disp + 1))

theorem publicacaoDje_gt_disp (util : Int → Bool) (janela : Nat) (disp : Int) :
    publicacaoDje util janela disp > disp := by
  have h := proximoUtil_ge util (disp + 1) janela
  change proximoUtil util (disp + 1) janela > disp
  omega

theorem vencimentoDjeCpc_eh_dia_util (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (disp : Int) (n : Nat) :
    util (vencimentoDjeCpc util janela disp n) = true :=
  vencimentoUteisCpc_eh_dia_util util janela hVivo (publicacaoDje util janela disp) n

theorem vencimentoDjeCpc_eq_avancar_n_mais_1 (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (disp : Int) (n : Nat) :
    vencimentoDjeCpc util janela disp n = avancarUteis util janela disp (n + 1) := by
  have hJanela : janela ≥ 1 := hVivo.janela_pos
  have hPubUtil : util (publicacaoDje util janela disp) = true :=
    publicacaoDje_eh_dia_util util janela hVivo disp
  have hDia : diaComecoEfetivo util janela (publicacaoDje util janela disp) =
      publicacaoDje util janela disp :=
    proximoUtil_eq_self_se_util util (publicacaoDje util janela disp) janela hJanela hPubUtil
  have hPubAv : publicacaoDje util janela disp = avancarUteis util janela disp 1 := rfl
  calc
    vencimentoDjeCpc util janela disp n
        = avancarUteis util janela (diaComecoEfetivo util janela (publicacaoDje util janela disp)) n := rfl
    _ = avancarUteis util janela (publicacaoDje util janela disp) n := by rw [hDia]
    _ = avancarUteis util janela (avancarUteis util janela disp 1) n := by rw [hPubAv]
    _ = avancarUteis util janela disp (1 + n) := avancarUteis_add util janela disp 1 n
    _ = avancarUteis util janela disp (n + 1) := by congr 1; omega

theorem vencimentoDjeCpc_eq_cpc_n_mais_1_se_disp_util (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (disp : Int) (n : Nat) (hUtil : util disp = true) :
    vencimentoDjeCpc util janela disp n = vencimentoUteisCpc util janela disp (n + 1) := by
  have hJanela : janela ≥ 1 := hVivo.janela_pos
  have hDia : diaComecoEfetivo util janela disp = disp :=
    proximoUtil_eq_self_se_util util disp janela hJanela hUtil
  rw [vencimentoDjeCpc_eq_avancar_n_mais_1 util janela hVivo disp n]
  simp [vencimentoUteisCpc, hDia]

theorem vencimentoDjeCpc_monotono_n (util : Int → Bool) (janela : Nat)
    (disp : Int) (n₁ n₂ : Nat) (h : n₁ ≤ n₂) :
    vencimentoDjeCpc util janela disp n₁ ≤ vencimentoDjeCpc util janela disp n₂ :=
  vencimentoUteisCpc_monotono_n util janela (publicacaoDje util janela disp) n₁ n₂ h

theorem vencimentoDjeCpc_monotono_data (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (d₁ d₂ : Int) (n : Nat) (h : d₁ ≤ d₂) :
    vencimentoDjeCpc util janela d₁ n ≤ vencimentoDjeCpc util janela d₂ n := by
  simp only [vencimentoDjeCpc]
  apply vencimentoUteisCpc_monotono_data util janela hVivo
  exact proximoUtil_monotono_data util janela hVivo (d₁ + 1) (d₂ + 1) (by omega)

theorem vencimentoDjeCpc_gt_publicacao (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (disp : Int) (n : Nat) (hn : n ≥ 1) :
    vencimentoDjeCpc util janela disp n > publicacaoDje util janela disp := by
  have hJanela : janela ≥ 1 := hVivo.janela_pos
  have hPubUtil : util (publicacaoDje util janela disp) = true :=
    publicacaoDje_eh_dia_util util janela hVivo disp
  have hDia : diaComecoEfetivo util janela (publicacaoDje util janela disp) =
      publicacaoDje util janela disp :=
    proximoUtil_eq_self_se_util util (publicacaoDje util janela disp) janela hJanela hPubUtil
  simp only [vencimentoDjeCpc, vencimentoUteisCpc, hDia]
  exact avancarUteis_exclui_comeco util janela (publicacaoDje util janela disp) n hn

/-- Modalidades do termo inicial no art. 231 do CPC (incisos I a IX). -/
inductive ModalidadeArt231 where
  | juntadaAr
  | juntadaMandado
  | atoEscrivao
  | editalDilacao
  | consultaEletronica
  | juntadaCarta
  | publicacaoDje
  | cargaAutos
  | citacaoEletronicaConfirmada
  deriving DecidableEq, Repr

/-- Dia do começo do prazo segundo CPC art. 231, I a IX, a partir da data do evento de referência. -/
def termoInicialArt231 (util : Int → Bool) (janela : Nat)
    (mod : ModalidadeArt231) (evento : Int) : Int :=
  match mod with
  | .juntadaAr => evento
  | .juntadaMandado => evento
  | .atoEscrivao => evento
  | .editalDilacao => proximoUtil util (evento + 1) janela
  | .consultaEletronica => proximoUtil util (evento + 1) janela
  | .juntadaCarta => evento
  | .publicacaoDje => evento
  | .cargaAutos => evento
  | .citacaoEletronicaConfirmada => avancarUteis util janela evento 5

def vencimentoArt231 (util : Int → Bool) (janela : Nat)
    (mod : ModalidadeArt231) (evento : Int) (n : Nat) : Int :=
  vencimentoUteisCpc util janela (termoInicialArt231 util janela mod evento) n

theorem termoInicialArt231_ge_evento (util : Int → Bool) (janela : Nat)
    (mod : ModalidadeArt231) (evento : Int) :
    termoInicialArt231 util janela mod evento ≥ evento := by
  cases mod <;> simp only [termoInicialArt231]
  · exact Int.le_refl _
  · exact Int.le_refl _
  · exact Int.le_refl _
  · have h := proximoUtil_ge util (evento + 1) janela; omega
  · have h := proximoUtil_ge util (evento + 1) janela; omega
  · exact Int.le_refl _
  · exact Int.le_refl _
  · exact Int.le_refl _
  · have h := avancarUteis_ge_corridos util janela evento 5; omega

theorem termoInicialArt231_monotono_data (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (mod : ModalidadeArt231) (e₁ e₂ : Int) (h : e₁ ≤ e₂) :
    termoInicialArt231 util janela mod e₁ ≤ termoInicialArt231 util janela mod e₂ := by
  cases mod <;> simp only [termoInicialArt231]
  · exact h
  · exact h
  · exact h
  · exact proximoUtil_monotono_data util janela hVivo (e₁ + 1) (e₂ + 1) (by omega)
  · exact proximoUtil_monotono_data util janela hVivo (e₁ + 1) (e₂ + 1) (by omega)
  · exact h
  · exact h
  · exact h
  · exact avancarUteis_monotono_data util janela hVivo e₁ e₂ 5 h

theorem vencimentoArt231_eh_dia_util (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (mod : ModalidadeArt231) (evento : Int) (n : Nat) :
    util (vencimentoArt231 util janela mod evento n) = true :=
  vencimentoUteisCpc_eh_dia_util util janela hVivo _ n

theorem vencimentoArt231_monotono_n (util : Int → Bool) (janela : Nat)
    (mod : ModalidadeArt231) (evento : Int) (n₁ n₂ : Nat) (h : n₁ ≤ n₂) :
    vencimentoArt231 util janela mod evento n₁ ≤ vencimentoArt231 util janela mod evento n₂ :=
  vencimentoUteisCpc_monotono_n util janela _ n₁ n₂ h

theorem vencimentoArt231_monotono_data (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (mod : ModalidadeArt231)
    (e₁ e₂ : Int) (n : Nat) (h : e₁ ≤ e₂) :
    vencimentoArt231 util janela mod e₁ n ≤ vencimentoArt231 util janela mod e₂ n :=
  vencimentoUteisCpc_monotono_data util janela hVivo _ _ n
    (termoInicialArt231_monotono_data util janela hVivo mod e₁ e₂ h)

/-! ## 4. CLT art. 775, JEC art. 12-A, Lei 9.784/1999 art. 66 e PAF Decreto 70.235/1972 art. 5º -/

/-- CLT art. 775 (redação Lei nº 13.467/2017): contagem em dias úteis. -/
def vencimentoClt775 (util : Int → Bool) (janela : Nat) (comeco : Int) (n : Nat) : Int :=
  vencimentoUteisCpc util janela comeco n

/-- JEC Lei nº 9.099/1995 art. 12-A (Lei nº 13.728/2018): contagem em dias úteis. -/
def vencimentoJec12A (util : Int → Bool) (janela : Nat) (comeco : Int) (n : Nat) : Int :=
  vencimentoUteisCpc util janela comeco n

/-- Processo Administrativo Federal (Lei nº 9.784/1999, art. 66): contínuos com prorrogação
do vencimento para o primeiro dia útil seguinte. -/
def vencimentoLei9784Art66 (util : Int → Bool) (janela : Nat) (comeco : Int) (n : Nat) : Int :=
  proximoUtil util (comeco + n) janela

/-- PAF Tributário (Decreto nº 70.235/1972, art. 5º, caput e parágrafo único): contínuos, com
início e vencimento apenas em dia de expediente normal. -/
def vencimentoPafArt5 (util : Int → Bool) (janela : Nat) (comeco : Int) : Nat → Int
  | 0 => proximoUtil util comeco janela
  | k + 1 =>
    let comecoEfetivo := proximoUtil util comeco janela
    let inicio := proximoUtil util (comecoEfetivo + 1) janela
    proximoUtil util (inicio + k) janela

theorem vencimentoClt775_eq_uteis (util : Int → Bool) (janela : Nat) (comeco : Int) (n : Nat) :
    vencimentoClt775 util janela comeco n = vencimentoUteisCpc util janela comeco n := rfl

theorem vencimentoClt775_eh_dia_util (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (comeco : Int) (n : Nat) :
    util (vencimentoClt775 util janela comeco n) = true :=
  vencimentoUteisCpc_eh_dia_util util janela hVivo comeco n

theorem vencimentoClt775_monotono_n (util : Int → Bool) (janela : Nat)
    (comeco : Int) (n₁ n₂ : Nat) (h : n₁ ≤ n₂) :
    vencimentoClt775 util janela comeco n₁ ≤ vencimentoClt775 util janela comeco n₂ :=
  vencimentoUteisCpc_monotono_n util janela comeco n₁ n₂ h

theorem vencimentoClt775_monotono_data (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (c₁ c₂ : Int) (n : Nat) (h : c₁ ≤ c₂) :
    vencimentoClt775 util janela c₁ n ≤ vencimentoClt775 util janela c₂ n :=
  vencimentoUteisCpc_monotono_data util janela hVivo c₁ c₂ n h

theorem vencimentoClt775_exclui_comeco (util : Int → Bool) (janela : Nat)
    (comeco : Int) (n : Nat) (hn : n ≥ 1) :
    vencimentoClt775 util janela comeco n > comeco := by
  have h1 := proximoUtil_ge util comeco janela
  have h2 := avancarUteis_exclui_comeco util janela (diaComecoEfetivo util janela comeco) n hn
  change avancarUteis util janela (proximoUtil util comeco janela) n > comeco
  change avancarUteis util janela (proximoUtil util comeco janela) n > proximoUtil util comeco janela at h2
  omega

theorem vencimentoJec12A_eq_uteis (util : Int → Bool) (janela : Nat) (comeco : Int) (n : Nat) :
    vencimentoJec12A util janela comeco n = vencimentoUteisCpc util janela comeco n := rfl

theorem vencimentoJec12A_eh_dia_util (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (comeco : Int) (n : Nat) :
    util (vencimentoJec12A util janela comeco n) = true :=
  vencimentoUteisCpc_eh_dia_util util janela hVivo comeco n

theorem vencimentoJec12A_monotono_n (util : Int → Bool) (janela : Nat)
    (comeco : Int) (n₁ n₂ : Nat) (h : n₁ ≤ n₂) :
    vencimentoJec12A util janela comeco n₁ ≤ vencimentoJec12A util janela comeco n₂ :=
  vencimentoUteisCpc_monotono_n util janela comeco n₁ n₂ h

theorem vencimentoJec12A_monotono_data (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (c₁ c₂ : Int) (n : Nat) (h : c₁ ≤ c₂) :
    vencimentoJec12A util janela c₁ n ≤ vencimentoJec12A util janela c₂ n :=
  vencimentoUteisCpc_monotono_data util janela hVivo c₁ c₂ n h

theorem vencimentoJec12A_exclui_comeco (util : Int → Bool) (janela : Nat)
    (comeco : Int) (n : Nat) (hn : n ≥ 1) :
    vencimentoJec12A util janela comeco n > comeco :=
  vencimentoClt775_exclui_comeco util janela comeco n hn

theorem vencimentoLei9784Art66_eh_dia_util (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (comeco : Int) (n : Nat) :
    util (vencimentoLei9784Art66 util janela comeco n) = true :=
  vencimentoCpp798_eh_dia_util util janela hVivo comeco n

theorem vencimentoLei9784Art66_exclui_comeco (util : Int → Bool) (janela : Nat)
    (comeco : Int) (n : Nat) (hn : n ≥ 1) :
    vencimentoLei9784Art66 util janela comeco n > comeco :=
  vencimentoCpp798_exclui_comeco util janela comeco n hn

theorem vencimentoLei9784Art66_ge_nominal (util : Int → Bool) (janela : Nat)
    (comeco : Int) (n : Nat) :
    vencimentoLei9784Art66 util janela comeco n ≥ comeco + n :=
  vencimentoCpp798_ge_nominal util janela comeco n

theorem vencimentoLei9784Art66_monotono_n (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (comeco : Int) (n₁ n₂ : Nat) (h : n₁ ≤ n₂) :
    vencimentoLei9784Art66 util janela comeco n₁ ≤ vencimentoLei9784Art66 util janela comeco n₂ :=
  vencimentoCpp798_monotono_n util janela hVivo comeco n₁ n₂ h

theorem vencimentoLei9784Art66_monotono_data (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (c₁ c₂ : Int) (n : Nat) (h : c₁ ≤ c₂) :
    vencimentoLei9784Art66 util janela c₁ n ≤ vencimentoLei9784Art66 util janela c₂ n :=
  vencimentoCpp798_monotono_data util janela hVivo c₁ c₂ n h

theorem vencimentoLei9784Art66_le_vencimentoUteisCpc (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (comeco : Int) (n : Nat) :
    vencimentoLei9784Art66 util janela comeco n ≤ vencimentoUteisCpc util janela comeco n :=
  vencimentoCpp798_le_vencimentoUteisCpc util janela hVivo comeco n

theorem vencimentoPafArt5_eh_dia_util (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (comeco : Int) (n : Nat) :
    util (vencimentoPafArt5 util janela comeco n) = true := by
  cases n with
  | zero =>
    simp only [vencimentoPafArt5]
    exact proximoUtil_eh_util_de_testemunha util comeco janela (hVivo comeco)
  | succ k =>
    simp only [vencimentoPafArt5]
    exact proximoUtil_eh_util_de_testemunha util _ janela (hVivo _)

theorem vencimentoPafArt5_exclui_comeco (util : Int → Bool) (janela : Nat)
    (comeco : Int) (n : Nat) (hn : n ≥ 1) :
    vencimentoPafArt5 util janela comeco n > comeco := by
  cases n with
  | zero => omega
  | succ k =>
    simp only [vencimentoPafArt5]
    have h1 := proximoUtil_ge util comeco janela
    have h2 := proximoUtil_ge util (proximoUtil util comeco janela + 1) janela
    have h3 := proximoUtil_ge util (proximoUtil util (proximoUtil util comeco janela + 1) janela + k) janela
    omega

theorem vencimentoPafArt5_monotono_n (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (comeco : Int) (n₁ n₂ : Nat) (h : n₁ ≤ n₂) :
    vencimentoPafArt5 util janela comeco n₁ ≤ vencimentoPafArt5 util janela comeco n₂ := by
  cases n₁ with
  | zero =>
    cases n₂ with
    | zero => exact Int.le_refl _
    | succ k₂ =>
      simp only [vencimentoPafArt5]
      have h1 := proximoUtil_ge util (proximoUtil util comeco janela + 1) janela
      have h2 := proximoUtil_ge util (proximoUtil util (proximoUtil util comeco janela + 1) janela + k₂) janela
      omega
  | succ k₁ =>
    cases n₂ with
    | zero => omega
    | succ k₂ =>
      simp only [vencimentoPafArt5]
      apply proximoUtil_monotono_data util janela hVivo
      omega

theorem vencimentoPafArt5_monotono_data (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (c₁ c₂ : Int) (n : Nat) (h : c₁ ≤ c₂) :
    vencimentoPafArt5 util janela c₁ n ≤ vencimentoPafArt5 util janela c₂ n := by
  cases n with
  | zero =>
    simp only [vencimentoPafArt5]
    exact proximoUtil_monotono_data util janela hVivo c₁ c₂ h
  | succ k =>
    simp only [vencimentoPafArt5]
    have h1 := proximoUtil_monotono_data util janela hVivo c₁ c₂ h
    have h2 := proximoUtil_monotono_data util janela hVivo
      (proximoUtil util c₁ janela + 1) (proximoUtil util c₂ janela + 1) (by omega)
    exact proximoUtil_monotono_data util janela hVivo
      (proximoUtil util (proximoUtil util c₁ janela + 1) janela + k)
      (proximoUtil util (proximoUtil util c₂ janela + 1) janela + k) (by omega)

theorem vencimentoCpp798_le_vencimentoPafArt5 (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (comeco : Int) (n : Nat) :
    vencimentoCpp798 util janela comeco n ≤ vencimentoPafArt5 util janela comeco n := by
  cases n with
  | zero =>
    simp only [vencimentoCpp798, vencimentoPafArt5]
    apply proximoUtil_monotono_data util janela hVivo
    omega
  | succ k =>
    simp only [vencimentoCpp798, vencimentoPafArt5]
    have h1 := proximoUtil_ge util comeco janela
    have h2 := proximoUtil_ge util (proximoUtil util comeco janela + 1) janela
    apply proximoUtil_monotono_data util janela hVivo
    omega

theorem vencimentoPafArt5_le_vencimentoUteisCpc (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (comeco : Int) (n : Nat) :
    vencimentoPafArt5 util janela comeco n ≤ vencimentoUteisCpc util janela comeco n := by
  cases n with
  | zero =>
    simp [vencimentoPafArt5, vencimentoUteisCpc, avancarUteis, diaComecoEfetivo]
  | succ k =>
    simp only [vencimentoPafArt5, vencimentoUteisCpc, diaComecoEfetivo]
    have hAv : avancarUteis util janela (proximoUtil util comeco janela) (k + 1) =
        avancarUteis util janela (proximoUtil util (proximoUtil util comeco janela + 1) janela) k := by
      have h1 : 1 + k = k + 1 := by omega
      rw [← h1, ← avancarUteis_add util janela (proximoUtil util comeco janela) 1 k]
      rfl
    rw [hAv]
    have hge := avancarUteis_ge_corridos util janela
      (proximoUtil util (proximoUtil util comeco janela + 1) janela) k
    have hutil : util (avancarUteis util janela
        (proximoUtil util (proximoUtil util comeco janela + 1) janela) k) = true := by
      cases k with
      | zero =>
        simp only [avancarUteis]
        exact proximoUtil_eh_util_de_testemunha util _ janela (hVivo _)
      | succ k' =>
        exact avancarUteis_eh_dia_util util janela hVivo _ (k' + 1) (Nat.succ_pos k')
    exact proximoUtil_le_de_util util janela _ _ hge hutil

#auditar_axiomas

end Formal.PrazosCodigos
