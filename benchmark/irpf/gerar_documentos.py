#!/usr/bin/env python3
"""Gerador determinístico de pacotes de documentos realistas do benchmark IRPF (AC 2025 / Ex. 2026).

A partir de `benchmark/irpf/casos/entradas.json`, gera para cada caso um pacote de documentos
separados em arquivos (texto e PDF multipágina A4), além da extração determinística de texto
dos PDFs via `pdftotext` e de um manifesto com ID opaco e hashes SHA-256 fora do prompt.

Base normativa conferida para o Comprovante de Rendimentos Pagos e de IRRF:
  - Instrução Normativa RFB nº 2.060, de 13 de dezembro de 2021 (DOU de 15/12/2021, seção 1,
    p. 86; vigência a partir de 01/01/2022), Anexos I e II.
  - Consulta oficial na Receita Federal (visão multivigente sem alterações supervenientes ao
    modelo dos Quadros 1 a 8):
    https://normasinternet2.receita.fazenda.gov.br/#/consulta/externa/122177
  - Nota sobre o cabeçalho ministerial: o formulário original da IN RFB nº 2.060/2021 trazia
    "Ministério da Economia"; utiliza-se "Ministério da Fazenda" após a reorganização
    ministerial da MP nº 1.154/2023 convertida na Lei nº 14.600/2023.

Regras de integridade (verificadas mecanicamente na geração):
  - Nenhum arquivo do pacote contém slug de caso (`c01-...`), código de pagamento PGD (`01`,
    `26`, `30`, `36`, ...), código de dependência PGD (`11`, `21`, `22`, `31`), sigla de tipo
    (`T`/`D`/`A`), a expressão "parcela não dedutível" ou caminhos do repositório/gabarito.
  - O vínculo `id_opaco <-> caso_id` existe apenas no `manifesto.json` gravado fora de `pacotes/`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import sys
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

from pdf_multipagina import (
    escrever_pdf_multipagina,
    extrair_texto_pdf,
    localizar_pdftotext,
    sha256_bytes,
)

DIR_BENCH = Path(__file__).resolve().parent
ENTRADAS_PADRAO = DIR_BENCH / "casos" / "entradas.json"
SAIDA_PADRAO = Path.home() / ".cache" / "ci-tmp" / "irpf-documentos"
MANIFESTO_VERSIONADO = DIR_BENCH / "documentos-manifesto.json"

VERSAO_GERADOR = "1.0.0"
SEMENTE_PADRAO = 20260430
FONTE_LEIAUTE = (
    "IN RFB nº 2.060, de 13/12/2021 (DOU 15/12/2021, seção 1, p. 86), Anexos I e II — "
    "https://normasinternet2.receita.fazenda.gov.br/#/consulta/externa/122177"
)

MESES_PT = [
    "",
    "Janeiro",
    "Fevereiro",
    "Março",
    "Abril",
    "Maio",
    "Junho",
    "Julho",
    "Agosto",
    "Setembro",
    "Outubro",
    "Novembro",
    "Dezembro",
]

MESES_ABREV = [
    "",
    "JAN",
    "FEV",
    "MAR",
    "ABR",
    "MAI",
    "JUN",
    "JUL",
    "AGO",
    "SET",
    "OUT",
    "NOV",
    "DEZ",
]

NOMES_TITULAR = [
    "CARLOS EDUARDO",
    "FERNANDA CRISTINA",
    "RODRIGO HENRIQUE",
    "PATRICIA APARECIDA",
    "MARCELO AUGUSTO",
    "JULIANA BEATRIZ",
    "RAFAEL VINICIUS",
    "CAMILA HELENA",
    "GUSTAVO ROBERTO",
    "LARISSA GABRIELA",
    "TIAGO ALEXANDRE",
    "RENATA CAROLINA",
    "ANDRE LUIZ",
    "BRUNA LETICIA",
    "FELIPE LEONARDO",
    "VANESSA REGINA",
    "DANIEL RICARDO",
    "ALINE CRISTINA",
    "BRUNO CESAR",
    "TATIANA MARA",
]

SOBRENOMES = [
    "ALMEIDA",
    "BARBOSA",
    "CARDOSO",
    "CAVALCANTI",
    "COSTA",
    "DUARTE",
    "FERREIRA",
    "GOMES",
    "LIMA",
    "MARTINS",
    "MENDES",
    "MONTEIRO",
    "MOREIRA",
    "NOGUEIRA",
    "OLIVEIRA",
    "PEREIRA",
    "RIBEIRO",
    "ROCHA",
    "SANTANA",
    "TEIXEIRA",
]

SEGUNDOS_NOMES_DEP = {
    "ANA": "CLARA",
    "BIA": "FERNANDA",
    "CAIO": "HENRIQUE",
    "DAVI": "LUCAS",
    "JOSE": "ANTONIO",
    "LUCAS": "GABRIEL",
    "LUISA": "MANUELA",
    "MARIA": "EDUARDA",
    "PEDRO": "HENRIQUE",
    "CARLA": "REGINA",
}

RELACAO_DEPENDENCIA = {
    "11": "Cônjuge ou companheiro(a)",
    "21": "Filho(a) ou enteado(a) até 21 anos",
    "22": "Filho(a) universitário(a) ou em escola técnica, até 24 anos",
    "31": "Pais, avós ou bisavós",
}

EMPRESAS_POR_CNPJ = {
    "11222333000181": "HORIZONTE SISTEMAS E ENGENHARIA LTDA",
    "33000167000101": "ATLANTICO SERVICOS CORPORATIVOS S.A.",
    "44000167000102": "VALE VERDE COMERCIO E LOGISTICA LTDA",
    "55000167000103": "PLANALTO CONSULTORIA EMPRESARIAL LTDA",
}

OPERADORAS_SAUDE = [
    ("SAUDE INTEGRAL ASSISTENCIA MEDICA S.A.", "41852369", "ANS 359017"),
    ("VIDA PLENA OPERADORA DE PLANOS DE SAUDE LTDA", "52741963", "ANS 412894"),
    ("MERIDIONAL SAUDE SUPLEMENTAR S.A.", "63918274", "ANS 387412"),
]

SEGURADORAS_PGBL = [
    ("FUTURO PREV PREVIDENCIA COMPLEMENTAR S.A.", "74125896", "SUSEP 15414.900112/2020-41"),
    ("HORIZONTE VIDA E PREVIDENCIA S.A.", "85236914", "SUSEP 15414.900874/2021-19"),
    ("PATRIMONIO SEGUROS E PREVIDENCIA S.A.", "96314785", "SUSEP 15414.901245/2022-88"),
]

BANCOS_DISTRATORES = [
    ("BANCO MERIDIONAL S.A.", "60701190"),
    ("BANCO ATLANTICO MULTIPLO S.A.", "61186680"),
    ("BANCO SUL-BRASILEIRO S.A.", "62421979"),
]

ESCOLAS_BRASIL = [
    ("COLEGIO SANTO AGOSTINHO DE ENSINO BASICO LTDA", "Ensino Fundamental"),
    ("INSTITUTO EDUCACIONAL PARQUE DAS ARTES LTDA", "Ensino Fundamental e Médio"),
    ("UNIVERSIDADE PAULISTA DE CIENCIAS APLICADAS S.A.", "Ensino Superior — Graduação"),
    ("ESCOLA SUPERIOR DE GESTAO E NEGOCIOS LTDA", "Pós-Graduação Lato Sensu (MBA)"),
    ("CENTRO TECNICO PROFISSIONALIZANTE ESTADUAL LTDA", "Educação Profissional — Curso Técnico"),
]

UNIVERSIDADES_EXTERIOR = [
    ("EUROPEAN GRADUATE SCHOOL OF ECONOMICS — LISBOA, PORTUGAL", "Mestrado Acadêmico no Exterior"),
    ("NORTHERN INSTITUTE OF MANAGEMENT — TORONTO, CANADA", "Pós-Graduação Stricto Sensu no Exterior"),
]

HOSPITAIS_BRASIL = [
    "HOSPITAL SANTA CLARA DE CLINICAS E CIRURGIAS S.A.",
    "CENTRO MEDICO HOSPITALAR SAO GABRIEL LTDA",
    "CLINICA HOSPITALAR ESPERANCA E DIAGNOSTICOS S.A.",
]

CLINICAS_EXTERIOR = [
    "CENTRAL MEDICAL CLINIC — MIAMI, ESTADOS UNIDOS DA AMERICA",
    "INSTITUT MEDICAL EUROPEEN — MADRI, ESPANHA",
]

PROFISSIONAIS_SAUDE = {
    "09": ("Fonoaudiólogo(a)", "CRFa 2-18492", "sessões de fonoaudiologia clínica"),
    "10": ("Médico(a)", "CRM/SP 148920", "consultas e procedimentos médicos"),
    "11": ("Cirurgião(ã)-Dentista", "CRO/SP 94318", "tratamento odontológico restaurador e preventivo"),
    "12": ("Psicólogo(a)", "CRP 06/129481", "sessões semanais de psicoterapia clínica"),
    "13": ("Fisioterapeuta", "CREFITO-3/184210-F", "sessões de fisioterapia motora e reabilitação"),
    "14": ("Terapeuta Ocupacional", "CREFITO-3/19834-TO", "sessões de terapia ocupacional clínica"),
}

NOMES_PROFISSIONAIS = [
    "DR. HENRIQUE BASTOS FERRAZ",
    "DRA. BEATRIZ NOGUEIRA CAMPOS",
    "DR. MAURICIO TAVARES MOURA",
    "DRA. SILVIA REGINA PACHECO",
    "DR. EDUARDO LOPES AZEVEDO",
    "DRA. CLARICE MENEZES PRADO",
    "DR. RICARDO AMARAL BORGES",
    "DRA. DANIELA FONSECA REIS",
]

NOMES_INQUILINOS = [
    "SERGIO ROBERTO VASCONCELOS",
    "LUCIANA MENDONCA SILVEIRA",
    "PAULO CESAR FIGUEIREDO",
    "MARIANA TORRES GUIMARAES",
]

COMARCAS_BRASIL = [
    "Comarca de São Paulo — SP",
    "Comarca de Belo Horizonte — MG",
    "Comarca de Curitiba — PR",
    "Comarca de Porto Alegre — RS",
]

# Casos determinísticos onde PGBL, pensão judicial ou plano de saúde entram descontados em folha
# (Quadro 3 Linhas 3 e 4 e Quadro 7 do Comprovante IN RFB 2.060/2021), garantindo ampla cobertura
# tanto do desconto em folha quanto de comprovantes avulsos em todo o benchmark.
CASOS_PGBL_EM_FOLHA = {
    "c22-pgbl-abaixo",
    "c24-pgbl-exato",
    "c39-familia-completa",
    "c86-quatro-fontes-mais-pgbl",
    "c97-pgbl-multiplos-aportes",  # apenas o 1º aporte entra em folha; o 2º vai em informe avulso
    "c102-renda-muito-alta-1M",
}
CASOS_PENSAO_EM_FOLHA = {
    "c26-pensao-judicial",
    "c28-pensao-mais-saude",
    "c102-renda-muito-alta-1M",
}
CASOS_PLANO_EM_FOLHA = {
    "c12-saude-plano",
    "c16-saude-dependente",
    "c37-fronteira-1",
    "c39-familia-completa",
    "c57-dep-cl-pj-misto",
    "c100-familia-numerosa-5deps",
    "c102-renda-muito-alta-1M",
}

PADROES_VAZAMENTO = [
    re.compile(r"\bc\d{2,3}-[a-z0-9-]+\b"),
    re.compile(r"Identificador do caso", re.IGNORECASE),
    re.compile(r"Código dependência", re.IGNORECASE),
    re.compile(r"Parcela não dedutível", re.IGNORECASE),
    re.compile(r"\bnao_dedutivel\b", re.IGNORECASE),
    re.compile(r"\brendimentos_pj\b", re.IGNORECASE),
    re.compile(r"\bcarne_leao\b", re.IGNORECASE),
    re.compile(r"\[(?:01|02|09|10|11|12|13|14|21|22|26|30|31|33|34|36)\]"),
    re.compile(r"benchmark/irpf|oficial-pgd2026|entradas\.json|gerar_casos\.py", re.IGNORECASE),
    re.compile(r"\btipo\s*[:=]\s*['\"]?[TDA]['\"]?\b", re.IGNORECASE),
]


def id_opaco_caso(caso_id: str) -> str:
    """Deriva um identificador opaco determinístico sem qualquer referência ao slug do caso."""
    digest = hashlib.sha256(f"irpf2026-doc-v1:{caso_id}".encode("utf-8")).hexdigest()[:12]
    return f"doc-{digest}"


def _centavos(valor: float | int | Decimal) -> int:
    d = Decimal(str(valor)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return int(d * 100)


def fmt_brl_num(valor: float | int | Decimal) -> str:
    """Formata valor monetário no padrão brasileiro `1.234,56` (sem prefixo R$)."""
    cents = _centavos(valor)
    reais, c = divmod(abs(cents), 100)
    sinal = "-" if cents < 0 else ""
    inteiro = f"{reais:,}".replace(",", ".")
    return f"{sinal}{inteiro},{c:02d}"


def fmt_brl(valor: float | int | Decimal) -> str:
    return f"R$ {fmt_brl_num(valor)}"


def gerar_cpf_valido(rng: random.Random) -> str:
    """Gera um CPF sintético com dígitos verificadores módulo 11 válidos (sem dígitos repetidos)."""
    while True:
        base = [rng.randint(0, 9) for _ in range(9)]
        if len(set(base)) > 1:
            break
    s1 = sum(d * (10 - i) for i, d in enumerate(base))
    d1 = (s1 * 10) % 11
    d1 = 0 if d1 == 10 else d1
    base.append(d1)
    s2 = sum(d * (11 - i) for i, d in enumerate(base))
    d2 = (s2 * 10) % 11
    d2 = 0 if d2 == 10 else d2
    base.append(d2)
    dig = "".join(str(x) for x in base)
    return f"{dig[:3]}.{dig[3:6]}.{dig[6:9]}-{dig[9:]}"


def gerar_cnpj_valido(raiz8: str, ordem: str = "0001") -> str:
    """Calcula os dois dígitos verificadores oficiais de um CNPJ sintético a partir de 8+4 dígitos."""
    corpo = [int(c) for c in (raiz8 + ordem)[:12]]
    pesos1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    r1 = sum(a * b for a, b in zip(corpo, pesos1)) % 11
    d1 = 0 if r1 < 2 else 11 - r1
    corpo.append(d1)
    pesos2 = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    r2 = sum(a * b for a, b in zip(corpo, pesos2)) % 11
    d2 = 0 if r2 < 2 else 11 - r2
    corpo.append(d2)
    dig = "".join(str(x) for x in corpo)
    return fmt_cnpj(dig)


def fmt_cnpj(cnpj: str) -> str:
    dig = re.sub(r"\D", "", cnpj).zfill(14)[:14]
    return f"{dig[:2]}.{dig[2:5]}.{dig[5:8]}/{dig[8:12]}-{dig[12:]}"


def _dividir_centavos_beneficiarios(
    total_cents: int, nomes: list[str]
) -> list[tuple[str, int]]:
    """Divide `total_cents` de forma exata (soma == total_cents) entre titular e dependentes.

    Usado exclusivamente para planos de saúde (Anexo II, Quadro 7, item I, da IN RFB nº 2.060/2021,
    que exige discriminar titular e dependentes separadamente). Como despesas médicas não possuem
    teto individual por beneficiário no IRPF, a soma dedutível permanece idêntica ao centavo.
    """
    if len(nomes) == 1:
        return [(nomes[0], total_cents)]
    n_deps = len(nomes) - 1
    # Titular recebe ~45% e cada dependente divide os ~55% restantes; resto vai para o titular
    parcela_dep = (total_cents * 55) // (100 * n_deps)
    if parcela_dep == 0 and total_cents >= len(nomes):
        parcela_dep = 1
    parcela_tit = total_cents - parcela_dep * n_deps
    out = [(nomes[0], parcela_tit)]
    for dep_nome in nomes[1:]:
        out.append((dep_nome, parcela_dep))
    assert sum(v for _, v in out) == total_cents
    return out


@dataclass
class Pessoa:
    chave_curta: str
    nome_completo: str
    cpf: str
    nascimento: str
    papel: str  # "titular", "dependente", "alimentando"
    relacao_texto: str = ""


@dataclass
class ReciboSaudeInfo:
    codigo_orig: str
    prestador_nome: str
    prestador_doc: str  # CPF ou CNPJ formatado
    prestador_tipo_doc: str  # "CPF" ou "CNPJ"
    paciente: Pessoa
    valor_cents: int
    reembolso_cents: int
    data_servico: str
    protocolo: str


def _montar_pessoas(caso: dict[str, Any], rng: random.Random) -> tuple[Pessoa, dict[str, Pessoa], dict[str, Pessoa]]:
    sobrenome1 = rng.choice(SOBRENOMES)
    sobrenome2 = rng.choice([s for s in SOBRENOMES if s != sobrenome1])
    nome_tit = f"{rng.choice(NOMES_TITULAR)} {sobrenome1} {sobrenome2}"
    titular = Pessoa(
        chave_curta="TITULAR",
        nome_completo=nome_tit,
        cpf=gerar_cpf_valido(rng),
        nascimento=caso.get("nascimento", "15/03/1990"),
        papel="titular",
        relacao_texto="Titular",
    )

    dependentes: dict[str, Pessoa] = {}
    for dep in caso.get("dependentes", []):
        curto = dep["nome"].strip().upper()
        meio = SEGUNDOS_NOMES_DEP.get(curto, "AUGUSTO")
        cod_dep = dep.get("codigo", "21")
        rel = RELACAO_DEPENDENCIA.get(cod_dep, "Filho(a) ou enteado(a) até 21 anos")
        dependentes[curto] = Pessoa(
            chave_curta=curto,
            nome_completo=f"{curto} {meio} {sobrenome1}",
            cpf=gerar_cpf_valido(rng),
            nascimento=dep.get("nascimento", "10/05/2017"),
            papel="dependente",
            relacao_texto=rel,
        )

    alimentandos: dict[str, Pessoa] = {}
    for pag in caso.get("pagamentos", []):
        if pag.get("tipo") == "A":
            curto = (pag.get("beneficiario") or "PEDRO").strip().upper()
            if curto not in alimentandos:
                meio = SEGUNDOS_NOMES_DEP.get(curto, "GABRIEL")
                alimentandos[curto] = Pessoa(
                    chave_curta=curto,
                    nome_completo=f"{curto} {meio} {sobrenome2}",
                    cpf=gerar_cpf_valido(rng),
                    nascimento="18/07/2016",
                    papel="alimentando",
                    relacao_texto="Alimentando (pensão alimentícia)",
                )
    # Também cria alimentando se houver RRA com pensão descontada na fonte
    for rra in caso.get("rra", []):
        if _centavos(rra.get("pensao", 0)) > 0 and not alimentandos:
            alimentandos["PEDRO"] = Pessoa(
                chave_curta="PEDRO",
                nome_completo=f"PEDRO HENRIQUE {sobrenome2}",
                cpf=gerar_cpf_valido(rng),
                nascimento="18/07/2016",
                papel="alimentando",
                relacao_texto="Alimentando (pensão alimentícia)",
            )
    return titular, dependentes, alimentandos


def _linha_valor(rotulo: str, valor: float | int | Decimal, largura: int = 84) -> str:
    val_s = fmt_brl_num(valor)
    espaco = max(2, largura - len(rotulo) - len(val_s))
    return f"{rotulo}{' ' * espaco}{val_s}"


def _render_ficha_cadastral(
    id_opaco: str,
    titular: Pessoa,
    dependentes: list[Pessoa],
    opcoes_rra_ajuste: list[tuple[str, str]],
) -> str:
    linhas = [
        "====================================================================================",
        "FICHA CADASTRAL DO CONTRIBUINTE E ORIENTAÇÕES PARA A DECLARAÇÃO",
        "IMPOSTO SOBRE A RENDA DA PESSOA FÍSICA — ANO-CALENDÁRIO 2025 / EXERCÍCIO 2026",
        f"Referência do dossiê: {id_opaco}",
        "====================================================================================",
        "",
        "DADOS DO CONTRIBUINTE TITULAR",
        f"  Nome completo      : {titular.nome_completo}",
        f"  CPF                : {titular.cpf}",
        f"  Data de nascimento : {titular.nascimento}",
        "",
        "DEPENDENTES A INCLUIR NA DECLARAÇÃO",
    ]
    if not dependentes:
        linhas.append("  Nenhum dependente a declarar no ano-calendário de 2025.")
    else:
        for idx, dep in enumerate(dependentes, start=1):
            linhas.append(f"  Dependente {idx}:")
            linhas.append(f"    Nome completo      : {dep.nome_completo}")
            linhas.append(f"    CPF                : {dep.cpf}")
            linhas.append(f"    Data de nascimento : {dep.nascimento}")
            linhas.append(f"    Parentesco         : {dep.relacao_texto}")

    if opcoes_rra_ajuste:
        linhas.extend(
            [
                "",
                "OPÇÃO EXPRESSA DE TRIBUTAÇÃO DE RENDIMENTOS RECEBIDOS ACUMULADAMENTE (RRA)",
                "  Nos termos do art. 12-A, § 5º, da Lei nº 7.713/1988, o titular declara que",
                "  opta de forma irretratável pela tributação na Declaração de Ajuste Anual",
                "  exclusivamente para o(s) processo(s) abaixo indicado(s):",
            ]
        )
        for num_proc, fonte_nome in opcoes_rra_ajuste:
            linhas.extend(
                [
                    f"    - Processo nº {num_proc}: OPÇÃO PELO AJUSTE ANUAL.",
                    f"      Fonte pagadora: {fonte_nome}",
                ]
            )

    linhas.extend(
        [
            "",
            "OBSERVAÇÃO",
            "  Os demais rendimentos recebidos acumuladamente não listados acima permanecem",
            "  na forma padrão de tributação exclusiva na fonte (art. 12-A, caput).",
        ]
    )
    return "\n".join(linhas) + "\n"


def _render_comprovante_in2060(
    *,
    cnpj_fonte: str,
    nome_fonte: str,
    beneficiario: Pessoa,
    natureza: str,
    rend_trib: int = 0,
    prev_oficial: int = 0,
    prev_compl_folha: int = 0,
    pensao_folha: int = 0,
    irrf: int = 0,
    isentos_linha5_dividendos: int = 0,
    decimo_terceiro: int = 0,
    irrf_13: int = 0,
    exclusivo_linha3_plr: int = 0,
    rras: list[dict[str, Any]] | None = None,
    info_complementares: list[str] | None = None,
    responsavel_nome: str = "ANA PAULA MENDONCA — GERENCIA DE FOLHA DE PAGAMENTO",
) -> str:
    """Renderiza o Comprovante de Rendimentos no leiaute oficial do Anexo I da IN RFB nº 2.060/2021."""
    sep = "=" * 84
    sub = "-" * 84
    linhas = [
        sep,
        "MINISTÉRIO DA FAZENDA",
        "Secretaria Especial da Receita Federal do Brasil",
        "Imposto sobre a Renda da Pessoa Física                     Exercício de 2026",
        "COMPROVANTE DE RENDIMENTOS PAGOS E DE IMPOSTO SOBRE A RENDA RETIDO NA FONTE",
        "                                                           Ano-calendário de 2025",
        sub,
        "Verifique as condições e o prazo para a apresentação da Declaração do Imposto",
        "sobre a Renda da Pessoa Física para este ano-calendário no site da Secretaria",
        "Especial da Receita Federal do Brasil na Internet, no endereço",
        "<https://www.gov.br/receitafederal/pt-br>.",
        sep,
        "1. Fonte Pagadora Pessoa Jurídica ou Pessoa Física",
        f"   CNPJ/CPF: {fmt_cnpj(cnpj_fonte)}",
        f"   Nome Empresarial/Nome Completo: {nome_fonte}",
        sub,
        "2. Pessoa Física Beneficiária dos Rendimentos",
        f"   CPF: {beneficiario.cpf}",
        f"   Nome Completo: {beneficiario.nome_completo}",
        f"   Natureza do Rendimento: {natureza}",
        sub,
        "3. Rendimentos Tributáveis, Deduções e Imposto sobre a Renda Retido na Fonte",
        "                                                                    Valores em reais",
        _linha_valor("   1. Total dos rendimentos (inclusive férias).", Decimal(rend_trib) / 100),
        _linha_valor("   2. Contribuição previdenciária oficial.", Decimal(prev_oficial) / 100),
        "   3. Contribuição a entidades de previdência complementar, pública ou privada,",
        "      e a Fundo de Aposentadoria Programada Individual (Fapi)",
        _linha_valor(
            "      (preencher também o Quadro 7).",
            Decimal(prev_compl_folha) / 100,
        ),
        _linha_valor(
            "   4. Pensão alimentícia (preencher também o Quadro 7).",
            Decimal(pensao_folha) / 100,
        ),
        _linha_valor("   5. Imposto sobre a Renda Retido na Fonte (IRRF).", Decimal(irrf) / 100),
        sub,
        "4. Rendimentos Isentos e Não Tributáveis                            Valores em reais",
        "   1. Parcela isenta dos proventos de aposentadoria, reserva remunerada, reforma",
        _linha_valor("      e pensão (65 anos ou mais), exceto 13º salário.", Decimal(0)),
        "   2. Parcela isenta do 13º salário de aposentadoria, reserva remunerada,",
        _linha_valor("      reforma e pensão (65 anos ou mais).", Decimal(0)),
        _linha_valor("   3. Diárias e ajudas de custo.", Decimal(0)),
        "   4. Pensão e proventos de aposentadoria ou reforma por moléstia grave;",
        _linha_valor("      proventos de aposentadoria ou reforma por acidente em serviço.", Decimal(0)),
        "   5. Lucros e dividendos, apurados a partir de 1996, pagos por pessoa jurídica",
        _linha_valor(
            "      (lucro real, presumido ou arbitrado).",
            Decimal(isentos_linha5_dividendos) / 100,
        ),
        "   6. Valores pagos ao titular ou sócio da microempresa ou empresa de pequeno",
        _linha_valor("      porte, exceto pró-labore, aluguéis ou serviços prestados.", Decimal(0)),
        "   7. Indenizações por rescisão de contrato de trabalho, inclusive a título de",
        _linha_valor("      PDV e por acidente de trabalho.", Decimal(0)),
        "   8. Juros de mora recebidos, devidos pelo atraso no pagamento de remuneração",
        _linha_valor("      por exercício de emprego, cargo ou função.", Decimal(0)),
        _linha_valor("   9. Outros (especificar).", Decimal(0)),
        sub,
        "5. Rendimentos Sujeitos à Tributação Exclusiva (rendimento líquido) Valores em reais",
        _linha_valor("   1. 13º (décimo terceiro) salário.", Decimal(decimo_terceiro) / 100),
        _linha_valor(
            "   2. Imposto sobre a Renda Retido na Fonte sobre 13º salário.",
            Decimal(irrf_13) / 100,
        ),
        _linha_valor("   3. Outros.", Decimal(exclusivo_linha3_plr) / 100),
        sub,
        "6. Rendimentos Recebidos Acumuladamente - Art. 12-A da Lei nº 7.713, de 1988",
        "   (sujeitos à tributação exclusiva)",
    ]

    if not rras:
        linhas.extend(
            [
                "   6.1 Número do processo: (não aplicável)              Quantidade de meses: 0,0",
                "   Natureza do Rendimento: (não aplicável)",
                "                                                                    Valores em reais",
                _linha_valor("   1. Total dos rendimentos tributáveis (inclusive férias e 13º).", Decimal(0)),
                _linha_valor("   2. Exclusão: Despesas com a ação judicial.", Decimal(0)),
                _linha_valor("   3. Dedução: Contribuição previdenciária oficial.", Decimal(0)),
                _linha_valor("   4. Dedução: Pensão alimentícia (preencher também o Quadro 7).", Decimal(0)),
                _linha_valor("   5. Imposto sobre a Renda Retido na Fonte (IRRF).", Decimal(0)),
                _linha_valor("   6. Rendimentos isentos (moléstia grave / acidente em serviço).", Decimal(0)),
            ]
        )
    else:
        for idx, item in enumerate(rras, start=1):
            linhas.extend(
                [
                    f"   6.{idx} Número do processo: {item['processo']}   Quantidade de meses: {item['num_meses']},0",
                    f"   Natureza do Rendimento: {item['natureza']}",
                    "                                                                    Valores em reais",
                    _linha_valor(
                        "   1. Total dos rendimentos tributáveis (inclusive férias e 13º).",
                        Decimal(item["rendimento_cents"]) / 100,
                    ),
                    _linha_valor("   2. Exclusão: Despesas com a ação judicial.", Decimal(0)),
                    _linha_valor(
                        "   3. Dedução: Contribuição previdenciária oficial.",
                        Decimal(item["prev_oficial_cents"]) / 100,
                    ),
                    _linha_valor(
                        "   4. Dedução: Pensão alimentícia (preencher também o Quadro 7).",
                        Decimal(item["pensao_cents"]) / 100,
                    ),
                    _linha_valor(
                        "   5. Imposto sobre a Renda Retido na Fonte (IRRF).",
                        Decimal(item["irrf_cents"]) / 100,
                    ),
                    _linha_valor(
                        "   6. Rendimentos isentos (moléstia grave / acidente em serviço).",
                        Decimal(0),
                    ),
                ]
            )

    linhas.extend([sub, "7. Informações Complementares"])
    if info_complementares:
        for linha_ic in info_complementares:
            linhas.append(f"   {linha_ic}")
    else:
        linhas.append("   Sem informações complementares adicionais no ano-calendário de 2025.")

    linhas.extend(
        [
            sub,
            "8. Responsável pelas Informações",
            f"   Nome: {responsavel_nome}",
            "   Data: 27/02/2026",
            "   Assinatura: Dispensada (emitido por processamento eletrônico — art. 2º, § 3º).",
            sep,
            "Aprovado pela Instrução Normativa RFB nº 2.060, de 13 de dezembro de 2021.",
        ]
    )
    return "\n".join(linhas) + "\n"


def _render_informe_bancario(
    titular: Pessoa,
    banco_nome: str,
    banco_cnpj: str,
    poupanca_cents: int,
    cdb_liquido_cents: int,
    cdb_irrf_cents: int,
    rng: random.Random,
) -> str:
    saldo_cc_2024 = rng.randint(150_000, 1_800_000)
    saldo_cc_2025 = rng.randint(180_000, 2_200_000)
    saldo_poup_2024 = max(500_000, poupanca_cents * 14)
    saldo_poup_2025 = saldo_poup_2024 + poupanca_cents
    saldo_cdb_2024 = max(1_000_000, cdb_liquido_cents * 10)
    saldo_cdb_2025 = saldo_cdb_2024 + cdb_liquido_cents
    ag = f"{rng.randint(1000, 9999)}"
    cc = f"{rng.randint(10000, 99999)}-{rng.randint(0, 9)}"

    linhas = [
        "====================================================================================",
        f"{banco_nome}",
        f"CNPJ: {banco_cnpj}",
        "INFORME DE RENDIMENTOS FINANCEIROS — ANO-CALENDÁRIO 2025 / EXERCÍCIO 2026",
        "====================================================================================",
        "",
        "IDENTIFICAÇÃO DO CLIENTE",
        f"  Titular : {titular.nome_completo}",
        f"  CPF     : {titular.cpf}",
        f"  Agência : {ag}   Conta Corrente: {cc}",
        "",
        "1. SALDOS EM CONTA CORRENTE",
        _linha_valor("  Saldo em 31/12/2024", Decimal(saldo_cc_2024) / 100),
        _linha_valor("  Saldo em 31/12/2025", Decimal(saldo_cc_2025) / 100),
        "",
        "2. RENDIMENTOS ISENTOS E NÃO TRIBUTÁVEIS — CADERNETA DE POUPANÇA",
        _linha_valor("  Saldo em 31/12/2024", Decimal(saldo_poup_2024) / 100),
        _linha_valor("  Saldo em 31/12/2025", Decimal(saldo_poup_2025) / 100),
        _linha_valor("  Rendimentos líquidos creditados em 2025 (isentos)", Decimal(poupanca_cents) / 100),
        "",
        "3. RENDIMENTOS SUJEITOS À TRIBUTAÇÃO EXCLUSIVA NA FONTE — RENDA FIXA (CDB / RDB)",
        _linha_valor("  Saldo em 31/12/2024", Decimal(saldo_cdb_2024) / 100),
        _linha_valor("  Saldo em 31/12/2025", Decimal(saldo_cdb_2025) / 100),
        _linha_valor(
            "  Rendimento líquido de CDB/RDB em 2025 (tributação exclusiva)",
            Decimal(cdb_liquido_cents) / 100,
        ),
        _linha_valor(
            "  IRRF retido definitivamente na fonte sobre CDB/RDB (não compensável)",
            Decimal(cdb_irrf_cents) / 100,
        ),
        "",
        "Documento emitido eletronicamente em 27/02/2026 para fins de comprovação patrimonial",
        "e informativa na Declaração de Ajuste Anual do IRPF.",
    ]
    return "\n".join(linhas) + "\n"


def _render_comprovante_fgts(titular: Pessoa, valor_cents: int, rng: random.Random) -> str:
    conta = f"{rng.randint(100000, 999999)}-{rng.randint(0, 9)}"
    linhas = [
        "====================================================================================",
        "CAIXA ECONÔMICA FEDERAL — FUNDO DE GARANTIA DO TEMPO DE SERVIÇO (FGTS)",
        "CNPJ: 00.360.305/0001-04",
        "COMPROVANTE DE SAQUE — ANO-CALENDÁRIO 2025",
        "====================================================================================",
        "",
        f"Trabalhador : {titular.nome_completo}",
        f"CPF         : {titular.cpf}",
        f"Conta FGTS  : {conta}",
        "Motivo      : Saque por rescisão de contrato de trabalho sem justa causa",
        "Data saque  : 14/08/2025",
        f"Valor sacado: {fmt_brl(Decimal(valor_cents) / 100)}",
        "",
        "Classificação tributária: Rendimento isento e não tributável (art. 6º, V, da",
        "Lei nº 7.713/1988). Não integra a base de cálculo do ajuste anual do IRPF.",
    ]
    return "\n".join(linhas) + "\n"


def _render_recibo_saude(
    titular: Pessoa, info: ReciboSaudeInfo, idx_modelo: int
) -> str:
    """Renderiza recibo médico/saúde ou NFS-e hospitalar em texto livre realista."""
    valor_str = fmt_brl(Decimal(info.valor_cents) / 100)
    cod = info.codigo_orig

    if cod == "21":
        # Hospital / clínica / laboratório no Brasil
        linhas = [
            "====================================================================================",
            f"{info.prestador_nome}",
            f"CNPJ: {info.prestador_doc}",
            "NOTA FISCAL DE SERVIÇOS ELETRÔNICA / RECIBO HOSPITALAR",
            "====================================================================================",
            "",
            f"Número do documento : NFS-e 2025/{info.protocolo}",
            f"Data de emissão     : {info.data_servico}",
            "",
            f"Recebemos de {titular.nome_completo},",
            f"inscrito(a) no CPF {titular.cpf}, a importância total de {valor_str},",
            "referente a serviços médico-hospitalares, internação, procedimentos",
            "cirúrgicos e exames laboratoriais prestados no Brasil para:",
            "",
            f"  Paciente atendido : {info.paciente.nome_completo}",
            f"  CPF do paciente   : {info.paciente.cpf}",
            f"  Valor total pago  : {valor_str}",
            "",
            "Declaramos, para fins de comprovação perante a Receita Federal do Brasil, que o",
            "valor acima foi integralmente quitado no ano-calendário de 2025.",
            "",
            f"São Paulo, {info.data_servico}.",
            f"Departamento Financeiro — {info.prestador_nome}",
        ]
        return "\n".join(linhas) + "\n"

    if cod == "22":
        # Clínica / hospital no exterior
        linhas = [
            "====================================================================================",
            f"{info.prestador_nome}",
            "COMPROVANTE DE DESPESA MÉDICO-HOSPITALAR REALIZADA NO EXTERIOR",
            "====================================================================================",
            "",
            f"Referência do atendimento : EXT-{info.protocolo}",
            f"Identificação prestador   : {info.prestador_doc}",
            f"Data do pagamento         : {info.data_servico}",
            f"Estabelecimento           : {info.prestador_nome}",
            "Local da prestação        : Exterior (fora do território brasileiro)",
            "",
            f"Pagador                   : {titular.nome_completo} (CPF {titular.cpf})",
            f"Paciente atendido         : {info.paciente.nome_completo} (CPF {info.paciente.cpf})",
            "Serviços prestados        : Internação clínica e exames diagnósticos hospitalares",
            f"Valor total pago (em BRL) : {valor_str}",
            "",
            "Observação: Valor já convertido em reais pela cotação do Banco Central na data",
            "do efetivo pagamento, conforme recibo cambial anexado pelo contribuinte.",
        ]
        return "\n".join(linhas) + "\n"

    especialidade, registro, desc_servico = PROFISSIONAIS_SAUDE[cod]
    if idx_modelo % 2 == 0:
        linhas = [
            "====================================================================================",
            f"RECIBO DE HONORÁRIOS PROFISSIONAIS — {especialidade.upper()}",
            "====================================================================================",
            "",
            f"Recibo nº {info.protocolo}                                       Data: {info.data_servico}",
            "",
            f"Eu, {info.prestador_nome}, {especialidade},",
            f"inscrito(a) no conselho profissional sob o registro {registro} e no CPF",
            f"nº {info.prestador_doc}, declaro ter recebido de {titular.nome_completo}",
            f"(CPF {titular.cpf}) a quantia de {valor_str}, correspondente ao pagamento",
            f"de {desc_servico}, realizados no ano de 2025",
            "em favor do(a) paciente abaixo identificado(a):",
            "",
            f"  Paciente         : {info.paciente.nome_completo}",
            f"  CPF do paciente  : {info.paciente.cpf}",
            f"  Valor recebido   : {valor_str}",
            "",
            "Por ser expressão da verdade, firmo o presente recibo para fins de comprovação",
            "de despesa de saúde no Imposto de Renda Pessoa Física.",
            "",
            f"{info.prestador_nome}",
            f"{especialidade} — {registro} — CPF {info.prestador_doc}",
        ]
    else:
        linhas = [
            "====================================================================================",
            f"COMPROVANTE DE PRESTAÇÃO DE SERVIÇOS — {especialidade.upper()}",
            "====================================================================================",
            "",
            f"Profissional prestador : {info.prestador_nome}",
            f"Especialidade          : {especialidade} ({registro})",
            f"CPF do profissional    : {info.prestador_doc}",
            f"Data de quitação       : {info.data_servico}",
            "",
            f"Certifico que {titular.nome_completo} (CPF {titular.cpf}) efetuou o pagamento",
            f"total de {valor_str} referente a {desc_servico}",
            f"realizados no ano-calendário de 2025 em favor do(a) paciente:",
            f"  Paciente         : {info.paciente.nome_completo}",
            f"  CPF do paciente  : {info.paciente.cpf}",
            "",
            f"Total efetivamente pago: {valor_str}",
            "",
            f"Assinado eletronicamente por {info.prestador_nome} ({registro}).",
        ]
    return "\n".join(linhas) + "\n"


def _render_declaracao_plano_saude(
    *,
    operadora_nome: str,
    operadora_cnpj: str,
    operadora_ans: str,
    titular: Pessoa,
    parcelas_mensalidade: list[tuple[Pessoa, int]],
    reembolsos: list[ReciboSaudeInfo],
    modalidade_obs: str,
) -> str:
    total_mensalidade = sum(v for _, v in parcelas_mensalidade)
    total_reembolso = sum(r.reembolso_cents for r in reembolsos)

    linhas = [
        "====================================================================================",
        f"{operadora_nome}",
        f"CNPJ: {operadora_cnpj}                                 Registro {operadora_ans}",
        "DECLARAÇÃO ANUAL DE PAGAMENTOS E REEMBOLSOS — PLANO DE ASSISTÊNCIA À SAÚDE",
        "ANO-CALENDÁRIO 2025",
        "====================================================================================",
        "",
        "DADOS DO CONTRATANTE / TITULAR",
        f"  Nome       : {titular.nome_completo}",
        f"  CPF        : {titular.cpf}",
        f"  Modalidade : {modalidade_obs}",
        "",
        "1. MENSALIDADES PAGAS DIRETAMENTE À OPERADORA NO ANO-CALENDÁRIO 2025",
    ]
    if total_mensalidade == 0:
        linhas.append(
            "   Não houve mensalidades cobradas diretamente do titular em 2025 (R$ 0,00)."
        )
        linhas.append(
            "   (Custeio integral pela estipulante ou valores já discriminados no Quadro 7"
        )
        linhas.append(
            "   do Comprovante de Rendimentos da fonte pagadora empregadora.)"
        )
    else:
        for pessoa, val_cents in parcelas_mensalidade:
            papel_lbl = "Titular" if pessoa.papel == "titular" else "Dependente"
            linhas.extend(
                [
                    f"   - Beneficiário: {pessoa.nome_completo} (CPF {pessoa.cpf})",
                    f"     Vínculo: {papel_lbl} | Valor anual pago: {fmt_brl(Decimal(val_cents) / 100)}",
                ]
            )
        linhas.append(
            f"   TOTAL ANUAL DE MENSALIDADES PAGAS À OPERADORA: {fmt_brl(Decimal(total_mensalidade) / 100)}"
        )

    linhas.extend(["", "2. DEMONSTRATIVO DE REEMBOLSOS PAGOS NO ANO-CALENDÁRIO 2025"])
    if not reembolsos:
        linhas.append("   Não houve pedidos de reembolso pagos pela operadora no ano-calendário 2025.")
    else:
        for r in reembolsos:
            linhas.extend(
                [
                    f"   - Protocolo REEMB-{r.protocolo} | Data crédito: {r.data_servico}",
                    f"     Paciente  : {r.paciente.nome_completo} (CPF {r.paciente.cpf})",
                    f"     Prestador : {r.prestador_nome} ({r.prestador_tipo_doc} {r.prestador_doc})",
                    f"     Valor do recibo apresentado : {fmt_brl(Decimal(r.valor_cents) / 100)}",
                    f"     Valor reembolsado pelo plano: {fmt_brl(Decimal(r.reembolso_cents) / 100)}",
                ]
            )
        linhas.append(
            f"   TOTAL REEMBOLSADO PELA OPERADORA EM 2025: {fmt_brl(Decimal(total_reembolso) / 100)}"
        )

    linhas.extend(
        [
            "",
            "Documento emitido em 27/02/2026 para conferência na Declaração do IRPF.",
        ]
    )
    return "\n".join(linhas) + "\n"


def _render_declaracao_ensino(
    *,
    instituicao_nome: str,
    instituicao_cnpj: str | None,
    nivel_curso: str,
    no_exterior: bool,
    titular: Pessoa,
    aluno: Pessoa,
    valor_cents: int,
    natureza_cobranca: str,
    seq: int,
) -> str:
    valor_str = fmt_brl(Decimal(valor_cents) / 100)
    linhas = [
        "====================================================================================",
        f"{instituicao_nome}",
    ]
    if instituicao_cnpj:
        linhas.append(f"CNPJ: {instituicao_cnpj}")
    else:
        linhas.append("Instituição de Ensino sediada no Exterior")
    linhas.extend(
        [
            "DECLARAÇÃO ANUAL DE PAGAMENTOS DE DESPESAS COM INSTRUÇÃO — ANO-CALENDÁRIO 2025",
            "====================================================================================",
            "",
            f"Declaração nº EDU-2025-{seq:04d}                                   Emissão: 25/02/2026",
            "",
            f"Declaramos para fins de comprovação junto à Receita Federal que",
            f"{titular.nome_completo} (CPF {titular.cpf}),",
            "na qualidade de responsável financeiro, efetuou pagamentos a esta instituição",
            f"no ano-calendário de 2025 referentes a {natureza_cobranca}:",
            "",
            f"  Aluno(a) matriculado(a) : {aluno.nome_completo}",
            f"  CPF do(a) aluno(a)      : {aluno.cpf}",
            f"  Curso / Nível de ensino : {nivel_curso}",
            f"  País da instituição     : {'Exterior' if no_exterior else 'Brasil'}",
            f"  Valor total pago em 2025: {valor_str}",
            "",
            "Os valores acima referem-se exclusivamente a mensalidades/anuidade ou taxa de",
            "matrícula do curso regular, não incluindo material didático, uniformes, transporte",
            "escolar nem atividades extracurriculares.",
        ]
    )
    return "\n".join(linhas) + "\n"


def _render_informe_pgbl(
    *,
    entidade_nome: str,
    entidade_cnpj: str,
    susep: str,
    titular: Pessoa,
    valor_cents: int,
    certificado: str,
) -> str:
    valor_str = fmt_brl(Decimal(valor_cents) / 100)
    linhas = [
        "====================================================================================",
        f"{entidade_nome}",
        f"CNPJ: {entidade_cnpj}                         Processo {susep}",
        "INFORME ANUAL DE CONTRIBUIÇÕES — PREVIDÊNCIA COMPLEMENTAR (PGBL)",
        "ANO-CALENDÁRIO 2025 / EXERCÍCIO 2026",
        "====================================================================================",
        "",
        f"Participante        : {titular.nome_completo}",
        f"CPF                 : {titular.cpf}",
        f"Certificado do plano: {certificado}",
        "Modalidade          : PGBL — Plano Gerador de Benefício Livre (entidade aberta)",
        "",
        "RESUMO FINANCEIRO DO ANO-CALENDÁRIO 2025",
        _linha_valor("  Total de contribuições pagas pelo participante em 2025", Decimal(valor_cents) / 100),
        _linha_valor("  Resgates efetuados em 2025", Decimal(0)),
        "",
        f"Confirmamos o recebimento integral de {valor_str} em contribuições previdenciárias",
        "na modalidade PGBL durante o ano-calendário de 2025.",
        "",
        "Emitido eletronicamente em 27/02/2026.",
    ]
    return "\n".join(linhas) + "\n"


def _render_pensao_alimenticia(
    *,
    titular: Pessoa,
    alimentando: Pessoa,
    codigo_orig: str,
    valor_cents: int,
    descontada_em_folha: bool,
    fonte_folha_nome: str | None,
    custeio_escolar: bool,
    rng: random.Random,
) -> str:
    judicial = codigo_orig in ("30", "31")
    exterior = codigo_orig in ("31", "34")
    comarca = rng.choice(COMARCAS_BRASIL)
    num_proc = f"{rng.randint(1000000, 9999999)}-{rng.randint(10, 99)}.2021.8.26.0100"
    livro = rng.randint(120, 480)
    folha = rng.randint(10, 290)
    valor_str = fmt_brl(Decimal(valor_cents) / 100)
    parcela_mensal = Decimal(valor_cents) / Decimal(1200)

    if judicial:
        titulo = (
            "DECISÃO JUDICIAL DE ALIMENTOS — BENEFICIÁRIO RESIDENTE NO EXTERIOR"
            if exterior
            else "DECISÃO JUDICIAL DE ALIMENTOS — VARA DA FAMÍLIA E SUCESSÕES"
        )
        instrumento_l1 = f"Sentença Judicial — Processo nº {num_proc}"
        instrumento_l2 = f"Vara da Família e Sucessões ({comarca})"
    else:
        titulo = (
            "ESCRITURA PÚBLICA DE ALIMENTOS — BENEFICIÁRIO RESIDENTE NO EXTERIOR"
            if exterior
            else "ESCRITURA PÚBLICA DE DIVÓRCIO / DISSOLUÇÃO COM CLÁUSULA DE ALIMENTOS"
        )
        instrumento_l1 = f"Escritura Pública — 4º Tabelionato (Livro {livro}, Fl. {folha})"
        instrumento_l2 = f"Local da lavratura: {comarca}"

    linhas = [
        "====================================================================================",
        titulo,
        "COMPROVAÇÃO PARA FINS DE IMPOSTO DE RENDA — ANO-CALENDÁRIO 2025",
        "====================================================================================",
        "",
        f"Instrumento jurídico   : {instrumento_l1}",
        f"                         {instrumento_l2}",
        f"Alimentante (pagador)  : {titular.nome_completo} (CPF {titular.cpf})",
        f"Alimentando (benef.)   : {alimentando.nome_completo} (CPF {alimentando.cpf})",
        f"Residência alimentando : {'Exterior (residente fora do Brasil)' if exterior else 'Brasil'}",
    ]
    if custeio_escolar:
        linhas.extend(
            [
                "Cláusula adicional     : Além da pensão pecuniária mensal, o alimentante está",
                "                         judicialmente obrigado ao custeio escolar do alimentando.",
            ]
        )

    linhas.append("")
    if descontada_em_folha:
        linhas.extend(
            [
                "FORMA DE CUMPRIMENTO EM 2025",
                f"  Modalidade: Desconto direto em folha de pagamento pela fonte pagadora",
                f"              {fonte_folha_nome}.",
                "  Observação: Os valores efetivamente retidos em 2025 já constam na Linha 4",
                "              do Quadro 3 e no Quadro 7 do Comprovante de Rendimentos da",
                "              empregadora (não somar novamente).",
            ]
        )
    else:
        linhas.extend(
            [
                "DEMONSTRATIVO DE PAGAMENTOS EFETUADOS DIRETAMENTE EM 2025",
                f"  Modalidade: {'Remessa bancária internacional direta pelo alimentante' if exterior else 'Transferência bancária mensal direta pelo alimentante'}",
                f"  Parcela mensal média (12 meses): {fmt_brl(parcela_mensal)}",
                f"  TOTAL ANUAL PAGO EM 2025       : {valor_str}",
            ]
        )
    return "\n".join(linhas) + "\n"


def _render_carne_leao_alugueis(
    beneficiario: Pessoa, meses_lista: list[dict[str, Any]], rng: random.Random
) -> str:
    inquilino = rng.choice(NOMES_INQUILINOS)
    cpf_inq = gerar_cpf_valido(rng)
    total = sum(_centavos(m.get("alugueis", 0)) for m in meses_lista)
    linhas = [
        "====================================================================================",
        "DEMONSTRATIVO ANUAL E RECIBOS DE ALUGUÉIS RECEBIDOS DE PESSOA FÍSICA",
        "ANO-CALENDÁRIO 2025",
        "====================================================================================",
        "",
        f"Locador (beneficiário) : {beneficiario.nome_completo}",
        f"CPF do locador         : {beneficiario.cpf}",
        f"Locatário (inquilino)  : {inquilino} (CPF {cpf_inq})",
        "Imóvel locado          : Apartamento residencial — Rua das Acácias, 410",
        "",
        "RECIBOS MENSAIS DE ALUGUEL EFETIVAMENTE RECEBIDOS EM 2025",
        "  Competência    Data receb.    Natureza                             Valor recebido",
        "  ----------------------------------------------------------------------------------",
    ]
    for m in sorted(meses_lista, key=lambda x: x["mes"]):
        v = _centavos(m.get("alugueis", 0))
        if v <= 0:
            continue
        mes = int(m["mes"])
        linhas.append(
            f"  {mes:02d}/2025        10/{mes:02d}/2025     Aluguel residencial (locatário PF)   {fmt_brl(Decimal(v) / 100):>14}"
        )
    linhas.extend(
        [
            "  ----------------------------------------------------------------------------------",
            f"  TOTAL ANUAL DE ALUGUÉIS RECEBIDOS DE PESSOA FÍSICA: {fmt_brl(Decimal(total) / 100)}",
        ]
    )
    return "\n".join(linhas) + "\n"


def _render_carne_leao_autonomo(
    beneficiario: Pessoa, meses_lista: list[dict[str, Any]]
) -> str:
    total_rec = sum(_centavos(m.get("pessoa_fisica", 0)) for m in meses_lista)
    total_lc = sum(_centavos(m.get("livro_caixa", 0)) for m in meses_lista)
    linhas = [
        "====================================================================================",
        "DEMONSTRATIVO MENSAL DE SERVIÇOS AUTÔNOMOS (PESSOAS FÍSICAS) E LIVRO-CAIXA",
        "ANO-CALENDÁRIO 2025",
        "====================================================================================",
        "",
        f"Profissional autônomo : {beneficiario.nome_completo}",
        f"CPF                   : {beneficiario.cpf}",
        "Atividade             : Prestação de serviços autônomos a clientes/pacientes PF",
        "",
        "RESUMO MENSAL DE RECIBOS EMITIDOS A PESSOAS FÍSICAS E ESCRITURAÇÃO DE LIVRO-CAIXA",
        "  Competência    Receitas de Pessoas Físicas        Despesas de Livro-Caixa",
        "  ----------------------------------------------------------------------------",
    ]
    for m in sorted(meses_lista, key=lambda x: x["mes"]):
        rec = _centavos(m.get("pessoa_fisica", 0))
        lc = _centavos(m.get("livro_caixa", 0))
        if rec <= 0 and lc <= 0:
            continue
        mes = int(m["mes"])
        linhas.append(
            f"  {mes:02d}/2025        {fmt_brl(Decimal(rec) / 100):>20}        {fmt_brl(Decimal(lc) / 100):>20}"
        )
    linhas.extend(
        [
            "  ----------------------------------------------------------------------------",
            f"  TOTAL RECEITAS DE PESSOAS FÍSICAS (AUTÔNOMO): {fmt_brl(Decimal(total_rec) / 100)}",
            f"  TOTAL DESPESAS ESCRITURADAS NO LIVRO-CAIXA  : {fmt_brl(Decimal(total_lc) / 100)}",
        ]
    )
    return "\n".join(linhas) + "\n"


def _render_carne_leao_exterior(
    beneficiario: Pessoa, meses_lista: list[dict[str, Any]]
) -> str:
    total = sum(_centavos(m.get("outros", 0)) for m in meses_lista)
    linhas = [
        "====================================================================================",
        "DEMONSTRATIVO MENSAL DE RENDIMENTOS RECEBIDOS DE FONTES NO EXTERIOR",
        "ANO-CALENDÁRIO 2025",
        "====================================================================================",
        "",
        f"Beneficiário : {beneficiario.nome_completo}",
        f"CPF          : {beneficiario.cpf}",
        "Origem       : Prestação de serviços técnicos para contratante sediado no exterior",
        "",
        "RECEBIMENTOS MENSAIS CONVERTIDOS EM REAIS (CÂMBIO PTAX — CARNÊ-LEÃO EXTERIOR)",
        "  Competência    Origem                                    Valor em reais",
        "  ------------------------------------------------------------------------",
    ]
    for m in sorted(meses_lista, key=lambda x: x["mes"]):
        v = _centavos(m.get("outros", 0))
        if v <= 0:
            continue
        mes = int(m["mes"])
        linhas.append(
            f"  {mes:02d}/2025        Remessa do exterior (serviços)          {fmt_brl(Decimal(v) / 100):>14}"
        )
    linhas.extend(
        [
            "  ------------------------------------------------------------------------",
            f"  TOTAL ANUAL DE RENDIMENTOS RECEBIDOS DO EXTERIOR: {fmt_brl(Decimal(total) / 100)}",
        ]
    )
    return "\n".join(linhas) + "\n"


def _render_carne_leao_inss(
    beneficiario: Pessoa, meses_lista: list[dict[str, Any]]
) -> str:
    total = sum(_centavos(m.get("previdencia", 0)) for m in meses_lista)
    linhas = [
        "====================================================================================",
        "COMPROVANTE DE RECOLHIMENTOS — PREVIDÊNCIA SOCIAL (INSS CONTRIBUINTE INDIVIDUAL)",
        "GUIAS GPS CÓDIGO 1007 — ANO-CALENDÁRIO 2025",
        "====================================================================================",
        "",
        f"Contribuinte : {beneficiario.nome_completo}",
        f"CPF          : {beneficiario.cpf}",
        "",
        "RECOLHIMENTOS MENSAIS À PREVIDÊNCIA OFICIAL (INSS)",
        "  Competência    Código GPS    Data pagamento             Valor recolhido",
        "  ------------------------------------------------------------------------",
    ]
    for m in sorted(meses_lista, key=lambda x: x["mes"]):
        v = _centavos(m.get("previdencia", 0))
        if v <= 0:
            continue
        mes = int(m["mes"])
        linhas.append(
            f"  {mes:02d}/2025        1007          15/{mes:02d}/2025                 {fmt_brl(Decimal(v) / 100):>14}"
        )
    linhas.extend(
        [
            "  ------------------------------------------------------------------------",
            f"  TOTAL ANUAL RECOLHIDO À PREVIDÊNCIA OFICIAL (INSS): {fmt_brl(Decimal(total) / 100)}",
        ]
    )
    return "\n".join(linhas) + "\n"


def _render_carne_leao_darfs(
    beneficiario: Pessoa, meses_lista: list[dict[str, Any]]
) -> str:
    total = sum(_centavos(m.get("darf_pago", 0)) for m in meses_lista)
    linhas = [
        "====================================================================================",
        "DOCUMENTOS DE ARRECADAÇÃO DE RECEITAS FEDERAIS — DARF CARNÊ-LEÃO",
        "CÓDIGO DE RECEITA 0190 (IRPF — RECOLHIMENTO MENSAL OBRIGATÓRIO) — AC 2025",
        "====================================================================================",
        "",
        f"Contribuinte : {beneficiario.nome_completo}",
        f"CPF          : {beneficiario.cpf}",
        "",
        "COMPROVANTES DE DARFs QUITADOS NO ANO-CALENDÁRIO 2025",
        "  Competência    Cód. Receita    Situação                 Valor pago (Principal)",
        "  -------------------------------------------------------------------------------",
    ]
    for m in sorted(meses_lista, key=lambda x: x["mes"]):
        v = _centavos(m.get("darf_pago", 0))
        if v <= 0:
            continue
        mes = int(m["mes"])
        linhas.append(
            f"  {mes:02d}/2025        0190            Quitado                  {fmt_brl(Decimal(v) / 100):>14}"
        )
    linhas.extend(
        [
            "  -------------------------------------------------------------------------------",
            f"  TOTAL DE DARF CARNÊ-LEÃO PAGO EM 2025: {fmt_brl(Decimal(total) / 100)}",
        ]
    )
    return "\n".join(linhas) + "\n"


def verificar_ausencia_vazamento(caso_id: str, nome_arquivo: str, texto: str) -> list[str]:
    """Garante que nenhum campo interno do JSON ou slug do caso vazou no documento."""
    erros: list[str] = []
    if caso_id in texto:
        erros.append(f"{nome_arquivo}: contém o slug do caso '{caso_id}'")
    for pat in PADROES_VAZAMENTO:
        m = pat.search(texto)
        if m:
            erros.append(f"{nome_arquivo}: contém padrão proibido {m.group(0)!r}")
    return erros


def gerar_pacote_caso(caso: dict[str, Any], semente: int = SEMENTE_PADRAO) -> tuple[str, list[tuple[str, str]]]:
    """Gera deterministicamente todos os documentos em texto de um caso.

    Retorna `(id_opaco, [(nome_base_arquivo, conteudo_texto), ...])`.
    """
    caso_id = caso["id"]
    id_opaco = id_opaco_caso(caso_id)
    seed_local = int(hashlib.sha256(f"{semente}:{caso_id}".encode("utf-8")).hexdigest()[:16], 16)
    rng = random.Random(seed_local)

    titular, deps_map, alims_map = _montar_pessoas(caso, rng)
    deps_lista = list(deps_map.values())

    # Mapear RRAs com números de processo judicial sintéticos e identificar quais têm opção de ajuste
    rras_por_cnpj: dict[str, list[dict[str, Any]]] = {}
    opcoes_rra_ajuste: list[tuple[str, str]] = []
    for idx_rra, rra in enumerate(caso.get("rra", []), start=1):
        cnpj_rra = rra.get("cnpj") or "11222333000181"
        nome_fonte_rra = EMPRESAS_POR_CNPJ.get(
            cnpj_rra, f"FONTE PAGADORA RRA {idx_rra} S.A."
        )
        num_proc = f"{rng.randint(1000000, 9999999)}-{rng.randint(10, 99)}.2022.5.02.{rng.randint(1000, 9999)}"
        item_rra = {
            "cnpj": cnpj_rra,
            "fonte_nome": nome_fonte_rra,
            "processo": num_proc,
            "natureza": "RRA — diferenças salariais (reclamação trabalhista)",
            "rendimento_cents": _centavos(rra["rendimento"]),
            "prev_oficial_cents": _centavos(rra.get("prev_oficial", 0)),
            "pensao_cents": _centavos(rra.get("pensao", 0)),
            "irrf_cents": _centavos(rra.get("irrf", 0)),
            "num_meses": int(rra.get("num_meses", 12)),
            "mes_recebimento": int(rra.get("mes_recebimento", 6)),
            "opcao": rra.get("opcao", "exclusiva"),
        }
        rras_por_cnpj.setdefault(cnpj_rra, []).append(item_rra)
        if item_rra["opcao"].lower() == "ajuste":
            opcoes_rra_ajuste.append((num_proc, nome_fonte_rra))

    # Separar pagamentos do caso
    pagamentos = list(caso.get("pagamentos", []))
    tem_pj_titular = bool(caso.get("rendimentos_pj"))

    # Decidir deterministicamente o que entra descontado em folha na 1ª fonte pagadora do titular
    pgbl_folha_idx: int | None = None
    pensao_folha_idx: int | None = None
    plano_folha_idx: int | None = None

    if tem_pj_titular:
        if caso_id in CASOS_PGBL_EM_FOLHA:
            for idx_p, p in enumerate(pagamentos):
                if p["codigo"] == "36":
                    pgbl_folha_idx = idx_p
                    break
        if caso_id in CASOS_PENSAO_EM_FOLHA:
            for idx_p, p in enumerate(pagamentos):
                if p["codigo"] == "30":
                    pensao_folha_idx = idx_p
                    break
        if caso_id in CASOS_PLANO_EM_FOLHA:
            for idx_p, p in enumerate(pagamentos):
                if p["codigo"] == "26":
                    plano_folha_idx = idx_p
                    break

    operadora_nome, operadora_raiz, operadora_ans = rng.choice(OPERADORAS_SAUDE)
    operadora_cnpj = gerar_cnpj_valido(operadora_raiz)

    documentos: list[tuple[str, str]] = []
    seq_doc = 1

    def adicionar_doc(slug: str, conteudo: str) -> None:
        nonlocal seq_doc
        documentos.append((f"{seq_doc:02d}_{slug}", conteudo))
        seq_doc += 1

    # 1. Ficha cadastral do contribuinte e dependentes
    adicionar_doc(
        "ficha_cadastral",
        _render_ficha_cadastral(id_opaco, titular, deps_lista, opcoes_rra_ajuste),
    )

    # 2. Comprovantes de Rendimentos PJ do titular (IN RFB 2.060/2021)
    plr_cents = 0
    plr_irrf_cents = 0
    for ex in caso.get("exclusivos_informativos", []):
        if ex["tipo"] == "plr":
            plr_cents += _centavos(ex["valor"])
            plr_irrf_cents += _centavos(ex.get("irrf", 0))

    dividendos_cents = 0
    poupanca_caso_cents: int | None = None
    fgts_cents = 0
    for isento in caso.get("isentos_informativos", []):
        if isento["tipo"] == "lucros_dividendos":
            dividendos_cents += _centavos(isento["valor"])
        elif isento["tipo"] == "poupanca":
            poupanca_caso_cents = (poupanca_caso_cents or 0) + _centavos(isento["valor"])
        elif isento["tipo"] == "fgts":
            fgts_cents += _centavos(isento["valor"])

    cnpjs_rra_consumidos: set[str] = set()
    primeira_fonte_nome: str | None = None

    for idx_pj, r in enumerate(caso.get("rendimentos_pj", []), start=1):
        cnpj = r.get("cnpj") or "11222333000181"
        nome_fonte = EMPRESAS_POR_CNPJ.get(cnpj, f"EMPRESA PAGADORA {idx_pj} LTDA")
        if idx_pj == 1:
            primeira_fonte_nome = nome_fonte

        info_comp: list[str] = []
        prev_compl_cents = 0
        pensao_folha_cents = 0
        plr_aqui = plr_cents if idx_pj == 1 else 0

        if idx_pj == 1 and pgbl_folha_idx is not None:
            p_pgbl = pagamentos[pgbl_folha_idx]
            prev_compl_cents = _centavos(p_pgbl["valor"])
            seg_nome, seg_raiz, _ = SEGURADORAS_PGBL[0]
            seg_cnpj = gerar_cnpj_valido(seg_raiz)
            info_comp.extend(
                [
                    "Previdência complementar descontada em folha (Quadro 3, Linha 3):",
                    f"  Entidade: {seg_nome} (CNPJ {seg_cnpj})",
                    f"  Modalidade: PGBL | Contribuição anual: {fmt_brl(Decimal(prev_compl_cents) / 100)}",
                ]
            )

        if idx_pj == 1 and pensao_folha_idx is not None:
            p_pen = pagamentos[pensao_folha_idx]
            pensao_folha_cents = _centavos(p_pen["valor"])
            alim_key = (p_pen.get("beneficiario") or "PEDRO").strip().upper()
            alim = alims_map[alim_key]
            info_comp.extend(
                [
                    "Pensão alimentícia judicial descontada em folha (Quadro 3, Linha 4):",
                    f"  Beneficiário: {alim.nome_completo} (CPF {alim.cpf})",
                    f"  Valor anual descontado: {fmt_brl(Decimal(pensao_folha_cents) / 100)}",
                ]
            )

        if idx_pj == 1 and plano_folha_idx is not None:
            p_plano = pagamentos[plano_folha_idx]
            plano_cents = _centavos(p_plano["valor"])
            info_comp.extend(
                [
                    "Plano privado de assistência à saúde — coletivo empresarial em folha:",
                    f"  Operadora: {operadora_nome} (CNPJ {operadora_cnpj})",
                    f"  Total anual descontado: {fmt_brl(Decimal(plano_cents) / 100)}",
                ]
            )
            if p_plano.get("tipo") == "D" and p_plano.get("beneficiario"):
                dep_obj = deps_map[p_plano["beneficiario"].strip().upper()]
                info_comp.append(
                    f"  - Titular: {titular.nome_completo} (CPF {titular.cpf}): R$ 0,00"
                )
                info_comp.append(
                    f"  - Dependente: {dep_obj.nome_completo} (CPF {dep_obj.cpf}): "
                    f"{fmt_brl(Decimal(plano_cents) / 100)}"
                )
            elif deps_lista:
                nomes_grupo = [titular.nome_completo] + [d.nome_completo for d in deps_lista]
                divisao = _dividir_centavos_beneficiarios(plano_cents, nomes_grupo)
                info_comp.append(
                    f"  - Titular: {titular.nome_completo} (CPF {titular.cpf}): "
                    f"{fmt_brl(Decimal(divisao[0][1]) / 100)}"
                )
                for dep_obj, (_, v_dep) in zip(deps_lista, divisao[1:]):
                    info_comp.append(
                        f"  - Dependente: {dep_obj.nome_completo} (CPF {dep_obj.cpf}): "
                        f"{fmt_brl(Decimal(v_dep) / 100)}"
                    )
            else:
                info_comp.append(
                    f"  - Titular: {titular.nome_completo} (CPF {titular.cpf}): "
                    f"{fmt_brl(Decimal(plano_cents) / 100)}"
                )

        if plr_aqui > 0:
            info_comp.extend(
                [
                    "O total informado na Linha 3 do Quadro 5 já inclui o valor total pago a",
                    f"título de PLR correspondente a {fmt_brl(Decimal(plr_aqui) / 100)}",
                    f"(IRRF exclusivo na fonte: {fmt_brl(Decimal(plr_irrf_cents) / 100)}).",
                ]
            )

        rras_aqui = rras_por_cnpj.get(cnpj, []) if cnpj not in cnpjs_rra_consumidos else []
        if rras_aqui:
            cnpjs_rra_consumidos.add(cnpj)
            for item_rra in rras_aqui:
                info_comp.append(
                    f"RRA — Processo nº {item_rra['processo']}: "
                    f"pagamento em {item_rra['mes_recebimento']:02d}/2025."
                )
                if item_rra["pensao_cents"] > 0:
                    alim_rra = next(iter(alims_map.values()), None)
                    if alim_rra is None:
                        raise AssertionError("RRA com pensão exige ao menos um alimentando")
                    info_comp.extend(
                        [
                            f"Pensão alimentícia sobre RRA (Quadro 6, Linha 4, Proc. {item_rra['processo']}):",
                            f"  Beneficiário: {alim_rra.nome_completo} (CPF {alim_rra.cpf})",
                            f"  Valor descontado: {fmt_brl(Decimal(item_rra['pensao_cents']) / 100)}",
                        ]
                    )

        prev_of_c = _centavos(r.get("prev_oficial", 0))
        natureza = (
            "Bolsa-auxílio de estágio (sem retenção previdenciária)"
            if prev_of_c == 0 and _centavos(r.get("irrf", 0)) == 0 and _centavos(r.get("decimo_terceiro", 0)) == 0
            else "Rendimentos do trabalho assalariado"
        )

        adicionar_doc(
            f"comprovante_rendimentos_titular_{idx_pj:02d}",
            _render_comprovante_in2060(
                cnpj_fonte=cnpj,
                nome_fonte=nome_fonte,
                beneficiario=titular,
                natureza=natureza,
                rend_trib=_centavos(r["rendimento"]),
                prev_oficial=prev_of_c,
                prev_compl_folha=prev_compl_cents,
                pensao_folha=pensao_folha_cents,
                irrf=_centavos(r.get("irrf", 0)),
                decimo_terceiro=_centavos(r.get("decimo_terceiro", 0)),
                irrf_13=_centavos(r.get("irrf_13", 0)),
                exclusivo_linha3_plr=plr_aqui,
                rras=rras_aqui,
                info_complementares=info_comp,
            ),
        )

    # 2B. Comprovantes de RRA cujas fontes pagadoras não estavam em rendimentos_pj
    seq_rra_extra = 0
    for cnpj_rra, lista_rra in rras_por_cnpj.items():
        if cnpj_rra in cnpjs_rra_consumidos:
            continue
        seq_rra_extra += 1
        nome_fonte_rra = lista_rra[0]["fonte_nome"]
        info_comp = []
        for item_rra in lista_rra:
            info_comp.append(
                f"RRA — Processo nº {item_rra['processo']}: "
                f"pagamento em {item_rra['mes_recebimento']:02d}/2025."
            )
            if item_rra["pensao_cents"] > 0:
                alim_rra = next(iter(alims_map.values()), None)
                if alim_rra is None:
                    raise AssertionError("RRA com pensão exige ao menos um alimentando")
                info_comp.extend(
                    [
                        f"Pensão alimentícia sobre RRA (Quadro 6, Linha 4, Proc. {item_rra['processo']}):",
                        f"  Beneficiário: {alim_rra.nome_completo} (CPF {alim_rra.cpf})",
                        f"  Valor descontado: {fmt_brl(Decimal(item_rra['pensao_cents']) / 100)}",
                    ]
                )
        adicionar_doc(
            f"comprovante_rendimentos_rra_{seq_rra_extra:02d}",
            _render_comprovante_in2060(
                cnpj_fonte=cnpj_rra,
                nome_fonte=nome_fonte_rra,
                beneficiario=titular,
                natureza="RRA — decisão judicial trabalhista",
                rras=lista_rra,
                info_complementares=info_comp,
            ),
        )

    # 2C. Comprovante de Lucros e Dividendos isentos (Quadro 4 Linha 5 — distrator informativo)
    if dividendos_cents > 0:
        cnpj_div = gerar_cnpj_valido("27451893")
        adicionar_doc(
            "comprovante_rendimentos_dividendos_01",
            _render_comprovante_in2060(
                cnpj_fonte=cnpj_div,
                nome_fonte="AURORA PARTICIPACOES E INVESTIMENTOS S.A.",
                beneficiario=titular,
                natureza="Lucros e dividendos distribuídos a acionista/sócio (isentos)",
                isentos_linha5_dividendos=dividendos_cents,
                info_complementares=[
                    "Distribuição de lucros e dividendos apurados com base em escrituração",
                    "contábil (art. 10 da Lei nº 9.249/1995) — rendimento isento.",
                ],
            ),
        )

    # 2D. Comprovantes de Rendimentos PJ de dependentes (um por fonte e por beneficiário)
    for idx_dep_pj, r in enumerate(caso.get("rendimentos_pj_dependentes", []), start=1):
        dep_obj = deps_map[r["dependente"].strip().upper()]
        cnpj = r.get("cnpj") or "33000167000101"
        nome_fonte = EMPRESAS_POR_CNPJ.get(cnpj, f"EMPRESA PAGADORA DEP {idx_dep_pj} LTDA")
        prev_of_c = _centavos(r.get("prev_oficial", 0))
        natureza = (
            "Bolsa-auxílio de estágio"
            if prev_of_c == 0 and _centavos(r.get("irrf", 0)) == 0
            else "Rendimentos do trabalho assalariado"
        )
        adicionar_doc(
            f"comprovante_rendimentos_dependente_{idx_dep_pj:02d}",
            _render_comprovante_in2060(
                cnpj_fonte=cnpj,
                nome_fonte=nome_fonte,
                beneficiario=dep_obj,
                natureza=natureza,
                rend_trib=_centavos(r["rendimento"]),
                prev_oficial=prev_of_c,
                irrf=_centavos(r.get("irrf", 0)),
                decimo_terceiro=_centavos(r.get("decimo_terceiro", 0)),
                irrf_13=_centavos(r.get("irrf_13", 0)),
            ),
        )

    # 3. Documentos de Carnê-Leão (Titular e Dependentes, separados por natureza e pessoa)
    def emitir_docs_carne_leao(benef: Pessoa, registros: list[dict[str, Any]], sufixo: str) -> None:
        if not registros:
            return
        if any(_centavos(m.get("alugueis", 0)) > 0 for m in registros):
            adicionar_doc(
                f"demonstrativo_alugueis_{sufixo}",
                _render_carne_leao_alugueis(benef, registros, rng),
            )
        if any(
            _centavos(m.get("pessoa_fisica", 0)) > 0 or _centavos(m.get("livro_caixa", 0)) > 0
            for m in registros
        ):
            adicionar_doc(
                f"demonstrativo_autonomo_livro_caixa_{sufixo}",
                _render_carne_leao_autonomo(benef, registros),
            )
        if any(_centavos(m.get("outros", 0)) > 0 for m in registros):
            adicionar_doc(
                f"demonstrativo_exterior_{sufixo}",
                _render_carne_leao_exterior(benef, registros),
            )
        if any(_centavos(m.get("previdencia", 0)) > 0 for m in registros):
            adicionar_doc(
                f"guias_inss_autonomo_{sufixo}",
                _render_carne_leao_inss(benef, registros),
            )
        if any(_centavos(m.get("darf_pago", 0)) > 0 for m in registros):
            adicionar_doc(
                f"darfs_carne_leao_{sufixo}",
                _render_carne_leao_darfs(benef, registros),
            )

    emitir_docs_carne_leao(titular, caso.get("carne_leao", []), "titular")

    cl_por_dep: dict[str, list[dict[str, Any]]] = {}
    for m in caso.get("carne_leao_dependentes", []):
        cl_por_dep.setdefault(m["dependente"].strip().upper(), []).append(m)
    for idx_cld, (dep_k, regs) in enumerate(cl_por_dep.items(), start=1):
        emitir_docs_carne_leao(deps_map[dep_k], regs, f"dependente_{idx_cld:02d}")

    # 4. Pagamentos: Saúde, Plano de Saúde + Reembolsos, Ensino, PGBL, Pensão
    recibos_saude: list[ReciboSaudeInfo] = []
    planos_avulsos: list[tuple[Pessoa, int]] = []
    seq_saude = 0
    seq_ensino = 0
    seq_pgbl = 0
    seq_pensao = 0

    alimentandos_com_ensino = {
        (p.get("beneficiario") or "").strip().upper()
        for p in pagamentos
        if p["codigo"] in ("01", "02") and p.get("tipo") == "A"
    }

    for idx_p, p in enumerate(pagamentos):
        cod = p["codigo"]
        tipo = p.get("tipo", "T")
        benef_curto = (p.get("beneficiario") or "").strip().upper()
        if tipo == "D" and benef_curto in deps_map:
            pessoa_benef = deps_map[benef_curto]
        elif tipo == "A" and benef_curto in alims_map:
            pessoa_benef = alims_map[benef_curto]
        else:
            pessoa_benef = titular

        val_c = _centavos(p["valor"])
        nd_c = _centavos(p.get("nao_dedutivel", 0))

        if cod == "26":
            if idx_p == plano_folha_idx:
                continue  # Já detalhado no Quadro 7 do Comprovante de Rendimentos
            if tipo == "D":
                planos_avulsos.append((pessoa_benef, val_c))
            elif deps_lista:
                nomes_g = [titular.nome_completo] + [d.nome_completo for d in deps_lista]
                div = _dividir_centavos_beneficiarios(val_c, nomes_g)
                planos_avulsos.append((titular, div[0][1]))
                for dep_o, (_, v_d) in zip(deps_lista, div[1:]):
                    planos_avulsos.append((dep_o, v_d))
            else:
                planos_avulsos.append((titular, val_c))
            continue

        if cod in ("09", "10", "11", "12", "13", "14", "21", "22"):
            seq_saude += 1
            mes_s = ((seq_saude * 2) % 11) + 1
            dia_s = 10 + (seq_saude * 3) % 17
            data_s = f"{dia_s:02d}/{mes_s:02d}/2025"
            prot = f"{rng.randint(100000, 999999)}"
            if cod == "21":
                prest_nome = HOSPITAIS_BRASIL[(seq_saude - 1) % len(HOSPITAIS_BRASIL)]
                prest_doc = gerar_cnpj_valido(f"{31000000 + seq_saude * 7919}")
                prest_tdoc = "CNPJ"
            elif cod == "22":
                prest_nome = CLINICAS_EXTERIOR[(seq_saude - 1) % len(CLINICAS_EXTERIOR)]
                prest_doc = f"EXT-CLIN-{seq_saude:03d}"
                prest_tdoc = "ID"
            else:
                prest_nome = NOMES_PROFISSIONAIS[(seq_saude - 1) % len(NOMES_PROFISSIONAIS)]
                prest_doc = gerar_cpf_valido(rng)
                prest_tdoc = "CPF"
            info_r = ReciboSaudeInfo(
                codigo_orig=cod,
                prestador_nome=prest_nome,
                prestador_doc=prest_doc,
                prestador_tipo_doc=prest_tdoc,
                paciente=pessoa_benef,
                valor_cents=val_c,
                reembolso_cents=nd_c,
                data_servico=data_s,
                protocolo=prot,
            )
            recibos_saude.append(info_r)
            adicionar_doc(
                f"recibo_saude_{seq_saude:02d}",
                _render_recibo_saude(titular, info_r, seq_saude),
            )
            continue

        if cod in ("01", "02"):
            seq_ensino += 1
            no_ext = cod == "02"
            if no_ext:
                inst_nome, nivel = UNIVERSIDADES_EXTERIOR[(seq_ensino - 1) % len(UNIVERSIDADES_EXTERIOR)]
                inst_cnpj = None
                nat_cob = "anuidade acadêmica de pós-graduação no exterior"
            else:
                inst_nome, nivel = ESCOLAS_BRASIL[(seq_ensino - 1) % len(ESCOLAS_BRASIL)]
                inst_cnpj = gerar_cnpj_valido(f"{42000000 + seq_ensino * 6131}")
                nat_cob = (
                    "taxa de matrícula escolar anual"
                    if seq_ensino > 1 and pessoa_benef.papel == "dependente"
                    else "mensalidades escolares regulares"
                )
            adicionar_doc(
                f"declaracao_ensino_{seq_ensino:02d}",
                _render_declaracao_ensino(
                    instituicao_nome=inst_nome,
                    instituicao_cnpj=inst_cnpj,
                    nivel_curso=nivel,
                    no_exterior=no_ext,
                    titular=titular,
                    aluno=pessoa_benef,
                    valor_cents=val_c,
                    natureza_cobranca=nat_cob,
                    seq=seq_ensino,
                ),
            )
            continue

        if cod == "36":
            if idx_p == pgbl_folha_idx:
                continue  # Já detalhado no Quadro 3 Linha 3 + Quadro 7
            seq_pgbl += 1
            seg_nome, seg_raiz, seg_susep = SEGURADORAS_PGBL[
                (seq_pgbl) % len(SEGURADORAS_PGBL)
            ]
            adicionar_doc(
                f"informe_pgbl_{seq_pgbl:02d}",
                _render_informe_pgbl(
                    entidade_nome=seg_nome,
                    entidade_cnpj=gerar_cnpj_valido(seg_raiz),
                    susep=seg_susep,
                    titular=titular,
                    valor_cents=val_c,
                    certificado=f"PGBL-{rng.randint(10000000, 99999999)}",
                ),
            )
            continue

        if cod in ("30", "31", "33", "34"):
            seq_pensao += 1
            em_folha = idx_p == pensao_folha_idx
            adicionar_doc(
                f"pensao_alimenticia_{seq_pensao:02d}",
                _render_pensao_alimenticia(
                    titular=titular,
                    alimentando=pessoa_benef,
                    codigo_orig=cod,
                    valor_cents=val_c,
                    descontada_em_folha=em_folha,
                    fonte_folha_nome=primeira_fonte_nome,
                    custeio_escolar=(benef_curto in alimentandos_com_ensino),
                    rng=rng,
                ),
            )
            continue

    # Declaração anual do plano de saúde (quando há mensalidades avulsas OU reembolsos)
    reembolsos = [r for r in recibos_saude if r.reembolso_cents > 0]
    if planos_avulsos or reembolsos:
        mod_obs = (
            "Plano Individual / Adesão Familiar"
            if planos_avulsos
            else "Plano Coletivo Empresarial — Demonstrativo de Reembolsos"
        )
        adicionar_doc(
            "declaracao_plano_saude_01",
            _render_declaracao_plano_saude(
                operadora_nome=operadora_nome,
                operadora_cnpj=operadora_cnpj,
                operadora_ans=operadora_ans,
                titular=titular,
                parcelas_mensalidade=planos_avulsos,
                reembolsos=reembolsos,
                modalidade_obs=mod_obs,
            ),
        )

    # 5. Distratores realistas: Informe bancário (poupança isenta + CDB exclusivo) em TODOS os casos
    banco_nome, banco_raiz = rng.choice(BANCOS_DISTRATORES)
    poup_c = (
        poupanca_caso_cents
        if poupanca_caso_cents is not None
        else rng.randint(18_000, 420_000)
    )
    cdb_liq_c = rng.randint(45_000, 680_000)
    cdb_irrf_c = (cdb_liq_c * 175) // 1000
    adicionar_doc(
        "informe_bancario_01",
        _render_informe_bancario(
            titular=titular,
            banco_nome=banco_nome,
            banco_cnpj=gerar_cnpj_valido(banco_raiz),
            poupanca_cents=poup_c,
            cdb_liquido_cents=cdb_liq_c,
            cdb_irrf_cents=cdb_irrf_c,
            rng=rng,
        ),
    )

    if fgts_cents > 0:
        adicionar_doc(
            "comprovante_fgts_01",
            _render_comprovante_fgts(titular, fgts_cents, rng),
        )

    # Guarda anti-vazamento sobre todos os documentos gerados
    vazamentos: list[str] = []
    for nome_arq, conteudo in documentos:
        vazamentos.extend(verificar_ausencia_vazamento(caso_id, nome_arq, conteudo))
    if vazamentos:
        raise AssertionError(
            f"Vazamento detectado no caso {caso_id} ({id_opaco}):\n  " + "\n  ".join(vazamentos)
        )

    return id_opaco, documentos


def gerar_todos_documentos(
    entradas_path: Path,
    saida_dir: Path,
    *,
    semente: int = SEMENTE_PADRAO,
    gerar_pdfs: bool = True,
    extrair_pdfs: bool = True,
) -> dict[str, Any]:
    """Gera pacotes completos (texto, PDF multipágina, pdf_texto e manifesto) para todos os casos."""
    bruto_entradas = entradas_path.read_bytes()
    casos = json.loads(bruto_entradas.decode("utf-8"))
    if gerar_pdfs and extrair_pdfs:
        localizar_pdftotext()

    saida_dir.mkdir(parents=True, exist_ok=True)
    pacotes_dir = saida_dir / "pacotes"
    pacotes_dir.mkdir(parents=True, exist_ok=True)

    ids_vistos: set[str] = set()
    registros_casos: list[dict[str, Any]] = []
    total_arquivos = 0
    total_pdfs_multipagina = 0

    for caso in casos:
        id_opaco, docs = gerar_pacote_caso(caso, semente=semente)
        if id_opaco in ids_vistos:
            raise AssertionError(f"Colisão de id_opaco: {id_opaco}")
        ids_vistos.add(id_opaco)

        dir_caso = pacotes_dir / id_opaco
        dir_txt = dir_caso / "texto"
        dir_pdf = dir_caso / "pdf"
        dir_pdf_txt = dir_caso / "pdf_texto"
        dir_txt.mkdir(parents=True, exist_ok=True)
        if gerar_pdfs:
            dir_pdf.mkdir(parents=True, exist_ok=True)
            if extrair_pdfs:
                dir_pdf_txt.mkdir(parents=True, exist_ok=True)

        arquivos_info: list[dict[str, Any]] = []
        for nome_base, conteudo in docs:
            total_arquivos += 1
            arq_txt = dir_txt / f"{nome_base}.txt"
            bytes_txt = conteudo.encode("utf-8")
            arq_txt.write_bytes(bytes_txt)

            item_arq: dict[str, Any] = {
                "nome": nome_base,
                "texto_rel": f"pacotes/{id_opaco}/texto/{nome_base}.txt",
                "texto_sha256": sha256_bytes(bytes_txt),
            }
            if gerar_pdfs:
                arq_pdf = dir_pdf / f"{nome_base}.pdf"
                num_pags, pdf_hash = escrever_pdf_multipagina(
                    conteudo, arq_pdf, titulo=f"Dossiê {id_opaco} — {nome_base}"
                )
                if num_pags >= 2:
                    total_pdfs_multipagina += 1
                item_arq["pdf_rel"] = f"pacotes/{id_opaco}/pdf/{nome_base}.pdf"
                item_arq["pdf_sha256"] = pdf_hash
                item_arq["pdf_paginas"] = num_pags

                if extrair_pdfs:
                    txt_extraido = extrair_texto_pdf(arq_pdf)
                    vaz = verificar_ausencia_vazamento(caso["id"], f"{nome_base}.pdf", txt_extraido)
                    if vaz:
                        raise AssertionError(f"Vazamento no texto extraído de PDF: {vaz}")
                    arq_pdf_txt = dir_pdf_txt / f"{nome_base}.txt"
                    bytes_ext = txt_extraido.encode("utf-8")
                    arq_pdf_txt.write_bytes(bytes_ext)
                    item_arq["pdf_texto_rel"] = f"pacotes/{id_opaco}/pdf_texto/{nome_base}.txt"
                    item_arq["pdf_texto_sha256"] = sha256_bytes(bytes_ext)

            arquivos_info.append(item_arq)

        registros_casos.append(
            {
                "id_opaco": id_opaco,
                "caso_id": caso["id"],
                "total_arquivos": len(arquivos_info),
                "arquivos": arquivos_info,
            }
        )

    manifesto = {
        "versao": VERSAO_GERADOR,
        "semente": semente,
        "fonte_leiaute": FONTE_LEIAUTE,
        "extrator_pdf": "pdftotext -layout -enc UTF-8" if (gerar_pdfs and extrair_pdfs) else None,
        "entradas_sha256": sha256_bytes(bruto_entradas),
        "total_casos": len(registros_casos),
        "total_arquivos": total_arquivos,
        "total_pdfs_multipagina": total_pdfs_multipagina,
        "casos": registros_casos,
    }
    manifesto_path = saida_dir / "manifesto.json"
    manifesto_path.write_text(
        json.dumps(manifesto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return manifesto


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--entradas", type=Path, default=ENTRADAS_PADRAO)
    ap.add_argument(
        "--saida",
        type=Path,
        default=SAIDA_PADRAO,
        help=f"Diretório de saída dos pacotes e manifesto (padrão: {SAIDA_PADRAO})",
    )
    ap.add_argument("--semente", type=int, default=SEMENTE_PADRAO)
    ap.add_argument("--sem-pdf", action="store_true", help="Gera apenas os arquivos .txt (sem PDF)")
    ap.add_argument(
        "--gravar-manifesto-repo",
        action="store_true",
        help=f"Atualiza o manifesto de referência versionado em {MANIFESTO_VERSIONADO}",
    )
    ap.add_argument(
        "--conferir-manifesto-repo",
        action="store_true",
        help="Falha se os hashes determinísticos divergirem do manifesto versionado no repo",
    )
    args = ap.parse_args(argv)

    manifesto = gerar_todos_documentos(
        args.entradas,
        args.saida,
        semente=args.semente,
        gerar_pdfs=not args.sem_pdf,
        extrair_pdfs=not args.sem_pdf,
    )

    if args.gravar_manifesto_repo:
        # Remove pdf_texto_sha256 opcional? Não: no manifesto versionado guardamos tudo que é
        # determinístico por gerador (texto_sha256, pdf_sha256, pdf_paginas), pois `pdftotext`
        # pode variar espaços mínimos entre versões do Poppler em diferentes distros.
        manifesto_repo = _manifesto_portavel(manifesto)
        MANIFESTO_VERSIONADO.write_text(
            json.dumps(manifesto_repo, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )

    if args.conferir_manifesto_repo:
        if not MANIFESTO_VERSIONADO.is_file():
            raise SystemExit(f"manifesto versionado ausente em {MANIFESTO_VERSIONADO}")
        esperado = json.loads(MANIFESTO_VERSIONADO.read_text(encoding="utf-8"))
        atual = _manifesto_portavel(manifesto)
        if atual != esperado:
            raise SystemExit(
                "manifesto gerado diverge de benchmark/irpf/documentos-manifesto.json; "
                "rode gerar_documentos.py --gravar-manifesto-repo"
            )

    resumo = {
        "saida": str(args.saida),
        "manifesto": str(args.saida / "manifesto.json"),
        "total_casos": manifesto["total_casos"],
        "total_arquivos": manifesto["total_arquivos"],
        "total_pdfs_multipagina": manifesto["total_pdfs_multipagina"],
    }
    print(json.dumps(resumo, ensure_ascii=False, indent=2))
    return 0


def _manifesto_portavel(manifesto: dict[str, Any]) -> dict[str, Any]:
    """Subconjunto do manifesto 100% independente da versão do binário `pdftotext`."""
    casos_port = []
    for c in manifesto["casos"]:
        arqs = []
        for a in c["arquivos"]:
            item = {
                "nome": a["nome"],
                "texto_rel": a["texto_rel"],
                "texto_sha256": a["texto_sha256"],
            }
            if "pdf_sha256" in a:
                item["pdf_rel"] = a["pdf_rel"]
                item["pdf_sha256"] = a["pdf_sha256"]
                item["pdf_paginas"] = a["pdf_paginas"]
            arqs.append(item)
        casos_port.append(
            {
                "id_opaco": c["id_opaco"],
                "caso_id": c["caso_id"],
                "total_arquivos": c["total_arquivos"],
                "arquivos": arqs,
            }
        )
    return {
        "versao": manifesto["versao"],
        "semente": manifesto["semente"],
        "fonte_leiaute": manifesto["fonte_leiaute"],
        "entradas_sha256": manifesto["entradas_sha256"],
        "total_casos": manifesto["total_casos"],
        "total_arquivos": manifesto["total_arquivos"],
        "total_pdfs_multipagina": manifesto["total_pdfs_multipagina"],
        "casos": casos_port,
    }


if __name__ == "__main__":
    sys.exit(main())
