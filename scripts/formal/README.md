# Verificador do acervo

`formal` é um programa em Rust que lê as normas em Markdown deste repositório
e aponta erros no texto. Cada achado sai numa linha JSONL com o arquivo, a
linha, o trecho, o tipo, a confiança (`alta`, `media` ou `baixa`) e, quando há,
um certificado. O programa não interpreta a lei: confere números, datas e
referências que dá para checar mecanicamente.

## O que é checado

| O que aponta | Tipos de achado | Certificado | Como o achado é sustentado |
|---|---|---|---|
| Remissão a dispositivo da própria norma que não existe, foi revogado ou vetado, foi declarado inconstitucional ou está em outro ponto do artigo | `interna-inexistente`, `interna-revogada`, `interna-vetada`, `interna-inconstitucional`, `interna-deslocada` | não | regex/parser + testes + conferência na fonte |
| Remissão a dispositivo de outra norma federal do acervo que não existe, ou que já não vigorava na data | `externa-inexistente`, `remissao-nao-vigente` | não | regex/parser + grafo de vigência + testes + conferência na fonte |
| Citação de ato com data que não bate com o ato de mesmo número no acervo | `citacao-data` | não | regex + índice de atos do acervo + testes + conferência na fonte |
| Data que não existe no calendário, com mês por extenso ou em `DD/MM/AAAA` e `DD.MM.AAAA` | `data-impossivel` | não | regex + calendário de `src/nucleo.rs` + testes + conferência na fonte |
| Divergência entre algarismos e extenso em reais, percentuais e quantidades inteiras com unidade explícita (dias, anos, vagas, vezes, entre outras) | `extenso-divergente` | não | regex + leitura do extenso + testes + conferência na fonte |
| Condição que nenhum valor, percentual, prazo/idade ou data satisfaz ("superior a X e inferior a Y" com X ≥ Y) | `condicao-impossivel` | cvc5 (`unsat`) | fórmula emitida pelo Rust + conferência na fonte |
| Faixas irmãs (incisos ou alíneas de uma tabela de valores, percentuais, prazos/idades, salários mínimos ou datas) com buraco ou sobreposição | `faixas-lacuna`, `faixas-sobreposicao`, `faixas-lacuna-fronteira`, `faixas-sobreposicao-fronteira` | cvc5 (`sat` com testemunha) | fórmula emitida pelo Rust + conferência na fonte |
| Texto estadual ou municipal incompatível com a CF emendada ([`CONSTITUICAO.md`](CONSTITUICAO.md)) | `conflito-constitucional` | não | regex estreita (no máximo `media`) + testes + conferência na fonte |
| Técnica legislativa da LC 95/1998 (artigo duplicado, número pulado, parágrafo único com irmãos etc.; regras em `src/tecnica.rs`) | `designacao-duplicada`, `numeracao-lacuna`, `numero-reaproveitado`, `paragrafo-unico-com-irmaos`, `remissao-anterior-seguinte`, `marcador-inconstitucional` | não | regex/parser + testes + amostras revisadas à mão |

Os erros confirmados, com fonte, evidência e precisão por tipo, estão em
[`ERROS.md`](../../ERROS.md).

## Arquitetura em cinco camadas

Cada camada tem um único trabalho, sem sobreposição:

- **Rust (`src/`):** varre o acervo, extrai estrutura, remissões, datas, extensos e intervalos, e detecta os achados. Para condições e faixas, decide com as funções de `src/nucleo.rs` e emite a fórmula SMT-LIB 2 (`QF_LIA`) no campo `smt2`.
- **`cvc5` (`revalidar_smt2.py`):** único solver SMT; certifica a fórmula de cada achado de `condicao-impossivel` (`unsat`) e `faixas-*` (`sat` com a testemunha).
- **Kani (`src/nucleo.rs`):** prova a aritmética pura de datas, algarismos romanos, formatação em reais e intervalos usada pelo verificador.
- **Lean 4 (`lean/`):** experimental e fora da varredura; ver a última seção.
- **Aeneas (`lean-aeneas/`):** traduz para Lean o núcleo puro que a varredura executa (`nucleo-legal/`: calendário, `data_valida`, vigência, decisão de intervalos de `faixas-*`/`condicao-impossivel` e prorrogação de fim de semana do art. 183) e prova em `Refinamento.lean` que o Rust coincide com os modelos de `lean/`; o `cvc5` atua como segunda checagem independente sobre a fórmula SMT-LIB 2 emitida. Ver a última seção.

### Exemplo

O Decreto nº 43.216/2003 de Minas Gerais define, no art. 4º, III, média
empresa como a que tem receita bruta "superior a R$ 1.440.000,00 (um milhão,
quatrocentos e quarenta mil reais) e igual ou inferior a R$ 13.000,00 (treze
milhões de reais)". O extenso diz treze milhões; o algarismo diz treze mil.
Nenhuma receita é ao mesmo tempo maior que 1,44 milhão e no máximo 13 mil, e
a varredura emite:

```json
{"tipo": "condicao-impossivel", "confianca": "alta",
 "path": "estaduais/MG/br-mg-decreto-2003-03-14-43216.md", "linha": 29, "caminho": "art:4/inc:3",
 "detalhe": "nenhum valor satisfaz > R$ 1.440.000,00 e ≤ R$ 13.000,00",
 "smt2": "(set-logic QF_LIA)\n(declare-fun x () Int)\n(assert (and (> x 144000000) (<= x 1300000)))\n(check-sat)\n; esperado: unsat\n"}
```

Os valores estão em centavos. O cvc5 responde `unsat` para essa fórmula. O
caso está no conjunto dourado (`condicao-impossivel:114`), confirmado na fonte
oficial.

## Uso

Na raiz do repositório:

```sh
cargo test --release --locked --manifest-path scripts/formal/Cargo.toml
cargo run --release --locked --manifest-path scripts/formal/Cargo.toml -- achados.jsonl
```

Os diretórios padrão são `federal`, `estaduais` e `municipais`, relativos ao diretório atual; outros podem ser passados depois do arquivo de saída.

Avaliar a varredura contra o conjunto dourado (falha se um confirmado some ou cai de confiança, ou se falsos positivos conhecidos aumentam; detalhes em [`avaliacao/README.md`](avaliacao/README.md)):

```sh
cargo run --release --manifest-path scripts/formal/Cargo.toml --bin avaliar -- \
  achados.jsonl \
  scripts/formal/avaliacao/verificados.jsonl \
  --linha-de-base scripts/formal/avaliacao/linha-de-base.json
```

Revalidar os certificados (em `condicao-impossivel`, o campo `smt2` testa a fórmula dos limites; em `faixas-*`, fixa a testemunha; o comentário final registra o resultado esperado; sem pacotes Python externos):

```sh
python3 scripts/formal/revalidar_smt2.py achados.jsonl --solver /caminho/para/cvc5
```

Esses comandos, mais os de [`AGENTS.md`](../../AGENTS.md#antes-do-merge), rodam localmente antes do merge.

## Reproduzir do zero

O GitHub Actions está desligado neste repositório; os arquivos em
[`.github/workflows/`](../../.github/workflows/) servem de roteiro e fixam as
mesmas versões desta seção. Testado em Linux x86_64. Todos os comandos partem
da raiz de um clone (`git clone --depth 1 https://github.com/Licitei/leis`, que
traz o acervo inteiro).

### Ferramentas

| Ferramenta | Versão | Para quê | Como obter |
|---|---|---|---|
| Rust (`cargo`) | estável; conferido com 1.96.0 | testes, varredura, `avaliar` | [rustup](https://rustup.rs) |
| Python | 3.9 ou mais nova, só biblioteca padrão | contagens, checagens, revalidação SMT | sistema |
| `cvc5` | 1.4.2 | revalidar os certificados SMT-LIB | `cvc5-Linux-x86_64-static.zip` do [release cvc5-1.4.2](https://github.com/cvc5/cvc5/releases/tag/cvc5-1.4.2) (SHA-256 em [`formal.yml`](../../.github/workflows/formal.yml)) |
| Kani | 0.68.0 | provas do núcleo aritmético | `cargo install --locked kani-verifier --version 0.68.0 && cargo kani setup` (o `setup` instala o toolchain Rust noturno que o Kani usa) |
| `elan` | 4.2.4 | instala o Lean da versão em `lean/lean-toolchain` (v4.36.0) | [release do elan](https://github.com/leanprover/elan/releases/tag/v4.2.4) (SHA-256 em [`formal-lean.yml`](../../.github/workflows/formal-lean.yml)) |
| Charon e Aeneas | release `nightly-2026.12.10-0a8562f` | regenerar e conferir `lean-aeneas/NucleoLegal.lean` | `aeneas-linux-x86_64.tar.gz` do [release](https://github.com/AeneasVerif/aeneas/releases/tag/nightly-2026.12.10-0a8562f) (SHA-256 em [`formal-aeneas.yml`](../../.github/workflows/formal-aeneas.yml)), mais `rustup toolchain install nightly-2026-11-25 --profile minimal -c rustc-dev -c llvm-tools -c rust-src` |

Só o `baixar_pl.py` (fora da reprodução) usa pacote Python externo (`pypdf`).

### Verificador, dourado e certificados

```sh
cargo test --release --locked --manifest-path scripts/formal/Cargo.toml
cargo run --release --locked --manifest-path scripts/formal/Cargo.toml -- achados.jsonl > resumo.json
cargo run --release --locked --manifest-path scripts/formal/Cargo.toml --bin avaliar -- \
  achados.jsonl scripts/formal/avaliacao/verificados.jsonl \
  --linha-de-base scripts/formal/avaliacao/linha-de-base.json   # termina em "portão de regressão: ok"
python3 scripts/formal/revalidar_smt2.py achados.jsonl --solver /caminho/para/cvc5   # "divergem: 0; inválidos: 0"
python3 scripts/formal/exportar_erros.py --conferir   # números dos READMEs, ERROS.md e COBERTURA.md
python3 scripts/formal/testes/conferir_docs.py
python3 scripts/formal/avaliacao/preencher_proveniencia.py --conferir
python3 -m unittest discover -s scripts/formal/testes -p 'test_*.py'
```

`nucleo-legal/` não tem `Cargo.lock` próprio (`gerar.py` o apaga a cada
tradução) nem testes de unidade: entra no `Cargo.lock` de `scripts/formal`,
e suas garantias vêm do Kani e da prova Aeneas abaixo.

### Kani, Lean e Aeneas

```sh
cargo kani --manifest-path scripts/formal/Cargo.toml
(cd scripts/formal/lean && lake build)     # imprime os axiomas de cada módulo
(cd scripts/formal/lean && lake env leanchecker --fresh Formal)
(cd scripts/formal/lean && lake check)    # requer bwrap (bubblewrap)
(cd scripts/formal/lean && lake comparator)   # compara Formal contra Formal/Enunciados/ (comparator.json); requer bwrap
python3 scripts/formal/verificar_ponte_lean.py
python3 scripts/formal/testes/test_cenarios_reforma.py
AENEAS_DIR=/caminho/do/release/aeneas python3 scripts/formal/lean-aeneas/gerar.py --conferir
(cd scripts/formal/lean-aeneas && lake exe cache get && lake build)
```

Os enunciados protegidos dos cinco módulos jurídicos cobertos pelo
`comparator.json` ficam em `scripts/formal/lean/Formal/Enunciados/` e são
conferidos contra `Formal` por `lake comparator`
(`permitted_axioms = ["propext", "Quot.sound", "Classical.choice"]`, sem
`sorry`). As dependências compartilhadas importadas por ambos os lados e o
módulo de cenários executáveis ficam fora desse snapshot separado e seguem
conferidos por `lean-aeneas/`, `verificar_ponte_lean.py` e
`test_cenarios_reforma.py` (detalhes em [`EXPERIMENTOS.md`](EXPERIMENTOS.md)).
Agentes mexem apenas nas provas; alterar um enunciado ou definição em
`Formal/Enunciados/` (ou nas dependências compartilhadas) exige PR separado
explicando a mudança em português e revisão do SWE 2.1.

O `lake exe cache get` baixa o cache pré-compilado do Mathlib (alguns GB em
disco); sem ele, o `lake build` de `lean-aeneas/` compila o Mathlib inteiro.
As harnesses Kani de divisão euclidiana (`divisao_euclidiana_divisor_*`) levam
bem mais tempo que as demais (detalhes e medições em [`EXPERIMENTOS.md`](EXPERIMENTOS.md)).

## O que fica sem prova

- O certificado do `cvc5` prova a fórmula emitida, não a extração do texto: se a regex leu o limite errado, a fórmula certa é sobre o número errado.
- O Kani prova só a aritmética de `src/nucleo.rs`; não prova regexes, parsers nem a leitura de frases.
- A prova Aeneas cobre só as funções de `nucleo-legal/` e confia no Charon, no Aeneas, no `rustc` e no LLVM; ela liga o Rust aos modelos Lean, cuja fidelidade à lei continua dependendo de revisão humana.
- O parser de estrutura, as expressões regulares (remissões, datas, citações, valores, percentuais, conflito constitucional) e a leitura de números por extenso só têm testes e o conjunto dourado; podem perder erros reais e produzir falsos positivos.
- Também ficam sem prova: a classificação de confiança e a montagem dos achados, o próprio `cvc5`, a captura do acervo em Markdown e a conferência manual do dourado.
- O conjunto dourado não prova correção: impede que confirmados sumam e que falsos positivos conhecidos voltem em `alta`.

## O que pode falhar

- **Estrutura** (`src/estrutura.rs`): itens sem rótulo, anexos que reiniciam a numeração e redações citadas de outra norma tornam a estrutura incerta e baixam a confiança.
- **Remissões** (`src/remissoes.rs`): homônimos em outros segmentos, redações antigas e listas ambíguas de subdispositivos reduzem a confiança.
- **Citações e datas** (`src/main.rs`): número de ato reutilizado ou citação local podem enganar o índice, que não distingue erro do texto de erro do metadado.
- **Datas** (`src/remissoes.rs`): reconhece também “dia 31 do mês de abril”, dias de fim de mês escritos por extenso e anos escritos em algarismos ou por extenso. Sem ano, só aponta dias impossíveis em qualquer ano. Nos formatos adicionais, datas em notas editoriais identificadas saem em confiança média.
- **Extenso** (`src/extenso.rs`): redações históricas, unidade omitida, cruzeiros e frações parciais saem em confiança média ou ficam fora.
- **Captura** (`src/main.rs`): MPs federais de 1999–2000 têm perda sistemática de dígitos na transcrição; extenso e faixas desse bloco saem com `origem_provavel: "captura"`.
- **Vigência, grafo e lint-pl** (`src/vigencia.rs`, `src/grafo.rs`, `src/lint_pl.rs`, `curar_mps.py`): o grafo cobre poucas normas-piloto; prazos de MP sem ato declaratório são estimados (`estimado: true`).

## Conflito com a Constituição Federal emendada

`conflito-constitucional` usa expressões regulares estreitas sobre normas
estaduais e municipais contra âncoras oficiais em
[`dados/ancoras-constitucionais.json`](dados/ancoras-constitucionais.json),
com confiança máxima `media` e conferência na fonte oficial da norma local.
Âncoras, padrões e exclusões estão em [`CONSTITUICAO.md`](CONSTITUICAO.md).

## Experimentos e pilotos

Ficam em [`EXPERIMENTOS.md`](EXPERIMENTOS.md), fora da varredura principal.
Nenhum deles alimenta os achados em JSONL ou o conjunto dourado:

- a lista das provas Kani do núcleo puro (`src/nucleo.rs`);
- modelos em Lean 4, escritos à mão, de trechos da Lei 14.133/2021, dos
  Decretos do art. 182, da LC 123/2006, da LC 238/2026, da EC 132/2023 ×
  LC 214/2025, da LINDB com a LC 95/1998 e das competências legislativas
  da CF/88 (arts. 22–25, 30 e 32) (`lean/`), além dos cenários
  executáveis da transição 2026–2027 em
  [`results/cenarios-reforma.json`](../../results/cenarios-reforma.json)
  (conferidos por [`testes/test_cenarios_reforma.py`](testes/test_cenarios_reforma.py)).
  O kernel prova propriedades desses modelos; a fidelidade do modelo ao texto
  depende de revisão humana, e `verificar_ponte_lean.py` confere só coordenadas
  e valores contra `federal/`;
- o refinamento Rust → Lean (`lean-aeneas/`): o Aeneas traduz `nucleo-legal/`
  e o kernel prova, para todas as entradas nas faixas declaradas, que o Rust
  da varredura termina sem overflow e devolve o valor dos modelos de calendário
  e vigência de `lean/`; os teoremas jurídicos sobre esses modelos passam a
  valer para o código executado;
- o piloto de cálculo de prazos processuais pós-2ª onda
  ([`prazos/README.md`](prazos/README.md) — **nunca** afirma provar que o prazo
  do caso está certo): [`Formal/Prazos.lean`](lean/Formal/Prazos.lean) e
  [`Formal/PrazosCodigos.lean`](lean/Formal/PrazosCodigos.lean) (**115** teoremas
  universais públicos / 120 declarações auditadas em `kernel-lean` + **21**
  âncoras literais conferidas por `verificar_ponte_lean.py`), refinamento Aeneas
  fechado para o núcleo de prazos do CPC (**6/6 teoremas** em `Refinamento.lean`,
  elevando `kernel-lean+aeneas` para **52**; `regras.rs` e `regimes_corridos.rs`
  permanecem em nível `teste` sem refinamento Aeneas), 4 harnesses Kani em
  `prazos/src/*.rs` (total **28** em `NIVEIS.md`), **264 registros** com fonte
  oficial nos 4 arquivos de calendário (`nacionais.json`, `estaduais.json`,
  `municipais-capitais.json`, `tribunais.json` — com pendências explícitas em
  `pendentes/*.json`), **16 regras** em `regras-codigos.json`, 57 vetores
  2015–2026 conferidos Rust × Lean (`conferir_prazos_rust_lean.py`), 31 vetores
  de códigos, `coletar_atos_tribunais.py` e `prazos_mcp.py` (nível `teste` /
  dados com fonte oficial, não são prova formal);
- o piloto tributário de IRPF e extensão IBS/CBS pós-2028
  ([`benchmark/irpf/README.md`](../../benchmark/irpf/README.md) e
  [`benchmark/README.md`](../../benchmark/README.md) — **nunca** afirma provar
  conformidade jurídica de uma declaração concreta):
  [`Formal/Irpf.lean`](lean/Formal/Irpf.lean) (**58 teoremas públicos** / 59
  declarações em `kernel-lean` + **21 âncoras literais** em `federal/`),
  [`Formal/ReformaTributariaDefinitiva.lean`](lean/Formal/ReformaTributariaDefinitiva.lean)
  (**17 teoremas públicos** em `kernel-lean` + **16 âncoras literais** cobrindo
  RSF 61/2026, transição 2029–2033, regime definitivo e `truncar` vs.
  `HALF_EVEN`), contraparte executável em Rust [`irpf/`](irpf/Cargo.toml) e
  benchmark diferencial contra o PGD IRPF 2026 v1.5 (**104/104 casos strict**,
  **20.602 bases** com 0 divergências Rust × Lean × PGD; nível `teste`, não é
  prova formal).
