# Dados abertos e estrutura por dispositivo

Este documento descreve o extrator de dispositivos em Rust (`scripts/formal/src/bin/dispositivos.rs`) e o exportador determinístico para SQLite e Parquet (`scripts/acervo/exportar_dados_abertos.py`).

## Separação de camadas e honestidade metodológica

- **Dispositivos (`dispositivos`):** extraídos pelo parser heurístico de `scripts/formal/src/estrutura.rs` sobre os arquivos Markdown do acervo (`federal/`, `estaduais/`, `municipais/`). Trata-se de parser + testes de regressão; **não é prova formal**.
- **Erros confirmados (`erros_confirmados`):** vêm de `scripts/formal/avaliacao/verificados.jsonl` (registros com `veredito == "confirmado"`). Apenas os tipos `condicao-impossivel` e `faixas-*` (`metodo = "SMT"`) possuem certificado `cvc5` sobre a fórmula SMT-LIB 2 emitida; os demais (`metodo = "regex"`) são sustentados por regex/parser, testes e conferência manual na fonte oficial.

## Extrator de dispositivos (`dispositivos`)

```sh
cargo run --release --locked --manifest-path scripts/formal/Cargo.toml --bin dispositivos -- \
  --saida ~/.cache/ci-tmp/leis-dados-abertos/dispositivos.jsonl \
  --resumo ~/.cache/ci-tmp/leis-dados-abertos/dispositivos-resumo.json
```

O binário percorre `federal/`, `estaduais/` e `municipais/` (em ordem determinística por caminho relativo, ignorando `README.md`) e emite:

1. **JSONL de dispositivos** (um registro por dispositivo detectado):
   - `id`: identificador estável:
     - segmento principal (`segmento == 0`), 1ª ocorrência: `<norma_id>#<caminho>` (ex.: `br-federal-lei-2021-04-01-14133#art:1/par:1/inc:2`);
     - segmento auxiliar (`segmento > 0`, como anexo, ADCT ou regulamento), 1ª ocorrência: `<norma_id>#seg:<segmento>/<caminho>`;
     - repetição do mesmo `(segmento, caminho)` na mesma norma (ex.: redação anterior riscada + redação vigente): sufixo `@<ocorrencia>` (`@2`, `@3`, ...).
   - `norma_id`: `stem` do arquivo (coincide com `normas.id` em `results/normas.jsonl.gz`).
   - `norma_caminho`: caminho relativo à raiz do acervo.
   - `esfera`: `federal`, `estaduais` ou `municipais`.
   - `caminho`: caminho estrutural produzido por `estrutura.rs`.
   - `tipo`: `artigo`, `paragrafo`, `inciso`, `alinea` ou `item`.
   - `segmento`: índice inteiro do segmento (0 para o corpo principal).
   - `rotulo_segmento`: `corpo`, `adct`, `anexo`, `regulamento` ou `null`.
   - `ordem`: posição sequencial (1-based) do dispositivo na norma.
   - `linha`: linha 1-based no arquivo `.md` original.
   - `revogado`, `vetado`: booleanos detectados pelo parser.
2. **Resumo JSON** (no `stdout` e opcionalmente em `--resumo`):
   - `normas_total`, `normas_com_estrutura`, `normas_sem_estrutura` (e por esfera);
   - `dispositivos_total`, `dispositivos_unicos_por_segmento`, `dispositivos_por_esfera`, `dispositivos_por_tipo`, `dispositivos_revogados`, `dispositivos_vetados`, `dispositivos_em_segmentos_auxiliares`.

## Exportação SQLite e Parquet (`exportar_dados_abertos.py`)

```sh
python3 scripts/acervo/exportar_dados_abertos.py \
  --dispositivos ~/.cache/ci-tmp/leis-dados-abertos/dispositivos.jsonl \
  --saida-dir ~/.cache/ci-tmp/leis-dados-abertos
```

Arquivos grandes (`.sqlite`, `.parquet`, dumps `.jsonl`) **não são versionados no git**; grave-os em `$TMPDIR` ou `~/.cache/ci-tmp/`.

### Backends Parquet e fallback

- Em `--formato auto` (padrão), o script gera `leis.sqlite` e tenta gerar os três arquivos `.parquet` com `pyarrow` (preferencial, escrita em streaming lote a lote com baixo uso de memória) ou `duckdb` (fallback em banco temporário em disco, com `ORDER BY` explícito em cada `COPY`; consome mais espaço temporário e tempo que `pyarrow`).
- Se nem `pyarrow` nem `duckdb` estiver instalado, o modo `auto` emite um aviso explícito em `stderr`, remove eventuais `.parquet` antigos gerenciados no diretório de saída e conclui normalmente apenas com `leis.sqlite`.
- `--formato todos` ou `--formato parquet` falha com saída não-zero caso nenhum backend Parquet esteja disponível.
- `--formato sqlite` gera somente `leis.sqlite` (removendo `.parquet` obsoletos do diretório reutilizado); `--formato parquet` remove `leis.sqlite` obsoleto do diretório reutilizado.

### Esquema das tabelas

#### `normas` (`leis.sqlite` e `normas.parquet`)

| Coluna | Tipo SQLite | Tipo Parquet | Descrição |
|---|---|---|---|
| `id` | `TEXT PRIMARY KEY` | `string` | Identificador único (`stem` do arquivo) |
| `caminho` | `TEXT NOT NULL UNIQUE` | `string` | Caminho relativo no repositório |
| `esfera` | `TEXT NOT NULL` | `string` | `federal`, `estaduais` ou `municipais` |
| `uf` | `TEXT` | `string` | Sigla da UF (estaduais e municipais via IBGE) |
| `ibge` | `TEXT` | `string` | Código IBGE de 7 dígitos (municipais) |
| `tipo` | `TEXT` | `string` | Tipo da norma (frontmatter ou nome do arquivo) |
| `numero` | `TEXT` | `string` | Número da norma |
| `data` | `TEXT` | `string` | Data ISO `AAAA-MM-DD` |
| `titulo` | `TEXT` | `string` | Título extraído |
| `urn` | `TEXT` | `string` | URN LexML |
| `urn_origem` | `TEXT` | `string` | `frontmatter`, `derivada` ou nulo |
| `fonte_url` | `TEXT` | `string` | URL de origem |
| `situacao` | `TEXT` | `string` | Situação do frontmatter |
| `sha256` | `TEXT NOT NULL` | `string` | Hash SHA-256 do arquivo Markdown |
| `bytes` | `INTEGER NOT NULL` | `int64` | Tamanho do arquivo em bytes |

Índices em `leis.sqlite`: `esfera`, `uf`, `ibge`, `(tipo, numero, data)`, `data`, `urn`.

#### `dispositivos` (`leis.sqlite` e `dispositivos.parquet`)

| Coluna | Tipo SQLite | Tipo Parquet | Descrição |
|---|---|---|---|
| `id` | `TEXT PRIMARY KEY` | `string` | ID estável (`<norma_id>#<caminho>`) |
| `norma_id` | `TEXT NOT NULL REFERENCES normas(id)` | `string` | Chave estrangeira para `normas.id` |
| `norma_caminho` | `TEXT NOT NULL` | `string` | Caminho relativo da norma |
| `esfera` | `TEXT NOT NULL` | `string` | Esfera da norma |
| `caminho` | `TEXT NOT NULL` | `string` | Caminho estrutural do dispositivo |
| `tipo` | `TEXT NOT NULL` | `string` | `artigo`, `paragrafo`, `inciso`, `alinea` ou `item` |
| `segmento` | `INTEGER NOT NULL` | `int32` | Índice do segmento (`0` = corpo principal) |
| `rotulo_segmento` | `TEXT` | `string` | `corpo`, `adct`, `anexo`, `regulamento` ou nulo |
| `ordem` | `INTEGER NOT NULL` | `int32` | Ordem sequencial na norma (1-based) |
| `linha` | `INTEGER NOT NULL` | `int32` | Linha 1-based no Markdown |
| `revogado` | `INTEGER NOT NULL CHECK (0/1)` | `bool` | Marcado como revogado/riscado |
| `vetado` | `INTEGER NOT NULL CHECK (0/1)` | `bool` | Marcado como vetado |

Índices em `leis.sqlite`: `norma_id`, `esfera`, `tipo`, `(norma_id, segmento, caminho)`. Quando `--dispositivos` não é informado, a tabela e `dispositivos.parquet` são criados vazios (0 linhas) com o esquema completo.

#### `erros_confirmados` (`leis.sqlite` e `erros_confirmados.parquet`)

| Coluna | Tipo SQLite | Tipo Parquet | Descrição |
|---|---|---|---|
| `ref` | `TEXT PRIMARY KEY` | `string` | Referência única `<tipo>:<id>` |
| `tipo` | `TEXT NOT NULL` | `string` | Tipo de achado |
| `esfera` | `TEXT NOT NULL` | `string` | Esfera registrada no dourado |
| `norma_id` | `TEXT REFERENCES normas(id)` | `string` | FK para `normas.id` |
| `norma_arquivo` | `TEXT NOT NULL` | `string` | Caminho da norma no acervo |
| `norma_titulo` | `TEXT` | `string` | Título da norma |
| `caminho` | `TEXT` | `string` | Caminho estrutural (quando presente) |
| `trecho` | `TEXT NOT NULL` | `string` | Trecho apontado |
| `contexto` | `TEXT` | `string` | Contexto textual |
| `evidencia` | `TEXT NOT NULL` | `string` | Evidência literal na fonte oficial |
| `fonte_url` | `TEXT NOT NULL` | `string` | URL oficial conferida |
| `introduzido_por` | `TEXT` | `string` | Ato introdutor (quando informado pela fonte) |
| `corrigido_depois` | `TEXT` | `string` | Indicação de correção posterior |
| `origem` | `TEXT` | `string` | Origem atribuída (`lei`, `captura`, etc.) |
| `metodo` | `TEXT NOT NULL` | `string` | `SMT` (com certificado `cvc5`) ou `regex` (sem certificado) |
| `status_norma` | `TEXT NOT NULL` | `string` | Situação em `status-normas.json` ou `nao-informada` |
| `nota` | `TEXT` | `string` | Nota explicativa |

Índices em `leis.sqlite`: `tipo`, `esfera`, `norma_id`, `metodo`.

#### `metadados` (`leis.sqlite`)

Pares `(chave, valor)` ordenados com `schema_versao`, contagens exatas, SHA-256 das entradas e notas de método. O banco não grava relógio local para preservar determinismo byte a byte entre execuções com os mesmos insumos.

## Testes

```sh
python3 -m unittest discover -s scripts/acervo -p 'test_*.py'
```
