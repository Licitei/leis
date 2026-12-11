import Formal.ReformaTributaria

open Formal.Cond
open Formal.Nucleo
open Formal.ReformaTributaria

private def escaparJson (s : String) : String :=
  s.foldl (init := "") fun acc c =>
    match c with
    | '"' => acc ++ "\\\""
    | '\\' => acc ++ "\\\\"
    | '\n' => acc ++ "\\n"
    | '\r' => acc ++ "\\r"
    | '\t' => acc ++ "\\t"
    | _ => acc.push c

private def jStr (s : String) : String :=
  "\"" ++ escaparJson s ++ "\""

private def jBool (b : Bool) : String :=
  if b then "true" else "false"

private def jList (indent : String) (items : List String) : String :=
  match items with
  | [] => "[]"
  | _ =>
    let corpo := String.intercalate (",\n" ++ indent ++ "  ") items
    "[\n" ++ indent ++ "  " ++ corpo ++ "\n" ++ indent ++ "]"

private def jObj (indent : String) (campos : List (String × String)) : String :=
  match campos with
  | [] => "{}"
  | _ =>
    let linhas := campos.map fun (k, v) => jStr k ++ ": " ++ v
    let corpo := String.intercalate (",\n" ++ indent ++ "  ") linhas
    "{\n" ++ indent ++ "  " ++ corpo ++ "\n" ++ indent ++ "}"

private def jsonFonte (indent : String) (f : Fonte) : String :=
  jObj indent [
    ("norma", jStr f.norma),
    ("dispositivo", jStr f.dispositivo),
    ("linha_inicio", toString f.linhaInicio),
    ("linha_fim", toString f.linhaFim)
  ]

private def jsonValor (indent : String) : Valor → String
  | .inteiro v => jObj indent [("tipo", jStr "inteiro"), ("valor", toString v)]
  | .booleano b => jObj indent [("tipo", jStr "booleano"), ("valor", jBool b)]
  | .simbolo codigo rotulo =>
    jObj indent [("tipo", jStr "simbolo"), ("codigo", jStr codigo), ("rotulo", jStr rotulo)]

private def jsonExpr {α : Type} (indent : String) : Expr α → String
  | .campo c => jObj indent [("no", jStr "campo"), ("id", jStr c.id), ("rotulo", jStr c.rotulo)]
  | .constante v => jObj indent [("no", jStr "constante"), ("valor", jsonValor (indent ++ "  ") v)]

private def jsonCond {α : Type} (indent : String) : Cond α → String
  | .verdadeiro => jObj indent [("no", jStr "verdadeiro")]
  | .falso => jObj indent [("no", jStr "falso")]
  | .cmp op esq dir =>
    jObj indent [
      ("no", jStr "cmp"),
      ("op", jStr (opSimbolo op)),
      ("esq", jsonExpr (indent ++ "  ") esq),
      ("dir", jsonExpr (indent ++ "  ") dir)
    ]
  | .e esq dir =>
    jObj indent [
      ("no", jStr "e"),
      ("esq", jsonCond (indent ++ "  ") esq),
      ("dir", jsonCond (indent ++ "  ") dir)
    ]
  | .ou esq dir =>
    jObj indent [
      ("no", jStr "ou"),
      ("esq", jsonCond (indent ++ "  ") esq),
      ("dir", jsonCond (indent ++ "  ") dir)
    ]
  | .nao sub =>
    jObj indent [
      ("no", jStr "nao"),
      ("sub", jsonCond (indent ++ "  ") sub)
    ]

private def jsonForaDoModelo (indent : String) (c : ClausulaForaDoModelo) : String :=
  jObj indent [
    ("trecho", jStr c.trecho),
    ("motivo", jStr c.motivo)
  ]

private def forcaStr : ForcaNormativa → String
  | .estrita => "estrita"
  | .derrotavel => "derrotavel"

private def jsonRegra (indent : String) (r : RegraCond FatoTransicao Aliquota) : String :=
  jObj indent [
    ("id", jStr r.id),
    ("forca", jStr (forcaStr r.forca)),
    ("fonte", jsonFonte (indent ++ "  ") r.fonte),
    ("cond_ast", jsonCond (indent ++ "  ") r.cond),
    ("cond_pt", jStr (condParaPt r.cond)),
    ("conclusao_pt", jStr (aliquotaParaPt r.conclusao)),
    ("regra_pt", jStr (regraTransicaoParaPt r)),
    ("fora_do_modelo", jList (indent ++ "  ") (r.foraDoModelo.map (jsonForaDoModelo (indent ++ "    "))))
  ]

def renderizarRegrasPtJson : String :=
  jObj "" [
    ("gerador", jStr "lake exe regras_pt (Formal.Cond + Formal.ReformaTributaria)"),
    ("modulo", jStr "Formal.ReformaTributaria.regrasTransicaoCond"),
    ("regras", jList "  " (regrasTransicaoCond.map (jsonRegra "    ")))
  ]

def main : IO Unit :=
  IO.println renderizarRegrasPtJson
