import Init.Omega
import Lean.Elab.Tactic.Decide
import Formal.Auditoria
import Formal.Nucleo
import Formal.Parametros14133
import Formal.Licitacoes
import Formal.DispensaMEEPP
import Formal.ReformaTributaria
import Formal.Lindb
import Formal.CenariosReforma
import Formal.Esferas

/-!
# Habitação de hipóteses dos teoremas parametrizados

Este módulo fornece testemunhas concretas, verificadas pelo kernel do Lean, que satisfazem
as hipóteses de todos os teoremas parametrizados com hipóteses não triviais nos módulos
jurídicos (`Lindb`, `Parametros14133`, `Licitacoes`, `DispensaMEEPP`, `Esferas`,
`ReformaTributaria` e `CenariosReforma`), garantindo que nenhum desses teoremas seja
vacuamente verdadeiro.

O kernel certifica apenas que as hipóteses codificadas no modelo são simultaneamente
satisfatíveis; a fidelidade das hipóteses ao texto oficial continua dependendo de revisão
externa.
-/

namespace Formal.Habitacao

open Formal.Nucleo

/-! ## 1. `Formal.Lindb` -/

section Lindb

open Formal.Lindb

theorem habitacao_lindb_art1par3_republicacao_reinicia :
    let p := diasNucleo 2025 1 1
    let r := diasNucleo 2025 1 10
    let n : Int := 45
    inicioVigenciaAposRepublicacao p r n = r + n ∧
    inicioVigenciaAposRepublicacao p r n ≥ inicioVigenciaVacatio p n :=
  lindb_art1par3_republicacao_reinicia (diasNucleo 2025 1 1) (diasNucleo 2025 1 10) 45
    (by decide) (by decide) (by decide)

theorem habitacao_lindb_art1par4_republicacao_na_vigencia_nao_reinicia :
    let p := diasNucleo 2025 1 1
    let r := diasNucleo 2025 2 15
    let n : Int := 45
    inicioVigenciaAposRepublicacao p r n = inicioVigenciaVacatio p n :=
  lindb_art1par4_republicacao_na_vigencia_nao_reinicia (diasNucleo 2025 1 1)
    (diasNucleo 2025 2 15) 45 (by decide)

theorem habitacao_lindb_art2par3_sem_repristinacao_automatica :
    vigenteEm "lei-A" 10 [.revogacao "lei-B" "lei-A" 20] 30 = false :=
  lindb_art2par3_sem_repristinacao_automatica "lei-A" "lei-B" 10 20 30
    [.revogacao "lei-B" "lei-A" 20] (by decide) List.mem_cons_self (by decide)
    (by intro r d hm; simp at hm)

theorem habitacao_lindb_art2par3_repristinacao_expressa :
    vigenteEm "lei-A" 10
      [.revogacao "lei-B" "lei-A" 20, .restauracaoExpressa "lei-C" "lei-A" 25] 30 = true :=
  lindb_art2par3_repristinacao_expressa "lei-A" "lei-C" 10 25 30
    [.revogacao "lei-B" "lei-A" 20, .restauracaoExpressa "lei-C" "lei-A" 25]
    (by decide) (by decide)
    (List.mem_cons_of_mem _ List.mem_cons_self)
    (by
      intro r d hm
      simp only [List.mem_cons, List.mem_nil_iff, or_false] at hm
      rcases hm with h1 | h2
      · cases h1; decide
      · cases h2)

theorem habitacao_divergencia_lindb_vs_repristinacao_automatica :
    let cadeia := [EventoNormativo.revogacao "lei-B" "lei-A" 20,
      EventoNormativo.revogacao "lei-C" "lei-B" 25]
    vigenteEm "lei-A" 10 cadeia 30 = false ∧
    vigenteComRepristinacao "lei-A" 10 cadeia 30 = true :=
  divergencia_lindb_vs_repristinacao_automatica "lei-A" "lei-B" "lei-C"
    (by decide) 10 20 25 30 (by decide) (by decide) (by decide)

theorem habitacao_lindb_art1par4_correcao_como_lei_nova :
    let (vOrig, vCorr) := vigenciaOriginalECorrecaoEmVigor 0 50 45 30
    vOrig ≤ 60 ∧ 60 < vCorr ∧ vOrig < vCorr :=
  lindb_art1par4_correcao_como_lei_nova 0 50 45 30 60
    (by decide) (by decide) ⟨by decide, by decide⟩

end Lindb

/-! ## 2. `Formal.Parametros14133` -/

section Parametros14133

open Formal.Parametros14133

theorem habitacao_cadeia_art182_sem_lacuna_nem_conflito_2021_2026 :
    ∃ v id f, consultarParametro versoesArt182
      (diasNucleo 2026 1 1) (diasNucleo 2026 1 1) = .unico v id f :=
  cadeia_art182_sem_lacuna_nem_conflito_2021_2026
    (diasNucleo 2026 1 1) (diasNucleo 2026 1 1)
    (by decide) (by decide) (by decide)

end Parametros14133

/-! ## 3. `Formal.Licitacoes` -/

section Licitacoes

open Formal.Licitacoes

private def licPregaoBemComum : Licitacao :=
  ⟨.pregao, .bemComum, .menorPreco, .naoAplicavel⟩

theorem habitacao_art55_cobertura_total_sem_lacuna :
    (prazosDistintosArt55 licPregaoBemComum).length ≥ 1 :=
  art55_cobertura_total_sem_lacuna licPregaoBemComum (by decide)

theorem habitacao_art55_univoco_para_pregao_leilao_concurso :
    (prazosDistintosArt55 licPregaoBemComum).length = 1 :=
  art55_univoco_para_pregao_leilao_concurso licPregaoBemComum (by decide) (by decide)

theorem habitacao_art55_classificacao_exaustiva_conflitos :
    ((prazosDistintosArt55 licBensTicTecnicaEPreco).length > 1 ↔
      parConflitanteArt55 licBensTicTecnicaEPreco) ∧
    ((prazosDistintosArt55 licPregaoBemComum).length > 1 ↔
      parConflitanteArt55 licPregaoBemComum) :=
  ⟨art55_classificacao_exaustiva_conflitos licBensTicTecnicaEPreco (by decide),
   art55_classificacao_exaustiva_conflitos licPregaoBemComum (by decide)⟩

theorem habitacao_art55_nucleo_conflito_equiv_prazosDistintos :
    juizoEhConflito (juizoPrazoArt55 licObraIntegradaTecnicaEPreco) = true ↔
      (prazosDistintosArt55 licObraIntegradaTecnicaEPreco).length > 1 :=
  art55_nucleo_conflito_equiv_prazosDistintos licObraIntegradaTecnicaEPreco (by decide)

theorem habitacao_art55_politicas_concordam_sem_conflito :
    decidirPrazoArt55 politicaMaiorPrazoArt55 licServicoEspecialTecnicaEPreco =
      decidirPrazoArt55 politicaLexSpecialisCriterioArt55 licServicoEspecialTecnicaEPreco :=
  art55_politicas_concordam_sem_conflito licServicoEspecialTecnicaEPreco (by decide) (by decide)

theorem habitacao_art55_sensibilidade_politicas_divergencia_exata :
    (resultadoValor (decidirPrazoArt55 politicaMaiorPrazoArt55 licObraIntegradaTecnicaEPreco) ≠
      resultadoValor (decidirPrazoArt55 politicaLexSpecialisCriterioArt55 licObraIntegradaTecnicaEPreco)) ↔
    (licObraIntegradaTecnicaEPreco.objeto = .obraOuServicoEspecialEngenharia ∧
      licObraIntegradaTecnicaEPreco.regime = .contratacaoIntegrada ∧
      (licObraIntegradaTecnicaEPreco.criterio = .tecnicaEPreco ∨
        licObraIntegradaTecnicaEPreco.criterio = .melhorTecnicaOuArtistico)) :=
  art55_sensibilidade_politicas_divergencia_exata licObraIntegradaTecnicaEPreco (by decide)

private theorem semRecessoLongo_semFeriados :
    ∀ z : Int, ∃ k : Nat, k < 14 ∧ diaUtil (fun _ => false) (z + k) = true := by
  intro z
  have h := proximoDiaUtilFds_eh_dia_util z
  unfold proximoDiaUtilFds at h
  by_cases h5 : (diaSemana z == 5) = true
  · simp only [h5, ↓reduceIte] at h
    exact ⟨2, by omega, h⟩
  · simp only [h5, Bool.false_eq_true, ↓reduceIte] at h
    by_cases h6 : (diaSemana z == 6) = true
    · simp only [h6, ↓reduceIte] at h
      exact ⟨1, by omega, h⟩
    · simp only [h6, Bool.false_eq_true, ↓reduceIte] at h
      exact ⟨0, by omega, by simpa using h⟩

theorem habitacao_art183_dias_uteis_termina_em_dia_util :
    diaUtil (fun _ => false)
      (prazoDiasUteisArt183 (fun _ => false) (diasNucleo 2026 4 6) (7 + 1)) = true :=
  art183_dias_uteis_termina_em_dia_util (fun _ => false) semRecessoLongo_semFeriados
    (diasNucleo 2026 4 6) 7

theorem habitacao_art163iii_reabilitacao_antecipada :
    (¬ reabilitacaoAntecipadaPossivelArt163 .impedimento 12 11) ∧
    (∃ t, reabilitacaoAntecipadaPossivelArt163 .impedimento 24 t) ∧
    (∃ t, reabilitacaoAntecipadaPossivelArt163 .inidoneidade 48 t) :=
  ⟨art163iii_impossibilidade_reabilitacao_antecipada_piso.2 12 11 (by decide),
   art163iii_reabilitacao_antecipada_possivel_acima_piso.1 24 (by decide) (by decide),
   art163iii_reabilitacao_antecipada_possivel_acima_piso.2 48 (by decide) (by decide)⟩

theorem habitacao_art156par3_multa_factibilidade :
    (∃ m, multaValidaArt156Par3 10000 m) ∧
    (¬ ∃ m, multaValidaArt156Par3 3 m) :=
  ⟨art156par3_multa_factibilidade_e_limiar_centavos.1 10000 (by decide),
   art156par3_multa_factibilidade_e_limiar_centavos.2 3 (by decide) (by decide)⟩

end Licitacoes

/-! ## 4. `Formal.DispensaMEEPP` -/

section DispensaMEEPP

open Formal.Parametros14133
open Formal.DispensaMEEPP

theorem habitacao_colisao_deontica_art48I_vs_art48IV_lc238 :
    ∃ ds, juizoArt48PosLC238 tabelaDecreto12807 .truncar 3274605 = .conflito ds ∧
      ("lc123-art48-I-lc238", (regraLC48I_LC238 tabelaDecreto12807).fonte,
        RegimeParticipacaoLC48.exclusivaMEEPP) ∈ ds ∧
      ("lc123-art48-IV-lc238", (regraLC48IV_LC238 tabelaDecreto12807 .truncar).fonte,
        RegimeParticipacaoLC48.exclusivaMEI) ∈ ds :=
  colisao_deontica_art48I_vs_art48IV_lc238 tabelaDecreto12807 .truncar 3274605
    (by decide) (by decide)

theorem habitacao_sensibilidade_politicas_art48_concordam_acima_teto_mei :
    politicaDecisaoLC48 politicaOpcaoMEIArt48IV tabelaDecreto12807 .truncar 3274606 =
      politicaDecisaoLC48 politicaAberturaMEEPPArt48I tabelaDecreto12807 .truncar 3274606 :=
  sensibilidade_politicas_art48_concordam_acima_teto_mei tabelaDecreto12807 .truncar 3274606
    (by decide) (by decide)

theorem habitacao_empate_ficto_pregao_implica_geral :
    empateFictoArt44 .outrasModalidades 10000000 10500000 :=
  empate_ficto_pregao_implica_geral_e_testemunha_divergencia.1 10000000 10500000
    ⟨by decide, by decide, by decide⟩

theorem habitacao_art75_consorcio_e_par7 :
    (¬ dispensavelPorValorArt75 tabelaDecreto12807 .obraOuEngenharia .orgaoComum 13098420 0 ∧
      dispensavelPorValorArt75 tabelaDecreto12807 .obraOuEngenharia .consorcioOuAgenciaExecutiva 13098420 0) ∧
    dispensavelPorValorArt75 tabelaDecreto12807 .manutencaoVeiculo .orgaoComum 1047874 50000000 :=
  ⟨art75_consorcio_dobra_teto_e_par7_escapa_somatorio.1 tabelaDecreto12807 13098420
      (by decide) (by decide) (by decide),
   art75_consorcio_dobra_teto_e_par7_escapa_somatorio.2 tabelaDecreto12807 1047874 50000000
      (by decide)⟩

end DispensaMEEPP

/-! ## 5. `Formal.Esferas` -/

section Esferas

open Formal.Esferas

private def matConcorrenteEx : Materia :=
  ⟨"consumo-habitacao", some .concorrente, false⟩

private def matPrivativaEx : Materia :=
  ⟨"civil-habitacao", some .privativaUniao, false⟩

private def matResidualEx : Materia :=
  ⟨"residual-habitacao", some (.residualEstado false), false⟩

theorem habitacao_cf_art24_par3_plena_sem_federal_no_topico :
    let le : Lei := ⟨"est-plena", .estado, matConcorrenteEx, .plena, 2020, none, 1, 10, true, true, false⟩
    eficaciaEm le [le] 2025 = .eficaz :=
  cf_art24_par3_plena_sem_federal_no_topico
    ⟨"est-plena", .estado, matConcorrenteEx, .plena, 2020, none, 1, 10, true, true, false⟩
    [⟨"est-plena", .estado, matConcorrenteEx, .plena, 2020, none, 1, 10, true, true, false⟩]
    2025 rfl rfl rfl rfl (by decide)
    (by
      intro f hf he
      simp only [List.mem_cons, List.mem_nil_iff, or_false] at hf
      subst hf
      cases he)

theorem habitacao_cf_art24_par4_suspensao_no_contrario :
    let le : Lei := ⟨"est-top1-contr", .estado, matConcorrenteEx, .plena, 2020, none, 1, 10, true, true, false⟩
    let leOutro : Lei := ⟨"est-top2", .estado, matConcorrenteEx, .plena, 2020, none, 2, 20, true, true, false⟩
    let leCompat : Lei := ⟨"est-top1-compat", .estado, matConcorrenteEx, .plena, 2020, none, 1, 99, true, true, false⟩
    let lf : Lei := ⟨"fed-top1", .uniao, matConcorrenteEx, .normaGeral, 2022, none, 1, 99, true, true, false⟩
    let leis := [le, leOutro, leCompat, lf]
    eficaciaEm le leis 2022 = .suspensa ∧
    eficaciaEm leOutro leis 2022 = .eficaz ∧
    eficaciaEm leCompat leis 2022 = .eficaz := by
  let le : Lei := ⟨"est-top1-contr", .estado, matConcorrenteEx, .plena, 2020, none, 1, 10, true, true, false⟩
  let leOutro : Lei := ⟨"est-top2", .estado, matConcorrenteEx, .plena, 2020, none, 2, 20, true, true, false⟩
  let leCompat : Lei := ⟨"est-top1-compat", .estado, matConcorrenteEx, .plena, 2020, none, 1, 99, true, true, false⟩
  let lf : Lei := ⟨"fed-top1", .uniao, matConcorrenteEx, .normaGeral, 2022, none, 1, 99, true, true, false⟩
  let leis := [le, leOutro, leCompat, lf]
  exact cf_art24_par4_suspensao_no_contrario le leOutro leCompat lf leis 2022
    rfl rfl rfl rfl (by decide)
    (by simp [leis]) rfl (by decide) rfl (by decide) (by decide) rfl (by decide)
    rfl rfl rfl rfl (by decide)
    (by
      intro f hf he
      simp only [leis, List.mem_cons, List.mem_nil_iff, or_false] at hf
      rcases hf with rfl | rfl | rfl | rfl
      · cases he
      · cases he
      · cases he
      · intro _ _ _; decide)
    rfl rfl rfl rfl (by decide)
    (by
      intro f hf he
      simp only [leis, List.mem_cons, List.mem_nil_iff, or_false] at hf
      rcases hf with rfl | rfl | rfl | rfl
      · cases he
      · cases he
      · cases he
      · intro _ _ _ _; decide)
    (by
      intro f hf he
      simp only [leis, List.mem_cons, List.mem_nil_iff, or_false] at hf
      rcases hf with rfl | rfl | rfl | rfl
      · cases he
      · cases he
      · cases he
      · intro _ _ _ _ _; rfl)

theorem habitacao_cf_art24_par2_coexistencia_suplementar :
    let lf : Lei := ⟨"fed-geral", .uniao, matConcorrenteEx, .normaGeral, 2020, none, 1, 50, true, true, false⟩
    let le : Lei := ⟨"est-supl", .estado, matConcorrenteEx, .suplementar, 2021, none, 1, 50, true, true, false⟩
    let leis := [lf, le]
    eficaciaEm lf leis 2022 = .eficaz ∧ eficaciaEm le leis 2022 = .eficaz := by
  let lf : Lei := ⟨"fed-geral", .uniao, matConcorrenteEx, .normaGeral, 2020, none, 1, 50, true, true, false⟩
  let le : Lei := ⟨"est-supl", .estado, matConcorrenteEx, .suplementar, 2021, none, 1, 50, true, true, false⟩
  let leis := [lf, le]
  exact cf_art24_par2_coexistencia_suplementar lf le leis 2022
    rfl rfl (by simp [leis]) rfl rfl rfl rfl (by decide) rfl rfl (by decide)
    (by
      intro f hf he
      simp only [leis, List.mem_cons, List.mem_nil_iff, or_false] at hf
      rcases hf with rfl | rfl
      · intro _ _ _ _; rfl
      · cases he)

theorem habitacao_cf_art22_privativa_e_delegacao_lc :
    let le : Lei := ⟨"est-del", .estado, matPrivativaEx, .plena, 2020, none, 1, 1, true, true, true⟩
    let lOutro : Lei := ⟨"mun-priv", .municipio, matPrivativaEx, .local, 2020, none, 1, 1, true, true, false⟩
    let leis := [le, lOutro]
    (eficaciaEm le leis 2022 = .eficaz ↔ le.delegadaPorLC = true) ∧
    eficaciaEm lOutro leis 2022 = .ineficaz :=
  cf_art22_privativa_e_delegacao_lc
    ⟨"est-del", .estado, matPrivativaEx, .plena, 2020, none, 1, 1, true, true, true⟩
    ⟨"mun-priv", .municipio, matPrivativaEx, .local, 2020, none, 1, 1, true, true, false⟩
    [⟨"est-del", .estado, matPrivativaEx, .plena, 2020, none, 1, 1, true, true, true⟩,
     ⟨"mun-priv", .municipio, matPrivativaEx, .local, 2020, none, 1, 1, true, true, false⟩]
    2022 rfl rfl (by decide) rfl (Or.inl rfl) (by decide)

theorem habitacao_cf_art30_II_suplementar_municipal_cede_a_superior_contraria :
    let ls : Lei := ⟨"fed-sup", .uniao, matConcorrenteEx, .normaGeral, 2020, none, 1, 10, true, true, false⟩
    let lm : Lei := ⟨"mun-supl", .municipio, matConcorrenteEx, .suplementar, 2021, none, 1, 20, true, true, false⟩
    let leis := [ls, lm]
    eficaciaEm lm leis 2022 = .ineficaz :=
  cf_art30_II_suplementar_municipal_cede_a_superior_contraria
    ⟨"mun-supl", .municipio, matConcorrenteEx, .suplementar, 2021, none, 1, 20, true, true, false⟩
    ⟨"fed-sup", .uniao, matConcorrenteEx, .normaGeral, 2020, none, 1, 10, true, true, false⟩
    [⟨"fed-sup", .uniao, matConcorrenteEx, .normaGeral, 2020, none, 1, 10, true, true, false⟩,
     ⟨"mun-supl", .municipio, matConcorrenteEx, .suplementar, 2021, none, 1, 20, true, true, false⟩]
    2022 (Or.inl rfl) rfl rfl (by decide)
    List.mem_cons_self (by decide) (by decide) rfl (by decide)

theorem habitacao_cf_art25_par1_art32_par1_residual_estado_e_df :
    let l : Lei := ⟨"df-res", .df, matResidualEx, .plena, 2020, none, 1, 1, true, true, false⟩
    eficaciaEm l [l] 2022 = .eficaz ↔ false = false :=
  cf_art25_par1_art32_par1_residual_estado_e_df
    ⟨"df-res", .df, matResidualEx, .plena, 2020, none, 1, 1, true, true, false⟩
    [⟨"df-res", .df, matResidualEx, .plena, 2020, none, 1, 1, true, true, false⟩]
    2022 false rfl (Or.inr rfl) (by decide)

end Esferas

/-! ## 6. `Formal.ReformaTributaria` -/

section ReformaTributaria

open Formal.ReformaTributaria

theorem habitacao_transicao_vazia_fora_2026_2028 :
    aplicar regrasTransicao ⟨.ibsEstadual, 2025, false⟩ = .vazio ∧
    aplicar regrasTransicao ⟨.cbs, 2029, false⟩ = .vazio :=
  ⟨transicao_vazia_fora_2026_2028 ⟨.ibsEstadual, 2025, false⟩ (Or.inl (by decide)),
   transicao_vazia_fora_2026_2028 ⟨.cbs, 2029, false⟩ (Or.inr (by decide))⟩

theorem habitacao_soma_ibs_cbs_2027_2028_neutra :
    somaTransicao 880 2027 false = some 880 ∧
    somaTransicao 880 2028 false = some 880 :=
  ⟨soma_ibs_cbs_2027_2028_neutra 880 (by decide) 2027 (Or.inl rfl),
   soma_ibs_cbs_2027_2028_neutra 880 (by decide) 2028 (Or.inr rfl)⟩

theorem habitacao_reducao_vazia_fora_2029_2032 :
    aplicar regrasReducao (.icms, 2028) = .vazio ∧
    aplicar regrasReducao (.iss, 2033) = .vazio :=
  ⟨reducao_vazia_fora_2029_2032 .icms 2028 (Or.inl (by decide)),
   reducao_vazia_fora_2029_2032 .iss 2033 (Or.inr (by decide))⟩

theorem habitacao_ec132_art23_vigencia_escalonada :
    (emIntervaloHalfOpen dataEC132DOU none (diasNucleo 2023 12 20) = false ∧
      emIntervaloHalfOpen dataInicio2027 none (diasNucleo 2023 12 20) = false ∧
      emIntervaloHalfOpen dataInicio2033 none (diasNucleo 2023 12 20) = false) ∧
    (emIntervaloHalfOpen dataEC132DOU none (diasNucleo 2026 1 1) = true ∧
      emIntervaloHalfOpen dataInicio2027 none (diasNucleo 2026 1 1) = false ∧
      emIntervaloHalfOpen dataInicio2033 none (diasNucleo 2026 1 1) = false) ∧
    (emIntervaloHalfOpen dataEC132DOU none (diasNucleo 2029 1 1) = true ∧
      emIntervaloHalfOpen dataInicio2027 none (diasNucleo 2029 1 1) = true ∧
      emIntervaloHalfOpen dataInicio2033 none (diasNucleo 2029 1 1) = false) ∧
    (emIntervaloHalfOpen dataEC132DOU none (diasNucleo 2033 1 1) = true ∧
      emIntervaloHalfOpen dataInicio2027 none (diasNucleo 2033 1 1) = true ∧
      emIntervaloHalfOpen dataInicio2033 none (diasNucleo 2033 1 1) = true) :=
  ⟨(ec132_art23_vigencia_escalonada (diasNucleo 2023 12 20)).1 (by decide),
   (ec132_art23_vigencia_escalonada (diasNucleo 2026 1 1)).2.1 (by decide) (by decide),
   (ec132_art23_vigencia_escalonada (diasNucleo 2029 1 1)).2.2.1 (by decide) (by decide),
   (ec132_art23_vigencia_escalonada (diasNucleo 2033 1 1)).2.2.2 (by decide)⟩

theorem habitacao_lc214_art544_vigencia_vs_efeitos :
    (emIntervaloHalfOpen dataLC214Pub none (diasNucleo 2025 1 16) = true ∧
      produzEfeitosEm dataLC214Pub none (some dataInicio2026) (diasNucleo 2025 1 16) = false) ∧
    produzEfeitosEm dataLC214Pub none (some dataInicio2026) (diasNucleo 2026 1 1) = true ∧
    produzEfeitosEm dataLC214Pub none (some dataInicio2025) (diasNucleo 2025 1 15) = false ∧
    produzEfeitosEm dataLC214Pub none (some dataInicio2025) (diasNucleo 2025 1 16) = true ∧
    produzEfeitosEm dataLC214Pub none (some dataLC214Art544IncI) (diasNucleo 2025 4 30) = false ∧
    produzEfeitosEm dataLC214Pub none (some dataLC214Art544IncI) (diasNucleo 2025 5 1) = true :=
  ⟨(lc214_art544_vigencia_vs_efeitos (diasNucleo 2025 1 16)).1 (by decide) (by decide),
   (lc214_art544_vigencia_vs_efeitos (diasNucleo 2026 1 1)).2.1 (by decide),
   (lc214_art544_vigencia_vs_efeitos (diasNucleo 2025 1 15)).2.2.1 (by decide),
   (lc214_art544_vigencia_vs_efeitos (diasNucleo 2025 1 16)).2.2.2.1 (by decide),
   (lc214_art544_vigencia_vs_efeitos (diasNucleo 2025 4 30)).2.2.2.2.1 (by decide) (by decide),
   (lc214_art544_vigencia_vs_efeitos (diasNucleo 2025 5 1)).2.2.2.2.2 (by decide)⟩

theorem habitacao_lc227_posterga_efeitos_lc214_art544_incIII :
    (produzEfeitosEm dataLC214Pub (some dataLC227DOU) (some dataInicio2026) (diasNucleo 2026 1 1) = true ∧
      emIntervaloHalfOpen dataLC227DOU none (diasNucleo 2026 1 1) = false) ∧
    (produzEfeitosEm dataLC214Pub (some dataLC227DOU) (some dataInicio2026) (diasNucleo 2026 1 14) = false ∧
      emIntervaloHalfOpen dataLC227DOU none (diasNucleo 2026 1 14) = true ∧
      produzEfeitosEm dataLC227DOU none (some dataInicio2027) (diasNucleo 2026 1 14) = false) ∧
    (produzEfeitosEm dataLC214Pub (some dataLC227DOU) (some dataInicio2026) (diasNucleo 2027 1 1) = false ∧
      produzEfeitosEm dataLC227DOU none (some dataInicio2027) (diasNucleo 2027 1 1) = true) :=
  ⟨(lc227_posterga_efeitos_lc214_art544_incIII (diasNucleo 2026 1 1)).1 (by decide) (by decide),
   (lc227_posterga_efeitos_lc214_art544_incIII (diasNucleo 2026 1 14)).2.1 (by decide) (by decide),
   (lc227_posterga_efeitos_lc214_art544_incIII (diasNucleo 2027 1 1)).2.2 (by decide)⟩

theorem habitacao_lc227_revogacao_art181_e_efeitos_art182 :
    (emIntervaloHalfOpen dataLC214Pub (some dataLC227DOU) (diasNucleo 2026 1 14) = false ∧
      produzEfeitosEm dataLC214Pub (some dataLC227DOU) (some dataInicio2026) (diasNucleo 2026 1 14) = false ∧
      produzEfeitosEm dataLC227DOU none (some dataLC227DOU) (diasNucleo 2026 1 14) = true) ∧
    (emIntervaloHalfOpen dataLC227DOU none (diasNucleo 2026 1 14) = true ∧
      produzEfeitosEm dataLC227DOU none (some dataInicio2027) (diasNucleo 2026 1 14) = false) ∧
    produzEfeitosEm dataLC227DOU none (some dataInicio2027) (diasNucleo 2027 1 1) = true :=
  ⟨(lc227_revogacao_art181_e_efeitos_art182 (diasNucleo 2026 1 14)).1 (by decide),
   (lc227_revogacao_art181_e_efeitos_art182 (diasNucleo 2026 1 14)).2.1 (by decide) (by decide),
   (lc227_revogacao_art181_e_efeitos_art182 (diasNucleo 2027 1 1)).2.2 (by decide)⟩

end ReformaTributaria

/-! ## 7. `Formal.CenariosReforma` -/

section CenariosReforma

open Formal.ReformaTributaria
open Formal.CenariosReforma

private def cenarioBaseHabitacao : CenarioEmpresa := {
  id := "habitacao-base"
  descricao := "Testemunha concreta no regime regular"
  setorExemplo := "servicos"
  receitaAnualCentavosExemplo := 100000000
  optanteSimples := false
  cumpreObrigacoesAcessorias2026 := true
  combustivelRegimeEspecifico := false
  produtoComIndustrializacaoIncentivadaZFM := false
  aliquotaReferenciaCBS := 880
  aliquotaPisCofins2026 := 925
  aliquotaIpi2026 := 0
}

theorem habitacao_tabela_transicao_fecha_todo_ano :
    ehDeterminado (aplicar regrasTransicao ⟨.cbs, 2026, false⟩) ∧
    aplicar regrasTransicao ⟨.ibsMunicipal, 2026, false⟩ = .vazio ∧
    aplicar regrasTransicao ⟨.ibsEstadual, 2025, false⟩ = .vazio :=
  ⟨(tabela_transicao_fecha_todo_ano ⟨.cbs, 2026, false⟩).1 (Or.inl ⟨rfl, by decide⟩),
   (tabela_transicao_fecha_todo_ano ⟨.ibsMunicipal, 2026, false⟩).2.1 ⟨rfl, rfl⟩,
   (tabela_transicao_fecha_todo_ano ⟨.ibsEstadual, 2025, false⟩).2.2 (Or.inl (by decide))⟩

theorem habitacao_cenario_rejeita_fora_do_escopo :
    (∃ msg, cenarioEmpresaNova2026vs2027 { cenarioBaseHabitacao with optanteSimples := true } = .error msg) ∧
    (∃ msg, cenarioEmpresaNova2026vs2027 { cenarioBaseHabitacao with combustivelRegimeEspecifico := true } = .error msg) ∧
    (∃ msg, cenarioEmpresaNova2026vs2027 { cenarioBaseHabitacao with produtoComIndustrializacaoIncentivadaZFM := true } = .error msg) ∧
    (∃ msg, cenarioEmpresaNova2026vs2027 { cenarioBaseHabitacao with aliquotaReferenciaCBS := 9 } = .error msg) :=
  ⟨cenario_rejeita_fora_do_escopo _ (Or.inl rfl),
   cenario_rejeita_fora_do_escopo _ (Or.inr (Or.inl rfl)),
   cenario_rejeita_fora_do_escopo _ (Or.inr (Or.inr (Or.inl rfl))),
   cenario_rejeita_fora_do_escopo _ (Or.inr (Or.inr (Or.inr (by decide))))⟩

theorem habitacao_ano_teste_2026_neutro_apos_dispensa_ou_compensacao :
    (∃ r26, resumoAno2026 cenarioBaseHabitacao = .ok r26 ∧
      r26.aliquotaIbsCbsNominalBps = 100 ∧
      r26.aliquotaExcedenteArt348IncIIBps = 0 ∧
      r26.aliquotaTotalEfetivaBps = 925) ∧
    (∃ r26, resumoAno2026 { cenarioBaseHabitacao with cumpreObrigacoesAcessorias2026 := false } = .ok r26 ∧
      r26.aliquotaIbsCbsNominalBps = 100 ∧
      r26.aliquotaExcedenteArt348IncIIBps = 0 ∧
      r26.aliquotaTotalEfetivaBps = 925) := by
  have h1 := ano_teste_2026_neutro_apos_dispensa_ou_compensacao cenarioBaseHabitacao
    rfl rfl (Or.inl rfl)
  have h2 := ano_teste_2026_neutro_apos_dispensa_ou_compensacao
    { cenarioBaseHabitacao with cumpreObrigacoesAcessorias2026 := false }
    rfl rfl (Or.inr (by decide))
  rcases h1 with ⟨r1, hr1, hn1, he1, ht1, _, _⟩
  rcases h2 with ⟨r2, hr2, hn2, he2, ht2, _, _⟩
  exact ⟨⟨r1, hr1, hn1, he1, ht1⟩, ⟨r2, hr2, hn2, he2, ht2⟩⟩

theorem habitacao_cenario_empresa_nova_ibs_cbs_2026_vs_2027_universal :
    ∃ res, cenarioEmpresaNova2026vs2027 cenarioBaseHabitacao = .ok res ∧
      res.ano2026.aliquotaIbsCbsNominalBps = 100 ∧
      res.ano2027.aliquotaIbsCbsNominalBps = 880 ∧
      res.diferencaIbsCbsNominalCentavos > 0 := by
  rcases cenario_empresa_nova_ibs_cbs_2026_vs_2027_universal cenarioBaseHabitacao
    rfl rfl rfl (by decide) with ⟨res, hok, h26, h27, _, _, hgt, _, _⟩
  exact ⟨res, hok, h26, h27, (hgt (by decide)).2.2 (by decide)⟩

theorem habitacao_cenario_empresa_nova_carga_efetiva_2026_vs_2027_universal :
    ∃ res, cenarioEmpresaNova2026vs2027 cenarioBaseHabitacao = .ok res ∧
      res.ano2026.aliquotaTotalEfetivaBps = 925 ∧
      res.ano2027.aliquotaTotalEfetivaBps = 880 ∧
      res.diferencaTotalEfetivoCentavos < 0 := by
  rcases cenario_empresa_nova_carga_efetiva_2026_vs_2027_universal cenarioBaseHabitacao
    rfl rfl rfl (Or.inl rfl) (by decide) with ⟨res, hok, h26, _, _, h27, _, _, hlt⟩
  exact ⟨res, hok, h26, h27, (hlt (by decide)).2.2 (by decide)⟩

theorem habitacao_cenario_simples_nacional_2026_isento_ibs_cbs :
    let cSimples := { cenarioBaseHabitacao with optanteSimples := true }
    (∃ r26, resumoAno2026 cSimples = .ok r26 ∧
      r26.aliquotaIbsCbsNominalBps = 0 ∧
      r26.aliquotaIbsCbsRecolhidaBps = 0 ∧
      r26.valorIbsCbsRecolhidoCentavos = 0) ∧
    (∃ msg, resumoAno2027 cSimples = .error msg) :=
  cenario_simples_nacional_2026_isento_ibs_cbs
    { cenarioBaseHabitacao with optanteSimples := true } rfl rfl

theorem habitacao_aliquota_residual_icms_iss_monotona_e_zera_2033 :
    aliquotaResidualIcmsIss 1800 2033 ≤ aliquotaResidualIcmsIss 1800 2028 ∧
    aliquotaResidualIcmsIss 1800 2028 = 1800 ∧
    aliquotaResidualIcmsIss 1800 2033 = 0 :=
  ⟨(aliquota_residual_icms_iss_monotona_e_zera_2033 1800).1 2028 2033 (by decide),
   (aliquota_residual_icms_iss_monotona_e_zera_2033 1800).2.1 2028 (by decide),
   (aliquota_residual_icms_iss_monotona_e_zera_2033 1800).2.2 2033 (by decide)⟩

end CenariosReforma

#auditar_axiomas

end Formal.Habitacao
