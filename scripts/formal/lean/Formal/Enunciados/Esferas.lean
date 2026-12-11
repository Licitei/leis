import Formal.Nucleo

/-! Enunciados protegidos de `Formal.Esferas` (verificados por `lake comparator`).
Agentes mexem apenas nas provas em `Formal/Esferas.lean`.
Alterar qualquer definição ou enunciado neste arquivo exige PR separado
explicando a mudança em português e revisão do SWE 2.1. -/

namespace Formal.Esferas

open Formal.Nucleo

inductive Ente where
  | uniao
  | estado
  | df
  | municipio
  deriving DecidableEq

inductive CompetenciaLegislativa where
  | privativaUniao
  | concorrente
  | localMunicipal
  | residualEstado (vedadaConstituicao : Bool)
  deriving DecidableEq

structure Materia where
  id : String
  legislativa : Option CompetenciaLegislativa
  comumArt23 : Bool
  deriving DecidableEq

def mesmaMateriaLegislativa (m1 m2 : Materia) : Bool :=
  decide (m1.id = m2.id) && decide (m1.legislativa = m2.legislativa)

inductive TipoLei where
  | normaGeral
  | suplementar
  | plena
  | local
  deriving DecidableEq

structure Lei where
  id : String
  ente : Ente
  materia : Materia
  tipo : TipoLei
  inicio : Int
  fim : Option Int
  topico : Nat
  regra : Nat
  atendePeculiaridades : Bool := true
  noQueCouber : Bool := true
  delegadaPorLC : Bool := false
  deriving DecidableEq

inductive StatusEficacia where
  | eficaz
  | suspensa
  | ineficaz
  deriving DecidableEq

def ativaEm (l : Lei) (t : Int) : Bool :=
  decide (l.inicio ≤ t) &&
  match l.fim with
  | none => true
  | some f => decide (t < f)

def federalGeralAtivaNoTopico (f l : Lei) (t : Int) : Bool :=
  decide (f.ente = .uniao) &&
  mesmaMateriaLegislativa f.materia l.materia &&
  decide (f.tipo = .normaGeral) &&
  ativaEm f t &&
  decide (f.topico = l.topico)

def existeFederalGeralAtivaNoTopico (leis : List Lei) (l : Lei) (t : Int) : Bool :=
  leis.any fun f => federalGeralAtivaNoTopico f l t

def existeFederalGeralAnteriorAtivaNoTopico (leis : List Lei) (l : Lei) (t : Int) : Bool :=
  leis.any fun f => federalGeralAtivaNoTopico f l t && decide (f.inicio ≤ l.inicio)

def federalGeralContraria (f l : Lei) (t : Int) : Bool :=
  federalGeralAtivaNoTopico f l t && decide (f.regra ≠ l.regra)

def existeFederalGeralContraria (leis : List Lei) (l : Lei) (t : Int) : Bool :=
  leis.any fun f => federalGeralContraria f l t

def federalGeralSupervenienteContraria (f l : Lei) (t : Int) : Bool :=
  federalGeralContraria f l t && decide (l.inicio < f.inicio)

def existeFederalGeralSupervenienteContraria (leis : List Lei) (l : Lei) (t : Int) : Bool :=
  leis.any fun f => federalGeralSupervenienteContraria f l t

def superiorEficaz (leis : List Lei) (s : Lei) (t : Int) : Bool :=
  ativaEm s t &&
  match s.materia.legislativa, s.ente, s.tipo with
  | some .concorrente, .uniao, .normaGeral => true
  | some .concorrente, .estado, .plena =>
    s.atendePeculiaridades &&
    !existeFederalGeralSupervenienteContraria leis s t &&
    !existeFederalGeralAnteriorAtivaNoTopico leis s t
  | some .concorrente, .estado, .suplementar =>
    !existeFederalGeralSupervenienteContraria leis s t &&
    !existeFederalGeralContraria leis s t
  | some (.residualEstado false), .estado, _ => true
  | _, _, _ => false

def superiorContraria (leis : List Lei) (s l : Lei) (t : Int) : Bool :=
  superiorEficaz leis s t &&
  mesmaMateriaLegislativa s.materia l.materia &&
  decide (s.topico = l.topico) &&
  decide (s.regra ≠ l.regra)

def existeSuperiorContraria (leis : List Lei) (l : Lei) (t : Int) : Bool :=
  leis.any fun s => superiorContraria leis s l t

def eficaciaEm (l : Lei) (leis : List Lei) (t : Int) : StatusEficacia :=
  if !ativaEm l t then
    .ineficaz
  else
    match l.materia.legislativa, l.ente, l.tipo with
    | none, _, _ => .ineficaz
    | some .privativaUniao, .uniao, _ => .eficaz
    | some .privativaUniao, .estado, _ =>
      if l.delegadaPorLC then .eficaz else .ineficaz
    | some .privativaUniao, _, _ => .ineficaz
    | some .concorrente, .uniao, .normaGeral => .eficaz
    | some .concorrente, .uniao, _ => .ineficaz
    | some .concorrente, .estado, .plena
    | some .concorrente, .df, .plena =>
      if !l.atendePeculiaridades then .ineficaz
      else if existeFederalGeralSupervenienteContraria leis l t then .suspensa
      else if existeFederalGeralAnteriorAtivaNoTopico leis l t then .ineficaz
      else .eficaz
    | some .concorrente, .estado, .suplementar
    | some .concorrente, .df, .suplementar =>
      if existeFederalGeralSupervenienteContraria leis l t then .suspensa
      else if existeFederalGeralContraria leis l t then .ineficaz
      else .eficaz
    | some .concorrente, .municipio, .suplementar =>
      if !l.noQueCouber then .ineficaz
      else if existeSuperiorContraria leis l t then .ineficaz
      else .eficaz
    | some .concorrente, _, _ => .ineficaz
    | some .localMunicipal, .municipio, .local
    | some .localMunicipal, .df, .local => .eficaz
    | some .localMunicipal, _, _ => .ineficaz
    | some (.residualEstado vedada), .estado, _
    | some (.residualEstado vedada), .df, _ =>
      if vedada then .ineficaz else .eficaz
    | some (.residualEstado false), .municipio, .suplementar =>
      if !l.noQueCouber then .ineficaz
      else if existeSuperiorContraria leis l t then .ineficaz
      else .eficaz
    | some (.residualEstado _), _, _ => .ineficaz

theorem cf_art24_par3_plena_sem_federal_no_topico
    (le : Lei) (leis : List Lei) (t : Int)
    (hcomp : le.materia.legislativa = some .concorrente)
    (hente : le.ente = .estado) (htipo : le.tipo = .plena)
    (hpec : le.atendePeculiaridades = true) (hat : ativaEm le t = true)
    (hsem : ∀ f ∈ leis, f.ente = .uniao → mesmaMateriaLegislativa f.materia le.materia = true →
      f.tipo = .normaGeral → ativaEm f t = true → f.topico ≠ le.topico) :
    eficaciaEm le leis t = .eficaz := by
  sorry

theorem cf_art24_par4_suspensao_no_contrario
    (le leOutroTopico leCompat lf : Lei) (leis : List Lei) (t : Int)
    (hcomp : le.materia.legislativa = some .concorrente)
    (hente : le.ente = .estado) (htipo : le.tipo = .plena)
    (hpec : le.atendePeculiaridades = true) (hat : ativaEm le t = true)
    (hlf_mem : lf ∈ leis) (hlf_ente : lf.ente = .uniao)
    (hlf_mat : mesmaMateriaLegislativa lf.materia le.materia = true)
    (hlf_tipo : lf.tipo = .normaGeral)
    (hlf_sup : le.inicio < lf.inicio) (hlf_at : ativaEm lf t = true)
    (hlf_top : lf.topico = le.topico) (hlf_contr : lf.regra ≠ le.regra)
    (hc_comp : leOutroTopico.materia.legislativa = some .concorrente)
    (hc_ente : leOutroTopico.ente = .estado)
    (hc_tipo : leOutroTopico.tipo = .plena) (hc_pec : leOutroTopico.atendePeculiaridades = true)
    (hc_at : ativaEm leOutroTopico t = true)
    (hc_semFed : ∀ f ∈ leis, f.ente = .uniao →
      mesmaMateriaLegislativa f.materia leOutroTopico.materia = true →
      f.tipo = .normaGeral → ativaEm f t = true → f.topico ≠ leOutroTopico.topico)
    (hcp_comp : leCompat.materia.legislativa = some .concorrente)
    (hcp_ente : leCompat.ente = .estado)
    (hcp_tipo : leCompat.tipo = .plena) (hcp_pec : leCompat.atendePeculiaridades = true)
    (hcp_at : ativaEm leCompat t = true)
    (hcp_semAnt : ∀ f ∈ leis, f.ente = .uniao →
      mesmaMateriaLegislativa f.materia leCompat.materia = true →
      f.tipo = .normaGeral → ativaEm f t = true → f.topico = leCompat.topico →
      ¬ f.inicio ≤ leCompat.inicio)
    (hcp_compat : ∀ f ∈ leis, f.ente = .uniao →
      mesmaMateriaLegislativa f.materia leCompat.materia = true →
      f.tipo = .normaGeral → ativaEm f t = true → f.topico = leCompat.topico →
      leCompat.inicio < f.inicio → f.regra = leCompat.regra) :
    eficaciaEm le leis t = .suspensa ∧
    eficaciaEm leOutroTopico leis t = .eficaz ∧
    eficaciaEm leCompat leis t = .eficaz := by
  sorry

theorem cf_art24_par2_coexistencia_suplementar
    (lf le : Lei) (leis : List Lei) (t : Int)
    (hcomp : lf.materia.legislativa = some .concorrente)
    (hmat : le.materia.legislativa = some .concorrente)
    (_hlf_mem : lf ∈ leis) (_htop : lf.topico = le.topico) (_hreg : lf.regra = le.regra)
    (hlf_ente : lf.ente = .uniao) (hlf_tipo : lf.tipo = .normaGeral) (hlf_at : ativaEm lf t = true)
    (hle_ente : le.ente = .estado) (hle_tipo : le.tipo = .suplementar) (hle_at : ativaEm le t = true)
    (hcompat : ∀ f ∈ leis, f.ente = .uniao → mesmaMateriaLegislativa f.materia le.materia = true →
      f.tipo = .normaGeral → ativaEm f t = true → f.topico = le.topico → f.regra = le.regra) :
    eficaciaEm lf leis t = .eficaz ∧ eficaciaEm le leis t = .eficaz := by
  sorry

theorem cf_art22_privativa_e_delegacao_lc
    (le lOutro : Lei) (leis : List Lei) (t : Int)
    (hle_comp : le.materia.legislativa = some .privativaUniao)
    (hle_ente : le.ente = .estado) (hle_at : ativaEm le t = true)
    (hlo_comp : lOutro.materia.legislativa = some .privativaUniao)
    (hlo_ente : lOutro.ente = .municipio ∨ lOutro.ente = .df) (hlo_at : ativaEm lOutro t = true) :
    (eficaciaEm le leis t = .eficaz ↔ le.delegadaPorLC = true) ∧
    eficaciaEm lOutro leis t = .ineficaz := by
  sorry

theorem cf_art30_II_suplementar_municipal_cede_a_superior_contraria
    (lm ls : Lei) (leis : List Lei) (t : Int)
    (hcomp : lm.materia.legislativa = some .concorrente ∨
      lm.materia.legislativa = some (.residualEstado false))
    (hente : lm.ente = .municipio) (htipo : lm.tipo = .suplementar)
    (hat : ativaEm lm t = true)
    (hls_mem : ls ∈ leis)
    (hls_ef : superiorEficaz leis ls t = true)
    (hls_mat : mesmaMateriaLegislativa ls.materia lm.materia = true)
    (hls_top : ls.topico = lm.topico) (hls_contr : ls.regra ≠ lm.regra) :
    eficaciaEm lm leis t = .ineficaz := by
  sorry

theorem cf_art25_par1_art32_par1_residual_estado_e_df
    (l : Lei) (leis : List Lei) (t : Int) (vedada : Bool)
    (hcomp : l.materia.legislativa = some (.residualEstado vedada))
    (hente : l.ente = .estado ∨ l.ente = .df) (hat : ativaEm l t = true) :
    eficaciaEm l leis t = .eficaz ↔ vedada = false := by
  sorry

theorem cf_art23_comum_nao_altera_competencia_legislativa
    (l : Lei) (leis : List Lei) (t : Int) (b : Bool) :
    let l' : Lei := { l with materia := { l.materia with comumArt23 := b } }
    eficaciaEm l leis t = eficaciaEm l' leis t := by
  sorry

theorem exemplo_ilustrativo_suspensao_parcial_art24_par4 :
    let mat : Materia := ⟨"concorrente-exemplo", some .concorrente, false⟩
    let leTop1 : Lei := ⟨"lei-est-top1", .estado, mat, .plena, 2020, none, 1, 10, true, true, false⟩
    let leTop2 : Lei := ⟨"lei-est-top2", .estado, mat, .plena, 2020, none, 2, 20, true, true, false⟩
    let lfTop1 : Lei := ⟨"lei-fed-top1", .uniao, mat, .normaGeral, 2022, none, 1, 99, true, true, false⟩
    let leis := [leTop1, leTop2, lfTop1]
    eficaciaEm leTop1 leis 2022 = .suspensa ∧
    eficaciaEm leTop2 leis 2022 = .eficaz := by
  sorry

end Formal.Esferas
