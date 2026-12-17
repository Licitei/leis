# Benchmark diferencial IRPF (exercício 2026 / ano-calendário 2025)

Comparação local, headless e reprodutível entre o núcleo formal em Lean 4 ([`scripts/formal/lean/Formal/Irpf.lean`](../../scripts/formal/lean/Formal/Irpf.lean)), a contraparte executável em Rust ([`scripts/formal/irpf/`](../../scripts/formal/irpf/Cargo.toml)) e o motor oficial da Receita Federal (**PGD IRPF 2026 v1.5**), acompanhada de pontuação no formato TaxCalcBench e harness local de LLMs em três variantes.

> **Separação estrita entre o que é provado e o que é apenas testado (ver [`NIVEIS.md`](../../NIVEIS.md)):**
> - **Provado por máquina (`kernel-lean`):** os **58 teoremas públicos** (+ 1 lema `private`) de [`Formal/Irpf.lean`](../../scripts/formal/lean/Formal/Irpf.lean) checados pelo kernel do Lean 4 (sem `sorry`, sem `native_decide`, axiomas restritos a `[propext, Classical.choice, Quot.sound]`). Isso prova propriedades matemáticas **sobre o modelo escrito à mão** (monotonia, alíquota marginal, tetos de deduções, partição exata de faixas, conservação de saldo, diferença ≤ 1 centavo entre truncamento e `HALF_EVEN`, monotonia global da opção escolhida em 2026); **não** prova que o modelo cobre toda a legislação do IRPF nem que corresponde à interpretação jurídica de qualquer caso concreto.
> - **Apenas testado (`teste`, NÃO é prova formal):** a contraparte em Rust (`scripts/formal/irpf`), as **21 âncoras literais** em `scripts/formal/verificar_ponte_lean.py`, a conferência diferencial Rust × Lean (`scripts/formal/conferir_irpf_rust_lean.py`), o benchmark contra o PGD IRPF 2026 (`executar.py`, `pontuar.py`) e o harness de LLMs (`rodar_llm.py`). **Concordância entre dois programas não prova conformidade com a lei** nem substitui revisão humana ou parecer jurídico.
> - **Sem publicação no README principal:** nenhuma nota agregada de benchmark é publicada em `README.md` ou `README.en.md`. O programa da Receita Federal (`IRPF2026-1.5.zip`) e nenhum código descompilado dele são versionados neste repositório.

---

## Referência do motor oficial (PGD IRPF 2026)

- Artefato oficial: `https://downloadirpf.receita.fazenda.gov.br/irpf/2026/irpf/arquivos/IRPF2026-1.5.zip`
- SHA-256 verificado automaticamente pelo runner: `ae1512c278fbdcb6d9acd3d53e30ff4a441849c9ec8b6fa8dd3696abd40057f1`
- Diretório local fora da árvore git: `~/.cache/ci-tmp/irpf2026`
- Driver headless: [`oracle/Oracle.java`](oracle/Oracle.java) (instancia `serpro.ppgd.irpf.negocio.*` com `-Djava.awt.headless=true` usando JDK ≥ 17)

## Cobertura dos 104 casos ([`casos/entradas.json`](casos/entradas.json))

- **`c01`..`c42` (42 casos originais da POC):** salários CLT, dependentes, saúde (com e sem reembolso), educação com teto individual e múltiplos lançamentos, PGBL (abaixo, no teto e acima de 12%), pensão alimentícia judicial e por escritura pública, carnê-leão (aluguel, autônomo com livro-caixa, DARF), distratores isentos/exclusivos e fronteiras simplificada × completa.
- **`c43`..`c52` (10 casos):** dependentes com rendimentos tributáveis de PJ (estágio, cônjuge CLT, múltiplos dependentes com renda, teto de PGBL sobre a soma titular+dependente, despesas médicas/educação de dependente com renda).
- **`c53`..`c57` (5 casos):** dependentes com carnê-leão / PF (aluguéis, autônomo com livro-caixa, recebimento parcial no ano, combinação titular + dependente).
- **`c58`..`c67` (10 casos):** RRA — Rendimentos Recebidos Acumuladamente (Lei 7.713/1988, art. 12-A), tanto em tributação exclusiva na fonte (6, 12, 20, 24, 30, 36 e 60 meses, com previdência e pensão) quanto na opção pelo ajuste anual.
- **`c68`..`c79` (12 casos):** viradas exatas de todas as 4 fronteiras da tabela anual AC 2025 (±1 centavo) e bases sensíveis a arredondamento (`truncar` vs. `HALF_EVEN`).
- **`c80`..`c104` (25 casos):** teto exato do desconto simplificado, empate e virada de 1 centavo entre completa e simplificada, 3–4 fontes pagadoras, reembolsos parciais/totais, instrução no exterior e de alimentando, pensão no exterior, deduções acima da renda (base zero), carnê-leão sazonal e exterior (`outros`), múltiplos aportes PGBL, família numerosa, centavos quebrados, alta renda (R$ 1,2M), renda zero e caso completo combinado.

## Resultado observado (ver [`resumo-diferencial.json`](resumo-diferencial.json))

| Checagem (nível `teste`, não auditada juridicamente) | Resultado medido |
|---|---|
| Tabela anual AC 2025 — Rust (`irpf`) vs. PGD IRPF 2026 (`20.602` bases: viradas ±50 centavos + 20 mil determinísticas + bases dos casos) | **0 divergências** (`20.602/20.602`) |
| Tabela anual AC 2025 — Lean (`irpf_vetores`) vs. PGD IRPF 2026 (`20.602` bases) | **0 divergências** (`20.602/20.602`) |
| Declaração completa (104 casos × 10 campos = 1.040 linhas) — Rust (`trunc`) vs. PGD oficial | **104/104 strict**, **104/104 lenient**, **1.040/1.040 linhas** |
| RRA exclusivo na fonte (`imposto_rra_exclusivo`, 7 casos com RRA tributável) — Rust vs. PGD oficial | **7/7 exatos ao centavo** |
| Sensibilidade `HALF_EVEN` (ABNT NBR 5891) vs. PGD oficial (`trunc`) | **77/104 casos** diferem em 1 centavo (`27/104` strict, `104/104` lenient) |

As divergências legais/aritméticas encontradas no gabarito e nas tabelas estão documentadas separadamente do placar em [`celulas-discutiveis.md`](celulas-discutiveis.md).

## Como reproduzir em um comando

Pré-requisitos: `cargo` (Rust), `python3` (biblioteca padrão) e JDK ≥ 17 (`javac`/`java`). O binário Lean (`irpf_vetores`) é opcional e conferido automaticamente se compilado.

```sh
# 1. Compilar o motor Rust (e, opcionalmente, o binário Lean irpf_vetores)
cargo build --release --locked --manifest-path scripts/formal/irpf/Cargo.toml
(cd scripts/formal/lean && lake build irpf_vetores)

# 2. Um comando: baixa IRPF2026-1.5.zip fora do repo, confere SHA-256, roda PGD headless + Rust + Lean
python3 benchmark/irpf/executar.py --conferir

# Ou, sem baixar/subir Java, apenas validar artefatos versionados + motor Rust:
python3 benchmark/irpf/executar.py --validar-artefatos
```

## Harness de LLMs ([`rodar_llm.py`](rodar_llm.py))

Nenhuma resposta de LLM está pré-preenchida ou inventada neste repositório. O script suporta três variantes compatíveis com endpoints `/v1/chat/completions`:

1. **`sem_ferramenta`**: envia o caso estruturado (JSON) e avalia o cálculo puro do modelo.
2. **`com_calculadora`**: envia o caso estruturado e expõe a ferramenta local `calcular_irpf_2025` (executada pelo binário Rust `scripts/formal/irpf/target/release/irpf caso -`).
3. **`so_informe`**: gera deterministicamente um Informe de Rendimentos + Recibos em texto (e PDF opcional via `--gerar-pdfs`), **sem entregar o JSON estruturado**, para medir extração de documento + cálculo (com ou sem `--com-ferramenta`).

```sh
python3 benchmark/irpf/rodar_llm.py --validar
python3 benchmark/irpf/rodar_llm.py --modo so_informe --modelo meu-modelo --limite 3 --dry-run
python3 benchmark/irpf/rodar_llm.py --modo so_informe --com-ferramenta --modelo meu-modelo \
  --endpoint http://127.0.0.1:11434/v1/chat/completions \
  --saida ~/.cache/ci-tmp/irpf-llm-so-informe.jsonl
```
