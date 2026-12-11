# Protocolo de revisão de fidelidade por IA

Este documento define o protocolo de revisão comparativa de fidelidade entre
regras codificadas em Lean e os textos normativos oficiais publicados.

> **Declaração obrigatória:** a revisão de fidelidade descrita neste protocolo
> é executada **exclusivamente por modelos de IA** — leitura **A** com
> `opencode-go/gpt-6-luna` e leitura **B** com `opencode-go/deepseek-v4-pro`,
> ambos fora da família dos modelos autores (`gemini-4-neon` e
> `gemini-4-hydrogen`) — e **NÃO é feita por advogado ou jurista humano**. Esta
> revisão **NÃO é prova formal**: o kernel Lean verifica apenas propriedades
> internas dos modelos escritos no repositório, e **juiz LLM erra**. No
> benchmark **DriftBench** (`arXiv:2606.16541`), o juiz LLM detectou apenas
> **63,3%** dos desvios, contra **89,6%** do método BPF + CPG.

Nenhum revisor humano é citado, convidado ou creditado neste protocolo.

## Escopo inicial e condição de início

As rodadas A/B começarão sobre as **10 regras** de `regrasTransicao` definidas
em [`scripts/formal/lean/Formal/ReformaTributaria.lean`](scripts/formal/lean/Formal/ReformaTributaria.lean)
assim que o gerador mecânico produzir `results/regras-pt.md`:

- `ec132-adct125-ibs`
- `ec132-adct125-cbs`
- `ec132-adct127-ibs-est`
- `ec132-adct127-ibs-mun`
- `ec132-adct127-pu-cbs`
- `lc214-art343`
- `lc214-art344-est`
- `lc214-art344-mun`
- `lc214-art346`
- `lc214-art347`

## Independência entre leituras e isolamento de entrada

1. **Cegueira entre A e B:** a leitura **B** não recebe nem visualiza a
   resposta, a justificativa ou o veredito da leitura **A** (e vice-versa).
2. **Famílias distintas e fora da família do autor:** para um mesmo `id_regra`,
   `A` e `B` devem usar modelos distintos e de famílias de modelos distintas
   entre si, ambos fora da família dos modelos autores (`gemini`).
3. **Entrada restrita por regra:** cada leitura recebe lado a lado apenas:
   - o texto oficial baixado diretamente da fonte oficial (Planalto, Senado
     Federal ou Receita Federal), acompanhado da respectiva `url_fonte` e
     `data_acesso`; e
   - a tradução mecânica em português da regra gerada em `results/regras-pt.md`.
4. **Proibição de código e explicação do autor:** o prompt de revisão **não**
   exibe o código-fonte Lean (`.lean`) nem comentários ou explicações escritas
   pelos autores do modelo, para evitar que o modelo revisor repita o
   racional do autor em vez de comparar a regra mecânica com o texto oficial.

## Vereditos, citação literal e bloqueio de etiqueta

Cada leitura registra exatamente um dos três vereditos:

- `conforme`: a regra traduzida em português corresponde fielmente ao trecho
  citado do texto oficial baixado;
- `divergente`: há discrepância material (valor, alíquota, prazo, condição,
  exceção ou escopo) entre a regra traduzida e o texto oficial citado;
- `ambiguo`: o trecho oficial ou a regra admite mais de uma leitura possível, ou
  faltam elementos no trecho para sustentar conformidade sem suposição adicional.

Regras obrigatórias de evidência e bloqueio:

1. **Trecho literal e hash do texto oficial obrigatórios:** toda leitura deve
   trazer `hash_trecho` igual ao SHA-256 em hexadecimal minúsculo dos bytes
   UTF-8 exatos do arquivo de texto oficial baixado e utilizado na leitura, e
   `trecho_citado` copiado **literalmente** desse mesmo texto oficial. Se
   `hash_trecho` não corresponder ao texto oficial baixado ou se `trecho_citado`
   não aparecer literalmente nesse mesmo arquivo, a leitura falha como
   **inválida**.
2. **Bloqueio de `revisado-por-ia`:** qualquer divergência entre A e B, ou
   qualquer veredito `divergente` ou `ambiguo` em A ou em B (assim como leitura
   ausente, inválida ou sem validação contra `--textos-oficiais`), abre
   obrigatoriamente um item na seção
   [Itens abertos e divergências](#itens-abertos-e-divergências) deste documento e
   **bloqueia** a etiqueta `revisado-por-ia` para a regra até resolução.
3. **Critério de liberação:** uma regra só fica elegível para a etiqueta
   `revisado-por-ia` quando possui leitura `A` e leitura `B` válidas, de
   modelos e famílias independentes (fora da família do autor, padrão `gemini`),
   com `hash_trecho` e `trecho_citado` validados contra o texto oficial baixado
   em `--textos-oficiais`, e **ambas** com veredito `conforme`.

## Registro auditável e validação determinística

As leituras são registradas em
[`scripts/formal/avaliacao/revisoes.jsonl`](scripts/formal/avaliacao/revisoes.jsonl)
(uma linha JSON por leitura). Campos obrigatórios por linha:

| Campo | Tipo / valores aceitos | Descrição |
|---|---|---|
| `id_regra` | string não vazia | Identificador da regra (ex.: `ec132-adct125-ibs`) |
| `hash_trecho` | SHA-256 hex (64 chars) | `sha256` dos bytes UTF-8 exatos do texto oficial baixado usado na leitura |
| `url_fonte` | URL `http(s)://...` | Endereço da fonte oficial consultada |
| `data_acesso` | `YYYY-MM-DD` | Data de acesso à fonte oficial |
| `veredito` | `conforme` \| `divergente` \| `ambiguo` | Resultado da leitura |
| `trecho_citado` | string não vazia | Trecho literal do texto oficial baixado |
| `justificativa` | string não vazia | Razão objetiva do veredito |
| `reviewer_type` | `"ia"` | Tipo do revisor (sempre `"ia"`) |
| `reviewer_model` | string não vazia | Identificador do modelo (ex.: `opencode-go/gpt-6-luna`) |
| `leitura` | `"A"` \| `"B"` | Rótulo da leitura independente |
| `data` | `YYYY-MM-DD` | Data da execução da leitura |

Campos opcionais aceitos pelo validador: `author_family` / `familia_autor`
(para verificar explicitamente que `reviewer_model` está fora da família do
autor quando informado na linha) e `arquivo_oficial` (caminho relativo dentro
do diretório passado em `--textos-oficiais`).

Validação determinística com [`scripts/formal/avaliacao/conferir_revisoes.py`](scripts/formal/avaliacao/conferir_revisoes.py) (apenas biblioteca padrão do Python):

```sh
python3 scripts/formal/avaliacao/conferir_revisoes.py --conferir
python3 scripts/formal/avaliacao/conferir_revisoes.py --conferir --textos-oficiais CAMINHO_TEXTOS --familia-autor gemini
```

Referências do projeto: [`scripts/formal/README.md`](scripts/formal/README.md),
[`scripts/formal/EXPERIMENTOS.md`](scripts/formal/EXPERIMENTOS.md) e
[`DIVULGACAO.md`](DIVULGACAO.md).

## Resumo da 1ª rodada (2026-12-10)

A 1ª rodada cega A/B sobre as 10 regras de `regrasTransicao` (confrontando
[`results/regras-pt.md`](results/regras-pt.md) com os textos oficiais da
EC 132/2023 e da LC 214/2025 baixados do Planalto em `2026-12-10`) produziu
**20 leituras** registradas em
[`scripts/formal/avaliacao/revisoes.jsonl`](scripts/formal/avaliacao/revisoes.jsonl):

- **9 regras** obtiveram consenso A+B `conforme` (`ec132-adct125-ibs`,
  `ec132-adct125-cbs`, `ec132-adct127-ibs-est`, `ec132-adct127-ibs-mun`,
  `lc214-art343`, `lc214-art344-est`, `lc214-art344-mun`, `lc214-art346`,
  `lc214-art347`), ficando elegíveis para a etiqueta `revisado-por-ia` quando
  validadas com `--textos-oficiais`;
- **1 regra** (`ec132-adct127-pu-cbs`) apresentou divergência entre a leitura A
  e a leitura B e permanece bloqueada abaixo.

Reafirma-se que a etiqueta `revisado-por-ia` **não é prova formal** nem
constitui revisão humana ou jurídica.

## Itens abertos e divergências

- **`ec132-adct127-pu-cbs`** (ADCT, art. 127, caput e parágrafo único — EC 132/2023):
  - **Leitura A (`opencode-go/gpt-6-luna`):** `divergente` — o parágrafo único
    do art. 127 do ADCT determina que *"a alíquota da contribuição prevista no
    art. 195, V, da Constituição Federal, será reduzida em 0,1 (um décimo)
    ponto percentual"*, sem identificá-la expressamente como *"alíquota de
    referência"* (expressão usada na tradução da regra codificada).
  - **Leitura B (`opencode-go/deepseek-v4-pro`):** `conforme` — entendeu que a
    regra captura a redução de 0,1 ponto percentual da CBS em 2027–2028.
  - **Estado:** **bloqueada** para a etiqueta `revisado-por-ia` até resolução
    (ajustar a regra em novo PR ou registrar decisão fundamentada seguida de
    nova rodada A/B).
