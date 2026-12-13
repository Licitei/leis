import Formal.Prazos

open Formal.Prazos

private def tokensLinha (s : String) : List String :=
  let (acc, cur) := s.foldl (init := ([], "")) fun (acc, cur) c =>
    if c == ' ' || c == '\t' || c == '\r' || c == '\n' then
      if cur.isEmpty then (acc, "") else (cur :: acc, "")
    else
      (acc, cur.push c)
  let acc' := if cur.isEmpty then acc else cur :: acc
  acc'.reverse

private def splitVirgulas (s : String) : List String :=
  if s.isEmpty then []
  else
    let (acc, cur) := s.foldl (init := ([], "")) fun (acc, cur) c =>
      if c == ',' then (cur :: acc, "") else (acc, cur.push c)
    (cur :: acc).reverse

private def parseNaoUteis (s : String) : Except String (Array Int) :=
  (splitVirgulas s).foldlM (init := #[]) fun acc tok =>
    if tok.isEmpty then
      .ok acc
    else
      match tok.toInt? with
      | some z => .ok (acc.push z)
      | none => .error s!"inteiro inválido em nao_util: {tok}"

private def processarLinha (linha : String) : Except String (Option String) := do
  let toks := tokensLinha linha
  if toks.isEmpty then
    return none
  let (comecoStr, nStr, regimeStr, janelaStr, naoUteisStr) ← match toks with
    | [c, n, r, j] => .ok (c, n, r, j, "")
    | [c, n, r, j, nu] => .ok (c, n, r, j, nu)
    | _ => .error s!"esperados 4 ou 5 campos, obtidos {toks.length}"
  let comeco ← match comecoStr.toInt? with
    | some z => .ok z
    | none => .error s!"comeco_z inválido: {comecoStr}"
  let n ← match nStr.toNat? with
    | some v => .ok v
    | none => .error s!"n inválido: {nStr}"
  let janela ← match janelaStr.toNat? with
    | some v => .ok v
    | none => .error s!"janela inválida: {janelaStr}"
  let naoUteis ← parseNaoUteis naoUteisStr
  let util : Int → Bool := diaUtilCalendario (fun z => naoUteis.contains z)
  let comecoEfetivo := diaComecoEfetivo util janela comeco
  let inicioContagem := inicioContagemCpc util janela comecoEfetivo
  let vencimento ← match regimeStr with
    | "uteis" => .ok (vencimentoUteisCpc util janela comeco n)
    | "corridos" => .ok (vencimentoCorridosProrrogado util janela comeco n)
    | _ => .error s!"regime inválido (esperado 'uteis' ou 'corridos'): {regimeStr}"
  return some
    s!"\{\"comeco_efetivo\": {comecoEfetivo}, \"inicio_contagem\": {inicioContagem}, \"vencimento\": {vencimento}}"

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
      IO.eprintln s!"erro em prazos_vetores: {msg}"
      IO.Process.exit 1

def main : IO Unit := do
  let stdin ← IO.getStdin
  loopStdin stdin
