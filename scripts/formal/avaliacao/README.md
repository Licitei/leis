# Conjunto dourado de avaliação

`verificados.jsonl` é um conjunto dourado com 717 achados conferidos manualmente contra fontes oficiais. Cada registro guarda, entre outros campos:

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

A correspondência entre achados e registros verificados usa a chave `(tipo, path, trecho)`. A linha do arquivo **não** participa da chave: uma edição da norma pode deslocar o trecho sem apagar o problema lógico. Ocorrências repetidas com a mesma chave são tratadas como um único caso dourado; se alguma ocorrência da varredura está em `alta`, a chave conta como encontrada em `alta`.

O avaliador informa:

- quantos `confirmado` continuam em `alta` (recall do conjunto);
- quantos `confirmado` foram rebaixados ou desapareceram;
- quantos `falso-positivo` conhecidos continuam em `alta`;
- os mesmos totais por tipo de achado;
- registros cuja norma não existe no checkout, marcados como `ausente` e ignorados pelo portão.

## Portão de regressão

O comando sai com código diferente de zero quando:

1. um `confirmado` cuja norma existe no checkout não aparece na varredura ou aparece fora de `alta`; ou
2. o número de `falso-positivo` conhecidos ainda em `alta` fica maior que o registrado em `linha-de-base.json`.

A linha de base não esconde confirmados perdidos: ela só tolera os falsos positivos já conhecidos no momento em que foi gerada. Uma redução de falsos positivos é sempre aceita; uma correção do scanner pode então regenerar a linha de base em commit próprio.

Para gerar uma linha de base a partir de uma varredura nova:

```sh
cargo run --release --manifest-path scripts/formal/Cargo.toml --bin avaliar -- \
  achados.jsonl \
  scripts/formal/avaliacao/verificados.jsonl \
  --gravar-linha-de-base scripts/formal/avaliacao/linha-de-base.json
```

Esse comando também executa a avaliação. O arquivo gerado precisa ser revisado e commitado junto com a mudança do scanner que o justifica.

## Limites

O conjunto dourado mede regressão dos achados já conhecidos, não precisão global nem cobertura de todos os erros do acervo. Um achado novo fora do conjunto não faz o portão falhar. Trechos são comparados literalmente: se uma mudança legítima alterar a renderização de `trecho`, os registros dourados precisam ser revistos e atualizados com evidência, nunca apenas para fazer o portão passar.
