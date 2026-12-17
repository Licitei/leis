import Init.Omega
import Lean.Elab.Tactic.Decide
import Formal.Auditoria
import Formal.Cond
import Formal.Nucleo

/-!
# Núcleo formal do IRPF (ano-calendário 2025 e ano-calendário 2026)

Unidade monetária: centavos (`Nat`, ou `Int` para saldo a pagar/restituir).
Alíquotas: milésimos (ex.: `75` = 7,5%, `150` = 15%, `225` = 22,5%, `275` = 27,5%).

Cada parâmetro normativo é ancorado em um arquivo de `federal/` (verificado
mecanicamente por `scripts/formal/verificar_ponte_lean.py`). O kernel do Lean 4
prova propriedades matemáticas sobre este modelo (nível `kernel-lean` em `NIVEIS.md`);
ele **não** prova que o modelo esgota a legislação tributária nem substitui
revisão humana e jurídica sobre o texto oficial.

## Arredondamento
A legislação do IRPF não fixa a regra de arredondamento de frações de centavo no
imposto final. O PGD IRPF 2026 oficial da Receita Federal (`IRPF2026-1.5`)
**trunca** o imposto para centavos (`PoliticaArredondamento.truncar`, divisão
natural). Este módulo modela explicitamente tanto `truncar` quanto `halfEven`
(ABNT NBR 5891) e prova que divergem em no máximo 1 centavo.
-/

namespace Formal.Irpf

open Formal.Cond
open Formal.Nucleo

/-! ## Âncoras normativas em `federal/` -/

def fonteLei7713Art3 : Fonte :=
  ⟨"federal/br-federal-lei-1988-12-22-7713.md", "art. 3º", 49, 49⟩

def fonteLei7713Art6 : Fonte :=
  ⟨"federal/br-federal-lei-1988-12-22-7713.md", "art. 6º", 67, 67⟩

def fonteLei7713Art8 : Fonte :=
  ⟨"federal/br-federal-lei-1988-12-22-7713.md", "art. 8º (carnê-leão)", 155, 155⟩

def fonteLei7713Art12A : Fonte :=
  ⟨"federal/br-federal-lei-1988-12-22-7713.md", "art. 12-A (RRA)", 187, 187⟩

def fonteLei9250Art3A : Fonte :=
  ⟨"federal/br-federal-lei-1995-12-26-9250.md", "art. 3º-A, caput e §§ 1º e 2º (Lei 15.270/2025)", 63, 74⟩

def fonteLei9250Art4Par2 : Fonte :=
  ⟨"federal/br-federal-lei-1995-12-26-9250.md", "art. 4º, § 2º (desconto simplificado mensal 25%)", 138, 138⟩

def fonteLei9250Art8Caput : Fonte :=
  ⟨"federal/br-federal-lei-1995-12-26-9250.md", "art. 8º, caput e I", 184, 186⟩

def fonteLei9250Art8IIa : Fonte :=
  ⟨"federal/br-federal-lei-1995-12-26-9250.md", "art. 8º, II, a (despesas médicas)", 190, 190⟩

def fonteLei9250Art8Par2IV : Fonte :=
  ⟨"federal/br-federal-lei-1995-12-26-9250.md", "art. 8º, § 2º, IV (exclusão de despesas ressarcidas)", 258, 258⟩

def fonteLei9250Art8IIb10 : Fonte :=
  ⟨"federal/br-federal-lei-1995-12-26-9250.md", "art. 8º, II, b, 10 (instrução R$ 3.561,50)", 192, 212⟩

def fonteLei9250Art8IIc9 : Fonte :=
  ⟨"federal/br-federal-lei-1995-12-26-9250.md", "art. 8º, II, c, 9 (dependente R$ 2.275,08)", 214, 232⟩

def fonteLei9250Art8IId : Fonte :=
  ⟨"federal/br-federal-lei-1995-12-26-9250.md", "art. 8º, II, d (previdência oficial)", 234, 234⟩

def fonteLei9250Art8IIe : Fonte :=
  ⟨"federal/br-federal-lei-1995-12-26-9250.md", "art. 8º, II, e (previdência privada)", 236, 236⟩

def fonteLei9250Art8IIf : Fonte :=
  ⟨"federal/br-federal-lei-1995-12-26-9250.md", "art. 8º, II, f (pensão alimentícia judicial/escritura)", 238, 238⟩

def fonteLei9250Art8IIg : Fonte :=
  ⟨"federal/br-federal-lei-1995-12-26-9250.md", "art. 8º, II, g (livro-caixa)", 240, 240⟩

def fonteLei9250Art10 : Fonte :=
  ⟨"federal/br-federal-lei-1995-12-26-9250.md", "art. 10, caput, IX e X (desconto simplificado 20%)", 268, 288⟩

def fonteLei9250Art11A : Fonte :=
  ⟨"federal/br-federal-lei-1995-12-26-9250.md", "art. 11-A, caput e §§ 1º e 2º (Lei 15.270/2025)", 294, 305⟩

def fonteLei9532Art11 : Fonte :=
  ⟨"federal/br-federal-lei-1997-12-10-9532.md", "art. 11 (previdência complementar limitada a 12%)", 159, 159⟩

def fonteLei11482Art1XI : Fonte :=
  ⟨"federal/br-federal-lei-2007-05-31-11482.md", "art. 1º, XI (tabela mensal fev/2024–abr/2025)", 312, 322⟩

def fonteLei11482Art1XII : Fonte :=
  ⟨"federal/br-federal-lei-2007-05-31-11482.md", "art. 1º, XII (tabela mensal a partir de mai/2025)", 336, 346⟩

def fonteLei11482Art1PU : Fonte :=
  ⟨"federal/br-federal-lei-2007-05-31-11482.md", "art. 1º, parágrafo único (tabela anual)", 348, 348⟩

/-! ## Constantes legais em centavos / milésimos -/

def deducaoPorDependenteCentavos : Nat := 227508
def limiteInstrucaoCentavos : Nat := 356150
def limiteSimplificado2025Centavos : Nat := 1675434
def limiteSimplificado2026Centavos : Nat := 1764000
def descontoSimplificadoMensal2026Centavos : Nat := 60720
def pgblMilesimos : Nat := 120
def simplificadoMilesimos : Nat := 200

/-! ## Política de arredondamento (truncamento vs. HALF_EVEN) -/

inductive PoliticaArredondamento where
  | truncar
  | halfEven
  deriving DecidableEq, Repr

/-- Divide `num` por `1000` sob a política escolhida (unidades: milésimos de centavo → centavos). -/
def dividirMil (pol : PoliticaArredondamento) (num : Nat) : Nat :=
  match pol with
  | .truncar => num / 1000
  | .halfEven =>
    let q := num / 1000
    let r := num % 1000
    if r > 500 || (r == 500 && q % 2 == 1) then q + 1 else q

/-- `truncar` nunca excede `halfEven`, e a diferença é de no máximo 1 centavo. -/
theorem dividirMil_truncar_le_halfEven_e_diff_le_1 (num : Nat) :
    dividirMil .truncar num ≤ dividirMil .halfEven num ∧
    dividirMil .halfEven num ≤ dividirMil .truncar num + 1 := by
  unfold dividirMil
  dsimp only
  split <;> omega

/-- Quando a divisão por 1000 é exata, `truncar` e `halfEven` coincidem. -/
theorem dividirMil_exato_coincide (num : Nat) (h : num % 1000 = 0) :
    dividirMil .truncar num = dividirMil .halfEven num := by
  unfold dividirMil
  simp [h]

/-- `dividirMil` é monótona no numerador para qualquer política. -/
theorem dividirMil_mono (pol : PoliticaArredondamento) (a b : Nat) (h : a ≤ b) :
    dividirMil pol a ≤ dividirMil pol b := by
  cases pol with
  | truncar =>
    dsimp [dividirMil]; omega
  | halfEven =>
    dsimp [dividirMil]
    by_cases hq : a / 1000 = b / 1000
    · have hr : a % 1000 ≤ b % 1000 := by omega
      have hcond : (decide (a % 1000 > 500) || (a % 1000 == 500 && a / 1000 % 2 == 1)) = true →
          (decide (b % 1000 > 500) || (b % 1000 == 500 && b / 1000 % 2 == 1)) = true := by
        rw [hq]
        simp only [Bool.or_eq_true, Bool.and_eq_true, decide_eq_true_eq, beq_iff_eq]
        omega
      split
      · rename_i h1
        have h2 := hcond h1
        simp only [h2, ↓reduceIte]
        omega
      · split <;> omega
    · have hlt : a / 1000 + 1 ≤ b / 1000 := by omega
      split <;> split <;> omega

/-! ## Regras de faixa via `Formal.Cond` / `Formal.Nucleo` (partição auditável) -/

structure ParametroFaixa where
  aliquotaMilesimos : Nat
  parcelaCentavos : Nat
  deriving DecidableEq, Repr

structure FatoBase where
  base : Nat
  deriving DecidableEq, Repr

def campoBase : Campo FatoBase := {
  id := "base_calculo"
  rotulo := "a base de cálculo em centavos"
  ler := fun x => .inteiro x.base
}

def condFaixa (minIncl : Option Nat) (maxIncl : Option Nat) : Cond FatoBase :=
  match minIncl, maxIncl with
  | none, some hi =>
    Cond.cmp .le (.campo campoBase) (.constante (.inteiro hi))
  | some lo, some hi =>
    Cond.e
      (Cond.cmp .ge (.campo campoBase) (.constante (.inteiro lo)))
      (Cond.cmp .le (.campo campoBase) (.constante (.inteiro hi)))
  | some lo, none =>
    Cond.cmp .ge (.campo campoBase) (.constante (.inteiro lo))
  | none, none =>
    Cond.verdadeiro

def regraFaixa (id : String) (fonte : Fonte) (lo hi : Option Nat)
    (aliq parc : Nat) (foraDoModelo : List ClausulaForaDoModelo := []) :
    RegraCond FatoBase ParametroFaixa := {
  id := id
  fonte := fonte
  forca := .estrita
  cond := condFaixa lo hi
  conclusao := ⟨aliq, parc⟩
  foraDoModelo := foraDoModelo
}

/-- Regras da tabela anual AC 2025 (4 meses tabela XI + 8 meses tabela XII; parcelas por continuidade). -/
def regrasFaixaAnual2025Cond : List (RegraCond FatoBase ParametroFaixa) := [
  regraFaixa "irpf2025-faixa-1" fonteLei11482Art1PU none (some 2846720) 0 0,
  regraFaixa "irpf2025-faixa-2" fonteLei11482Art1PU (some 2846721) (some 3391980) 75 213504,
  regraFaixa "irpf2025-faixa-3" fonteLei11482Art1PU (some 3391981) (some 4501260) 150 467903,
  regraFaixa "irpf2025-faixa-4" fonteLei11482Art1PU (some 4501261) (some 5597616) 225 805497,
  regraFaixa "irpf2025-faixa-5" fonteLei11482Art1PU (some 5597617) none 275 1085378
]

def regrasFaixaAnual2025 : List (Regra FatoBase ParametroFaixa) :=
  regrasFaixaAnual2025Cond.map RegraCond.paraRegra

/-- Regras da tabela anual AC 2026 (12 meses da tabela XII — Lei 11.482 art. 1º, XII e par. único). -/
def regrasFaixaAnual2026Cond : List (RegraCond FatoBase ParametroFaixa) := [
  regraFaixa "irpf2026-faixa-1" fonteLei11482Art1XII none (some 2914560) 0 0,
  regraFaixa "irpf2026-faixa-2" fonteLei11482Art1XII (some 2914561) (some 3391980) 75 218592,
  regraFaixa "irpf2026-faixa-3" fonteLei11482Art1XII (some 3391981) (some 4501260) 150 472991,
  regraFaixa "irpf2026-faixa-4" fonteLei11482Art1XII (some 4501261) (some 5597616) 225 810585,
  regraFaixa "irpf2026-faixa-5" fonteLei11482Art1XII (some 5597617) none 275 1090466
]

def regrasFaixaAnual2026 : List (Regra FatoBase ParametroFaixa) :=
  regrasFaixaAnual2026Cond.map RegraCond.paraRegra

private theorem disparar_irpf2025_unico (b : Nat) :
    ∃ p id f, aplicar regrasFaixaAnual2025 ⟨b⟩ = .unico p id f := by
  by_cases h1 : b ≤ 2846720
  · refine ⟨⟨0, 0⟩, "irpf2025-faixa-1", fonteLei11482Art1PU, ?_⟩
    simp [regrasFaixaAnual2025, regrasFaixaAnual2025Cond, regraFaixa, RegraCond.paraRegra,
      aplicar, dispararRegras, classificarDisparos, condFaixa, denota, denotaExpr, cmpValor, campoBase]
    have h2 : ¬ (2846721 : Int) ≤ b := by omega
    have h3 : ¬ (3391981 : Int) ≤ b := by omega
    have h4 : ¬ (4501261 : Int) ≤ b := by omega
    have h5 : ¬ (5597617 : Int) ≤ b := by omega
    have h1i : (b : Int) ≤ 2846720 := by omega
    simp [h1i, h2, h3, h4, h5]
  · by_cases h2 : b ≤ 3391980
    · refine ⟨⟨75, 213504⟩, "irpf2025-faixa-2", fonteLei11482Art1PU, ?_⟩
      simp [regrasFaixaAnual2025, regrasFaixaAnual2025Cond, regraFaixa, RegraCond.paraRegra,
        aplicar, dispararRegras, classificarDisparos, condFaixa, denota, denotaExpr, cmpValor, campoBase]
      have h1i : ¬ (b : Int) ≤ 2846720 := by omega
      have h2a : (2846721 : Int) ≤ b := by omega
      have h2b : (b : Int) ≤ 3391980 := by omega
      have h3 : ¬ (3391981 : Int) ≤ b := by omega
      have h4 : ¬ (4501261 : Int) ≤ b := by omega
      have h5 : ¬ (5597617 : Int) ≤ b := by omega
      simp [h1i, h2a, h2b, h3, h4, h5]
    · by_cases h3 : b ≤ 4501260
      · refine ⟨⟨150, 467903⟩, "irpf2025-faixa-3", fonteLei11482Art1PU, ?_⟩
        simp [regrasFaixaAnual2025, regrasFaixaAnual2025Cond, regraFaixa, RegraCond.paraRegra,
          aplicar, dispararRegras, classificarDisparos, condFaixa, denota, denotaExpr, cmpValor, campoBase]
        have h1i : ¬ (b : Int) ≤ 2846720 := by omega
        have h2b : ¬ (b : Int) ≤ 3391980 := by omega
        have h3a : (3391981 : Int) ≤ b := by omega
        have h3b : (b : Int) ≤ 4501260 := by omega
        have h4 : ¬ (4501261 : Int) ≤ b := by omega
        have h5 : ¬ (5597617 : Int) ≤ b := by omega
        simp [h1i, h2b, h3a, h3b, h4, h5]
      · by_cases h4 : b ≤ 5597616
        · refine ⟨⟨225, 805497⟩, "irpf2025-faixa-4", fonteLei11482Art1PU, ?_⟩
          simp [regrasFaixaAnual2025, regrasFaixaAnual2025Cond, regraFaixa, RegraCond.paraRegra,
            aplicar, dispararRegras, classificarDisparos, condFaixa, denota, denotaExpr, cmpValor, campoBase]
          have h1i : ¬ (b : Int) ≤ 2846720 := by omega
          have h2b : ¬ (b : Int) ≤ 3391980 := by omega
          have h3b : ¬ (b : Int) ≤ 4501260 := by omega
          have h4a : (4501261 : Int) ≤ b := by omega
          have h4b : (b : Int) ≤ 5597616 := by omega
          have h5 : ¬ (5597617 : Int) ≤ b := by omega
          simp [h1i, h2b, h3b, h4a, h4b, h5]
        · refine ⟨⟨275, 1085378⟩, "irpf2025-faixa-5", fonteLei11482Art1PU, ?_⟩
          simp [regrasFaixaAnual2025, regrasFaixaAnual2025Cond, regraFaixa, RegraCond.paraRegra,
            aplicar, dispararRegras, classificarDisparos, condFaixa, denota, denotaExpr, cmpValor, campoBase]
          have h1i : ¬ (b : Int) ≤ 2846720 := by omega
          have h2b : ¬ (b : Int) ≤ 3391980 := by omega
          have h3b : ¬ (b : Int) ≤ 4501260 := by omega
          have h4b : ¬ (b : Int) ≤ 5597616 := by omega
          have h5a : (5597617 : Int) ≤ b := by omega
          simp [h1i, h2b, h3b, h4b, h5a]

/-- Toda base de cálculo em `Nat` cai em exatamente uma faixa da tabela anual AC 2025
(sem lacuna nem sobreposição). -/
theorem regrasFaixaAnual2025_particao_exata (b : Nat) :
    ∃ p id f, aplicar regrasFaixaAnual2025 ⟨b⟩ = .unico p id f :=
  disparar_irpf2025_unico b

/-- Toda base de cálculo em `Nat` cai em exatamente uma faixa da tabela anual AC 2026
(sem lacuna nem sobreposição). -/
theorem regrasFaixaAnual2026_particao_exata (b : Nat) :
    ∃ p id f, aplicar regrasFaixaAnual2026 ⟨b⟩ = .unico p id f := by
  by_cases h1 : b ≤ 2914560
  · refine ⟨⟨0, 0⟩, "irpf2026-faixa-1", fonteLei11482Art1XII, ?_⟩
    simp [regrasFaixaAnual2026, regrasFaixaAnual2026Cond, regraFaixa, RegraCond.paraRegra,
      aplicar, dispararRegras, classificarDisparos, condFaixa, denota, denotaExpr, cmpValor, campoBase]
    have h2 : ¬ (2914561 : Int) ≤ b := by omega
    have h3 : ¬ (3391981 : Int) ≤ b := by omega
    have h4 : ¬ (4501261 : Int) ≤ b := by omega
    have h5 : ¬ (5597617 : Int) ≤ b := by omega
    have h1i : (b : Int) ≤ 2914560 := by omega
    simp [h1i, h2, h3, h4, h5]
  · by_cases h2 : b ≤ 3391980
    · refine ⟨⟨75, 218592⟩, "irpf2026-faixa-2", fonteLei11482Art1XII, ?_⟩
      simp [regrasFaixaAnual2026, regrasFaixaAnual2026Cond, regraFaixa, RegraCond.paraRegra,
        aplicar, dispararRegras, classificarDisparos, condFaixa, denota, denotaExpr, cmpValor, campoBase]
      have h1i : ¬ (b : Int) ≤ 2914560 := by omega
      have h2a : (2914561 : Int) ≤ b := by omega
      have h2b : (b : Int) ≤ 3391980 := by omega
      have h3 : ¬ (3391981 : Int) ≤ b := by omega
      have h4 : ¬ (4501261 : Int) ≤ b := by omega
      have h5 : ¬ (5597617 : Int) ≤ b := by omega
      simp [h1i, h2a, h2b, h3, h4, h5]
    · by_cases h3 : b ≤ 4501260
      · refine ⟨⟨150, 472991⟩, "irpf2026-faixa-3", fonteLei11482Art1XII, ?_⟩
        simp [regrasFaixaAnual2026, regrasFaixaAnual2026Cond, regraFaixa, RegraCond.paraRegra,
          aplicar, dispararRegras, classificarDisparos, condFaixa, denota, denotaExpr, cmpValor, campoBase]
        have h1i : ¬ (b : Int) ≤ 2914560 := by omega
        have h2b : ¬ (b : Int) ≤ 3391980 := by omega
        have h3a : (3391981 : Int) ≤ b := by omega
        have h3b : (b : Int) ≤ 4501260 := by omega
        have h4 : ¬ (4501261 : Int) ≤ b := by omega
        have h5 : ¬ (5597617 : Int) ≤ b := by omega
        simp [h1i, h2b, h3a, h3b, h4, h5]
      · by_cases h4 : b ≤ 5597616
        · refine ⟨⟨225, 810585⟩, "irpf2026-faixa-4", fonteLei11482Art1XII, ?_⟩
          simp [regrasFaixaAnual2026, regrasFaixaAnual2026Cond, regraFaixa, RegraCond.paraRegra,
            aplicar, dispararRegras, classificarDisparos, condFaixa, denota, denotaExpr, cmpValor, campoBase]
          have h1i : ¬ (b : Int) ≤ 2914560 := by omega
          have h2b : ¬ (b : Int) ≤ 3391980 := by omega
          have h3b : ¬ (b : Int) ≤ 4501260 := by omega
          have h4a : (4501261 : Int) ≤ b := by omega
          have h4b : (b : Int) ≤ 5597616 := by omega
          have h5 : ¬ (5597617 : Int) ≤ b := by omega
          simp [h1i, h2b, h3b, h4a, h4b, h5]
        · refine ⟨⟨275, 1090466⟩, "irpf2026-faixa-5", fonteLei11482Art1XII, ?_⟩
          simp [regrasFaixaAnual2026, regrasFaixaAnual2026Cond, regraFaixa, RegraCond.paraRegra,
            aplicar, dispararRegras, classificarDisparos, condFaixa, denota, denotaExpr, cmpValor, campoBase]
          have h1i : ¬ (b : Int) ≤ 2914560 := by omega
          have h2b : ¬ (b : Int) ≤ 3391980 := by omega
          have h3b : ¬ (b : Int) ≤ 4501260 := by omega
          have h4b : ¬ (b : Int) ≤ 5597616 := by omega
          have h5a : (5597617 : Int) ≤ b := by omega
          simp [h1i, h2b, h3b, h4b, h5a]

/-! ## Tabela progressiva anual, ano-calendário 2025 (exercício 2026) -/

/-- Imposto pela tabela anual AC 2025 parametrizado pela política de arredondamento. -/
def impostoAnual2025Pol (pol : PoliticaArredondamento) (b : Nat) : Nat :=
  if b ≤ 2846720 then 0
  else if b ≤ 3391980 then dividirMil pol (b * 75 - 213504 * 1000)
  else if b ≤ 4501260 then dividirMil pol (b * 150 - 467903 * 1000)
  else if b ≤ 5597616 then dividirMil pol (b * 225 - 805497 * 1000)
  else dividirMil pol (b * 275 - 1085378 * 1000)

/-- Aplica os parâmetros de faixa retornados por `aplicar` sobre a base `b` (truncado). -/
def impostoDeParametro (b : Nat) (p : ParametroFaixa) : Nat :=
  (b * p.aliquotaMilesimos - p.parcelaCentavos * 1000) / 1000

/-- Imposto pela tabela anual AC 2025 sobre a base `b` (centavos), truncado (regra do PGD IRPF 2026). -/
def impostoAnual2025 (b : Nat) : Nat :=
  if b ≤ 2846720 then 0
  else if b ≤ 3391980 then (b * 75 - 213504 * 1000) / 1000
  else if b ≤ 4501260 then (b * 150 - 467903 * 1000) / 1000
  else if b ≤ 5597616 then (b * 225 - 805497 * 1000) / 1000
  else (b * 275 - 1085378 * 1000) / 1000

/-- Equivalência exata entre as regras declarativas `regrasFaixaAnual2025` e `impostoAnual2025`. -/
theorem regrasFaixaAnual2025_equiv_impostoAnual2025 (b : Nat) :
    match aplicar regrasFaixaAnual2025 ⟨b⟩ with
    | .unico p _ _ => impostoDeParametro b p = impostoAnual2025 b
    | _ => False := by
  by_cases h1 : b ≤ 2846720
  · simp [regrasFaixaAnual2025, regrasFaixaAnual2025Cond, regraFaixa, RegraCond.paraRegra,
      aplicar, dispararRegras, classificarDisparos, condFaixa, denota, denotaExpr, cmpValor,
      campoBase, impostoDeParametro, impostoAnual2025, h1]
    have h2 : ¬ (2846721 : Int) ≤ b := by omega
    have h3 : ¬ (3391981 : Int) ≤ b := by omega
    have h4 : ¬ (4501261 : Int) ≤ b := by omega
    have h5 : ¬ (5597617 : Int) ≤ b := by omega
    have h1i : (b : Int) ≤ 2846720 := by omega
    simp [h1i, h2, h3, h4, h5]
  · by_cases h2 : b ≤ 3391980
    · simp [regrasFaixaAnual2025, regrasFaixaAnual2025Cond, regraFaixa, RegraCond.paraRegra,
        aplicar, dispararRegras, classificarDisparos, condFaixa, denota, denotaExpr, cmpValor,
        campoBase, impostoDeParametro, impostoAnual2025, h1, h2]
      have h1i : ¬ (b : Int) ≤ 2846720 := by omega
      have h2a : (2846721 : Int) ≤ b := by omega
      have h2b : (b : Int) ≤ 3391980 := by omega
      have h3 : ¬ (3391981 : Int) ≤ b := by omega
      have h4 : ¬ (4501261 : Int) ≤ b := by omega
      have h5 : ¬ (5597617 : Int) ≤ b := by omega
      simp [h1i, h2a, h2b, h3, h4, h5]
    · by_cases h3 : b ≤ 4501260
      · simp [regrasFaixaAnual2025, regrasFaixaAnual2025Cond, regraFaixa, RegraCond.paraRegra,
          aplicar, dispararRegras, classificarDisparos, condFaixa, denota, denotaExpr, cmpValor,
          campoBase, impostoDeParametro, impostoAnual2025, h1, h2, h3]
        have h1i : ¬ (b : Int) ≤ 2846720 := by omega
        have h2b : ¬ (b : Int) ≤ 3391980 := by omega
        have h3a : (3391981 : Int) ≤ b := by omega
        have h3b : (b : Int) ≤ 4501260 := by omega
        have h4 : ¬ (4501261 : Int) ≤ b := by omega
        have h5 : ¬ (5597617 : Int) ≤ b := by omega
        simp [h1i, h2b, h3a, h3b, h4, h5]
      · by_cases h4 : b ≤ 5597616
        · simp [regrasFaixaAnual2025, regrasFaixaAnual2025Cond, regraFaixa, RegraCond.paraRegra,
            aplicar, dispararRegras, classificarDisparos, condFaixa, denota, denotaExpr, cmpValor,
            campoBase, impostoDeParametro, impostoAnual2025, h1, h2, h3, h4]
          have h1i : ¬ (b : Int) ≤ 2846720 := by omega
          have h2b : ¬ (b : Int) ≤ 3391980 := by omega
          have h3b : ¬ (b : Int) ≤ 4501260 := by omega
          have h4a : (4501261 : Int) ≤ b := by omega
          have h4b : (b : Int) ≤ 5597616 := by omega
          have h5 : ¬ (5597617 : Int) ≤ b := by omega
          simp [h1i, h2b, h3b, h4a, h4b, h5]
        · simp [regrasFaixaAnual2025, regrasFaixaAnual2025Cond, regraFaixa, RegraCond.paraRegra,
            aplicar, dispararRegras, classificarDisparos, condFaixa, denota, denotaExpr, cmpValor,
            campoBase, impostoDeParametro, impostoAnual2025, h1, h2, h3, h4]
          have h1i : ¬ (b : Int) ≤ 2846720 := by omega
          have h2b : ¬ (b : Int) ≤ 3391980 := by omega
          have h3b : ¬ (b : Int) ≤ 4501260 := by omega
          have h4b : ¬ (b : Int) ≤ 5597616 := by omega
          have h5a : (5597617 : Int) ≤ b := by omega
          simp [h1i, h2b, h3b, h4b, h5a]

theorem impostoAnual2025Pol_truncar_eq (b : Nat) :
    impostoAnual2025Pol .truncar b = impostoAnual2025 b := by
  unfold impostoAnual2025Pol impostoAnual2025 dividirMil
  rfl

/-- Divergência entre truncamento (PGD) e HALF_EVEN (ABNT NBR 5891) é sempre ≤ 1 centavo. -/
theorem impostoAnual2025_truncar_vs_halfEven (b : Nat) :
    impostoAnual2025 b ≤ impostoAnual2025Pol .halfEven b ∧
    impostoAnual2025Pol .halfEven b ≤ impostoAnual2025 b + 1 := by
  rw [← impostoAnual2025Pol_truncar_eq]
  unfold impostoAnual2025Pol
  split
  · omega
  · split
    · exact dividirMil_truncar_le_halfEven_e_diff_le_1 _
    · split
      · exact dividirMil_truncar_le_halfEven_e_diff_le_1 _
      · split
        · exact dividirMil_truncar_le_halfEven_e_diff_le_1 _
        · exact dividirMil_truncar_le_halfEven_e_diff_le_1 _

/-- Isenção: base até R$ 28.467,20 não paga imposto. -/
theorem isento_ate_limite (b : Nat) (h : b ≤ 2846720) : impostoAnual2025 b = 0 := by
  simp [impostoAnual2025, h]

/-- Imposto AC 2025 é monótono na base (inclusive nas viradas de faixa, com parcelas arredondadas). -/
theorem impostoAnual2025_mono (a b : Nat) (h : a ≤ b) : impostoAnual2025 a ≤ impostoAnual2025 b := by
  unfold impostoAnual2025
  split <;> split <;> (try split) <;> (try split) <;> (try split) <;> (try split) <;> (try split) <;> (try split) <;> omega

/-- Ganhar `d` centavos a mais nunca aumenta o imposto em mais que `d` centavos (marginal < 100%). -/
theorem impostoAnual2025_lipschitz (b d : Nat) : impostoAnual2025 (b + d) ≤ impostoAnual2025 b + d := by
  unfold impostoAnual2025
  split <;> split <;> (try split) <;> (try split) <;> (try split) <;> (try split) <;> (try split) <;> (try split) <;> omega

/-- Alíquota marginal nunca passa de 27,5% (mais até 2 centavos: truncamento + parcelas arredondadas). -/
theorem impostoAnual2025_marginal (b d : Nat) :
    impostoAnual2025 (b + d) ≤ impostoAnual2025 b + d * 275 / 1000 + 2 := by
  unfold impostoAnual2025
  split <;> split <;> (try split) <;> (try split) <;> (try split) <;> (try split) <;> (try split) <;> (try split) <;> omega

/-! ## Tabela anual publicada vs. soma literal das mensais (Lei 11.482/2007, art. 1º, par. único) -/

/-- Limites das faixas AC 2025: 4 meses da tabela XI (jan–abr) + 8 meses da tabela XII (mai–dez). -/
theorem limites_sao_soma_das_mensais :
    4 * 225920 + 8 * 242880 = 2846720 ∧ 12 * 282665 = 3391980 ∧
    12 * 375105 = 4501260 ∧ 12 * 466468 = 5597616 := by decide

/-- As parcelas a deduzir publicadas NÃO são a soma literal das parcelas mensais
    (4×381,44 + 8×394,16 = 4.679,04 vs. 4.679,03; idem 8.055,00 vs. 8.054,97 e 10.853,84 vs. 10.853,78). -/
theorem parcelas_nao_sao_soma_literal :
    4 * 38144 + 8 * 39416 ≠ 467903 ∧ 4 * 66277 + 8 * 67549 ≠ 805497 ∧
    4 * 89600 + 8 * 90873 ≠ 1085378 := by decide

/-- As parcelas publicadas saem da continuidade da tabela nas viradas de faixa, arredondadas ao centavo
    (erro de no máximo meio centavo, em milésimos de centavo). -/
theorem parcelas_por_continuidade :
    213504 * 1000 = 2846720 * 75 ∧
    467903 * 1000 - (213504 * 1000 + 3391980 * 75) ≤ 500 ∧
    805497 * 1000 - (467903 * 1000 + 4501260 * 75) ≤ 500 ∧
    (805497 * 1000 + 5597616 * 50) - 1085378 * 1000 ≤ 500 := by decide

/-! ## Deduções legais e desconto simplificado (Lei 9.250 art. 8º, 10 e Lei 9.532 art. 11) -/

def descontoSimplificado2025 (r : Nat) : Nat :=
  min (r * simplificadoMilesimos / 1000) limiteSimplificado2025Centavos

theorem desconto_respeita_teto (r : Nat) : descontoSimplificado2025 r ≤ 1675434 := by
  unfold descontoSimplificado2025 limiteSimplificado2025Centavos; omega

theorem desconto_ate_20pct (r : Nat) : descontoSimplificado2025 r * 5 ≤ r := by
  unfold descontoSimplificado2025 simplificadoMilesimos limiteSimplificado2025Centavos; omega

/-- Dependentes: R$ 2.275,08 por dependente (Lei 9.250/1995 art. 8º, II, c, 9). -/
def deducaoDependentes (n : Nat) : Nat := n * deducaoPorDependenteCentavos

theorem deducaoDependentes_mono (n₁ n₂ : Nat) (h : n₁ ≤ n₂) :
    deducaoDependentes n₁ ≤ deducaoDependentes n₂ := by
  unfold deducaoDependentes deducaoPorDependenteCentavos
  exact Nat.mul_le_mul_right _ h

/-- Instrução: cada pessoa (titular, dependente, alimentando) limitada a R$ 3.561,50 (art. 8º, II, b, 10). -/
def deducaoInstrucao (gastosPorPessoa : List Nat) : Nat :=
  (gastosPorPessoa.map (fun g => min g limiteInstrucaoCentavos)).foldl (· + ·) 0

theorem foldl_add_le (l : List Nat) (k acc : Nat) (h : ∀ x ∈ l, x ≤ k) :
    l.foldl (· + ·) acc ≤ acc + k * l.length := by
  induction l generalizing acc with
  | nil => simp
  | cons x xs ih =>
    simp only [List.foldl_cons, List.length_cons]
    have hx := h x (by simp)
    have := ih (acc + x) (fun y hy => h y (by simp [hy]))
    rw [Nat.mul_succ]; omega

theorem instrucao_respeita_teto (l : List Nat) :
    deducaoInstrucao l ≤ 356150 * l.length := by
  unfold deducaoInstrucao limiteInstrucaoCentavos
  have := foldl_add_le (l.map (fun g => min g 356150)) 356150 0
    (by intro x hx; simp at hx; obtain ⟨a, _, rfl⟩ := hx; omega)
  simpa using this

/-- Despesa médica líquida: exclui parcela ressarcida/não dedutível (art. 8º, II, a e § 2º, IV). -/
def deducaoMedicaLiquida (valorPago parcelaNaoDedutivel : Nat) : Nat :=
  valorPago - parcelaNaoDedutivel

theorem deducaoMedicaLiquida_le_pago (valorPago naoDedutivel : Nat) :
    deducaoMedicaLiquida valorPago naoDedutivel ≤ valorPago := by
  unfold deducaoMedicaLiquida; omega

/-- Previdência complementar (PGBL/FAPI): limitada a 12% dos rendimentos tributáveis (Lei 9.532/1997 art. 11). -/
def deducaoPGBL (contrib rend : Nat) : Nat := min contrib (rend * pgblMilesimos / 1000)

/-- Previdência complementar com a condição de elegibilidade do art. 11, caput e § 5º, da Lei 9.532/1997:
    exige recolhimento para RGPS/RPPS (`prevOficial > 0`), dispensado para aposentados/pensionistas. -/
def deducaoPGBLCondicionada (contrib rend prevOficial : Nat) (aposentadoOuPensionista : Bool) : Nat :=
  if prevOficial > 0 || aposentadoOuPensionista then deducaoPGBL contrib rend else 0

theorem pgbl_respeita_12pct (c r : Nat) : deducaoPGBL c r * 1000 ≤ r * 120 := by
  unfold deducaoPGBL pgblMilesimos; omega

theorem pgbl_nao_excede_contribuicao (c r : Nat) : deducaoPGBL c r ≤ c := by
  unfold deducaoPGBL; omega

theorem pgbl_condicionada_zero_sem_previdencia_e_nao_aposentado (c r : Nat) :
    deducaoPGBLCondicionada c r 0 false = 0 := by
  rfl

theorem pgbl_condicionada_respeita_12pct (c r po : Nat) (ap : Bool) :
    deducaoPGBLCondicionada c r po ap * 1000 ≤ r * 120 := by
  unfold deducaoPGBLCondicionada
  split
  · exact pgbl_respeita_12pct c r
  · omega

/-! ## Declaração de Ajuste Anual AC 2025 (completa, simplificada, carnê-leão e saldo)

**Escopo e hipóteses pré-validadas da entrada (`DeclaracaoAnual2025`):**
- Os valores informados pressupõem elegibilidade legal pré-validada:
  - PGBL (`pgblContribuicao`) pressupõe recolhimento a RGPS/RPPS ou dispensa do art. 11, § 5º, da
    Lei 9.532/1997 (para modelagem explícita dessa condição, ver `deducaoPGBLCondicionada`); o PGD
    IRPF 2026 calcula a ficha de ajuste aplicando diretamente o teto de 12% sobre a ficha de Pagamentos.
  - `livroCaixa` pressupõe respeito ao limite mensal das receitas do trabalho não assalariado
    (art. 8º, II, `g`, da Lei 9.250/1995 c/c art. 6º da Lei 8.134/1990).
  - Fora do escopo deste registro: parcela isenta 65+ (art. 4º, VI / art. 8º, § 1º), incentivos do
    art. 12 da Lei 9.250/1995 e atividade rural (art. 9º).
-/

structure DeclaracaoAnual2025 where
  rendimentosTributaveis : Nat
  previdenciaOficial : Nat
  pgblContribuicao : Nat
  numDependentes : Nat
  gastosInstrucaoPorPessoa : List Nat
  despesasMedicasLiquidas : Nat
  pensaoJudicial : Nat
  pensaoEscritura : Nat
  livroCaixa : Nat
  impostoPago : Nat
  deriving Repr

inductive OpcaoDeclaracao where
  | simplificada
  | completa
  deriving DecidableEq, Repr

structure ResultadoAjuste2025 where
  rendimentosTributaveis : Nat
  previdenciaOficial : Nat
  previdenciaComplementar : Nat
  deducaoDependentes : Nat
  despesasInstrucao : Nat
  despesasMedicas : Nat
  pensaoJudicial : Nat
  pensaoEscritura : Nat
  livroCaixa : Nat
  totalDeducoes : Nat
  baseCompleta : Nat
  impostoCompleta : Nat
  descontoSimplificado : Nat
  baseSimplificada : Nat
  impostoSimplificada : Nat
  impostoDevido : Nat
  impostoPago : Nat
  melhorOpcao : OpcaoDeclaracao
  saldoPagar : Nat
  saldoRestituir : Nat
  deriving Repr

def impostoCompleta (rend ded : Nat) : Nat := impostoAnual2025 (rend - ded)
def impostoSimplificada (rend : Nat) : Nat := impostoAnual2025 (rend - descontoSimplificado2025 rend)
def impostoEscolhido (rend ded : Nat) : Nat := min (impostoCompleta rend ded) (impostoSimplificada rend)

def calcularAjuste2025 (d : DeclaracaoAnual2025) : ResultadoAjuste2025 :=
  let pgbl := deducaoPGBL d.pgblContribuicao d.rendimentosTributaveis
  let dep := deducaoDependentes d.numDependentes
  let instr := deducaoInstrucao d.gastosInstrucaoPorPessoa
  let totDed := d.previdenciaOficial + pgbl + dep + instr +
    d.despesasMedicasLiquidas + d.pensaoJudicial + d.pensaoEscritura + d.livroCaixa
  let baseC := d.rendimentosTributaveis - totDed
  let impC := impostoAnual2025 baseC
  let descS := descontoSimplificado2025 d.rendimentosTributaveis
  let baseS := d.rendimentosTributaveis - descS
  let impS := impostoAnual2025 baseS
  let melhor := if impS ≤ impC then OpcaoDeclaracao.simplificada else OpcaoDeclaracao.completa
  let devido := min impC impS
  let pagar := devido - d.impostoPago
  let restituir := d.impostoPago - devido
  {
    rendimentosTributaveis := d.rendimentosTributaveis
    previdenciaOficial := d.previdenciaOficial
    previdenciaComplementar := pgbl
    deducaoDependentes := dep
    despesasInstrucao := instr
    despesasMedicas := d.despesasMedicasLiquidas
    pensaoJudicial := d.pensaoJudicial
    pensaoEscritura := d.pensaoEscritura
    livroCaixa := d.livroCaixa
    totalDeducoes := totDed
    baseCompleta := baseC
    impostoCompleta := impC
    descontoSimplificado := descS
    baseSimplificada := baseS
    impostoSimplificada := impS
    impostoDevido := devido
    impostoPago := d.impostoPago
    melhorOpcao := melhor
    saldoPagar := pagar
    saldoRestituir := restituir
  }

/-- Conservação de saldo: `saldoPagar - saldoRestituir = impostoDevido - impostoPago`,
    e nunca há imposto a pagar e a restituir positivos simultaneamente. -/
theorem saldo_conservacao (d : DeclaracaoAnual2025) :
    let r := calcularAjuste2025 d
    (r.saldoPagar : Int) - (r.saldoRestituir : Int) = (r.impostoDevido : Int) - (r.impostoPago : Int) ∧
    (r.saldoPagar = 0 ∨ r.saldoRestituir = 0) := by
  dsimp [calcularAjuste2025]
  omega

theorem escolhido_nao_pior (rend ded : Nat) :
    impostoEscolhido rend ded ≤ impostoCompleta rend ded ∧
    impostoEscolhido rend ded ≤ impostoSimplificada rend := by
  unfold impostoEscolhido; omega

/-- Se as deduções legais não passam do desconto simplificado, a simplificada nunca é pior. -/
theorem simplificada_ganha_se_deducoes_pequenas (rend ded : Nat)
    (h : ded ≤ descontoSimplificado2025 rend) :
    impostoSimplificada rend ≤ impostoCompleta rend ded := by
  unfold impostoSimplificada impostoCompleta
  exact impostoAnual2025_mono _ _ (by omega)

/-- Mais dedução nunca aumenta o imposto da completa (AC 2025). -/
theorem completa_antitona_em_deducoes (rend d1 d2 : Nat) (h : d1 ≤ d2) :
    impostoCompleta rend d2 ≤ impostoCompleta rend d1 := by
  unfold impostoCompleta; exact impostoAnual2025_mono _ _ (by omega)

/-- Mais dedução nunca aumenta o imposto escolhido (AC 2025). -/
theorem escolhido_antitono_em_deducoes (rend d1 d2 : Nat) (h : d1 ≤ d2) :
    impostoEscolhido rend d2 ≤ impostoEscolhido rend d1 := by
  unfold impostoEscolhido
  have hc := completa_antitona_em_deducoes rend d1 d2 h
  omega

/-! ## RRA — Rendimentos Recebidos Acumuladamente (Lei 7.713/1988, art. 12-A) -/

/-- Imposto exclusivo na fonte sobre RRA (tabela mensal vigente multiplicada por `nm` meses, truncado).
    Para `nm = 0`, usa-se 1 mês (proteção de domínio). -/
def impostoRRA2025MaiDez (base nm : Nat) : Nat :=
  let m := if nm == 0 then 1 else nm
  if base ≤ 242880 * m then 0
  else if base ≤ 282665 * m then (base * 75 - 18216 * m * 1000) / 1000
  else if base ≤ 375105 * m then (base * 150 - 39416 * m * 1000) / 1000
  else if base ≤ 466468 * m then (base * 225 - 67549 * m * 1000) / 1000
  else (base * 275 - 90873 * m * 1000) / 1000

/-- RRA com base até `nm * R$ 2.428,80` é isento. -/
theorem rra_isento_ate_limite (base nm : Nat) (hnm : nm ≥ 1) (h : base ≤ 242880 * nm) :
    impostoRRA2025MaiDez base nm = 0 := by
  unfold impostoRRA2025MaiDez
  have hne : (nm == 0) = false := by
    cases nm with
    | zero => omega
    | succ _ => rfl
  simp [hne, h]

/-- Imposto RRA: na transição entre faixas, o erro de arredondamento da parcela mensal
    (≤ 0,6 centavo/mês na Lei 11.482 art. 1º XII) escala linearmente com `nm`, limitando
    qualquer queda na virada a no máximo `max 1 nm` centavos. -/
theorem rra_quase_mono_base (a b nm : Nat) (h : a ≤ b) :
    impostoRRA2025MaiDez a nm ≤ impostoRRA2025MaiDez b nm + (if nm == 0 then 1 else nm) := by
  unfold impostoRRA2025MaiDez
  dsimp only
  generalize hm : (if nm == 0 then 1 else nm) = m
  have hmpos : 1 ≤ m := by
    subst hm
    cases nm with
    | zero => simp
    | succ _ => simp
  split <;> split <;> (try split) <;> (try split) <;> (try split) <;> (try split) <;> (try split) <;> (try split) <;> omega

/-! ## Lei 15.270/2025 — Redução mensal 2026 (art. 3º-A) e anual exercício 2027 (art. 11-A) -/

/-- Tabela progressiva mensal a partir de maio/2025 e durante 2026 (Lei 11.482 art. 1º, XII). -/
def impostoMensal2026 (b : Nat) : Nat :=
  if b ≤ 242880 then 0
  else if b ≤ 282665 then (b * 75 - 18216 * 1000) / 1000
  else if b ≤ 375105 then (b * 150 - 39416 * 1000) / 1000
  else if b ≤ 466468 then (b * 225 - 67549 * 1000) / 1000
  else (b * 275 - 90873 * 1000) / 1000

/-- Achado aritmético da tabela mensal (Lei 11.482 art. 1º, XII): o arredondamento da parcela da
    5ª faixa (R$ 908,73 vs. continuidade R$ 908,724) somado ao truncamento provoca queda de
    exatamente 1 centavo na virada de R$ 4.664,68 (R$ 374,06) para R$ 4.664,69 (R$ 374,05). -/
theorem impostoMensal2026_queda_1_centavo_virada_466468 :
    impostoMensal2026 466468 = 37406 ∧
    impostoMensal2026 466469 = 37405 ∧
    impostoMensal2026 466469 < impostoMensal2026 466468 := by decide

/-- Fora essa descontinuidade de 1 centavo, a tabela mensal 2026 nunca cai mais que 1 centavo. -/
theorem impostoMensal2026_quase_mono (a b : Nat) (h : a ≤ b) :
    impostoMensal2026 a ≤ impostoMensal2026 b + 1 := by
  unfold impostoMensal2026
  split <;> split <;> (try split) <;> (try split) <;> (try split) <;> (try split) <;> (try split) <;> (try split) <;> omega

/-- O desconto simplificado mensal (25% da 1ª faixa, art. 4º § 2º) é exatamente R$ 607,20. -/
theorem desconto_simplificado_mensal_25pct :
    242880 * 25 / 100 = descontoSimplificadoMensal2026Centavos := by decide

/-- O exemplo 1 publicado pela Receita Federal para a Lei 15.270/2025 calcula
    `3.036,00 - 607,20 = 2.428,00`, mas a diferença aritmética exata é `2.428,80`. -/
theorem exemplo1_receita_15270_divergencia :
    303600 - descontoSimplificadoMensal2026Centavos = 242880 ∧
    303600 - descontoSimplificadoMensal2026Centavos ≠ 242800 := by decide

/-- Redução mensal (art. 3º-A), limitada ao imposto (§ 1º) e zerada acima de R$ 7.350,00 (§ 2º).
    Fração de centavo da redução truncada (floor: `(97862*10^6 - rend*133145) / 10^6`; regra não fixada em lei). -/
def reducaoMensal2026 (rend imp : Nat) : Nat :=
  if rend ≤ 500000 then min 31289 imp
  else if rend ≤ 735000 then min ((97862 * 1000000 - rend * 133145) / 1000000) imp
  else 0

theorem reducaoMensal2026_zero_em_7350 (imp : Nat) :
    reducaoMensal2026 735000 imp = 0 := by
  unfold reducaoMensal2026
  simp

theorem reducaoMensal2026_limita_ao_imposto (rend imp : Nat) :
    reducaoMensal2026 rend imp ≤ imp := by
  unfold reducaoMensal2026
  split <;> (try split) <;> omega

theorem reducaoMensal2026_zero_acima_7350 (rend imp : Nat) (h : rend > 735000) :
    reducaoMensal2026 rend imp = 0 := by
  unfold reducaoMensal2026
  have h1 : ¬ rend ≤ 500000 := by omega
  have h2 : ¬ rend ≤ 735000 := by omega
  simp [h1, h2]

def irrfMensal2026Simplificado (salario : Nat) : Nat :=
  let imp := impostoMensal2026 (salario - descontoSimplificadoMensal2026Centavos)
  imp - reducaoMensal2026 salario imp

def irrfMensal2026 (salario deducoesLegais : Nat) : Nat :=
  let base := salario - max deducoesLegais descontoSimplificadoMensal2026Centavos
  let imp := impostoMensal2026 base
  imp - reducaoMensal2026 salario imp

/-- Quem ganha até R$ 5.000,00 por mês e usa o desconto simplificado mensal (R$ 607,20) não tem IRRF. -/
theorem zero_ate_5mil_mensal (s : Nat) (h : s ≤ 500000) : irrfMensal2026Simplificado s = 0 := by
  unfold irrfMensal2026Simplificado reducaoMensal2026 impostoMensal2026 descontoSimplificadoMensal2026Centavos
  simp only [h, ite_true]
  split <;> (try split) <;> (try split) <;> (try split) <;> omega

/-- O IRRF mensal 2026 com desconto simplificado nunca cai mais que 1 centavo quando o salário cresce
    (a única queda possível de 1 centavo vem da virada de R$ 4.664,68 da tabela mensal). -/
theorem irrfMensal2026Simplificado_quase_mono (s₁ s₂ : Nat) (h : s₁ ≤ s₂) :
    irrfMensal2026Simplificado s₁ ≤ irrfMensal2026Simplificado s₂ + 1 := by
  by_cases hs1 : s₁ ≤ 500000
  · rw [zero_ate_5mil_mensal s₁ hs1]; omega
  · have hs2 : ¬ s₂ ≤ 500000 := by omega
    unfold irrfMensal2026Simplificado
    dsimp only
    have himp : impostoMensal2026 (s₁ - descontoSimplificadoMensal2026Centavos) ≤
        impostoMensal2026 (s₂ - descontoSimplificadoMensal2026Centavos) + 1 :=
      impostoMensal2026_quase_mono _ _ (by omega)
    unfold reducaoMensal2026
    simp only [hs1, hs2, ite_false]
    split <;> split <;> omega

/-! ## Tabela progressiva anual AC 2026 e redução anual (art. 11-A, Lei 15.270/2025) -/

def impostoAnual2026Pol (pol : PoliticaArredondamento) (b : Nat) : Nat :=
  if b ≤ 2914560 then 0
  else if b ≤ 3391980 then dividirMil pol (b * 75 - 218592 * 1000)
  else if b ≤ 4501260 then dividirMil pol (b * 150 - 472991 * 1000)
  else if b ≤ 5597616 then dividirMil pol (b * 225 - 810585 * 1000)
  else dividirMil pol (b * 275 - 1090466 * 1000)

def impostoAnual2026 (b : Nat) : Nat :=
  if b ≤ 2914560 then 0
  else if b ≤ 3391980 then (b * 75 - 218592 * 1000) / 1000
  else if b ≤ 4501260 then (b * 150 - 472991 * 1000) / 1000
  else if b ≤ 5597616 then (b * 225 - 810585 * 1000) / 1000
  else (b * 275 - 1090466 * 1000) / 1000

/-- Equivalência exata entre as regras declarativas `regrasFaixaAnual2026` e `impostoAnual2026`. -/
theorem regrasFaixaAnual2026_equiv_impostoAnual2026 (b : Nat) :
    match aplicar regrasFaixaAnual2026 ⟨b⟩ with
    | .unico p _ _ => impostoDeParametro b p = impostoAnual2026 b
    | _ => False := by
  by_cases h1 : b ≤ 2914560
  · simp [regrasFaixaAnual2026, regrasFaixaAnual2026Cond, regraFaixa, RegraCond.paraRegra,
      aplicar, dispararRegras, classificarDisparos, condFaixa, denota, denotaExpr, cmpValor,
      campoBase, impostoDeParametro, impostoAnual2026, h1]
    have h2 : ¬ (2914561 : Int) ≤ b := by omega
    have h3 : ¬ (3391981 : Int) ≤ b := by omega
    have h4 : ¬ (4501261 : Int) ≤ b := by omega
    have h5 : ¬ (5597617 : Int) ≤ b := by omega
    have h1i : (b : Int) ≤ 2914560 := by omega
    simp [h1i, h2, h3, h4, h5]
  · by_cases h2 : b ≤ 3391980
    · simp [regrasFaixaAnual2026, regrasFaixaAnual2026Cond, regraFaixa, RegraCond.paraRegra,
        aplicar, dispararRegras, classificarDisparos, condFaixa, denota, denotaExpr, cmpValor,
        campoBase, impostoDeParametro, impostoAnual2026, h1, h2]
      have h1i : ¬ (b : Int) ≤ 2914560 := by omega
      have h2a : (2914561 : Int) ≤ b := by omega
      have h2b : (b : Int) ≤ 3391980 := by omega
      have h3 : ¬ (3391981 : Int) ≤ b := by omega
      have h4 : ¬ (4501261 : Int) ≤ b := by omega
      have h5 : ¬ (5597617 : Int) ≤ b := by omega
      simp [h1i, h2a, h2b, h3, h4, h5]
    · by_cases h3 : b ≤ 4501260
      · simp [regrasFaixaAnual2026, regrasFaixaAnual2026Cond, regraFaixa, RegraCond.paraRegra,
          aplicar, dispararRegras, classificarDisparos, condFaixa, denota, denotaExpr, cmpValor,
          campoBase, impostoDeParametro, impostoAnual2026, h1, h2, h3]
        have h1i : ¬ (b : Int) ≤ 2914560 := by omega
        have h2b : ¬ (b : Int) ≤ 3391980 := by omega
        have h3a : (3391981 : Int) ≤ b := by omega
        have h3b : (b : Int) ≤ 4501260 := by omega
        have h4 : ¬ (4501261 : Int) ≤ b := by omega
        have h5 : ¬ (5597617 : Int) ≤ b := by omega
        simp [h1i, h2b, h3a, h3b, h4, h5]
      · by_cases h4 : b ≤ 5597616
        · simp [regrasFaixaAnual2026, regrasFaixaAnual2026Cond, regraFaixa, RegraCond.paraRegra,
            aplicar, dispararRegras, classificarDisparos, condFaixa, denota, denotaExpr, cmpValor,
            campoBase, impostoDeParametro, impostoAnual2026, h1, h2, h3, h4]
          have h1i : ¬ (b : Int) ≤ 2914560 := by omega
          have h2b : ¬ (b : Int) ≤ 3391980 := by omega
          have h3b : ¬ (b : Int) ≤ 4501260 := by omega
          have h4a : (4501261 : Int) ≤ b := by omega
          have h4b : (b : Int) ≤ 5597616 := by omega
          have h5 : ¬ (5597617 : Int) ≤ b := by omega
          simp [h1i, h2b, h3b, h4a, h4b, h5]
        · simp [regrasFaixaAnual2026, regrasFaixaAnual2026Cond, regraFaixa, RegraCond.paraRegra,
            aplicar, dispararRegras, classificarDisparos, condFaixa, denota, denotaExpr, cmpValor,
            campoBase, impostoDeParametro, impostoAnual2026, h1, h2, h3, h4]
          have h1i : ¬ (b : Int) ≤ 2914560 := by omega
          have h2b : ¬ (b : Int) ≤ 3391980 := by omega
          have h3b : ¬ (b : Int) ≤ 4501260 := by omega
          have h4b : ¬ (b : Int) ≤ 5597616 := by omega
          have h5a : (5597617 : Int) ≤ b := by omega
          simp [h1i, h2b, h3b, h4b, h5a]

theorem impostoAnual2026_mono (a b : Nat) (h : a ≤ b) : impostoAnual2026 a ≤ impostoAnual2026 b := by
  unfold impostoAnual2026
  split <;> split <;> (try split) <;> (try split) <;> (try split) <;> (try split) <;> (try split) <;> (try split) <;> omega

theorem impostoAnual2026_lipschitz (b d : Nat) : impostoAnual2026 (b + d) ≤ impostoAnual2026 b + d := by
  unfold impostoAnual2026
  split <;> split <;> (try split) <;> (try split) <;> (try split) <;> (try split) <;> (try split) <;> (try split) <;> omega

theorem impostoAnual2026_marginal (b d : Nat) :
    impostoAnual2026 (b + d) ≤ impostoAnual2026 b + d * 275 / 1000 + 2 := by
  unfold impostoAnual2026
  split <;> split <;> (try split) <;> (try split) <;> (try split) <;> (try split) <;> (try split) <;> (try split) <;> omega

/-- Redução anual (art. 11-A), limitada ao imposto (§ 1º) e zero acima de R$ 88.200,00 (§ 2º).
    Fração de centavo da redução truncada (floor: `(842973*10^6 - rend*95575) / 10^6`). -/
def reducaoAnual2026 (rend imp : Nat) : Nat :=
  if rend ≤ 6000000 then min 269415 imp
  else if rend ≤ 8820000 then min ((842973 * 1000000 - rend * 95575) / 1000000) imp
  else 0

theorem reducaoAnual2026_limita_ao_imposto (rend imp : Nat) :
    reducaoAnual2026 rend imp ≤ imp := by
  unfold reducaoAnual2026
  split <;> (try split) <;> omega

theorem reducaoAnual2026_zero_acima_88200 (rend imp : Nat) (h : rend > 8820000) :
    reducaoAnual2026 rend imp = 0 := by
  unfold reducaoAnual2026
  have h1 : ¬ rend ≤ 6000000 := by omega
  have h2 : ¬ rend ≤ 8820000 := by omega
  simp [h1, h2]

def descontoSimplificado2026 (r : Nat) : Nat :=
  min (r * simplificadoMilesimos / 1000) limiteSimplificado2026Centavos

theorem descontoSimplificado2026_respeita_teto (r : Nat) : descontoSimplificado2026 r ≤ 1764000 := by
  unfold descontoSimplificado2026 limiteSimplificado2026Centavos; omega

theorem descontoSimplificado2026_ate_20pct (r : Nat) : descontoSimplificado2026 r * 5 ≤ r := by
  unfold descontoSimplificado2026 simplificadoMilesimos limiteSimplificado2026Centavos; omega

def finalAnual2026Simplificada (rend : Nat) : Nat :=
  let imp := impostoAnual2026 (rend - descontoSimplificado2026 rend)
  imp - reducaoAnual2026 rend imp

def finalAnual2026Completa (rend ded : Nat) : Nat :=
  let imp := impostoAnual2026 (rend - ded)
  imp - reducaoAnual2026 rend imp

def finalAnual2026Escolhido (rend ded : Nat) : Nat :=
  min (finalAnual2026Completa rend ded) (finalAnual2026Simplificada rend)

/-- Até R$ 60.000,00 de rendimento tributável no ano, a declaração simplificada zera o imposto. -/
theorem zero_ate_60mil_anual (r : Nat) (h : r ≤ 6000000) : finalAnual2026Simplificada r = 0 := by
  unfold finalAnual2026Simplificada reducaoAnual2026 impostoAnual2026 descontoSimplificado2026
    simplificadoMilesimos limiteSimplificado2026Centavos
  simp only [h, ite_true]
  split <;> (try split) <;> (try split) <;> (try split) <;> omega

/-- Na completa com dedução zero, R$ 60.000,00 paga R$ 2.901,19 (o "zera" depende da simplificada ou de deduções). -/
theorem completa_60mil_sem_deducao : finalAnual2026Completa 6000000 0 = 290119 := by decide

/-- Na completa isolada com dedução zero, a fórmula da 2ª faixa dá redução maior que o teto da 1ª
    logo acima de R$ 60.000,00 (R$ 2.695,22 > R$ 2.694,15 com truncamento): ganhar 1 centavo a mais reduz o imposto. -/
theorem salto_na_virada_dos_60mil :
    (842973 * 1000000 - 6000001 * 95575) / 1000000 > 269415 ∧
    finalAnual2026Completa 6000001 0 < finalAnual2026Completa 6000000 0 := by decide

/-- Em 2026, a declaração simplificada é monótona no rendimento em todo `Nat`. -/
theorem finalAnual2026Simplificada_mono (r₁ r₂ : Nat) (h : r₁ ≤ r₂) :
    finalAnual2026Simplificada r₁ ≤ finalAnual2026Simplificada r₂ := by
  by_cases hr1 : r₁ ≤ 6000000
  · rw [zero_ate_60mil_anual r₁ hr1]; omega
  · have hr2 : ¬ r₂ ≤ 6000000 := by omega
    unfold finalAnual2026Simplificada
    have hbase : r₁ - descontoSimplificado2026 r₁ ≤ r₂ - descontoSimplificado2026 r₂ := by
      unfold descontoSimplificado2026 simplificadoMilesimos limiteSimplificado2026Centavos
      omega
    have himp := impostoAnual2026_mono _ _ hbase
    unfold reducaoAnual2026
    simp only [hr1, hr2, ite_false]
    split <;> split <;> omega

/-- Na completa de 2026, acima de R$ 60.000,00, o imposto final é monótono no rendimento para qualquer `ded` fixo. -/
theorem finalAnual2026Completa_mono_acima_60mil (r₁ r₂ ded : Nat) (h60 : r₁ > 6000000) (h : r₁ ≤ r₂) :
    finalAnual2026Completa r₁ ded ≤ finalAnual2026Completa r₂ ded := by
  have hr1 : ¬ r₁ ≤ 6000000 := by omega
  have hr2 : ¬ r₂ ≤ 6000000 := by omega
  unfold finalAnual2026Completa
  have himp := impostoAnual2026_mono (r₁ - ded) (r₂ - ded) (by omega)
  unfold reducaoAnual2026
  simp only [hr1, hr2, ite_false]
  split <;> split <;> omega

/-- **Teorema principal de 2026 (não provado na POC):** embora a completa isolada tenha salto regressivo
    na virada de R$ 60.000,00 (`salto_na_virada_dos_60mil`), a **opção escolhida**
    (`min completa simplificada`) é globalmente **monótona** no rendimento em todo `Nat`,
    para qualquer dedução fixa `ded`. -/
theorem finalAnual2026Escolhido_mono (r₁ r₂ ded : Nat) (h : r₁ ≤ r₂) :
    finalAnual2026Escolhido r₁ ded ≤ finalAnual2026Escolhido r₂ ded := by
  by_cases hr1 : r₁ ≤ 6000000
  · have hz : finalAnual2026Escolhido r₁ ded = 0 := by
      unfold finalAnual2026Escolhido
      rw [zero_ate_60mil_anual r₁ hr1]
      omega
    rw [hz]; omega
  · have hcomp := finalAnual2026Completa_mono_acima_60mil r₁ r₂ ded (by omega) h
    have hsimp := finalAnual2026Simplificada_mono r₁ r₂ h
    unfold finalAnual2026Escolhido
    omega

theorem finalAnual2026Escolhido_nao_pior (rend ded : Nat) :
    finalAnual2026Escolhido rend ded ≤ finalAnual2026Completa rend ded ∧
    finalAnual2026Escolhido rend ded ≤ finalAnual2026Simplificada rend := by
  unfold finalAnual2026Escolhido; omega

theorem finalAnual2026Completa_antitona_em_deducoes (rend d1 d2 : Nat) (h : d1 ≤ d2) :
    finalAnual2026Completa rend d2 ≤ finalAnual2026Completa rend d1 := by
  unfold finalAnual2026Completa
  dsimp only
  have himp := impostoAnual2026_mono (rend - d2) (rend - d1) (by omega)
  unfold reducaoAnual2026
  split <;> (try split) <;> omega

theorem finalAnual2026Escolhido_antitona_em_deducoes (rend d1 d2 : Nat) (h : d1 ≤ d2) :
    finalAnual2026Escolhido rend d2 ≤ finalAnual2026Escolhido rend d1 := by
  unfold finalAnual2026Escolhido
  have hc := finalAnual2026Completa_antitona_em_deducoes rend d1 d2 h
  omega

#auditar_axiomas

end Formal.Irpf
