# Motor de prazos processuais (`prazos`) — pós-2ª onda (CPC, CLT, JEC, CPP, Lei nº 9.784, PAF e calendários locais)

> **Aviso explícito de garantia:** este módulo **nunca** "prova que o prazo do caso está certo". Cada parte do sistema possui exatamente um nível de garantia no catálogo canônico de [`NIVEIS.md`](../../../NIVEIS.md): há teoremas universais checados no kernel do Lean 4 (`kernel-lean`), refinamento Charon/Aeneas fechado para o núcleo puro de prazos do CPC (`kernel-lean+aeneas`), harnesses aritméticos em Kani (`kani`), testes determinísticos, conferência diferencial e API/MCP/HTTP em nível `teste` (**não é prova**), dados normativos curados com fonte oficial (**não é prova**) e parser/trilha/CLI que são apenas cálculo (**sem prova formal**). A correspondência entre os modelos em Lean/Rust e a interpretação jurídica do caso concreto depende sempre de revisão humana e conferência na fonte oficial.

---

## Sumário rápido por camada e nível de garantia

| Componente | Arquivo(s) | Nível em `NIVEIS.md` | É prova formal? | O que garante / o que não garante |
|---|---|---|---|---|
| Modelo abstrato de prazos do CPC | [`Formal/Prazos.lean`](../lean/Formal/Prazos.lean) | `kernel-lean` | **Sim** (no modelo) | **34** teoremas universais públicos (+ 4 lemas `private` = 38 declarações auditadas) sobre `avancarUteis`, `vencimentoUteisCpc`, `vencimentoCorridosProrrogado` e `contarUteisEntre`. Não prova fidelidade ao texto legal. |
| Modelo abstrato por códigos normativos | [`Formal/PrazosCodigos.lean`](../lean/Formal/PrazosCodigos.lean) | `kernel-lean` | **Sim** (no modelo) | **81** teoremas universais públicos (+ 1 lema `private` = 82 declarações auditadas) sobre dobras do CPC (arts. 180, 183, 186 e 229), DJe (art. 224 § 2º c/c Lei 11.419), termo inicial (art. 231), recursos/embargos (arts. 1.003 § 5º e 1.023), CLT (art. 775), JEC (art. 12-A), CPP (arts. 798 e 798-A), Lei nº 9.784 (art. 66) e PAF (Decreto nº 70.235, art. 5º). **Total `Prazos` + `PrazosCodigos`: 115 teoremas universais públicos (120 declarações auditadas).** |
| Âncoras do CPC e códigos em `federal/` | [`Formal/Prazos.lean`](../lean/Formal/Prazos.lean), [`Formal/PrazosCodigos.lean`](../lean/Formal/PrazosCodigos.lean) + [`verificar_ponte_lean.py`](../verificar_ponte_lean.py) | `teste` | **Não** | Confere **21 âncoras literais** contra `federal/` (**5** do CPC em `Prazos.lean` + **16** em `PrazosCodigos.lean`). Não prova fidelidade jurídica da formalização. |
| Núcleo puro compartilhado (`de_dias`, `pascoa_*`, `regra_aplica_em`, `*_lista`, `dia_semana`, `data_valida`) | [`nucleo-legal/src/lib.rs`](../nucleo-legal/src/lib.rs) + [`Refinamento.lean`](../lean-aeneas/Refinamento.lean) | `kernel-lean+aeneas` e `kani` | **Sim** (nas faixas declaradas) | **6/6 teoremas fechados** para prazos em `Refinamento.lean` (`de_dias_spec`, `pascoa_dias_spec` + `pascoa_dias_domingo`, `avancar_uteis_spec`, `vencimento_uteis_cpc_spec`, `vencimento_corridos_prorrogado_spec`, `regra_aplica_em_spec`, mais lemas e helpers), elevando `kernel-lean+aeneas` para **52** em [`NIVEIS.md`](../../../NIVEIS.md). **Em aberto:** `regras.rs` e `regimes_corridos.rs` (`Formal.PrazosCodigos` em Rust ainda não têm refinamento Aeneas). |
| Harnesses Kani de `prazos` | [`src/data.rs`](src/data.rs), [`src/pascoa.rs`](src/pascoa.rs), [`src/calendario.rs`](src/calendario.rs) | `kani` | **Sim** (nos domínios assumidos) | **4 harnesses `#[kani::proof]`** (ida e volta `de_dias`/`para_dias` em `1900..=2200`, Páscoa em `1583..=2200`, extremos de `intervalo_anual_contem`), somando **28** harnesses `kani` em [`NIVEIS.md`](../../../NIVEIS.md). Não cobre JSON, filtragem, `regras.rs` nem trilha. |
| Regras por código em Rust | [`src/regras.rs`](src/regras.rs), [`src/regimes_corridos.rs`](src/regimes_corridos.rs), [`tests/regras_codigos.rs`](tests/regras_codigos.rs) | `teste` | **Não** | Implementa as 16 regras de `regras-codigos.json` sobre o motor Rust; validado apenas por testes e 31 vetores (`vetores-codigos.json`), ainda **sem refinamento Aeneas**. |
| Validadores, coletores e conferência diferencial | [`validar_calendario.py`](../validar_calendario.py), [`coletar_atos_tribunais.py`](../coletar_atos_tribunais.py), [`conferir_prazos_rust_lean.py`](../conferir_prazos_rust_lean.py) | `teste` | **Não** | Schema JSON, `sha256_trecho`, proveniência `*.jus.br` e conferência Rust × Lean (`57` vetores 2015–2026 com **0 divergências**, além de `720` amostras sintéticas + varredura 2015–2030 e `29` testes Rust). |
| Biblioteca Python, CLI, MCP stdio e HTTP loopback | [`prazos_mcp.py`](../prazos_mcp.py) + [`test_prazos_mcp.py`](../testes/test_prazos_mcp.py) | `teste` | **Não** | Delega o cálculo ao binário Rust `prazos`, anexa bloco explícito `garantias` e **avisos automáticos de pendência** de `pendentes/*.json`; servidor HTTP vinculado apenas a `127.0.0.1` / loopback. |
| Dados de calendário e catálogo de regras | [`nacionais.json`](../dados/calendario/nacionais.json), [`estaduais.json`](../dados/calendario/estaduais.json), [`municipais-capitais.json`](../dados/calendario/municipais-capitais.json), [`tribunais.json`](../dados/calendario/tribunais.json), [`regras-codigos.json`](../dados/calendario/regras-codigos.json) | dado com fonte oficial | **Não** | **264 registros** nos 4 arquivos de calendário (`17` + `85` + `69` + `93`), **16 regras codificadas** com texto literal e `sha256_trecho` em `federal/` e **5 leis federais correlatas** incorporadas em `federal/`. Cobertura explícita e lacunas registradas em `pendentes/*.json`. |
| Parser JSON, trilha e CLI Rust | [`src/calendario.rs`](src/calendario.rs), [`src/motor.rs`](src/motor.rs), [`src/main.rs`](src/main.rs) | apenas cálculo (`teste` nos testes) | **Não** | Desserialização `serde_json`, filtragem por `FiltroAbrangencia`, montagem de `PassoTrilha` e CLI (`calcular` / `lote`). |

---

## 1. Teoremas universais (`kernel-lean`)

Os módulos [`Formal.Prazos`](../lean/Formal/Prazos.lean) e [`Formal.PrazosCodigos`](../lean/Formal/PrazosCodigos.lean) somam **115 teoremas universais públicos** (**120 declarações auditadas** em [`NIVEIS.md`](../../../NIVEIS.md), incluindo 5 lemas `private`), todos quantificados universalmente (`∀ util, ∀ janela, ∀ data, ∀ n`), com **zero `sorry`**, **zero `native_decide`**, **zero `decide` em caso fixo** e axiomas restritos a `[propext, Classical.choice, Quot.sound]`, verificados por `lake build` (`#auditar_axiomas`), `lake env leanchecker --fresh Formal`, `lake check` e `lake comparator` (os 70 teoremas congelados de [`comparator.json`](../lean/comparator.json) cobrem os cinco módulos jurídicos anteriores; `Formal.Prazos` e `Formal.PrazosCodigos` compilam e passam na checagem completa do alvo `Formal`).

### 1.1. `Formal.Prazos` (34 públicos + 4 `private` = 38 declarações)

Formaliza a aritmética abstrata de contagem em dias úteis e dias corridos sobre um predicado arbitrário `util : Int → Bool` (e `diaUtilCalendario naoUtil`), sob vivacidade `CalendarioVivo util janela` (`∀ z : Int, ∃ k < janela, util (z + k) = true`, cobrindo o recesso de 32 dias do art. 220 do CPC para `janela ≥ 35`):

| Grupo | Propriedade provada no modelo | Teoremas principais em [`Formal/Prazos.lean`](../lean/Formal/Prazos.lean) |
|---|---|---|
| **(a) Vencimento em dia útil** | Sob `CalendarioVivo util janela`, todo vencimento cai em dia útil (`util d = true`). | `avancarUteis_eh_dia_util` (`n ≥ 1`), `vencimentoUteisCpc_eh_dia_util` (`∀ n`), `vencimentoCorridosProrrogado_eh_dia_util` (`∀ n`) |
| **(b) Monotonicidade** | Aumentar `n` ou atrasar a data inicial nunca antecipa o vencimento; em `avancarUteis`, aumentar `n` desloca estritamente para frente. | `avancarUteis_succ_gt`, `avancarUteis_estritamente_crescente_n`, `avancarUteis_monotono_n`, `proximoUtil_monotono_data`, `avancarUteis_monotono_data`, `vencimentoUteisCpc_monotono_n`, `vencimentoUteisCpc_monotono_data`, `vencimentoCorridosProrrogado_monotono_n`, `vencimentoCorridosProrrogado_monotono_data` |
| **(c) CPC art. 224 (exclusão do começo e contagem exata)** | Para `n ≥ 1`, `avancarUteis` é estritamente posterior a `comeco`, independe de `util` em `≤ comeco`, `(comeco, vencimento]` contém exatamente `n` dias úteis, e `n = 1` em dia útil coincide com `inicioContagemCpc`. | `avancarUteis_exclui_comeco`, `avancarUteis_independe_util_comeco`, `avancarUteis_contarUteisEntre_exato`, `vencimentoUteisCpc_contarUteisEntre_exato`, `vencimentoUteisCpc_um_dia_eq_inicioContagem` |
| **(d) Dobra de prazo** | Contar `n` dias úteis após o vencimento de `n` dias úteis equivale a contar `2n` dias úteis desde o início. | `avancarUteis_add`, `avancarUteis_dobra`, `vencimentoUteisCpc_dobra` |
| **(e) Corridos vs. úteis** | A contagem nominal em corridos difere de `avancarUteis` se e somente se existe dia não útil em `(comeco, comeco + n]`; se `vencimentoCorridosProrrogado ≠ vencimentoUteisCpc` (com `util comeco = true`), existe ao menos um dia não útil nessa faixa. | `avancarUteis_eq_corridos_se_todos_uteis`, `corridos_nominal_ne_uteis_iff_existe_nao_util`, `corridos_prorrogado_ne_uteis_implica_existe_nao_util` *(apoiados por 4 lemas `private`)* |

### 1.2. `Formal.PrazosCodigos` (81 públicos + 1 `private` = 82 declarações)

Estende `Formal.Prazos` com propriedades universais para os regimes normativos da 2ª onda:

| Grupo | Normas no modelo | Teoremas representativos em [`Formal/PrazosCodigos.lean`](../lean/Formal/PrazosCodigos.lean) |
|---|---|---|
| **Dobras do CPC e prazos recursais** | CPC arts. 180, 183, 186, 229 (§ 2º afasta dobra em autos eletrônicos), 1.003 § 5º e 1.023 | `prazoDobradoCpc_eq_2n`, `prazoDobradoCpc_eq_composicao`, `vencimentoArt229_autos_fisicos_eq_dobra`, `vencimentoArt229_autos_eletronicos_sem_dobra`, `vencimentoArt180_*`, `vencimentoArt183_*`, `vencimentoArt186_*`, `embargos_lt_recurso_cpc` |
| **Disponibilização no DJe** | CPC art. 224 §§ 2º–3º c/c Lei nº 11.419/2006 art. 4º §§ 3º–4º | `publicacaoDje_eh_dia_util`, `publicacaoDje_gt_disp`, `vencimentoDjeCpc_eh_dia_util`, `vencimentoDjeCpc_eq_avancar_n_mais_1`, `vencimentoDjeCpc_eq_cpc_n_mais_1_se_disp_util`, `vencimentoDjeCpc_gt_publicacao` |
| **Termo inicial por modalidade** | CPC art. 231, incisos I a IX (inclui 5º dia útil da citação eletrônica confirmada) | `termoInicialArt231_ge_evento`, `termoInicialArt231_monotono_data`, `vencimentoArt231_eh_dia_util`, `vencimentoArt231_monotono_n`, `vencimentoArt231_monotono_data` |
| **CLT e JEC (dias úteis)** | CLT art. 775; Lei nº 9.099/1995 art. 12-A | `vencimentoClt775_eq_uteis`, `vencimentoClt775_eh_dia_util`, `vencimentoJec12A_eq_uteis`, `vencimentoJec12A_exclui_comeco` |
| **CPP e suspensão de recesso** | CPP arts. 798 e 798-A (Lei nº 14.365/2022) | `vencimentoCpp798_eh_dia_util`, `vencimentoCpp798_ge_nominal`, `vencimentoCpp798_le_vencimentoUteisCpc`, `vencimentoCpp798A_eq_cpp798_sem_suspensao`, `vencimentoCpp798_le_vencimentoCpp798A`, `vencimentoCpp798A_le_vencimentoUteisCpc` *(+ 1 lema `private`)* |
| **PAF e Lei nº 9.784/1999** | Lei nº 9.784/1999 art. 66; Decreto nº 70.235/1972 art. 5º | `vencimentoLei9784Art66_eh_dia_util`, `vencimentoLei9784Art66_le_vencimentoUteisCpc`, `vencimentoPafArt5_eh_dia_util`, `vencimentoCpp798_le_vencimentoPafArt5`, `vencimentoPafArt5_le_vencimentoUteisCpc` |

**21 âncoras literais em `federal/`:** [`verificar_ponte_lean.py`](../verificar_ponte_lean.py) confere **5 âncoras** do CPC em `Prazos.lean` (`arts. 219, 220, 224 caput, § 1º, § 3º`) e **16 âncoras** em `PrazosCodigos.lean` (`CPC arts. 180, 183, 186, 224 § 2º, 229 caput, 229 § 2º, 231, 1.003 § 5º, 1.023`, `Lei 11.419 art. 4º §§ 3º–4º`, `CLT art. 775`, `JEC art. 12-A`, `CPP art. 798`, `Lei 14.365/2022 art. 4º`, `Lei 9.784 art. 66`, `Decreto 70.235 art. 5º`). Isso confere apenas arquivos, linhas e trechos no acervo; **não** prova a adequação jurídica do modelo.

---

## 2. Refinamento Aeneas (`kernel-lean+aeneas`) e enunciados abertos

O subprojeto [`lean-aeneas/Refinamento.lean`](../lean-aeneas/Refinamento.lean) fecha **6/6 teoremas principais de refinamento** para as funções puras de [`nucleo-legal/src/lib.rs`](../nucleo-legal/src/lib.rs) usadas pelo motor de prazos do CPC, elevando a camada `kernel-lean+aeneas` para **52** itens em [`NIVEIS.md`](../../../NIVEIS.md):

1. `de_dias_spec`: `nucleo_legal::de_dias` coincide com `Formal.Prazos.deDias` sem overflow para `|z| ≤ 2^40`;
2. `pascoa_dias_spec` + `pascoa_dias_domingo` (com `pascoa_gregoriana_spec`): `nucleo_legal::pascoa_dias` coincide com `Formal.Prazos.pascoaDias` e retorna sempre um domingo (`diaSemana = 6`) para `1583..=4099`;
3. `regra_aplica_em_spec` (com `md_le_spec` e `intervalo_anual_contem_spec`): `regra_aplica_em` (`DataFixa`, `DataUnica`, `MovelPascoa`, `MovelPascoaIntervalo`, `IntervaloAnual`) coincide com `Formal.Prazos.regraAplicaEm`;
4. `avancar_uteis_spec` (com `contem_dia_spec`, `dia_util_lista_spec` e `proximo_util_lista_spec`): `avancar_uteis_lista` coincide com `Formal.Prazos.avancarUteis` sobre `&[i64]` nas faixas sem overflow;
5. `vencimento_uteis_cpc_spec`: `vencimento_uteis_cpc_lista` coincide com `Formal.Prazos.vencimentoUteisCpc`;
6. `vencimento_corridos_prorrogado_spec`: `vencimento_corridos_prorrogado_lista` coincide com `Formal.Prazos.vencimentoCorridosProrrogado`.

**Enunciados abertos em Aeneas (nível `teste`, sem prova de refinamento):**

- [`src/regras.rs`](src/regras.rs) e [`src/regimes_corridos.rs`](src/regimes_corridos.rs) ainda **não** possuem refinamento Aeneas para [`Formal.PrazosCodigos`](../lean/Formal/PrazosCodigos.lean). A lógica específica das 16 regras codificadas em Rust (dobras por código, DJe, modalidades do art. 231, art. 798-A com suspensão de recesso e PAF art. 5º com `proximo_dia_util_apos`) permanece sustentada apenas em nível **`teste`**;
- Também ficam fora do escopo Aeneas o parser JSON (`src/calendario.rs`), a montagem de `PassoTrilha` (`src/motor.rs`), a CLI (`src/main.rs`) e a camada Python (`prazos_mcp.py`).

---

## 3. Provas Kani (`kani`)

O crate `scripts/formal/prazos` mantém **4 harnesses `#[kani::proof]`** (inventariados automaticamente em [`NIVEIS.md`](../../../NIVEIS.md) junto aos 24 de [`scripts/formal/src/nucleo.rs`](../src/nucleo.rs), totalizando **28** harnesses `kani`):

| Harness | Arquivo | Domínio assumido | Propriedade provada |
|---|---|---|---|
| `de_dias_ida_e_volta` | [`src/data.rs`](src/data.rs) | `ano ∈ 1900..=2200`, `mes ∈ 1..=12`, `dia ∈ 1..=31` | Para toda `Data::nova(a, m, d)` válida, `Data::de_dias(data.para_dias()) == data`. |
| `dias_de_dias_ida_e_volta` | [`src/data.rs`](src/data.rs) | `z ∈ dias(1900-01-01)..=dias(2200-12-31)` | Para todo `z` na faixa, `Data::de_dias(z).para_dias() == z` e `Data::nova` aceita os componentes reconstruídos. |
| `pascoa_gregoriana_valida_e_domingo` | [`src/pascoa.rs`](src/pascoa.rs) | `ano ∈ 1583..=2200` | `pascoa_gregoriana(ano)` retorna `Some(d)` com `d.ano == ano`, mês/dia nos limites gregorianos da Páscoa e `d.dia_semana() == 6`. |
| `intervalo_anual_contem_extremos` | [`src/calendario.rs`](src/calendario.rs) | `(im, id)` e `(fm, fd)` válidos em `2024` (bissexto) | `intervalo_anual_contem` contém ambos os extremos (inclusive na virada de ano `inicio > fim`). |

---

## 4. Suíte de testes e ferramentas (`teste` — não é prova formal)

Tudo nesta seção pertence ao nível **`teste`** em [`NIVEIS.md`](../../../NIVEIS.md):

- **57 vetores reais 2015–2026** ([`vetores-2015-2026.json`](../dados/calendario/vetores-2015-2026.json)) conferidos entre `esperado`, `prazos lote` (Rust), `lake exe --quiet prazos_vetores` (Lean, [`PrazosMain.lean`](../lean/PrazosMain.lean)) e expansão independente em Python por [`conferir_prazos_rust_lean.py`](../conferir_prazos_rust_lean.py) com **0 divergências** (cobrindo 100% de `trilha` e `ids_normas_puladas`, além de testes negativos de mutação em [`test_prazos_rust_lean.py`](../testes/test_prazos_rust_lean.py));
- **31 vetores de regras por código** ([`vetores-codigos.json`](../dados/calendario/vetores-codigos.json)), conferidos em Rust por [`tests/regras_codigos.rs`](tests/regras_codigos.rs) e em Python por [`test_regras_codigos.py`](../testes/test_regras_codigos.py);
- **720 amostras sintéticas + varredura 2015–2030** ([`tests/vetores_e_propriedades.rs`](tests/vetores_e_propriedades.rs)): 240 calendários sintéticos × 3 pares (720 verificações completas das propriedades (a)–(e) e consistência da trilha) + varredura sistemática 2015–2030 em `nacionais.json` e equivalência `nucleo_legal` × `motor.rs` sobre os 57 vetores;
- **29 testes Rust** no crate `prazos` (`11` unitários em `src/` + `8` em [`tests/calendario.rs`](tests/calendario.rs) + `2` em [`tests/cli.rs`](tests/cli.rs) + `4` em [`tests/regras_codigos.rs`](tests/regras_codigos.rs) + `4` em [`tests/vetores_e_propriedades.rs`](tests/vetores_e_propriedades.rs)), com **`ohmyrust gate --cwd scripts/formal/prazos` PASS**;
- **Validadores e coletores determinísticos:**
  - [`validar_calendario.py`](../validar_calendario.py): valida [`schema.json`](../dados/calendario/schema.json), [`regras-schema.json`](../dados/calendario/regras-schema.json), os 4 arquivos de calendário e `regras-codigos.json`, `sha256_trecho` e texto literal em `arquivo_corpus`;
  - [`coletar_atos_tribunais.py`](../coletar_atos_tribunais.py): adaptadores dedicados para os 12 tribunais prioritários com exigência estrita de domínio `*.jus.br`, trecho literal e `sha256_trecho`, mais checagem offline `--conferir`;
- **API Python, CLI, MCP stdio e HTTP loopback ([`prazos_mcp.py`](../prazos_mcp.py)):**
  - Funções `calcular_prazo`, `servir_mcp_stdio` (JSON-RPC 2.0 sobre NDJSON e `Content-Length`) e `criar_servidor_http` (restrito por validação a loopback `127.0.0.1` / `::1` / `localhost`, com `/health` e `POST /calcular_prazo`);
  - Inclui automaticamente em toda resposta o bloco `garantias` (referenciando `NIVEIS.md` e declarando `nao_eh_prova_formal_do_caso_concreto: true`) e `avisos_pendencia` consultados em `pendentes/*.json` sempre que a consulta envolve UF, município ou tribunal com cobertura pendente.

---

## 5. Dados com fonte oficial (não é prova formal)

### 5.1. Calendários curados (264 registros nos 4 arquivos validados)

Validados integralmente por `python3 scripts/formal/validar_calendario.py --conferir`:

| Arquivo | Registros | Cobertura verificada | Observações e fonte |
|---|---:|---|---|
| [`nacionais.json`](../dados/calendario/nacionais.json) | **17** | Nacional (`BR`) + Justiça Federal (`JF`) | 9 feriados nacionais, 1 suspensão nacional (CPC art. 220, `vigente_de: 2016-03-18`) e 7 registros da Justiça Federal (Lei nº 5.010/1966, art. 62, I–IV). Todos os 17 com `arquivo_corpus` em `federal/`. |
| [`estaduais.json`](../dados/calendario/estaduais.json) | **85** | **27/27 UFs** | Todas as 27 unidades federativas cobertas ([`pendentes/estaduais.json`](../dados/calendario/pendentes/estaduais.json) com `pendentes: []`). 11 registros apontam `arquivo_corpus` em `estaduais/`; 74 trazem link oficial e trecho com `arquivo_corpus: null`. |
| [`municipais-capitais.json`](../dados/calendario/municipais-capitais.json) | **69** | **19/27 localidades** (18 capitais + DF `5300108`) | 10 registros com `arquivo_corpus` em `municipais/`/`estaduais/DF/`; 59 com `arquivo_corpus: null`. **8 capitais pendentes** em [`pendentes/municipais-capitais.json`](../dados/calendario/pendentes/municipais-capitais.json) e **4 capitais parciais** (detalhadas na Seção 6). |
| [`tribunais.json`](../dados/calendario/tribunais.json) | **93** | **10/12 tribunais prioritários** | 93 atos oficiais em domínios `*.jus.br` (`STF`, `STJ`, `TST`, `TJSP`, `TJMG`, `TRF1`, `TRF2`, `TRF4`, `TRF5`, `TRF6`), conferidos por `coletar_atos_tribunais.py --conferir`, todos com `arquivo_corpus: null`. **2 tribunais pendentes** em [`pendentes/tribunais.json`](../dados/calendario/pendentes/tribunais.json): `TJRJ` (`erro_tls`) e `TRF3` (`timeout`). |
| **Total** | **264** | 4 arquivos em `dados/calendario/` | Zero registros sem URL oficial, trecho literal ou `sha256_trecho` válido. |

### 5.2. Catálogo de regras por código e leis federais correlatas

- **[`regras-codigos.json`](../dados/calendario/regras-codigos.json) (16 regras codificadas):** validadas contra [`regras-schema.json`](../dados/calendario/regras-schema.json), todas com dispositivo literal, intervalo de linhas e `sha256_trecho` conferido em `federal/`:
  - **CPC (10 regras):** `cpc-geral-dias-uteis` (arts. 219 e 224), `cpc-art-229-dobra-litisconsortes`, `cpc-art-180-dobra-mp`, `cpc-art-183-dobra-fazenda`, `cpc-art-186-dobra-defensoria`, `cpc-art-224-par2-dje`, `lei-11419-art-4-dje`, `cpc-art-231-termo-inicial`, `cpc-art-1003-par5-recursos` (15 dias), `cpc-art-1023-embargos-declaracao` (5 dias);
  - **Trabalhista e Juizados (2 regras):** `clt-art-775-dias-uteis` (CLT art. 775), `jec-art-12-a-dias-uteis` (Lei nº 9.099/1995 art. 12-A);
  - **Penal (2 regras):** `cpp-art-798-dias-corridos` (CPP art. 798), `cpp-art-798-a-suspensao-recesso` (CPP art. 798-A / Lei nº 14.365/2022);
  - **Administrativo e Fiscal (2 regras):** `lei-9784-art-66-dias-corridos` (Lei nº 9.784/1999 art. 66), `paf-dec-70235-art-5-dias-corridos` (Decreto nº 70.235/1972 art. 5º).
- **5 leis federais correlatas incorporadas em `federal/`:**
  1. [Lei nº 605/1949](../../../federal/br-federal-lei-1949-01-05-605.md) (repouso semanal remunerado e feriados);
  2. [Lei nº 1.408/1951](../../../federal/br-federal-lei-1951-08-09-1408.md) (prorrogação de vencimento de prazos judiciais);
  3. [Lei nº 4.737/1965](../../../federal/br-federal-lei-1965-07-15-4737.md) (Código Eleitoral, art. 380 — feriado nacional em eleições);
  4. [Lei nº 6.741/1979](../../../federal/br-federal-lei-1979-12-05-6741.md) (nova redação ao art. 62, IV, da Lei nº 5.010/1966);
  5. [Lei nº 9.335/1996](../../../federal/br-federal-lei-1996-12-10-9335.md) (inclui inciso III no art. 1º da Lei nº 9.093/1995).

---

## 6. Mapa exato do que ainda falta (Onda 3+)

Levantamento objetivo das lacunas técnicas e normativas remanescentes após a 2ª onda:

1. **Refinamento Aeneas e conferência diferencial de `PrazosCodigos`:**
   - Estender [`nucleo-legal/`](../nucleo-legal/src/lib.rs) e [`Refinamento.lean`](../lean-aeneas/Refinamento.lean) para cobrir [`src/regras.rs`](src/regras.rs) e [`src/regimes_corridos.rs`](src/regimes_corridos.rs) em correspondência com [`Formal/PrazosCodigos.lean`](../lean/Formal/PrazosCodigos.lean);
   - Adicionar conferência diferencial Rust × Lean sobre os 31 vetores de [`vetores-codigos.json`](../dados/calendario/vetores-codigos.json) (hoje apenas os 57 vetores CPC em `vetores-2015-2026.json` são cruzados entre Rust e Lean).
2. **Capitais e municípios brasileiros ([`pendentes/municipais-capitais.json`](../dados/calendario/pendentes/municipais-capitais.json)):**
   - **8 capitais pendentes** (sem leis municipais obtidas em portal `.leg.br`/`.gov.br` na 2ª onda):
     - `1501402` Belém (PA);
     - `1600303` Macapá (AP);
     - `1721000` Palmas (TO);
     - `2211001` Teresina (PI);
     - `2927408` Salvador (BA);
     - `3106200` Belo Horizonte (MG);
     - `5002704` Campo Grande (MS);
     - `5103403` Cuiabá (MT);
   - **4 capitais com cobertura parcial** em [`municipais-capitais.json`](../dados/calendario/municipais-capitais.json) (feriado da Lei Orgânica / DOM coberto, mas leis municipais complementares sem texto integral recuperado): `2111300` São Luís (MA), `2611606` Recife (PE), `2800308` Aracaju (SE) e `5208707` Goiânia (GO);
   - **Demais municípios brasileiros** além das 26 capitais + DF.
3. **Tribunais ([`pendentes/tribunais.json`](../dados/calendario/pendentes/tribunais.json)):**
   - **2 tribunais prioritários pendentes:** `TJRJ` (`erro_tls` — cadeia de certificados incompleta no servidor) e `TRF3` (`timeout` no ambiente de coleta);
   - Demais TJs (24 UFs além de SP, RJ e MG), TRTs (1ª a 24ª Regiões), TREs e TJMs, além de atos por comarca/órgão (`escopo: "orgao_comarca"`) e indisponibilidades diárias de PJe/eproc.
4. **Ingestão no acervo `.md`:**
   - Curadoria em Markdown dos textos integrais das normas hoje referenciadas com `arquivo_corpus: null` (74 registros em `estaduais.json`, 59 em `municipais-capitais.json` e 93 atos em `tribunais.json`);
   - Constituições Estaduais ainda ausentes em `estaduais/`: `BA`, `ES`, `PR` e `SP` (o `DF` possui [`estaduais/DF/br-df-lei-organica-1993-06-08.md`](../../../estaduais/DF/br-df-lei-organica-1993-06-08.md)).
5. **Cruzamento empírico com decisões do DJEN / DataJud (Onda 3+):**
   - Eventual comparação com certidões de tempestividade e decisões em bases públicas (DJEN/DataJud) deve ser reportada exclusivamente como **"divergência aritmética"** entre a contagem mecânica e o registro observado, **nunca** como prova jurídica nem revisão automática de decisão judicial.

---

## 7. Comandos de reprodução completos

Todos os comandos abaixo partem da raiz do repositório:

```sh
# 1. Validar schemas, 4 arquivos de calendário e regras-codigos.json
python3 scripts/formal/validar_calendario.py --conferir

# 2. Validar offline os atos dos tribunais prioritários (*.jus.br + pendentes/tribunais.json)
python3 scripts/formal/coletar_atos_tribunais.py --conferir

# 3. Compilar e rodar os 29 testes Rust do crate prazos (unitários, calendário, regras, propriedades e CLI)
cargo build --release --locked --manifest-path scripts/formal/prazos/Cargo.toml
cargo test --release --locked --manifest-path scripts/formal/prazos/Cargo.toml

# 4. Exemplos da CLI Rust (diretório completo de calendários e regra normativa)
scripts/formal/prazos/target/release/prazos calcular \
  --comeco 2026-04-18 --dias 3 --regime uteis \
  --calendario-dir scripts/formal/dados/calendario
scripts/formal/prazos/target/release/prazos calcular \
  --comeco 2026-05-04 --codigo cpc-art-183 --dias 15 --uf SP --tribunal TJSP \
  --calendario-dir scripts/formal/dados/calendario

# 5. Exemplos de prazos_mcp.py (CLI JSON com garantias, MCP stdio e servidor HTTP loopback)
python3 scripts/formal/prazos_mcp.py calcular \
  --data 2026-05-04 --n 15 --codigo cpc-art-183 --uf SP --tribunal TJSP
python3 scripts/formal/prazos_mcp.py mcp
python3 scripts/formal/prazos_mcp.py http --host 127.0.0.1 --port 8765

# 6. Lean 4: compilar Formal.Prazos e Formal.PrazosCodigos, e auditar kernel/ponte
(cd scripts/formal/lean && lake build)
(cd scripts/formal/lean && lake env leanchecker --fresh Formal)
(cd scripts/formal/lean && lake check)
(cd scripts/formal/lean && lake comparator)
python3 scripts/formal/verificar_ponte_lean.py

# 7. Refinamento Aeneas (requer binários charon/aeneas na revisão de lean-aeneas/lakefile.toml)
AENEAS_DIR=/caminho/do/release/aeneas python3 scripts/formal/lean-aeneas/gerar.py --conferir
(cd scripts/formal/lean-aeneas && lake build)

# 8. Conferência diferencial Rust × Lean sobre os 57 vetores 2015–2026
python3 scripts/formal/conferir_prazos_rust_lean.py --conferir

# 9. Harnesses Kani (requer kani-verifier 0.68.0 instalado)
cargo kani --manifest-path scripts/formal/prazos/Cargo.toml

# 10. Suíte Python completa de prazos, níveis, contagens e documentação
python3 -m unittest \
  scripts/formal/testes/test_niveis.py \
  scripts/formal/testes/test_calendario.py \
  scripts/formal/testes/test_calendario_estaduais.py \
  scripts/formal/testes/test_calendario_municipais.py \
  scripts/formal/testes/test_atos_tribunais.py \
  scripts/formal/testes/test_regras_codigos.py \
  scripts/formal/testes/test_prazos_mcp.py \
  scripts/formal/testes/test_prazos_rust_lean.py -v
python3 scripts/formal/gerar_niveis.py --conferir
python3 scripts/formal/exportar_erros.py --conferir
python3 scripts/formal/testes/conferir_docs.py

# 11. Lints e portão Rust
ohmyrust gate --cwd scripts/formal/prazos
```

Mais detalhes sobre as demais camadas experimentais em [`EXPERIMENTOS.md`](../EXPERIMENTOS.md) e sobre o verificador principal em [`scripts/formal/README.md`](../README.md).
