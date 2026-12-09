# Cruzamento com o Licitei/precedentes

`scripts/acervo/cruzar_precedentes.py` liga ADI, ADC, ADPF e súmulas vinculantes do STF, publicadas em [Licitei/precedentes](https://github.com/Licitei/precedentes), às normas deste acervo (`federal/`, `estaduais/`, `municipais/`). Usa só a biblioteca padrão do Python.

```sh
git clone --depth 1 https://github.com/Licitei/precedentes ../precedentes
python3 scripts/acervo/cruzar_precedentes.py --precedentes ../precedentes --doc      # grava em results/ e na tabela abaixo
python3 -m unittest discover -s scripts/acervo -p 'test_*.py'                       # testes (fixtures pequenos)
```

O cruzamento completo depende do checkout do outro repo (cerca de 96 mil arquivos), então fica fora da CI. A CI (`acervo-texto.yml`) roda só os testes.

## O que é ligação

Este é um cruzamento por regex com conferência na fonte. Não é prova formal e não tem certificado.

- **ADI, ADC e ADPF.** A ficha do STF traz, em "Ato impugnado", o índice de legislação do tribunal, por exemplo `LEG-EST LEI-011634 ANO-2010 ART-00005 LEI ORDINÁRIA, BA`. Uma entrada do índice só vira ligação quando as três condições abaixo valem juntas:
  1. o tipo tem equivalente no acervo: lei, lei complementar, decreto, decreto-lei, medida provisória, emenda constitucional, lei delegada, decreto legislativo, constituição estadual ou lei orgânica municipal;
  2. o texto da Decisão ou da Ementa cita a norma por tipo e número;
  3. tipo, número, ano e UF (ou município) resolvem para exatamente um arquivo do acervo.

  CF e ADCT federais aparecem no índice como parâmetro de controle e ficam fora. Norma estadual sem UF no índice, ou com UF ambígua, fica sem ligação.
- **Súmula vinculante.** Não tem índice. Só liga uma citação com ano explícito ("Lei nº 9.868/1999"), lida como federal, e só quando o texto não fala de norma estadual, distrital ou municipal.
- **Identidade da norma no acervo.** Vem do nome do arquivo (`br-federal-lei-1993-06-21-8666.md`), do frontmatter (`norma_tipo`, `norma_numero`, `norma_data`) ou do título nas seis primeiras linhas ("LEI Nº 8.964, DE 23 DE NOVEMBRO DE 1994"). Pastas `edicoes/` e `anexos/` ficam fora. Quando dois arquivos têm a mesma identidade, a ligação é ambígua. Ela não é gravada e entra em `ambiguas` no resumo. Exemplo: reedições de medida provisória com o mesmo número no mesmo ano.
- **Dispositivo.** Só sai quando o artigo vem junto da citação ("art. 5º da Lei nº ...", "Lei nº ..., art. 5º") e, havendo índice, também está no índice. Sem isso, a ligação vale para a norma inteira e `dispositivo` fica vazio.

## Saídas

| Arquivo | Conteúdo |
|---|---|
| `results/precedentes-normas.jsonl` | Uma linha por ligação: `classe`, `numero`, `resultado` (extraído da Decisão: procedente, parcialmente procedente, improcedente, não conhecida, prejudicada, cautelar...; `misto: ...` quando há mais de um), `norma` (esfera, tipo, número, ano, UF ou código IBGE), `norma_arquivo`, `dispositivo`, `trecho` da decisão, `precedente_path`, `precedente_fonte_url`, `origem`. |
| `results/dispositivos-sem-marca.csv` | Dispositivos que uma ADI procedente ou parcialmente procedente declarou inconstitucionais e cujo texto no acervo não tem marca. Conta como marca: ADI/ADIN/ADC/ADPF, "inconstitucional", "execução suspensa", "Vide ADI ...". |
| `results/precedentes-normas-resumo.json` | Contagens por classe, revisão do precedentes usada e lista das ligações ambíguas com os candidatos. |

O CSV pede mais do que a ligação. A norma precisa ser o objeto de "declarar a inconstitucionalidade" na seção Decisão, na mesma frase. Não pode haver voto vencido ("após os votos", "julgavam", "que declarava") nem norma acessória no meio ("redação dada pelo", "nos termos", "à luz", "previsto"...). O texto do acervo é conferido no bloco do artigo: da linha que começa com "Art. N" até o próximo artigo. A marca específica da própria ação, como "ADI nº 6811", vale em qualquer ponto do arquivo. A "norma inteira" só entra quando o julgamento é procedente sem ressalva e o objeto declarado é a norma, não um artigo ou uma expressão. A coluna `bloco_menciona_revogacao` avisa quando o artigo aparece riscado ou revogado no acervo.

## Limites conhecidos

- O CSV não lê o conteúdo do que foi declarado. Se o acervo já traz uma redação posterior sem o trecho declarado, o item continua listado (veja a amostra).
- "Parcialmente procedente" e "expressão constante do art. X" entram no CSV como `art. X`. O parágrafo ou a expressão está no `trecho_decisao`.
- Lei orgânica municipal é ligada pelo nome do município, lido nas próprias leis orgânicas do acervo. Município sem lei orgânica no acervo fica sem ligação.

## Contagens

A tabela abaixo é regravada por `cruzar_precedentes.py` a partir de `results/precedentes-normas-resumo.json`, e a CI (`--conferir-doc`) falha se divergir. Não copie esses números para outro lugar: rode o script de novo.

<!-- contagens:inicio -->
Gerado de `results/precedentes-normas-resumo.json` (precedentes em `d97492221e5f84ff8337e2f25b2195e81ed0b81b`).

| contagem | ADC | ADI | ADPF | SV |
|---|---|---|---|---|
| arquivos (sem README) | 52 | 4581 | 530 | 62 |
| com índice de legislação | 48 | 4439 | 483 | 0 |
| ligações a norma (resolvidas) | 50 | 2568 | 320 | 12 |
| ligações com dispositivo | 25 | 1260 | 191 | 10 |
| linhas no JSONL (uma por dispositivo) | 85 | 2975 | 361 | 13 |
| ambíguas (não ligadas) | 1 | 42 | 0 | 0 |
| fora do acervo | 22 | 3344 | 144 | 3 |
| no índice, mas não citada no texto | 384 | 12537 | 2087 | 0 |
| UF ausente ou ambígua no índice | 0 | 252 | 7 | 0 |
| dispositivos sem marca | 0 | 39 | 0 | 0 |
<!-- contagens:fim -->

## Amostra conferida no portal do STF

Em 09/12/2026, 20 linhas do CSV foram sorteadas com `random.seed(20261209)` e conferidas uma a uma em `portal.stf.jus.br/processos/detalhe.asp?incidente=...`, aba Decisões, e no texto do acervo. O sorteio foi feito sobre a versão do CSV com 37 linhas. Depois, duas correções de leitura ("procedente, em parte" e listas como "arts. 18, § 5º, 19") acrescentaram 5016/art. 19 e 7042/art. 3, que não foram conferidas.

A conferência achou um defeito do script, já corrigido e coberto por teste. Na ADI 6811, a marca existia na Constituição de PE, mas uma linha quebrada que começa com "art. 37" partia o bloco do artigo, e "ADI\nnº 6811" não casava. Com a correção, o item saiu do CSV.

Resultado: **18 de 20 se sustentam**. O STF declarou a inconstitucionalidade e o texto vigente no acervo não tem marca.

| ADI | incidente | norma no acervo | dispositivo | conferido |
|---|---|---|---|---|
| 2994 | 2168319 | `estaduais/BA/br-ba-norma-109469.md` (Lei 8.264/2002) | norma inteira | se sustenta |
| 4659 | 4145190 | `estaduais/AL/br-al-constituicao-1989.md` | art. 95, § 7º (EC 35/2009) | se sustenta |
| 4759 | 4225313 | `estaduais/BA/br-ba-norma-121636.md` (Lei 11.634/2010) | art. 5º | se sustenta |
| 479 | 1516986 | `estaduais/AM/br-am-constituicao-1989.md` | art. 12 (nomes de localidades) | **não se sustenta**: os nomes declarados não estão no texto do acervo |
| 5016 | 4437509 | `estaduais/BA/br-ba-norma-121984.md` (Lei 11.612/2009) | art. 18, § 5º (redação da Lei 12.377/2011) | **não se sustenta**: o § 5º vigente no acervo tem outro texto, e a redação declarada aparece só como "Redação anterior" |
| 5346 | 4806560 | `estaduais/BA/br-ba-norma-128801.md` (Lei 13.219/2014) | art. 1º, "de forma vitalícia" | se sustenta |
| 5776 | 5260000 | `estaduais/BA/br-ba-norma-119405.md` (Lei 6.677/1994) | art. 13, par. único, a | se sustenta |
| 6085 | 5644873 | `federal/br-federal-lei-2018-08-24-13714.md` | art. 2º (sem pronúncia de nulidade) | se sustenta; a marca também caberia no art. 19 da Lei 8.742/1993, que o art. 2º altera |
| 6595 | 6051995 | `federal/br-federal-lei-2019-12-26-13967.md` | norma inteira | se sustenta |
| 6643 | 6076457 | `estaduais/MS/br-ms-constituicao-1989.md` | art. 64, § 2º, III (expressão) | se sustenta |
| 6843 | 6172074 | `estaduais/AP/br-ap-constituicao-1991.md` | art. 42, XI | se sustenta |
| 6899 | 6201824 | `estaduais/MA/br-ma-constituicao-1989.md` | art. 212 (expressão) | se sustenta |
| 7023 | 6294239 | `estaduais/RJ/br-rj-contlei-nsf-dfcc0aced9e4e64e03258782005e47a4.md` (Lei 9.444/2021) | norma inteira | se sustenta |
| 7082 | 6356890 | `estaduais/BA/br-ba-norma-141220.md` (Lei 14.460/2022) | norma inteira | se sustenta |
| 7085 | 6356920 | `estaduais/RN/br-rn-constituicao-1989.md` | art. 61, § 2º | se sustenta |
| 7249 | 6501413 | `estaduais/MT/br-mt-constituicao-1989.md` | art. 32, II (expressão) | se sustenta |
| 7497 | 6776538 | `estaduais/MT/br-mt-constituicao-1989.md` | art. 221, § 2º | se sustenta |
| 751 | 1540649 | `estaduais/GO/br-go-constituicao-1989.md` | art. 95, I | se sustenta |
| 7722 | 7049257 | `estaduais/GO/br-go-norma-108238.md` (Lei 22.474/2023) | art. 1º, I | se sustenta |
| 7754 | 7101614 | `estaduais/RJ/br-rj-contlei-nsf-8314925484048b9f03258b8f005c025f.md` (Lei 10.489/2024) | norma inteira | se sustenta |

A conferência não corrigiu nada no acervo. Para marcar um desses dispositivos, siga o fluxo de erros do repositório: fonte, evidência e quem introduziu, quando a fonte trouxer.
