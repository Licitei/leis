import Init.Omega
import Lean.Elab.Tactic.Decide
import Formal.Auditoria

namespace Formal.Constituicao

structure VotacaoArt47 where
  membros : Nat
  favoraveis : Nat
  contrarios : Nat
  abstencoes : Nat

def presentesArt47 (v : VotacaoArt47) : Nat :=
  v.favoraveis + v.contrarios + v.abstencoes

def maioriaSimplesArt47 (v : VotacaoArt47) : Prop :=
  0 < v.membros ∧ 2 * presentesArt47 v > v.membros ∧ v.favoraveis > v.contrarios

def maioriaAbsolutaArt69 (membros favoraveis : Nat) : Prop :=
  0 < membros ∧ 2 * favoraveis > membros

def doisTercosArt51IArt86 (membros favoraveis : Nat) : Prop :=
  0 < membros ∧ 3 * favoraveis ≥ 2 * membros

def turnoPecArt60Par2 (membros favoraveis : Nat) : Prop :=
  0 < membros ∧ 5 * favoraveis ≥ 3 * membros

def pecAprovadaArt60Par2
    (membrosCamara membrosSenado : Nat)
    (camaraTurno1 camaraTurno2 senadoTurno1 senadoTurno2 : Nat) : Prop :=
  turnoPecArt60Par2 membrosCamara camaraTurno1 ∧
  turnoPecArt60Par2 membrosCamara camaraTurno2 ∧
  turnoPecArt60Par2 membrosSenado senadoTurno1 ∧
  turnoPecArt60Par2 membrosSenado senadoTurno2

theorem tresQuintos_implica_maioriaAbsoluta_art60par2_art69
    (membros favoraveis : Nat) (h : turnoPecArt60Par2 membros favoraveis) :
    maioriaAbsolutaArt69 membros favoraveis := by
  unfold turnoPecArt60Par2 at h
  unfold maioriaAbsolutaArt69
  omega

theorem pec_aprovada_tambem_tem_maioriaAbsoluta_art60par2_art69
    (membrosCamara membrosSenado : Nat)
    (camaraTurno1 camaraTurno2 senadoTurno1 senadoTurno2 : Nat)
    (h : pecAprovadaArt60Par2 membrosCamara membrosSenado
      camaraTurno1 camaraTurno2 senadoTurno1 senadoTurno2) :
    maioriaAbsolutaArt69 membrosCamara camaraTurno1 ∧
    maioriaAbsolutaArt69 membrosCamara camaraTurno2 ∧
    maioriaAbsolutaArt69 membrosSenado senadoTurno1 ∧
    maioriaAbsolutaArt69 membrosSenado senadoTurno2 := by
  unfold pecAprovadaArt60Par2 at h
  exact ⟨
    tresQuintos_implica_maioriaAbsoluta_art60par2_art69 _ _ h.1,
    tresQuintos_implica_maioriaAbsoluta_art60par2_art69 _ _ h.2.1,
    tresQuintos_implica_maioriaAbsoluta_art60par2_art69 _ _ h.2.2.1,
    tresQuintos_implica_maioriaAbsoluta_art60par2_art69 _ _ h.2.2.2⟩

theorem doisTercos_implica_maioriaAbsoluta_art51i_art69
    (membros favoraveis : Nat) (h : doisTercosArt51IArt86 membros favoraveis) :
    maioriaAbsolutaArt69 membros favoraveis := by
  unfold doisTercosArt51IArt86 at h
  unfold maioriaAbsolutaArt69
  omega

def diasNucleo (a m d : Int) : Int :=
  let a := if m ≤ 2 then a - 1 else a
  let era := a.ediv 400
  let yoe := a - era * 400
  let mp := (m + 9) % 12
  let doy := (153 * mp + 2) / 5 + d - 1
  let doe := yoe * 365 + yoe / 4 - yoe / 100 + doy
  era * 146097 + doe - 719468

def ultimoDiaEficaciaMPArt62Par3Par7 (publicacao : Int) (diasRecesso : Int) : Int :=
  publicacao + 119 + diasRecesso

def caducidadeExclusivaMPArt62Par3Par7 (publicacao : Int) (diasRecesso : Int) : Int :=
  publicacao + 120 + diasRecesso

def trancamentoPautaMPArt62Par6 (publicacao : Int) : Int :=
  publicacao + 45

def trancadaMPArt62Par6 (publicacao dia : Int) : Prop :=
  dia ≥ trancamentoPautaMPArt62Par6 publicacao

theorem mp1166_2023_caducidade_concorda_nucleo_art62 :
    caducidadeExclusivaMPArt62Par3Par7 (diasNucleo 2023 3 23) 0 = diasNucleo 2023 7 21 := by
  decide +kernel

theorem mp1166_2023_vigencia_encerrada_adc50_art62 :
    ultimoDiaEficaciaMPArt62Par3Par7 (diasNucleo 2023 3 23) 0 = diasNucleo 2023 7 20 := by
  decide +kernel

theorem mp1167_2023_caducidade_concorda_nucleo_art62 :
    caducidadeExclusivaMPArt62Par3Par7 (diasNucleo 2023 3 31) 0 = diasNucleo 2023 7 29 := by
  decide +kernel

theorem mp1167_2023_vigencia_encerrada_adc51_art62 :
    ultimoDiaEficaciaMPArt62Par3Par7 (diasNucleo 2023 3 31) 0 = diasNucleo 2023 7 28 := by
  decide +kernel

theorem recesso_suspende_prazo_mp_art62par4
    (publicacao recessoAntes recessoDepois : Int) :
    caducidadeExclusivaMPArt62Par3Par7 publicacao (recessoAntes + recessoDepois) =
      caducidadeExclusivaMPArt62Par3Par7 publicacao recessoAntes + recessoDepois := by
  unfold caducidadeExclusivaMPArt62Par3Par7
  omega

theorem recesso_nao_antecipa_caducidade_mp_art62par4
    (publicacao recesso : Int) (h : 0 ≤ recesso) :
    caducidadeExclusivaMPArt62Par3Par7 publicacao recesso ≥
      caducidadeExclusivaMPArt62Par3Par7 publicacao 0 := by
  unfold caducidadeExclusivaMPArt62Par3Par7
  omega

theorem trancamento_pauta_mp_monotono_art62par6
    (publicacaoA publicacaoB : Int) (h : publicacaoA ≤ publicacaoB) :
    trancamentoPautaMPArt62Par6 publicacaoA ≤ trancamentoPautaMPArt62Par6 publicacaoB := by
  unfold trancamentoPautaMPArt62Par6
  omega

def saltoDiaUtilArt66 (w : Int) : Int :=
  if w = 4 then 3 else if w = 5 then 2 else 1

def diaSemanaArt66 (z : Int) : Int :=
  (z + 3) % 7

def proximoDiaUtilArt66 (z : Int) : Int :=
  z + saltoDiaUtilArt66 (diaSemanaArt66 z)

theorem proximoDiaUtilArt66_avanca (z : Int) : z < proximoDiaUtilArt66 z := by
  unfold proximoDiaUtilArt66 saltoDiaUtilArt66 diaSemanaArt66
  omega

theorem proximoDiaUtilArt66_monotono (x y : Int) (h : x ≤ y) :
    proximoDiaUtilArt66 x ≤ proximoDiaUtilArt66 y := by
  unfold proximoDiaUtilArt66 saltoDiaUtilArt66 diaSemanaArt66
  omega

def somarDiasUteisArt66Par1Par3 (recebimento : Int) : Nat → Int
  | 0 => recebimento
  | n + 1 => proximoDiaUtilArt66 (somarDiasUteisArt66Par1Par3 recebimento n)

def sancaoTacitaArt66Par3 (recebimento : Int) : Int :=
  somarDiasUteisArt66Par1Par3 recebimento 15

theorem sancao_tacita_prazo_monotono_art66par3
    (recebimentoA recebimentoB : Int) (h : recebimentoA ≤ recebimentoB) :
    sancaoTacitaArt66Par3 recebimentoA ≤ sancaoTacitaArt66Par3 recebimentoB := by
  unfold sancaoTacitaArt66Par3
  induction 15 with
  | zero => exact h
  | succ n ih => exact proximoDiaUtilArt66_monotono _ _ ih

inductive CargoEletivoArt14Par3VI where
  | presidente | vicePresidente | senador
  | governador | viceGovernador
  | deputadoFederal | deputadoEstadual | deputadoDistrital
  | prefeito | vicePrefeito | juizDePaz | vereador
  deriving DecidableEq

def idadeMinimaArt14Par3VI : CargoEletivoArt14Par3VI → Nat
  | .presidente | .vicePresidente | .senador => 35
  | .governador | .viceGovernador => 30
  | .deputadoFederal | .deputadoEstadual | .deputadoDistrital | .prefeito | .vicePrefeito | .juizDePaz => 21
  | .vereador => 18

def idadeElegivelArt14Par3VI (cargo : CargoEletivoArt14Par3VI) (idade : Nat) : Prop :=
  idade ≥ idadeMinimaArt14Par3VI cargo

theorem idade_presidente_35_art14par3vi :
    idadeMinimaArt14Par3VI .presidente = 35 := by
  decide +kernel

theorem idade_governador_30_art14par3vi :
    idadeMinimaArt14Par3VI .governador = 30 := by
  decide +kernel

theorem idade_deputado_21_art14par3vi :
    idadeMinimaArt14Par3VI .deputadoFederal = 21 := by
  decide +kernel

theorem idade_vereador_18_art14par3vi :
    idadeMinimaArt14Par3VI .vereador = 18 := by
  decide +kernel

structure PropostaEmendaArt60Par4 where
  abolirFormaFederativa : Bool
  abolirVotoDiretoSecretoUniversalPeriodico : Bool
  abolirSeparacaoPoderes : Bool
  abolirDireitosGarantiasIndividuais : Bool

def vedadaClausulaPetreaArt60Par4 (p : PropostaEmendaArt60Par4) : Prop :=
  p.abolirFormaFederativa ∨ p.abolirVotoDiretoSecretoUniversalPeriodico ∨
    p.abolirSeparacaoPoderes ∨ p.abolirDireitosGarantiasIndividuais

instance (p : PropostaEmendaArt60Par4) : Decidable (vedadaClausulaPetreaArt60Par4 p) := by
  unfold vedadaClausulaPetreaArt60Par4
  infer_instance

theorem abolir_forma_federativa_vedada_art60par4 :
    vedadaClausulaPetreaArt60Par4 ⟨true, false, false, false⟩ := by
  decide +kernel

theorem preservar_todas_clausulas_nao_vedada_art60par4 :
    ¬ vedadaClausulaPetreaArt60Par4 ⟨false, false, false, false⟩ := by
  decide +kernel

#auditar_axiomas

end Formal.Constituicao
