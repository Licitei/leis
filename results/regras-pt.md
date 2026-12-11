# Regras de transição em português controlado (AST `Cond` × acervo oficial)

> **Experimental — geração mecânica e determinística (sem LLM).** Este arquivo é gerado
> por [`scripts/formal/gerar_regras_pt.py`](../scripts/formal/gerar_regras_pt.py) a partir
> do executável Lean `lake exe --quiet regras_pt` (`Formal.Cond` + `Formal.ReformaTributaria`)
> e dos arquivos literais em `federal/` apontados por cada `Fonte`.
>
> **O que é provado e o que não é:** o kernel Lean prova que as 10 regras expressas com o
> AST `Cond` (`regrasTransicao`) são extensionalmente idênticas às regras legadas
> (`regrasTransicaoLegado`) para toda entrada (`regrasTransicao_aplica_equiv_legado` e
> `regrasTransicao_aplicar_eq_legado`). A fidelidade do modelo ao texto legal oficial não é
> provada pelo kernel e depende de revisão humana usando o comparativo lado a lado abaixo.

- **Módulo Lean:** `Formal.ReformaTributaria.regrasTransicaoCond`
- **Gerador Lean:** `lake exe regras_pt (Formal.Cond + Formal.ReformaTributaria)`
- **Total de regras:** 10
- **Regenerar:** `python3 scripts/formal/gerar_regras_pt.py`
- **Conferir:** `python3 scripts/formal/gerar_regras_pt.py --conferir`

## Índice das regras

| Regra | Dispositivo | Fonte no acervo | Força | Cláusulas fora do modelo |
|---|---|---|---|---:|
| [`ec132-adct125-ibs`](#ec132-adct125-ibs) | art. 2º (ADCT, art. 125, caput) | [`federal/br-federal-emenda-constitucional-2023-12-20-132.md` (L599)](../federal/br-federal-emenda-constitucional-2023-12-20-132.md#L599) | `estrita` | 4 |
| [`ec132-adct125-cbs`](#ec132-adct125-cbs) | art. 2º (ADCT, art. 125, caput) | [`federal/br-federal-emenda-constitucional-2023-12-20-132.md` (L599)](../federal/br-federal-emenda-constitucional-2023-12-20-132.md#L599) | `estrita` | 3 |
| [`ec132-adct127-ibs-est`](#ec132-adct127-ibs-est) | art. 2º (ADCT, art. 127, caput) | [`federal/br-federal-emenda-constitucional-2023-12-20-132.md` (L629)](../federal/br-federal-emenda-constitucional-2023-12-20-132.md#L629) | `estrita` | 3 |
| [`ec132-adct127-ibs-mun`](#ec132-adct127-ibs-mun) | art. 2º (ADCT, art. 127, caput) | [`federal/br-federal-emenda-constitucional-2023-12-20-132.md` (L629)](../federal/br-federal-emenda-constitucional-2023-12-20-132.md#L629) | `estrita` | 3 |
| [`ec132-adct127-pu-cbs`](#ec132-adct127-pu-cbs) | art. 2º (ADCT, art. 127, caput e parágrafo único) | [`federal/br-federal-emenda-constitucional-2023-12-20-132.md` (L629–L631)](../federal/br-federal-emenda-constitucional-2023-12-20-132.md#L629) | `estrita` | 3 |
| [`lc214-art343`](#lc214-art343) | art. 343, caput | [`federal/br-federal-lei-complementar-2025-01-16-214.md` (L5409)](../federal/br-federal-lei-complementar-2025-01-16-214.md#L5409) | `estrita` | 3 |
| [`lc214-art344-est`](#lc214-art344-est) | art. 344, caput | [`federal/br-federal-lei-complementar-2025-01-16-214.md` (L5417)](../federal/br-federal-lei-complementar-2025-01-16-214.md#L5417) | `estrita` | 4 |
| [`lc214-art344-mun`](#lc214-art344-mun) | art. 344, caput | [`federal/br-federal-lei-complementar-2025-01-16-214.md` (L5417)](../federal/br-federal-lei-complementar-2025-01-16-214.md#L5417) | `estrita` | 4 |
| [`lc214-art346`](#lc214-art346) | art. 346 | [`federal/br-federal-lei-complementar-2025-01-16-214.md` (L5437)](../federal/br-federal-lei-complementar-2025-01-16-214.md#L5437) | `estrita` | 2 |
| [`lc214-art347`](#lc214-art347) | art. 347, caput | [`federal/br-federal-lei-complementar-2025-01-16-214.md` (L5439)](../federal/br-federal-lei-complementar-2025-01-16-214.md#L5439) | `estrita` | 4 |

## ec132-adct125-ibs

- **Fonte:** [`federal/br-federal-emenda-constitucional-2023-12-20-132.md` (L599)](../federal/br-federal-emenda-constitucional-2023-12-20-132.md#L599) — art. 2º (ADCT, art. 125, caput)
- **Força normativa:** `estrita`
- **AST `Cond`:** `tributo = ibs_estadual e ano = 2026`

| Tradução mecânica do AST `Cond` (português controlado) | Trecho oficial literal no acervo |
|---|---|
| Se o tributo é igual a IBS estadual e o ano do fato gerador é igual a 2026, então aplica-se alíquota fixa de 0,1% (10 centésimos de ponto percentual). | ["Art. 125.](https://www.planalto.gov.br/ccivil_03/constituicao/Constituicao.htm#adctart125) Em 2026, o imposto previsto no art. 156-A será cobrado à alíquota estadual de 0,1% (um décimo por cento), e a contribuição prevista no art. 195, V, ambos da Constituição Federal, será cobrada à alíquota de 0,9% (nove décimos por cento). |

### Cláusulas do dispositivo deixadas de fora do modelo

| Trecho / cláusula fora do modelo | Motivo |
|---|---|
| e a contribuição prevista no art. 195, V, ambos da Constituição Federal, será cobrada à alíquota de 0,9% (nove décimos por cento) | Modelada separadamente na regra ec132-adct125-cbs, porque cada regra em regrasTransicao decide um tributo por vez. |
| ADCT, art. 125, §§ 1º e 2º (compensação do montante recolhido com PIS/Cofins ou outro tributo federal e ressarcimento em até 60 dias) | Fora do escopo de regrasTransicao, que modela apenas a alíquota nominal por tributo e ano; compensação com PIS/Cofins aparece parcialmente em Formal.CenariosReforma. |
| ADCT, art. 125, § 3º, I e II (destinação da arrecadação ao Comitê Gestor do IBS e ao Fundo de Compensação de Benefícios Fiscais do ICMS) | Regra orçamentária de destinação de receita, não representada em FatoTransicao nem em Aliquota. |
| ADCT, art. 125, § 4º (dispensa de recolhimento para sujeitos passivos que cumprirem obrigações acessórias, nos termos de lei complementar) | Condição operacional de dispensa de recolhimento fora do modelo de alíquota nominal em regrasTransicao (tratada em Formal.CenariosReforma). |

## ec132-adct125-cbs

- **Fonte:** [`federal/br-federal-emenda-constitucional-2023-12-20-132.md` (L599)](../federal/br-federal-emenda-constitucional-2023-12-20-132.md#L599) — art. 2º (ADCT, art. 125, caput)
- **Força normativa:** `estrita`
- **AST `Cond`:** `tributo = cbs e ano = 2026`

| Tradução mecânica do AST `Cond` (português controlado) | Trecho oficial literal no acervo |
|---|---|
| Se o tributo é igual a CBS e o ano do fato gerador é igual a 2026, então aplica-se alíquota fixa de 0,9% (90 centésimos de ponto percentual). | ["Art. 125.](https://www.planalto.gov.br/ccivil_03/constituicao/Constituicao.htm#adctart125) Em 2026, o imposto previsto no art. 156-A será cobrado à alíquota estadual de 0,1% (um décimo por cento), e a contribuição prevista no art. 195, V, ambos da Constituição Federal, será cobrada à alíquota de 0,9% (nove décimos por cento). |

### Cláusulas do dispositivo deixadas de fora do modelo

| Trecho / cláusula fora do modelo | Motivo |
|---|---|
| o imposto previsto no art. 156-A será cobrado à alíquota estadual de 0,1% (um décimo por cento) | Modelado separadamente na regra ec132-adct125-ibs, porque cada regra em regrasTransicao decide um tributo por vez. |
| ADCT, art. 125, §§ 1º e 2º (compensação do montante recolhido com PIS/Cofins ou outro tributo federal e ressarcimento em até 60 dias) | Fora do escopo de regrasTransicao, que modela apenas a alíquota nominal por tributo e ano; compensação com PIS/Cofins aparece parcialmente em Formal.CenariosReforma. |
| ADCT, art. 125, § 4º (dispensa de recolhimento para sujeitos passivos que cumprirem obrigações acessórias, nos termos de lei complementar) | Condição operacional de dispensa de recolhimento fora do modelo de alíquota nominal em regrasTransicao (tratada em Formal.CenariosReforma). |

## ec132-adct127-ibs-est

- **Fonte:** [`federal/br-federal-emenda-constitucional-2023-12-20-132.md` (L629)](../federal/br-federal-emenda-constitucional-2023-12-20-132.md#L629) — art. 2º (ADCT, art. 127, caput)
- **Força normativa:** `estrita`
- **AST `Cond`:** `tributo = ibs_estadual e ano >= 2027 e ano <= 2028`

| Tradução mecânica do AST `Cond` (português controlado) | Trecho oficial literal no acervo |
|---|---|
| Se o tributo é igual a IBS estadual e o ano do fato gerador é maior ou igual a 2027 e o ano do fato gerador é menor ou igual a 2028, então aplica-se alíquota fixa de 0,05% (5 centésimos de ponto percentual). | ["Art. 127](https://www.planalto.gov.br/ccivil_03/constituicao/Constituicao.htm#adctart127). Em 2027 e 2028, o imposto previsto no art. 156-A da Constituição Federal será cobrado à alíquota estadual de 0,05% (cinco centésimos por cento) e à alíquota municipal de 0,05% (cinco centésimos por cento). |

### Cláusulas do dispositivo deixadas de fora do modelo

| Trecho / cláusula fora do modelo | Motivo |
|---|---|
| e à alíquota municipal de 0,05% (cinco centésimos por cento) | Modelada separadamente na regra ec132-adct127-ibs-mun, porque cada regra em regrasTransicao decide um tributo por vez. |
| ADCT, art. 127, parágrafo único (redução em 0,1 ponto percentual na alíquota da contribuição prevista no art. 195, V) | Modelado separadamente na regra ec132-adct127-pu-cbs. |
| Remissões materiais ao art. 156-A da Constituição Federal (base de cálculo, não cumulatividade, regimes diferenciados e específicos) | FatoTransicao não modela base de cálculo, créditos nem regimes diferenciados; fixa apenas a alíquota nominal de transição. |

## ec132-adct127-ibs-mun

- **Fonte:** [`federal/br-federal-emenda-constitucional-2023-12-20-132.md` (L629)](../federal/br-federal-emenda-constitucional-2023-12-20-132.md#L629) — art. 2º (ADCT, art. 127, caput)
- **Força normativa:** `estrita`
- **AST `Cond`:** `tributo = ibs_municipal e ano >= 2027 e ano <= 2028`

| Tradução mecânica do AST `Cond` (português controlado) | Trecho oficial literal no acervo |
|---|---|
| Se o tributo é igual a IBS municipal e o ano do fato gerador é maior ou igual a 2027 e o ano do fato gerador é menor ou igual a 2028, então aplica-se alíquota fixa de 0,05% (5 centésimos de ponto percentual). | ["Art. 127](https://www.planalto.gov.br/ccivil_03/constituicao/Constituicao.htm#adctart127). Em 2027 e 2028, o imposto previsto no art. 156-A da Constituição Federal será cobrado à alíquota estadual de 0,05% (cinco centésimos por cento) e à alíquota municipal de 0,05% (cinco centésimos por cento). |

### Cláusulas do dispositivo deixadas de fora do modelo

| Trecho / cláusula fora do modelo | Motivo |
|---|---|
| à alíquota estadual de 0,05% (cinco centésimos por cento) | Modelada separadamente na regra ec132-adct127-ibs-est, porque cada regra em regrasTransicao decide um tributo por vez. |
| ADCT, art. 127, parágrafo único (redução em 0,1 ponto percentual na alíquota da contribuição prevista no art. 195, V) | Modelado separadamente na regra ec132-adct127-pu-cbs. |
| Remissões materiais ao art. 156-A da Constituição Federal (base de cálculo, não cumulatividade, regimes diferenciados e específicos) | FatoTransicao não modela base de cálculo, créditos nem regimes diferenciados; fixa apenas a alíquota nominal de transição. |

## ec132-adct127-pu-cbs

- **Fonte:** [`federal/br-federal-emenda-constitucional-2023-12-20-132.md` (L629–L631)](../federal/br-federal-emenda-constitucional-2023-12-20-132.md#L629) — art. 2º (ADCT, art. 127, caput e parágrafo único)
- **Força normativa:** `estrita`
- **AST `Cond`:** `tributo = cbs e ano >= 2027 e ano <= 2028`

| Tradução mecânica do AST `Cond` (português controlado) | Trecho oficial literal no acervo |
|---|---|
| Se o tributo é igual a CBS e o ano do fato gerador é maior ou igual a 2027 e o ano do fato gerador é menor ou igual a 2028, então aplica-se alíquota de referência reduzida em 0,1 ponto percentual (10 centésimos de ponto percentual). | ["Art. 127](https://www.planalto.gov.br/ccivil_03/constituicao/Constituicao.htm#adctart127). Em 2027 e 2028, o imposto previsto no art. 156-A da Constituição Federal será cobrado à alíquota estadual de 0,05% (cinco centésimos por cento) e à alíquota municipal de 0,05% (cinco centésimos por cento).<br><br>Parágrafo único. No período referido no caput, a alíquota da contribuição prevista no art. 195, V, da Constituição Federal, será reduzida em 0,1 (um décimo) ponto percentual." |

### Cláusulas do dispositivo deixadas de fora do modelo

| Trecho / cláusula fora do modelo | Motivo |
|---|---|
| o imposto previsto no art. 156-A da Constituição Federal será cobrado à alíquota estadual de 0,05% (cinco centésimos por cento) e à alíquota municipal de 0,05% (cinco centésimos por cento) | Modelado separadamente nas regras ec132-adct127-ibs-est e ec132-adct127-ibs-mun; o caput integra a fonte apenas para ancorar o período (2027 e 2028). |
| Fixação numérica da alíquota de referência da CBS (ADCT, art. 130, I — resolução do Senado Federal) | A conclusão usa o termo simbólico Aliquota.referenciaMenos 10 sem fixar o valor numérico da alíquota de referência, que depende de ato futuro do Senado. |
| Ausência de exceção expressa para combustíveis em regime específico no ADCT, art. 127, parágrafo único | O modelo reproduz a literalidade do ADCT sem exceção de combustíveis (diferente da LC 214, art. 347) e não julga constitucionalidade. |

## lc214-art343

- **Fonte:** [`federal/br-federal-lei-complementar-2025-01-16-214.md` (L5409)](../federal/br-federal-lei-complementar-2025-01-16-214.md#L5409) — art. 343, caput
- **Força normativa:** `estrita`
- **AST `Cond`:** `tributo = ibs_estadual e ano = 2026`

| Tradução mecânica do AST `Cond` (português controlado) | Trecho oficial literal no acervo |
|---|---|
| Se o tributo é igual a IBS estadual e o ano do fato gerador é igual a 2026, então aplica-se alíquota fixa de 0,1% (10 centésimos de ponto percentual). | Art. 343\. Em relação aos fatos geradores ocorridos de 1º de janeiro a 31 de dezembro de 2026, o IBS será cobrado mediante aplicação da alíquota estadual de 0,1% (um décimo por cento). |

### Cláusulas do dispositivo deixadas de fora do modelo

| Trecho / cláusula fora do modelo | Motivo |
|---|---|
| Em relação aos fatos geradores ocorridos de 1º de janeiro a 31 de dezembro de 2026 (granularidade por data do fato gerador) | FatoTransicao representa apenas o ano civil inteiro (ano = 2026), sem modelar data exata nem critérios de ocorrência do fato gerador. |
| LC 214, art. 343, parágrafo único, I e II (destinação da arrecadação ao Comitê Gestor do IBS e ao Fundo de Compensação de Benefícios Fiscais do ICMS) | Regra orçamentária de destinação da receita, fora do escopo do modelo de alíquotas. |
| LC 214, art. 348 (compensação com PIS/Cofins, ressarcimento, dispensa de recolhimento e exclusão do Simples Nacional e de combustíveis em 2026) | Disposições comuns de 2026 ficam fora das condições de regrasTransicao (tratadas parcialmente em Formal.CenariosReforma). |

## lc214-art344-est

- **Fonte:** [`federal/br-federal-lei-complementar-2025-01-16-214.md` (L5417)](../federal/br-federal-lei-complementar-2025-01-16-214.md#L5417) — art. 344, caput
- **Força normativa:** `estrita`
- **AST `Cond`:** `tributo = ibs_estadual e ano >= 2027 e ano <= 2028`

| Tradução mecânica do AST `Cond` (português controlado) | Trecho oficial literal no acervo |
|---|---|
| Se o tributo é igual a IBS estadual e o ano do fato gerador é maior ou igual a 2027 e o ano do fato gerador é menor ou igual a 2028, então aplica-se alíquota fixa de 0,05% (5 centésimos de ponto percentual). | Art. 344\. Em relação aos fatos geradores ocorridos de 1º de janeiro de 2027 a 31 de dezembro de 2028, o IBS será cobrado à alíquota estadual de 0,05% (cinco centésimos por cento) e à alíquota municipal de 0,05% (cinco centésimos por cento). |

### Cláusulas do dispositivo deixadas de fora do modelo

| Trecho / cláusula fora do modelo | Motivo |
|---|---|
| e à alíquota municipal de 0,05% (cinco centésimos por cento) | Modelada separadamente na regra lc214-art344-mun, porque cada regra em regrasTransicao decide um tributo por vez. |
| Em relação aos fatos geradores ocorridos de 1º de janeiro de 2027 a 31 de dezembro de 2028 (granularidade por data do fato gerador) | FatoTransicao representa apenas o ano civil inteiro (2027 <= ano <= 2028), sem modelar data exata nem critérios de ocorrência do fato gerador. |
| LC 214, art. 344, parágrafo único, I (aplicação com a respectiva redução nas operações sujeitas a alíquota reduzida em regimes diferenciados) | Regimes diferenciados e percentuais de redução não existem em FatoTransicao. |
| LC 214, art. 344, parágrafo único, II e III (bases de cálculo dos regimes específicos e incidência sobre o valor da operação para combustíveis dos arts. 172 a 180) | Base de cálculo e momento de incidência estão fora do modelo de alíquota nominal em regrasTransicao. |

## lc214-art344-mun

- **Fonte:** [`federal/br-federal-lei-complementar-2025-01-16-214.md` (L5417)](../federal/br-federal-lei-complementar-2025-01-16-214.md#L5417) — art. 344, caput
- **Força normativa:** `estrita`
- **AST `Cond`:** `tributo = ibs_municipal e ano >= 2027 e ano <= 2028`

| Tradução mecânica do AST `Cond` (português controlado) | Trecho oficial literal no acervo |
|---|---|
| Se o tributo é igual a IBS municipal e o ano do fato gerador é maior ou igual a 2027 e o ano do fato gerador é menor ou igual a 2028, então aplica-se alíquota fixa de 0,05% (5 centésimos de ponto percentual). | Art. 344\. Em relação aos fatos geradores ocorridos de 1º de janeiro de 2027 a 31 de dezembro de 2028, o IBS será cobrado à alíquota estadual de 0,05% (cinco centésimos por cento) e à alíquota municipal de 0,05% (cinco centésimos por cento). |

### Cláusulas do dispositivo deixadas de fora do modelo

| Trecho / cláusula fora do modelo | Motivo |
|---|---|
| à alíquota estadual de 0,05% (cinco centésimos por cento) | Modelada separadamente na regra lc214-art344-est, porque cada regra em regrasTransicao decide um tributo por vez. |
| Em relação aos fatos geradores ocorridos de 1º de janeiro de 2027 a 31 de dezembro de 2028 (granularidade por data do fato gerador) | FatoTransicao representa apenas o ano civil inteiro (2027 <= ano <= 2028), sem modelar data exata nem critérios de ocorrência do fato gerador. |
| LC 214, art. 344, parágrafo único, I (aplicação com a respectiva redução nas operações sujeitas a alíquota reduzida em regimes diferenciados) | Regimes diferenciados e percentuais de redução não existem em FatoTransicao. |
| LC 214, art. 344, parágrafo único, II e III (bases de cálculo dos regimes específicos e incidência sobre o valor da operação para combustíveis dos arts. 172 a 180) | Base de cálculo e momento de incidência estão fora do modelo de alíquota nominal em regrasTransicao. |

## lc214-art346

- **Fonte:** [`federal/br-federal-lei-complementar-2025-01-16-214.md` (L5437)](../federal/br-federal-lei-complementar-2025-01-16-214.md#L5437) — art. 346
- **Força normativa:** `estrita`
- **AST `Cond`:** `tributo = cbs e ano = 2026`

| Tradução mecânica do AST `Cond` (português controlado) | Trecho oficial literal no acervo |
|---|---|
| Se o tributo é igual a CBS e o ano do fato gerador é igual a 2026, então aplica-se alíquota fixa de 0,9% (90 centésimos de ponto percentual). | Art. 346\. Em relação aos fatos geradores ocorridos de 1º de janeiro a 31 de dezembro de 2026, a CBS será cobrada mediante aplicação da alíquota de 0,9% (nove décimos por cento). |

### Cláusulas do dispositivo deixadas de fora do modelo

| Trecho / cláusula fora do modelo | Motivo |
|---|---|
| Em relação aos fatos geradores ocorridos de 1º de janeiro a 31 de dezembro de 2026 (granularidade por data do fato gerador) | FatoTransicao representa apenas o ano civil inteiro (ano = 2026), sem modelar data exata nem critérios de ocorrência do fato gerador. |
| LC 214, art. 348 (compensação com PIS/Cofins, ressarcimento, dispensa de recolhimento e exclusão do Simples Nacional e de combustíveis em 2026) | Disposições comuns de 2026 ficam fora das condições de regrasTransicao (tratadas parcialmente em Formal.CenariosReforma). |

## lc214-art347

- **Fonte:** [`federal/br-federal-lei-complementar-2025-01-16-214.md` (L5439)](../federal/br-federal-lei-complementar-2025-01-16-214.md#L5439) — art. 347, caput
- **Força normativa:** `estrita`
- **AST `Cond`:** `tributo = cbs e ano >= 2027 e ano <= 2028 e nao (combustivel_regime_especifico = verdadeiro)`

| Tradução mecânica do AST `Cond` (português controlado) | Trecho oficial literal no acervo |
|---|---|
| Se o tributo é igual a CBS e o ano do fato gerador é maior ou igual a 2027 e o ano do fato gerador é menor ou igual a 2028 e não (a operação envolve combustível sujeito ao regime específico (LC 214, arts. 172 a 180) é igual a verdadeiro), então aplica-se alíquota de referência reduzida em 0,1 ponto percentual (10 centésimos de ponto percentual). | Art. 347\. Em relação aos fatos geradores ocorridos de 1º de janeiro de 2027 a 31 de dezembro de 2028, a alíquota da CBS será aquela fixada nos termos do inciso I do caput e dos §§ 2º e 3º, todos do art. 14, reduzida em 0,1 (um décimo) ponto percentual, exceto em relação aos combustíveis sujeitos ao regime específico de que tratam os arts. 172 a 180 desta Lei Complementar. |

### Cláusulas do dispositivo deixadas de fora do modelo

| Trecho / cláusula fora do modelo | Motivo |
|---|---|
| Em relação aos fatos geradores ocorridos de 1º de janeiro de 2027 a 31 de dezembro de 2028 (granularidade por data do fato gerador) | FatoTransicao representa apenas o ano civil inteiro (2027 <= ano <= 2028), sem modelar data exata nem critérios de ocorrência do fato gerador. |
| aquela fixada nos termos do inciso I do caput e dos §§ 2º e 3º, todos do art. 14 | O modelo representa a base por Aliquota.referenciaMenos 10 sem modelar o rito do art. 14 para fixação da alíquota padrão da União. |
| LC 214, art. 347, § 1º, I e II (redução proporcional em operações sujeitas a alíquota reduzida em regimes diferenciados e aplicação em regimes específicos observadas as bases de cálculo) | Regimes diferenciados, redução proporcional e bases de cálculo específicas não existem em FatoTransicao. |
| LC 214, art. 347, § 2º (dedução do IBS recolhido nos termos do art. 344, parágrafo único, III, do montante da CBS a recolher nos combustíveis dos arts. 172 a 180) | Regra de dedução do valor a recolher fora do modelo de alíquota nominal em regrasTransicao. |
