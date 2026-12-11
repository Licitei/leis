import Formal.Contradicoes

open Formal.Nucleo
open Formal.Contradicoes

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

private def jsonDisparo (indent : String) (d : RegraDisparada) : String :=
  jObj indent [
    ("id", jStr d.id),
    ("conclusao", jStr d.conclusao),
    ("fonte", jsonFonte (indent ++ "  ") d.fonte)
  ]

private def jsonConflito (indent : String) (pc : PontoConflito) : String :=
  jObj indent [
    ("entrada", jStr pc.entrada),
    ("regra_ids", jList (indent ++ "  ") (pc.disparos.map (fun d => jStr d.id))),
    ("regras", jList (indent ++ "  ") (pc.disparos.map (jsonDisparo (indent ++ "    "))))
  ]

private def jsonSubverificacao (indent : String)
    (nome dom : String) (pontos : Nat) (conflitos : List PontoConflito) : String :=
  jObj indent [
    ("nome", jStr nome),
    ("dominio_verificado", jStr dom),
    ("pontos_testados", toString pontos),
    ("sem_conflito", jBool conflitos.isEmpty),
    ("conflitos_encontrados", toString conflitos.length)
  ]

private def jsonModulo (indent : String)
    (nome dom : String) (pontos : Nat)
    (subvs : List String) (conflitos : List PontoConflito) : String :=
  jObj indent [
    ("modulo", jStr nome),
    ("dominio_verificado", jStr dom),
    ("pontos_testados", toString pontos),
    ("sem_conflito", jBool conflitos.isEmpty),
    ("conflitos_encontrados", toString conflitos.length),
    ("subverificacoes", jList (indent ++ "  ") subvs),
    ("conflitos", jList (indent ++ "  ") (conflitos.map (jsonConflito (indent ++ "    "))))
  ]

def renderizarContradicoesJson : String :=
  let modReforma :=
    let conflitos := conflitosReformaTransicao ++ conflitosReformaReducao
    let pontos := dominioReformaTransicao.length + dominioReformaReducao.length
    jsonModulo "    "
      "Formal.ReformaTributaria"
      "3 tributos x 11 anos (2023..2033) x 2 combustivel + 2 impostos substituidos x 9 anos (2026..2034)"
      pontos
      [
        jsonSubverificacao "      " "regrasTransicao"
          "TributoTransicao (3) x anos 2023..2033 (11) x combustivelRegimeEspecifico (2)"
          dominioReformaTransicao.length conflitosReformaTransicao,
        jsonSubverificacao "      " "regrasReducao"
          "ImpostoSubstituido (2) x anos 2026..2034 (9)"
          dominioReformaReducao.length conflitosReformaReducao
      ]
      conflitos

  let modLicitacoes :=
    let conflitos := conflitosLicitacoesArt55 ++ conflitosLicitacoesSancoes
    let pontos := dominioLicitacoesAdmissiveis.length + dominioSancoesArt156.length
    jsonModulo "    "
      "Formal.Licitacoes"
      "Todas as 41 licitações admissíveis (filtradas de 960 combinações modalidade x objeto x critério x regime) + 24 combinações infração x justificaMaisGrave (arts. 55 e 155/156)"
      pontos
      [
        jsonSubverificacao "      " "regrasArt55"
          "todasLicitacoes (960) filtradas por licitacaoAdmissivelBool (41)"
          dominioLicitacoesAdmissiveis.length conflitosLicitacoesArt55,
        jsonSubverificacao "      " "regrasSancaoRestritivaArt156"
          "InfracaoArt155 (12) x justificaMaisGrave (2)"
          dominioSancoesArt156.length conflitosLicitacoesSancoes
      ]
      conflitos

  let modDispensa :=
    let conflitos := conflitosDispensaArt48 ++ conflitosDispensaArt49IV
    let pontos := dominioDispensaArt48.length + dominioDispensaArt49IV.length
    jsonModulo "    "
      "Formal.DispensaMEEPP"
      "6 tabelas art. 182 (Lei 14.133 e Decretos 10.922 a 12.807) x 2 modos de arredondamento x valores de fronteira (art. 48 I/IV) + 3 origens x 3 datas de corte (art. 49 IV)"
      pontos
      [
        jsonSubverificacao "      " "regrasArt48PosLC238"
          "6 tabelas art. 182 x 2 modos de arredondamento x fronteiras de centavos"
          dominioDispensaArt48.length conflitosDispensaArt48,
        jsonSubverificacao "      " "regraArt49IVLiteral"
          "OrigemDispensaArt49IV (3) x datas fronteira revogação Lei 8.666 (3)"
          dominioDispensaArt49IV.length conflitosDispensaArt49IV
      ]
      conflitos

  let modEsferas :=
    let conflitos := conflitosEsferasIndividual ++ conflitosEsferasCoexistencia
    let pontos := dominioEsferasIndividual.length + dominioEsferasPares.length
    jsonModulo "    "
      "Formal.Esferas"
      "1536 combinações individuais e de coexistência entre entes federativos distintos x 6 competências x 4x4 tipos de lei x 2 ordens temporais x 2 delegação LC"
      pontos
      [
        jsonSubverificacao "      " "regrasCompetenciaEsferas"
          "classificação individual de eficácia por dispositivo da CF/88 (1536 entradas)"
          dominioEsferasIndividual.length conflitosEsferasIndividual,
        jsonSubverificacao "      " "coexistenciaEficaciaEsferas"
          "pares (uniao,estado), (uniao,municipio), (estado,municipio), (uniao,df) x 6 competências x 16 tipos x 2 ordens x 2 delegação (1536 pares)"
          dominioEsferasPares.length conflitosEsferasCoexistencia
      ]
      conflitos

  let modLindb :=
    let conflitos := conflitosLindbVigencia ++ conflitosLindbRepublicacao
    let pontos := dominioLindbVigencia.length + dominioLindbRepublicacao.length
    jsonModulo "    "
      "Formal.Lindb"
      "8 cadeias normativas x 6 datas fronteira (vigência/revogação/restauração) + 3 prazos x 6 datas de republicação (LINDB arts. 1º e 2º)"
      pontos
      [
        jsonSubverificacao "      " "regrasLindbVigencia"
          "8 cadeias de eventos x 6 datas fronteira (9, 10, 15, 20, 25, 30)"
          dominioLindbVigencia.length conflitosLindbVigencia,
        jsonSubverificacao "      " "regrasLindbRepublicacao"
          "3 prazos (1, 30, 45) x 6 datas fronteira de republicação"
          dominioLindbRepublicacao.length conflitosLindbRepublicacao
      ]
      conflitos

  jObj "" [
    ("gerador", jStr "lake exe contradicoes (Formal.Contradicoes)"),
    ("modulos", jList "  " [modReforma, modLicitacoes, modDispensa, modEsferas, modLindb])
  ]

def main : IO Unit :=
  IO.println renderizarContradicoesJson
