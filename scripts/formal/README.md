# Verificação formal do acervo

`formal` varre o corpus em Markdown e aponta erros lógicos: remissões quebradas, citações com data divergente, datas impossíveis, algarismos que divergem do valor por extenso, condições impossíveis e faixas com lacuna ou sobreposição.

`extenso-divergente` também cobre um número por extenso malformado quando o
parêntese só contém vocabulário numérico e a unidade esperada. Nesse caso,
`motivo` é `extenso-malformado` e `extenso` é nulo. Redações históricas e
leituras ambíguas por omissão da unidade monetária saem com confiança média,
assim como um `mil` duplicado cuja remoção recupera o valor em algarismos.
No conjunto dourado, um confirmado com `confianca_minima: "media"` continua
sujeito à catraca se desaparecer ou cair abaixo de média. Esse campo registra
a expectativa das redações históricas revisadas.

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

## Revalidação dos certificados SMT-LIB

Os achados de condições e faixas carregam um certificado SMT-LIB 2 no campo `smt2`. Ele pode ser revalidado por um solver independente:

```sh
python3 scripts/formal/revalidar_smt2.py achados.jsonl --solver /caminho/para/cvc5
```

O script também roda fora do CI e não depende de pacotes Python externos.

## O que é verificado e o que não é

A base de computação confiável é deliberadamente pequena, mas não é zero. Vale separar quatro níveis:

### Provado com Kani

O núcleo puro em `src/nucleo.rs` não depende de regex nem de Z3. A feature
`solver` habilita as verificações de condições e faixas e a emissão dos
certificados SMT. As provas do núcleo rodam com:

```sh
cargo kani --no-default-features
```

As provas cobrem, para todo valor do domínio declarado:

- conversão de data civil para dias desde 1970-01-01 e conversão inversa;
- validade de datas do calendário gregoriano, inclusive bissextos;
- continuidade do calendário na virada de mês e de ano;
- conjunção de limites de intervalo (`mais_restritivo` / `satisfaz`).

Os domínios são os mesmos usados pelo verificador: anos de 1500 inclusive a 2200 exclusive e os tipos inteiros concretos do código. A conversão civil usa o algoritmo de Howard Hinnant. Os testes exaustivos verificam a conversão de romanos de 1 a 3999 e a rejeição de grafias alternativas em sequências de até seis letras romanas. Kani não prova os parsers de texto nem a interpretação jurídica das frases.

### Certificado e revalidado por solver

Para `condicao-impossivel`, o certificado SMT-LIB deve ser `unsat`: não existe valor ou data que satisfaça simultaneamente os limites extraídos.

Para `faixas-lacuna`, `faixas-sobreposicao` e suas variantes de fronteira, o certificado deve ser `sat`. A fórmula inclui a testemunha concreta (`x = ...`), então o resultado confirma que aquele valor cai na lacuna ou na interseção declarada.

A CI revalida cada certificado com cvc5, independente do Z3 que o produziu. Isso detecta tanto erro de solver quanto erro na serialização da fórmula. Ainda assim, o certificado prova a fórmula emitida — não prova que a extração da fórmula a partir do texto legal esteja correta.

### Apenas testado

São cobertos por testes unitários e pela avaliação de regressão, mas não por prova formal:

- reconhecimento da estrutura das normas e dos blocos citados;
- regexes de remissões, datas, citações, valores e percentuais;
- conversão de números por extenso;
- classificação de confiança (`alta`, `media`, `baixa`);
- montagem dos tipos de achado e da saída JSONL.

Essas camadas podem tanto perder erros reais quanto produzir falsos positivos.

### Confiado sem prova

Permanecem na base confiável:

- o Z3, para decidir a satisfatibilidade e serializar as fórmulas iniciais;
- o cvc5, ao declarar `sat`/`unsat` na revalidação independente;
- o Kani e sua toolchain;
- a captura do corpus em Markdown e seus metadados;
- a correspondência manual do conjunto dourado com as fontes oficiais.

### Papel do conjunto dourado

O conjunto dourado não é uma prova de correção. Ele é um oráculo empírico congelado: mostra se uma mudança no scanner apagou ou rebaixou um erro já confirmado e se uma classe conhecida de falso positivo passou a aparecer mais em `alta`. Assim, ele protege contra regressões práticas nas partes apenas testadas, enquanto Kani e os certificados SMT cobrem os núcleos formais.

## Certificados SMT-LIB e Lean

O campo `smt2` contém um certificado SMT-LIB 2 que pode ser verificado com Z3 ou cvc5. Em um achado de condição impossível, a consulta testa a fórmula dos limites e deve produzir `unsat`. Em uma lacuna ou sobreposição, a consulta acrescenta uma igualdade que fixa a testemunha indicada no achado. O resultado `sat` certifica que aquele valor satisfaz a fórmula. O comentário final registra o resultado esperado.

Os módulos exportados por `formal lean` certificam a resolução ou a quebra de cada
remissão incluída no catálogo. A confiança integra o catálogo como metadado.
A exportação preserva designações duplicadas do acervo e não inclui teoremas
de `designacao_unica`.

O modelo Lean distingue anexos e reinícios sem cabeçalho pelo identificador
do segmento. Cada linha pertence ao artigo e ao segmento que a armazenam.
A consulta percorre todos os grupos com a chave pedida, inclusive chaves
repetidas. Blocos pequenos limitam o percurso de cada prova. Os dados
exportados são reduzidos pelo kernel durante a prova.

Na CI, `lake build` compila tanto o exemplo em `lean/` quanto o projeto
gerado por `piloto_lean.py`. O piloto usa links para manter a edição e o
caminho relativo sem copiar o acervo. O script confere as quebras contra
a varredura Rust e identifica cada caso dourado por `tipo:id`, caminho,
alvo, eventual deslocamento e trecho revisado; a linha não é fixada,
porque edições do acervo deslocam o trecho, e só aparece na saída. A
auditoria inclui teoremas privados e segue dependências transitivas.

### Domínio semântico da CF/88

`Formal/Constituicao.lean` é um piloto de regras substantivas, não uma
formalização completa da Constituição. Os nomes das definições indicam o
dispositivo modelado. O módulo representa:

- o quórum qualificado de presença e a maioria simples do art. 47, a
  maioria absoluta usada pelo art. 69, os dois terços dos arts. 51, I, e
  86 e os três quintos em dois turnos em cada Casa exigidos pelo art. 60,
  § 2º;
- o prazo de 60 dias da medida provisória, prorrogado uma única vez por
  igual período quando a votação não se encerra nas duas Casas (art. 62,
  §§ 3º e 7º, com a duração como parâmetro `prorrogada`), a suspensão
  desse prazo durante o recesso do Congresso Nacional, calculada dia a
  dia a partir dos intervalos recessuais fixados pelo art. 57 (18 a 31
  de julho e 23 de dezembro a 1º de fevereiro, na redação da EC 50/2006),
  e o trancamento da pauta após 45 dias somente se a medida não foi
  apreciada, conforme o art. 62, §§ 4º e 6º;
- os 15 dias úteis da sanção ou veto presidencial e da sanção tácita do
  art. 66, §§ 1º e 3º, com um calendário que desconta sábados, domingos
  e os feriados fornecidos como parâmetro ao modelo;
- as idades mínimas do art. 14, § 3º, VI, e a vedação material das
  cláusulas pétreas do art. 60, § 4º, como predicado sobre propostas de
  emenda.

Os teoremas provam consequências aritméticas e fatos fixos desse modelo:
três quintos e dois terços implicam maioria absoluta; uma PEC aprovada
nos quatro turnos do art. 60, § 2º, também atinge maioria absoluta em
cada turno; a maioria simples do art. 47 não vale quando os presentes
são só metade dos membros e a abstenção não conta como voto contrário;
cada inciso do art. 60, § 4º, isoladamente torna a emenda vedada; a
idade do senador é a mesma do presidente e a do vereador é menor que a
do deputado. As datas usam o mesmo dia serial do núcleo Rust.

O recesso do art. 57 é calculado dentro do kernel: os intervalos
recessuais de cada ano são derivados das datas de sessão legislativa,
e a contagem do prazo da MP avança dia a dia saltando os dias de
recesso, na leitura do art. 62, § 4º, e do art. 18 da Resolução nº 1,
de 2002-CN, que suspende os prazos durante o recesso sem prejuízo da
eficácia da medida. Para a MP 1.166/2023, publicada em 23/3/2023 e
prorrogada, a contagem honesta com recesso efetivo daria 3/8/2023 como
último dia (14 dias de suspensão pelo recesso de 18 a 31/7); para a MP
1.167/2023, publicada em 31/3/2023, daria 11/8/2023. Os Atos
Declaratórios do Presidente da Mesa do Congresso Nacional nº 50 e nº 51,
de 2023, porém, encerraram as vigências em 20/7/2023 e 28/7/2023, sem
nenhum dia de suspensão. A divergência se explica: em 2023 o projeto de
lei de diretrizes orçamentárias (PLN 4/2023) não foi aprovado antes de
17/7 e, nos termos do art. 57, § 2º, da Constituição, a sessão
legislativa não podia ser interrompida; o recesso de julho de 2023 foi
informal ("recesso branco"), sem efeito suspensivo, e o prazo correu
normalmente. Os teoremas das duas MPs usam, portanto, o recesso vazio,
e reproduzem as datas oficiais; outros dois teoremas computam as datas
hipotéticas com o recesso constitucional efetivo, mostrando a suspensão
que o art. 62, § 4º, descreve. Fontes: texto do art. 57 com redação da
EC 50/2006 neste acervo; Resolução nº 1, de 2002-CN, arts. 10, 14,
parágrafo único, e 18; Atos Declaratórios nº 50 e 51/2023 publicados no
DOU de 4/8/2023; cobertura da Agência Senado sobre o recesso branco de
julho de 2023.

O modelo não extrai do calendário legislativo quando houve recesso
efetivo; a escolha do predicado de recesso é declarada em cada teorema.
Os teoremas de quórum
tratam apenas da aritmética de votos declarada na entrada, sem modelar
quórum de instalação de sessão, deliberação em turno suplementar,
matérias reservadas, maioria qualificada especial ou impedimentos de
votação. As idades são requisitos mínimos abstratos e não uma decisão
sobre a data exata de aferição da elegibilidade.

### Aplicação certificada de patches de PL

`formal lint-pl ... --lean DIR` exporta um projeto Lean independente para
um PL com uma única norma-alvo resolvida. O módulo gerado contém o
instantâneo vigente da norma na data-base, os caminhos históricos
revogados ou vetados, as instruções extraídas, as remissões internas do
texto final reconstruído e os alvos de remissões efetivamente achados
pelo lint. Os caminhos do acervo são traduzidos para inteiros, e
`modelo-pl.jsonl` guarda a correspondência, com o caminho literal do
alvo em texto cru.

`Formal/PatchPL.lean` reaplica as instruções dentro do kernel. Para a
renumeração implícita de parágrafo único, o exportador emite o par de
caminhos antigo e novo. Em seguida, cada projeto prova ou refuta, por
`decide +kernel`:

- `precondicoesCumpridasPL`: cada nova redação atinge dispositivo
  existente, ou subdispositivo coberto pela substituição do artigo
  inteiro; cada acréscimo usa caminho livre; cada revogação atinge
  dispositivo vivo; cada renumeração implícita parte de designação viva
  e cada substituição de trecho atinge dispositivo vivo;
- `semReusoNumeroRevogadoVetadoLC95Art12IIIc`: nenhum acréscimo reutiliza
  número presente no histórico inicial de revogados ou vetados nem número
  revogado por instrução anterior do próprio PL;
- `tecnicaLc95SemErroPL`: o kernel refaz a busca por subcadeias sobre
  `trechosTecnica`, as linhas do texto do PL que mencionam as expressões
  relevantes; há cláusula de vigência, não há revogação genérica e não
  há bloco de nova redação sem `(NR)`;
- `estadoConsistente`: a máscara de bits final corresponde à lista de
  dispositivos vivos;
- `designacaoUnicaPosPL`: a lista final é ordenada e não tem caminhos
  repetidos entre dispositivos vivos;
- `integridadeReferencialEstritaPL`: toda remissão interna do texto final
  resolve em dispositivo vivo;
- `coberturaAchadosRemissaoPL`: cobertura dos achados, não certificado
  de integridade; cada remissão interna do texto final resolve ou
  aparece como alvo estruturado de um achado
  `pl-remissao-interna-quebrada` emitido pelo lint — uma remissão morta
  listada nos achados satisfaz o predicado sem reparar o snapshot, e por
  isso ele não integra `aplicacaoCorretaPL`;
- `aplicacaoCorretaPL`: a conjunção das propriedades positivas acima.

O piloto cobre os cinco PLs sintéticos de `testes/pl/` e o inteiro teor
do PL 4315/2025. Os casos inválidos geram teoremas negativos da violação
esperada e da violação da aplicação correta; o PL 4315/2025 gera o
teorema positivo `aplicacao_correta`. `piloto_lean.py` confere se os
teoremas esperados existem, agrega os módulos em `certificados-lean/pl`
e a CI executa `lake build` nesse projeto. A compilação falha se uma
prova esperada for falsa, se a aplicação Lean não sustentar as remissões
e invariantes exportados ou se o lint deixar de reportar uma remissão
final quebrada.

A prova certifica a consequência do modelo exportado, não a correção da
extração. Permanecem na base confiável o parser de instruções, o grafo
Rust, a data-base, os metadados do corpus, a classificação dos achados,
a seleção das linhas do PL exportadas em `trechosTecnica` (o kernel
refaz a busca por subcadeias sobre essas linhas, mas quem garante que
nenhuma linha relevante ficou de fora é o exportador), e a tradução de
caminhos para inteiros. O piloto exige uma única
norma-alvo resolvida, rejeita blocos com reticências preservadas e rejeita
achados ainda não representados no modelo.
O kernel Lean, o elaborador que produz os termos e os três axiomas
permitidos pela auditoria (`propext`, `Quot.sound` e `Classical.choice`)
também integram a base confiável. Nenhum certificado usa
`native_decide`.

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
  em um ponto para dentro do intervalo. Z3 confirma esse ponto antes da
  emissão. Menos de R$ 1,00 ou até um dia recebe confiança média.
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
como “Revogam-se”. O que resta é emitido em `baixa`, que é o teto editorial do
avaliador para este tipo.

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
