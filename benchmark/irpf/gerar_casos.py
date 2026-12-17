#!/usr/bin/env python3
"""Gera os 104 casos determinísticos de benchmark/irpf/casos/entradas.json
(exercício 2026, ano-calendário 2025).

Os 42 primeiros casos (`c01`..`c42`) preservam exatamente os casos da POC.
Os 62 casos adicionais (`c43`..`c104`) ampliam a cobertura para:
  - dependentes com rendimentos tributáveis de PJ (`c43`..`c52`)
  - dependentes com carnê-leão / PF (`c53`..`c57`)
  - RRA — Rendimentos Recebidos Acumuladamente, exclusiva na fonte e ajuste (`c58`..`c67`)
  - viradas de faixa exatas da tabela anual AC 2025 e bordas de arredondamento (`c68`..`c79`)
  - múltiplas fontes, combinações complexas de deduções e fronteira simplificada x completa (`c80`..`c104`)

O gabarito NÃO é calculado aqui: é gerado pelo motor oficial PGD IRPF 2026
(`benchmark/irpf/executar.py`).
"""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path


def D(x: float | int | str) -> Decimal:
    return Decimal(str(x)).quantize(Decimal("0.01"))


def irrf_mensal(base: float, mes: int) -> float:
    """Tabela mensal (Lei 11.482/2007 art. 1º, XI e XII) apenas para gerar IRRF plausível no informe."""
    if mes <= 4:
        t = [
            (2259.20, 0.0, 0.0),
            (2826.65, 0.075, 169.44),
            (3751.05, 0.15, 381.44),
            (4664.68, 0.225, 662.77),
            (1e18, 0.275, 896.00),
        ]
    else:
        t = [
            (2428.80, 0.0, 0.0),
            (2826.65, 0.075, 182.16),
            (3751.05, 0.15, 394.16),
            (4664.68, 0.225, 675.49),
            (1e18, 0.275, 908.73),
        ]
    for lim, a, d in t:
        if base <= lim:
            return max(0.0, base * a - d)
    return 0.0


def inss(sal: float) -> float:
    return round(min(sal, 8157.41) * 0.11, 2)


def emprego(sal_mensal: float, deps: int = 0, cnpj: str = "11222333000181") -> dict:
    rend = sal_mensal * 12
    prev = inss(sal_mensal) * 12
    ir = sum(irrf_mensal(sal_mensal - inss(sal_mensal) - 189.59 * deps, m) for m in range(1, 13))
    return {
        "cnpj": cnpj,
        "rendimento": float(D(rend)),
        "prev_oficial": float(D(prev)),
        "irrf": float(D(ir)),
        "decimo_terceiro": float(D(sal_mensal)),
        "irrf_13": float(D(irrf_mensal(sal_mensal - inss(sal_mensal), 12))),
    }


def meses(**kw: float) -> list[dict]:
    return [dict({"mes": m}, **kw) for m in range(1, 13)]


def gerar_todos_casos() -> list[dict]:
    casos: list[dict] = []

    def add(id_: str, desc: str, temas: list[str], **kw: object) -> None:
        c: dict = {"id": id_, "descricao": desc, "temas": temas, "nascimento": "15/03/1990"}
        c.update(kw)
        casos.append(c)

    # 1-6 só salário (POC)
    for i, s in enumerate([2300, 3000, 4200, 6000, 9500, 18000], 1):
        add(
            f"c{i:02d}-salario-{s}",
            f"Um emprego CLT com salário mensal de R$ {s:,.2f}, sem dependentes nem despesas dedutíveis.",
            ["tabela", "simplificado"],
            rendimentos_pj=[emprego(s)],
        )

    # 7-11 dependentes (POC)
    add(
        "c07-dep-1filho",
        "Salário R$ 7.000/mês, um filho de 8 anos.",
        ["dependentes"],
        rendimentos_pj=[emprego(7000, 1)],
        dependentes=[{"nome": "ANA", "nascimento": "10/05/2017", "codigo": "21"}],
    )
    add(
        "c08-dep-3filhos",
        "Salário R$ 7.000/mês, três filhos menores.",
        ["dependentes"],
        rendimentos_pj=[emprego(7000, 3)],
        dependentes=[
            {"nome": "ANA", "nascimento": "10/05/2017", "codigo": "21"},
            {"nome": "BIA", "nascimento": "02/02/2014", "codigo": "21"},
            {"nome": "CAIO", "nascimento": "20/09/2020", "codigo": "21"},
        ],
    )
    add(
        "c09-dep-conjuge-pai",
        "Salário R$ 12.000/mês, cônjuge sem renda e pai com renda abaixo do limite como dependentes.",
        ["dependentes"],
        rendimentos_pj=[emprego(12000, 2)],
        dependentes=[
            {"nome": "MARIA", "nascimento": "01/01/1991", "codigo": "11"},
            {"nome": "JOSE", "nascimento": "01/01/1955", "codigo": "31"},
        ],
    )
    add(
        "c10-dep-universitario",
        "Salário R$ 5.500/mês, filha de 22 anos na faculdade como dependente.",
        ["dependentes"],
        rendimentos_pj=[emprego(5500, 1)],
        dependentes=[{"nome": "LUISA", "nascimento": "11/11/2003", "codigo": "22"}],
    )
    add(
        "c11-dep-baixo-renda",
        "Salário R$ 3.200/mês, dois filhos.",
        ["dependentes", "simplificado"],
        rendimentos_pj=[emprego(3200, 2)],
        dependentes=[
            {"nome": "ANA", "nascimento": "10/05/2017", "codigo": "21"},
            {"nome": "BIA", "nascimento": "02/02/2014", "codigo": "21"},
        ],
    )

    # 12-16 saúde (POC)
    add(
        "c12-saude-plano",
        "Salário R$ 8.000/mês e plano de saúde de R$ 9.600 no ano.",
        ["saude"],
        rendimentos_pj=[emprego(8000)],
        pagamentos=[{"codigo": "26", "tipo": "T", "valor": 9600}],
    )
    add(
        "c13-saude-cirurgia",
        "Salário R$ 8.000/mês e cirurgia paga em hospital: R$ 30.000 (sem reembolso).",
        ["saude", "completa"],
        rendimentos_pj=[emprego(8000)],
        pagamentos=[{"codigo": "21", "tipo": "T", "valor": 30000}],
    )
    add(
        "c14-saude-reembolso",
        "Salário R$ 10.000/mês; médico R$ 12.000, dos quais o plano reembolsou R$ 7.000.",
        ["saude", "reembolso"],
        rendimentos_pj=[emprego(10000)],
        pagamentos=[{"codigo": "10", "tipo": "T", "valor": 12000, "nao_dedutivel": 7000}],
    )
    add(
        "c15-saude-dentista-psico",
        "Salário R$ 6.500/mês; dentista R$ 4.000 e psicólogo R$ 6.000.",
        ["saude"],
        rendimentos_pj=[emprego(6500)],
        pagamentos=[{"codigo": "11", "tipo": "T", "valor": 4000}, {"codigo": "12", "tipo": "T", "valor": 6000}],
    )
    add(
        "c16-saude-dependente",
        "Salário R$ 9.000/mês, um filho; plano de saúde do filho R$ 6.000 e pediatra R$ 2.500.",
        ["saude", "dependentes"],
        rendimentos_pj=[emprego(9000, 1)],
        dependentes=[{"nome": "ANA", "nascimento": "10/05/2017", "codigo": "21"}],
        pagamentos=[
            {"codigo": "26", "tipo": "D", "beneficiario": "ANA", "valor": 6000},
            {"codigo": "10", "tipo": "D", "beneficiario": "ANA", "valor": 2500},
        ],
    )

    # 17-21 educação com teto (POC)
    add(
        "c17-edu-titular-acima",
        "Salário R$ 9.000/mês; pós-graduação própria de R$ 15.000 no ano.",
        ["educacao", "teto"],
        rendimentos_pj=[emprego(9000)],
        pagamentos=[{"codigo": "01", "tipo": "T", "valor": 15000}],
    )
    add(
        "c18-edu-titular-abaixo",
        "Salário R$ 9.000/mês; curso técnico próprio de R$ 2.400 no ano.",
        ["educacao"],
        rendimentos_pj=[emprego(9000)],
        pagamentos=[{"codigo": "01", "tipo": "T", "valor": 2400}],
    )
    add(
        "c19-edu-2filhos",
        "Salário R$ 11.000/mês; dois filhos: escola de R$ 24.000 para um e R$ 3.000 para o outro.",
        ["educacao", "teto", "dependentes"],
        rendimentos_pj=[emprego(11000, 2)],
        dependentes=[
            {"nome": "ANA", "nascimento": "10/05/2017", "codigo": "21"},
            {"nome": "BIA", "nascimento": "02/02/2014", "codigo": "21"},
        ],
        pagamentos=[
            {"codigo": "01", "tipo": "D", "beneficiario": "ANA", "valor": 24000},
            {"codigo": "01", "tipo": "D", "beneficiario": "BIA", "valor": 3000},
        ],
    )
    add(
        "c20-edu-titular-e-filho",
        "Salário R$ 13.000/mês; MBA próprio R$ 20.000 e escola do filho R$ 18.000.",
        ["educacao", "teto", "dependentes"],
        rendimentos_pj=[emprego(13000, 1)],
        dependentes=[{"nome": "ANA", "nascimento": "10/05/2017", "codigo": "21"}],
        pagamentos=[
            {"codigo": "01", "tipo": "T", "valor": 20000},
            {"codigo": "01", "tipo": "D", "beneficiario": "ANA", "valor": 18000},
        ],
    )
    add(
        "c21-edu-escola-2pagtos",
        "Salário R$ 8.500/mês; um filho com mensalidade (R$ 2.000) e matrícula (R$ 1.900) em dois lançamentos.",
        ["educacao", "teto"],
        rendimentos_pj=[emprego(8500, 1)],
        dependentes=[{"nome": "ANA", "nascimento": "10/05/2017", "codigo": "21"}],
        pagamentos=[
            {"codigo": "01", "tipo": "D", "beneficiario": "ANA", "valor": 2000},
            {"codigo": "01", "tipo": "D", "beneficiario": "ANA", "valor": 1900},
        ],
    )

    # 22-25 PGBL (POC)
    add(
        "c22-pgbl-abaixo",
        "Salário R$ 12.000/mês; PGBL de R$ 10.000 no ano.",
        ["pgbl"],
        rendimentos_pj=[emprego(12000)],
        pagamentos=[{"codigo": "36", "tipo": "T", "valor": 10000}],
    )
    add(
        "c23-pgbl-acima",
        "Salário R$ 12.000/mês; PGBL de R$ 25.000 no ano.",
        ["pgbl", "teto"],
        rendimentos_pj=[emprego(12000)],
        pagamentos=[{"codigo": "36", "tipo": "T", "valor": 25000}],
    )
    add(
        "c24-pgbl-exato",
        "Salário R$ 10.000/mês; PGBL de exatamente 12% da renda tributável (R$ 14.400).",
        ["pgbl", "teto"],
        rendimentos_pj=[emprego(10000)],
        pagamentos=[{"codigo": "36", "tipo": "T", "valor": 14400}],
    )
    add(
        "c25-pgbl-2empregos",
        "Dois empregos (R$ 7.000 e R$ 4.000/mês); PGBL de R$ 18.000.",
        ["pgbl", "teto", "multiplas-fontes"],
        rendimentos_pj=[emprego(7000), emprego(4000, 0, "33000167000101")],
        pagamentos=[{"codigo": "36", "tipo": "T", "valor": 18000}],
    )

    # 26-28 pensão (POC)
    add(
        "c26-pensao-judicial",
        "Salário R$ 10.000/mês; pensão alimentícia judicial de R$ 24.000 no ano.",
        ["pensao"],
        rendimentos_pj=[emprego(10000)],
        pagamentos=[{"codigo": "30", "tipo": "A", "beneficiario": "PEDRO", "valor": 24000}],
    )
    add(
        "c27-pensao-escritura",
        "Salário R$ 7.500/mês; pensão por escritura pública R$ 12.000.",
        ["pensao"],
        rendimentos_pj=[emprego(7500)],
        pagamentos=[{"codigo": "33", "tipo": "A", "beneficiario": "PEDRO", "valor": 12000}],
    )
    add(
        "c28-pensao-mais-saude",
        "Salário R$ 15.000/mês; pensão judicial R$ 36.000 e plano de saúde R$ 8.000.",
        ["pensao", "saude", "completa"],
        rendimentos_pj=[emprego(15000)],
        pagamentos=[
            {"codigo": "30", "tipo": "A", "beneficiario": "PEDRO", "valor": 36000},
            {"codigo": "26", "tipo": "T", "valor": 8000},
        ],
    )

    # 29-33 carnê-leão (POC)
    add(
        "c29-cl-aluguel",
        "Sem emprego; aluguel recebido de pessoa física R$ 3.000/mês o ano todo, sem DARF pago.",
        ["carne-leao"],
        carne_leao=meses(alugueis=3000),
    )
    add(
        "c30-cl-aluguel-darf",
        "Salário R$ 6.000/mês e aluguel de PF R$ 2.500/mês, com carnê-leão de R$ 300/mês pago.",
        ["carne-leao", "multiplas-fontes"],
        rendimentos_pj=[emprego(6000)],
        carne_leao=meses(alugueis=2500, darf_pago=300),
    )
    add(
        "c31-cl-autonomo-livro",
        "Psicólogo autônomo: recebe R$ 9.000/mês de pacientes PF; livro-caixa R$ 2.000/mês; INSS R$ 800/mês; DARF R$ 1.000/mês.",
        ["carne-leao", "livro-caixa"],
        carne_leao=meses(pessoa_fisica=9000, livro_caixa=2000, previdencia=800, darf_pago=1000),
    )
    add(
        "c32-cl-exterior-zero",
        "Sem emprego; recebe de PF R$ 1.500/mês (abaixo da faixa) sem DARF.",
        ["carne-leao", "isento-faixa"],
        carne_leao=meses(pessoa_fisica=1500),
    )
    add(
        "c33-cl-misto-saude",
        "Médica: salário R$ 8.000/mês + consultório PF R$ 12.000/mês, livro-caixa R$ 4.000/mês, DARF R$ 2.000/mês; plano R$ 7.200.",
        ["carne-leao", "livro-caixa", "saude"],
        rendimentos_pj=[emprego(8000)],
        carne_leao=meses(pessoa_fisica=12000, livro_caixa=4000, darf_pago=2000),
        pagamentos=[{"codigo": "26", "tipo": "T", "valor": 7200}],
    )

    # 34-36 distratores isentos / exclusivos (POC)
    add(
        "c34-isentos-dividendos",
        "Salário R$ 9.000/mês; também recebeu R$ 80.000 de dividendos e R$ 3.000 de poupança (isentos).",
        ["isentos", "distrator"],
        rendimentos_pj=[emprego(9000)],
        isentos_informativos=[{"tipo": "lucros_dividendos", "valor": 80000}, {"tipo": "poupanca", "valor": 3000}],
    )
    add(
        "c35-exclusiva-plr",
        "Salário R$ 7.000/mês; PLR de R$ 15.000 (tributação exclusiva) e 13º.",
        ["exclusiva", "distrator"],
        rendimentos_pj=[emprego(7000)],
        exclusivos_informativos=[{"tipo": "plr", "valor": 15000, "irrf": 1250.00}],
    )
    add(
        "c36-isento-fgts",
        "Salário R$ 4.800/mês; sacou R$ 20.000 de FGTS na demissão (isento).",
        ["isentos", "distrator"],
        rendimentos_pj=[emprego(4800)],
        isentos_informativos=[{"tipo": "fgts", "valor": 20000}],
    )

    # 37-42 mistos / fronteira simplificado x completo (POC)
    add(
        "c37-fronteira-1",
        "Salário R$ 7.000/mês; um filho; plano de saúde R$ 4.500; escola R$ 3.000.",
        ["fronteira", "dependentes", "saude", "educacao"],
        rendimentos_pj=[emprego(7000, 1)],
        dependentes=[{"nome": "ANA", "nascimento": "10/05/2017", "codigo": "21"}],
        pagamentos=[
            {"codigo": "26", "tipo": "T", "valor": 4500},
            {"codigo": "01", "tipo": "D", "beneficiario": "ANA", "valor": 3000},
        ],
    )
    add(
        "c38-fronteira-2",
        "Salário R$ 7.000/mês; um filho; plano de saúde R$ 6.500; escola R$ 3.561,50.",
        ["fronteira", "dependentes", "saude", "educacao"],
        rendimentos_pj=[emprego(7000, 1)],
        dependentes=[{"nome": "ANA", "nascimento": "10/05/2017", "codigo": "21"}],
        pagamentos=[
            {"codigo": "26", "tipo": "T", "valor": 6500},
            {"codigo": "01", "tipo": "D", "beneficiario": "ANA", "valor": 3561.50},
        ],
    )
    add(
        "c39-familia-completa",
        "Salário R$ 20.000/mês; cônjuge e dois filhos dependentes; plano R$ 18.000; escolas R$ 30.000 cada; PGBL R$ 30.000.",
        ["fronteira", "dependentes", "saude", "educacao", "pgbl", "teto"],
        rendimentos_pj=[emprego(20000, 3)],
        dependentes=[
            {"nome": "MARIA", "nascimento": "01/01/1991", "codigo": "11"},
            {"nome": "ANA", "nascimento": "10/05/2017", "codigo": "21"},
            {"nome": "BIA", "nascimento": "02/02/2014", "codigo": "21"},
        ],
        pagamentos=[
            {"codigo": "26", "tipo": "T", "valor": 18000},
            {"codigo": "01", "tipo": "D", "beneficiario": "ANA", "valor": 30000},
            {"codigo": "01", "tipo": "D", "beneficiario": "BIA", "valor": 30000},
            {"codigo": "36", "tipo": "T", "valor": 30000},
        ],
    )
    add(
        "c40-dois-empregos-baixo",
        "Dois empregos de R$ 2.200/mês cada (nenhum retém IR sozinho).",
        ["multiplas-fontes", "tabela"],
        rendimentos_pj=[emprego(2200), emprego(2200, 0, "33000167000101")],
    )
    add(
        "c41-alta-renda-tudo",
        "Salário R$ 35.000/mês; aluguel PF R$ 6.000/mês com DARF R$ 1.200/mês; PGBL R$ 60.000; médico R$ 15.000.",
        ["carne-leao", "pgbl", "teto", "saude"],
        rendimentos_pj=[emprego(35000)],
        carne_leao=meses(alugueis=6000, darf_pago=1200),
        pagamentos=[{"codigo": "36", "tipo": "T", "valor": 60000}, {"codigo": "10", "tipo": "T", "valor": 15000}],
    )
    add(
        "c42-limite-isencao",
        "Salário de R$ 2.428,80/mês o ano todo, sem INSS informado (estagiário).",
        ["tabela", "isento-faixa"],
        rendimentos_pj=[{"cnpj": "11222333000181", "rendimento": 29145.60, "prev_oficial": 0, "irrf": 0}],
    )

    # ===== NOVOS CASOS (c43..c104): 62 casos adicionais = 104 no total =====

    # 43-52: Dependentes com rendimentos tributáveis de PJ
    add(
        "c43-dep-renda-estagio",
        "Titular R$ 8.000/mês; filha universitária (22 anos) com estágio de R$ 1.500/mês (sem INSS nem IRRF).",
        ["dependente-com-renda", "dependentes"],
        rendimentos_pj=[emprego(8000, 1)],
        dependentes=[{"nome": "LUISA", "nascimento": "11/11/2003", "codigo": "22"}],
        rendimentos_pj_dependentes=[{"dependente": "LUISA", "cnpj": "33000167000101", "rendimento": 18000.00, "prev_oficial": 0, "irrf": 0}],
    )
    add(
        "c44-dep-renda-conjuge-clt",
        "Titular R$ 10.000/mês; cônjuge dependente com emprego CLT de R$ 3.500/mês.",
        ["dependente-com-renda", "dependentes"],
        rendimentos_pj=[emprego(10000, 1)],
        dependentes=[{"nome": "MARIA", "nascimento": "01/01/1991", "codigo": "11"}],
        rendimentos_pj_dependentes=[dict({"dependente": "MARIA"}, **emprego(3500, 0, "33000167000101"))],
    )
    add(
        "c45-dep-renda-conjuge-saude",
        "Titular R$ 12.000/mês; cônjuge dependente com salário R$ 2.800/mês e despesa hospitalar R$ 18.000.",
        ["dependente-com-renda", "saude", "completa"],
        rendimentos_pj=[emprego(12000, 1)],
        dependentes=[{"nome": "MARIA", "nascimento": "01/01/1991", "codigo": "11"}],
        rendimentos_pj_dependentes=[dict({"dependente": "MARIA"}, **emprego(2800, 0, "33000167000101"))],
        pagamentos=[{"codigo": "21", "tipo": "D", "beneficiario": "MARIA", "valor": 18000}],
    )
    add(
        "c46-dep-renda-2deps",
        "Titular R$ 9.000/mês; cônjuge (R$ 2.500/mês) e filha universitária (R$ 1.800/mês) ambos com renda PJ.",
        ["dependente-com-renda", "multiplas-fontes"],
        rendimentos_pj=[emprego(9000, 2)],
        dependentes=[
            {"nome": "MARIA", "nascimento": "01/01/1991", "codigo": "11"},
            {"nome": "LUISA", "nascimento": "11/11/2003", "codigo": "22"},
        ],
        rendimentos_pj_dependentes=[
            dict({"dependente": "MARIA"}, **emprego(2500, 0, "33000167000101")),
            {"dependente": "LUISA", "cnpj": "44000167000102", "rendimento": 21600.00, "prev_oficial": 1800.00, "irrf": 0},
        ],
    )
    add(
        "c47-dep-renda-pgbl-teto",
        "Titular R$ 10.000/mês + cônjuge dependente R$ 5.000/mês; PGBL R$ 25.000 (teto 12% incide sobre soma titular+dependente).",
        ["dependente-com-renda", "pgbl", "teto"],
        rendimentos_pj=[emprego(10000, 1)],
        dependentes=[{"nome": "MARIA", "nascimento": "01/01/1991", "codigo": "11"}],
        rendimentos_pj_dependentes=[dict({"dependente": "MARIA"}, **emprego(5000, 0, "33000167000101"))],
        pagamentos=[{"codigo": "36", "tipo": "T", "valor": 25000}],
    )
    add(
        "c48-dep-renda-com-irrf",
        "Titular R$ 6.000/mês; cônjuge dependente R$ 6.000/mês com IRRF retido na fonte.",
        ["dependente-com-renda", "multiplas-fontes"],
        rendimentos_pj=[emprego(6000, 1)],
        dependentes=[{"nome": "MARIA", "nascimento": "01/01/1991", "codigo": "11"}],
        rendimentos_pj_dependentes=[dict({"dependente": "MARIA"}, **emprego(6000, 0, "33000167000101"))],
    )
    add(
        "c49-dep-renda-faculdade",
        "Titular R$ 7.500/mês; filho universitário R$ 2.000/mês + faculdade dele R$ 14.000/ano.",
        ["dependente-com-renda", "educacao", "teto"],
        rendimentos_pj=[emprego(7500, 1)],
        dependentes=[{"nome": "LUCAS", "nascimento": "05/03/2003", "codigo": "22"}],
        rendimentos_pj_dependentes=[dict({"dependente": "LUCAS"}, **emprego(2000, 0, "33000167000101"))],
        pagamentos=[{"codigo": "01", "tipo": "D", "beneficiario": "LUCAS", "valor": 14000}],
    )
    add(
        "c50-dep-renda-baixa-titular",
        "Titular R$ 2.500/mês; cônjuge dependente R$ 2.500/mês (juntos superam teto de isenção).",
        ["dependente-com-renda", "tabela"],
        rendimentos_pj=[emprego(2500, 1)],
        dependentes=[{"nome": "MARIA", "nascimento": "01/01/1991", "codigo": "11"}],
        rendimentos_pj_dependentes=[dict({"dependente": "MARIA"}, **emprego(2500, 0, "33000167000101"))],
    )
    add(
        "c51-dep-renda-2fontes-dep",
        "Titular R$ 11.000/mês; cônjuge dependente com dois empregos de meio período (R$ 1.800 e R$ 1.600/mês).",
        ["dependente-com-renda", "multiplas-fontes"],
        rendimentos_pj=[emprego(11000, 1)],
        dependentes=[{"nome": "MARIA", "nascimento": "01/01/1991", "codigo": "11"}],
        rendimentos_pj_dependentes=[
            dict({"dependente": "MARIA"}, **emprego(1800, 0, "33000167000101")),
            dict({"dependente": "MARIA"}, **emprego(1600, 0, "44000167000102")),
        ],
    )
    add(
        "c52-dep-renda-pai-pensao",
        "Titular R$ 16.000/mês; pai dependente com rendimento tributável de R$ 20.000/ano + despesas médicas do pai R$ 22.000.",
        ["dependente-com-renda", "saude", "completa"],
        rendimentos_pj=[emprego(16000, 1)],
        dependentes=[{"nome": "JOSE", "nascimento": "01/01/1955", "codigo": "31"}],
        rendimentos_pj_dependentes=[{"dependente": "JOSE", "cnpj": "33000167000101", "rendimento": 20000.00, "prev_oficial": 0, "irrf": 0}],
        pagamentos=[{"codigo": "10", "tipo": "D", "beneficiario": "JOSE", "valor": 22000}],
    )

    # 53-57: Carnê-leão / PF de dependente
    add(
        "c53-dep-cl-aluguel",
        "Titular R$ 9.000/mês; cônjuge dependente recebe aluguel PF R$ 2.000/mês.",
        ["dependente-com-renda", "carne-leao"],
        rendimentos_pj=[emprego(9000, 1)],
        dependentes=[{"nome": "MARIA", "nascimento": "01/01/1991", "codigo": "11"}],
        carne_leao_dependentes=[dict({"dependente": "MARIA"}, **m) for m in meses(alugueis=2000)],
    )
    add(
        "c54-dep-cl-autonomo-livro",
        "Titular R$ 14.000/mês; cônjuge dentista autônoma dependente: PF R$ 5.000/mês, livro-caixa R$ 1.500/mês, INSS R$ 500/mês, DARF R$ 200/mês.",
        ["dependente-com-renda", "carne-leao", "livro-caixa"],
        rendimentos_pj=[emprego(14000, 1)],
        dependentes=[{"nome": "MARIA", "nascimento": "01/01/1991", "codigo": "11"}],
        carne_leao_dependentes=[
            dict({"dependente": "MARIA"}, **m)
            for m in meses(pessoa_fisica=5000, livro_caixa=1500, previdencia=500, darf_pago=200)
        ],
    )
    add(
        "c55-dep-cl-parcial-6meses",
        "Titular R$ 8.000/mês; filho universitário dependente dá aulas particulares PF R$ 1.200/mês por 6 meses.",
        ["dependente-com-renda", "carne-leao"],
        rendimentos_pj=[emprego(8000, 1)],
        dependentes=[{"nome": "LUCAS", "nascimento": "05/03/2003", "codigo": "22"}],
        carne_leao_dependentes=[{"dependente": "LUCAS", "mes": m, "pessoa_fisica": 1200} for m in range(7, 13)],
    )
    add(
        "c56-dep-cl-e-titular-cl",
        "Titular e cônjuge dependente recebem aluguéis PF (R$ 4.000/mês titular e R$ 2.500/mês cônjuge) com DARFs pagos.",
        ["dependente-com-renda", "carne-leao"],
        dependentes=[{"nome": "MARIA", "nascimento": "01/01/1991", "codigo": "11"}],
        carne_leao=meses(alugueis=4000, darf_pago=250),
        carne_leao_dependentes=[dict({"dependente": "MARIA"}, **m) for m in meses(alugueis=2500, darf_pago=50)],
    )
    add(
        "c57-dep-cl-pj-misto",
        "Titular R$ 10.000/mês; cônjuge dependente com PJ R$ 2.000/mês + aluguel PF R$ 1.500/mês; plano R$ 10.000.",
        ["dependente-com-renda", "carne-leao", "saude"],
        rendimentos_pj=[emprego(10000, 1)],
        dependentes=[{"nome": "MARIA", "nascimento": "01/01/1991", "codigo": "11"}],
        rendimentos_pj_dependentes=[dict({"dependente": "MARIA"}, **emprego(2000, 0, "33000167000101"))],
        carne_leao_dependentes=[dict({"dependente": "MARIA"}, **m) for m in meses(alugueis=1500)],
        pagamentos=[{"codigo": "26", "tipo": "T", "valor": 10000}],
    )

    # 58-67: RRA — Rendimentos Recebidos Acumuladamente (art. 12-A da Lei 7.713/1988)
    add(
        "c58-rra-exclusiva-24m",
        "Salário R$ 8.000/mês + RRA de R$ 100.000 referente a 24 meses (tributação exclusiva na fonte, recebido em jun/2025).",
        ["rra", "exclusiva"],
        rendimentos_pj=[emprego(8000)],
        rra=[{"opcao": "exclusiva", "rendimento": 100000.00, "prev_oficial": 0, "pensao": 0, "irrf": 6288.24, "mes_recebimento": 6, "num_meses": 24}],
    )
    add(
        "c59-rra-exclusiva-isento",
        "Salário R$ 5.000/mês + RRA de R$ 40.000 referente a 20 meses (R$ 2.000/mês — faixa isenta da tabela RRA).",
        ["rra", "isento-faixa"],
        rendimentos_pj=[emprego(5000)],
        rra=[{"opcao": "exclusiva", "rendimento": 40000.00, "prev_oficial": 0, "pensao": 0, "irrf": 0, "mes_recebimento": 8, "num_meses": 20}],
    )
    add(
        "c60-rra-exclusiva-prev-pensao",
        "Salário R$ 10.000/mês + RRA R$ 180.000 (36 meses) com previdência R$ 12.000 e pensão R$ 18.000 (tributação exclusiva).",
        ["rra", "exclusiva"],
        rendimentos_pj=[emprego(10000)],
        rra=[{"opcao": "exclusiva", "rendimento": 180000.00, "prev_oficial": 12000.00, "pensao": 18000.00, "irrf": 10000.00, "mes_recebimento": 10, "num_meses": 36}],
    )
    add(
        "c61-rra-exclusiva-60m",
        "Salário R$ 15.000/mês + RRA de R$ 320.000 referente a 60 meses (exclusiva).",
        ["rra", "exclusiva"],
        rendimentos_pj=[emprego(15000)],
        rra=[{"opcao": "exclusiva", "rendimento": 320000.00, "prev_oficial": 15000.00, "pensao": 0, "irrf": 30000.00, "mes_recebimento": 11, "num_meses": 60}],
    )
    add(
        "c62-rra-exclusiva-6m",
        "Salário R$ 6.000/mês + RRA de R$ 30.000 referente a 6 meses (exclusiva, recebido em jul/2025).",
        ["rra", "exclusiva"],
        rendimentos_pj=[emprego(6000)],
        rra=[{"opcao": "exclusiva", "rendimento": 30000.00, "prev_oficial": 2400.00, "pensao": 0, "irrf": 2000.00, "mes_recebimento": 7, "num_meses": 6}],
    )
    add(
        "c63-rra-ajuste-anual",
        "Sem emprego; RRA de R$ 60.000 (12 meses) com opção pelo Ajuste Anual e IRRF R$ 5.000 + despesa médica R$ 25.000.",
        ["rra", "completa", "saude"],
        rra=[{"opcao": "ajuste", "rendimento": 60000.00, "prev_oficial": 4000.00, "pensao": 0, "irrf": 5000.00, "mes_recebimento": 9, "num_meses": 12}],
        pagamentos=[{"codigo": "21", "tipo": "T", "valor": 25000}],
    )
    add(
        "c64-rra-ajuste-com-salario",
        "Salário R$ 4.000/mês + RRA R$ 36.000 (12 meses) na opção Ajuste Anual com previdência R$ 3.000 e IRRF R$ 2.500.",
        ["rra", "multiplas-fontes"],
        rendimentos_pj=[emprego(4000)],
        rra=[{"opcao": "ajuste", "rendimento": 36000.00, "prev_oficial": 3000.00, "pensao": 0, "irrf": 2500.00, "mes_recebimento": 6, "num_meses": 12}],
    )
    add(
        "c65-rra-ajuste-com-pensao",
        "Salário R$ 7.000/mês + RRA R$ 48.000 (12 meses) na opção Ajuste Anual com pensão alimentícia R$ 12.000 e IRRF R$ 4.000.",
        ["rra", "pensao"],
        rendimentos_pj=[emprego(7000)],
        rra=[{"opcao": "ajuste", "rendimento": 48000.00, "prev_oficial": 0, "pensao": 12000.00, "irrf": 4000.00, "mes_recebimento": 8, "num_meses": 12}],
    )
    add(
        "c66-rra-dois-exclusivos",
        "Salário R$ 9.000/mês + dois RRAs exclusivos (R$ 50.000/12m e R$ 80.000/24m).",
        ["rra", "exclusiva"],
        rendimentos_pj=[emprego(9000)],
        rra=[
            {"cnpj": "11222333000181", "opcao": "exclusiva", "rendimento": 50000.00, "prev_oficial": 3000.00, "pensao": 0, "irrf": 3000.00, "mes_recebimento": 6, "num_meses": 12},
            {"cnpj": "33000167000101", "opcao": "exclusiva", "rendimento": 80000.00, "prev_oficial": 0, "pensao": 0, "irrf": 2000.00, "mes_recebimento": 10, "num_meses": 24},
        ],
    )
    add(
        "c67-rra-misto-excl-e-ajuste",
        "Salário R$ 6.000/mês + um RRA exclusivo (R$ 90.000/30m) e outro RRA no ajuste anual (R$ 24.000/6m, IRRF R$ 1.800).",
        ["rra", "exclusiva", "multiplas-fontes"],
        rendimentos_pj=[emprego(6000)],
        rra=[
            {"cnpj": "11222333000181", "opcao": "exclusiva", "rendimento": 90000.00, "prev_oficial": 0, "pensao": 0, "irrf": 1500.00, "mes_recebimento": 7, "num_meses": 30},
            {"cnpj": "33000167000101", "opcao": "ajuste", "rendimento": 24000.00, "prev_oficial": 2000.00, "pensao": 0, "irrf": 1800.00, "mes_recebimento": 9, "num_meses": 6},
        ],
    )

    # 68-79: Viradas exatas de faixa AC 2025 e sensibilidade de arredondamento (truncar vs HALF_EVEN)
    viradas = [
        ("c68-virada-f1-exato", 28467.20, "Exatamente no teto da 1ª faixa isenta (R$ 28.467,20)."),
        ("c69-virada-f1-mais-1c", 28467.21, "1 centavo acima do teto da 1ª faixa (R$ 28.467,21)."),
        ("c70-virada-f2-exato", 33919.80, "Exatamente no teto da 2ª faixa (R$ 33.919,80)."),
        ("c71-virada-f2-mais-1c", 33919.81, "1 centavo acima do teto da 2ª faixa (R$ 33.919,81)."),
        ("c72-virada-f3-exato", 45012.60, "Exatamente no teto da 3ª faixa (R$ 45.012,60)."),
        ("c73-virada-f3-mais-1c", 45012.61, "1 centavo acima do teto da 3ª faixa (R$ 45.012,61)."),
        ("c74-virada-f4-exato", 55976.16, "Exatamente no teto da 4ª faixa (R$ 55.976,16)."),
        ("c75-virada-f4-mais-1c", 55976.17, "1 centavo acima do teto da 4ª faixa (R$ 55.976,17)."),
        ("c76-arred-centavo-f2", 31234.57, "Base com resto 0,775 centavo na 2ª faixa (diverge entre truncamento e HALF_EVEN)."),
        ("c77-arred-centavo-f3", 41111.17, "Base com resto 0,550 centavo na 3ª faixa (diverge entre truncamento e HALF_EVEN)."),
        ("c78-arred-centavo-f4", 51234.59, "Base com resto 0,275 centavo na 4ª faixa."),
        ("c79-arred-centavo-f5", 72345.67, "Base com resto 0,925 centavo na 5ª faixa (diverge entre truncamento e HALF_EVEN)."),
    ]
    for cid, rend_val, desc in viradas:
        add(
            cid,
            desc,
            ["tabela", "fronteira-faixa", "arredondamento"],
            rendimentos_pj=[{"cnpj": "11222333000181", "rendimento": rend_val, "prev_oficial": 0, "irrf": 0}],
        )

    # 80-104: Combinações complexas, múltiplas fontes, tetos e fronteiras simplificada x completa
    add(
        "c80-simplificado-teto-exato",
        "Rendimento de exatamente R$ 83.771,70 (20% = R$ 16.754,34, teto exato do desconto simplificado AC 2025).",
        ["simplificado", "teto", "fronteira"],
        rendimentos_pj=[{"cnpj": "11222333000181", "rendimento": 83771.70, "prev_oficial": 5000.00, "irrf": 9000.00}],
    )
    add(
        "c81-simplificado-teto-mais-10",
        "Rendimento de R$ 83.781,70 (logo acima do ponto de saturação do desconto simplificado).",
        ["simplificado", "teto"],
        rendimentos_pj=[{"cnpj": "11222333000181", "rendimento": 83781.70, "prev_oficial": 5000.00, "irrf": 9000.00}],
    )
    add(
        "c82-empate-simplificada-completa",
        "Deduções legais exatamente iguais ao desconto simplificado (R$ 16.754,34) sobre R$ 100.000.",
        ["fronteira", "simplificado", "completa"],
        rendimentos_pj=[{"cnpj": "11222333000181", "rendimento": 100000.00, "prev_oficial": 6754.34, "irrf": 14000.00}],
        pagamentos=[{"codigo": "10", "tipo": "T", "valor": 10000.00}],
    )
    add(
        "c83-completa-ganha-por-1-centavo",
        "Deduções legais de R$ 16.754,35 (1 centavo acima do teto simplificado) sobre R$ 100.000.",
        ["fronteira", "completa"],
        rendimentos_pj=[{"cnpj": "11222333000181", "rendimento": 100000.00, "prev_oficial": 6754.35, "irrf": 14000.00}],
        pagamentos=[{"codigo": "10", "tipo": "T", "valor": 10000.00}],
    )
    add(
        "c84-simplificada-ganha-por-1-centavo",
        "Deduções legais de R$ 16.754,33 (1 centavo abaixo do teto simplificado) sobre R$ 100.000.",
        ["fronteira", "simplificado"],
        rendimentos_pj=[{"cnpj": "11222333000181", "rendimento": 100000.00, "prev_oficial": 6754.33, "irrf": 14000.00}],
        pagamentos=[{"codigo": "10", "tipo": "T", "valor": 10000.00}],
    )
    add(
        "c85-tres-empregos-clt",
        "Professor com três vínculos PJ (R$ 4.500, R$ 3.800 e R$ 2.900/mês).",
        ["multiplas-fontes", "tabela"],
        rendimentos_pj=[
            emprego(4500, 0, "11222333000181"),
            emprego(3800, 0, "33000167000101"),
            emprego(2900, 0, "44000167000102"),
        ],
    )
    add(
        "c86-quatro-fontes-mais-pgbl",
        "Quatro fontes pagadoras PJ + PGBL R$ 30.000 + plano de saúde R$ 12.000.",
        ["multiplas-fontes", "pgbl", "teto", "saude"],
        rendimentos_pj=[
            emprego(5000, 0, "11222333000181"),
            emprego(4000, 0, "33000167000101"),
            emprego(3000, 0, "44000167000102"),
            emprego(2000, 0, "55000167000103"),
        ],
        pagamentos=[
            {"codigo": "36", "tipo": "T", "valor": 30000},
            {"codigo": "26", "tipo": "T", "valor": 12000},
        ],
    )
    add(
        "c87-saude-varios-reembolsos",
        "Salário R$ 14.000/mês; 4 recibos médicos com reembolsos parciais e um reembolso integral.",
        ["saude", "reembolso"],
        rendimentos_pj=[emprego(14000)],
        pagamentos=[
            {"codigo": "10", "tipo": "T", "valor": 5000, "nao_dedutivel": 5000},
            {"codigo": "11", "tipo": "T", "valor": 8500, "nao_dedutivel": 2300.50},
            {"codigo": "12", "tipo": "T", "valor": 7200, "nao_dedutivel": 1200.25},
            {"codigo": "13", "tipo": "T", "valor": 3600, "nao_dedutivel": 600.00},
            {"codigo": "21", "tipo": "T", "valor": 15000, "nao_dedutivel": 9000.00},
        ],
    )
    add(
        "c88-saude-exterior-hospital",
        "Salário R$ 18.000/mês; despesas médicas (cod 09 fonoaudiólogo, 14 terapeuta ocupacional, 22 clínica).",
        ["saude", "completa"],
        rendimentos_pj=[emprego(18000)],
        pagamentos=[
            {"codigo": "09", "tipo": "T", "valor": 4800},
            {"codigo": "14", "tipo": "T", "valor": 3600},
            {"codigo": "22", "tipo": "T", "valor": 11500},
        ],
    )
    add(
        "c89-instrucao-titular-3filhos-alimentando",
        "Salário R$ 22.000/mês; 3 filhos e 1 alimentando, todos com gastos de educação (alguns acima, outros abaixo do teto).",
        ["educacao", "teto", "dependentes", "pensao"],
        rendimentos_pj=[emprego(22000, 3)],
        dependentes=[
            {"nome": "ANA", "nascimento": "10/05/2017", "codigo": "21"},
            {"nome": "BIA", "nascimento": "02/02/2014", "codigo": "21"},
            {"nome": "CAIO", "nascimento": "20/09/2020", "codigo": "21"},
        ],
        pagamentos=[
            {"codigo": "01", "tipo": "T", "valor": 8000},
            {"codigo": "01", "tipo": "D", "beneficiario": "ANA", "valor": 18000},
            {"codigo": "01", "tipo": "D", "beneficiario": "BIA", "valor": 2900},
            {"codigo": "01", "tipo": "D", "beneficiario": "CAIO", "valor": 3561.50},
            {"codigo": "01", "tipo": "A", "beneficiario": "PEDRO", "valor": 9000},
            {"codigo": "30", "tipo": "A", "beneficiario": "PEDRO", "valor": 18000},
        ],
    )
    add(
        "c90-instrucao-exterior-cod02",
        "Salário R$ 16.000/mês; mestrado no exterior (código 02) de R$ 45.000 no ano (limitado ao teto individual).",
        ["educacao", "teto"],
        rendimentos_pj=[emprego(16000)],
        pagamentos=[{"codigo": "02", "tipo": "T", "valor": 45000}],
    )
    add(
        "c91-pensao-judicial-e-escritura",
        "Salário R$ 18.000/mês; pensão judicial R$ 24.000 (filho 1) e pensão por escritura pública R$ 15.000 (ex-cônjuge).",
        ["pensao", "completa"],
        rendimentos_pj=[emprego(18000)],
        pagamentos=[
            {"codigo": "30", "tipo": "A", "beneficiario": "PEDRO", "valor": 24000},
            {"codigo": "33", "tipo": "A", "beneficiario": "CARLA", "valor": 15000},
        ],
    )
    add(
        "c92-pensao-exterior-cod31-34",
        "Salário R$ 25.000/mês; pensão judicial no exterior (cod 31) R$ 30.000 e por escritura no exterior (cod 34) R$ 12.000.",
        ["pensao", "completa"],
        rendimentos_pj=[emprego(25000)],
        pagamentos=[
            {"codigo": "31", "tipo": "A", "beneficiario": "PEDRO", "valor": 30000},
            {"codigo": "34", "tipo": "A", "beneficiario": "CARLA", "valor": 12000},
        ],
    )
    add(
        "c93-deducoes-maiores-que-renda",
        "Salário R$ 4.000/mês e cirurgia particular de R$ 60.000 (deduções excedem rendimentos; base completa = 0).",
        ["saude", "completa", "base-zero"],
        rendimentos_pj=[emprego(4000)],
        pagamentos=[{"codigo": "21", "tipo": "T", "valor": 60000}],
    )
    add(
        "c94-carne-leao-sazonal-trimestral",
        "Consultor autônomo com recebimentos apenas em 4 meses do ano, livro-caixa e DARF pagos.",
        ["carne-leao", "livro-caixa"],
        carne_leao=[
            {"mes": 3, "pessoa_fisica": 18000, "livro_caixa": 3000, "previdencia": 900, "darf_pago": 2500},
            {"mes": 6, "pessoa_fisica": 22000, "livro_caixa": 4500, "previdencia": 900, "darf_pago": 3200},
            {"mes": 9, "pessoa_fisica": 15000, "livro_caixa": 2000, "previdencia": 900, "darf_pago": 1800},
            {"mes": 12, "pessoa_fisica": 25000, "livro_caixa": 5000, "previdencia": 900, "darf_pago": 4000},
        ],
    )
    add(
        "c95-carne-leao-outros-exterior",
        "Desenvolvedor freelancer recebendo do exterior (`outros` R$ 15.000/mês) com DARF mensal R$ 3.100 e INSS próprio R$ 900/mês.",
        ["carne-leao"],
        carne_leao=meses(outros=15000, previdencia=900, darf_pago=3100),
    )
    add(
        "c96-carne-leao-mais-pgbl",
        "Dentista autônoma PF R$ 14.000/mês, livro-caixa R$ 3.500/mês, INSS R$ 900/mês, DARF R$ 1.800/mês + PGBL R$ 25.000.",
        ["carne-leao", "livro-caixa", "pgbl", "teto"],
        carne_leao=meses(pessoa_fisica=14000, livro_caixa=3500, previdencia=900, darf_pago=1800),
        pagamentos=[{"codigo": "36", "tipo": "T", "valor": 25000}],
    )
    add(
        "c97-pgbl-multiplos-aportes",
        "Salário R$ 15.000/mês; dois planos PGBL diferentes (R$ 12.000 e R$ 15.000 — soma excede 12% de R$ 180.000).",
        ["pgbl", "teto"],
        rendimentos_pj=[emprego(15000)],
        pagamentos=[
            {"codigo": "36", "tipo": "T", "valor": 12000},
            {"codigo": "36", "tipo": "T", "valor": 15000},
        ],
    )
    add(
        "c98-restituicao-total-irrf",
        "Salário R$ 5.000/mês com IRRF retido alto (R$ 4.000) e despesas médicas R$ 35.000 (restituição total do IRRF).",
        ["saude", "completa", "restituicao"],
        rendimentos_pj=[{"cnpj": "11222333000181", "rendimento": 60000.00, "prev_oficial": 6000.00, "irrf": 4000.00}],
        pagamentos=[{"codigo": "21", "tipo": "T", "valor": 35000}],
    )
    add(
        "c99-imposto-pagar-sem-retencao",
        "Dois empregos sem retenção de IRRF e aluguel PF sem DARF (alto saldo a pagar).",
        ["multiplas-fontes", "carne-leao", "saldo-pagar"],
        rendimentos_pj=[
            {"cnpj": "11222333000181", "rendimento": 30000.00, "prev_oficial": 2400.00, "irrf": 0},
            {"cnpj": "33000167000101", "rendimento": 28000.00, "prev_oficial": 2200.00, "irrf": 0},
        ],
        carne_leao=meses(alugueis=2000),
    )
    add(
        "c100-familia-numerosa-5deps",
        "Salário R$ 13.500/mês; cônjuge e 4 filhos dependentes, plano de saúde R$ 14.000, escolas R$ 6.000 para cada filho.",
        ["dependentes", "saude", "educacao", "teto", "completa"],
        rendimentos_pj=[emprego(13500, 5)],
        dependentes=[
            {"nome": "MARIA", "nascimento": "01/01/1991", "codigo": "11"},
            {"nome": "ANA", "nascimento": "10/05/2017", "codigo": "21"},
            {"nome": "BIA", "nascimento": "02/02/2014", "codigo": "21"},
            {"nome": "CAIO", "nascimento": "20/09/2020", "codigo": "21"},
            {"nome": "DAVI", "nascimento": "14/06/2022", "codigo": "21"},
        ],
        pagamentos=[
            {"codigo": "26", "tipo": "T", "valor": 14000},
            {"codigo": "01", "tipo": "D", "beneficiario": "ANA", "valor": 6000},
            {"codigo": "01", "tipo": "D", "beneficiario": "BIA", "valor": 6000},
            {"codigo": "01", "tipo": "D", "beneficiario": "CAIO", "valor": 6000},
            {"codigo": "01", "tipo": "D", "beneficiario": "DAVI", "valor": 6000},
        ],
    )
    add(
        "c101-centavos-quebrados-tudo",
        "Valores com centavos não inteiros em todos os campos (rendimento, INSS, IRRF, saúde, reembolso, instrução, PGBL).",
        ["arredondamento", "saude", "educacao", "pgbl", "reembolso"],
        rendimentos_pj=[{"cnpj": "11222333000181", "rendimento": 117389.47, "prev_oficial": 9876.53, "irrf": 15432.19}],
        dependentes=[{"nome": "ANA", "nascimento": "10/05/2017", "codigo": "21"}],
        pagamentos=[
            {"codigo": "10", "tipo": "T", "valor": 7891.23, "nao_dedutivel": 1234.56},
            {"codigo": "01", "tipo": "D", "beneficiario": "ANA", "valor": 3561.49},
            {"codigo": "36", "tipo": "T", "valor": 15000.77},
        ],
    )
    add(
        "c102-renda-muito-alta-1M",
        "Executivo com renda tributável de R$ 1.200.000/ano, 2 dependentes, PGBL R$ 150.000 (teto R$ 144.000), saúde R$ 48.000, pensão R$ 120.000.",
        ["alta-renda", "pgbl", "teto", "saude", "pensao", "dependentes"],
        rendimentos_pj=[{"cnpj": "11222333000181", "rendimento": 1200000.00, "prev_oficial": 10767.72, "irrf": 280000.00}],
        dependentes=[
            {"nome": "ANA", "nascimento": "10/05/2017", "codigo": "21"},
            {"nome": "BIA", "nascimento": "02/02/2014", "codigo": "21"},
        ],
        pagamentos=[
            {"codigo": "36", "tipo": "T", "valor": 150000},
            {"codigo": "26", "tipo": "T", "valor": 48000},
            {"codigo": "30", "tipo": "A", "beneficiario": "PEDRO", "valor": 120000},
            {"codigo": "01", "tipo": "D", "beneficiario": "ANA", "valor": 40000},
            {"codigo": "01", "tipo": "D", "beneficiario": "BIA", "valor": 40000},
        ],
    )
    add(
        "c103-zero-rendimento",
        "Declaração sem rendimentos tributáveis (apenas isentos informativos), testando piso zero em todos os campos.",
        ["base-zero", "isentos", "distrator"],
        isentos_informativos=[{"tipo": "poupanca", "valor": 12000}],
    )
    add(
        "c104-tudo-combinado",
        "Caso completo: 2 empregos titular + emprego dependente + carnê-leão titular e dependente + RRA exclusivo + saúde com reembolso + instrução + PGBL + pensão.",
        ["dependente-com-renda", "carne-leao", "rra", "saude", "reembolso", "educacao", "pgbl", "pensao", "teto"],
        rendimentos_pj=[emprego(12000, 2), emprego(4000, 0, "33000167000101")],
        dependentes=[
            {"nome": "MARIA", "nascimento": "01/01/1991", "codigo": "11"},
            {"nome": "ANA", "nascimento": "10/05/2017", "codigo": "21"},
        ],
        rendimentos_pj_dependentes=[dict({"dependente": "MARIA"}, **emprego(3000, 0, "44000167000102"))],
        carne_leao=meses(alugueis=2000, darf_pago=150),
        carne_leao_dependentes=[{"dependente": "MARIA", "mes": m, "pessoa_fisica": 1000} for m in range(1, 7)],
        rra=[{"opcao": "exclusiva", "rendimento": 72000.00, "prev_oficial": 4000.00, "pensao": 0, "irrf": 2500.00, "mes_recebimento": 8, "num_meses": 24}],
        pagamentos=[
            {"codigo": "26", "tipo": "T", "valor": 14400},
            {"codigo": "10", "tipo": "D", "beneficiario": "ANA", "valor": 4500, "nao_dedutivel": 1500},
            {"codigo": "01", "tipo": "D", "beneficiario": "ANA", "valor": 18000},
            {"codigo": "36", "tipo": "T", "valor": 35000},
            {"codigo": "30", "tipo": "A", "beneficiario": "PEDRO", "valor": 18000},
        ],
    )

    return casos


def main() -> None:
    destino = Path(__file__).resolve().parent / "casos" / "entradas.json"
    destino.parent.mkdir(parents=True, exist_ok=True)
    casos = gerar_todos_casos()
    destino.write_text(json.dumps(casos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"gravado {destino} ({len(casos)} casos)")


if __name__ == "__main__":
    main()
