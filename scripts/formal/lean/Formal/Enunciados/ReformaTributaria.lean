import Init.Omega
import Formal.Nucleo

/-! Enunciados protegidos de `Formal.ReformaTributaria` (verificados por `lake comparator`).
Agentes mexem apenas nas provas em `Formal/ReformaTributaria.lean`.
Alterar qualquer definição ou enunciado neste arquivo exige PR separado
explicando a mudança em português e revisão do SWE 2.1. -/

namespace Formal.ReformaTributaria

open Formal.Nucleo

inductive TributoTransicao where
  | ibsEstadual
  | ibsMunicipal
  | cbs
  deriving DecidableEq

inductive Aliquota where
  | fixa (centesimos : Nat)
  | referenciaMenos (centesimos : Nat)
  deriving DecidableEq

structure FatoTransicao where
  tributo : TributoTransicao
  ano : Int
  combustivelRegimeEspecifico : Bool

def regraTransicao (id : String) (fonte : Fonte) (t : TributoTransicao)
    (anoIni anoFim : Int) (v : Aliquota) (excetoCombustivel : Bool := false) :
    Regra FatoTransicao Aliquota := {
  id := id
  fonte := fonte
  forca := .estrita
  aplica := fun x =>
    decide (x.tributo = t) && decide (anoIni ≤ x.ano) && decide (x.ano ≤ anoFim) &&
      !(excetoCombustivel && x.combustivelRegimeEspecifico)
  conclusao := fun _ => v
}

def regrasTransicao : List (Regra FatoTransicao Aliquota) := [
  regraTransicao "ec132-adct125-ibs"
    ⟨"federal/br-federal-emenda-constitucional-2023-12-20-132.md", "art. 2º (ADCT, art. 125, caput)", 599, 599⟩
    .ibsEstadual 2026 2026 (.fixa 10),
  regraTransicao "ec132-adct125-cbs"
    ⟨"federal/br-federal-emenda-constitucional-2023-12-20-132.md", "art. 2º (ADCT, art. 125, caput)", 599, 599⟩
    .cbs 2026 2026 (.fixa 90),
  regraTransicao "ec132-adct127-ibs-est"
    ⟨"federal/br-federal-emenda-constitucional-2023-12-20-132.md", "art. 2º (ADCT, art. 127, caput)", 629, 629⟩
    .ibsEstadual 2027 2028 (.fixa 5),
  regraTransicao "ec132-adct127-ibs-mun"
    ⟨"federal/br-federal-emenda-constitucional-2023-12-20-132.md", "art. 2º (ADCT, art. 127, caput)", 629, 629⟩
    .ibsMunicipal 2027 2028 (.fixa 5),
  regraTransicao "ec132-adct127-pu-cbs"
    ⟨"federal/br-federal-emenda-constitucional-2023-12-20-132.md", "art. 2º (ADCT, art. 127, caput e parágrafo único)", 629, 631⟩
    .cbs 2027 2028 (.referenciaMenos 10),
  regraTransicao "lc214-art343"
    ⟨"federal/br-federal-lei-complementar-2025-01-16-214.md", "art. 343, caput", 5409, 5409⟩
    .ibsEstadual 2026 2026 (.fixa 10),
  regraTransicao "lc214-art344-est"
    ⟨"federal/br-federal-lei-complementar-2025-01-16-214.md", "art. 344, caput", 5417, 5417⟩
    .ibsEstadual 2027 2028 (.fixa 5),
  regraTransicao "lc214-art344-mun"
    ⟨"federal/br-federal-lei-complementar-2025-01-16-214.md", "art. 344, caput", 5417, 5417⟩
    .ibsMunicipal 2027 2028 (.fixa 5),
  regraTransicao "lc214-art346"
    ⟨"federal/br-federal-lei-complementar-2025-01-16-214.md", "art. 346", 5437, 5437⟩
    .cbs 2026 2026 (.fixa 90),
  regraTransicao "lc214-art347"
    ⟨"federal/br-federal-lei-complementar-2025-01-16-214.md", "art. 347, caput", 5439, 5439⟩
    .cbs 2027 2028 (.referenciaMenos 10) (excetoCombustivel := true)
]

def confluenciaDe : Juizo β → Option (β × List String)
  | .confluencia v rs => some (v, rs.map Prod.fst)
  | _ => none

def unicoDe : Juizo β → Option (β × String)
  | .unico v id _ => some (v, id)
  | _ => none

theorem transicao_2026_2028_ec132_e_lc214_confluem :
    let j := fun t a => aplicar regrasTransicao ⟨t, a, false⟩
    confluenciaDe (j .ibsEstadual 2026) = some (.fixa 10, ["ec132-adct125-ibs", "lc214-art343"]) ∧
    confluenciaDe (j .cbs 2026) = some (.fixa 90, ["ec132-adct125-cbs", "lc214-art346"]) ∧
    j .ibsMunicipal 2026 = .vazio ∧
    (∀ a ∈ [(2027 : Int), 2028],
      confluenciaDe (j .ibsEstadual a) = some (.fixa 5, ["ec132-adct127-ibs-est", "lc214-art344-est"]) ∧
      confluenciaDe (j .ibsMunicipal a) = some (.fixa 5, ["ec132-adct127-ibs-mun", "lc214-art344-mun"]) ∧
      confluenciaDe (j .cbs a) = some (.referenciaMenos 10, ["ec132-adct127-pu-cbs", "lc214-art347"])) := by
  sorry

theorem transicao_cbs_combustivel_2027_2028_so_adct127 :
    ∀ a ∈ [(2027 : Int), 2028],
      unicoDe (aplicar regrasTransicao ⟨.cbs, a, true⟩) =
        some (.referenciaMenos 10, "ec132-adct127-pu-cbs") ∧
      confluenciaDe (aplicar regrasTransicao ⟨.ibsEstadual, a, true⟩) =
        some (.fixa 5, ["ec132-adct127-ibs-est", "lc214-art344-est"]) := by
  sorry

theorem transicao_vazia_fora_2026_2028 (x : FatoTransicao) (h : x.ano < 2026 ∨ 2028 < x.ano) :
    aplicar regrasTransicao x = .vazio := by
  sorry

def avaliarAliquota (ref : Nat) : Aliquota → Nat
  | .fixa c => c
  | .referenciaMenos c => ref - c

def valorJuizo (ref : Nat) : Juizo Aliquota → Option Nat
  | .unico v _ _ => some (avaliarAliquota ref v)
  | .confluencia v _ => some (avaliarAliquota ref v)
  | .vazio => some 0
  | .conflito _ => none

def somaTransicao (ref : Nat) (ano : Int) (combustivel : Bool) : Option Nat := do
  let e ← valorJuizo ref (aplicar regrasTransicao ⟨.ibsEstadual, ano, combustivel⟩)
  let m ← valorJuizo ref (aplicar regrasTransicao ⟨.ibsMunicipal, ano, combustivel⟩)
  let c ← valorJuizo ref (aplicar regrasTransicao ⟨.cbs, ano, combustivel⟩)
  pure (e + m + c)

theorem soma_ibs_cbs_2026_um_por_cento :
    somaTransicao 0 2026 false = some 100 := by
  sorry

theorem soma_ibs_cbs_2027_2028_neutra (ref : Nat) (href : ref ≥ 10)
    (ano : Int) (hano : ano = 2027 ∨ ano = 2028) :
    somaTransicao ref ano false = some ref := by
  sorry

inductive ImpostoSubstituido where
  | icms
  | iss
  deriving DecidableEq

def tabelaADCT128 : List (Int × Nat × Nat) :=
  [(2029, 9, 635), (2030, 8, 637), (2031, 7, 639), (2032, 6, 641)]

def tabelaLC87Art31A : List (Int × Nat × Nat) :=
  [(2029, 10, 7955), (2030, 20, 7957), (2031, 30, 7959), (2032, 40, 7961)]

def tabelaLC116Art8B : List (Int × Nat × Nat) :=
  [(2029, 10, 8023), (2030, 20, 8025), (2031, 30, 8027), (2032, 40, 8029)]

def incisoRomano : Int → String
  | 2029 => "I" | 2030 => "II" | 2031 => "III" | 2032 => "IV" | _ => "?"

def regrasADCT128 : List (Regra (ImpostoSubstituido × Int) Nat) :=
  tabelaADCT128.map fun (ano, decimos, linha) => {
    id := s!"ec132-adct128-{incisoRomano ano}"
    fonte := ⟨"federal/br-federal-emenda-constitucional-2023-12-20-132.md",
      s!"art. 2º (ADCT, art. 128, {incisoRomano ano})", linha, linha⟩
    forca := .estrita
    aplica := fun x => decide (x.2 = ano)
    conclusao := fun _ => decimos * 10
  }

def regrasReducaoLC214 (imp : ImpostoSubstituido) (prefixo dispositivo : String)
    (tabela : List (Int × Nat × Nat)) : List (Regra (ImpostoSubstituido × Int) Nat) :=
  tabela.map fun (ano, reducao, linha) => {
    id := s!"{prefixo}-{incisoRomano ano}"
    fonte := ⟨"federal/br-federal-lei-complementar-2025-01-16-214.md",
      s!"{dispositivo}, {incisoRomano ano}", linha, linha⟩
    forca := .estrita
    aplica := fun x => decide (x.1 = imp) && decide (x.2 = ano)
    conclusao := fun _ => 100 - reducao
  }

def regrasReducao : List (Regra (ImpostoSubstituido × Int) Nat) :=
  regrasADCT128 ++
  regrasReducaoLC214 .icms "lc214-art501-lc87-art31A" "art. 501 (LC 87, art. 31-A)" tabelaLC87Art31A ++
  regrasReducaoLC214 .iss "lc214-art508-lc116-art8B" "art. 508 (LC 116, art. 8º-B)" tabelaLC116Art8B

theorem reducao_icms_iss_2029_2032_adct128_e_lc214_confluem :
    [(2029 : Int), 2030, 2031, 2032].map (fun a => (confluenciaDe (aplicar regrasReducao (.icms, a))).map Prod.fst) =
      [some 90, some 80, some 70, some 60] ∧
    [(2029 : Int), 2030, 2031, 2032].map (fun a => (confluenciaDe (aplicar regrasReducao (.iss, a))).map Prod.fst) =
      [some 90, some 80, some 70, some 60] ∧
    confluenciaDe (aplicar regrasReducao (.icms, 2029)) =
      some (90, ["ec132-adct128-I", "lc214-art501-lc87-art31A-I"]) ∧
    confluenciaDe (aplicar regrasReducao (.iss, 2032)) =
      some (60, ["ec132-adct128-IV", "lc214-art508-lc116-art8B-IV"]) := by
  sorry

theorem reducao_vazia_fora_2029_2032 (imp : ImpostoSubstituido) (a : Int)
    (h : a < 2029 ∨ 2032 < a) : aplicar regrasReducao (imp, a) = .vazio := by
  sorry

def dataEC132DOU : Int := diasNucleo 2023 12 21
def dataInicio2025 : Int := diasNucleo 2025 1 1
def dataLC214Pub : Int := diasNucleo 2025 1 16
def dataLC214Art544IncI : Int :=
  let (a, m, d) := primeiroDiaMesSubsequente 2025 1 4
  diasNucleo a m d
def dataInicio2026 : Int := diasNucleo 2026 1 1
def dataLC227DOU : Int := diasNucleo 2026 1 14
def dataInicio2027 : Int := diasNucleo 2027 1 1
def dataInicio2029 : Int := diasNucleo 2029 1 1
def dataInicio2033 : Int := diasNucleo 2033 1 1

def fatorRemanescenteIcmsIss (ano : Int) : Nat :=
  if ano ≤ 2028 then 100
  else if ano == 2029 then 90
  else if ano == 2030 then 80
  else if ano == 2031 then 70
  else if ano == 2032 then 60
  else 0

theorem transicao_icms_iss_2026_2033_monotona_e_extincao_2033 :
    (∀ a ∈ [(2029 : Int), 2030, 2031, 2032],
      (confluenciaDe (aplicar regrasReducao (.icms, a))).map Prod.fst =
        some (fatorRemanescenteIcmsIss a) ∧
      (confluenciaDe (aplicar regrasReducao (.iss, a))).map Prod.fst =
        some (fatorRemanescenteIcmsIss a)) ∧
    (∀ a₁ a₂ : Int, a₁ ≤ a₂ → fatorRemanescenteIcmsIss a₂ ≤ fatorRemanescenteIcmsIss a₁) ∧
    (∀ a : Int, 2028 ≤ a → a ≤ 2031 →
      fatorRemanescenteIcmsIss (a + 1) + 10 = fatorRemanescenteIcmsIss a) ∧
    (fatorRemanescenteIcmsIss 2032 = 60 ∧ ∀ a : Int, 2033 ≤ a → fatorRemanescenteIcmsIss a = 0) := by
  sorry

theorem marcos_cronologicos_reforma_estritos :
    dataEC132DOU < dataInicio2025 ∧
    dataInicio2025 < dataLC214Pub ∧
    dataLC214Pub < dataLC214Art544IncI ∧
    dataLC214Art544IncI = diasNucleo 2025 5 1 ∧
    dataLC214Art544IncI < dataInicio2026 ∧
    dataInicio2026 < dataLC227DOU ∧
    dataLC227DOU < dataInicio2027 ∧
    dataInicio2027 < dataInicio2029 ∧
    dataInicio2029 < dataInicio2033 := by
  sorry

theorem ec132_art23_vigencia_escalonada (d : Int) :
    (d < dataEC132DOU →
      emIntervaloHalfOpen dataEC132DOU none d = false ∧
      emIntervaloHalfOpen dataInicio2027 none d = false ∧
      emIntervaloHalfOpen dataInicio2033 none d = false) ∧
    (dataEC132DOU ≤ d → d < dataInicio2027 →
      emIntervaloHalfOpen dataEC132DOU none d = true ∧
      emIntervaloHalfOpen dataInicio2027 none d = false ∧
      emIntervaloHalfOpen dataInicio2033 none d = false) ∧
    (dataInicio2027 ≤ d → d < dataInicio2033 →
      emIntervaloHalfOpen dataEC132DOU none d = true ∧
      emIntervaloHalfOpen dataInicio2027 none d = true ∧
      emIntervaloHalfOpen dataInicio2033 none d = false) ∧
    (dataInicio2033 ≤ d →
      emIntervaloHalfOpen dataEC132DOU none d = true ∧
      emIntervaloHalfOpen dataInicio2027 none d = true ∧
      emIntervaloHalfOpen dataInicio2033 none d = true) := by
  sorry

theorem lc214_art544_vigencia_vs_efeitos (d : Int) :
    (dataLC214Pub ≤ d → d < dataInicio2026 →
      emIntervaloHalfOpen dataLC214Pub none d = true ∧
      produzEfeitosEm dataLC214Pub none (some dataInicio2026) d = false) ∧
    (dataInicio2026 ≤ d →
      produzEfeitosEm dataLC214Pub none (some dataInicio2026) d = true) ∧
    (d < dataLC214Pub →
      produzEfeitosEm dataLC214Pub none (some dataInicio2025) d = false) ∧
    (dataLC214Pub ≤ d →
      produzEfeitosEm dataLC214Pub none (some dataInicio2025) d = true) ∧
    (dataLC214Pub ≤ d → d < dataLC214Art544IncI →
      produzEfeitosEm dataLC214Pub none (some dataLC214Art544IncI) d = false) ∧
    (dataLC214Art544IncI ≤ d →
      produzEfeitosEm dataLC214Pub none (some dataLC214Art544IncI) d = true) := by
  sorry

theorem lc227_posterga_efeitos_lc214_art544_incIII (d : Int) :
    (dataInicio2026 ≤ d → d < dataLC227DOU →
      produzEfeitosEm dataLC214Pub (some dataLC227DOU) (some dataInicio2026) d = true ∧
      emIntervaloHalfOpen dataLC227DOU none d = false) ∧
    (dataLC227DOU ≤ d → d < dataInicio2027 →
      produzEfeitosEm dataLC214Pub (some dataLC227DOU) (some dataInicio2026) d = false ∧
      emIntervaloHalfOpen dataLC227DOU none d = true ∧
      produzEfeitosEm dataLC227DOU none (some dataInicio2027) d = false) ∧
    (dataInicio2027 ≤ d →
      produzEfeitosEm dataLC214Pub (some dataLC227DOU) (some dataInicio2026) d = false ∧
      produzEfeitosEm dataLC227DOU none (some dataInicio2027) d = true) := by
  sorry

theorem lc227_revogacao_art181_e_efeitos_art182 (d : Int) :
    (dataLC227DOU ≤ d →
      emIntervaloHalfOpen dataLC214Pub (some dataLC227DOU) d = false ∧
      produzEfeitosEm dataLC214Pub (some dataLC227DOU) (some dataInicio2026) d = false ∧
      produzEfeitosEm dataLC227DOU none (some dataLC227DOU) d = true) ∧
    (dataLC227DOU ≤ d → d < dataInicio2027 →
      emIntervaloHalfOpen dataLC227DOU none d = true ∧
      produzEfeitosEm dataLC227DOU none (some dataInicio2027) d = false) ∧
    (dataInicio2027 ≤ d →
      produzEfeitosEm dataLC227DOU none (some dataInicio2027) d = true) := by
  sorry

end Formal.ReformaTributaria
