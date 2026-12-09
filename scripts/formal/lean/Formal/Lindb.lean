import Init.Omega
import Lean.Elab.Tactic.Decide
import Formal.Auditoria
import Formal.Nucleo

namespace Formal.Lindb

open Formal.Nucleo

def fonteLC95Art8Par1 : Fonte :=
  ⟨"federal/br-federal-lei-complementar-1998-02-26-95.md", "art. 8º, § 1º", 61, 61⟩

def fonteLindbArt1Caput : Fonte :=
  ⟨"federal/br-federal-decreto-lei-1942-09-04-4657.md", "art. 1º, caput", 7, 7⟩

def fonteLindbArt1Par3 : Fonte :=
  ⟨"federal/br-federal-decreto-lei-1942-09-04-4657.md", "art. 1º, § 3º", 13, 13⟩

def fonteLindbArt2Caput : Fonte :=
  ⟨"federal/br-federal-decreto-lei-1942-09-04-4657.md", "art. 2º, caput", 17, 17⟩

def fonteLindbArt2Par1 : Fonte :=
  ⟨"federal/br-federal-decreto-lei-1942-09-04-4657.md", "art. 2º, § 1º", 19, 19⟩

def fonteLindbArt2Par2 : Fonte :=
  ⟨"federal/br-federal-decreto-lei-1942-09-04-4657.md", "art. 2º, § 2º", 21, 21⟩

def fonteLindbArt2Par3 : Fonte :=
  ⟨"federal/br-federal-decreto-lei-1942-09-04-4657.md", "art. 2º, § 3º", 23, 23⟩

def fonteLei13964Epigrafe : Fonte :=
  ⟨"federal/br-federal-lei-2019-12-24-13964.md", "epígrafe", 1, 1⟩

def fonteLei13964Art20 : Fonte :=
  ⟨"federal/br-federal-lei-2019-12-24-13964.md", "art. 20", 1017, 1017⟩

def fonteLei13964DOU : Fonte :=
  ⟨"federal/br-federal-lei-2012-07-24-12694.md", "art. 1º-A, § 3º (nota DOU Lei 13.964/2019)", 51, 51⟩

def prazoPadraoLindb : Int := 45

def ultimoDiaVacatio (publicacao prazoDias : Int) : Int :=
  publicacao + prazoDias - 1

def inicioVigenciaVacatio (publicacao prazoDias : Int) : Int :=
  ultimoDiaVacatio publicacao prazoDias + 1

def inicioVigenciaPadrao (publicacao : Int) : Int :=
  inicioVigenciaVacatio publicacao prazoPadraoLindb

def inicioVigenciaAposRepublicacao (publicacao republicacao prazoDias : Int) : Int :=
  if republicacao < inicioVigenciaVacatio publicacao prazoDias then
    inicioVigenciaVacatio republicacao prazoDias
  else
    inicioVigenciaVacatio publicacao prazoDias

/-- Garante, para qualquer data de publicação `p` e prazo `n ≥ 1`, que incluir o dia da
publicação e o último dia e iniciar a vigência no dia seguinte equivale a `p + n`; não
garante que a modelagem em dias corridos capture cláusulas em meses/anos nem substitui a
leitura humana do texto da LC 95/1998 art. 8º § 1º. -/
theorem vigencia_lc95_art8par1 (p n : Int) (_hn : n ≥ 1) :
    inicioVigenciaVacatio p n = p + n := by
  unfold inicioVigenciaVacatio ultimoDiaVacatio
  omega

/-- Garante, para qualquer data de publicação `p`, que a regra padrão de vacatio de 45 dias
resulta em vigência em `p + 45`; não garante ausência de cláusula contrária na norma nem
substitui a leitura humana da LINDB art. 1º, caput. -/
theorem lindb_art1_padrao_45 (p : Int) :
    inicioVigenciaPadrao p = p + 45 := by
  unfold inicioVigenciaPadrao inicioVigenciaVacatio ultimoDiaVacatio prazoPadraoLindb
  omega

/-- Garante, para quaisquer datas `p ≤ r` e prazo `n` com republicação anterior à vigência,
que o reinício do prazo desloca a vigência para `r + n` (sempre `≥` à vigência original);
não garante qualificação jurídica de uma republicação como correção nem substitui a leitura
humana da LINDB art. 1º, § 3º. -/
theorem lindb_art1par3_republicacao_reinicia (p r n : Int)
    (hpr : p ≤ r) (hr : r < inicioVigenciaVacatio p n) :
    inicioVigenciaAposRepublicacao p r n = r + n ∧
    inicioVigenciaAposRepublicacao p r n ≥ inicioVigenciaVacatio p n := by
  unfold inicioVigenciaAposRepublicacao inicioVigenciaVacatio ultimoDiaVacatio at *
  simp only [hr, ↓reduceIte]
  omega

/-- Garante, para qualquer calendário de feriados, data `p` e prazo `n`, que a vacatio em
dias corridos nunca ultrapassa o avanço em dias úteis de `Formal.Nucleo`; não garante
correção do calendário civil de feriados nem substitui a leitura humana da LC 95/1998. -/
theorem vacatio_le_dias_uteis (feriado : Int → Bool) (p : Int) (n : Nat) :
    inicioVigenciaVacatio p n ≤ avancarDiasUteis feriado p n := by
  unfold inicioVigenciaVacatio ultimoDiaVacatio
  have h := avancarDiasUteis_ge_corridos feriado p n
  omega

/-- Garante, para qualquer data `p` cujo dia seguinte seja útil na semana (`diaSemana (p + 1) < 5`),
que marcar `p + 1` como feriado desloca `avancarDiasUteis` para `≥ p + 2`, enquanto
`inicioVigenciaVacatio p 1` permanece `p + 1`; não garante regras de prorrogação de prazos
processuais nem substitui a leitura humana do texto legal. -/
theorem contraste_vacatio_vs_dias_uteis_feriados (p : Int)
    (hutil : diaSemana (p + 1) ≠ 5 ∧ diaSemana (p + 1) ≠ 6) :
    let semFeriado : Int → Bool := fun _ => false
    let comFeriado : Int → Bool := fun z => z == p + 1
    inicioVigenciaVacatio p 1 = p + 1 ∧
    avancarDiasUteis semFeriado p 1 = p + 1 ∧
    avancarDiasUteis comFeriado p 1 ≥ p + 2 := by
  dsimp only
  refine ⟨by unfold inicioVigenciaVacatio ultimoDiaVacatio; omega, ?_, ?_⟩
  · simp [avancarDiasUteis, buscarDiaUtil, diaUtil, hutil.1, hutil.2]
  · simp only [avancarDiasUteis, buscarDiaUtil, diaUtil, beq_self_eq_true, Bool.not_true,
      Bool.and_false, Bool.false_eq_true, ↓reduceIte]
    have h := buscarDiaUtil_avanca_ge (fun z => z == p + 1) (p + 1 + 1) 13
    omega

/-- Exemplo concreto checado por `decide`: garante que, no modelo, a Lei nº 13.964/2019
publicada em 24/12/2019 com vacatio de 30 dias inicia vigência em 23/1/2020; não garante
que todas as normas do acervo tenham data de DOU idêntica à de sanção (fidelidade ao
texto depende de leitura humana). -/
theorem exemplo_vacatio_lei13964 :
    inicioVigenciaVacatio (diasNucleo 2019 12 24) 30 = diasNucleo 2020 1 23 := by
  decide +kernel

abbrev NormaId := String

inductive EventoNormativo where
  | revogacao (revogadora revogada : NormaId) (data : Int)
  | restauracaoExpressa (restauradora restaurada : NormaId) (data : Int)
  | disposicaoAPar (nova existente : NormaId) (data : Int)
  deriving DecidableEq

private def maxDataRevogacao (norma : NormaId) (t : Int) : List EventoNormativo → Option Int
  | [] => none
  | .revogacao _ alvo d :: rest =>
    let tail := maxDataRevogacao norma t rest
    if alvo = norma ∧ d ≤ t then
      match tail with
      | none => some d
      | some m => some (max d m)
    else
      tail
  | _ :: rest => maxDataRevogacao norma t rest

private def maxDataRestauracao (norma : NormaId) (t : Int) : List EventoNormativo → Option Int
  | [] => none
  | .restauracaoExpressa _ alvo d :: rest =>
    let tail := maxDataRestauracao norma t rest
    if alvo = norma ∧ d ≤ t then
      match tail with
      | none => some d
      | some m => some (max d m)
    else
      tail
  | _ :: rest => maxDataRestauracao norma t rest

def vigenteEm (norma : NormaId) (inicioVigencia : Int) (eventos : List EventoNormativo) (t : Int) : Bool :=
  if t < inicioVigencia then
    false
  else
    match maxDataRevogacao norma t eventos, maxDataRestauracao norma t eventos with
    | none, _ => true
    | some _, none => false
    | some dRev, some dRest => decide (dRev ≤ dRest)

private theorem maxDataRevogacao_some_of_mem (norma : NormaId) (t : Int)
    (eventos : List EventoNormativo) (rev : NormaId) (d : Int)
    (hmem : EventoNormativo.revogacao rev norma d ∈ eventos) (hd : d ≤ t) :
    ∃ m, maxDataRevogacao norma t eventos = some m ∧ d ≤ m := by
  induction eventos with
  | nil => cases hmem
  | cons e rest ih =>
    rcases List.mem_cons.mp hmem with rfl | htail
    · simp only [maxDataRevogacao, hd, and_self, ↓reduceIte]
      cases maxDataRevogacao norma t rest with
      | none => exact ⟨d, rfl, Int.le_refl d⟩
      | some m => exact ⟨max d m, rfl, by omega⟩
    · rcases ih htail with ⟨m, hm, hdm⟩
      cases e with
      | revogacao rev' alvo' d' =>
        simp only [maxDataRevogacao, hm]
        split
        · exact ⟨max d' m, rfl, by omega⟩
        · exact ⟨m, rfl, hdm⟩
      | restauracaoExpressa _ _ _ => exact ⟨m, hm, hdm⟩
      | disposicaoAPar _ _ _ => exact ⟨m, hm, hdm⟩

private theorem maxDataRestauracao_none_of_forall (norma : NormaId) (t : Int)
    (eventos : List EventoNormativo)
    (hno : ∀ r d, EventoNormativo.restauracaoExpressa r norma d ∈ eventos → ¬ d ≤ t) :
    maxDataRestauracao norma t eventos = none := by
  induction eventos with
  | nil => rfl
  | cons e rest ih =>
    have ih' : maxDataRestauracao norma t rest = none :=
      ih fun r d hm => hno r d (List.mem_cons_of_mem _ hm)
    cases e with
    | revogacao _ _ _ => exact ih'
    | disposicaoAPar _ _ _ => exact ih'
    | restauracaoExpressa r alvo d =>
      simp only [maxDataRestauracao, ih']
      split
      · rename_i h
        exact absurd h.2 (hno r d (by rw [h.1]; exact List.mem_cons_self))
      · rfl

private theorem maxDataRestauracao_some_of_mem (norma : NormaId) (t : Int)
    (eventos : List EventoNormativo) (restauradora : NormaId) (d : Int)
    (hmem : EventoNormativo.restauracaoExpressa restauradora norma d ∈ eventos) (hd : d ≤ t) :
    ∃ m, maxDataRestauracao norma t eventos = some m ∧ d ≤ m := by
  induction eventos with
  | nil => cases hmem
  | cons e rest ih =>
    rcases List.mem_cons.mp hmem with rfl | htail
    · simp only [maxDataRestauracao, hd, and_self, ↓reduceIte]
      cases maxDataRestauracao norma t rest with
      | none => exact ⟨d, rfl, Int.le_refl d⟩
      | some m => exact ⟨max d m, rfl, by omega⟩
    · rcases ih htail with ⟨m, hm, hdm⟩
      cases e with
      | restauracaoExpressa _ _ d' =>
        simp only [maxDataRestauracao, hm]
        split
        · exact ⟨max d' m, rfl, by omega⟩
        · exact ⟨m, rfl, hdm⟩
      | revogacao _ _ _ => exact ⟨m, hm, hdm⟩
      | disposicaoAPar _ _ _ => exact ⟨m, hm, hdm⟩

private theorem maxDataRevogacao_le_of_forall (norma : NormaId) (t limite : Int)
    (eventos : List EventoNormativo)
    (hle : ∀ r d, EventoNormativo.revogacao r norma d ∈ eventos → d ≤ limite) :
    ∀ m, maxDataRevogacao norma t eventos = some m → m ≤ limite := by
  induction eventos with
  | nil => intro m hm; simp [maxDataRevogacao] at hm
  | cons e rest ih =>
    have ih' := ih fun r d hm => hle r d (List.mem_cons_of_mem _ hm)
    intro m hm
    cases e with
    | restauracaoExpressa _ _ _ => exact ih' m hm
    | disposicaoAPar _ _ _ => exact ih' m hm
    | revogacao r alvo d =>
      simp only [maxDataRevogacao] at hm
      split at hm
      · rename_i h
        have hd : d ≤ limite := hle r d (by rw [h.1]; exact List.mem_cons_self)
        cases htail : maxDataRevogacao norma t rest with
        | none =>
          simp [htail] at hm
          omega
        | some m' =>
          simp [htail] at hm
          have hm' := ih' m' htail
          omega
      · exact ih' m hm

/-- Garante, para qualquer cadeia de eventos `eventos`, norma `a` e instante `t ≥ t1`, que se
`a` foi revogada em `t1` e não há cláusula expressa restaurando `a` até `t` (mesmo havendo
revogações posteriores da lei revogadora), `a` permanece fora de vigor; não garante efeitos
de declaração de inconstitucionalidade nem substitui a leitura humana da LINDB art. 2º, § 3º. -/
theorem lindb_art2par3_sem_repristinacao_automatica
    (a b : NormaId) (t0 t1 t : Int) (eventos : List EventoNormativo)
    (hrev : EventoNormativo.revogacao b a t1 ∈ eventos) (ht : t1 ≤ t)
    (hsemRest : ∀ r d, EventoNormativo.restauracaoExpressa r a d ∈ eventos → ¬ d ≤ t) :
    vigenteEm a t0 eventos t = false := by
  unfold vigenteEm
  split
  · rfl
  · rcases maxDataRevogacao_some_of_mem a t eventos b t1 hrev ht with ⟨m, hm, _⟩
    have hnone := maxDataRestauracao_none_of_forall a t eventos hsemRest
    simp [hm, hnone]

/-- Garante, para qualquer cadeia de eventos `eventos`, norma `a` e instante `t ≥ t2` (com
`t0 ≤ t`), que uma cláusula expressa restaurando `a` em `t2` recoloca `a` em vigor quando
nenhuma revogação de `a` ocorre após `t2`; não garante validade formal da cláusula de
restauração nem substitui a leitura humana da LINDB art. 2º, § 3º. -/
theorem lindb_art2par3_repristinacao_expressa
    (a c : NormaId) (t0 t2 t : Int) (eventos : List EventoNormativo)
    (ht0 : t0 ≤ t) (ht2 : t2 ≤ t)
    (hrest : EventoNormativo.restauracaoExpressa c a t2 ∈ eventos)
    (hrevs : ∀ r d, EventoNormativo.revogacao r a d ∈ eventos → d ≤ t2) :
    vigenteEm a t0 eventos t = true := by
  unfold vigenteEm
  have hnot : ¬ t < t0 := by omega
  simp only [hnot, ↓reduceIte]
  rcases maxDataRestauracao_some_of_mem a t eventos c t2 hrest ht2 with ⟨mRest, hmRest, hleRest⟩
  cases hrev : maxDataRevogacao a t eventos with
  | none => simp
  | some mRev =>
    have hmRev := maxDataRevogacao_le_of_forall a t t2 eventos hrevs mRev hrev
    simp [hmRest]
    omega

private theorem maxDataRevogacao_disposicaoAPar_insert
    (norma nova existente : NormaId) (d t : Int) (pre pos : List EventoNormativo) :
    maxDataRevogacao norma t (pre ++ .disposicaoAPar nova existente d :: pos) =
      maxDataRevogacao norma t (pre ++ pos) := by
  induction pre with
  | nil => rfl
  | cons e rest ih =>
    cases e <;> simp [maxDataRevogacao, ih]

private theorem maxDataRestauracao_disposicaoAPar_insert
    (norma nova existente : NormaId) (d t : Int) (pre pos : List EventoNormativo) :
    maxDataRestauracao norma t (pre ++ .disposicaoAPar nova existente d :: pos) =
      maxDataRestauracao norma t (pre ++ pos) := by
  induction pre with
  | nil => rfl
  | cons e rest ih =>
    cases e <;> simp [maxDataRestauracao, ih]

/-- Garante, para qualquer cadeia de eventos (`pre ++ pos`), norma e instante `t`, que inserir
uma disposição geral ou especial a par das existentes não altera a vigência da norma anterior;
não garante que o intérprete classifique corretamente uma lei nova como "a par" em vez de
incompatível (fidelidade ao texto da LINDB art. 2º, § 2º depende de leitura humana). -/
theorem lindb_art2par2_disposicao_a_par_nao_revoga
    (norma nova existente : NormaId) (inicio d t : Int) (pre pos : List EventoNormativo) :
    vigenteEm norma inicio (pre ++ .disposicaoAPar nova existente d :: pos) t =
      vigenteEm norma inicio (pre ++ pos) t := by
  unfold vigenteEm
  rw [maxDataRevogacao_disposicaoAPar_insert, maxDataRestauracao_disposicaoAPar_insert]

#auditar_axiomas

end Formal.Lindb
