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

def coerenteArt47 (v : VotacaoArt47) : Prop :=
  presentesArt47 v ≤ v.membros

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

theorem maioria_simples_metade_presentes_nao_vale_art47 (v : VotacaoArt47)
    (h : 2 * presentesArt47 v = v.membros) : ¬ maioriaSimplesArt47 v := by
  unfold maioriaSimplesArt47 presentesArt47 at *
  omega

instance (v : VotacaoArt47) : Decidable (coerenteArt47 v) := by
  unfold coerenteArt47 presentesArt47
  infer_instance

instance (v : VotacaoArt47) : Decidable (maioriaSimplesArt47 v) := by
  unfold maioriaSimplesArt47 presentesArt47
  infer_instance

theorem abstencao_nao_vira_voto_contrario_art47 :
    coerenteArt47 ⟨513, 200, 150, 163⟩ ∧ maioriaSimplesArt47 ⟨513, 200, 150, 163⟩ ∧
      ¬ maioriaSimplesArt47 ⟨513, 200, 313, 0⟩ := by
  decide +kernel

def diasNucleo (a m d : Int) : Int :=
  let a := if m ≤ 2 then a - 1 else a
  let era := a.ediv 400
  let yoe := a - era * 400
  let mp := (m + 9) % 12
  let doy := (153 * mp + 2) / 5 + d - 1
  let doe := yoe * 365 + yoe / 4 - yoe / 100 + doy
  era * 146097 + doe - 719468

def emIntervaloFechado (z a b : Int) : Bool :=
  if a ≤ z ∧ z ≤ b then true else false

def intervalosRecessoArt57 (ano : Int) : List (Int × Int) :=
  [(diasNucleo ano 1 1, diasNucleo ano 2 1),
   (diasNucleo ano 7 18, diasNucleo ano 7 31),
   (diasNucleo ano 12 23, diasNucleo ano 12 31)]

def recessoParlamentarArt57 (anoInicial : Int) (z : Int) : Bool :=
  (intervalosRecessoArt57 anoInicial ++ intervalosRecessoArt57 (anoInicial + 1)).any
    fun (a, b) => emIntervaloFechado z a b

def sairDoRecesso (recesso : Int → Bool) (z : Int) : Nat → Int
  | 0 => z
  | fuel + 1 => if recesso z then sairDoRecesso recesso (z + 1) fuel else z

def diaContavelMPArt62Par4 (recesso : Int → Bool) (inicio : Int) : Nat → Int
  | 0 => sairDoRecesso recesso inicio 45
  | n + 1 => sairDoRecesso recesso (diaContavelMPArt62Par4 recesso inicio n + 1) 45

def duracaoVigenciaMPArt62Par3Par7 (prorrogada : Bool) : Nat :=
  if prorrogada then 120 else 60

def ultimoDiaEficaciaMPArt62Par3Par4Par7
    (recesso : Int → Bool) (publicacao : Int) (prorrogada : Bool) : Int :=
  diaContavelMPArt62Par4 recesso publicacao (duracaoVigenciaMPArt62Par3Par7 prorrogada - 1)

def caducidadeExclusivaMPArt62Par3Par4Par7
    (recesso : Int → Bool) (publicacao : Int) (prorrogada : Bool) : Int :=
  ultimoDiaEficaciaMPArt62Par3Par4Par7 recesso publicacao prorrogada + 1

def trancamentoPautaMPArt62Par6 (publicacao : Int) : Int :=
  publicacao + 45

def trancadaMPArt62Par6 (apreciada : Bool) (publicacao dia : Int) : Prop :=
  apreciada = false ∧ dia ≥ trancamentoPautaMPArt62Par6 publicacao

theorem mp1166_2023_vigencia_encerrada_ato_declarativo_mesa_50_art62 :
    ultimoDiaEficaciaMPArt62Par3Par4Par7 (fun _ => false) (diasNucleo 2023 3 23) true =
      diasNucleo 2023 7 20 := by
  decide +kernel

theorem mp1166_2023_caducidade_exclusiva_art62par3 :
    caducidadeExclusivaMPArt62Par3Par4Par7 (fun _ => false) (diasNucleo 2023 3 23) true =
      diasNucleo 2023 7 21 := by
  decide +kernel

theorem mp1167_2023_vigencia_encerrada_ato_declarativo_mesa_51_art62 :
    ultimoDiaEficaciaMPArt62Par3Par4Par7 (fun _ => false) (diasNucleo 2023 3 31) true =
      diasNucleo 2023 7 28 := by
  decide +kernel

theorem mp1167_2023_caducidade_exclusiva_art62par3 :
    caducidadeExclusivaMPArt62Par3Par4Par7 (fun _ => false) (diasNucleo 2023 3 31) true =
      diasNucleo 2023 7 29 := by
  decide +kernel

theorem mp1166_2023_recesso_julho_suspenderia_prazo_art62par4 :
    ultimoDiaEficaciaMPArt62Par3Par4Par7 (recessoParlamentarArt57 2023) (diasNucleo 2023 3 23) true =
      diasNucleo 2023 8 3 := by
  decide +kernel

theorem mp1167_2023_recesso_julho_suspenderia_prazo_art62par4 :
    ultimoDiaEficaciaMPArt62Par3Par4Par7 (recessoParlamentarArt57 2023) (diasNucleo 2023 3 31) true =
      diasNucleo 2023 8 11 := by
  decide +kernel

theorem recesso_julho_2023_suspende_14_dias_mp1166_art57_art62par4 :
    diaContavelMPArt62Par4 (recessoParlamentarArt57 2023) (diasNucleo 2023 3 23) 119 -
      (diasNucleo 2023 3 23) + 1 - 120 = 14 := by
  decide +kernel

theorem mp_nao_prorrogada_caduce_no_60o_dia_art62par3 :
    ultimoDiaEficaciaMPArt62Par3Par4Par7 (fun _ => false) (diasNucleo 2023 3 23) false =
      diasNucleo 2023 5 21 := by
  decide +kernel

theorem mp_prorrogada_dura_o_dobro_da_nao_prorrogada_art62par7 :
    ultimoDiaEficaciaMPArt62Par3Par4Par7 (fun _ => false) (diasNucleo 2023 3 23) true -
      ultimoDiaEficaciaMPArt62Par3Par4Par7 (fun _ => false) (diasNucleo 2023 3 23) false = 60 := by
  decide +kernel

instance (apreciada : Bool) (publicacao dia : Int) :
    Decidable (trancadaMPArt62Par6 apreciada publicacao dia) := by
  unfold trancadaMPArt62Par6
  infer_instance

theorem trancamento_mp1166_46o_dia_art62par6 :
    trancadaMPArt62Par6 false (diasNucleo 2023 3 23) (diasNucleo 2023 5 7) ∧
      ¬ trancadaMPArt62Par6 false (diasNucleo 2023 3 23) (diasNucleo 2023 5 6) := by
  decide +kernel

theorem mp_apreciada_nao_tranca_pauta_art62par6 (publicacao dia : Int) :
    ¬ trancadaMPArt62Par6 true publicacao dia :=
  fun h => Bool.noConfusion h.1

def saltoDiaUtilArt66 (w : Int) : Int :=
  if w = 4 then 3 else if w = 5 then 2 else 1

def diaSemanaArt66 (z : Int) : Int :=
  (z + 3) % 7

def diaUtilArt66 (feriado : Int → Bool) (z : Int) : Bool :=
  let w := diaSemanaArt66 z
  !(w == 5) && !(w == 6) && !feriado z

def sairDeDiaNaoUtil (feriado : Int → Bool) (z : Int) : Nat → Int
  | 0 => z
  | fuel + 1 => if diaUtilArt66 feriado z then z else sairDeDiaNaoUtil feriado (z + 1) fuel

def proximoDiaUtilArt66 (feriado : Int → Bool) (z : Int) : Int :=
  sairDeDiaNaoUtil feriado (z + 1) 10

def somarDiasUteisArt66Par1Par3 (feriado : Int → Bool) (recebimento : Int) : Nat → Int
  | 0 => recebimento
  | n + 1 => proximoDiaUtilArt66 feriado (somarDiasUteisArt66Par1Par3 feriado recebimento n)

def sancaoTacitaArt66Par3 (feriado : Int → Bool) (recebimento : Int) : Int :=
  somarDiasUteisArt66Par1Par3 feriado recebimento 15

theorem sancao_tacita_15o_dia_util_sem_feriado_art66par3 :
    sancaoTacitaArt66Par3 (fun _ => false) (diasNucleo 2025 4 7) = diasNucleo 2025 4 28 := by
  decide +kernel

theorem feriado_tiradentes_empurra_sancao_tacita_art66par1 :
    sancaoTacitaArt66Par3 (fun z => z == diasNucleo 2025 4 21) (diasNucleo 2025 4 7) =
      diasNucleo 2025 4 29 := by
  decide +kernel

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

instance (cargo : CargoEletivoArt14Par3VI) (idade : Nat) :
    Decidable (idadeElegivelArt14Par3VI cargo idade) := by
  unfold idadeElegivelArt14Par3VI
  infer_instance

theorem senador_mesma_idade_que_presidente_art14par3vi (idade : Nat) :
    idadeElegivelArt14Par3VI .senador idade ↔ idadeElegivelArt14Par3VI .presidente idade :=
  Iff.rfl

theorem vereador_menor_idade_que_deputado_art14par3vi :
    idadeMinimaArt14Par3VI .vereador < idadeMinimaArt14Par3VI .deputadoFederal := by
  decide +kernel

theorem elegivel_deputado_aos_25_nao_elegivel_governador_art14par3vi :
    idadeElegivelArt14Par3VI .deputadoFederal 25 ∧ ¬ idadeElegivelArt14Par3VI .governador 25 := by
  decide +kernel

theorem elegivel_vereador_aos_18_nao_elegivel_deputado_art14par3vi :
    idadeElegivelArt14Par3VI .vereador 18 ∧ ¬ idadeElegivelArt14Par3VI .deputadoFederal 18 := by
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

theorem abolir_forma_federativa_isolada_vedada_art60par4inc1 (b c d : Bool) :
    vedadaClausulaPetreaArt60Par4 ⟨true, b, c, d⟩ :=
  Or.inl rfl

theorem abolir_voto_direto_isolado_vedada_art60par4inc2 (a c d : Bool) :
    vedadaClausulaPetreaArt60Par4 ⟨a, true, c, d⟩ :=
  Or.inr (Or.inl rfl)

theorem abolir_separacao_poderes_isolada_vedada_art60par4inc3 (a b d : Bool) :
    vedadaClausulaPetreaArt60Par4 ⟨a, b, true, d⟩ :=
  Or.inr (Or.inr (Or.inl rfl))

theorem abolir_direitos_individuais_isolado_vedada_art60par4inc4 (a b c : Bool) :
    vedadaClausulaPetreaArt60Par4 ⟨a, b, c, true⟩ :=
  Or.inr (Or.inr (Or.inr rfl))

theorem preservar_todas_clausulas_nao_vedada_art60par4 :
    ¬ vedadaClausulaPetreaArt60Par4 ⟨false, false, false, false⟩ := by
  decide +kernel

#auditar_axiomas

end Formal.Constituicao
