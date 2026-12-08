import Lean.Elab.Command
import Lean.Util.CollectAxioms

open Lean Elab Command

/-- Audita também teoremas privados do módulo e segue as dependências transitivas. -/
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
  logInfo m!"{env.mainModule}: {teoremas.size} teorema(s), axiomas {lista.toList}"
  unless proibidos.isEmpty do
    throwError m!"axiomas não permitidos: {proibidos.toList}"
