# Política de divulgação responsável

Este documento define quando e como o projeto publica ou comunica achados do verificador ([`scripts/formal`](scripts/formal/README.md)) e do `lint-pl` sobre normas e projetos de lei.

## Classificação em duas faixas

### 1. Erros materiais ou de redação em norma já publicada

Abrange defeitos objetivos em atos oficiais já publicados — por exemplo, data impossível no calendário, divergência entre algarismo e valor por extenso, remissão a dispositivo inexistente ou revogado e erro de citação de data de outro ato.

- **Publicação imediata:** após conferência manual na fonte oficial, o registro é publicado em [`ERROS.md`](ERROS.md) (gerado a partir de [`scripts/formal/avaliacao/verificados.jsonl`](scripts/formal/avaliacao/verificados.jsonl)) com `fonte_url` e trecho literal (`evidencia`).
- **Fundamento:** transparência pública sobre atos oficiais que já são públicos.

### 2. Lacunas exploráveis, brechas normativas e Projetos de Lei (PL) em tramitação

Abrange lacunas exploráveis ou brechas normativas em normas vigentes e qualquer achado obtido sobre Projetos de Lei (PL) em tramitação.

- **Notificação prévia e privada:** antes de qualquer publicação pública, o achado é comunicado em caráter privado ao órgão competente (casa legislativa, consultoria legislativa, ministério, secretaria, procuradoria ou relatoria do PL).
- **Prazo de resposta e correção:** aguarda-se prazo razoável de resposta e correção — por padrão, **30 dias úteis** a partir do envio, extensível enquanto o órgão estiver atuando na correção, ou até a deliberação ou retificação oficial do texto.
- **Demonstrações do `lint-pl`:** demonstrações públicas do `lint-pl` usam apenas projetos fictícios sobre leis já publicadas, salvo autorização expressa ou divulgação coordenada com o órgão responsável.

## Padrão de evidência

Antes de notificar privadamente ou publicar em [`ERROS.md`](ERROS.md), todo achado precisa reunir:

1. **Link oficial (`fonte_url`):** endereço da fonte oficial (Planalto, Câmara, Senado, Diário Oficial, assembleia legislativa ou portal municipal) conferido manualmente.
2. **Trecho literal (`evidencia`):** transcrição exata do trecho tal como publicado na fonte oficial, separando erro da norma de defeito da cópia local (`erro-de-captura`, que fica fora da lista de confirmados em [`ERROS.md`](ERROS.md)).
3. **Distinção de método:** indicação clara entre verificação mecânica por regex/parser (com testes e conferência manual) e certificado SMT (`cvc5` sobre fórmula SMT-LIB 2 `QF_LIA`, restrito a `condicao-impossivel` e `faixas-*`).
4. **Sem interpretação jurídica vinculante:** os achados apontam inconsistências objetivas de texto, número, data ou remissão, sem alegar interpretação jurídica vinculante nem declarar validade ou vigência oficial de norma.

## Canal de contato, correção e retratação

Órgãos públicos ou leitores podem reportar erro de captura na cópia local, informar retificação oficial posterior (por exemplo, errata no DOU ou diário oficial) ou contestar um registro abrindo uma [issue no repositório](https://github.com/Licitei/leis/issues).

- **Erro de captura:** constatado que a divergência existe apenas no Markdown local e não na fonte oficial, o caso passa para `erro-de-captura`, é removido da lista de confirmados em [`ERROS.md`](ERROS.md) e o arquivo local é corrigido.
- **Retificação oficial posterior:** publicada errata ou alteração oficial que corrija o dispositivo, o registro recebe a indicação correspondente (`corrigido_depois`) com a referência da fonte.
- **Contestação:** registros contestados com base na fonte oficial são reavaliados e, quando improcedentes, retirados da lista de confirmados.
