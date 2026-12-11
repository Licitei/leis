#!/usr/bin/env python3
"""Benchmark diferencial 2026–2028: Licitei/leis vs. Calculadora oficial da Receita (tag 1.7.3).

Compara estritamente os campos cobertos por ambos os sistemas na transição 2026–2028:
- Consulta autônoma de alíquotas de referência (`GET /dados-abertos/aliquota-*`) em 2026, 2027 e 2028;
- Cálculo nominal por operação (`POST /regime-geral`) sobre os cenários de
  `results/cenarios-reforma.json` em 2026 (modo autônomo), 2027 e 2028 (modo simulado com
  `aliquotasNominais`, conforme exigido pela API 1.7.3 a partir de 2027);
- Vigência de PIS/Cofins na base de cálculo (`POST /base-calculo/base-calculo-unificada`) em
  2026 vs. 2027–2028.

Uso:
  python3 benchmark/executar_diferencial.py                 # inicia o JAR local, roda e grava artefatos
  python3 benchmark/executar_diferencial.py --conferir      # inicia o JAR local e falha se artefatos divergirem
  python3 benchmark/executar_diferencial.py --base-url URL  # usa instância já em execução
  python3 benchmark/executar_diferencial.py --validar-artefatos  # valida artefatos gravados sem rodar Java
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import shutil
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.request
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any, Callable, Protocol

REPO = Path(__file__).resolve().parents[1]
BENCHMARK_DIR = REPO / "benchmark"
CENARIOS_PATH = REPO / "results" / "cenarios-reforma.json"
DIVERGENCIAS_CSV = BENCHMARK_DIR / "divergencias.csv"
COMPARACAO_JSON = BENCHMARK_DIR / "comparacao-2026-2028.json"

CALCULADORA_REPO_URL = "https://github.com/ReceitaFederal/calculadora-rtc-regime-regular"
CALCULADORA_TAG = "1.7.3"
CALCULADORA_COMMIT_SHA = "354241487cc78173aa4836084b4a29c4da29d353"
CALCULADORA_DIR_PADRAO = Path.home() / ".cache" / "ci-tmp" / "calculadora-rtc-1.7.3"
JAVA25_PADRAO = Path.home() / ".cache" / "ci-tmp" / "jdk-25" / "bin" / "java"

COLUNAS_DIVERGENCIAS = [
    "cenario",
    "valor_leis",
    "valor_calculadora",
    "conta",
    "motivo",
    "texto_oficial",
    "fonte",
    "auditado",
]

CAMPOS_NOMINAIS_COMPARAVEIS = [
    "aliquota_ibs_estadual_bps",
    "aliquota_ibs_municipal_bps",
    "aliquota_cbs_bps",
    "aliquota_ibs_cbs_nominal_bps",
    "valor_ibs_cbs_nominal_centavos",
]

CAMPOS_FORA_DA_INTERSECAO = [
    "aliquota_ibs_cbs_recolhida_bps",
    "aliquota_compensada_pis_cofins_bps",
    "aliquota_excedente_art348_ii_bps",
    "aliquota_pis_cofins_bruta_bps",
    "aliquota_pis_cofins_liquida_bps",
    "aliquota_ipi_bps",
    "aliquota_total_efetiva_bps",
    "valor_ibs_cbs_recolhido_centavos",
    "valor_compensado_pis_cofins_centavos",
    "valor_excedente_art348_ii_centavos",
    "valor_pis_cofins_liquido_centavos",
    "valor_ipi_centavos",
    "valor_total_efetivo_centavos",
    "dispensado_ibs_cbs",
]

UF_PADRAO = "SP"
CODIGO_UF_PADRAO = 35
MUNICIPIO_PADRAO = 3550308
NBS_SERVICO_PADRAO = "101011100"
NCM_BEM_PADRAO = "01012100"

URL_EC132 = "https://www.planalto.gov.br/ccivil_03/constituicao/emendas/emc/emc132.htm"
URL_LC214 = "https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp214.htm"

TEXTO_OFICIAL_IBS_2027_2028 = (
    '"Em 2027 e 2028, o imposto previsto no art. 156-A da Constituição Federal será cobrado '
    'à alíquota estadual de 0,05% (cinco centésimos por cento) e à alíquota municipal de 0,05% '
    '(cinco centésimos por cento)." (ADCT, art. 127, caput, incluído pela EC 132/2023); '
    '"Em relação aos fatos geradores ocorridos de 1º de janeiro de 2027 a 31 de dezembro de 2028, '
    'o IBS será cobrado à alíquota estadual de 0,05% (cinco centésimos por cento) e à alíquota '
    'municipal de 0,05% (cinco centésimos por cento)." (LC 214/2025, art. 344, caput)'
)
FONTE_IBS_2027_2028 = f"{URL_EC132} | {URL_LC214}"

TEXTO_OFICIAL_2026 = (
    '"Em 2026, o imposto previsto no art. 156-A será cobrado à alíquota estadual de 0,1% '
    '(um décimo por cento), e a contribuição prevista no art. 195, V, ambos da Constituição '
    'Federal, será cobrada à alíquota de 0,9% (nove décimos por cento)." (ADCT, art. 125, caput); '
    '"Art. 343. Em relação aos fatos geradores ocorridos de 1º de janeiro a 31 de dezembro de 2026, '
    'o IBS será cobrado mediante aplicação da alíquota estadual de 0,1% (um décimo por cento)." '
    'e "Art. 346. Em relação aos fatos geradores ocorridos de 1º de janeiro a 31 de dezembro de 2026, '
    'a CBS será cobrada mediante aplicação da alíquota de 0,9% (nove décimos por cento)." (LC 214/2025)'
)

TEXTO_OFICIAL_CBS_2027_2028 = (
    '"No período referido no caput, a alíquota da contribuição prevista no art. 195, V, da '
    'Constituição Federal, será reduzida em 0,1 (um décimo) ponto percentual." '
    '(ADCT, art. 127, parágrafo único); '
    '"Em relação aos fatos geradores ocorridos de 1º de janeiro de 2027 a 31 de dezembro de 2028, '
    'a alíquota da CBS será aquela fixada nos termos do inciso I do caput e dos §§ 2º e 3º, todos '
    'do art. 14, reduzida em 0,1 (um décimo) ponto percentual..." (LC 214/2025, art. 347, caput)'
)

TEXTO_OFICIAL_EXTINCAO_PIS_COFINS = (
    '"Art. 126. A partir de 2027: [...] II - serão extintas as contribuições previstas no '
    'art. 195, I, \\"b\\", e IV, e a contribuição para o Programa de Integração Social de que trata '
    'o art. 239, todos da Constituição Federal, desde que instituída a contribuição referida na '
    'alínea \\"a\\" do inciso I;" (ADCT, art. 126, II, incluído pela EC 132/2023)'
)


class ClienteCalculadora(Protocol):
    def get_json(self, path: str) -> tuple[int, dict[str, str], Any]: ...
    def post_json(self, path: str, payload: dict[str, Any]) -> tuple[int, dict[str, str], Any]: ...


class ClienteHttpCalculadora:
    def __init__(self, base_url: str, timeout: float = 10.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def get_json(self, path: str) -> tuple[int, dict[str, str], Any]:
        req = urllib.request.Request(f"{self.base_url}{path}", method="GET")
        return self._executar(req)

    def post_json(self, path: str, payload: dict[str, Any]) -> tuple[int, dict[str, str], Any]:
        body = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base_url}{path}",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        return self._executar(req)

    def _executar(self, req: urllib.request.Request) -> tuple[int, dict[str, str], Any]:
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                raw = resp.read().decode("utf-8")
                headers = {k.lower(): v for k, v in resp.headers.items()}
                return resp.status, headers, json.loads(raw) if raw else None
        except urllib.error.HTTPError as err:
            raw = err.read().decode("utf-8", errors="replace")
            headers = {k.lower(): v for k, v in err.headers.items()}
            try:
                body = json.loads(raw) if raw else None
            except json.JSONDecodeError:
                body = raw
            return err.code, headers, body


def pct_para_bps(valor: str | int | float | Decimal) -> int:
    """Converte percentual (ex.: '0.10' = 0,10%) em centésimos de ponto percentual (bps = 10)."""
    dec = Decimal(str(valor))
    return int((dec * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def reais_para_centavos(valor: str | int | float | Decimal) -> int:
    """Converte valor monetário em reais (ex.: '1000.00') em centavos inteiros (100000)."""
    dec = Decimal(str(valor))
    return int((dec * Decimal("100")).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def bps_para_pct_float(bps: int) -> float:
    return float((Decimal(bps) / Decimal("100")).quantize(Decimal("0.01")))


def centavos_para_reais_float(centavos: int) -> float:
    return float((Decimal(centavos) / Decimal("100")).quantize(Decimal("0.01")))


def eh_cenario_servico(cenario: dict[str, Any]) -> bool:
    setor = str(cenario.get("dados_empresa", {}).get("setor", "")).lower()
    return "servic" in setor or "serviç" in setor


def montar_payload_regime_geral(cenario: dict[str, Any], ano: int) -> dict[str, Any]:
    """Monta requisição `POST /regime-geral` equivalente ao cenário de `cenarios-reforma.json`."""
    receita_centavos = int(cenario["dados_empresa"]["receita_anual_centavos"])
    item: dict[str, Any] = {
        "numero": 1,
        "cst": "000",
        "cClassTrib": "000001",
        "baseCalculo": centavos_para_reais_float(receita_centavos),
    }
    if eh_cenario_servico(cenario):
        item["nbs"] = NBS_SERVICO_PADRAO
    else:
        item["ncm"] = NCM_BEM_PADRAO
        item["quantidade"] = 1
        item["unidade"] = "UN"

    if ano >= 2027:
        resumo_ref = cenario["ano_2027"]
        item["aliquotasNominais"] = {
            "ibsEstadual": bps_para_pct_float(int(resumo_ref["aliquota_ibs_estadual_bps"])),
            "ibsMunicipal": bps_para_pct_float(int(resumo_ref["aliquota_ibs_municipal_bps"])),
            "cbs": bps_para_pct_float(int(resumo_ref["aliquota_cbs_bps"])),
        }

    return {
        "id": f"bench-{cenario['id']}-{ano}",
        "versao": "1.0.0",
        "dhFatoGerador": f"{ano}-06-01T10:00:00-03:00",
        "municipio": MUNICIPIO_PADRAO,
        "uf": UF_PADRAO,
        "itens": [item],
    }


def extrair_campos_nominais_calculadora(resposta: dict[str, Any]) -> dict[str, int]:
    """Extrai os 5 campos nominais comparáveis da resposta de `POST /regime-geral`."""
    objeto = resposta["objetos"][0]
    g_ibscbs = objeto["tribCalc"]["IBSCBS"]["gIBSCBS"]
    ibs_uf_bps = pct_para_bps(g_ibscbs["gIBSUF"]["pIBSUF"])
    ibs_mun_bps = pct_para_bps(g_ibscbs["gIBSMun"]["pIBSMun"])
    cbs_bps = pct_para_bps(g_ibscbs["gCBS"]["pCBS"])
    v_ibs = reais_para_centavos(g_ibscbs["vIBS"])
    v_cbs = reais_para_centavos(g_ibscbs["gCBS"]["vCBS"])
    return {
        "aliquota_ibs_estadual_bps": ibs_uf_bps,
        "aliquota_ibs_municipal_bps": ibs_mun_bps,
        "aliquota_cbs_bps": cbs_bps,
        "aliquota_ibs_cbs_nominal_bps": ibs_uf_bps + ibs_mun_bps + cbs_bps,
        "valor_ibs_cbs_nominal_centavos": v_ibs + v_cbs,
    }


def extrair_campos_nominais_leis(resumo_anual: dict[str, Any]) -> dict[str, int]:
    return {campo: int(resumo_anual[campo]) for campo in CAMPOS_NOMINAIS_COMPARAVEIS}


def comparar_campos_nominais(
    cenario_id: str,
    ano: int,
    leis_vals: dict[str, int],
    calc_vals: dict[str, int],
    *,
    modo: str,
) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    """Compara campo a campo os 5 campos nominais cobertos por ambos.

    Retorna `(comparacoes_por_campo, linhas_divergencias)`.
    """
    comparacoes: list[dict[str, Any]] = []
    divergencias: list[dict[str, str]] = []
    texto_oficial = TEXTO_OFICIAL_2026 if ano == 2026 else f"{TEXTO_OFICIAL_IBS_2027_2028}; {TEXTO_OFICIAL_CBS_2027_2028}"

    for campo in CAMPOS_NOMINAIS_COMPARAVEIS:
        v_leis = int(leis_vals[campo])
        v_calc = int(calc_vals[campo])
        igual = v_leis == v_calc
        comparacoes.append(
            {
                "campo": campo,
                "valor_leis": v_leis,
                "valor_calculadora": v_calc,
                "concorda": igual,
            }
        )
        if not igual:
            divergencias.append(
                {
                    "cenario": f"{cenario_id}:{ano}",
                    "valor_leis": str(v_leis),
                    "valor_calculadora": str(v_calc),
                    "conta": f"{campo} (POST /regime-geral, modo={modo})",
                    "motivo": (
                        f"Diferença numérica em {campo} para o ano {ano} "
                        f"(diferença = {v_calc - v_leis})"
                    ),
                    "texto_oficial": texto_oficial,
                    "fonte": FONTE_IBS_2027_2028,
                    "auditado": "nao",
                }
            )
    return comparacoes, divergencias


def comparar_consulta_aliquotas(
    cliente: ClienteCalculadora,
    cenarios_doc: dict[str, Any],
    *,
    causa_v0053_verificada: bool = False,
) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    """Compara `GET /dados-abertos/aliquota-{uniao,uf,municipio}` em 2026, 2027 e 2028.

    Extrai as alíquotas de referência diretamente de `results/cenarios-reforma.json`
    (`ano_2026` e `ano_2027`, com IBS 2028 idêntico ao de 2027 conforme ADCT art. 127 e
    LC 214 art. 344). A alíquota de referência da CBS em 2027–2028 depende de Resolução
    do Senado (ADCT art. 130, I; LC 214 art. 349, I), logo HTTP 404 na CBS em 2027–2028
    é concordância de escopo, não divergência.
    """
    c0 = cenarios_doc["cenarios"][0]
    a26 = c0["ano_2026"]
    a27 = c0["ano_2027"]
    cbs_2026 = int(a26["aliquota_cbs_bps"])
    ibs_uf_2026 = int(a26["aliquota_ibs_estadual_bps"])
    ibs_mun_2026 = int(a26["aliquota_ibs_municipal_bps"])
    ibs_uf_2728 = int(a27["aliquota_ibs_estadual_bps"])
    ibs_mun_2728 = int(a27["aliquota_ibs_municipal_bps"])

    esperados: list[tuple[int, str, str, int | None]] = [
        (2026, "cbs", "/dados-abertos/aliquota-uniao?data=2026-06-01", cbs_2026),
        (2026, "ibs_estadual", f"/dados-abertos/aliquota-uf?codigoUf={CODIGO_UF_PADRAO}&data=2026-06-01", ibs_uf_2026),
        (2026, "ibs_municipal", f"/dados-abertos/aliquota-municipio?codigoMunicipio={MUNICIPIO_PADRAO}&data=2026-06-01", ibs_mun_2026),
        (2027, "cbs", "/dados-abertos/aliquota-uniao?data=2027-06-01", None),
        (2027, "ibs_estadual", f"/dados-abertos/aliquota-uf?codigoUf={CODIGO_UF_PADRAO}&data=2027-06-01", ibs_uf_2728),
        (2027, "ibs_municipal", f"/dados-abertos/aliquota-municipio?codigoMunicipio={MUNICIPIO_PADRAO}&data=2027-06-01", ibs_mun_2728),
        (2028, "cbs", "/dados-abertos/aliquota-uniao?data=2028-06-01", None),
        (2028, "ibs_estadual", f"/dados-abertos/aliquota-uf?codigoUf={CODIGO_UF_PADRAO}&data=2028-06-01", ibs_uf_2728),
        (2028, "ibs_municipal", f"/dados-abertos/aliquota-municipio?codigoMunicipio={MUNICIPIO_PADRAO}&data=2028-06-01", ibs_mun_2728),
    ]

    resultados: list[dict[str, Any]] = []
    divergencias: list[dict[str, str]] = []

    for ano, tributo, endpoint, esperado_bps in esperados:
        status, _headers, body = cliente.get_json(endpoint)
        if esperado_bps is None:
            # Recorte histórico pré-Resolução SF nº 61/2026 (promulgada em 10/12/2026, que fixou
            # a alíquota de referência da CBS de 2027 em 10,5%). Nem a Calculadora 1.7.3/DB V0074
            # nem o recorte atual de `results/cenarios-reforma.json` incorporam ainda a RSF 61/2026.
            concorda = status == 404
            status_leis = (
                "recorte_pre_rsf_61_2026_desatualizacao_compartilhada"
                if ano == 2027
                else "pendente_resolucao_senado"
            )
            item_res: dict[str, Any] = {
                "ano": ano,
                "tributo": tributo,
                "endpoint": endpoint,
                "valor_leis_bps": None,
                "status_leis": status_leis,
                "http_status_calculadora": status,
                "valor_calculadora_bps": (
                    pct_para_bps(body["aliquotaReferencia"])
                    if status == 200 and isinstance(body, dict) and "aliquotaReferencia" in body
                    else None
                ),
                "concorda": concorda,
            }
            if ano == 2027:
                item_res["nota_recorte"] = (
                    "Resolução do Senado nº 61/2026 (10/12/2026) fixou CBS 2027 em 10,5%; "
                    "HTTP 404 em ambos reflete desatualização compartilhada no recorte pré-RSF 61/2026, "
                    "não conformidade com o estado vigente pós-10/12/2026."
                )
            resultados.append(item_res)
            if not concorda:
                divergencias.append(
                    {
                        "cenario": f"dados-abertos-{tributo}-{ano}",
                        "valor_leis": "pendente_resolucao_senado",
                        "valor_calculadora": f"HTTP {status}",
                        "conta": f"consulta autonoma {endpoint}",
                        "motivo": (
                            f"CBS em {ano} depende de Resolucao do Senado (ADCT art. 130, I), "
                            f"mas a Calculadora retornou HTTP {status}"
                        ),
                        "texto_oficial": TEXTO_OFICIAL_CBS_2027_2028,
                        "fonte": FONTE_IBS_2027_2028,
                        "auditado": "nao",
                    }
                )
            continue

        calc_bps = (
            pct_para_bps(body["aliquotaReferencia"])
            if status == 200 and isinstance(body, dict) and "aliquotaReferencia" in body
            else None
        )
        concorda = status == 200 and calc_bps == esperado_bps
        resultados.append(
            {
                "ano": ano,
                "tributo": tributo,
                "endpoint": endpoint,
                "valor_leis_bps": esperado_bps,
                "status_leis": "fixada_em_lei",
                "http_status_calculadora": status,
                "valor_calculadora_bps": calc_bps,
                "concorda": concorda,
            }
        )
        if not concorda:
            valor_calc_str = (
                f"{calc_bps} bps"
                if calc_bps is not None
                else f"HTTP {status} (aliquota-nao-encontrada)"
            )
            if ano >= 2027 and status == 404 and causa_v0053_verificada:
                motivo = (
                    f"Observado: HTTP 404 em GET {endpoint}. Causa verificada no clone {CALCULADORA_TAG} "
                    f"(DB V0074, migracao V0053__ajustes_aliquotas.sql): registros de ALIQUOTA_REFERENCIA "
                    f"posteriores a 2026-12-31 foram removidos, inclusive {tributo} de 0,05% fixado em lei "
                    f"para 2027-2028; exige envio manual em aliquotasNominais no POST /regime-geral (calculoSimulado=true)"
                )
            elif ano >= 2027 and status == 404:
                motivo = (
                    f"Observado: HTTP 404 em GET {endpoint} para {tributo} em {ano} "
                    f"(leis={esperado_bps} bps; causa interna nao verificada neste modo)"
                )
            else:
                motivo = (
                    f"Divergencia na consulta autonoma de {tributo} em {ano}: "
                    f"leis={esperado_bps} bps vs calculadora={valor_calc_str}"
                )
            divergencias.append(
                {
                    "cenario": f"dados-abertos-{tributo}-{ano}",
                    "valor_leis": f"{esperado_bps} bps ({f'{esperado_bps / 100:.2f}'.replace('.', ',')}%)",
                    "valor_calculadora": valor_calc_str,
                    "conta": f"consulta autonoma GET {endpoint}",
                    "motivo": motivo,
                    "texto_oficial": TEXTO_OFICIAL_2026 if ano == 2026 else TEXTO_OFICIAL_IBS_2027_2028,
                    "fonte": FONTE_IBS_2027_2028,
                    "auditado": "nao",
                }
            )

    return resultados, divergencias


def comparar_vigencia_pis_cofins_base(
    cliente: ClienteCalculadora,
    cenarios_doc: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    """Confere vigência de PIS/Cofins em 2026 e extinção em 2027–2028 via `/base-calculo/base-calculo-unificada`."""
    resultados: list[dict[str, Any]] = []
    divergencias: list[dict[str, str]] = []
    c0 = cenarios_doc["cenarios"][0]
    pis_2026_vigente = int(c0["ano_2026"].get("aliquota_pis_cofins_bruta_bps", 925)) > 0
    pis_2027_vigente = int(c0["ano_2027"].get("aliquota_pis_cofins_bruta_bps", 0)) > 0

    for ano in (2026, 2027, 2028):
        payload = {
            "anoFatoGerador": ano,
            "tipoDocumento": 55,
            "natureza": "bem",
            "vProd": 1000000.00,
            "vPIS": 16500.00,
            "vCOFINS": 76000.00,
        }
        status, _headers, body = cliente.post_json("/base-calculo/base-calculo-unificada", payload)
        esperado_vigente = pis_2026_vigente if ano == 2026 else pis_2027_vigente
        esperado_base_rg = 90750000 if esperado_vigente else 100000000
        base_rg_calc = (
            reais_para_centavos(body["baseRG"])
            if status == 200 and isinstance(body, dict) and "baseRG" in body
            else None
        )
        avisos = sorted(str(a) for a in (body.get("avisos", []) if isinstance(body, dict) else []))
        calc_vigente = status == 200 and base_rg_calc == 90750000 and not avisos
        concorda = status == 200 and base_rg_calc == esperado_base_rg and (calc_vigente == esperado_vigente)
        resultados.append(
            {
                "ano": ano,
                "pis_cofins_vigente_leis": esperado_vigente,
                "pis_cofins_vigente_calculadora": calc_vigente,
                "base_rg_esperada_centavos": esperado_base_rg,
                "base_rg_calculadora_centavos": base_rg_calc,
                "http_status_calculadora": status,
                "avisos_calculadora": avisos,
                "concorda": concorda,
            }
        )
        if not concorda:
            divergencias.append(
                {
                    "cenario": f"base-calculo-pis-cofins-{ano}",
                    "valor_leis": f"pis_cofins_vigente={esperado_vigente} (baseRG={esperado_base_rg})",
                    "valor_calculadora": f"HTTP {status}, baseRG={base_rg_calc}, avisos={avisos}",
                    "conta": "POST /base-calculo/base-calculo-unificada (vigencia PIS/Cofins)",
                    "motivo": f"Divergencia quanto a vigencia de PIS/Cofins na base de calculo em {ano}",
                    "texto_oficial": TEXTO_OFICIAL_EXTINCAO_PIS_COFINS,
                    "fonte": URL_EC132,
                    "auditado": "nao",
                }
            )

    return resultados, divergencias


def sha256_arquivo(caminho: Path) -> str:
    h = hashlib.sha256()
    with caminho.open("rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def verificar_porta_livre(porta: int) -> None:
    """Falha imediatamente se a porta TCP local já estiver ocupada por outro processo."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        try:
            sock.bind(("127.0.0.1", porta))
        except OSError as exc:
            raise RuntimeError(
                f"Porta local 127.0.0.1:{porta} já está ocupada por outro processo; "
                "recusando iniciar a Calculadora para evitar consultar uma instância alheia."
            ) from exc


def verificar_banco_sqlite(db_path: Path) -> tuple[bool, int | None]:
    """Inspeciona o SQLite efetivamente executado: confirma V0053 aplicada e conta registros pós-2026 em ALIQUOTA_REFERENCIA."""
    if not db_path.is_file():
        return False, None
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        cur = con.cursor()
        v0053_row = cur.execute(
            "SELECT COUNT(*) FROM flyway_schema_history WHERE script LIKE '%V0053__ajustes_aliquotas.sql' AND success = 1"
        ).fetchone()
        pos_2026_row = cur.execute(
            "SELECT COUNT(*) FROM ALIQUOTA_REFERENCIA WHERE ALRE_INICIO_VIGENCIA > '2026-12-31' OR ALRE_FIM_VIGENCIA IS NULL OR ALRE_FIM_VIGENCIA > '2026-12-31'"
        ).fetchone()
        v0053_aplicada = bool(v0053_row and int(v0053_row[0]) > 0)
        pos_2026 = int(pos_2026_row[0]) if pos_2026_row else -1
        return v0053_aplicada and pos_2026 == 0, pos_2026
    except sqlite3.Error:
        return False, None
    finally:
        con.close()


def verificar_proveniencia_clone(calculadora_dir: Path) -> tuple[str, bool, int | None, str | None, str | None]:
    """Confere commit, árvore versionada limpa, V0053 no clone e no SQLite efetivamente executado."""
    proc = subprocess.run(
        ["git", "-C", str(calculadora_dir), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"Não foi possível verificar commit git em {calculadora_dir}: {proc.stderr.strip()}"
        )
    sha = proc.stdout.strip()
    if sha != CALCULADORA_COMMIT_SHA:
        raise RuntimeError(
            f"Commit divergente em {calculadora_dir}: esperado {CALCULADORA_COMMIT_SHA} (tag {CALCULADORA_TAG}), obtido {sha}"
        )
    diff_wt = subprocess.run(
        ["git", "-C", str(calculadora_dir), "diff", "--quiet"],
        capture_output=True,
        check=False,
    )
    diff_idx = subprocess.run(
        ["git", "-C", str(calculadora_dir), "diff", "--cached", "--quiet"],
        capture_output=True,
        check=False,
    )
    if diff_wt.returncode != 0 or diff_idx.returncode != 0:
        raise RuntimeError(
            f"Clone {calculadora_dir} tem alterações locais em arquivos versionados; proveniência inválida."
        )
    v0053 = list(calculadora_dir.rglob("V0053__ajustes_aliquotas.sql"))
    tem_v0053_fonte = any(
        "ALIQUOTA_REFERENCIA" in txt and "2026-12-31" in txt
        for p in v0053
        for txt in [p.read_text(encoding="utf-8", errors="ignore").upper()]
    )
    jar = calculadora_dir / "target" / "api-regime-geral.jar"
    db = calculadora_dir / "calculadora" / "db" / "calculadora-pro.db"
    db_v0053_ok, pos_2026 = verificar_banco_sqlite(db)
    jar_sha = sha256_arquivo(jar) if jar.is_file() else None
    db_sha = sha256_arquivo(db) if db.is_file() else None
    return sha, (tem_v0053_fonte and db_v0053_ok), pos_2026, jar_sha, db_sha


def executar_comparacao_com_cliente(
    cenarios_doc: dict[str, Any],
    cliente: ClienteCalculadora,
    *,
    tag_calculadora: str | None = CALCULADORA_TAG,
    commit_calculadora: str | None = CALCULADORA_COMMIT_SHA,
    proveniencia_verificada: bool = False,
    causa_v0053_verificada: bool = False,
    banco_aliquota_referencia_pos_2026: int | None = None,
) -> tuple[dict[str, Any], list[dict[str, str]]]:
    """Executa toda a bateria diferencial 2026–2028 usando um cliente (real ou sintético)."""
    versao_app: str | None = None
    versao_db: str | None = None
    divergencias: list[dict[str, str]] = []

    consultas_aliquotas, div_aliquotas = comparar_consulta_aliquotas(
        cliente,
        cenarios_doc,
        causa_v0053_verificada=causa_v0053_verificada,
    )
    divergencias.extend(div_aliquotas)

    vigencia_pis_cofins, div_pis = comparar_vigencia_pis_cofins_base(cliente, cenarios_doc)
    divergencias.extend(div_pis)

    cenarios_comparados: list[dict[str, Any]] = []
    autonomo_2026_comparados = 0
    autonomo_2026_concordantes = 0
    simulado_2728_comparados = 0
    simulado_2728_concordantes = 0

    for cenario in cenarios_doc["cenarios"]:
        cid = cenario["id"]
        por_ano: dict[str, Any] = {}
        for ano in (2026, 2027, 2028):
            resumo_leis = cenario["ano_2026"] if ano == 2026 else cenario["ano_2027"]
            leis_vals = extrair_campos_nominais_leis(resumo_leis)
            payload = montar_payload_regime_geral(cenario, ano)
            status, headers, body = cliente.post_json("/regime-geral", payload)

            if "x-calc-app-version" in headers:
                versao_app = headers["x-calc-app-version"]
            if "x-calc-db-version" in headers:
                versao_db = headers["x-calc-db-version"]

            modo = "autonomo" if ano == 2026 else "simulado_aliquotas_nominais"
            if status != 200 or not isinstance(body, dict) or "objetos" not in body:
                divergencias.append(
                    {
                        "cenario": f"{cid}:{ano}",
                        "valor_leis": str(leis_vals["valor_ibs_cbs_nominal_centavos"]),
                        "valor_calculadora": f"HTTP {status}",
                        "conta": f"POST /regime-geral (modo={modo})",
                        "motivo": f"Calculadora retornou HTTP {status} inesperado no calculo de {cid} em {ano}",
                        "texto_oficial": TEXTO_OFICIAL_2026 if ano == 2026 else TEXTO_OFICIAL_IBS_2027_2028,
                        "fonte": FONTE_IBS_2027_2028,
                        "auditado": "nao",
                    }
                )
                por_ano[str(ano)] = {
                    "ano": ano,
                    "modo_calculadora": modo,
                    "http_status": status,
                    "erro": body,
                    "comparacoes": [],
                }
                continue

            calc_vals = extrair_campos_nominais_calculadora(body)
            comparacoes, div_cenario = comparar_campos_nominais(
                cid, ano, leis_vals, calc_vals, modo=modo
            )
            divergencias.extend(div_cenario)
            n_ok = sum(1 for item in comparacoes if item["concorda"])
            if ano == 2026:
                autonomo_2026_comparados += len(comparacoes)
                autonomo_2026_concordantes += n_ok
            else:
                simulado_2728_comparados += len(comparacoes)
                simulado_2728_concordantes += n_ok

            por_ano[str(ano)] = {
                "ano": ano,
                "modo_calculadora": modo,
                "calculo_simulado": bool(body["objetos"][0].get("calculoSimulado", False)),
                "warning_dados_simulados": headers.get("x-warning-dados-simulados"),
                "http_status": status,
                "leis": leis_vals,
                "calculadora": calc_vals,
                "comparacoes": comparacoes,
            }

        cenarios_comparados.append(
            {
                "id": cid,
                "descricao": cenario["descricao"],
                "setor": cenario["dados_empresa"]["setor"],
                "receita_anual_centavos": cenario["dados_empresa"]["receita_anual_centavos"],
                "anos": por_ano,
            }
        )

    total_campos_comparados = autonomo_2026_comparados + simulado_2728_comparados
    total_campos_concordantes = autonomo_2026_concordantes + simulado_2728_concordantes

    relatorio = {
        "schema_versao": 2,
        "recorte": "transicao_2026_2028_campos_comuns",
        "recorte_normativo": "pre_rsf_61_2026_ec132_lc214_lc227",
        "nota_rsf_61_2026": (
            "Recorte histórico anterior à Resolução do Senado Federal nº 61/2026 "
            "(PRS 76/2026, promulgada em 10/12/2026), que fixou a alíquota de referência "
            "da CBS para 2027 em 10,5%. Nem a Calculadora 1.7.3 (DB V0074) nem o recorte "
            "atual de results/cenarios-reforma.json incorporam essa resolução; o HTTP 404 "
            "na CBS de 2027 representa desatualização compartilhada, não estado vigente pós-10/12/2026."
        ),
        "aviso_auditoria": (
            "As concordâncias entre Licitei/leis e a Calculadora oficial da Receita NÃO foram "
            "auditadas: concordância entre implementações não prova conformidade legal."
        ),
        "concordancias_auditadas": False,
        "publicar_nota_agregada_readme": False,
        "fonte_leis": {
            "arquivo": "results/cenarios-reforma.json",
            "gerador": cenarios_doc.get("gerador"),
            "cenarios_total": len(cenarios_doc["cenarios"]),
            "nota_2028": (
                "results/cenarios-reforma.json modela explicitamente ano_2026 e ano_2027. "
                "ADCT art. 127 e LC 214 art. 344 fixam IBS estadual (5 bps) e municipal (5 bps) "
                "para 2027 e 2028, e definem CBS = r_CBS - 0,10% (sem fixar r_CBS de 2028 igual "
                "ao de 2027). No exercício simulado de 2028 em POST /regime-geral, reutiliza-se "
                "ilustrativamente a mesma r_CBS hipotética do cenário de 2027."
            ),
            "nota_modo_simulado": (
                "Em 2026 (modo autônomo), a Calculadora determina as alíquotas por conta própria "
                "(25 comparações independentes). Em 2027–2028 (modo simulado), aliquotasNominais "
                "são enviadas na requisição: os campos de alíquota retornados são eco da entrada, "
                "e apenas a aceitação da API e o cálculo monetário são diferenciais."
            ),
        },
        "calculadora_receita": {
            "repositorio": CALCULADORA_REPO_URL,
            "licenca": "MIT",
            "tag": tag_calculadora,
            "commit_sha": commit_calculadora,
            "proveniencia_clone_verificada": proveniencia_verificada,
            "banco_v0053_aplicada": causa_v0053_verificada,
            "banco_aliquota_referencia_pos_2026": banco_aliquota_referencia_pos_2026,
            "escopo_proveniencia": (
                "Verifica commit git, árvore versionada limpa e V0053 no clone local, além de "
                "inspecionar diretamente o SQLite executado (flyway_schema_history e ALIQUOTA_REFERENCIA); "
                "hashes brutos do JAR/SQLite (dependentes de timestamps de build/Flyway) são emitidos "
                "em stdout e omitidos deste JSON para preservar reprodutibilidade byte a byte."
                if proveniencia_verificada
                else "Instância externa via --base-url; clone local e SQLite não verificados."
            ),
            "app_version_header": versao_app,
            "db_version_header": versao_db,
            "uf_referencia": UF_PADRAO,
            "codigo_uf_referencia": CODIGO_UF_PADRAO,
            "municipio_referencia": MUNICIPIO_PADRAO,
            "cst": "000",
            "cClassTrib": "000001",
            "nbs_servico_exemplo": NBS_SERVICO_PADRAO,
            "ncm_bem_exemplo": NCM_BEM_PADRAO,
        },
        "campos_comparados": CAMPOS_NOMINAIS_COMPARAVEIS,
        "campos_fora_da_intersecao": CAMPOS_FORA_DA_INTERSECAO,
        "resumo": {
            "cenarios_operacionais": len(cenarios_comparados),
            "execucoes_cenario_ano": len(cenarios_comparados) * 3,
            "campos_nominais_autonomo_2026_comparados": autonomo_2026_comparados,
            "campos_nominais_autonomo_2026_concordantes": autonomo_2026_concordantes,
            "campos_nominais_simulado_2027_2028_comparados": simulado_2728_comparados,
            "campos_nominais_simulado_2027_2028_concordantes": simulado_2728_concordantes,
            "campos_nominais_comparados": total_campos_comparados,
            "campos_nominais_concordantes": total_campos_concordantes,
            "campos_nominais_divergentes": total_campos_comparados - total_campos_concordantes,
            "consultas_dados_abertos_total": len(consultas_aliquotas),
            "consultas_dados_abertos_concordantes": sum(1 for c in consultas_aliquotas if c["concorda"]),
            "consultas_dados_abertos_divergentes": sum(1 for c in consultas_aliquotas if not c["concorda"]),
            "verificacoes_base_pis_cofins_total": len(vigencia_pis_cofins),
            "verificacoes_base_pis_cofins_concordantes": sum(1 for v in vigencia_pis_cofins if v["concorda"]),
            "divergencias_total": len(divergencias),
        },
        "consultas_dados_abertos": consultas_aliquotas,
        "vigencia_pis_cofins_base_calculo": vigencia_pis_cofins,
        "cenarios": cenarios_comparados,
        "divergencias": divergencias,
    }
    return relatorio, divergencias


def formatar_csv_divergencias(divergencias: list[dict[str, str]]) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(
        buf,
        fieldnames=COLUNAS_DIVERGENCIAS,
        lineterminator="\n",
    )
    writer.writeheader()
    for linha in divergencias:
        writer.writerow({col: linha[col] for col in COLUNAS_DIVERGENCIAS})
    return buf.getvalue()


def localizar_java(java_bin: str | None) -> str:
    if java_bin:
        return java_bin
    if JAVA25_PADRAO.is_file():
        return str(JAVA25_PADRAO)
    java_home = os.environ.get("JAVA_HOME")
    if java_home:
        candidato = Path(java_home) / "bin" / "java"
        if candidato.is_file():
            return str(candidato)
    encontrado = shutil.which("java")
    if encontrado:
        return encontrado
    raise RuntimeError("Executável `java` não encontrado (Calculadora 1.7.3 requer Java 25).")


def iniciar_calculadora_local(
    calculadora_dir: Path,
    porta: int,
    java_bin: str | None,
) -> tuple[subprocess.Popen[str], str]:
    jar = calculadora_dir / "target" / "api-regime-geral.jar"
    db = calculadora_dir / "calculadora" / "db" / "calculadora-pro.db"
    if not jar.is_file():
        raise RuntimeError(f"JAR não encontrado em {jar}. Rode `./mvnw package -DskipTests` antes.")
    if not db.is_file():
        raise RuntimeError(f"Banco SQLite não encontrado em {db}. Rode a migração Flyway antes.")
    verificar_porta_livre(porta)

    java = localizar_java(java_bin)
    env_proc = {
        k: v
        for k, v in os.environ.items()
        if not k.upper().startswith(("SPRING_", "APPLICATION_"))
    }
    datasource_url = (
        f"jdbc:sqlite:file:{db.resolve()}?mode=ro&date_class=TEXT&date_string_format=yyyy-MM-dd"
    )
    proc = subprocess.Popen(
        [
            java,
            "-Dspring.profiles.active=offline",
            f"-Dserver.port={porta}",
            f"-Dspring.datasource.url={datasource_url}",
            f"-Dapplication.db.filename={db.name}",
            "-jar",
            str(jar),
        ],
        cwd=calculadora_dir,
        env=env_proc,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    base_url = f"http://127.0.0.1:{porta}/api/calculadora"
    probe_url = f"{base_url}/dados-abertos/aliquota-uniao?data=2026-06-01"

    for _ in range(90):
        if proc.poll() is not None:
            saida = proc.stdout.read() if proc.stdout else ""
            raise RuntimeError(
                f"Calculadora encerrou antes de ficar pronta (código {proc.returncode}):\n{saida[-2500:]}"
            )
        try:
            with urllib.request.urlopen(probe_url, timeout=2) as resp:
                if resp.status == 200 and proc.poll() is None:
                    return proc, base_url
        except Exception:
            time.sleep(0.5)

    proc.terminate()
    raise RuntimeError("Timeout aguardando a Calculadora 1.7.3 iniciar na porta local.")


def validar_artefatos_gravados(
    csv_path: Path = DIVERGENCIAS_CSV,
    json_path: Path = COMPARACAO_JSON,
) -> list[str]:
    falhas: list[str] = []
    if not csv_path.is_file():
        falhas.append(f"arquivo ausente: {csv_path}")
    else:
        with csv_path.open("r", encoding="utf-8", newline="") as f:
            reader = csv.reader(f)
            cabecalho = next(reader, None)
            if cabecalho != COLUNAS_DIVERGENCIAS:
                falhas.append(
                    f"cabeçalho inválido em {csv_path.name}: esperado {COLUNAS_DIVERGENCIAS}, obtido {cabecalho}"
                )
            for idx, row in enumerate(reader, start=2):
                if len(row) != len(COLUNAS_DIVERGENCIAS):
                    falhas.append(f"{csv_path.name}:{idx}: esperado 8 colunas, obtido {len(row)}")
                    continue
                registro = dict(zip(COLUNAS_DIVERGENCIAS, row))
                if registro["auditado"] not in {"sim", "nao"}:
                    falhas.append(f"{csv_path.name}:{idx}: auditado inválido ({registro['auditado']!r})")
                if not registro["texto_oficial"].strip():
                    falhas.append(f"{csv_path.name}:{idx}: texto_oficial vazio")
                if "https://" not in registro["fonte"]:
                    falhas.append(f"{csv_path.name}:{idx}: fonte sem URL oficial")

    if not json_path.is_file():
        falhas.append(f"arquivo ausente: {json_path}")
    else:
        try:
            dados = json.loads(json_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            falhas.append(f"JSON inválido em {json_path.name}: {exc}")
        else:
            if dados.get("concordancias_auditadas") is not False:
                falhas.append("comparacao-2026-2028.json deve declarar concordancias_auditadas=false")
            if dados.get("calculadora_receita", {}).get("tag") != CALCULADORA_TAG:
                falhas.append(f"tag esperada {CALCULADORA_TAG}")
            if dados.get("calculadora_receita", {}).get("commit_sha") != CALCULADORA_COMMIT_SHA:
                falhas.append(f"commit_sha esperado {CALCULADORA_COMMIT_SHA}")
    return falhas


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--base-url",
        help="URL base de instância já ativa (ex.: http://127.0.0.1:8080/api/calculadora)",
    )
    parser.add_argument(
        "--calculadora-dir",
        type=Path,
        default=CALCULADORA_DIR_PADRAO,
        help="Diretório do clone local da Calculadora 1.7.3 (fora do repositório)",
    )
    parser.add_argument(
        "--java-bin",
        help="Caminho explícito do binário `java` (Java 25 requerido pela Calculadora 1.7.3)",
    )
    parser.add_argument(
        "--porta",
        type=int,
        default=18089,
        help="Porta local temporária ao subir o JAR automaticamente",
    )
    parser.add_argument(
        "--conferir",
        action="store_true",
        help="Executa o diferencial e falha se os arquivos versionados divergirem do gerado",
    )
    parser.add_argument(
        "--validar-artefatos",
        action="store_true",
        help="Valida apenas o schema dos artefatos gravados sem iniciar a Calculadora",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)

    if args.validar_artefatos:
        falhas = validar_artefatos_gravados()
        for f in falhas:
            print(f"erro: {f}", file=sys.stderr)
        print(f"validação dos artefatos: {len(falhas)} problema(s)")
        return 1 if falhas else 0

    cenarios_doc = json.loads(CENARIOS_PATH.read_text(encoding="utf-8"))

    proc: subprocess.Popen[str] | None = None
    try:
        if args.base_url:
            base_url = args.base_url
            tag_exec: str | None = None
            sha_exec: str | None = "nao-verificado-servidor-externo"
            prov_ok = False
            v0053_ok = False
            pos_2026_count: int | None = None
            jar_sha = None
            db_sha = None
        else:
            sha_exec, v0053_ok, pos_2026_count, jar_sha, db_sha = verificar_proveniencia_clone(args.calculadora_dir)
            tag_exec = CALCULADORA_TAG
            prov_ok = True
            proc, base_url = iniciar_calculadora_local(args.calculadora_dir, args.porta, args.java_bin)

        cliente = ClienteHttpCalculadora(base_url)
        relatorio, divergencias = executar_comparacao_com_cliente(
            cenarios_doc,
            cliente,
            tag_calculadora=tag_exec,
            commit_calculadora=sha_exec,
            proveniencia_verificada=prov_ok,
            causa_v0053_verificada=v0053_ok,
            banco_aliquota_referencia_pos_2026=pos_2026_count,
        )
        if prov_ok and jar_sha and db_sha:
            print(f"artefatos locais executados: jar_sha256={jar_sha[:16]}..., sqlite_sha256={db_sha[:16]}...")
        if prov_ok:
            hdr_app = relatorio["calculadora_receita"]["app_version_header"]
            hdr_db = relatorio["calculadora_receita"]["db_version_header"]
            if hdr_app != CALCULADORA_TAG or hdr_db != "V0074":
                raise RuntimeError(
                    f"Cabeçalhos da Calculadora divergentes: X-CALC-APP-VERSION={hdr_app!r} (esperado {CALCULADORA_TAG!r}), "
                    f"X-CALC-DB-VERSION={hdr_db!r} (esperado 'V0074')"
                )
    finally:
        if proc is not None:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()

    csv_texto = formatar_csv_divergencias(divergencias)
    json_texto = json.dumps(relatorio, ensure_ascii=False, indent=2) + "\n"

    if args.conferir:
        erros: list[str] = []
        if not DIVERGENCIAS_CSV.is_file() or DIVERGENCIAS_CSV.read_text(encoding="utf-8") != csv_texto:
            erros.append(f"{DIVERGENCIAS_CSV.relative_to(REPO)} diverge da saída atual")
        if not COMPARACAO_JSON.is_file() or COMPARACAO_JSON.read_text(encoding="utf-8") != json_texto:
            erros.append(f"{COMPARACAO_JSON.relative_to(REPO)} diverge da saída atual")
        for erro in erros:
            print(f"erro: {erro}", file=sys.stderr)
        if erros:
            return 1
        print(
            "conferência diferencial ok: "
            f"{relatorio['resumo']['campos_nominais_concordantes']}/"
            f"{relatorio['resumo']['campos_nominais_comparados']} campos nominais concordantes, "
            f"{relatorio['resumo']['divergencias_total']} divergência(s) registradas."
        )
        return 0

    BENCHMARK_DIR.mkdir(parents=True, exist_ok=True)
    DIVERGENCIAS_CSV.write_text(csv_texto, encoding="utf-8")
    COMPARACAO_JSON.write_text(json_texto, encoding="utf-8")
    print(
        f"gerados {DIVERGENCIAS_CSV.relative_to(REPO)} e {COMPARACAO_JSON.relative_to(REPO)}: "
        f"{relatorio['resumo']['campos_nominais_concordantes']}/"
        f"{relatorio['resumo']['campos_nominais_comparados']} campos nominais concordantes, "
        f"{relatorio['resumo']['divergencias_total']} divergência(s)."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
