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
administrativa comum (art. 23). A comparação legislativa ignora `comumArt23`. -/
structure Materia where
  id : String
  legislativa : Option CompetenciaLegislativa
  comumArt23 : Bool
  deriving DecidableEq

def mesmaMateriaLegislativa (m1 m2 : Materia) : Bool :=
  decide (m1.id = m2.id) && decide (m1.legislativa = m2.legislativa)

inductive TipoLei where
  | normaGeral
  | suplementar
  | plena
  | local
  deriving DecidableEq

/-- Cada `Lei` representa uma disposição/tópico de um diploma normativo; a suspensão parcial
do art. 24, § 4º ("no que lhe for contrário") é modelada com uma `Lei` por tópico. -/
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

/-- Status de eficácia no modelo. Nota: `.ineficaz` agrupa três sentidos distintos — (i) lei fora
da janela temporal `[inicio, fim)`, (ii) ente sem competência legislativa para a matéria/tipo, e
(iii) lei incompatível com norma superior (ex.: federal anterior no § 3º ou superior contrária no art. 30, II). -/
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

def federalGeralAtivaNoTopico (f l : Lei) (t : Int) : Bool :=
  decide (f.ente = .uniao) &&
  mesmaMateriaLegislativa f.materia l.materia &&
  decide (f.tipo = .normaGeral) &&
  ativaEm f t &&
  decide (f.topico = l.topico)

def existeFederalGeralAtivaNoTopico (leis : List Lei) (l : Lei) (t : Int) : Bool :=
  leis.any fun f => federalGeralAtivaNoTopico f l t

def existeFederalGeralAnteriorAtivaNoTopico (leis : List Lei) (l : Lei) (t : Int) : Bool :=
  leis.any fun f => federalGeralAtivaNoTopico f l t && decide (f.inicio ≤ l.inicio)

def federalGeralContraria (f l : Lei) (t : Int) : Bool :=
  federalGeralAtivaNoTopico f l t && decide (f.regra ≠ l.regra)

def existeFederalGeralContraria (leis : List Lei) (l : Lei) (t : Int) : Bool :=
  leis.any fun f => federalGeralContraria f l t

def federalGeralSupervenienteContraria (f l : Lei) (t : Int) : Bool :=
  federalGeralContraria f l t && decide (l.inicio < f.inicio)

def existeFederalGeralSupervenienteContraria (leis : List Lei) (l : Lei) (t : Int) : Bool :=
  leis.any fun f => federalGeralSupervenienteContraria f l t

def superiorEficaz (leis : List Lei) (s : Lei) (t : Int) : Bool :=
  ativaEm s t &&
  match s.materia.legislativa, s.ente, s.tipo with
  | some .concorrente, .uniao, .normaGeral => true
  | some .concorrente, .estado, .plena =>
    s.atendePeculiaridades &&
    !existeFederalGeralSupervenienteContraria leis s t &&
    !existeFederalGeralAnteriorAtivaNoTopico leis s t
  | some .concorrente, .estado, .suplementar =>
    !existeFederalGeralSupervenienteContraria leis s t &&
    !existeFederalGeralContraria leis s t
  | some (.residualEstado false), .estado, _ => true
  | _, _, _ => false

def superiorContraria (leis : List Lei) (s l : Lei) (t : Int) : Bool :=
  superiorEficaz leis s t &&
  mesmaMateriaLegislativa s.materia l.materia &&
  decide (s.topico = l.topico) &&
  decide (s.regra ≠ l.regra)

def existeSuperiorContraria (leis : List Lei) (l : Lei) (t : Int) : Bool :=
  leis.any fun s => superiorContraria leis s l t

/-- Decide o status de eficácia de `l` na data `t` dado o conjunto `leis` de leis do ordenamento,
segundo a repartição de competências da CF/88 (arts. 22, 23, 24, 25 § 1º, 30 II e 32 § 1º).
Assume que `leis` já vem filtrada para um único arranjo federativo (a União, um Estado e os seus
Municípios), pois o modelo não representa território (relevante sobretudo no art. 30, II).
Escolha do modelo (sem dispositivo específico na CF): `legislativa = none` devolve `.ineficaz`
para representar matérias sem competência legislativa atribuída no modelo.
Não modela controle de constitucionalidade (ADI) nem jurisprudência do STF. -/
def eficaciaEm (l : Lei) (leis : List Lei) (t : Int) : StatusEficacia :=
  if !ativaEm l t then
    .ineficaz
  else
    match l.materia.legislativa, l.ente, l.tipo with
    | none, _, _ => .ineficaz
    | some .privativaUniao, .uniao, _ => .eficaz
    | some .privativaUniao, .estado, _ =>
      if l.delegadaPorLC then .eficaz else .ineficaz
    | some .privativaUniao, _, _ => .ineficaz
    | some .concorrente, .uniao, .normaGeral => .eficaz
    | some .concorrente, .uniao, _ => .ineficaz
    | some .concorrente, .estado, .plena
    | some .concorrente, .df, .plena =>
      if !l.atendePeculiaridades then .ineficaz
      else if existeFederalGeralSupervenienteContraria leis l t then .suspensa
      else if existeFederalGeralAnteriorAtivaNoTopico leis l t then .ineficaz
      else .eficaz
    | some .concorrente, .estado, .suplementar
    | some .concorrente, .df, .suplementar =>
      if existeFederalGeralSupervenienteContraria leis l t then .suspensa
      else if existeFederalGeralContraria leis l t then .ineficaz
      else .eficaz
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

private theorem existeFederalGeralAtivaNoTopico_eq_false
    (leis : List Lei) (l : Lei) (t : Int)
    (h : ∀ f ∈ leis, f.ente = .uniao → mesmaMateriaLegislativa f.materia l.materia = true →
      f.tipo = .normaGeral → ativaEm f t = true → f.topico ≠ l.topico) :
    existeFederalGeralAtivaNoTopico leis l t = false := by
  unfold existeFederalGeralAtivaNoTopico
  rw [List.any_eq_false]
  intro f hf
  unfold federalGeralAtivaNoTopico
  by_cases he : f.ente = .uniao
  · by_cases hm : mesmaMateriaLegislativa f.materia l.materia = true
    · by_cases htp : f.tipo = .normaGeral
      · by_cases hat : ativaEm f t = true
        · simp [he, hm, htp, hat, h f hf he hm htp hat]
        · simp [hat]
      · simp [htp]
    · simp [hm]
  · simp [he]

private theorem existeFederalGeralContraria_eq_false
    (leis : List Lei) (l : Lei) (t : Int)
    (h : ∀ f ∈ leis, f.ente = .uniao → mesmaMateriaLegislativa f.materia l.materia = true →
      f.tipo = .normaGeral → ativaEm f t = true → f.topico = l.topico → f.regra = l.regra) :
    existeFederalGeralContraria leis l t = false := by
  unfold existeFederalGeralContraria
  rw [List.any_eq_false]
  intro f hf
  unfold federalGeralContraria federalGeralAtivaNoTopico
  by_cases he : f.ente = .uniao
  · by_cases hm : mesmaMateriaLegislativa f.materia l.materia = true
    · by_cases htp : f.tipo = .normaGeral
      · by_cases hat : ativaEm f t = true
        · by_cases htop : f.topico = l.topico
          · simp [he, hm, htp, hat, htop, h f hf he hm htp hat htop]
          · simp [htop]
        · simp [hat]
      · simp [htp]
    · simp [hm]
  · simp [he]

private theorem existeFederalGeralAnteriorAtivaNoTopico_eq_false_of_no_ativa
    (leis : List Lei) (l : Lei) (t : Int)
    (h : existeFederalGeralAtivaNoTopico leis l t = false) :
    existeFederalGeralAnteriorAtivaNoTopico leis l t = false := by
  unfold existeFederalGeralAtivaNoTopico at h
  rw [List.any_eq_false] at h
  unfold existeFederalGeralAnteriorAtivaNoTopico
  rw [List.any_eq_false]
  intro f hf
  simp [h f hf]

private theorem existeFederalGeralSupervenienteContraria_eq_false_of_no_ativa
    (leis : List Lei) (l : Lei) (t : Int)
    (h : existeFederalGeralAtivaNoTopico leis l t = false) :
    existeFederalGeralSupervenienteContraria leis l t = false := by
  unfold existeFederalGeralAtivaNoTopico at h
  rw [List.any_eq_false] at h
  unfold existeFederalGeralSupervenienteContraria
  rw [List.any_eq_false]
  intro f hf
  unfold federalGeralSupervenienteContraria federalGeralContraria
  simp [h f hf]

private theorem existeFederalGeralSupervenienteContraria_eq_false_of_compat
    (leis : List Lei) (l : Lei) (t : Int)
    (h : ∀ f ∈ leis, f.ente = .uniao → mesmaMateriaLegislativa f.materia l.materia = true →
      f.tipo = .normaGeral → ativaEm f t = true → f.topico = l.topico → l.inicio < f.inicio →
      f.regra = l.regra) :
    existeFederalGeralSupervenienteContraria leis l t = false := by
  unfold existeFederalGeralSupervenienteContraria
  rw [List.any_eq_false]
  intro f hf
  unfold federalGeralSupervenienteContraria federalGeralContraria federalGeralAtivaNoTopico
  by_cases he : f.ente = .uniao
  · by_cases hm : mesmaMateriaLegislativa f.materia l.materia = true
    · by_cases htp : f.tipo = .normaGeral
      · by_cases hat : ativaEm f t = true
        · by_cases htop : f.topico = l.topico
          · by_cases hsup : l.inicio < f.inicio
            · simp [he, hm, htp, hat, htop, hsup, h f hf he hm htp hat htop hsup]
            · simp [hsup]
          · simp [htop]
        · simp [hat]
      · simp [htp]
    · simp [hm]
  · simp [he]

private theorem existeFederalGeralAnteriorAtivaNoTopico_eq_false
    (leis : List Lei) (l : Lei) (t : Int)
    (h : ∀ f ∈ leis, f.ente = .uniao → mesmaMateriaLegislativa f.materia l.materia = true →
      f.tipo = .normaGeral → ativaEm f t = true → f.topico = l.topico → ¬ f.inicio ≤ l.inicio) :
    existeFederalGeralAnteriorAtivaNoTopico leis l t = false := by
  unfold existeFederalGeralAnteriorAtivaNoTopico
  rw [List.any_eq_false]
  intro f hf
  unfold federalGeralAtivaNoTopico
  by_cases he : f.ente = .uniao
  · by_cases hm : mesmaMateriaLegislativa f.materia l.materia = true
    · by_cases htp : f.tipo = .normaGeral
      · by_cases hat : ativaEm f t = true
        · by_cases htop : f.topico = l.topico
          · simp [he, hm, htp, hat, htop, h f hf he hm htp hat htop]
          · simp [htop]
        · simp [hat]
      · simp [htp]
    · simp [hm]
  · simp [he]

/-- Garante, para qualquer `leis` e data `t` em matéria concorrente, que inexistindo lei federal
ativa de normas gerais no tópico e atendidas as peculiaridades (`atendePeculiaridades = true`),
a lei estadual plena ativa é `.eficaz` (CF/88 art. 24, § 3º); não garante enquadramento fático
da matéria no rol do art. 24 nem substitui a leitura humana da CF/88. -/
theorem cf_art24_par3_plena_sem_federal_no_topico
    (le : Lei) (leis : List Lei) (t : Int)
    (hcomp : le.materia.legislativa = some .concorrente)
    (hente : le.ente = .estado) (htipo : le.tipo = .plena)
    (hpec : le.atendePeculiaridades = true) (hat : ativaEm le t = true)
    (hsem : ∀ f ∈ leis, f.ente = .uniao → mesmaMateriaLegislativa f.materia le.materia = true →
      f.tipo = .normaGeral → ativaEm f t = true → f.topico ≠ le.topico) :
    eficaciaEm le leis t = .eficaz := by
  have hnoAt := existeFederalGeralAtivaNoTopico_eq_false leis le t hsem
  have hnoAnt := existeFederalGeralAnteriorAtivaNoTopico_eq_false_of_no_ativa leis le t hnoAt
  have hnoSup := existeFederalGeralSupervenienteContraria_eq_false_of_no_ativa leis le t hnoAt
  unfold eficaciaEm
  simp [hat, hcomp, hente, htipo, hpec, hnoSup, hnoAnt]

/-- Garante, para quaisquer leis e data `t` em matéria concorrente, que a superveniência
(`le.inicio < lf.inicio`) de lei federal de normas gerais ativa e contrária no mesmo tópico
suspende a eficácia da lei estadual plena (`.suspensa`, CF/88 art. 24, § 4º), ao passo que
(i) outra lei estadual plena em tópico sem lei federal de normas gerais ativa permanece `.eficaz`
e (ii) outra lei estadual plena no mesmo tópico, sem federal anterior e com regra compatível à
federal superveniente, também permanece `.eficaz` ("no que lhe for contrário").
Nota: como `ativaEm` é temporal, no modelo a suspensão cessa quando a lei federal sai da
janela `[inicio, fim)` — leitura operacional de "suspende", não texto explícito da L847; não
garante delimitação jurisprudencial de "norma geral" (fidelidade ao texto depende de leitura
humana). -/
theorem cf_art24_par4_suspensao_no_contrario
    (le leOutroTopico leCompat lf : Lei) (leis : List Lei) (t : Int)
    (hcomp : le.materia.legislativa = some .concorrente)
    (hente : le.ente = .estado) (htipo : le.tipo = .plena)
    (hpec : le.atendePeculiaridades = true) (hat : ativaEm le t = true)
    (hlf_mem : lf ∈ leis) (hlf_ente : lf.ente = .uniao)
    (hlf_mat : mesmaMateriaLegislativa lf.materia le.materia = true)
    (hlf_tipo : lf.tipo = .normaGeral)
    (hlf_sup : le.inicio < lf.inicio) (hlf_at : ativaEm lf t = true)
    (hlf_top : lf.topico = le.topico) (hlf_contr : lf.regra ≠ le.regra)
    (hc_comp : leOutroTopico.materia.legislativa = some .concorrente)
    (hc_ente : leOutroTopico.ente = .estado)
    (hc_tipo : leOutroTopico.tipo = .plena) (hc_pec : leOutroTopico.atendePeculiaridades = true)
    (hc_at : ativaEm leOutroTopico t = true)
    (hc_semFed : ∀ f ∈ leis, f.ente = .uniao →
      mesmaMateriaLegislativa f.materia leOutroTopico.materia = true →
      f.tipo = .normaGeral → ativaEm f t = true → f.topico ≠ leOutroTopico.topico)
    (hcp_comp : leCompat.materia.legislativa = some .concorrente)
    (hcp_ente : leCompat.ente = .estado)
    (hcp_tipo : leCompat.tipo = .plena) (hcp_pec : leCompat.atendePeculiaridades = true)
    (hcp_at : ativaEm leCompat t = true)
    (hcp_semAnt : ∀ f ∈ leis, f.ente = .uniao →
      mesmaMateriaLegislativa f.materia leCompat.materia = true →
      f.tipo = .normaGeral → ativaEm f t = true → f.topico = leCompat.topico →
      ¬ f.inicio ≤ leCompat.inicio)
    (hcp_compat : ∀ f ∈ leis, f.ente = .uniao →
      mesmaMateriaLegislativa f.materia leCompat.materia = true →
      f.tipo = .normaGeral → ativaEm f t = true → f.topico = leCompat.topico →
      leCompat.inicio < f.inicio → f.regra = leCompat.regra) :
    eficaciaEm le leis t = .suspensa ∧
    eficaciaEm leOutroTopico leis t = .eficaz ∧
    eficaciaEm leCompat leis t = .eficaz := by
  have hex : existeFederalGeralSupervenienteContraria leis le t = true := by
    unfold existeFederalGeralSupervenienteContraria
    rw [List.any_eq_true]
    exact ⟨lf, hlf_mem, by
      unfold federalGeralSupervenienteContraria federalGeralContraria federalGeralAtivaNoTopico
      simp [hlf_ente, hlf_mat, hlf_tipo, hlf_sup, hlf_at, hlf_top, hlf_contr]⟩
  have hcp_noSup := existeFederalGeralSupervenienteContraria_eq_false_of_compat leis leCompat t hcp_compat
  have hcp_noAnt := existeFederalGeralAnteriorAtivaNoTopico_eq_false leis leCompat t hcp_semAnt
  refine ⟨?_, ?_, ?_⟩
  · unfold eficaciaEm
    simp [hat, hcomp, hente, htipo, hpec, hex]
  · exact cf_art24_par3_plena_sem_federal_no_topico leOutroTopico leis t
      hc_comp hc_ente hc_tipo hc_pec hc_at hc_semFed
  · unfold eficaciaEm
    simp [hcp_at, hcp_comp, hcp_ente, hcp_tipo, hcp_pec, hcp_noSup, hcp_noAnt]

/-- Garante, para quaisquer leis `lf ∈ leis` (União, norma geral) e `le` (Estado, suplementar)
ativas em `t` sobre matéria concorrente e mesmo tópico (`lf.topico = le.topico`) com regra
compatível (`lf.regra = le.regra`), que ambas coexistem como `.eficaz` quando `le` é compatível
com toda norma geral federal ativa no mesmo tópico em `leis` (CF/88 art. 24, § 2º); não garante
ausência de conflito interpretativo no caso concreto (fidelidade ao texto depende de leitura
humana). -/
theorem cf_art24_par2_coexistencia_suplementar
    (lf le : Lei) (leis : List Lei) (t : Int)
    (hcomp : lf.materia.legislativa = some .concorrente)
    (hmat : le.materia.legislativa = some .concorrente)
    (_hlf_mem : lf ∈ leis) (_htop : lf.topico = le.topico) (_hreg : lf.regra = le.regra)
    (hlf_ente : lf.ente = .uniao) (hlf_tipo : lf.tipo = .normaGeral) (hlf_at : ativaEm lf t = true)
    (hle_ente : le.ente = .estado) (hle_tipo : le.tipo = .suplementar) (hle_at : ativaEm le t = true)
    (hcompat : ∀ f ∈ leis, f.ente = .uniao → mesmaMateriaLegislativa f.materia le.materia = true →
      f.tipo = .normaGeral → ativaEm f t = true → f.topico = le.topico → f.regra = le.regra) :
    eficaciaEm lf leis t = .eficaz ∧ eficaciaEm le leis t = .eficaz := by
  have hnoContr := existeFederalGeralContraria_eq_false leis le t hcompat
  have hnoSup : existeFederalGeralSupervenienteContraria leis le t = false := by
    unfold existeFederalGeralContraria at hnoContr
    rw [List.any_eq_false] at hnoContr
    unfold existeFederalGeralSupervenienteContraria
    rw [List.any_eq_false]
    intro f hf
    unfold federalGeralSupervenienteContraria
    simp [hnoContr f hf]
  constructor
  · unfold eficaciaEm
    simp [hlf_at, hcomp, hlf_ente, hlf_tipo]
  · unfold eficaciaEm
    simp [hle_at, hmat, hle_ente, hle_tipo, hnoSup, hnoContr]

/-- Garante, para qualquer `leis` e `t` com leis ativas em matéria privativa da União (CF/88
art. 22, caput e parágrafo único), que lei estadual só é `.eficaz` com delegação por lei
complementar (`delegadaPorLC = true`), enquanto lei municipal ou distrital é `.ineficaz` (o
parágrafo único nomeia apenas os Estados); não modela conteúdo específico da LC delegante nem
substitui a leitura humana do texto constitucional. -/
theorem cf_art22_privativa_e_delegacao_lc
    (le lOutro : Lei) (leis : List Lei) (t : Int)
    (hle_comp : le.materia.legislativa = some .privativaUniao)
    (hle_ente : le.ente = .estado) (hle_at : ativaEm le t = true)
    (hlo_comp : lOutro.materia.legislativa = some .privativaUniao)
    (hlo_ente : lOutro.ente = .municipio ∨ lOutro.ente = .df) (hlo_at : ativaEm lOutro t = true) :
    (eficaciaEm le leis t = .eficaz ↔ le.delegadaPorLC = true) ∧
    eficaciaEm lOutro leis t = .ineficaz := by
  constructor
  · unfold eficaciaEm
    cases hdel : le.delegadaPorLC <;> simp [hle_at, hle_comp, hle_ente]
  · unfold eficaciaEm
    rcases hlo_ente with he | he <;> simp [hlo_at, hlo_comp, he]

/-- Garante, para qualquer `leis` e `t` com `lm` ativa (suplementar municipal, CF/88 art. 30, II),
que `lm` é `.ineficaz` sempre que não couber (`noQueCouber = false`) ou existir lei superior
eficaz (`superiorEficaz leis ls t = true`) e contrária no mesmo tópico em `leis`; não garante
critérios materiais do "no que couber" nem substitui a leitura humana da CF/88. -/
theorem cf_art30_II_suplementar_municipal_cede_a_superior_contraria
    (lm ls : Lei) (leis : List Lei) (t : Int)
    (hcomp : lm.materia.legislativa = some .concorrente ∨
      lm.materia.legislativa = some (.residualEstado false))
    (hente : lm.ente = .municipio) (htipo : lm.tipo = .suplementar)
    (hat : ativaEm lm t = true)
    (hls_mem : ls ∈ leis)
    (hls_ef : superiorEficaz leis ls t = true)
    (hls_mat : mesmaMateriaLegislativa ls.materia lm.materia = true)
    (hls_top : ls.topico = lm.topico) (hls_contr : ls.regra ≠ lm.regra) :
    eficaciaEm lm leis t = .ineficaz := by
  have hex : existeSuperiorContraria leis lm t = true := by
    unfold existeSuperiorContraria
    rw [List.any_eq_true]
    refine ⟨ls, hls_mem, ?_⟩
    unfold superiorContraria
    simp [hls_ef, hls_mat, hls_top, hls_contr]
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
à competência legislativa: alternar `comumArt23` em `l` não altera `eficaciaEm l leis t` para
qualquer conjunto `leis` e data `t`; não modela leis complementares de cooperação do art. 23,
parágrafo único (L805) nem substitui a leitura humana da CF/88. -/
theorem cf_art23_comum_nao_altera_competencia_legislativa
    (l : Lei) (leis : List Lei) (t : Int) (b : Bool) :
    let l' : Lei := { l with materia := { l.materia with comumArt23 := b } }
    eficaciaEm l leis t = eficaciaEm l' leis t := by
  dsimp only
  unfold eficaciaEm ativaEm existeFederalGeralSupervenienteContraria
    existeFederalGeralAnteriorAtivaNoTopico existeFederalGeralContraria existeSuperiorContraria
    federalGeralSupervenienteContraria federalGeralContraria federalGeralAtivaNoTopico
    superiorContraria mesmaMateriaLegislativa
  rfl

/-- Exemplo ilustrativo (sem valores de norma específica) checado por `decide`: mostra que,
na superveniência de lei federal de normas gerais em 2022 sobre o tópico 1 com regra contrária,
apenas a lei estadual plena no tópico 1 fica `.suspensa`, enquanto a lei estadual plena no
tópico 2 (sem lei federal ativa no tópico) permanece `.eficaz`. -/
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
