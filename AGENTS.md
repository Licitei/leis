# Regras para agentes neste repositório

Valem para qualquer agente (humano ou automático) que altere o acervo, o
verificador em `scripts/formal` ou a documentação.

## Números públicos

- Todo número publicado (`README.md`, `README.en.md`, `ERROS.md`, `COBERTURA.md`,
  `scripts/formal/README.md`) sai de contagem gerada em `results/counts.json`
  por `scripts/formal/exportar_erros.py`. Nos READMEs, o número fica entre
  marcadores `<!-- n:CHAVE -->valor<!-- /n -->`.
- Depois de mudar o acervo ou o dourado, rode
  `python3 scripts/formal/exportar_erros.py`. A CI roda `--conferir` e falha
  se algum número divergir.
- Não escreva número à mão. Se a contagem não existe, crie a contagem.

## O que é prova e o que não é (separação de camadas)

- Não chame de "prova formal" o que não é. Só `condicao-impossivel` e
  `faixas-*` têm certificado (fórmula SMT-LIB 2 `QF_LIA` emitida diretamente
  pelo Rust e validada no `cvc5`).
- Os demais tipos são regex/parser + testes + conferência manual na fonte
  oficial (conjunto dourado). Diga isso explicitamente por achado ou por tipo.
- Cada camada tem um trabalho só, sem redundância:
  - **Rust (`scripts/formal/src/`):** varre o acervo em Markdown, detecta
    achados e emite diretamente fórmulas SMT-LIB 2 (`QF_LIA`) usando as
    funções puras de `src/nucleo.rs`, sem Z3.
  - **SMT / `cvc5` (`scripts/formal/revalidar_smt2.py`):** único solver SMT;
    certifica independentemente `condicao-impossivel` (`unsat`) e `faixas-*`
    (`sat` com testemunha).
  - **Kani (`scripts/formal/src/nucleo.rs`):** prova a aritmética pura de
    calendário, romanos, formatação em reais e intervalos. Não prova regexes,
    parsers nem leitura do texto legal.
  - **Lean 4 (`scripts/formal/lean/`, ver `scripts/formal/EXPERIMENTOS.md`):**
    fica exclusivamente onde prova propriedades semânticas normativas que Rust,
    `cvc5` e Kani não provam, com trava de ponte
    (`scripts/formal/verificar_ponte_lean.py`) contra `federal/`. Não adicione
    teorema Lean que apenas recarimba resultado do Rust.

## Erros confirmados e proveniência

- Todo registro `confirmado` em `scripts/formal/avaliacao/verificados.jsonl`
  precisa de `fonte_url` (fonte oficial) e `evidencia` (trecho da fonte).
- `introduzido_por` é obrigatório quando a fonte o informa ("Redação dada
  pela…", "Incluído pela…") e fica vazio quando não informa.
- Nunca invente proveniência, data, ato ou URL. Sem nota na fonte, o campo
  fica vazio. `scripts/formal/avaliacao/preencher_proveniencia.py` só deriva
  o que está escrito no próprio dispositivo.

## Antes do merge

- Suíte completa local (o GitHub Actions está desligado no repositório):
  - `cargo test --release --locked` em `scripts/formal`;
  - varredura completa e `avaliar` com portão ok;
  - `revalidar_smt2.py` com `cvc5`;
  - `lake build` em `scripts/formal/lean` e `python3 scripts/formal/verificar_ponte_lean.py`, como em `.github/workflows/formal-lean.yml`;
  - scripts de `scripts/acervo/` (`conferir_caracteres.py --testar`, `conferir_transcricoes.py`, `python3 -m unittest discover -s scripts/acervo -p 'test_*.py'`, `cruzar_precedentes.py --conferir-doc`) e `scripts/formal/testes/` (`conferir_docs.py`, `exportar_erros.py --conferir`, `preencher_proveniencia.py --conferir`, `pl/conferir.py`, `mutacao/conferir.py`).
- Rode `ohmyrust gate --cwd scripts/formal` (binário instalado via
  `cargo install ohmyrust`). Relate o resultado exatamente como ele sai; não
  declare aprovado o que saiu `degraded` ou `fail`.

## Repositório irmão

- [Licitei/precedentes](https://github.com/Licitei/precedentes): a contagem
  de lá é 94.871 IDs únicos, recontada e não somada entre fontes.
