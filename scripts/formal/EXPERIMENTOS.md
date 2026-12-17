# Experimentos e pilotos do verificador

> **Experimental.** Nada nesta página faz parte do verificador principal descrito em
> [`README.md`](README.md). A varredura do acervo, os achados em JSONL, o conjunto
> dourado e a revalidação com cvc5 não dependem de nenhum item daqui. Cada seção
> diz o que prova e o que não prova.

O que não reintroduzir entre as camadas: [`AGENTS.md`](../../AGENTS.md).

## Provas Kani do núcleo puro (`src/nucleo.rs`)

As funções provadas são as mesmas que a varredura usa para datas, intervalos de
vigência, algarismos romanos, formatação em reais e condições/faixas
(`src/condicoes.rs`). As provas cobrem só essa aritmética, para todo valor do
domínio declarado:

- conversão de data civil para dias desde 1970-01-01 e conversão inversa (algoritmo de Howard Hinnant);
- validade de datas do calendário gregoriano, inclusive bissextos, e continuidade na virada de mês e de ano;
- soma de meses (Lei 810/1949), vacatio em dias e intervalos semiabertos de vigência (`em_intervalo_half_open`);
- conjunção de limites (`mais_restritivo` / `satisfaz`), vacuidade (`intervalo_vazio`), interseção (`intervalo_intersecao`) e lacuna (`intervalo_buraco`) de intervalos inteiros;
- conversão canônica de romanos (1 a 3999), escala em centésimos sem overflow (`escalar_centimos`) e formatação em reais e decimais (`formatar_reais`, `formatar_decimal_br`).

```sh
cargo kani --manifest-path scripts/formal/Cargo.toml
```

A divisão euclidiana de `nucleo-legal/` (reescrita com `/` e `%` para o Aeneas)
é comparada com `i64::div_euclid`/`rem_euclid` em duas famílias de harnesses:

- `divisao_euclidiana_divisor_{7,12,400}`: todo `a: i64`, um divisor constante
  literal por harness — os três divisores que o núcleo usa (`dia_semana`,
  `somar_meses`, `dias`). A comparação com a biblioteca padrão envolve
  quatro redes de divisão de 64 bits por harness e o bitblasting domina o
  custo mesmo com divisor constante: com CaDiCaL a harness do divisor 7 não
  fecha em 5 min; com Kissat as três fecham — medido na auditoria completa
  das harnesses (Kani 0.68.0 / CBMC 6.11.0): 12 em ~36s, 7 em ~6min04s e
  400 em ~10min11s. Por isso as harnesses de divisão usam
  `#[kani::solver(kissat)]` (as demais seguem em CaDiCaL).
- `divisao_euclidiana_divisor_arbitrario_faixa`: divisor arbitrário, com
  cobertura explicitamente limitada — `a` em `-4096..=4096` e `b` em
  `-1024..=1024` com `b != 0` (~2min19s com Kissat na auditoria completa;
  ~3min em CaDiCaL nas medições preliminares). O par único em que a biblioteca padrão entra em pânico
  (`i64::MIN / -1`) está fora da faixa. Com dividendo em `i64` integral e
  divisor simbólico — mesmo restrito a `-1024..=1024` ou ao conjunto
  `{7, 12, 400}` — nenhuma configuração fecha em tempo útil: 20+ min sem
  resultado no CaDiCaL.

Na auditoria completa de `origin/main` (`db65184581`), todas as 21 harnesses
fecharam sem falhas (~26min28s somando os tempos de verificação, com destaque
para `divisao_euclidiana_divisor_400` em 611s, `divisao_euclidiana_divisor_7`
em 364s, `romano_ida_e_volta` em 202s, `divisao_euclidiana_divisor_arbitrario_faixa`
em 139s e `soma_de_meses_e_monotona_e_valida` em 104s; as 16 demais fecharam
abaixo de 37s cada). As 3 harnesses adicionadas para `escalar_centimos` e
`formatar_decimal_br` também fecharam sem falhas, totalizando 24 harnesses
verificadas, com domínios e propriedades declarados abaixo:

- `escalar_centimos_constantes_exato` (~131s): `inteiro: i64` e `centimos: i64`
  irrestritos (inclusive verificando rejeição fora de `0..=99`) para as cinco
  escalas constantes usadas pelo parser (`1`, `1_000`, `1_000_000`,
  `1_000_000_000`, `1_000_000_000_000`), provando equivalência com aritmética
  em `i128` e detecção de overflow.
- `decimal_br_sem_milhar` (~21s): `-99_999..=99_999` centésimos, verificando
  ausência de `.` e reconstrução numérica exata (sinal e centésimos).
- `decimal_br_com_milhar` (~41s): `100_000..=999_999` centésimos em valor
  absoluto (um único grupo de milhar), verificando presença de `.` e
  reconstrução numérica exata (não cobre múltiplos grupos de milhar, a
  posição exata de múltiplos separadores nem extremos de `i64`).

Além dessas 24 harnesses de `src/nucleo.rs`, o piloto de prazos processuais em
`scripts/formal/prazos/src/*.rs` adiciona **4 harnesses** (`de_dias_ida_e_volta`,
`dias_de_dias_ida_e_volta`, `pascoa_gregoriana_valida_e_domingo` e
`intervalo_anual_contem_extremos`), totalizando **28 harnesses `kani`** em
[`NIVEIS.md`](../../NIVEIS.md) (detalhes em [`prazos/README.md`](prazos/README.md)).

A prova sem restrição de faixa — todo `a: i64` e todo `b > 0` — é a de
`lean-aeneas/Refinamento.lean` (`div_euclid_spec`/`rem_euclid_spec`); as
harnesses Kani ligam essa prova à semântica da biblioteca padrão do Rust nos
pontos em que o verificador depende dela.

## Refinamento Rust → Lean com Aeneas (`lean-aeneas/`)

O calendário e a vigência que a varredura executa ficam na crate
[`nucleo-legal/`](nucleo-legal/src/lib.rs) (`no_std`, só inteiros, `Option` e
tuplas), reexportada por `src/nucleo.rs`. O
[Charon](https://github.com/AeneasVerif/charon) extrai o MIR dessa crate e o
[Aeneas](https://github.com/AeneasVerif/aeneas) a traduz para Lean puro
([`lean-aeneas/NucleoLegal.lean`](lean-aeneas/NucleoLegal.lean), gerado por
[`lean-aeneas/gerar.py`](lean-aeneas/gerar.py)): cada função vira uma função no
monad `Result`, em que overflow, divisão por zero e cast fora de faixa são falha.

[`lean-aeneas/Refinamento.lean`](lean-aeneas/Refinamento.lean) prova, para todas
as entradas que satisfazem as hipóteses, que cada função Rust termina sem
pânico e devolve exatamente o valor da definição escrita à mão em `lean/`.
Os modelos Lean usam essas definições como calendário; com o refinamento, o
que eles provam passa a valer para o código que a varredura e o núcleo de prazos do CPC executam.
Ao todo, `Refinamento.lean` concentra **52** teoremas e lemas auxiliares em nível
`kernel-lean+aeneas` em [`NIVEIS.md`](../../NIVEIS.md), cobrindo o núcleo de
vigência/intervalos (`Formal.Nucleo`/`Formal.Lindb`) e **6/6 teoremas fechados**
para o núcleo de prazos do CPC (`de_dias_spec`, `pascoa_dias_spec` +
`pascoa_dias_domingo`, `avancar_uteis_spec`, `vencimento_uteis_cpc_spec`,
`vencimento_corridos_prorrogado_spec`, `regra_aplica_em_spec`, além de auxiliares).

| Teorema | Rust | Igual a | Hipóteses |
|---|---|---|---|
| `div_euclid_spec`, `rem_euclid_spec` | `div_euclid`, `rem_euclid` | `Int.ediv`, `Int.emod` | divisor positivo; qualquer `i64` |
| `bissexto_spec`, `dias_no_mes_spec` | `bissexto`, `dias_no_mes` | `Formal.Nucleo.bissexto`, `diasNoMes` | qualquer `u32` |
| `dias_spec` | `dias` | `Formal.Nucleo.diasNucleo` | mês em 1..12, dia em 1..31, \|ano\| ≤ 2⁴⁰ |
| `somar_meses_spec` | `somar_meses` | `Formal.Nucleo.somarMesesLei810` | mês em 1..12, ano em 0..2³⁰, \|meses\| ≤ 2³⁰, ano de chegada ≥ 0 |
| `vacatio_dias_spec` | `vacatio_dias` | `Formal.Lindb.inicioVigenciaVacatio` | soma cabe em `i64` |
| `em_intervalo_half_open_versaoVigenteEm` | `em_intervalo_half_open` | `Formal.Nucleo.versaoVigenteEm` | versão já publicada na data da consulta |
| `de_dias_spec`, `pascoa_dias_spec`, `pascoa_dias_domingo`, `regra_aplica_em_spec`, `avancar_uteis_spec`, `vencimento_uteis_cpc_spec`, `vencimento_corridos_prorrogado_spec` | `de_dias`, `pascoa_dias`, `regra_aplica_em`, `avancar_uteis_lista`, `vencimento_uteis_cpc_lista`, `vencimento_corridos_prorrogado_lista` | `Formal.Prazos.*` (`deDias`, `pascoaDias`, `regraAplicaEm`, `avancarUteis`, `vencimentoUteisCpc`, `vencimentoCorridosProrrogado`) | faixas sem overflow declaradas em `Refinamento.lean` (Páscoa em `1583..=4099`) |

Teoremas jurídicos transportados para o Rust:

- `vacatio_dias_lc95_art8par1` e `vacatio_dias_lindb_art1_padrao`: `vacatio_dias`
  (usada em `src/vigencia.rs`) dá o início de vigência da LC 95/1998, art. 8º,
  § 1º, e, com 45 dias, o da LINDB, art. 1º;
- `somar_meses_segue_lei810_nao_art183par3`: a partir de 31/01/2025, somar um
  mês dá 01/03/2025 no Rust, a regra da Lei 810/1949, e não 28/02/2025, a do
  art. 183, § 3º, da Lei 14.133/2021.

O que a prova mostrou sobre o Rust: a hipótese de ano de chegada não negativo
em `somar_meses_spec` não é folga. O Rust converte o ano com `as u32`, que dá a
volta em anos negativos, e então `bissexto` deixa de coincidir com o modelo (no
ano -100 o Rust trata fevereiro como de 29 dias). Os anos do acervo ficam
fora desse caso, que o lint `cast_sign_loss` registra em `nucleo-legal/`.

O que não fica provado: a fidelidade dos modelos de `lean/` ao texto da lei;
o Charon, o Aeneas, o `rustc` e o LLVM; `civil`, `iso`, romanos, reais e os
intervalos de condições (`mais_restritivo`, `intervalo_*`), que continuam em
`src/nucleo.rs` sob as provas Kani, nem as regras específicas de códigos em
`prazos/src/regras.rs` e `prazos/src/regimes_corridos.rs` (`Formal.PrazosCodigos`),
que permanecem abertas em Aeneas (nível `teste`). Os intervalos de condições já têm prova
Kani para todo `i64`, e não foram refeitos em Lean.
`#auditar_axiomas_refinamento` falha o `lake build` se algum teorema do
arquivo depender de axioma além de `propext`, `Quot.sound` e `Classical.choice`.

```sh
# binários charon e aeneas do release cuja revisão está em lean-aeneas/lakefile.toml
AENEAS_DIR=/caminho/do/release python3 scripts/formal/lean-aeneas/gerar.py --conferir
cd scripts/formal/lean-aeneas && lake exe cache get && lake build
```

## Lean: o que é e o que prova

Os módulos em `lean/` são modelos escritos à mão, com assistência de LLM, a
partir de trechos de leis do acervo. O kernel Lean prova consequências do
modelo; se o modelo diz o mesmo que a lei depende de revisão humana. Não rodam
sobre o acervo e não alimentam a varredura. Nenhum teorema usa `sorry` ou
`native_decide`, e nenhum importa saída do Rust ou de LLM; os axiomas de cada
teorema são impressos por `#auditar_axiomas` (`Formal/Auditoria.lean`) no
`lake build`.

Como o modelo está organizado (`Formal/Nucleo.lean`):

- cada regra é codificada literalmente (`Regra`, com `Fonte` = arquivo e linhas no acervo) e separada da avaliação (`aplicar`);
- o resultado (`Juizo`) distingue lacuna (`.vazio`), resposta única (`.unico`), regras que concordam (`.confluencia`) e regras que discordam (`.conflito`); um conflito nunca é resolvido pela ordem da lista;
- escolha doutrinária só entra como `Politica` nomeada e ligada a uma `Fonte`; `politicaNeutra` não escolhe nada e expõe lacunas e conflitos, e teoremas de sensibilidade mostram onde duas políticas divergem;
- parâmetros com data registram publicação, início de vigência, início de efeitos e fim (`VersaoParametro`), consultados pela data do fato e pela data da consulta;
- o calendário (`avancarDiasUteis`, `somarMesesArt183Par3`, `somarMesesLei810`) é o mesmo para todos os módulos.

```sh
cd scripts/formal/lean && lake build
python3 scripts/formal/verificar_ponte_lean.py
python3 scripts/formal/testes/test_cenarios_reforma.py
```

## Teoremas por módulo

Toda frase abaixo vale **no modelo escrito à mão**; a ressalva de fidelidade
acima se aplica a cada linha.

### `Formal/Nucleo.lean`

| Teorema | O que o modelo afirma | Dispositivo |
|---|---|---|
| `aplicar_conflito_se_valores_distintos`, `aplicar_conflito_tem_par_distinto` | duas regras aplicáveis com conclusões distintas dão `.conflito` com as duas fontes, em qualquer ordem | motor genérico |
| `operacional_invariancia_entre_politicas_sem_indeterminacao`, `operacional_politica_neutra_expoe_indeterminacao` | nenhuma política altera `.unico` ou `.confluencia`; `politicaNeutra` não decide lacuna nem conflito | motor genérico |
| `versao_invisivel_antes_publicacao`, `versao_inaplicavel_antes_efeitos`, `versao_inaplicavel_a_partir_termino` | um parâmetro não é visível antes de publicado nem aplicável fora da janela de efeitos | motor genérico |
| `avancarDiasUteis_estritamente_crescente` e afins | contagem de dias úteis é monótona | calendário |
| `divergencia_contagem_meses_lei810_vs_art183par3` | contar meses pela Lei 14.133 (último dia do mês) e pela Lei 810 (primeiro dia seguinte) dá datas diferentes | Lei 14.133, art. 183, § 3º; Lei 810/1949, art. 3º |

### `Formal/Parametros14133.lean`

| Teorema | O que o modelo afirma | Dispositivo |
|---|---|---|
| `cadeia_art182_sem_lacuna_nem_conflito_2021_2026` | no modelo, a série de decretos de atualização cobre 2021–2026 sem lacuna nem sobreposição | Lei 14.133, art. 182; Decretos 10.922/2021 a 12.807/2025 |
| `virada_2025_2026_e_bitemporalidade_decreto_12807` | para fato em 2026-01-01, consulta antes da publicação do Decreto 12.807 não acha valor; depois, acha | Decreto 12.807/2025 |
| `arredondamento_ipcae_quebra_proporcao_2_para_1` | os valores publicados em centavos deixaram de ter a proporção 2:1 entre art. 75, I e II | Lei 14.133, art. 75; Decretos 12.343/2024 e 12.807/2025 |
| `metade_art75II_decreto_12807_impar_em_centavos` | o valor do art. 75, II é ímpar em centavos, então "metade" dá meio centavo | LC 238/2026; Decreto 12.807/2025 |
| `lc238_2026_vigente_sem_efeitos_em_2026`, `descompasso_temporal_lc238_2027_vs_2028` | a LC 238 vigora em 2026 sem efeitos; o teto do art. 48, I muda em 2027 e o do MEI só em 2028 | LC 238/2026, art. 10 |

### `Formal/Licitacoes.lean`

| Teorema | O que o modelo afirma | Dispositivo |
|---|---|---|
| `art55_cobertura_total_sem_lacuna`, `art55_univoco_para_pregao_leilao_concurso` | toda licitação admitida no modelo recebe prazo; pregão, leilão e concurso recebem um só | Lei 14.133, arts. 28–46 e 55 |
| `art55_conflito_*`, `art55_refuta_unicidade_em_concorrencia`, `art55_classificacao_exaustiva_conflitos` | algumas combinações admitidas disparam duas cláusulas do art. 55 com prazos diferentes; a lista é exaustiva no modelo | Lei 14.133, art. 55, I a IV |
| `art55_confluencia_incIId_incIV_sem_conflito` | onde duas cláusulas disparam com o mesmo prazo, o modelo dá confluência, não conflito | Lei 14.133, art. 55, II, d, e IV |
| `art55par2_sus_preserva_impugnacao_art164` | mesmo com a redução do § 2º, todo prazo fica acima do corte de impugnação | Lei 14.133, arts. 55, § 2º, e 164 |
| `art55_nucleo_conflito_equiv_prazosDistintos`, `art55_politicas_concordam_sem_conflito`, `art55_sensibilidade_politicas_divergencia_exata`, `art55_testemunha_divergencia_politicas_e_calendario_art183` | o conflito no motor equivale a haver prazos distintos; duas políticas doutrinárias só divergem nesses casos; o calendário de abertura e impugnação é calculado quando o prazo é único | Lei 14.133, arts. 55, 164 e 183 |
| `art156_toda_infracao_tem_sancao_e_restritivas_exclusivas`, `art156_refutacao_conflito_fronteira_36_meses`, `art156_ato_infracao_grave_exige_ritos_e_competencia` | no modelo, toda infração tem sanção, impedimento e inidoneidade não se sobrepõem, e sanção grave exige rito e competência | Lei 14.133, arts. 155, 156 e 158 |
| `art156par2_lacuna_escalonamento_inexecucao_parcial`, `arts157_158_lacuna_defesa_advertencia_vs_arts166_167` | a infração do art. 155, I só admite multa como sanção mais grave, e os arts. 157–158 não preveem defesa para advertência | Lei 14.133, arts. 155–158, 166 e 167 |
| `art163iii_impossibilidade_reabilitacao_antecipada_piso`, `art163iii_reabilitacao_antecipada_possivel_acima_piso` | no modelo, reabilitar antes do fim da sanção é impossível no piso e possível acima dele | Lei 14.133, art. 163, III |
| `art156par3_multa_factibilidade_e_limiar_centavos` | a faixa de multa só tem valor inteiro em centavos para contratos a partir de alguns centavos (efeito da discretização, não da lei) | Lei 14.133, art. 156, § 3º |

### `Formal/DispensaMEEPP.lean`

| Teorema | O que o modelo afirma | Dispositivo |
|---|---|---|
| `fronteira_estrita_art75I_vs_art48I_lc238` | o valor exato do teto do art. 75, I não é dispensável ("inferior a"), mas entra na licitação exclusiva do art. 48, I ("até") | Lei 14.133, art. 75, I; LC 123, art. 48, I (redação da LC 238) |
| `colisao_deontica_art48I_vs_art48IV_lc238` | o art. 48, I ("deverá") e o IV ("poderá") se aplicam ao mesmo item e dão `.conflito` | LC 123, art. 48, I e IV (redação da LC 238) |
| `sensibilidade_meio_centavo_art48IV_decreto12807`, `sensibilidade_politicas_art48_concordam_acima_teto_mei` | truncar ou arredondar o meio centavo muda o resultado num valor; acima do teto do MEI as políticas concordam | LC 123, art. 48; Decreto 12.807/2025 |
| `assimetria_art4par1_item_vs_licitacao_e_plurianual_art4par3` | o limite do art. 4º, § 1º, é aferido por item em bens e serviços e pela licitação em obras; contratos plurianuais são anualizados | Lei 14.133, art. 4º |
| `empate_ficto_pregao_implica_geral_e_testemunha_divergencia` | o empate ficto do pregão implica o das demais modalidades | LC 123, art. 44 |
| `art75_consorcio_dobra_teto_e_par7_escapa_somatorio` | consórcios dobram o teto; o § 7º fica fora do somatório anual | Lei 14.133, art. 75, §§ 2º e 7º |
| `art49IV_remissao_congelada_lei8666_sensibilidade_art189` | a remissão literal à Lei 8.666 deixa lacuna no modelo; só uma política que invoca o art. 189 a preenche | LC 123, art. 49, IV; Lei 14.133, arts. 189 e 193 |

### `Formal/ReformaTributaria.lean`

| Teorema | O que o modelo afirma | Dispositivo |
|---|---|---|
| `transicao_2026_2028_ec132_e_lc214_confluem` | fora dos combustíveis do regime específico, ADCT e LC 214 dão as mesmas alíquotas em 2026–2028; em 2026 não há IBS municipal | ADCT, arts. 125 e 127; LC 214, arts. 343–347 |
| `transicao_cbs_combustivel_2027_2028_so_adct127` | para combustíveis do regime específico, a redução da CBS em 2027–2028 só tem fonte no ADCT; o modelo não julga constitucionalidade | ADCT, art. 127; LC 214, art. 347 |
| `transicao_vazia_fora_2026_2028`, `reducao_vazia_fora_2029_2032` | fora das janelas, nenhuma regra de transição dispara | ADCT, arts. 125–128 |
| `reducao_icms_iss_2029_2032_adct128_e_lc214_confluem` | "9/10 das alíquotas" e "reduzidas em 10%" dão os mesmos percentuais em 2029–2032 | ADCT, art. 128; LC 214, arts. 501 e 508 |
| `soma_ibs_cbs_2026_um_por_cento` | em 2026, IBS estadual (0,1%) + CBS (0,9%) somam 1,0% | ADCT, art. 125; LC 214, arts. 343 e 346 |
| `soma_ibs_cbs_2027_2028_neutra` | fora dos combustíveis do regime específico, em 2027–2028 IBS estadual + IBS municipal + CBS somam a alíquota de referência | ADCT, art. 127; LC 214, arts. 344 e 347 |

Os defeitos textuais da LC 214 no dourado (`data-impossivel:146`,
`interna-deslocada:91`, `citacao-data:180`) ficam com o Rust e o dourado, não
com o Lean.

### `Formal/Lindb.lean`

| Teorema | O que o modelo afirma | Dispositivo |
|---|---|---|
| `vigencia_lc95_art8par1` | contar o dia da publicação e o último dia e começar no dia seguinte dá vigência em publicação + prazo, em dias corridos | LC 95/1998, art. 8º, § 1º |
| `lindb_art1_padrao_45` | aplicada por analogia a regra da LC 95, os 45 dias da LINDB dão vigência em publicação + 45 | LINDB, art. 1º, caput |
| `lindb_art1par3_republicacao_reinicia`, `lindb_art1par4_republicacao_na_vigencia_nao_reinicia` | republicar antes da vigência reinicia o prazo; republicar já na vigência não reinicia (o § 4º, correção como lei nova, fica fora do modelo de prazo) | LINDB, art. 1º, §§ 3º e 4º |
| `exemplo_vacatio_lei13964` | a Lei 13.964/2019, publicada em 24/12/2019 com 30 dias de vacatio, vigora a partir de 23/1/2020 | Lei 13.964/2019; LC 95/1998, art. 8º, § 1º |
| `lindb_art2par3_sem_repristinacao_automatica`, `lindb_art2par3_repristinacao_expressa` | lei revogada só volta a vigorar com restauração expressa | LINDB, art. 2º, § 3º |
| `divergencia_lindb_vs_repristinacao_automatica` | na cadeia A ← B ← C sem cláusula expressa, a LINDB mantém A fora de vigor, e a semântica ingênua de repristinação automática a declararia vigente | LINDB, art. 2º, § 3º |
| `lindb_art2par2_disposicao_a_par_nao_revoga` | disposição geral ou especial a par das existentes não muda a vigência da anterior | LINDB, art. 2º, § 2º |

### `Formal/CenariosReforma.lean`

| Teorema | O que o modelo afirma | Dispositivo |
|---|---|---|
| `tabela_transicao_fecha_todo_ano`, `tabela_transicao_nunca_conflita` | `aplicar regrasTransicao` fecha 2026–2028 em `.unico`/`.confluencia` (IBS municipal `.vazio` em 2026; `.vazio` fora da janela) e nunca dá `.conflito` | ADCT, arts. 125 e 127; LC 214, arts. 343–347 |
| `cenario_rejeita_fora_do_escopo` | o avaliador recusa (`.error`, sem gerar números) Simples em 2027, combustíveis em regime específico, produto com industrialização incentivada na ZFM e `r_CBS < 10` bps | LC 214, arts. 347, 348, III, "b", e 454; ADCT, art. 126, III, "a" |
| `ano_teste_2026_neutro_apos_dispensa_ou_compensacao` | sob dispensa em 2026 ou `PIS/Cofins ≥ 1,00%` (compensação obrigatória no mesmo período), a carga efetiva no modelo fica em `PIS/Cofins + IPI` (vale por construção sob essa hipótese; não assume compensação/ressarcimento facultativos do art. 348, II nem fluxo de caixa) | ADCT, art. 125, §§ 1º e 4º; LC 214, art. 348, I e §§ 1º–2º |
| `cenario_empresa_nova_ibs_cbs_2026_vs_2027_universal`, `cenario_empresa_nova_carga_efetiva_2026_vs_2027_universal` | fora do Simples, combustíveis e produto com industrialização incentivada na ZFM (e sob dispensa ou `PIS/Cofins ≥ 1,00%` em 2026), em 2027 PIS/Cofins é extinto, IPI zera e IBS+CBS fecha em `r_CBS` (`r_CBS ≥ 10` bps); a alíquota efetiva acompanha `r_CBS` vs `PIS/Cofins + IPI` e a diferença em centavos é estrita com `receita ≥ R$ 100,00` | ADCT, arts. 125–127 e 130, I; LC 214, arts. 343–349, 542 e 544, III |
| `cenario_simples_nacional_2026_isento_ibs_cbs` | optante pelo Simples Nacional (fora de combustíveis) tem IBS/CBS zerado em 2026 e 2027 recusado (`.error`) | LC 214, art. 348, III, "c" |

`lean/CenariosMain.lean` gera [`results/cenarios-reforma.json`](../../results/cenarios-reforma.json)
via `(cd scripts/formal/lean && lake exe --quiet cenarios) > results/cenarios-reforma.json`
com exemplos ilustrativos marcados como `"exemplo": true` e parâmetros externos
não fixados na EC 132/LC 214 (`r_CBS`, `PIS/Cofins`, `IPI`);
[`testes/test_cenarios_reforma.py`](testes/test_cenarios_reforma.py) apenas
executa o binário Lean e compara byte a byte com o JSON versionado, sem
reimplementar nenhuma alíquota ou regra legal em Python ou Rust.

### `Formal/Esferas.lean`

| Teorema | O que o modelo afirma | Dispositivo |
|---|---|---|
| `cf_art24_par3_plena_sem_federal_no_topico` | sem norma geral federal ativa no tópico e atendidas as peculiaridades, a lei estadual plena é eficaz | CF/88, art. 24, § 3º |
| `cf_art24_par4_suspensao_no_contrario` | lei federal de normas gerais superveniente e contrária suspende apenas a lei estadual plena no tópico contrário; tópico sem federal ativa permanece eficaz | CF/88, art. 24, § 4º |
| `cf_art24_par2_coexistencia_suplementar` | lei federal de normas gerais e lei estadual suplementar compatível coexistem como eficazes | CF/88, art. 24, § 2º |
| `cf_art22_privativa_e_delegacao_lc` | em matéria privativa da União, lei estadual só é eficaz com delegação por LC; municipal e distrital são ineficazes | CF/88, art. 22, caput e p.ú. |
| `cf_art30_II_suplementar_municipal_cede_a_superior_contraria` | lei municipal suplementar é ineficaz quando não couber ou quando há lei superior eficaz e contrária no mesmo tópico | CF/88, art. 30, II |
| `cf_art25_par1_art32_par1_residual_estado_e_df` | em matéria residual, Estados e DF são eficazes se e somente se a competência não lhes for vedada | CF/88, art. 25, § 1º; art. 32, § 1º |
| `cf_art23_comum_nao_altera_competencia_legislativa` | para qualquer conjunto de leis, alternar `comumArt23` não altera `eficaciaEm` (o modelo assume ortogonalidade) | CF/88, art. 23, caput |
| `exemplo_ilustrativo_suspensao_parcial_art24_par4` | exemplo ilustrativo (`decide`): suspensão parcial da lei estadual plena no tópico contrário | CF/88, art. 24, § 4º |

### `Formal/Prioridade.lean`

| Teorema | O que o modelo afirma | Dispositivo |
|---|---|---|
| `excecoesAciclicas_implica_irreflexivas`, `excecoesAciclicas_de_rank`, `aplicarComPrioridade_nil`, `aplicarComPrioridade_eq_aplicar_sem_excecao_aplicavel`, `aplicarComPrioridade_nao_cria_lacuna_de_rank`, `aplicarComPrioridade_preserva_conflito_sem_prioridade`, `aplicarComPrioridade_resolve_com_conclusao_unica`, `aplicarComPrioridade_resolve_par_geral_excecao` | `ExcecaoDe` exige `fundamento : Fonte` oficial; sem exceção aplicável, `aplicarComPrioridade` coincide com `aplicar`; hierarquia acíclica não cria lacuna; conflitos sem prioridade declarada continuam `Juizo.conflito` | motor genérico |
| `reforma_regras_existentes_sem_conflito_no_dominio`, `reforma_lc214_art347_isolado_resolvido_por_excecao`, `reforma_tensao_adct127_vs_lc214_art347_combustiveis_explicita` | na LC 214 isolada, a exceção de combustíveis (art. 347, caput) derrota a regra geral; ao combinar com o ADCT art. 127, p.ú., o conflito em `(cbs, 2027/2028, combustivel = true)` permanece explícito sem prioridade inventada | ADCT, art. 127, p.ú.; LC 214, art. 347, caput |
| `licitacoes_art55_conflitos_sem_prioridade_exaustivos`, `licitacoes_art55_par1_excecao_resolve_sem_conflito` | o art. 55 preserva os 7 pontos admissíveis de conflito sem prioridade legal declarada; no art. 55, § 1º, a exceção de modificação sem comprometimento resolve o conflito | Lei 14.133, art. 55, I–IV e § 1º |
| `dispensa_art48_lc238_conflitos_sem_prioridade_exatos`, `dispensa_art49_IV_cadeia_excecao_sem_conflito` | no art. 48 pós-LC 238, nos seis valores representativos de `dominioValoresArt48`, os valores até o teto do MEI permanecem em conflito explícito; a cadeia de três níveis do art. 48, I → art. 49, IV → art. 49, IV parte final fecha sem conflito | LC 123, arts. 48, I e IV, e 49, caput e IV; LC 238, art. 8º |
| `esferas_prioridade_sem_conflito_e_coincide_eficaciaEm` | com `ExcecaoDe` ancoradas na CF/88 (arts. 22 p.ú., 24 § 4º, 25 § 1º e 30 II), o conjunto de regras federativas resolve sem conflito e coincide com `eficaciaEm` no domínio finito representativo | CF/88, arts. 22, 24, 25 § 1º, 30 e 32 § 1º |
| `lindb_vacatio_sem_conflito_e_coincide_modelo`, `lindb_vigencia_sem_conflito_e_coincide_vigenteEm` | com `ExcecaoDe` ancoradas na LINDB (art. 1º caput e § 3º; art. 2º caput e § 3º), vacatio e vigência/revogação/restauração fecham sem conflito e coincidem com os modelos de `Formal.Lindb` | LINDB, arts. 1º e 2º |
| `auditoria_prioridade_cinco_modulos` | consolida aciclicidade de todas as `ExcecaoDe` e a classificação exata de conflitos nos cinco módulos | cinco módulos jurídicos |

## Trava de ponte (`verificar_ponte_lean.py`)

Confere, contra os arquivos em `federal/`, que cada `Fonte` declarada nos
módulos aponta para arquivo e linhas existentes, que os prazos numéricos do
art. 55 e os valores em centavos das tabelas do art. 182 batem com o texto, e
que as âncoras literais da LC 123, LC 238, EC 132, LC 214 (incluindo
`CenariosReforma.lean`), LINDB, LC 95/1998, Lei 13.964/2019, CF/88 (esferas),
CPC/2015 (`Prazos.lean`) e todas as `ExcecaoDe` de `Prioridade.lean` estão onde o
modelo diz. `testes/test_ponte_lean_mutacao.py` confere que a trava falha
quando o prazo de 45 dias ou uma linha de `Fonte` em `Lindb.lean`, uma linha/rótulo de `Fonte` em `Esferas.lean`, ou uma linha/fundamento de `ExcecaoDe` em `Prioridade.lean` é alterado. A contagem de cada grupo sai na linha
`ponte texto -> Lean ok: …` do próprio script. A trava não prova que a tradução
de frases em português para predicados Lean é fiel; isso continua sendo revisão
humana, a partir das `Fonte`s declaradas em cada regra.

Ficam fora dos modelos: diálogo competitivo, inexigibilidade (art. 74),
hipóteses não valorativas de dispensa (art. 75, III–XVIII), cálculo operacional
completo de republicação e reabertura de prazos por modificação de edital
(art. 55, § 1º; apenas a relação geral/exceção entra em `Prioridade.lean`),
regulamentos infralegais, cota reservada (LC 123,
art. 48, III), programa de integridade na reabilitação, feriados locais
(parâmetro `feriado`), diferença de base entre as alíquotas da LC 214 e do
ADCT, art. 128, extinção em 2033 (ADCT, art. 129), produtos com
industrialização incentivada na ZFM (ADCT, art. 126, III, "a"; LC 214,
art. 454), regime próprio do Simples Nacional em 2027, Imposto Seletivo
(ADCT, art. 126, I, "b"), créditos da não cumulatividade, compensação/ressarcimento
facultativos (LC 214, art. 348, II) e regimes diferenciados, prazos em meses ou
anos na vacatio, efeitos de lei nova da LINDB, art. 1º, § 4º, efeitos de
declaração de inconstitucionalidade, leis complementares de cooperação
(CF/88, art. 23, p.ú.), ADI e jurisprudência do STF.

## Piloto de prazos processuais (`prazos/`, `Formal/Prazos.lean` e `Formal/PrazosCodigos.lean`)

Documentação completa, limites de garantia e mapa do que ainda falta para a
Onda 3+ em [`prazos/README.md`](prazos/README.md). Este módulo **nunca** afirma
provar que o prazo do caso concreto está certo:

- **Lean 4 (`Formal/Prazos.lean` + `Formal/PrazosCodigos.lean`, nível `kernel-lean`):**
  34 teoremas universais públicos (+ 4 lemas `private` = 38) em `Formal.Prazos` e
  81 teoremas universais públicos (+ 1 lema `private` = 82) em
  `Formal.PrazosCodigos`, totalizando **115 teoremas universais públicos**
  (120 declarações auditadas em [`NIVEIS.md`](../../NIVEIS.md)), sem `sorry`, sem
  `native_decide` e sem `decide` em caso fixo, sob axiomas `[propext, Classical.choice, Quot.sound]`,
  com **21 âncoras literais** conferidas contra `federal/` por `verificar_ponte_lean.py`
  (5 CPC prazos + 16 `PrazosCodigos`).
- **Refinamento Aeneas (`lean-aeneas/Refinamento.lean`, nível `kernel-lean+aeneas`):**
  **6/6 teoremas fechados** para o núcleo de prazos do CPC (`de_dias_spec`,
  `pascoa_dias_spec` + `pascoa_dias_domingo`, `avancar_uteis_spec`,
  `vencimento_uteis_cpc_spec`, `vencimento_corridos_prorrogado_spec`,
  `regra_aplica_em_spec`), elevando `kernel-lean+aeneas` para **52**.
  **Enunciados abertos em Aeneas:** `prazos/src/regras.rs` e
  `prazos/src/regimes_corridos.rs` (`Formal.PrazosCodigos` em Rust permanecem
  em nível `teste`).
- **Kani (`prazos/src/*.rs`, nível `kani`):** 4 harnesses de aritmética de
  datas (`de_dias_ida_e_volta`, `dias_de_dias_ida_e_volta`), Páscoa gregoriana e
  extremos de intervalo anual (total **28** harnesses `kani` em `NIVEIS.md`).
- **Testes e dados com fonte oficial (`teste` / dado com fonte, não são prova formal):**
  **264 registros** nos 4 arquivos de calendário validados por
  `validar_calendario.py --conferir` (`nacionais.json` 17; `estaduais.json` 85 —
  27/27 UFs; `municipais-capitais.json` 69 — 19/27 localidades, com 8 capitais
  pendentes e 4 parciais; `tribunais.json` 93 atos `*.jus.br` — 10/12 tribunais
  prioritários, com `TJRJ` e `TRF3` pendentes em `pendentes/tribunais.json`),
  **16 regras codificadas** em `dados/calendario/regras-codigos.json`, todas as
  **5 leis federais correlatas** incorporadas em `federal/`, 57 vetores reais
  2015–2026 conferidos Rust × Lean com 0 divergências
  (`conferir_prazos_rust_lean.py`), 31 vetores de códigos (`vetores-codigos.json`),
  720 amostras sintéticas + varredura 2015–2030, 29 testes Rust
  (`ohmyrust gate` PASS), `coletar_atos_tribunais.py` e `prazos_mcp.py`
  (biblioteca + CLI + MCP stdio + HTTP loopback `127.0.0.1`, com avisos
  automáticos de pendência).

## Piloto IRPF e extensão tributária (`Formal/Irpf.lean`, `irpf/`, `Formal/ReformaTributariaDefinitiva.lean`)

Documentação completa do benchmark diferencial IRPF em
[`benchmark/irpf/README.md`](../../benchmark/irpf/README.md) e células
discutíveis em [`benchmark/irpf/celulas-discutiveis.md`](../../benchmark/irpf/celulas-discutiveis.md).
Separação estrita entre o que é provado no kernel e o que é apenas testado:

- **Lean 4 — `Formal/Irpf.lean` (nível `kernel-lean`):** **58 teoremas
  públicos** (+ 1 lema `private` = 59 declarações auditadas em `NIVEIS.md`,
  axiomas `[propext, Classical.choice, Quot.sound]`, sem `sorry` nem
  `native_decide`) sobre tabelas anuais AC 2025 e AC 2026, tabela mensal 2026,
  deduções legais, desconto simplificado, RRA (`rra_mono_base`), reduções da
  Lei 15.270/2025 (`zero_ate_5mil_mensal`, `zero_ate_60mil_anual`,
  `salto_na_virada_dos_60mil`, `finalAnual2026Escolhido_mono`), truncamento vs.
  `HALF_EVEN` e conservação de saldo, com **21 âncoras literais** contra
  `federal/` (Leis 7.713/1988, 9.250/1995, 9.532/1997 e 11.482/2007) conferidas
  por `verificar_ponte_lean.py`. Não prova cobertura integral da legislação do
  IRPF nem fidelidade interpretativa do modelo.
- **Lean 4 — `Formal/ReformaTributariaDefinitiva.lean` (nível `kernel-lean`):**
  **17 teoremas públicos** (axiomas `[propext, Classical.choice, Quot.sound]`,
  sem `sorry`, sem tocar nos 70 enunciados protegidos de `Formal/Enunciados/`)
  formalizando a Resolução SF nº 61/2026 (CBS 2027 = 10,5% → efetiva 10,4%,
  redutor compras públicas = 39,7%), a transição 2029–2033 e o regime
  definitivo ≥ 2033 (EC 132 ADCT arts. 128–131, LC 214/2025 arts. 14–18, 366–367,
  472–473 e LC 227/2026 arts. 51, 109, 110, 174/233) e a comparação formal
  `truncar` vs. `HALF_EVEN` (`calcularImpostoBps`), com **16 âncoras literais**
  conferidas por `verificar_ponte_lean.py`.
- **Contraparte executável em Rust e benchmark diferencial (`irpf/`, `conferir_irpf_rust_lean.py`, `benchmark/irpf/`, nível `teste` — NÃO é prova formal):**
  crate `scripts/formal/irpf/` (`ohmyrust audit` 100/100, `ohmyrust gate` PASS),
  conferido contra `irpf_vetores` (**83.828 comparações**, 0 divergências) e
  contra o PGD IRPF 2026 v1.5 oficial headless (**104/104 casos strict**,
  **1.040/1.040 linhas**, **7/7 RRA exclusivos**, **20.602 bases** com 0
  divergências Rust × Lean × PGD), mais harness local de LLMs em três variantes
  (`sem_ferramenta`, `com_calculadora`, `so_informe`).
