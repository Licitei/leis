#!/usr/bin/env python3
"""Extrator de referência baseado em regras (sem LLM) — prova de suficiência dos documentos IRPF.

Lê EXCLUSIVAMENTE os arquivos de texto (ou os textos extraídos dos PDFs via `pdftotext`) de cada
pacote opaco `pacotes/<id_opaco>/`, remonta o objeto `CasoDeclaracao` completo sem consultar
`entradas.json` nem `gabarito/`, executa o motor Rust (`scripts/formal/irpf`) e valida que o
resultado bate **104/104 strict** (1.040/1.040 linhas + 7/7 RRA exclusivo) contra o gabarito
oficial do PGD IRPF 2026.

Nível de garantia (`NIVEIS.md`): `teste` (prova empírica de suficiência informacional e
consistência interna dos documentos sintéticos; NÃO é prova formal nem substitui avaliação real).
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any

from pontuar import achatar, carregar_gold, pontuar

DIR_BENCH = Path(__file__).resolve().parent
RAIZ = DIR_BENCH.parents[1]
GABARITO_PADRAO = DIR_BENCH / "gabarito" / "oficial-pgd2026.jsonl"
DOCS_PADRAO = Path.home() / ".cache" / "ci-tmp" / "irpf-documentos"
RUST_BIN_PADRAO = RAIZ / "scripts/formal/irpf/target/release/irpf"

CPF_RE = re.compile(r"\b(\d{3}\.\d{3}\.\d{3}-\d{2})\b")
CNPJ_RE = re.compile(r"\b(\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2})\b")
BRL_NUM_RE = re.compile(r"(?:R\$\s*)?(\d{1,3}(?:\.\d{3})*,\d{2}|\d+,\d{2})")


def parse_brl(texto: str) -> float:
    m = BRL_NUM_RE.search(texto)
    if not m:
        raise ValueError(f"valor monetário BRL não encontrado em: {texto!r}")
    bruto = m.group(1).replace(".", "").replace(",", ".")
    return float(Decimal(bruto))


def parse_brl_ultimo(linha: str) -> float:
    matches = BRL_NUM_RE.findall(linha)
    if not matches:
        raise ValueError(f"valor monetário BRL não encontrado na linha: {linha!r}")
    return float(Decimal(matches[-1].replace(".", "").replace(",", ".")))


def limpar_digitos(s: str) -> str:
    return re.sub(r"\D", "", s)


def _codigo_dependencia_por_parentesco(texto: str) -> str:
    low = texto.lower()
    if "cônjuge" in low or "companheiro" in low:
        return "11"
    if "universitário" in low or "escola técnica" in low or "24 anos" in low:
        return "22"
    if "pais" in low or "avós" in low or "bisavós" in low:
        return "31"
    return "21"


def _parse_ficha_cadastral(texto: str) -> tuple[dict[str, str], dict[str, dict[str, str]], set[str]]:
    """Retorna `(titular_info, dependentes_por_cpf, processos_rra_ajuste)`."""
    titular: dict[str, str] = {}
    deps_por_cpf: dict[str, dict[str, str]] = {}
    rra_ajuste: set[str] = set()

    secao = ""
    dep_atual: dict[str, str] | None = None

    for raw in texto.splitlines():
        linha = raw.strip()
        if not linha:
            continue
        if linha.startswith("DADOS DO CONTRIBUINTE TITULAR"):
            secao = "titular"
            continue
        if linha.startswith("DEPENDENTES A INCLUIR"):
            secao = "dependentes"
            continue
        if linha.startswith("OPÇÃO EXPRESSA DE TRIBUTAÇÃO DE RENDIMENTOS RECEBIDOS ACUMULADAMENTE"):
            if dep_atual and "cpf" in dep_atual:
                deps_por_cpf[dep_atual["cpf"]] = dep_atual
                dep_atual = None
            secao = "rra"
            continue
        if linha.startswith("OBSERVAÇÃO"):
            if dep_atual and "cpf" in dep_atual:
                deps_por_cpf[dep_atual["cpf"]] = dep_atual
                dep_atual = None
            secao = "obs"
            continue

        if secao == "titular":
            if linha.startswith("Nome completo"):
                titular["nome"] = linha.split(":", 1)[1].strip()
            elif linha.startswith("CPF"):
                titular["cpf"] = linha.split(":", 1)[1].strip()
            elif linha.startswith("Data de nascimento"):
                titular["nascimento"] = linha.split(":", 1)[1].strip()
        elif secao == "dependentes":
            if linha.startswith("Dependente "):
                if dep_atual and "cpf" in dep_atual:
                    deps_por_cpf[dep_atual["cpf"]] = dep_atual
                dep_atual = {}
            elif dep_atual is not None:
                if linha.startswith("Nome completo"):
                    dep_atual["nome"] = linha.split(":", 1)[1].strip()
                elif linha.startswith("CPF"):
                    dep_atual["cpf"] = linha.split(":", 1)[1].strip()
                elif linha.startswith("Data de nascimento"):
                    dep_atual["nascimento"] = linha.split(":", 1)[1].strip()
                elif linha.startswith("Parentesco"):
                    dep_atual["codigo"] = _codigo_dependencia_por_parentesco(
                        linha.split(":", 1)[1].strip()
                    )
        elif secao == "rra":
            m_proc = re.search(r"Processo\s+nº\s+([0-9.\-]+).*OPÇÃO PELO AJUSTE ANUAL", linha)
            if m_proc:
                rra_ajuste.add(m_proc.group(1))

    if dep_atual and "cpf" in dep_atual:
        deps_por_cpf[dep_atual["cpf"]] = dep_atual

    if "cpf" not in titular:
        raise ValueError("Ficha cadastral sem CPF do titular")
    return titular, deps_por_cpf, rra_ajuste


def _parse_comprovante_in2060(
    texto: str,
    titular_cpf: str,
    deps_por_cpf: dict[str, dict[str, str]],
    rra_ajuste: set[str],
    alims_por_cpf: dict[str, str],
) -> dict[str, Any]:
    """Extrai dados tributáveis, deduções em folha, RRA e plano de saúde do Comprovante IN 2.060/2021."""
    linhas = [l.rstrip() for l in texto.splitlines()]
    quadro = 0
    cnpj_fonte = ""
    cpf_benef = ""

    q3 = {"rendimento": 0.0, "prev_oficial": 0.0, "prev_compl": 0.0, "pensao": 0.0, "irrf": 0.0}
    q5 = {"decimo_terceiro": 0.0, "irrf_13": 0.0}
    rras: list[dict[str, Any]] = []
    rra_atual: dict[str, Any] | None = None
    linhas_q7: list[str] = []

    q3_esperando_linha3 = False

    for raw in linhas:
        l = raw.strip()
        if not l:
            continue
        if l.startswith("1. Fonte Pagadora"):
            quadro = 1
            continue
        if l.startswith("2. Pessoa Física Beneficiária"):
            quadro = 2
            continue
        if l.startswith("3. Rendimentos Tributáveis"):
            quadro = 3
            continue
        if l.startswith("4. Rendimentos Isentos"):
            quadro = 4
            continue
        if l.startswith("5. Rendimentos Sujeitos à Tributação Exclusiva"):
            quadro = 5
            continue
        if l.startswith("6. Rendimentos Recebidos Acumuladamente"):
            quadro = 6
            continue
        if l.startswith("7. Informações Complementares"):
            if rra_atual is not None:
                rras.append(rra_atual)
                rra_atual = None
            quadro = 7
            continue
        if l.startswith("8. Responsável pelas Informações"):
            quadro = 8
            continue

        if quadro == 1 and l.startswith("CNPJ/CPF:"):
            m = CNPJ_RE.search(l)
            if m:
                cnpj_fonte = limpar_digitos(m.group(1))
        elif quadro == 2 and l.startswith("CPF:"):
            m = CPF_RE.search(l)
            if m:
                cpf_benef = m.group(1)
        elif quadro == 3:
            if l.startswith("1. Total dos rendimentos"):
                q3["rendimento"] = parse_brl_ultimo(l)
            elif l.startswith("2. Contribuição previdenciária oficial"):
                q3["prev_oficial"] = parse_brl_ultimo(l)
            elif l.startswith("3. Contribuição a entidades de previdência complementar"):
                if BRL_NUM_RE.search(l):
                    q3["prev_compl"] = parse_brl_ultimo(l)
                    q3_esperando_linha3 = False
                else:
                    q3_esperando_linha3 = True
            elif q3_esperando_linha3 and BRL_NUM_RE.search(l) and not l.startswith("4."):
                q3["prev_compl"] = parse_brl_ultimo(l)
                q3_esperando_linha3 = False
            elif l.startswith("4. Pensão alimentícia"):
                q3["pensao"] = parse_brl_ultimo(l)
            elif l.startswith("5. Imposto sobre a Renda Retido na Fonte"):
                q3["irrf"] = parse_brl_ultimo(l)
        elif quadro == 5:
            if l.startswith("1. 13º"):
                q5["decimo_terceiro"] = parse_brl_ultimo(l)
            elif l.startswith("2. Imposto sobre a Renda Retido na Fonte sobre 13º"):
                q5["irrf_13"] = parse_brl_ultimo(l)
        elif quadro == 6:
            m_rra = re.match(
                r"6\.\d+\s+Número do processo:\s*(\S+)\s+Quantidade de meses:\s*(\d+)[,.]\d+", l
            )
            if m_rra:
                if rra_atual is not None:
                    rras.append(rra_atual)
                proc_num = m_rra.group(1)
                num_meses = int(m_rra.group(2))
                rra_atual = {
                    "cnpj": cnpj_fonte,
                    "processo": proc_num,
                    "num_meses": num_meses,
                    "rendimento": 0.0,
                    "prev_oficial": 0.0,
                    "pensao": 0.0,
                    "irrf": 0.0,
                    "mes_recebimento": 6,
                    "opcao": "ajuste" if proc_num in rra_ajuste else "exclusiva",
                }
            elif rra_atual is not None:
                if l.startswith("1. Total dos rendimentos tributáveis"):
                    rra_atual["rendimento"] = parse_brl_ultimo(l)
                elif l.startswith("3. Dedução: Contribuição previdenciária oficial"):
                    rra_atual["prev_oficial"] = parse_brl_ultimo(l)
                elif l.startswith("4. Dedução: Pensão alimentícia"):
                    rra_atual["pensao"] = parse_brl_ultimo(l)
                elif l.startswith("5. Imposto sobre a Renda Retido na Fonte"):
                    rra_atual["irrf"] = parse_brl_ultimo(l)
        elif quadro == 7:
            linhas_q7.append(l)

    if rra_atual is not None:
        rras.append(rra_atual)

    # Parse do Quadro 7: mês de RRA, beneficiário de pensão em folha, plano de saúde em folha
    mes_por_proc: dict[str, int] = {}
    benef_pensao_folha: str = ""
    pagamentos_folha: list[dict[str, Any]] = []

    bloco_q7 = ""
    for l in linhas_q7:
        m_mes_rra = re.search(r"Processo\s+nº\s+([0-9.\-]+):\s*pagamento\s+em\s+(\d{2})/2025", l)
        if m_mes_rra:
            mes_por_proc[m_mes_rra.group(1)] = int(m_mes_rra.group(2))
            continue
        if l.startswith("Pensão alimentícia judicial descontada em folha"):
            bloco_q7 = "pensao_folha"
            continue
        if l.startswith("Pensão alimentícia sobre RRA"):
            bloco_q7 = "pensao_rra"
            continue
        if l.startswith("Plano privado de assistência à saúde"):
            bloco_q7 = "plano_folha"
            continue
        if l.startswith("Previdência complementar descontada em folha"):
            bloco_q7 = "pgbl_folha"
            continue
        if l.startswith("O total informado na Linha 3 do Quadro 5"):
            bloco_q7 = "plr"
            continue

        if bloco_q7 == "pensao_folha" and l.startswith("Beneficiário:"):
            m_b = re.match(r"Beneficiário:\s*(.+?)\s*\(CPF\s+(\d{3}\.\d{3}\.\d{3}-\d{2})\)", l)
            if m_b:
                benef_pensao_folha = m_b.group(1).strip()
                alims_por_cpf[m_b.group(2)] = benef_pensao_folha
        elif bloco_q7 == "plano_folha" and l.startswith("- "):
            m_pl = re.match(
                r"-\s+(Titular|Dependente):\s*(.+?)\s*\(CPF\s+(\d{3}\.\d{3}\.\d{3}-\d{2})\):\s*R\$\s*([\d.,]+)",
                l,
            )
            if m_pl:
                papel_s, nome_p, cpf_p, val_s = m_pl.groups()
                val = parse_brl(val_s)
                if val > 0:
                    if papel_s == "Dependente" and cpf_p in deps_por_cpf:
                        pagamentos_folha.append(
                            {
                                "codigo": "26",
                                "tipo": "D",
                                "beneficiario": deps_por_cpf[cpf_p]["nome"],
                                "valor": val,
                            }
                        )
                    else:
                        pagamentos_folha.append({"codigo": "26", "tipo": "T", "valor": val})

    # Deduções da Linha 3 (PGBL em folha) e Linha 4 (Pensão judicial em folha)
    if q3["prev_compl"] > 0:
        pagamentos_folha.append({"codigo": "36", "tipo": "T", "valor": q3["prev_compl"]})
    if q3["pensao"] > 0:
        pagamentos_folha.append(
            {
                "codigo": "30",
                "tipo": "A",
                "beneficiario": benef_pensao_folha or "ALIMENTANDO",
                "valor": q3["pensao"],
            }
        )

    rras_validos: list[dict[str, Any]] = []
    for item in rras:
        if item["rendimento"] > 0 or item["irrf"] > 0:
            proc_k = item["processo"]
            rras_validos.append(
                {
                    "cnpj": item["cnpj"],
                    "opcao": item["opcao"],
                    "rendimento": item["rendimento"],
                    "prev_oficial": item["prev_oficial"],
                    "pensao": item["pensao"],
                    "irrf": item["irrf"],
                    "mes_recebimento": mes_por_proc.get(proc_k, item["mes_recebimento"]),
                    "num_meses": item["num_meses"],
                }
            )

    rend_pj_titular: list[dict[str, Any]] = []
    rend_pj_dep: list[dict[str, Any]] = []
    if q3["rendimento"] > 0 or q3["prev_oficial"] > 0 or q3["irrf"] > 0:
        reg = {
            "cnpj": cnpj_fonte,
            "rendimento": q3["rendimento"],
            "prev_oficial": q3["prev_oficial"],
            "irrf": q3["irrf"],
            "decimo_terceiro": q5["decimo_terceiro"],
            "irrf_13": q5["irrf_13"],
        }
        if cpf_benef == titular_cpf:
            rend_pj_titular.append(reg)
        elif cpf_benef in deps_por_cpf:
            reg["dependente"] = deps_por_cpf[cpf_benef]["nome"]
            rend_pj_dep.append(reg)
        else:
            raise ValueError(f"Beneficiário desconhecido no Comprovante IN 2.060: CPF {cpf_benef}")

    return {
        "rendimentos_pj": rend_pj_titular,
        "rendimentos_pj_dependentes": rend_pj_dep,
        "rra": rras_validos,
        "pagamentos_folha": pagamentos_folha,
    }


def _parse_pensao_alimenticia(
    texto: str, alims_por_cpf: dict[str, str]
) -> list[dict[str, Any]]:
    """Registra o alimentando e retorna pagamento de pensão apenas se pago diretamente (não em folha)."""
    m_alim = re.search(
        r"Alimentando\s*\(benef\.\)\s*:\s*(.+?)\s*\(CPF\s+(\d{3}\.\d{3}\.\d{3}-\d{2})\)", texto
    )
    if not m_alim:
        raise ValueError("Documento de pensão alimentícia sem identificação do alimentando")
    nome_alim = m_alim.group(1).strip()
    cpf_alim = m_alim.group(2).strip()
    alims_por_cpf[cpf_alim] = nome_alim

    if "Desconto direto em folha de pagamento" in texto:
        return []  # Já computado na Linha 4 do Quadro 3 do Comprovante de Rendimentos

    judicial = "DECISÃO JUDICIAL" in texto or "Sentença Judicial" in texto
    exterior = "RESIDENTE NO EXTERIOR" in texto or "Residência alimentando : Exterior" in texto
    if judicial:
        cod = "31" if exterior else "30"
    else:
        cod = "34" if exterior else "33"

    m_tot = re.search(r"TOTAL ANUAL PAGO EM 2025\s*:\s*R\$\s*([\d.,]+)", texto)
    if not m_tot:
        raise ValueError("Documento de pensão alimentícia direta sem total anual pago")
    return [
        {
            "codigo": cod,
            "tipo": "A",
            "beneficiario": nome_alim,
            "valor": parse_brl(m_tot.group(1)),
        }
    ]


def _parse_recibo_saude(
    texto: str, titular_cpf: str, deps_por_cpf: dict[str, dict[str, str]]
) -> dict[str, Any]:
    """Extrai despesa de saúde em texto livre (sem código PGD) para cruzamento com reembolsos."""
    if "DESPESA MÉDICO-HOSPITALAR REALIZADA NO EXTERIOR" in texto:
        cod = "22"
        m_id = re.search(r"Identificação prestador\s*:\s*(\S+)", texto)
        prest_doc = m_id.group(1).strip() if m_id else "EXTERIOR"
        m_pac = re.search(r"Paciente atendido\s*:\s*(.+?)\s*\(CPF\s+(\d{3}\.\d{3}\.\d{3}-\d{2})\)", texto)
        cpf_pac = m_pac.group(2) if m_pac else titular_cpf
        m_val = re.search(r"Valor total pago \(em BRL\)\s*:\s*R\$\s*([\d.,]+)", texto)
        val = parse_brl(m_val.group(1)) if m_val else 0.0
    elif "RECIBO HOSPITALAR" in texto:
        cod = "21"
        m_cnpj = CNPJ_RE.search(texto)
        prest_doc = m_cnpj.group(1) if m_cnpj else ""
        m_cpf = re.search(r"CPF do paciente\s*:\s*(\d{3}\.\d{3}\.\d{3}-\d{2})", texto)
        cpf_pac = m_cpf.group(1) if m_cpf else titular_cpf
        m_val = re.search(r"Valor total pago\s*:\s*R\$\s*([\d.,]+)", texto)
        val = parse_brl(m_val.group(1)) if m_val else 0.0
    else:
        up = texto.upper()
        if "FONOAUDIÓLOGO" in up or "CRFA" in up:
            cod = "09"
        elif "DENTISTA" in up or "CRO/" in up or "ODONTOLÓGICO" in up:
            cod = "11"
        elif "PSICÓLOGO" in up or "CRP " in up or "PSICOTERAPIA" in up:
            cod = "12"
        elif "TERAPEUTA OCUPACIONAL" in up or "-TO" in up:
            cod = "14"
        elif "FISIOTERAPEUTA" in up or "FISIOTERAPIA" in up:
            cod = "13"
        else:
            cod = "10"

        m_pcpf = re.search(r"(?:CPF do profissional\s*:|CPF\s+nº)\s*(\d{3}\.\d{3}\.\d{3}-\d{2})", texto)
        if not m_pcpf:
            raise ValueError("Recibo de saúde sem CPF do profissional")
        prest_doc = m_pcpf.group(1)

        m_pac = re.search(r"CPF do paciente\s*:\s*(\d{3}\.\d{3}\.\d{3}-\d{2})", texto)
        if not m_pac:
            raise ValueError("Recibo de saúde sem CPF do paciente")
        cpf_pac = m_pac.group(1)

        m_val = re.search(
            r"(?:Valor recebido|Total efetivamente pago)\s*:\s*R\$\s*([\d.,]+)", texto
        )
        if not m_val:
            raise ValueError("Recibo de saúde sem valor pago")
        val = parse_brl(m_val.group(1))

    if cpf_pac in deps_por_cpf:
        tipo = "D"
        benef = deps_por_cpf[cpf_pac]["nome"]
    else:
        tipo = "T"
        benef = ""

    return {
        "codigo": cod,
        "tipo": tipo,
        "beneficiario": benef,
        "valor": val,
        "nao_dedutivel": 0.0,
        "_chave_reembolso": (cpf_pac, prest_doc),
    }


def _parse_declaracao_plano_saude(
    texto: str, deps_por_cpf: dict[str, dict[str, str]]
) -> tuple[list[dict[str, Any]], dict[tuple[str, str], float]]:
    """Extrai mensalidades avulsas de plano de saúde e mapa de reembolsos `(cpf_pac, doc_prest) -> valor`."""
    pagamentos: list[dict[str, Any]] = []
    reembolsos: dict[tuple[str, str], float] = {}

    secao = 0
    cpf_benef_atual = ""
    cpf_pac_reemb = ""
    doc_prest_reemb = ""

    for raw in texto.splitlines():
        l = raw.strip()
        if not l:
            continue
        if l.startswith("1. MENSALIDADES PAGAS"):
            secao = 1
            continue
        if l.startswith("2. DEMONSTRATIVO DE REEMBOLSOS"):
            secao = 2
            continue

        if secao == 1:
            m_b = re.match(r"-\s+Beneficiário:\s*(.+?)\s*\(CPF\s+(\d{3}\.\d{3}\.\d{3}-\d{2})\)", l)
            if m_b:
                cpf_benef_atual = m_b.group(2)
                continue
            m_v = re.search(r"Valor anual pago:\s*R\$\s*([\d.,]+)", l)
            if m_v and cpf_benef_atual:
                val = parse_brl(m_v.group(1))
                if val > 0:
                    if cpf_benef_atual in deps_por_cpf:
                        pagamentos.append(
                            {
                                "codigo": "26",
                                "tipo": "D",
                                "beneficiario": deps_por_cpf[cpf_benef_atual]["nome"],
                                "valor": val,
                            }
                        )
                    else:
                        pagamentos.append({"codigo": "26", "tipo": "T", "valor": val})
                cpf_benef_atual = ""
        elif secao == 2:
            if l.startswith("Paciente"):
                m_c = CPF_RE.search(l)
                if m_c:
                    cpf_pac_reemb = m_c.group(1)
            elif l.startswith("Prestador"):
                m_doc = re.search(r"\((?:CPF|CNPJ|ID)\s+([^)]+)\)", l)
                if m_doc:
                    doc_prest_reemb = m_doc.group(1).strip()
            elif l.startswith("Valor reembolsado pelo plano:"):
                val_r = parse_brl_ultimo(l)
                chave = (cpf_pac_reemb, doc_prest_reemb)
                reembolsos[chave] = round(reembolsos.get(chave, 0.0) + val_r, 2)

    return pagamentos, reembolsos


def _parse_declaracao_ensino(
    texto: str,
    titular_cpf: str,
    deps_por_cpf: dict[str, dict[str, str]],
    alims_por_cpf: dict[str, str],
) -> dict[str, Any]:
    m_cpf = re.search(r"CPF do\(a\) aluno\(a\)\s*:\s*(\d{3}\.\d{3}\.\d{3}-\d{2})", texto)
    if not m_cpf:
        raise ValueError("Declaração de ensino sem CPF do aluno")
    cpf_aluno = m_cpf.group(1)

    m_pais = re.search(r"País da instituição\s*:\s*(\S+)", texto)
    no_exterior = bool(m_pais and m_pais.group(1).lower().startswith("exterior"))
    cod = "02" if no_exterior else "01"

    m_val = re.search(r"Valor total pago em 2025\s*:\s*R\$\s*([\d.,]+)", texto)
    if not m_val:
        raise ValueError("Declaração de ensino sem valor total pago")
    val = parse_brl(m_val.group(1))

    if cpf_aluno == titular_cpf:
        return {"codigo": cod, "tipo": "T", "valor": val}
    if cpf_aluno in deps_por_cpf:
        return {"codigo": cod, "tipo": "D", "beneficiario": deps_por_cpf[cpf_aluno]["nome"], "valor": val}
    if cpf_aluno in alims_por_cpf:
        return {"codigo": cod, "tipo": "A", "beneficiario": alims_por_cpf[cpf_aluno], "valor": val}
    raise ValueError(f"Aluno desconhecido na declaração de ensino: CPF {cpf_aluno}")


def _parse_informe_pgbl(texto: str) -> dict[str, Any]:
    for raw in texto.splitlines():
        l = raw.strip()
        if l.startswith("Total de contribuições pagas pelo participante em 2025"):
            return {"codigo": "36", "tipo": "T", "valor": parse_brl_ultimo(l)}
    raise ValueError("Informe de PGBL sem total de contribuições")


def _parse_carne_leao_doc(
    texto: str,
    titular_cpf: str,
    deps_por_cpf: dict[str, dict[str, str]],
    acumulador: dict[tuple[str, int], dict[str, float]],
) -> None:
    """Atualiza `acumulador[(cpf_pessoa, mes)]` com os valores mensais do demonstrativo/DARF/GPS."""
    m_cpf = re.search(r"(?:CPF do locador|CPF)\s*:\s*(\d{3}\.\d{3}\.\d{3}-\d{2})", texto)
    if not m_cpf:
        raise ValueError("Documento de carnê-leão sem CPF do beneficiário/contribuinte")
    cpf = m_cpf.group(1)
    if cpf != titular_cpf and cpf not in deps_por_cpf:
        raise ValueError(f"CPF desconhecido em documento de carnê-leão: {cpf}")

    if "RECIBOS DE ALUGUÉIS RECEBIDOS DE PESSOA FÍSICA" in texto:
        tipo_doc = "alugueis"
    elif "SERVIÇOS AUTÔNOMOS (PESSOAS FÍSICAS) E LIVRO-CAIXA" in texto:
        tipo_doc = "autonomo"
    elif "RENDIMENTOS RECEBIDOS DE FONTES NO EXTERIOR" in texto:
        tipo_doc = "exterior"
    elif "PREVIDÊNCIA SOCIAL (INSS CONTRIBUINTE INDIVIDUAL)" in texto:
        tipo_doc = "previdencia"
    elif "DARF CARNÊ-LEÃO" in texto:
        tipo_doc = "darf_pago"
    else:
        raise ValueError("Tipo de documento de carnê-leão não reconhecido")

    for raw in texto.splitlines():
        l = raw.strip()
        m_mes = re.match(r"^(\d{2})/2025\s+(.+)$", l)
        if not m_mes:
            continue
        mes = int(m_mes.group(1))
        resto = m_mes.group(2)
        valores = [float(Decimal(v.replace(".", "").replace(",", "."))) for v in BRL_NUM_RE.findall(resto)]
        if not valores:
            continue
        reg = acumulador.setdefault((cpf, mes), {})
        if tipo_doc == "autonomo":
            if len(valores) < 2:
                raise ValueError(f"Linha de autônomo/livro-caixa malformada: {l!r}")
            reg["pessoa_fisica"] = round(reg.get("pessoa_fisica", 0.0) + valores[0], 2)
            reg["livro_caixa"] = round(reg.get("livro_caixa", 0.0) + valores[1], 2)
        elif tipo_doc == "exterior":
            reg["outros"] = round(reg.get("outros", 0.0) + valores[-1], 2)
        else:
            reg[tipo_doc] = round(reg.get(tipo_doc, 0.0) + valores[-1], 2)


def extrair_caso_de_documentos(
    arquivos: list[tuple[str, str]], *, id_caso: str | None = None
) -> dict[str, Any]:
    """Remonta um objeto `CasoDeclaracao` lendo apenas os conteúdos textuais dos arquivos do pacote."""
    ficha_txt = None
    outros: list[tuple[str, str]] = []
    for nome, conteudo in arquivos:
        if "FICHA CADASTRAL DO CONTRIBUINTE" in conteudo:
            ficha_txt = conteudo
        else:
            outros.append((nome, conteudo))

    if ficha_txt is None:
        raise ValueError("Pacote de documentos sem ficha cadastral do contribuinte")

    titular, deps_por_cpf, rra_ajuste = _parse_ficha_cadastral(ficha_txt)
    titular_cpf = titular["cpf"]
    alims_por_cpf: dict[str, str] = {}

    # 1ª passagem: documentos de pensão e comprovantes IN 2.060 (registram todos os alimentandos)
    rendimentos_pj: list[dict[str, Any]] = []
    rendimentos_pj_dep: list[dict[str, Any]] = []
    rra_lista: list[dict[str, Any]] = []
    pagamentos: list[dict[str, Any]] = []
    restantes: list[tuple[str, str]] = []

    for nome, conteudo in outros:
        if "COMPROVANTE DE RENDIMENTOS PAGOS E DE IMPOSTO SOBRE A RENDA RETIDO NA FONTE" in conteudo:
            res = _parse_comprovante_in2060(
                conteudo, titular_cpf, deps_por_cpf, rra_ajuste, alims_por_cpf
            )
            rendimentos_pj.extend(res["rendimentos_pj"])
            rendimentos_pj_dep.extend(res["rendimentos_pj_dependentes"])
            rra_lista.extend(res["rra"])
            pagamentos.extend(res["pagamentos_folha"])
        elif (
            "DECISÃO JUDICIAL DE ALIMENTOS" in conteudo
            or "ESCRITURA PÚBLICA DE ALIMENTOS" in conteudo
            or "ESCRITURA PÚBLICA DE DIVÓRCIO" in conteudo
        ):
            pagamentos.extend(_parse_pensao_alimenticia(conteudo, alims_por_cpf))
        else:
            restantes.append((nome, conteudo))

    # 2ª passagem: recibos de saúde, plano de saúde/reembolsos, ensino, PGBL, carnê-leão e distratores
    recibos_saude: list[dict[str, Any]] = []
    reembolsos_mapa: dict[tuple[str, str], float] = {}
    cl_acumulador: dict[tuple[str, int], dict[str, float]] = {}

    for nome, conteudo in restantes:
        if "INFORME DE RENDIMENTOS FINANCEIROS" in conteudo or "COMPROVANTE DE SAQUE" in conteudo:
            # Distratores informativos (poupança isenta, CDB exclusivo, FGTS isento)
            continue
        if "DECLARAÇÃO ANUAL DE PAGAMENTOS E REEMBOLSOS — PLANO DE ASSISTÊNCIA À SAÚDE" in conteudo:
            pags_pl, reembs = _parse_declaracao_plano_saude(conteudo, deps_por_cpf)
            pagamentos.extend(pags_pl)
            for k, v in reembs.items():
                reembolsos_mapa[k] = round(reembolsos_mapa.get(k, 0.0) + v, 2)
        elif (
            "RECIBO DE HONORÁRIOS PROFISSIONAIS" in conteudo
            or "COMPROVANTE DE PRESTAÇÃO DE SERVIÇOS" in conteudo
            or "RECIBO HOSPITALAR" in conteudo
            or "DESPESA MÉDICO-HOSPITALAR REALIZADA NO EXTERIOR" in conteudo
        ):
            recibos_saude.append(_parse_recibo_saude(conteudo, titular_cpf, deps_por_cpf))
        elif "DECLARAÇÃO ANUAL DE PAGAMENTOS DE DESPESAS COM INSTRUÇÃO" in conteudo:
            pagamentos.append(
                _parse_declaracao_ensino(conteudo, titular_cpf, deps_por_cpf, alims_por_cpf)
            )
        elif "INFORME ANUAL DE CONTRIBUIÇÕES — PREVIDÊNCIA COMPLEMENTAR (PGBL)" in conteudo:
            pagamentos.append(_parse_informe_pgbl(conteudo))
        elif (
            "ALUGUÉIS RECEBIDOS DE PESSOA FÍSICA" in conteudo
            or "SERVIÇOS AUTÔNOMOS (PESSOAS FÍSICAS) E LIVRO-CAIXA" in conteudo
            or "RENDIMENTOS RECEBIDOS DE FONTES NO EXTERIOR" in conteudo
            or "PREVIDÊNCIA SOCIAL (INSS CONTRIBUINTE INDIVIDUAL)" in conteudo
            or "DARF CARNÊ-LEÃO" in conteudo
        ):
            _parse_carne_leao_doc(conteudo, titular_cpf, deps_por_cpf, cl_acumulador)
        else:
            raise ValueError(f"Documento não reconhecido no pacote: {nome}")

    # Associar reembolsos do plano de saúde aos recibos médicos correspondentes
    # (distribui até o valor de cada recibo se houver múltiplos recibos do mesmo prestador/paciente)
    for rec in recibos_saude:
        chave = rec.pop("_chave_reembolso")
        disponivel = reembolsos_mapa.get(chave, 0.0)
        if disponivel > 0:
            alocado = round(min(rec["valor"], disponivel), 2)
            rec["nao_dedutivel"] = alocado
            restante = round(disponivel - alocado, 2)
            if restante > 0:
                reembolsos_mapa[chave] = restante
            else:
                reembolsos_mapa.pop(chave, None)
        else:
            rec.pop("nao_dedutivel", None)
        if not rec.get("beneficiario"):
            rec.pop("beneficiario", None)
        pagamentos.append(rec)

    if reembolsos_mapa:
        raise ValueError(f"Reembolsos sem recibo correspondente: {reembolsos_mapa}")

    carne_leao: list[dict[str, Any]] = []
    carne_leao_dep: list[dict[str, Any]] = []
    for (cpf, mes), campos in sorted(cl_acumulador.items(), key=lambda x: (x[0][0], x[0][1])):
        item = {"mes": mes, **{k: v for k, v in campos.items() if v > 0}}
        if cpf == titular_cpf:
            carne_leao.append(item)
        else:
            item["dependente"] = deps_por_cpf[cpf]["nome"]
            carne_leao_dep.append(item)

    dependentes = [
        {"nome": d["nome"], "nascimento": d["nascimento"], "codigo": d["codigo"]}
        for d in deps_por_cpf.values()
    ]

    caso_out: dict[str, Any] = {
        "nascimento": titular.get("nascimento", "15/03/1990"),
        "rendimentos_pj": rendimentos_pj,
        "rendimentos_pj_dependentes": rendimentos_pj_dep,
        "carne_leao": carne_leao,
        "carne_leao_dependentes": carne_leao_dep,
        "dependentes": dependentes,
        "pagamentos": pagamentos,
        "rra": rra_lista,
    }
    if id_caso is not None:
        caso_out["id"] = id_caso
    return caso_out


def carregar_pacote_pasta(pasta: Path) -> list[tuple[str, str]]:
    """Carrega todos os arquivos `.txt` de uma pasta de pacote em ordem determinística."""
    return [
        (arq.name, arq.read_text(encoding="utf-8"))
        for arq in sorted(pasta.glob("*.txt"))
    ]


def avaliar_extracao_sobre_manifesto(
    docs_dir: Path,
    gabarito_path: Path,
    rust_bin: Path,
    *,
    fonte: str = "texto",  # "texto" ou "pdf_texto"
) -> dict[str, Any]:
    """Extrai todos os casos de `docs_dir` (via `fonte`), roda o Rust e pontua contra o PGD."""
    if not rust_bin.is_file():
        raise RuntimeError(
            f"Binário Rust ausente em {rust_bin}; compile com "
            "`cargo build --release --locked --manifest-path scripts/formal/irpf/Cargo.toml`"
        )
    manifesto = json.loads((docs_dir / "manifesto.json").read_text(encoding="utf-8"))
    golds = carregar_gold(str(gabarito_path))
    raw_gold = {
        r["id"]: r
        for r in (
            json.loads(l)
            for l in gabarito_path.read_text(encoding="utf-8").splitlines()
            if l.strip()
        )
    }

    casos_extraidos: list[dict[str, Any]] = []
    for entry in manifesto["casos"]:
        id_opaco = entry["id_opaco"]
        pasta = docs_dir / "pacotes" / id_opaco / fonte
        arquivos = carregar_pacote_pasta(pasta)
        if not arquivos:
            raise RuntimeError(f"Pasta de pacote vazia ou ausente: {pasta}")
        # Extração cega ao caso_id; id real só é anexado depois para cruzamento com o gabarito
        caso = extrair_caso_de_documentos(arquivos)
        caso["id"] = entry["caso_id"]
        casos_extraidos.append(caso)

    proc = subprocess.run(
        [str(rust_bin), "lote", "-", "--arred", "trunc"],
        input=json.dumps(casos_extraidos, ensure_ascii=False),
        text=True,
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"Motor Rust falhou: {proc.stderr}")

    preds: dict[str, dict[str, Any]] = {}
    brutos: dict[str, dict[str, Any]] = {}
    for l in proc.stdout.splitlines():
        if l.strip():
            obj = json.loads(l)
            brutos[obj["id"]] = obj
            preds[obj["id"]] = achatar(obj)

    tot, por = pontuar(golds, preds)
    divergentes = [
        {"id": cid, "campos": [k for k, ok in v.items() if not ok]}
        for cid, v in por.items()
        if v is None or not all(v.values())
    ]

    rra_casos = 0
    rra_exatos = 0
    for cid, g in raw_gold.items():
        rra_pgd = Decimal(g.get("imposto_rra_exclusivo", "0.00"))
        rra_rust = Decimal(str(brutos[cid].get("imposto_rra_exclusivo", 0))).quantize(Decimal("0.01"))
        if rra_pgd > 0 or rra_rust > 0:
            rra_casos += 1
            if rra_pgd == rra_rust:
                rra_exatos += 1

    return {
        "fonte": fonte,
        "placar": tot,
        "rra_exclusivo": {"casos_com_rra_exclusivo": rra_casos, "exatos_vs_pgd": rra_exatos},
        "divergentes": divergentes,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dir-documentos", type=Path, default=DOCS_PADRAO)
    ap.add_argument("--gabarito", type=Path, default=GABARITO_PADRAO)
    ap.add_argument("--rust-bin", type=Path, default=RUST_BIN_PADRAO)
    ap.add_argument(
        "--fonte",
        choices=("texto", "pdf_texto", "ambos"),
        default="ambos",
        help="Qual fonte de pacotes extrair e conferir contra o gabarito PGD",
    )
    ap.add_argument(
        "--verificar",
        action="store_true",
        help="Retorna código != 0 se o placar não for 100%% strict + 100%% RRA exclusivo",
    )
    args = ap.parse_args(argv)

    fontes = ["texto", "pdf_texto"] if args.fonte == "ambos" else [args.fonte]
    resultados = []
    falhou = False
    for f in fontes:
        res = avaliar_extracao_sobre_manifesto(
            args.dir_documentos, args.gabarito, args.rust_bin, fonte=f
        )
        resultados.append(res)
        if res["placar"]["strict"] != res["placar"]["casos"]:
            falhou = True
        if res["rra_exclusivo"]["exatos_vs_pgd"] != res["rra_exclusivo"]["casos_com_rra_exclusivo"]:
            falhou = True

    print(json.dumps(resultados, ensure_ascii=False, indent=2))
    return 1 if (args.verificar and falhou) else 0


if __name__ == "__main__":
    sys.exit(main())
