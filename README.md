# Leis brasileiras em Markdown

Acervo público da [Licitei](https://www.licitei.com.br) com legislação brasileira em Markdown, organizado por esfera:

- [Federal](federal/), incluindo edições alternativas em [federal/edicoes/](federal/edicoes/).
- [Estadual e distrital](estaduais/), por unidade federativa.
- [Municipal](municipais/), por código IBGE do município.

Os textos são obtidos de fontes oficiais e podem representar edições originais, históricas ou atualizadas, conforme a fonte e o registro de cada arquivo. A cobertura é parcial; há peças e anexos pendentes e reproduções em fac-símile ainda sem transcrição integral. A presença de um documento não certifica sua integralidade nem sua vigência. Consulte a fonte oficial, as alterações e eventuais revogações para cada uso.

Pendências e contribuições são acompanhadas nas [issues](https://github.com/Licitei/leis/issues). O [registro histórico de peças pendentes](https://github.com/Licitei/leis/issues/83#issuecomment-6691992396) deve ser conferido caso a caso.

## Verificação formal

O [verificador formal](scripts/formal/) confere estrutura, remissões, condições numéricas, datas e técnica legislativa do acervo, com certificados SMT-LIB e Lean 4 conferidos por kernel. Uso, regras de contagem de prazos e limites do modelo estão no [README da ferramenta](scripts/formal/README.md).

## Checagem de texto

[`scripts/acervo/conferir_caracteres.py`](scripts/acervo/conferir_caracteres.py) falha se algum `.md` em `federal/`, `estaduais/` ou `municipais/` tiver caractere de controle fora de `\t`, `\n` e `\r` (form feed do `pdftotext`, lixo de PDFs sem camada de texto). Roda no workflow [`acervo-texto.yml`](.github/workflows/acervo-texto.yml); `--testar` roda os casos embutidos.

## Licença

Código e organização do acervo sob [MIT](LICENSE). Os textos normativos são atos oficiais, sem proteção de direito autoral (Lei 9.610/1998, art. 8º, IV).
