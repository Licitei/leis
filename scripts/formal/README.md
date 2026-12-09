# Verificação formal do acervo

`formal` é um programa em Rust que lê as <!-- n:acervo.normas_total -->232.848<!-- /n --> normas em Markdown
deste repositório e aponta erros no texto. Cada achado sai numa linha JSONL
com o arquivo, a linha, o trecho, o tipo, a confiança (`alta`, `media` ou
`baixa`) e, quando há, um certificado. O programa não interpreta a lei:
confere números, datas e referências que dá para checar mecanicamente.

## O que é checado

| O que aponta | Tipos de achado | Certificado | Como o achado é sustentado |
|---|---|---|---|
| Remissão a dispositivo da própria norma que não existe, foi revogado ou vetado, foi declarado inconstitucional ou está em outro ponto do artigo | `interna-inexistente`, `interna-revogada`, `interna-vetada`, `interna-inconstitucional`, `interna-deslocada` | não | Regex/parser + testes + conferência manual na fonte (dourado) |
| Remissão a dispositivo de outra norma federal do acervo que não existe, ou que já não vigorava na data | `externa-inexistente`, `remissao-nao-vigente` | não | Regex/parser + grafo de vigência + testes + conferência na fonte |
| Citação de ato com data que não bate com o ato de mesmo número no acervo | `citacao-data` | não | Regex + índice de atos do acervo + testes + conferência na fonte |
| Data que não existe no calendário (31 de abril, 29 de fevereiro em ano comum) | `data-impossivel` | não | Regex + validade de calendário em `src/nucleo.rs` + testes + conferência na fonte |
| Valor em algarismos diferente do valor por extenso | `extenso-divergente` | não | Regex + leitura do extenso + testes + conferência na fonte |
| Condição que nenhum valor ou data satisfaz ("superior a X e inferior a Y" com X ≥ Y) | `condicao-impossivel` | SMT-LIB, validado no cvc5 | Fórmula SMT-LIB (`QF_LIA`, `unsat`) emitida pelo Rust e certificada no cvc5 |
| Faixas irmãs (incisos de uma tabela de valores ou datas) com buraco ou sobreposição | `faixas-lacuna`, `faixas-sobreposicao`, `faixas-lacuna-fronteira`, `faixas-sobreposicao-fronteira` | SMT-LIB, validado no cvc5 | Fórmula SMT-LIB (`QF_LIA`, `sat` com testemunha) emitida pelo Rust e certificada no cvc5 |
| Técnica legislativa da LC 95/1998 (artigo duplicado, número pulado, parágrafo único com irmãos etc.) | `designacao-duplicada`, `numeracao-lacuna`, `numero-reaproveitado`, `paragrafo-unico-com-irmaos`, `remissao-anterior-seguinte`, `marcador-inconstitucional` | não | Regex/parser + testes + amostras revisadas à mão |

## Arquitetura em quatro camadas

Cada camada tem um único trabalho, sem sobreposição:

- **Rust (`src/`):** varre o acervo em Markdown, extrai estrutura, remissões, datas, extensos e intervalos, e detecta os achados. Para condições e faixas, decide com as funções puras de `src/nucleo.rs` e emite diretamente a fórmula SMT-LIB 2 (`QF_LIA`) no campo `smt2`, sem Z3.
- **SMT / `cvc5` (`revalidar_smt2.py`):** único solver SMT; certifica independentemente cada achado de `condicao-impossivel` (`unsat`) e `faixas-*` (`sat` com a testemunha). O certificado prova a fórmula emitida, não a extração do texto.
- **Kani (`src/nucleo.rs`):** prova a aritmética pura de datas, algarismos romanos, formatação em reais e intervalos (`mais_restritivo`, `satisfaz`, `intervalo_vazio`, `intervalo_intersecao`, `intervalo_buraco`) usada pelo verificador. Não prova regexes, parsers nem interpretação de frases.
- **Lean 4 (`lean/`, ver [`EXPERIMENTOS.md`](EXPERIMENTOS.md)):** fora da varredura e sem recertificar saídas do Rust; reservado apenas a provas semânticas sobre regras jurídicas interconectadas que Rust, `cvc5` e Kani não provam, com trava de ponte (`verificar_ponte_lean.py`) contra `federal/`.

Fora condições e faixas, nenhum achado tem certificado SMT: a garantia é regex/parser, testes unitários e o conjunto dourado (<!-- n:dourado.registros -->742<!-- /n --> registros conferidos na fonte oficial, usados como catraca na CI). A lista de erros confirmados com fonte, evidência e proveniência está em [`ERROS.md`](../../ERROS.md), gerada por [`exportar_erros.py`](exportar_erros.py) junto com [`results/counts.json`](../../results/counts.json). Os números entre marcadores nesta página saem dessa contagem, e a CI falha se divergirem.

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
cargo test --release --manifest-path scripts/formal/Cargo.toml
cargo run --release --manifest-path scripts/formal/Cargo.toml -- achados.jsonl
```

Os diretórios padrão são `federal`, `estaduais` e `municipais`, relativos ao diretório atual. Para usar outros diretórios:

```sh
cargo run --release --manifest-path scripts/formal/Cargo.toml -- achados.jsonl federal estaduais municipais
```

## Avaliação contra o conjunto dourado

`avaliacao/verificados.jsonl` contém achados conferidos manualmente contra fontes oficiais. Uma varredura é avaliada pela chave `(tipo, path, trecho)`, sem depender da linha:

```sh
cargo run --release --manifest-path scripts/formal/Cargo.toml --bin avaliar -- \
  achados.jsonl \
  scripts/formal/avaliacao/verificados.jsonl \
  --linha-de-base scripts/formal/avaliacao/linha-de-base.json
```

O comando falha quando um `confirmado` presente no checkout some ou sai de `alta`, ou quando falsos positivos conhecidos em `alta` aumentam acima da linha de base. Detalhes em [`avaliacao/README.md`](avaliacao/README.md).

## Validação dos certificados SMT-LIB

O campo `smt2` contém uma fórmula SMT-LIB 2 (`QF_LIA`) emitida diretamente pelo Rust. Em um achado de condição impossível, a consulta testa a fórmula dos limites e deve produzir `unsat`. Em uma lacuna ou sobreposição, a consulta acrescenta uma igualdade que fixa a testemunha indicada no achado, e o resultado `sat` certifica que aquele valor satisfaz a fórmula. O comentário final registra o resultado esperado.

```sh
python3 scripts/formal/revalidar_smt2.py achados.jsonl --solver /caminho/para/cvc5
```

O script roda fora da CI e não depende de pacotes Python externos.

## O que fica sem prova

Base confiável, isto é, o que precisa estar certo para os achados estarem
certos e não é provado aqui:

- o parser de estrutura, as expressões regulares de remissões, datas,
  citações, valores e percentuais, e a leitura de números por extenso: só
  testes unitários e o conjunto dourado; podem perder erros reais e produzir
  falsos positivos;
- a classificação de confiança e a montagem dos achados;
- o cvc5, ao certificar `sat`/`unsat` nas fórmulas SMT-LIB 2 emitidas;
- a captura do acervo em Markdown e seus metadados;
- a conferência manual do conjunto dourado contra as fontes oficiais.

O conjunto dourado não prova correção. Ele é um oráculo empírico congelado:
mostra se uma mudança apagou ou rebaixou um erro já confirmado e se uma classe
conhecida de falso positivo voltou a aparecer em `alta`.

### Detalhe de `extenso-divergente`

`extenso-divergente` também cobre um número por extenso malformado quando o
parêntese só contém vocabulário numérico e a unidade esperada. Nesse caso,
`motivo` é `extenso-malformado` e `extenso` é nulo. Redações históricas e
leituras ambíguas por omissão da unidade monetária saem com confiança média,
assim como um `mil` duplicado cuja remoção recupera o valor em algarismos.
No conjunto dourado, um confirmado com `confianca_minima: "media"` continua
sujeito à catraca se desaparecer ou cair abaixo de média. Esse campo registra
a expectativa das redações históricas revisadas.

## Extração e limites

- **Estrutura.** O parser mantém a linha original, inclusive após remover
  o preâmbulo YAML ou dividir uma linha HTML com vários dispositivos.
  Artigos, parágrafos, incisos e alíneas têm caminhos estáveis dentro de
  cada segmento. Anexos e ADCT podem reiniciar a numeração. Itens sem
  rótulo tornam a estrutura incerta. Uma lista do caput pode continuar
  após um parágrafo sem lista própria quando a sequência e o início do
  texto confirmam a retomada. A continuidade de alíneas pode desambiguar
  uma letra que também é algarismo romano. Incisos e parágrafos embutidos
  em uma mesma linha são separados quando a sequência ou a pontuação os
  delimita; a normalização também recupera travessões preservados em
  codificação Windows-1252. Um bloco riscado como redação anterior é
  registrado como revogado, mas não move a posição hierárquica da redação
  vigente intercalada.
- **Redações citadas.** Dispositivos de outra norma ficam separados da
  estrutura própria e tornam incerta uma acusação de remissão quebrada.
  A aspa encerra a citação. A alteração pode se estender até o próximo
  artigo próprio, inclusive sem aspas. Em uma consolidação, `(NR)` e
  `(AC)` registram proveniência. Histórico, veto e revogação são tratados
  separadamente.
- **Remissões.** O scanner distingue alvo inexistente, revogado, vetado,
  deslocado e com marcador integral de inconstitucionalidade. O alvo
  deslocado conserva a designação subordinada em outra parte do mesmo
  artigo. Homônimos em outros segmentos, redações antigas, saltos na
  sequência e itens sem rótulo reduzem a confiança. Remissões externas
  buscam atos federais do acervo e exigem indicação federal explícita
  quando a origem é estadual ou municipal. Uma edição sem consolidação
  pode anteceder a remissão e limita a confiança a média. Listas
  ambíguas de subdispositivos exigem contexto adicional.
- **Citações e datas.** A comparação observa as séries históricas de leis
  (1946), decretos-leis (1965), leis complementares (1967), decretos
  (1991), emendas constitucionais (1992) e medidas provisórias (2001).
  Ano abreviado é resolvido pelo índice entre 19xx e 20xx. Uma MP sem
  sufixo exige reedição única na data ou ano indicado. A esfera no nome
  do arquivo prevalece sobre a do diretório. Em casos de reutilização de
  número ou possível citação local, o índice pode não identificar o ato
  pretendido. Uma data exata com número vizinho sugere troca do número,
  mas o índice não distingue erro do texto de erro do metadado.
  Datas impossíveis são checadas também nos blocos citados. Número de
  ato imediatamente antes da data não é dia do mês.
- **Condições e faixas.** Limites encadeados na mesma frase são
  intersectados, mantendo contradições. O domínio usa centavos ou dias
  desde 1970-01-01 e rejeita conversões que excedem o tipo inteiro.
  Dispositivos revogados, vetados e riscados ficam fora. Uma partição
  candidata exige ao menos dois irmãos do mesmo nível e segmento,
  cada qual iniciando com uma faixa da mesma grandeza e qualificador.
  Pelo menos uma faixa tem dois limites, pontas sem limite só ficam
  nos extremos e os limites crescem na ordem do texto. Cada par
  adjacente pode produzir uma lacuna independente. Cada par de
  irmãos pode produzir sobreposição. A testemunha é o menor ponto
  inteiro da lacuna ou interseção, com limites estritos ajustados
  em um ponto para dentro do intervalo pelas funções puras de `src/nucleo.rs`,
  e a fórmula `smt2` correspondente é validada pelo cvc5. Menos de R$ 1,00 ou até um dia recebe confiança média.
- **Designação duplicada.** Artigos vigentes repetidos com conteúdo
  distinto saem em alta; repetições com o mesmo prefixo textual permanecem
  em baixa porque indicam duplicação da conversão. A promoção decorreu de
  amostra manual de 20 casos com 20 confirmados. `numeracao-lacuna`
  permanece em média: a reamostra de 20 encontrou rótulos de artigo
  embutidos ou perdidos na transcrição, abaixo do limiar de publicação.
- **Origem provável de captura.** Divergências por extenso e faixas em
  medidas provisórias federais de 1999–2000, incluindo reedições, saem em
  confiança média com `origem_provavel: "captura"`. Esse bloco do acervo
  concentra transcrições republicadas com perda sistemática de dígitos e
  quebras; a marcação evita apresentar esses artefatos como erro da lei.
  Datas impossíveis e divergências de citação permanecem como erro
  potencial da norma porque o mesmo bloco também contém casos confirmados
  na fonte oficial.
- **Extenso.** Grupos de até 999 e escalas usam ordem decrescente.
  Zero vale isoladamente e 10 a 19 encerram o grupo. A leitura aceita
  escalas compostas históricas e reconhece o ponto decimal em
  agrupamentos válidos. Depois de "inteiros", dez a noventa e nove
  "décimos" são lidos como centésimos ("um inteiro e setenta e três
  décimos" = 1,73), única leitura que não excede a unidade. Valores em cruzeiros ficam fora da leitura
  de reais. Glosas, frações capturadas parcialmente e percentuais
  junto a remissões exigem cautela. Em achados já revisados, a chave
  mantém o trecho capturado.
- **Avaliação.** O primeiro passe reserva todas as correspondências
  exatas. A busca aproximada usa candidatos disponíveis do mesmo tipo
  e caminho. Ela tolera espaços, pontuação, prefixo comum de pelo
  menos 30 caracteres, algarismos equivalentes ou o mesmo conjunto
  de limites normalizados. Cada achado cobre no máximo um caso
  dourado. IDs do dourado e da linha de base são únicos por tipo
  (`tipo:id`), não no arquivo inteiro. Linhas de base
  antigas sem a lista de confirmados tolerados aplicam a regra estrita.

## Técnica legislativa

Os achados mecânicos da LC 95/1998 citam o dispositivo em `fundamento`.

- `designacao-duplicada` aponta dois artigos vigentes com a mesma
  designação e sem nota de redação (art. 10, I). O parser não trata
  reinícios de parágrafos, incisos ou alíneas sob rubricas como duplicatas.
  Fica em `media`: numa amostra independente de 30 (semente 2026), 21 se
  sustentaram; os demais eram reinício em disposições transitórias, decreto
  citado lido como artigo próprio, colagem ou número trocado com o vizinho.
- `numeracao-lacuna` aponta um artigo faltante na edição original.
  Veto e revogação mantêm a designação ocupada. Acréscimos usam
  sufixos (art. 12, III, b e c). Retificações, rótulos danificados,
  inversões de ordem e listas subordinadas ficam fora da regra.
  Lacunas e duplicatas têm confiança média pela ambiguidade editorial.
- `numero-reaproveitado` aponta comando novo com designação antes
  ocupada por marcador integral de veto, revogação, inconstitucionalidade
  ou suspensão, sem nota de acréscimo ou nova redação. Redações
  arquivadas são excluídas. A confiança é baixa.
- `paragrafo-unico-com-irmaos` aponta parágrafo único vigente ao lado
  de parágrafo numerado vigente no mesmo artigo (art. 10, III), com
  confiança baixa.
- `remissao-anterior-seguinte` aponta referências sem designação expressa
  (art. 11, II, g) em atos posteriores à LC 107/2001, de 26 de abril.
  É um achado de estilo com confiança baixa.
- `marcador-inconstitucional` registra anotação de inconstitucionalidade,
  suspensão pelo Senado ou referência editorial a ADI/ADC (art. 12, III,
  c). Um marcador integral também pode resultar em
  `interna-inconstitucional` quando citado.

A verificação de técnica legislativa deixa de fora a escolha entre
ordinal e cardinal, a grafia dos itens, o agrupamento em capítulos e
títulos e as regras de clareza e ordem lógica dependentes de interpretação.

## Vigência, grafo e projetos de lei

- A data comprovada de publicação usa a nota editorial de DOU, com
  preferência pelo rodapé editorial. A data de sanção serve de estimativa
  quando falta comprovação e continua identificada como tal. A cláusula
  de vigência computável mais ao fim prevalece. Efeitos podem ter data
  distinta. Na vacatio em dias, incluem-se a data da publicação e o
  último dia do prazo, e a vigência começa no dia subsequente à consumação
  integral (LC 95/1998, art. 8º, § 1º): publicação em P e prazo de N dias
  dão vigência em P + N. Em meses, o prazo termina no dia de igual número do mês final
  ou no primeiro dia do mês seguinte se aquele dia não existir
  (Lei 810/1949, arts. 2º e 3º). A entrada em vigor no dia após o
  vencimento aplica a LC 95 por analogia.
- Os intervalos de vigência incluem o início e excluem o fim. Revogação
  diferida estende a versão vigente até a data diferida. Caducidade de
  MP encerra as versões originadas nela, preservando substituições
  posteriores, como a da LC 198/2023 sobre a MP 1.167/2023.
- Instruções de alteração podem conter vários blocos independentes no
  mesmo artigo. O ano identifica o ato quando o comando omite a data
  completa. No `lint-pl`, um bloco que substitui o caput substitui o
  artigo inteiro e remove os subdispositivos omitidos. Renumeração
  implícita auxilia a instrução original e não duplica o diagnóstico.
  O lint resolve os identificadores das normas-alvo e carrega ou
  constrói no cache apenas as normas necessárias. Artigos do PL sem
  número (`Art. .`) entram como dispositivos sintéticos e não são
  aplicados à árvore vigente. Listas multilinha de revogação, como um
  inciso que enumera dezenas de dispositivos de outra lei, ainda ficam
  fora da gramática quando o comando inicial não nomeia a norma-alvo.
  `testes/pl/conferir.py <binário-formal> <cache-do-grafo> [diretório-de-saída]`
  compara os fixtures com o grafo previamente materializado na
  data-base de 1º de dezembro de 2025.
- `baixar_pl.py` recebe sigla, número, ano e casa, consulta as APIs
  abertas da Câmara ou do Senado com espera por hospedeiro e novas
  tentativas, baixa o inteiro teor e converte PDF, DOCX ou HTML para
  texto em `~/.cache/ci-tmp/leis-formal/pl/<sigla-numero-ano>/`. A
  conversão preserva quebras de linha e rótulos estruturais, mas não
  reconstrói numeração omitida na fonte.
- `medir_precisao.py` reconstrói o caput da Lei 14.133/2021 a partir
  da edição original e dos blocos que expressamente a alteram. A
  consolidada é o gabarito independente. Veto e caput grafado apenas
  com reticências preservam o texto anterior. Subdispositivos só
  entram na reconstrução quando o bloco substitui o artigo inteiro.
  A comparação estrita mede em conjunto o extrator e o grafo.

## Medidas provisórias, remissões reversas e vigência do alvo

`dados/mps.jsonl` é a tabela curada das medidas provisórias editadas desde
a EC 32/2001. Cada linha contém número, ano, data de edição, desfecho
(`convertida`, `caducada`, `rejeitada`, `revogada` ou `em-tramitacao`),
evidência textual e fonte. `curar_mps.py` reconstrói a tabela a partir do
acervo local, da API de proposições da Câmara e dos arquivos anuais de
tramitação de dados abertos, com cache em `~/.cache/ci-tmp/leis-formal/mps/`.
Não sobrescreva a tabela automaticamente sem revisar as mudanças: a fonte
oficial expõe arquivamento e tramitações administrativas que não equivalem
necessariamente a perda de eficácia. Quando não há ato declaratório nem
desfecho explícito localizado, o script pode marcar `estimado: true` e
calcular o prazo de 120 dias a partir da apresentação/publicação; essa data
é operacional para o grafo, mas não substitui o ato declaratório. O cache
do grafo guarda uma impressão da tabela e é reconstruído quando ela muda.

No grafo, caducidade e rejeição encerram as versões cuja redação foi
introduzida pela MP. O intervalo é semiaberto: se o encerramento ocorreu em
D, a redação da MP vale até D inclusive e deixa de valer em D + 1. A redação
anterior reabre quando ainda era a última redação eficaz antes da MP;
alterações posteriores independentes, como uma conversão legislativa que
conservou ou alterou o texto, não são apagadas. Em conversão, a lei
conversora passa a sustentar a redação a partir de sua vigência.

A varredura grava `~/.cache/ci-tmp/leis-formal/remissoes-reversas.jsonl`.
Cada linha registra quem cita cada dispositivo: citante, arquivo, linha,
trecho, alvo canônico, norma-alvo resolvida no acervo, escopo e marcadores
de texto riscado ou redação anterior/posterior. O arquivo é um artefato de
varredura, não uma fonte versionada; ele é recriado a cada execução completa
e serve ao `lint-pl` por `--indice-reverso`.

O achado `remissao-nao-vigente` usa o grafo-piloto quando a norma citada faz
parte dele. Ele aponta uma remissão de texto vigente para alvo que, na data
da redação remetente (ou, na falta dessa reconstrução, na data da norma), já
estava revogado ou caducado. Alvos anteriores à primeira redação conhecida do
grafo não viram achado: fontes consolidadas começam em uma redação posterior e
não comprovam que o dispositivo faltava na data remetente. Referências riscadas,
de redação anterior/posterior ou acompanhadas de marcadores transitórios como
“revogado”, “redação anterior” e “transição” são suprimidas. Também são
suprimidas remissões dentro de cláusulas de transição ou de escolha de regime,
inclusive contextos como “contratos celebrados”, “contratos em execução”,
“continuarão regidos”, “permanecem regidos”, “na vigência da Lei”, regras no
estilo dos arts. 190 e 191 da Lei nº 14.133 e alternância expressa entre a Lei
nº 8.666 e a Lei nº 14.133 para licitações ou contratos. Nessas cláusulas a
referência à norma revogada costuma ser a regra de transição pretendida, não um
erro de vigência. Remissões que formam a própria cláusula revogatória da norma
citante também não viram achado, inclusive itens enumerados abaixo de um caput
como “Revogam-se”. O que resta é emitido em `baixa`, salvo quando o alvo traz
nota explícita de revogação no próprio texto e a data em que essa revogação
passou a valer é exata e anterior à redação remetente: aí o achado sai em
`alta`, com o campo `revogacao_por_nota`. Regras e casos conferidos em
[`avaliacao/README.md`](avaliacao/README.md#tetos-de-confiança-por-tipo).

No `lint-pl`, o índice reverso alimenta `pl-remissao-externa-quebrada` quando
o projeto revoga ou renumera um dispositivo. O diagnóstico lista normas do
acervo que citam o alvo impactado, exceto a própria norma alterada, remissões
riscadas e remissões expressamente históricas. O mesmo código também continua
marcando remissão externa incluída pelo próprio PL quando o dispositivo citado
não vigora na data-base. Uma execução típica é:

```sh
formal lint-pl projeto.md --em 2025-12-01 --raiz . --grafo ~/.cache/ci-tmp/leis-formal/grafo \
  --indice-reverso ~/.cache/ci-tmp/leis-formal/remissoes-reversas.jsonl
```

A varredura semanal de segunda-feira às 04h17 UTC detecta mudanças no
acervo. A revalidação resolve certificados SMT2 idênticos uma única vez
e conta todas as ocorrências dos achados.

## Conflito com a Constituição Federal emendada

`conflito-constitucional` aponta norma estadual ou municipal cujo texto
vigente na cópia local ainda traz redação incompatível com a CF emendada:
aposentadoria compulsória aos setenta anos (EC 88/2015 c/c LC 152/2015),
estabilidade após dois anos (EC 19/1998), licença prévia para processar
deputado estadual (EC 35/2001 c/c art. 27, § 1º), admissão da acusação contra
governador por crime comum (STF, ADIs 4.764, 4.797, 4.798 e 5.540) e vedação de
reeleição do chefe do Executivo (EC 16/1997). São expressões regulares
estreitas, com confiança `media` ou `baixa`; o achado só vira confirmado depois
de conferido na fonte oficial da norma local. Âncoras, padrões, exclusões e a
amostra conferida estão em [`CONSTITUICAO.md`](CONSTITUICAO.md).

## Experimentos e pilotos

Ficam em [`EXPERIMENTOS.md`](EXPERIMENTOS.md), fora da varredura principal.
Nenhum deles alimenta os achados em JSONL ou o conjunto dourado:

- detalhamento das provas Kani do núcleo puro (`src/nucleo.rs`);
- modelos semânticos em Lean 4 da Lei 14.133/2021, Decretos do art. 182,
  LC 123/2006 e LC 238/2026 (`lean/`, teoremas semânticos + trava de ponte
  `verificar_ponte_lean.py`);
- registro dos pilotos redundantes removidos (Z3 em `condicoes.rs`,
  recertificação Lean de tabelas/patches do Rust e `Constituicao.lean`).
