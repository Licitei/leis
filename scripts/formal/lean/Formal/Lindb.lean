import Init.Omega
import Lean.Elab.Tactic.Decide
import Formal.Auditoria
import Formal.Nucleo

namespace Formal.Lindb

open Formal.Nucleo

def fonteLC95Art8Par1 : Fonte :=
  ⟨"federal/br-federal-lei-complementar-1998-02-26-95.md", "art. 8º, § 1º", 61, 61⟩

def fonteLindbArt1Caput : Fonte :=
  ⟨"federal/br-federal-decreto-lei-1942-09-04-4657.md", "art. 1º, caput", 7, 7⟩

def fonteLindbArt1Par3 : Fonte :=
  ⟨"federal/br-federal-decreto-lei-1942-09-04-4657.md", "art. 1º, § 3º", 13, 13⟩

def fonteLindbArt2Caput : Fonte :=
  ⟨"federal/br-federal-decreto-lei-1942-09-04-4657.md", "art. 2º, caput", 17, 17⟩

def fonteLindbArt2Par1 : Fonte :=
  ⟨"federal/br-federal-decreto-lei-1942-09-04-4657.md", "art. 2º, § 1º", 19, 19⟩

def fonteLindbArt2Par2 : Fonte :=
  ⟨"federal/br-federal-decreto-lei-1942-09-04-4657.md", "art. 2º, § 2º", 21, 21⟩

def fonteLindbArt2Par3 : Fonte :=
  ⟨"federal/br-federal-decreto-lei-1942-09-04-4657.md", "art. 2º, § 3º", 23, 23⟩

def fonteLei13964Epigrafe : Fonte :=
  ⟨"federal/br-federal-lei-2019-12-24-13964.md", "epígrafe", 1, 1⟩

def fonteLei13964Art20 : Fonte :=
  ⟨"federal/br-federal-lei-2019-12-24-13964.md", "art. 20", 1017, 1017⟩

def fonteLei13964DOU : Fonte :=
  ⟨"federal/br-federal-lei-2012-07-24-12694.md", "art. 1º-A, § 3º (nota DOU Lei 13.964/2019)", 51, 51⟩

def prazoPadraoLindb : Int := 45

def ultimoDiaVacatio (publicacao prazoDias : Int) : Int :=
  publicacao + prazoDias - 1

def inicioVigenciaVacatio (publicacao prazoDias : Int) : Int :=
  ultimoDiaVacatio publicacao prazoDias + 1

def inicioVigenciaPadrao (publicacao : Int) : Int :=
  inicioVigenciaVacatio publicacao prazoPadraoLindb

def inicioVigenciaAposRepublicacao (publicacao republicacao prazoDias : Int) : Int :=
  if republicacao < inicioVigenciaVacatio publicacao prazoDias then
    inicioVigenciaVacatio republicacao prazoDias
  else
    inicioVigenciaVacatio publicacao prazoDias

theorem vigencia_lc95_art8par1 (p n : Int) (_hn : n ≥ 1) :
    inicioVigenciaVacatio p n = p + n := by
  unfold inicioVigenciaVacatio ultimoDiaVacatio
  omega

theorem lindb_art1_padrao_45 (p : Int) :
    inicioVigenciaPadrao p = p + 45 := by
  unfold inicioVigenciaPadrao inicioVigenciaVacatio ultimoDiaVacatio prazoPadraoLindb
  omega

theorem lindb_art1par3_republicacao_reinicia (p r n : Int)
    (hpr : p ≤ r) (hr : r < inicioVigenciaVacatio p n) :
    inicioVigenciaAposRepublicacao p r n = r + n ∧
    inicioVigenciaAposRepublicacao p r n ≥ inicioVigenciaVacatio p n := by
  unfold inicioVigenciaAposRepublicacao inicioVigenciaVacatio ultimoDiaVacatio at *
  simp only [hr, ↓reduceIte]
  omega

theorem vacatio_le_dias_uteis (feriado : Int → Bool) (p : Int) (n : Nat) :
    inicioVigenciaVacatio p n ≤ avancarDiasUteis feriado p n := by
  unfold inicioVigenciaVacatio ultimoDiaVacatio
  have h := avancarDiasUteis_ge_corridos feriado p n
  omega

theorem contraste_vacatio_vs_dias_uteis_feriados :
    let p := diasNucleo 2026 1 5
    let semFeriado : Int → Bool := fun _ => false
    let comFeriado : Int → Bool := fun z => z == p + 1
    inicioVigenciaVacatio p 1 = p + 1 ∧
    avancarDiasUteis semFeriado p 1 = p + 1 ∧
    avancarDiasUteis comFeriado p 1 = p + 2 := by
  decide +kernel

theorem exemplo_vacatio_lei13964 :
    inicioVigenciaVacatio (diasNucleo 2019 12 24) 30 = diasNucleo 2020 1 23 := by
  decide +kernel

abbrev NormaId := String

inductive EventoNormativo where
  | revogacao (revogadora revogada : NormaId) (data : Int)
  | restauracaoExpressa (restauradora restaurada : NormaId) (data : Int)
  | disposicaoAPar (nova existente : NormaId) (data : Int)
  deriving DecidableEq

private def maxDataRevogacao (norma : NormaId) (t : Int) : List EventoNormativo → Option Int
  | [] => none
  | .revogacao _ alvo d :: rest =>
    let tail := maxDataRevogacao norma t rest
    if alvo = norma ∧ d ≤ t then
      match tail with
      | none => some d
      | some m => some (max d m)
    else
      tail
  | _ :: rest => maxDataRevogacao norma t rest

private def maxDataRestauracao (norma : NormaId) (t : Int) : List EventoNormativo → Option Int
  | [] => none
  | .restauracaoExpressa _ alvo d :: rest =>
    let tail := maxDataRestauracao norma t rest
    if alvo = norma ∧ d ≤ t then
      match tail with
      | none => some d
      | some m => some (max d m)
    else
      tail
  | _ :: rest => maxDataRestauracao norma t rest

def vigenteEm (norma : NormaId) (inicioVigencia : Int) (eventos : List EventoNormativo) (t : Int) : Bool :=
  if t < inicioVigencia then
    false
  else
    match maxDataRevogacao norma t eventos, maxDataRestauracao norma t eventos with
    | none, _ => true
    | some _, none => false
    | some dRev, some dRest => decide (dRev ≤ dRest)

theorem lindb_art2par3_sem_repristinacao_automatica
    (a b c : NormaId) (hba : b ≠ a) (t0 t1 t2 t : Int)
    (_ht12 : t1 < t2) (ht : t1 ≤ t) :
    vigenteEm a t0 [.revogacao b a t1, .revogacao c b t2] t = false := by
  unfold vigenteEm
  split
  · rfl
  · simp [maxDataRevogacao, maxDataRestauracao, ht, hba]

theorem lindb_art2par3_repristinacao_expressa
    (a b c : NormaId) (hba : b ≠ a) (t0 t1 t2 t : Int)
    (ht0 : t0 ≤ t) (ht12 : t1 < t2) (ht2 : t2 ≤ t) :
    vigenteEm a t0 [.revogacao b a t1, .revogacao c b t2, .restauracaoExpressa c a t2] t = true := by
  unfold vigenteEm
  have hnot : ¬ t < t0 := by omega
  have ht1 : t1 ≤ t := by omega
  have hle : t1 ≤ t2 := by omega
  simp [hnot, maxDataRevogacao, maxDataRestauracao, ht1, ht2, hba, hle]

private theorem maxDataRevogacao_disposicaoAPar_cons
    (norma nova existente : NormaId) (d t : Int) (eventos : List EventoNormativo) :
    maxDataRevogacao norma t (.disposicaoAPar nova existente d :: eventos) =
      maxDataRevogacao norma t eventos :=
  rfl

private theorem maxDataRestauracao_disposicaoAPar_cons
    (norma nova existente : NormaId) (d t : Int) (eventos : List EventoNormativo) :
    maxDataRestauracao norma t (.disposicaoAPar nova existente d :: eventos) =
      maxDataRestauracao norma t eventos :=
  rfl

theorem lindb_art2par2_disposicao_a_par_nao_revoga
    (norma nova existente : NormaId) (inicio d t : Int) (eventos : List EventoNormativo) :
    vigenteEm norma inicio (.disposicaoAPar nova existente d :: eventos) t =
      vigenteEm norma inicio eventos t := by
  unfold vigenteEm
  rw [maxDataRevogacao_disposicaoAPar_cons, maxDataRestauracao_disposicaoAPar_cons]

#auditar_axiomas

end Formal.Lindb
