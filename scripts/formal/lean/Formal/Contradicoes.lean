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

namespace Formal.Contradicoes

open Formal.Nucleo
open Formal.Parametros14133
open Formal.Licitacoes
open Formal.DispensaMEEPP
open Formal.ReformaTributaria
open Formal.Lindb
open Formal.CenariosReforma
open Formal.Esferas

/-! ## Motor genérico de detecção exaustiva de contradições em domínios finitos -/

structure RegraDisparada where
  id : String
  fonte : Fonte
  conclusao : String
  deriving DecidableEq

structure PontoConflito where
  entrada : String
  disparos : List RegraDisparada
  deriving DecidableEq

def checarEntradaRegras {α β : Type} [DecidableEq β]
    (regras : List (Regra α β)) (fmtEntrada : α → String) (fmtConclusao : β → String)
    (x : α) : Option PontoConflito :=
  match aplicar regras x with
  | .conflito ds =>
    some ⟨fmtEntrada x, ds.map fun (id, f, v) => ⟨id, f, fmtConclusao v⟩⟩
  | _ => none

def checarDominioRegras {α β : Type} [DecidableEq β]
    (regras : List (Regra α β)) (fmtEntrada : α → String) (fmtConclusao : β → String)
    (dominio : List α) : List PontoConflito :=
  dominio.filterMap (checarEntradaRegras regras fmtEntrada fmtConclusao)

theorem checarDominioRegras_eq_nil_iff {α β : Type} [DecidableEq β]
    (regras : List (Regra α β)) (fmtE : α → String) (fmtC : β → String) (dom : List α) :
    checarDominioRegras regras fmtE fmtC dom = [] ↔
      ∀ x ∈ dom, juizoEhConflito (aplicar regras x) = false := by
  induction dom with
  | nil => simp [checarDominioRegras]
  | cons x xs ih =>
    simp only [checarDominioRegras, List.filterMap_cons]
    cases hce : checarEntradaRegras regras fmtE fmtC x with
    | none =>
      have hnc : juizoEhConflito (aplicar regras x) = false := by
        unfold checarEntradaRegras at hce
        cases hj : aplicar regras x <;> rw [hj] at hce <;> simp at hce
        all_goals rfl
      constructor
      · intro h y hy
        rcases List.mem_cons.mp hy with rfl | hmem
        · exact hnc
        · exact (ih.mp h) y hmem
      · intro hall
        exact ih.mpr (fun y hy => hall y (List.mem_cons_of_mem _ hy))
    | some pc =>
      have hc : juizoEhConflito (aplicar regras x) = true := by
        unfold checarEntradaRegras at hce
        cases hj : aplicar regras x <;> rw [hj] at hce <;> simp at hce
        rfl
      constructor
      · intro h
        cases h
      · intro hall
        have hfalse := hall x List.mem_cons_self
        rw [hc] at hfalse
        cases hfalse

theorem checarDominioRegras_detecta_conflito {α β : Type} [DecidableEq β]
    (regras : List (Regra α β)) (fmtE : α → String) (fmtC : β → String) (dom : List α)
    (x : α) (hx : x ∈ dom) (ds : List (String × Fonte × β))
    (hconf : aplicar regras x = .conflito ds) :
    ⟨fmtE x, ds.map (fun d => ⟨d.1, d.2.1, fmtC d.2.2⟩)⟩ ∈
      checarDominioRegras regras fmtE fmtC dom := by
  unfold checarDominioRegras
  rw [List.mem_filterMap]
  refine ⟨x, hx, ?_⟩
  simp [checarEntradaRegras, hconf]

theorem checarDominioRegras_completo_valores_distintos {α β : Type} [DecidableEq β]
    (regras : List (Regra α β)) (fmtE : α → String) (fmtC : β → String) (dom : List α)
    (x : α) (hx : x ∈ dom)
    (r₁ r₂ : Regra α β) (h₁ : r₁ ∈ regras) (h₂ : r₂ ∈ regras)
    (ha₁ : r₁.aplica x = true) (ha₂ : r₂.aplica x = true)
    (hne : r₁.conclusao x ≠ r₂.conclusao x) :
    ∃ pc ∈ checarDominioRegras regras fmtE fmtC dom,
      pc.entrada = fmtE x ∧
      (⟨r₁.id, r₁.fonte, fmtC (r₁.conclusao x)⟩ : RegraDisparada) ∈ pc.disparos ∧
      (⟨r₂.id, r₂.fonte, fmtC (r₂.conclusao x)⟩ : RegraDisparada) ∈ pc.disparos := by
  rcases aplicar_conflito_se_valores_distintos regras x r₁ r₂ h₁ h₂ ha₁ ha₂ hne with
    ⟨ds, hconf, hm₁, hm₂⟩
  refine ⟨⟨fmtE x, ds.map (fun d => ⟨d.1, d.2.1, fmtC d.2.2⟩)⟩,
    checarDominioRegras_detecta_conflito regras fmtE fmtC dom x hx ds hconf, rfl, ?_, ?_⟩
  · exact List.mem_map.mpr ⟨(r₁.id, r₁.fonte, r₁.conclusao x), hm₁, rfl⟩
  · exact List.mem_map.mpr ⟨(r₂.id, r₂.fonte, r₂.conclusao x), hm₂, rfl⟩

/-! ## 1. Módulo `Formal.ReformaTributaria` -/

def tributoStr : TributoTransicao → String
  | .ibsEstadual => "ibs_estadual"
  | .ibsMunicipal => "ibs_municipal"
  | .cbs => "cbs"

def aliquotaStr : Aliquota → String
  | .fixa c => s!"fixa({c} bps)"
  | .referenciaMenos c => s!"referenciaMenos({c} bps)"

def fmtFatoTransicao (x : FatoTransicao) : String :=
  s!"tributo={tributoStr x.tributo}, ano={x.ano}, combustivel_regime_especifico={x.combustivelRegimeEspecifico}"

def impostoSubstituidoStr : ImpostoSubstituido → String
  | .icms => "icms"
  | .iss => "iss"

def fmtEntradaReducao (x : ImpostoSubstituido × Int) : String :=
  s!"imposto={impostoSubstituidoStr x.1}, ano={x.2}"

def dominioReformaTransicao : List FatoTransicao :=
  [.ibsEstadual, .ibsMunicipal, .cbs].flatMap fun t =>
    ([2023, 2024, 2025, 2026, 2027, 2028, 2029, 2030, 2031, 2032, 2033] : List Int).flatMap fun a =>
      [false, true].map fun c => ⟨t, a, c⟩

def dominioReformaReducao : List (ImpostoSubstituido × Int) :=
  [.icms, .iss].flatMap fun imp =>
    ([2026, 2027, 2028, 2029, 2030, 2031, 2032, 2033, 2034] : List Int).map fun a => (imp, a)

def conflitosReformaTransicao : List PontoConflito :=
  checarDominioRegras regrasTransicao fmtFatoTransicao aliquotaStr dominioReformaTransicao

def conflitosReformaReducao : List PontoConflito :=
  checarDominioRegras regrasReducao fmtEntradaReducao (fun p => s!"{p}% remanescente") dominioReformaReducao

theorem reformaTributaria_sem_conflito_dominio :
    dominioReformaTransicao.length = 66 ∧
    dominioReformaReducao.length = 18 ∧
    conflitosReformaTransicao = [] ∧
    conflitosReformaReducao = [] := by
  decide +kernel

theorem reformaTributaria_transicao_sem_conflito_universal (x : FatoTransicao) :
    juizoEhConflito (aplicar regrasTransicao x) = false := by
  have h := tabela_transicao_nunca_conflita x
  cases hj : aplicar regrasTransicao x
  · rfl
  · rfl
  · rfl
  · rename_i ds
    exact absurd hj (h ds)

theorem reformaTributaria_reducao_sem_conflito_universal (x : ImpostoSubstituido × Int) :
    juizoEhConflito (aplicar regrasReducao x) = false := by
  rcases x with ⟨imp, a⟩
  by_cases hfora : a < 2029 ∨ 2032 < a
  · rw [reducao_vazia_fora_2029_2032 imp a hfora]
    rfl
  · have ha : a = 2029 ∨ a = 2030 ∨ a = 2031 ∨ a = 2032 := by omega
    rcases ha with rfl | rfl | rfl | rfl <;> cases imp <;> decide +kernel

/-! ## 2. Módulo `Formal.Licitacoes` -/

def modalidadeStr : ModalidadeArt28 → String
  | .pregao => "pregao"
  | .concorrencia => "concorrencia"
  | .concurso => "concurso"
  | .leilao => "leilao"

def objetoLicitacaoStr : ObjetoLicitacao → String
  | .bemComum => "bem_comum"
  | .bemEspecialTIC => "bem_especial_tic"
  | .bemEspecialOutro => "bem_especial_outro"
  | .servicoComum => "servico_comum"
  | .servicoEspecial => "servico_especial"
  | .servicoComumEngenharia => "servico_comum_engenharia"
  | .obraComumEngenharia => "obra_comum_engenharia"
  | .obraOuServicoEspecialEngenharia => "obra_ou_servico_especial_engenharia"
  | .alienacaoBem => "alienacao_bem"
  | .trabalhoTecnicoArtistico => "trabalho_tecnico_artistico"

def criterioStr : CriterioJulgamentoArt33 → String
  | .menorPreco => "menor_preco"
  | .maiorDesconto => "maior_desconto"
  | .melhorTecnicaOuArtistico => "melhor_tecnica_ou_artistico"
  | .tecnicaEPreco => "tecnica_e_preco"
  | .maiorLance => "maior_lance"
  | .maiorRetornoEconomico => "maior_retorno_economico"

def regimeExecucaoStr : RegimeExecucaoArt46 → String
  | .naoAplicavel => "nao_aplicavel"
  | .empreitadaPadrao => "empreitada_padrao"
  | .contratacaoIntegrada => "contratacao_integrada"
  | .contratacaoSemiIntegrada => "contratacao_semi_integrada"

def fmtLicitacao (l : Licitacao) : String :=
  s!"modalidade={modalidadeStr l.modalidade}, objeto={objetoLicitacaoStr l.objeto}, criterio={criterioStr l.criterio}, regime={regimeExecucaoStr l.regime}"

def dominioLicitacoesAdmissiveis : List Licitacao :=
  todasLicitacoes.filter licitacaoAdmissivelBool

def conflitosLicitacoesArt55 : List PontoConflito :=
  checarDominioRegras regrasArt55 fmtLicitacao (fun d => s!"{d} dias úteis") dominioLicitacoesAdmissiveis

def listaExataConflitosLicitacoes : List Licitacao := [
  ⟨.concorrencia, .bemEspecialTIC, .tecnicaEPreco, .naoAplicavel⟩,
  ⟨.concorrencia, .obraOuServicoEspecialEngenharia, .menorPreco, .contratacaoIntegrada⟩,
  ⟨.concorrencia, .obraOuServicoEspecialEngenharia, .menorPreco, .contratacaoSemiIntegrada⟩,
  ⟨.concorrencia, .obraOuServicoEspecialEngenharia, .maiorDesconto, .contratacaoIntegrada⟩,
  ⟨.concorrencia, .obraOuServicoEspecialEngenharia, .maiorDesconto, .contratacaoSemiIntegrada⟩,
  ⟨.concorrencia, .obraOuServicoEspecialEngenharia, .melhorTecnicaOuArtistico, .contratacaoIntegrada⟩,
  ⟨.concorrencia, .obraOuServicoEspecialEngenharia, .tecnicaEPreco, .contratacaoIntegrada⟩
]

def infracaoStr : InfracaoArt155 → String
  | .incI => "inc_I" | .incII => "inc_II" | .incIII => "inc_III" | .incIV => "inc_IV"
  | .incV => "inc_V" | .incVI => "inc_VI" | .incVII => "inc_VII" | .incVIII => "inc_VIII"
  | .incIX => "inc_IX" | .incX => "inc_X" | .incXI => "inc_XI" | .incXII => "inc_XII"

def todasInfracoesArt155 : List InfracaoArt155 :=
  [.incI, .incII, .incIII, .incIV, .incV, .incVI,
   .incVII, .incVIII, .incIX, .incX, .incXI, .incXII]

def dominioSancoesArt156 : List (InfracaoArt155 × Bool) :=
  todasInfracoesArt155.flatMap fun inf => [false, true].map fun j => (inf, j)

def sancaoRestritivaCabivelBool (inf : InfracaoArt155) (justificaMaisGrave : Bool) : SancaoArt156 → Bool
  | .impedimento => infracaoGrupoIIaVII inf && !justificaMaisGrave
  | .inidoneidade => infracaoGrupoVIIIaXII inf || (infracaoGrupoIIaVII inf && justificaMaisGrave)
  | _ => false

def regrasSancaoRestritivaArt156 : List (Regra (InfracaoArt155 × Bool) SancaoArt156) := [
  {
    id := "art156-par4-impedimento"
    fonte := fonteLei14133 "art. 156, § 4º" 2838 2838
    forca := .estrita
    aplica := fun (inf, j) => sancaoRestritivaCabivelBool inf j .impedimento
    conclusao := fun _ => .impedimento
  },
  {
    id := "art156-par5-inidoneidade"
    fonte := fonteLei14133 "art. 156, § 5º" 2840 2840
    forca := .estrita
    aplica := fun (inf, j) => sancaoRestritivaCabivelBool inf j .inidoneidade
    conclusao := fun _ => .inidoneidade
  }
]

def sancaoStr : SancaoArt156 → String
  | .advertencia => "advertencia"
  | .multa => "multa"
  | .impedimento => "impedimento"
  | .inidoneidade => "inidoneidade"

def conflitosLicitacoesSancoes : List PontoConflito :=
  checarDominioRegras regrasSancaoRestritivaArt156
    (fun (inf, j) => s!"infracao={infracaoStr inf}, justifica_mais_grave={j}")
    sancaoStr
    dominioSancoesArt156

theorem licitacoes_conflitos_exatos :
    todasLicitacoes.length = 960 ∧
    dominioLicitacoesAdmissiveis.length = 41 ∧
    conflitosLicitacoesArt55.length = 7 ∧
    dominioLicitacoesAdmissiveis.filter (fun l => juizoEhConflito (aplicar regrasArt55 l)) =
      listaExataConflitosLicitacoes ∧
    dominioSancoesArt156.length = 24 ∧
    conflitosLicitacoesSancoes = [] := by
  decide +kernel

theorem licitacoes_art55_caracterizacao_completa (l : Licitacao)
    (h : licitacaoAdmissivel l) :
    juizoEhConflito (aplicar regrasArt55 l) = true ↔
      l ∈ listaExataConflitosLicitacoes := by
  have hall : todasLicitacoes.all
      (fun x => !licitacaoAdmissivelBool x ||
        (juizoEhConflito (aplicar regrasArt55 x) ==
          decide (x ∈ listaExataConflitosLicitacoes))) = true := by
    decide +kernel
  have hl := List.all_eq_true.mp hall l (by
    rcases l with ⟨m, o, c, r⟩
    have hm : m ∈ todasModalidades := by cases m <;> simp [todasModalidades]
    have ho : o ∈ todosObjetos := by cases o <;> simp [todosObjetos]
    have hc : c ∈ todosCriterios := by cases c <;> simp [todosCriterios]
    have hr : r ∈ todosRegimes := by cases r <;> simp [todosRegimes]
    simp only [todasLicitacoes, List.mem_flatMap, List.mem_map]
    exact ⟨m, hm, o, ho, c, hc, r, hr, rfl⟩)
  simp only [licitacaoAdmissivel] at h
  simp only [h, Bool.not_true, Bool.false_or, beq_iff_eq] at hl
  rw [hl, decide_eq_true_eq]

/-! ## 3. Módulo `Formal.DispensaMEEPP` -/

structure EntradaArt48 where
  tabelaId : String
  tabela : TabelaValoresArt182
  modo : ModoArredondamentoCentavo
  valorCentavos : Nat
  deriving DecidableEq

def tabelasArt182ComId : List (String × TabelaValoresArt182) := [
  ("lei-14133-2021", tabelaLei14133Original),
  ("decreto-10922-2021", tabelaDecreto10922),
  ("decreto-11317-2022", tabelaDecreto11317),
  ("decreto-11871-2023", tabelaDecreto11871),
  ("decreto-12343-2024", tabelaDecreto12343),
  ("decreto-12807-2025", tabelaDecreto12807)
]

def valoresFronteiraArt48 (t : TabelaValoresArt182) : List Nat :=
  let mTrunc := tetoExclusivaMEIArt48IV t .truncar
  let mCima := tetoExclusivaMEIArt48IV t .arredondarCima
  let brutos := [
    0, 1,
    mTrunc - 1, mTrunc,
    mCima, mCima + 1,
    t.art75II,
    t.art75I - 1, t.art75I, t.art75I + 1,
    2 * t.art75I
  ]
  brutos.foldl (fun acc v => inserirUnicoNat v acc) []

def modoArredondamentoStr : ModoArredondamentoCentavo → String
  | .truncar => "truncar"
  | .arredondarCima => "arredondar_cima"

def regimeParticipacaoStr : RegimeParticipacaoLC48 → String
  | .amplaConcorrencia => "ampla_concorrencia"
  | .exclusivaMEEPP => "exclusiva_me_epp"
  | .exclusivaMEI => "exclusiva_mei"

def fmtEntradaArt48 (e : EntradaArt48) : String :=
  s!"tabela={e.tabelaId}, arredondamento={modoArredondamentoStr e.modo}, valor_centavos={e.valorCentavos}"

def dominioDispensaArt48 : List EntradaArt48 :=
  tabelasArt182ComId.flatMap fun (tid, tab) =>
    let vs := valoresFronteiraArt48 tab
    [.truncar, .arredondarCima].flatMap fun modo =>
      vs.map fun v => ⟨tid, tab, modo, v⟩

def checarEntradaArt48 (e : EntradaArt48) : Option PontoConflito :=
  checarEntradaRegras (regrasArt48PosLC238 e.tabela e.modo) (fun _ => fmtEntradaArt48 e) regimeParticipacaoStr e.valorCentavos

def conflitosDispensaArt48 : List PontoConflito :=
  dominioDispensaArt48.filterMap checarEntradaArt48

def origemArt49IVStr : OrigemDispensaArt49IV → String
  | .lei8666Art24IeII => "lei8666_art24_I_II"
  | .lei14133Art75IeII => "lei14133_art75_I_II"
  | .outraDispensaOuInexigibilidade => "outra_dispensa_ou_inexigibilidade"

def efeitoArt49IVStr : EfeitoArt49IV → String
  | .preferenciaMEEPP => "preferencia_me_epp"
  | .afastaBeneficiosArts47e48 => "afasta_beneficios_arts47_48"

def dominioDispensaArt49IV : List (OrigemDispensaArt49IV × Int) :=
  [.lei8666Art24IeII, .lei14133Art75IeII, .outraDispensaOuInexigibilidade].flatMap fun orig =>
    [dataRevogacaoLei8666 - 1, dataRevogacaoLei8666, diasNucleo 2026 6 1].map fun dia => (orig, dia)

def conflitosDispensaArt49IV : List PontoConflito :=
  checarDominioRegras [regraArt49IVLiteral]
    (fun (orig, dia) => s!"origem={origemArt49IVStr orig}, dia_nucleo={dia}")
    efeitoArt49IVStr
    dominioDispensaArt49IV

theorem dispensaMEEPP_conflitos_exatos :
    dominioDispensaArt48.length = 128 ∧
    conflitosDispensaArt48.length = 52 ∧
    dominioDispensaArt49IV.length = 9 ∧
    conflitosDispensaArt49IV = [] := by
  decide +kernel

theorem dispensaMEEPP_art48_caracterizacao_tabelas :
    ∀ p ∈ tabelasArt182ComId, ∀ modo : ModoArredondamentoCentavo, ∀ v : Nat,
      juizoEhConflito (juizoArt48PosLC238 p.2 modo v) = true ↔
        v ≤ tetoExclusivaMEIArt48IV p.2 modo := by
  intro p hp modo v
  have hord : tetoExclusivaMEIArt48IV p.2 modo ≤ p.2.art75I := by
    have hall : tabelasArt182ComId.all (fun q =>
        decide (tetoExclusivaMEIArt48IV q.2 .truncar ≤ q.2.art75I) &&
        decide (tetoExclusivaMEIArt48IV q.2 .arredondarCima ≤ q.2.art75I)) = true := by
      decide +kernel
    have hq := List.all_eq_true.mp hall p hp
    simp only [Bool.and_eq_true, decide_eq_true_eq] at hq
    cases modo
    · exact hq.1
    · exact hq.2
  constructor
  · intro hconf
    by_cases hv : v ≤ tetoExclusivaMEIArt48IV p.2 modo
    · exact hv
    · have h2 : (regraLC48IV_LC238 p.2 modo).aplica v = false := by
        simp [regraLC48IV_LC238]; omega
      unfold juizoArt48PosLC238 aplicar dispararRegras regrasArt48PosLC238 at hconf
      cases h1 : (regraLC48I_LC238 p.2).aplica v <;>
        simp [h1, h2, classificarDisparos, juizoEhConflito] at hconf
  · intro hv
    rcases colisao_deontica_art48I_vs_art48IV_lc238 p.2 modo v hord hv with ⟨ds, hds, _⟩
    rw [hds]
    rfl

theorem dispensaMEEPP_art49IV_sem_conflito_universal (x : OrigemDispensaArt49IV × Int) :
    juizoEhConflito (aplicar [regraArt49IVLiteral] x) = false := by
  rcases x with ⟨orig, dia⟩
  unfold aplicar dispararRegras
  cases h : regraArt49IVLiteral.aplica (orig, dia) <;>
    simp [h, classificarDisparos, juizoEhConflito]

/-! ## 4. Módulo `Formal.Esferas` -/

def enteStr : Ente → String
  | .uniao => "uniao"
  | .estado => "estado"
  | .df => "df"
  | .municipio => "municipio"

def compLegStr : Option CompetenciaLegislativa → String
  | none => "sem_competencia"
  | some .privativaUniao => "privativa_uniao"
  | some .concorrente => "concorrente"
  | some .localMunicipal => "local_municipal"
  | some (.residualEstado false) => "residual_estado_permitida"
  | some (.residualEstado true) => "residual_estado_vedada"

def tipoLeiStr : TipoLei → String
  | .normaGeral => "norma_geral"
  | .suplementar => "suplementar"
  | .plena => "plena"
  | .local => "local"

def statusEficaciaStr : StatusEficacia → String
  | .eficaz => "eficaz"
  | .suspensa => "suspensa"
  | .ineficaz => "ineficaz"

/-- Regras individuais de competência legislativa por dispositivo da CF/88 (espelhando `eficaciaEm`). -/
def regrasCompetenciaEsferas : List (Regra (Lei × List Lei × Int) StatusEficacia) := [
  {
    id := "cf-fora-janela-temporal"
    fonte := fonteCFArt18Caput
    forca := .estrita
    aplica := fun (l, _, t) => !ativaEm l t
    conclusao := fun _ => .ineficaz
  },
  {
    id := "cf-sem-competencia-atribuida"
    fonte := fonteCFArt18Caput
    forca := .estrita
    aplica := fun (l, _, t) => ativaEm l t && l.materia.legislativa.isNone
    conclusao := fun _ => .ineficaz
  },
  {
    id := "cf-art22-caput-privativa-uniao"
    fonte := fonteCFArt22Caput
    forca := .estrita
    aplica := fun (l, _, t) =>
      ativaEm l t && decide (l.materia.legislativa = some .privativaUniao) &&
      decide (l.ente = .uniao)
    conclusao := fun _ => .eficaz
  },
  {
    id := "cf-art22-pu-delegacao-estado"
    fonte := fonteCFArt22PU
    forca := .estrita
    aplica := fun (l, _, t) =>
      ativaEm l t && decide (l.materia.legislativa = some .privativaUniao) &&
      decide (l.ente = .estado)
    conclusao := fun (l, _, _) => if l.delegadaPorLC then .eficaz else .ineficaz
  },
  {
    id := "cf-art22-vedado-outros-entes"
    fonte := fonteCFArt22Caput
    forca := .estrita
    aplica := fun (l, _, t) =>
      ativaEm l t && decide (l.materia.legislativa = some .privativaUniao) &&
      (decide (l.ente = .df) || decide (l.ente = .municipio))
    conclusao := fun _ => .ineficaz
  },
  {
    id := "cf-art24-par1-uniao-concorrente"
    fonte := fonteCFArt24Par1
    forca := .estrita
    aplica := fun (l, _, t) =>
      ativaEm l t && decide (l.materia.legislativa = some .concorrente) &&
      decide (l.ente = .uniao)
    conclusao := fun (l, _, _) => if l.tipo == .normaGeral then .eficaz else .ineficaz
  },
  {
    id := "cf-art24-par2a4-estado-df-plena"
    fonte := fonteCFArt24Par3
    forca := .estrita
    aplica := fun (l, _, t) =>
      ativaEm l t && decide (l.materia.legislativa = some .concorrente) &&
      (decide (l.ente = .estado) || decide (l.ente = .df)) &&
      decide (l.tipo = .plena)
    conclusao := fun (l, leis, t) =>
      if !l.atendePeculiaridades then .ineficaz
      else if existeFederalGeralSupervenienteContraria leis l t then .suspensa
      else if existeFederalGeralAnteriorAtivaNoTopico leis l t then .ineficaz
      else .eficaz
  },
  {
    id := "cf-art24-par2e4-estado-df-suplementar"
    fonte := fonteCFArt24Par2
    forca := .estrita
    aplica := fun (l, _, t) =>
      ativaEm l t && decide (l.materia.legislativa = some .concorrente) &&
      (decide (l.ente = .estado) || decide (l.ente = .df)) &&
      decide (l.tipo = .suplementar)
    conclusao := fun (l, leis, t) =>
      if existeFederalGeralSupervenienteContraria leis l t then .suspensa
      else if existeFederalGeralContraria leis l t then .ineficaz
      else .eficaz
  },
  {
    id := "cf-art24-estado-df-outro-tipo"
    fonte := fonteCFArt24Caput
    forca := .estrita
    aplica := fun (l, _, t) =>
      ativaEm l t && decide (l.materia.legislativa = some .concorrente) &&
      (decide (l.ente = .estado) || decide (l.ente = .df)) &&
      !(decide (l.tipo = .plena) || decide (l.tipo = .suplementar))
    conclusao := fun _ => .ineficaz
  },
  {
    id := "cf-art30-II-municipio-concorrente"
    fonte := fonteCFArt30II
    forca := .estrita
    aplica := fun (l, _, t) =>
      ativaEm l t && decide (l.materia.legislativa = some .concorrente) &&
      decide (l.ente = .municipio)
    conclusao := fun (l, leis, t) =>
      if l.tipo != .suplementar then .ineficaz
      else if !l.noQueCouber then .ineficaz
      else if existeSuperiorContraria leis l t then .ineficaz
      else .eficaz
  },
  {
    id := "cf-art30-I-art32-par1-local"
    fonte := fonteCFArt30I
    forca := .estrita
    aplica := fun (l, _, t) =>
      ativaEm l t && decide (l.materia.legislativa = some .localMunicipal)
    conclusao := fun (l, _, _) =>
      if (l.ente == .municipio || l.ente == .df) && l.tipo == .local then .eficaz else .ineficaz
  },
  {
    id := "cf-art25-par1-art32-par1-residual"
    fonte := fonteCFArt25Par1
    forca := .estrita
    aplica := fun (l, _, t) =>
      ativaEm l t &&
      match l.materia.legislativa with
      | some (.residualEstado _) => true
      | _ => false
    conclusao := fun (l, leis, t) =>
      match l.materia.legislativa with
      | some (.residualEstado vedada) =>
        match l.ente, l.tipo with
        | .estado, _ | .df, _ => if vedada then .ineficaz else .eficaz
        | .municipio, .suplementar =>
          if vedada then .ineficaz
          else if !l.noQueCouber then .ineficaz
          else if existeSuperiorContraria leis l t then .ineficaz
          else .eficaz
        | _, _ => .ineficaz
      | _ => .ineficaz
  }
]

theorem regrasCompetenciaEsferas_sem_conflito_universal (l : Lei) (leis : List Lei) (t : Int) :
    juizoEhConflito (aplicar regrasCompetenciaEsferas (l, leis, t)) = false := by
  by_cases hat : ativaEm l t = true
  · cases hc : l.materia.legislativa with
    | none =>
      simp [aplicar, dispararRegras, regrasCompetenciaEsferas, hat, hc, classificarDisparos, juizoEhConflito]
    | some comp =>
      cases comp with
      | privativaUniao =>
        cases he : l.ente <;>
          simp [aplicar, dispararRegras, regrasCompetenciaEsferas, hat, hc, he, classificarDisparos, juizoEhConflito]
      | concorrente =>
        cases he : l.ente <;> cases ht : l.tipo <;>
          simp [aplicar, dispararRegras, regrasCompetenciaEsferas, hat, hc, he, ht, classificarDisparos, juizoEhConflito]
      | localMunicipal =>
        simp [aplicar, dispararRegras, regrasCompetenciaEsferas, hat, hc, classificarDisparos, juizoEhConflito]
      | residualEstado ved =>
        cases he : l.ente <;> cases ht : l.tipo <;>
          simp [aplicar, dispararRegras, regrasCompetenciaEsferas, hat, hc, he, ht, classificarDisparos, juizoEhConflito]
  · have hfalse : ativaEm l t = false := Bool.eq_false_iff.mpr hat
    simp [aplicar, dispararRegras, regrasCompetenciaEsferas, hfalse, classificarDisparos, juizoEhConflito]

structure CenarioParEsferas where
  lei1 : Lei
  lei2 : Lei
  dataConsulta : Int
  deriving DecidableEq

def todasCompetenciasLeg : List (Option CompetenciaLegislativa) :=
  [none, some .privativaUniao, some .concorrente, some .localMunicipal,
   some (.residualEstado false), some (.residualEstado true)]

def paresEntesFederativos : List (Ente × Ente) :=
  [(.uniao, .estado), (.uniao, .municipio), (.estado, .municipio), (.uniao, .df)]

def dominioEsferasPares : List CenarioParEsferas :=
  paresEntesFederativos.flatMap fun (e1, e2) =>
    todasCompetenciasLeg.flatMap fun comp =>
      let mat : Materia := ⟨"materia-teste", comp, false⟩
      todosTiposLei.flatMap fun t1 =>
        todosTiposLei.flatMap fun t2 =>
          [true, false].flatMap fun l1Antes =>
            [false, true].map fun deleg =>
              let ini1 : Int := if l1Antes then 2020 else 2022
              let ini2 : Int := if l1Antes then 2022 else 2020
              let del1 := if e1 == .estado then deleg else false
              let del2 := if e2 == .estado then deleg else false
              let l1 : Lei := ⟨s!"lei-{enteStr e1}", e1, mat, t1, ini1, none, 1, 10, true, true, del1⟩
              let l2 : Lei := ⟨s!"lei-{enteStr e2}", e2, mat, t2, ini2, none, 1, 20, true, true, del2⟩
              ⟨l1, l2, 2025⟩
where
  todosTiposLei : List TipoLei := [.normaGeral, .suplementar, .plena, .local]

def fonteEsferaLei (l : Lei) : Fonte :=
  match l.materia.legislativa, l.ente with
  | some .privativaUniao, .uniao => fonteCFArt22Caput
  | some .privativaUniao, .estado => fonteCFArt22PU
  | some .concorrente, .uniao => fonteCFArt24Par1
  | some .concorrente, .estado => if l.tipo == .plena then fonteCFArt24Par3 else fonteCFArt24Par2
  | some .concorrente, .df => if l.tipo == .plena then fonteCFArt24Par3 else fonteCFArt24Par2
  | some .concorrente, .municipio => fonteCFArt30II
  | some .localMunicipal, .municipio => fonteCFArt30I
  | some .localMunicipal, .df => fonteCFArt32Par1
  | some (.residualEstado _), .estado => fonteCFArt25Par1
  | some (.residualEstado _), .df => fonteCFArt32Par1
  | some (.residualEstado _), .municipio => fonteCFArt30II
  | _, _ => fonteCFArt18Caput

def fmtCenarioParEsferas (c : CenarioParEsferas) : String :=
  s!"comp={compLegStr c.lei1.materia.legislativa}, " ++
  s!"lei1=({enteStr c.lei1.ente}, {tipoLeiStr c.lei1.tipo}, inicio={c.lei1.inicio}, delegada={c.lei1.delegadaPorLC}, regra={c.lei1.regra}), " ++
  s!"lei2=({enteStr c.lei2.ente}, {tipoLeiStr c.lei2.tipo}, inicio={c.lei2.inicio}, delegada={c.lei2.delegadaPorLC}, regra={c.lei2.regra})"

def checarParEsferas (c : CenarioParEsferas) : Option PontoConflito :=
  let leis := [c.lei1, c.lei2]
  let s1 := eficaciaEm c.lei1 leis c.dataConsulta
  let s2 := eficaciaEm c.lei2 leis c.dataConsulta
  if s1 == .eficaz && s2 == .eficaz &&
     mesmaMateriaLegislativa c.lei1.materia c.lei2.materia &&
     c.lei1.topico == c.lei2.topico &&
     c.lei1.regra != c.lei2.regra then
    some ⟨fmtCenarioParEsferas c, [
      ⟨c.lei1.id, fonteEsferaLei c.lei1, s!"eficaz (regra={c.lei1.regra})"⟩,
      ⟨c.lei2.id, fonteEsferaLei c.lei2, s!"eficaz (regra={c.lei2.regra})"⟩
    ]⟩
  else
    none

def conflitosEsferasCoexistencia : List PontoConflito :=
  dominioEsferasPares.filterMap checarParEsferas

def dominioEsferasIndividual : List (Lei × List Lei × Int) :=
  dominioEsferasPares.map fun c => (c.lei1, [c.lei1, c.lei2], c.dataConsulta)

def conflitosEsferasIndividual : List PontoConflito :=
  checarDominioRegras regrasCompetenciaEsferas
    (fun (l, _, t) => s!"ente={enteStr l.ente}, comp={compLegStr l.materia.legislativa}, tipo={tipoLeiStr l.tipo}, t={t}")
    statusEficaciaStr
    dominioEsferasIndividual

theorem esferas_coexistencia_conflitos_exatos :
    dominioEsferasPares.length = 1536 ∧
    conflitosEsferasIndividual = [] ∧
    conflitosEsferasCoexistencia.length = 32 ∧
    (conflitosEsferasCoexistencia.all fun pc =>
      let ids := pc.disparos.map RegraDisparada.id
      decide (ids = ["lei-uniao", "lei-estado"])) = true ∧
    (dominioEsferasPares.filter (fun c => (checarParEsferas c).isSome)).all
      (fun c => decide (c.lei1.materia.legislativa = some .privativaUniao) &&
        decide (c.lei1.ente = .uniao) && decide (c.lei2.ente = .estado) &&
        c.lei2.delegadaPorLC) = true := by
  decide +kernel

theorem esferas_coexistencia_universal_sem_privativa_delegada
    (l₁ l₂ : Lei) (t : Int)
    (harranjo : (l₁.ente = .uniao ∧ l₂.ente = .estado) ∨
                (l₁.ente = .uniao ∧ l₂.ente = .municipio) ∨
                (l₁.ente = .estado ∧ l₂.ente = .municipio) ∨
                (l₁.ente = .uniao ∧ l₂.ente = .df))
    (hmat : mesmaMateriaLegislativa l₁.materia l₂.materia = true)
    (htop : l₁.topico = l₂.topico)
    (hreg : l₁.regra ≠ l₂.regra)
    (hnoDeleg : ¬ (l₁.materia.legislativa = some .privativaUniao ∧ l₂.delegadaPorLC = true)) :
    ¬ (eficaciaEm l₁ [l₁, l₂] t = .eficaz ∧ eficaciaEm l₂ [l₁, l₂] t = .eficaz) := by
  intro ⟨he1, he2⟩
  have hmeq : l₁.materia.legislativa = l₂.materia.legislativa := by
    simp only [mesmaMateriaLegislativa, Bool.and_eq_true, decide_eq_true_eq] at hmat
    exact hmat.2
  have hmid : l₁.materia.id = l₂.materia.id := by
    simp only [mesmaMateriaLegislativa, Bool.and_eq_true, decide_eq_true_eq] at hmat
    exact hmat.1
  by_cases ha1 : ativaEm l₁ t = true
  · by_cases ha2 : ativaEm l₂ t = true
    · rcases harranjo with ⟨hu, he⟩ | ⟨hu, hm⟩ | ⟨he, hm⟩ | ⟨hu, hdf⟩
      · cases hc : l₁.materia.legislativa with
        | none =>
          simp [eficaciaEm, ha1, hc] at he1
        | some comp =>
          cases comp with
          | privativaUniao =>
            cases hd2 : l₂.delegadaPorLC
            · simp [eficaciaEm, ha2, ← hmeq, hc, he, hd2] at he2
            · exact hnoDeleg ⟨hc, hd2⟩
          | concorrente =>
            have ht1 : l₁.tipo = .normaGeral := by
              cases htt : l₁.tipo <;> simp [eficaciaEm, ha1, hc, hu, htt] at he1 <;> rfl
            have hfg : federalGeralContraria l₁ l₂ t = true := by
              simp [federalGeralContraria, federalGeralAtivaNoTopico, hu, hmat, ht1, ha1, htop, hreg]
            have hexContr : existeFederalGeralContraria [l₁, l₂] l₂ t = true := by
              simp [existeFederalGeralContraria, hfg]
            cases htt2 : l₂.tipo <;> simp [eficaciaEm, ha2, ← hmeq, hc, he, htt2] at he2
            · -- suplementar
              by_cases hsup : existeFederalGeralSupervenienteContraria [l₁, l₂] l₂ t = true
              · simp [hsup] at he2
              · simp [hsup, hexContr] at he2
            · -- plena
              by_cases hpec : l₂.atendePeculiaridades = true
              · by_cases hsup : existeFederalGeralSupervenienteContraria [l₁, l₂] l₂ t = true
                · simp [hpec, hsup] at he2
                · by_cases hant : existeFederalGeralAnteriorAtivaNoTopico [l₁, l₂] l₂ t = true
                  · simp [hpec, hsup, hant] at he2
                  · by_cases hle : l₁.inicio ≤ l₂.inicio
                    · have hant' : existeFederalGeralAnteriorAtivaNoTopico [l₁, l₂] l₂ t = true := by
                        simp [existeFederalGeralAnteriorAtivaNoTopico, federalGeralAtivaNoTopico,
                          hu, hmat, ht1, ha1, htop, hle]
                      exact absurd hant' hant
                    · have hlt : l₂.inicio < l₁.inicio := by omega
                      have hsup' : existeFederalGeralSupervenienteContraria [l₁, l₂] l₂ t = true := by
                        simp only [existeFederalGeralSupervenienteContraria, List.any_cons, Bool.or_eq_true]
                        left
                        simp [federalGeralSupervenienteContraria, hfg, hlt]
                      exact absurd hsup' hsup
              · have hpf : l₂.atendePeculiaridades = false := Bool.eq_false_iff.mpr hpec
                simp [hpf] at he2
          | localMunicipal =>
            simp [eficaciaEm, ha1, hc, hu] at he1
          | residualEstado ved =>
            simp [eficaciaEm, ha1, hc, hu] at he1
      · cases hc : l₁.materia.legislativa with
        | none => simp [eficaciaEm, ha1, hc] at he1
        | some comp =>
          cases comp with
          | privativaUniao => simp [eficaciaEm, ha2, ← hmeq, hc, hm] at he2
          | concorrente =>
            have ht1 : l₁.tipo = .normaGeral := by
              cases htt : l₁.tipo <;> simp [eficaciaEm, ha1, hc, hu, htt] at he1 <;> rfl
            have ht2 : l₂.tipo = .suplementar := by
              cases htt : l₂.tipo <;> simp [eficaciaEm, ha2, ← hmeq, hc, hm, htt] at he2 <;> rfl
            have hsup : superiorContraria [l₁, l₂] l₁ l₂ t = true := by
              simp [superiorContraria, superiorEficaz, ha1, hc, hu, ht1, hmat, htop, hreg]
            have hex : existeSuperiorContraria [l₁, l₂] l₂ t = true := by
              simp [existeSuperiorContraria, hsup]
            simp [eficaciaEm, ha2, ← hmeq, hc, hm, ht2, hex] at he2
          | localMunicipal => simp [eficaciaEm, ha1, hc, hu] at he1
          | residualEstado ved => simp [eficaciaEm, ha1, hc, hu] at he1
      · cases hc : l₁.materia.legislativa with
        | none => simp [eficaciaEm, ha1, hc] at he1
        | some comp =>
          cases comp with
          | privativaUniao => simp [eficaciaEm, ha2, ← hmeq, hc, hm] at he2
          | concorrente =>
            have ht2 : l₂.tipo = .suplementar := by
              cases htt : l₂.tipo <;> simp [eficaciaEm, ha2, ← hmeq, hc, hm, htt] at he2 <;> rfl
            have hsupEf : superiorEficaz [l₁, l₂] l₁ t = true := by
              cases htt1 : l₁.tipo <;> simp [eficaciaEm, ha1, hc, he, htt1] at he1
              · -- suplementar
                split at he1
                · simp at he1
                · split at he1
                  · simp at he1
                  · rename_i hnoSup hnoContr
                    simp [superiorEficaz, ha1, hc, he, htt1, hnoSup, hnoContr]
              · -- plena
                split at he1
                · simp at he1
                · split at he1
                  · simp at he1
                  · split at he1
                    · simp at he1
                    · rename_i hpec hnoSup hnoAnt
                      simp [superiorEficaz, ha1, hc, he, htt1, hpec, hnoSup, hnoAnt]
            have hex : existeSuperiorContraria [l₁, l₂] l₂ t = true := by
              simp [existeSuperiorContraria, superiorContraria, hsupEf, hmat, htop, hreg]
            simp [eficaciaEm, ha2, ← hmeq, hc, hm, ht2, hex] at he2
          | localMunicipal => simp [eficaciaEm, ha1, hc, he] at he1
          | residualEstado ved =>
            cases ved
            · have hsupEf : superiorEficaz [l₁, l₂] l₁ t = true := by
                simp [superiorEficaz, ha1, hc, he]
              have hex : existeSuperiorContraria [l₁, l₂] l₂ t = true := by
                simp [existeSuperiorContraria, superiorContraria, hsupEf, hmat, htop, hreg]
              cases htt2 : l₂.tipo <;> simp [eficaciaEm, ha2, ← hmeq, hc, hm, htt2, hex] at he2
            · simp [eficaciaEm, ha1, hc, he] at he1
      · cases hc : l₁.materia.legislativa with
        | none => simp [eficaciaEm, ha1, hc] at he1
        | some comp =>
          cases comp with
          | privativaUniao => simp [eficaciaEm, ha2, ← hmeq, hc, hdf] at he2
          | concorrente =>
            have ht1 : l₁.tipo = .normaGeral := by
              cases htt : l₁.tipo <;> simp [eficaciaEm, ha1, hc, hu, htt] at he1 <;> rfl
            have hfg : federalGeralContraria l₁ l₂ t = true := by
              simp [federalGeralContraria, federalGeralAtivaNoTopico, hu, hmat, ht1, ha1, htop, hreg]
            have hexContr : existeFederalGeralContraria [l₁, l₂] l₂ t = true := by
              simp [existeFederalGeralContraria, hfg]
            cases htt2 : l₂.tipo <;> simp [eficaciaEm, ha2, ← hmeq, hc, hdf, htt2] at he2
            · -- suplementar
              by_cases hsup : existeFederalGeralSupervenienteContraria [l₁, l₂] l₂ t = true
              · simp [hsup] at he2
              · simp [hsup, hexContr] at he2
            · -- plena
              by_cases hpec : l₂.atendePeculiaridades = true
              · by_cases hsup : existeFederalGeralSupervenienteContraria [l₁, l₂] l₂ t = true
                · simp [hpec, hsup] at he2
                · by_cases hant : existeFederalGeralAnteriorAtivaNoTopico [l₁, l₂] l₂ t = true
                  · simp [hpec, hsup, hant] at he2
                  · by_cases hle : l₁.inicio ≤ l₂.inicio
                    · have hant' : existeFederalGeralAnteriorAtivaNoTopico [l₁, l₂] l₂ t = true := by
                        simp [existeFederalGeralAnteriorAtivaNoTopico, federalGeralAtivaNoTopico,
                          hu, hmat, ht1, ha1, htop, hle]
                      exact absurd hant' hant
                    · have hlt : l₂.inicio < l₁.inicio := by omega
                      have hsup' : existeFederalGeralSupervenienteContraria [l₁, l₂] l₂ t = true := by
                        simp only [existeFederalGeralSupervenienteContraria, List.any_cons, Bool.or_eq_true]
                        left
                        simp [federalGeralSupervenienteContraria, hfg, hlt]
                      exact absurd hsup' hsup
              · have hpf : l₂.atendePeculiaridades = false := Bool.eq_false_iff.mpr hpec
                simp [hpf] at he2
          | localMunicipal => simp [eficaciaEm, ha1, hc, hu] at he1
          | residualEstado ved => simp [eficaciaEm, ha1, hc, hu] at he1
    · have hf : ativaEm l₂ t = false := Bool.eq_false_iff.mpr ha2
      simp [eficaciaEm, hf] at he2
  · have hf : ativaEm l₁ t = false := Bool.eq_false_iff.mpr ha1
    simp [eficaciaEm, hf] at he1

/-! ## 5. Módulo `Formal.Lindb` -/

structure EstadoVigenciaLindb where
  cenarioNome : String
  norma : NormaId
  inicioVigencia : Int
  eventos : List EventoNormativo
  t : Int
  deriving DecidableEq

private def maxRevOpt (e : EstadoVigenciaLindb) : Option Int :=
  (e.eventos.filterMap fun ev =>
    match ev with
    | .revogacao _ alvo d => if alvo == e.norma && d ≤ e.t then some d else none
    | _ => none).foldl (fun acc d => match acc with | none => some d | some m => some (max d m)) none

private def maxRestOpt (e : EstadoVigenciaLindb) : Option Int :=
  (e.eventos.filterMap fun ev =>
    match ev with
    | .restauracaoExpressa _ alvo d => if alvo == e.norma && d ≤ e.t then some d else none
    | _ => none).foldl (fun acc d => match acc with | none => some d | some m => some (max d m)) none

def regrasLindbVigencia : List (Regra EstadoVigenciaLindb Bool) := [
  {
    id := "lindb-art1-vacatio"
    fonte := fonteLindbArt1Caput
    forca := .estrita
    aplica := fun e => decide (e.t < e.inicioVigencia)
    conclusao := fun _ => false
  },
  {
    id := "lindb-art2-caput-vigente"
    fonte := fonteLindbArt2Caput
    forca := .estrita
    aplica := fun e => decide (e.inicioVigencia ≤ e.t) && (maxRevOpt e).isNone
    conclusao := fun _ => true
  },
  {
    id := "lindb-art2-par3-revogada"
    fonte := fonteLindbArt2Par3
    forca := .estrita
    aplica := fun e =>
      decide (e.inicioVigencia ≤ e.t) &&
      match maxRevOpt e, maxRestOpt e with
      | some _, none => true
      | some dRev, some dRest => decide (dRest < dRev)
      | none, _ => false
    conclusao := fun _ => false
  },
  {
    id := "lindb-art2-par3-restaurada"
    fonte := fonteLindbArt2Par3
    forca := .estrita
    aplica := fun e =>
      decide (e.inicioVigencia ≤ e.t) &&
      match maxRevOpt e, maxRestOpt e with
      | some dRev, some dRest => decide (dRev ≤ dRest)
      | _, _ => false
    conclusao := fun _ => true
  }
]

structure EstadoRepublicacaoLindb where
  publicacao : Int
  republicacao : Int
  prazoDias : Int
  deriving DecidableEq

def regrasLindbRepublicacao : List (Regra EstadoRepublicacaoLindb Int) := [
  {
    id := "lindb-art1-par3-republicacao-reinicia"
    fonte := fonteLindbArt1Par3
    forca := .estrita
    aplica := fun e => decide (e.republicacao < inicioVigenciaVacatio e.publicacao e.prazoDias)
    conclusao := fun e => inicioVigenciaVacatio e.republicacao e.prazoDias
  },
  {
    id := "lindb-art1-par4-republicacao-na-vigencia"
    fonte := fonteLindbArt1Par4
    forca := .estrita
    aplica := fun e => decide (inicioVigenciaVacatio e.publicacao e.prazoDias ≤ e.republicacao)
    conclusao := fun e => inicioVigenciaVacatio e.publicacao e.prazoDias
  }
]

def cadeiasEventosLindb : List (String × List EventoNormativo) := [
  ("sem_eventos", []),
  ("revogacao_simples", [.revogacao "B" "A" 15]),
  ("cadeia_sem_repristinacao_A_B_C", [.revogacao "B" "A" 15, .revogacao "C" "B" 25]),
  ("revogacao_depois_restauracao", [.revogacao "B" "A" 15, .restauracaoExpressa "C" "A" 25]),
  ("restauracao_depois_nova_revogacao",
    [.revogacao "B" "A" 15, .restauracaoExpressa "C" "A" 25, .revogacao "D" "A" 30]),
  ("revogacao_e_restauracao_mesmo_dia", [.revogacao "B" "A" 20, .restauracaoExpressa "C" "A" 20]),
  ("disposicao_a_par", [.disposicaoAPar "D" "A" 15]),
  ("revogacao_e_disposicao_a_par", [.revogacao "B" "A" 15, .disposicaoAPar "D" "A" 20])
]

def dominioLindbVigencia : List EstadoVigenciaLindb :=
  cadeiasEventosLindb.flatMap fun (nome, evs) =>
    ([9, 10, 15, 20, 25, 30] : List Int).map fun t => ⟨nome, "A", 10, evs, t⟩

def dominioLindbRepublicacao : List EstadoRepublicacaoLindb :=
  ([1, 30, 45] : List Int).flatMap fun n =>
    ([99, 100, 101, 100 + n - 1, 100 + n, 100 + n + 1] : List Int).map fun r => ⟨100, r, n⟩

def conflitosLindbVigencia : List PontoConflito :=
  checarDominioRegras regrasLindbVigencia
    (fun e => s!"cenario={e.cenarioNome}, inicio={e.inicioVigencia}, t={e.t}")
    (fun b => if b then "vigente" else "nao_vigente")
    dominioLindbVigencia

def conflitosLindbRepublicacao : List PontoConflito :=
  checarDominioRegras regrasLindbRepublicacao
    (fun e => s!"publicacao={e.publicacao}, republicacao={e.republicacao}, prazo={e.prazoDias}")
    (fun d => s!"inicio_vigencia={d}")
    dominioLindbRepublicacao

theorem lindb_sem_conflito_dominio :
    dominioLindbVigencia.length = 48 ∧
    dominioLindbRepublicacao.length = 18 ∧
    conflitosLindbVigencia = [] ∧
    conflitosLindbRepublicacao = [] := by
  decide +kernel

theorem lindb_vigencia_sem_conflito_universal (e : EstadoVigenciaLindb) :
    juizoEhConflito (aplicar regrasLindbVigencia e) = false := by
  unfold aplicar dispararRegras regrasLindbVigencia
  by_cases ht : e.t < e.inicioVigencia
  · have hn : ¬ e.inicioVigencia ≤ e.t := by omega
    simp [ht, hn, classificarDisparos, juizoEhConflito]
  · have hle : e.inicioVigencia ≤ e.t := by omega
    cases hr : maxRevOpt e with
    | none =>
      simp [ht, hle, hr, classificarDisparos, juizoEhConflito]
    | some dRev =>
      cases hs : maxRestOpt e with
      | none =>
        simp [ht, hle, hr, hs, classificarDisparos, juizoEhConflito]
      | some dRest =>
        by_cases hcmp : dRev ≤ dRest
        · have hnot : ¬ dRest < dRev := by omega
          simp [ht, hle, hr, hs, hcmp, hnot, classificarDisparos, juizoEhConflito]
        · have hlt : dRest < dRev := by omega
          simp [ht, hle, hr, hs, hcmp, hlt, classificarDisparos, juizoEhConflito]

theorem lindb_republicacao_sem_conflito_universal (e : EstadoRepublicacaoLindb) :
    juizoEhConflito (aplicar regrasLindbRepublicacao e) = false := by
  unfold aplicar dispararRegras regrasLindbRepublicacao
  by_cases h : e.republicacao < inicioVigenciaVacatio e.publicacao e.prazoDias
  · have hn : ¬ inicioVigenciaVacatio e.publicacao e.prazoDias ≤ e.republicacao := by omega
    simp [h, hn, classificarDisparos, juizoEhConflito]
  · have hge : inicioVigenciaVacatio e.publicacao e.prazoDias ≤ e.republicacao := by omega
    simp [h, hge, classificarDisparos, juizoEhConflito]

#auditar_axiomas

end Formal.Contradicoes