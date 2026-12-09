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

O núcleo puro em `src/nucleo.rs` não depende de regex nem de Z3 e é verificado com:

```sh
cargo kani --no-default-features
```

As provas cobrem, para todo valor do domínio declarado:

- conversão de data civil para dias desde 1970-01-01 e conversão inversa;
- validade de datas do calendário gregoriano, inclusive bissextos;
- continuidade do calendário na virada de mês e de ano;
- conjunção de limites de intervalo (`mais_restritivo` / `satisfaz`).

Os domínios são os mesmos usados pelo verificador: anos de 1500 inclusive a 2200 exclusive e os tipos inteiros concretos do código. Os testes exaustivos complementam a parte finita dos algarismos romanos de 1 a 399. Kani não prova os parsers de texto nem a interpretação jurídica das frases.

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

- o Z3, para construir os modelos e o conjunto inicial de certificados;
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
