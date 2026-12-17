import Formal.Irpf

open Formal.Irpf

private def tokensLinha (s : String) : List String :=
  let (acc, cur) := s.foldl (init := ([], "")) fun (acc, cur) c =>
    if c == ' ' || c == '\t' || c == '\r' || c == '\n' then
      if cur.isEmpty then (acc, "") else (cur :: acc, "")
    else
      (acc, cur.push c)
  let acc' := if cur.isEmpty then acc else cur :: acc
  acc'.reverse

private def splitVirgulas (s : String) : List String :=
  if s.isEmpty || s == "-" then []
  else
    let (acc, cur) := s.foldl (init := ([], "")) fun (acc, cur) c =>
      if c == ',' then (cur :: acc, "") else (acc, cur.push c)
    (cur :: acc).reverse

private def parseNat (nome tok : String) : Except String Nat :=
  match tok.toNat? with
  | some n => .ok n
  | none => .error s!"{nome} inválido: {tok}"

private def parseNatLista (s : String) : Except String (List Nat) :=
  (splitVirgulas s).mapM (parseNat "instrucao")

private def opcaoStr : OpcaoDeclaracao → String
  | .simplificada => "simplificada"
  | .completa => "completa"

private def processarLinha (linha : String) : Except String (Option String) := do
  let toks := tokensLinha linha
  match toks with
  | [] => return none
  | ["tabela2025", bStr] =>
    let b ← parseNat "base" bStr
    return some s!"{b} {impostoAnual2025 b} {impostoAnual2025Pol .halfEven b}"
  | ["tabela2026", bStr] =>
    let b ← parseNat "base" bStr
    return some s!"{b} {impostoAnual2026 b} {impostoAnual2026Pol .halfEven b}"
  | ["mensal2026", salStr, dedStr] =>
    let sal ← parseNat "salario" salStr
    let ded ← parseNat "deducoes" dedStr
    let base := sal - max ded descontoSimplificadoMensal2026Centavos
    let imp := impostoMensal2026 base
    let red := reducaoMensal2026 sal imp
    let irrf := imp - red
    return some s!"{base} {imp} {red} {irrf}"
  | ["anual2026", rendStr, dedStr] =>
    let rend ← parseNat "rendimento" rendStr
    let ded ← parseNat "deducoes" dedStr
    return some s!"{finalAnual2026Completa rend ded} {finalAnual2026Simplificada rend} {finalAnual2026Escolhido rend ded}"
  | ["rra", baseStr, nmStr] =>
    let base ← parseNat "base" baseStr
    let nm ← parseNat "meses" nmStr
    return some s!"{impostoRRA2025MaiDez base nm}"
  | ["ajuste2025", rendStr, prevStr, pgblStr, nDepStr, instrStr, medStr, pjStr, peStr, lcStr, pagoStr] =>
    let d : DeclaracaoAnual2025 := {
      rendimentosTributaveis := ← parseNat "rend" rendStr
      previdenciaOficial := ← parseNat "prev_of" prevStr
      pgblContribuicao := ← parseNat "pgbl" pgblStr
      numDependentes := ← parseNat "n_dep" nDepStr
      gastosInstrucaoPorPessoa := ← parseNatLista instrStr
      despesasMedicasLiquidas := ← parseNat "med" medStr
      pensaoJudicial := ← parseNat "pensao_jud" pjStr
      pensaoEscritura := ← parseNat "pensao_esc" peStr
      livroCaixa := ← parseNat "livro_caixa" lcStr
      impostoPago := ← parseNat "pago" pagoStr
    }
    let r := calcularAjuste2025 d
    let saldo : Int := (r.impostoDevido : Int) - (r.impostoPago : Int)
    return some (
      s!"\{\"total_rendimentos_tributaveis\": {r.rendimentosTributaveis}, " ++
      s!"\"previdencia_oficial\": {r.previdenciaOficial}, " ++
      s!"\"previdencia_complementar\": {r.previdenciaComplementar}, " ++
      s!"\"deducao_dependentes\": {r.deducaoDependentes}, " ++
      s!"\"despesas_instrucao\": {r.despesasInstrucao}, " ++
      s!"\"despesas_medicas\": {r.despesasMedicas}, " ++
      s!"\"pensao_alimenticia\": {r.pensaoJudicial}, " ++
      s!"\"pensao_escritura\": {r.pensaoEscritura}, " ++
      s!"\"livro_caixa\": {r.livroCaixa}, " ++
      s!"\"total_deducoes\": {r.totalDeducoes}, " ++
      s!"\"base_completa\": {r.baseCompleta}, " ++
      s!"\"imposto_completa\": {r.impostoCompleta}, " ++
      s!"\"desconto_simplificado\": {r.descontoSimplificado}, " ++
      s!"\"base_simplificada\": {r.baseSimplificada}, " ++
      s!"\"imposto_simplificada\": {r.impostoSimplificada}, " ++
      s!"\"imposto_devido\": {r.impostoDevido}, " ++
      s!"\"imposto_pago\": {r.impostoPago}, " ++
      s!"\"melhor_opcao\": \"{opcaoStr r.melhorOpcao}\", " ++
      s!"\"saldo_pagar\": {r.saldoPagar}, " ++
      s!"\"saldo_restituir\": {r.saldoRestituir}, " ++
      s!"\"saldo\": {saldo}}")
  | _ => return ← .error s!"comando inválido em irpf_vetores: {linha}"

private partial def loopStdin (stdin : IO.FS.Stream) : IO Unit := do
  let linha ← stdin.getLine
  if linha.isEmpty then
    pure ()
  else
    match processarLinha linha with
    | .ok (some out) =>
      IO.println out
      loopStdin stdin
    | .ok none =>
      loopStdin stdin
    | .error msg =>
      IO.eprintln s!"erro em irpf_vetores: {msg}"
      IO.Process.exit 1

def main : IO Unit := do
  let stdin ← IO.getStdin
  loopStdin stdin
