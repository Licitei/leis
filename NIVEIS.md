# Níveis de garantia por afirmação

<!-- Gerado por scripts/formal/gerar_niveis.py. Não edite à mão. -->

Este documento classifica cada teorema Lean, harness Kani, tipo de achado
(incluindo os códigos `pl-*` de `lint_pl.rs`) e ferramenta central de verificação
em `scripts/formal/` em exatamente um dos **7 níveis canônicos de garantia**.

## Regras críticas

- **O que é prova:** apenas `kernel-lean`, `kernel-lean+aeneas`, `cvc5` e `kani`
  produzem prova ou certificado formal dentro do escopo explícito de cada camada.
- **O que não é prova:** `conferido-na-fonte`, `teste` e `revisado-por-ia`
  **não são prova formal** e nunca podem ser descritos como provados.
- **Regra de `revisado-por-ia`:** nenhum item recebe `revisado-por-ia` sem
  **duas leituras independentes (`A` e `B`) com veredito `conforme`** registradas
  em `scripts/formal/avaliacao/revisoes.jsonl`. `revisado-por-ia` **não é prova**
  e **não é revisão humana nem revisão jurídica** (nem substitui conferência
  humana na fonte oficial ou parecer jurídico).

## Catálogo dos 7 níveis

| Nível | É prova? | Itens | O que garante e o que fica fora |
|---|---|---:|---|
| `kernel-lean` | Sim | 466 | Dedução checada pelo kernel do Lean 4 sobre modelos escritos à mão em `scripts/formal/lean/Formal/*.lean` (sem `sorry` nem `native_decide`). Não prova que o modelo corresponde ao texto legal. |
| `kernel-lean+aeneas` | Sim | 52 | Dedução no kernel do Lean 4 sobre a tradução Charon/Aeneas de `scripts/formal/nucleo-legal/src/lib.rs` em `Refinamento.lean` (incluindo os teoremas de refinamento e os lemas auxiliares do arquivo): prova que as funções puras traduzidas terminam sem overflow e coincidem com as definições de `Formal.Nucleo` e `Formal.Lindb` nas faixas declaradas. Confia em Charon, Aeneas, rustc e LLVM, e não cobre a fidelidade do modelo ao texto. |
| `cvc5` | Sim | 5 | Fórmula SMT-LIB 2 (`QF_LIA`) emitida pelo Rust para `condicao-impossivel` (`unsat`) e `faixas-*` (`sat` com testemunha) e revalidada pelo `cvc5`. Certifica a conta emitida, não a extração ou leitura do texto. |
| `kani` | Sim | 28 | Harnesses `#[kani::proof]` em `scripts/formal/src/nucleo.rs` e `scripts/formal/prazos/src/*.rs` para aritmética de datas, Páscoa gregoriana, algarismos romanos, reais e intervalos dentro dos domínios assumidos em cada harness. Não prova regexes, parsers nem leitura de texto. |
| `conferido-na-fonte` | Não | 8 | Não é prova formal: detecção por regex/parser com casos confirmados manualmente na fonte oficial em `scripts/formal/avaliacao/verificados.jsonl`. A cobertura fora dos casos conferidos não é garantida. |
| `teste` | Não | 53 | Não é prova formal: sustentado por testes automatizados, fixtures e checagens determinísticas, ainda sem registros `confirmado` no conjunto dourado. |
| `revisado-por-ia` | Não (não é prova nem revisão humana ou jurídica) | 0 | Não é prova formal e não é revisão humana nem revisão jurídica: exige validação integral em `scripts/formal/avaliacao/conferir_revisoes.py` (duas leituras independentes `A` e `B` de famílias distintas fora da família autoral com veredito `conforme`, `hash_trecho`, `url_fonte`, `trecho_citado` literal e conferência contra `--textos-oficiais`). Sem esses requisitos completos, nenhum item recebe este nível. |

Total inventariado: **612** itens.

## Tipos de achado e ferramentas

| Item | Categoria | Nível | Origem |
|---|---|---|---|
| `avaliar` | ferramenta | `teste` | `scripts/formal/src/bin/avaliar.rs` |
| `checar_contradicoes.py` | ferramenta | `teste` | `scripts/formal/checar_contradicoes.py` |
| `coletar_atos_tribunais.py` | ferramenta | `teste` | `scripts/formal/coletar_atos_tribunais.py` |
| `conferir_docs.py` | ferramenta | `teste` | `scripts/formal/testes/conferir_docs.py` |
| `conferir_irpf_rust_lean.py` | ferramenta | `teste` | `scripts/formal/conferir_irpf_rust_lean.py` |
| `conferir_prazos_rust_lean.py` | ferramenta | `teste` | `scripts/formal/conferir_prazos_rust_lean.py` |
| `conferir_revisoes.py` | ferramenta | `teste` | `scripts/formal/avaliacao/conferir_revisoes.py` |
| `demo_lint_pl.py` | ferramenta | `teste` | `scripts/formal/demo_lint_pl.py` |
| `dispositivos` | ferramenta | `teste` | `scripts/formal/src/bin/dispositivos.rs` |
| `exportar_erros.py` | ferramenta | `teste` | `scripts/formal/exportar_erros.py` |
| `formal` | ferramenta | `teste` | `scripts/formal/src/main.rs` |
| `gerar_niveis.py` | ferramenta | `teste` | `scripts/formal/gerar_niveis.py` |
| `gerar_regras_pt.py` | ferramenta | `teste` | `scripts/formal/gerar_regras_pt.py` |
| `irpf` | ferramenta | `teste` | `scripts/formal/irpf/src/main.rs` |
| `lean-aeneas/gerar.py` | ferramenta | `teste` | `scripts/formal/lean-aeneas/gerar.py` |
| `lint-pl` | ferramenta | `teste` | `scripts/formal/src/lint_pl.rs` |
| `mutacao/conferir.py` | ferramenta | `teste` | `scripts/formal/testes/mutacao/conferir.py` |
| `mutacao_lean.py` | ferramenta | `teste` | `scripts/formal/testes/mutacao_lean.py` |
| `pl/conferir.py` | ferramenta | `teste` | `scripts/formal/testes/pl/conferir.py` |
| `prazos` | ferramenta | `teste` | `scripts/formal/prazos/src/main.rs` |
| `prazos_mcp.py` | ferramenta | `teste` | `scripts/formal/prazos_mcp.py` |
| `preencher_proveniencia.py` | ferramenta | `teste` | `scripts/formal/avaliacao/preencher_proveniencia.py` |
| `replay_cenarios.py` | ferramenta | `teste` | `scripts/formal/replay_cenarios.py` |
| `revalidar_smt2.py` | ferramenta | `teste` | `scripts/formal/revalidar_smt2.py` |
| `validar_calendario.py` | ferramenta | `teste` | `scripts/formal/validar_calendario.py` |
| `verificar_ida_e_volta.py` | ferramenta | `teste` | `scripts/formal/verificar_ida_e_volta.py` |
| `verificar_ponte_lean.py` | ferramenta | `teste` | `scripts/formal/verificar_ponte_lean.py` |
| `citacao-data` | tipo de achado | `conferido-na-fonte` | `results/counts.json, scripts/formal/README.md:15` |
| `condicao-impossivel` | tipo de achado | `cvc5` | `results/counts.json, scripts/formal/README.md:18` |
| `conflito-constitucional` | tipo de achado | `conferido-na-fonte` | `results/counts.json, scripts/formal/README.md:20` |
| `data-impossivel` | tipo de achado | `conferido-na-fonte` | `results/counts.json, scripts/formal/README.md:16` |
| `designacao-duplicada` | tipo de achado | `teste` | `scripts/formal/README.md:21` |
| `extenso-divergente` | tipo de achado | `conferido-na-fonte` | `results/counts.json, scripts/formal/README.md:17` |
| `externa-inexistente` | tipo de achado | `teste` | `results/counts.json, scripts/formal/README.md:14` |
| `faixas-lacuna` | tipo de achado | `cvc5` | `results/counts.json, scripts/formal/README.md:19` |
| `faixas-lacuna-fronteira` | tipo de achado | `cvc5` | `results/counts.json, scripts/formal/README.md:19` |
| `faixas-sobreposicao` | tipo de achado | `cvc5` | `results/counts.json, scripts/formal/README.md:19` |
| `faixas-sobreposicao-fronteira` | tipo de achado | `cvc5` | `results/counts.json, scripts/formal/README.md:19` |
| `interna-deslocada` | tipo de achado | `conferido-na-fonte` | `results/counts.json, scripts/formal/README.md:13` |
| `interna-inconstitucional` | tipo de achado | `teste` | `scripts/formal/README.md:13` |
| `interna-inexistente` | tipo de achado | `conferido-na-fonte` | `results/counts.json, scripts/formal/README.md:13` |
| `interna-revogada` | tipo de achado | `conferido-na-fonte` | `results/counts.json, scripts/formal/README.md:13` |
| `interna-vetada` | tipo de achado | `teste` | `scripts/formal/README.md:13` |
| `marcador-inconstitucional` | tipo de achado | `teste` | `scripts/formal/README.md:21` |
| `numeracao-lacuna` | tipo de achado | `teste` | `scripts/formal/README.md:21` |
| `numero-reaproveitado` | tipo de achado | `teste` | `scripts/formal/README.md:21` |
| `paragrafo-unico-com-irmaos` | tipo de achado | `teste` | `scripts/formal/README.md:21` |
| `pl-acrescimo-colisao` | tipo de achado | `teste` | `scripts/formal/src/lint_pl.rs:664` |
| `pl-alvo-fora-do-acervo` | tipo de achado | `teste` | `scripts/formal/src/lint_pl.rs:1083` |
| `pl-alvo-inexistente` | tipo de achado | `teste` | `scripts/formal/src/lint_pl.rs:637` |
| `pl-condicao-ou-faixa-invalida` | tipo de achado | `teste` | `scripts/formal/src/lint_pl.rs:509` |
| `pl-dispositivo-sem-numeracao` | tipo de achado | `teste` | `scripts/formal/src/lint_pl.rs:623` |
| `pl-dispositivo-vetado-no-bloco` | tipo de achado | `teste` | `scripts/formal/src/lint_pl.rs:650` |
| `pl-extenso-divergente` | tipo de achado | `teste` | `scripts/formal/src/lint_pl.rs:484` |
| `pl-frase-truncada` | tipo de achado | `teste` | `scripts/formal/src/lint_pl.rs:600` |
| `pl-instrucao-sem-dispositivo` | tipo de achado | `teste` | `scripts/formal/src/lint_pl.rs:540` |
| `pl-numeracao-duplicata` | tipo de achado | `teste` | `scripts/formal/src/lint_pl.rs:611` |
| `pl-numeracao-lacuna` | tipo de achado | `teste` | `scripts/formal/src/lint_pl.rs:692` |
| `pl-remissao-externa-quebrada` | tipo de achado | `teste` | `scripts/formal/src/lint_pl.rs:462` |
| `pl-remissao-interna-quebrada` | tipo de achado | `teste` | `scripts/formal/src/lint_pl.rs:435` |
| `pl-remissao-organizacional-incorreta` | tipo de achado | `teste` | `scripts/formal/src/lint_pl.rs:1118` |
| `pl-reuso-numero-revogado` | tipo de achado | `teste` | `scripts/formal/src/lint_pl.rs:671` |
| `pl-rotulo-typo` | tipo de achado | `teste` | `scripts/formal/src/lint_pl.rs:584` |
| `pl-tecnica-lc95` | tipo de achado | `teste` | `scripts/formal/src/lint_pl.rs:906` |
| `remissao-anterior-seguinte` | tipo de achado | `teste` | `scripts/formal/README.md:21` |
| `remissao-nao-vigente` | tipo de achado | `conferido-na-fonte` | `results/counts.json, scripts/formal/README.md:14` |

## Harnesses Kani (28)

| Harness | Nível | Origem |
|---|---|---|
| `divisao_euclidiana_divisor_7` | `kani` | `scripts/formal/src/nucleo.rs:247` |
| `divisao_euclidiana_divisor_12` | `kani` | `scripts/formal/src/nucleo.rs:248` |
| `divisao_euclidiana_divisor_400` | `kani` | `scripts/formal/src/nucleo.rs:249` |
| `divisao_euclidiana_divisor_arbitrario_faixa` | `kani` | `scripts/formal/src/nucleo.rs:263` |
| `data_ida_e_volta` | `kani` | `scripts/formal/src/nucleo.rs:280` |
| `dia_ida_e_volta` | `kani` | `scripts/formal/src/nucleo.rs:291` |
| `ordem_do_calendario` | `kani` | `scripts/formal/src/nucleo.rs:301` |
| `datas_impossiveis` | `kani` | `scripts/formal/src/nucleo.rs:312` |
| `intersecao_de_limites` | `kani` | `scripts/formal/src/nucleo.rs:322` |
| `intervalo_vazio_correto` | `kani` | `scripts/formal/src/nucleo.rs:340` |
| `intersecao_intervalos_exata` | `kani` | `scripts/formal/src/nucleo.rs:356` |
| `buraco_intervalos_exato` | `kani` | `scripts/formal/src/nucleo.rs:373` |
| `romano_ida_e_volta` | `kani` | `scripts/formal/src/nucleo.rs:388` |
| `reais_sem_milhar` | `kani` | `scripts/formal/src/nucleo.rs:417` |
| `reais_com_milhar` | `kani` | `scripts/formal/src/nucleo.rs:426` |
| `decimal_br_sem_milhar` | `kani` | `scripts/formal/src/nucleo.rs:482` |
| `decimal_br_com_milhar` | `kani` | `scripts/formal/src/nucleo.rs:491` |
| `escalar_centimos_constantes_exato` | `kani` | `scripts/formal/src/nucleo.rs:500` |
| `vacatio_nunca_retrocede` | `kani` | `scripts/formal/src/nucleo.rs:517` |
| `soma_de_meses_e_monotona_e_valida` | `kani` | `scripts/formal/src/nucleo.rs:531` |
| `soma_meses_zero_e_identidade` | `kani` | `scripts/formal/src/nucleo.rs:544` |
| `soma_meses_regra_lei_810` | `kani` | `scripts/formal/src/nucleo.rs:555` |
| `intervalos_half_open_disjuntos_nao_se_sobrepoem` | `kani` | `scripts/formal/src/nucleo.rs:565` |
| `fim_de_mes_e_consistente` | `kani` | `scripts/formal/src/nucleo.rs:579` |
| `intervalo_anual_contem_extremos` | `kani` | `scripts/formal/prazos/src/calendario.rs:758` |
| `de_dias_ida_e_volta` | `kani` | `scripts/formal/prazos/src/data.rs:162` |
| `dias_de_dias_ida_e_volta` | `kani` | `scripts/formal/prazos/src/data.rs:175` |
| `pascoa_gregoriana_valida_e_domingo` | `kani` | `scripts/formal/prazos/src/pascoa.rs:31` |

## Teoremas de refinamento Aeneas (52)

| Teorema | Nível | Origem |
|---|---|---|
| `ediv_de_tdiv` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:35` |
| `emod_de_tmod` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:47` |
| `sem_overflow_ao_subtrair_um` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:58` |
| `div_euclid_spec` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:69` |
| `rem_euclid_spec` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:85` |
| `bissexto_spec` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:99` |
| `u32_lit_val` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:115` |
| `dias_no_mes_spec` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:122` |
| `vacatio_dias_spec` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:137` |
| `vacatio_dias_lc95_art8par1` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:147` |
| `vacatio_dias_lindb_art1_padrao` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:156` |
| `em_intervalo_half_open_spec` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:166` |
| `em_intervalo_half_open_versaoVigenteEm` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:176` |
| `produz_efeitos_em_spec` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:191` |
| `produz_efeitos_em_implica_half_open` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:212` |
| `primeiro_dia_mes_subsequente_spec` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:227` |
| `primeiro_dia_mes_subsequente_lc214_art544_incI` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:247` |
| `dias_spec` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:273` |
| `cast_i64_u32` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:291` |
| `cast_u32_i64` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:300` |
| `somar_meses_spec` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:314` |
| `somar_meses_segue_lei810_nao_art183par3` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:347` |
| `data_valida_spec` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:367` |
| `data_valida_impossivel_iff` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:381` |
| `mais_restritivo_spec` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:409` |
| `satisfaz_spec` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:428` |
| `satisfaz_intervalo_spec` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:441` |
| `intervalo_vazio_spec` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:456` |
| `intervalo_vazio_sem_solucao` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:474` |
| `intervalo_buraco_spec` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:485` |
| `intervalo_intersecao_spec` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:534` |
| `dia_semana_spec` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:593` |
| `proximo_dia_util_fds_spec` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:603` |
| `prazo_corrido_fds_spec` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:621` |
| `hinnant_doy_bounds` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:631` |
| `de_dias_spec` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:657` |
| `pascoa_gregoriana_spec` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:772` |
| `pascoaGregoriana_bounds` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:891` |
| `pascoa_dias_spec` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:908` |
| `pascoa_dias_domingo` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:936` |
| `md_le_spec` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:1043` |
| `intervalo_anual_contem_spec` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:1051` |
| `pascoaDias_bounds` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:1083` |
| `regra_aplica_em_spec` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:1103` |
| `contains_iff_exists_getElem` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:1152` |
| `contem_dia_spec` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:1164` |
| `dia_util_lista_spec` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:1208` |
| `proximoUtil_le` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:1235` |
| `proximo_util_lista_spec` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:1249` |
| `avancar_uteis_spec` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:1300` |
| `vencimento_uteis_cpc_spec` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:1358` |
| `vencimento_corridos_prorrogado_spec` | `kernel-lean+aeneas` | `scripts/formal/lean-aeneas/Refinamento.lean:1384` |

## Teoremas Lean em modelos (466)

| Módulo | Teorema | Visibilidade | Nível | Origem |
|---|---|---|---|---|
| `CenariosReforma` | `tabela_transicao_fecha_todo_ano` | public | `kernel-lean` | `scripts/formal/lean/Formal/CenariosReforma.lean:22` |
| `CenariosReforma` | `tabela_transicao_nunca_conflita` | public | `kernel-lean` | `scripts/formal/lean/Formal/CenariosReforma.lean:64` |
| `CenariosReforma` | `transicao_2026_ibsEst` | private | `kernel-lean` | `scripts/formal/lean/Formal/CenariosReforma.lean:312` |
| `CenariosReforma` | `transicao_2026_ibsMun` | private | `kernel-lean` | `scripts/formal/lean/Formal/CenariosReforma.lean:316` |
| `CenariosReforma` | `transicao_2026_cbs` | private | `kernel-lean` | `scripts/formal/lean/Formal/CenariosReforma.lean:319` |
| `CenariosReforma` | `transicao_2027_ibsEst` | private | `kernel-lean` | `scripts/formal/lean/Formal/CenariosReforma.lean:323` |
| `CenariosReforma` | `transicao_2027_ibsMun` | private | `kernel-lean` | `scripts/formal/lean/Formal/CenariosReforma.lean:327` |
| `CenariosReforma` | `aplicar_cbs_2027` | private | `kernel-lean` | `scripts/formal/lean/Formal/CenariosReforma.lean:331` |
| `CenariosReforma` | `transicao_2027_cbs_ok` | private | `kernel-lean` | `scripts/formal/lean/Formal/CenariosReforma.lean:335` |
| `CenariosReforma` | `transicao_2027_cbs_err` | private | `kernel-lean` | `scripts/formal/lean/Formal/CenariosReforma.lean:343` |
| `CenariosReforma` | `div10000_mono` | private | `kernel-lean` | `scripts/formal/lean/Formal/CenariosReforma.lean:350` |
| `CenariosReforma` | `div10000_strict` | private | `kernel-lean` | `scripts/formal/lean/Formal/CenariosReforma.lean:355` |
| `CenariosReforma` | `cenario_rejeita_fora_do_escopo` | public | `kernel-lean` | `scripts/formal/lean/Formal/CenariosReforma.lean:366` |
| `CenariosReforma` | `ano_teste_2026_neutro_apos_dispensa_ou_compensacao` | public | `kernel-lean` | `scripts/formal/lean/Formal/CenariosReforma.lean:432` |
| `CenariosReforma` | `cenario_empresa_nova_ibs_cbs_2026_vs_2027_universal` | public | `kernel-lean` | `scripts/formal/lean/Formal/CenariosReforma.lean:480` |
| `CenariosReforma` | `cenario_empresa_nova_carga_efetiva_2026_vs_2027_universal` | public | `kernel-lean` | `scripts/formal/lean/Formal/CenariosReforma.lean:542` |
| `CenariosReforma` | `cenario_simples_nacional_2026_isento_ibs_cbs` | public | `kernel-lean` | `scripts/formal/lean/Formal/CenariosReforma.lean:649` |
| `CenariosReforma` | `aliquota_residual_icms_iss_monotona_e_zera_2033` | public | `kernel-lean` | `scripts/formal/lean/Formal/CenariosReforma.lean:826` |
| `CenariosReforma` | `marcos_vigencia_efeitos_consistentes` | public | `kernel-lean` | `scripts/formal/lean/Formal/CenariosReforma.lean:848` |
| `Cond` | `denota_verdadeiro` | public | `kernel-lean` | `scripts/formal/lean/Formal/Cond.lean:124` |
| `Cond` | `denota_falso` | public | `kernel-lean` | `scripts/formal/lean/Formal/Cond.lean:128` |
| `Cond` | `denota_e` | public | `kernel-lean` | `scripts/formal/lean/Formal/Cond.lean:132` |
| `Cond` | `denota_ou` | public | `kernel-lean` | `scripts/formal/lean/Formal/Cond.lean:136` |
| `Cond` | `denota_nao` | public | `kernel-lean` | `scripts/formal/lean/Formal/Cond.lean:140` |
| `Cond` | `denota_nao_nao` | public | `kernel-lean` | `scripts/formal/lean/Formal/Cond.lean:144` |
| `Cond` | `denota_e_comm` | public | `kernel-lean` | `scripts/formal/lean/Formal/Cond.lean:148` |
| `Cond` | `denota_ou_comm` | public | `kernel-lean` | `scripts/formal/lean/Formal/Cond.lean:152` |
| `Cond` | `valorEq_refl` | public | `kernel-lean` | `scripts/formal/lean/Formal/Cond.lean:156` |
| `Cond` | `cmpValor_simbolo_ignora_rotulo` | public | `kernel-lean` | `scripts/formal/lean/Formal/Cond.lean:159` |
| `Cond` | `denota_eq_refl` | public | `kernel-lean` | `scripts/formal/lean/Formal/Cond.lean:163` |
| `Cond` | `denota_ne_eq_not_eq` | public | `kernel-lean` | `scripts/formal/lean/Formal/Cond.lean:167` |
| `Contradicoes` | `checarDominioRegras_eq_nil_iff` | public | `kernel-lean` | `scripts/formal/lean/Formal/Contradicoes.lean:55` |
| `Contradicoes` | `checarDominioRegras_detecta_conflito` | public | `kernel-lean` | `scripts/formal/lean/Formal/Contradicoes.lean:89` |
| `Contradicoes` | `checarDominioRegras_completo_valores_distintos` | public | `kernel-lean` | `scripts/formal/lean/Formal/Contradicoes.lean:100` |
| `Contradicoes` | `reformaTributaria_sem_conflito_dominio` | public | `kernel-lean` | `scripts/formal/lean/Formal/Contradicoes.lean:153` |
| `Contradicoes` | `reformaTributaria_transicao_sem_conflito_universal` | public | `kernel-lean` | `scripts/formal/lean/Formal/Contradicoes.lean:160` |
| `Contradicoes` | `reformaTributaria_reducao_sem_conflito_universal` | public | `kernel-lean` | `scripts/formal/lean/Formal/Contradicoes.lean:170` |
| `Contradicoes` | `regrasSancaoRestritivaArt156_equiv_sancaoCabivelArt156` | public | `kernel-lean` | `scripts/formal/lean/Formal/Contradicoes.lean:266` |
| `Contradicoes` | `licitacoes_conflitos_exatos` | public | `kernel-lean` | `scripts/formal/lean/Formal/Contradicoes.lean:286` |
| `Contradicoes` | `licitacoes_art55_caracterizacao_completa` | public | `kernel-lean` | `scripts/formal/lean/Formal/Contradicoes.lean:296` |
| `Contradicoes` | `dispensaMEEPP_conflitos_exatos` | public | `kernel-lean` | `scripts/formal/lean/Formal/Contradicoes.lean:381` |
| `Contradicoes` | `dispensaMEEPP_art48_caracterizacao_tabelas` | public | `kernel-lean` | `scripts/formal/lean/Formal/Contradicoes.lean:386` |
| `Contradicoes` | `regrasCompetenciaEsferas_sem_conflito_universal` | public | `kernel-lean` | `scripts/formal/lean/Formal/Contradicoes.lean:577` |
| `Contradicoes` | `regrasCompetenciaEsferas_equiv_eficaciaEm` | public | `kernel-lean` | `scripts/formal/lean/Formal/Contradicoes.lean:677` |
| `Contradicoes` | `esferas_coexistencia_conflitos_exatos` | public | `kernel-lean` | `scripts/formal/lean/Formal/Contradicoes.lean:682` |
| `Contradicoes` | `esferas_coexistencia_universal_sem_privativa_delegada` | public | `kernel-lean` | `scripts/formal/lean/Formal/Contradicoes.lean:695` |
| `Contradicoes` | `regrasLindbVigencia_equiv_vigenteEm` | public | `kernel-lean` | `scripts/formal/lean/Formal/Contradicoes.lean:942` |
| `Contradicoes` | `lindb_sem_conflito_dominio` | public | `kernel-lean` | `scripts/formal/lean/Formal/Contradicoes.lean:948` |
| `Contradicoes` | `lindb_vigencia_sem_conflito_universal` | public | `kernel-lean` | `scripts/formal/lean/Formal/Contradicoes.lean:953` |
| `DispensaMEEPP` | `fronteira_estrita_art75I_vs_art48I_lc238` | public | `kernel-lean` | `scripts/formal/lean/Formal/DispensaMEEPP.lean:168` |
| `DispensaMEEPP` | `colisao_deontica_art48I_vs_art48IV_lc238` | public | `kernel-lean` | `scripts/formal/lean/Formal/DispensaMEEPP.lean:184` |
| `DispensaMEEPP` | `sensibilidade_meio_centavo_art48IV_decreto12807` | public | `kernel-lean` | `scripts/formal/lean/Formal/DispensaMEEPP.lean:206` |
| `DispensaMEEPP` | `sensibilidade_politicas_art48_concordam_acima_teto_mei` | public | `kernel-lean` | `scripts/formal/lean/Formal/DispensaMEEPP.lean:223` |
| `DispensaMEEPP` | `assimetria_art4par1_item_vs_licitacao_e_plurianual_art4par3` | public | `kernel-lean` | `scripts/formal/lean/Formal/DispensaMEEPP.lean:239` |
| `DispensaMEEPP` | `empate_ficto_pregao_implica_geral_e_testemunha_divergencia` | public | `kernel-lean` | `scripts/formal/lean/Formal/DispensaMEEPP.lean:248` |
| `DispensaMEEPP` | `art75_consorcio_dobra_teto_e_par7_escapa_somatorio` | public | `kernel-lean` | `scripts/formal/lean/Formal/DispensaMEEPP.lean:261` |
| `DispensaMEEPP` | `art49IV_remissao_congelada_lei8666_sensibilidade_art189` | public | `kernel-lean` | `scripts/formal/lean/Formal/DispensaMEEPP.lean:280` |
| `Esferas` | `existeFederalGeralAtivaNoTopico_eq_false` | private | `kernel-lean` | `scripts/formal/lean/Formal/Esferas.lean:217` |
| `Esferas` | `existeFederalGeralContraria_eq_false` | private | `kernel-lean` | `scripts/formal/lean/Formal/Esferas.lean:236` |
| `Esferas` | `existeFederalGeralAnteriorAtivaNoTopico_eq_false_of_no_ativa` | private | `kernel-lean` | `scripts/formal/lean/Formal/Esferas.lean:257` |
| `Esferas` | `existeFederalGeralSupervenienteContraria_eq_false_of_no_ativa` | private | `kernel-lean` | `scripts/formal/lean/Formal/Esferas.lean:268` |
| `Esferas` | `existeFederalGeralSupervenienteContraria_eq_false_of_compat` | private | `kernel-lean` | `scripts/formal/lean/Formal/Esferas.lean:280` |
| `Esferas` | `existeFederalGeralAnteriorAtivaNoTopico_eq_false` | private | `kernel-lean` | `scripts/formal/lean/Formal/Esferas.lean:304` |
| `Esferas` | `cf_art24_par3_plena_sem_federal_no_topico` | public | `kernel-lean` | `scripts/formal/lean/Formal/Esferas.lean:329` |
| `Esferas` | `cf_art24_par4_suspensao_no_contrario` | public | `kernel-lean` | `scripts/formal/lean/Formal/Esferas.lean:353` |
| `Esferas` | `cf_art24_par2_coexistencia_suplementar` | public | `kernel-lean` | `scripts/formal/lean/Formal/Esferas.lean:407` |
| `Esferas` | `cf_art22_privativa_e_delegacao_lc` | public | `kernel-lean` | `scripts/formal/lean/Formal/Esferas.lean:437` |
| `Esferas` | `cf_art30_II_suplementar_municipal_cede_a_superior_contraria` | public | `kernel-lean` | `scripts/formal/lean/Formal/Esferas.lean:455` |
| `Esferas` | `cf_art25_par1_art32_par1_residual_estado_e_df` | public | `kernel-lean` | `scripts/formal/lean/Formal/Esferas.lean:480` |
| `Esferas` | `cf_art23_comum_nao_altera_competencia_legislativa` | public | `kernel-lean` | `scripts/formal/lean/Formal/Esferas.lean:492` |
| `Esferas` | `exemplo_ilustrativo_suspensao_parcial_art24_par4` | public | `kernel-lean` | `scripts/formal/lean/Formal/Esferas.lean:507` |
| `Habitacao` | `habitacao_lindb_art1par3_republicacao_reinicia` | public | `kernel-lean` | `scripts/formal/lean/Formal/Habitacao.lean:37` |
| `Habitacao` | `habitacao_lindb_art1par4_republicacao_na_vigencia_nao_reinicia` | public | `kernel-lean` | `scripts/formal/lean/Formal/Habitacao.lean:46` |
| `Habitacao` | `habitacao_lindb_art2par3_sem_repristinacao_automatica` | public | `kernel-lean` | `scripts/formal/lean/Formal/Habitacao.lean:54` |
| `Habitacao` | `habitacao_lindb_art2par3_repristinacao_expressa` | public | `kernel-lean` | `scripts/formal/lean/Formal/Habitacao.lean:60` |
| `Habitacao` | `habitacao_divergencia_lindb_vs_repristinacao_automatica` | public | `kernel-lean` | `scripts/formal/lean/Formal/Habitacao.lean:74` |
| `Habitacao` | `habitacao_lindb_art1par4_correcao_como_lei_nova` | public | `kernel-lean` | `scripts/formal/lean/Formal/Habitacao.lean:82` |
| `Habitacao` | `habitacao_cadeia_art182_sem_lacuna_nem_conflito_2021_2026` | public | `kernel-lean` | `scripts/formal/lean/Formal/Habitacao.lean:96` |
| `Habitacao` | `habitacao_art55_cobertura_total_sem_lacuna` | public | `kernel-lean` | `scripts/formal/lean/Formal/Habitacao.lean:114` |
| `Habitacao` | `habitacao_art55_univoco_para_pregao_leilao_concurso` | public | `kernel-lean` | `scripts/formal/lean/Formal/Habitacao.lean:118` |
| `Habitacao` | `habitacao_art55_classificacao_exaustiva_conflitos` | public | `kernel-lean` | `scripts/formal/lean/Formal/Habitacao.lean:122` |
| `Habitacao` | `habitacao_art55_nucleo_conflito_equiv_prazosDistintos` | public | `kernel-lean` | `scripts/formal/lean/Formal/Habitacao.lean:130` |
| `Habitacao` | `habitacao_art55_politicas_concordam_sem_conflito` | public | `kernel-lean` | `scripts/formal/lean/Formal/Habitacao.lean:135` |
| `Habitacao` | `habitacao_art55_sensibilidade_politicas_divergencia_exata` | public | `kernel-lean` | `scripts/formal/lean/Formal/Habitacao.lean:140` |
| `Habitacao` | `semRecessoLongo_semFeriados` | private | `kernel-lean` | `scripts/formal/lean/Formal/Habitacao.lean:149` |
| `Habitacao` | `habitacao_art183_dias_uteis_termina_em_dia_util` | public | `kernel-lean` | `scripts/formal/lean/Formal/Habitacao.lean:164` |
| `Habitacao` | `habitacao_art163iii_reabilitacao_antecipada` | public | `kernel-lean` | `scripts/formal/lean/Formal/Habitacao.lean:170` |
| `Habitacao` | `habitacao_art156par3_multa_factibilidade` | public | `kernel-lean` | `scripts/formal/lean/Formal/Habitacao.lean:178` |
| `Habitacao` | `habitacao_colisao_deontica_art48I_vs_art48IV_lc238` | public | `kernel-lean` | `scripts/formal/lean/Formal/Habitacao.lean:193` |
| `Habitacao` | `habitacao_sensibilidade_politicas_art48_concordam_acima_teto_mei` | public | `kernel-lean` | `scripts/formal/lean/Formal/Habitacao.lean:202` |
| `Habitacao` | `habitacao_empate_ficto_pregao_implica_geral` | public | `kernel-lean` | `scripts/formal/lean/Formal/Habitacao.lean:208` |
| `Habitacao` | `habitacao_art75_consorcio_e_par7` | public | `kernel-lean` | `scripts/formal/lean/Formal/Habitacao.lean:213` |
| `Habitacao` | `habitacao_cf_art24_par3_plena_sem_federal_no_topico` | public | `kernel-lean` | `scripts/formal/lean/Formal/Habitacao.lean:239` |
| `Habitacao` | `habitacao_cf_art24_par4_suspensao_no_contrario` | public | `kernel-lean` | `scripts/formal/lean/Formal/Habitacao.lean:252` |
| `Habitacao` | `habitacao_cf_art24_par2_coexistencia_suplementar` | public | `kernel-lean` | `scripts/formal/lean/Formal/Habitacao.lean:296` |
| `Habitacao` | `habitacao_cf_art22_privativa_e_delegacao_lc` | public | `kernel-lean` | `scripts/formal/lean/Formal/Habitacao.lean:313` |
| `Habitacao` | `habitacao_cf_art30_II_suplementar_municipal_cede_a_superior_contraria` | public | `kernel-lean` | `scripts/formal/lean/Formal/Habitacao.lean:326` |
| `Habitacao` | `habitacao_cf_art25_par1_art32_par1_residual_estado_e_df` | public | `kernel-lean` | `scripts/formal/lean/Formal/Habitacao.lean:339` |
| `Habitacao` | `habitacao_transicao_vazia_fora_2026_2028` | public | `kernel-lean` | `scripts/formal/lean/Formal/Habitacao.lean:355` |
| `Habitacao` | `habitacao_soma_ibs_cbs_2027_2028_neutra` | public | `kernel-lean` | `scripts/formal/lean/Formal/Habitacao.lean:361` |
| `Habitacao` | `habitacao_reducao_vazia_fora_2029_2032` | public | `kernel-lean` | `scripts/formal/lean/Formal/Habitacao.lean:367` |
| `Habitacao` | `habitacao_ec132_art23_vigencia_escalonada` | public | `kernel-lean` | `scripts/formal/lean/Formal/Habitacao.lean:373` |
| `Habitacao` | `habitacao_lc214_art544_vigencia_vs_efeitos` | public | `kernel-lean` | `scripts/formal/lean/Formal/Habitacao.lean:391` |
| `Habitacao` | `habitacao_lc227_posterga_efeitos_lc214_art544_incIII` | public | `kernel-lean` | `scripts/formal/lean/Formal/Habitacao.lean:406` |
| `Habitacao` | `habitacao_lc227_revogacao_art181_e_efeitos_art182` | public | `kernel-lean` | `scripts/formal/lean/Formal/Habitacao.lean:418` |
| `Habitacao` | `habitacao_tabela_transicao_fecha_todo_ano` | public | `kernel-lean` | `scripts/formal/lean/Formal/Habitacao.lean:452` |
| `Habitacao` | `habitacao_cenario_rejeita_fora_do_escopo` | public | `kernel-lean` | `scripts/formal/lean/Formal/Habitacao.lean:460` |
| `Habitacao` | `habitacao_ano_teste_2026_neutro_apos_dispensa_ou_compensacao` | public | `kernel-lean` | `scripts/formal/lean/Formal/Habitacao.lean:470` |
| `Habitacao` | `habitacao_cenario_empresa_nova_ibs_cbs_2026_vs_2027_universal` | public | `kernel-lean` | `scripts/formal/lean/Formal/Habitacao.lean:488` |
| `Habitacao` | `habitacao_cenario_empresa_nova_carga_efetiva_2026_vs_2027_universal` | public | `kernel-lean` | `scripts/formal/lean/Formal/Habitacao.lean:497` |
| `Habitacao` | `habitacao_cenario_simples_nacional_2026_isento_ibs_cbs` | public | `kernel-lean` | `scripts/formal/lean/Formal/Habitacao.lean:506` |
| `Habitacao` | `habitacao_aliquota_residual_icms_iss_monotona_e_zera_2033` | public | `kernel-lean` | `scripts/formal/lean/Formal/Habitacao.lean:516` |
| `IdaEVolta` | `denota_condFatoParaCond` | public | `kernel-lean` | `scripts/formal/lean/Formal/IdaEVolta.lean:70` |
| `IdaEVolta` | `minLista_mem` | private | `kernel-lean` | `scripts/formal/lean/Formal/IdaEVolta.lean:111` |
| `IdaEVolta` | `minLista_le` | private | `kernel-lean` | `scripts/formal/lean/Formal/IdaEVolta.lean:125` |
| `IdaEVolta` | `maxLista_mem` | private | `kernel-lean` | `scripts/formal/lean/Formal/IdaEVolta.lean:136` |
| `IdaEVolta` | `le_maxLista` | private | `kernel-lean` | `scripts/formal/lean/Formal/IdaEVolta.lean:150` |
| `IdaEVolta` | `representanteAno_mem_pontos` | private | `kernel-lean` | `scripts/formal/lean/Formal/IdaEVolta.lean:171` |
| `IdaEVolta` | `representanteAno_preserva_ordem` | private | `kernel-lean` | `scripts/formal/lean/Formal/IdaEVolta.lean:196` |
| `IdaEVolta` | `cmpValor_congr_ano` | private | `kernel-lean` | `scripts/formal/lean/Formal/IdaEVolta.lean:235` |
| `IdaEVolta` | `denotaFato_congr_ano` | private | `kernel-lean` | `scripts/formal/lean/Formal/IdaEVolta.lean:303` |
| `IdaEVolta` | `condFatoEquiv_sound` | public | `kernel-lean` | `scripts/formal/lean/Formal/IdaEVolta.lean:341` |
| `IdaEVolta` | `condFatoParaCond_condTransicaoFato` | public | `kernel-lean` | `scripts/formal/lean/Formal/IdaEVolta.lean:672` |
| `IdaEVolta` | `origFato_eq_regrasTransicaoCond` | public | `kernel-lean` | `scripts/formal/lean/Formal/IdaEVolta.lean:695` |
| `IdaEVolta` | `len_regras` | private | `kernel-lean` | `scripts/formal/lean/Formal/IdaEVolta.lean:700` |
| `IdaEVolta` | `len_orig` | private | `kernel-lean` | `scripts/formal/lean/Formal/IdaEVolta.lean:701` |
| `IdaEVolta` | `len_textos` | private | `kernel-lean` | `scripts/formal/lean/Formal/IdaEVolta.lean:702` |
| `IdaEVolta` | `fin10_cases` | private | `kernel-lean` | `scripts/formal/lean/Formal/IdaEVolta.lean:704` |
| `IdaEVolta` | `origFato_cond_eq_regrasTransicaoCond` | public | `kernel-lean` | `scripts/formal/lean/Formal/IdaEVolta.lean:712` |
| `IdaEVolta` | `ida_e_volta_parse_e_textos` | public | `kernel-lean` | `scripts/formal/lean/Formal/IdaEVolta.lean:732` |
| `IdaEVolta` | `ida_e_volta_equiv_decide` | public | `kernel-lean` | `scripts/formal/lean/Formal/IdaEVolta.lean:737` |
| `IdaEVolta` | `equiv_de_indice` | private | `kernel-lean` | `scripts/formal/lean/Formal/IdaEVolta.lean:748` |
| `IdaEVolta` | `ida_e_volta_por_regra` | public | `kernel-lean` | `scripts/formal/lean/Formal/IdaEVolta.lean:788` |
| `IdaEVolta` | `textoPtPorId_indice` | private | `kernel-lean` | `scripts/formal/lean/Formal/IdaEVolta.lean:807` |
| `IdaEVolta` | `regra_equiv_indice` | private | `kernel-lean` | `scripts/formal/lean/Formal/IdaEVolta.lean:814` |
| `IdaEVolta` | `regrasEquiv_de_indice` | private | `kernel-lean` | `scripts/formal/lean/Formal/IdaEVolta.lean:830` |
| `IdaEVolta` | `regrasTransicao_equiv_reconstruidas` | public | `kernel-lean` | `scripts/formal/lean/Formal/IdaEVolta.lean:852` |
| `IdaEVolta` | `regrasTransicao_aplicar_eq_reconstruidas` | public | `kernel-lean` | `scripts/formal/lean/Formal/IdaEVolta.lean:858` |
| `Irpf` | `dividirMil_truncar_le_halfEven_e_diff_le_1` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:124` |
| `Irpf` | `dividirMil_exato_coincide` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:132` |
| `Irpf` | `dividirMil_mono` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:138` |
| `Irpf` | `disparar_irpf2025_unico` | private | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:226` |
| `Irpf` | `regrasFaixaAnual2025_particao_exata` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:283` |
| `Irpf` | `regrasFaixaAnual2026_particao_exata` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:289` |
| `Irpf` | `regrasFaixaAnual2025_equiv_impostoAnual2025` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:367` |
| `Irpf` | `impostoAnual2025Pol_truncar_eq` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:424` |
| `Irpf` | `impostoAnual2025_truncar_vs_halfEven` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:430` |
| `Irpf` | `isento_ate_limite` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:446` |
| `Irpf` | `impostoAnual2025_mono` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:450` |
| `Irpf` | `impostoAnual2025_lipschitz` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:455` |
| `Irpf` | `impostoAnual2025_marginal` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:460` |
| `Irpf` | `limites_sao_soma_das_mensais` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:468` |
| `Irpf` | `parcelas_nao_sao_soma_literal` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:474` |
| `Irpf` | `parcelas_por_continuidade` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:480` |
| `Irpf` | `desconto_respeita_teto` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:491` |
| `Irpf` | `desconto_ate_20pct` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:494` |
| `Irpf` | `deducaoDependentes_mono` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:500` |
| `Irpf` | `foldl_add_le` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:509` |
| `Irpf` | `instrucao_respeita_teto` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:519` |
| `Irpf` | `deducaoMedicaLiquida_le_pago` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:530` |
| `Irpf` | `pgbl_respeita_12pct` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:542` |
| `Irpf` | `pgbl_nao_excede_contribuicao` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:545` |
| `Irpf` | `pgbl_condicionada_zero_sem_previdencia_e_nao_aposentado` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:548` |
| `Irpf` | `pgbl_condicionada_respeita_12pct` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:552` |
| `Irpf` | `saldo_conservacao` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:657` |
| `Irpf` | `escolhido_nao_pior` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:664` |
| `Irpf` | `simplificada_ganha_se_deducoes_pequenas` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:670` |
| `Irpf` | `completa_antitona_em_deducoes` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:677` |
| `Irpf` | `escolhido_antitono_em_deducoes` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:682` |
| `Irpf` | `rra_isento_ate_limite` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:702` |
| `Irpf` | `rra_mono_base` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:712` |
| `Irpf` | `impostoMensal2026_queda_1_centavo_virada_466468` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:737` |
| `Irpf` | `impostoMensal2026_quase_mono` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:743` |
| `Irpf` | `desconto_simplificado_mensal_25pct` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:749` |
| `Irpf` | `exemplo1_receita_15270_divergencia` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:754` |
| `Irpf` | `reducaoMensal2026_zero_em_7350` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:765` |
| `Irpf` | `reducaoMensal2026_limita_ao_imposto` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:770` |
| `Irpf` | `reducaoMensal2026_zero_acima_7350` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:775` |
| `Irpf` | `zero_ate_5mil_mensal` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:792` |
| `Irpf` | `irrfMensal2026Simplificado_quase_mono` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:799` |
| `Irpf` | `regrasFaixaAnual2026_equiv_impostoAnual2026` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:830` |
| `Irpf` | `impostoAnual2026_mono` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:887` |
| `Irpf` | `impostoAnual2026_lipschitz` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:891` |
| `Irpf` | `impostoAnual2026_marginal` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:895` |
| `Irpf` | `reducaoAnual2026_limita_ao_imposto` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:907` |
| `Irpf` | `reducaoAnual2026_zero_acima_88200` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:912` |
| `Irpf` | `descontoSimplificado2026_respeita_teto` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:922` |
| `Irpf` | `descontoSimplificado2026_ate_20pct` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:925` |
| `Irpf` | `zero_ate_60mil_anual` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:940` |
| `Irpf` | `completa_60mil_sem_deducao` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:947` |
| `Irpf` | `salto_na_virada_dos_60mil` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:951` |
| `Irpf` | `finalAnual2026Simplificada_mono` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:956` |
| `Irpf` | `finalAnual2026Completa_mono_acima_60mil` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:971` |
| `Irpf` | `finalAnual2026Escolhido_mono` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:985` |
| `Irpf` | `finalAnual2026Escolhido_nao_pior` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:998` |
| `Irpf` | `finalAnual2026Completa_antitona_em_deducoes` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:1003` |
| `Irpf` | `finalAnual2026Escolhido_antitona_em_deducoes` | public | `kernel-lean` | `scripts/formal/lean/Formal/Irpf.lean:1011` |
| `Licitacoes` | `mem_todasLicitacoes` | private | `kernel-lean` | `scripts/formal/lean/Formal/Licitacoes.lean:89` |
| `Licitacoes` | `forall_licitacao_of_all` | private | `kernel-lean` | `scripts/formal/lean/Formal/Licitacoes.lean:98` |
| `Licitacoes` | `art55_cobertura_total_sem_lacuna` | public | `kernel-lean` | `scripts/formal/lean/Formal/Licitacoes.lean:219` |
| `Licitacoes` | `art55_univoco_para_pregao_leilao_concurso` | public | `kernel-lean` | `scripts/formal/lean/Formal/Licitacoes.lean:229` |
| `Licitacoes` | `art55_conflito_incIb_vs_incIV_bens_tic_art36par1iii` | public | `kernel-lean` | `scripts/formal/lean/Formal/Licitacoes.lean:257` |
| `Licitacoes` | `art55_conflito_incIIb_vs_incIIc_integrada_menor_preco_art46v` | public | `kernel-lean` | `scripts/formal/lean/Formal/Licitacoes.lean:264` |
| `Licitacoes` | `art55_conflito_incIIb_vs_incIId_semi_integrada_menor_preco_art46vi` | public | `kernel-lean` | `scripts/formal/lean/Formal/Licitacoes.lean:271` |
| `Licitacoes` | `art55_conflito_incIIc_vs_incIV_integrada_tecnica_preco_art36par1iv_art46v` | public | `kernel-lean` | `scripts/formal/lean/Formal/Licitacoes.lean:278` |
| `Licitacoes` | `art55_refuta_unicidade_em_concorrencia` | public | `kernel-lean` | `scripts/formal/lean/Formal/Licitacoes.lean:285` |
| `Licitacoes` | `art55_classificacao_exaustiva_conflitos` | public | `kernel-lean` | `scripts/formal/lean/Formal/Licitacoes.lean:292` |
| `Licitacoes` | `art55_confluencia_incIId_incIV_sem_conflito` | public | `kernel-lean` | `scripts/formal/lean/Formal/Licitacoes.lean:304` |
| `Licitacoes` | `art55par2_sus_preserva_impugnacao_art164` | public | `kernel-lean` | `scripts/formal/lean/Formal/Licitacoes.lean:311` |
| `Licitacoes` | `art156_toda_infracao_tem_sancao_e_restritivas_exclusivas` | public | `kernel-lean` | `scripts/formal/lean/Formal/Licitacoes.lean:452` |
| `Licitacoes` | `art156_refutacao_conflito_fronteira_36_meses` | public | `kernel-lean` | `scripts/formal/lean/Formal/Licitacoes.lean:459` |
| `Licitacoes` | `art156par2_lacuna_escalonamento_inexecucao_parcial` | public | `kernel-lean` | `scripts/formal/lean/Formal/Licitacoes.lean:467` |
| `Licitacoes` | `arts157_158_lacuna_defesa_advertencia_vs_arts166_167` | public | `kernel-lean` | `scripts/formal/lean/Formal/Licitacoes.lean:496` |
| `Licitacoes` | `art163iii_impossibilidade_reabilitacao_antecipada_piso` | public | `kernel-lean` | `scripts/formal/lean/Formal/Licitacoes.lean:525` |
| `Licitacoes` | `art163iii_reabilitacao_antecipada_possivel_acima_piso` | public | `kernel-lean` | `scripts/formal/lean/Formal/Licitacoes.lean:534` |
| `Licitacoes` | `art156par3_multa_factibilidade_e_limiar_centavos` | public | `kernel-lean` | `scripts/formal/lean/Formal/Licitacoes.lean:543` |
| `Licitacoes` | `art156_ato_infracao_grave_exige_ritos_e_competencia` | public | `kernel-lean` | `scripts/formal/lean/Formal/Licitacoes.lean:552` |
| `Licitacoes` | `art55_nucleo_conflito_equiv_prazosDistintos` | public | `kernel-lean` | `scripts/formal/lean/Formal/Licitacoes.lean:695` |
| `Licitacoes` | `art55_politicas_concordam_sem_conflito` | public | `kernel-lean` | `scripts/formal/lean/Formal/Licitacoes.lean:707` |
| `Licitacoes` | `art55_sensibilidade_politicas_divergencia_exata` | public | `kernel-lean` | `scripts/formal/lean/Formal/Licitacoes.lean:727` |
| `Licitacoes` | `art55_testemunha_divergencia_politicas_e_calendario_art183` | public | `kernel-lean` | `scripts/formal/lean/Formal/Licitacoes.lean:754` |
| `Licitacoes` | `art183_prorrogacao_nunca_antecipa` | public | `kernel-lean` | `scripts/formal/lean/Formal/Licitacoes.lean:793` |
| `Licitacoes` | `art183_dias_uteis_ge_dias_corridos` | public | `kernel-lean` | `scripts/formal/lean/Formal/Licitacoes.lean:800` |
| `Licitacoes` | `art183_dias_uteis_estritamente_crescente` | public | `kernel-lean` | `scripts/formal/lean/Formal/Licitacoes.lean:805` |
| `Licitacoes` | `buscarDiaUtil_eh_dia_util` | private | `kernel-lean` | `scripts/formal/lean/Formal/Licitacoes.lean:809` |
| `Licitacoes` | `art183_dias_uteis_termina_em_dia_util` | public | `kernel-lean` | `scripts/formal/lean/Formal/Licitacoes.lean:836` |
| `Lindb` | `vigencia_lc95_art8par1` | public | `kernel-lean` | `scripts/formal/lean/Formal/Lindb.lean:82` |
| `Lindb` | `lindb_art1_padrao_45` | public | `kernel-lean` | `scripts/formal/lean/Formal/Lindb.lean:90` |
| `Lindb` | `lindb_art1par3_republicacao_reinicia` | public | `kernel-lean` | `scripts/formal/lean/Formal/Lindb.lean:100` |
| `Lindb` | `lindb_art1par4_republicacao_na_vigencia_nao_reinicia` | public | `kernel-lean` | `scripts/formal/lean/Formal/Lindb.lean:112` |
| `Lindb` | `exemplo_vacatio_lei13964` | public | `kernel-lean` | `scripts/formal/lean/Formal/Lindb.lean:123` |
| `Lindb` | `maxDataRevogacao_some_of_mem` | private | `kernel-lean` | `scripts/formal/lean/Formal/Lindb.lean:199` |
| `Lindb` | `maxDataRestauracao_none_of_forall` | private | `kernel-lean` | `scripts/formal/lean/Formal/Lindb.lean:221` |
| `Lindb` | `maxDataRestauracao_some_of_mem` | private | `kernel-lean` | `scripts/formal/lean/Formal/Lindb.lean:240` |
| `Lindb` | `maxDataRevogacao_le_of_forall` | private | `kernel-lean` | `scripts/formal/lean/Formal/Lindb.lean:262` |
| `Lindb` | `lindb_art2par3_sem_repristinacao_automatica` | public | `kernel-lean` | `scripts/formal/lean/Formal/Lindb.lean:295` |
| `Lindb` | `lindb_art2par3_repristinacao_expressa` | public | `kernel-lean` | `scripts/formal/lean/Formal/Lindb.lean:312` |
| `Lindb` | `divergencia_lindb_vs_repristinacao_automatica` | public | `kernel-lean` | `scripts/formal/lean/Formal/Lindb.lean:334` |
| `Lindb` | `maxDataRevogacao_disposicaoAPar_insert` | private | `kernel-lean` | `scripts/formal/lean/Formal/Lindb.lean:353` |
| `Lindb` | `maxDataRestauracao_disposicaoAPar_insert` | private | `kernel-lean` | `scripts/formal/lean/Formal/Lindb.lean:362` |
| `Lindb` | `lindb_art2par2_disposicao_a_par_nao_revoga` | public | `kernel-lean` | `scripts/formal/lean/Formal/Lindb.lean:375` |
| `Lindb` | `exemplo_lindb_art1par1_exterior_3_meses` | public | `kernel-lean` | `scripts/formal/lean/Formal/Lindb.lean:395` |
| `Lindb` | `lindb_art1par4_correcao_como_lei_nova` | public | `kernel-lean` | `scripts/formal/lean/Formal/Lindb.lean:416` |
| `Nucleo` | `buscarDiaUtil_avanca_ge` | public | `kernel-lean` | `scripts/formal/lean/Formal/Nucleo.lean:67` |
| `Nucleo` | `buscarDiaUtil_recua_le` | public | `kernel-lean` | `scripts/formal/lean/Formal/Nucleo.lean:78` |
| `Nucleo` | `avancarDiasUteis_estritamente_crescente` | public | `kernel-lean` | `scripts/formal/lean/Formal/Nucleo.lean:89` |
| `Nucleo` | `recuarDiasUteis_estritamente_decrescente` | public | `kernel-lean` | `scripts/formal/lean/Formal/Nucleo.lean:95` |
| `Nucleo` | `avancarDiasUteis_ge_corridos` | public | `kernel-lean` | `scripts/formal/lean/Formal/Nucleo.lean:101` |
| `Nucleo` | `divergencia_contagem_meses_lei810_vs_art183par3` | public | `kernel-lean` | `scripts/formal/lean/Formal/Nucleo.lean:109` |
| `Nucleo` | `dispararRegras_congr` | public | `kernel-lean` | `scripts/formal/lean/Formal/Nucleo.lean:188` |
| `Nucleo` | `aplicar_congr` | public | `kernel-lean` | `scripts/formal/lean/Formal/Nucleo.lean:198` |
| `Nucleo` | `mem_dispararRegras_iff` | public | `kernel-lean` | `scripts/formal/lean/Formal/Nucleo.lean:204` |
| `Nucleo` | `aplicar_vazio_iff` | public | `kernel-lean` | `scripts/formal/lean/Formal/Nucleo.lean:217` |
| `Nucleo` | `aplicar_conflito_se_valores_distintos` | public | `kernel-lean` | `scripts/formal/lean/Formal/Nucleo.lean:256` |
| `Nucleo` | `existe_false_of_all_false` | private | `kernel-lean` | `scripts/formal/lean/Formal/Nucleo.lean:299` |
| `Nucleo` | `aplicar_conflito_tem_par_distinto` | public | `kernel-lean` | `scripts/formal/lean/Formal/Nucleo.lean:309` |
| `Nucleo` | `operacional_preserva_unico` | public | `kernel-lean` | `scripts/formal/lean/Formal/Nucleo.lean:367` |
| `Nucleo` | `operacional_preserva_confluencia` | public | `kernel-lean` | `scripts/formal/lean/Formal/Nucleo.lean:371` |
| `Nucleo` | `operacional_invariancia_entre_politicas_sem_indeterminacao` | public | `kernel-lean` | `scripts/formal/lean/Formal/Nucleo.lean:375` |
| `Nucleo` | `operacional_politica_neutra_expoe_indeterminacao` | public | `kernel-lean` | `scripts/formal/lean/Formal/Nucleo.lean:381` |
| `Nucleo` | `versao_invisivel_antes_publicacao` | public | `kernel-lean` | `scripts/formal/lean/Formal/Nucleo.lean:410` |
| `Nucleo` | `versao_inaplicavel_antes_efeitos` | public | `kernel-lean` | `scripts/formal/lean/Formal/Nucleo.lean:418` |
| `Nucleo` | `versao_inaplicavel_a_partir_termino` | public | `kernel-lean` | `scripts/formal/lean/Formal/Nucleo.lean:426` |
| `Nucleo` | `produzEfeitosEm_implica_vigente` | public | `kernel-lean` | `scripts/formal/lean/Formal/Nucleo.lean:451` |
| `Nucleo` | `vigente_sem_efeitos_antes_efeitosInicio` | public | `kernel-lean` | `scripts/formal/lean/Formal/Nucleo.lean:460` |
| `Nucleo` | `produzEfeitosEm_com_efeitos_retroativos` | public | `kernel-lean` | `scripts/formal/lean/Formal/Nucleo.lean:476` |
| `Nucleo` | `produzEfeitosEm_false_a_partir_termino` | public | `kernel-lean` | `scripts/formal/lean/Formal/Nucleo.lean:496` |
| `Nucleo` | `maisRestritivo_spec` | public | `kernel-lean` | `scripts/formal/lean/Formal/Nucleo.lean:560` |
| `Nucleo` | `intervaloVazio_iff` | public | `kernel-lean` | `scripts/formal/lean/Formal/Nucleo.lean:583` |
| `Nucleo` | `intervaloBuraco_iff` | public | `kernel-lean` | `scripts/formal/lean/Formal/Nucleo.lean:649` |
| `Nucleo` | `intervaloBuraco_isSome_iff` | public | `kernel-lean` | `scripts/formal/lean/Formal/Nucleo.lean:674` |
| `Nucleo` | `intervaloIntersecao_correto` | public | `kernel-lean` | `scripts/formal/lean/Formal/Nucleo.lean:693` |
| `Nucleo` | `proximoDiaUtilFds_ge` | public | `kernel-lean` | `scripts/formal/lean/Formal/Nucleo.lean:752` |
| `Nucleo` | `proximoDiaUtilFds_eh_dia_util` | public | `kernel-lean` | `scripts/formal/lean/Formal/Nucleo.lean:761` |
| `Nucleo` | `prazoCorridoFds_ge_corrido` | public | `kernel-lean` | `scripts/formal/lean/Formal/Nucleo.lean:778` |
| `Parametros14133` | `cadeia_art182_sem_lacuna_nem_conflito_2021_2026` | public | `kernel-lean` | `scripts/formal/lean/Formal/Parametros14133.lean:208` |
| `Parametros14133` | `virada_2025_2026_e_bitemporalidade_decreto_12807` | public | `kernel-lean` | `scripts/formal/lean/Formal/Parametros14133.lean:306` |
| `Parametros14133` | `arredondamento_ipcae_quebra_proporcao_2_para_1` | public | `kernel-lean` | `scripts/formal/lean/Formal/Parametros14133.lean:316` |
| `Parametros14133` | `metade_art75II_decreto_12807_impar_em_centavos` | public | `kernel-lean` | `scripts/formal/lean/Formal/Parametros14133.lean:325` |
| `Parametros14133` | `lc238_2026_vigente_sem_efeitos_em_2026` | public | `kernel-lean` | `scripts/formal/lean/Formal/Parametros14133.lean:332` |
| `Parametros14133` | `descompasso_temporal_lc238_2027_vs_2028` | public | `kernel-lean` | `scripts/formal/lean/Formal/Parametros14133.lean:341` |
| `Prazos` | `CalendarioVivo.janela_pos` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prazos.lean:92` |
| `Prazos` | `proximoUtil_ge` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prazos.lean:97` |
| `Prazos` | `proximoUtil_eq_self_se_util` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prazos.lean:108` |
| `Prazos` | `proximoUtil_gt_se_nao_util` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prazos.lean:115` |
| `Prazos` | `proximoUtil_eh_util_de_testemunha` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prazos.lean:125` |
| `Prazos` | `proximoUtil_nenhum_antes` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prazos.lean:150` |
| `Prazos` | `proximoUtil_congr` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prazos.lean:170` |
| `Prazos` | `contarUteisNat_add` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prazos.lean:181` |
| `Prazos` | `contarUteisNat_eq_zero` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prazos.lean:201` |
| `Prazos` | `contarUteisEntre_add` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prazos.lean:217` |
| `Prazos` | `contarUteisEntre_proximoUtil` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prazos.lean:234` |
| `Prazos` | `avancarUteis_eh_dia_util` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prazos.lean:257` |
| `Prazos` | `vencimentoUteisCpc_eh_dia_util` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prazos.lean:268` |
| `Prazos` | `vencimentoCorridosProrrogado_eh_dia_util` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prazos.lean:280` |
| `Prazos` | `avancarUteis_succ_gt` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prazos.lean:288` |
| `Prazos` | `avancarUteis_estritamente_crescente_n` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prazos.lean:295` |
| `Prazos` | `avancarUteis_monotono_n` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prazos.lean:309` |
| `Prazos` | `vencimentoUteisCpc_monotono_n` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prazos.lean:318` |
| `Prazos` | `proximoUtil_monotono_data` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prazos.lean:324` |
| `Prazos` | `avancarUteis_monotono_data` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prazos.lean:338` |
| `Prazos` | `vencimentoUteisCpc_monotono_data` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prazos.lean:347` |
| `Prazos` | `vencimentoCorridosProrrogado_monotono_n` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prazos.lean:354` |
| `Prazos` | `vencimentoCorridosProrrogado_monotono_data` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prazos.lean:362` |
| `Prazos` | `avancarUteis_exclui_comeco` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prazos.lean:374` |
| `Prazos` | `avancarUteis_independe_util_comeco` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prazos.lean:379` |
| `Prazos` | `avancarUteis_contarUteisEntre_exato` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prazos.lean:391` |
| `Prazos` | `vencimentoUteisCpc_contarUteisEntre_exato` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prazos.lean:411` |
| `Prazos` | `vencimentoUteisCpc_um_dia_eq_inicioContagem` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prazos.lean:417` |
| `Prazos` | `avancarUteis_add` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prazos.lean:428` |
| `Prazos` | `avancarUteis_dobra` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prazos.lean:439` |
| `Prazos` | `vencimentoUteisCpc_dobra` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prazos.lean:447` |
| `Prazos` | `avancarUteis_eq_corridos_se_todos_uteis` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prazos.lean:469` |
| `Prazos` | `avancarUteis_ge_corridos_passo` | private | `kernel-lean` | `scripts/formal/lean/Formal/Prazos.lean:485` |
| `Prazos` | `avancarUteis_prefix_eq_corridos` | private | `kernel-lean` | `scripts/formal/lean/Formal/Prazos.lean:494` |
| `Prazos` | `avancarUteis_nao_eq_corridos_se_existe_nao_util` | private | `kernel-lean` | `scripts/formal/lean/Formal/Prazos.lean:514` |
| `Prazos` | `avancarUteis_ne_corridos_implica_nao_util` | private | `kernel-lean` | `scripts/formal/lean/Formal/Prazos.lean:532` |
| `Prazos` | `corridos_nominal_ne_uteis_iff_existe_nao_util` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prazos.lean:553` |
| `Prazos` | `corridos_prorrogado_ne_uteis_implica_existe_nao_util` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prazos.lean:561` |
| `PrazosCodigos` | `proximoUtil_le_de_util` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:84` |
| `PrazosCodigos` | `avancarUteis_ge_corridos` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:93` |
| `PrazosCodigos` | `prazoDobradoCpc_eq_2n` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:130` |
| `PrazosCodigos` | `prazoDobradoCpc_eq_composicao` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:134` |
| `PrazosCodigos` | `prazoDobradoCpc_eh_dia_util` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:140` |
| `PrazosCodigos` | `prazoDobradoCpc_monotono_n` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:145` |
| `PrazosCodigos` | `prazoDobradoCpc_monotono_data` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:150` |
| `PrazosCodigos` | `prazoDobradoCpc_ge_simples` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:155` |
| `PrazosCodigos` | `vencimentoArt229_autos_fisicos_eq_dobra` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:160` |
| `PrazosCodigos` | `vencimentoArt229_autos_fisicos_eq_composicao` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:166` |
| `PrazosCodigos` | `vencimentoArt229_autos_eletronicos_sem_dobra` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:174` |
| `PrazosCodigos` | `vencimentoArt229_eh_dia_util` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:180` |
| `PrazosCodigos` | `vencimentoArt229_monotono_n` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:186` |
| `PrazosCodigos` | `vencimentoArt229_monotono_data` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:194` |
| `PrazosCodigos` | `vencimentoArt180_eq_2n` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:201` |
| `PrazosCodigos` | `vencimentoArt180_eq_composicao` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:204` |
| `PrazosCodigos` | `vencimentoArt180_eh_dia_util` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:210` |
| `PrazosCodigos` | `vencimentoArt180_monotono_n` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:215` |
| `PrazosCodigos` | `vencimentoArt180_monotono_data` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:220` |
| `PrazosCodigos` | `vencimentoArt183_eq_2n` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:225` |
| `PrazosCodigos` | `vencimentoArt183_eq_composicao` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:228` |
| `PrazosCodigos` | `vencimentoArt183_eh_dia_util` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:234` |
| `PrazosCodigos` | `vencimentoArt183_monotono_n` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:239` |
| `PrazosCodigos` | `vencimentoArt183_monotono_data` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:244` |
| `PrazosCodigos` | `vencimentoArt186_eq_2n` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:249` |
| `PrazosCodigos` | `vencimentoArt186_eq_composicao` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:252` |
| `PrazosCodigos` | `vencimentoArt186_eh_dia_util` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:258` |
| `PrazosCodigos` | `vencimentoArt186_monotono_n` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:263` |
| `PrazosCodigos` | `vencimentoArt186_monotono_data` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:268` |
| `PrazosCodigos` | `embargos_lt_recurso_cpc` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:273` |
| `PrazosCodigos` | `vencimentoCpp798_eh_dia_util` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:286` |
| `PrazosCodigos` | `vencimentoCpp798_ge_nominal` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:291` |
| `PrazosCodigos` | `vencimentoCpp798_exclui_comeco` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:295` |
| `PrazosCodigos` | `vencimentoCpp798_monotono_n` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:301` |
| `PrazosCodigos` | `vencimentoCpp798_monotono_data` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:308` |
| `PrazosCodigos` | `vencimentoCpp798_le_vencimentoUteisCpc` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:315` |
| `PrazosCodigos` | `vencimentoCpp798_eq_nominal_se_termo_util` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:327` |
| `PrazosCodigos` | `avancarCpp798A_ge_corridos` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:342` |
| `PrazosCodigos` | `avancarCpp798A_eq_corridos_sem_suspensao` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:352` |
| `PrazosCodigos` | `vencimentoCpp798A_eq_cpp798_sem_suspensao` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:365` |
| `PrazosCodigos` | `vencimentoCpp798A_eh_dia_util` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:372` |
| `PrazosCodigos` | `vencimentoCpp798A_exclui_comeco` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:377` |
| `PrazosCodigos` | `vencimentoCpp798_le_vencimentoCpp798A` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:385` |
| `PrazosCodigos` | `avancarCpp798A_le_avancarUteis` | private | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:391` |
| `PrazosCodigos` | `vencimentoCpp798A_le_vencimentoUteisCpc` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:419` |
| `PrazosCodigos` | `vencimentoCpp798A_monotono_n` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:441` |
| `PrazosCodigos` | `vencimentoCpp798A_monotono_data` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:467` |
| `PrazosCodigos` | `publicacaoDje_eh_dia_util` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:495` |
| `PrazosCodigos` | `publicacaoDje_gt_disp` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:500` |
| `PrazosCodigos` | `vencimentoDjeCpc_eh_dia_util` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:506` |
| `PrazosCodigos` | `vencimentoDjeCpc_eq_avancar_n_mais_1` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:511` |
| `PrazosCodigos` | `vencimentoDjeCpc_eq_cpc_n_mais_1_se_disp_util` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:529` |
| `PrazosCodigos` | `vencimentoDjeCpc_monotono_n` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:538` |
| `PrazosCodigos` | `vencimentoDjeCpc_monotono_data` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:543` |
| `PrazosCodigos` | `vencimentoDjeCpc_gt_publicacao` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:550` |
| `PrazosCodigos` | `termoInicialArt231_ge_evento` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:593` |
| `PrazosCodigos` | `termoInicialArt231_monotono_data` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:607` |
| `PrazosCodigos` | `vencimentoArt231_eh_dia_util` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:621` |
| `PrazosCodigos` | `vencimentoArt231_monotono_n` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:626` |
| `PrazosCodigos` | `vencimentoArt231_monotono_data` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:631` |
| `PrazosCodigos` | `vencimentoClt775_eq_uteis` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:662` |
| `PrazosCodigos` | `vencimentoClt775_eh_dia_util` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:665` |
| `PrazosCodigos` | `vencimentoClt775_monotono_n` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:670` |
| `PrazosCodigos` | `vencimentoClt775_monotono_data` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:675` |
| `PrazosCodigos` | `vencimentoClt775_exclui_comeco` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:680` |
| `PrazosCodigos` | `vencimentoJec12A_eq_uteis` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:689` |
| `PrazosCodigos` | `vencimentoJec12A_eh_dia_util` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:692` |
| `PrazosCodigos` | `vencimentoJec12A_monotono_n` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:697` |
| `PrazosCodigos` | `vencimentoJec12A_monotono_data` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:702` |
| `PrazosCodigos` | `vencimentoJec12A_exclui_comeco` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:707` |
| `PrazosCodigos` | `vencimentoLei9784Art66_eh_dia_util` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:712` |
| `PrazosCodigos` | `vencimentoLei9784Art66_exclui_comeco` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:717` |
| `PrazosCodigos` | `vencimentoLei9784Art66_ge_nominal` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:722` |
| `PrazosCodigos` | `vencimentoLei9784Art66_monotono_n` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:727` |
| `PrazosCodigos` | `vencimentoLei9784Art66_monotono_data` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:732` |
| `PrazosCodigos` | `vencimentoLei9784Art66_le_vencimentoUteisCpc` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:737` |
| `PrazosCodigos` | `vencimentoPafArt5_eh_dia_util` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:742` |
| `PrazosCodigos` | `vencimentoPafArt5_exclui_comeco` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:753` |
| `PrazosCodigos` | `vencimentoPafArt5_monotono_n` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:765` |
| `PrazosCodigos` | `vencimentoPafArt5_monotono_data` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:785` |
| `PrazosCodigos` | `vencimentoCpp798_le_vencimentoPafArt5` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:801` |
| `PrazosCodigos` | `vencimentoPafArt5_le_vencimentoUteisCpc` | public | `kernel-lean` | `scripts/formal/lean/Formal/PrazosCodigos.lean:816` |
| `Prioridade` | `excecoesAciclicas_implica_irreflexivas` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prioridade.lean:85` |
| `Prioridade` | `alcancavel_rank_gt` | private | `kernel-lean` | `scripts/formal/lean/Formal/Prioridade.lean:90` |
| `Prioridade` | `excecoesAciclicas_de_rank` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prioridade.lean:101` |
| `Prioridade` | `excecoesAciclicas_nil` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prioridade.lean:109` |
| `Prioridade` | `aplicarComPrioridade_nil` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prioridade.lean:113` |
| `Prioridade` | `aplicarComPrioridade_congr` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prioridade.lean:120` |
| `Prioridade` | `mem_filtrarDerrotadas_iff` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prioridade.lean:126` |
| `Prioridade` | `aplicarComPrioridade_eq_aplicar_sem_excecao_aplicavel` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prioridade.lean:133` |
| `Prioridade` | `existe_max_rank` | private | `kernel-lean` | `scripts/formal/lean/Formal/Prioridade.lean:145` |
| `Prioridade` | `aplicarComPrioridade_nao_cria_lacuna_de_rank` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prioridade.lean:166` |
| `Prioridade` | `aplicarComPrioridade_preserva_conflito_sem_prioridade` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prioridade.lean:208` |
| `Prioridade` | `aplicarComPrioridade_resolve_com_conclusao_unica` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prioridade.lean:255` |
| `Prioridade` | `aplicarComPrioridade_resolve_par_geral_excecao` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prioridade.lean:289` |
| `Prioridade` | `pontosEmConflito_nil_iff` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prioridade.lean:306` |
| `Prioridade` | `excecoesReformaLC214_aciclicas` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prioridade.lean:422` |
| `Prioridade` | `reforma_regras_existentes_sem_conflito_no_dominio` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prioridade.lean:431` |
| `Prioridade` | `reforma_lc214_art347_isolado_resolvido_por_excecao` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prioridade.lean:439` |
| `Prioridade` | `reforma_tensao_adct127_vs_lc214_art347_combustiveis_explicita` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prioridade.lean:454` |
| `Prioridade` | `licitacoes_art55_conflitos_sem_prioridade_exaustivos` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prioridade.lean:494` |
| `Prioridade` | `excecoesArt55Par1_aciclicas` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prioridade.lean:553` |
| `Prioridade` | `licitacoes_art55_par1_excecao_resolve_sem_conflito` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prioridade.lean:560` |
| `Prioridade` | `dispensa_art48_lc238_conflitos_sem_prioridade_exatos` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prioridade.lean:588` |
| `Prioridade` | `excecoesArt49IV_aciclicas` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prioridade.lean:656` |
| `Prioridade` | `dispensa_art49_IV_cadeia_excecao_sem_conflito` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prioridade.lean:662` |
| `Prioridade` | `excecoesEsferas_aciclicas` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prioridade.lean:897` |
| `Prioridade` | `esferas_prioridade_sem_conflito_e_coincide_eficaciaEm` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prioridade.lean:969` |
| `Prioridade` | `excecoesLindbVacatio_aciclicas` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prioridade.lean:1035` |
| `Prioridade` | `lindb_vacatio_sem_conflito_e_coincide_modelo` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prioridade.lean:1055` |
| `Prioridade` | `excecoesLindbVigencia_aciclicas` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prioridade.lean:1134` |
| `Prioridade` | `lindb_vigencia_sem_conflito_e_coincide_vigenteEm` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prioridade.lean:1150` |
| `Prioridade` | `auditoria_prioridade_cinco_modulos` | public | `kernel-lean` | `scripts/formal/lean/Formal/Prioridade.lean:1173` |
| `ReformaTributaria` | `tributoValor_eq_iff` | public | `kernel-lean` | `scripts/formal/lean/Formal/ReformaTributaria.lean:250` |
| `ReformaTributaria` | `condTransicao_denota_eq_legado` | public | `kernel-lean` | `scripts/formal/lean/Formal/ReformaTributaria.lean:257` |
| `ReformaTributaria` | `regrasTransicao_aplica_equiv_legado` | public | `kernel-lean` | `scripts/formal/lean/Formal/ReformaTributaria.lean:291` |
| `ReformaTributaria` | `regrasTransicao_aplicar_eq_legado` | public | `kernel-lean` | `scripts/formal/lean/Formal/ReformaTributaria.lean:305` |
| `ReformaTributaria` | `transicao_2026_2028_ec132_e_lc214_confluem` | public | `kernel-lean` | `scripts/formal/lean/Formal/ReformaTributaria.lean:338` |
| `ReformaTributaria` | `transicao_cbs_combustivel_2027_2028_so_adct127` | public | `kernel-lean` | `scripts/formal/lean/Formal/ReformaTributaria.lean:349` |
| `ReformaTributaria` | `transicao_vazia_fora_2026_2028` | public | `kernel-lean` | `scripts/formal/lean/Formal/ReformaTributaria.lean:357` |
| `ReformaTributaria` | `soma_ibs_cbs_2026_um_por_cento` | public | `kernel-lean` | `scripts/formal/lean/Formal/ReformaTributaria.lean:385` |
| `ReformaTributaria` | `soma_ibs_cbs_2027_2028_neutra` | public | `kernel-lean` | `scripts/formal/lean/Formal/ReformaTributaria.lean:393` |
| `ReformaTributaria` | `reducao_icms_iss_2029_2032_adct128_e_lc214_confluem` | public | `kernel-lean` | `scripts/formal/lean/Formal/ReformaTributaria.lean:442` |
| `ReformaTributaria` | `reducao_vazia_fora_2029_2032` | public | `kernel-lean` | `scripts/formal/lean/Formal/ReformaTributaria.lean:453` |
| `ReformaTributaria` | `transicao_icms_iss_2026_2033_monotona_e_extincao_2033` | public | `kernel-lean` | `scripts/formal/lean/Formal/ReformaTributaria.lean:526` |
| `ReformaTributaria` | `marcos_cronologicos_reforma_estritos` | public | `kernel-lean` | `scripts/formal/lean/Formal/ReformaTributaria.lean:562` |
| `ReformaTributaria` | `ec132_art23_vigencia_escalonada` | public | `kernel-lean` | `scripts/formal/lean/Formal/ReformaTributaria.lean:578` |
| `ReformaTributaria` | `lc214_art544_vigencia_vs_efeitos` | public | `kernel-lean` | `scripts/formal/lean/Formal/ReformaTributaria.lean:612` |
| `ReformaTributaria` | `lc227_posterga_efeitos_lc214_art544_incIII` | public | `kernel-lean` | `scripts/formal/lean/Formal/ReformaTributaria.lean:653` |
| `ReformaTributaria` | `lc227_revogacao_art181_e_efeitos_art182` | public | `kernel-lean` | `scripts/formal/lean/Formal/ReformaTributaria.lean:687` |
| `ReformaTributariaDefinitiva` | `rsf61_cbs_2027_efetiva_e_neutralidade` | public | `kernel-lean` | `scripts/formal/lean/Formal/ReformaTributariaDefinitiva.lean:99` |
| `ReformaTributariaDefinitiva` | `rsf61_compras_publicas_2027` | public | `kernel-lean` | `scripts/formal/lean/Formal/ReformaTributariaDefinitiva.lean:112` |
| `ReformaTributariaDefinitiva` | `art473_conserva_carga_total` | public | `kernel-lean` | `scripts/formal/lean/Formal/ReformaTributariaDefinitiva.lean:137` |
| `ReformaTributariaDefinitiva` | `regrasFaseReforma_particao_exata` | public | `kernel-lean` | `scripts/formal/lean/Formal/ReformaTributariaDefinitiva.lean:188` |
| `ReformaTributariaDefinitiva` | `conservacao_substituicao_icms_iss_ibs` | public | `kernel-lean` | `scripts/formal/lean/Formal/ReformaTributariaDefinitiva.lean:233` |
| `ReformaTributariaDefinitiva` | `receita_base_fator_inverso_migracao` | public | `kernel-lean` | `scripts/formal/lean/Formal/ReformaTributariaDefinitiva.lean:251` |
| `ReformaTributariaDefinitiva` | `aliquotaEfetivaEnte_fallback_referencia` | public | `kernel-lean` | `scripts/formal/lean/Formal/ReformaTributariaDefinitiva.lean:267` |
| `ReformaTributariaDefinitiva` | `regime_diferenciado_distributividade_exata` | public | `kernel-lean` | `scripts/formal/lean/Formal/ReformaTributariaDefinitiva.lean:278` |
| `ReformaTributariaDefinitiva` | `aliquota_referencia_estavel_a_partir_2033` | public | `kernel-lean` | `scripts/formal/lean/Formal/ReformaTributariaDefinitiva.lean:293` |
| `ReformaTributariaDefinitiva` | `retencao_ibs_2033_2078_decresce_2pp_e_zera_2078` | public | `kernel-lean` | `scripts/formal/lean/Formal/ReformaTributariaDefinitiva.lean:313` |
| `ReformaTributariaDefinitiva` | `teto_cgibs_2029_2032_estritamente_decrescente` | public | `kernel-lean` | `scripts/formal/lean/Formal/ReformaTributariaDefinitiva.lean:355` |
| `ReformaTributariaDefinitiva` | `servicos_financeiros_2029_2033_crescente` | public | `kernel-lean` | `scripts/formal/lean/Formal/ReformaTributariaDefinitiva.lean:373` |
| `ReformaTributariaDefinitiva` | `calcularImpostoBps_truncar_eq_cenarios` | public | `kernel-lean` | `scripts/formal/lean/Formal/ReformaTributariaDefinitiva.lean:404` |
| `ReformaTributariaDefinitiva` | `calcularImpostoBps_truncar_le_halfEven_e_diff_le_1` | public | `kernel-lean` | `scripts/formal/lean/Formal/ReformaTributariaDefinitiva.lean:408` |
| `ReformaTributariaDefinitiva` | `calcularImpostoBps_coincide_se_exato` | public | `kernel-lean` | `scripts/formal/lean/Formal/ReformaTributariaDefinitiva.lean:417` |
| `ReformaTributariaDefinitiva` | `cenarios_1M_truncar_eq_halfEven` | public | `kernel-lean` | `scripts/formal/lean/Formal/ReformaTributariaDefinitiva.lean:424` |
| `ReformaTributariaDefinitiva` | `testemunha_divergencia_arredondamento_cbs2027` | public | `kernel-lean` | `scripts/formal/lean/Formal/ReformaTributariaDefinitiva.lean:432` |

## Itens com nível `revisado-por-ia` (0)

Nenhum item possui o nível `revisado-por-ia` neste inventário: nenhum registro em `scripts/formal/avaliacao/revisoes.jsonl` cumpriu integralmente o protocolo de `scripts/formal/avaliacao/conferir_revisoes.py` com validação contra `--textos-oficiais` (leituras existentes sem `--textos-oficiais` permanecem bloqueadas, conforme `REVISAO.md`).

## Reprodução e conferência

```sh
python3 scripts/formal/gerar_niveis.py --conferir
```

Detalhes de cada camada: [`scripts/formal/README.md`](scripts/formal/README.md).
