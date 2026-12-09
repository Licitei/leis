import Init.Omega
import Lean.Elab.Tactic.Decide
import Formal.Auditoria
import Formal.Nucleo
import Formal.Parametros14133

namespace Formal.DispensaMEEPP

open Formal.Nucleo
open Formal.Parametros14133

inductive ObjetoDispensaArt75 where
  | obraOuEngenharia
  | manutencaoVeiculo
  | outrosServicosCompras
  deriving DecidableEq

inductive TipoContratanteArt75 where
  | orgaoComum
  | consorcioOuAgenciaExecutiva
  deriving DecidableEq

inductive CategoriaObjetoArt4 where
  | bensOuServicosGerais
  | obrasOuEngenharia
  deriving DecidableEq

inductive ModalidadeEmpateArt44 where
  | pregao
  | outrasModalidades
  deriving DecidableEq

inductive RegimeParticipacaoLC48 where
  | amplaConcorrencia
  | exclusivaMEEPP
  | exclusivaMEI
  deriving DecidableEq

inductive ModoArredondamentoCentavo where
  | truncar
  | arredondarCima
  deriving DecidableEq

def tetoDispensaArt75 (t : TabelaValoresArt182)
    (obj : ObjetoDispensaArt75) (c : TipoContratanteArt75) : Nat :=
  let base :=
    match obj with
    | .obraOuEngenharia | .manutencaoVeiculo => t.art75I
    | .outrosServicosCompras => t.art75II
  match c with
  | .orgaoComum => base
  | .consorcioOuAgenciaExecutiva => 2 * base

def dispensavelPorValorArt75 (t : TabelaValoresArt182)
    (obj : ObjetoDispensaArt75) (c : TipoContratanteArt75)
    (valorCentavos gastoAcumuladoCentavos : Nat) : Prop :=
  (obj = .manutencaoVeiculo ∧ valorCentavos ≤ t.art75Par7) ∨
  valorCentavos + gastoAcumuladoCentavos < tetoDispensaArt75 t obj c

def valorAferidoArt4 (valorTotalCentavos prazoMeses : Nat) : Nat :=
  if prazoMeses > 12 then (valorTotalCentavos * 12) / prazoMeses else valorTotalCentavos

def elegivelBeneficioLC123Art4 (cat : CategoriaObjetoArt4)
    (valorItemCentavos valorLicitacaoCentavos prazoMeses contratosAnoMEEPPCentavos : Nat) : Prop :=
  contratosAnoMEEPPCentavos ≤ tetoReceitaEPPCentavos ∧
  match cat with
  | .bensOuServicosGerais =>
    valorAferidoArt4 valorItemCentavos prazoMeses ≤ tetoReceitaEPPCentavos
  | .obrasOuEngenharia =>
    valorAferidoArt4 valorLicitacaoCentavos prazoMeses ≤ tetoReceitaEPPCentavos

def empateFictoArt44 (mod : ModalidadeEmpateArt44)
    (melhorPropostaCentavos propostaMEEPPCentavos : Nat) : Prop :=
  0 < melhorPropostaCentavos ∧
  melhorPropostaCentavos ≤ propostaMEEPPCentavos ∧
  match mod with
  | .pregao => 20 * propostaMEEPPCentavos ≤ 21 * melhorPropostaCentavos
  | .outrasModalidades => 10 * propostaMEEPPCentavos ≤ 11 * melhorPropostaCentavos

def tetoExclusivaMEIArt48IV (t : TabelaValoresArt182)
    (modo : ModoArredondamentoCentavo) : Nat :=
  match modo with
  | .truncar => metadeTruncada t.art75II
  | .arredondarCima => metadeArredondadaCima t.art75II

def regraLC48I_LC238 (t : TabelaValoresArt182) : Regra Nat RegimeParticipacaoLC48 := {
  id := "lc123-art48-I-lc238"
  fonte := ⟨"federal/br-federal-lei-complementar-2026-10-21-238.md", "art. 8º (LC 123, art. 48, I)", 116, 116⟩
  forca := .estrita
  aplica := fun v => decide (v ≤ t.art75I)
  conclusao := fun _ => .exclusivaMEEPP
}

def regraLC48IV_LC238 (t : TabelaValoresArt182) (modo : ModoArredondamentoCentavo) :
    Regra Nat RegimeParticipacaoLC48 := {
  id := "lc123-art48-IV-lc238"
  fonte := ⟨"federal/br-federal-lei-complementar-2026-10-21-238.md", "art. 8º (LC 123, art. 48, IV)", 120, 120⟩
  forca := .derrotavel
  aplica := fun v => decide (v ≤ tetoExclusivaMEIArt48IV t modo)
  conclusao := fun _ => .exclusivaMEI
}

def regrasArt48PosLC238 (t : TabelaValoresArt182) (modo : ModoArredondamentoCentavo) :
    List (Regra Nat RegimeParticipacaoLC48) :=
  [regraLC48I_LC238 t, regraLC48IV_LC238 t modo]

def juizoArt48PosLC238 (t : TabelaValoresArt182) (modo : ModoArredondamentoCentavo)
    (valorItemCentavos : Nat) : Juizo RegimeParticipacaoLC48 :=
  aplicar (regrasArt48PosLC238 t modo) valorItemCentavos

def politicaOpcaoMEIArt48IV : Politica RegimeParticipacaoLC48 := {
  nome := "exercicio-faculdade-exclusiva-mei-art48IV"
  fundamento := ⟨"federal/br-federal-lei-complementar-2026-10-21-238.md", "art. 8º (LC 123, art. 48, IV)", 120, 120⟩
  resolverConflito := fun ds =>
    if ds.any (fun d => d.2.2 == .exclusivaMEI) then some .exclusivaMEI else none
  preencherLacuna := some .amplaConcorrencia
}

def politicaAberturaMEEPPArt48I : Politica RegimeParticipacaoLC48 := {
  nome := "preservacao-ampla-me-epp-art48I"
  fundamento := ⟨"federal/br-federal-lei-complementar-2026-10-21-238.md", "art. 8º (LC 123, art. 48, I)", 116, 116⟩
  resolverConflito := fun ds =>
    if ds.any (fun d => d.2.2 == .exclusivaMEEPP) then some .exclusivaMEEPP else none
  preencherLacuna := some .amplaConcorrencia
}

def politicaDecisaoLC48 (pol : Politica RegimeParticipacaoLC48)
    (t : TabelaValoresArt182) (modo : ModoArredondamentoCentavo) (v : Nat) :
    Resultado RegimeParticipacaoLC48 :=
  operacional pol (juizoArt48PosLC238 t modo v)

inductive OrigemDispensaArt49IV where
  | lei8666Art24IeII
  | lei14133Art75IeII
  | outraDispensaOuInexigibilidade
  deriving DecidableEq

inductive EfeitoArt49IV where
  | preferenciaMEEPP
  | afastaBeneficiosArts47e48
  deriving DecidableEq

def dataRevogacaoLei8666 : Int :=
  diasNucleo 2023 12 30

def regraArt49IVLiteral : Regra (OrigemDispensaArt49IV × Int) EfeitoArt49IV := {
  id := "lc123-art49-IV-literal-8666"
  fonte := ⟨"federal/edicoes/br-federal-lei-complementar-2006-12-14-123-planalto.md", "art. 49, IV (remissão Lei 8.666)", 2016, 2016⟩
  forca := .estrita
  aplica := fun (orig, dia) =>
    match orig with
    | .lei8666Art24IeII => decide (dia < dataRevogacaoLei8666)
    | .lei14133Art75IeII => false
    | .outraDispensaOuInexigibilidade => true
  conclusao := fun (orig, _) =>
    match orig with
    | .lei8666Art24IeII => .preferenciaMEEPP
    | _ => .afastaBeneficiosArts47e48
}

def politicaRemissaoArt189Lei14133 : Politica EfeitoArt49IV := {
  nome := "remissao-dinamica-art189-lei14133"
  fundamento := ⟨"federal/edicoes/br-federal-lei-2021-04-01-14133-consolidada.md", "art. 189 (remissões à Lei 8.666)", 3272, 3272⟩
  resolverConflito := fun _ => none
  preencherLacuna := some .preferenciaMEEPP
}

theorem fronteira_estrita_art75I_vs_art48I_lc238 (t : TabelaValoresArt182) :
    ¬ dispensavelPorValorArt75 t .obraOuEngenharia .orgaoComum t.art75I 0 ∧
    (regraLC48I_LC238 t).aplica t.art75I = true ∧
    ¬ dispensavelPorValorArt75 tabelaDecreto12807 .obraOuEngenharia .orgaoComum 13098420 0 ∧
    (regraLC48I_LC238 tabelaDecreto12807).aplica 13098420 = true := by
  refine ⟨?_, ?_, ?_, by decide +kernel⟩
  · rintro (⟨hobj, _⟩ | hlt)
    · cases hobj
    · simp only [tetoDispensaArt75] at hlt
      omega
  · simp [regraLC48I_LC238]
  · rintro (⟨hobj, _⟩ | hlt)
    · cases hobj
    · simp only [tetoDispensaArt75, tabelaDecreto12807] at hlt
      omega

theorem colisao_deontica_art48I_vs_art48IV_lc238 (t : TabelaValoresArt182)
    (modo : ModoArredondamentoCentavo) (v : Nat)
    (hord : tetoExclusivaMEIArt48IV t modo ≤ t.art75I)
    (hv : v ≤ tetoExclusivaMEIArt48IV t modo) :
    ∃ ds, juizoArt48PosLC238 t modo v = .conflito ds ∧
      ("lc123-art48-I-lc238", (regraLC48I_LC238 t).fonte, RegimeParticipacaoLC48.exclusivaMEEPP) ∈ ds ∧
      ("lc123-art48-IV-lc238", (regraLC48IV_LC238 t modo).fonte, RegimeParticipacaoLC48.exclusivaMEI) ∈ ds := by
  have h1 : regraLC48I_LC238 t ∈ regrasArt48PosLC238 t modo := by
    simp [regrasArt48PosLC238]
  have h2 : regraLC48IV_LC238 t modo ∈ regrasArt48PosLC238 t modo := by
    simp [regrasArt48PosLC238]
  have ha1 : (regraLC48I_LC238 t).aplica v = true := by
    simp [regraLC48I_LC238]
    omega
  have ha2 : (regraLC48IV_LC238 t modo).aplica v = true := by
    simp [regraLC48IV_LC238]
    omega
  have hne : (regraLC48I_LC238 t).conclusao v ≠ (regraLC48IV_LC238 t modo).conclusao v := by
    simp [regraLC48I_LC238, regraLC48IV_LC238]
  exact aplicar_conflito_se_valores_distintos (regrasArt48PosLC238 t modo) v
    (regraLC48I_LC238 t) (regraLC48IV_LC238 t modo) h1 h2 ha1 ha2 hne

theorem sensibilidade_meio_centavo_art48IV_decreto12807 :
    juizoArt48PosLC238 tabelaDecreto12807 .truncar 3274606 =
      .unico .exclusivaMEEPP "lc123-art48-I-lc238" (regraLC48I_LC238 tabelaDecreto12807).fonte ∧
    politicaDecisaoLC48 politicaOpcaoMEIArt48IV tabelaDecreto12807 .truncar 3274606 =
      .determinado .exclusivaMEEPP [(regraLC48I_LC238 tabelaDecreto12807).fonte] none ∧
    politicaDecisaoLC48 politicaOpcaoMEIArt48IV tabelaDecreto12807 .arredondarCima 3274606 =
      .determinado .exclusivaMEI
        [(regraLC48I_LC238 tabelaDecreto12807).fonte,
         (regraLC48IV_LC238 tabelaDecreto12807 .arredondarCima).fonte]
        (some (politicaOpcaoMEIArt48IV.nome, politicaOpcaoMEIArt48IV.fundamento)) ∧
    politicaDecisaoLC48 politicaAberturaMEEPPArt48I tabelaDecreto12807 .arredondarCima 3274606 =
      .determinado .exclusivaMEEPP
        [(regraLC48I_LC238 tabelaDecreto12807).fonte,
         (regraLC48IV_LC238 tabelaDecreto12807 .arredondarCima).fonte]
        (some (politicaAberturaMEEPPArt48I.nome, politicaAberturaMEEPPArt48I.fundamento)) := by
  decide +kernel

theorem sensibilidade_politicas_art48_concordam_acima_teto_mei
    (t : TabelaValoresArt182) (modo : ModoArredondamentoCentavo) (v : Nat)
    (h1 : tetoExclusivaMEIArt48IV t modo < v) (h2 : v ≤ t.art75I) :
    politicaDecisaoLC48 politicaOpcaoMEIArt48IV t modo v =
      politicaDecisaoLC48 politicaAberturaMEEPPArt48I t modo v := by
  have hj : juizoArt48PosLC238 t modo v =
      .unico .exclusivaMEEPP "lc123-art48-I-lc238" (regraLC48I_LC238 t).fonte := by
    unfold juizoArt48PosLC238 aplicar dispararRegras regrasArt48PosLC238
    have ha1 : (regraLC48I_LC238 t).aplica v = true := by simp [regraLC48I_LC238]; omega
    have ha2 : (regraLC48IV_LC238 t modo).aplica v = false := by simp [regraLC48IV_LC238]; omega
    simp only [List.filterMap, ha1, ha2, ite_true, classificarDisparos]
    rfl
  unfold politicaDecisaoLC48
  rw [hj]
  exact operacional_invariancia_entre_politicas_sem_indeterminacao _ _ _ (Or.inl ⟨_, _, _, rfl⟩)

theorem assimetria_art4par1_item_vs_licitacao_e_plurianual_art4par3 :
    elegivelBeneficioLC123Art4 .bensOuServicosGerais 300000000 600000000 12 0 ∧
    ¬ elegivelBeneficioLC123Art4 .obrasOuEngenharia 300000000 600000000 12 0 ∧
    elegivelBeneficioLC123Art4 .obrasOuEngenharia 900000000 900000000 24 0 := by
  refine ⟨?_, ?_, ?_⟩
  · simp [elegivelBeneficioLC123Art4, valorAferidoArt4, tetoReceitaEPPCentavos]
  · simp [elegivelBeneficioLC123Art4, valorAferidoArt4, tetoReceitaEPPCentavos]
  · simp [elegivelBeneficioLC123Art4, valorAferidoArt4, tetoReceitaEPPCentavos]

theorem empate_ficto_pregao_implica_geral_e_testemunha_divergencia :
    (∀ m p, empateFictoArt44 .pregao m p → empateFictoArt44 .outrasModalidades m p) ∧
    (empateFictoArt44 .outrasModalidades 10000000 10800000 ∧
      ¬ empateFictoArt44 .pregao 10000000 10800000) := by
  refine ⟨?_, ?_, ?_⟩
  · intro m p ⟨hm, hle, h5⟩
    exact ⟨hm, hle, by omega⟩
  · simp only [empateFictoArt44]
    exact ⟨by omega, by omega, by omega⟩
  · simp only [empateFictoArt44]
    rintro ⟨_, _, h5⟩
    omega

theorem art75_consorcio_dobra_teto_e_par7_escapa_somatorio :
    (∀ t v, t.art75Par7 < t.art75I → t.art75I ≤ v → v < 2 * t.art75I →
      ¬ dispensavelPorValorArt75 t .obraOuEngenharia .orgaoComum v 0 ∧
      dispensavelPorValorArt75 t .obraOuEngenharia .consorcioOuAgenciaExecutiva v 0) ∧
    (∀ t v gasto, v ≤ t.art75Par7 →
      dispensavelPorValorArt75 t .manutencaoVeiculo .orgaoComum v gasto) := by
  constructor
  · intro t v _ hlo hhi
    constructor
    · rintro (⟨hobj, _⟩ | hlt)
      · cases hobj
      · simp only [tetoDispensaArt75] at hlt
        omega
    · right
      simp only [tetoDispensaArt75]
      omega
  · intro t v gasto hv
    exact Or.inl ⟨rfl, hv⟩

theorem art49IV_remissao_congelada_lei8666_sensibilidade_art189 :
    aplicar [regraArt49IVLiteral] (.lei14133Art75IeII, diasNucleo 2026 6 1) = .vazio ∧
    operacional (politicaNeutra EfeitoArt49IV)
      (aplicar [regraArt49IVLiteral] (.lei14133Art75IeII, diasNucleo 2026 6 1)) =
      .indeterminado .vazio ∧
    operacional politicaRemissaoArt189Lei14133
      (aplicar [regraArt49IVLiteral] (.lei14133Art75IeII, diasNucleo 2026 6 1)) =
      .determinado .preferenciaMEEPP []
        (some (politicaRemissaoArt189Lei14133.nome, politicaRemissaoArt189Lei14133.fundamento)) := by
  decide +kernel

#auditar_axiomas

end Formal.DispensaMEEPP
