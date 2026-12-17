# Benchmark diferencial IRPF (exercício 2026 / ano-calendário 2025)

Comparação local, headless e reprodutível entre o núcleo formal em Lean 4 ([`scripts/formal/lean/Formal/Irpf.lean`](../../scripts/formal/lean/Formal/Irpf.lean)), a contraparte executável em Rust ([`scripts/formal/irpf/`](../../scripts/formal/irpf/Cargo.toml)) e o motor oficial da Receita Federal (**PGD IRPF 2026 v1.5**), acompanhada de pacotes de documentos sintéticos no leiaute oficial da IN RFB nº 2.060/2021, extrator de referência determinístico (sem LLM), pontuação no formato TaxCalcBench e harness local de LLMs em cinco variantes.

> **Separação estrita entre o que é provado e o que é apenas testado (ver [`NIVEIS.md`](../../NIVEIS.md)):**
> - **Provado por máquina (`kernel-lean`):** os **58 teoremas públicos** (+ 1 lema `private`) de [`Formal/Irpf.lean`](../../scripts/formal/lean/Formal/Irpf.lean) checados pelo kernel do Lean 4 (sem `sorry`, sem `native_decide`, axiomas restritos a `[propext, Classical.choice, Quot.sound]`). Isso prova propriedades matemáticas **sobre o modelo escrito à mão** (monotonia, alíquota marginal, tetos de deduções, partição exata de faixas, conservação de saldo, diferença ≤ 1 centavo entre truncamento e `HALF_EVEN`, monotonia global da opção escolhida em 2026); **não** prova que o modelo cobre toda a legislação do IRPF nem que corresponde à interpretação jurídica de qualquer caso concreto.
> - **Apenas testado (`teste`, NÃO é prova formal):** a contraparte em Rust (`scripts/formal/irpf`), as **21 âncoras literais** em [`scripts/formal/verificar_ponte_lean.py`](../../scripts/formal/verificar_ponte_lean.py), a conferência diferencial Rust × Lean (`scripts/formal/conferir_irpf_rust_lean.py`), o benchmark contra o PGD IRPF 2026 ([`executar.py`](executar.py), [`pontuar.py`](pontuar.py)), o gerador de documentos sintéticos e PDFs multipágina ([`gerar_documentos.py`](gerar_documentos.py), [`pdf_multipagina.py`](pdf_multipagina.py)), o extrator de referência baseado em regras ([`extrair_referencia.py`](extrair_referencia.py)), o harness de LLMs ([`rodar_llm.py`](rodar_llm.py)) e as suítes unitárias ([`test_irpf_documentos.py`](../../scripts/formal/testes/test_irpf_documentos.py), [`test_irpf_harness.py`](../../scripts/formal/testes/test_irpf_harness.py)). **Concordância entre programas não prova conformidade com a lei** nem substitui revisão humana ou parecer jurídico.
> - **Sem publicação no README principal e sem placar inventado:** nenhuma nota agregada de benchmark é publicada em `README.md` ou `README.en.md`, e nenhuma resposta ou placar de LLM está pré-preenchido neste repositório. O programa da Receita Federal (`IRPF2026-1.5.zip`) e nenhum código descompilado dele são versionados neste repositório.

---

## Referência do motor oficial (PGD IRPF 2026)

- Artefato oficial: `https://downloadirpf.receita.fazenda.gov.br/irpf/2026/irpf/arquivos/IRPF2026-1.5.zip`
- SHA-256 verificado automaticamente pelo runner: `ae1512c278fbdcb6d9acd3d53e30ff4a441849c9ec8b6fa8dd3696abd40057f1`
- Diretório local fora da árvore git: `~/.cache/ci-tmp/irpf2026`
- Driver headless: [`oracle/Oracle.java`](oracle/Oracle.java) (instancia `serpro.ppgd.irpf.negocio.*` com `-Djava.awt.headless=true` usando JDK ≥ 17)
- O gabarito oficial ([`gabarito/oficial-pgd2026.jsonl`](gabarito/oficial-pgd2026.jsonl)) continua sendo produzido exclusivamente pelo motor do PGD IRPF 2026; os documentos sintéticos derivam apenas de [`casos/entradas.json`](casos/entradas.json).

---

## Escopo e limites de cobertura

### Temas cobertos nos 104 casos ([`casos/entradas.json`](casos/entradas.json))

Este benchmark cobre **exclusivamente** a Declaração de Ajuste Anual do **exercício 2026 / ano-calendário 2025** nos temas abaixo:

- **Salários e rendimentos tributáveis de PJ:** 1 a 4 fontes pagadoras para o titular (`c01`..`c06`, `c40`, `c85`, `c86`, etc.) e rendimentos PJ de dependentes (`c43`..`c52`, `c57`, `c104`).
- **Dependentes:** cônjuge/companheiro(a), filhos/enteados até 21 anos, filhos universitários/escola técnica até 24 anos e pais/avós/bisavós (`c07`..`c11`, `c100`).
- **Deduções legais:**
  - **Saúde:** médicos, dentistas, psicólogos, fisioterapeutas, fonoaudiólogos, terapeutas ocupacionais, hospitais/clínicas no Brasil e no exterior, planos de saúde (em folha e individuais) e reembolsos parciais/totais (`c12`..`c16`, `c87`, `c88`);
  - **Instrução:** titular, dependentes e alimentandos no Brasil e no exterior, múltiplos lançamentos e teto individual (`c17`..`c21`, `c89`, `c90`);
  - **PGBL (previdência complementar):** aportes abaixo, no limite exato e acima do teto de 12%, em folha e em seguradoras, inclusive sobre soma titular + dependente (`c22`..`c25`, `c47`, `c96`, `c97`);
  - **Pensão alimentícia:** decisão judicial e escritura pública, no Brasil e no exterior, em folha e direta (`c26`..`c28`, `c91`, `c92`);
  - **Previdência oficial:** INSS retido em folha (PJ e RRA) e contribuinte individual (GPS 1007 no carnê-leão).
- **Carnê-leão (titular e dependentes):** aluguel de pessoa física, trabalho autônomo de PF com livro-caixa, rendimentos do exterior (`outros`, em `c95`), INSS e DARF código 0190, mensal e sazonal (`c29`..`c33`, `c41`, `c53`..`c57`, `c94`..`c96`, `c99`, `c104`).
- **RRA (Lei nº 7.713/1988, art. 12-A):** tributação exclusiva na fonte (6, 12, 20, 24, 30, 36 e 60 meses, com previdência e pensão) e opção irretratável pelo ajuste anual (`c58`..`c67`, `c104`).
- **Fronteiras numéricas e distratores:** viradas das 4 faixas da tabela anual AC 2025 (teto exato e +1 centavo em `c68`..`c75`), sensibilidade `truncar` vs. `HALF_EVEN` (`c76`..`c79`), teto exato do desconto simplificado (`c80`..`c81`) e fronteira de ±1 centavo nas deduções em torno do teto simplificado (`c82`..`c84`, com empate do imposto truncado no PGD), além de centavos quebrados (`c101`), alta renda (`c102`), piso zero (`c103`) e distratores isentos/exclusivos (poupança, dividendos, FGTS, 13º, PLR e CDB).

### O que está explicitamente FORA deste benchmark

Não são modelados nem testados aqui:

- **Ganho de capital** (alienação de bens e direitos / GCAP);
- **Renda variável** (ações, FIIs, ETFs, derivativos, criptoativos);
- **Atividade rural**;
- **Bens e direitos** (evolução patrimonial) e **dívidas e ônus reais**;
- **Rendimentos e aplicações no exterior além de carnê-leão (`outros`)** (ex.: aplicações financeiras no exterior, offshores e trusts sob a Lei nº 14.754/2023, compensação de imposto pago no exterior);
- **Espólio** e declaração de saída definitiva;
- **Lei nº 15.270/2025 — ajuste anual do exercício 2027 (ano-calendário 2026)**: ainda não há PGD IRPF 2027 oficial da Receita Federal publicado para servir de oráculo diferencial (as fórmulas legais da Lei nº 15.270/2025 estão formalizadas em `Formal/Irpf.lean` e executáveis em `scripts/formal/irpf`, mas não integram este benchmark diferencial contra o PGD 2026).

---

## Pacotes de documentos sintéticos realistas

[`gerar_documentos.py`](gerar_documentos.py) (apenas biblioteca padrão do Python + `pdftotext` do Poppler para extração) gera deterministicamente (semente fixa `20260430`) um pacote de documentos separados em arquivos para cada um dos 104 casos, em texto (`texto/*.txt`), PDF 1.4 multipágina A4 (`pdf/*.pdf`, via [`pdf_multipagina.py`](pdf_multipagina.py), sem o corte legado de 68 linhas) e texto extraído deterministicamente dos PDFs (`pdf_texto/*.txt`, via `pdftotext -layout -enc UTF-8`).

- **Natureza sintética (importante):** os pacotes são **documentos sintéticos no leiaute oficial**, gerados a partir de [`casos/entradas.json`](casos/entradas.json) — **não são informes reais de pessoas físicas**, não contêm dados pessoais reais, não incluem ruído de scanner/OCR nem heterogeneidade visual de dezenas de sistemas reais de folha ou bancos.
- **Leiaute oficial citado no código:** o Comprovante de Rendimentos segue o modelo vigente do **Anexo I e Anexo II da IN RFB nº 2.060, de 13 de dezembro de 2021** (DOU de 15/12/2021, seção 1, p. 86; Quadros 1 a 8, um arquivo por fonte pagadora e por beneficiário), conferido na visão multivigente oficial da Receita Federal (`https://normasinternet2.receita.fazenda.gov.br/#/consulta/externa/122177`), com atualização do cabeçalho ministerial para "Ministério da Fazenda" (Lei nº 14.600/2023).
- **Documentos separados por caso:** ficha cadastral (titular, dependentes e eventual opção irretratável de RRA pelo ajuste anual), comprovantes de rendimentos PJ (Quadros 1–8, incluindo PGBL em folha na Linha 3 do Quadro 3, pensão em folha na Linha 4, isentos no Quadro 4, 13º e PLR no Quadro 5, RRA no Quadro 6 e plano de saúde descontado em folha no Quadro 7 com titular e dependentes separados), recibos de saúde em texto livre, declaração anual do plano de saúde com valores por beneficiário e reembolsos, declarações de instituições de ensino por aluno, informes PGBL de seguradoras, decisões judiciais/escrituras públicas de pensão, demonstrativos mensais de carnê-leão (aluguel, autônomo/livro-caixa, exterior, GPS 1007 e DARF 0190) e **informes bancários com poupança (isento) e CDB (tributação exclusiva) como distratores em todos os 104 casos**.
- **Isolamento anti-vazamento e manifesto SHA-256:** nenhum documento contém código de pagamento do PGD, código de dependência, sigla `T`/`D`/`A`, slug do caso (`c01-...`), a expressão "parcela não dedutível" ou caminhos do repositório/gabarito. Cada pacote usa um ID opaco (`doc-<12 hex>`) vinculado ao `caso_id` e aos hashes SHA-256 apenas no manifesto fora da pasta `pacotes/` (`<dir_saida>/manifesto.json`, conferido contra o manifesto portátil versionado em [`documentos-manifesto.json`](documentos-manifesto.json)).

---

## Resultados medidos (nível `teste`, sem respostas de LLM)

| Checagem (nível `teste`, não é prova formal) | Artefato / Comando | Resultado medido |
|---|---|---|
| Tabela anual AC 2025 — Rust (`irpf`) vs. PGD IRPF 2026 (`20.602` bases) | [`resumo-diferencial.json`](resumo-diferencial.json) | **0 divergências** (`20.602/20.602`) |
| Tabela anual AC 2025 — Lean (`irpf_vetores`) vs. PGD IRPF 2026 (`20.602` bases) | [`resumo-diferencial.json`](resumo-diferencial.json) | **0 divergências** (`20.602/20.602`) |
| Declaração completa (104 casos × 10 campos = 1.040 linhas) — Rust (`trunc`) vs. PGD oficial | [`resumo-diferencial.json`](resumo-diferencial.json) | **104/104 strict**, **104/104 lenient**, **1.040/1.040 linhas** |
| RRA exclusivo na fonte (`imposto_rra_exclusivo`, 7 casos tributáveis) — Rust vs. PGD oficial | [`resumo-diferencial.json`](resumo-diferencial.json) | **7/7 exatos ao centavo** |
| Sensibilidade `HALF_EVEN` (ABNT NBR 5891) vs. PGD oficial (`trunc`) | [`resumo-diferencial.json`](resumo-diferencial.json) | **77/104 casos** diferem em 1 centavo (`27/104` strict, `104/104` lenient) |
| Geração determinística dos pacotes sintéticos (texto + PDF multipágina A4 + `pdftotext`) | [`documentos-manifesto.json`](documentos-manifesto.json) / [`test_irpf_documentos.py`](../../scripts/formal/testes/test_irpf_documentos.py) | **104 casos**, **442 arquivos**, **122 PDFs multipágina** (0 falhas `pdftotext`, 0 vazamentos) |
| Checagem empírica de suficiência (nível `teste`) — extrator de referência (sem LLM) sobre `texto/` → Rust vs. PGD | [`extrair_referencia.py`](extrair_referencia.py) / [`test_irpf_documentos.py`](../../scripts/formal/testes/test_irpf_documentos.py) | **104/104 strict**, **1.040/1.040 linhas**, **7/7 RRA exclusivo** |
| Checagem empírica de suficiência (nível `teste`) — extrator de referência (sem LLM) sobre `pdf_texto/` (`pdftotext`) → Rust vs. PGD | [`extrair_referencia.py`](extrair_referencia.py) / [`test_irpf_documentos.py`](../../scripts/formal/testes/test_irpf_documentos.py) | **104/104 strict**, **1.040/1.040 linhas**, **7/7 RRA exclusivo** |

As divergências legais/aritméticas encontradas no gabarito e nas tabelas estão documentadas separadamente do placar em [`celulas-discutiveis.md`](celulas-discutiveis.md).

---

## Harness de LLMs ([`rodar_llm.py`](rodar_llm.py)): o que cada modo mede e o que NÃO mede

Nenhuma resposta de LLM está pré-preenchida ou inventada neste repositório. O script expõe o JSON Schema completo do objeto `caso` em `TOOL_SCHEMA` (alinhado a [`scripts/formal/irpf/src/ajuste.rs`](../../scripts/formal/irpf/src/ajuste.rs)), nunca cita caminhos do repositório ou do gabarito nos prompts e registra a resposta crua integral (`raw_response`).

| Modo (`--modo`) | Entrada enviada ao modelo | O que mede | O que NÃO mede |
|---|---|---|---|
| `sem_ferramenta` | JSON estruturado sanitizado (sem `descricao`/`temas`, com `id` opaco) | Aritmética fiscal e aplicação das regras do IRPF AC 2025 diretamente pelo modelo | Leitura de documentos, classificação de recibos ou uso de ferramenta |
| `com_calculadora` | JSON estruturado sanitizado + ferramenta `calcular_irpf_2025` (`TOOL_SCHEMA` completo) | Chamada correta da calculadora Rust sobre dados já estruturados | Extração documental nem cálculo aritmético puro do modelo |
| `so_informe` (com ou sem `--com-ferramenta`) | Pacote de documentos sintéticos em texto (`pacotes/<id_opaco>/texto/`, IN RFB nº 2.060/2021 + recibos + declarações + distratores bancários) | Extração de múltiplos documentos sintéticos sem códigos PGD/slugs, cruzamento de reembolsos/folha/dependentes e descarte de distratores — somado ao cálculo manual (sem `--com-ferramenta`) ou à montagem do argumento `caso` para o motor Rust (com `--com-ferramenta`) | Informes reais de pessoas físicas, OCR sobre documentos escaneados, visão computacional sobre páginas renderizadas; e, com `--com-ferramenta`, não mede cálculo aritmético puro pelo modelo (delegado ao motor Rust) |
| `so_pdf` (com ou sem `--com-ferramenta`) | Texto extraído deterministicamente dos PDFs multipágina (`pacotes/<id_opaco>/pdf_texto/` via `pdftotext -layout -enc UTF-8`) | O mesmo que `so_informe`, incluindo tolerância a quebras de página e layout espacial produzidos por `pdftotext` em PDFs multipágina | PDFs reais de pessoas físicas, visão multimodal direta sobre imagens de PDF, ruído de OCR em documentos digitalizados; e, com `--com-ferramenta`, não mede cálculo aritmético puro pelo modelo (delegado ao motor Rust) |
| `dossie_estruturado` *(legado — só comparação)* | Renderização tabular 1:1 legada (já com códigos PGD `[01]`..`[36]`, `Código dependência` e `"Parcela não dedutível"` separados) | Comparação histórica contra o formato anterior do harness (conversão de formato tabular já classificado) | Leitura realista de informes de rendimentos ou classificação fiscal de recibos |

---

## Como reproduzir

Pré-requisitos: `cargo` (Rust), `python3` (biblioteca padrão), `pdftotext` (`poppler-utils`) e, opcionalmente para reexecutar o PGD oficial da Receita, JDK ≥ 17 (`javac`/`java`).

```sh
# 1. Compilar o motor Rust (e, opcionalmente, o binário Lean irpf_vetores)
cargo build --release --locked --manifest-path scripts/formal/irpf/Cargo.toml
(cd scripts/formal/lean && lake build irpf_vetores)

# 2. Conferir o benchmark diferencial (sem Java: valida artefatos + Rust 104/104; com --conferir: roda PGD headless)
python3 benchmark/irpf/executar.py --validar-artefatos
python3 benchmark/irpf/executar.py --conferir

# 3. Gerar os 104 pacotes de documentos sintéticos (texto + PDF multipágina + extração pdftotext + manifesto SHA-256)
python3 benchmark/irpf/gerar_documentos.py \
  --saida ~/.cache/ci-tmp/irpf-documentos \
  --conferir-manifesto-repo

# 4. Rodar a checagem empírica de suficiência (nível teste, extrator sem LLM: 104/104 em texto e pdf_texto)
python3 benchmark/irpf/extrair_referencia.py \
  --dir-documentos ~/.cache/ci-tmp/irpf-documentos \
  --fonte ambos --verificar

# 5. Validar o harness e rodar a suíte unitária completa do benchmark IRPF
python3 benchmark/irpf/rodar_llm.py --validar --dir-documentos ~/.cache/ci-tmp/irpf-documentos
python3 -m unittest discover -s scripts/formal/testes -p 'test_irpf_*.py' -v
```

### Exemplos de transporte do harness (fora do repositório)

```sh
# A) Transporte por arquivos (1 prompt por caso ou em lotes com --tamanho-lote N)
#    Com --com-ferramenta, o agente externo devolve apenas o argumento JSON `caso` e o harness roda o motor Rust.
python3 benchmark/irpf/rodar_llm.py \
  --modo so_informe --com-ferramenta \
  --dir-documentos ~/.cache/ci-tmp/irpf-documentos \
  --exportar-prompts ~/.cache/ci-tmp/irpf-run-so-informe

# Após gravar as respostas em ~/.cache/ci-tmp/irpf-run-so-informe/respostas/:
python3 benchmark/irpf/rodar_llm.py \
  --importar-respostas ~/.cache/ci-tmp/irpf-run-so-informe \
  --saida ~/.cache/ci-tmp/irpf-run-so-informe/log-cru.jsonl

# B) Transporte via endpoint HTTP compatível com /v1/chat/completions
python3 benchmark/irpf/rodar_llm.py --modo so_pdf --com-ferramenta --modelo meu-modelo --limite 3 --dry-run
python3 benchmark/irpf/rodar_llm.py --modo so_pdf --com-ferramenta --modelo meu-modelo \
  --dir-documentos ~/.cache/ci-tmp/irpf-documentos \
  --endpoint http://127.0.0.1:11434/v1/chat/completions \
  --saida ~/.cache/ci-tmp/irpf-llm-so-pdf.jsonl
```
