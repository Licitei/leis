# Protocolo e portão de ida e volta via `Cond`/`denota`

> **Experimental.** Complementa [`gerar_regras_pt.py`](gerar_regras_pt.py) e [`REVISAO.md`](../../REVISAO.md) sobre as regras em [`Formal/ReformaTributaria.lean`](lean/Formal/ReformaTributaria.lean).

Nenhuma regra nova (ou alterada) baseada no AST `Formal.Cond.Cond` entra sem fechar o ciclo mecânico de ida e volta entre o modelo Lean e o português controlado publicado em [`results/regras-pt.md`](../../results/regras-pt.md).

## Ciclo do portão em quatro passos

1. **Ida (`Cond` → português controlado):** `lake exe --quiet regras_pt` traduz mecanicamente cada `RegraCond` via `condParaPt` e `regraTransicaoParaPt`, e [`gerar_regras_pt.py`](gerar_regras_pt.py) grava [`results/regras-pt.md`](../../results/regras-pt.md).
2. **Volta independente (português controlado → `Cond`):** tomando **apenas** a sentença em português controlado (sem ler `condTransicao` nem o Lean original), o parser determinístico `Formal.IdaEVolta.parseRegraTransicaoPt` em [`Formal/IdaEVolta.lean`](lean/Formal/IdaEVolta.lean) — ou uma formalização candidata fornecida em JSON/PT — reconstrói `(cReconstruida, aliqReconstruida)`.
3. **Prova no kernel Lean (`denota c1 x = denota c2 x`):** o kernel Lean (auditado por `#auditar_axiomas`, sem `sorry` nem `native_decide`) prova:
   - `parseRegraTransicaoPt textoPt = .ok (cReconstruida, aliqReconstruida)`;
   - `∀ x : FatoTransicao, denota cOriginal x = denota cReconstruida x` e `conclusaoOriginal = aliqReconstruida` (além de checagem decidível por `decide` sobre a amostra finita e `RegrasEquiv` / `aplicar` para a lista completa de `regrasTransicao`).
4. **Bloqueio de entrada:** se o português controlado não fechar a análise sintática, se a alíquota divergir, ou se o kernel Lean rejeitar `denota cOriginal x = denota cReconstruida x` (por exemplo, troca de `<= 2028` por `< 2028` ou inversão da negação de combustível), o portão falha e a regra **não entra**.

## O que prova e o que não prova

- **Prova:** que a regra reconstruída exclusivamente a partir do português controlado de [`results/regras-pt.md`](../../results/regras-pt.md) tem exatamente a mesma semântica executável (`denota`) e conclusão que o modelo Lean original, para todo `FatoTransicao`.
- **Não prova:** que o modelo em `Cond` esgota ou interpreta corretamente o dispositivo legal oficial. Cláusulas deixadas fora do modelo seguem listadas em [`results/regras-pt.md`](../../results/regras-pt.md) e a comparação contra a fonte oficial segue o protocolo de [`REVISAO.md`](../../REVISAO.md).

## Uso

Conferir todas as regras publicadas em `results/regras-pt.md` contra `Formal.IdaEVolta` no kernel Lean:

```sh
python3 scripts/formal/verificar_ida_e_volta.py --conferir
```

Testar uma regra candidata (JSON ou português controlado) contra uma regra do modelo (ou entre duas sentenças candidatas) no kernel Lean:

```sh
python3 scripts/formal/verificar_ida_e_volta.py --candidata caminho/candidata.json
python3 scripts/formal/verificar_ida_e_volta.py --regra-id ec132-adct127-ibs-est --regra-pt "Se ..."
```

Para regra nova ainda não incluída em `regrasTransicaoCond`, o JSON pode informar `original_pt` e `reconstruida_pt` (ou `original_ast`, opcionalmente com `original_conclusao_pt`, e `reconstruida_pt`); o verificador aciona o kernel Lean para provar `∀ x, denota c1 x = denota c2 x` (e igualdade de conclusão/alíquota quando informada).
