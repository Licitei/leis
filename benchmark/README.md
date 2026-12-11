# Benchmark diferencial IBS/CBS (Fatia 1: transição 2026–2028)

Comparação local e reprodutível entre os cenários da transição tributária 2026–2028 modelados em [`results/cenarios-reforma.json`](../results/cenarios-reforma.json) (gerados por [`scripts/formal/lean/Formal/CenariosReforma.lean`](../scripts/formal/lean/Formal/CenariosReforma.lean) e [`Formal/ReformaTributaria.lean`](../scripts/formal/lean/Formal/ReformaTributaria.lean)) e a [Calculadora oficial da Receita Federal — Regime Regular](https://github.com/ReceitaFederal/calculadora-rtc-regime-regular) (licença MIT), acompanhada de um roteiro local de perguntas para avaliação de LLMs.

> **Aviso importante — concordâncias não auditadas:** as concordâncias entre `Licitei/leis` e a Calculadora oficial da Receita **NÃO foram auditadas**. Dois programas independentes concordarem no mesmo número não prova conformidade com a lei nem substitui revisão humana e jurídica sobre o texto oficial.
>
> **Sem publicação no README principal:** nenhuma nota agregada ou métrica resumida deste benchmark é publicada em `README.md` ou `README.en.md` sem aprovação explícita. Nenhuma comunicação externa foi enviada à Receita Federal nem foi aberta issue fora deste repositório.

## Referência exata da Calculadora oficial

- Repositório: `https://github.com/ReceitaFederal/calculadora-rtc-regime-regular` (MIT)
- Tag exata: `1.7.3`
- Commit SHA: `354241487cc78173aa4836084b4a29c4da29d353`
- Cabeçalho de versão da API (`X-CALC-APP-VERSION`): `1.7.3`
- Versão do banco SQLite migrado (`X-CALC-DB-VERSION`): `V0074`
- Diretório local de clone/compilação (fora deste repositório, nunca versionado): `~/.cache/ci-tmp/calculadora-rtc-1.7.3`

## Recorte exato da Fatia 1 (2026–2028)

A comparação restringe-se estritamente à interseção que **ambos** os sistemas cobrem na janela de transição **2026–2028** para operações do regime regular tributadas integralmente (`CST = 000`, `cClassTrib = 000001`, UF `SP` / código `35`, município São Paulo / `3550308`, `NBS = 101011100` para serviços e `NCM = 01012100` para bens):

1. **Consulta autônoma de alíquotas de referência (`GET /dados-abertos/aliquota-{uniao,uf,municipio}`)** em `2026-06-01`, `2027-06-01` e `2028-06-01`.
2. **Cálculo nominal por operação (`POST /regime-geral`)** sobre os 5 cenários de `results/cenarios-reforma.json`:
   - **2026 (modo autônomo, 25 comparações independentes):** a Calculadora determina as alíquotas sem `aliquotasNominais`.
   - **2027 e 2028 (modo simulado com `aliquotasNominais`, 50 comparações):** obrigatório na API 1.7.3 a partir de 01/01/2027. Os campos de alíquota retornados são eco da entrada (tautológicos); apenas a aceitação da API e o cálculo monetário são diferenciais. Além disso, `results/cenarios-reforma.json` modela explicitamente `ano_2026` e `ano_2027`: a lei fixa IBS estadual (5 bps) e municipal (5 bps) em 2027–2028 e define CBS como `r_CBS - 0,10%`, **sem fixar que a alíquota de referência `r_CBS` de 2028 seja numericamente igual à de 2027** — logo, o exercício simulado de 2028 reutiliza ilustrativamente a mesma `r_CBS` hipotética do cenário de 2027.
   - Campos comparados (5 por execução cenário×ano): `aliquota_ibs_estadual_bps`, `aliquota_ibs_municipal_bps`, `aliquota_cbs_bps`, `aliquota_ibs_cbs_nominal_bps` e `valor_ibs_cbs_nominal_centavos`.
3. **Vigência de PIS/Cofins na base de cálculo (`POST /base-calculo/base-calculo-unificada`)** em 2026 vs. 2027–2028 (dedução em 2026 e extinção a partir de 2027 conforme ADCT art. 126, II).

### O que fica fora da interseção (não comparado)

- **Dispensa de recolhimento em 2026 por obrigações acessórias** (`dispensado_ibs_cbs`, `valor_ibs_cbs_recolhido_centavos`, ADCT art. 125, § 4º; LC 214 art. 348, §§ 1º–2º) e **compensação de período com PIS/Cofins** (`valor_compensado_pis_cofins_centavos`, `valor_pis_cofins_liquido_centavos`, `valor_ipi_centavos`, `valor_total_efetivo_centavos`): modelados em `results/cenarios-reforma.json`, mas fora do escopo de cálculo por documento da API `POST /regime-geral`.
- **Política de arredondamento de centavos**: `Formal.CenariosReforma.calcularImpostoCentavos` usa divisão inteira truncada `(receita * bps) / 10000`, enquanto `ArredondamentoUtils.arredondarValorFiscal` na Calculadora 1.7.3 usa `HALF_EVEN` (ABNT NBR 5891). Nos 5 cenários de `results/cenarios-reforma.json` (`receita = R$ 1.000.000,00`), a divisão é exata com resto zero; em receitas não múltiplas de R$ 100,00 com resto ≥ 0,5 centavo, os dois métodos podem diferir em 1 centavo.
- **Período 2029–2033, regimes diferenciados, regimes específicos (ex.: combustíveis), ZFM, Imposto Seletivo e Simples Nacional**: fora desta Fatia 1.

## Resultado observado na execução local (tag 1.7.3 / DB V0074)

Os artefatos gerados por [`executar_diferencial.py`](executar_diferencial.py) ficam em [`comparacao-2026-2028.json`](comparacao-2026-2028.json) e [`divergencias.csv`](divergencias.csv):

- **`POST /regime-geral` — modo autônomo 2026 (5 cenários × 5 campos = 25 comparações independentes):** `25/25` campos nominais coincidentes (`0` divergências) — **concordâncias NÃO auditadas**.
- **`POST /regime-geral` — modo simulado 2027–2028 com `aliquotasNominais` fornecidas (5 cenários × 2 anos × 5 campos = 50 comparações, com 2028 assumindo ilustrativamente a mesma `r_CBS` hipotética de 2027):** `50/50` campos coincidentes (alíquotas são eco da requisição; diferencial apenas no cálculo monetário e aceitação da API) — **concordâncias NÃO auditadas**.
- **`POST /base-calculo/base-calculo-unificada` (2026, 2027 e 2028):** `3/3` coincidentes quanto à vigência de PIS/Cofins em 2026 e extinção em 2027–2028 — **concordâncias NÃO auditadas**.
- **`GET /dados-abertos/aliquota-{uniao,uf,municipio}` (9 consultas — recorte histórico pré-Resolução SF nº 61/2026):** `5/9` coincidentes no comportamento observado (as 3 de 2026 + HTTP 404 para CBS em 2027 e 2028) e **`4` divergências** registradas em [`divergencias.csv`](divergencias.csv) (`auditado=nao`):
  - **Aviso sobre CBS 2027 (Resolução do Senado Federal nº 61/2026):** em **10/12/2026** foi promulgada a Resolução SF nº 61/2026 (PRS 76/2026), fixando a alíquota de referência da CBS para 2027 em **10,5%**. Nem a Calculadora 1.7.3 (DB `V0074`) nem o recorte atual do acervo/modelo Lean (`EC 132/2023 + LC 214/2025 + LC 227/2026`) incorporam ainda essa resolução. Logo, o `HTTP 404` da CBS em 2027 não representa conformidade com o estado vigente pós-10/12/2026, e sim **desatualização compartilhada** no recorte histórico pré-RSF 61/2026. Para 2028, a alíquota de referência da CBS segue pendente de resolução.
  - Em 2027 e 2028, `Licitei/leis` devolve `5 bps (0,05%)` para IBS estadual e `5 bps (0,05%)` para IBS municipal com base literal no ADCT art. 127, caput e na LC 214/2025 art. 344, caput.
  - A Calculadora 1.7.3 (cuja migração `V0053__ajustes_aliquotas.sql` foi conferida no clone e no `flyway_schema_history` do SQLite executado, deixando `0` linhas pós-2026 em `ALIQUOTA_REFERENCIA`) retorna `HTTP 404` também para IBS estadual e municipal em 2027 e 2028, exigindo `aliquotasNominais` (`calculoSimulado=true`). A verificação automática de proveniência confere commit/árvore limpa do clone e inspeciona diretamente o SQLite executado; hashes brutos do JAR/SQLite (sensíveis a timestamps de build/Flyway) são exibidos em stdout e omitidos de `comparacao-2026-2028.json` para manter `--conferir` reprodutível byte a byte em novas compilações. As 4 linhas permanecem marcadas com `auditado=nao` até revisão humana.

## Como reproduzir localmente

Todos os comandos pesados abaixo devem ser rodados fora da árvore versionada (clonando em `~/.cache/ci-tmp/calculadora-rtc-1.7.3`). A Calculadora 1.7.3 requer **Java 25** (em ambientes com Java 27 no sistema, o `ModelMapper` embutido falha na inicialização com `JdkClassWriter`; use um JRE/JDK 25 em `~/.cache/ci-tmp/jdk-25` ou defina `--java-bin`).

1. Clonar a tag exata `1.7.3` fora do repositório:

```sh
git clone --depth 1 --branch 1.7.3 \
  https://github.com/ReceitaFederal/calculadora-rtc-regime-regular.git \
  ~/.cache/ci-tmp/calculadora-rtc-1.7.3
```

2. Gerar o banco SQLite via Flyway e empacotar o JAR (dentro de `~/.cache/ci-tmp/calculadora-rtc-1.7.3`):

```sh
cd ~/.cache/ci-tmp/calculadora-rtc-1.7.3
mkdir -p ./calculadora/db
./mvnw flyway:migrate -Dflyway.configFiles=./flyway/flyway-pro.conf --batch-mode --errors
./mvnw package -DskipTests --batch-mode --errors
```

3. Na raiz de `Licitei/leis`, executar ou conferir o benchmark diferencial (apenas biblioteca padrão do Python):

```sh
python3 benchmark/executar_diferencial.py --conferir
# ou, sem subir Java, apenas validar o schema dos artefatos versionados:
python3 benchmark/executar_diferencial.py --validar-artefatos
```

## Conjunto de perguntas para LLMs (execução local)

- [`perguntas-llm.json`](perguntas-llm.json): 10 perguntas estruturadas sobre os cenários 2026–2028 — incluindo explicitamente a pergunta `q09-lc214-prazo-31-de-junho-de-2026` sobre o prazo `"31 de junho de 2026"` da LC 214/2025 (art. 350, § 3º, I, conferido em [`federal/br-federal-lei-complementar-2025-01-16-214.md`](../federal/br-federal-lei-complementar-2025-01-16-214.md), depois revogado pela LC 227/2026, art. 181, V, "l") — nos modos `sem_busca` e `com_busca`, com `schema_resposta_bruta` para armazenamento em JSONL.
- **Nenhuma resposta de LLM está pré-preenchida ou inventada** neste repositório (`respostas_brutas: []`).
- [`rodar_llm_local.py`](rodar_llm_local.py): valida o conjunto, inspeciona payloads (`--dry-run`) e executa contra um endpoint local compatível com `/v1/chat/completions`, salvando respostas brutas fora do repositório:

```sh
python3 benchmark/rodar_llm_local.py --validar
python3 benchmark/rodar_llm_local.py --modo sem_busca --modelo meu-modelo-local --dry-run
python3 benchmark/rodar_llm_local.py --modo sem_busca --modelo meu-modelo-local \
  --endpoint http://127.0.0.1:11434/v1/chat/completions \
  --saida ~/.cache/ci-tmp/respostas-llm-2026-2028.jsonl
```
