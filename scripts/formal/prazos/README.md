# Motor de prazos processuais (`prazos`) — 1ª onda (CPC arts. 219, 220 e 224)

> **Aviso explícito de garantia:** este módulo **não** "prova que o prazo do caso está certo". Cada componente possui exatamente um nível de garantia conforme o catálogo canônico de [`NIVEIS.md`](../../../NIVEIS.md): há teoremas universais checados no kernel do Lean 4 (`kernel-lean`), harnesses aritméticos em Kani (`kani`), testes determinísticos e conferência diferencial (`teste`), dados normativos curados com fonte oficial (**não é prova**) e código de parser/CLI que é apenas cálculo (**sem prova formal**). Além disso, a ponte Aeneas entre o código de `scripts/formal/prazos/` e `Formal.Prazos` ainda está **aberta** para onda futura.

---

## Sumário rápido por camada e nível de garantia

| Componente | Arquivo(s) | Nível em `NIVEIS.md` | É prova formal? | O que garante / o que não garante |
|---|---|---|---|---|
| Modelo abstrato de prazos CPC | [`Formal/Prazos.lean`](../lean/Formal/Prazos.lean) | `kernel-lean` | **Sim** (no modelo) | 34 teoremas universais públicos (+ 4 lemas `private`) sobre `avancarUteis`, `vencimentoUteisCpc`, `vencimentoCorridosProrrogado` e `contarUteisEntre`, para todo `util`, `janela`, `data` e `n`. Não prova fidelidade da leitura do CPC nem ligação direta com o binário `prazos`. |
| Âncoras do CPC no acervo | [`Formal/Prazos.lean`](../lean/Formal/Prazos.lean) + [`verificar_ponte_lean.py`](../verificar_ponte_lean.py) | `teste` | **Não** | Confere que os 5 dispositivos do CPC citados (`arts. 219, 220, 224 caput, § 1º, § 3º`) existem nas linhas indicadas de [`br-federal-lei-2015-03-16-13105.md`](../../../federal/br-federal-lei-2015-03-16-13105.md). Não prova fidelidade jurídica da interpretação. |
| Núcleo puro compartilhado (`dias`, `dia_semana`, `data_valida`) | [`nucleo-legal/src/lib.rs`](../nucleo-legal/src/lib.rs) + [`Refinamento.lean`](../lean-aeneas/Refinamento.lean) | `kernel-lean+aeneas` e `kani` | **Sim** (nas faixas declaradas) | Refinamento Rust → Lean e ausência de pânico/overflow para calendário civil, `dia_semana` e `data_valida`. Não cobre `de_dias`, `pascoa_gregoriana` nem `calcular_prazo`. |
| Harnesses Kani de `prazos` | [`src/data.rs`](src/data.rs), [`src/pascoa.rs`](src/pascoa.rs), [`src/calendario.rs`](src/calendario.rs) | `kani` | **Sim** (nos domínios assumidos) | 4 harnesses `#[kani::proof]` (ida e volta de `de_dias`/`para_dias` em `1900..=2200`, Páscoa gregoriana em `1583..=2200`, extremos de `intervalo_anual_contem`). Não cobre JSON, filtragem nem loop de `calcular_prazo`. |
| Ponte Aeneas de `prazos` → `Formal.Prazos` | *(aberta para onda futura)* | — | **Não existe ainda** | `de_dias`, `pascoa_gregoriana` e `calcular_prazo` ainda **não** têm prova Aeneas ligando o Rust a `Formal.Prazos`. |
| Validador de schema e fontes | [`validar_calendario.py`](../validar_calendario.py) + [`test_calendario.py`](../testes/test_calendario.py) | `teste` | **Não** | Checa esquema JSON, datas válidas, abrangências, unicidade de `id`, `sha256_trecho` e presença literal do trecho em `arquivo_corpus`. |
| Vetores reais e propriedades em Rust | [`vetores-2015-2026.json`](../dados/calendario/vetores-2015-2026.json) + [`tests/vetores_e_propriedades.rs`](tests/vetores_e_propriedades.rs) | `teste` | **Não** | Confere 57 vetores reais (2015–2026) e executa 720 amostras sobre 240 calendários sintéticos + varredura sistemática 2015–2030 sobre `nacionais.json`. |
| Conferência diferencial Rust × Lean | [`conferir_prazos_rust_lean.py`](../conferir_prazos_rust_lean.py) + [`PrazosMain.lean`](../lean/PrazosMain.lean) | `teste` | **Não** | Compara os 57 vetores entre `esperado`, `prazos lote` (Rust), `prazos_vetores` (Lean) e expansão independente do calendário em Python (incluindo 100% da trilha). |
| Dados de feriados e suspensões | [`schema.json`](../dados/calendario/schema.json) + [`nacionais.json`](../dados/calendario/nacionais.json) | dado com fonte oficial | **Não** | 17 registros normativos com URN LexML, link oficial, trecho literal e `sha256_trecho`. Não garante exaustividade fora do recorte nacional + Justiça Federal. |
| Parser JSON, trilha e CLI | [`src/calendario.rs`](src/calendario.rs), [`src/motor.rs`](src/motor.rs), [`src/main.rs`](src/main.rs) | apenas cálculo (`teste` nos testes de integração) | **Não** | Desserialização `serde_json`, filtragem por `FiltroAbrangencia`, montagem de `PassoTrilha` e CLI (`calcular`/`lote`). |

---

## 1. O que é teorema universal (`kernel-lean`)

O módulo [`Formal.Prazos`](../lean/Formal/Prazos.lean) formaliza a aritmética abstrata de contagem de prazos em dias úteis e dias corridos sobre um predicado arbitrário `util : Int → Bool` (e sua especialização `diaUtilCalendario naoUtil`), parametrizado pela hipótese universal de vivacidade `CalendarioVivo util janela` (`∀ z : Int, ∃ k < janela, util (z + k) = true`, capaz de cobrir inclusive o recesso de 32 dias do art. 220 do CPC para `janela ≥ 35`).

São **34 teoremas universais públicos** (mais 4 lemas `private` auxiliares em `avancarUteis_*`, totalizando 38 declarações auditadas em [`NIVEIS.md`](../../../NIVEIS.md)), todos quantificados universalmente (`∀ util, ∀ janela, ∀ data, ∀ n`), sem `sorry`, sem `native_decide` e sem `decide` em caso fixo, utilizando exclusivamente os axiomas padrão `[propext, Classical.choice, Quot.sound]` verificados por `lake build` (`#auditar_axiomas`), `lake env leanchecker --fresh Formal`, `lake check` e `lake comparator` (os 70 teoremas congelados de [`comparator.json`](../lean/comparator.json) cobrem os cinco módulos jurídicos anteriores; `Formal.Prazos` compila e passa na checagem completa do alvo `Formal` pelos mesmos verificadores de kernel):

| Grupo | Propriedade provada no modelo | Teoremas principais em [`Formal/Prazos.lean`](../lean/Formal/Prazos.lean) |
|---|---|---|
| **(a) Vencimento em dia útil** | Sob `CalendarioVivo util janela`, todo vencimento cai em dia útil (`util d = true`). | `avancarUteis_eh_dia_util` (`n ≥ 1`), `vencimentoUteisCpc_eh_dia_util` (`∀ n`), `vencimentoCorridosProrrogado_eh_dia_util` (`∀ n`) |
| **(b) Monotonicidade** | Aumentar `n` ou atrasar a data inicial nunca antecipa o vencimento; em `avancarUteis`, aumentar `n` desloca estritamente para frente. | `avancarUteis_succ_gt`, `avancarUteis_estritamente_crescente_n`, `avancarUteis_monotono_n`, `vencimentoUteisCpc_monotono_n`, `proximoUtil_monotono_data`, `avancarUteis_monotono_data`, `vencimentoUteisCpc_monotono_data`, `vencimentoCorridosProrrogado_monotono_n`, `vencimentoCorridosProrrogado_monotono_data` |
| **(c) CPC art. 224 (exclusão do começo e contagem exata)** | Para `n ≥ 1`, `avancarUteis` é estritamente posterior a `comeco`, independe de `util` em `≤ comeco`, o intervalo `(comeco, vencimento]` contém exatamente `n` dias úteis, e com `n = 1` em dia útil coincide com `inicioContagemCpc`. | `avancarUteis_exclui_comeco`, `avancarUteis_independe_util_comeco`, `avancarUteis_contarUteisEntre_exato`, `vencimentoUteisCpc_contarUteisEntre_exato`, `vencimentoUteisCpc_um_dia_eq_inicioContagem` |
| **(d) Dobra de prazo** | Aplicar a contagem de `n` dias úteis a partir do vencimento de `n` dias úteis equivale exatamente a contar `2n` dias úteis a partir do início. | `avancarUteis_add`, `avancarUteis_dobra`, `vencimentoUteisCpc_dobra` |
| **(e) Corridos vs. úteis** | A contagem nominal em corridos difere de `avancarUteis` se e somente se existir dia não útil em `(comeco, comeco + n]`; se `vencimentoCorridosProrrogado ≠ vencimentoUteisCpc` (com `util comeco = true`), existe ao menos um dia não útil em `(comeco, comeco + n]`. | `avancarUteis_eq_corridos_se_todos_uteis`, `corridos_nominal_ne_uteis_iff_existe_nao_util`, `corridos_prorrogado_ne_uteis_implica_existe_nao_util` *(apoiados por 4 lemas `private`)* |

**Âncoras no texto legal:** `Formal.Prazos` declara cinco constantes `Fonte` (`fonteCpcArt219`, `fonteCpcArt220`, `fonteCpcArt224Caput`, `fonteCpcArt224Par1` e `fonteCpcArt224Par3`) apontando para [`federal/br-federal-lei-2015-03-16-13105.md`](../../../federal/br-federal-lei-2015-03-16-13105.md), verificadas por [`verificar_ponte_lean.py`](../verificar_ponte_lean.py) (`checar_prazos`). Isso confere apenas que os trechos literais e números de linha existem no arquivo do acervo; **não** prova a fidelidade jurídica da formalização em Lean ao sentido normativo do CPC.

---

## 2. O que é provado por Kani (`kani`)

O crate `scripts/formal/prazos` contém **4 harnesses `#[kani::proof]`** (inventariados automaticamente em [`NIVEIS.md`](../../../NIVEIS.md), que soma estes 4 harnesses aos 24 de `scripts/formal/src/nucleo.rs`, totalizando **28** harnesses `kani`):

| Harness | Arquivo | Domínio assumido | Propriedade provada |
|---|---|---|---|
| `de_dias_ida_e_volta` | [`src/data.rs`](src/data.rs) | `ano ∈ 1900..=2200`, `mes ∈ 1..=12`, `dia ∈ 1..=31` | Para toda `Data::nova(a, m, d)` válida, `Data::de_dias(data.para_dias()) == data`. |
| `dias_de_dias_ida_e_volta` | [`src/data.rs`](src/data.rs) | `z ∈ dias(1900-01-01)..=dias(2200-12-31)` | Para todo inteiro `z` na faixa, `Data::de_dias(z).para_dias() == z` e `Data::nova` aceita os componentes reconstruídos. |
| `pascoa_gregoriana_valida_e_domingo` | [`src/pascoa.rs`](src/pascoa.rs) | `ano ∈ 1583..=2200` | `pascoa_gregoriana(ano)` retorna `Some(d)` com `d.ano == ano`, mês/dia nos limites gregorianos da Páscoa (`22–31/03` ou `01–25/04`) e `d.dia_semana() == 6` (domingo). |
| `intervalo_anual_contem_extremos` | [`src/calendario.rs`](src/calendario.rs) | `(im, id)` e `(fm, fd)` válidos em `2024` (ano bissexto) | `intervalo_anual_contem(im, id, fm, fd, im, id)` e `intervalo_anual_contem(im, id, fm, fd, fm, fd)` são ambos verdadeiros (inclusive na virada de ano `inicio > fim`). |

Adicionalmente, as funções [`nucleo_legal::dias`](../nucleo-legal/src/lib.rs), `dia_semana` e `data_valida` usadas por `src/data.rs` possuem provas no núcleo compartilhado (`scripts/formal/src/nucleo.rs` em `kani` e [`Refinamento.lean`](../lean-aeneas/Refinamento.lean) em `kernel-lean+aeneas`).

---

## 3. Enunciado aberto da ponte Aeneas (Rust → Lean)

O subprojeto [`lean-aeneas/`](../lean-aeneas/Refinamento.lean) **já** prova, via Charon + Aeneas no kernel do Lean 4, o refinamento de [`nucleo-legal/`](../nucleo-legal/src/lib.rs) para `div_euclid`, `rem_euclid`, `bissexto`, `dias_no_mes`, `data_valida`, `dias`, `somar_meses`, `primeiro_dia_mes_subsequente`, `vacatio_dias`, `em_intervalo_half_open`, `produz_efeitos_em`, intervalos inteiros e `dia_semana`/`proximo_dia_util_fds`/`prazo_corrido_fds`.

Entretanto, nesta **1ª onda**, as funções específicas do crate `scripts/formal/prazos` — em especial `Data::de_dias`, `pascoa_gregoriana`/`pascoa_dias`, `intervalo_anual_contem` e o motor `calcular_prazo` — **ainda não** estão ligadas por Aeneas a `Formal.Prazos` (pois o motor em `src/motor.rs` e `src/calendario.rs` usa `Vec`, `String`, `serde` e loops sobre `Calendario`, fora do subconjunto `no_std` traduzido pelo Charon).

**Enunciados abertos da ponte Aeneas para onda futura:**

1. Mover a aritmética pura sem alocação (`de_dias`, `pascoa_dias`, `intervalo_anual_contem`, passo puro `proximo_util`, `avancar_uteis` e `vencimento_corridos_prorrogado` sobre um oráculo/tabela ordenada de dias não úteis) para `nucleo-legal/src/lib.rs` (sem `std`, apenas inteiros, `Option`, tuplas e slices).
2. Provar em `Refinamento.lean` (nível `kernel-lean+aeneas`):
   - `de_dias_spec`: `de_dias (dias a m d) = ok (a, m, d)` e `dias (de_dias z) = ok z` na faixa civil sem overflow;
   - `pascoa_dias_spec`: coincidência de `pascoa_dias` com função especificada em Lean e garantia de `diaSemana = 6`;
   - `avancar_uteis_spec`, `vencimento_uteis_cpc_spec` e `vencimento_corridos_prorrogado_spec`: sob `CalendarioVivo util janela`, o algoritmo iterativo puro em Rust termina sem overflow e devolve o mesmo `Int` que `Formal.Prazos.avancarUteis`, `vencimentoUteisCpc` e `vencimentoCorridosProrrogado`;
   - `regra_aplica_em_spec`: equivalência entre a avaliação em Rust das regras `data_fixa`, `data_unica`, `movel_pascoa`, `movel_pascoa_intervalo` e `intervalo_anual` e o predicado `naoUtil : Int → Bool` passado a `diaUtilCalendario`.

---

## 4. O que é testado (`teste`)

Tudo abaixo tem nível **`teste`** em [`NIVEIS.md`](../../../NIVEIS.md) e **não é prova formal**:

- **57 vetores reais 2015–2026** ([`vetores-2015-2026.json`](../dados/calendario/vetores-2015-2026.json)): casos nominais e de fronteira contra `nacionais.json` cobrindo todos os anos de 2015 a 2026, todos os 9 feriados nacionais, a entrada em vigor da Lei nº 14.759/2023 (20/11 sem feriado nacional em 2023 vs. com feriado em 2024–2026), o recesso do CPC art. 220 (ausente antes de `2016-03-18`, ativo a partir de `2016-03-18`), os 7 registros da Justiça Federal (Lei nº 5.010/1966, art. 62) e a comparação entre `uteis` e `corridos`.
- **Testes de propriedade determinísticos em Rust** ([`tests/vetores_e_propriedades.rs`](tests/vetores_e_propriedades.rs)):
  - `propriedades_deterministicas_calendarios_sinteticos`: gera 240 calendários sintéticos (PRNG `Xorshift64` com semente fixa) e testa 3 pares de entradas por calendário (720 verificações completas das propriedades (a)–(e), além da consistência exata da trilha `ContadoUtil`);
  - `propriedades_deterministicas_sobre_nacionais_2015_a_2030`: varredura sistemática em datas-chave de 2015 a 2030 e exaustiva para `n ∈ 0..=60` em âncoras representativas com filtro nacional e filtro `JF`.
- **Testes unitários e de integração em Rust** ([`src/data.rs`](src/data.rs), [`src/pascoa.rs`](src/pascoa.rs), [`src/motor.rs`](src/motor.rs), [`tests/calendario.rs`](tests/calendario.rs), [`tests/cli.rs`](tests/cli.rs)): parsing/formatação ISO, Páscoa 2015–2026, rejeição de campos desconhecidos, vigência, virada de ano, calendário patológico (`JANELA_MAX = 400`) e CLI (`calcular` e `lote`).
- **Conferência diferencial Rust × Lean** ([`conferir_prazos_rust_lean.py`](../conferir_prazos_rust_lean.py) + [`test_prazos_rust_lean.py`](../testes/test_prazos_rust_lean.py)): executa `prazos lote` em Rust e `lake exe --quiet prazos_vetores` em Lean sobre os 57 vetores, compara `comeco_efetivo`, `inicio_contagem` e `vencimento` contra `esperado`, e confere 100% de `trilha` e `ids_normas_puladas` contra uma expansão independente do calendário em Python (incluindo testes negativos de mutação por 1 dia).
- **Validador de schema e fontes** ([`validar_calendario.py`](../validar_calendario.py) + [`test_calendario.py`](../testes/test_calendario.py)): valida `schema.json` (Draft 2020-12) e `nacionais.json`, incluindo `sha256_trecho` e busca literal do trecho em `arquivo_corpus`.

---

## 5. O que é dado com fonte oficial (não é prova)

Os arquivos em [`scripts/formal/dados/calendario/`](../dados/calendario/nacionais.json) são **dados curados com fonte oficial**, **não** uma prova formal:

- [`schema.json`](../dados/calendario/schema.json): JSON Schema Draft 2020-12 com `additionalProperties: false` em todos os objetos, aceitando 5 tipos de regra (`data_fixa`, `data_unica`, `movel_pascoa`, `movel_pascoa_intervalo`, `intervalo_anual`) e 5 escopos (`nacional`, `uf`, `municipio_ibge`, `tribunal`, `orgao_comarca`).
- [`nacionais.json`](../dados/calendario/nacionais.json): **17 registros**, todos com `urn_lexml`, `artigo`, `link_oficial` do Planalto, `trecho` literal, `sha256_trecho` e `arquivo_corpus` verificado contra `federal/`:
  - **9 feriados nacionais** (`escopo: "nacional"`, `codigo: "BR"`, `tipo: "feriado"`): 01/01, 21/04, 01/05, 07/09, 02/11, 15/11 e 25/12 ([Lei nº 662/1949](../../../federal/br-federal-lei-1949-04-06-662.md) c/c [Lei nº 10.607/2002](../../../federal/br-federal-lei-2002-12-19-10607.md)), 12/10 ([Lei nº 6.802/1980](../../../federal/br-federal-lei-1980-06-30-6802.md)) e 20/11 ([Lei nº 14.759/2023](../../../federal/br-federal-lei-2023-12-21-14759.md), `vigente_de: 2023-12-22`);
  - **1 suspensão processual nacional** (`escopo: "nacional"`, `codigo: "BR"`, `tipo: "suspensao"`): recesso forense de 20/12 a 20/01 ([CPC, art. 220](../../../federal/br-federal-lei-2015-03-16-13105.md), `vigente_de: 2016-03-18`);
  - **7 registros da Justiça Federal e Tribunais Superiores** (`escopo: "tribunal"`, `codigo: "JF"`): [Lei nº 5.010/1966, art. 62, I a IV](../../../federal/br-federal-lei-1966-05-30-5010.md) — recesso 20/12–06/01, Semana Santa (quarta-feira a Domingo de Páscoa), segunda e terça de Carnaval, 11/08, 01/11, 02/11 e 08/12 (`vigente_de: 1979-12-06` para 08/12).

**Por que Carnaval, Corpus Christi e Sexta-Feira da Paixão não entram em `escopo: "nacional"`:**

Nos termos do art. 1º, I, da [Lei nº 9.093/1995](../../../federal/br-federal-lei-1995-09-12-9093.md), são feriados civis apenas os declarados em lei federal (além da data magna estadual). Não existe lei federal que declare a terça-feira de Carnaval ou Corpus Christi como feriados nacionais gerais. A Sexta-Feira da Paixão é feriado religioso municipal quando prevista em lei do Município (Lei nº 9.093/1995, art. 2º). No âmbito judiciário federal, Carnaval (segunda e terça-feira) e Semana Santa (quarta-feira a Domingo de Páscoa, incluindo a Sexta-Feira da Paixão) são feriados exclusivamente por força da Lei nº 5.010/1966, art. 62, II e III (`escopo: "tribunal", codigo: "JF"`). Nos Estados, Municípios e demais tribunais, dependem de legislação local ou ato próprio do tribunal — que ficam fora da 1ª onda.

---

## 6. O que é apenas cálculo (sem prova formal)

As camadas abaixo executam cálculo e formatação determinística sem prova formal nem refinamento Aeneas:

- **Parser e filtragem de calendário** ([`src/calendario.rs`](src/calendario.rs)): leitura JSON via `serde_json`, validação de campos/formatos e filtragem por `vigente_de`/`vigente_ate` e `FiltroAbrangencia` (`incluir_nacional`, `ufs`, `municipios_ibge`, `tribunais`, `orgaos_comarcas`).
- **Montagem da trilha auditável** ([`src/motor.rs`](src/motor.rs)): registro dos passos `ProrrogacaoComeco`, `Pulado`, `ContadoUtil`, `ContadoCorrido` e `ProrrogacaoVencimento` com `MotivoNaoUtil` e `Norma`.
- **Interface de linha de comando** ([`src/main.rs`](src/main.rs)): parsing de flags e subcomandos `prazos calcular` (JSON) e `prazos lote` (JSONL via stdin/stdout).

---

## 7. O que fica FORA desta 1ª onda (escopo das próximas ondas)

Esta 1ª onda cobre exclusivamente prazos genéricos em dias úteis e corridos do CPC (arts. 219, 220 e 224 caput, § 1º e § 3º) com calendário nacional + Justiça Federal. Ficam **explicitamente fora**:

- **Calendários locais e judiciários:** feriados estaduais das 27 UFs, feriados municipais (capitais e demais municípios) e atos/portarias/resoluções de tribunais além da Lei nº 5.010/1966 (incluindo indisponibilidades de sistema e suspensões locais);
- **Dispositivos do CPC ainda não codificados como regras:**
  - **art. 229** (prazo em dobro para litisconsortes com diferentes procuradores, em autos físicos);
  - **art. 180** (prazo em dobro para o Ministério Público);
  - **art. 183** (prazo em dobro para a Fazenda Pública);
  - **art. 186** (prazo em dobro para a Defensoria Pública);
  - **art. 231** (termo inicial do prazo conforme o meio de citação ou intimação);
  - **art. 224, § 2º** c/c **Lei nº 11.419/2006, art. 4º** (data de disponibilização no Diário de Justiça Eletrônico vs. publicação no primeiro dia útil seguinte);
  - **art. 1.003, § 5º** (prazo recursal uniforme de 15 dias, exceto embargos de declaração);
  - **art. 1.023** (prazo de 5 dias para embargos de declaração);
- **Outros regimes processuais e administrativos:**
  - **CLT** (art. 775);
  - **Juizados Especiais Cíveis — JEC** (Lei nº 9.099/1995, art. 12-A);
  - **CPP** (arts. 798 e 798-A);
  - **Processo Administrativo Federal** (Lei nº 9.784/1999, art. 66);
  - **PAF — Processo Administrativo Fiscal** (Decreto nº 70.235/1972, art. 5º).

---

## 8. Mapa literal de leis faltantes no corpus para as próximas ondas

Levantamento objetivo do acervo atual para orientar a coleta das próximas ondas:

### 8.1. Normas federais correlatas

- **Presentes em `federal/` (24 normas-base):** as principais leis federais de prazos e calendário nacional já estão no acervo — incluindo CPC (Lei nº 13.105/2015), CLT, JEC (Lei nº 9.099/1995), CPP, Lei nº 9.784/1999, Decreto nº 70.235/1972, Lei nº 11.419/2006, Lei nº 14.133/2021, Código Civil, CTN, LINDB, LC nº 95/1998, Lei nº 11.101/2005, Lei nº 5.010/1966, Lei nº 662/1949, Lei nº 6.802/1980, Lei nº 9.093/1995, Lei nº 10.607/2002, Lei nº 14.759/2023, Lei nº 14.939/2024, entre outras.
- **Faltantes em `federal/` (5 normas correlatas):**
  1. **Lei nº 6.741/1979** (dá nova redação ao art. 62, IV, da Lei nº 5.010/1966);
  2. **Lei nº 9.335/1996** (inclui o inciso III no art. 1º da Lei nº 9.093/1995);
  3. **Lei nº 4.737/1965** (Código Eleitoral, art. 380 — feriado nacional na data de eleições gerais);
  4. **Lei nº 605/1949** (repouso semanal remunerado e feriados civis e religiosos);
  5. **Lei nº 1.408/1951** (prorrogação de vencimento de prazos judiciais).

### 8.2. Normas estaduais e distritais (27 UFs)

- **9 UFs com menção inicial a feriado/Data Magna no corpus, pendente de curadoria:** `AP`, `BA`, `CE`, `GO`, `MG`, `RR`, `RS`, `SE`, `SP`.
- **18 UFs sem lei de feriado estadual ou Data Magna identificada no corpus:** `AC`, `AL`, `AM`, `DF`, `ES`, `MA`, `MS`, `MT`, `PA`, `PB`, `PE`, `PI`, `PR`, `RJ`, `RN`, `RO`, `SC`, `TO`.
- **5 entes sem `br-*-constituicao-*.md` curada:** `BA`, `DF`, `ES`, `PR`, `SP` (`BA`, `ES`, `PR` e `SP` sem arquivo de Constituição Estadual em `estaduais/`; o `DF` possui [`estaduais/DF/br-df-lei-organica-1993-06-08.md`](../../../estaduais/DF/br-df-lei-organica-1993-06-08.md) com nota de consolidação parcial e sem lei distrital de feriados).

### 8.3. Normas municipais (26 capitais + DF)

- **Com leis de feriado municipal no corpus (1 capital):** apenas São Paulo (`3550308`).
- **Com pasta em `municipais/`, mas 0 leis de feriado no corpus (15 capitais):** `1100205` (Porto Velho), `1302603` (Manaus), `1400100` (Boa Vista), `2304400` (Fortaleza), `2408102` (Natal), `2507507` (João Pessoa), `2611606` (Recife), `2704302` (Maceió), `2800308` (Aracaju), `2927408` (Salvador), `3106200` (Belo Horizonte), `3205309` (Vitória), `4106902` (Curitiba), `4314902` (Porto Alegre), `5208707` (Goiânia).
- **Sem pasta em `municipais/` (10 capitais):** `1200401` (Rio Branco), `1501402` (Belém), `1600303` (Macapá), `1721000` (Palmas), `2111300` (São Luís), `2211001` (Teresina), `3304557` (Rio de Janeiro), `4205407` (Florianópolis), `5002704` (Campo Grande), `5103403` (Cuiabá). Brasília (`5300108`) segue normas distritais em `estaduais/DF/`.

### 8.4. Atos de tribunais

- Portarias, provimentos e resoluções de calendário forense, suspensão de expediente e indisponibilidade de sistemas eletrônicos (STF, STJ, CNJ, TRFs 1–6 e TJs) ainda estão **totalmente ausentes** do corpus.

---

## 9. Comandos de reprodução completos

Todos os comandos abaixo partem da raiz do repositório:

```sh
# 1. Validar schema e fontes oficiais do calendário
python3 scripts/formal/validar_calendario.py --conferir

# 2. Compilar e rodar testes unitários, de propriedades e CLI do crate prazos
cargo build --release --locked --manifest-path scripts/formal/prazos/Cargo.toml
cargo test --release --locked --manifest-path scripts/formal/prazos/Cargo.toml

# 3. Exemplo de execução da CLI (unitário e lote)
scripts/formal/prazos/target/release/prazos calcular \
  --comeco 2026-04-18 --dias 3 --regime uteis \
  --calendario scripts/formal/dados/calendario/nacionais.json

# 4. Lean 4: compilar Formal.Prazos e prazos_vetores, e rodar checagens do kernel
(cd scripts/formal/lean && lake build)
(cd scripts/formal/lean && lake env leanchecker --fresh Formal)
(cd scripts/formal/lean && lake check)
(cd scripts/formal/lean && lake comparator)
python3 scripts/formal/verificar_ponte_lean.py

# 5. Conferência diferencial Rust × Lean sobre os 57 vetores 2015–2026
python3 scripts/formal/conferir_prazos_rust_lean.py --conferir

# 6. Harnesses Kani (requer kani-verifier 0.68.0 instalado)
cargo kani --manifest-path scripts/formal/prazos/Cargo.toml

# 7. Suíte Python (calendário, conferência Rust × Lean, níveis e documentação)
python3 -m unittest \
  scripts/formal/testes/test_calendario.py \
  scripts/formal/testes/test_prazos_rust_lean.py \
  scripts/formal/testes/test_niveis.py -v
python3 scripts/formal/gerar_niveis.py --conferir
python3 scripts/formal/testes/conferir_docs.py

# 8. Lints e portão Rust
ohmyrust gate --cwd scripts/formal/prazos
```

Mais detalhes sobre as demais camadas experimentais em [`EXPERIMENTOS.md`](../EXPERIMENTOS.md) e sobre o verificador principal em [`scripts/formal/README.md`](../README.md).
