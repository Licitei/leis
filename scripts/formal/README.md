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

### Auditoria de substância do piloto Lean

Para medir o piloto Lean contra a crítica de que formalizações jurídicas
costumam esconder checagens rasas sob contagem inflada de teoremas, cada
módulo e teorema foi classificado em três categorias:

- **(a) semântica real**: a regra jurídica vira tipo/predicado/função com
  conteúdo e o teorema afirma propriedade não trivial que poderia ser falsa;
- **(b) checagem estrutural**: existência/ausência em lista ou árvore,
  índice válido, busca de subcadeia ou invariante de representação;
- **(c) tautologia/decorativo**: corolário imediato (`+ 1`, `rfl`), eco de
  constantes recém-declaradas ou tabela-verdade booleana.

#### Resumo por módulo

| Módulo | Teoremas declarados | `thmInfo` auditados | (a) Semântica real | (b) Estrutural | (c) Tautologia/decorativo | Origem do achado / observação |
|---|---:|---:|---:|---:|---:|---|
| `Formal/Auditoria.lean` | 0 | 0 | 0 | 0 | 0 | Metaprograma `#auditar_axiomas`. Antes desta auditoria imprimia o total de `thmInfo` (incluindo `sizeOf_spec`, `mk.inj`, `_proof_*`), inflando `Constituicao` de 27 para 68 e `PatchPL` de 3 para 30; agora reporta declarados e total auditado separadamente. |
| `Formal/Basico.lean` | 0 | — | 0 | 0 | 0 | Apenas tipos e instâncias `Decidable` de estrutura de árvore/remissão; `Remissao.trecho : String` é metadado morto não lido por nenhum predicado. |
| `Formal.lean` (`Formal.Exemplo`) | 8 | 8 | 0 | 8 | 0 | Fixture manual de 8 testes unitários sobre `Formal/Basico.lean`. |
| `Formal.Normas.*` (gerado por `src/lean.rs`, 11 normas) | 1.287 | 2.574 | 0 | 1.287 | 0 | **100% descoberto pelo Rust** (`remissao_interna`); o Lean só reconfere busca em tabela exportada. |
| `Formal/PatchPL.lean` (`ExemplosInternos`) | 3 | 30 | 0 | 3 | 0 | 3 fixtures sintéticos do motor de patch sobre IDs inteiros. |
| `Formal.Projetos.PL_*` (gerado por `src/lint_pl.rs`, 6 PLs) | 18 | 36 | 0 | 18 | 0 | **100% descoberto pelo Rust** (`lint_pl.rs`); `tecnicaLc95SemErroPL` é busca de 6 subcadeias em linhas pré-filtradas pelo Rust. |
| `Formal/Constituicao.lean` (piloto anterior) | 27 | 68 | 13 | 0 | 14 | Semântica aritmética/calendário real em 13 teoremas, mas 14 são tautologias/decorativos e **nenhum** descobre ou refuta contradição normativa no acervo. |
| `Formal/Licitacoes.lean` (novo neste PR) | 18 | 209 | 18 | 0 | 0 | **Achados derivados e refutados pelo kernel Lean** (`decide +kernel` / `omega`) sobre a Lei nº 14.133/2021, sem Rust nem LLM; apenas `[propext, Quot.sound]`. |

#### Classificação teorema a teorema (piloto anterior)

- **`Formal.lean` (`Formal.Exemplo`, 8 teoremas)**: `resolve`, `revogada`,
  `vetada`, `ausente`, `deslocada`, `adct`, `designacoes`, `duplicata` —
  todos **(b)**.
- **`Formal.Normas.*` (1.287 teoremas gerados)**: todos os `remissao_l*` —
  todos **(b)**.
- **`Formal/PatchPL.lean` (`ExemplosInternos`, 3 teoremas)**:
  `renumeracao_aplicada_corretamente`,
  `renumeracao_sem_origem_viola_precondicoes`,
  `reuso_apos_revogacao_vedado` — todos **(b)**.
- **`Formal.Projetos.PL_*` (18 teoremas gerados em 6 PLs)**:
  `cobertura_achados_remissao` (6×), `violacao_precondicoes` (2×),
  `violacao_designacao_unica` (1×), `violacao_integridade_referencial` (2×),
  `violacao_tecnica_lc95` (1×), `aplicacao_violada` (5×),
  `aplicacao_correta` (1×) — todos **(b)**.
- **`Formal/Constituicao.lean` (27 teoremas declarados)**:

| Teorema | Cat. | Justificativa honesta |
|---|---:|---|
| `tresQuintos_implica_maioriaAbsoluta_art60par2_art69` | (a) | Implicação universal (`omega`) entre frações constitucionais (`3/5 → >1/2`). |
| `pec_aprovada_tambem_tem_maioriaAbsoluta_art60par2_art69` | (a) | Aplicação universal nos 4 turnos (corolário direto do anterior, limítrofe). |
| `doisTercos_implica_maioriaAbsoluta_art51i_art69` | (a) | Implicação universal (`omega`, `2/3 → >1/2`). |
| `maioria_simples_metade_presentes_nao_vale_art47` | (a) | Captura desigualdade estrita (`2 * presentes > membros`) sobre o art. 47. |
| `abstencao_nao_vira_voto_contrario_art47` | (a) | Testemunha concreta distinguindo abstenção de voto contrário no art. 47. |
| `mp1166_2023_vigencia_encerrada_ato_declarativo_mesa_50_art62` | (a) | Contagem de calendário conferida contra o Ato Declaratório nº 50/2023; o recesso vazio `(fun _ => false)` vem de escolha externa. |
| `mp1166_2023_caducidade_exclusiva_art62par3` | (c) | Apenas `+ 1` sobre o teorema anterior (`20/7 + 1 = 21/7`). |
| `mp1167_2023_vigencia_encerrada_ato_declarativo_mesa_51_art62` | (a) | Contagem conferida contra o Ato Declaratório nº 51/2023. |
| `mp1167_2023_caducidade_exclusiva_art62par3` | (c) | Apenas `+ 1` sobre o teorema anterior (`28/7 + 1 = 29/7`). |
| `mp1166_2023_recesso_julho_suspenderia_prazo_art62par4` | (a) | Computa suspensão dia a dia sobre o recesso do art. 57. |
| `mp1167_2023_recesso_julho_suspenderia_prazo_art62par4` | (a) | Idem para MP 1.167/2023. |
| `recesso_julho_2023_suspende_14_dias_mp1166_art57_art62par4` | (c) | Subtração redundante de constantes já provadas dois teoremas acima. |
| `mp_nao_prorrogada_caduce_no_60o_dia_art62par3` | (a) | Contagem inclusiva de 60 dias numa data concreta. |
| `mp_prorrogada_dura_o_dobro_da_nao_prorrogada_art62par7` | (c) | Calcula `(p + 119) - (p + 59) = 60` numa data fixa sem recesso; nem vale universalmente com recesso. |
| `trancamento_mp1166_46o_dia_art62par6` | (a) | Fronteira exata de 45 dias; porém `trancamentoPautaMPArt62Par6` omite a suspensão por recesso. |
| `mp_apreciada_nao_tranca_pauta_art62par6` | (c) | Prova `¬ (true = false ∧ ...)` por `Bool.noConfusion`. |
| `sancao_tacita_15o_dia_util_sem_feriado_art66par3` | (a) | Contagem real de 15 dias úteis descontando fins de semana (embora em data única). |
| `feriado_tiradentes_empurra_sancao_tacita_art66par1` | (a) | Deslocamento real por feriado na contagem de dias úteis. |
| `senador_mesma_idade_que_presidente_art14par3vi` | (c) | `Iff.rfl` ecoando que dois ramos da tabela retornam `35`. |
| `vereador_menor_idade_que_deputado_art14par3vi` | (c) | Prova `18 < 21` de constantes da mesma tabela. |
| `elegivel_deputado_aos_25_nao_elegivel_governador_art14par3vi` | (c) | Prova `25 ≥ 21 ∧ ¬ (25 ≥ 30)` de constantes da tabela. |
| `elegivel_vereador_aos_18_nao_elegivel_deputado_art14par3vi` | (c) | Prova `18 ≥ 18 ∧ ¬ (18 ≥ 21)` de constantes da tabela. |
| `abolir_forma_federativa_isolada_vedada_art60par4inc1` | (c) | `Or.inl rfl` sobre booleano pré-rotulado. |
| `abolir_voto_direto_isolado_vedada_art60par4inc2` | (c) | `Or.inr (Or.inl rfl)` sobre booleano pré-rotulado. |
| `abolir_separacao_poderes_isolada_vedada_art60par4inc3` | (c) | `Or.inr (Or.inr (Or.inl rfl))` sobre booleano pré-rotulado. |
| `abolir_direitos_individuais_isolado_vedada_art60par4inc4` | (c) | `Or.inr (Or.inr (Or.inr rfl))` sobre booleano pré-rotulado. |
| `preservar_todas_clausulas_nao_vedada_art60par4` | (c) | `¬ (false ∨ false ∨ false ∨ false)` — fecha a tabela-verdade do `OR` de 4 bits. |

#### Onde estamos tão rasos quanto o alvo da crítica e onde o Lean só carimba o Rust

1. **Cláusulas pétreas e idades (`Constituicao.lean`)**: `PropostaEmendaArt60Par4`
   troca strings por 4 booleanos já rotulados de fora e prova a tabela-verdade
   de um `∨` quádruplo; `idadeMinimaArt14Par3VI` prova `Iff.rfl` e `18 < 21`.
   Isso tem exatamente a mesma substância rasa de `Evidence.check` com `q != ""`.
   Além disso, `saltoDiaUtilArt66` é código morto no módulo e
   `trancamentoPautaMPArt62Par6` não recebe o predicado de recesso.
2. **Técnica legislativa por subcadeia (`PatchPL.lean`)**: `tecnicaLc95SemErroPL`
   repete em Lean a busca pelas 6 subcadeias que `src/lint_pl.rs` já usou para
   filtrar `trechosTecnica`. Qualquer ocorrência de `"entra em vigor"` na
   justificação do PL, ou um único `(NR)` num bloco cobrindo outro bloco sem
   `(NR)`, satisfaz o predicado.
3. **Remissões internas (`Formal/Basico.lean` + `Formal.Normas.*`)**: equivale à
   metade puramente estrutural de `Coverage.ok`/`Evidence.check` (`.missing`,
   `.inactive`). Nenhum dispositivo contém norma substantiva; `trecho : String`
   não entra em prova nenhuma; `src/lean.rs` já resolve tudo via
   `remissao_interna`, já calcula `encontrado_em`, omite `Sombra` e
   `QualificadorIncompativel`, achata `Inconstitucional` em `.vivo` e emite o
   enunciado pronto para o Lean apenas carimbar com `decide +kernel`.
4. **Patches de PL (`Formal.Projetos.PL_*`)**: `src/lint_pl.rs::exportar_lean`
   já rodou o lint, já extraiu `remissoesFinais` do texto reconstruído em Rust e
   já decidiu quais teoremas `violacao_*` emitir. O Lean certifica consistência
   da simulação sobre IDs inteiros contra o resultado do Rust, mas não descobre
   achados novos nem lê o texto do PL.
5. **Contagem de teoremas inflada (`Auditoria.lean`, corrigida neste PR)**:
   `#auditar_axiomas` imprimia `68 teorema(s)` para `Constituicao.lean` (27
   declarados + 41 lemas internos gerados pelo elaborador) e `30 teorema(s)`
   para `PatchPL.lean` (3 declarados + 27 gerados). Agora a saída distingue
   `N teorema(s) declarado(s) (M thmInfo auditados)` mantendo a auditoria de
   axiomas sobre todos os `M` constantes.

### Domínio semântico da Lei nº 14.133/2021 (`Formal/Licitacoes.lean`)

`Formal/Licitacoes.lean` formaliza um recorte pequeno e real de
`federal/edicoes/br-federal-lei-2021-04-01-14133-consolidada.md` sem strings,
sem booleanos de rótulo e sem importar resultados do Rust ou de LLM. Todos os
18 teoremas declarados são categoria **(a)** e compilam usando apenas
`[propext, Quot.sound]` (sem `Classical.choice` e sem `native_decide`).

#### O que o modelo codifica e o que o kernel deriva ou refuta

1. **Prazos mínimos de propostas/lances e janela de impugnação (arts. 6º, 28,
   29, 30, 31, 33, 35, 36 § 1º, 39, 46, 55 e 164)**:
   - Tipos algébricos para modalidade (`ModalidadeArt28`), objeto
     (`ObjetoLicitacao`), critério de julgamento (`CriterioJulgamentoArt33`),
     regime de execução (`RegimeExecucaoArt46`) e cláusulas do art. 55
     (`ClausulaArt55`).
   - `licitacaoAdmissivel` codifica as combinações legalmente admitidas pelos
     arts. 6º, 28–31, 33, 35, 36 § 1º, 39 e 46 (41 combinações admissíveis no
     espaço cartesiano de 960 tuplas; `mem_todasLicitacoes` prova exaustividade
     da enumeração dentro do kernel).
   - `regraArt55` codifica cada uma das 8 cláusulas do art. 55 literalmente e de
     forma independente, sem injetar regra de precedência não escrita no texto.
   - **Consistência universal**: `art55_cobertura_total_sem_lacuna` prova que
     toda licitação admissível recebe ao menos um prazo;
     `art55_univoco_para_pregao_leilao_concurso` prova que pregão, leilão e
     concurso têm prazo único e livre de conflito;
     `art55par2_sus_preserva_impugnacao_art164` prova que mesmo sob a redução
     máxima pela metade no SUS (art. 55, § 2º), todo prazo admissível permanece
     estritamente acima do corte de 3 dias úteis da impugnação (art. 164), com
     margem mínima exata de 1 dia útil (`8 / 2 = 4`, pregão de bem comum por
     menor preço).
   - **Antinomias normativas derivadas pelo kernel (não detectadas pelo Rust)**:
     `art55_refuta_unicidade_em_concorrencia` refuta a unicidade de prazo no
     art. 55; quatro teoremas exibem testemunhas admissíveis concretas dos 4
     pares de cláusulas conflitantes:
     - `art55_conflito_incIb_vs_incIV_bens_tic_art36par1iii`: concorrência de
       bem especial de TIC por técnica e preço (autorizada pelo art. 36, § 1º,
       III) dispara art. 55, I, "b" (**15 dias úteis**) e art. 55, IV
       (**35 dias úteis**);
     - `art55_conflito_incIIb_vs_incIIc_integrada_menor_preco_art46v`: obra ou
       serviço especial de engenharia em contratação integrada por menor preço
       dispara II, "b" (**25 dias úteis**) e II, "c" (**60 dias úteis**);
     - `art55_conflito_incIIb_vs_incIId_semi_integrada_menor_preco_art46vi`:
       idem em contratação semi-integrada dispara II, "b" (**25 dias úteis**) e
       II, "d" (**35 dias úteis**), porque II, "d" usa disjunção ("quando o
       regime for semi-integrada **ou** nas hipóteses não abrangidas...");
     - `art55_conflito_incIIc_vs_incIV_integrada_tecnica_preco_art36par1iv_art46v`:
       obra/serviço especial em contratação integrada por técnica e preço
       dispara II, "c" (**60 dias úteis**) e IV (**35 dias úteis**).
     - `art55_classificacao_exaustiva_conflitos` prova por `decide +kernel` a
       caracterização exata de todas as 7 configurações admissíveis em conflito
       no espaço inteiro (os 4 pares acima, contando também `maiorDesconto` e
       `melhorTecnicaOuArtistico`).
   - **Refutação de falso conflito**: `art55_confluencia_incIId_incIV_sem_conflito`
     mostra que em serviço especial com técnica e preço duas cláusulas disparam
     (`II, d` e `IV`), mas ambas prescrevem 35 dias úteis — sem antinomia (há 6
     confluências desse tipo nas 41 combinações admissíveis).

2. **Infrações, sanções, competência, defesa prévia, recursos e reabilitação
   (arts. 155, 156 §§ 2º–7º, 157, 158, 163 III, 166 e 167)**:
   - `AtoSancionatorio` e `atoSancionatorioValido` reúnem cabimento (art. 156,
     §§ 2º–5º), multa em centavos inteiros (0,5% a 30%, § 3º), prazo e comissão
     de no mínimo 2 servidores estáveis (art. 158), e competência exclusiva com
     análise jurídica prévia (§ 6º).
   - **Consistência e refutação de falso alarme**:
     `art156_toda_infracao_tem_sancao_e_restritivas_exclusivas` prova cobertura
     total das 12 infrações e exclusão mútua entre impedimento e inidoneidade;
     `art156_refutacao_conflito_fronteira_36_meses` refuta um falso alarme de
     sobreposição na fronteira comum de 36 meses (3 anos) provando abrangências
     distintas (`enteAplicador ≠ todosOsEntes`) e exclusão mútua de cabimento;
     `art156_ato_infracao_grave_exige_ritos_e_competencia` deriva, para qualquer
     `AtoSancionatorio` válido não pecuniário em infrações VIII–XII (com
     testemunha de não-vacuidade), a obrigatoriedade simultânea de
     inidoneidade, análise jurídica prévia, comissão `≥ 2`, prazo entre 36 e 72
     meses e vedação a agente comum.
   - **Lacunas e impossibilidades derivadas pelo kernel (não detectadas pelo
     Rust)**:
     - `art156par2_lacuna_escalonamento_inexecucao_parcial`: embora o art. 156,
       § 2º, ressalve `"quando não se justificar a imposição de penalidade mais
       grave"`, nem o § 4º (impedimento: II–VII) nem o § 5º (inidoneidade:
       II–XII) incluem o inciso I do art. 155; o kernel prova que todo
       `AtoSancionatorio` válido para `incI` com `justificaMaisGrave = true`
       força `sancaoPrincipal = .multa` (com testemunha de satisfatibilidade).
     - `arts157_158_lacuna_defesa_advertencia_vs_arts166_167`: codificando
       art. 157 (`multa`), art. 158 (`impedimento`/`inidoneidade`), art. 166
       (`advertência`/`multa`/`impedimento`) e art. 167 (`inidoneidade`) como
       regras independentes, o kernel prova que arts. 166–167 formam partição
       disjunta completa das 4 sanções, enquanto arts. 157–158 são disjuntos
       mas omitem `.advertencia`.
     - `art163iii_impossibilidade_reabilitacao_antecipada_piso` e
       `art163iii_reabilitacao_antecipada_possivel_acima_piso`: via `omega`, o
       kernel prova que a reabilitação *antes do término da sanção*
       (`mesesDecorridos < duracaoMeses`) é aritmeticamente impossível na
       inidoneidade aplicada no piso de 36 meses e em qualquer impedimento
       `≤ 12` meses, e constrói testemunhas (`t = 12`, `t = 36`) para durações
       estritamente acima do piso.
     - `art156par3_multa_factibilidade_e_limiar_centavos`: via `omega`, prova
       factibilidade exata da multa (0,5% a 30%) em centavos inteiros para todo
       contrato `≥ R$ 0,04` (`v ≥ 4`) e impossibilidade para `1 ≤ v ≤ 3`
       centavos (artefato aritmético de discretização em centavos, não defeito
       jurídico prático).

#### Ponte texto → formalização (elo fraco assumido)

A tradução do texto legal em português para tipos e predicados Lean foi feita
manualmente a partir de `federal/edicoes/br-federal-lei-2021-04-01-14133-consolidada.md`
e conferida contra as linhas literais abaixo e por busca global no arquivo para
verificar ausência de regras de precedência ou exceções omitidas sobre art. 55,
advertência e arts. 155–167. **Essa tradução é o elo fraco**: o kernel prova
consequências lógicas do modelo Lean, nunca que o modelo capturou fielmente a
norma ou sua interpretação jurisprudencial.

| Dispositivo (Lei nº 14.133/2021) | Linhas no acervo | Definição Lean em `Formal/Licitacoes.lean` |
|---|---:|---|
| Art. 6º, XIII, XIV, XXI, XXXII, XXXIII, XXXVIII–XLI | L172–L322 | `ObjetoLicitacao`, `RegimeExecucaoArt46`, `licitacaoAdmissivelBool` |
| Arts. 28, 29 (caput e p.ú.), 30, 31 | L782–L812 | `ModalidadeArt28`, `licitacaoAdmissivelBool` |
| Arts. 33, 35 (p.ú.), 36 (§ 1º, I–IV), 39 (§ 1º, I, "a") | L884–L956 | `CriterioJulgamentoArt33`, `licitacaoAdmissivelBool` |
| Art. 46 (I–VII) | L1102–L1116 | `RegimeExecucaoArt46`, `licitacaoAdmissivelBool` |
| Art. 55, I–IV e § 2º | L1266–L1290 | `ClausulaArt55`, `regraArt55`, `prazosDistintosArt55`, `art55par2_sus_preserva_impugnacao_art164` |
| Art. 155, I–XII | L2754–L2778 | `InfracaoArt155`, `infracaoGrupoIIaVII`, `infracaoGrupoVIIIaXII` |
| Art. 156, I–IV e §§ 2º–7º | L2780–L2816 | `SancaoArt156`, `sancaoCabivelArt156`, `abrangenciaArt156`, `prazoSancaoValidoArt156`, `multaValidaArt156Par3`, `competenciaInidoneidadeArt156Par6`, `AtoSancionatorio` |
| Arts. 157 e 158 | L2822–L2824 | `prazoDefesaArt157`, `ritoDefesaArt158`, `defesaPreviaPrevistaArts157_158`, `atoSancionatorioValido` |
| Art. 163, III | L2854–L2860 | `reabilitacaoAntecipadaPossivelArt163` |
| Art. 164 | L2872 | Corte de 3 dias úteis em `art55par2_sus_preserva_impugnacao_art164` |
| Arts. 166 e 167 | L2906–L2910 | `prazoRecursoArt166`, `prazoReconsideracaoArt167`, `impugnacaoPrevistaArts166_167` |

Ficam deliberadamente fora do modelo (e portanto da prova): diálogo competitivo
(prazo próprio da fase competitiva no art. 32, § 1º, VIII), contratação direta
(arts. 74–75), modificação de edital (art. 55, § 1º), regulamentos infralegais
(ex.: Decreto nº 12.304/2024), programa de integridade na reabilitação (art. 163,
parágrafo único) e critérios doutrinários/jurisprudenciais de resolução das
antinomias do art. 55 (como adoção do maior prazo ou *lex specialis*), que não
constam do texto literal da lei.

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
