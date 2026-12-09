# Leis brasileiras em Markdown

Acervo público da [Licitei](https://www.licitei.com.br) com legislação brasileira em Markdown, organizado por esfera:

- [Federal](federal/), incluindo edições alternativas em [federal/edicoes/](federal/edicoes/).
- [Estadual e distrital](estaduais/), por unidade federativa.
- [Municipal](municipais/), por código IBGE do município.

Os textos são obtidos de fontes oficiais e podem representar edições originais, históricas ou atualizadas, conforme a fonte e o registro de cada arquivo. A cobertura é parcial; há peças e anexos pendentes e reproduções em fac-símile ainda sem transcrição integral. A presença de um documento não certifica sua integralidade nem sua vigência. Consulte a fonte oficial, as alterações e eventuais revogações para cada uso.

English summary: [README.en.md](README.en.md). Decisões e precedentes do STF e de outros tribunais estão no repositório irmão [Licitei/precedentes](https://github.com/Licitei/precedentes); o cruzamento das ADI, ADC, ADPF e súmulas vinculantes com as normas deste acervo, com método e limites, está em [scripts/acervo/PRECEDENTES.md](scripts/acervo/PRECEDENTES.md).

Pendências e contribuições são acompanhadas nas [issues](https://github.com/Licitei/leis/issues). O [registro histórico de peças pendentes](https://github.com/Licitei/leis/issues/83#issuecomment-6691992396) deve ser conferido caso a caso.

## Números

Contagens geradas por [`scripts/formal/exportar_erros.py`](scripts/formal/exportar_erros.py) em [`results/counts.json`](results/counts.json); a CI falha se um número desta página divergir da contagem.

- Normas no acervo: <!-- n:acervo.normas_total -->232.848<!-- /n --> (<!-- n:acervo.normas_por_esfera.federal -->100.035<!-- /n --> federais, <!-- n:acervo.normas_por_esfera.estaduais -->119.964<!-- /n --> estaduais e distritais, <!-- n:acervo.normas_por_esfera.municipais -->12.849<!-- /n --> municipais em <!-- n:acervo.municipios_com_normas -->27<!-- /n --> municípios). Detalhe por UF e ano em [COBERTURA.md](COBERTURA.md).
- Erros confirmados na fonte oficial: <!-- n:erros_confirmados.registros -->621<!-- /n --> registros (<!-- n:erros_confirmados.unicos -->612<!-- /n --> casos únicos), listados com fonte e evidência em [ERROS.md](ERROS.md) e [`results/erros-confirmados.csv`](results/erros-confirmados.csv).

| Tipo de erro confirmado | O que é | Registros |
|---|---|---:|
| `extenso-divergente` | algarismos que divergem do valor por extenso | <!-- n:erros_confirmados.por_tipo.extenso-divergente -->202<!-- /n --> |
| `citacao-data` | citação de ato com data errada | <!-- n:erros_confirmados.por_tipo.citacao-data -->170<!-- /n --> |
| `data-impossivel` | data que não existe no calendário | <!-- n:erros_confirmados.por_tipo.data-impossivel -->139<!-- /n --> |
| `interna-inexistente` | remissão a dispositivo inexistente da própria norma | <!-- n:erros_confirmados.por_tipo.interna-inexistente -->68<!-- /n --> |
| `faixas-lacuna-fronteira` | faixas de valores com lacuna na fronteira | <!-- n:erros_confirmados.por_tipo.faixas-lacuna-fronteira -->15<!-- /n --> |
| `interna-deslocada` | remissão ao dispositivo errado do mesmo artigo | <!-- n:erros_confirmados.por_tipo.interna-deslocada -->14<!-- /n --> |
| `conflito-constitucional` | regra que contraria a CF emendada (âncoras em [CONSTITUICAO.md](scripts/formal/CONSTITUICAO.md)) | <!-- n:erros_confirmados.por_tipo.conflito-constitucional -->9<!-- /n --> |
| `remissao-nao-vigente` | remissão a dispositivo de outra norma já revogado na data | <!-- n:erros_confirmados.por_tipo.remissao-nao-vigente -->3<!-- /n --> |
| `condicao-impossivel` | condição que nenhum valor satisfaz | <!-- n:erros_confirmados.por_tipo.condicao-impossivel -->1<!-- /n --> |

A precisão por tipo no conjunto revisado está em [ERROS.md](ERROS.md#precisão-por-tipo-no-dourado).

## Verificação formal

O [verificador](scripts/formal/) organiza-se em quatro camadas sem sobreposição, cada uma com escopo explícito (detalhes em [scripts/formal/README.md](scripts/formal/README.md)):

- **Rust (`scripts/formal/src/`):** varre o acervo por regex/parser e emite fórmulas SMT-LIB 2 (`QF_LIA`) para `condicao-impossivel` e `faixas-*`; os demais tipos (remissões, citações, datas, extenso, conflito constitucional e técnica legislativa) não têm certificado e são sustentados por testes e conferência manual na fonte oficial.
- **`cvc5` (`revalidar_smt2.py`):** único solver SMT; certifica apenas `unsat`/`sat` na fórmula `QF_LIA` emitida para `condicao-impossivel` e `faixas-*` (não prova a extração do texto).
- **Kani (`src/nucleo.rs`):** prova apenas a aritmética pura de datas, romanos, reais e intervalos; não prova regexes nem parsers.
- **Lean 4 (`scripts/formal/lean/`, experimental em [EXPERIMENTOS.md](scripts/formal/EXPERIMENTOS.md)):** fora da varredura; prova apenas consequências semânticas de modelos escritos à mão (Lei 14.133, art. 182, LC 123/LC 238, EC 132/LC 214 e LINDB/LC 95), com trava de ponte para coordenadas e valores contra `federal/`.

## Checagem de texto

[`scripts/acervo/conferir_caracteres.py`](scripts/acervo/conferir_caracteres.py) falha se algum `.md` em `federal/`, `estaduais/` ou `municipais/` tiver caractere de controle fora de `\t`, `\n` e `\r` (form feed do `pdftotext`, lixo de PDFs sem camada de texto, controles C1 U+0080–U+009F deixados por cp1252 mal convertido). Roda no workflow [`acervo-texto.yml`](.github/workflows/acervo-texto.yml); `--testar` roda os casos embutidos.

## Licença

Código e organização do acervo sob [MIT](LICENSE). Os textos normativos são atos oficiais, sem proteção de direito autoral (Lei 9.610/1998, art. 8º, IV).
