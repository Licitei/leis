import Init.Omega
import Lean.Elab.Tactic.Decide
import Formal.Auditoria
import Formal.Nucleo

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
  decide +kernel

theorem transicao_cbs_combustivel_2027_2028_so_adct127 :
    ∀ a ∈ [(2027 : Int), 2028],
      unicoDe (aplicar regrasTransicao ⟨.cbs, a, true⟩) =
        some (.referenciaMenos 10, "ec132-adct127-pu-cbs") ∧
      confluenciaDe (aplicar regrasTransicao ⟨.ibsEstadual, a, true⟩) =
        some (.fixa 5, ["ec132-adct127-ibs-est", "lc214-art344-est"]) := by
  decide +kernel

theorem transicao_vazia_fora_2026_2028 (x : FatoTransicao) (h : x.ano < 2026 ∨ 2028 < x.ano) :
    aplicar regrasTransicao x = .vazio := by
  rw [aplicar_vazio_iff]
  intro r hr
  simp only [regrasTransicao, List.mem_cons, List.mem_nil_iff, or_false] at hr
  rcases hr with rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl <;>
    simp only [regraTransicao, Bool.and_eq_false_iff, decide_eq_false_iff_not] <;> omega

def fonteLC214Art344PUIII : Fonte :=
  ⟨"federal/br-federal-lei-complementar-2025-01-16-214.md", "art. 344, parágrafo único, III", 5425, 5425⟩

def avaliarAliquota (ref : Nat) : Aliquota → Nat
  | .fixa c => c
  | .referenciaMenos c => ref - c

def valorJuizo (ref : Nat) : Juizo Aliquota → Nat
  | .unico v _ _ => avaliarAliquota ref v
  | .confluencia v _ => avaliarAliquota ref v
  | .vazio => 0
  | .conflito _ => 0

def somaTransicao (ref : Nat) (ano : Int) (combustivel : Bool) : Nat :=
  valorJuizo ref (aplicar regrasTransicao ⟨.ibsEstadual, ano, combustivel⟩) +
  valorJuizo ref (aplicar regrasTransicao ⟨.ibsMunicipal, ano, combustivel⟩) +
  valorJuizo ref (aplicar regrasTransicao ⟨.cbs, ano, combustivel⟩)

def regrasLC214Transicao : List (Regra FatoTransicao Aliquota) :=
  regrasTransicao.filter (fun r => r.fonte.norma == "federal/br-federal-lei-complementar-2025-01-16-214.md")

/-- Soma das alíquotas no modelo literal da LC 214 para combustíveis em regime específico:
o art. 347 exclui tais combustíveis da redução de 0,1 ponto percentual da CBS (mantendo `ref`),
enquanto o art. 344, parágrafo único, III mantém a aplicação do IBS (0,05% + 0,05%).
Consequência da leitura dos dispositivos no modelo, sem prejuízo da dedução do art. 347, § 2º
e sem afirmação de inconstitucionalidade. -/
def somaCombustivelLC214 (ref : Nat) (ano : Int) : Nat :=
  let ibsEst := valorJuizo ref (aplicar regrasLC214Transicao ⟨.ibsEstadual, ano, true⟩)
  let ibsMun := valorJuizo ref (aplicar regrasLC214Transicao ⟨.ibsMunicipal, ano, true⟩)
  let cbs := match aplicar regrasLC214Transicao ⟨.cbs, ano, true⟩ with
    | .vazio => ref
    | j => valorJuizo ref j
  ibsEst + ibsMun + cbs

/-- Garante, para qualquer alíquota de referência `ref`, que em 2026 a soma IBS estadual (0,1%)
+ CBS (0,9%) no modelo é exatamente 1,0% (`100` centésimos de ponto percentual); não garante
regras de compensação com PIS/Cofins nem substitui a leitura humana do ADCT art. 125 e da LC 214. -/
theorem soma_ibs_cbs_2026_um_por_cento (ref : Nat) :
    somaTransicao ref 2026 false = 100 := by
  rfl

/-- Garante, para qualquer alíquota de referência `ref ≥ 10` e ano em `{2027, 2028}` fora do
regime específico de combustíveis, que IBS estadual (0,05%) + IBS municipal (0,05%) + CBS
(`ref - 0,10%`) = `ref`; não garante regimes diferenciados ou compensações nem substitui a
leitura humana do ADCT art. 127 e da LC 214 arts. 344 e 347. -/
theorem soma_ibs_cbs_2027_2028_neutra (ref : Nat) (href : ref ≥ 10)
    (ano : Int) (hano : ano = 2027 ∨ ano = 2028) :
    somaTransicao ref ano false = ref := by
  rcases hano with rfl | rfl <;>
    (change 5 + 5 + (ref - 10) = ref; omega)

/-- Garante, para qualquer alíquota de referência `ref` e ano em `{2027, 2028}`, que na leitura
literal da LC 214 (art. 347 exclui combustíveis da redução; art. 344, p.ú., III mantém o IBS)
a soma resulta em `ref + 10` centésimos; não garante inconstitucionalidade nem modela a dedução
do art. 347, § 2º (fidelidade ao texto depende de leitura humana). -/
theorem soma_combustivel_2027_2028_excede_referencia (ref : Nat)
    (ano : Int) (hano : ano = 2027 ∨ ano = 2028) :
    somaCombustivelLC214 ref ano = ref + 10 := by
  rcases hano with rfl | rfl <;>
    (change 5 + 5 + ref = ref + 10; omega)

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
  decide +kernel

theorem reducao_vazia_fora_2029_2032 (imp : ImpostoSubstituido) (a : Int)
    (h : a < 2029 ∨ 2032 < a) : aplicar regrasReducao (imp, a) = .vazio := by
  rw [aplicar_vazio_iff]
  intro r hr
  simp only [regrasReducao, regrasADCT128, regrasReducaoLC214, tabelaADCT128, tabelaLC87Art31A,
    tabelaLC116Art8B, List.map_cons, List.map_nil, List.cons_append, List.nil_append,
    List.mem_cons, List.mem_nil_iff, or_false] at hr
  rcases hr with rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl <;>
    simp only [Bool.and_eq_false_iff, decide_eq_false_iff_not] <;> omega

#auditar_axiomas

end Formal.ReformaTributaria
