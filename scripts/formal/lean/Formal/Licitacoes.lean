import Init.Omega
import Lean.Elab.Tactic.Decide
import Formal.Auditoria
import Formal.Nucleo

namespace Formal.Licitacoes

open Formal.Nucleo

inductive ModalidadeArt28 where
  | pregao
  | concorrencia
  | concurso
  | leilao
  deriving DecidableEq

inductive ObjetoLicitacao where
  | bemComum
  | bemEspecialTIC
  | bemEspecialOutro
  | servicoComum
  | servicoEspecial
  | servicoComumEngenharia
  | obraComumEngenharia
  | obraOuServicoEspecialEngenharia
  | alienacaoBem
  | trabalhoTecnicoArtistico
  deriving DecidableEq

inductive CriterioJulgamentoArt33 where
  | menorPreco
  | maiorDesconto
  | melhorTecnicaOuArtistico
  | tecnicaEPreco
  | maiorLance
  | maiorRetornoEconomico
  deriving DecidableEq

inductive RegimeExecucaoArt46 where
  | naoAplicavel
  | empreitadaPadrao
  | contratacaoIntegrada
  | contratacaoSemiIntegrada
  deriving DecidableEq

structure Licitacao where
  modalidade : ModalidadeArt28
  objeto : ObjetoLicitacao
  criterio : CriterioJulgamentoArt33
  regime : RegimeExecucaoArt46
  deriving DecidableEq

inductive ClausulaArt55 where
  | incIa
  | incIb
  | incIIa
  | incIIb
  | incIIc
  | incIId
  | incIII
  | incIV
  deriving DecidableEq

def todasModalidades : List ModalidadeArt28 :=
  [.pregao, .concorrencia, .concurso, .leilao]

def todosObjetos : List ObjetoLicitacao :=
  [.bemComum, .bemEspecialTIC, .bemEspecialOutro, .servicoComum, .servicoEspecial,
   .servicoComumEngenharia, .obraComumEngenharia, .obraOuServicoEspecialEngenharia,
   .alienacaoBem, .trabalhoTecnicoArtistico]

def todosCriterios : List CriterioJulgamentoArt33 :=
  [.menorPreco, .maiorDesconto, .melhorTecnicaOuArtistico, .tecnicaEPreco,
   .maiorLance, .maiorRetornoEconomico]

def todosRegimes : List RegimeExecucaoArt46 :=
  [.naoAplicavel, .empreitadaPadrao, .contratacaoIntegrada, .contratacaoSemiIntegrada]

def todasClausulasArt55 : List ClausulaArt55 :=
  [.incIa, .incIb, .incIIa, .incIIb, .incIIc, .incIId, .incIII, .incIV]

def todasLicitacoes : List Licitacao :=
  todasModalidades.flatMap fun m =>
    todosObjetos.flatMap fun o =>
      todosCriterios.flatMap fun c =>
        todosRegimes.map fun r =>
          ⟨m, o, c, r⟩

private theorem mem_todasLicitacoes (l : Licitacao) : l ∈ todasLicitacoes := by
  rcases l with ⟨m, o, c, r⟩
  have hm : m ∈ todasModalidades := by cases m <;> simp [todasModalidades]
  have ho : o ∈ todosObjetos := by cases o <;> simp [todosObjetos]
  have hc : c ∈ todosCriterios := by cases c <;> simp [todosCriterios]
  have hr : r ∈ todosRegimes := by cases r <;> simp [todosRegimes]
  simp only [todasLicitacoes, List.mem_flatMap, List.mem_map]
  exact ⟨m, hm, o, ho, c, hc, r, hr, rfl⟩

private theorem forall_licitacao_of_all (p : Licitacao → Bool)
    (h : todasLicitacoes.all p = true) : ∀ l : Licitacao, p l = true :=
  fun l => List.all_eq_true.mp h l (mem_todasLicitacoes l)

def ehAquisicaoBens : ObjetoLicitacao → Bool
  | .bemComum | .bemEspecialTIC | .bemEspecialOutro => true
  | _ => false

def ehServicoOuObra : ObjetoLicitacao → Bool
  | .servicoComum | .servicoEspecial | .servicoComumEngenharia
  | .obraComumEngenharia | .obraOuServicoEspecialEngenharia => true
  | _ => false

def ehMenorPrecoOuDesconto : CriterioJulgamentoArt33 → Bool
  | .menorPreco | .maiorDesconto => true
  | _ => false

def licitacaoAdmissivelBool (l : Licitacao) : Bool :=
  match l.modalidade with
  | .pregao =>
    let objetoOk := l.objeto == .bemComum || l.objeto == .servicoComum ||
      l.objeto == .servicoComumEngenharia
    let criterioOk := ehMenorPrecoOuDesconto l.criterio
    let regimeOk :=
      if l.objeto == .servicoComumEngenharia then l.regime == .empreitadaPadrao
      else l.regime == .naoAplicavel
    objetoOk && criterioOk && regimeOk
  | .concorrencia =>
    let objetoOk := l.objeto == .bemEspecialTIC || l.objeto == .bemEspecialOutro ||
      l.objeto == .servicoEspecial || l.objeto == .servicoComumEngenharia ||
      l.objeto == .obraComumEngenharia || l.objeto == .obraOuServicoEspecialEngenharia
    let criterioOk :=
      match l.criterio with
      | .menorPreco | .maiorDesconto | .maiorRetornoEconomico => true
      | .tecnicaEPreco =>
        l.objeto == .bemEspecialTIC || l.objeto == .servicoEspecial ||
          l.objeto == .obraOuServicoEspecialEngenharia
      | .melhorTecnicaOuArtistico =>
        l.objeto == .servicoEspecial || l.objeto == .obraOuServicoEspecialEngenharia
      | .maiorLance => false
    let regimeOk :=
      match l.objeto with
      | .bemEspecialTIC | .bemEspecialOutro | .servicoEspecial =>
        l.regime == .naoAplicavel
      | .servicoComumEngenharia | .obraComumEngenharia =>
        l.regime == .empreitadaPadrao
      | .obraOuServicoEspecialEngenharia =>
        l.regime == .empreitadaPadrao || l.regime == .contratacaoIntegrada ||
          l.regime == .contratacaoSemiIntegrada
      | _ => false
    objetoOk && criterioOk && regimeOk
  | .concurso =>
    l.objeto == .trabalhoTecnicoArtistico &&
      l.criterio == .melhorTecnicaOuArtistico &&
      l.regime == .naoAplicavel
  | .leilao =>
    l.objeto == .alienacaoBem &&
      l.criterio == .maiorLance &&
      l.regime == .naoAplicavel

def licitacaoAdmissivel (l : Licitacao) : Prop :=
  licitacaoAdmissivelBool l = true

instance (l : Licitacao) : Decidable (licitacaoAdmissivel l) :=
  inferInstanceAs (Decidable (_ = true))

def regraArt55 : ClausulaArt55 → Licitacao → Option Nat
  | .incIa, l =>
    if ehAquisicaoBens l.objeto && ehMenorPrecoOuDesconto l.criterio then some 8 else none
  | .incIb, l =>
    if ehAquisicaoBens l.objeto && !ehMenorPrecoOuDesconto l.criterio then some 15 else none
  | .incIIa, l =>
    if (l.objeto == .servicoComum || l.objeto == .servicoComumEngenharia ||
        l.objeto == .obraComumEngenharia) && ehMenorPrecoOuDesconto l.criterio
    then some 10 else none
  | .incIIb, l =>
    if (l.objeto == .servicoEspecial || l.objeto == .obraOuServicoEspecialEngenharia) &&
        ehMenorPrecoOuDesconto l.criterio
    then some 25 else none
  | .incIIc, l =>
    if ehServicoOuObra l.objeto && l.regime == .contratacaoIntegrada then some 60 else none
  | .incIId, l =>
    let a := (l.objeto == .servicoComum || l.objeto == .servicoComumEngenharia ||
      l.objeto == .obraComumEngenharia) && ehMenorPrecoOuDesconto l.criterio
    let b := (l.objeto == .servicoEspecial || l.objeto == .obraOuServicoEspecialEngenharia) &&
      ehMenorPrecoOuDesconto l.criterio
    let c := ehServicoOuObra l.objeto && l.regime == .contratacaoIntegrada
    if ehServicoOuObra l.objeto && (l.regime == .contratacaoSemiIntegrada || !(a || b || c))
    then some 35 else none
  | .incIII, l =>
    if l.criterio == .maiorLance then some 15 else none
  | .incIV, l =>
    if l.criterio == .tecnicaEPreco || l.criterio == .melhorTecnicaOuArtistico
    then some 35 else none

def inserirUnicoNat (x : Nat) : List Nat → List Nat
  | [] => [x]
  | y :: ys => if x == y then y :: ys else y :: inserirUnicoNat x ys

def prazosDistintosArt55 (l : Licitacao) : List Nat :=
  todasClausulasArt55.foldl (init := []) fun acc cl =>
    match regraArt55 cl l with
    | none => acc
    | some d => inserirUnicoNat d acc

def parConflitanteArt55Bool (l : Licitacao) : Bool :=
  (l.objeto == .bemEspecialTIC && l.criterio == .tecnicaEPreco) ||
  (l.objeto == .obraOuServicoEspecialEngenharia &&
    l.regime == .contratacaoIntegrada &&
    (ehMenorPrecoOuDesconto l.criterio ||
      l.criterio == .tecnicaEPreco || l.criterio == .melhorTecnicaOuArtistico)) ||
  (l.objeto == .obraOuServicoEspecialEngenharia &&
    l.regime == .contratacaoSemiIntegrada &&
    ehMenorPrecoOuDesconto l.criterio)

def parConflitanteArt55 (l : Licitacao) : Prop :=
  parConflitanteArt55Bool l = true

instance (l : Licitacao) : Decidable (parConflitanteArt55 l) :=
  inferInstanceAs (Decidable (_ = true))

theorem art55_cobertura_total_sem_lacuna (l : Licitacao)
    (h : licitacaoAdmissivel l) : (prazosDistintosArt55 l).length ≥ 1 := by
  have hall : todasLicitacoes.all
      (fun x => !licitacaoAdmissivelBool x || decide ((prazosDistintosArt55 x).length ≥ 1)) = true := by
    decide +kernel
  have hl := forall_licitacao_of_all _ hall l
  simp only [licitacaoAdmissivel] at h
  simp [h] at hl
  exact hl

theorem art55_univoco_para_pregao_leilao_concurso (l : Licitacao)
    (h : licitacaoAdmissivel l) (hm : l.modalidade ≠ .concorrencia) :
    (prazosDistintosArt55 l).length = 1 := by
  have hall : todasLicitacoes.all
      (fun x => !licitacaoAdmissivelBool x || (x.modalidade == .concorrencia) ||
        decide ((prazosDistintosArt55 x).length = 1)) = true := by
    decide +kernel
  have hl := forall_licitacao_of_all _ hall l
  simp only [licitacaoAdmissivel] at h
  have hne : (l.modalidade == .concorrencia) = false := beq_false_of_ne hm
  simp [h, hne] at hl
  exact hl

def licBensTicTecnicaEPreco : Licitacao :=
  ⟨.concorrencia, .bemEspecialTIC, .tecnicaEPreco, .naoAplicavel⟩

def licObraIntegradaMenorPreco : Licitacao :=
  ⟨.concorrencia, .obraOuServicoEspecialEngenharia, .menorPreco, .contratacaoIntegrada⟩

def licObraSemiIntegradaMenorPreco : Licitacao :=
  ⟨.concorrencia, .obraOuServicoEspecialEngenharia, .menorPreco, .contratacaoSemiIntegrada⟩

def licObraIntegradaTecnicaEPreco : Licitacao :=
  ⟨.concorrencia, .obraOuServicoEspecialEngenharia, .tecnicaEPreco, .contratacaoIntegrada⟩

def licServicoEspecialTecnicaEPreco : Licitacao :=
  ⟨.concorrencia, .servicoEspecial, .tecnicaEPreco, .naoAplicavel⟩

theorem art55_conflito_incIb_vs_incIV_bens_tic_art36par1iii :
    licitacaoAdmissivel licBensTicTecnicaEPreco ∧
    regraArt55 .incIb licBensTicTecnicaEPreco = some 15 ∧
    regraArt55 .incIV licBensTicTecnicaEPreco = some 35 ∧
    (prazosDistintosArt55 licBensTicTecnicaEPreco).length = 2 := by
  decide +kernel

theorem art55_conflito_incIIb_vs_incIIc_integrada_menor_preco_art46v :
    licitacaoAdmissivel licObraIntegradaMenorPreco ∧
    regraArt55 .incIIb licObraIntegradaMenorPreco = some 25 ∧
    regraArt55 .incIIc licObraIntegradaMenorPreco = some 60 ∧
    (prazosDistintosArt55 licObraIntegradaMenorPreco).length = 2 := by
  decide +kernel

theorem art55_conflito_incIIb_vs_incIId_semi_integrada_menor_preco_art46vi :
    licitacaoAdmissivel licObraSemiIntegradaMenorPreco ∧
    regraArt55 .incIIb licObraSemiIntegradaMenorPreco = some 25 ∧
    regraArt55 .incIId licObraSemiIntegradaMenorPreco = some 35 ∧
    (prazosDistintosArt55 licObraSemiIntegradaMenorPreco).length = 2 := by
  decide +kernel

theorem art55_conflito_incIIc_vs_incIV_integrada_tecnica_preco_art36par1iv_art46v :
    licitacaoAdmissivel licObraIntegradaTecnicaEPreco ∧
    regraArt55 .incIIc licObraIntegradaTecnicaEPreco = some 60 ∧
    regraArt55 .incIV licObraIntegradaTecnicaEPreco = some 35 ∧
    (prazosDistintosArt55 licObraIntegradaTecnicaEPreco).length = 2 := by
  decide +kernel

theorem art55_refuta_unicidade_em_concorrencia :
    ¬ (∀ l : Licitacao, licitacaoAdmissivel l → (prazosDistintosArt55 l).length = 1) := by
  intro hall
  have h := hall licBensTicTecnicaEPreco art55_conflito_incIb_vs_incIV_bens_tic_art36par1iii.1
  have h2 := art55_conflito_incIb_vs_incIV_bens_tic_art36par1iii.2.2.2
  omega

theorem art55_classificacao_exaustiva_conflitos (l : Licitacao)
    (h : licitacaoAdmissivel l) :
    (prazosDistintosArt55 l).length > 1 ↔ parConflitanteArt55 l := by
  have hall : todasLicitacoes.all
      (fun x => !licitacaoAdmissivelBool x ||
        (decide ((prazosDistintosArt55 x).length > 1) == parConflitanteArt55Bool x)) = true := by
    decide +kernel
  have hl := forall_licitacao_of_all _ hall l
  simp only [licitacaoAdmissivel, parConflitanteArt55] at h ⊢
  simp [h] at hl
  rw [← hl, decide_eq_true_eq]

theorem art55_confluencia_incIId_incIV_sem_conflito :
    licitacaoAdmissivel licServicoEspecialTecnicaEPreco ∧
    regraArt55 .incIId licServicoEspecialTecnicaEPreco = some 35 ∧
    regraArt55 .incIV licServicoEspecialTecnicaEPreco = some 35 ∧
    prazosDistintosArt55 licServicoEspecialTecnicaEPreco = [35] := by
  decide +kernel

theorem art55par2_sus_preserva_impugnacao_art164 :
    (∀ l : Licitacao, licitacaoAdmissivel l →
      ∀ d ∈ prazosDistintosArt55 l, d / 2 > 3) ∧
    (∃ l : Licitacao, licitacaoAdmissivel l ∧
      prazosDistintosArt55 l = [8] ∧ 8 / 2 = 4) := by
  refine ⟨?_, ⟨⟨.pregao, .bemComum, .menorPreco, .naoAplicavel⟩, by decide +kernel⟩⟩
  intro l h d hd
  have hall : todasLicitacoes.all
      (fun x => !licitacaoAdmissivelBool x ||
        (prazosDistintosArt55 x).all (fun k => decide (k / 2 > 3))) = true := by
    decide +kernel
  have hl := forall_licitacao_of_all _ hall l
  simp only [licitacaoAdmissivel] at h
  simp [h] at hl
  exact hl d hd

inductive InfracaoArt155 where
  | incI | incII | incIII | incIV | incV | incVI
  | incVII | incVIII | incIX | incX | incXI | incXII
  deriving DecidableEq

inductive SancaoArt156 where
  | advertencia
  | multa
  | impedimento
  | inidoneidade
  deriving DecidableEq

inductive AbrangenciaSancao where
  | nenhumaRestricao
  | enteAplicador
  | todosOsEntes
  deriving DecidableEq

inductive OrgaoTipoArt156Par6 where
  | executivoDireto
  | autarquiaOuFundacao
  | outroPoder
  deriving DecidableEq

inductive AutoridadeArt156Par6 where
  | agenteComum
  | ministroOuSecretario
  | autoridadeMaximaEntidade
  | equivalenteOutroPoder
  deriving DecidableEq

def infracaoGrupoIIaVII : InfracaoArt155 → Bool
  | .incII | .incIII | .incIV | .incV | .incVI | .incVII => true
  | _ => false

def infracaoGrupoVIIIaXII : InfracaoArt155 → Bool
  | .incVIII | .incIX | .incX | .incXI | .incXII => true
  | _ => false

def sancaoCabivelArt156 (inf : InfracaoArt155) (justificaMaisGrave : Bool) : SancaoArt156 → Prop
  | .advertencia => inf = .incI ∧ justificaMaisGrave = false
  | .multa => True
  | .impedimento => infracaoGrupoIIaVII inf = true ∧ justificaMaisGrave = false
  | .inidoneidade =>
    infracaoGrupoVIIIaXII inf = true ∨
      (infracaoGrupoIIaVII inf = true ∧ justificaMaisGrave = true)

def abrangenciaArt156 : SancaoArt156 → AbrangenciaSancao
  | .advertencia | .multa => .nenhumaRestricao
  | .impedimento => .enteAplicador
  | .inidoneidade => .todosOsEntes

def prazoSancaoValidoArt156 : SancaoArt156 → Nat → Prop
  | .impedimento, meses => 0 < meses ∧ meses ≤ 36
  | .inidoneidade, meses => 36 ≤ meses ∧ meses ≤ 72
  | _, _ => False

def multaValidaArt156Par3 (valorContratoCentavos multaCentavos : Nat) : Prop :=
  0 < valorContratoCentavos ∧
  200 * multaCentavos ≥ valorContratoCentavos ∧
  10 * multaCentavos ≤ 3 * valorContratoCentavos

def prazoDefesaArt157 : SancaoArt156 → Option Nat
  | .multa => some 15
  | _ => none

def ritoDefesaArt158 : SancaoArt156 → Option (Nat × Nat)
  | .impedimento | .inidoneidade => some (15, 2)
  | _ => none

def defesaPreviaPrevistaArts157_158 (s : SancaoArt156) : Prop :=
  (prazoDefesaArt157 s).isSome = true ∨ (ritoDefesaArt158 s).isSome = true

def prazoRecursoArt166 : SancaoArt156 → Option Nat
  | .advertencia | .multa | .impedimento => some 15
  | .inidoneidade => none

def prazoReconsideracaoArt167 : SancaoArt156 → Option Nat
  | .inidoneidade => some 15
  | _ => none

def impugnacaoPrevistaArts166_167 (s : SancaoArt156) : Prop :=
  (prazoRecursoArt166 s).isSome = true ∨ (prazoReconsideracaoArt167 s).isSome = true

def reabilitacaoAntecipadaPossivelArt163 (s : SancaoArt156)
    (duracaoMeses mesesDecorridos : Nat) : Prop :=
  prazoSancaoValidoArt156 s duracaoMeses ∧
  mesesDecorridos < duracaoMeses ∧
  match s with
  | .impedimento => mesesDecorridos ≥ 12
  | .inidoneidade => mesesDecorridos ≥ 36
  | _ => False

def competenciaInidoneidadeArt156Par6
    (orgao : OrgaoTipoArt156Par6) (aut : AutoridadeArt156Par6) (analiseJuridica : Bool) : Prop :=
  analiseJuridica = true ∧
  match orgao, aut with
  | .executivoDireto, .ministroOuSecretario => True
  | .autarquiaOuFundacao, .autoridadeMaximaEntidade => True
  | .outroPoder, .equivalenteOutroPoder => True
  | _, _ => False

structure AtoSancionatorio where
  infracao : InfracaoArt155
  justificaMaisGrave : Bool
  sancaoPrincipal : SancaoArt156
  cumulaMulta : Bool
  orgao : OrgaoTipoArt156Par6
  autoridade : AutoridadeArt156Par6
  analiseJuridicaPrevia : Bool
  servidoresEstaveisComissao : Nat
  prazoMeses : Nat
  valorContratoCentavos : Nat
  multaCentavos : Nat

def atoSancionatorioValido (a : AtoSancionatorio) : Prop :=
  sancaoCabivelArt156 a.infracao a.justificaMaisGrave a.sancaoPrincipal ∧
  (a.sancaoPrincipal = .multa ∨ a.cumulaMulta = true →
    multaValidaArt156Par3 a.valorContratoCentavos a.multaCentavos) ∧
  (a.sancaoPrincipal = .impedimento ∨ a.sancaoPrincipal = .inidoneidade →
    prazoSancaoValidoArt156 a.sancaoPrincipal a.prazoMeses ∧
      a.servidoresEstaveisComissao ≥ 2) ∧
  (a.sancaoPrincipal = .inidoneidade →
    competenciaInidoneidadeArt156Par6 a.orgao a.autoridade a.analiseJuridicaPrevia)

theorem art156_toda_infracao_tem_sancao_e_restritivas_exclusivas :
    (∀ inf j, ∃ s, sancaoCabivelArt156 inf j s) ∧
    (∀ inf j, ¬ (sancaoCabivelArt156 inf j .impedimento ∧ sancaoCabivelArt156 inf j .inidoneidade)) := by
  refine ⟨fun inf j => ⟨.multa, trivial⟩, ?_⟩
  intro inf j ⟨himp, hinid⟩
  cases inf <;> cases j <;> simp [sancaoCabivelArt156, infracaoGrupoIIaVII, infracaoGrupoVIIIaXII] at himp hinid

theorem art156_refutacao_conflito_fronteira_36_meses :
    prazoSancaoValidoArt156 .impedimento 36 ∧
    prazoSancaoValidoArt156 .inidoneidade 36 ∧
    abrangenciaArt156 .impedimento ≠ abrangenciaArt156 .inidoneidade ∧
    (∀ inf j, ¬ (sancaoCabivelArt156 inf j .impedimento ∧ sancaoCabivelArt156 inf j .inidoneidade)) := by
  refine ⟨by simp [prazoSancaoValidoArt156], by simp [prazoSancaoValidoArt156], by decide,
    art156_toda_infracao_tem_sancao_e_restritivas_exclusivas.2⟩

theorem art156par2_lacuna_escalonamento_inexecucao_parcial :
    (∀ a : AtoSancionatorio, atoSancionatorioValido a →
      a.infracao = .incI → a.justificaMaisGrave = true →
      a.sancaoPrincipal = .multa ∧
        multaValidaArt156Par3 a.valorContratoCentavos a.multaCentavos) ∧
    (∃ a : AtoSancionatorio, atoSancionatorioValido a ∧
      a.infracao = .incI ∧ a.justificaMaisGrave = true) := by
  constructor
  · intro a ⟨hcab, hmulta, _, _⟩ hinf hj
    rw [hinf, hj] at hcab
    cases hs : a.sancaoPrincipal with
    | advertencia =>
      rw [hs] at hcab
      simp [sancaoCabivelArt156] at hcab
    | multa =>
      exact ⟨rfl, hmulta (Or.inl hs)⟩
    | impedimento =>
      rw [hs] at hcab
      simp [sancaoCabivelArt156, infracaoGrupoIIaVII] at hcab
    | inidoneidade =>
      rw [hs] at hcab
      simp [sancaoCabivelArt156, infracaoGrupoIIaVII, infracaoGrupoVIIIaXII] at hcab
  · refine ⟨⟨.incI, true, .multa, false, .executivoDireto, .agenteComum, false, 0, 0, 10000, 1000⟩, ?_, rfl, rfl⟩
    refine ⟨trivial, fun _ => ⟨by decide, by decide, by decide⟩, ?_, ?_⟩
    · intro h
      cases h <;> contradiction
    · intro h
      contradiction

theorem arts157_158_lacuna_defesa_advertencia_vs_arts166_167 :
    (∀ s, ¬ ((prazoDefesaArt157 s).isSome = true ∧ (ritoDefesaArt158 s).isSome = true)) ∧
    ¬ (∀ s : SancaoArt156, defesaPreviaPrevistaArts157_158 s) ∧
    ¬ defesaPreviaPrevistaArts157_158 .advertencia ∧
    (∀ s, s ≠ .advertencia → defesaPreviaPrevistaArts157_158 s) ∧
    (∀ s, ¬ ((prazoRecursoArt166 s).isSome = true ∧ (prazoReconsideracaoArt167 s).isSome = true)) ∧
    (∀ s, impugnacaoPrevistaArts166_167 s) := by
  refine ⟨?_, ?_, ?_, ?_, ?_, ?_⟩
  · intro s ⟨h1, h2⟩
    cases s <;> simp [prazoDefesaArt157, ritoDefesaArt158] at h1 h2
  · intro hall
    have h := hall .advertencia
    simp [defesaPreviaPrevistaArts157_158, prazoDefesaArt157, ritoDefesaArt158] at h
  · simp [defesaPreviaPrevistaArts157_158, prazoDefesaArt157, ritoDefesaArt158]
  · intro s hs
    cases s
    · exact absurd rfl hs
    · exact Or.inl rfl
    · exact Or.inr rfl
    · exact Or.inr rfl
  · intro s ⟨h1, h2⟩
    cases s <;> simp [prazoRecursoArt166, prazoReconsideracaoArt167] at h1 h2
  · intro s
    cases s
    · exact Or.inl rfl
    · exact Or.inl rfl
    · exact Or.inl rfl
    · exact Or.inr rfl

theorem art163iii_impossibilidade_reabilitacao_antecipada_piso :
    (∀ t, ¬ reabilitacaoAntecipadaPossivelArt163 .inidoneidade 36 t) ∧
    (∀ d t, d ≤ 12 → ¬ reabilitacaoAntecipadaPossivelArt163 .impedimento d t) := by
  constructor
  · intro t ⟨_, hlt, hge⟩
    omega
  · intro d t hd ⟨_, hlt, hge⟩
    omega

theorem art163iii_reabilitacao_antecipada_possivel_acima_piso :
    (∀ d, 12 < d → d ≤ 36 → ∃ t, reabilitacaoAntecipadaPossivelArt163 .impedimento d t) ∧
    (∀ d, 36 < d → d ≤ 72 → ∃ t, reabilitacaoAntecipadaPossivelArt163 .inidoneidade d t) := by
  constructor
  · intro d h1 h2
    exact ⟨12, ⟨by omega, by omega⟩, by omega, by omega⟩
  · intro d h1 h2
    exact ⟨36, ⟨by omega, by omega⟩, by omega, by omega⟩

theorem art156par3_multa_factibilidade_e_limiar_centavos :
    (∀ v, v ≥ 4 → ∃ m, multaValidaArt156Par3 v m) ∧
    (∀ v, 0 < v → v ≤ 3 → ¬ ∃ m, multaValidaArt156Par3 v m) := by
  constructor
  · intro v hv
    refine ⟨(3 * v) / 10, ?_, ?_, ?_⟩ <;> omega
  · intro v hv1 hv2 ⟨m, _, hmin, hmax⟩
    omega

theorem art156_ato_infracao_grave_exige_ritos_e_competencia :
    (∀ a : AtoSancionatorio, atoSancionatorioValido a →
      infracaoGrupoVIIIaXII a.infracao = true →
      a.sancaoPrincipal ≠ .multa →
      a.sancaoPrincipal = .inidoneidade ∧
      a.analiseJuridicaPrevia = true ∧
      a.servidoresEstaveisComissao ≥ 2 ∧
      36 ≤ a.prazoMeses ∧ a.prazoMeses ≤ 72 ∧
      a.autoridade ≠ .agenteComum) ∧
    (∃ a : AtoSancionatorio, atoSancionatorioValido a ∧
      a.infracao = .incVIII ∧ a.sancaoPrincipal = .inidoneidade) := by
  constructor
  · intro a ⟨hcab, _, hprazo, hcomp⟩ hgrave hne
    have hinid : a.sancaoPrincipal = .inidoneidade := by
      cases hs : a.sancaoPrincipal with
      | advertencia =>
        rw [hs] at hcab
        rcases hcab with ⟨hinf, _⟩
        rw [hinf] at hgrave
        simp [infracaoGrupoVIIIaXII] at hgrave
      | multa =>
        exact absurd hs hne
      | impedimento =>
        rw [hs] at hcab
        rcases hcab with ⟨hii, _⟩
        cases hi : a.infracao <;> rw [hi] at hgrave hii <;>
          simp [infracaoGrupoVIIIaXII, infracaoGrupoIIaVII] at hgrave hii
      | inidoneidade => rfl
    have ⟨hp, hcom⟩ := hprazo (Or.inr hinid)
    rw [hinid] at hp
    have ⟨han, haut⟩ := hcomp hinid
    have hnotAg : a.autoridade ≠ .agenteComum := by
      intro hag
      rw [hag] at haut
      cases ho : a.orgao <;> rw [ho] at haut <;> exact haut
    exact ⟨hinid, han, hcom, hp.1, hp.2, hnotAg⟩
  · refine ⟨⟨.incVIII, false, .inidoneidade, false, .executivoDireto, .ministroOuSecretario,
      true, 2, 36, 10000, 0⟩, ?_, rfl, rfl⟩
    refine ⟨Or.inl rfl, ?_, ?_, ?_⟩
    · intro h
      cases h <;> contradiction
    · intro _
      exact ⟨⟨by decide, by decide⟩, by decide⟩
    · intro _
      exact ⟨rfl, trivial⟩

def fonteLei14133 (dispositivo : String) (ini fim : Nat) : Fonte :=
  ⟨"federal/edicoes/br-federal-lei-2021-04-01-14133-consolidada.md", dispositivo, ini, fim⟩

def clausulaRegraArt55 (id : String) (disp : String) (ini fim : Nat)
    (cl : ClausulaArt55) (dias : Nat) : Regra Licitacao Nat := {
  id := id
  fonte := fonteLei14133 disp ini fim
  forca := .estrita
  aplica := fun l => (regraArt55 cl l).isSome
  conclusao := fun _ => dias
}

def regrasArt55 : List (Regra Licitacao Nat) := [
  clausulaRegraArt55 "art55-I-a" "art. 55, I, a (8 dias úteis)" 1270 1270 .incIa 8,
  clausulaRegraArt55 "art55-I-b" "art. 55, I, b (15 dias úteis)" 1272 1272 .incIb 15,
  clausulaRegraArt55 "art55-II-a" "art. 55, II, a (10 dias úteis)" 1276 1276 .incIIa 10,
  clausulaRegraArt55 "art55-II-b" "art. 55, II, b (25 dias úteis)" 1278 1278 .incIIb 25,
  clausulaRegraArt55 "art55-II-c" "art. 55, II, c (60 dias úteis)" 1280 1280 .incIIc 60,
  clausulaRegraArt55 "art55-II-d" "art. 55, II, d (35 dias úteis)" 1282 1282 .incIId 35,
  clausulaRegraArt55 "art55-III" "art. 55, III (15 dias úteis)" 1284 1284 .incIII 15,
  clausulaRegraArt55 "art55-IV" "art. 55, IV (35 dias úteis)" 1286 1286 .incIV 35
]

def juizoPrazoArt55 (l : Licitacao) : Juizo Nat :=
  aplicar regrasArt55 l

def maiorValorNat : List Nat → Option Nat
  | [] => none
  | x :: xs =>
    match maiorValorNat xs with
    | none => some x
    | some m => some (if x ≥ m then x else m)

def politicaMaiorPrazoArt55 : Politica Nat := {
  nome := "maior-prazo-competitividade"
  fundamento := ⟨"doutrina-tcu", "principio-competitividade-maior-prazo-art55", 0, 0⟩
  resolverConflito := fun ds => maiorValorNat (ds.map (fun d => d.2.2))
  preencherLacuna := none
}

def resolverLexSpecialisCriterio (ds : List (String × Fonte × Nat)) : Option Nat :=
  match ds.find? (fun d => d.1 == "art55-IV") with
  | some d => some d.2.2
  | none =>
    match ds.find? (fun d => d.1 == "art55-II-c") with
    | some d => some d.2.2
    | none =>
      match ds.find? (fun d => d.1 == "art55-II-d") with
      | some d => some d.2.2
      | none => maiorValorNat (ds.map (fun d => d.2.2))

def politicaLexSpecialisCriterioArt55 : Politica Nat := {
  nome := "lex-specialis-criterio-inciso-IV"
  fundamento := ⟨"doutrina", "especialidade-do-criterio-inciso-IV-sobre-objeto", 0, 0⟩
  resolverConflito := resolverLexSpecialisCriterio
  preencherLacuna := none
}

def decidirPrazoArt55 (pol : Politica Nat) (l : Licitacao) : Resultado Nat :=
  operacional pol (juizoPrazoArt55 l)

structure CalendarioEdital where
  diasUteisMinimos : Nat
  dataMinimaAbertura : Int
  dataLimiteImpugnacaoArt164 : Int
  deriving DecidableEq

def decidirCalendarioAberturaArt55Art183
    (pol : Politica Nat) (feriado : Int → Bool) (dataPublicacao : Int) (l : Licitacao) :
    Resultado CalendarioEdital :=
  match decidirPrazoArt55 pol l with
  | .determinado dias fontes polAplicada =>
    let abertura := avancarDiasUteis feriado dataPublicacao dias
    let limiteImpugnacao := recuarDiasUteis feriado abertura 3
    .determinado ⟨dias, abertura, limiteImpugnacao⟩ fontes polAplicada
  | .indeterminado j =>
    .indeterminado (match j with
      | .vazio => .vazio
      | .unico d id f =>
        let ab := avancarDiasUteis feriado dataPublicacao d
        .unico ⟨d, ab, recuarDiasUteis feriado ab 3⟩ id f
      | .confluencia d rs =>
        let ab := avancarDiasUteis feriado dataPublicacao d
        .confluencia ⟨d, ab, recuarDiasUteis feriado ab 3⟩ rs
      | .conflito ds =>
        .conflito (ds.map fun (id, f, d) =>
          let ab := avancarDiasUteis feriado dataPublicacao d
          (id, f, ⟨d, ab, recuarDiasUteis feriado ab 3⟩)))

def juizoEhConflito : Juizo α → Bool
  | .conflito _ => true
  | _ => false

def resultadoValor : Resultado α → Option α
  | .determinado v _ _ => some v
  | .indeterminado _ => none

theorem art55_nucleo_conflito_equiv_prazosDistintos (l : Licitacao)
    (h : licitacaoAdmissivel l) :
    juizoEhConflito (juizoPrazoArt55 l) = true ↔ (prazosDistintosArt55 l).length > 1 := by
  have hall : todasLicitacoes.all
      (fun x => !licitacaoAdmissivelBool x ||
        (juizoEhConflito (juizoPrazoArt55 x) == decide ((prazosDistintosArt55 x).length > 1))) = true := by
    decide +kernel
  have hl := forall_licitacao_of_all _ hall l
  simp only [licitacaoAdmissivel] at h
  simp [h] at hl
  rw [hl, decide_eq_true_eq]

theorem art55_politicas_concordam_sem_conflito (l : Licitacao)
    (h : licitacaoAdmissivel l) (hnc : juizoEhConflito (juizoPrazoArt55 l) = false) :
    decidirPrazoArt55 politicaMaiorPrazoArt55 l =
      decidirPrazoArt55 politicaLexSpecialisCriterioArt55 l := by
  have hne : juizoPrazoArt55 l ≠ .vazio := by
    intro hv
    have hall : todasLicitacoes.all
        (fun x => !licitacaoAdmissivelBool x ||
          match juizoPrazoArt55 x with | .vazio => false | _ => true) = true := by
      decide +kernel
    have hl := forall_licitacao_of_all _ hall l
    simp only [licitacaoAdmissivel] at h
    simp [h, hv] at hl
  unfold decidirPrazoArt55
  cases hj : juizoPrazoArt55 l with
  | vazio => exact absurd hj hne
  | unico v id f => exact operacional_invariancia_entre_politicas_sem_indeterminacao _ _ _ (Or.inl ⟨v, id, f, rfl⟩)
  | confluencia v rs => exact operacional_invariancia_entre_politicas_sem_indeterminacao _ _ _ (Or.inr ⟨v, rs, rfl⟩)
  | conflito ds => rw [hj] at hnc; simp [juizoEhConflito] at hnc

theorem art55_sensibilidade_politicas_divergencia_exata (l : Licitacao)
    (h : licitacaoAdmissivel l) :
    (resultadoValor (decidirPrazoArt55 politicaMaiorPrazoArt55 l) ≠
      resultadoValor (decidirPrazoArt55 politicaLexSpecialisCriterioArt55 l)) ↔
    (l.objeto = .obraOuServicoEspecialEngenharia ∧
      l.regime = .contratacaoIntegrada ∧
      (l.criterio = .tecnicaEPreco ∨ l.criterio = .melhorTecnicaOuArtistico)) := by
  have hall : todasLicitacoes.all
      (fun x => !licitacaoAdmissivelBool x ||
        (decide (resultadoValor (decidirPrazoArt55 politicaMaiorPrazoArt55 x) ≠
          resultadoValor (decidirPrazoArt55 politicaLexSpecialisCriterioArt55 x)) ==
         (decide (x.objeto = .obraOuServicoEspecialEngenharia) &&
          decide (x.regime = .contratacaoIntegrada) &&
          (decide (x.criterio = .tecnicaEPreco) || decide (x.criterio = .melhorTecnicaOuArtistico))))) = true := by
    decide +kernel
  have hl := forall_licitacao_of_all _ hall l
  simp only [licitacaoAdmissivel] at h
  simp only [h, Bool.not_true, Bool.false_or, beq_iff_eq] at hl
  have hiff : decide (resultadoValor (decidirPrazoArt55 politicaMaiorPrazoArt55 l) ≠
      resultadoValor (decidirPrazoArt55 politicaLexSpecialisCriterioArt55 l)) = true ↔
      (decide (l.objeto = .obraOuServicoEspecialEngenharia) &&
        decide (l.regime = .contratacaoIntegrada) &&
        (decide (l.criterio = .tecnicaEPreco) ||
          decide (l.criterio = .melhorTecnicaOuArtistico))) = true := by
    rw [hl]
  simpa [Bool.and_eq_true, Bool.or_eq_true, decide_eq_true_eq, and_assoc] using hiff

theorem art55_testemunha_divergencia_politicas_e_calendario_art183 :
    resultadoValor (decidirPrazoArt55 politicaMaiorPrazoArt55 licObraIntegradaTecnicaEPreco) = some 60 ∧
    resultadoValor (decidirPrazoArt55 politicaLexSpecialisCriterioArt55 licObraIntegradaTecnicaEPreco) = some 35 ∧
    resultadoValor (decidirPrazoArt55 (politicaNeutra Nat) licObraIntegradaTecnicaEPreco) = none ∧
    resultadoValor (decidirCalendarioAberturaArt55Art183
      (politicaNeutra Nat) (fun _ => false) (diasNucleo 2026 4 6)
      ⟨.pregao, .bemComum, .menorPreco, .naoAplicavel⟩) =
      some ⟨8, diasNucleo 2026 4 16, diasNucleo 2026 4 13⟩ ∧
    resultadoValor (decidirCalendarioAberturaArt55Art183
      (politicaNeutra Nat) (fun _ => false) (diasNucleo 2026 4 6)
      licObraIntegradaTecnicaEPreco) = none := by
  decide +kernel

/-! ## Contagem de prazos: Lei 14.133/2021, art. 183 (dias corridos vs. dias úteis) -/

def fonte14133Art183Caput : Fonte :=
  ⟨"federal/br-federal-lei-2021-04-01-14133.md", "art. 183, caput e incisos I-III", 3107, 3113⟩

def fonte14133Art183Par2 : Fonte :=
  ⟨"federal/br-federal-lei-2021-04-01-14133.md", "art. 183, § 2º", 3121, 3121⟩

/-- Vencimento nominal em dias corridos (art. 183, caput e inciso I): exclui o dia do começo
e inclui o dia do vencimento (`inicio + n`). -/
def prazoDiasCorridosArt183 (inicio : Int) (n : Nat) : Int :=
  inicio + n

/-- Vencimento em dias corridos com prorrogação para o primeiro dia útil seguinte se cair
em dia sem expediente (art. 183, § 2º), com busca limitada a 14 dias. -/
def prazoDiasCorridosProrrogadoArt183 (feriado : Int → Bool) (inicio : Int) (n : Nat) : Int :=
  buscarDiaUtil feriado 1 (prazoDiasCorridosArt183 inicio n) 14

/-- Vencimento em dias úteis (art. 183, caput e inciso III): exclui o dia do começo e conta
apenas dias com expediente administrativo (`avancarDiasUteis`). -/
def prazoDiasUteisArt183 (feriado : Int → Bool) (inicio : Int) (n : Nat) : Int :=
  avancarDiasUteis feriado inicio n

/-- Garante, sob qualquer função `feriado`, que a prorrogação do art. 183, § 2º nunca
antecipa o vencimento em dias corridos; não modela indisponibilidade eletrônica nem
encerramento antecipado de expediente fora do predicado `feriado`. -/
theorem art183_prorrogacao_nunca_antecipa (feriado : Int → Bool) (inicio : Int) (n : Nat) :
    prazoDiasCorridosProrrogadoArt183 feriado inicio n ≥ prazoDiasCorridosArt183 inicio n :=
  buscarDiaUtil_avanca_ge feriado (inicio + n) 14

/-- Garante, para qualquer `feriado`, `inicio` e `n`, que o prazo em dias úteis (art. 183, III)
nunca vence antes do prazo nominal em dias corridos (art. 183, I); não garante calendário
oficial de feriados de nenhum órgão específico. -/
theorem art183_dias_uteis_ge_dias_corridos (feriado : Int → Bool) (inicio : Int) (n : Nat) :
    prazoDiasUteisArt183 feriado inicio n ≥ prazoDiasCorridosArt183 inicio n :=
  avancarDiasUteis_ge_corridos feriado inicio n

/-- Garante que acrescentar 1 dia útil desloca estritamente o vencimento para frente. -/
theorem art183_dias_uteis_estritamente_crescente (feriado : Int → Bool) (inicio : Int) (n : Nat) :
    prazoDiasUteisArt183 feriado inicio (n + 1) > prazoDiasUteisArt183 feriado inicio n :=
  avancarDiasUteis_estritamente_crescente feriado inicio n

private theorem buscarDiaUtil_eh_dia_util (feriado : Int → Bool) (z : Int) (fuel : Nat)
    (h : ∃ k : Nat, k < fuel ∧ diaUtil feriado (z + k) = true) :
    diaUtil feriado (buscarDiaUtil feriado 1 z fuel) = true := by
  induction fuel generalizing z with
  | zero =>
    rcases h with ⟨k, hk, _⟩
    omega
  | succ f ih =>
    simp only [buscarDiaUtil]
    split
    · assumption
    · rename_i hnot
      apply ih (z + 1)
      rcases h with ⟨k, hk, hdu⟩
      cases k with
      | zero =>
        simp at hdu
        exact absurd hdu hnot
      | succ k' =>
        refine ⟨k', by omega, ?_⟩
        have heq : z + 1 + (k' : Int) = z + ((k' + 1 : Nat) : Int) := by omega
        rw [heq]
        exact hdu

/-- Garante, sob qualquer calendário `feriado` que tenha ao menos um dia útil a cada 14 dias,
que todo prazo em dias úteis com `n + 1 ≥ 1` termina em dia útil; não garante que um órgão
específico não tenha recesso superior a 14 dias consecutivos. -/
theorem art183_dias_uteis_termina_em_dia_util (feriado : Int → Bool)
    (hSemRecessoLongo : ∀ z : Int, ∃ k : Nat, k < 14 ∧ diaUtil feriado (z + k) = true)
    (inicio : Int) (n : Nat) :
    diaUtil feriado (prazoDiasUteisArt183 feriado inicio (n + 1)) = true := by
  unfold prazoDiasUteisArt183 avancarDiasUteis
  exact buscarDiaUtil_eh_dia_util feriado _ 14 (hSemRecessoLongo _)

#auditar_axiomas

end Formal.Licitacoes
