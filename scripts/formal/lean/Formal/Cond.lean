import Formal.Auditoria

namespace Formal.Cond

/-- Operadores de comparação suportados pelo AST de condições. -/
inductive Op where
  | eq
  | le
  | lt
  | ge
  | gt
  | ne
  deriving DecidableEq, Repr

/-- Valores primitivos manipulados por `Cond`. -/
inductive Valor where
  | inteiro (v : Int)
  | booleano (v : Bool)
  | simbolo (codigo : String) (rotulo : String)
  deriving DecidableEq, Repr

/-- Descritor executável e legível de um campo de um fato `α`. -/
structure Campo (α : Type) where
  id : String
  rotulo : String
  ler : α → Valor

/-- Expressão atômica em uma comparação: campo do fato ou constante. -/
inductive Expr (α : Type) where
  | campo (c : Campo α)
  | constante (v : Valor)

/-- Condição representada como dado inspecionável (AST). -/
inductive Cond (α : Type) where
  | verdadeiro
  | falso
  | cmp (op : Op) (esq dir : Expr α)
  | e (esq dir : Cond α)
  | ou (esq dir : Cond α)
  | nao (sub : Cond α)

/-- Cláusula ou trecho do dispositivo oficial deixado de fora do modelo, com motivo explícito. -/
structure ClausulaForaDoModelo where
  trecho : String
  motivo : String
  deriving DecidableEq, Repr

def denotaExpr {α : Type} : Expr α → α → Valor
  | .campo c, x => c.ler x
  | .constante v, _ => v

/-- Igualdade semântica de `Valor`: símbolos são comparados apenas pelo `codigo` estável,
ignorando o `rotulo` de apresentação em português. -/
def valorEq : Valor → Valor → Bool
  | .inteiro a, .inteiro b => decide (a = b)
  | .booleano a, .booleano b => decide (a = b)
  | .simbolo c₁ _, .simbolo c₂ _ => decide (c₁ = c₂)
  | _, _ => false

def cmpValor : Op → Valor → Valor → Bool
  | .eq, a, b => valorEq a b
  | .ne, a, b => !valorEq a b
  | .le, .inteiro a, .inteiro b => decide (a ≤ b)
  | .lt, .inteiro a, .inteiro b => decide (a < b)
  | .ge, .inteiro a, .inteiro b => decide (a ≥ b)
  | .gt, .inteiro a, .inteiro b => decide (a > b)
  | _, _, _ => false

/-- Semântica executável do AST `Cond`. -/
def denota {α : Type} : Cond α → α → Bool
  | .verdadeiro, _ => true
  | .falso, _ => false
  | .cmp op esq dir, x => cmpValor op (denotaExpr esq x) (denotaExpr dir x)
  | .e esq dir, x => denota esq x && denota dir x
  | .ou esq dir, x => denota esq x || denota dir x
  | .nao sub, x => !denota sub x

/-- Símbolo curto do operador para inspeção estrutural. -/
def opSimbolo : Op → String
  | .eq => "="
  | .le => "<="
  | .lt => "<"
  | .ge => ">="
  | .gt => ">"
  | .ne => "!="

/-- Tradução mecânica do operador para português controlado. -/
def opParaPt : Op → String
  | .eq => "é igual a"
  | .le => "é menor ou igual a"
  | .lt => "é menor que"
  | .ge => "é maior ou igual a"
  | .gt => "é maior que"
  | .ne => "é diferente de"

/-- Tradução mecânica de um `Valor` para português controlado. -/
def valorParaPt : Valor → String
  | .inteiro v => toString v
  | .booleano true => "verdadeiro"
  | .booleano false => "falso"
  | .simbolo _ rotulo => rotulo

/-- Tradução mecânica de uma `Expr` para português controlado. -/
def exprParaPt {α : Type} : Expr α → String
  | .campo c => c.rotulo
  | .constante v => valorParaPt v

/-- Tradução mecânica de `Cond` para português controlado, preservando precedência. -/
def condParaPtAux {α : Type} (parentPrec : Nat) : Cond α → String
  | .verdadeiro => "sempre verdadeiro"
  | .falso => "sempre falso"
  | .cmp op esq dir => s!"{exprParaPt esq} {opParaPt op} {exprParaPt dir}"
  | .nao sub => s!"não ({condParaPtAux 3 sub})"
  | .e esq dir =>
    let txt := s!"{condParaPtAux 2 esq} e {condParaPtAux 2 dir}"
    if parentPrec > 2 then s!"({txt})" else txt
  | .ou esq dir =>
    let txt := s!"{condParaPtAux 1 esq} ou {condParaPtAux 1 dir}"
    if parentPrec > 1 then s!"({txt})" else txt

def condParaPt {α : Type} (c : Cond α) : String :=
  condParaPtAux 0 c

theorem denota_verdadeiro {α : Type} (x : α) :
    denota .verdadeiro x = true :=
  rfl

theorem denota_falso {α : Type} (x : α) :
    denota .falso x = false :=
  rfl

theorem denota_e {α : Type} (a b : Cond α) (x : α) :
    denota (.e a b) x = (denota a x && denota b x) :=
  rfl

theorem denota_ou {α : Type} (a b : Cond α) (x : α) :
    denota (.ou a b) x = (denota a x || denota b x) :=
  rfl

theorem denota_nao {α : Type} (a : Cond α) (x : α) :
    denota (.nao a) x = !denota a x :=
  rfl

theorem denota_nao_nao {α : Type} (a : Cond α) (x : α) :
    denota (.nao (.nao a)) x = denota a x := by
  simp [denota]

theorem denota_e_comm {α : Type} (a b : Cond α) (x : α) :
    denota (.e a b) x = denota (.e b a) x := by
  simp [denota, Bool.and_comm]

theorem denota_ou_comm {α : Type} (a b : Cond α) (x : α) :
    denota (.ou a b) x = denota (.ou b a) x := by
  simp [denota, Bool.or_comm]

theorem valorEq_refl (v : Valor) : valorEq v v = true := by
  cases v <;> simp [valorEq]

theorem cmpValor_simbolo_ignora_rotulo (c r₁ r₂ : String) :
    cmpValor .eq (.simbolo c r₁) (.simbolo c r₂) = true := by
  simp [cmpValor, valorEq]

theorem denota_eq_refl {α : Type} (e : Expr α) (x : α) :
    denota (.cmp .eq e e) x = true := by
  simp [denota, cmpValor, valorEq_refl]

theorem denota_ne_eq_not_eq {α : Type} (a b : Expr α) (x : α) :
    denota (.cmp .ne a b) x = !denota (.cmp .eq a b) x :=
  rfl

#auditar_axiomas

end Formal.Cond
