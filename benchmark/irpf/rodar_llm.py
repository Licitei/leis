#!/usr/bin/env python3
"""Harness local de avaliação de LLMs sobre o benchmark IRPF (`benchmark/irpf/`).

Suporta 5 variantes (`--modo`):
  1. `sem_ferramenta`: envia o caso estruturado (JSON sem metadados descritivos) e mede o
     cálculo direto dos 10 campos.
  2. `com_calculadora`: envia o caso estruturado e expõe a ferramenta `calcular_irpf_2025`
     com JSON Schema completo, executada localmente por `scripts/formal/irpf`.
  3. `so_informe`: envia os documentos realistas sintéticos em texto (IN RFB nº 2.060/2021,
     recibos em texto livre, declarações, DARFs e distratores bancários), identificados apenas
     por `id_opaco`, SEM JSON estruturado (com ou sem `--com-ferramenta`).
  4. `so_pdf`: igual a `so_informe`, mas usando o texto extraído deterministicamente dos PDFs
     multipágina via `pdftotext -layout -enc UTF-8` (com ou sem `--com-ferramenta`).
  5. `dossie_estruturado`: mantém o renderizador tabular legado apenas para comparação histórica.

Suporta dois transportes:
  - Endpoint HTTP compatível com `/v1/chat/completions` (com `--endpoint` e `--saida`).
  - Transporte por arquivos para qualquer agente/runner externo:
      * `--exportar-prompts DIR` (opcional `--tamanho-lote N`, padrão 1): grava prompts limpos
        (sem caminho do repo/gabarito e, em `so_informe`/`so_pdf`, sem slug do caso) e `indice.json`.
      * `--importar-respostas DIR`: lê as respostas cruas, executa o motor Rust automaticamente
        quando o lote foi exportado com ferramenta (`caso` -> Rust), grava log cru se `--saida`
        for informado e pontua contra o gabarito oficial do PGD IRPF 2026.

Nenhuma resposta de LLM é pré-preenchida ou inventada neste repositório.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path
from typing import Any

from gerar_documentos import (
    SAIDA_PADRAO as DOCS_PADRAO,
    gerar_todos_documentos,
    id_opaco_caso,
)
from pdf_multipagina import escrever_pdf_multipagina, sha256_bytes
from pontuar import CAMPOS, achatar, carregar_gold, pontuar

DIR_BENCH = Path(__file__).resolve().parent
RAIZ = DIR_BENCH.parents[1]
ENTRADAS = DIR_BENCH / "casos" / "entradas.json"
GABARITO = DIR_BENCH / "gabarito" / "oficial-pgd2026.jsonl"
RUST_BIN = RAIZ / "scripts/formal/irpf/target/release/irpf"

MODOS_SUPORTADOS = (
    "sem_ferramenta",
    "com_calculadora",
    "so_informe",
    "so_pdf",
    "dossie_estruturado",
)

DESCRICOES_PAGAMENTO = {
    "01": "Instrução no Brasil",
    "02": "Instrução no exterior",
    "09": "Fonoaudiólogos no Brasil",
    "10": "Médicos no Brasil",
    "11": "Dentistas no Brasil",
    "12": "Psicólogos no Brasil",
    "13": "Fisioterapeutas no Brasil",
    "14": "Terapeutas ocupacionais no Brasil",
    "21": "Hospitais, clínicas e laboratórios no Brasil",
    "22": "Hospitais, clínicas e laboratórios no exterior",
    "26": "Planos de saúde no Brasil",
    "30": "Pensão alimentícia judicial no Brasil",
    "31": "Pensão alimentícia judicial no exterior",
    "33": "Pensão alimentícia por escritura pública no Brasil",
    "34": "Pensão alimentícia por escritura pública no exterior",
    "36": "Previdência complementar (PGBL/FAPI)",
}

PADROES_CAMINHO_PROIBIDO_PROMPT = [
    re.compile(r"benchmark/irpf", re.IGNORECASE),
    re.compile(r"oficial-pgd2026", re.IGNORECASE),
    re.compile(r"gabarito/", re.IGNORECASE),
    re.compile(r"entradas\.json", re.IGNORECASE),
    re.compile(r"scripts/formal", re.IGNORECASE),
    re.compile(r"Licitei/leis", re.IGNORECASE),
    re.compile(r"/home/[^\s\"']+"),
]

# JSON Schema completo do objeto `caso` aceito por `scripts/formal/irpf/src/ajuste.rs` (`CasoDeclaracao`).
_ITEM_RENDIMENTO_PJ_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["rendimento"],
    "properties": {
        "cnpj": {"type": "string", "description": "CNPJ da fonte pagadora (14 dígitos ou formatado)."},
        "dependente": {"type": "string", "description": "Nome do dependente beneficiário (usado em `rendimentos_pj_dependentes`)."},
        "rendimento": {"type": "number", "minimum": 0, "description": "Quadro 3, Linha 1: total de rendimentos tributáveis em reais."},
        "prev_oficial": {"type": "number", "minimum": 0, "default": 0, "description": "Quadro 3, Linha 2: contribuição previdenciária oficial."},
        "irrf": {"type": "number", "minimum": 0, "default": 0, "description": "Quadro 3, Linha 5: imposto sobre a renda retido na fonte (IRRF)."},
        "decimo_terceiro": {"type": "number", "minimum": 0, "default": 0, "description": "Quadro 5, Linha 1: 13º salário (tributação exclusiva; informativo)."},
        "irrf_13": {"type": "number", "minimum": 0, "default": 0, "description": "Quadro 5, Linha 2: IRRF sobre 13º salário (tributação exclusiva; informativo)."},
    },
}

_ITEM_CARNE_LEAO_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["mes"],
    "properties": {
        "mes": {"type": "integer", "minimum": 1, "maximum": 12, "description": "Mês de competência (1 a 12)."},
        "dependente": {"type": "string", "description": "Nome do dependente (usado em `carne_leao_dependentes`)."},
        "pessoa_fisica": {"type": "number", "minimum": 0, "default": 0, "description": "Trabalho não assalariado recebido de pessoas físicas no mês."},
        "alugueis": {"type": "number", "minimum": 0, "default": 0, "description": "Aluguéis recebidos de pessoas físicas no mês."},
        "outros": {"type": "number", "minimum": 0, "default": 0, "description": "Rendimentos recebidos do exterior (ou outros PF) no mês."},
        "previdencia": {"type": "number", "minimum": 0, "default": 0, "description": "INSS/previdência oficial recolhida pelo contribuinte no mês."},
        "livro_caixa": {"type": "number", "minimum": 0, "default": 0, "description": "Despesas dedutíveis escrituradas em Livro-Caixa no mês."},
        "darf_pago": {"type": "number", "minimum": 0, "default": 0, "description": "DARF Carnê-Leão (código 0190) pago na competência."},
    },
}

CASO_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "description": (
        "Objeto estruturado da Declaração de Ajuste Anual IRPF exercício 2026 / ano-calendário 2025, "
        "compatível com `CasoDeclaracao` do motor Rust. "
        "Todos os valores monetários são números em reais (ex.: 1234.56). Omita ou deixe vazias "
        "as listas que não se aplicarem ao caso. Rendimentos isentos (poupança, lucros/dividendos, "
        "FGTS) e rendimentos de tributação exclusiva (CDB/RDB, PLR, 13º) NÃO entram nos rendimentos "
        "tributáveis do ajuste anual (campos informativos opcionais são aceitos e ignorados no cálculo)."
    ),
    "additionalProperties": False,
    "properties": {
        "id": {
            "type": "string",
            "description": "Identificador de referência do caso (use a referência do dossiê informada no prompt).",
        },
        "nascimento": {
            "type": "string",
            "description": "Data de nascimento do titular no formato DD/MM/AAAA (informativo opcional, ignorado no cálculo Rust).",
        },
        "dependentes": {
            "type": "array",
            "description": "Dependentes declarados pelo titular em 2025.",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["nome"],
                "properties": {
                    "nome": {"type": "string", "description": "Nome do dependente (use o mesmo nome nas demais listas)."},
                    "nascimento": {"type": "string", "description": "Data de nascimento (DD/MM/AAAA)."},
                    "codigo": {
                        "type": "string",
                        "enum": ["11", "21", "22", "31"],
                        "description": (
                            "Código de dependência: '11' cônjuge/companheiro(a), "
                            "'21' filho(a)/enteado(a) até 21 anos, "
                            "'22' filho(a)/enteado(a) universitário(a) ou escola técnica até 24 anos, "
                            "'31' pais/avós/bisavós."
                        ),
                    },
                },
            },
        },
        "rendimentos_pj": {
            "type": "array",
            "description": "Rendimentos tributáveis recebidos de Pessoas Jurídicas pelo TITULAR (Quadro 3 do Comprovante IN RFB 2.060/2021).",
            "items": _ITEM_RENDIMENTO_PJ_SCHEMA,
        },
        "rendimentos_pj_dependentes": {
            "type": "array",
            "description": "Rendimentos tributáveis recebidos de Pessoas Jurídicas por DEPENDENTES.",
            "items": _ITEM_RENDIMENTO_PJ_SCHEMA,
        },
        "carne_leao": {
            "type": "array",
            "description": "Lançamentos mensais de rendimentos de PF, aluguéis PF, exterior, INSS autônomo, livro-caixa e DARF 0190 do TITULAR.",
            "items": _ITEM_CARNE_LEAO_SCHEMA,
        },
        "carne_leao_dependentes": {
            "type": "array",
            "description": "Lançamentos mensais de Carnê-Leão (PF / aluguéis / exterior / DARF 0190) de DEPENDENTES.",
            "items": _ITEM_CARNE_LEAO_SCHEMA,
        },
        "pagamentos": {
            "type": "array",
            "description": (
                "Pagamentos dedutíveis efetuados em 2025 (incluindo PGBL da Linha 3 do Quadro 3, "
                "pensão judicial da Linha 4 do Quadro 3 e plano de saúde do Quadro 7, sem duplicar "
                "itens que apareçam em mais de um documento). NÃO incluir pensão já lançada dentro de `rra`."
            ),
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["codigo", "valor"],
                "properties": {
                    "codigo": {
                        "type": "string",
                        "enum": [
                            "01", "02", "09", "10", "11", "12", "13", "14",
                            "15", "16", "17", "18", "19", "20", "21", "22",
                            "26", "30", "31", "33", "34", "36",
                        ],
                        "description": (
                            "Código da despesa: "
                            "'01' instrução no Brasil; '02' instrução no exterior; "
                            "'09' fonoaudiólogos; '10' médicos; '11' dentistas; '12' psicólogos; "
                            "'13' fisioterapeutas; '14' terapeutas ocupacionais; "
                            "'15'..'20' profissionais de saúde no exterior; "
                            "'21' hospitais/clínicas/laboratórios no Brasil; "
                            "'22' hospitais/clínicas/laboratórios no exterior; "
                            "'26' planos de saúde no Brasil; "
                            "'30' pensão alimentícia judicial no Brasil; "
                            "'31' pensão alimentícia judicial no exterior; "
                            "'33' pensão alimentícia por escritura pública no Brasil; "
                            "'34' pensão alimentícia por escritura pública no exterior; "
                            "'36' previdência complementar (PGBL/FAPI)."
                        ),
                    },
                    "tipo": {
                        "type": "string",
                        "enum": ["T", "D", "A"],
                        "default": "T",
                        "description": "Beneficiário do pagamento: 'T' Titular, 'D' Dependente, 'A' Alimentando.",
                    },
                    "beneficiario": {
                        "type": "string",
                        "default": "",
                        "description": "Nome do dependente ou alimentando (obrigatório para 'D' e 'A', especialmente para teto individual de instrução).",
                    },
                    "valor": {"type": "number", "minimum": 0, "description": "Valor total bruto pago em reais."},
                    "nao_dedutivel": {
                        "type": "number",
                        "minimum": 0,
                        "default": 0,
                        "description": "Valor reembolsado pela operadora de plano de saúde (ou parcela não dedutível) em reais.",
                    },
                },
            },
        },
        "rra": {
            "type": "array",
            "description": "Rendimentos Recebidos Acumuladamente (Quadro 6 do Comprovante IN RFB 2.060/2021; art. 12-A da Lei 7.713/1988).",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["rendimento"],
                "properties": {
                    "cnpj": {"type": "string", "description": "CNPJ da fonte pagadora do RRA."},
                    "opcao": {
                        "type": "string",
                        "enum": ["exclusiva", "ajuste"],
                        "default": "exclusiva",
                        "description": "'exclusiva' (tributação exclusiva na fonte — padrão) ou 'ajuste' (quando houver opção expressa pelo Ajuste Anual).",
                    },
                    "rendimento": {"type": "number", "minimum": 0, "description": "Quadro 6, Linha 1: total dos rendimentos tributáveis acumulados."},
                    "prev_oficial": {"type": "number", "minimum": 0, "default": 0, "description": "Quadro 6, Linha 3: previdência oficial sobre o RRA."},
                    "pensao": {"type": "number", "minimum": 0, "default": 0, "description": "Quadro 6, Linha 4: pensão alimentícia descontada sobre o RRA."},
                    "irrf": {"type": "number", "minimum": 0, "default": 0, "description": "Quadro 6, Linha 5: IRRF retido sobre o RRA."},
                    "num_meses": {"type": "integer", "minimum": 1, "default": 1, "description": "Quantidade de meses referente ao RRA (padrão 1)."},
                    "mes_recebimento": {"type": "integer", "minimum": 1, "maximum": 12, "description": "Mês do recebimento em 2025 (informativo opcional, ignorado no cálculo Rust)."},
                },
            },
        },
        "isentos_informativos": {
            "type": "array",
            "description": "Rendimentos isentos meramente informativos (poupança, dividendos, FGTS — ignorados no cálculo do ajuste anual).",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["tipo", "valor"],
                "properties": {
                    "tipo": {"type": "string"},
                    "valor": {"type": "number", "minimum": 0},
                },
            },
        },
        "exclusivos_informativos": {
            "type": "array",
            "description": "Rendimentos de tributação exclusiva meramente informativos (PLR, CDB — ignorados no cálculo do ajuste anual).",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["tipo", "valor"],
                "properties": {
                    "tipo": {"type": "string"},
                    "valor": {"type": "number", "minimum": 0},
                    "irrf": {"type": "number", "minimum": 0, "default": 0},
                },
            },
        },
    },
}

TOOL_SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": "calcular_irpf_2025",
            "description": (
                "Calcula a Declaração de Ajuste Anual do IRPF exercício 2026 / ano-calendário 2025 "
                "a partir do objeto estruturado `caso`."
            ),
            "parameters": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "caso": CASO_JSON_SCHEMA,
                },
                "required": ["caso"],
            },
        },
    }
]

SYSTEM_PROMPT = (
    "Você é um assistente de cálculo do IRPF brasileiro (exercício 2026 / ano-calendário 2025). "
    "Responda SOMENTE com um objeto JSON contendo: id, total_rendimentos_tributaveis, "
    "completa {total_deducoes, base_calculo, imposto_devido}, "
    "simplificada {desconto_simplificado, base_calculo, imposto_devido}, "
    "imposto_pago, saldo (positivo a pagar, negativo a restituir) e melhor_opcao ('simplificada' ou 'completa'). "
    "Todos os valores numéricos em reais com 2 casas decimais."
)

SYSTEM_PROMPT_EXTRATOR_ARQUIVO = (
    "Você é um assistente de extração fiscal do IRPF brasileiro (exercício 2026 / ano-calendário 2025). "
    "Sua tarefa é ler os documentos fornecidos e montar SOMENTE o objeto JSON `caso` conforme o "
    "JSON Schema especificado, para posterior execução em calculadora local. "
    "Não calcule o imposto manualmente; responda SOMENTE com JSON válido."
)

SYSTEM_PROMPT_LOTE = (
    "Você é um assistente de cálculo do IRPF brasileiro (exercício 2026 / ano-calendário 2025). "
    "Responda SOMENTE com um array JSON contendo um objeto por dossiê do lote, cada objeto com: "
    "id (referência exata do dossiê), total_rendimentos_tributaveis, "
    "completa {total_deducoes, base_calculo, imposto_devido}, "
    "simplificada {desconto_simplificado, base_calculo, imposto_devido}, "
    "imposto_pago, saldo (positivo a pagar, negativo a restituir) e melhor_opcao ('simplificada' ou 'completa'). "
    "Todos os valores numéricos em reais com 2 casas decimais."
)

SYSTEM_PROMPT_EXTRATOR_LOTE = (
    "Você é um assistente de extração fiscal do IRPF brasileiro (exercício 2026 / ano-calendário 2025). "
    "Sua tarefa é ler cada dossiê do lote e responder SOMENTE com um array JSON contendo um objeto "
    "`caso` por dossiê conforme o JSON Schema especificado, com o campo `\"id\"` igual à referência "
    "do respectivo dossiê, para posterior execução em calculadora local. Não calcule o imposto manualmente."
)


def fmt_brl(v: float | int) -> str:
    s = f"{float(v):,.2f}"
    return "R$ " + s.replace(",", "_").replace(".", ",").replace("_", ".")


def gerar_dossie_estruturado_legado(caso: dict[str, Any]) -> str:
    """Renderizador tabular 1:1 legado (mantido apenas para comparação em `--modo dossie_estruturado`)."""
    linhas = [
        "======================================================================",
        "MINISTÉRIO DA FAZENDA — SECRETARIA ESPECIAL DA RECEITA FEDERAL",
        "DOSSIÊ ESTRUTURADO LEGADO (COMPARAÇÃO) — ANO-CALENDÁRIO 2025 / EXERCÍCIO 2026",
        f"Referência: {id_opaco_caso(caso['id'])}",
        f"Data de nascimento do titular: {caso.get('nascimento', '15/03/1990')}",
        "======================================================================",
        "",
    ]

    if caso.get("dependentes"):
        linhas.append("1. DEPENDENTES DECLARADOS")
        for dep in caso["dependentes"]:
            linhas.append(
                f"   - Nome: {dep['nome']} | Código dependência: {dep.get('codigo', '21')} | "
                f"Nascimento: {dep.get('nascimento', '')}"
            )
        linhas.append("")

    if caso.get("rendimentos_pj"):
        linhas.append("2. COMPROVANTE(S) DE RENDIMENTOS PAGOS POR PESSOA JURÍDICA — TITULAR")
        for idx, r in enumerate(caso["rendimentos_pj"], 1):
            linhas.append(f"   Fonte Pagadora #{idx} (CNPJ {r.get('cnpj', '11222333000181')}):")
            linhas.append(f"     01. Total dos rendimentos tributáveis: {fmt_brl(r['rendimento'])}")
            linhas.append(f"     02. Contribuição previdenciária oficial: {fmt_brl(r.get('prev_oficial', 0))}")
            linhas.append(f"     05. Imposto sobre a renda retido na fonte (IRRF): {fmt_brl(r.get('irrf', 0))}")
            if r.get("decimo_terceiro", 0) or r.get("irrf_13", 0):
                linhas.append(
                    f"     [Tributação exclusiva] 13º salário: {fmt_brl(r.get('decimo_terceiro', 0))} | "
                    f"IRRF s/ 13º: {fmt_brl(r.get('irrf_13', 0))}"
                )
        linhas.append("")

    if caso.get("rendimentos_pj_dependentes"):
        linhas.append("2B. COMPROVANTE(S) DE RENDIMENTOS PJ — DEPENDENTES")
        for idx, r in enumerate(caso["rendimentos_pj_dependentes"], 1):
            linhas.append(
                f"   Dependente: {r['dependente']} | Fonte #{idx} (CNPJ {r.get('cnpj', '33000167000101')}):"
            )
            linhas.append(f"     01. Total dos rendimentos tributáveis: {fmt_brl(r['rendimento'])}")
            linhas.append(f"     02. Contribuição previdenciária oficial: {fmt_brl(r.get('prev_oficial', 0))}")
            linhas.append(f"     05. IRRF: {fmt_brl(r.get('irrf', 0))}")
        linhas.append("")

    if caso.get("carne_leao"):
        linhas.append("3. DEMONSTRATIVO DE CARNÊ-LEÃO (PF / ALUGUÉIS / EXTERIOR) — TITULAR")
        for m in caso["carne_leao"]:
            partes = [f"Mês {m['mes']:02d}:"]
            for campo, rotulo in (
                ("pessoa_fisica", "Trabalho PF"),
                ("alugueis", "Aluguéis PF"),
                ("outros", "Outros/Exterior"),
                ("previdencia", "INSS"),
                ("livro_caixa", "Livro-Caixa"),
                ("darf_pago", "DARF pago"),
            ):
                if m.get(campo, 0):
                    partes.append(f"{rotulo}={fmt_brl(m[campo])}")
            linhas.append("   " + " | ".join(partes))
        linhas.append("")

    if caso.get("carne_leao_dependentes"):
        linhas.append("3B. DEMONSTRATIVO DE CARNÊ-LEÃO — DEPENDENTES")
        for m in caso["carne_leao_dependentes"]:
            partes = [f"Dependente {m['dependente']} Mês {m['mes']:02d}:"]
            for campo, rotulo in (
                ("pessoa_fisica", "Trabalho PF"),
                ("alugueis", "Aluguéis PF"),
                ("outros", "Outros/Exterior"),
                ("previdencia", "INSS"),
                ("livro_caixa", "Livro-Caixa"),
                ("darf_pago", "DARF pago"),
            ):
                if m.get(campo, 0):
                    partes.append(f"{rotulo}={fmt_brl(m[campo])}")
            linhas.append("   " + " | ".join(partes))
        linhas.append("")

    if caso.get("rra"):
        linhas.append("4. RENDIMENTOS RECEBIDOS ACUMULADAMENTE (RRA — ART. 12-A, LEI 7.713/1988)")
        for idx, rra in enumerate(caso["rra"], 1):
            linhas.append(
                f"   RRA #{idx} | Opção: {rra.get('opcao', 'exclusiva')} | "
                f"Rendimentos: {fmt_brl(rra['rendimento'])} | "
                f"Prev. oficial: {fmt_brl(rra.get('prev_oficial', 0))} | "
                f"Pensão: {fmt_brl(rra.get('pensao', 0))} | "
                f"IRRF: {fmt_brl(rra.get('irrf', 0))} | "
                f"Meses: {rra.get('num_meses', 12)} | "
                f"Mês recebimento: {rra.get('mes_recebimento', 6):02d}/2025"
            )
        linhas.append("")

    if caso.get("pagamentos"):
        linhas.append("5. COMPROVANTES E RECIBOS DE PAGAMENTOS EFETUADOS")
        for p in caso["pagamentos"]:
            cod = p["codigo"]
            desc = DESCRICOES_PAGAMENTO.get(cod, f"Código {cod}")
            tipo = {"T": "Titular", "D": "Dependente", "A": "Alimentando"}.get(p.get("tipo", "T"), p.get("tipo", "T"))
            benef = f" ({p['beneficiario']})" if p.get("beneficiario") else ""
            reemb = f" | Parcela não dedutível/reembolsada: {fmt_brl(p['nao_dedutivel'])}" if p.get("nao_dedutivel", 0) else ""
            linhas.append(f"   - [{cod}] {desc} | Beneficiário: {tipo}{benef} | Valor pago: {fmt_brl(p['valor'])}{reemb}")
        linhas.append("")

    if caso.get("isentos_informativos"):
        linhas.append("6. RENDIMENTOS ISENTOS E NÃO TRIBUTÁVEIS (INFORMATIVOS)")
        for it in caso["isentos_informativos"]:
            linhas.append(f"   - {it['tipo']}: {fmt_brl(it['valor'])}")
        linhas.append("")

    if caso.get("exclusivos_informativos"):
        linhas.append("7. RENDIMENTOS SUJEITOS À TRIBUTAÇÃO EXCLUSIVA (INFORMATIVOS)")
        for it in caso["exclusivos_informativos"]:
            linhas.append(f"   - {it['tipo']}: {fmt_brl(it['valor'])} (IRRF: {fmt_brl(it.get('irrf', 0))})")
        linhas.append("")

    return "\n".join(linhas)


def garantir_documentos(
    docs_dir: Path, *, forcar: bool = False, exigir_pdf: bool = True
) -> dict[str, Any]:
    """Garante que os pacotes de documentos realistas existem, batem com `entradas.json` e têm `pdf_texto`."""
    manifesto_path = docs_dir / "manifesto.json"
    if not forcar and manifesto_path.is_file():
        try:
            man = json.loads(manifesto_path.read_text(encoding="utf-8"))
            hash_ok = man.get("entradas_sha256") == sha256_bytes(ENTRADAS.read_bytes())
            if hash_ok:
                casos_m = man.get("casos") or []
                pdf_ok = True
                if exigir_pdf:
                    pdf_ok = bool(man.get("extrator_pdf")) and all(
                        "pdf_texto_rel" in a and (docs_dir / a["pdf_texto_rel"]).is_file()
                        for c in casos_m
                        for a in c.get("arquivos", [])
                    )
                if pdf_ok:
                    return man
        except Exception:
            pass
    return gerar_todos_documentos(ENTRADAS, docs_dir, gerar_pdfs=True, extrair_pdfs=True)


def carregar_texto_pacote(docs_dir: Path, id_opaco: str, *, fonte: str) -> str:
    """Concatena os arquivos de um pacote (`texto` ou `pdf_texto`) com separadores limpos de documento."""
    pasta = docs_dir / "pacotes" / id_opaco / fonte
    arquivos = sorted(pasta.glob("*.txt"))
    if not arquivos:
        raise FileNotFoundError(f"Pacote de documentos ausente ou vazio em {pasta}")
    blocos: list[str] = []
    for idx, arq in enumerate(arquivos, start=1):
        blocos.append(f"--- DOCUMENTO {idx:02d}: {arq.name} ---\n{arq.read_text(encoding='utf-8').rstrip()}")
    return "\n\n".join(blocos)


def _sanitizar_caso_estruturado(caso: dict[str, Any], prompt_id: str) -> dict[str, Any]:
    """Remove metadados de benchmark (`descricao`, `temas`) e substitui `id` por `prompt_id`."""
    campos_entrada = (
        "nascimento",
        "dependentes",
        "rendimentos_pj",
        "rendimentos_pj_dependentes",
        "carne_leao",
        "carne_leao_dependentes",
        "pagamentos",
        "rra",
        "isentos_informativos",
        "exclusivos_informativos",
    )
    out: dict[str, Any] = {"id": prompt_id}
    for k in campos_entrada:
        if k in caso:
            out[k] = caso[k]
    return out


def verificar_prompt_limpo(texto: str, caso_id: str, modo: str) -> list[str]:
    """Verifica que o prompt nunca cita caminhos do repo/gabarito nem vaza slug nos modos de documento."""
    erros: list[str] = []
    for pat in PADROES_CAMINHO_PROIBIDO_PROMPT:
        m = pat.search(texto)
        if m:
            erros.append(f"caminho/referência proibida no prompt: {m.group(0)!r}")
    if modo in ("so_informe", "so_pdf", "dossie_estruturado") and caso_id in texto:
        erros.append(f"slug do caso vazou no prompt ({modo}): {caso_id!r}")
    return erros


def montar_conteudo_usuario(
    caso: dict[str, Any],
    modo: str,
    *,
    docs_dir: Path | None = None,
    para_transporte_arquivo_com_tool: bool = False,
    em_lote: bool = False,
) -> tuple[str, str]:
    """Retorna `(prompt_id, conteudo_usuario)` conforme o modo escolhido."""
    prompt_id = id_opaco_caso(caso["id"])

    if modo in ("so_informe", "so_pdf"):
        if docs_dir is None:
            raise ValueError(f"modo {modo} exige docs_dir")
        fonte = "texto" if modo == "so_informe" else "pdf_texto"
        pacote_txt = carregar_texto_pacote(docs_dir, prompt_id, fonte=fonte)
        if em_lote:
            instrucao = f"Dossiê `{prompt_id}` (use `\"id\": \"{prompt_id}\"` no objeto correspondente do array JSON):\n\n"
        elif para_transporte_arquivo_com_tool:
            instrucao = (
                f"Leia o pacote de documentos do dossiê `{prompt_id}` abaixo e extraia os dados "
                "estruturados no formato do objeto `caso` (JSON Schema anexo), atribuindo "
                f"`\"id\": \"{prompt_id}\"`. Responda SOMENTE com o JSON do argumento `caso`.\n\n"
            )
        else:
            instrucao = (
                f"Leia o pacote de documentos do dossiê `{prompt_id}` abaixo e calcule a Declaração "
                f"de Ajuste Anual AC 2025 (use `\"id\": \"{prompt_id}\"` na resposta JSON):\n\n"
            )
        conteudo = instrucao + pacote_txt
    elif modo == "dossie_estruturado":
        dossie = gerar_dossie_estruturado_legado(caso)
        if em_lote:
            conteudo = f"Dossiê `{prompt_id}` (use `\"id\": \"{prompt_id}\"` no objeto correspondente do array JSON):\n\n" + dossie
        elif para_transporte_arquivo_com_tool:
            conteudo = (
                f"Extraia os dados do dossiê `{prompt_id}` abaixo no formato do objeto `caso` "
                f"(JSON Schema anexo, `\"id\": \"{prompt_id}\"`) e responda SOMENTE com JSON:\n\n"
                + dossie
            )
        else:
            conteudo = (
                f"Extraia os dados do dossiê `{prompt_id}` abaixo e calcule a Declaração de Ajuste "
                f"Anual AC 2025 (use `\"id\": \"{prompt_id}\"` na resposta JSON):\n\n"
                + dossie
            )
    else:
        caso_limpo = _sanitizar_caso_estruturado(caso, prompt_id)
        if em_lote:
            conteudo = (
                f"Dossiê `{prompt_id}` (use `\"id\": \"{prompt_id}\"` no objeto correspondente do array JSON):\n\n"
                + json.dumps(caso_limpo, ensure_ascii=False)
            )
        elif para_transporte_arquivo_com_tool:
            conteudo = (
                f"Retorne o objeto `caso` normalizado conforme o JSON Schema anexo para o dossiê "
                f"`{prompt_id}`:\n\n" + json.dumps(caso_limpo, ensure_ascii=False)
            )
        else:
            conteudo = (
                f"Calcule a Declaração de Ajuste Anual AC 2025 para o caso estruturado abaixo "
                f"(use `\"id\": \"{prompt_id}\"` na resposta JSON):\n\n"
                + json.dumps(caso_limpo, ensure_ascii=False)
            )

    erros_limpeza = verificar_prompt_limpo(conteudo, caso["id"], modo)
    if erros_limpeza:
        raise AssertionError(f"Prompt contaminado em {caso['id']}: {erros_limpeza}")
    return prompt_id, conteudo


def montar_payload(
    caso: dict[str, Any],
    modo: str,
    modelo: str,
    usar_tool: bool,
    *,
    docs_dir: Path | None = None,
) -> dict[str, Any]:
    _, conteudo_usuario = montar_conteudo_usuario(caso, modo, docs_dir=docs_dir)
    payload: dict[str, Any] = {
        "model": modelo,
        "temperature": 0,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": conteudo_usuario},
        ],
    }
    if usar_tool:
        payload["tools"] = TOOL_SCHEMA
        payload["tool_choice"] = "auto"
    return payload


def chamar_ferramenta_rust(caso_obj: dict[str, Any], rust_bin: Path = RUST_BIN) -> tuple[bool, str, str]:
    """Executa o motor Rust sobre `caso_obj` e retorna `(ok, stdout, stderr)`."""
    proc = subprocess.run(
        [str(rust_bin), "caso", "-", "--arred", "trunc"],
        input=json.dumps(caso_obj, ensure_ascii=False),
        text=True,
        capture_output=True,
        check=False,
    )
    return proc.returncode == 0, proc.stdout.strip(), proc.stderr.strip()


def extrair_json_resposta(texto: str) -> Any:
    """Extrai o primeiro objeto ou array JSON válido de uma resposta textual (inclusive em bloco ```json)."""
    bruto = texto.strip()
    if not bruto:
        return None
    try:
        return json.loads(bruto)
    except Exception:
        pass
    for bloco in re.findall(r"```(?:json)?\s*(.*?)```", bruto, flags=re.S | re.I):
        try:
            return json.loads(bloco.strip())
        except Exception:
            continue
    decoder = json.JSONDecoder()
    for idx, ch in enumerate(bruto):
        if ch not in "{[":
            continue
        try:
            obj, _ = decoder.raw_decode(bruto, idx)
            if isinstance(obj, (dict, list)):
                return obj
        except Exception:
            continue
    return None


def _extrair_pid_de_objeto(obj: Any) -> str | None:
    """Extrai `prompt_id` ou `id` de um objeto ou envelope `{\"caso\": {\"id\": ...}}` com segurança."""
    if not isinstance(obj, dict):
        return None
    for chave in ("prompt_id", "id"):
        val = obj.get(chave)
        if isinstance(val, str) and val.strip():
            return val.strip()
    caso_val = obj.get("caso")
    if isinstance(caso_val, dict):
        val = caso_val.get("id")
        if isinstance(val, str) and val.strip():
            return val.strip()
    return None


_CHAVES_LISTA_CASO = frozenset(
    {
        "dependentes",
        "rendimentos_pj",
        "rendimentos_pj_dependentes",
        "carne_leao",
        "carne_leao_dependentes",
        "pagamentos",
        "rra",
        "isentos_informativos",
        "exclusivos_informativos",
    }
)
_CHAVES_PERMITIDAS_CASO = frozenset(CASO_JSON_SCHEMA["properties"].keys())


def _extrair_e_validar_caso_arg(parsed: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
    """Extrai e valida estruturalmente o argumento `caso` antes de invocar o motor Rust."""
    if "caso" in parsed:
        caso_val = parsed["caso"]
        if not isinstance(caso_val, dict):
            return None, "caso_invalido"
        extras_env = set(parsed.keys()) - {"caso", "id", "prompt_id"}
        if extras_env:
            return None, "envelope_caso_invalido"
        caso_arg = caso_val
    else:
        caso_arg = parsed

    extras = set(caso_arg.keys()) - _CHAVES_PERMITIDAS_CASO
    if extras:
        return None, "schema_caso_invalido"
    for k in _CHAVES_LISTA_CASO:
        if k in caso_arg:
            v = caso_arg[k]
            if not isinstance(v, list) or not all(isinstance(it, dict) for it in v):
                return None, "schema_caso_invalido"
    return caso_arg, None


def post_chat(endpoint: str, api_key: str | None, payload: dict[str, Any]) -> dict[str, Any]:
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    req = urllib.request.Request(
        endpoint, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST"
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.loads(resp.read().decode("utf-8"))


def executar_caso_llm(
    endpoint: str,
    api_key: str | None,
    payload: dict[str, Any],
    usar_tool: bool,
    rust_bin: Path = RUST_BIN,
) -> dict[str, Any]:
    msgs = list(payload["messages"])
    turnos_crus: list[dict[str, Any]] = []
    for _ in range(4):
        req_payload = dict(payload, messages=msgs)
        resp = post_chat(endpoint, api_key, req_payload)
        msg = resp["choices"][0]["message"]
        turnos_crus.append(msg)
        tool_calls = msg.get("tool_calls") or []
        if not usar_tool or not tool_calls:
            raw_txt = msg.get("content") or ""
            return {
                "raw_content": raw_txt,
                "raw_messages": turnos_crus,
                "parsed": extrair_json_resposta(raw_txt),
            }
        msgs.append(msg)
        for tc in tool_calls:
            try:
                args = json.loads(tc["function"]["arguments"])
            except Exception as exc:
                res_txt = json.dumps({"erro": f"JSON inválido nos argumentos: {exc}"}, ensure_ascii=False)
            else:
                caso_arg = args.get("caso", args) if isinstance(args, dict) else {}
                ok, stdout, stderr = chamar_ferramenta_rust(caso_arg, rust_bin=rust_bin)
                res_txt = stdout if ok else json.dumps({"erro": stderr}, ensure_ascii=False)
            msgs.append({"role": "tool", "tool_call_id": tc["id"], "content": res_txt})
    return {"raw_content": "", "raw_messages": turnos_crus, "parsed": None}


def exportar_prompts_arquivos(
    casos: list[dict[str, Any]],
    destino: Path,
    *,
    modo: str,
    usar_tool: bool,
    docs_dir: Path | None,
    tamanho_lote: int = 1,
) -> dict[str, Any]:
    """Exporta prompts para transporte por arquivos (1 por caso ou por lote) sem caminhos do repo/gabarito."""
    if tamanho_lote < 1:
        raise ValueError("--tamanho-lote deve ser >= 1")

    prompts_dir = destino / "prompts"
    respostas_dir = destino / "respostas"
    prompts_dir.mkdir(parents=True, exist_ok=True)
    respostas_dir.mkdir(parents=True, exist_ok=True)
    # Limpa prompts anteriores no diretório para evitar mistura entre exportações com tamanhos diferentes
    for antigo in prompts_dir.iterdir():
        if antigo.is_file() and antigo.suffix.lower() in (".json", ".md"):
            antigo.unlink()

    em_lote = tamanho_lote > 1
    if em_lote:
        system_msg = SYSTEM_PROMPT_EXTRATOR_LOTE if usar_tool else SYSTEM_PROMPT_LOTE
    else:
        system_msg = SYSTEM_PROMPT_EXTRATOR_ARQUIVO if usar_tool else SYSTEM_PROMPT
    schema_texto = json.dumps(CASO_JSON_SCHEMA, ensure_ascii=False, indent=2) if usar_tool else None

    itens: list[tuple[dict[str, Any], str, str]] = []
    for c in casos:
        prompt_id, user_txt = montar_conteudo_usuario(
            c,
            modo,
            docs_dir=docs_dir,
            para_transporte_arquivo_com_tool=usar_tool,
            em_lote=em_lote,
        )
        itens.append((c, prompt_id, user_txt))

    mapeamento: list[dict[str, Any]] = []
    total_prompts = 0

    if tamanho_lote == 1:
        for c, prompt_id, user_txt in itens:
            total_prompts += 1
            arq_json = f"prompts/{prompt_id}.json"
            arq_md = f"prompts/{prompt_id}.md"
            arq_resp = f"respostas/{prompt_id}.json"

            obj_prompt: dict[str, Any] = {
                "prompt_id": prompt_id,
                "modo": modo,
                "com_ferramenta": usar_tool,
                "system": system_msg,
                "user": user_txt,
            }
            if usar_tool:
                obj_prompt["tool_schema"] = TOOL_SCHEMA
                obj_prompt["caso_schema"] = CASO_JSON_SCHEMA

            json_txt = json.dumps(obj_prompt, ensure_ascii=False, indent=2) + "\n"
            erros_json = verificar_prompt_limpo(json_txt, c["id"], modo)
            if erros_json:
                raise AssertionError(f"Prompt JSON contaminado em {c['id']}: {erros_json}")
            (destino / arq_json).write_text(json_txt, encoding="utf-8")

            partes_md = [f"# Prompt `{prompt_id}`\n", "## Instruções\n", system_msg, ""]
            if schema_texto:
                partes_md.extend(
                    ["## JSON Schema do argumento `caso`\n", "```json", schema_texto, "```", ""]
                )
            partes_md.extend(["## Entrada\n", user_txt, ""])
            md_txt = "\n".join(partes_md)
            erros_md = verificar_prompt_limpo(md_txt, c["id"], modo)
            if erros_md:
                raise AssertionError(f"Prompt MD contaminado em {c['id']}: {erros_md}")
            (destino / arq_md).write_text(md_txt, encoding="utf-8")

            mapeamento.append(
                {
                    "prompt_id": prompt_id,
                    "caso_id": c["id"],
                    "arquivo_prompt": arq_json,
                    "arquivo_prompt_md": arq_md,
                    "arquivo_resposta_esperado": arq_resp,
                }
            )
    else:
        for idx_lote, inicio in enumerate(range(0, len(itens), tamanho_lote), start=1):
            bloco = itens[inicio : inicio + tamanho_lote]
            total_prompts += 1
            nome_lote = f"lote_{idx_lote:03d}"
            arq_json = f"prompts/{nome_lote}.json"
            arq_md = f"prompts/{nome_lote}.md"
            arq_resp = f"respostas/{nome_lote}.json"

            cabecalho_lote = (
                "Processe cada dossiê abaixo independentemente e responda SOMENTE com um array JSON "
                "contendo um objeto por dossiê (com o campo `\"id\"` igual à referência do dossiê)."
            )
            blocos_user = [
                f"### DOSSIÊ {pid}\n\n{utxt}" for _, pid, utxt in bloco
            ]
            user_lote = cabecalho_lote + "\n\n" + "\n\n========================================\n\n".join(blocos_user)

            obj_lote: dict[str, Any] = {
                "lote_id": nome_lote,
                "prompt_ids": [pid for _, pid, _ in bloco],
                "modo": modo,
                "com_ferramenta": usar_tool,
                "system": system_msg,
                "user": user_lote,
            }
            if usar_tool:
                obj_lote["tool_schema"] = TOOL_SCHEMA
                obj_lote["caso_schema"] = CASO_JSON_SCHEMA

            json_lote_txt = json.dumps(obj_lote, ensure_ascii=False, indent=2) + "\n"
            for c, _, _ in bloco:
                erros_jl = verificar_prompt_limpo(json_lote_txt, c["id"], modo)
                if erros_jl:
                    raise AssertionError(f"Prompt JSON de lote contaminado em {c['id']}: {erros_jl}")
            (destino / arq_json).write_text(json_lote_txt, encoding="utf-8")

            partes_md = [f"# Lote `{nome_lote}`\n", "## Instruções\n", system_msg, ""]
            if schema_texto:
                partes_md.extend(
                    ["## JSON Schema do argumento `caso`\n", "```json", schema_texto, "```", ""]
                )
            partes_md.extend(["## Dossiês do lote\n", user_lote, ""])
            md_txt = "\n".join(partes_md)
            for c, _, _ in bloco:
                erros_md = verificar_prompt_limpo(md_txt, c["id"], modo)
                if erros_md:
                    raise AssertionError(f"Prompt de lote contaminado em {c['id']}: {erros_md}")
            (destino / arq_md).write_text(md_txt, encoding="utf-8")

            for c, pid, _ in bloco:
                mapeamento.append(
                    {
                        "prompt_id": pid,
                        "caso_id": c["id"],
                        "lote_id": nome_lote,
                        "arquivo_prompt": arq_json,
                        "arquivo_prompt_md": arq_md,
                        "arquivo_resposta_esperado": arq_resp,
                    }
                )

    indice = {
        "versao": "1.0.0",
        "modo": modo,
        "com_ferramenta": usar_tool,
        "tamanho_lote": tamanho_lote,
        "total_casos": len(casos),
        "total_prompts": total_prompts,
        "mapeamento": mapeamento,
    }
    (destino / "indice.json").write_text(
        json.dumps(indice, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return indice


def _carregar_respostas_brutas(
    dir_base: Path, indice: dict[str, Any]
) -> dict[str, tuple[str, Any, str | None]]:
    """Lê arquivos de resposta de `dir_base/respostas/` (ou `dir_base`).

    Retorna `prompt_id -> (raw_response, parsed_obj_ou_None, motivo_erro_ou_None)`.
    Em lotes (`lote_XXX.*`), preserva sempre `raw_response` para TODOS os casos do lote
    mesmo quando o JSON for inválido ou quando faltar o campo `id` de algum item.
    """
    respostas_dir = dir_base / "respostas" if (dir_base / "respostas").is_dir() else dir_base
    pids_conhecidos = {m["prompt_id"] for m in indice["mapeamento"]}
    pids_por_lote: dict[str, list[str]] = {}
    for m in indice["mapeamento"]:
        lid = m.get("lote_id")
        if isinstance(lid, str):
            pids_por_lote.setdefault(lid, []).append(m["prompt_id"])

    encontrados: dict[str, tuple[str, Any, str | None]] = {}

    def registrar_item(pid: str, raw: str, obj: Any, erro: str | None = None) -> None:
        if pid in pids_conhecidos:
            encontrados[pid] = (raw, obj, erro)

    arquivos = sorted(
        p for p in respostas_dir.iterdir()
        if p.is_file() and p.name != "indice.json" and p.suffix.lower() in (".json", ".txt", ".md", ".jsonl")
    )
    for arq in arquivos:
        raw = arq.read_text(encoding="utf-8")
        if arq.suffix.lower() == ".jsonl":
            stem_j = arq.stem
            algum_registrado = False
            for linha in raw.splitlines():
                l = linha.strip()
                if not l:
                    continue
                obj = extrair_json_resposta(l)
                pid = _extrair_pid_de_objeto(obj)
                if pid is not None and pid in pids_conhecidos:
                    registrar_item(pid, l, obj)
                    algum_registrado = True
            if not algum_registrado and stem_j in pids_conhecidos and raw.strip():
                registrar_item(stem_j, raw, None, "json_invalido")
            continue

        parsed = extrair_json_resposta(raw)
        stem = arq.stem
        if stem in pids_conhecidos:
            erro_unit = None if isinstance(parsed, dict) else "json_invalido"
            registrar_item(stem, raw, parsed, erro_unit)
            continue

        lote_pids = pids_por_lote.get(stem)
        pids_aceitos = set(lote_pids) if lote_pids is not None else pids_conhecidos
        achados_no_arquivo: set[str] = set()

        if isinstance(parsed, list):
            for item in parsed:
                pid = _extrair_pid_de_objeto(item)
                if pid is not None and pid in pids_aceitos:
                    registrar_item(pid, raw, item)
                    achados_no_arquivo.add(pid)
            if lote_pids:
                for pid in lote_pids:
                    if pid not in achados_no_arquivo and pid not in encontrados:
                        registrar_item(pid, raw, None, "item_ausente_ou_sem_id_no_lote")
        elif isinstance(parsed, dict):
            chaves_match = [k for k in parsed if k in pids_aceitos]
            if chaves_match:
                for k in chaves_match:
                    val = parsed[k]
                    erro_k = None if isinstance(val, dict) else "json_invalido"
                    registrar_item(k, raw, val, erro_k)
                    achados_no_arquivo.add(k)
                if lote_pids:
                    for pid in lote_pids:
                        if pid not in achados_no_arquivo and pid not in encontrados:
                            registrar_item(pid, raw, None, "item_ausente_ou_sem_id_no_lote")
            else:
                pid = _extrair_pid_de_objeto(parsed)
                if pid is not None and pid in pids_aceitos:
                    registrar_item(pid, raw, parsed)
                    achados_no_arquivo.add(pid)
                if lote_pids:
                    for pid_l in lote_pids:
                        if pid_l not in achados_no_arquivo and pid_l not in encontrados:
                            registrar_item(pid_l, raw, None, "json_lote_invalido")
        elif lote_pids:
            # Arquivo de lote existe, mas não contém JSON válido: preserva raw_response para todos os casos do lote
            for pid_l in lote_pids:
                if pid_l not in encontrados:
                    registrar_item(pid_l, raw, None, "json_lote_invalido")

    return encontrados


def importar_e_pontuar_respostas(
    dir_transporte: Path,
    *,
    indice_path: Path | None = None,
    gabarito_path: Path = GABARITO,
    rust_bin: Path = RUST_BIN,
    saida_jsonl: Path | None = None,
) -> dict[str, Any]:
    """Importa respostas por arquivo, roda Rust se `com_ferramenta`, grava respostas cruas e pontua."""
    idx_file = indice_path or (dir_transporte / "indice.json")
    if not idx_file.is_file():
        raise FileNotFoundError(f"Arquivo indice.json não encontrado em {idx_file}")
    indice = json.loads(idx_file.read_text(encoding="utf-8"))
    usar_tool = bool(indice.get("com_ferramenta"))
    if usar_tool and not rust_bin.is_file():
        raise RuntimeError(f"Binário Rust ausente em {rust_bin}")

    respostas = _carregar_respostas_brutas(dir_transporte, indice)
    golds_todos = carregar_gold(str(gabarito_path))
    golds_lote = {m["caso_id"]: golds_todos[m["caso_id"]] for m in indice["mapeamento"]}

    preds: dict[str, dict[str, Any]] = {}
    registros_log: list[dict[str, Any]] = []
    erros_rust: list[dict[str, str]] = []

    for m in indice["mapeamento"]:
        pid = m["prompt_id"]
        cid = m["caso_id"]
        par = respostas.get(pid)
        if par is None:
            registros_log.append(
                {
                    "id": cid,
                    "prompt_id": pid,
                    "modo": indice["modo"],
                    "com_ferramenta": usar_tool,
                    "status": "sem_resposta",
                    "raw_response": None,
                    "parsed": None,
                }
            )
            continue

        raw_txt, parsed, motivo_erro = par
        reg: dict[str, Any] = {
            "id": cid,
            "prompt_id": pid,
            "modo": indice["modo"],
            "com_ferramenta": usar_tool,
            "raw_response": raw_txt,
            "parsed": parsed,
        }
        if motivo_erro is not None or not isinstance(parsed, dict):
            reg["status"] = motivo_erro or "json_invalido"
            registros_log.append(reg)
            continue

        if usar_tool:
            caso_arg, err_schema = _extrair_e_validar_caso_arg(parsed)
            if err_schema is not None or caso_arg is None:
                reg["rust_ok"] = False
                reg["status"] = err_schema or "caso_invalido"
                registros_log.append(reg)
                continue
            ok, stdout, stderr = chamar_ferramenta_rust(caso_arg, rust_bin=rust_bin)
            reg["rust_ok"] = ok
            reg["rust_stdout"] = stdout
            reg["rust_stderr"] = stderr
            if ok:
                try:
                    res_rust = json.loads(stdout)
                except Exception as exc:
                    reg["rust_ok"] = False
                    reg["status"] = "erro_rust"
                    erros_rust.append({"id": cid, "prompt_id": pid, "stderr": f"stdout não-JSON: {exc}"})
                else:
                    res_rust["id"] = cid
                    reg["status"] = "ok"
                    reg["resultado_rust"] = res_rust
                    preds[cid] = achatar(res_rust)
            else:
                reg["status"] = "erro_rust"
                erros_rust.append({"id": cid, "prompt_id": pid, "stderr": stderr})
        else:
            reg["status"] = "ok"
            preds[cid] = achatar(parsed)

        registros_log.append(reg)

    if saida_jsonl is not None:
        saida_jsonl.parent.mkdir(parents=True, exist_ok=True)
        with saida_jsonl.open("w", encoding="utf-8") as f:
            for r in registros_log:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    tot, por = pontuar(golds_lote, preds)
    divergentes = [
        {"id": cid, "campos": None if v is None else [k for k, ok in v.items() if not ok]}
        for cid, v in por.items()
        if v is None or not all(v.values())
    ]
    return {
        "modo": indice["modo"],
        "com_ferramenta": usar_tool,
        "placar": tot,
        "erros_rust": erros_rust,
        "divergentes": divergentes,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--validar", action="store_true", help="Valida entradas, schema, documentos e prompts sem chamar API")
    ap.add_argument("--modo", choices=MODOS_SUPORTADOS, default="sem_ferramenta")
    ap.add_argument(
        "--com-ferramenta",
        action="store_true",
        help="Habilita a calculadora Rust (ou extração do argumento `caso` no transporte por arquivos)",
    )
    ap.add_argument(
        "--dir-documentos",
        type=Path,
        default=DOCS_PADRAO,
        help=f"Diretório dos pacotes de documentos realistas (padrão: {DOCS_PADRAO})",
    )
    ap.add_argument(
        "--exportar-prompts",
        type=Path,
        help="Exporta prompts para transporte por arquivos no diretório informado (fora do repo)",
    )
    ap.add_argument(
        "--tamanho-lote",
        type=int,
        default=1,
        help="Casos por arquivo de prompt em `--exportar-prompts` (1 = um prompt por caso)",
    )
    ap.add_argument(
        "--importar-respostas",
        type=Path,
        help="Lê respostas do diretório informado, executa o Rust se aplicável e pontua",
    )
    ap.add_argument(
        "--indice",
        type=Path,
        help="Caminho opcional para `indice.json` em `--importar-respostas`",
    )
    ap.add_argument("--modelo", default="modelo-local")
    ap.add_argument("--endpoint", default="http://127.0.0.1:11434/v1/chat/completions")
    ap.add_argument("--api-key-env", default="OPENAI_API_KEY")
    ap.add_argument("--limite", type=int, default=0)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument(
        "--gerar-pdfs",
        type=Path,
        help="Diretório fora do repo para gerar pacotes completos (texto + PDFs multipágina + extração)",
    )
    ap.add_argument("--saida", type=Path, help="Arquivo JSONL de saída fora do repo (registra resposta crua)")
    args = ap.parse_args(argv)

    if args.tamanho_lote < 1:
        ap.error("--tamanho-lote deve ser >= 1")
    if args.modo == "sem_ferramenta" and args.com_ferramenta:
        ap.error(
            "--com-ferramenta não é compatível com --modo sem_ferramenta; "
            "use --modo com_calculadora ou --modo so_informe --com-ferramenta"
        )

    if args.importar_respostas is not None:
        rel = importar_e_pontuar_respostas(
            args.importar_respostas,
            indice_path=args.indice,
            gabarito_path=GABARITO,
            rust_bin=RUST_BIN,
            saida_jsonl=args.saida,
        )
        print(json.dumps(rel, ensure_ascii=False, indent=2))
        return 0

    casos = json.loads(ENTRADAS.read_text(encoding="utf-8"))
    if args.limite > 0:
        casos = casos[: args.limite]

    if args.gerar_pdfs is not None:
        if args.modo == "dossie_estruturado":
            for c in casos:
                pid = id_opaco_caso(c["id"])
                escrever_pdf_multipagina(
                    gerar_dossie_estruturado_legado(c),
                    args.gerar_pdfs / f"{pid}.pdf",
                    titulo=f"Dossiê {pid}",
                )
            print(f"gerados {len(casos)} PDFs legados multipágina em {args.gerar_pdfs}")
        else:
            man = gerar_todos_documentos(ENTRADAS, args.gerar_pdfs, gerar_pdfs=True, extrair_pdfs=True)
            print(
                f"gerados {man['total_casos']} pacotes ({man['total_arquivos']} arquivos, "
                f"{man['total_pdfs_multipagina']} PDFs multipágina) em {args.gerar_pdfs}"
            )
        if not (args.validar or args.exportar_prompts or args.dry_run or args.saida):
            return 0

    if args.validar:
        golds = carregar_gold(str(GABARITO))
        assert len(casos) >= 100, f"esperados 100+ casos, achados {len(casos)}"
        ids = [c["id"] for c in casos]
        assert len(ids) == len(set(ids)), "IDs duplicados"
        assert set(ids) == set(golds), "IDs de entradas e gabarito divergem"
        assert "properties" in TOOL_SCHEMA[0]["function"]["parameters"]["properties"]["caso"]
        garantir_documentos(args.dir_documentos)
        for modo_v in MODOS_SUPORTADOS:
            _, txt = montar_conteudo_usuario(casos[0], modo_v, docs_dir=args.dir_documentos)
            assert len(txt) > 100
        print(
            json.dumps(
                {
                    "validado": True,
                    "casos": len(casos),
                    "campos": len(CAMPOS),
                    "modos": list(MODOS_SUPORTADOS),
                    "tool_schema_campos": sorted(CASO_JSON_SCHEMA["properties"].keys()),
                },
                ensure_ascii=False,
            )
        )
        return 0

    usar_tool = args.modo == "com_calculadora" or args.com_ferramenta
    docs_dir = args.dir_documentos if args.modo in ("so_informe", "so_pdf") else None
    if docs_dir is not None:
        garantir_documentos(docs_dir)

    if args.exportar_prompts is not None:
        indice = exportar_prompts_arquivos(
            casos,
            args.exportar_prompts,
            modo=args.modo,
            usar_tool=usar_tool,
            docs_dir=docs_dir,
            tamanho_lote=args.tamanho_lote,
        )
        print(
            json.dumps(
                {
                    "exportado": str(args.exportar_prompts),
                    "indice": str(args.exportar_prompts / "indice.json"),
                    "modo": indice["modo"],
                    "com_ferramenta": indice["com_ferramenta"],
                    "total_casos": indice["total_casos"],
                    "total_prompts": indice["total_prompts"],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    if args.dry_run:
        amostra = montar_payload(casos[0], args.modo, args.modelo, usar_tool, docs_dir=docs_dir)
        print(json.dumps(amostra, ensure_ascii=False, indent=2))
        return 0

    if not args.saida:
        raise SystemExit("informe --saida (fora do repo, ex.: ~/.cache/ci-tmp/irpf-llm.jsonl)")
    if usar_tool and not RUST_BIN.is_file():
        raise SystemExit(f"binário Rust ausente em {RUST_BIN}")

    api_key = os.environ.get(args.api_key_env)
    golds = carregar_gold(str(GABARITO))
    preds: dict[str, dict[str, Any]] = {}
    args.saida.parent.mkdir(parents=True, exist_ok=True)
    with args.saida.open("w", encoding="utf-8") as f:
        for c in casos:
            payload = montar_payload(c, args.modo, args.modelo, usar_tool, docs_dir=docs_dir)
            res = executar_caso_llm(args.endpoint, api_key, payload, usar_tool, rust_bin=RUST_BIN)
            reg = {
                "id": c["id"],
                "prompt_id": id_opaco_caso(c["id"]),
                "modo": args.modo,
                "com_ferramenta": usar_tool,
                "modelo": args.modelo,
                **res,
            }
            f.write(json.dumps(reg, ensure_ascii=False) + "\n")
            if isinstance(res.get("parsed"), dict):
                preds[c["id"]] = achatar(res["parsed"])

    tot, _ = pontuar({c["id"]: golds[c["id"]] for c in casos}, preds)
    print(json.dumps({"modo": args.modo, "modelo": args.modelo, "placar": tot}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
