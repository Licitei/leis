# Conflito com a Constituição Federal emendada

O achado `conflito-constitucional` aponta texto de norma estadual ou municipal
que ainda traz uma redação que a Constituição Federal emendada, ou o STF ao
interpretá-la, tornou incompatível. Ele não prova o conflito: é uma expressão
regular estreita sobre a cópia local, seguida de conferência manual na fonte
oficial da norma local. A confiança nunca passa de `media`.

Código: [`src/constituicao.rs`](src/constituicao.rs). Âncoras:
[`dados/ancoras-constitucionais.json`](dados/ancoras-constitucionais.json),
embutidas no binário na compilação.

## Âncoras

Cada âncora registra a fonte, o dispositivo da CF, o texto antigo e o novo, a
data em que a mudança passou a valer e o trecho literal do ato. Todas foram
conferidas no Planalto (texto da EC e `constituicao.htm`, que mantém as
redações originais) ou no portal do STF, e no texto da EC no acervo `federal/`.

| Âncora | Base | Dispositivo | O que mudou |
|---|---|---|---|
| `aposentadoria-compulsoria-75` | EC 88/2015 c/c LC 152/2015 | CF, art. 40, § 1º, II | 70 anos → 70 ou 75 "na forma de lei complementar"; a LC 152 (DOU 4.12.2015) fixou 75 para servidores de todos os entes |
| `estabilidade-tres-anos` | EC 19/1998 | CF, art. 41 | estabilidade após dois → três anos de efetivo exercício |
| `imunidade-processual-deputado-estadual` | EC 35/2001 | CF, art. 53, §§ 1º e 3º, c/c art. 27, § 1º | fim da "prévia licença" da Casa para processar parlamentar; vale para deputado estadual pelo art. 27, § 1º |
| `autorizacao-previa-processo-governador` | STF, ADIs 4.764, 4.797, 4.798 e 5.540 (maio de 2017) | interpretação do STF; nenhuma EC | não há necessidade de autorização da Assembleia para ação penal contra governador por crime comum |
| `reeleicao-chefe-executivo` | EC 16/1997 | CF, art. 14, § 5º | inelegibilidade no período subsequente → uma reeleição permitida |

Duas ressalvas de base:

- A EC 88 não fixou 75 anos para todos. Ela remeteu à lei complementar e
  aplicou 75 anos de imediato só a ministros do STF, dos tribunais superiores e
  do TCU (ADCT, art. 100). Quem estendeu aos demais foi a LC 152/2015. Por isso
  a âncora usa a data da LC.
- A EC 35/2001 alterou só o art. 53 (deputados federais e senadores). Ela não
  trata de governador. A regra sobre governador vem das decisões do STF de 3 e
  4 de maio de 2017: a ADI 5.540 deu interpretação conforme à Constituição de
  Minas para dizer que "não há necessidade de autorização prévia da Assembleia
  Legislativa para o recebimento de denúncia e instauração de ação penal contra
  Governador de Estado, por crime comum"; as ADIs 4.764 (AC), 4.797 (MT) e
  4.798 (PI) declararam inconstitucional a admissão por dois terços nessas
  constituições. O portal do STF trunca o texto da tese fixada; só o começo
  ("É vedado às unidades federativas instituírem normas que condicionem a
  insta[uração...]") foi conferido.

## Padrões

Todos operam sobre o texto em minúsculas e sem acento, numa janela da linha
anterior à linha seguinte mais uma, para pegar texto quebrado em colunas. O
achado precisa começar na própria linha.

| Âncora | Procura | Fica de fora |
|---|---|---|
| aposentadoria | "compulsoriamente[, com proventos …,] aos setenta / 70 (setenta) anos" | menção a 75 anos ou "setenta e cinco" perto |
| estabilidade | "são estáveis / estabilidade … após dois anos de efetivo exercício" e a ordem inversa | transição do art. 28 da EC 19 ("é assegurado", "atuais servidores"), vitaliciedade, três anos perto |
| deputado estadual | "deputados … nem processados [criminalmente] sem [prévia] licença/autorização da Assembleia/Casa" | vereador; "sustar" perto |
| governador | "admitida a acusação contra o Governador … por dois terços / maioria absoluta" ou "O Governador, admitida a acusação pelo voto de dois terços" | trecho sem "infrações penais comuns" ou "crime comum" logo depois: a admissão por crime de responsabilidade não foi alcançada |
| reeleição | "vedada a reeleição" ou "inelegíveis para os mesmos cargos, no período subsequente" | frase cujo sujeito não é governador ou prefeito, ou que fala de presidente, Mesa, vereador, tribunal, conselho e similares |

Exclusões comuns a todos:

- linha riscada (`~~`, `<s>`, `<del>`), linha de redação citada, dispositivo
  revogado ou vetado na estrutura;
- trecho dentro de aspas abertas antes dele (redação original ou texto da CF
  transcrito);
- "redação original/anterior", "texto original", "revogad", "suprimid" ou
  "vigência encerrada" a até 160 caracteres antes ou 260 depois;
- emenda constitucional estadual (o texto vive na constituição consolidada) e
  constituição anterior a 5.10.1988.

## Confiança

- `media`: constituição ou lei orgânica (ou, na aposentadoria, qualquer norma)
  posterior à CF/88, sem anotação e sem a redação nova em outro ponto.
- `baixa`: a fonte anota ADI, STF, inconstitucionalidade ou incompatibilidade
  no mesmo dispositivo (`anotado: true`); a norma traz a redação nova em outro
  ponto (na aposentadoria, também "compulsoriamente, nos termos da Constituição
  Federal"), o que costuma indicar redação anterior não riscada; norma anterior à
  CF/88; lei ordinária nas âncoras que não sejam de aposentadoria.

O `detalhe` diz se a norma é anterior à mudança e não foi adaptada, ou se é
posterior e repete a redação antiga. Para constituições e leis orgânicas sem
metadados, o ano vem do nome do arquivo. O avaliador trata `media` como teto do
tipo.

## Casos conferidos

Os casos conferidos na fonte oficial estão no dourado
(`avaliacao/verificados.jsonl`, tipo `conflito-constitucional`); os confirmados
aparecem em [`ERROS.md`](../../ERROS.md) com fonte e trecho.

Não entraram no dourado, por falta de fonte oficial atualizada ou de certeza
sobre a vigência: Constituição de MS (o PDF da ALEMS no acervo é o texto de
1989, sem emendas), Constituição do AP (cópia de repositório federal, não da
Assembleia), LC mineira 38/1995 (o portal da ALMG mostra o artigo, mas a
vigência diante da LC 59/2001 não foi resolvida) e o art. 68 da Constituição
de MT, que a própria ALMT anota como declarado inconstitucional na ADI 4.797.

## O que fica de fora

- Texto quebrado de forma que o começo do padrão caia em outra linha, ou com a
  frase partida por colunas misturadas: perdido.
- Duração do estágio probatório sem menção a estabilidade.
- Suspensão do governador "se recebida a denúncia" pelo STJ, também derrubada
  por arrastamento nas ADIs de 2017.
- Permissão de mais de uma reeleição consecutiva.
- Vigência da norma inteira: o acervo não certifica vigência, e uma lei antiga
  pode ter sido revogada sem que a cópia local diga.
