# Leis brasileiras em Markdown

O art. 350, § 3º, I, da [Lei Complementar nº 214/2025](federal/br-federal-lei-complementar-2025-01-16-214.md), da reforma tributária, mandava o Comitê Gestor do IBS enviar uma metodologia ao Tribunal de Contas da União "até 31 de junho de 2026". Junho só tem 30 dias: a data não existe. O erro é da própria lei, não da nossa cópia: a data está assim no [texto oficial no Planalto](https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp214.htm), e o inciso foi revogado depois pela [Lei Complementar nº 227/2026](federal/br-federal-lei-complementar-2026-01-13-227.md) (art. 181, V, "l").

Um programa acha erros assim; uma pessoa confere cada um na fonte oficial. Hoje são <!-- n:erros_confirmados.registros -->706<!-- /n --> registros confirmados (<!-- n:erros_confirmados.unicos -->697<!-- /n --> casos únicos), cada um com link para a fonte e o trecho em [ERROS.md](ERROS.md).

**"Isso não é erro da conversão do PDF?"** Não nesses casos: cada erro foi conferido no texto oficial. Quando o defeito estava só na nossa cópia, o caso fica fora da lista (<!-- n:dourado.por_veredito.erro-de-captura -->43<!-- /n --> casos assim). A coluna "Origem" do [ERROS.md](ERROS.md) marca `lei` quando a fonte mostra que o erro está na publicação oficial (<!-- n:erros_confirmados.por_origem.lei -->212<!-- /n --> registros) e fica vazia quando a fonte não permite saber.

## O que tem aqui

Leis, decretos e outros atos copiados de fontes oficiais, em edições originais, históricas ou atualizadas (inclusive [federal/edicoes/](federal/edicoes/)): <!-- n:acervo.normas_total -->232.848<!-- /n --> normas, sendo <!-- n:acervo.normas_por_esfera.federal -->100.035<!-- /n --> [federais](federal/), <!-- n:acervo.normas_por_esfera.estaduais -->119.964<!-- /n --> [estaduais e distritais](estaduais/) e <!-- n:acervo.normas_por_esfera.municipais -->12.849<!-- /n --> [municipais](municipais/), de <!-- n:acervo.municipios_com_normas -->27<!-- /n --> municípios ([COBERTURA.md](COBERTURA.md)). A cobertura é parcial e ter o arquivo aqui não garante que o texto esteja completo nem em vigor: confira a fonte oficial. Seu município não está? [Abra uma issue](https://github.com/Licitei/leis/issues).

## O que o verificador procura

| Tipo | Exemplo | Confirmados |
|---|---|---:|
| `extenso-divergente` | "R$ 20,70 (sete reais e setenta centavos)" | <!-- n:erros_confirmados.por_tipo.extenso-divergente -->229<!-- /n --> |
| `citacao-data` | cita outro ato com a data errada | <!-- n:erros_confirmados.por_tipo.citacao-data -->170<!-- /n --> |
| `data-impossivel` | "31 de abril", "31 de junho" | <!-- n:erros_confirmados.por_tipo.data-impossivel -->153<!-- /n --> |
| `interna-inexistente` | remete a um inciso que a própria norma não tem | <!-- n:erros_confirmados.por_tipo.interna-inexistente -->68<!-- /n --> |
| `faixas-lacuna-fronteira` | "até R$ 5.000,00" e "de R$ 5.001,00 até R$ 20.000,00": R$ 5.000,50 fica sem faixa | <!-- n:erros_confirmados.por_tipo.faixas-lacuna-fronteira -->15<!-- /n --> |
| `interna-deslocada` | remete a um inciso que existe, mas em outro ponto do mesmo artigo | <!-- n:erros_confirmados.por_tipo.interna-deslocada -->14<!-- /n --> |
| `conflito-constitucional` | constituição estadual que ainda manda aposentar aos 70 anos | <!-- n:erros_confirmados.por_tipo.conflito-constitucional -->9<!-- /n --> |
| `remissao-nao-vigente` | remete a um dispositivo que já estava revogado | <!-- n:erros_confirmados.por_tipo.remissao-nao-vigente -->6<!-- /n --> |
| `condicao-impossivel` | condição que nenhum valor satisfaz: "superior a R$ 1.440.000,00 e igual ou inferior a R$ 13.000,00" | <!-- n:erros_confirmados.por_tipo.condicao-impossivel -->1<!-- /n --> |

## Como funciona

- A maior parte dos tipos é achada por expressões regulares e um parser da estrutura da norma, e cada caso listado em ERROS.md é confirmado à mão na fonte oficial ([taxa de acerto por tipo](ERROS.md#precisão-por-tipo-no-dourado)).
- Só `condicao-impossivel` e `faixas-*` têm certificado do solver cvc5: ele confere a conta emitida pelo programa, não a leitura do texto. O Kani prova só a aritmética de datas, algarismos romanos, valores em reais e intervalos.
- Lean é experimental, separado da detecção: prova propriedades de modelos escritos à mão de trechos de leis (Lei 14.133, LC 123/LC 238, EC 132/LC 214, LINDB/LC 95, CF/88 esferas) e gera cenários executáveis da transição 2026–2027 em [results/cenarios-reforma.json](results/cenarios-reforma.json). A fidelidade desses modelos à lei depende de revisão humana.
- Também experimental: o Aeneas traduz para Lean as funções puras que a varredura executa (calendário, validade de datas, vigência, decisão de intervalos de `faixas-*` e `condicao-impossivel` e prorrogação de prazo em fim de semana do art. 183 da Lei 14.133), e o Lean prova que, nas faixas de entrada declaradas, elas calculam o mesmo que os modelos escritos à mão. Isso cobre só essas funções, não a detecção dos erros.
- Detalhes, comandos e limites: [scripts/formal/README.md](scripts/formal/README.md); para refazer tudo do zero, com as versões das ferramentas: [scripts/formal/README.md#reproduzir-do-zero](scripts/formal/README.md#reproduzir-do-zero). Para recontar os números desta página: `python3 scripts/formal/exportar_erros.py --conferir`.

## Nível alegado

O inventário completo item a item nos **7 níveis canônicos de garantia** (`kernel-lean`, `kernel-lean+aeneas`, `cvc5`, `kani`, `conferido-na-fonte`, `teste` e `revisado-por-ia`) fica em [NIVEIS.md](NIVEIS.md), gerado mecanicamente por `scripts/formal/gerar_niveis.py`.

### O que é provado por máquina (Lean 4, Aeneas, Kani e `cvc5`)

| Camada | O que prova | Sobre qual objeto | Fronteira de confiança |
|---|---|---|---|
| **Lean 4** (`scripts/formal/lean/`) | Propriedades lógicas e aritméticas de regras e prazos (sem `sorry` nem `native_decide`), enunciados congelados conferidos por `lake comparator` (`Formal/Enunciados/`), checagem de contradições/prioridade/ida e volta e os cenários de [results/cenarios-reforma.json](results/cenarios-reforma.json) com replay assinado em [results/cenarios-reforma.replay.json](results/cenarios-reforma.replay.json) | Modelos escritos à mão de trechos da Lei 14.133, LC 123/LC 238, EC 132/LC 214/LC 227, LINDB/LC 95 e CF/88 (esferas) | Fidelidade do modelo à lei depende de revisão humana (`verificar_ponte_lean.py` checa só arquivos, linhas, números e âncoras contra `federal/`); não roda sobre o acervo nem detecta erros; confia no kernel do Lean 4 e no `leanchecker` |
| **Aeneas** (`scripts/formal/lean-aeneas/`) | Terminação sem pânico/overflow e equivalência funcional (`Refinamento.lean`) com os modelos Lean nas faixas de entrada declaradas | Apenas as funções puras de calendário, datas, vigência, intervalos e prazo do art. 183 em `scripts/formal/nucleo-legal/` | Não cobre parsers, regexes nem detecção de erros; depende da fidelidade dos modelos Lean à lei e confia em Charon, Aeneas, `rustc`, LLVM e Lean 4 |
| **Kani** (`scripts/formal/src/nucleo.rs`) | Ausência de pânico/overflow e propriedades funcionais da aritmética pura de datas, romanos (1–3999), reais, intervalos e divisão euclidiana nas faixas declaradas em cada harness | Apenas as funções aritméticas puras de `scripts/formal/src/nucleo.rs` e `scripts/formal/nucleo-legal/` | Não prova regexes, parser estrutural, leitura de frases nem classificação de confiança; confia em Kani/CBMC e no solver SAT |
| **`cvc5`** (`scripts/formal/revalidar_smt2.py`) | Insatisfatibilidade (`unsat`) em `condicao-impossivel` e satisfatibilidade com testemunha (`sat`) em `faixas-*` | A fórmula SMT-LIB 2 (`QF_LIA`) emitida pelo verificador Rust para cada achado desses dois tipos | Certifica só a fórmula emitida, não a extração por regex: se o texto foi lido errado, a fórmula certa é sobre o número errado; confia no `cvc5` |

### O que não é prova formal

- **Detecção no texto** (`interna-*`, `externa-inexistente`, `remissao-nao-vigente`, `data-impossivel`, `extenso-divergente`, `citacao-data`, `conflito-constitucional` e técnica legislativa em `src/tecnica.rs`): **não** é prova formal nem tem certificado. Depende de expressões regulares e parser estrutural da norma em Rust, cobertos por testes automatizados (inclusive mutação e fixtures de PL) e **conferência individual na fonte oficial** nos registros do conjunto dourado ([ERROS.md](ERROS.md)).
- **Revisão por IA (`revisado-por-ia`)**: descrita em [REVISAO.md](REVISAO.md), exige duas leituras cegas independentes com validação contra textos oficiais; **não** é prova formal e **não** é revisão humana nem revisão jurídica.
- **Benchmark diferencial e divulgação**: o roteiro local de comparação 2026–2028 fica em [benchmark/README.md](benchmark/README.md) (concordâncias não auditadas; nenhuma nota agregada publicada aqui), e a política de relato responsável de achados fica em [DIVULGACAO.md](DIVULGACAO.md).
- **Fora de qualquer prova formal**: conversão das normas originais para Markdown, atribuição de confiança (`alta`/`media`/`baixa`) e curadoria manual do conjunto dourado.

## Projetos parecidos e créditos

- [Lexifina](https://github.com/lexifina) ([lean-us-law](https://github.com/lexifina/lean-us-law), [lean-brazil-law](https://github.com/lexifina/lean-brazil-law)): leis em vigor em Lean 4; inspirou o formato.
- [Catala](https://catala-lang.org): linguagem para escrever lei como programa.
- [OpenFisca](https://openfisca.org): motor para modelar regras tributárias e de benefícios.
- [lean-brazilian-civil-code](https://github.com/renoirvieir4/lean-brazilian-civil-code) e [lean-brazilian-criminal-code](https://github.com/renoirvieir4/lean-brazilian-criminal-code): Código Civil e Código Penal em Lean 4.
- [br-tax-lean](https://github.com/kalbornoz-vibe/br-tax-lean): reforma tributária (LC 214/2025) em Lean 4.
- Decisões do STF ligadas às normas daqui: [Licitei/precedentes](https://github.com/Licitei/precedentes) ([método](scripts/acervo/PRECEDENTES.md)). English: [README.en.md](README.en.md).

## Licença

Código e organização sob [MIT](LICENSE). Os textos normativos são atos oficiais, sem proteção de direito autoral (Lei 9.610/1998, art. 8º, IV).
