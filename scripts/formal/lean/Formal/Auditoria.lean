import Lean.Elab.Command
import Lean.Util.CollectAxioms

open Lean Elab Command

elab "#auditar_axiomas" : command => do
  let env ← getEnv
  let teoremas := env.checked.get.constants.foldStage2 (fun nomes nome info =>
    match info with
    | .thmInfo _ => nomes.push nome
    | _ => nomes) #[]
  let permitidos := [`propext, `Quot.sound, `Classical.choice]
  let usados := (← teoremas.mapM Lean.collectAxioms).foldl (init := ({} : NameSet))
    fun acc axiomas => axiomas.foldl NameSet.insert acc
  let lista := usados.toArray.qsort Name.lt
  let proibidos := lista.filter fun ax => !permitidos.contains ax
  let declarados ← teoremas.foldlM (init := (0 : Nat)) fun acc nome => do
    if !nome.isInternal && (← Lean.findDeclarationRanges? nome).isSome then
      pure (acc + 1)
    else
      pure acc
  logInfo m!"{env.mainModule}: {declarados} teorema(s) declarado(s) ({teoremas.size} thmInfo auditados), axiomas {lista.toList}"
  unless proibidos.isEmpty do
    throwError m!"axiomas não permitidos: {proibidos.toList}"
