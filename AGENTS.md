# Regras para agentes neste repositório

Valem para qualquer agente (humano ou automático) que altere o acervo, o
verificador em `scripts/formal` ou a documentação.

## Números públicos

- Todo número publicado (README.md, README.en.md, ERROS.md, COBERTURA.md,
  scripts/formal/README.md) sai de contagem gerada em `results/counts.json`
  por `scripts/formal/exportar_erros.py`. Nos READMEs, o número fica entre
  marcadores `<!-- n:CHAVE -->valor<!-- /n -->`.
- Depois de mudar o acervo ou o dourado, rode
  `python3 scripts/formal/exportar_erros.py`. A CI roda `--conferir` e falha
  se algum número divergir.
- Não escreva número à mão. Se a contagem não existe, crie a contagem.

## O que é prova e o que não é

- Não chame de "prova formal" o que não é. Hoje só `condicao-impossivel` e
  `faixas-*` têm certificado (SMT-LIB gerado com Z3 e revalidado no cvc5).
- Os demais tipos são regex/parser + testes + conferência manual na fonte
  oficial (conjunto dourado). Diga isso por achado ou por tipo.
- Cada camada tem um trabalho só, sem redundância: o Rust varre e emite
  achados; o cvc5 revalida os certificados SMT; o Kani prova a aritmética de
  calendário e intervalos do núcleo; o Lean só entra quando prova algo que o
  Rust não prova (pilotos em `scripts/formal/EXPERIMENTOS.md`). Não adicione
  um teorema Lean que apenas recarimba um resultado do Rust.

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
  - varredura e `avaliar` com portão ok;
  - `revalidar_smt2.py` com cvc5;
  - piloto Lean e `lake build`, como em `.github/workflows/formal-lean.yml`;
  - scripts de `scripts/acervo/` e `scripts/formal/testes/`.
- Rode o ohmyrust gate em `scripts/formal`:
  `node ~/.cache/ohmyrust/skills/ohmyrust/scripts/gate.mjs --cwd scripts/formal --json`.
  Relate o resultado como ele sai; não declare aprovado o que saiu
  `degraded` ou `fail`.

## Repositório irmão

- [Licitei/precedentes](https://github.com/Licitei/precedentes): a contagem
  de lá é 94.871 IDs únicos, recontada e não somada entre fontes.
