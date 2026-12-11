import Init.Omega
import Lean.Elab.Tactic.Decide
import Formal.Auditoria
import Formal.Cond
import Formal.Nucleo

namespace Formal.ReformaTributaria

open Formal.Cond
open Formal.Nucleo

inductive TributoTransicao where
  | ibsEstadual
  | ibsMunicipal
  | cbs
  deriving DecidableEq

inductive Aliquota where
  | fixa (centesimos : Nat)
  | referenciaMenos (centesimos : Nat)
  deriving DecidableEq

structure FatoTransicao where
  tributo : TributoTransicao
  ano : Int
  combustivelRegimeEspecifico : Bool

def tributoValor : TributoTransicao → Valor
  | .ibsEstadual => .simbolo "ibs_estadual" "IBS estadual"
  | .ibsMunicipal => .simbolo "ibs_municipal" "IBS municipal"
  | .cbs => .simbolo "cbs" "CBS"

def campoTributo : Campo FatoTransicao := {
  id := "tributo"
  rotulo := "o tributo"
  ler := fun x => tributoValor x.tributo
}

def campoAno : Campo FatoTransicao := {
  id := "ano"
  rotulo := "o ano do fato gerador"
  ler := fun x => .inteiro x.ano
}

def campoCombustivel : Campo FatoTransicao := {
  id := "combustivel_regime_especifico"
  rotulo := "a operação envolve combustível sujeito ao regime específico (LC 214, arts. 172 a 180)"
  ler := fun x => .booleano x.combustivelRegimeEspecifico
}

def condTransicao (t : TributoTransicao) (anoIni anoFim : Int)
    (excetoCombustivel : Bool := false) : Cond FatoTransicao :=
  let cTributo := Cond.cmp .eq (.campo campoTributo) (.constante (tributoValor t))
  let cAno :=
    if anoIni == anoFim then
      Cond.cmp .eq (.campo campoAno) (.constante (.inteiro anoIni))
    else
      Cond.e
        (.cmp .ge (.campo campoAno) (.constante (.inteiro anoIni)))
        (.cmp .le (.campo campoAno) (.constante (.inteiro anoFim)))
  let base := Cond.e cTributo cAno
  if excetoCombustivel then
    Cond.e base (.nao (.cmp .eq (.campo campoCombustivel) (.constante (.booleano true))))
  else
    base

def aplicaTransicaoLegado (t : TributoTransicao) (anoIni anoFim : Int)
    (excetoCombustivel : Bool) (x : FatoTransicao) : Bool :=
  decide (x.tributo = t) && decide (anoIni ≤ x.ano) && decide (x.ano ≤ anoFim) &&
    !(excetoCombustivel && x.combustivelRegimeEspecifico)

def regraTransicaoLegado (id : String) (fonte : Fonte) (t : TributoTransicao)
    (anoIni anoFim : Int) (v : Aliquota) (excetoCombustivel : Bool := false) :
    Regra FatoTransicao Aliquota := {
  id := id
  fonte := fonte
  forca := .estrita
  aplica := aplicaTransicaoLegado t anoIni anoFim excetoCombustivel
  conclusao := fun _ => v
}

def regraTransicao (id : String) (fonte : Fonte) (t : TributoTransicao)
    (anoIni anoFim : Int) (v : Aliquota) (excetoCombustivel : Bool := false)
    (foraDoModelo : List ClausulaForaDoModelo := []) :
    RegraCond FatoTransicao Aliquota := {
  id := id
  fonte := fonte
  forca := .estrita
  cond := condTransicao t anoIni anoFim excetoCombustivel
  conclusao := v
  foraDoModelo := foraDoModelo
}

def regrasTransicaoCond : List (RegraCond FatoTransicao Aliquota) := [
  regraTransicao "ec132-adct125-ibs"
    ⟨"federal/br-federal-emenda-constitucional-2023-12-20-132.md", "art. 2º (ADCT, art. 125, caput)", 599, 599⟩
    .ibsEstadual 2026 2026 (.fixa 10)
    (foraDoModelo := [
      ⟨"e a contribuição prevista no art. 195, V, ambos da Constituição Federal, será cobrada à alíquota de 0,9% (nove décimos por cento)",
       "Modelada separadamente na regra ec132-adct125-cbs, porque cada regra em regrasTransicao decide um tributo por vez."⟩,
      ⟨"ADCT, art. 125, §§ 1º e 2º (compensação do montante recolhido com PIS/Cofins ou outro tributo federal e ressarcimento em até 60 dias)",
       "Fora do escopo de regrasTransicao, que modela apenas a alíquota nominal por tributo e ano; compensação com PIS/Cofins aparece parcialmente em Formal.CenariosReforma."⟩,
      ⟨"ADCT, art. 125, § 3º, I e II (destinação da arrecadação ao Comitê Gestor do IBS e ao Fundo de Compensação de Benefícios Fiscais do ICMS)",
       "Regra orçamentária de destinação de receita, não representada em FatoTransicao nem em Aliquota."⟩,
      ⟨"ADCT, art. 125, § 4º (dispensa de recolhimento para sujeitos passivos que cumprirem obrigações acessórias, nos termos de lei complementar)",
       "Condição operacional de dispensa de recolhimento fora do modelo de alíquota nominal em regrasTransicao (tratada em Formal.CenariosReforma)."⟩
    ]),
  regraTransicao "ec132-adct125-cbs"
    ⟨"federal/br-federal-emenda-constitucional-2023-12-20-132.md", "art. 2º (ADCT, art. 125, caput)", 599, 599⟩
    .cbs 2026 2026 (.fixa 90)
    (foraDoModelo := [
      ⟨"o imposto previsto no art. 156-A será cobrado à alíquota estadual de 0,1% (um décimo por cento)",
       "Modelado separadamente na regra ec132-adct125-ibs, porque cada regra em regrasTransicao decide um tributo por vez."⟩,
      ⟨"ADCT, art. 125, §§ 1º e 2º (compensação do montante recolhido com PIS/Cofins ou outro tributo federal e ressarcimento em até 60 dias)",
       "Fora do escopo de regrasTransicao, que modela apenas a alíquota nominal por tributo e ano; compensação com PIS/Cofins aparece parcialmente em Formal.CenariosReforma."⟩,
      ⟨"ADCT, art. 125, § 4º (dispensa de recolhimento para sujeitos passivos que cumprirem obrigações acessórias, nos termos de lei complementar)",
       "Condição operacional de dispensa de recolhimento fora do modelo de alíquota nominal em regrasTransicao (tratada em Formal.CenariosReforma)."⟩
    ]),
  regraTransicao "ec132-adct127-ibs-est"
    ⟨"federal/br-federal-emenda-constitucional-2023-12-20-132.md", "art. 2º (ADCT, art. 127, caput)", 629, 629⟩
    .ibsEstadual 2027 2028 (.fixa 5)
    (foraDoModelo := [
      ⟨"e à alíquota municipal de 0,05% (cinco centésimos por cento)",
       "Modelada separadamente na regra ec132-adct127-ibs-mun, porque cada regra em regrasTransicao decide um tributo por vez."⟩,
      ⟨"ADCT, art. 127, parágrafo único (redução em 0,1 ponto percentual na alíquota da contribuição prevista no art. 195, V)",
       "Modelado separadamente na regra ec132-adct127-pu-cbs."⟩,
      ⟨"Remissões materiais ao art. 156-A da Constituição Federal (base de cálculo, não cumulatividade, regimes diferenciados e específicos)",
       "FatoTransicao não modela base de cálculo, créditos nem regimes diferenciados; fixa apenas a alíquota nominal de transição."⟩
    ]),
  regraTransicao "ec132-adct127-ibs-mun"
    ⟨"federal/br-federal-emenda-constitucional-2023-12-20-132.md", "art. 2º (ADCT, art. 127, caput)", 629, 629⟩
    .ibsMunicipal 2027 2028 (.fixa 5)
    (foraDoModelo := [
      ⟨"à alíquota estadual de 0,05% (cinco centésimos por cento)",
       "Modelada separadamente na regra ec132-adct127-ibs-est, porque cada regra em regrasTransicao decide um tributo por vez."⟩,
      ⟨"ADCT, art. 127, parágrafo único (redução em 0,1 ponto percentual na alíquota da contribuição prevista no art. 195, V)",
       "Modelado separadamente na regra ec132-adct127-pu-cbs."⟩,
      ⟨"Remissões materiais ao art. 156-A da Constituição Federal (base de cálculo, não cumulatividade, regimes diferenciados e específicos)",
       "FatoTransicao não modela base de cálculo, créditos nem regimes diferenciados; fixa apenas a alíquota nominal de transição."⟩
    ]),
  regraTransicao "ec132-adct127-pu-cbs"
    ⟨"federal/br-federal-emenda-constitucional-2023-12-20-132.md", "art. 2º (ADCT, art. 127, caput e parágrafo único)", 629, 631⟩
    .cbs 2027 2028 (.referenciaMenos 10)
    (foraDoModelo := [
      ⟨"o imposto previsto no art. 156-A da Constituição Federal será cobrado à alíquota estadual de 0,05% (cinco centésimos por cento) e à alíquota municipal de 0,05% (cinco centésimos por cento)",
       "Modelado separadamente nas regras ec132-adct127-ibs-est e ec132-adct127-ibs-mun; o caput integra a fonte apenas para ancorar o período (2027 e 2028)."⟩,
      ⟨"Fixação numérica da alíquota de referência da CBS (ADCT, art. 130, I — resolução do Senado Federal)",
       "A conclusão usa o termo simbólico Aliquota.referenciaMenos 10 sem fixar o valor numérico da alíquota de referência, que depende de ato futuro do Senado."⟩,
      ⟨"Ausência de exceção expressa para combustíveis em regime específico no ADCT, art. 127, parágrafo único",
       "O modelo reproduz a literalidade do ADCT sem exceção de combustíveis (diferente da LC 214, art. 347) e não julga constitucionalidade."⟩
    ]),
  regraTransicao "lc214-art343"
    ⟨"federal/br-federal-lei-complementar-2025-01-16-214.md", "art. 343, caput", 5409, 5409⟩
    .ibsEstadual 2026 2026 (.fixa 10)
    (foraDoModelo := [
      ⟨"Em relação aos fatos geradores ocorridos de 1º de janeiro a 31 de dezembro de 2026 (granularidade por data do fato gerador)",
       "FatoTransicao representa apenas o ano civil inteiro (ano = 2026), sem modelar data exata nem critérios de ocorrência do fato gerador."⟩,
      ⟨"LC 214, art. 343, parágrafo único, I e II (destinação da arrecadação ao Comitê Gestor do IBS e ao Fundo de Compensação de Benefícios Fiscais do ICMS)",
       "Regra orçamentária de destinação da receita, fora do escopo do modelo de alíquotas."⟩,
      ⟨"LC 214, art. 348 (compensação com PIS/Cofins, ressarcimento, dispensa de recolhimento e exclusão do Simples Nacional e de combustíveis em 2026)",
       "Disposições comuns de 2026 ficam fora das condições de regrasTransicao (tratadas parcialmente em Formal.CenariosReforma)."⟩
    ]),
  regraTransicao "lc214-art344-est"
    ⟨"federal/br-federal-lei-complementar-2025-01-16-214.md", "art. 344, caput", 5417, 5417⟩
    .ibsEstadual 2027 2028 (.fixa 5)
    (foraDoModelo := [
      ⟨"e à alíquota municipal de 0,05% (cinco centésimos por cento)",
       "Modelada separadamente na regra lc214-art344-mun, porque cada regra em regrasTransicao decide um tributo por vez."⟩,
      ⟨"Em relação aos fatos geradores ocorridos de 1º de janeiro de 2027 a 31 de dezembro de 2028 (granularidade por data do fato gerador)",
       "FatoTransicao representa apenas o ano civil inteiro (2027 <= ano <= 2028), sem modelar data exata nem critérios de ocorrência do fato gerador."⟩,
      ⟨"LC 214, art. 344, parágrafo único, I (aplicação com a respectiva redução nas operações sujeitas a alíquota reduzida em regimes diferenciados)",
       "Regimes diferenciados e percentuais de redução não existem em FatoTransicao."⟩,
      ⟨"LC 214, art. 344, parágrafo único, II e III (bases de cálculo dos regimes específicos e incidência sobre o valor da operação para combustíveis dos arts. 172 a 180)",
       "Base de cálculo e momento de incidência estão fora do modelo de alíquota nominal em regrasTransicao."⟩
    ]),
  regraTransicao "lc214-art344-mun"
    ⟨"federal/br-federal-lei-complementar-2025-01-16-214.md", "art. 344, caput", 5417, 5417⟩
    .ibsMunicipal 2027 2028 (.fixa 5)
    (foraDoModelo := [
      ⟨"à alíquota estadual de 0,05% (cinco centésimos por cento)",
       "Modelada separadamente na regra lc214-art344-est, porque cada regra em regrasTransicao decide um tributo por vez."⟩,
      ⟨"Em relação aos fatos geradores ocorridos de 1º de janeiro de 2027 a 31 de dezembro de 2028 (granularidade por data do fato gerador)",
       "FatoTransicao representa apenas o ano civil inteiro (2027 <= ano <= 2028), sem modelar data exata nem critérios de ocorrência do fato gerador."⟩,
      ⟨"LC 214, art. 344, parágrafo único, I (aplicação com a respectiva redução nas operações sujeitas a alíquota reduzida em regimes diferenciados)",
       "Regimes diferenciados e percentuais de redução não existem em FatoTransicao."⟩,
      ⟨"LC 214, art. 344, parágrafo único, II e III (bases de cálculo dos regimes específicos e incidência sobre o valor da operação para combustíveis dos arts. 172 a 180)",
       "Base de cálculo e momento de incidência estão fora do modelo de alíquota nominal em regrasTransicao."⟩
    ]),
  regraTransicao "lc214-art346"
    ⟨"federal/br-federal-lei-complementar-2025-01-16-214.md", "art. 346", 5437, 5437⟩
    .cbs 2026 2026 (.fixa 90)
    (foraDoModelo := [
      ⟨"Em relação aos fatos geradores ocorridos de 1º de janeiro a 31 de dezembro de 2026 (granularidade por data do fato gerador)",
       "FatoTransicao representa apenas o ano civil inteiro (ano = 2026), sem modelar data exata nem critérios de ocorrência do fato gerador."⟩,
      ⟨"LC 214, art. 348 (compensação com PIS/Cofins, ressarcimento, dispensa de recolhimento e exclusão do Simples Nacional e de combustíveis em 2026)",
       "Disposições comuns de 2026 ficam fora das condições de regrasTransicao (tratadas parcialmente em Formal.CenariosReforma)."⟩
    ]),
  regraTransicao "lc214-art347"
    ⟨"federal/br-federal-lei-complementar-2025-01-16-214.md", "art. 347, caput", 5439, 5439⟩
    .cbs 2027 2028 (.referenciaMenos 10) (excetoCombustivel := true)
    (foraDoModelo := [
      ⟨"Em relação aos fatos geradores ocorridos de 1º de janeiro de 2027 a 31 de dezembro de 2028 (granularidade por data do fato gerador)",
       "FatoTransicao representa apenas o ano civil inteiro (2027 <= ano <= 2028), sem modelar data exata nem critérios de ocorrência do fato gerador."⟩,
      ⟨"aquela fixada nos termos do inciso I do caput e dos §§ 2º e 3º, todos do art. 14",
       "O modelo representa a base por Aliquota.referenciaMenos 10 sem modelar o rito do art. 14 para fixação da alíquota padrão da União."⟩,
      ⟨"LC 214, art. 347, § 1º, I e II (redução proporcional em operações sujeitas a alíquota reduzida em regimes diferenciados e aplicação em regimes específicos observadas as bases de cálculo)",
       "Regimes diferenciados, redução proporcional e bases de cálculo específicas não existem em FatoTransicao."⟩,
      ⟨"LC 214, art. 347, § 2º (dedução do IBS recolhido nos termos do art. 344, parágrafo único, III, do montante da CBS a recolher nos combustíveis dos arts. 172 a 180)",
       "Regra de dedução do valor a recolher fora do modelo de alíquota nominal em regrasTransicao."⟩
    ])
]

def regrasTransicao : List (Regra FatoTransicao Aliquota) :=
  regrasTransicaoCond.map RegraCond.paraRegra

def regrasTransicaoLegado : List (Regra FatoTransicao Aliquota) := [
  regraTransicaoLegado "ec132-adct125-ibs"
    ⟨"federal/br-federal-emenda-constitucional-2023-12-20-132.md", "art. 2º (ADCT, art. 125, caput)", 599, 599⟩
    .ibsEstadual 2026 2026 (.fixa 10),
  regraTransicaoLegado "ec132-adct125-cbs"
    ⟨"federal/br-federal-emenda-constitucional-2023-12-20-132.md", "art. 2º (ADCT, art. 125, caput)", 599, 599⟩
    .cbs 2026 2026 (.fixa 90),
  regraTransicaoLegado "ec132-adct127-ibs-est"
    ⟨"federal/br-federal-emenda-constitucional-2023-12-20-132.md", "art. 2º (ADCT, art. 127, caput)", 629, 629⟩
    .ibsEstadual 2027 2028 (.fixa 5),
  regraTransicaoLegado "ec132-adct127-ibs-mun"
    ⟨"federal/br-federal-emenda-constitucional-2023-12-20-132.md", "art. 2º (ADCT, art. 127, caput)", 629, 629⟩
    .ibsMunicipal 2027 2028 (.fixa 5),
  regraTransicaoLegado "ec132-adct127-pu-cbs"
    ⟨"federal/br-federal-emenda-constitucional-2023-12-20-132.md", "art. 2º (ADCT, art. 127, caput e parágrafo único)", 629, 631⟩
    .cbs 2027 2028 (.referenciaMenos 10),
  regraTransicaoLegado "lc214-art343"
    ⟨"federal/br-federal-lei-complementar-2025-01-16-214.md", "art. 343, caput", 5409, 5409⟩
    .ibsEstadual 2026 2026 (.fixa 10),
  regraTransicaoLegado "lc214-art344-est"
    ⟨"federal/br-federal-lei-complementar-2025-01-16-214.md", "art. 344, caput", 5417, 5417⟩
    .ibsEstadual 2027 2028 (.fixa 5),
  regraTransicaoLegado "lc214-art344-mun"
    ⟨"federal/br-federal-lei-complementar-2025-01-16-214.md", "art. 344, caput", 5417, 5417⟩
    .ibsMunicipal 2027 2028 (.fixa 5),
  regraTransicaoLegado "lc214-art346"
    ⟨"federal/br-federal-lei-complementar-2025-01-16-214.md", "art. 346", 5437, 5437⟩
    .cbs 2026 2026 (.fixa 90),
  regraTransicaoLegado "lc214-art347"
    ⟨"federal/br-federal-lei-complementar-2025-01-16-214.md", "art. 347, caput", 5439, 5439⟩
    .cbs 2027 2028 (.referenciaMenos 10)
    (excetoCombustivel := true)
]

theorem tributoValor_eq_iff (a b : TributoTransicao) :
    decide (tributoValor a = tributoValor b) = decide (a = b) := by
  cases a <;> cases b <;> rfl

/-- Garante, para quaisquer parâmetros e qualquer `x : FatoTransicao`, que a semântica
executável `denota` do AST `condTransicao` coincide ponto a ponto com o predicado legado
`aplicaTransicaoLegado`. -/
theorem condTransicao_denota_eq_legado
    (t : TributoTransicao) (anoIni anoFim : Int) (excetoCombustivel : Bool)
    (x : FatoTransicao) :
    denota (condTransicao t anoIni anoFim excetoCombustivel) x =
      aplicaTransicaoLegado t anoIni anoFim excetoCombustivel x := by
  rcases x with ⟨xt, xa, xc⟩
  unfold condTransicao aplicaTransicaoLegado
  by_cases hano : anoIni = anoFim
  · subst hano
    cases excetoCombustivel <;>
      simp only [beq_self_eq_true, ↓reduceIte, Bool.false_eq_true, Bool.false_and, Bool.not_false,
        Bool.true_and, Bool.and_true, denota, denotaExpr, cmpValor, valorEq, campoTributo, campoAno,
        campoCombustivel] <;>
      (cases xt <;> cases t <;> cases xc <;>
        rw [Bool.eq_iff_iff] <;>
        simp only [tributoValor, valorEq, Bool.and_eq_true, Bool.not_eq_true', decide_eq_true_eq,
          decide_eq_false_iff_not, Valor.inteiro.injEq, Valor.booleano.injEq,
          Valor.simbolo.injEq] <;>
        (try simp) <;>
        omega)
  · have hbeq : (anoIni == anoFim) = false := beq_false_of_ne hano
    cases excetoCombustivel <;>
      simp only [hbeq, Bool.false_eq_true, ↓reduceIte, Bool.false_and, Bool.not_false,
        Bool.true_and, Bool.and_true, denota, denotaExpr, cmpValor, valorEq, campoTributo, campoAno,
        campoCombustivel] <;>
      (cases xt <;> cases t <;> cases xc <;>
        rw [Bool.eq_iff_iff] <;>
        simp only [tributoValor, valorEq, Bool.and_eq_true, Bool.not_eq_true', decide_eq_true_eq,
          decide_eq_false_iff_not, Valor.booleano.injEq, Valor.simbolo.injEq] <;>
        (try simp) <;>
        omega)

/-- Garante, regra a regra nas 10 regras de transição, equivalência extensional completa
(`id`, `fonte`, `forca`, `aplica` para todo `x`, `conclusao` para todo `x`) entre as regras expressas
com `Cond` e as regras legadas independentes. -/
theorem regrasTransicao_aplica_equiv_legado :
    RegrasEquiv regrasTransicao regrasTransicaoLegado := by
  refine RegrasEquiv.cons ?_ (RegrasEquiv.cons ?_ (RegrasEquiv.cons ?_
    (RegrasEquiv.cons ?_ (RegrasEquiv.cons ?_ (RegrasEquiv.cons ?_
    (RegrasEquiv.cons ?_ (RegrasEquiv.cons ?_ (RegrasEquiv.cons ?_
    (RegrasEquiv.cons ?_ RegrasEquiv.nil)))))))))
  all_goals
    refine ⟨rfl, rfl, rfl, ?_, fun _ => rfl⟩
    intro x
    simp only [regraTransicao, RegraCond.paraRegra, regraTransicaoLegado]
    exact condTransicao_denota_eq_legado _ _ _ _ x

/-- Garante equivalência extensional de `aplicar` entre `regrasTransicao` (AST `Cond`) e
`regrasTransicaoLegado` para toda entrada `x : FatoTransicao`. -/
theorem regrasTransicao_aplicar_eq_legado (x : FatoTransicao) :
    aplicar regrasTransicao x = aplicar regrasTransicaoLegado x :=
  aplicar_congr regrasTransicao regrasTransicaoLegado regrasTransicao_aplica_equiv_legado x

def formatarPercentualCentesimos (c : Nat) : String :=
  let inteiro := c / 100
  let resto := c % 100
  if resto == 0 then
    s!"{inteiro}"
  else if resto % 10 == 0 then
    s!"{inteiro},{resto / 10}"
  else if resto < 10 then
    s!"{inteiro},0{resto}"
  else
    s!"{inteiro},{resto}"

def aliquotaParaPt : Aliquota → String
  | .fixa c =>
    s!"alíquota fixa de {formatarPercentualCentesimos c}% ({c} centésimos de ponto percentual)"
  | .referenciaMenos c =>
    s!"alíquota de referência reduzida em {formatarPercentualCentesimos c} ponto percentual ({c} centésimos de ponto percentual)"

def regraTransicaoParaPt (r : RegraCond FatoTransicao Aliquota) : String :=
  s!"Se {condParaPt r.cond}, então aplica-se {aliquotaParaPt r.conclusao}."

def confluenciaDe : Juizo β → Option (β × List String)
  | .confluencia v rs => some (v, rs.map Prod.fst)
  | _ => none

def unicoDe : Juizo β → Option (β × String)
  | .unico v id _ => some (v, id)
  | _ => none

theorem transicao_2026_2028_ec132_e_lc214_confluem :
    let j := fun t a => aplicar regrasTransicao ⟨t, a, false⟩
    confluenciaDe (j .ibsEstadual 2026) = some (.fixa 10, ["ec132-adct125-ibs", "lc214-art343"]) ∧
    confluenciaDe (j .cbs 2026) = some (.fixa 90, ["ec132-adct125-cbs", "lc214-art346"]) ∧
    j .ibsMunicipal 2026 = .vazio ∧
    (∀ a ∈ [(2027 : Int), 2028],
      confluenciaDe (j .ibsEstadual a) = some (.fixa 5, ["ec132-adct127-ibs-est", "lc214-art344-est"]) ∧
      confluenciaDe (j .ibsMunicipal a) = some (.fixa 5, ["ec132-adct127-ibs-mun", "lc214-art344-mun"]) ∧
      confluenciaDe (j .cbs a) = some (.referenciaMenos 10, ["ec132-adct127-pu-cbs", "lc214-art347"])) := by
  decide +kernel

theorem transicao_cbs_combustivel_2027_2028_so_adct127 :
    ∀ a ∈ [(2027 : Int), 2028],
      unicoDe (aplicar regrasTransicao ⟨.cbs, a, true⟩) =
        some (.referenciaMenos 10, "ec132-adct127-pu-cbs") ∧
      confluenciaDe (aplicar regrasTransicao ⟨.ibsEstadual, a, true⟩) =
        some (.fixa 5, ["ec132-adct127-ibs-est", "lc214-art344-est"]) := by
  decide +kernel

theorem transicao_vazia_fora_2026_2028 (x : FatoTransicao) (h : x.ano < 2026 ∨ 2028 < x.ano) :
    aplicar regrasTransicao x = .vazio := by
  rw [regrasTransicao_aplicar_eq_legado, aplicar_vazio_iff]
  intro r hr
  simp only [regrasTransicaoLegado, List.mem_cons, List.mem_nil_iff, or_false] at hr
  rcases hr with rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl <;>
    simp only [regraTransicaoLegado, aplicaTransicaoLegado, Bool.and_eq_false_iff,
      decide_eq_false_iff_not] <;> omega

def avaliarAliquota (ref : Nat) : Aliquota → Nat
  | .fixa c => c
  | .referenciaMenos c => ref - c

def valorJuizo (ref : Nat) : Juizo Aliquota → Option Nat
  | .unico v _ _ => some (avaliarAliquota ref v)
  | .confluencia v _ => some (avaliarAliquota ref v)
  | .vazio => some 0
  | .conflito _ => none

def somaTransicao (ref : Nat) (ano : Int) (combustivel : Bool) : Option Nat := do
  let e ← valorJuizo ref (aplicar regrasTransicao ⟨.ibsEstadual, ano, combustivel⟩)
  let m ← valorJuizo ref (aplicar regrasTransicao ⟨.ibsMunicipal, ano, combustivel⟩)
  let c ← valorJuizo ref (aplicar regrasTransicao ⟨.cbs, ano, combustivel⟩)
  pure (e + m + c)

/-- Garante que em 2026 a soma IBS estadual (0,1%) + CBS (0,9%) no modelo é exatamente 1,0%
(`some 100` centésimos de ponto percentual); não garante regras de compensação com PIS/Cofins
nem substitui a leitura humana do ADCT art. 125 e da LC 214 arts. 343 e 346. -/
theorem soma_ibs_cbs_2026_um_por_cento :
    somaTransicao 0 2026 false = some 100 := by
  rfl

/-- Garante, para qualquer alíquota de referência `ref ≥ 10` e ano em `{2027, 2028}` fora do
regime específico de combustíveis, que IBS estadual (0,05%) + IBS municipal (0,05%) + CBS
(`ref - 0,10%`) = `some ref`; não garante regimes diferenciados ou compensações nem substitui a
leitura humana do ADCT art. 127 e da LC 214 arts. 344 e 347. -/
theorem soma_ibs_cbs_2027_2028_neutra (ref : Nat) (href : ref ≥ 10)
    (ano : Int) (hano : ano = 2027 ∨ ano = 2028) :
    somaTransicao ref ano false = some ref := by
  rcases hano with rfl | rfl <;>
    (change some (5 + 5 + (ref - 10)) = some ref; congr 1; omega)

inductive ImpostoSubstituido where
  | icms
  | iss
  deriving DecidableEq

def tabelaADCT128 : List (Int × Nat × Nat) :=
  [(2029, 9, 635), (2030, 8, 637), (2031, 7, 639), (2032, 6, 641)]

def tabelaLC87Art31A : List (Int × Nat × Nat) :=
  [(2029, 10, 7955), (2030, 20, 7957), (2031, 30, 7959), (2032, 40, 7961)]

def tabelaLC116Art8B : List (Int × Nat × Nat) :=
  [(2029, 10, 8023), (2030, 20, 8025), (2031, 30, 8027), (2032, 40, 8029)]

def incisoRomano : Int → String
  | 2029 => "I" | 2030 => "II" | 2031 => "III" | 2032 => "IV" | _ => "?"

def regrasADCT128 : List (Regra (ImpostoSubstituido × Int) Nat) :=
  tabelaADCT128.map fun (ano, decimos, linha) => {
    id := s!"ec132-adct128-{incisoRomano ano}"
    fonte := ⟨"federal/br-federal-emenda-constitucional-2023-12-20-132.md",
      s!"art. 2º (ADCT, art. 128, {incisoRomano ano})", linha, linha⟩
    forca := .estrita
    aplica := fun x => decide (x.2 = ano)
    conclusao := fun _ => decimos * 10
  }

def regrasReducaoLC214 (imp : ImpostoSubstituido) (prefixo dispositivo : String)
    (tabela : List (Int × Nat × Nat)) : List (Regra (ImpostoSubstituido × Int) Nat) :=
  tabela.map fun (ano, reducao, linha) => {
    id := s!"{prefixo}-{incisoRomano ano}"
    fonte := ⟨"federal/br-federal-lei-complementar-2025-01-16-214.md",
      s!"{dispositivo}, {incisoRomano ano}", linha, linha⟩
    forca := .estrita
    aplica := fun x => decide (x.1 = imp) && decide (x.2 = ano)
    conclusao := fun _ => 100 - reducao
  }

def regrasReducao : List (Regra (ImpostoSubstituido × Int) Nat) :=
  regrasADCT128 ++
  regrasReducaoLC214 .icms "lc214-art501-lc87-art31A" "art. 501 (LC 87, art. 31-A)" tabelaLC87Art31A ++
  regrasReducaoLC214 .iss "lc214-art508-lc116-art8B" "art. 508 (LC 116, art. 8º-B)" tabelaLC116Art8B

theorem reducao_icms_iss_2029_2032_adct128_e_lc214_confluem :
    [(2029 : Int), 2030, 2031, 2032].map (fun a => (confluenciaDe (aplicar regrasReducao (.icms, a))).map Prod.fst) =
      [some 90, some 80, some 70, some 60] ∧
    [(2029 : Int), 2030, 2031, 2032].map (fun a => (confluenciaDe (aplicar regrasReducao (.iss, a))).map Prod.fst) =
      [some 90, some 80, some 70, some 60] ∧
    confluenciaDe (aplicar regrasReducao (.icms, 2029)) =
      some (90, ["ec132-adct128-I", "lc214-art501-lc87-art31A-I"]) ∧
    confluenciaDe (aplicar regrasReducao (.iss, 2032)) =
      some (60, ["ec132-adct128-IV", "lc214-art508-lc116-art8B-IV"]) := by
  decide +kernel

theorem reducao_vazia_fora_2029_2032 (imp : ImpostoSubstituido) (a : Int)
    (h : a < 2029 ∨ 2032 < a) : aplicar regrasReducao (imp, a) = .vazio := by
  rw [aplicar_vazio_iff]
  intro r hr
  simp only [regrasReducao, regrasADCT128, regrasReducaoLC214, tabelaADCT128, tabelaLC87Art31A,
    tabelaLC116Art8B, List.map_cons, List.map_nil, List.cons_append, List.nil_append,
    List.mem_cons, List.mem_nil_iff, or_false] at hr
  rcases hr with rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl <;>
    simp only [Bool.and_eq_false_iff, decide_eq_false_iff_not] <;> omega

/-! ## Transição completa 2026–2033, vigência vs. produção de efeitos e marcos da LC 227/2026 -/

def fonteEC132ADCT129 : Fonte :=
  ⟨"federal/br-federal-emenda-constitucional-2023-12-20-132.md", "art. 2º (ADCT, art. 129)", 649, 649⟩

def fonteEC132Art22 : Fonte :=
  ⟨"federal/br-federal-emenda-constitucional-2023-12-20-132.md", "art. 22, I e II", 1289, 1297⟩

def fonteEC132Art23 : Fonte :=
  ⟨"federal/br-federal-emenda-constitucional-2023-12-20-132.md", "art. 23, I a III", 1299, 1305⟩

def fonteEC132DOU : Fonte :=
  ⟨"federal/br-federal-emenda-constitucional-2023-12-20-132.md", "rodapé DOU", 1319, 1319⟩

def fonteLC214Art543 : Fonte :=
  ⟨"federal/br-federal-lei-complementar-2025-01-16-214.md", "art. 543, I a VII", 9317, 9365⟩

def fonteLC214Art544 : Fonte :=
  ⟨"federal/br-federal-lei-complementar-2025-01-16-214.md", "art. 544, I a VI", 9367, 9379⟩

def fonteLC227Art174Art348Par3e4 : Fonte :=
  ⟨"federal/br-federal-lei-complementar-2026-01-13-227.md", "art. 174 (LC 214, art. 348, §§ 3º e 4º)", 4640, 4646⟩

def fonteLC227Art174Art544IncIII : Fonte :=
  ⟨"federal/br-federal-lei-complementar-2026-01-13-227.md", "art. 174 (LC 214, art. 544, III)", 5302, 5308⟩

def fonteLC227Art181IncV : Fonte :=
  ⟨"federal/br-federal-lei-complementar-2026-01-13-227.md", "art. 181, V", 5598, 5630⟩

def fonteLC227Art182 : Fonte :=
  ⟨"federal/br-federal-lei-complementar-2026-01-13-227.md", "art. 182, I a III", 5632, 5642⟩

def fonteLC227DOU : Fonte :=
  ⟨"federal/br-federal-lei-complementar-2026-01-13-227.md", "rodapé DOU", 5660, 5660⟩

def dataEC132DOU : Int := diasNucleo 2023 12 21
def dataInicio2025 : Int := diasNucleo 2025 1 1
def dataLC214Pub : Int := diasNucleo 2025 1 16
def dataLC214Art544IncI : Int :=
  let (a, m, d) := primeiroDiaMesSubsequente 2025 1 4
  diasNucleo a m d
def dataInicio2026 : Int := diasNucleo 2026 1 1
def dataLC227DOU : Int := diasNucleo 2026 1 14
def dataInicio2027 : Int := diasNucleo 2027 1 1
def dataInicio2029 : Int := diasNucleo 2029 1 1
def dataInicio2033 : Int := diasNucleo 2033 1 1

/-- Percentual remanescente das alíquotas de ICMS e ISS (0 a 100) ao longo da transição
2026–2033: 100% até 2028, redução gradual de 9/10 a 6/10 entre 2029 e 2032 (ADCT art. 128;
LC 214 arts. 501 e 508) e 0% a partir de 2033 (extinção: ADCT art. 129; EC 132 art. 22, II;
LC 214 art. 543). -/
def fatorRemanescenteIcmsIss (ano : Int) : Nat :=
  if ano ≤ 2028 then 100
  else if ano == 2029 then 90
  else if ano == 2030 then 80
  else if ano == 2031 then 70
  else if ano == 2032 then 60
  else 0

/-- Garante que `fatorRemanescenteIcmsIss` coincide com a confluência de `regrasReducao`
(ADCT art. 128 e LC 214 arts. 501/508) em todos os anos 2029–2032, é monotonicamente
não crescente em todo `Int`, decresce exatamente 10 p.p. por ano de 2028 a 2032 e zera a
partir de 2033 (ADCT art. 129). Não modela benefícios fiscais ou regimes específicos. -/
theorem transicao_icms_iss_2026_2033_monotona_e_extincao_2033 :
    (∀ a ∈ [(2029 : Int), 2030, 2031, 2032],
      (confluenciaDe (aplicar regrasReducao (.icms, a))).map Prod.fst =
        some (fatorRemanescenteIcmsIss a) ∧
      (confluenciaDe (aplicar regrasReducao (.iss, a))).map Prod.fst =
        some (fatorRemanescenteIcmsIss a)) ∧
    (∀ a₁ a₂ : Int, a₁ ≤ a₂ → fatorRemanescenteIcmsIss a₂ ≤ fatorRemanescenteIcmsIss a₁) ∧
    (∀ a : Int, 2028 ≤ a → a ≤ 2031 →
      fatorRemanescenteIcmsIss (a + 1) + 10 = fatorRemanescenteIcmsIss a) ∧
    (fatorRemanescenteIcmsIss 2032 = 60 ∧ ∀ a : Int, 2033 ≤ a → fatorRemanescenteIcmsIss a = 0) := by
  refine ⟨by decide +kernel, ?_, ?_, rfl, ?_⟩
  · intro a₁ a₂ hle
    have h1 : a₁ ≤ 2028 ∨ a₁ = 2029 ∨ a₁ = 2030 ∨ a₁ = 2031 ∨ a₁ = 2032 ∨ 2033 ≤ a₁ := by omega
    have h2 : a₂ ≤ 2028 ∨ a₂ = 2029 ∨ a₂ = 2030 ∨ a₂ = 2031 ∨ a₂ = 2032 ∨ 2033 ≤ a₂ := by omega
    unfold fatorRemanescenteIcmsIss
    simp only [beq_iff_eq]
    rcases h1 with c1 | rfl | rfl | rfl | rfl | c1 <;>
      rcases h2 with c2 | rfl | rfl | rfl | rfl | c2 <;>
      first | omega | (simp only [c1, c2, ↓reduceIte]; omega) | (repeat (split <;> try omega))
  · intro a h1 h2
    have hcases : a = 2028 ∨ a = 2029 ∨ a = 2030 ∨ a = 2031 := by omega
    rcases hcases with rfl | rfl | rfl | rfl <;> decide
  · intro a ha
    unfold fatorRemanescenteIcmsIss
    simp only [beq_iff_eq]
    have h28 : ¬ a ≤ 2028 := by omega
    have h29 : a ≠ 2029 := by omega
    have h30 : a ≠ 2030 := by omega
    have h31 : a ≠ 2031 := by omega
    have h32 : a ≠ 2032 := by omega
    simp [h28, h29, h30, h31, h32]

/-- Garante a ordem cronológica estrita dos marcos da Reforma Tributária (EC 132 DOU ->
início 2025 -> LC 214 publicação -> LC 214 art. 544 I [1º/5/2025] -> 2026 -> LC 227 DOU ->
2027 -> 2029 -> 2033) e que o art. 544, I da LC 214 (primeiro dia do quarto mês subsequente
à publicação em janeiro de 2025) cai em 1º de maio de 2025. -/
theorem marcos_cronologicos_reforma_estritos :
    dataEC132DOU < dataInicio2025 ∧
    dataInicio2025 < dataLC214Pub ∧
    dataLC214Pub < dataLC214Art544IncI ∧
    dataLC214Art544IncI = diasNucleo 2025 5 1 ∧
    dataLC214Art544IncI < dataInicio2026 ∧
    dataInicio2026 < dataLC227DOU ∧
    dataLC227DOU < dataInicio2027 ∧
    dataInicio2027 < dataInicio2029 ∧
    dataInicio2029 < dataInicio2033 := by
  decide +kernel

/-- Garante, no modelo de vigência escalonada da EC 132/2023 (art. 23, I a III), que:
(1) os demais dispositivos vigoram a partir da publicação (21/12/2023);
(2) os arts. 3º e 11 só vigoram a partir de 2027 (em 2023–2026 estão fora de vigor); e
(3) os arts. 4º e 5º só vigoram a partir de 2033 (até 2032 estão fora de vigor). -/
theorem ec132_art23_vigencia_escalonada (d : Int) :
    (d < dataEC132DOU →
      emIntervaloHalfOpen dataEC132DOU none d = false ∧
      emIntervaloHalfOpen dataInicio2027 none d = false ∧
      emIntervaloHalfOpen dataInicio2033 none d = false) ∧
    (dataEC132DOU ≤ d → d < dataInicio2027 →
      emIntervaloHalfOpen dataEC132DOU none d = true ∧
      emIntervaloHalfOpen dataInicio2027 none d = false ∧
      emIntervaloHalfOpen dataInicio2033 none d = false) ∧
    (dataInicio2027 ≤ d → d < dataInicio2033 →
      emIntervaloHalfOpen dataEC132DOU none d = true ∧
      emIntervaloHalfOpen dataInicio2027 none d = true ∧
      emIntervaloHalfOpen dataInicio2033 none d = false) ∧
    (dataInicio2033 ≤ d →
      emIntervaloHalfOpen dataEC132DOU none d = true ∧
      emIntervaloHalfOpen dataInicio2027 none d = true ∧
      emIntervaloHalfOpen dataInicio2033 none d = true) := by
  have hm := marcos_cronologicos_reforma_estritos
  refine ⟨?_, ?_, ?_, ?_⟩
  · intro hd
    simp only [emIntervaloHalfOpen, Bool.and_true, decide_eq_false_iff_not]; omega
  · intro h1 h2
    simp only [emIntervaloHalfOpen, Bool.and_true, decide_eq_true_eq, decide_eq_false_iff_not]; omega
  · intro h1 h2
    simp only [emIntervaloHalfOpen, Bool.and_true, decide_eq_true_eq, decide_eq_false_iff_not]; omega
  · intro hd
    simp only [emIntervaloHalfOpen, Bool.and_true, decide_eq_true_eq]; omega

/-- Garante, para a LC 214/2025 (art. 544, caput e incisos I, II e VI), a separação entre
vigência (16/1/2025) e produção de efeitos:
- regra geral (inciso VI): vigente em 2025-01-16..2025-12-31, porém sem produzir efeitos até 1º/1/2026;
- inciso II (efeitos retroativos a 1º/1/2025, ex.: art. 480 CGIBS): inaplicável antes da publicação,
  mas produz efeitos imediatamente a partir de 16/1/2025;
- inciso I (arts. 537 a 540): vigente sem efeitos até 30/4/2025 e produzindo efeitos a partir de 1º/5/2025. -/
theorem lc214_art544_vigencia_vs_efeitos (d : Int) :
    (dataLC214Pub ≤ d → d < dataInicio2026 →
      emIntervaloHalfOpen dataLC214Pub none d = true ∧
      produzEfeitosEm dataLC214Pub none (some dataInicio2026) d = false) ∧
    (dataInicio2026 ≤ d →
      produzEfeitosEm dataLC214Pub none (some dataInicio2026) d = true) ∧
    (d < dataLC214Pub →
      produzEfeitosEm dataLC214Pub none (some dataInicio2025) d = false) ∧
    (dataLC214Pub ≤ d →
      produzEfeitosEm dataLC214Pub none (some dataInicio2025) d = true) ∧
    (dataLC214Pub ≤ d → d < dataLC214Art544IncI →
      produzEfeitosEm dataLC214Pub none (some dataLC214Art544IncI) d = false) ∧
    (dataLC214Art544IncI ≤ d →
      produzEfeitosEm dataLC214Pub none (some dataLC214Art544IncI) d = true) := by
  have hm := marcos_cronologicos_reforma_estritos
  refine ⟨?_, ?_, ?_, ?_, ?_, ?_⟩
  · intro h1 h2
    exact vigente_sem_efeitos_antes_efeitosInicio dataLC214Pub dataInicio2026 d none h1 h2
      (fun _ hf => nomatch hf)
  · intro hd
    have hge : dataLC214Pub ≤ d := by omega
    simp [produzEfeitosEm, emIntervaloHalfOpen, hge, hd]
  · intro hlt
    exact (produzEfeitosEm_com_efeitos_retroativos dataLC214Pub dataInicio2025 d none (by omega)).1 hlt
  · intro hge
    exact (produzEfeitosEm_com_efeitos_retroativos dataLC214Pub dataInicio2025 d none (by omega)).2
      hge (fun _ hf => nomatch hf)
  · intro h1 h2
    exact (vigente_sem_efeitos_antes_efeitosInicio dataLC214Pub dataLC214Art544IncI d none h1 h2
      (fun _ hf => nomatch hf)).2
  · intro hd
    have hge : dataLC214Pub ≤ d := by omega
    simp [produzEfeitosEm, emIntervaloHalfOpen, hge, hd]

/-- Garante o efeito temporal da alteração da LC 227/2026 (art. 174) sobre o art. 544, III,
da LC 214/2025 (postergando arts. 168–171, 309–315, 444 e 462 de 1º/1/2026 para 1º/1/2027):
- em `2026-01-01 ≤ d < 2026-01-14`, a versão original da LC 214 vigora e produz efeitos;
- em `2026-01-14 ≤ d < 2027-01-01`, a versão original encerrou-se e a versão pós-LC 227
  vigora sem produzir efeitos (`produzEfeitosEm = false`);
- para `d ≥ 2027-01-01`, a versão pós-LC 227 produz efeitos (`produzEfeitosEm = true`).
Não garante a interpretação judicial sobre fatos geradores ocorridos entre 1º/1 e 13/1/2026. -/
theorem lc227_posterga_efeitos_lc214_art544_incIII (d : Int) :
    (dataInicio2026 ≤ d → d < dataLC227DOU →
      produzEfeitosEm dataLC214Pub (some dataLC227DOU) (some dataInicio2026) d = true ∧
      emIntervaloHalfOpen dataLC227DOU none d = false) ∧
    (dataLC227DOU ≤ d → d < dataInicio2027 →
      produzEfeitosEm dataLC214Pub (some dataLC227DOU) (some dataInicio2026) d = false ∧
      emIntervaloHalfOpen dataLC227DOU none d = true ∧
      produzEfeitosEm dataLC227DOU none (some dataInicio2027) d = false) ∧
    (dataInicio2027 ≤ d →
      produzEfeitosEm dataLC214Pub (some dataLC227DOU) (some dataInicio2026) d = false ∧
      produzEfeitosEm dataLC227DOU none (some dataInicio2027) d = true) := by
  have hm := marcos_cronologicos_reforma_estritos
  refine ⟨?_, ?_, ?_⟩
  · intro h1 h2
    have hpub : dataLC214Pub ≤ d := by omega
    have hnot : ¬ dataLC227DOU ≤ d := by omega
    simp [produzEfeitosEm, emIntervaloHalfOpen, hpub, h1, h2, hnot]
  · intro h1 h2
    refine ⟨produzEfeitosEm_false_a_partir_termino dataLC214Pub dataLC227DOU d (some dataInicio2026) h1, ?_⟩
    exact vigente_sem_efeitos_antes_efeitosInicio dataLC227DOU dataInicio2027 d none h1 h2
      (fun _ hf => nomatch hf)
  · intro hd
    have h227 : dataLC227DOU ≤ d := by omega
    refine ⟨produzEfeitosEm_false_a_partir_termino dataLC214Pub dataLC227DOU d (some dataInicio2026) h227, ?_⟩
    simp [produzEfeitosEm, emIntervaloHalfOpen, h227, hd]

/-- Garante, para dispositivos da LC 214/2025 (regra geral de efeitos em 1º/1/2026) revogados
pela LC 227/2026, art. 181, V (ex.: art. 217 e art. 350, § 3º, I), e para o escalonamento da
própria LC 227/2026 (art. 182, I e III):
- o dispositivo revogado da LC 214 vigora sem efeitos em 2025, produz efeitos de 1º/1 a
  13/1/2026 e encerra vigência e efeitos a partir de 14/1/2026;
- na LC 227/2026, os demais dispositivos (art. 182, III) produzem efeitos já em 14/1/2026,
  enquanto os do art. 182, I (art. 76, II, "c", e art. 169) vigoram sem efeitos em 2026 e
  produzem efeitos a partir de 1º/1/2027. -/
theorem lc227_revogacao_art181_e_efeitos_art182 (d : Int) :
    (dataLC227DOU ≤ d →
      emIntervaloHalfOpen dataLC214Pub (some dataLC227DOU) d = false ∧
      produzEfeitosEm dataLC214Pub (some dataLC227DOU) (some dataInicio2026) d = false ∧
      produzEfeitosEm dataLC227DOU none (some dataLC227DOU) d = true) ∧
    (dataLC227DOU ≤ d → d < dataInicio2027 →
      emIntervaloHalfOpen dataLC227DOU none d = true ∧
      produzEfeitosEm dataLC227DOU none (some dataInicio2027) d = false) ∧
    (dataInicio2027 ≤ d →
      produzEfeitosEm dataLC227DOU none (some dataInicio2027) d = true) := by
  have hm := marcos_cronologicos_reforma_estritos
  refine ⟨?_, ?_, ?_⟩
  · intro hd
    have hnot : ¬ d < dataLC227DOU := by omega
    refine ⟨by simp [emIntervaloHalfOpen, hnot],
      produzEfeitosEm_false_a_partir_termino dataLC214Pub dataLC227DOU d (some dataInicio2026) hd,
      by simp [produzEfeitosEm, emIntervaloHalfOpen, hd]⟩
  · intro h1 h2
    exact vigente_sem_efeitos_antes_efeitosInicio dataLC227DOU dataInicio2027 d none h1 h2
      (fun _ hf => nomatch hf)
  · intro hd
    have h227 : dataLC227DOU ≤ d := by omega
    simp [produzEfeitosEm, emIntervaloHalfOpen, h227, hd]

#auditar_axiomas

end Formal.ReformaTributaria
