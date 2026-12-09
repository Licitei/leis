# Conjunto dourado de avaliação

`verificados.jsonl` é um conjunto dourado com 742 achados conferidos manualmente contra fontes oficiais. Cada registro guarda, entre outros campos:

- `id`: número do caso **dentro do tipo**. Os lotes de revisão numeraram seus casos a partir de zero, então o mesmo `id` aparece em tipos diferentes; a referência estável é `tipo:id` (a mesma da linha de base). O avaliador recusa um dourado com `tipo:id` repetido;
- `tipo`: o tipo de achado emitido pelo scanner;
- `norma_arquivo`: o caminho da norma no repositório;
- `trecho`: o trecho exato que identifica o achado;
- `veredito`: `confirmado`, `falso-positivo`, `erro-de-captura` ou `inconclusivo`.

`confirmado` significa que o erro existe na fonte oficial. `falso-positivo` significa que a interpretação do scanner estava errada. `erro-de-captura` significa que o problema está na cópia local da norma, não necessariamente no texto oficial. `inconclusivo` permanece apenas como informação.

## Como avaliar uma varredura

Na raiz do repositório:

```sh
cargo run --release --manifest-path scripts/formal/Cargo.toml --bin avaliar -- \
  achados.jsonl \
  scripts/formal/avaliacao/verificados.jsonl \
  --linha-de-base scripts/formal/avaliacao/linha-de-base.json
```

A correspondência entre achados e registros verificados usa primeiro a chave exata `(tipo, path, trecho)`. A linha do arquivo **não** participa da chave: uma edição da norma pode deslocar o trecho sem apagar o problema lógico. Ocorrências repetidas com a mesma chave são tratadas como um único caso dourado; se alguma ocorrência da varredura está em `alta`, a chave conta como encontrada em `alta`.

Quando a chave exata não aparece na varredura, o avaliador tenta uma correspondência aproximada (fallback) entre os achados do mesmo `tipo` e `path`:

- trechos normalizados (minúsculas, sem pontuação, espaços colapsados) em que um é prefixo do outro ou compartilham ao menos 30 caracteres iniciais;
- para `extenso-divergente`, igualdade do campo `algarismos`;
- para `faixas-*`, igualdade do conjunto ordenado de limites das faixas.

Um achado da varredura nunca cobre dois registros dourados: uma vez consumido, por correspondência exata ou aproximada, ele não participa de outro fallback. As correspondências aproximadas são listadas na saída com o mecanismo usado.

## Tetos de confiança por tipo

Alguns tipos têm a confiança limitada por construção: `faixas-lacuna-fronteira` e `faixas-sobreposicao-fronteira` são sempre emitidos em `media`, porque uma lacuna ou sobreposição menor que R$ 1,00 ou 1 dia é quase sempre diferença de redação (ver `fronteira` em `condicoes.rs`). `conflito-constitucional` tem teto `media`: é uma expressão regular sobre a cópia local, e só a conferência na fonte oficial mostra se a norma ainda vigora com aquele texto (ver [`../CONSTITUICAO.md`](../CONSTITUICAO.md)). Um `confirmado` desses tipos encontrado no respectivo teto conta como coberto, não como rebaixado. Para todos os outros tipos o teto é `alta`.

`remissao-nao-vigente` tem teto `alta` desde que o scanner passou a promover o achado quando duas condições valem ao mesmo tempo:

1. o dispositivo-alvo está marcado no texto do acervo como revogado por nota explícita na própria linha (“(Revogado pela Lei nº X, de ...)” ou equivalente), e é essa versão revogada que vale na data de referência (`Grafo::revogacao_por_nota`); versões que só existem pela instrução de alteração do ato revogador não bastam;
2. a data de início da revogação, tirada da nota e resolvida pelo índice de atos com `vigencia.rs` (ou lida literalmente na nota quando o ato não está no acervo), é exata e estritamente anterior à data da redação remetente. Datas estimadas pela sanção, só com ano ou de fallback não promovem.

Usa-se a data em que a revogação passa a valer, não a data de assinatura do ato revogador: com vacatio, a assinatura anterior à redação remetente não prova que o alvo já estava revogado. As supressões continuam as mesmas (texto riscado, redação anterior/posterior, cláusulas de transição e de escolha de regime, cláusula revogatória). Fora dessas condições o achado continua em `baixa`, e o achado promovido traz o campo `revogacao_por_nota` com o ato, a norma resolvida e a data usada.

Um `confirmado` de `remissao-nao-vigente` que, por construção, não atende às duas condições leva `confianca_minima: "baixa"` no dourado; o avaliador aceita esse valor apenas para este tipo. Sem esse campo, um confirmado deste tipo abaixo de `alta` conta como rebaixado.

Na varredura de 9 de dezembro de 2026 o tipo tem 5 achados (3 chaves), todos da LDO 2020 (Lei nº 13.898/2019, art. 152) remetendo aos incisos I e II do § 14 do art. 166 da Constituição, revogados pela EC nº 100/2019. Os três foram conferidos no Planalto e estão no dourado como confirmados com `confianca_minima: "baixa"`: a nota do alvo é explícita, mas a vigência da EC 100 vem do índice como estimada pela promulgação, então o achado não sobe para `alta`. O tipo depende do grafo-piloto, que cobre poucas normas, o que explica o volume pequeno.

O avaliador informa:

- quantos `confirmado` continuam em `alta` (recall do conjunto);
- quantos `confirmado` foram rebaixados ou desapareceram;
- quantos `falso-positivo` conhecidos continuam em `alta`;
- os mesmos totais por tipo de achado;
- registros cuja norma não existe no checkout, marcados como `ausente` e ignorados pelo portão.

## Portão de regressão

A linha de base funciona como catraca. Além dos totais de falsos positivos, ela registra o conjunto de confirmados (referências `tipo:id`) tolerados fora de `alta` no momento em que foi gerada, e o total de erros de captura em `alta`. O comando sai com código diferente de zero quando:

1. um `confirmado` cuja norma existe no checkout não aparece na varredura ou aparece abaixo do teto do seu tipo, **sem** estar no conjunto tolerado da linha de base; ou
2. o número de `falso-positivo` conhecidos ainda em `alta` cresce, no total ou em qualquer tipo, em relação à linha de base; ou
3. o número de `erro-de-captura` ainda em `alta` cresce em relação à linha de base.

Reduções são sempre aceitas — o portão nunca falha porque um problema melhorou. Quando um confirmado tolerado volta a `alta`, a avaliação o lista como melhoria para que a linha de base seja apertada em commit próprio.

Para gerar uma linha de base a partir de uma varredura nova:

```sh
cargo run --release --manifest-path scripts/formal/Cargo.toml --bin avaliar -- \
  achados.jsonl \
  scripts/formal/avaliacao/verificados.jsonl \
  --gravar-linha-de-base scripts/formal/avaliacao/linha-de-base.json
```

Esse comando também executa a avaliação. O arquivo gerado precisa ser revisado e commitado junto com a mudança do scanner que o justifica.

## Limites

O conjunto dourado mede regressão dos achados já conhecidos, não precisão global nem cobertura de todos os erros do acervo. Um achado novo fora do conjunto não faz o portão falhar. A correspondência aproximada tolera mudanças pequenas de renderização do `trecho`; se uma mudança legítima alterar o trecho além do que o fallback cobre, os registros dourados precisam ser revistos e atualizados com evidência, nunca apenas para fazer o portão passar.
