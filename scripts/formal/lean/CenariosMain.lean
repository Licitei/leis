import Formal.CenariosReforma

open Formal.Nucleo
open Formal.CenariosReforma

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

private def jsonResumoAnual (indent : String) (r : ResumoAnual) : String :=
  jObj indent [
    ("ano", toString r.ano),
    ("aliquota_ibs_estadual_bps", toString r.aliquotaIbsEstadualBps),
    ("aliquota_ibs_municipal_bps", toString r.aliquotaIbsMunicipalBps),
    ("aliquota_cbs_bps", toString r.aliquotaCbsBps),
    ("aliquota_ibs_cbs_nominal_bps", toString r.aliquotaIbsCbsNominalBps),
    ("aliquota_ibs_cbs_recolhida_bps", toString r.aliquotaIbsCbsRecolhidaBps),
    ("aliquota_compensada_pis_cofins_bps", toString r.aliquotaCompensadaPisCofinsBps),
    ("aliquota_excedente_art348_ii_bps", toString r.aliquotaExcedenteArt348IncIIBps),
    ("aliquota_pis_cofins_bruta_bps", toString r.aliquotaPisCofinsBrutaBps),
    ("aliquota_pis_cofins_liquida_bps", toString r.aliquotaPisCofinsLiquidaBps),
    ("aliquota_ipi_bps", toString r.aliquotaIpiBps),
    ("aliquota_total_efetiva_bps", toString r.aliquotaTotalEfetivaBps),
    ("valor_ibs_cbs_nominal_centavos", toString r.valorIbsCbsNominalCentavos),
    ("valor_ibs_cbs_recolhido_centavos", toString r.valorIbsCbsRecolhidoCentavos),
    ("valor_compensado_pis_cofins_centavos", toString r.valorCompensadoPisCofinsCentavos),
    ("valor_excedente_art348_ii_centavos", toString r.valorExcedenteArt348IncIICentavos),
    ("valor_pis_cofins_liquido_centavos", toString r.valorPisCofinsLiquidoCentavos),
    ("valor_ipi_centavos", toString r.valorIpiCentavos),
    ("valor_total_efetivo_centavos", toString r.valorTotalEfetivoCentavos),
    ("dispensado_ibs_cbs", jBool r.dispensadoIbsCbs),
    ("fontes", jList (indent ++ "  ") (r.fontes.map (jsonFonte (indent ++ "    "))))
  ]

private def jsonResultado (indent : String) (res : ResultadoCenario) : String :=
  let c := res.cenario
  let dadosEmpresa := jObj (indent ++ "  ") [
    ("exemplo", jBool true),
    ("setor", jStr c.setorExemplo),
    ("receita_anual_centavos", toString c.receitaAnualCentavosExemplo),
    ("optante_simples", jBool c.optanteSimples),
    ("cumpre_obrigacoes_acessorias_2026", jBool c.cumpreObrigacoesAcessorias2026),
    ("combustivel_regime_especifico", jBool c.combustivelRegimeEspecifico),
    ("produto_com_industrializacao_incentivada_zfm", jBool c.produtoComIndustrializacaoIncentivadaZFM)
  ]
  let parametros := jObj (indent ++ "  ") [
    ("origem", jStr "parametro_exemplo_nao_fixado_na_ec132_lc214"),
    ("aliquota_referencia_cbs_bps", toString c.aliquotaReferenciaCBS),
    ("aliquota_pis_cofins_2026_bps", toString c.aliquotaPisCofins2026),
    ("aliquota_ipi_2026_bps", toString c.aliquotaIpi2026)
  ]
  jObj indent [
    ("id", jStr c.id),
    ("descricao", jStr c.descricao),
    ("dados_empresa", dadosEmpresa),
    ("parametros_exemplo", parametros),
    ("ano_2026", jsonResumoAnual (indent ++ "  ") res.ano2026),
    ("ano_2027", jsonResumoAnual (indent ++ "  ") res.ano2027),
    ("diferenca_ibs_cbs_nominal_centavos", toString res.diferencaIbsCbsNominalCentavos),
    ("direcao_ibs_cbs_nominal", jStr res.direcaoIbsCbsNominal),
    ("diferenca_total_efetivo_centavos", toString res.diferencaTotalEfetivoCentavos),
    ("direcao_total_efetivo", jStr res.direcaoTotalEfetivo),
    ("fontes", jList (indent ++ "  ") (res.fontes.map (jsonFonte (indent ++ "    "))))
  ]

private def jsonMarcoVigencia (indent : String) (m : MarcoVigenciaEfeitos) : String :=
  jObj indent [
    ("data", jStr m.data),
    ("ato", jStr m.ato),
    ("resumo", jStr m.resumo),
    ("lc214_regra_geral_produz_efeitos", jBool m.lc214RegraGeralProduzEfeitos),
    ("lc214_art444_pos_lc227_produz_efeitos", jBool m.lc214Art444PosLc227ProduzEfeitos),
    ("lc214_art542_produz_efeitos", jBool m.lc214Art542ProduzEfeitos),
    ("lc214_art446_produz_efeitos", jBool m.lc214Art446ProduzEfeitos),
    ("lc214_art543_produz_efeitos", jBool m.lc214Art543ProduzEfeitos),
    ("lc227_regra_geral_produz_efeitos", jBool m.lc227RegraGeralProduzEfeitos),
    ("lc227_art169_produz_efeitos", jBool m.lc227Art169ProduzEfeitos),
    ("fontes", jList (indent ++ "  ") (m.fontes.map (jsonFonte (indent ++ "    "))))
  ]

private def jsonPontoTrajetoria (indent : String) (p : PontoTrajetoriaIcmsIss) : String :=
  jObj indent [
    ("ano", toString p.ano),
    ("fator_remanescente_pct", toString p.fatorRemanescentePct),
    ("reducao_acumulada_pct", toString p.reducaoAcumuladaPct),
    ("extinto", jBool p.extinto)
  ]

def renderizarCenariosJson (resultados : List ResultadoCenario) : String :=
  jObj "" [
    ("gerador", jStr "lake exe cenarios (Formal.CenariosReforma)"),
    ("unidade_aliquota", jStr "bps (centesimos de ponto percentual; 100 = 1,00%)"),
    ("unidade_valor", jStr "centavos"),
    ("escopo", jStr "Modelo experimental em Lean sobre EC 132/2023, LC 214/2025 e LC 227/2026 para empresa no regime regular, acompanhado dos marcos de vigência vs. produção de efeitos (2023–2033) e da trajetória legal de redução e extinção de ICMS/ISS (2026–2033, ADCT arts. 128–129). Os cenários 2026 vs. 2027 excluem ICMS/ISS, produtos com industrialização incentivada na ZFM (ADCT art. 126, III, a; LC 214, art. 454), combustíveis em regime específico e o regime próprio do Simples Nacional em 2027. Dados da empresa e parâmetros não fixados em lei são exemplos ilustrativos."),
    ("cenarios", jList "  " (resultados.map (jsonResultado "    "))),
    ("marcos_vigencia_efeitos", jList "  " (marcosVigenciaEfeitos.map (jsonMarcoVigencia "    "))),
    ("trajetoria_icms_iss_2026_2033", jList "  " (trajetoriaIcmsIss2026a2033.map (jsonPontoTrajetoria "    ")))
  ]

def main : IO Unit :=
  match resultadosCenariosExemplo with
  | .ok resultados => IO.println (renderizarCenariosJson resultados)
  | .error msg => do
    IO.eprintln s!"erro ao avaliar cenarios: {msg}"
    IO.Process.exit 1
