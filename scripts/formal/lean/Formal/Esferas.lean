import Init.Omega
import Lean.Elab.Tactic.Decide
import Formal.Auditoria
import Formal.Nucleo

namespace Formal.Esferas

open Formal.Nucleo

def fonteCFArt18Caput : Fonte :=
  ⟨"federal/br-federal-constituicao-1988-10-05.md", "art. 18, caput", 591, 591⟩

def fonteCFArt22Caput : Fonte :=
  ⟨"federal/br-federal-constituicao-1988-10-05.md", "art. 22, caput", 715, 715⟩

def fonteCFArt22PU : Fonte :=
  ⟨"federal/br-federal-constituicao-1988-10-05.md", "art. 22, parágrafo único", 777, 777⟩

def fonteCFArt23Caput : Fonte :=
  ⟨"federal/br-federal-constituicao-1988-10-05.md", "art. 23, caput", 779, 779⟩

def fonteCFArt23PU : Fonte :=
  ⟨"federal/br-federal-constituicao-1988-10-05.md", "art. 23, parágrafo único", 805, 805⟩

def fonteCFArt24Caput : Fonte :=
  ⟨"federal/br-federal-constituicao-1988-10-05.md", "art. 24, caput", 807, 807⟩

def fonteCFArt24Par1 : Fonte :=
  ⟨"federal/br-federal-constituicao-1988-10-05.md", "art. 24, § 1º", 841, 841⟩

def fonteCFArt24Par2 : Fonte :=
  ⟨"federal/br-federal-constituicao-1988-10-05.md", "art. 24, § 2º", 843, 843⟩

def fonteCFArt24Par3 : Fonte :=
  ⟨"federal/br-federal-constituicao-1988-10-05.md", "art. 24, § 3º", 845, 845⟩

def fonteCFArt24Par4 : Fonte :=
  ⟨"federal/br-federal-constituicao-1988-10-05.md", "art. 24, § 4º", 847, 847⟩

def fonteCFArt25Caput : Fonte :=
  ⟨"federal/br-federal-constituicao-1988-10-05.md", "art. 25, caput", 853, 853⟩

def fonteCFArt25Par1 : Fonte :=
  ⟨"federal/br-federal-constituicao-1988-10-05.md", "art. 25, § 1º", 855, 855⟩

def fonteCFArt30Caput : Fonte :=
  ⟨"federal/br-federal-constituicao-1988-10-05.md", "art. 30, caput", 1007, 1007⟩

def fonteCFArt30I : Fonte :=
  ⟨"federal/br-federal-constituicao-1988-10-05.md", "art. 30, I", 1009, 1009⟩

def fonteCFArt30II : Fonte :=
  ⟨"federal/br-federal-constituicao-1988-10-05.md", "art. 30, II", 1011, 1011⟩

def fonteCFArt32Par1 : Fonte :=
  ⟨"federal/br-federal-constituicao-1988-10-05.md", "art. 32, § 1º", 1047, 1047⟩

inductive Ente where
  | uniao
  | estado
  | df
  | municipio
  deriving DecidableEq

inductive CompetenciaLegislativa where
  | privativaUniao
  | concorrente
  | localMunicipal
  | residualEstado (vedadaConstituicao : Bool)
  deriving DecidableEq

/-- Matéria com repartição legislativa opcional e marcação independente de competência
administrativa comum (art. 23), evitando que a etiqueta do art. 23 apague a competência
legislativa concorrente sobre o mesmo tema. -/
structure Materia where
  id : String
  legislativa : Option CompetenciaLegislativa
  comumArt23 : Bool
  deriving DecidableEq

inductive TipoLei where
  | normaGeral
  | suplementar
  | plena
  | local
  deriving DecidableEq

structure Lei where
  id : String
  ente : Ente
  materia : Materia
  tipo : TipoLei
  inicio : Int
  fim : Option Int
  topico : Nat
  regra : Nat
  atendePeculiaridades : Bool := true
  noQueCouber : Bool := true
  delegadaPorLC : Bool := false
  deriving DecidableEq

inductive StatusEficacia where
  | eficaz
  | suspensa
  | ineficaz
  deriving DecidableEq

/-- Intervalo simples `[inicio, fim)` de atividade temporal da lei (diferente de `Lindb.vigenteEm`,
que modela cadeias de revogação e restauração expressa). -/
def ativaEm (l : Lei) (t : Int) : Bool :=
  decide (l.inicio ≤ t) &&
  match l.fim with
  | none => true
  | some f => decide (t < f)

def federalGeralSupervenienteContraria (f l : Lei) (t : Int) : Bool :=
  decide (f.ente = .uniao) &&
  decide (f.materia = l.materia) &&
  decide (f.tipo = .normaGeral) &&
  decide (l.inicio < f.inicio) &&
  ativaEm f t &&
  decide (f.topico = l.topico) &&
  decide (f.regra ≠ l.regra)

def existeFederalGeralSupervenienteContraria (leis : List Lei) (l : Lei) (t : Int) : Bool :=
  leis.any fun f => federalGeralSupervenienteContraria f l t

def superiorContraria (leis : List Lei) (s l : Lei) (t : Int) : Bool :=
  (decide (s.ente = .uniao) || decide (s.ente = .estado)) &&
  decide (s.materia = l.materia) &&
  ativaEm s t &&
  !(decide (s.ente = .estado) && decide (s.tipo = .plena) &&
    existeFederalGeralSupervenienteContraria leis s t) &&
  decide (s.topico = l.topico) &&
  decide (s.regra ≠ l.regra)

def existeSuperiorContraria (leis : List Lei) (l : Lei) (t : Int) : Bool :=
  leis.any fun s => superiorContraria leis s l t

/-- Decide o status de eficácia de `l` na data `t` dado o conjunto `leis` de leis do ordenamento,
segundo a repartição de competências da CF/88 (arts. 18, 22, 23, 24, 25, 30 e 32 § 1º).
Não modela controle de constitucionalidade (ADI) nem jurisprudência do STF. -/
def eficaciaEm (l : Lei) (leis : List Lei) (t : Int) : StatusEficacia :=
  if !ativaEm l t then
    .ineficaz
  else
    match l.materia.legislativa, l.ente, l.tipo with
    | none, _, _ => .ineficaz
    | some .privativaUniao, .uniao, _ => .eficaz
    | some .privativaUniao, .estado, _
    | some .privativaUniao, .df, _ =>
      if l.delegadaPorLC then .eficaz else .ineficaz
    | some .privativaUniao, .municipio, _ => .ineficaz
    | some .concorrente, .uniao, .normaGeral => .eficaz
    | some .concorrente, .uniao, _ => .ineficaz
    | some .concorrente, .estado, .plena
    | some .concorrente, .df, .plena =>
      if !l.atendePeculiaridades then .ineficaz
      else if existeFederalGeralSupervenienteContraria leis l t then .suspensa
      else .eficaz
    | some .concorrente, .estado, .suplementar
    | some .concorrente, .df, .suplementar => .eficaz
    | some .concorrente, .municipio, .suplementar =>
      if !l.noQueCouber then .ineficaz
      else if existeSuperiorContraria leis l t then .ineficaz
      else .eficaz
    | some .concorrente, _, _ => .ineficaz
    | some .localMunicipal, .municipio, .local
    | some .localMunicipal, .df, .local => .eficaz
    | some .localMunicipal, _, _ => .ineficaz
    | some (.residualEstado vedada), .estado, _
    | some (.residualEstado vedada), .df, _ =>
      if vedada then .ineficaz else .eficaz
    | some (.residualEstado false), .municipio, .suplementar =>
      if !l.noQueCouber then .ineficaz
      else if existeSuperiorContraria leis l t then .ineficaz
      else .eficaz
    | some (.residualEstado _), _, _ => .ineficaz

private theorem existeFederalGeralSupervenienteContraria_eq_false
    (leis : List Lei) (l : Lei) (t : Int)
    (h : ∀ f ∈ leis, f.ente = .uniao → f.materia = l.materia → f.tipo = .normaGeral →
      l.inicio < f.inicio → ativaEm f t = true → f.topico = l.topico → f.regra = l.regra) :
    existeFederalGeralSupervenienteContraria leis l t = false := by
  unfold existeFederalGeralSupervenienteContraria
  rw [List.any_eq_false]
  intro f hf
  unfold federalGeralSupervenienteContraria
  by_cases he : f.ente = .uniao
  · by_cases hm : f.materia = l.materia
    · by_cases htp : f.tipo = .normaGeral
      · by_cases hsup : l.inicio < f.inicio
        · by_cases hat : ativaEm f t = true
          · by_cases htop : f.topico = l.topico
            · simp [he, hm, htp, hsup, hat, htop, h f hf he hm htp hsup hat htop]
            · simp [htop]
          · simp [hat]
        · simp [hsup]
      · simp [htp]
    · simp [hm]
  · simp [he]

/-- Garante, para quaisquer leis e data `t` em matéria concorrente, que a superveniência
(`le.inicio < lf.inicio`) de lei federal de normas gerais ativa e contrária no mesmo tópico
(`lf.topico = le.topico ∧ lf.regra ≠ le.regra`) suspende a eficácia da lei estadual plena
(`.suspensa`), ao passo que outra lei estadual plena em tópico distinto ou com regra compatível
permanece `.eficaz` ("no que lhe for contrário", CF/88 art. 24, § 4º); não modela retorno
automático pós-revogação federal nem delimitação jurisprudencial de "norma geral" (fidelidade
ao texto depende de leitura humana). -/
theorem cf_art24_par4_suspensao_no_contrario
    (le leCompat lf : Lei) (leis : List Lei) (t : Int)
    (hcomp : le.materia.legislativa = some .concorrente)
    (hente : le.ente = .estado) (htipo : le.tipo = .plena)
    (hpec : le.atendePeculiaridades = true) (hat : ativaEm le t = true)
    (hlf_mem : lf ∈ leis) (hlf_ente : lf.ente = .uniao)
    (hlf_mat : lf.materia = le.materia) (hlf_tipo : lf.tipo = .normaGeral)
    (hlf_sup : le.inicio < lf.inicio) (hlf_at : ativaEm lf t = true)
    (hlf_top : lf.topico = le.topico) (hlf_contr : lf.regra ≠ le.regra)
    (hc_mat : leCompat.materia = le.materia) (hc_ente : leCompat.ente = .estado)
    (hc_tipo : leCompat.tipo = .plena) (hc_pec : leCompat.atendePeculiaridades = true)
    (hc_at : ativaEm leCompat t = true)
    (hc_semContr : ∀ f ∈ leis, f.ente = .uniao → f.materia = leCompat.materia →
      f.tipo = .normaGeral → leCompat.inicio < f.inicio → ativaEm f t = true →
      f.topico = leCompat.topico → f.regra = leCompat.regra) :
    eficaciaEm le leis t = .suspensa ∧ eficaciaEm leCompat leis t = .eficaz := by
  have hex : existeFederalGeralSupervenienteContraria leis le t = true := by
    unfold existeFederalGeralSupervenienteContraria
    rw [List.any_eq_true]
    exact ⟨lf, hlf_mem, by
      unfold federalGeralSupervenienteContraria
      simp [hlf_ente, hlf_mat, hlf_tipo, hlf_sup, hlf_at, hlf_top, hlf_contr]⟩
  have hno := existeFederalGeralSupervenienteContraria_eq_false leis leCompat t hc_semContr
  constructor
  · unfold eficaciaEm
    simp [hat, hcomp, hente, htipo, hpec, hex]
  · unfold eficaciaEm
    simp [hc_at, hc_mat, hcomp, hc_ente, hc_tipo, hc_pec, hno]

/-- Garante, para quaisquer leis `lf, le ∈ leis` ativas em `t` sobre matéria concorrente, que
a lei federal de normas gerais e a lei estadual suplementar coexistem como `.eficaz`
(CF/88 art. 24, §§ 1º e 2º), mesmo que tenham regras distintas no mesmo tópico (pois a norma
geral não exclui a competência suplementar); não garante ausência de conflito interpretativo
no caso concreto (fidelidade ao texto depende de leitura humana). -/
theorem cf_art24_par1_par2_coexistencia_suplementar
    (lf le : Lei) (leis : List Lei) (t : Int)
    (hcomp : lf.materia.legislativa = some .concorrente)
    (hmat : le.materia = lf.materia)
    (_hlf_mem : lf ∈ leis) (_hle_mem : le ∈ leis)
    (hlf_ente : lf.ente = .uniao) (hlf_tipo : lf.tipo = .normaGeral) (hlf_at : ativaEm lf t = true)
    (hle_ente : le.ente = .estado) (hle_tipo : le.tipo = .suplementar) (hle_at : ativaEm le t = true) :
    eficaciaEm lf leis t = .eficaz ∧ eficaciaEm le leis t = .eficaz := by
  constructor
  · unfold eficaciaEm
    simp [hlf_at, hcomp, hlf_ente, hlf_tipo]
  · unfold eficaciaEm
    simp [hle_at, hmat, hcomp, hle_ente, hle_tipo]

/-- Garante, para qualquer `leis` e `t` com `l` ativa em matéria privativa da União (CF/88
art. 22, caput e parágrafo único), que lei estadual só é `.eficaz` se houver delegação por
lei complementar (`delegadaPorLC = true`), enquanto lei municipal é sempre `.ineficaz`
(o parágrafo único autoriza apenas os Estados); não modela conteúdo específico da LC delegante
nem substitui a leitura humana do texto constitucional. -/
theorem cf_art22_privativa_e_delegacao_lc
    (le lm : Lei) (leis : List Lei) (t : Int)
    (hle_comp : le.materia.legislativa = some .privativaUniao)
    (hle_ente : le.ente = .estado) (hle_at : ativaEm le t = true)
    (hlm_comp : lm.materia.legislativa = some .privativaUniao)
    (hlm_ente : lm.ente = .municipio) (hlm_at : ativaEm lm t = true) :
    (eficaciaEm le leis t = .eficaz ↔ le.delegadaPorLC = true) ∧
    eficaciaEm lm leis t = .ineficaz := by
  constructor
  · unfold eficaciaEm
    cases hdel : le.delegadaPorLC <;> simp [hle_at, hle_comp, hle_ente]
  · unfold eficaciaEm
    simp [hlm_at, hlm_comp, hlm_ente]

/-- Garante, para qualquer `leis` e `t` com `lm` ativa (suplementar municipal, CF/88 art. 30, II),
que `lm` é `.ineficaz` sempre que não couber (`noQueCouber = false`) ou existir lei federal ou
estadual (inclusive suplementar) ativa, não suspensa e contrária no mesmo tópico em `leis`; não
garante critérios materiais do "no que couber" nem substitui a leitura humana da CF/88. -/
theorem cf_art30_II_suplementar_municipal_cede_a_superior_contraria
    (lm ls : Lei) (leis : List Lei) (t : Int)
    (hcomp : lm.materia.legislativa = some .concorrente ∨
      lm.materia.legislativa = some (.residualEstado false))
    (hente : lm.ente = .municipio) (htipo : lm.tipo = .suplementar)
    (hat : ativaEm lm t = true)
    (hls_mem : ls ∈ leis)
    (hls_ente : ls.ente = .uniao ∨ ls.ente = .estado)
    (hls_mat : ls.materia = lm.materia)
    (hls_at : ativaEm ls t = true)
    (hls_naoSusp : (decide (ls.ente = .estado) && decide (ls.tipo = .plena) &&
      existeFederalGeralSupervenienteContraria leis ls t) = false)
    (hls_top : ls.topico = lm.topico) (hls_contr : ls.regra ≠ lm.regra) :
    eficaciaEm lm leis t = .ineficaz := by
  have hex : existeSuperiorContraria leis lm t = true := by
    unfold existeSuperiorContraria
    rw [List.any_eq_true]
    refine ⟨ls, hls_mem, ?_⟩
    unfold superiorContraria
    rw [hls_naoSusp]
    rcases hls_ente with he | he <;> simp [he, hls_mat, hls_at, hls_top, hls_contr]
  unfold eficaciaEm
  rcases hcomp with hc | hc <;> cases hnc : lm.noQueCouber <;>
    simp [hat, hc, hente, htipo, hex]

/-- Garante, para qualquer lei `l` ativa em matéria residual (CF/88 art. 25, § 1º e art. 32, § 1º),
que Estados e Distrito Federal têm competência eficaz se e somente se a competência não lhes for
vedada pela Constituição (`vedada = false`); não enumera as vedações constitucionais nem substitui
a leitura humana da CF/88. -/
theorem cf_art25_par1_art32_par1_residual_estado_e_df
    (l : Lei) (leis : List Lei) (t : Int) (vedada : Bool)
    (hcomp : l.materia.legislativa = some (.residualEstado vedada))
    (hente : l.ente = .estado ∨ l.ente = .df) (hat : ativaEm l t = true) :
    eficaciaEm l leis t = .eficaz ↔ vedada = false := by
  unfold eficaciaEm
  rcases hente with he | he <;> cases vedada <;> simp [hat, hcomp, he]

/-- O modelo assume que a competência administrativa comum do art. 23 (`comumArt23`) é ortogonal
à competência legislativa: alternar `comumArt23` não cria nem apaga competência legislativa em
`eficaciaEm`; não modela leis complementares de cooperação do art. 23, parágrafo único (L805)
nem substitui a leitura humana da CF/88. -/
theorem cf_art23_comum_nao_altera_competencia_legislativa
    (l : Lei) (t : Int) (b : Bool) :
    let l' : Lei := { l with materia := { l.materia with comumArt23 := b } }
    eficaciaEm l [] t = eficaciaEm l' [] t := by
  dsimp only
  unfold eficaciaEm ativaEm existeFederalGeralSupervenienteContraria existeSuperiorContraria
  simp

/-- Exemplo ilustrativo (sem valores de norma específica) checado por `decide`: mostra que,
na superveniência de lei federal de normas gerais em 2022 sobre o tópico 1 com regra contrária,
apenas a lei estadual plena no tópico 1 fica `.suspensa`, enquanto a lei estadual plena no
tópico 2 (não contrário) permanece `.eficaz`. -/
theorem exemplo_ilustrativo_suspensao_parcial_art24_par4 :
    let mat : Materia := ⟨"concorrente-exemplo", some .concorrente, false⟩
    let leTop1 : Lei := ⟨"lei-est-top1", .estado, mat, .plena, 2020, none, 1, 10, true, true, false⟩
    let leTop2 : Lei := ⟨"lei-est-top2", .estado, mat, .plena, 2020, none, 2, 20, true, true, false⟩
    let lfTop1 : Lei := ⟨"lei-fed-top1", .uniao, mat, .normaGeral, 2022, none, 1, 99, true, true, false⟩
    let leis := [leTop1, leTop2, lfTop1]
    eficaciaEm leTop1 leis 2022 = .suspensa ∧
    eficaciaEm leTop2 leis 2022 = .eficaz := by
  decide +kernel

#auditar_axiomas

end Formal.Esferas
