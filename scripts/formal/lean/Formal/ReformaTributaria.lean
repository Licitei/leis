import Init.Omega
import Lean.Elab.Tactic.Decide
import Formal.Auditoria

/-!
Contagem de tarefas da reforma tributária.

Relato de @diogoloff (https://x.com/i/status/2130717910817792373): da semana
passada até hoje, 3 notas técnicas foram modificadas pelo comitê; a lista
teria 15 itens para resolver até 31/12, dos quais 7 já resolvidos e 14 ainda
pendentes. Numa lista fechada a conta não fecha.
-/

namespace Formal.ReformaTributaria

/-- Itens ainda pendentes numa lista fechada: o total menos os já resolvidos. -/
def pendentes (total resolvidos : Nat) : Nat :=
  total - resolvidos

/-- A contagem fecha quando os resolvidos cabem no total e o saldo declarado
é exatamente `pendentes`. -/
def contagemCoerente (total resolvidos declarados : Nat) : Prop :=
  resolvidos ≤ total ∧ declarados = pendentes total resolvidos

/-- Notas técnicas modificadas pelo comitê no intervalo do relato. -/
def ntsModificadas : Nat := 3

instance (total resolvidos declarados : Nat) :
    Decidable (contagemCoerente total resolvidos declarados) := by
  unfold contagemCoerente pendentes
  infer_instance

/-- Lema: com 15 itens e 7 resolvidos, ficam 8 pendentes. -/
theorem pendentes_15_7 : pendentes 15 7 = 8 := by
  decide +kernel

/-- A conta anunciada, `15 - 7 = 14`, não vale. -/
theorem quinze_menos_sete_nao_e_14 : (15 : Nat) - 7 ≠ 14 := by
  decide +kernel

/-- A lista de 15 itens, com 7 resolvidos e 14 pendentes, é inconsistente. -/
theorem contagem_reclamada_inconsistente : ¬ contagemCoerente 15 7 14 := by
  decide +kernel

/--
Ficar com 14 pendentes depois de resolver 7 exige pelo menos 21 itens.
O excedente sobre os 15 anunciados é de 6 itens novos: cabe aí o efeito das
`ntsModificadas` notas técnicas que o comitê alterou e a lista original não contava.
-/
theorem quatorze_pendentes_apos_sete_exige_ao_menos_21 (total : Nat)
    (h : pendentes total 7 = 14) :
    21 ≤ total ∧ total - 15 = 6 ∧ ntsModificadas ≤ total - 15 := by
  unfold pendentes ntsModificadas at *
  omega

#auditar_axiomas

end Formal.ReformaTributaria
