import Init.Omega
import Formal.Nucleo

/-! Enunciados protegidos de `Formal.Lindb` (verificados por `lake comparator`).
Agentes mexem apenas nas provas em `Formal/Lindb.lean`.
Alterar qualquer definição ou enunciado neste arquivo exige PR separado
explicando a mudança em português e revisão do SWE 2.1. -/

namespace Formal.Lindb

open Formal.Nucleo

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

theorem vigencia_lc95_art8par1 (p n : Int) :
    inicioVigenciaVacatio p n = p + n := by
  sorry

theorem lindb_art1_padrao_45 (p : Int) :
    inicioVigenciaPadrao p = p + 45 := by
  sorry

theorem lindb_art1par3_republicacao_reinicia (p r n : Int)
    (_hn : n ≥ 1) (hpr : p ≤ r) (hr : r < inicioVigenciaVacatio p n) :
    inicioVigenciaAposRepublicacao p r n = r + n ∧
    inicioVigenciaAposRepublicacao p r n ≥ inicioVigenciaVacatio p n := by
  sorry

theorem lindb_art1par4_republicacao_na_vigencia_nao_reinicia (p r n : Int)
    (hr : r ≥ inicioVigenciaVacatio p n) :
    inicioVigenciaAposRepublicacao p r n = inicioVigenciaVacatio p n := by
  sorry

theorem exemplo_vacatio_lei13964 :
    inicioVigenciaVacatio (diasNucleo 2019 12 24) 30 = diasNucleo 2020 1 23 := by
  sorry

abbrev NormaId := String

inductive EventoNormativo where
  | revogacao (revogadora revogada : NormaId) (data : Int)
  | restauracaoExpressa (restauradora restaurada : NormaId) (data : Int)
  | disposicaoAPar (nova existente : NormaId) (data : Int)
  deriving DecidableEq

def maxDataRevogacao (norma : NormaId) (t : Int) : List EventoNormativo → Option Int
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

def maxDataRestauracao (norma : NormaId) (t : Int) : List EventoNormativo → Option Int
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

def foiRevogadaAte (norma : NormaId) (t : Int) (eventos : List EventoNormativo) : Bool :=
  (maxDataRevogacao norma t eventos).isSome

def maxDataRevogacaoComRepristinacao (norma : NormaId) (t : Int)
    (todos : List EventoNormativo) : List EventoNormativo → Option Int
  | [] => none
  | .revogacao revogadora alvo d :: rest =>
    let tail := maxDataRevogacaoComRepristinacao norma t todos rest
    if alvo = norma ∧ d ≤ t ∧ !foiRevogadaAte revogadora t todos then
      match tail with
      | none => some d
      | some m => some (max d m)
    else
      tail
  | _ :: rest => maxDataRevogacaoComRepristinacao norma t todos rest

def vigenteComRepristinacao (norma : NormaId) (inicioVigencia : Int)
    (eventos : List EventoNormativo) (t : Int) : Bool :=
  if t < inicioVigencia then
    false
  else
    match maxDataRevogacaoComRepristinacao norma t eventos eventos,
          maxDataRestauracao norma t eventos with
    | none, _ => true
    | some _, none => false
    | some dRev, some dRest => decide (dRev ≤ dRest)

theorem lindb_art2par3_sem_repristinacao_automatica
    (a b : NormaId) (t0 t1 t : Int) (eventos : List EventoNormativo)
    (ht0 : t0 ≤ t)
    (hrev : EventoNormativo.revogacao b a t1 ∈ eventos) (ht : t1 ≤ t)
    (hsemRest : ∀ r d, EventoNormativo.restauracaoExpressa r a d ∈ eventos → ¬ d ≤ t) :
    vigenteEm a t0 eventos t = false := by
  sorry

theorem lindb_art2par3_repristinacao_expressa
    (a c : NormaId) (t0 t2 t : Int) (eventos : List EventoNormativo)
    (ht0 : t0 ≤ t) (ht2 : t2 ≤ t)
    (hrest : EventoNormativo.restauracaoExpressa c a t2 ∈ eventos)
    (hrevs : ∀ r d, EventoNormativo.revogacao r a d ∈ eventos → d ≤ t2) :
    vigenteEm a t0 eventos t = true := by
  sorry

theorem divergencia_lindb_vs_repristinacao_automatica
    (a b c : NormaId) (hba : b ≠ a) (t0 t1 t2 t : Int)
    (ht0 : t0 ≤ t) (ht12 : t1 < t2) (ht2 : t2 ≤ t) :
    let cadeia := [EventoNormativo.revogacao b a t1, EventoNormativo.revogacao c b t2]
    vigenteEm a t0 cadeia t = false ∧
    vigenteComRepristinacao a t0 cadeia t = true := by
  sorry

theorem lindb_art2par2_disposicao_a_par_nao_revoga
    (norma nova existente : NormaId) (inicio d t : Int) (pre pos : List EventoNormativo) :
    vigenteEm norma inicio (pre ++ .disposicaoAPar nova existente d :: pos) t =
      vigenteEm norma inicio (pre ++ pos) t := by
  sorry

def inicioVigenciaExterior (a m d : Int) : Int × Int × Int :=
  somarMesesLei810 a m d 3

theorem exemplo_lindb_art1par1_exterior_3_meses :
    inicioVigenciaExterior 2025 1 10 = (2025, 4, 10) ∧
    inicioVigenciaExterior 2024 11 30 = (2025, 3, 1) := by
  sorry

def vigenciaOriginalECorrecaoEmVigor (publicacao correcao prazoOriginal prazoCorrecao : Int) :
    Int × Int :=
  (inicioVigenciaVacatio publicacao prazoOriginal,
   inicioVigenciaVacatio correcao prazoCorrecao)

theorem lindb_art1par4_correcao_como_lei_nova
    (publicacao correcao prazoOriginal prazoCorrecao t : Int)
    (hEmVigor : correcao ≥ inicioVigenciaVacatio publicacao prazoOriginal)
    (hPrazo : prazoCorrecao ≥ 1)
    (hJanela : correcao ≤ t ∧ t < correcao + prazoCorrecao) :
    let (vOrig, vCorr) := vigenciaOriginalECorrecaoEmVigor publicacao correcao prazoOriginal prazoCorrecao
    vOrig ≤ t ∧ t < vCorr ∧ vOrig < vCorr := by
  sorry

end Formal.Lindb
