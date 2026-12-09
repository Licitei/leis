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

def fontesEsferas : List Fonte := [
  fonteCFArt18Caput,
  fonteCFArt22Caput,
  fonteCFArt22PU,
  fonteCFArt23Caput,
  fonteCFArt24Caput,
  fonteCFArt24Par1,
  fonteCFArt24Par2,
  fonteCFArt24Par3,
  fonteCFArt24Par4,
  fonteCFArt25Caput,
  fonteCFArt25Par1,
  fonteCFArt30Caput,
  fonteCFArt30I,
  fonteCFArt30II
]

inductive Ente where
  | uniao
  | estado
  | df
  | municipio
  deriving DecidableEq

inductive Competencia where
  | privativaUniao
  | comum
  | concorrente
  | localMunicipal
  | residualEstado
  deriving DecidableEq

structure Materia where
  id : String
  competencia : Competencia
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
  conteudo : Nat
  deriving DecidableEq

inductive StatusEficacia where
  | eficaz
  | suspensa
  | ineficaz
  deriving DecidableEq

def ativaEm (l : Lei) (t : Int) : Bool :=
  decide (l.inicio ≤ t) &&
  match l.fim with
  | none => true
  | some f => decide (t < f)

def existeFederalGeralAtiva (leis : List Lei) (m : Materia) (t : Int) : Bool :=
  leis.any fun f =>
    decide (f.ente = .uniao) && decide (f.materia = m) &&
    decide (f.tipo = .normaGeral) && ativaEm f t

def existeFederalGeralContraria (leis : List Lei) (l : Lei) (t : Int) : Bool :=
  leis.any fun f =>
    decide (f.ente = .uniao) && decide (f.materia = l.materia) &&
    decide (f.tipo = .normaGeral) && ativaEm f t && decide (f.conteudo ≠ l.conteudo)

def existeSuperiorContraria (leis : List Lei) (l : Lei) (t : Int) : Bool :=
  leis.any fun s =>
    (decide (s.ente = .uniao) || decide (s.ente = .estado) || decide (s.ente = .df)) &&
    decide (s.materia = l.materia) &&
    (decide (s.tipo = .normaGeral) || decide (s.tipo = .plena)) &&
    ativaEm s t && decide (s.conteudo ≠ l.conteudo)

/-- Decide o status de eficácia de `l` na data `t` dado o conjunto `leis` de leis do ordenamento,
segundo a repartição de competências da CF/88 (arts. 18, 22, 23, 24, 25 e 30).
Não modela delegação por lei complementar (art. 22, parágrafo único), controle de
constitucionalidade (ADI) nem jurisprudência do STF. -/
def eficaciaEm (l : Lei) (leis : List Lei) (t : Int) : StatusEficacia :=
  if !ativaEm l t then
    .ineficaz
  else
    match l.materia.competencia, l.ente, l.tipo with
    | .privativaUniao, .uniao, _ => .eficaz
    | .privativaUniao, _, _ => .ineficaz
    | .comum, _, _ => .ineficaz
    | .concorrente, .uniao, .normaGeral => .eficaz
    | .concorrente, .uniao, _ => .ineficaz
    | .concorrente, .estado, .plena
    | .concorrente, .df, .plena =>
      if existeFederalGeralContraria leis l t then .suspensa
      else if existeFederalGeralAtiva leis l.materia t then .ineficaz
      else .eficaz
    | .concorrente, .estado, .suplementar
    | .concorrente, .df, .suplementar =>
      if existeFederalGeralContraria leis l t then .suspensa
      else .eficaz
    | .concorrente, .municipio, .suplementar =>
      if existeSuperiorContraria leis l t then .ineficaz
      else .eficaz
    | .concorrente, _, _ => .ineficaz
    | .localMunicipal, .municipio, .local
    | .localMunicipal, .df, .local => .eficaz
    | .localMunicipal, _, _ => .ineficaz
    | .residualEstado, .estado, _
    | .residualEstado, .df, _ => .eficaz
    | .residualEstado, _, _ => .ineficaz

/-- Garante, para quaisquer leis e datas `t1`, `t2` em matéria concorrente, que a superveniência
de lei federal de normas gerais contrária (`lf ∈ leis` ativa em `t1`) suspende a eficácia da lei
estadual plena (`.suspensa`, não revogação), e que esta volta a ser `.eficaz` em `t2` se nenhuma
lei federal de normas gerais estiver ativa em `t2` (contraste com a não-repristinação da LINDB
art. 2º, § 3º); não garante delimitação jurisprudencial de "norma geral" nem substitui a leitura
humana da CF/88 art. 24, § 4º. -/
theorem cf_art24_par4_suspensao_e_retorno
    (le lf : Lei) (leis : List Lei) (t1 t2 : Int)
    (hcomp : le.materia.competencia = .concorrente)
    (hente : le.ente = .estado) (htipo : le.tipo = .plena)
    (hat1 : ativaEm le t1 = true) (hat2 : ativaEm le t2 = true)
    (hlf_mem : lf ∈ leis) (hlf_ente : lf.ente = .uniao)
    (hlf_mat : lf.materia = le.materia) (hlf_tipo : lf.tipo = .normaGeral)
    (hlf_at1 : ativaEm lf t1 = true) (hcontr : lf.conteudo ≠ le.conteudo)
    (hsem_t2 : ∀ f ∈ leis, f.ente = .uniao → f.materia = le.materia →
      f.tipo = .normaGeral → ativaEm f t2 = false) :
    eficaciaEm le leis t1 = .suspensa ∧ eficaciaEm le leis t2 = .eficaz := by
  have hex1 : existeFederalGeralContraria leis le t1 = true := by
    unfold existeFederalGeralContraria
    rw [List.any_eq_true]
    exact ⟨lf, hlf_mem, by simp [hlf_ente, hlf_mat, hlf_tipo, hlf_at1, hcontr]⟩
  have hnoContr2 : existeFederalGeralContraria leis le t2 = false := by
    unfold existeFederalGeralContraria
    rw [List.any_eq_false]
    intro f hf
    by_cases he : f.ente = .uniao
    · by_cases hm : f.materia = le.materia
      · by_cases ht : f.tipo = .normaGeral
        · simp [he, hm, ht, hsem_t2 f hf he hm ht]
        · simp [ht]
      · simp [hm]
    · simp [he]
  have hnoAt2 : existeFederalGeralAtiva leis le.materia t2 = false := by
    unfold existeFederalGeralAtiva
    rw [List.any_eq_false]
    intro f hf
    by_cases he : f.ente = .uniao
    · by_cases hm : f.materia = le.materia
      · by_cases ht : f.tipo = .normaGeral
        · simp [he, hm, ht, hsem_t2 f hf he hm ht]
        · simp [ht]
      · simp [hm]
    · simp [he]
  constructor
  · unfold eficaciaEm
    simp [hat1, hcomp, hente, htipo, hex1]
  · unfold eficaciaEm
    simp [hat2, hcomp, hente, htipo, hnoContr2, hnoAt2]

/-- Garante, para qualquer conjunto `leis` e data `t`, que inexistindo lei federal ativa de
normas gerais em matéria concorrente, a lei estadual plena ativa é `.eficaz`; não garante
enquadramento fático da matéria no rol do art. 24 nem substitui a leitura humana da CF/88
art. 24, § 3º. -/
theorem cf_art24_par3_estadual_plena_sem_federal
    (le : Lei) (leis : List Lei) (t : Int)
    (hcomp : le.materia.competencia = .concorrente)
    (hente : le.ente = .estado) (htipo : le.tipo = .plena)
    (hat : ativaEm le t = true)
    (hsem : ∀ f ∈ leis, f.ente = .uniao → f.materia = le.materia →
      f.tipo = .normaGeral → ativaEm f t = false) :
    eficaciaEm le leis t = .eficaz := by
  have hnoContr : existeFederalGeralContraria leis le t = false := by
    unfold existeFederalGeralContraria
    rw [List.any_eq_false]
    intro f hf
    by_cases he : f.ente = .uniao
    · by_cases hm : f.materia = le.materia
      · by_cases ht : f.tipo = .normaGeral
        · simp [he, hm, ht, hsem f hf he hm ht]
        · simp [ht]
      · simp [hm]
    · simp [he]
  have hnoAt : existeFederalGeralAtiva leis le.materia t = false := by
    unfold existeFederalGeralAtiva
    rw [List.any_eq_false]
    intro f hf
    by_cases he : f.ente = .uniao
    · by_cases hm : f.materia = le.materia
      · by_cases ht : f.tipo = .normaGeral
        · simp [he, hm, ht, hsem f hf he hm ht]
        · simp [ht]
      · simp [hm]
    · simp [he]
  unfold eficaciaEm
  simp [hat, hcomp, hente, htipo, hnoContr, hnoAt]

/-- Garante, para qualquer `leis` e `t`, que em matéria concorrente a lei federal fora do tipo
`normaGeral` é `.ineficaz` (art. 24, § 1º); não garante critério material do que seja norma
geral nem substitui a leitura humana da CF/88. -/
theorem cf_art24_par1_uniao_so_norma_geral
    (lf : Lei) (leis : List Lei) (t : Int)
    (hcomp : lf.materia.competencia = .concorrente)
    (hente : lf.ente = .uniao) (htipo : lf.tipo ≠ .normaGeral) :
    eficaciaEm lf leis t = .ineficaz := by
  unfold eficaciaEm
  cases hat : ativaEm lf t
  · rfl
  · cases htp : lf.tipo with
    | normaGeral => exact absurd htp htipo
    | suplementar => simp [hcomp, hente]
    | plena => simp [hcomp, hente]
    | «local» => simp [hcomp, hente]

/-- Garante, para quaisquer leis e data `t`, que em matéria concorrente a lei federal de normas
gerais e a lei estadual suplementar são simultaneamente `.eficaz` quando não há norma geral
federal contrária ativa; não garante ausência de conflito interpretativo nem substitui a
leitura humana da CF/88 art. 24, §§ 1º e 2º. -/
theorem cf_art24_par2_concorrente_coexistencia
    (lf le : Lei) (leis : List Lei) (t : Int)
    (hcomp : lf.materia.competencia = .concorrente)
    (hmat : le.materia = lf.materia)
    (hlf_ente : lf.ente = .uniao) (hlf_tipo : lf.tipo = .normaGeral) (hlf_at : ativaEm lf t = true)
    (hle_ente : le.ente = .estado) (hle_tipo : le.tipo = .suplementar) (hle_at : ativaEm le t = true)
    (hsemContr : ∀ f ∈ leis, f.ente = .uniao → f.materia = le.materia →
      f.tipo = .normaGeral → ativaEm f t = true → f.conteudo = le.conteudo) :
    eficaciaEm lf leis t = .eficaz ∧ eficaciaEm le leis t = .eficaz := by
  have hnoContr : existeFederalGeralContraria leis le t = false := by
    unfold existeFederalGeralContraria
    rw [List.any_eq_false]
    intro f hf
    by_cases he : f.ente = .uniao
    · by_cases hm : f.materia = le.materia
      · by_cases ht : f.tipo = .normaGeral
        · by_cases ha : ativaEm f t = true
          · simp [he, hm, ht, ha, hsemContr f hf he hm ht ha]
          · simp [ha]
        · simp [ht]
      · simp [hm]
    · simp [he]
  constructor
  · unfold eficaciaEm
    simp [hlf_at, hcomp, hlf_ente, hlf_tipo]
  · unfold eficaciaEm
    simp [hle_at, hmat, hcomp, hle_ente, hle_tipo, hnoContr]

/-- Garante, para qualquer `leis` e `t`, que em matéria privativa da União (art. 22, caput)
leis de Estados, DF ou Municípios são `.ineficaz` no modelo; não modela delegação por lei
complementar do art. 22, parágrafo único, nem substitui a leitura humana da CF/88. -/
theorem cf_art22_privativa_uniao_exclui_demais_entes
    (l : Lei) (leis : List Lei) (t : Int)
    (hcomp : l.materia.competencia = .privativaUniao)
    (hente : l.ente ≠ .uniao) :
    eficaciaEm l leis t = .ineficaz := by
  unfold eficaciaEm
  cases hat : ativaEm l t
  · rfl
  · cases he : l.ente with
    | uniao => exact absurd he hente
    | estado => simp [hcomp]
    | df => simp [hcomp]
    | municipio => simp [hcomp]

/-- Garante, para qualquer `leis` e `t`, que lei municipal de tipo `local` em matéria de
interesse local ativa em `t` é `.eficaz` (art. 30, I); não garante definição jurisprudencial
de interesse local nem substitui a leitura humana da CF/88. -/
theorem cf_art30_I_municipio_interesse_local
    (lm : Lei) (leis : List Lei) (t : Int)
    (hcomp : lm.materia.competencia = .localMunicipal)
    (hente : lm.ente = .municipio) (htipo : lm.tipo = .local)
    (hat : ativaEm lm t = true) :
    eficaciaEm lm leis t = .eficaz := by
  unfold eficaciaEm
  simp [hat, hcomp, hente, htipo]

/-- Garante, para qualquer `leis` e `t`, que lei municipal suplementar em matéria concorrente
(art. 30, II) é `.ineficaz` quando existe lei federal ou estadual (norma geral ou plena) ativa
e contrária em `leis`; não garante limites do "no que couber" nem substitui a leitura humana
da CF/88. -/
theorem cf_art30_II_suplementar_municipal_cede_a_superior_contraria
    (lm ls : Lei) (leis : List Lei) (t : Int)
    (hcomp : lm.materia.competencia = .concorrente)
    (hente : lm.ente = .municipio) (htipo : lm.tipo = .suplementar)
    (hls_mem : ls ∈ leis)
    (hls_ente : ls.ente = .uniao ∨ ls.ente = .estado ∨ ls.ente = .df)
    (hls_mat : ls.materia = lm.materia)
    (hls_tipo : ls.tipo = .normaGeral ∨ ls.tipo = .plena)
    (hls_at : ativaEm ls t = true) (hcontr : ls.conteudo ≠ lm.conteudo) :
    eficaciaEm lm leis t = .ineficaz := by
  have hex : existeSuperiorContraria leis lm t = true := by
    unfold existeSuperiorContraria
    rw [List.any_eq_true]
    refine ⟨ls, hls_mem, ?_⟩
    rcases hls_ente with he | he | he <;> rcases hls_tipo with ht | ht <;>
      simp [he, hls_mat, ht, hls_at, hcontr]
  unfold eficaciaEm
  cases hat : ativaEm lm t
  · rfl
  · simp [hcomp, hente, htipo, hex]

/-- Garante, por construção do modelo, que a competência comum do art. 23 (administrativa/material)
não gera competência legislativa (`eficaciaEm = .ineficaz`); não modela leis complementares de
cooperação do art. 23, parágrafo único, nem substitui a leitura humana da CF/88. -/
theorem cf_art23_comum_nao_gera_competencia_legislativa
    (l : Lei) (leis : List Lei) (t : Int)
    (hcomp : l.materia.competencia = .comum) :
    eficaciaEm l leis t = .ineficaz := by
  unfold eficaciaEm
  cases hat : ativaEm l t
  · rfl
  · simp [hcomp]

/-- Exemplo ilustrativo (sem valores de norma específica) checado por `decide`: mostra uma lei
estadual plena em matéria concorrente eficaz em 2020, suspensa em 2022 por superveniência de lei
federal de normas gerais contrária (2022–2024) e novamente eficaz em 2025. -/
theorem exemplo_ilustrativo_suspensao_art24_par4 :
    let mat : Materia := ⟨"concorrente-exemplo", .concorrente⟩
    let le : Lei := ⟨"lei-estadual", .estado, mat, .plena, 2020, none, 1⟩
    let lf : Lei := ⟨"lei-federal", .uniao, mat, .normaGeral, 2022, some 2025, 2⟩
    let leis := [le, lf]
    eficaciaEm le leis 2020 = .eficaz ∧
    eficaciaEm le leis 2022 = .suspensa ∧
    eficaciaEm le leis 2025 = .eficaz := by
  decide +kernel

#auditar_axiomas

end Formal.Esferas
