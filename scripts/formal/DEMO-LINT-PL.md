# Demo reprodutível de `formal lint-pl`

> **Aviso sobre os exemplos:** Toda esta demonstração e todos os fixtures em
> [`testes/pl/`](testes/pl/) usam **exclusivamente Projetos de Lei fictícios e
> sintéticos**, construídos para fins didáticos sobre normas reais já presentes
> no acervo federal (Lei nº 14.133/2021, LC nº 123/2006 e Lei nº 13.709/2018).
> Nenhum PL real em tramitação é diagnosticado ou reproduzido aqui.

O subcomando `formal lint-pl` lê um projeto de lei em texto simples ou
Markdown, extrai suas instruções de alteração legislativa
([`src/instrucoes.rs`](src/instrucoes.rs)), materializa o estado vigente das
normas-alvo na data-base informada (`--em AAAA-MM-DD`) a partir do grafo
([`src/grafo.rs`](src/grafo.rs)) e aplica as regras de verificação de
[`src/lint_pl.rs`](src/lint_pl.rs).

## Rodar em 1 comando

Se o binário ainda não estiver compilado, compile uma vez a partir da raiz do
repositório (na máquina compartilhada, use `resource-run`):

```sh
cargo build --release --locked --manifest-path scripts/formal/Cargo.toml
```

Depois, execute a demo completa (que cria cache mínimo do grafo e índice reverso
em `$TMPDIR` ou `~/.cache/ci-tmp/leis-formal-demo-lint-pl` e imprime o relatório
em Markdown):

```sh
python3 scripts/formal/demo_lint_pl.py
```

Para validar determinismo entre cache frio e cache aquecido e conferir todos os
achados esperados:

```sh
python3 scripts/formal/demo_lint_pl.py --conferir
```

Opções úteis:

- `--formato {md,jsonl,resumo}`: imprime Markdown (padrão), JSONL ou resumo dos caminhos gerados;
- `--workdir DIR`: escolhe o diretório para o cache mínimo do grafo e os relatórios;
- `--em AAAA-MM-DD`: altera a data-base consultada (padrão: `2025-12-01`).

Para rodar os fixtures de regressão de `lint-pl`:

```sh
tmpbase="${TMPDIR:-$HOME/.cache/ci-tmp}"
python3 scripts/formal/testes/pl/conferir.py scripts/formal/target/release/formal "$tmpbase/grafo-pl" "$tmpbase/fixtures-pl"
```

## O que `formal lint-pl` checa

Todas as verificações abaixo são executadas pelo código atual de
[`src/lint_pl.rs`](src/lint_pl.rs):

| Código | Severidade | O que aponta | Como é sustentado | Fixture / Demo |
|---|---|---|---|---|
| `pl-acrescimo-colisao` | `erro` | Acréscimo tenta criar dispositivo cujo número já vigora na data-base | parser de instruções + snapshot do grafo | [`pl-01`](testes/pl/pl-01-acrescimo-colisao.txt), [`pl-10`](testes/pl/pl-10-veto-e-duplicata.txt), demo |
| `pl-reuso-numero-revogado` | `erro` | Acréscimo reutiliza número já revogado ou vetado (LC 95/1998, art. 12, III, *c*) | parser de instruções + histórico do grafo | [`pl-06`](testes/pl/pl-06-lacuna-e-reuso.txt) |
| `pl-alvo-inexistente` | `erro` | Nova redação, revogação, reticências ou pai estrutural aponta para dispositivo inexistente/não vigente | parser de instruções + snapshot do grafo | [`pl-02`](testes/pl/pl-02-alvo-inexistente.txt), demo |
| `pl-numeracao-lacuna` | `erro` | Acréscimo pula número, sufixo (`-A` → `-B`) ou alínea anterior na sequência vigente (LC 95/1998, art. 12, III, *b*) | parser de instruções + snapshot do grafo | [`pl-06`](testes/pl/pl-06-lacuna-e-reuso.txt), [`pl-08`](testes/pl/pl-08-estrutura-e-rotulo.txt) |
| `pl-numeracao-duplicata` | `erro` | Mais de uma instrução para o mesmo dispositivo no PL, ou coexistência de parágrafo único e `§ 2º` sem renumeração | parser de instruções + estado do overlay | [`pl-08`](testes/pl/pl-08-estrutura-e-rotulo.txt), [`pl-10`](testes/pl/pl-10-veto-e-duplicata.txt) |
| `pl-dispositivo-sem-numeracao` | `erro` | Bloco usa `Art. .` sem designar o número do artigo | parser de instruções | [`pl-08`](testes/pl/pl-08-estrutura-e-rotulo.txt) |
| `pl-rotulo-typo` | `erro` | Rótulo de artigo usa abreviatura incorreta `Ar.` em vez de `Art.` | verificação textual no bloco | [`pl-08`](testes/pl/pl-08-estrutura-e-rotulo.txt) |
| `pl-frase-truncada` | `erro` | Inciso ou alínea sem pontuação final nem reticências | verificação textual no bloco | [`pl-08`](testes/pl/pl-08-estrutura-e-rotulo.txt) |
| `pl-remissao-interna-quebrada` | `erro` | Texto novo cita dispositivo ausente na norma-alvo, ou revogação/substituição deixa órfã remissão já existente na norma | parser de estrutura/remissões + overlay do grafo | [`pl-03`](testes/pl/pl-03-remissao-quebrada.txt), [`pl-04`](testes/pl/pl-04-revoga-remetido.txt), demo |
| `pl-remissao-externa-quebrada` | `erro` | Texto novo cita dispositivo inexistente em outra norma presente no grafo, ou revogação/renumeração quebra citações em normas do `--indice-reverso` | parser de remissões + grafo / índice reverso | [`pl-09`](testes/pl/pl-09-remissao-externa.txt), demo |
| `pl-extenso-divergente` | `erro` | Algarismos e valor por extenso divergem no texto proposto pelo PL | regex + leitura de extenso ([`src/extenso.rs`](src/extenso.rs)) | [`pl-07`](testes/pl/pl-07-extenso-e-condicao.txt), demo |
| `pl-condicao-ou-faixa-invalida` | `erro` | Condição impossível ou lacuna/sobreposição em faixas no texto do PL | regex + aritmética de intervalos ([`src/condicoes.rs`](src/condicoes.rs), [`src/nucleo.rs`](src/nucleo.rs)) | [`pl-07`](testes/pl/pl-07-extenso-e-condicao.txt), demo |
| `pl-tecnica-lc95` | `erro` | Ausência de cláusula de vigência (`entra em vigor`), revogação genérica (`disposições em contrário`) ou uso de `passa a vigorar` sem nenhuma indicação `(NR)` no PL | regras textuais globais sobre LC 95/1998 (arts. 8º e 9º) | [`pl-05`](testes/pl/pl-05-tecnica-lc95.txt), demo |
| `pl-remissao-organizacional-incorreta` | `erro` | Reorganização de agrupamentos remetida ao art. 1º enunciativo em vez do bloco normativo | regra de comando em `lint_pl.rs` | teste unitário em `lint_pl.rs` |
| `pl-dispositivo-vetado-no-bloco` | `aviso` | Dispositivo marcado como `(VETADO)` no bloco de alteração | parser de bloco | [`pl-10`](testes/pl/pl-10-veto-e-duplicata.txt) |
| `pl-alvo-fora-do-acervo` | `aviso` | Norma-alvo não localizada no acervo/grafo; instrução não validada contra texto vigente | resolução de alvo | [`pl-09`](testes/pl/pl-09-remissao-externa.txt) |
| `pl-instrucao-sem-dispositivo` | `aviso` | Bloco de alteração reconhecido no comando sem dispositivos extraídos | parser de bloco | — |

## O que `formal lint-pl` NÃO checa (limites de camada)

- **Não é prova formal nem certificação `cvc5`:** `lint-pl` opera por
  parser estrutural, expressões regulares, regras de técnica legislativa e
  consulta a um snapshot do grafo na data-base. Mesmo quando aponta
  `pl-condicao-ou-faixa-invalida` (que usa a aritmética de
  [`src/nucleo.rs`](src/nucleo.rs)), o `lint-pl` **não emite** fórmulas
  SMT-LIB 2 (`smt2`) nem aciona o solver `cvc5`. Por isso todo relatório traz
  explicitamente `vigencia_certificada: false`.
- **Não interpreta a lei nem avalia mérito jurídico:** não julga
  constitucionalidade material, adequação orçamentária, competência tributária,
  impacto econômico ou intenção do legislador.
- **Depende da cobertura do grafo e do índice reverso:**
  - o grafo materializa apenas as normas-alvo resolvidas em `federal/` (e suas
    edições em `federal/edicoes/`); normas estaduais, municipais ou ausentes do
    acervo geram `pl-alvo-fora-do-acervo`;
  - a detecção de impacto sobre outras normas ao revogar ou renumerar um
    dispositivo exige passar `--indice-reverso` (gerado por uma varredura prévia
    do `formal`); sem esse arquivo, apenas citações externas em normas já
    carregadas no grafo são conferidas;
  - cláusulas como `Art. .` (sem numeração) ou listas multilinha de revogação
    sem norma-alvo no comando inicial ficam fora da árvore vigente.

## Exemplos de saída dos fixtures

### 1. Revogação que quebra remissão interna ([`pl-04-revoga-remetido.txt`](testes/pl/pl-04-revoga-remetido.txt))

Markdown gerado por `formal lint-pl`:

```markdown
# Relatório de Lint Legislativo — scripts/formal/testes/pl/pl-04-revoga-remetido.txt

Base vigente consultada em: 2025-12-01 (vigencia_certificada: false)

Resumo: 2 instruções analisadas | 1 OK | 1 ERRO | 0 AVISO

## Art. 1 do PL — Acrescimo em br-federal-lei-2021-04-01-14133 art:102-A

- **Comando:** Art. 1º A Lei nº 14.133, de 1º de abril de 2021, passa a vigorar acrescida do art. 102-A:
- **Status:** OK
- **Explicação:** instrução aplicável ao texto-base extraído; nenhum erro estrutural detectado.

## Art. 2 do PL — Revogacao em br-federal-lei-2021-04-01-14133 art:191

- **Comando:** o art. 191 da Lei nº 14.133, de 2021.
- **Status:** ERRO
- **ERRO** (`pl-remissao-interna-quebrada`): após aplicar esta instrução a todo o texto vigente, passa a faltar o dispositivo remetido art:191
```

JSONL correspondente ([`pl-04-revoga-remetido.expected.jsonl`](testes/pl/pl-04-revoga-remetido.expected.jsonl)):

```json
{"ordem":1,"artigo_pl":"1","operacao":"acrescimo","alvo_norma":"br-federal-lei-2021-04-01-14133","comando":"Art. 1º A Lei nº 14.133, de 1º de abril de 2021, passa a vigorar acrescida do art. 102-A:","dispositivo":"art:102-A","status":"ok","achados":[]}
{"ordem":2,"artigo_pl":"2","operacao":"revogacao","alvo_norma":"br-federal-lei-2021-04-01-14133","comando":"o art. 191 da Lei nº 14.133, de 2021.","dispositivo":"art:191","status":"erro","achados":[{"codigo":"pl-remissao-interna-quebrada","severidade":"erro","explicacao":"após aplicar esta instrução a todo o texto vigente, passa a faltar o dispositivo remetido art:191","sugestao":null}]}
```

### 2. Lacuna de numeração e reuso de número vetado ([`pl-06-lacuna-e-reuso.txt`](testes/pl/pl-06-lacuna-e-reuso.txt))

Markdown gerado por `formal lint-pl`:

```markdown
# Relatório de Lint Legislativo — scripts/formal/testes/pl/pl-06-lacuna-e-reuso.txt

Base vigente consultada em: 2025-12-01 (vigencia_certificada: false)

Resumo: 1 instruções analisadas | 0 OK | 1 ERRO | 0 AVISO

## Art. 1 do PL — Acrescimo em br-federal-lei-2021-04-01-14133 art:102-B

- **Comando:** Art. 1º A Lei nº 14.133, de 1º de abril de 2021, passa a vigorar acrescida dos arts. 102-B e 172:
- **Status:** ERRO
- **ERRO** (`pl-numeracao-lacuna`): cria art:102-B, mas art:102-A não existe na sequência vigente
  - **Sugestão:** renumerar o acréscimo na sequência da LC 95/1998, art. 12, III, b
- **ERRO** (`pl-reuso-numero-revogado`): art:172 reutiliza número que já existiu e foi revogado ou vetado, em tensão com a LC 95/1998, art. 12, III, c
  - **Sugestão:** use sufixo -A, -B etc. sem reaproveitar número revogado
```

JSONL correspondente ([`pl-06-lacuna-e-reuso.expected.jsonl`](testes/pl/pl-06-lacuna-e-reuso.expected.jsonl)):

```json
{"ordem":1,"artigo_pl":"1","operacao":"acrescimo","alvo_norma":"br-federal-lei-2021-04-01-14133","comando":"Art. 1º A Lei nº 14.133, de 1º de abril de 2021, passa a vigorar acrescida dos arts. 102-B e 172:","dispositivo":"art:102-B","status":"erro","achados":[{"codigo":"pl-numeracao-lacuna","severidade":"erro","explicacao":"cria art:102-B, mas art:102-A não existe na sequência vigente","sugestao":"renumerar o acréscimo na sequência da LC 95/1998, art. 12, III, b"},{"codigo":"pl-reuso-numero-revogado","severidade":"erro","explicacao":"art:172 reutiliza número que já existiu e foi revogado ou vetado, em tensão com a LC 95/1998, art. 12, III, c","sugestao":"use sufixo -A, -B etc. sem reaproveitar número revogado"}]}
```

### 3. Impacto reverso e combinação completa (`demo_lint_pl.py`)

Ao executar `python3 scripts/formal/demo_lint_pl.py`, o PL fictício combina em um
único arquivo:

1. **Colisão de acréscimo** (`art. 75` da Lei nº 14.133/2021 → `pl-acrescimo-colisao`);
2. **Alvo inexistente** (`art. 999` da Lei nº 14.133/2021 → `pl-alvo-inexistente`);
3. **Remissões quebradas e defeitos numéricos no bloco novo** (`art. 102-A` da
   Lei nº 14.133/2021 → `pl-remissao-interna-quebrada`,
   `pl-remissao-externa-quebrada` contra a LC nº 123/2006,
   `pl-extenso-divergente` e `pl-condicao-ou-faixa-invalida`);
4. **Instrução aplicável sem erros** (`art. 42` da LC nº 123/2006 → `OK`);
5. **Impacto reverso via índice reverso** ao revogar o `art. 79` da Lei
   nº 14.133/2021 (citado pelo Decreto nº 11.878/2024) e o `art. 23` da Lei
   nº 13.709/2018 (citado pelo Decreto nº 10.046/2019);
6. **Técnica legislativa da LC 95/1998** (`pl-tecnica-lc95`: ausência de
   cláusula de vigência, revogação genérica e blocos sem `(NR)`).
