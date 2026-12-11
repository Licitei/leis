# Regras para agentes neste repositório

Valem para qualquer agente (humano ou automático) que altere o acervo, o
verificador em `scripts/formal` ou a documentação.

## Números públicos

- Todo número publicado (`README.md`, `README.en.md`, `ERROS.md`, `COBERTURA.md`,
  `scripts/formal/README.md`, `scripts/formal/avaliacao/README.md`) sai de
  contagem gerada em `results/counts.json` por `scripts/formal/exportar_erros.py`.
  Nos READMEs, o número fica entre marcadores `<!-- n:CHAVE -->valor<!-- /n -->`.
- Depois de mudar o acervo ou o dourado, rode
  `python3 scripts/formal/exportar_erros.py`; antes do merge,
  `--conferir` falha se algum número divergir.
- Não escreva número à mão. Se a contagem não existe, crie a contagem.

## O que é prova e o que não é (separação de camadas)

- Não chame de "prova formal" o que não é. Só `condicao-impossivel` e
  `faixas-*` têm certificado: fórmula SMT-LIB 2 `QF_LIA` emitida pelo Rust e
  validada no `cvc5` (certifica a fórmula emitida, não a leitura do texto).
- Os demais tipos são regex/parser + testes + conferência manual na fonte
  oficial (conjunto dourado). Diga isso explicitamente por achado ou por tipo.
- Uma camada, um trabalho; a descrição de cada uma fica só em
  [`scripts/formal/README.md`](scripts/formal/README.md#arquitetura-em-cinco-camadas).
  Não reintroduza Z3 nem teorema Lean que apenas recarimba resultado do Rust;
  Lean fica onde prova propriedade de modelo que Rust, `cvc5` e Kani não provam,
  com trava de ponte (`scripts/formal/verificar_ponte_lean.py`) contra `federal/`.
- O refinamento Aeneas (`scripts/formal/lean-aeneas/`) prova que o Rust de
  `scripts/formal/nucleo-legal/` calcula o mesmo que os modelos de `lean/`.
  Função nova de calendário ou vigência entra em `nucleo-legal` (só inteiros,
  `Option` e tuplas, sem `std`) com teorema de refinamento; não refaça em Lean
  o que o Kani já prova sobre o mesmo código. Mudou `nucleo-legal`, rode
  `gerar.py` e versione o `NucleoLegal.lean` regenerado.
- **Enunciados protegidos (`scripts/formal/lean/Formal/Enunciados/`):** os
  enunciados e definições dos 70 teoremas públicos dos cinco módulos jurídicos
  (`Lindb`, `Licitacoes`, `DispensaMEEPP`, `Esferas` e `ReformaTributaria`)
  ficam congelados em `Formal/Enunciados/` e são conferidos contra `Formal` por
  `lake comparator` (`scripts/formal/lean/comparator.json`, com
  `permitted_axioms = ["propext", "Quot.sound", "Classical.choice"]`, sem
  `sorry`), além de `lake env leanchecker --fresh Formal` e `lake check`.
  (As dependências compartilhadas `Formal/Nucleo.lean` e
  `Formal/Parametros14133.lean`, bem como `Formal/CenariosReforma.lean`, não são
  ainda congeladas separadamente em `Formal/Enunciados/` — ficam cobertas por
  `lean-aeneas/Refinamento.lean`, `verificar_ponte_lean.py` e
  `test_cenarios_reforma.py`.)
  **Regra permanente:** agentes mexem só nas provas; alterar um enunciado ou
  definição em `Formal/Enunciados/` (ou nas dependências compartilhadas dos
  enunciados) exige PR separado explicando a mudança em português + revisão do
  SWE 2.1.

## Erros confirmados e proveniência

- Todo registro `confirmado` em `scripts/formal/avaliacao/verificados.jsonl`
  precisa de `fonte_url` (fonte oficial) e `evidencia` (trecho da fonte).
- `introduzido_por` é obrigatório quando a fonte o informa ("Redação dada
  pela…", "Incluído pela…") e fica vazio quando não informa.
- Nunca invente proveniência, data, ato ou URL. Sem nota na fonte, o campo
  fica vazio. `scripts/formal/avaliacao/preencher_proveniencia.py` só deriva
  o que está escrito no próprio dispositivo.

## Antes do merge

- Suíte completa local (o GitHub Actions está desligado no repositório; os
  arquivos em `.github/workflows/` servem de roteiro):
  - `cargo test --release --locked` em `scripts/formal`;
  - varredura completa e `avaliar` com portão ok;
  - `revalidar_smt2.py` com `cvc5`;
  - `python3 scripts/formal/lean-aeneas/gerar.py --conferir` (binários `charon`/`aeneas` da revisão fixada em `lean-aeneas/lakefile.toml`) e `lake build` em `scripts/formal/lean-aeneas`, como em `.github/workflows/formal-aeneas.yml`;
  - `lake build`, `lake env leanchecker --fresh Formal`, `lake check` e `lake comparator` em `scripts/formal/lean`, `python3 scripts/formal/verificar_ponte_lean.py`, `python3 scripts/formal/testes/test_cenarios_reforma.py` e `python3 scripts/formal/replay_cenarios.py --conferir`, como em `.github/workflows/formal-lean.yml` (se alterar cenários em Lean, regenere o JSON com `(cd scripts/formal/lean && lake exe --quiet cenarios) > results/cenarios-reforma.json` e o manifesto com `python3 scripts/formal/replay_cenarios.py --gerar`);
  - scripts de `scripts/acervo/` (`conferir_caracteres.py --testar`, `conferir_provas.py --testar` e sem argumento, `conferir_transcricoes.py`, `python3 -m unittest discover -s scripts/acervo -p 'test_*.py'`, `cruzar_precedentes.py --conferir-doc`, `indice.py --conferir`) e `scripts/formal/testes/` (`conferir_docs.py`, `exportar_erros.py --conferir`, `python3 -m unittest discover -s scripts/formal/testes -p 'test_*.py'`, `preencher_proveniencia.py --conferir`, `pl/conferir.py`, `mutacao/conferir.py`).
- Rode `ohmyrust gate --cwd scripts/formal` (binário instalado via
  `cargo install ohmyrust`). Relate o resultado exatamente como ele sai; não
  declare aprovado o que saiu `degraded` ou `fail`.

## Repositório irmão

- [Licitei/precedentes](https://github.com/Licitei/precedentes): números de lá
  saem da contagem de lá (IDs únicos, recontados, nunca somados entre fontes);
  não copie para este repositório.
