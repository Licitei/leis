import Init.Omega
import Lean.Elab.Tactic.Decide
import Formal.Auditoria
import Formal.Nucleo

namespace Formal.Parametros14133

open Formal.Nucleo

structure TabelaValoresArt182 where
  grandeVultoArt6XXII : Nat
  art37Par2 : Nat
  art70III : Nat
  art75I : Nat
  art75II : Nat
  art75IVc : Nat
  art75Par7 : Nat
  art95Par2 : Nat
  art184A : Option Nat
  deriving DecidableEq

def tabelaLei14133Original : TabelaValoresArt182 := {
  grandeVultoArt6XXII := 20000000000
  art37Par2 := 30000000
  art70III := 30000000
  art75I := 10000000
  art75II := 5000000
  art75IVc := 30000000
  art75Par7 := 800000
  art95Par2 := 1000000
  art184A := none
}

def tabelaDecreto10922 : TabelaValoresArt182 := {
  grandeVultoArt6XXII := 21608164000
  art37Par2 := 32412246
  art70III := 32412246
  art75I := 10804082
  art75II := 5402041
  art75IVc := 32412246
  art75Par7 := 864327
  art95Par2 := 1080408
  art184A := none
}

def tabelaDecreto11317 : TabelaValoresArt182 := {
  grandeVultoArt6XXII := 22883330904
  art37Par2 := 34324996
  art70III := 34324996
  art75I := 11441665
  art75II := 5720833
  art75IVc := 34324996
  art75Par7 := 915334
  art95Par2 := 1144166
  art184A := none
}

def tabelaDecreto11871 : TabelaValoresArt182 := {
  grandeVultoArt6XXII := 23962405814
  art37Par2 := 35943608
  art70III := 35943608
  art75I := 11981202
  art75II := 5990602
  art75IVc := 35943608
  art75Par7 := 958497
  art95Par2 := 1198120
  art184A := none
}

def tabelaDecreto12343 : TabelaValoresArt182 := {
  grandeVultoArt6XXII := 25090232387
  art37Par2 := 37635348
  art70III := 37635348
  art75I := 12545115
  art75II := 6272559
  art75IVc := 37635348
  art75Par7 := 1003610
  art95Par2 := 1254511
  art184A := some 157688220
}

def tabelaDecreto12807 : TabelaValoresArt182 := {
  grandeVultoArt6XXII := 26196842104
  art37Par2 := 39295263
  art70III := 39295263
  art75I := 13098420
  art75II := 6549211
  art75IVc := 39295263
  art75Par7 := 1047874
  art95Par2 := 1309841
  art184A := some 164643090
}

def versoesArt182 : List (VersaoParametro TabelaValoresArt182) := [
  {
    atoId := "lei-14133-2021"
    fonte := ⟨"federal/edicoes/br-federal-lei-2021-04-01-14133-consolidada.md", "art. 75, I, II e § 7º", 1620, 1712⟩
    publicacao := diasNucleo 2021 4 1
    vigenciaInicio := diasNucleo 2021 4 1
    efeitosInicio := diasNucleo 2021 4 1
    vigenciaFim := some (diasNucleo 2022 1 1)
    valor := tabelaLei14133Original
  },
  {
    atoId := "decreto-10922-2021"
    fonte := ⟨"federal/br-federal-decreto-2021-12-30-10922.md", "anexo-valores-2022", 45, 52⟩
    publicacao := diasNucleo 2021 12 30
    vigenciaInicio := diasNucleo 2022 1 1
    efeitosInicio := diasNucleo 2022 1 1
    vigenciaFim := some (diasNucleo 2023 1 1)
    valor := tabelaDecreto10922
  },
  {
    atoId := "decreto-11317-2022"
    fonte := ⟨"federal/br-federal-decreto-2022-12-29-11317.md", "anexo-valores-2023", 47, 54⟩
    publicacao := diasNucleo 2022 12 29
    vigenciaInicio := diasNucleo 2023 1 1
    efeitosInicio := diasNucleo 2023 1 1
    vigenciaFim := some (diasNucleo 2024 1 1)
    valor := tabelaDecreto11317
  },
  {
    atoId := "decreto-11871-2023"
    fonte := ⟨"federal/br-federal-decreto-2023-12-29-11871.md", "anexo-valores-2024", 47, 54⟩
    publicacao := diasNucleo 2023 12 29
    vigenciaInicio := diasNucleo 2024 1 1
    efeitosInicio := diasNucleo 2024 1 1
    vigenciaFim := some (diasNucleo 2025 1 1)
    valor := tabelaDecreto11871
  },
  {
    atoId := "decreto-12343-2024"
    fonte := ⟨"federal/br-federal-decreto-2024-12-30-12343.md", "anexo-valores-2025", 47, 55⟩
    publicacao := diasNucleo 2024 12 30
    vigenciaInicio := diasNucleo 2025 1 1
    efeitosInicio := diasNucleo 2025 1 1
    vigenciaFim := some (diasNucleo 2026 1 1)
    valor := tabelaDecreto12343
  },
  {
    atoId := "decreto-12807-2025"
    fonte := ⟨"federal/br-federal-decreto-2025-12-29-12807.md", "anexo-valores-2026", 49, 57⟩
    publicacao := diasNucleo 2025 12 29
    vigenciaInicio := diasNucleo 2026 1 1
    efeitosInicio := diasNucleo 2026 1 1
    vigenciaFim := none
    valor := tabelaDecreto12807
  }
]

def tetoReceitaMECentavos : Nat := 36000000

def tetoReceitaEPPCentavos : Nat := 480000000

def versoesTetoReceitaMEI : List (VersaoParametro Nat) := [
  {
    atoId := "lc-123-art18A-lc155"
    fonte := ⟨"federal/edicoes/br-federal-lei-complementar-2006-12-14-123-planalto.md", "art. 18-A, § 1º (LC 155/2016)", 1096, 1096⟩
    publicacao := diasNucleo 2016 10 27
    vigenciaInicio := diasNucleo 2018 1 1
    efeitosInicio := diasNucleo 2018 1 1
    vigenciaFim := some (diasNucleo 2028 1 1)
    valor := 8100000
  },
  {
    atoId := "lc-238-2026-art1-art18A"
    fonte := ⟨"federal/br-federal-lei-complementar-2026-10-21-238.md", "art. 1º e art. 10, I (LC 238/2026)", 56, 136⟩
    publicacao := diasNucleo 2026 10 21
    vigenciaInicio := diasNucleo 2026 10 21
    efeitosInicio := diasNucleo 2028 1 1
    vigenciaFim := none
    valor := 14000000
  }
]

inductive RegimeTetoExclusivaLC48 where
  | fixoCentavos (valor : Nat)
  | vinculadoArt75IArt182
  deriving DecidableEq

def versoesRegimeLC48I : List (VersaoParametro RegimeTetoExclusivaLC48) := [
  {
    atoId := "lc-123-art48I-lc147"
    fonte := ⟨"federal/edicoes/br-federal-lei-complementar-2006-12-14-123-planalto.md", "art. 48, I (LC 147/2014)", 1986, 1986⟩
    publicacao := diasNucleo 2014 8 7
    vigenciaInicio := diasNucleo 2014 8 8
    efeitosInicio := diasNucleo 2014 8 8
    vigenciaFim := some (diasNucleo 2027 1 1)
    valor := .fixoCentavos 8000000
  },
  {
    atoId := "lc-238-2026-art8-art48I"
    fonte := ⟨"federal/br-federal-lei-complementar-2026-10-21-238.md", "art. 8º e art. 10, II (LC 238/2026)", 116, 138⟩
    publicacao := diasNucleo 2026 10 21
    vigenciaInicio := diasNucleo 2026 10 21
    efeitosInicio := diasNucleo 2027 1 1
    vigenciaFim := none
    valor := .vinculadoArt75IArt182
  }
]

def metadeTruncada (centavos : Nat) : Nat :=
  centavos / 2

def metadeArredondadaCima (centavos : Nat) : Nat :=
  (centavos + 1) / 2

theorem cadeia_art182_sem_lacuna_nem_conflito_2021_2026
    (diaFato diaConsulta : Int)
    (h1 : diasNucleo 2021 4 1 ≤ diaFato)
    (h2 : diaFato ≤ diasNucleo 2026 12 31)
    (hc : diasNucleo 2025 12 29 ≤ diaConsulta) :
    ∃ v id f, consultarParametro versoesArt182 diaFato diaConsulta = .unico v id f := by
  have d21 : diasNucleo 2021 4 1 = 18718 := by decide +kernel
  have p21 : diasNucleo 2021 12 30 = 18991 := by decide +kernel
  have d22 : diasNucleo 2022 1 1 = 18993 := by decide +kernel
  have p22 : diasNucleo 2022 12 29 = 19355 := by decide +kernel
  have d23 : diasNucleo 2023 1 1 = 19358 := by decide +kernel
  have p23 : diasNucleo 2023 12 29 = 19720 := by decide +kernel
  have d24 : diasNucleo 2024 1 1 = 19723 := by decide +kernel
  have p24 : diasNucleo 2024 12 30 = 20087 := by decide +kernel
  have d25 : diasNucleo 2025 1 1 = 20089 := by decide +kernel
  have p25 : diasNucleo 2025 12 29 = 20451 := by decide +kernel
  have d26 : diasNucleo 2026 1 1 = 20454 := by decide +kernel
  have d26f : diasNucleo 2026 12 31 = 20818 := by decide +kernel
  unfold consultarParametro versoesArt182 versaoVigenteEm
  simp only [d21, p21, d22, p22, d23, p23, d24, p24, d25, p25, d26, d26f] at h1 h2 hc ⊢
  by_cases c1 : diaFato < 18993
  · have h_1 : 18718 ≤ diaConsulta := by omega
    have h_2 : 18991 ≤ diaConsulta := by omega
    have h_3 : 19355 ≤ diaConsulta := by omega
    have h_4 : 19720 ≤ diaConsulta := by omega
    have h_5 : 20087 ≤ diaConsulta := by omega
    have h_6 : 20451 ≤ diaConsulta := by omega
    have n2 : ¬ 18993 ≤ diaFato := by omega
    have n3 : ¬ 19358 ≤ diaFato := by omega
    have n4 : ¬ 19723 ≤ diaFato := by omega
    have n5 : ¬ 20089 ≤ diaFato := by omega
    have n6 : ¬ 20454 ≤ diaFato := by omega
    simp [h1, c1, h_1, h_2, h_3, h_4, h_5, h_6, n2, n3, n4, n5, n6, classificarDisparos]
  · by_cases c2 : diaFato < 19358
    · have g2 : 18993 ≤ diaFato := by omega
      have h_1 : 18718 ≤ diaConsulta := by omega
      have h_2 : 18991 ≤ diaConsulta := by omega
      have h_3 : 19355 ≤ diaConsulta := by omega
      have h_4 : 19720 ≤ diaConsulta := by omega
      have h_5 : 20087 ≤ diaConsulta := by omega
      have h_6 : 20451 ≤ diaConsulta := by omega
      have n3 : ¬ 19358 ≤ diaFato := by omega
      have n4 : ¬ 19723 ≤ diaFato := by omega
      have n5 : ¬ 20089 ≤ diaFato := by omega
      have n6 : ¬ 20454 ≤ diaFato := by omega
      simp [h1, c1, c2, g2, h_1, h_2, h_3, h_4, h_5, h_6, n3, n4, n5, n6, classificarDisparos]
    · by_cases c3 : diaFato < 19723
      · have g3 : 19358 ≤ diaFato := by omega
        have g2 : 18993 ≤ diaFato := by omega
        have h_1 : 18718 ≤ diaConsulta := by omega
        have h_2 : 18991 ≤ diaConsulta := by omega
        have h_3 : 19355 ≤ diaConsulta := by omega
        have h_4 : 19720 ≤ diaConsulta := by omega
        have h_5 : 20087 ≤ diaConsulta := by omega
        have h_6 : 20451 ≤ diaConsulta := by omega
        have n4 : ¬ 19723 ≤ diaFato := by omega
        have n5 : ¬ 20089 ≤ diaFato := by omega
        have n6 : ¬ 20454 ≤ diaFato := by omega
        simp [h1, c1, c2, c3, g2, g3, h_1, h_2, h_3, h_4, h_5, h_6, n4, n5, n6, classificarDisparos]
      · by_cases c4 : diaFato < 20089
        · have g4 : 19723 ≤ diaFato := by omega
          have g3 : 19358 ≤ diaFato := by omega
          have g2 : 18993 ≤ diaFato := by omega
          have h_1 : 18718 ≤ diaConsulta := by omega
          have h_2 : 18991 ≤ diaConsulta := by omega
          have h_3 : 19355 ≤ diaConsulta := by omega
          have h_4 : 19720 ≤ diaConsulta := by omega
          have h_5 : 20087 ≤ diaConsulta := by omega
          have h_6 : 20451 ≤ diaConsulta := by omega
          have n5 : ¬ 20089 ≤ diaFato := by omega
          have n6 : ¬ 20454 ≤ diaFato := by omega
          simp [h1, c1, c2, c3, c4, g2, g3, g4, h_1, h_2, h_3, h_4, h_5, h_6, n5, n6, classificarDisparos]
        · by_cases c5 : diaFato < 20454
          · have g5 : 20089 ≤ diaFato := by omega
            have g4 : 19723 ≤ diaFato := by omega
            have g3 : 19358 ≤ diaFato := by omega
            have g2 : 18993 ≤ diaFato := by omega
            have h_1 : 18718 ≤ diaConsulta := by omega
            have h_2 : 18991 ≤ diaConsulta := by omega
            have h_3 : 19355 ≤ diaConsulta := by omega
            have h_4 : 19720 ≤ diaConsulta := by omega
            have h_5 : 20087 ≤ diaConsulta := by omega
            have h_6 : 20451 ≤ diaConsulta := by omega
            have n6 : ¬ 20454 ≤ diaFato := by omega
            simp [h1, c1, c2, c3, c4, c5, g2, g3, g4, g5, h_1, h_2, h_3, h_4, h_5, h_6, n6, classificarDisparos]
          · have g6 : 20454 ≤ diaFato := by omega
            have g5 : 20089 ≤ diaFato := by omega
            have g4 : 19723 ≤ diaFato := by omega
            have g3 : 19358 ≤ diaFato := by omega
            have g2 : 18993 ≤ diaFato := by omega
            have h_1 : 18718 ≤ diaConsulta := by omega
            have h_2 : 18991 ≤ diaConsulta := by omega
            have h_3 : 19355 ≤ diaConsulta := by omega
            have h_4 : 19720 ≤ diaConsulta := by omega
            have h_5 : 20087 ≤ diaConsulta := by omega
            have h_6 : 20451 ≤ diaConsulta := by omega
            simp [h1, c1, c2, c3, c4, c5, g2, g3, g4, g5, g6, h_1, h_2, h_3, h_4, h_5, h_6, classificarDisparos]

theorem virada_2025_2026_e_bitemporalidade_decreto_12807 :
    consultarParametro versoesArt182 (diasNucleo 2025 12 31) (diasNucleo 2026 6 1) =
      .unico tabelaDecreto12343 "decreto-12343-2024"
        ⟨"federal/br-federal-decreto-2024-12-30-12343.md", "anexo-valores-2025", 47, 55⟩ ∧
    consultarParametro versoesArt182 (diasNucleo 2026 1 1) (diasNucleo 2026 6 1) =
      .unico tabelaDecreto12807 "decreto-12807-2025"
        ⟨"federal/br-federal-decreto-2025-12-29-12807.md", "anexo-valores-2026", 49, 57⟩ ∧
    consultarParametro versoesArt182 (diasNucleo 2026 1 1) (diasNucleo 2025 12 28) = .vazio := by
  decide +kernel

theorem arredondamento_ipcae_quebra_proporcao_2_para_1 :
    tabelaLei14133Original.art75I = 2 * tabelaLei14133Original.art75II ∧
    tabelaDecreto10922.art75I = 2 * tabelaDecreto10922.art75II ∧
    2 * tabelaDecreto11317.art75II = tabelaDecreto11317.art75I + 1 ∧
    2 * tabelaDecreto11871.art75II = tabelaDecreto11871.art75I + 2 ∧
    2 * tabelaDecreto12343.art75II = tabelaDecreto12343.art75I + 3 ∧
    2 * tabelaDecreto12807.art75II = tabelaDecreto12807.art75I + 2 := by
  decide +kernel

theorem metade_art75II_decreto_12807_impar_em_centavos :
    tabelaDecreto12807.art75II % 2 = 1 ∧
    metadeTruncada tabelaDecreto12807.art75II = 3274605 ∧
    metadeArredondadaCima tabelaDecreto12807.art75II = 3274606 ∧
    metadeTruncada tabelaDecreto12807.art75II < metadeArredondadaCima tabelaDecreto12807.art75II := by
  decide +kernel

theorem lc238_2026_vigente_sem_efeitos_em_2026 :
    consultarParametro versoesRegimeLC48I (diasNucleo 2026 11 1) (diasNucleo 2026 11 1) =
      .unico (.fixoCentavos 8000000) "lc-123-art48I-lc147"
        ⟨"federal/edicoes/br-federal-lei-complementar-2006-12-14-123-planalto.md", "art. 48, I (LC 147/2014)", 1986, 1986⟩ ∧
    consultarParametro versoesTetoReceitaMEI (diasNucleo 2026 11 1) (diasNucleo 2026 11 1) =
      .unico 8100000 "lc-123-art18A-lc155"
        ⟨"federal/edicoes/br-federal-lei-complementar-2006-12-14-123-planalto.md", "art. 18-A, § 1º (LC 155/2016)", 1096, 1096⟩ := by
  decide +kernel

theorem descompasso_temporal_lc238_2027_vs_2028 :
    consultarParametro versoesRegimeLC48I (diasNucleo 2027 6 1) (diasNucleo 2027 6 1) =
      .unico .vinculadoArt75IArt182 "lc-238-2026-art8-art48I"
        ⟨"federal/br-federal-lei-complementar-2026-10-21-238.md", "art. 8º e art. 10, II (LC 238/2026)", 116, 138⟩ ∧
    consultarParametro versoesTetoReceitaMEI (diasNucleo 2027 6 1) (diasNucleo 2027 6 1) =
      .unico 8100000 "lc-123-art18A-lc155"
        ⟨"federal/edicoes/br-federal-lei-complementar-2006-12-14-123-planalto.md", "art. 18-A, § 1º (LC 155/2016)", 1096, 1096⟩ ∧
    8100000 < tabelaDecreto12807.art75I ∧
    consultarParametro versoesTetoReceitaMEI (diasNucleo 2028 1 1) (diasNucleo 2028 1 1) =
      .unico 14000000 "lc-238-2026-art1-art18A"
        ⟨"federal/br-federal-lei-complementar-2026-10-21-238.md", "art. 1º e art. 10, I (LC 238/2026)", 56, 136⟩ ∧
    tabelaDecreto12807.art75I < 14000000 := by
  decide +kernel

#auditar_axiomas

end Formal.Parametros14133
