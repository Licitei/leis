import Init.Omega
import Formal.Auditoria
import Formal.Nucleo
import Formal.ReformaTributaria

namespace Formal.CenariosReforma

open Formal.Nucleo
open Formal.ReformaTributaria

def ehDeterminado (j : Juizo β) : Prop :=
  (∃ v id f, j = .unico v id f) ∨ (∃ v rs, j = .confluencia v rs)

def semConflito (j : Juizo β) : Prop :=
  ∀ rs, j ≠ .conflito rs

def noDominioTransicao (x : FatoTransicao) : Prop :=
  (x.ano = 2026 ∧ x.tributo ≠ .ibsMunicipal) ∨ (2027 ≤ x.ano ∧ x.ano ≤ 2028)

/-- Garante que `aplicar regrasTransicao` devolve `.unico` ou `.confluencia` em todo o domínio 2026–2028 (exceto IBS municipal em 2026, que é `.vazio`) e `.vazio` fora da janela.
Não garante fidelidade interpretativa do texto legal além das regras literais codificadas em `Formal.ReformaTributaria.regrasTransicao`. -/
theorem tabela_transicao_fecha_todo_ano (x : FatoTransicao) :
    (noDominioTransicao x → ehDeterminado (aplicar regrasTransicao x)) ∧
    (x.ano = 2026 ∧ x.tributo = .ibsMunicipal → aplicar regrasTransicao x = .vazio) ∧
    (x.ano < 2026 ∨ 2028 < x.ano → aplicar regrasTransicao x = .vazio) := by
  refine ⟨?_, ?_, transicao_vazia_fora_2026_2028 x⟩
  · cases x with
    | mk t a c =>
      intro h
      dsimp [noDominioTransicao] at h
      rcases h with ⟨ha, ht⟩ | ⟨h1, h2⟩
      · subst ha
        cases t <;> cases c
        · exact Or.inr ⟨_, _, rfl⟩
        · exact Or.inr ⟨_, _, rfl⟩
        · exact absurd rfl ht
        · exact absurd rfl ht
        · exact Or.inr ⟨_, _, rfl⟩
        · exact Or.inr ⟨_, _, rfl⟩
      · have ha : a = 2027 ∨ a = 2028 := by omega
        rcases ha with rfl | rfl <;> cases t <;> cases c
        · exact Or.inr ⟨_, _, rfl⟩
        · exact Or.inr ⟨_, _, rfl⟩
        · exact Or.inr ⟨_, _, rfl⟩
        · exact Or.inr ⟨_, _, rfl⟩
        · exact Or.inr ⟨_, _, rfl⟩
        · exact Or.inl ⟨_, _, _, rfl⟩
        · exact Or.inr ⟨_, _, rfl⟩
        · exact Or.inr ⟨_, _, rfl⟩
        · exact Or.inr ⟨_, _, rfl⟩
        · exact Or.inr ⟨_, _, rfl⟩
        · exact Or.inr ⟨_, _, rfl⟩
        · exact Or.inl ⟨_, _, _, rfl⟩
  · cases x with
    | mk t a c =>
      intro ⟨ha, ht⟩
      dsimp at ha ht
      subst ha
      subst ht
      cases c <;> rfl

/-- Garante que, para qualquer entrada `FatoTransicao`, `aplicar regrasTransicao` nunca entra em `.conflito`.
Não garante ausência de antinomias em dispositivos fora de `regrasTransicao` (como regimes específicos ou normas infralegais). -/
theorem tabela_transicao_nunca_conflita (x : FatoTransicao) :
    semConflito (aplicar regrasTransicao x) := by
  have h := tabela_transicao_fecha_todo_ano x
  intro rs hconfl
  by_cases hfora : x.ano < 2026 ∨ 2028 < x.ano
  · rw [h.2.2 hfora] at hconfl
    cases hconfl
  · by_cases hmun : x.ano = 2026 ∧ x.tributo = .ibsMunicipal
    · rw [h.2.1 hmun] at hconfl
      cases hconfl
    · have hdom : noDominioTransicao x := by
        cases ht : x.tributo
        · by_cases h26 : x.ano = 2026
          · exact Or.inl ⟨h26, by rw [ht]; decide⟩
          · exact Or.inr (by omega)
        · have hne26 : x.ano ≠ 2026 := fun h26 => hmun ⟨h26, ht⟩
          exact Or.inr (by omega)
        · by_cases h26 : x.ano = 2026
          · exact Or.inl ⟨h26, by rw [ht]; decide⟩
          · exact Or.inr (by omega)
      rcases h.1 hdom with ⟨_, _, _, heq⟩ | ⟨_, _, heq⟩ <;> rw [heq] at hconfl <;> cases hconfl

def fonteADCT125Par1e2 : Fonte :=
  ⟨"federal/br-federal-emenda-constitucional-2023-12-20-132.md", "art. 2º (ADCT, art. 125, §§ 1º e 2º)", 601, 603⟩

def fonteADCT125Par4 : Fonte :=
  ⟨"federal/br-federal-emenda-constitucional-2023-12-20-132.md", "art. 2º (ADCT, art. 125, § 4º)", 611, 611⟩

def fonteADCT126IncI : Fonte :=
  ⟨"federal/br-federal-emenda-constitucional-2023-12-20-132.md", "art. 2º (ADCT, art. 126, I, a)", 613, 617⟩

def fonteADCT126IncII : Fonte :=
  ⟨"federal/br-federal-emenda-constitucional-2023-12-20-132.md", "art. 2º (ADCT, art. 126, II)", 621, 621⟩

def fonteADCT126IncIIIa : Fonte :=
  ⟨"federal/br-federal-emenda-constitucional-2023-12-20-132.md", "art. 2º (ADCT, art. 126, III, a)", 623, 625⟩

def fonteADCT130IncI : Fonte :=
  ⟨"federal/br-federal-emenda-constitucional-2023-12-20-132.md", "art. 2º (ADCT, art. 130, caput e I)", 651, 655⟩

def fonteLC214Art348IncIeII : Fonte :=
  ⟨"federal/br-federal-lei-complementar-2025-01-16-214.md", "art. 348, I e II", 5453, 5461⟩

def fonteLC214Art348IncIIIb : Fonte :=
  ⟨"federal/br-federal-lei-complementar-2025-01-16-214.md", "art. 348, III, b", 5463, 5467⟩

def fonteLC214Art348IncIIIc : Fonte :=
  ⟨"federal/br-federal-lei-complementar-2025-01-16-214.md", "art. 348, III, c", 5463, 5469⟩

def fonteLC214Art348Par1e2 : Fonte :=
  ⟨"federal/br-federal-lei-complementar-2025-01-16-214.md", "art. 348, §§ 1º e 2º", 5471, 5473⟩

def fonteLC214Art349IncI : Fonte :=
  ⟨"federal/br-federal-lei-complementar-2025-01-16-214.md", "art. 349, I", 5483, 5485⟩

def fonteLC214Art454 : Fonte :=
  ⟨"federal/br-federal-lei-complementar-2025-01-16-214.md", "art. 454, caput, I, II e §§ 2º e 3º", 7193, 7207⟩

def fonteLC214Art542 : Fonte :=
  ⟨"federal/br-federal-lei-complementar-2025-01-16-214.md", "art. 542, caput, I e III", 8871, 8881⟩

def fonteLC214Art544IncIII : Fonte :=
  ⟨"federal/br-federal-lei-complementar-2025-01-16-214.md", "art. 544, caput e III", 9367, 9373⟩

def avaliarAliquotaSegura (rRefCBS : Nat) : Aliquota → Except String Nat
  | .fixa c => .ok c
  | .referenciaMenos c =>
    if rRefCBS < c then
      .error s!"aliquota de referencia ({rRefCBS} bps) inferior a reducao legal ({c} bps)"
    else
      .ok (rRefCBS - c)

def extrairAliquotaComFontes (rRefCBS : Nat) (j : Juizo Aliquota) : Except String (Nat × List Fonte) :=
  match j with
  | .vazio => .ok (0, [])
  | .unico a _ f => do
    let v ← avaliarAliquotaSegura rRefCBS a
    pure (v, [f])
  | .confluencia a rs => do
    let v ← avaliarAliquotaSegura rRefCBS a
    pure (v, rs.map Prod.snd)
  | .conflito _ => .error "conflito normativo em regrasTransicao"

def calcularImpostoCentavos (receitaCentavos aliquotaBps : Nat) : Nat :=
  (receitaCentavos * aliquotaBps) / 10000

def deduplicarFontes : List Fonte → List Fonte
  | [] => []
  | f :: fs =>
    let resto := deduplicarFontes fs
    if resto.any (fun g => g == f) then resto else f :: resto

structure CenarioEmpresa where
  id : String
  descricao : String
  setorExemplo : String
  receitaAnualCentavosExemplo : Nat
  optanteSimples : Bool
  cumpreObrigacoesAcessorias2026 : Bool
  combustivelRegimeEspecifico : Bool
  produtoComIndustrializacaoIncentivadaZFM : Bool
  aliquotaReferenciaCBS : Nat
  aliquotaPisCofins2026 : Nat
  aliquotaIpi2026 : Nat

structure ResumoAnual where
  ano : Int
  aliquotaIbsEstadualBps : Nat
  aliquotaIbsMunicipalBps : Nat
  aliquotaCbsBps : Nat
  aliquotaIbsCbsNominalBps : Nat
  aliquotaIbsCbsRecolhidaBps : Nat
  aliquotaCompensadaPisCofinsBps : Nat
  aliquotaExcedenteArt348IncIIBps : Nat
  aliquotaPisCofinsBrutaBps : Nat
  aliquotaPisCofinsLiquidaBps : Nat
  aliquotaIpiBps : Nat
  aliquotaTotalEfetivaBps : Nat
  valorIbsCbsNominalCentavos : Nat
  valorIbsCbsRecolhidoCentavos : Nat
  valorCompensadoPisCofinsCentavos : Nat
  valorExcedenteArt348IncIICentavos : Nat
  valorPisCofinsLiquidoCentavos : Nat
  valorIpiCentavos : Nat
  valorTotalEfetivoCentavos : Nat
  dispensadoIbsCbs : Bool
  fontes : List Fonte

structure ResultadoCenario where
  cenario : CenarioEmpresa
  ano2026 : ResumoAnual
  ano2027 : ResumoAnual
  diferencaIbsCbsNominalCentavos : Int
  diferencaTotalEfetivoCentavos : Int
  direcaoIbsCbsNominal : String
  direcaoTotalEfetivo : String
  fontes : List Fonte

def direcaoDiferenca (d : Int) : String :=
  if d > 0 then "mais" else if d < 0 then "menos" else "igual"

def resumoAno2026 (c : CenarioEmpresa) : Except String ResumoAnual := do
  if c.combustivelRegimeEspecifico then
    throw s!"fora do escopo: combustiveis em regime especifico excluidos da aliquota-teste de 2026 ({fonteLC214Art348IncIIIb.dispositivo})"
  let (ibsEstRaw, fEst) ← extrairAliquotaComFontes c.aliquotaReferenciaCBS
    (aplicar regrasTransicao ⟨.ibsEstadual, 2026, false⟩)
  let (ibsMunRaw, fMun) ← extrairAliquotaComFontes c.aliquotaReferenciaCBS
    (aplicar regrasTransicao ⟨.ibsMunicipal, 2026, false⟩)
  let (cbsRaw, fCbs) ← extrairAliquotaComFontes c.aliquotaReferenciaCBS
    (aplicar regrasTransicao ⟨.cbs, 2026, false⟩)
  let ibsEst := if c.optanteSimples then 0 else ibsEstRaw
  let ibsMun := if c.optanteSimples then 0 else ibsMunRaw
  let cbs := if c.optanteSimples then 0 else cbsRaw
  let nominalBps := ibsEst + ibsMun + cbs
  let dispensado := !c.optanteSimples && c.cumpreObrigacoesAcessorias2026
  let recolhidaBps := if dispensado then 0 else nominalBps
  let compensadaBps := if dispensado then 0 else min recolhidaBps c.aliquotaPisCofins2026
  let excedenteArt348IIBps := if dispensado then 0 else recolhidaBps - compensadaBps
  let pisLiquidaBps := c.aliquotaPisCofins2026 - compensadaBps
  let totalEfetivaBps := recolhidaBps + pisLiquidaBps + c.aliquotaIpi2026
  let fontesRegra :=
    if c.optanteSimples then [fonteLC214Art348IncIIIc]
    else if c.cumpreObrigacoesAcessorias2026 then
      fEst ++ fMun ++ fCbs ++ [fonteADCT125Par4, fonteLC214Art348Par1e2]
    else
      fEst ++ fMun ++ fCbs ++ [fonteADCT125Par1e2, fonteLC214Art348IncIeII]
  pure {
    ano := 2026
    aliquotaIbsEstadualBps := ibsEst
    aliquotaIbsMunicipalBps := ibsMun
    aliquotaCbsBps := cbs
    aliquotaIbsCbsNominalBps := nominalBps
    aliquotaIbsCbsRecolhidaBps := recolhidaBps
    aliquotaCompensadaPisCofinsBps := compensadaBps
    aliquotaExcedenteArt348IncIIBps := excedenteArt348IIBps
    aliquotaPisCofinsBrutaBps := c.aliquotaPisCofins2026
    aliquotaPisCofinsLiquidaBps := pisLiquidaBps
    aliquotaIpiBps := c.aliquotaIpi2026
    aliquotaTotalEfetivaBps := totalEfetivaBps
    valorIbsCbsNominalCentavos := calcularImpostoCentavos c.receitaAnualCentavosExemplo nominalBps
    valorIbsCbsRecolhidoCentavos := calcularImpostoCentavos c.receitaAnualCentavosExemplo recolhidaBps
    valorCompensadoPisCofinsCentavos := calcularImpostoCentavos c.receitaAnualCentavosExemplo compensadaBps
    valorExcedenteArt348IncIICentavos := calcularImpostoCentavos c.receitaAnualCentavosExemplo excedenteArt348IIBps
    valorPisCofinsLiquidoCentavos := calcularImpostoCentavos c.receitaAnualCentavosExemplo pisLiquidaBps
    valorIpiCentavos := calcularImpostoCentavos c.receitaAnualCentavosExemplo c.aliquotaIpi2026
    valorTotalEfetivoCentavos := calcularImpostoCentavos c.receitaAnualCentavosExemplo totalEfetivaBps
    dispensadoIbsCbs := dispensado
    fontes := deduplicarFontes fontesRegra
  }

def resumoAno2027 (c : CenarioEmpresa) : Except String ResumoAnual := do
  if c.optanteSimples then
    throw "fora do escopo: regime proprio do Simples Nacional em 2027 nao modelado"
  if c.combustivelRegimeEspecifico then
    throw "fora do escopo: combustiveis em regime especifico em 2027 nao modelados nos cenarios (LC 214, art. 347)"
  if c.produtoComIndustrializacaoIncentivadaZFM then
    throw s!"fora do escopo: produto com industrializacao incentivada na ZFM depende da TIPI vigente em 31/12/2023, incisos I/II, par. 2 (bens de TIC) e par. 3 (lista do Poder Executivo) ({fonteLC214Art454.dispositivo})"
  let (ibsEst, fEst) ← extrairAliquotaComFontes c.aliquotaReferenciaCBS
    (aplicar regrasTransicao ⟨.ibsEstadual, 2027, false⟩)
  let (ibsMun, fMun) ← extrairAliquotaComFontes c.aliquotaReferenciaCBS
    (aplicar regrasTransicao ⟨.ibsMunicipal, 2027, false⟩)
  let (cbs, fCbs) ← extrairAliquotaComFontes c.aliquotaReferenciaCBS
    (aplicar regrasTransicao ⟨.cbs, 2027, false⟩)
  let nominalBps := ibsEst + ibsMun + cbs
  let fontesRegra :=
    fEst ++ fMun ++ fCbs ++
    [fonteADCT126IncI, fonteADCT126IncII, fonteADCT126IncIIIa, fonteADCT130IncI,
      fonteLC214Art349IncI, fonteLC214Art542, fonteLC214Art544IncIII]
  pure {
    ano := 2027
    aliquotaIbsEstadualBps := ibsEst
    aliquotaIbsMunicipalBps := ibsMun
    aliquotaCbsBps := cbs
    aliquotaIbsCbsNominalBps := nominalBps
    aliquotaIbsCbsRecolhidaBps := nominalBps
    aliquotaCompensadaPisCofinsBps := 0
    aliquotaExcedenteArt348IncIIBps := 0
    aliquotaPisCofinsBrutaBps := 0
    aliquotaPisCofinsLiquidaBps := 0
    aliquotaIpiBps := 0
    aliquotaTotalEfetivaBps := nominalBps
    valorIbsCbsNominalCentavos := calcularImpostoCentavos c.receitaAnualCentavosExemplo nominalBps
    valorIbsCbsRecolhidoCentavos := calcularImpostoCentavos c.receitaAnualCentavosExemplo nominalBps
    valorCompensadoPisCofinsCentavos := 0
    valorExcedenteArt348IncIICentavos := 0
    valorPisCofinsLiquidoCentavos := 0
    valorIpiCentavos := 0
    valorTotalEfetivoCentavos := calcularImpostoCentavos c.receitaAnualCentavosExemplo nominalBps
    dispensadoIbsCbs := false
    fontes := deduplicarFontes fontesRegra
  }

def cenarioEmpresaNova2026vs2027 (c : CenarioEmpresa) : Except String ResultadoCenario := do
  let r26 ← resumoAno2026 c
  let r27 ← resumoAno2027 c
  let dNom : Int := (r27.valorIbsCbsNominalCentavos : Int) - (r26.valorIbsCbsNominalCentavos : Int)
  let dEf : Int := (r27.valorTotalEfetivoCentavos : Int) - (r26.valorTotalEfetivoCentavos : Int)
  pure {
    cenario := c
    ano2026 := r26
    ano2027 := r27
    diferencaIbsCbsNominalCentavos := dNom
    diferencaTotalEfetivoCentavos := dEf
    direcaoIbsCbsNominal := direcaoDiferenca dNom
    direcaoTotalEfetivo := direcaoDiferenca dEf
    fontes := deduplicarFontes (r26.fontes ++ r27.fontes)
  }

private theorem transicao_2026_ibsEst (r : Nat) :
    ∃ fs, extrairAliquotaComFontes r (aplicar regrasTransicao ⟨.ibsEstadual, 2026, false⟩) = .ok (10, fs) :=
  ⟨_, rfl⟩

private theorem transicao_2026_ibsMun (r : Nat) :
    extrairAliquotaComFontes r (aplicar regrasTransicao ⟨.ibsMunicipal, 2026, false⟩) = .ok (0, []) := rfl

private theorem transicao_2026_cbs (r : Nat) :
    ∃ fs, extrairAliquotaComFontes r (aplicar regrasTransicao ⟨.cbs, 2026, false⟩) = .ok (90, fs) :=
  ⟨_, rfl⟩

private theorem transicao_2027_ibsEst (r : Nat) :
    ∃ fs, extrairAliquotaComFontes r (aplicar regrasTransicao ⟨.ibsEstadual, 2027, false⟩) = .ok (5, fs) :=
  ⟨_, rfl⟩

private theorem transicao_2027_ibsMun (r : Nat) :
    ∃ fs, extrairAliquotaComFontes r (aplicar regrasTransicao ⟨.ibsMunicipal, 2027, false⟩) = .ok (5, fs) :=
  ⟨_, rfl⟩

private theorem aplicar_cbs_2027 :
    ∃ rs, aplicar regrasTransicao ⟨.cbs, 2027, false⟩ = .confluencia (.referenciaMenos 10) rs :=
  ⟨_, rfl⟩

private theorem transicao_2027_cbs_ok (r : Nat) (hr : r ≥ 10) :
    ∃ fs, extrairAliquotaComFontes r (aplicar regrasTransicao ⟨.cbs, 2027, false⟩) = .ok (r - 10, fs) := by
  rcases aplicar_cbs_2027 with ⟨rs, hrs⟩
  rw [hrs]
  have hlt : ¬ r < 10 := by omega
  refine ⟨rs.map Prod.snd, ?_⟩
  simp [extrairAliquotaComFontes, avaliarAliquotaSegura, Functor.map, Except.map, hlt]

private theorem transicao_2027_cbs_err (r : Nat) (hr : r < 10) :
    ∃ msg, extrairAliquotaComFontes r (aplicar regrasTransicao ⟨.cbs, 2027, false⟩) = .error msg := by
  rcases aplicar_cbs_2027 with ⟨rs, hrs⟩
  rw [hrs]
  simp only [extrairAliquotaComFontes, avaliarAliquotaSegura, hr, ↓reduceIte]
  exact ⟨_, rfl⟩

private theorem div10000_mono (rec a b : Nat) (h : a ≤ b) :
    (rec * a) / 10000 ≤ (rec * b) / 10000 := by
  apply Nat.div_le_div_right
  exact Nat.mul_le_mul_left rec h

private theorem div10000_strict (rec a b : Nat) (hrec : rec ≥ 10000) (h : a < b) :
    (rec * a) / 10000 < (rec * b) / 10000 := by
  have h1 : rec * a + 10000 ≤ rec * b := by
    have hstep : rec * (a + 1) ≤ rec * b := Nat.mul_le_mul_left rec h
    rw [Nat.mul_succ] at hstep
    omega
  have h2 : (rec * a + 10000) / 10000 ≤ (rec * b) / 10000 := Nat.div_le_div_right h1
  omega

/-- Garante que o avaliador `cenarioEmpresaNova2026vs2027` recusa explicitamente (`.error`) qualquer cenário fora do escopo modelado: optante pelo Simples Nacional (sem modelo próprio para 2027), combustíveis em regime específico (excluídos em 2026 pelo art. 348, III, "b" da LC 214), produto com industrialização incentivada na ZFM (sujeito aos critérios e lista do Executivo da LC 214, art. 454, caput, I, II e §§ 2º e 3º) ou `aliquotaReferenciaCBS < 10` bps (que impediria a redução legal de 0,10 p.p. em 2027 sem saturação).
Não garante que todos os cenários aceitos reflitam regimes diferenciados, créditos ou alíquotas reais. -/
theorem cenario_rejeita_fora_do_escopo (c : CenarioEmpresa)
    (h : c.optanteSimples = true ∨ c.combustivelRegimeEspecifico = true ∨
      c.produtoComIndustrializacaoIncentivadaZFM = true ∨ c.aliquotaReferenciaCBS < 10) :
    ∃ msg, cenarioEmpresaNova2026vs2027 c = .error msg := by
  cases c with
  | mk id desc setor rec simp obrig comb zfm r pis ipi =>
    dsimp at h
    rcases h with rfl | rfl | rfl | hr
    · cases comb
      · rcases transicao_2026_ibsEst r with ⟨f1, h1⟩
        rcases transicao_2026_cbs r with ⟨f3, h3⟩
        simp only [cenarioEmpresaNova2026vs2027, resumoAno2026, resumoAno2027,
          h1, transicao_2026_ibsMun, h3, bind, Except.bind, pure, Except.pure, throw, throwThe,
          MonadExceptOf.throw, Bool.false_eq_true, ↓reduceIte]
        exact ⟨_, rfl⟩
      · simp only [cenarioEmpresaNova2026vs2027, resumoAno2026, bind, Except.bind, throw, throwThe,
          MonadExceptOf.throw, ↓reduceIte]
        exact ⟨_, rfl⟩
    · simp only [cenarioEmpresaNova2026vs2027, resumoAno2026, bind, Except.bind, throw, throwThe,
        MonadExceptOf.throw, ↓reduceIte]
      exact ⟨_, rfl⟩
    · cases comb
      · rcases transicao_2026_ibsEst r with ⟨f1, h1⟩
        rcases transicao_2026_cbs r with ⟨f3, h3⟩
        cases simp
        · simp only [cenarioEmpresaNova2026vs2027, resumoAno2026, resumoAno2027,
            h1, transicao_2026_ibsMun, h3, bind, Except.bind, pure, Except.pure, throw, throwThe,
            MonadExceptOf.throw, Bool.false_eq_true, ↓reduceIte]
          exact ⟨_, rfl⟩
        · simp only [cenarioEmpresaNova2026vs2027, resumoAno2026, resumoAno2027,
            h1, transicao_2026_ibsMun, h3, bind, Except.bind, pure, Except.pure, throw, throwThe,
            MonadExceptOf.throw, Bool.false_eq_true, ↓reduceIte]
          exact ⟨_, rfl⟩
      · simp only [cenarioEmpresaNova2026vs2027, resumoAno2026, bind, Except.bind, throw, throwThe,
          MonadExceptOf.throw, ↓reduceIte]
        exact ⟨_, rfl⟩
    · cases comb
      · cases simp
        · cases zfm
          · rcases transicao_2026_ibsEst r with ⟨f1, h1⟩
            rcases transicao_2026_cbs r with ⟨f3, h3⟩
            rcases transicao_2027_ibsEst r with ⟨g1, hg1⟩
            rcases transicao_2027_ibsMun r with ⟨g2, hg2⟩
            rcases transicao_2027_cbs_err r hr with ⟨msg, hg3⟩
            simp only [cenarioEmpresaNova2026vs2027, resumoAno2026, resumoAno2027,
              h1, transicao_2026_ibsMun, h3, hg1, hg2, hg3, bind, Except.bind, pure, Except.pure,
              Bool.false_eq_true, ↓reduceIte]
            exact ⟨msg, rfl⟩
          · rcases transicao_2026_ibsEst r with ⟨f1, h1⟩
            rcases transicao_2026_cbs r with ⟨f3, h3⟩
            simp only [cenarioEmpresaNova2026vs2027, resumoAno2026, resumoAno2027,
              h1, transicao_2026_ibsMun, h3, bind, Except.bind, pure, Except.pure, throw, throwThe,
              MonadExceptOf.throw, Bool.false_eq_true, ↓reduceIte]
            exact ⟨_, rfl⟩
        · rcases transicao_2026_ibsEst r with ⟨f1, h1⟩
          rcases transicao_2026_cbs r with ⟨f3, h3⟩
          simp only [cenarioEmpresaNova2026vs2027, resumoAno2026, resumoAno2027,
            h1, transicao_2026_ibsMun, h3, bind, Except.bind, pure, Except.pure, throw, throwThe,
            MonadExceptOf.throw, Bool.false_eq_true, ↓reduceIte]
          exact ⟨_, rfl⟩
      · simp only [cenarioEmpresaNova2026vs2027, resumoAno2026, bind, Except.bind, throw, throwThe,
          MonadExceptOf.throw, ↓reduceIte]
        exact ⟨_, rfl⟩

/-- Garante a consistência do modelo de 2026 sob dispensa por obrigações acessórias (ADCT, art. 125, § 4º; LC 214, art. 348, §§ 1º e 2º) ou compensação obrigatória no mesmo período com débito suficiente de PIS/Cofins (`aliquotaPisCofins2026 ≥ 100` bps = 1,00%, ADCT, art. 125, § 1º; LC 214, art. 348, I): nos dois casos, `aliquotaExcedenteArt348IncIIBps = 0` e `aliquotaTotalEfetivaBps = aliquotaPisCofins2026 + aliquotaIpi2026`.
Esta neutralidade vale por construção do modelo sob a hipótese explícita `cumpreObrigacoesAcessorias2026 = true ∨ aliquotaPisCofins2026 ≥ 100`; não assume nem prova a compensação facultativa com outros tributos nem o ressarcimento mediante requerimento do art. 125, § 2º / art. 348, II (quando PIS/Cofins < 1,00% sem dispensa, `aliquotaExcedenteArt348IncIIBps > 0`), nem garante neutralidade de fluxo de caixa ou custos de conformidade. -/
theorem ano_teste_2026_neutro_apos_dispensa_ou_compensacao
    (c : CenarioEmpresa)
    (hSimples : c.optanteSimples = false)
    (hComb : c.combustivelRegimeEspecifico = false)
    (hNeutro : c.cumpreObrigacoesAcessorias2026 = true ∨ c.aliquotaPisCofins2026 ≥ 100) :
    ∃ r26, resumoAno2026 c = .ok r26 ∧
      r26.aliquotaIbsCbsNominalBps = 100 ∧
      r26.aliquotaExcedenteArt348IncIIBps = 0 ∧
      r26.aliquotaTotalEfetivaBps = c.aliquotaPisCofins2026 + c.aliquotaIpi2026 ∧
      (c.cumpreObrigacoesAcessorias2026 = true →
        r26.dispensadoIbsCbs = true ∧
        r26.aliquotaIbsCbsRecolhidaBps = 0 ∧
        r26.aliquotaPisCofinsLiquidaBps = c.aliquotaPisCofins2026) ∧
      (c.cumpreObrigacoesAcessorias2026 = false →
        r26.dispensadoIbsCbs = false ∧
        r26.aliquotaIbsCbsRecolhidaBps = 100 ∧
        r26.aliquotaCompensadaPisCofinsBps = 100 ∧
        r26.aliquotaPisCofinsLiquidaBps = c.aliquotaPisCofins2026 - 100) := by
  cases c with
  | mk id desc setor rec simp obrig comb zfm r pis ipi =>
    dsimp at hSimples hComb hNeutro
    subst hSimples
    subst hComb
    rcases transicao_2026_ibsEst r with ⟨f1, h1⟩
    rcases transicao_2026_cbs r with ⟨f3, h3⟩
    simp only [resumoAno2026, h1, transicao_2026_ibsMun, h3, bind, Except.bind, pure, Except.pure,
      Bool.false_eq_true, ↓reduceIte]
    cases obrig
    · have hpis : pis ≥ 100 := by
        rcases hNeutro with hfalse | hge
        · cases hfalse
        · exact hge
      refine ⟨_, rfl, rfl, ?_, ?_, ?_, ?_⟩
      · simp; omega
      · simp; omega
      · intro hf; cases hf
      · intro _
        simp
        omega
    · refine ⟨_, rfl, rfl, ?_, ?_, ?_, ?_⟩
      · simp
      · simp
      · intro _
        simp
      · intro hf; cases hf

/-- Garante que, para empresa fora do Simples e de combustíveis, cujo produto não tenha industrialização incentivada na ZFM e com `aliquotaReferenciaCBS ≥ 10` bps, a soma nominal IBS+CBS passa de 1,00% em 2026 para exatamente `aliquotaReferenciaCBS` em 2027 (`0,05% + 0,05% + (r - 0,10%)`), com sinal fraco da diferença em centavos para qualquer receita e sinal estrito (`> 0` / `< 0`) quando `receitaAnualCentavosExemplo ≥ 10000` (R$ 100,00).
Não garante valor da alíquota de referência `r` (ainda a fixar por resolução do Senado) nem inclui ICMS, ISS, créditos ou regimes diferenciados. -/
theorem cenario_empresa_nova_ibs_cbs_2026_vs_2027_universal
    (c : CenarioEmpresa)
    (hSimples : c.optanteSimples = false)
    (hComb : c.combustivelRegimeEspecifico = false)
    (hZfm : c.produtoComIndustrializacaoIncentivadaZFM = false)
    (hr : c.aliquotaReferenciaCBS ≥ 10) :
    ∃ res, cenarioEmpresaNova2026vs2027 c = .ok res ∧
      res.ano2026.aliquotaIbsCbsNominalBps = 100 ∧
      res.ano2027.aliquotaIbsCbsNominalBps = c.aliquotaReferenciaCBS ∧
      res.ano2026.valorIbsCbsNominalCentavos = (c.receitaAnualCentavosExemplo * 100) / 10000 ∧
      res.ano2027.valorIbsCbsNominalCentavos = (c.receitaAnualCentavosExemplo * c.aliquotaReferenciaCBS) / 10000 ∧
      (c.aliquotaReferenciaCBS > 100 →
        res.ano2027.aliquotaIbsCbsNominalBps > res.ano2026.aliquotaIbsCbsNominalBps ∧
        res.diferencaIbsCbsNominalCentavos ≥ 0 ∧
        (c.receitaAnualCentavosExemplo ≥ 10000 → res.diferencaIbsCbsNominalCentavos > 0)) ∧
      (c.aliquotaReferenciaCBS = 100 → res.diferencaIbsCbsNominalCentavos = 0) ∧
      (c.aliquotaReferenciaCBS < 100 →
        res.ano2027.aliquotaIbsCbsNominalBps < res.ano2026.aliquotaIbsCbsNominalBps ∧
        res.diferencaIbsCbsNominalCentavos ≤ 0 ∧
        (c.receitaAnualCentavosExemplo ≥ 10000 → res.diferencaIbsCbsNominalCentavos < 0)) := by
  cases c with
  | mk id desc setor rec simp obrig comb zfm r pis ipi =>
    dsimp at hSimples hComb hZfm hr
    subst hSimples
    subst hComb
    subst hZfm
    rcases transicao_2026_ibsEst r with ⟨f1, h1⟩
    rcases transicao_2026_cbs r with ⟨f3, h3⟩
    rcases transicao_2027_ibsEst r with ⟨g1, hg1⟩
    rcases transicao_2027_ibsMun r with ⟨g2, hg2⟩
    rcases transicao_2027_cbs_ok r hr with ⟨g3, hg3⟩
    have hsum : 5 + 5 + (r - 10) = r := by omega
    simp only [cenarioEmpresaNova2026vs2027, resumoAno2026, resumoAno2027,
      h1, transicao_2026_ibsMun, h3, hg1, hg2, hg3, bind, Except.bind, pure, Except.pure,
      Bool.false_eq_true, ↓reduceIte]
    refine ⟨_, rfl, rfl, ?_, rfl, ?_, ?_, ?_, ?_⟩
    · simpa using hsum
    · simp [calcularImpostoCentavos, hsum]
    · intro hgt
      refine ⟨by dsimp; omega, ?_, ?_⟩
      · have hm := div10000_mono rec 100 r (by omega)
        simp [calcularImpostoCentavos, hsum]
        omega
      · intro hrec
        have hs := div10000_strict rec 100 r hrec hgt
        simp [calcularImpostoCentavos, hsum]
        omega
    · intro heq
      subst heq
      simp [calcularImpostoCentavos]
    · intro hlt
      refine ⟨by dsimp; omega, ?_, ?_⟩
      · have hm := div10000_mono rec r 100 (by omega)
        simp [calcularImpostoCentavos, hsum]
        omega
      · intro hrec
        have hs := div10000_strict rec r 100 hrec hlt
        simp [calcularImpostoCentavos, hsum]
        omega

/-- Garante que, para empresa fora do Simples e de combustíveis, cujo produto não tenha industrialização incentivada na ZFM, com `aliquotaReferenciaCBS ≥ 10` bps e sob dispensa em 2026 ou PIS/Cofins `≥ 1,00%` (compensação obrigatória no mesmo período, art. 348, I), a carga efetiva modelada passa de `aliquotaPisCofins2026 + aliquotaIpi2026` em 2026 para `aliquotaReferenciaCBS` em 2027 (PIS/Cofins extinto e IPI zerado), acompanhando fracamente o sinal em centavos para qualquer receita e estritamente (`> 0` / `< 0`) quando `receitaAnualCentavosExemplo ≥ 10000` (R$ 100,00).
Não garante alíquotas reais (recebidas como parâmetros externos) nem cobre ICMS, ISS, Imposto Seletivo, créditos da não cumulatividade, produtos com industrialização incentivada na ZFM ou compensação/ressarcimento facultativos do art. 348, II. -/
theorem cenario_empresa_nova_carga_efetiva_2026_vs_2027_universal
    (c : CenarioEmpresa)
    (hSimples : c.optanteSimples = false)
    (hComb : c.combustivelRegimeEspecifico = false)
    (hZfm : c.produtoComIndustrializacaoIncentivadaZFM = false)
    (hNeutro : c.cumpreObrigacoesAcessorias2026 = true ∨ c.aliquotaPisCofins2026 ≥ 100)
    (hr : c.aliquotaReferenciaCBS ≥ 10) :
    let carga2026 := c.aliquotaPisCofins2026 + c.aliquotaIpi2026
    ∃ res, cenarioEmpresaNova2026vs2027 c = .ok res ∧
      res.ano2026.aliquotaTotalEfetivaBps = carga2026 ∧
      res.ano2027.aliquotaPisCofinsLiquidaBps = 0 ∧
      res.ano2027.aliquotaIpiBps = 0 ∧
      res.ano2027.aliquotaTotalEfetivaBps = c.aliquotaReferenciaCBS ∧
      (c.aliquotaReferenciaCBS > carga2026 →
        res.ano2027.aliquotaTotalEfetivaBps > res.ano2026.aliquotaTotalEfetivaBps ∧
        res.diferencaTotalEfetivoCentavos ≥ 0 ∧
        (c.receitaAnualCentavosExemplo ≥ 10000 → res.diferencaTotalEfetivoCentavos > 0)) ∧
      (c.aliquotaReferenciaCBS = carga2026 → res.diferencaTotalEfetivoCentavos = 0) ∧
      (c.aliquotaReferenciaCBS < carga2026 →
        res.ano2027.aliquotaTotalEfetivaBps < res.ano2026.aliquotaTotalEfetivaBps ∧
        res.diferencaTotalEfetivoCentavos ≤ 0 ∧
        (c.receitaAnualCentavosExemplo ≥ 10000 → res.diferencaTotalEfetivoCentavos < 0)) := by
  cases c with
  | mk id desc setor rec simp obrig comb zfm r pis ipi =>
    dsimp at hSimples hComb hZfm hNeutro hr
    subst hSimples
    subst hComb
    subst hZfm
    rcases transicao_2026_ibsEst r with ⟨f1, h1⟩
    rcases transicao_2026_cbs r with ⟨f3, h3⟩
    rcases transicao_2027_ibsEst r with ⟨g1, hg1⟩
    rcases transicao_2027_ibsMun r with ⟨g2, hg2⟩
    rcases transicao_2027_cbs_ok r hr with ⟨g3, hg3⟩
    have hsum : 5 + 5 + (r - 10) = r := by omega
    cases obrig
    · have hpis : pis ≥ 100 := by
        rcases hNeutro with hfalse | hge
        · cases hfalse
        · exact hge
      have hcomp : 100 + (pis - min 100 pis) + ipi = pis + ipi := by omega
      simp only [cenarioEmpresaNova2026vs2027, resumoAno2026, resumoAno2027,
        h1, transicao_2026_ibsMun, h3, hg1, hg2, hg3, bind, Except.bind, pure, Except.pure,
        Bool.not_false, Bool.true_and, Bool.false_eq_true, ↓reduceIte]
      refine ⟨_, rfl, ?_, rfl, rfl, ?_, ?_, ?_, ?_⟩
      · simpa using hcomp
      · simpa using hsum
      · intro hgt
        refine ⟨by dsimp; omega, ?_, ?_⟩
        · have hm := div10000_mono rec (pis + ipi) r (by omega)
          simp only [calcularImpostoCentavos]
          rw [show 10 + 0 + 90 = 100 from rfl, hcomp, hsum]
          omega
        · intro hrec
          have hs := div10000_strict rec (pis + ipi) r hrec hgt
          simp only [calcularImpostoCentavos]
          rw [show 10 + 0 + 90 = 100 from rfl, hcomp, hsum]
          omega
      · intro heq
        simp only [calcularImpostoCentavos]
        rw [show 10 + 0 + 90 = 100 from rfl, hcomp, hsum, heq]
        omega
      · intro hlt
        refine ⟨by dsimp; omega, ?_, ?_⟩
        · have hm := div10000_mono rec r (pis + ipi) (by omega)
          simp only [calcularImpostoCentavos]
          rw [show 10 + 0 + 90 = 100 from rfl, hcomp, hsum]
          omega
        · intro hrec
          have hs := div10000_strict rec r (pis + ipi) hrec hlt
          simp only [calcularImpostoCentavos]
          rw [show 10 + 0 + 90 = 100 from rfl, hcomp, hsum]
          omega
    · simp only [cenarioEmpresaNova2026vs2027, resumoAno2026, resumoAno2027,
        h1, transicao_2026_ibsMun, h3, hg1, hg2, hg3, bind, Except.bind, pure, Except.pure,
        Bool.not_false, Bool.true_and, Bool.false_eq_true, ↓reduceIte]
      refine ⟨_, rfl, ?_, rfl, rfl, ?_, ?_, ?_, ?_⟩
      · simp
      · simpa using hsum
      · intro hgt
        refine ⟨by dsimp; omega, ?_, ?_⟩
        · have hm := div10000_mono rec (pis + ipi) r (by omega)
          simp only [calcularImpostoCentavos]
          rw [show 0 + (pis - 0) + ipi = pis + ipi by omega, hsum]
          omega
        · intro hrec
          have hs := div10000_strict rec (pis + ipi) r hrec hgt
          simp only [calcularImpostoCentavos]
          rw [show 0 + (pis - 0) + ipi = pis + ipi by omega, hsum]
          omega
      · intro heq
        simp only [calcularImpostoCentavos]
        rw [show 0 + (pis - 0) + ipi = pis + ipi by omega, hsum, heq]
        omega
      · intro hlt
        refine ⟨by dsimp; omega, ?_, ?_⟩
        · have hm := div10000_mono rec r (pis + ipi) (by omega)
          simp only [calcularImpostoCentavos]
          rw [show 0 + (pis - 0) + ipi = pis + ipi by omega, hsum]
          omega
        · intro hrec
          have hs := div10000_strict rec r (pis + ipi) hrec hlt
          simp only [calcularImpostoCentavos]
          rw [show 0 + (pis - 0) + ipi = pis + ipi by omega, hsum]
          omega

/-- Garante que, em 2026, contribuinte optante pelo Simples Nacional (fora do regime específico de combustíveis) tem IBS e CBS zerados conforme art. 348, III, "c" da LC 214, enquanto o ano de 2027 é explicitamente recusado como fora do escopo.
Não garante tributação pelo DAS (LC 123) nem opção pelo recolhimento regular de IBS/CBS a partir de 2027. -/
theorem cenario_simples_nacional_2026_isento_ibs_cbs
    (c : CenarioEmpresa)
    (hSimples : c.optanteSimples = true)
    (hComb : c.combustivelRegimeEspecifico = false) :
    (∃ r26, resumoAno2026 c = .ok r26 ∧
      r26.aliquotaIbsCbsNominalBps = 0 ∧
      r26.aliquotaIbsCbsRecolhidaBps = 0 ∧
      r26.valorIbsCbsRecolhidoCentavos = 0) ∧
    (∃ msg, resumoAno2027 c = .error msg) := by
  cases c with
  | mk id desc setor rec simp obrig comb zfm r pis ipi =>
    dsimp at hSimples hComb
    subst hSimples
    subst hComb
    rcases transicao_2026_ibsEst r with ⟨f1, h1⟩
    rcases transicao_2026_cbs r with ⟨f3, h3⟩
    constructor
    · simp only [resumoAno2026, h1, transicao_2026_ibsMun, h3, bind, Except.bind, pure, Except.pure,
        Bool.false_eq_true, ↓reduceIte]
      exact ⟨_, rfl, rfl, rfl, by simp [calcularImpostoCentavos]⟩
    · simp only [resumoAno2027, throw, throwThe, MonadExceptOf.throw, ↓reduceIte]
      exact ⟨_, rfl⟩

def cenariosExemplo : List CenarioEmpresa := [
  {
    id := "empresa-nova-servicos-r-menor-que-pis-cofins"
    descricao := "Empresa nova (servicos, regime regular, obrigacoes acessorias em dia em 2026) com parametro de exemplo r_CBS = 8,00% abaixo de PIS/Cofins de exemplo 9,25%"
    setorExemplo := "servicos (exemplo)"
    receitaAnualCentavosExemplo := 100000000
    optanteSimples := false
    cumpreObrigacoesAcessorias2026 := true
    combustivelRegimeEspecifico := false
    produtoComIndustrializacaoIncentivadaZFM := false
    aliquotaReferenciaCBS := 800
    aliquotaPisCofins2026 := 925
    aliquotaIpi2026 := 0
  },
  {
    id := "empresa-nova-servicos-r-igual-a-pis-cofins"
    descricao := "Empresa nova (servicos, regime regular, obrigacoes acessorias em dia em 2026) no ponto de equilibrio de exemplo r_CBS = PIS/Cofins = 9,25%"
    setorExemplo := "servicos (exemplo)"
    receitaAnualCentavosExemplo := 100000000
    optanteSimples := false
    cumpreObrigacoesAcessorias2026 := true
    combustivelRegimeEspecifico := false
    produtoComIndustrializacaoIncentivadaZFM := false
    aliquotaReferenciaCBS := 925
    aliquotaPisCofins2026 := 925
    aliquotaIpi2026 := 0
  },
  {
    id := "empresa-nova-servicos-r-maior-que-pis-cofins"
    descricao := "Empresa nova (servicos, regime regular, obrigacoes acessorias em dia em 2026) com parametro de exemplo r_CBS = 10,00% acima de PIS/Cofins de exemplo 3,65%"
    setorExemplo := "servicos (exemplo)"
    receitaAnualCentavosExemplo := 100000000
    optanteSimples := false
    cumpreObrigacoesAcessorias2026 := true
    combustivelRegimeEspecifico := false
    produtoComIndustrializacaoIncentivadaZFM := false
    aliquotaReferenciaCBS := 1000
    aliquotaPisCofins2026 := 365
    aliquotaIpi2026 := 0
  },
  {
    id := "empresa-nova-industria-produto-sem-zfm-ipi-zerado-2027"
    descricao := "Empresa nova industrial com produto sem industrializacao incentivada na ZFM (regime regular, obrigacoes acessorias em dia em 2026) com parametros de exemplo r_CBS = 9,00%, PIS/Cofins = 9,25% e IPI = 5,00% zerado em 2027"
    setorExemplo := "industria - produto sem industrializacao incentivada na ZFM (exemplo)"
    receitaAnualCentavosExemplo := 100000000
    optanteSimples := false
    cumpreObrigacoesAcessorias2026 := true
    combustivelRegimeEspecifico := false
    produtoComIndustrializacaoIncentivadaZFM := false
    aliquotaReferenciaCBS := 900
    aliquotaPisCofins2026 := 925
    aliquotaIpi2026 := 500
  },
  {
    id := "empresa-nova-sem-dispensa-com-compensacao-2026"
    descricao := "Empresa nova (regime regular, sem dispensa em 2026: recolhe 1,00% de IBS+CBS e compensa com PIS/Cofins de exemplo 9,25% no mesmo periodo, contra r_CBS de exemplo 8,50% em 2027)"
    setorExemplo := "comercio (exemplo)"
    receitaAnualCentavosExemplo := 100000000
    optanteSimples := false
    cumpreObrigacoesAcessorias2026 := false
    combustivelRegimeEspecifico := false
    produtoComIndustrializacaoIncentivadaZFM := false
    aliquotaReferenciaCBS := 850
    aliquotaPisCofins2026 := 925
    aliquotaIpi2026 := 0
  }
]

def resultadosCenariosExemplo : Except String (List ResultadoCenario) :=
  cenariosExemplo.mapM cenarioEmpresaNova2026vs2027

#auditar_axiomas

end Formal.CenariosReforma
