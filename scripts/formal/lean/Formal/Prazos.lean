import Init.Omega
import Formal.Auditoria
import Formal.Nucleo

/-!
# Modelo formal universal de contagem de prazos (CPC arts. 219, 220 e 224)

Formaliza a aritmética abstrata de contagem de prazos em dias úteis e dias corridos
sobre um predicado arbitrário `util : Int → Bool` (e sua especialização
`diaUtilCalendario naoUtil`), com hipótese universal de vivacidade `CalendarioVivo`
capaz de cobrir o recesso de 32 dias do art. 220 do CPC (`janela ≥ 35`, sem limite
artificial de 14 dias).

Todos os teoremas são quantificados universalmente sobre calendário, janela, data e prazo,
sem `sorry`, sem axiomas extras e sem `decide` em casos fixos. Não prova fidelidade da
leitura do texto legal nem ligação Aeneas ao código Rust (enunciados abertos para
integração futura).
-/

namespace Formal.Prazos

open Formal.Nucleo

/-! ## Âncoras no Código de Processo Civil (Lei nº 13.105/2015) -/

def fonteCpcArt219 : Fonte :=
  ⟨"federal/br-federal-lei-2015-03-16-13105.md", "art. 219, caput", 2351, 2351⟩

def fonteCpcArt220 : Fonte :=
  ⟨"federal/br-federal-lei-2015-03-16-13105.md", "art. 220, caput", 2357, 2357⟩

def fonteCpcArt224Caput : Fonte :=
  ⟨"federal/br-federal-lei-2015-03-16-13105.md", "art. 224, caput", 2387, 2387⟩

def fonteCpcArt224Par1 : Fonte :=
  ⟨"federal/br-federal-lei-2015-03-16-13105.md", "art. 224, § 1º", 2389, 2389⟩

def fonteCpcArt224Par3 : Fonte :=
  ⟨"federal/br-federal-lei-2015-03-16-13105.md", "art. 224, § 3º", 2393, 2393⟩

/-! ## Predicado de dia útil, vivacidade e funções puras de contagem -/

def diaUtilCalendario (naoUtil : Int → Bool) (z : Int) : Bool :=
  !(Formal.Nucleo.diaSemana z == 5) && !(Formal.Nucleo.diaSemana z == 6) && !naoUtil z

/-- Hipótese universal de vivacidade: a partir de qualquer dia `z`, existe ao menos um
dia útil dentro de `janela` dias consecutivos (`janela ≥ 35` cobre inclusive os 32 dias
de suspensão do art. 220 do CPC somados a fins de semana adjacentes). -/
def CalendarioVivo (util : Int → Bool) (janela : Nat) : Prop :=
  ∀ z : Int, ∃ k : Nat, k < janela ∧ util (z + k) = true

def proximoUtil (util : Int → Bool) (z : Int) : Nat → Int
  | 0 => z
  | fuel + 1 => if util z then z else proximoUtil util (z + 1) fuel

def avancarUteis (util : Int → Bool) (janela : Nat) (comeco : Int) : Nat → Int
  | 0 => comeco
  | n + 1 => proximoUtil util (avancarUteis util janela comeco n + 1) janela

/-- Primeiro dia útil a partir de `comeco` (CPC art. 224, § 1º). -/
def diaComecoEfetivo (util : Int → Bool) (janela : Nat) (comeco : Int) : Int :=
  proximoUtil util comeco janela

/-- Primeiro dia útil seguinte ao da publicação (CPC art. 224, § 3º). -/
def inicioContagemCpc (util : Int → Bool) (janela : Nat) (publicacao : Int) : Int :=
  proximoUtil util (publicacao + 1) janela

/-- Vencimento em `n` dias úteis segundo o CPC (arts. 219 e 224, caput, §§ 1º e 3º). -/
def vencimentoUteisCpc (util : Int → Bool) (janela : Nat) (comeco : Int) (n : Nat) : Int :=
  avancarUteis util janela (diaComecoEfetivo util janela comeco) n

/-- Vencimento nominal em `n` dias corridos sem prorrogação. -/
def vencimentoCorridosNominal (comeco : Int) (n : Nat) : Int :=
  comeco + n

/-- Vencimento em `n` dias corridos com prorrogação do começo e do termo final para o
primeiro dia útil seguinte (CPC art. 224, § 1º). -/
def vencimentoCorridosProrrogado (util : Int → Bool) (janela : Nat) (comeco : Int) (n : Nat) : Int :=
  proximoUtil util (diaComecoEfetivo util janela comeco + n) janela

/-- Quantidade de dias úteis no intervalo semiaberto `[inicio, inicio + len)`. -/
def contarUteisNat (util : Int → Bool) (inicio : Int) : Nat → Nat
  | 0 => 0
  | len + 1 => (if util inicio then 1 else 0) + contarUteisNat util (inicio + 1) len

/-- Quantidade exata de dias úteis `d` com `a < d ≤ b`. -/
def contarUteisEntre (util : Int → Bool) (a b : Int) : Nat :=
  if b ≤ a then 0 else contarUteisNat util (a + 1) (b - a).toNat

/-! ## Lemas estruturais sobre `proximoUtil`, `CalendarioVivo` e `contarUteisNat` -/

theorem CalendarioVivo.janela_pos {util : Int → Bool} {janela : Nat}
    (hVivo : CalendarioVivo util janela) : janela ≥ 1 := by
  rcases hVivo 0 with ⟨k, hk, _⟩
  omega

theorem proximoUtil_ge (util : Int → Bool) (z : Int) (fuel : Nat) :
    z ≤ proximoUtil util z fuel := by
  induction fuel generalizing z with
  | zero => simp [proximoUtil]
  | succ f ih =>
    simp only [proximoUtil]
    split
    · omega
    · have h := ih (z + 1)
      omega

theorem proximoUtil_eq_self_se_util (util : Int → Bool) (z : Int) (fuel : Nat)
    (hJanela : fuel ≥ 1) (hUtil : util z = true) :
    proximoUtil util z fuel = z := by
  cases fuel with
  | zero => omega
  | succ f => simp [proximoUtil, hUtil]

theorem proximoUtil_gt_se_nao_util (util : Int → Bool) (z : Int) (fuel : Nat)
    (hJanela : fuel ≥ 1) (hNaoUtil : util z = false) :
    proximoUtil util z fuel > z := by
  cases fuel with
  | zero => omega
  | succ f =>
    simp only [proximoUtil, hNaoUtil, Bool.false_eq_true, ↓reduceIte]
    have hge := proximoUtil_ge util (z + 1) f
    omega

theorem proximoUtil_eh_util_de_testemunha (util : Int → Bool) (z : Int) (fuel : Nat)
    (h : ∃ k : Nat, k < fuel ∧ util (z + k) = true) :
    util (proximoUtil util z fuel) = true := by
  induction fuel generalizing z with
  | zero =>
    rcases h with ⟨k, hk, _⟩
    omega
  | succ f ih =>
    simp only [proximoUtil]
    split
    · assumption
    · rename_i hnot
      apply ih (z + 1)
      rcases h with ⟨k, hk, hdu⟩
      cases k with
      | zero =>
        have h0 : z + ((0 : Nat) : Int) = z := by omega
        rw [h0] at hdu
        exact absurd hdu hnot
      | succ k' =>
        refine ⟨k', by omega, ?_⟩
        have heq : z + 1 + (k' : Int) = z + ((k' + 1 : Nat) : Int) := by omega
        rw [heq]
        exact hdu

theorem proximoUtil_nenhum_antes (util : Int → Bool) (z : Int) (fuel : Nat) :
    ∀ y : Int, z ≤ y → y < proximoUtil util z fuel → util y = false := by
  induction fuel generalizing z with
  | zero =>
    intro y hy1 hy2
    simp [proximoUtil] at hy2
    omega
  | succ f ih =>
    intro y hy1 hy2
    simp only [proximoUtil] at hy2
    split at hy2
    · omega
    · rename_i hnot
      by_cases hyz : y = z
      · subst hyz
        cases hzu : util y
        · rfl
        · exact absurd hzu hnot
      · exact ih (z + 1) y (by omega) hy2

theorem proximoUtil_congr (util₁ util₂ : Int → Bool) (z : Int) (fuel : Nat)
    (h : ∀ d : Int, z ≤ d → util₁ d = util₂ d) :
    proximoUtil util₁ z fuel = proximoUtil util₂ z fuel := by
  induction fuel generalizing z with
  | zero => rfl
  | succ f ih =>
    simp only [proximoUtil, h z (Int.le_refl z)]
    split
    · rfl
    · exact ih (z + 1) (fun d hd => h d (by omega))

theorem contarUteisNat_add (util : Int → Bool) (inicio : Int) (m k : Nat) :
    contarUteisNat util inicio (m + k) =
      contarUteisNat util inicio m + contarUteisNat util (inicio + m) k := by
  induction m generalizing inicio with
  | zero => simp [contarUteisNat]
  | succ m' ih =>
    have heq : inicio + 1 + (m' : Int) = inicio + ((m' + 1 : Nat) : Int) := by omega
    calc
      contarUteisNat util inicio (m' + 1 + k)
          = contarUteisNat util inicio ((m' + k) + 1) := by congr 1; omega
      _ = (if util inicio then 1 else 0) + contarUteisNat util (inicio + 1) (m' + k) := rfl
      _ = (if util inicio then 1 else 0) +
            (contarUteisNat util (inicio + 1) m' + contarUteisNat util (inicio + 1 + m') k) := by
            rw [ih]
      _ = ((if util inicio then 1 else 0) + contarUteisNat util (inicio + 1) m') +
            contarUteisNat util (inicio + ((m' + 1 : Nat) : Int)) k := by
            rw [heq]; omega
      _ = contarUteisNat util inicio (m' + 1) +
            contarUteisNat util (inicio + ((m' + 1 : Nat) : Int)) k := rfl

theorem contarUteisNat_eq_zero (util : Int → Bool) (inicio : Int) (len : Nat)
    (h : ∀ i : Nat, i < len → util (inicio + i) = false) :
    contarUteisNat util inicio len = 0 := by
  induction len generalizing inicio with
  | zero => rfl
  | succ k ih =>
    have h0 : util inicio = false := by
      have := h 0 (Nat.zero_lt_succ k)
      simpa using this
    have hk : ∀ i : Nat, i < k → util ((inicio + 1) + i) = false := by
      intro i hi
      have heq : (inicio + 1) + (i : Int) = inicio + ((i + 1 : Nat) : Int) := by omega
      rw [heq]
      exact h (i + 1) (Nat.succ_lt_succ hi)
    simp [contarUteisNat, h0, ih (inicio + 1) hk]

theorem contarUteisEntre_add (util : Int → Bool) (a b c : Int)
    (hab : a ≤ b) (hbc : b ≤ c) :
    contarUteisEntre util a c = contarUteisEntre util a b + contarUteisEntre util b c := by
  by_cases ha : b ≤ a
  · have heq : a = b := by omega
    subst heq
    simp [contarUteisEntre]
  · by_cases hb : c ≤ b
    · have heq : b = c := by omega
      subst heq
      simp [contarUteisEntre]
    · have hca : ¬ c ≤ a := by omega
      simp only [contarUteisEntre, ha, hb, hca, ↓reduceIte]
      have hlen : (c - a).toNat = (b - a).toNat + (c - b).toNat := by omega
      have hmid : a + 1 + ((b - a).toNat : Int) = b + 1 := by omega
      rw [hlen, contarUteisNat_add, hmid]

theorem contarUteisEntre_proximoUtil (util : Int → Bool) (janela : Nat) (a : Int)
    (hVivo : CalendarioVivo util janela) :
    contarUteisEntre util a (proximoUtil util (a + 1) janela) = 1 := by
  let d := proximoUtil util (a + 1) janela
  change contarUteisEntre util a d = 1
  have hd_ge : a + 1 ≤ d := proximoUtil_ge util (a + 1) janela
  have hd_util : util d = true := proximoUtil_eh_util_de_testemunha util (a + 1) janela (hVivo (a + 1))
  have hnot : ¬ d ≤ a := by omega
  simp only [contarUteisEntre, hnot, ↓reduceIte]
  have hlen : (d - a).toNat = (d - (a + 1)).toNat + 1 := by omega
  have hzero : contarUteisNat util (a + 1) (d - (a + 1)).toNat = 0 := by
    apply contarUteisNat_eq_zero
    intro i hi
    apply proximoUtil_nenhum_antes util (a + 1) janela
    · omega
    · omega
  have hmid : a + 1 + ((d - (a + 1)).toNat : Int) = d := by omega
  rw [hlen, contarUteisNat_add, hzero, hmid]
  simp [contarUteisNat, hd_util]

/-! ## (a) O vencimento é sempre dia útil -/

/-- Sob `CalendarioVivo util janela` e `n ≥ 1`, `avancarUteis` termina em dia útil. -/
theorem avancarUteis_eh_dia_util (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (comeco : Int) (n : Nat) (hn : n ≥ 1) :
    util (avancarUteis util janela comeco n) = true := by
  cases n with
  | zero => omega
  | succ k =>
    simp only [avancarUteis]
    exact proximoUtil_eh_util_de_testemunha util _ janela (hVivo _)

/-- Sob `CalendarioVivo util janela`, `vencimentoUteisCpc` é dia útil para todo `n : Nat`
(inclusive `n = 0`, pois `diaComecoEfetivo` já desloca para dia útil). -/
theorem vencimentoUteisCpc_eh_dia_util (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (comeco : Int) (n : Nat) :
    util (vencimentoUteisCpc util janela comeco n) = true := by
  cases n with
  | zero =>
    simp only [vencimentoUteisCpc, avancarUteis, diaComecoEfetivo]
    exact proximoUtil_eh_util_de_testemunha util comeco janela (hVivo comeco)
  | succ k =>
    exact avancarUteis_eh_dia_util util janela hVivo (diaComecoEfetivo util janela comeco) (k + 1)
      (Nat.succ_pos k)

/-- Sob `CalendarioVivo util janela`, `vencimentoCorridosProrrogado` é dia útil. -/
theorem vencimentoCorridosProrrogado_eh_dia_util (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (comeco : Int) (n : Nat) :
    util (vencimentoCorridosProrrogado util janela comeco n) = true := by
  simp only [vencimentoCorridosProrrogado]
  exact proximoUtil_eh_util_de_testemunha util _ janela (hVivo _)

/-! ## (b) Monotonicidade em `n` e na data inicial -/

theorem avancarUteis_succ_gt (util : Int → Bool) (janela : Nat) (comeco : Int) (n : Nat) :
    avancarUteis util janela comeco (n + 1) > avancarUteis util janela comeco n := by
  simp only [avancarUteis]
  have h := proximoUtil_ge util (avancarUteis util janela comeco n + 1) janela
  omega

/-- Aumentar estritamente `n` desloca estritamente para frente o vencimento de `avancarUteis`. -/
theorem avancarUteis_estritamente_crescente_n (util : Int → Bool) (janela : Nat)
    (comeco : Int) (n₁ n₂ : Nat) (h : n₁ < n₂) :
    avancarUteis util janela comeco n₁ < avancarUteis util janela comeco n₂ := by
  induction n₂ with
  | zero => omega
  | succ k ih =>
    have hstep := avancarUteis_succ_gt util janela comeco k
    by_cases hlt : n₁ < k
    · have ihk := ih hlt
      omega
    · have heq : n₁ = k := by omega
      subst heq
      exact hstep

theorem avancarUteis_monotono_n (util : Int → Bool) (janela : Nat)
    (comeco : Int) (n₁ n₂ : Nat) (h : n₁ ≤ n₂) :
    avancarUteis util janela comeco n₁ ≤ avancarUteis util janela comeco n₂ := by
  by_cases hlt : n₁ < n₂
  · exact Int.le_of_lt (avancarUteis_estritamente_crescente_n util janela comeco n₁ n₂ hlt)
  · have heq : n₁ = n₂ := by omega
    subst heq
    exact Int.le_refl _

theorem vencimentoUteisCpc_monotono_n (util : Int → Bool) (janela : Nat)
    (comeco : Int) (n₁ n₂ : Nat) (h : n₁ ≤ n₂) :
    vencimentoUteisCpc util janela comeco n₁ ≤ vencimentoUteisCpc util janela comeco n₂ :=
  avancarUteis_monotono_n util janela (diaComecoEfetivo util janela comeco) n₁ n₂ h

/-- Sob `CalendarioVivo util janela`, `proximoUtil` é monótono na data de partida. -/
theorem proximoUtil_monotono_data (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (z₁ z₂ : Int) (h : z₁ ≤ z₂) :
    proximoUtil util z₁ janela ≤ proximoUtil util z₂ janela := by
  let d₁ := proximoUtil util z₁ janela
  let d₂ := proximoUtil util z₂ janela
  change d₁ ≤ d₂
  have hd₂_ge : z₂ ≤ d₂ := proximoUtil_ge util z₂ janela
  have hd₂_util : util d₂ = true := proximoUtil_eh_util_de_testemunha util z₂ janela (hVivo z₂)
  by_cases hlt : d₂ < d₁
  · have hfalse : util d₂ = false := proximoUtil_nenhum_antes util z₁ janela d₂ (by omega) hlt
    rw [hd₂_util] at hfalse
    cases hfalse
  · omega

theorem avancarUteis_monotono_data (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (c₁ c₂ : Int) (n : Nat) (h : c₁ ≤ c₂) :
    avancarUteis util janela c₁ n ≤ avancarUteis util janela c₂ n := by
  induction n with
  | zero => exact h
  | succ k ih =>
    simp only [avancarUteis]
    exact proximoUtil_monotono_data util janela hVivo _ _ (by omega)

theorem vencimentoUteisCpc_monotono_data (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (c₁ c₂ : Int) (n : Nat) (h : c₁ ≤ c₂) :
    vencimentoUteisCpc util janela c₁ n ≤ vencimentoUteisCpc util janela c₂ n := by
  simp only [vencimentoUteisCpc]
  apply avancarUteis_monotono_data util janela hVivo
  exact proximoUtil_monotono_data util janela hVivo c₁ c₂ h

theorem vencimentoCorridosProrrogado_monotono_n (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (comeco : Int) (n₁ n₂ : Nat) (h : n₁ ≤ n₂) :
    vencimentoCorridosProrrogado util janela comeco n₁ ≤
      vencimentoCorridosProrrogado util janela comeco n₂ := by
  simp only [vencimentoCorridosProrrogado]
  apply proximoUtil_monotono_data util janela hVivo
  omega

theorem vencimentoCorridosProrrogado_monotono_data (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (c₁ c₂ : Int) (n : Nat) (h : c₁ ≤ c₂) :
    vencimentoCorridosProrrogado util janela c₁ n ≤
      vencimentoCorridosProrrogado util janela c₂ n := by
  simp only [vencimentoCorridosProrrogado]
  apply proximoUtil_monotono_data util janela hVivo
  have hce : diaComecoEfetivo util janela c₁ ≤ diaComecoEfetivo util janela c₂ :=
    proximoUtil_monotono_data util janela hVivo c₁ c₂ h
  omega

/-! ## (c) CPC art. 224: exclusão do dia do começo e contagem exata de `n` dias úteis -/

theorem avancarUteis_exclui_comeco (util : Int → Bool) (janela : Nat)
    (comeco : Int) (n : Nat) (hn : n ≥ 1) :
    avancarUteis util janela comeco n > comeco :=
  avancarUteis_estritamente_crescente_n util janela comeco 0 n (by omega)

theorem avancarUteis_independe_util_comeco (util₁ util₂ : Int → Bool) (janela : Nat)
    (comeco : Int) (n : Nat) (h : ∀ d : Int, d > comeco → util₁ d = util₂ d) :
    avancarUteis util₁ janela comeco n = avancarUteis util₂ janela comeco n := by
  induction n with
  | zero => rfl
  | succ k ih =>
    simp only [avancarUteis]
    rw [ih]
    have hge : avancarUteis util₂ janela comeco k ≥ comeco :=
      avancarUteis_monotono_n util₂ janela comeco 0 k (Nat.zero_le k)
    exact proximoUtil_congr util₁ util₂ _ janela (fun d hd => h d (by omega))

theorem avancarUteis_contarUteisEntre_exato (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (comeco : Int) (n : Nat) :
    contarUteisEntre util comeco (avancarUteis util janela comeco n) = n := by
  induction n with
  | zero => simp [avancarUteis, contarUteisEntre]
  | succ k ih =>
    let prev := avancarUteis util janela comeco k
    let next := proximoUtil util (prev + 1) janela
    have h1 : comeco ≤ prev := avancarUteis_monotono_n util janela comeco 0 k (Nat.zero_le k)
    have h2 : prev ≤ next := by
      have hge := proximoUtil_ge util (prev + 1) janela
      omega
    calc
      contarUteisEntre util comeco (avancarUteis util janela comeco (k + 1))
          = contarUteisEntre util comeco next := rfl
      _ = contarUteisEntre util comeco prev + contarUteisEntre util prev next :=
            contarUteisEntre_add util comeco prev next h1 h2
      _ = k + 1 := by
            rw [ih, contarUteisEntre_proximoUtil util janela prev hVivo]

theorem vencimentoUteisCpc_contarUteisEntre_exato (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (comeco : Int) (n : Nat) :
    contarUteisEntre util (diaComecoEfetivo util janela comeco)
      (vencimentoUteisCpc util janela comeco n) = n :=
  avancarUteis_contarUteisEntre_exato util janela hVivo (diaComecoEfetivo util janela comeco) n

theorem vencimentoUteisCpc_um_dia_eq_inicioContagem (util : Int → Bool) (janela : Nat)
    (comeco : Int) (hUtil : util comeco = true) :
    vencimentoUteisCpc util janela comeco 1 = inicioContagemCpc util janela comeco := by
  cases janela with
  | zero =>
    simp [vencimentoUteisCpc, diaComecoEfetivo, inicioContagemCpc, avancarUteis, proximoUtil]
  | succ f =>
    simp [vencimentoUteisCpc, diaComecoEfetivo, inicioContagemCpc, avancarUteis, proximoUtil, hUtil]

/-! ## (d) Dobra de prazo = contagem de `2n` dias úteis -/

theorem avancarUteis_add (util : Int → Bool) (janela : Nat)
    (comeco : Int) (m n : Nat) :
    avancarUteis util janela (avancarUteis util janela comeco m) n =
      avancarUteis util janela comeco (m + n) := by
  induction n with
  | zero => rfl
  | succ k ih =>
    simp only [avancarUteis]
    rw [ih]
    rfl

theorem avancarUteis_dobra (util : Int → Bool) (janela : Nat)
    (comeco : Int) (n : Nat) :
    avancarUteis util janela (avancarUteis util janela comeco n) n =
      avancarUteis util janela comeco (2 * n) := by
  have h2 : n + n = 2 * n := by omega
  rw [← h2]
  exact avancarUteis_add util janela comeco n n

theorem vencimentoUteisCpc_dobra (util : Int → Bool) (janela : Nat)
    (hVivo : CalendarioVivo util janela) (comeco : Int) (n : Nat) :
    vencimentoUteisCpc util janela (vencimentoUteisCpc util janela comeco n) n =
      vencimentoUteisCpc util janela comeco (2 * n) := by
  have hJanela : janela ≥ 1 := hVivo.janela_pos
  have hUtil : util (vencimentoUteisCpc util janela comeco n) = true :=
    vencimentoUteisCpc_eh_dia_util util janela hVivo comeco n
  have hDia : diaComecoEfetivo util janela (vencimentoUteisCpc util janela comeco n) =
      vencimentoUteisCpc util janela comeco n :=
    proximoUtil_eq_self_se_util util _ janela hJanela hUtil
  calc
    vencimentoUteisCpc util janela (vencimentoUteisCpc util janela comeco n) n
        = avancarUteis util janela
            (diaComecoEfetivo util janela (vencimentoUteisCpc util janela comeco n)) n := rfl
    _ = avancarUteis util janela (vencimentoUteisCpc util janela comeco n) n := by rw [hDia]
    _ = avancarUteis util janela
          (avancarUteis util janela (diaComecoEfetivo util janela comeco) n) n := rfl
    _ = avancarUteis util janela (diaComecoEfetivo util janela comeco) (2 * n) :=
          avancarUteis_dobra util janela (diaComecoEfetivo util janela comeco) n

/-! ## (e) Dias corridos ≠ dias úteis somente quando há dia não útil no intervalo -/

theorem avancarUteis_eq_corridos_se_todos_uteis (util : Int → Bool) (janela : Nat)
    (hJanela : janela ≥ 1) (comeco : Int) (n : Nat)
    (hTodos : ∀ d : Int, comeco < d → d ≤ comeco + n → util d = true) :
    avancarUteis util janela comeco n = comeco + n := by
  induction n with
  | zero => simp [avancarUteis]
  | succ k ih =>
    have hk : ∀ d : Int, comeco < d → d ≤ comeco + k → util d = true :=
      fun d hd1 hd2 => hTodos d hd1 (by omega)
    have ihk := ih hk
    simp only [avancarUteis, ihk]
    have hnext : util (comeco + (k : Int) + 1) = true :=
      hTodos (comeco + (k : Int) + 1) (by omega) (by omega)
    rw [proximoUtil_eq_self_se_util util _ janela hJanela hnext]
    omega

private theorem avancarUteis_ge_corridos_passo (util : Int → Bool) (janela : Nat)
    (comeco : Int) (n : Nat) :
    avancarUteis util janela comeco n ≥ comeco + n := by
  induction n with
  | zero => simp [avancarUteis]
  | succ k ih =>
    have hgt := avancarUteis_succ_gt util janela comeco k
    omega

private theorem avancarUteis_prefix_eq_corridos (util : Int → Bool) (janela : Nat)
    (comeco : Int) (n : Nat) (heq : avancarUteis util janela comeco n = comeco + n) :
    ∀ m : Nat, m ≤ n → avancarUteis util janela comeco m = comeco + m := by
  induction n with
  | zero =>
    intro m hm
    have hm0 : m = 0 := by omega
    subst hm0
    simp [avancarUteis]
  | succ k ih =>
    intro m hm
    by_cases hmk : m = k + 1
    · subst hmk
      exact heq
    · have hm_le : m ≤ k := by omega
      have hstep := avancarUteis_succ_gt util janela comeco k
      have hk_ge := avancarUteis_ge_corridos_passo util janela comeco k
      have hk_eq : avancarUteis util janela comeco k = comeco + k := by omega
      exact ih hk_eq m hm_le

private theorem avancarUteis_nao_eq_corridos_se_existe_nao_util (util : Int → Bool) (janela : Nat)
    (hJanela : janela ≥ 1) (comeco : Int) (n : Nat)
    (hExiste : ∃ d : Int, comeco < d ∧ d ≤ comeco + n ∧ util d = false) :
    avancarUteis util janela comeco n ≠ comeco + n := by
  intro heq
  rcases hExiste with ⟨d, hd1, hd2, hdFalse⟩
  have hmono := avancarUteis_prefix_eq_corridos util janela comeco n heq
  let m := (d - comeco - 1).toNat
  have hm_lt : m + 1 ≤ n := by omega
  have hm_eq := hmono m (by omega)
  have hm1_eq := hmono (m + 1) hm_lt
  have hd_eq : comeco + (m : Int) + 1 = d := by omega
  have hgt : avancarUteis util janela comeco (m + 1) > d := by
    simp only [avancarUteis, hm_eq, hd_eq]
    exact proximoUtil_gt_se_nao_util util d janela hJanela hdFalse
  have hd_eq2 : comeco + ((m + 1 : Nat) : Int) = d := by omega
  omega

private theorem avancarUteis_ne_corridos_implica_nao_util (util : Int → Bool) (janela : Nat)
    (hJanela : janela ≥ 1) (comeco : Int) (n : Nat)
    (hne : avancarUteis util janela comeco n ≠ comeco + n) :
    ∃ d : Int, comeco < d ∧ d ≤ comeco + n ∧ util d = false := by
  induction n with
  | zero =>
    simp [avancarUteis] at hne
  | succ k ih =>
    cases hlast : util (comeco + (k : Int) + 1) with
    | false =>
      exact ⟨comeco + (k : Int) + 1, by omega, by omega, hlast⟩
    | true =>
      have hk_ne : avancarUteis util janela comeco k ≠ comeco + k := by
        intro hk_eq
        apply hne
        simp only [avancarUteis, hk_eq]
        rw [proximoUtil_eq_self_se_util util _ janela hJanela hlast]
        omega
      rcases ih hk_ne with ⟨d, hd1, hd2, hdFalse⟩
      exact ⟨d, hd1, by omega, hdFalse⟩

theorem corridos_nominal_ne_uteis_iff_existe_nao_util (util : Int → Bool) (janela : Nat)
    (hJanela : janela ≥ 1) (comeco : Int) (n : Nat) :
    avancarUteis util janela comeco n ≠ vencimentoCorridosNominal comeco n ↔
      ∃ d : Int, comeco < d ∧ d ≤ comeco + n ∧ util d = false := by
  constructor
  · exact avancarUteis_ne_corridos_implica_nao_util util janela hJanela comeco n
  · exact avancarUteis_nao_eq_corridos_se_existe_nao_util util janela hJanela comeco n

theorem corridos_prorrogado_ne_uteis_implica_existe_nao_util (util : Int → Bool) (janela : Nat)
    (hJanela : janela ≥ 1) (comeco : Int) (n : Nat) (hUtil : util comeco = true)
    (hne : vencimentoCorridosProrrogado util janela comeco n ≠
      vencimentoUteisCpc util janela comeco n) :
    ∃ d : Int, comeco < d ∧ d ≤ comeco + n ∧ util d = false := by
  have hce : diaComecoEfetivo util janela comeco = comeco :=
    proximoUtil_eq_self_se_util util comeco janela hJanela hUtil
  simp only [vencimentoCorridosProrrogado, vencimentoUteisCpc, hce] at hne
  apply avancarUteis_ne_corridos_implica_nao_util util janela hJanela comeco n
  intro heq
  apply hne
  rw [heq]
  cases n with
  | zero =>
    have h0 : comeco + ((0 : Nat) : Int) = comeco := by omega
    rw [h0]
    exact proximoUtil_eq_self_se_util util comeco janela hJanela hUtil
  | succ k =>
    cases hterm : util (comeco + ((k + 1 : Nat) : Int)) with
    | true =>
      exact proximoUtil_eq_self_se_util util _ janela hJanela hterm
    | false =>
      have hbad : avancarUteis util janela comeco (k + 1) ≠ comeco + ((k + 1 : Nat) : Int) :=
        avancarUteis_nao_eq_corridos_se_existe_nao_util util janela hJanela comeco (k + 1)
          ⟨comeco + ((k + 1 : Nat) : Int), by omega, by omega, hterm⟩
      exact absurd heq hbad

/-! ## Definições puras para ponte Aeneas (`deDias`, `pascoa`, `regraAplicaEm`) -/

def deDias (z : Int) : Int × Int × Int :=
  let zDeslocado := z + 719468
  let era := zDeslocado.ediv 146097
  let doe := zDeslocado - era * 146097
  let yoe := (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365
  let doy := doe - (365 * yoe + yoe / 4 - yoe / 100)
  let mp := (5 * doy + 2) / 153
  let d := doy - (153 * mp + 2) / 5 + 1
  let m := if mp < 10 then mp + 3 else mp - 9
  let ano := if m ≤ 2 then yoe + era * 400 + 1 else yoe + era * 400
  (ano, m, d)

def pascoaGregoriana (ano : Int) : Option (Int × Int × Int) :=
  if ano < 1583 || ano > 4099 then none
  else
    let cicloMetonico := ano % 19
    let seculo := ano / 100
    let anoSeculo := ano % 100
    let seculoDiv4 := seculo / 4
    let seculoMod4 := seculo % 4
    let correcaoF := (seculo + 8) / 25
    let correcaoG := (seculo - correcaoF + 1) / 3
    let epacta := (19 * cicloMetonico + seculo - seculoDiv4 - correcaoG + 15) % 30
    let anoDiv4 := anoSeculo / 4
    let anoMod4 := anoSeculo % 4
    let restoSemana := (32 + 2 * seculoMod4 + 2 * anoDiv4 - epacta - anoMod4) % 7
    let ajusteM := (cicloMetonico + 11 * epacta + 22 * restoSemana) / 451
    let somaN := epacta + restoSemana - 7 * ajusteM + 114
    let mes := somaN / 31
    let dia := (somaN % 31) + 1
    some (ano, mes, dia)

def pascoaDias (ano : Int) : Option Int :=
  match pascoaGregoriana ano with
  | some (a, m, d) => some (Formal.Nucleo.diasNucleo a m d)
  | none => none

def mdLe (m1 d1 m2 d2 : Int) : Bool :=
  m1 < m2 || (m1 == m2 && d1 ≤ d2)

def intervaloAnualContem (inicioMes inicioDia fimMes fimDia mes dia : Int) : Bool :=
  if mdLe inicioMes inicioDia fimMes fimDia then
    mdLe inicioMes inicioDia mes dia && mdLe mes dia fimMes fimDia
  else
    mdLe inicioMes inicioDia mes dia || mdLe mes dia fimMes fimDia

inductive RegraCalendarioPura where
  | dataFixa (mes dia : Int)
  | dataUnica (ano mes dia : Int)
  | movelPascoa (deslocamentoDias : Int)
  | movelPascoaIntervalo (deslocamentoInicio deslocamentoFim : Int)
  | intervaloAnual (inicioMes inicioDia fimMes fimDia : Int)
  deriving DecidableEq

def regraAplicaEm (regra : RegraCalendarioPura) (ano mes dia z : Int) : Bool :=
  match regra with
  | .dataFixa m d => mes == m && dia == d
  | .dataUnica a m d => ano == a && mes == m && dia == d
  | .movelPascoa desl =>
    match pascoaDias ano with
    | some pascoa => z == pascoa + desl
    | none => false
  | .movelPascoaIntervalo dIni dFim =>
    match pascoaDias ano with
    | some pascoa => pascoa + dIni ≤ z && z ≤ pascoa + dFim
    | none => false
  | .intervaloAnual iMes iDia fMes fDia =>
    intervaloAnualContem iMes iDia fMes fDia mes dia

#auditar_axiomas

end Formal.Prazos
