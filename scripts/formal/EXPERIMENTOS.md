# Experimentos e pilotos do verificador formal

> **Experimental.** Nada nesta página faz parte do verificador principal descrito em
> [`README.md`](README.md). A varredura do acervo, os achados em JSONL, o conjunto
> dourado e a revalidação SMT com cvc5 não dependem de nenhum item daqui. Os
> pilotos abaixo servem para testar ideias e têm alcance limitado; cada seção diz
> o que prova e o que não prova.

Conteúdo:

1. [Provas Kani do núcleo puro (`src/nucleo.rs`)](#provas-kani-do-núcleo-puro-srcnucleors)
2. [O que foi removido por redundância](#o-que-foi-removido-por-redundância)
3. [Lean: semântica da Lei 14.133, Decretos do art. 182 e LC 123/LC 238](#arquitetura-semântica-em-camadas-nucleo-parametros14133-licitacoes-dispensameepp)
4. [Lean: reforma tributária, EC 132/2023 × LC 214/2025](#lean-reforma-tributária-ec-1322023--lc-2142025)

## Provas Kani do núcleo puro (`src/nucleo.rs`)

As funções provadas em `src/nucleo.rs` são as mesmas que a varredura usa para
validar datas, intervalos de vigência, algarismos romanos, formatação em reais
e condições/faixas (`src/condicoes.rs`). As provas cobrem só essa aritmética
pura — não dizem nada sobre regexes, parsers ou leitura do texto legal.

As provas rodam diretamente sem feature flag (após a remoção do Z3):

```sh
cargo kani --manifest-path scripts/formal/Cargo.toml
```

As provas cobrem, para todo valor do domínio declarado:

- conversão de data civil para dias desde 1970-01-01 e conversão inversa (algoritmo de Howard Hinnant);
- validade de datas do calendário gregoriano, inclusive bissextos, e continuidade na virada de mês e de ano;
- soma de meses (Lei 810/1949), vacatio em dias e intervalos semiabertos de vigência (`em_intervalo_half_open`);
- conjunção de limites (`mais_restritivo` / `satisfaz`), vacuidade (`intervalo_vazio`), interseção exata (`intervalo_intersecao`) e lacuna (`intervalo_buraco`) de intervalos inteiros 1D;
- conversão canônica de romanos (1 a 3999) e formatação em reais.

## O que foi removido por redundância

Para manter uma única responsabilidade por camada (Rust detecta, `cvc5`
certifica SMT-LIB 2, Kani prova `src/nucleo.rs` e Lean prova apenas semântica
normativa que nenhuma outra camada cobre), foram removidos os caminhos mortos
ou redundantes abaixo:

- **Z3 em `src/condicoes.rs` e feature `solver` em `Cargo.toml`:** o Rust já
  calculava intervalos 1D com `nucleo.rs` e o `cvc5` já validava o `.smt2`; o
  Z3 duplicava a mesma checagem linear só para serializar uma fórmula de 4
  linhas. Agora `src/condicoes.rs` decide via funções provadas pelo Kani em
  `src/nucleo.rs` e emite SMT-LIB 2 (`QF_LIA`) diretamente para o `cvc5`.
- **Recertificação Lean de remissões internas (`src/lean.rs`, subcomando
  `formal lean`, `Formal/Basico.lean`, `Formal.Exemplo` em `Formal.lean`):**
  100% das 1.287 remissões/quebras já eram descobertas pelo Rust
  (`remissao_interna`); o Lean apenas reconferia busca em lista sobre a tabela
  exportada.
- **Recertificação Lean de patches de PL (`exportar_lean` e flag `--lean` em
  `src/lint_pl.rs`, `Formal/PatchPL.lean`, `piloto_lean.py`):** o lint Rust já
  extraía instruções, pré-filtrava trechos de técnica legislativa e decidia os
  enunciados; o Lean apenas reaplicava IDs inteiros para confirmar o resultado
  do Rust.
- **Piloto `Formal/Constituicao.lean`:** 14 de 27 teoremas eram tautologias ou
  tabelas-verdade booleanas (`PropostaEmendaArt60Par4`, `18 < 21`, `Iff.rfl`),
  continha código morto (`saltoDiaUtilArt66`), duplicava primitivas de
  calendário de `Formal/Nucleo.lean` e não descobria nem refutava contradições
  no acervo.
- **Parte 3 do rascunho de `Formal/ReformaTributaria.lean` (#151):** cortados
  antes do merge os três teoremas que apenas recarimbavam achados do Rust já no
  dourado (`data-impossivel:146`, `interna-deslocada:91` via o extinto
  `Formal.Basico`, e `citacao-data:180` sobre lista constante conferida em
  Python). Ficaram apenas os cinco teoremas semânticos do cruzamento EC 132 ×
  LC 214.

### Estado atual dos módulos Lean

Todos os **69 teoremas declarados (666 `thmInfo` auditados)** restantes em
`scripts/formal/lean/` (conforme saída de `#auditar_axiomas`) são categoria **(a) semântica real**, sem `sorry`, sem
`native_decide` e sem importar saídas do Rust ou de LLM:

| Módulo | Teoremas declarados | `thmInfo` auditados | Axiomas | Papel exclusivo do Lean |
|---|---:|---:|---|---|
| `Formal/Auditoria.lean` | 0 | 0 | — | Metaprograma `#auditar_axiomas` (separa declarados de `thmInfo` gerados). |
| `Formal/Nucleo.lean` | 17 | 115 | `[propext, Classical.choice, Quot.sound]` | Calendário unificado, motor Nível 2 com conflito explícito, políticas Nível 3 e relógio bitemporal de 3 ponteiros. |
| `Formal/Parametros14133.lean` | 6 | 81 | `[propext, Quot.sound]` | Cadeia bitemporal oficial do art. 182 (2021–2026) e eficácia diferida da LC 238/2026 (2026/2027/2028). |
| `Formal/Licitacoes.lean` | 22 | 231 | `[propext, Classical.choice, Quot.sound]` | Antinomias do art. 55, políticas Nível 3 + calendário arts. 55/164/183 e lacunas/impossibilidades dos arts. 155–167 da Lei 14.133/2021. |
| `Formal/DispensaMEEPP.lean` | 8 | 84 | `[propext, Quot.sound]` | Cruzamento Lei 14.133 × LC 123 × LC 238/2026 × Decreto 12.807/2025 (colisão deôntica art. 48 I/IV, meio centavo, `<` vs `≤`, remissão à Lei 8.666). |
| `Formal/ReformaTributaria.lean` | 7 | 71 | `[propext, Classical.choice, Quot.sound]` | Cruzamento EC 132/2023 (ADCT arts. 125, 127, 128) × LC 214/2025 (arts. 343–347, 501, 508): confluência 2026–2028/2029–2032, neutralidade da soma 2026–2028, assimetria de combustíveis na CBS e vacuidade fora das janelas. |
| `Formal/Lindb.lean` | 9 | 84 | `[propext, Classical.choice, Quot.sound]` | Vigência/vacatio (LC 95/1998 art. 8º § 1º + LINDB art. 1º caput e § 3º; o § 4º, lei nova, fica fora do modelo de prazo; exemplo concreto da Lei 13.964/2019) e repristinação/disposição a par (LINDB art. 2º §§ 2º e 3º, com contraste contra semântica ingênua de repristinação automática). |

## Arquitetura semântica em camadas (`Nucleo`, `Parametros14133`, `Licitacoes`, `DispensaMEEPP`)

Situação: experimental (#147). São modelos escritos à mão, com assistência de
LLM, a partir de trechos da Lei 14.133/2021, da LC 123/2006, da LC 238/2026 e
dos decretos de atualização de valores. O kernel prova consequências do modelo
(conflitos entre incisos do art. 55, lacunas, fronteiras de valor); a fidelidade
do modelo ao texto depende de revisão humana, e `verificar_ponte_lean.py` só
confere coordenadas, prazos numéricos e valores contra o acervo. Esses módulos
não rodam sobre o acervo inteiro e não alimentam a varredura.

Para superar o limite de formalizações jurídicas pontuais sem cair na armadilha
de embutir escolhas interpretativas silenciosas no modelo literal, o pacote Lean
passou a se organizar em três níveis explícitos (alinhados à taxonomia de
formalização de domínios informais):

- **Nível 1 (estrutural — responsabilidade exclusiva do Rust):** o scanner Rust
  verifica remissões, estrutura e patches de PL, sem recertificação redundante
  em Lean.
- **Nível 2 (proposições literais com conflito explícito):**
  `Formal/Nucleo.lean` separa a codificação literal de cada norma
  (`Regra α β`, com `id`, `fonte : Fonte` contendo caminho e linhas no acervo, e
  `forca : ForcaNormativa`) da sua avaliação (`aplicar`). Inspirado em
  *Input/Output logic* e no cálculo de defaults do Catala, o tipo `Juizo β`
  distingue quatro estados de primeira classe: `.vazio` (lacuna), `.unico`,
  `.confluencia` (várias regras concordando no mesmo valor) e `.conflito`
  (antinomia normativa explícita). Conflitos **nunca** derivam `False` nem são
  suprimidos pela ordem da lista:
  `aplicar_conflito_se_valores_distintos` prova universalmente que quaisquer
  duas regras aplicáveis com conclusões distintas produzem `.conflito` contendo
  ambas as fontes, independentemente de ordem ou força.
- **Nível 3 (semântica operacional com políticas explícitas e provas de
  sensibilidade):** toda escolha discricionária ou doutrinária só entra por uma
  `Politica β` nomeada e vinculada a uma `Fonte` explícita, aplicada via
  `operacional : Politica β → Juizo β → Resultado β`.
  `operacional_invariancia_entre_politicas_sem_indeterminacao` prova que nenhuma
  política consegue alterar casos `.unico` ou `.confluencia`, enquanto
  `operacional_politica_neutra_expoe_indeterminacao` garante que
  `politicaNeutra` recusa escolhas silenciosas sobre lacunas e conflitos. Isso
  permite provar teoremas de **equivalência e sensibilidade entre políticas**
  (estilo AWS Cedar): caracterizar exatamente em quais entradas duas teses
  jurídicas divergem e em quais concordam.
- **Relógio bitemporal de 3 ponteiros e calendário unificado:**
  `VersaoParametro α` registra separadamente `publicacao` (tempo de
  conhecimento), `vigenciaInicio` (início de vigência), `efeitosInicio` (início
  de produção de efeitos) e `vigenciaFim` (termo exclusivo), consultados por
  `consultarParametro` no par `(diaFato, diaConsulta)`, com provas universais de
  invisibilidade antes da publicação e inaplicabilidade fora da janela de
  efeitos. O calendário unificado (`diasNucleo`, `avancarDiasUteis`,
  `recuarDiasUteis`, `somarMesesArt183Par3`, `somarMesesLei810`) prova
  monotonicidade universal e a divergência literal
  (`divergencia_contagem_meses_lei810_vs_art183par3`) entre o art. 183, § 3º, da
  Lei nº 14.133/2021 (último dia do mês: `28/02/2025` e `29/02/2024`) e o
  art. 3º da Lei nº 810/1949 (primeiro dia subsequente: `01/03`).

### Cadeia bitemporal do art. 182 e eficácia da LC nº 238/2026 (`Formal/Parametros14133.lean`)

`Formal/Parametros14133.lean` (6 teoremas declarados, apenas `[propext, Quot.sound]`)
modela em centavos inteiros exatos a série completa de atualizações anuais da
Lei nº 14.133/2021 (texto original + Decretos nº 10.922/2021, 11.317/2022,
11.871/2023, 12.343/2024 e 12.807/2025) e os tetos da LC nº 123/2006 com o
escalonamento temporal da LC nº 238/2026:

- `cadeia_art182_sem_lacuna_nem_conflito_2021_2026`: prova universal para todo
  `diaFato` entre `2021-04-01` e `2026-12-31` (com consulta a partir de
  `2025-12-29`) de que a série de decretos particiona o período sem lacuna nem
  sobreposição (`Juizo.unico`).
- `virada_2025_2026_e_bitemporalidade_decreto_12807`: demonstra o relógio
  bitemporal de 3 ponteiros na virada 2025→2026 — para fato em `2026-01-01`, a
  consulta em `2026-06-01` retorna o Decreto nº 12.807/2025, mas a consulta em
  `2025-12-28` (véspera da publicação) retorna `.vazio`.
- `arredondamento_ipcae_quebra_proporcao_2_para_1`: prova que o arredondamento
  acumulado do IPCA-E em centavos quebrou a proporção exata 2:1 entre art. 75, I
  e art. 75, II a partir de 2023 — no Decreto nº 12.807/2025, `2 × art. 75, II`
  (`R$ 130.984,22`) excede `art. 75, I` (`R$ 130.984,20`) em 2 centavos (e em 3
  centavos no Decreto nº 12.343/2024).
- `metade_art75II_decreto_12807_impar_em_centavos`: prova que `art. 75, II` no
  Decreto nº 12.807/2025 (`6.549.211` centavos = `R$ 65.492,11`) é **ímpar**, de
  modo que a "metade do definido no inciso II do caput do art. 75" instituída
  pela LC nº 238/2026 produz meio centavo (`R$ 32.746,055`), separando
  truncamento (`R$ 32.746,05`) e arredondamento para cima (`R$ 32.746,06`).
- `lc238_2026_vigente_sem_efeitos_em_2026` e
  `descompasso_temporal_lc238_2027_vs_2028`: embora a LC nº 238/2026 entre em
  vigor em `21/10/2026`, seu art. 10 diferencia vigência e efeitos — em 2026
  permanecem o teto fixo de `R$ 80.000,00` (art. 48, I) e o teto de receita do
  MEI de `R$ 81.000,00`; em `2027` (art. 10, II), a licitação exclusiva do
  art. 48, I sobe ao teto do art. 75, I (`R$ 130.984,20` já pela tabela de 2026)
  enquanto a receita anual máxima do MEI continua em `R$ 81.000,00`, só subindo
  para `R$ 140.000,00` em `01/01/2028` (art. 10, I).

### Domínio semântico da Lei nº 14.133/2021 (`Formal/Licitacoes.lean`)

`Formal/Licitacoes.lean` (22 teoremas declarados, todos categoria **(a)**,
`[propext, Classical.choice, Quot.sound]`) formaliza os prazos de licitação,
o regime sancionatório e a ponte Nível 2 → Nível 3 + calendário operacional de
`federal/edicoes/br-federal-lei-2021-04-01-14133-consolidada.md`:

1. **Prazos mínimos de propostas/lances e janela de impugnação (arts. 6º, 28,
   29, 30, 31, 33, 35, 36 § 1º, 39, 46, 55, 164 e 183):**
   - Tipos algébricos para modalidade (`ModalidadeArt28`), objeto
     (`ObjetoLicitacao`), critério de julgamento (`CriterioJulgamentoArt33`),
     regime de execução (`RegimeExecucaoArt46`) e cláusulas do art. 55
     (`ClausulaArt55`).
   - `licitacaoAdmissivel` codifica as combinações legalmente admitidas pelos
     arts. 6º, 28–31, 33, 35, 36 § 1º, 39 e 46 (41 combinações admissíveis no
     espaço cartesiano de 960 tuplas; `mem_todasLicitacoes` prova exaustividade
     da enumeração dentro do kernel).
   - `regraArt55` codifica cada uma das 8 cláusulas do art. 55 literalmente e de
     forma independente, sem injetar regra de precedência não escrita no texto.
   - **Consistência universal:** `art55_cobertura_total_sem_lacuna` prova que
     toda licitação admissível recebe ao menos um prazo;
     `art55_univoco_para_pregao_leilao_concurso` prova que pregão, leilão e
     concurso têm prazo único e livre de conflito;
     `art55par2_sus_preserva_impugnacao_art164` prova que mesmo sob a redução
     máxima pela metade no SUS (art. 55, § 2º), todo prazo admissível permanece
     estritamente acima do corte de 3 dias úteis da impugnação (art. 164), com
     margem mínima exata de 1 dia útil (`8 / 2 = 4`, pregão de bem comum por
     menor preço).
   - **Antinomias normativas derivadas pelo kernel (não detectadas pelo Rust):**
     `art55_refuta_unicidade_em_concorrencia` refuta a unicidade de prazo no
     art. 55; quatro teoremas exibem testemunhas admissíveis concretas dos 4
     pares de cláusulas conflitantes:
     - `art55_conflito_incIb_vs_incIV_bens_tic_art36par1iii`: concorrência de
       bem especial de TIC por técnica e preço (autorizada pelo art. 36, § 1º,
       III) dispara art. 55, I, "b" (**15 dias úteis**) e art. 55, IV
       (**35 dias úteis**);
     - `art55_conflito_incIIb_vs_incIIc_integrada_menor_preco_art46v`: obra ou
       serviço especial de engenharia em contratação integrada por menor preço
       dispara II, "b" (**25 dias úteis**) e II, "c" (**60 dias úteis**);
     - `art55_conflito_incIIb_vs_incIId_semi_integrada_menor_preco_art46vi`:
       idem em contratação semi-integrada dispara II, "b" (**25 dias úteis**) e
       II, "d" (**35 dias úteis**), porque II, "d" usa disjunção ("quando o
       regime for semi-integrada **ou** nas hipóteses não abrangidas...");
     - `art55_conflito_incIIc_vs_incIV_integrada_tecnica_preco_art36par1iv_art46v`:
       obra/serviço especial em contratação integrada por técnica e preço
       dispara II, "c" (**60 dias úteis**) e IV (**35 dias úteis**).
     - `art55_classificacao_exaustiva_conflitos` prova por `decide +kernel` a
       caracterização exata de todas as 7 configurações admissíveis em conflito
       no espaço inteiro (os 4 pares acima, contando também `maiorDesconto` e
       `melhorTecnicaOuArtistico`).
   - **Refutação de falso conflito:** `art55_confluencia_incIId_incIV_sem_conflito`
     mostra que em serviço especial com técnica e preço duas cláusulas disparam
     (`II, d` e `IV`), mas ambas prescrevem 35 dias úteis — sem antinomia (há 6
     confluências desse tipo nas 41 combinações admissíveis).
   - **Integração Nível 2 / Nível 3, sensibilidade entre políticas e calendário
     executável (arts. 55, 164 e 183):**
     - `art55_nucleo_conflito_equiv_prazosDistintos` prova a equivalência
       exata, para toda licitação admissível, entre o `Juizo.conflito` de
       `regrasArt55` no motor `Formal.Nucleo` e `(prazosDistintosArt55 l).length > 1`.
     - `politicaMaiorPrazoArt55` (adota o maior prazo em prol da
       competitividade) e `politicaLexSpecialisCriterioArt55` (prioriza o
       inciso IV pelo critério de julgamento) tornam explícitas duas teses
       doutrinárias externas à letra da lei; `art55_politicas_concordam_sem_conflito`
       prova invariância fora dos conflitos e
       `art55_sensibilidade_politicas_divergencia_exata` prova que as duas
       políticas divergem **exatamente** em 2 das 41 combinações admissíveis
       (`obraOuServicoEspecialEngenharia` + `contratacaoIntegrada` com
       `tecnicaEPreco` ou `melhorTecnicaOuArtistico`, onde uma dá **60** e a
       outra **35** dias úteis).
     - `decidirCalendarioAberturaArt55Art183` e
       `art55_testemunha_divergencia_politicas_e_calendario_art183` computam
       dentro do kernel a data mínima de abertura (art. 183, caput e III) e a
       data-limite de impugnação (art. 164, 3 dias úteis antes), confirmando que
       `politicaNeutra` decide o calendário quando o prazo é unívoco (pregão de
       bem comum publicado em `06/04/2026` → abertura em `16/04/2026`, limite de
       impugnação em `13/04/2026`) e recusa decisão silenciosa nos conflitos.

2. **Infrações, sanções, competência, defesa prévia, recursos e reabilitação
   (arts. 155, 156 §§ 2º–7º, 157, 158, 163 III, 166 e 167):**
   - `AtoSancionatorio` e `atoSancionatorioValido` reúnem cabimento (art. 156,
     §§ 2º–5º), multa em centavos inteiros (0,5% a 30%, § 3º), prazo e comissão
     de no mínimo 2 servidores estáveis (art. 158), e competência exclusiva com
     análise jurídica prévia (§ 6º).
   - **Consistência e refutação de falso alarme:**
     `art156_toda_infracao_tem_sancao_e_restritivas_exclusivas` prova cobertura
     total das 12 infrações e exclusão mútua entre impedimento e inidoneidade;
     `art156_refutacao_conflito_fronteira_36_meses` refuta um falso alarme de
     sobreposição na fronteira comum de 36 meses (3 anos) provando abrangências
     distintas (`enteAplicador ≠ todosOsEntes`) e exclusão mútua de cabimento;
     `art156_ato_infracao_grave_exige_ritos_e_competencia` deriva, para qualquer
     `AtoSancionatorio` válido não pecuniário em infrações VIII–XII (com
     testemunha de não-vacuidade), a obrigatoriedade simultânea de
     inidoneidade, análise jurídica prévia, comissão `≥ 2`, prazo entre 36 e 72
     meses e vedação a agente comum.
   - **Lacunas e impossibilidades derivadas pelo kernel (não detectadas pelo
     Rust):**
     - `art156par2_lacuna_escalonamento_inexecucao_parcial`: embora o art. 156,
       § 2º, ressalve `"quando não se justificar a imposição de penalidade mais
       grave"`, nem o § 4º (impedimento: II–VII) nem o § 5º (inidoneidade:
       II–XII) incluem o inciso I do art. 155; o kernel prova que todo
       `AtoSancionatorio` válido para `incI` com `justificaMaisGrave = true`
       força `sancaoPrincipal = .multa` (com testemunha de satisfatibilidade).
     - `arts157_158_lacuna_defesa_advertencia_vs_arts166_167`: codificando
       art. 157 (`multa`), art. 158 (`impedimento`/`inidoneidade`), art. 166
       (`advertência`/`multa`/`impedimento`) e art. 167 (`inidoneidade`) como
       regras independentes, o kernel prova que arts. 166–167 formam partição
       disjunta completa das 4 sanções, enquanto arts. 157–158 são disjuntos
       mas omitem `.advertencia`.
     - `art163iii_impossibilidade_reabilitacao_antecipada_piso` e
       `art163iii_reabilitacao_antecipada_possivel_acima_piso`: via `omega`, o
       kernel prova que a reabilitação *antes do término da sanção*
       (`mesesDecorridos < duracaoMeses`) é aritmeticamente impossível na
       inidoneidade aplicada no piso de 36 meses e em qualquer impedimento
       `≤ 12` meses, e constrói testemunhas (`t = 12`, `t = 36`) para durações
       estritamente acima do piso.
     - `art156par3_multa_factibilidade_e_limiar_centavos`: via `omega`, prova
       factibilidade exata da multa (0,5% a 30%) em centavos inteiros para todo
       contrato `≥ R$ 0,04` (`v ≥ 4`) e impossibilidade para `1 ≤ v ≤ 3`
       centavos (artefato aritmético de discretização em centavos, não defeito
       jurídico prático).

### Interação entre normas: dispensa e tratamento ME/EPP/MEI (`Formal/DispensaMEEPP.lean`)

`Formal/DispensaMEEPP.lean` (8 teoremas declarados, apenas `[propext, Quot.sound]`)
é o segundo cliente independente de `Formal/Nucleo.lean` e
`Formal/Parametros14133.lean`, formalizando o cruzamento entre a Lei nº
14.133/2021 (arts. 4º, 75, 189 e 193), a LC nº 123/2006 (arts. 3º, 44, 48 e 49),
a LC nº 238/2026 (arts. 8º e 10) e o Decreto nº 12.807/2025:

- `fronteira_estrita_art75I_vs_art48I_lc238`: prova universalmente que o valor
  exato do teto do art. 75, I (`R$ 130.984,20` no Decreto nº 12.807/2025) **não**
  é dispensável pelo art. 75, I (desigualdade estrita `"inferior a"`), mas
  **entra** na licitação exclusiva de ME/EPP do art. 48, I na redação da LC nº
  238/2026 (`"até o valor definido no art. 75, caput, inciso I"`, desigualdade
  inclusiva `≤`).
- `colisao_deontica_art48I_vs_art48IV_lc238`: prova via
  `Nucleo.aplicar_conflito_se_valores_distintos` que, para todo item até a
  metade do art. 75, II, a redação da LC nº 238/2026 dispara simultaneamente
  norma obrigatória (`"deverá"` licitação exclusiva a ME/EPP, art. 48, I) e
  facultativa (`"poderá"` licitação exclusiva a MEI, art. 48, IV), produzindo
  `Juizo.conflito` com ambas as fontes preservadas.
- `sensibilidade_meio_centavo_art48IV_decreto12807` e
  `sensibilidade_politicas_art48_concordam_acima_teto_mei`: exibe a testemunha
  de 1 centavo `R$ 32.746,06` (`3.274.606` centavos), em que truncar a metade
  ímpar do art. 75, II produz `.unico .exclusivaMEEPP` (invariante entre
  políticas), enquanto arredondar para cima abre o conflito entre
  `politicaOpcaoMEIArt48IV` e `politicaAberturaMEEPPArt48I`; e prova
  universalmente que acima do teto do MEI (até `t.art75I`) as duas políticas
  concordam.
- `assimetria_art4par1_item_vs_licitacao_e_plurianual_art4par3`: demonstra a
  assimetria do art. 4º, § 1º, I vs II da Lei nº 14.133/2021 (limite de
  `R$ 4.800.000,00` aferido por **item** em bens/serviços gerais, mas pela
  **licitação inteira** em obras/engenharia) combinada com a anualização de
  contratos plurianuais do § 3º (`R$ 9.000.000,00` em 24 meses → `R$ 4.500.000,00/ano`, elegível).
- `empate_ficto_pregao_implica_geral_e_testemunha_divergencia`: prova
  universalmente em aritmética inteira exata (sem frações) que o empate ficto de
  5% no pregão (LC 123, art. 44, § 2º) implica o de 10% nas demais modalidades
  (art. 44, § 1º), exibindo testemunha na zona de 8%.
- `art75_consorcio_dobra_teto_e_par7_escapa_somatorio`: prova universalmente a
  dobra do teto para consórcios públicos e agências executivas (art. 75, § 2º) e
  que a manutenção de veículos até o teto do § 7º escapa do somatório anual de
  gastos acumulados do mesmo ramo.
- `art49IV_remissao_congelada_lei8666_sensibilidade_art189`: mostra que a
  remissão literal da LC nº 123/2006, art. 49, IV, aos revogados arts. 24 e 25
  da Lei nº 8.666/1993 (revogada em `30/12/2023` pelo art. 193, II, da Lei nº
  14.133/2021, redação da LC nº 198/2023) deixa lacuna literal (`.vazio`) para
  dispensas do art. 75, I e II; `politicaNeutra` expõe `.indeterminado .vazio`,
  enquanto `politicaRemissaoArt189Lei14133` preenche a lacuna invocando
  explicitamente a `Fonte` do art. 189 da Lei nº 14.133/2021.

### Trava mecânica de ponte (`verificar_ponte_lean.py`) e elo fraco assumido

A tradução do texto legal em português para tipos e predicados Lean continua
sendo **o elo fraco assumido** da pilha: o kernel Lean prova consequências
lógicas do modelo, nunca que a modelagem capturou todas as nuances semânticas ou
jurisprudenciais da prosa legal. Para reduzir erros de transcrição e deslocamento
de linhas sem fingir que isso fecha o abismo semântico,
`scripts/formal/verificar_ponte_lean.py` (executado em `.github/workflows/formal-lean.yml`)
confere automaticamente contra os arquivos Markdown oficiais em `federal/`:

```sh
python3 scripts/formal/verificar_ponte_lean.py
```

O verificador checa atualmente:

- todas as **51 `Fonte`s** declaradas em `Parametros14133.lean`,
  `Licitacoes.lean`, `DispensaMEEPP.lean`, `ReformaTributaria.lean` e
  `Lindb.lean` (existência do arquivo, faixa de linhas válida e não vazia,
  além dos prazos numéricos `"N (... dias úteis)"` em cada cláusula de
  `regrasArt55`);
- todos os **50 valores monetários** em centavos das 6 tabelas do art. 182
  (Lei nº 14.133/2021 + Decretos nº 10.922/2021 a 12.807/2025), convertidos para
  `"R$ X.XXX,XX"` e conferidos no span exato de cada decreto/artigo;
- **12 âncoras literais** de valores, datas de eficácia e remissões da LC nº
  123/2006, LC nº 238/2026, Lei nº 14.133/2021 (art. 189) e Decreto nº
  12.807/2025;
- **24 âncoras literais** de alíquotas, exceção de combustíveis (art. 347 caput
  e § 2º) e proporções de redução da EC nº 132/2023 e da LC nº 214/2025;
- **10 âncoras literais** de vacatio, republicação e repristinação da LINDB,
  da LC nº 95/1998 e da Lei nº 13.964/2019.

Honestidade sobre o alcance da trava: ela garante que coordenadas, prazos
numéricos e valores monetários em Lean batem literalmente com o texto oficial no
acervo; **não** prova a fidelidade semântica integral da tradução de frases em
português para predicados Lean, que permanece auditada por revisão humana sobre a
tabela abaixo.

| Norma e dispositivo | Arquivo e linhas no acervo | Definições Lean |
|---|---|---|
| Lei nº 810/1949, arts. 2º e 3º | `federal/br-federal-lei-1949-09-06-810.md` L9–L11 | `Nucleo.somarMesesLei810`, `divergencia_contagem_meses_lei810_vs_art183par3` |
| Lei nº 14.133/2021, art. 4º (§§ 1º–3º) | `federal/edicoes/br-federal-lei-2021-04-01-14133-consolidada.md` L124–L134 | `DispensaMEEPP.valorAferidoArt4`, `elegivelBeneficioLC123Art4` |
| Lei nº 14.133/2021, art. 6º (XIII, XIV, XXI, XXII, XXXII–XLI) | `federal/edicoes/br-federal-lei-2021-04-01-14133-consolidada.md` L172–L322 | `Licitacoes.ObjetoLicitacao`, `RegimeExecucaoArt46`, `Parametros14133.tabelaLei14133Original` |
| Lei nº 14.133/2021, arts. 28–31, 33, 35, 36 (§ 1º), 37 (§ 2º), 39, 46 | `federal/edicoes/br-federal-lei-2021-04-01-14133-consolidada.md` L782–L1116 | `Licitacoes.ModalidadeArt28`, `CriterioJulgamentoArt33`, `licitacaoAdmissivelBool`, `tabelaLei14133Original.art37Par2` |
| Lei nº 14.133/2021, art. 55 (I–IV e § 2º) | `federal/edicoes/br-federal-lei-2021-04-01-14133-consolidada.md` L1266–L1290 | `Licitacoes.ClausulaArt55`, `regraArt55`, `regrasArt55`, `juizoPrazoArt55`, `decidirPrazoArt55` |
| Lei nº 14.133/2021, arts. 70 (III), 75 (I, II, IV "c", §§ 2º e 7º), 95 (§ 2º) | `federal/edicoes/br-federal-lei-2021-04-01-14133-consolidada.md` L1512, L1620–L1712, L2206 | `Parametros14133.tabelaLei14133Original`, `DispensaMEEPP.tetoDispensaArt75`, `dispensavelPorValorArt75` |
| Lei nº 14.133/2021, arts. 155–158, 163 (III), 164, 166–167 | `federal/edicoes/br-federal-lei-2021-04-01-14133-consolidada.md` L2754–L2910 | `Licitacoes.AtoSancionatorio`, `atoSancionatorioValido`, `defesaPreviaPrevistaArts157_158`, `reabilitacaoAntecipadaPossivelArt163`, `impugnacaoPrevistaArts166_167` |
| Lei nº 14.133/2021, arts. 182, 183 (§§ 1º–3º), 189, 193 (II) | `federal/edicoes/br-federal-lei-2021-04-01-14133-consolidada.md` L3204–L3222, L3272, L3316–L3322 | `Nucleo.somarMesesArt183Par3`, `Licitacoes.decidirCalendarioAberturaArt55Art183`, `Parametros14133.versoesArt182`, `DispensaMEEPP.dataRevogacaoLei8666`, `politicaRemissaoArt189Lei14133` |
| Decretos nº 10.922/2021, 11.317/2022, 11.871/2023, 12.343/2024 e 12.807/2025 | `federal/br-federal-decreto-2021-12-30-10922.md` L45–L52 até `2025-12-29-12807.md` L33, L49–L57 | `Parametros14133.tabelaDecreto10922`..`tabelaDecreto12807`, `versoesArt182` |
| LC nº 123/2006, arts. 3º (I–II), 18-A (§ 1º), 44 (§§ 1º–2º), 48 (I), 49 (IV) | `federal/edicoes/br-federal-lei-complementar-2006-12-14-123-planalto.md` L164–L168, L1096, L1950–L1954, L1986, L2016 | `Parametros14133.tetoReceitaMECentavos`, `tetoReceitaEPPCentavos`, `versoesTetoReceitaMEI`, `versoesRegimeLC48I`, `DispensaMEEPP.empateFictoArt44`, `regraArt49IVLiteral` |
| LC nº 238/2026, arts. 1º, 8º e 10 (I–II) | `federal/br-federal-lei-complementar-2026-10-21-238.md` L56, L116–L120, L134–L138 | `Parametros14133.versoesTetoReceitaMEI`, `versoesRegimeLC48I`, `DispensaMEEPP.regraLC48I_LC238`, `regraLC48IV_LC238` |

Ficam deliberadamente fora do modelo (e portanto das provas): diálogo
competitivo (prazo próprio da fase competitiva no art. 32, § 1º, VIII),
inexigibilidade (art. 74), hipóteses não valorativas de dispensa (art. 75,
III–XVIII), modificação de edital (art. 55, § 1º), regulamentos infralegais
(ex.: Decreto nº 12.304/2024), cota reservada de 25% (LC 123, art. 48, III),
programa de integridade na reabilitação (art. 163, parágrafo único) e
feriados locais (recebidos como parâmetro explícito `feriado : Int → Bool`).
Critérios doutrinários ou jurisprudenciais de resolução de antinomias e lacunas
**não** são omitidos nem embutidos silenciosamente: só entram como valores
explícitos de `Politica` no Nível 3, sempre auditáveis por teoremas de
sensibilidade contra `politicaNeutra`.

## Lean: reforma tributária, EC 132/2023 × LC 214/2025

Situação: experimental (#151). `lean/Formal/ReformaTributaria.lean` (7 teoremas
declarados, 71 `thmInfo` auditados, axiomas `[propext, Classical.choice, Quot.sound]`)
é um modelo escrito à mão sobre `Formal/Nucleo.lean`, cruzando a EC nº 132/2023
(ADCT, arts. 125, 127 e 128) com a LC nº 214/2025 (arts. 343, 344, 346, 347,
501 e 508). `verificar_ponte_lean.py` confere 24 âncoras literais (alíquotas,
tributos, anos, exceção de combustíveis do art. 347 e proporções de redução)
contra `federal/`.

| Teorema | O que o kernel Lean prova (e seu escopo) |
|---|---|
| `transicao_2026_2028_ec132_e_lc214_confluem` | Fora dos combustíveis do regime específico, ADCT (arts. 125 e 127) e LC 214 (arts. 343, 344, 346 e 347) confluem nas mesmas alíquotas de 2026 a 2028; em 2026 não há IBS municipal (`.vazio`). |
| `transicao_cbs_combustivel_2027_2028_so_adct127` | Para combustíveis do regime específico (arts. 172–180), a redução de 0,1 p.p. da CBS em 2027–2028 tem apenas a fonte constitucional (ADCT, art. 127, p.ú.): o art. 347 da LC 214 os exclui e prevê no § 2º dedução do IBS recolhido. O modelo prova essa assimetria literal; não julga constitucionalidade. |
| `transicao_vazia_fora_2026_2028` | Universal (`omega`): fora de 2026–2028 nenhuma regra de transição dispara. |
| `reducao_icms_iss_2029_2032_adct128_e_lc214_confluem` | "9/10 das alíquotas" (ADCT, art. 128) e "reduzidas em 10%" (LC 87, art. 31-A, e LC 116, art. 8º-B, via LC 214, arts. 501 e 508) retêm os mesmos 90, 80, 70 e 60% em 2029–2032 para ICMS e ISS. |
| `reducao_vazia_fora_2029_2032` | Universal (`omega`): fora de 2029–2032 nenhuma regra de redução dispara. |
| `soma_ibs_cbs_2026_um_por_cento` | Em 2026, IBS (0,1%) + CBS (0,9%) = 1,0% (`some 100` centésimos). |
| `soma_ibs_cbs_2027_2028_neutra` | Fora de combustíveis em regime específico, em 2027–2028, `5 + 5 + (ref - 10) = some ref` para todo `ref ≥ 10`. |

Ficam fora do modelo (e das provas): diferença de base entre as alíquotas
vigentes em 31/12/2028 (LC 214) e as "fixadas nas respectivas legislações"
(ADCT, art. 128), extinção em 2033 (ADCT, art. 129), compensações e regimes
diferenciados. Os três defeitos textuais da LC 214 (`data-impossivel:146`,
`interna-deslocada:91` e `citacao-data:180`) permanecem exclusivamente sob
responsabilidade do Rust e do conjunto dourado.

## Lean: LINDB e LC 95/1998 (`Formal/Lindb.lean`)

Situação: experimental. `lean/Formal/Lindb.lean` (9 teoremas declarados,
84 `thmInfo` auditados, axiomas `[propext, Classical.choice, Quot.sound]`)
modela contagem de vacatio em dias corridos (LC 95/1998 art. 8º § 1º; LINDB
art. 1º caput e § 3º; o § 4º, lei nova, fica fora do modelo de prazo), exemplo
concreto ancorado da Lei nº 13.964/2019 (publicação em 24/12/2019 + 30 dias =
23/1/2020) e repristinação (com contraste contra semântica ingênua de
repristinação automática) e disposição a par (LINDB art. 2º §§ 2º e 3º), com
10 âncoras conferidas em `verificar_ponte_lean.py`.
