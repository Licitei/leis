#!/usr/bin/env python3
"""Harness local de avaliação de LLMs sobre o benchmark IRPF (`benchmark/irpf/`).

Suporta 3 variantes:
  1. `sem_ferramenta`: envia o caso estruturado (JSON) e pede o cálculo direto dos 10 campos.
  2. `com_calculadora`: envia o caso estruturado e expõe a ferramenta `calcular_irpf_2025`
     executada localmente pelo binário Rust `scripts/formal/irpf/target/release/irpf`.
  3. `so_informe`: gera deterministicamente um Informe de Rendimentos + Recibos em texto
     (e opcionalmente PDF simples via `--gerar-pdfs`), SEM enviar o JSON estruturado,
     para medir a extração de documento + cálculo (com ou sem calculadora via `--com-ferramenta`).

Nenhuma resposta de LLM é pré-preenchida ou inventada neste repositório.

Uso:
  python3 benchmark/irpf/rodar_llm.py --validar
  python3 benchmark/irpf/rodar_llm.py --modo so_informe --modelo meu-modelo --limite 3 --dry-run
  python3 benchmark/irpf/rodar_llm.py --modo com_calculadora --modelo meu-modelo \\
      --endpoint http://127.0.0.1:11434/v1/chat/completions \\
      --saida ~/.cache/ci-tmp/irpf-llm-respostas.jsonl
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

from pontuar import CAMPOS, achatar, carregar_gold, pontuar

DIR_BENCH = Path(__file__).resolve().parent
RAIZ = DIR_BENCH.parents[1]
ENTRADAS = DIR_BENCH / "casos" / "entradas.json"
GABARITO = DIR_BENCH / "gabarito" / "oficial-pgd2026.jsonl"
RUST_BIN = RAIZ / "scripts/formal/irpf/target/release/irpf"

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


def fmt_brl(v: float | int) -> str:
    s = f"{float(v):,.2f}"
    return "R$ " + s.replace(",", "_").replace(".", ",").replace("_", ".")


def gerar_informe_texto(caso: dict) -> str:
    """Renderiza um dossiê textual realista (Comprovante de Rendimentos + Recibos) sem JSON."""
    linhas = [
        "======================================================================",
        "MINISTÉRIO DA FAZENDA — SECRETARIA ESPECIAL DA RECEITA FEDERAL",
        "DOSSIÊ DE INFORMES E RECIBOS — ANO-CALENDÁRIO 2025 / EXERCÍCIO 2026",
        f"Identificador do caso: {caso['id']}",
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


def escrever_pdf_texto(texto: str, destino: Path) -> None:
    """Gera um PDF 1.4 mínimo autocontido (sem dependências externas) com o texto do informe."""
    linhas = texto.splitlines()
    # Escapa caracteres especiais de string literal PDF e converte para Latin-1
    def esc(s: str) -> bytes:
        b = s.encode("latin-1", "replace")
        b = b.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")
        return b

    stream_cmds = [b"BT", b"/F1 9 Tf", b"36 800 Td", b"11 TL"]
    for idx, l in enumerate(linhas[:68]):
        prefix = b"" if idx == 0 else b"T* "
        stream_cmds.append(prefix + b"(" + esc(l) + b") Tj")
    stream_cmds.append(b"ET")
    stream = b"\n".join(stream_cmds)

    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >> endobj\n",
        b"4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Courier /Encoding /WinAnsiEncoding >> endobj\n",
        f"5 0 obj << /Length {len(stream)} >> stream\n".encode("ascii") + stream + b"\nendstream endobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objs:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    out.extend(
        f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(bytes(out))


TOOL_SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": "calcular_irpf_2025",
            "description": (
                "Calcula a Declaração de Ajuste Anual do IRPF exercício 2026 / ano-calendário 2025 "
                "usando o motor Rust verificado contra o PGD IRPF 2026."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "caso": {
                        "type": "object",
                        "description": (
                            "Objeto JSON do caso com rendimentos_pj, rendimentos_pj_dependentes, "
                            "carne_leao, carne_leao_dependentes, dependentes, pagamentos e rra."
                        ),
                    }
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


def chamar_ferramenta_rust(caso_obj: dict) -> str:
    proc = subprocess.run(
        [str(RUST_BIN), "caso", "-"],
        input=json.dumps(caso_obj, ensure_ascii=False),
        text=True,
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        return json.dumps({"erro": proc.stderr.strip()}, ensure_ascii=False)
    return proc.stdout.strip()


def montar_payload(caso: dict, modo: str, modelo: str, usar_tool: bool) -> dict:
    if modo == "so_informe":
        conteudo_usuario = (
            "Extraia os dados do informe e recibos abaixo e calcule a Declaração de Ajuste Anual AC 2025:\n\n"
            + gerar_informe_texto(caso)
        )
    else:
        conteudo_usuario = (
            "Calcule a Declaração de Ajuste Anual AC 2025 para o caso estruturado abaixo:\n\n"
            + json.dumps(caso, ensure_ascii=False)
        )
    payload: dict = {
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


def extrair_json_resposta(texto: str) -> dict | None:
    m = re.search(r"\{.*\}", texto, flags=re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except Exception:
        return None


def post_chat(endpoint: str, api_key: str | None, payload: dict) -> dict:
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    req = urllib.request.Request(
        endpoint, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST"
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        return json.loads(resp.read().decode("utf-8"))


def executar_caso_llm(endpoint: str, api_key: str | None, payload: dict, usar_tool: bool) -> dict:
    msgs = list(payload["messages"])
    for _ in range(4):
        req_payload = dict(payload, messages=msgs)
        resp = post_chat(endpoint, api_key, req_payload)
        msg = resp["choices"][0]["message"]
        tool_calls = msg.get("tool_calls") or []
        if not usar_tool or not tool_calls:
            return {"raw_content": msg.get("content", ""), "parsed": extrair_json_resposta(msg.get("content", ""))}
        msgs.append(msg)
        for tc in tool_calls:
            args = json.loads(tc["function"]["arguments"])
            res_txt = chamar_ferramenta_rust(args.get("caso", args))
            msgs.append({"role": "tool", "tool_call_id": tc["id"], "content": res_txt})
    return {"raw_content": "", "parsed": None}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--validar", action="store_true", help="Valida entradas, informes e payloads sem chamar API")
    ap.add_argument("--modo", choices=("sem_ferramenta", "com_calculadora", "so_informe"), default="sem_ferramenta")
    ap.add_argument("--com-ferramenta", action="store_true", help="Habilita a calculadora Rust também em `so_informe`")
    ap.add_argument("--modelo", default="modelo-local")
    ap.add_argument("--endpoint", default="http://127.0.0.1:11434/v1/chat/completions")
    ap.add_argument("--api-key-env", default="OPENAI_API_KEY")
    ap.add_argument("--limite", type=int, default=0)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--gerar-pdfs", help="Diretório fora do repo (ex.: ~/.cache/ci-tmp/irpf-pdfs) para salvar PDFs dos informes")
    ap.add_argument("--saida", help="Arquivo JSONL de saída fora do repo")
    args = ap.parse_args()

    casos = json.loads(ENTRADAS.read_text(encoding="utf-8"))
    if args.limite > 0:
        casos = casos[: args.limite]

    if args.gerar_pdfs:
        pdf_dir = Path(args.gerar_pdfs)
        for c in casos:
            escrever_pdf_texto(gerar_informe_texto(c), pdf_dir / f"{c['id']}.pdf")
        print(f"gerados {len(casos)} PDFs em {pdf_dir}")

    if args.validar:
        golds = carregar_gold(str(GABARITO))
        assert len(casos) >= 100, f"esperados 100+ casos, achados {len(casos)}"
        ids = [c["id"] for c in casos]
        assert len(ids) == len(set(ids)), "IDs duplicados"
        assert set(ids) == set(golds), "IDs de entradas e gabarito divergem"
        for c in casos:
            txt = gerar_informe_texto(c)
            assert c["id"] in txt and len(txt) > 100
        print(json.dumps({"validado": True, "casos": len(casos), "campos": len(CAMPOS)}, ensure_ascii=False))
        return 0

    usar_tool = args.modo == "com_calculadora" or (args.modo == "so_informe" and args.com_ferramenta)
    if args.dry_run:
        amostra = montar_payload(casos[0], args.modo, args.modelo, usar_tool)
        print(json.dumps(amostra, ensure_ascii=False, indent=2))
        return 0

    if not args.saida:
        raise SystemExit("informe --saida (fora do repo, ex.: ~/.cache/ci-tmp/irpf-llm.jsonl)")
    if usar_tool and not RUST_BIN.is_file():
        raise SystemExit(f"binário Rust ausente em {RUST_BIN}")

    api_key = os.environ.get(args.api_key_env)
    golds = carregar_gold(str(GABARITO))
    preds: dict[str, dict] = {}
    saida_path = Path(args.saida)
    saida_path.parent.mkdir(parents=True, exist_ok=True)
    with saida_path.open("w", encoding="utf-8") as f:
        for c in casos:
            payload = montar_payload(c, args.modo, args.modelo, usar_tool)
            res = executar_caso_llm(args.endpoint, api_key, payload, usar_tool)
            reg = {"id": c["id"], "modo": args.modo, "modelo": args.modelo, **res}
            f.write(json.dumps(reg, ensure_ascii=False) + "\n")
            if isinstance(res.get("parsed"), dict):
                preds[c["id"]] = achatar(res["parsed"])

    tot, _ = pontuar({c["id"]: golds[c["id"]] for c in casos}, preds)
    print(json.dumps({"modo": args.modo, "modelo": args.modelo, "placar": tot}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
