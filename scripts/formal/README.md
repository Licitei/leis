# Certificados das checagens do acervo

O campo `smt2` contém um certificado SMT-LIB 2 que pode ser verificado com Z3 ou cvc5. Em um achado de condição impossível, a consulta testa a fórmula dos limites e deve produzir `unsat`. Em uma lacuna ou sobreposição, a consulta acrescenta uma igualdade que fixa a testemunha indicada no achado. O resultado `sat` certifica que aquele valor satisfaz a fórmula. O comentário final registra o resultado esperado.

Os módulos exportados por `formal lean` certificam a resolução ou a quebra de cada
remissão incluída no catálogo. A confiança integra o catálogo como metadado.
A exportação preserva designações duplicadas do acervo e não inclui teoremas
de `designacao_unica`.
