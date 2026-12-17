import Init.Omega
import Lean.Elab.Tactic.Decide
import Formal.Auditoria
import Formal.Cond
import Formal.Nucleo
import Formal.ReformaTributaria
import Formal.CenariosReforma
import Formal.Irpf

/-!
# Reforma Tributária: transição 2029–2033, regime definitivo, RSF 61/2026 e arredondamento

Estende `Formal.ReformaTributaria` e `Formal.CenariosReforma` **sem alterar** nenhum dos
enunciados congelados em `Formal/Enunciados/ReformaTributaria.lean` (`lake comparator`):

1. **Resolução do Senado Federal nº 61/2026** (`federal/br-federal-resolucao-senado-federal-2026-12-10-61.md`):
   alíquota de referência da CBS em 2027 = **10,5%** (`1050 bps`, efetiva `1040 bps` = 10,4%
   após a redução de 0,10 p.p. do ADCT art. 127, par. único / LC 214 art. 347) e redutor de
   **39,7%** (`3970 bps`) para compras públicas (art. 2º c/c LC 214 art. 472).
2. **Transição 2029–2033 e regime definitivo (≥ 2033)** sob EC 132/2023 (ADCT arts. 128–131),
   LC 214/2025 (arts. 14, 15, 18, 361–367, 472–473) e LC 227/2026 (arts. 51, 109, 110, 174/233).
3. **Políticas de arredondamento (`truncar` vs. `halfEven` / ABNT NBR 5891)**: caracteriza
   formalmente a divergência registrada em `benchmark/README.md` (PGD IRPF 2026 trunca;
   Calculadora RTC IBS/CBS 1.7.3 usa `HALF_EVEN`).

Nível de garantia em `NIVEIS.md`: `kernel-lean` (prova matemática sobre o modelo escrito à mão;
não prova fidelidade exaustiva à lei nem substitui revisão humana e jurídica).
-/

namespace Formal.ReformaTributariaDefinitiva

open Formal.Cond
open Formal.Nucleo
open Formal.ReformaTributaria
open Formal.CenariosReforma
open Formal.Irpf

/-! ## Âncoras normativas em `federal/` -/

def fonteRSF61Art1 : Fonte :=
  ⟨"federal/br-federal-resolucao-senado-federal-2026-12-10-61.md", "art. 1º (CBS 2027 = 10,5%)", 52, 52⟩

def fonteRSF61Art2 : Fonte :=
  ⟨"federal/br-federal-resolucao-senado-federal-2026-12-10-61.md", "art. 2º (redutor compras públicas 2027 = 39,7%)", 54, 54⟩

def fonteRSF61Art3 : Fonte :=
  ⟨"federal/br-federal-resolucao-senado-federal-2026-12-10-61.md", "art. 3º (vigência na publicação)", 56, 56⟩

def fonteEC132ADCT130Par3V : Fonte :=
  ⟨"federal/br-federal-emenda-constitucional-2023-12-20-132.md", "art. 2º (ADCT, art. 130, § 3º, V)", 683, 693⟩

def fonteEC132ADCT131Par1 : Fonte :=
  ⟨"federal/br-federal-emenda-constitucional-2023-12-20-132.md", "art. 2º (ADCT, art. 131, § 1º, I a III)", 715, 721⟩

def fonteLC214Art14 : Fonte :=
  ⟨"federal/br-federal-lei-complementar-2025-01-16-214.md", "art. 14, caput e § 3º", 481, 499⟩

def fonteLC214Art15 : Fonte :=
  ⟨"federal/br-federal-lei-complementar-2025-01-16-214.md", "art. 15, I e II", 503, 511⟩

def fonteLC214Art18 : Fonte :=
  ⟨"federal/br-federal-lei-complementar-2025-01-16-214.md", "art. 18, I a III", 525, 531⟩

def fonteLC214Art366 : Fonte :=
  ⟨"federal/br-federal-lei-complementar-2025-01-16-214.md", "art. 366 (referência 2034 e 2035 = 2033)", 5883, 5883⟩

def fonteLC214Art367IncV : Fonte :=
  ⟨"federal/br-federal-lei-complementar-2025-01-16-214.md", "art. 367, V (Receita-Base Total 2029–2033)", 5899, 5909⟩

def fonteLC214Art472 : Fonte :=
  ⟨"federal/br-federal-lei-complementar-2025-01-16-214.md", "art. 472 (redutor compras públicas)", 7399, 7405⟩

def fonteLC214Art473 : Fonte :=
  ⟨"federal/br-federal-lei-complementar-2025-01-16-214.md", "art. 473 (destinação integral ao ente contratante)", 7407, 7419⟩

def fonteLC227Art51IncII : Fonte :=
  ⟨"federal/br-federal-lei-complementar-2026-01-13-227.md", "art. 51, II (teto CGIBS 2029–2032)", 1096, 1104⟩

def fonteLC227Art109 : Fonte :=
  ⟨"federal/br-federal-lei-complementar-2026-01-13-227.md", "art. 109 (retenção IBS 2029–2077)", 1954, 1960⟩

def fonteLC227Art110 : Fonte :=
  ⟨"federal/br-federal-lei-complementar-2026-01-13-227.md", "art. 110 (retenção adicional 5% 2029–2077)", 1964, 1966⟩

def fonteLC227Art174Art233 : Fonte :=
  ⟨"federal/br-federal-lei-complementar-2026-01-13-227.md", "art. 174 (LC 214, art. 233 — serviços financeiros 2029–2033)", 4112, 4124⟩

/-! ## 1. Resolução SF nº 61/2026 (CBS 2027 = 10,5% e redutor compras públicas = 39,7%) -/

/-- Alíquota de referência da CBS para 2027 fixada pela RSF nº 61/2026, art. 1º: 10,5% = 1050 bps. -/
def aliquotaRefCbs2027RSF61Bps : Nat := 1050

/-- Redutor de compras públicas sobre a CBS para 2027 (RSF nº 61/2026, art. 2º): 39,7% = 3970 bps. -/
def redutorComprasPublicas2027RSF61Bps : Nat := 3970

/-- Com a RSF nº 61/2026 (`ref = 1050 bps`), a alíquota efetiva da CBS em 2027 é 10,4% (`1040 bps`)
    e a soma `IBS estadual (5 bps) + IBS municipal (5 bps) + CBS efetiva (1040 bps)` fecha
    exatamente nos `1050 bps` (10,5%) fixados pelo Senado (ADCT art. 127 par. único; LC 214 art. 347). -/
theorem rsf61_cbs_2027_efetiva_e_neutralidade :
    valorJuizo aliquotaRefCbs2027RSF61Bps (aplicar regrasTransicao ⟨.cbs, 2027, false⟩) = some 1040 ∧
    somaTransicao aliquotaRefCbs2027RSF61Bps 2027 false = some 1050 := by
  decide +kernel

/-- Aplicação do redutor de compras governamentais (LC 214 art. 472) sobre uma alíquota em bps,
    em décimos de milésimo (`aliqBps * (10000 - redutorBps) / 10000`). -/
def aplicarRedutorComprasPublicas (aliqBps redutorBps : Nat) : Nat :=
  (aliqBps * (10000 - redutorBps)) / 10000

/-- Com o redutor de 39,7% da RSF 61/2026 (art. 2º), qualquer alíquota positiva é estritamente
    reduzida (60,3% remanescente); para a CBS padrão de 2027 (`1040 bps`), o valor truncado em
    bps é `627 bps` (`6,27%`, exato `6,2712%`). -/
theorem rsf61_compras_publicas_2027 :
    aplicarRedutorComprasPublicas 1040 redutorComprasPublicas2027RSF61Bps = 627 ∧
    aplicarRedutorComprasPublicas 1050 redutorComprasPublicas2027RSF61Bps = 633 ∧
    ∀ a : Nat, a ≥ 1 → aplicarRedutorComprasPublicas a redutorComprasPublicas2027RSF61Bps < a := by
  refine ⟨by decide, by decide, ?_⟩
  intro a ha
  unfold aplicarRedutorComprasPublicas redutorComprasPublicas2027RSF61Bps
  omega

/-- Na destinação integral ao ente contratante (LC 214 art. 473), as alíquotas dos demais entes
    são zeradas e a alíquota do ente contratante recebe a soma total, conservando exatamente a
    carga tributária total da operação. -/
inductive EnteContratante where
  | uniao
  | estado
  | municipio
  deriving DecidableEq, Repr

def redistribuirArt473 (ente : EnteContratante) (ibsEst ibsMun cbs : Nat) : Nat × Nat × Nat :=
  let total := ibsEst + ibsMun + cbs
  match ente with
  | .uniao => (0, 0, total)
  | .estado => (total, 0, 0)
  | .municipio => (0, total, 0)

theorem art473_conserva_carga_total (ente : EnteContratante) (e m c : Nat) :
    let (e', m', c') := redistribuirArt473 ente e m c
    e' + m' + c' = e + m + c := by
  cases ente <;> dsimp [redistribuirArt473] <;> omega

/-! ## 2. Fases da Reforma (2026–2033 e regime definitivo) via `Cond` / `Nucleo` -/

inductive FaseReforma where
  | preReforma
  | anoTeste2026
  | transicaoCbs2027_2028
  | transicaoGradualIbs2029_2032
  | regimeDefinitivo2033Diante
  deriving DecidableEq, Repr

structure FatoAno where
  ano : Int
  deriving DecidableEq, Repr

def campoAnoFase : Campo FatoAno := {
  id := "ano"
  rotulo := "o ano-calendário da operação"
  ler := fun x => .inteiro x.ano
}

def regrasFaseReformaCond : List (RegraCond FatoAno FaseReforma) := [
  { id := "fase-pre-2026", fonte := fonteLC214Art544, forca := .estrita,
    cond := Cond.cmp .lt (.campo campoAnoFase) (.constante (.inteiro 2026)),
    conclusao := .preReforma, foraDoModelo := [] },
  { id := "fase-teste-2026", fonte := fonteEC132ADCT129, forca := .estrita,
    cond := Cond.cmp .eq (.campo campoAnoFase) (.constante (.inteiro 2026)),
    conclusao := .anoTeste2026, foraDoModelo := [] },
  { id := "fase-cbs-2027-2028", fonte := fonteLC214Art18, forca := .estrita,
    cond := Cond.e
      (Cond.cmp .ge (.campo campoAnoFase) (.constante (.inteiro 2027)))
      (Cond.cmp .le (.campo campoAnoFase) (.constante (.inteiro 2028))),
    conclusao := .transicaoCbs2027_2028, foraDoModelo := [] },
  { id := "fase-ibs-2029-2032", fonte := fonteLC214Art18, forca := .estrita,
    cond := Cond.e
      (Cond.cmp .ge (.campo campoAnoFase) (.constante (.inteiro 2029)))
      (Cond.cmp .le (.campo campoAnoFase) (.constante (.inteiro 2032))),
    conclusao := .transicaoGradualIbs2029_2032, foraDoModelo := [] },
  { id := "fase-definitivo-2033", fonte := fonteEC132ADCT129, forca := .estrita,
    cond := Cond.cmp .ge (.campo campoAnoFase) (.constante (.inteiro 2033)),
    conclusao := .regimeDefinitivo2033Diante, foraDoModelo := [] }
]

def regrasFaseReforma : List (Regra FatoAno FaseReforma) :=
  regrasFaseReformaCond.map RegraCond.paraRegra

/-- Toda data anual em `Int` cai em exatamente uma fase da Reforma Tributária (partição exata). -/
theorem regrasFaseReforma_particao_exata (a : Int) :
    ∃ fase id f, aplicar regrasFaseReforma ⟨a⟩ = .unico fase id f := by
  by_cases h1 : a < 2026
  · refine ⟨.preReforma, "fase-pre-2026", fonteLC214Art544, ?_⟩
    have h2 : a ≠ 2026 := by omega
    have h3 : ¬ (2027 : Int) ≤ a := by omega
    have h4 : ¬ (2029 : Int) ≤ a := by omega
    have h5 : ¬ (2033 : Int) ≤ a := by omega
    simp [regrasFaseReforma, regrasFaseReformaCond, RegraCond.paraRegra, aplicar, dispararRegras,
      classificarDisparos, denota, denotaExpr, cmpValor, valorEq, campoAnoFase, h1, h2, h3, h4, h5]
  · by_cases h2 : a = 2026
    · subst h2
      exact ⟨.anoTeste2026, "fase-teste-2026", fonteEC132ADCT129, rfl⟩
    · by_cases h3 : a ≤ 2028
      · refine ⟨.transicaoCbs2027_2028, "fase-cbs-2027-2028", fonteLC214Art18, ?_⟩
        have h3a : (2027 : Int) ≤ a := by omega
        have h4 : ¬ (2029 : Int) ≤ a := by omega
        have h5 : ¬ (2033 : Int) ≤ a := by omega
        simp [regrasFaseReforma, regrasFaseReformaCond, RegraCond.paraRegra, aplicar, dispararRegras,
          classificarDisparos, denota, denotaExpr, cmpValor, valorEq, campoAnoFase, h1, h2, h3, h3a, h4, h5]
      · by_cases h4 : a ≤ 2032
        · refine ⟨.transicaoGradualIbs2029_2032, "fase-ibs-2029-2032", fonteLC214Art18, ?_⟩
          have h4a : (2029 : Int) ≤ a := by omega
          have h5 : ¬ (2033 : Int) ≤ a := by omega
          simp [regrasFaseReforma, regrasFaseReformaCond, RegraCond.paraRegra, aplicar, dispararRegras,
            classificarDisparos, denota, denotaExpr, cmpValor, valorEq, campoAnoFase, h1, h2, h3, h4, h4a, h5]
        · refine ⟨.regimeDefinitivo2033Diante, "fase-definitivo-2033", fonteEC132ADCT129, ?_⟩
          have h5a : (2033 : Int) ≤ a := by omega
          simp [regrasFaseReforma, regrasFaseReformaCond, RegraCond.paraRegra, aplicar, dispararRegras,
            classificarDisparos, denota, denotaExpr, cmpValor, valorEq, campoAnoFase, h1, h2, h3, h4, h5a]

/-! ## 3. Migração gradual ICMS/ISS → IBS (2029–2033) e Receita-Base Total -/

/-- Percentual da migração de ICMS/ISS para o IBS (0% até 2028; 10%→40% em 2029–2032; 100% ≥ 2033). -/
def fatorMigracaoIbsPct (ano : Int) : Nat :=
  if ano ≤ 2028 then 0
  else if ano == 2029 then 10
  else if ano == 2030 then 20
  else if ano == 2031 then 30
  else if ano == 2032 then 40
  else 100

/-- Conservação de 100% ao longo de todo `Int`: o percentual remanescente de ICMS/ISS mais o
    percentual migrado para o IBS soma exatamente 100 em todos os anos (inclusive no salto de
    2032 → 2033, quando ICMS/ISS caem de 60% para 0% e o IBS passa de 40% para 100%). -/
theorem conservacao_substituicao_icms_iss_ibs (ano : Int) :
    fatorRemanescenteIcmsIss ano + fatorMigracaoIbsPct ano = 100 := by
  unfold fatorRemanescenteIcmsIss fatorMigracaoIbsPct
  split <;> (try split) <;> (try split) <;> (try split) <;> (try split) <;> omega

/-- Multiplicador racional `(numerador, denominador)` da Receita-Base dos Entes Subnacionais
    (ADCT art. 130, § 3º, V; LC 214 art. 367, V): 10 em 2029, 5 em 2030, 10/3 em 2031,
    10/4 em 2032 e 1 em 2033. -/
def fatorAnualizacaoSubnacional (ano : Int) : Option (Nat × Nat) :=
  if ano == 2029 then some (10, 1)
  else if ano == 2030 then some (5, 1)
  else if ano == 2031 then some (10, 3)
  else if ano == 2032 then some (10, 4)
  else if ano == 2033 then some (1, 1)
  else none

/-- Os multiplicadores da Receita-Base Subnacional (ADCT art. 130, § 3º, V / LC 214 art. 367, V)
    são exatamente o inverso da fração migrada `fatorMigracaoIbsPct / 100` em 2029–2033. -/
theorem receita_base_fator_inverso_migracao :
    ∀ a ∈ [(2029 : Int), 2030, 2031, 2032, 2033],
      match fatorAnualizacaoSubnacional a with
      | some (num, den) => fatorMigracaoIbsPct a * num = 100 * den
      | none => False := by
  intro a ha
  simp only [List.mem_cons, List.mem_nil_iff, or_false] at ha
  rcases ha with rfl | rfl | rfl | rfl | rfl <;> rfl

/-! ## 4. Regime definitivo (≥ 2033): alíquotas por ente, soma do IBS e estabilidade 2034–2035 -/

/-- Alíquota efetiva do ente federativo (LC 214 art. 14, § 3º): aplica a alíquota fixada em lei
    específica se houver, ou a alíquota de referência da respectiva esfera na sua ausência. -/
def aliquotaEfetivaEnte (leiEspecifica : Option Nat) (aliquotaReferencia : Nat) : Nat :=
  leiEspecifica.getD aliquotaReferencia

theorem aliquotaEfetivaEnte_fallback_referencia (ref : Nat) :
    aliquotaEfetivaEnte none ref = ref := rfl

/-- Alíquota do IBS na operação (LC 214 art. 15, I): soma da alíquota do Estado de destino e do
    Município de destino. -/
def aliquotaIbsOperacao (aliqEstado aliqMunicipio : Nat) : Nat :=
  aliqEstado + aliqMunicipio

/-- Redução uniforme de alíquota em regime diferenciado (LC 214 art. 16, par. único): sem
    arredondamento, aplicar a redução `(10000 - redBps)` sobre cada ente individualmente preserva
    exatamente a soma sobre o total `IBS estadual + IBS municipal + CBS`. -/
theorem regime_diferenciado_distributividade_exata (e m c redBps : Nat) :
    let f := 10000 - redBps
    e * f + m * f + c * f = (aliquotaIbsOperacao e m + c) * f := by
  dsimp [aliquotaIbsOperacao]
  have h1 : (e + m + c) * (10000 - redBps) = (e + m) * (10000 - redBps) + c * (10000 - redBps) :=
    Nat.add_mul (e + m) c (10000 - redBps)
  have h2 : (e + m) * (10000 - redBps) = e * (10000 - redBps) + m * (10000 - redBps) :=
    Nat.add_mul e m (10000 - redBps)
  omega

/-- Alíquota de referência no regime definitivo sem revisão extraordinária (LC 214 art. 18, III e
    art. 366): em 2034, 2035 e anos subsequentes mantém-se a alíquota fixada para 2033. -/
def aliquotaReferenciaDefinitiva (ref2033 : Nat) (ano : Int) : Option Nat :=
  if ano ≥ 2033 then some ref2033 else none

theorem aliquota_referencia_estavel_a_partir_2033 (ref2033 : Nat) (ano : Int) (h : ano ≥ 2033) :
    aliquotaReferenciaDefinitiva ref2033 ano = some ref2033 := by
  unfold aliquotaReferenciaDefinitiva
  simp [h]

/-! ## 5. Transição federativa do IBS (2029–2077), CGIBS e serviços financeiros (LC 227/2026) -/

/-- Percentual inteiro (0 a 100) do produto da arrecadação do IBS retido para redistribuição
    federativa (ADCT art. 131, § 1º; LC 227/2026 art. 109):
    80% em 2029–2032, 90% em 2033, e redução de `1/45` de 90% (= 2 p.p.) ao ano de 2034 a 2077,
    zerando integralmente a partir de 2078. -/
def retencaoFederativaIbsPct (ano : Int) : Nat :=
  if ano < 2029 then 0
  else if ano ≤ 2032 then 80
  else if ano == 2033 then 90
  else if ano ≤ 2077 then 90 - 2 * (ano - 2033).toNat
  else 0

/-- De 2033 a 2077 a retenção federativa cai exatamente 2 p.p. (= 1/45 de 90%) por ano,
    atinge 2% em 2077 e zera a partir de 2078. -/
theorem retencao_ibs_2033_2078_decresce_2pp_e_zera_2078 :
    retencaoFederativaIbsPct 2029 = 80 ∧
    retencaoFederativaIbsPct 2032 = 80 ∧
    retencaoFederativaIbsPct 2033 = 90 ∧
    retencaoFederativaIbsPct 2034 = 88 ∧
    retencaoFederativaIbsPct 2077 = 2 ∧
    (∀ a : Int, a ≥ 2078 → retencaoFederativaIbsPct a = 0) ∧
    (∀ a : Int, 2033 ≤ a → a ≤ 2076 →
      retencaoFederativaIbsPct (a + 1) + 2 = retencaoFederativaIbsPct a) := by
  refine ⟨by decide, by decide, by decide, by decide, by decide, ?_, ?_⟩
  · intro a ha
    unfold retencaoFederativaIbsPct
    have h1 : ¬ a < 2029 := by omega
    have h2 : ¬ a ≤ 2032 := by omega
    have h3 : (a == 2033) = false := by
      simp only [beq_eq_false_iff_ne]; omega
    have h4 : ¬ a ≤ 2077 := by omega
    simp [h1, h2, h3, h4]
  · intro a h1 h2
    unfold retencaoFederativaIbsPct
    by_cases ha33 : a = 2033
    · subst ha33; decide
    · have ha1 : ¬ a < 2029 := by omega
      have ha2 : ¬ a ≤ 2032 := by omega
      have ha3 : (a == 2033) = false := by simp only [beq_eq_false_iff_ne]; omega
      have ha4 : a ≤ 2077 := by omega
      have hb1 : ¬ a + 1 < 2029 := by omega
      have hb2 : ¬ a + 1 ≤ 2032 := by omega
      have hb3 : (a + 1 == 2033) = false := by simp only [beq_eq_false_iff_ne]; omega
      have hb4 : a + 1 ≤ 2077 := by omega
      simp [ha1, ha2, ha3, ha4, hb1, hb2, hb3, hb4]
      omega

/-- Teto percentual (em bps) da receita do IBS destinada ao financiamento do CGIBS em 2029–2032
    (LC 227/2026 art. 51, II): 2,00% (2029), 1,00% (2030), 0,67% (2031), 0,50% (2032). -/
def tetoFinanciamentoCgibsBps (ano : Int) : Option Nat :=
  if ano == 2029 then some 200
  else if ano == 2030 then some 100
  else if ano == 2031 then some 67
  else if ano == 2032 then some 50
  else none

theorem teto_cgibs_2029_2032_estritamente_decrescente :
    tetoFinanciamentoCgibsBps 2029 = some 200 ∧
    tetoFinanciamentoCgibsBps 2030 = some 100 ∧
    tetoFinanciamentoCgibsBps 2031 = some 67 ∧
    tetoFinanciamentoCgibsBps 2032 = some 50 ∧
    200 > 100 ∧ 100 > 67 ∧ 67 > 50 := by
  decide

/-- Soma IBS+CBS para serviços financeiros (LC 214 art. 233 na redação da LC 227/2026 art. 174),
    em bps: 11,00% (2029), 11,15% (2030), 11,30% (2031), 11,50% (2032), 12,50% (2033). -/
def aliquotaServicosFinanceirosBps (ano : Int) : Option Nat :=
  if ano == 2029 then some 1100
  else if ano == 2030 then some 1115
  else if ano == 2031 then some 1130
  else if ano == 2032 then some 1150
  else if ano == 2033 then some 1250
  else none

theorem servicos_financeiros_2029_2033_crescente :
    aliquotaServicosFinanceirosBps 2029 = some 1100 ∧
    aliquotaServicosFinanceirosBps 2030 = some 1115 ∧
    aliquotaServicosFinanceirosBps 2031 = some 1130 ∧
    aliquotaServicosFinanceirosBps 2032 = some 1150 ∧
    aliquotaServicosFinanceirosBps 2033 = some 1250 ∧
    1100 < 1115 ∧ 1115 < 1130 ∧ 1130 < 1150 ∧ 1150 < 1250 := by
  decide

/-! ## 6. Resolução formal da divergência de arredondamento: `truncar` vs. `halfEven` (ABNT NBR 5891)

- **PGD IRPF 2026 (`IRPF2026-1.5`) e `Formal.CenariosReforma.calcularImpostoCentavos`:** truncam
  frações de centavo (divisão inteira natural).
- **Calculadora oficial da Receita Federal para IBS/CBS (`calculadora-rtc-regime-regular` v1.7.3,
  `ArredondamentoUtils.arredondarValorFiscal`):** usa `HALF_EVEN` (ABNT NBR 5891).

Os teoremas abaixo caracterizam exatamente quando os dois métodos coincidem e limitam a
divergência máxima a 1 centavo para qualquer receita e alíquota em bps.
-/

/-- Calcula o imposto em centavos para `receitaCentavos` e `aliquotaBps` sob a política escolhida. -/
def calcularImpostoBps (pol : PoliticaArredondamento) (receitaCentavos aliquotaBps : Nat) : Nat :=
  let num := receitaCentavos * aliquotaBps
  match pol with
  | .truncar => num / 10000
  | .halfEven =>
    let q := num / 10000
    let r := num % 10000
    if r > 5000 || (r == 5000 && q % 2 == 1) then q + 1 else q

/-- Sob `.truncar`, `calcularImpostoBps` coincide identicamente com `CenariosReforma.calcularImpostoCentavos`. -/
theorem calcularImpostoBps_truncar_eq_cenarios (receita bps : Nat) :
    calcularImpostoBps .truncar receita bps = calcularImpostoCentavos receita bps := rfl

/-- Para qualquer receita e alíquota em bps, `truncar ≤ halfEven ≤ truncar + 1` (diferença máxima: 1 centavo). -/
theorem calcularImpostoBps_truncar_le_halfEven_e_diff_le_1 (receita bps : Nat) :
    calcularImpostoBps .truncar receita bps ≤ calcularImpostoBps .halfEven receita bps ∧
    calcularImpostoBps .halfEven receita bps ≤ calcularImpostoBps .truncar receita bps + 1 := by
  unfold calcularImpostoBps
  dsimp only
  split <;> omega

/-- Quando `10000 ∣ receita * bps` (por exemplo, receita múltipla de R$ 100,00 como nos 5 cenários
    de R$ 1.000.000,00 em `results/cenarios-reforma.json`), truncamento e `HALF_EVEN` são idênticos. -/
theorem calcularImpostoBps_coincide_se_exato (receita bps : Nat) (h : (receita * bps) % 10000 = 0) :
    calcularImpostoBps .truncar receita bps = calcularImpostoBps .halfEven receita bps := by
  unfold calcularImpostoBps
  simp [h]

/-- Corolário para os 5 cenários de `results/cenarios-reforma.json` (`receita = 100.000.000` centavos =
    R$ 1.000.000,00): truncamento e `HALF_EVEN` coincidem para qualquer alíquota inteira em bps. -/
theorem cenarios_1M_truncar_eq_halfEven (bps : Nat) :
    calcularImpostoBps .truncar 100000000 bps = calcularImpostoBps .halfEven 100000000 bps := by
  apply calcularImpostoBps_coincide_se_exato
  omega

/-- Testemunha concreta de divergência de 1 centavo na CBS 2027 efetiva da RSF 61/2026 (`1040 bps` = 10,4%)
    para receita de R$ 100,55 (`10055` centavos): `10055 * 1040 = 10.457.200`, resto `7200 > 5000`,
    logo truncamento dá R$ 10,45 (`1045`) e `HALF_EVEN` (Calculadora RTC) dá R$ 10,46 (`1046`). -/
theorem testemunha_divergencia_arredondamento_cbs2027 :
    calcularImpostoBps .truncar 10055 1040 = 1045 ∧
    calcularImpostoBps .halfEven 10055 1040 = 1046 ∧
    calcularImpostoBps .halfEven 10055 1040 = calcularImpostoBps .truncar 10055 1040 + 1 := by
  decide

#auditar_axiomas

end Formal.ReformaTributariaDefinitiva
