#!/usr/bin/env python3
"""Conferência cruzada determinística entre o motor Rust (`prazos`) e o modelo Lean 4 (`Formal.Prazos`).

Apenas biblioteca padrão do Python (3.9+).
Nível `teste` (checagem diferencial sobre vetores reais): não substitui refinamento
Aeneas nem constitui prova formal da fidelidade do parser/CLI em Rust.

Uso:
    python3 scripts/formal/conferir_prazos_rust_lean.py --conferir
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

RAIZ_REPO = Path(__file__).resolve().parents[2]
DEFAULT_CALENDARIO = RAIZ_REPO / "scripts/formal/dados/calendario/nacionais.json"
DEFAULT_VETORES = RAIZ_REPO / "scripts/formal/dados/calendario/vetores-2015-2026.json"
DEFAULT_BIN_RUST = RAIZ_REPO / "scripts/formal/prazos/target/release/prazos"
DEFAULT_LEAN_DIR = RAIZ_REPO / "scripts/formal/lean"
JANELA_PADRAO = 64
EPOCH = dt.date(1970, 1, 1)


def data_para_z(dia: dt.date) -> int:
    """Converte uma data gregoriana para dias desde 1970-01-01."""
    return (dia - EPOCH).days


def z_para_data(z: int) -> dt.date:
    """Converte dias desde 1970-01-01 para `datetime.date`."""
    return EPOCH + dt.timedelta(days=z)


def pascoa_gregoriana(ano: int) -> dt.date:
    """Calcula o Domingo de Páscoa gregoriano (Meeus-Jones-Butcher) para `1583 <= ano <= 4099`."""
    if not (1583 <= ano <= 4099):
        raise ValueError(f"ano fora da faixa gregoriana suportada (1583..=4099): {ano}")
    ciclo_metonico = ano % 19
    seculo = ano // 100
    ano_seculo = ano % 100
    seculo_div4 = seculo // 4
    seculo_mod4 = seculo % 4
    correcao_f = (seculo + 8) // 25
    correcao_g = (seculo - correcao_f + 1) // 3
    epacta = (19 * ciclo_metonico + seculo - seculo_div4 - correcao_g + 15) % 30
    ano_div4 = ano_seculo // 4
    ano_mod4 = ano_seculo % 4
    resto_semana = (32 + 2 * seculo_mod4 + 2 * ano_div4 - epacta - ano_mod4) % 7
    ajuste_m = (ciclo_metonico + 11 * epacta + 22 * resto_semana) // 451
    soma_n = epacta + resto_semana - 7 * ajuste_m + 114
    mes = soma_n // 31
    dia = (soma_n % 31) + 1
    return dt.date(ano, mes, dia)


def _md_le(m1: int, d1: int, m2: int, d2: int) -> bool:
    return m1 < m2 or (m1 == m2 and d1 <= d2)


def _intervalo_anual_contem(
    inicio_mes: int,
    inicio_dia: int,
    fim_mes: int,
    fim_dia: int,
    mes: int,
    dia: int,
) -> bool:
    if _md_le(inicio_mes, inicio_dia, fim_mes, fim_dia):
        return _md_le(inicio_mes, inicio_dia, mes, dia) and _md_le(mes, dia, fim_mes, fim_dia)
    return _md_le(inicio_mes, inicio_dia, mes, dia) or _md_le(mes, dia, fim_mes, fim_dia)


def _regra_aplica_em(regra: dict[str, Any], dia: dt.date) -> bool:
    tipo = regra["tipo"]
    if tipo == "data_fixa":
        return dia.month == regra["mes"] and dia.day == regra["dia"]
    if tipo == "data_unica":
        return dia == dt.date.fromisoformat(regra["data"])
    if tipo == "movel_pascoa":
        pascoa = pascoa_gregoriana(dia.year)
        alvo = pascoa + dt.timedelta(days=int(regra["deslocamento_dias"]))
        return dia == alvo
    if tipo == "movel_pascoa_intervalo":
        pascoa = pascoa_gregoriana(dia.year)
        ini = pascoa + dt.timedelta(days=int(regra["deslocamento_inicio"]))
        fim = pascoa + dt.timedelta(days=int(regra["deslocamento_fim"]))
        return ini <= dia <= fim
    if tipo == "intervalo_anual":
        return _intervalo_anual_contem(
            int(regra["inicio_mes"]),
            int(regra["inicio_dia"]),
            int(regra["fim_mes"]),
            int(regra["fim_dia"]),
            dia.month,
            dia.day,
        )
    raise ValueError(f"tipo de regra desconhecido: {tipo!r}")


def _abrangencia_casa(abrangencia: dict[str, Any], filtro: dict[str, Any]) -> bool:
    escopo = abrangencia["escopo"]
    codigo = abrangencia["codigo"]
    if escopo == "nacional":
        return bool(filtro.get("incluir_nacional", True))
    if escopo == "uf":
        return codigo in filtro.get("ufs", [])
    if escopo == "municipio_ibge":
        return codigo in filtro.get("municipios_ibge", [])
    if escopo == "tribunal":
        return codigo in filtro.get("tribunais", [])
    if escopo == "orgao_comarca":
        return codigo in filtro.get("orgaos_comarcas", [])
    raise ValueError(f"escopo desconhecido: {escopo!r}")


def normas_nao_uteis_em(
    dia: dt.date,
    registros: list[dict[str, Any]],
    filtro: dict[str, Any],
) -> list[str]:
    """Retorna os IDs das normas vigentes e aplicáveis em `dia` segundo `filtro`."""
    ids: list[str] = []
    for reg in registros:
        vig_de = dt.date.fromisoformat(reg["vigente_de"])
        vig_ate_str = reg.get("vigente_ate")
        vig_ate = dt.date.fromisoformat(vig_ate_str) if vig_ate_str is not None else None
        if vig_de <= dia and (vig_ate is None or dia <= vig_ate):
            if _abrangencia_casa(reg["abrangencia"], filtro) and _regra_aplica_em(reg["regra"], dia):
                ids.append(reg["id"])
    return ids


def expandir_nao_uteis_janela(
    registros: list[dict[str, Any]],
    filtro: dict[str, Any],
    data_inicio: dt.date,
    data_fim: dt.date,
) -> dict[int, list[str]]:
    """Expande todos os dias `z` em `[data_inicio, data_fim]` com eventos normativos aplicáveis."""
    mapa: dict[int, list[str]] = {}
    cursor = data_inicio
    while cursor <= data_fim:
        ids = normas_nao_uteis_em(cursor, registros, filtro)
        if ids:
            mapa[data_para_z(cursor)] = ids
        cursor += dt.timedelta(days=1)
    return mapa


def _filtro_de_vetor(vetor: dict[str, Any]) -> dict[str, Any]:
    return {
        "incluir_nacional": bool(vetor.get("incluir_nacional", True)),
        "tribunais": list(vetor.get("tribunais", [])),
        "ufs": list(vetor.get("ufs", [])),
        "municipios_ibge": list(vetor.get("municipios_ibge", [])),
        "orgaos_comarcas": list(vetor.get("orgaos_comarcas", [])),
    }


def _localizar_lake() -> str:
    encontrado = shutil.which("lake")
    if encontrado:
        return encontrado
    elan_lake = Path.home() / ".elan/bin/lake"
    if elan_lake.is_file():
        return str(elan_lake)
    raise FileNotFoundError("executável `lake` não encontrado no PATH nem em ~/.elan/bin/lake")


def executar_rust_lote(
    vetores: list[dict[str, Any]],
    calendario_path: Path,
    bin_rust: Path,
) -> list[dict[str, Any]]:
    """Executa `prazos lote` em Rust sobre a lista de vetores."""
    if not bin_rust.is_file():
        raise FileNotFoundError(
            f"binário Rust não encontrado em {bin_rust}; compile com `cargo build --release --locked` em scripts/formal/prazos"
        )
    linhas_in = []
    for v in vetores:
        filtro = _filtro_de_vetor(v)
        req = {
            "comeco": v["comeco"],
            "dias": v["dias"],
            "regime": v["regime"],
            **filtro,
        }
        linhas_in.append(json.dumps(req, ensure_ascii=False))
    payload = "\n".join(linhas_in) + ("\n" if linhas_in else "")
    proc = subprocess.run(
        [str(bin_rust), "lote", "--calendario", str(calendario_path)],
        input=payload,
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"falha ao executar {bin_rust} lote (código {proc.returncode}):\n{proc.stderr}"
        )
    linhas_out = [ln for ln in proc.stdout.splitlines() if ln.strip()]
    if len(linhas_out) != len(vetores):
        raise RuntimeError(
            f"prazos lote retornou {len(linhas_out)} linhas para {len(vetores)} vetores"
        )
    return [json.loads(ln) for ln in linhas_out]


def executar_lean_vetores(
    requisicoes_lean: list[tuple[int, int, str, int, list[int]]],
    lean_dir: Path,
) -> list[dict[str, str]]:
    """Executa `lake exe --quiet prazos_vetores` e converte os dias `z` para ISO."""
    lake = _localizar_lake()
    env = os.environ.copy()
    elan_bin = str(Path.home() / ".elan/bin")
    if elan_bin not in env.get("PATH", "").split(os.pathsep):
        env["PATH"] = f"{elan_bin}{os.pathsep}{env.get('PATH', '')}"

    linhas_in = []
    for comeco_z, dias, regime, janela, nao_uteis_z in requisicoes_lean:
        if nao_uteis_z:
            nu_str = ",".join(str(z) for z in sorted(set(nao_uteis_z)))
            linhas_in.append(f"{comeco_z} {dias} {regime} {janela} {nu_str}")
        else:
            linhas_in.append(f"{comeco_z} {dias} {regime} {janela}")
    payload = "\n".join(linhas_in) + ("\n" if linhas_in else "")

    proc = subprocess.run(
        [lake, "exe", "--quiet", "prazos_vetores"],
        cwd=lean_dir,
        env=env,
        input=payload,
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"falha ao executar `lake exe --quiet prazos_vetores` (código {proc.returncode}):\n{proc.stderr}"
        )
    linhas_out = [ln for ln in proc.stdout.splitlines() if ln.strip()]
    if len(linhas_out) != len(requisicoes_lean):
        raise RuntimeError(
            f"prazos_vetores retornou {len(linhas_out)} linhas para {len(requisicoes_lean)} requisições"
        )
    resultados: list[dict[str, str]] = []
    for ln in linhas_out:
        bruto = json.loads(ln)
        resultados.append(
            {
                "comeco_efetivo": z_para_data(int(bruto["comeco_efetivo"])).isoformat(),
                "inicio_contagem": z_para_data(int(bruto["inicio_contagem"])).isoformat(),
                "vencimento": z_para_data(int(bruto["vencimento"])).isoformat(),
            }
        )
    return resultados


def _eh_fim_de_semana(dia: dt.date) -> bool:
    return dia.weekday() in (5, 6)


def _extrair_motivos(motivos: list[dict[str, Any]]) -> tuple[bool, set[str]]:
    tem_fds = False
    normas: set[str] = set()
    for m in motivos:
        if m.get("motivo") == "fim_de_semana":
            tem_fds = True
        elif m.get("motivo") == "norma_calendario":
            normas.add(m["id"])
    return tem_fds, normas


def verificar_trilha_calendario(
    vetor: dict[str, Any],
    res_rust: dict[str, Any],
    registros: list[dict[str, Any]],
) -> tuple[list[str], set[str]]:
    """Confere 100% da trilha do Rust contra a expansão do calendário em Python.

    Retorna `(erros, ids_normas_puladas_ou_prorrogadas)`.
    """
    vid = vetor["id"]
    filtro = _filtro_de_vetor(vetor)
    erros: list[str] = []
    ids_puladas: set[str] = set()

    for passo in res_rust.get("trilha", []):
        tipo = passo.get("passo")
        data_iso = passo.get("data")
        dia = dt.date.fromisoformat(data_iso)
        py_fds = _eh_fim_de_semana(dia)
        py_normas = set(normas_nao_uteis_em(dia, registros, filtro))

        if tipo in ("prorrogacao_comeco", "pulado", "prorrogacao_vencimento"):
            rust_fds, rust_normas = _extrair_motivos(passo.get("motivos", []))
            if rust_fds != py_fds or rust_normas != py_normas:
                erros.append(
                    f"{vid}: divergência de calendário em {data_iso} ({tipo}): "
                    f"Rust=(fds={rust_fds}, normas={sorted(rust_normas)}) vs "
                    f"Python=(fds={py_fds}, normas={sorted(py_normas)})"
                )
            if not py_fds and not py_normas:
                erros.append(f"{vid}: passo {tipo} em {data_iso}, mas Python considera dia útil")
            ids_puladas.update(rust_normas)
        elif tipo == "contado_util":
            if py_fds or py_normas:
                erros.append(
                    f"{vid}: contado_util em {data_iso}, mas Python considera não útil "
                    f"(fds={py_fds}, normas={sorted(py_normas)})"
                )
        elif tipo == "contado_corrido":
            rust_fds, rust_normas = _extrair_motivos(passo.get("motivos_nao_util", []))
            if rust_fds != py_fds or rust_normas != py_normas:
                erros.append(
                    f"{vid}: divergência de motivos em contado_corrido {data_iso}: "
                    f"Rust=(fds={rust_fds}, normas={sorted(rust_normas)}) vs "
                    f"Python=(fds={py_fds}, normas={sorted(py_normas)})"
                )
        else:
            erros.append(f"{vid}: tipo de passo desconhecido na trilha: {tipo!r}")

    # Confere extremos e intervalo entre comeco_efetivo e inicio_contagem (inclusive quando dias=0).
    for campo in ("comeco_efetivo", "inicio_contagem", "vencimento"):
        dia = dt.date.fromisoformat(res_rust[campo])
        py_normas = normas_nao_uteis_em(dia, registros, filtro)
        if _eh_fim_de_semana(dia) or py_normas:
            erros.append(
                f"{vid}: {campo}={dia.isoformat()} não é dia útil segundo Python "
                f"(fds={_eh_fim_de_semana(dia)}, normas={py_normas})"
            )

    ce = dt.date.fromisoformat(res_rust["comeco_efetivo"])
    ic = dt.date.fromisoformat(res_rust["inicio_contagem"])
    cursor = ce + dt.timedelta(days=1)
    while cursor < ic:
        py_normas = normas_nao_uteis_em(cursor, registros, filtro)
        if not _eh_fim_de_semana(cursor) and not py_normas:
            erros.append(
                f"{vid}: dia {cursor.isoformat()} entre comeco_efetivo ({ce}) e "
                f"inicio_contagem ({ic}) é útil em Python"
            )
        cursor += dt.timedelta(days=1)

    return erros, ids_puladas


def comparar_resultados_vetor(
    vetor: dict[str, Any],
    res_rust: dict[str, Any],
    res_lean: dict[str, str],
    ids_puladas_rust: set[str],
) -> list[str]:
    """Compara `esperado` (JSON), `res_rust` e `res_lean` em todos os campos obrigatórios."""
    vid = vetor["id"]
    esperado = vetor["esperado"]
    erros: list[str] = []

    for campo in ("comeco_efetivo", "inicio_contagem", "vencimento"):
        val_esp = esperado[campo]
        val_rust = res_rust[campo]
        val_lean = res_lean[campo]
        if not (val_esp == val_rust == val_lean):
            erros.append(
                f"{vid}: divergência em '{campo}': "
                f"esperado={val_esp}, rust={val_rust}, lean={val_lean}"
            )

    esperadas_normas = set(esperado.get("ids_normas_puladas", []))
    faltantes = sorted(esperadas_normas - ids_puladas_rust)
    if faltantes:
        erros.append(
            f"{vid}: ids_normas_puladas esperadas ausentes na trilha Rust: {faltantes} "
            f"(obtidas: {sorted(ids_puladas_rust)})"
        )

    return erros


def conferir_vetores(
    *,
    calendario_path: Path = DEFAULT_CALENDARIO,
    vetores_path: Path = DEFAULT_VETORES,
    bin_rust: Path = DEFAULT_BIN_RUST,
    lean_dir: Path = DEFAULT_LEAN_DIR,
    janela: int = JANELA_PADRAO,
) -> tuple[int, list[str]]:
    """Executa a conferência cruzada completa entre JSON de vetores, Rust e Lean."""
    cal_doc = json.loads(calendario_path.read_text(encoding="utf-8"))
    registros: list[dict[str, Any]] = cal_doc["registros"]
    vet_doc = json.loads(vetores_path.read_text(encoding="utf-8"))
    vetores: list[dict[str, Any]] = vet_doc["vetores"]

    res_rust_lista = executar_rust_lote(vetores, calendario_path, bin_rust)

    requisicoes_lean: list[tuple[int, int, str, int, list[int]]] = []
    for v, res_rust in zip(vetores, res_rust_lista):
        filtro = _filtro_de_vetor(v)
        d_comeco = dt.date.fromisoformat(v["comeco"])
        d_max = max(
            dt.date.fromisoformat(res_rust["vencimento"]),
            dt.date.fromisoformat(res_rust["inicio_contagem"]),
            dt.date.fromisoformat(v["esperado"]["vencimento"]),
        ) + dt.timedelta(days=janela + 8)
        d_min = d_comeco - dt.timedelta(days=2)
        mapa = expandir_nao_uteis_janela(registros, filtro, d_min, d_max)
        requisicoes_lean.append(
            (data_para_z(d_comeco), int(v["dias"]), v["regime"], janela, sorted(mapa.keys()))
        )

    res_lean_lista = executar_lean_vetores(requisicoes_lean, lean_dir)

    erros: list[str] = []
    for v, res_rust, res_lean in zip(vetores, res_rust_lista, res_lean_lista):
        erros_trilha, ids_puladas = verificar_trilha_calendario(v, res_rust, registros)
        erros.extend(erros_trilha)
        erros.extend(comparar_resultados_vetor(v, res_rust, res_lean, ids_puladas))

    return len(vetores), erros


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Conferência cruzada entre motor Rust (`prazos`) e modelo Lean 4 (`Formal.Prazos`)."
    )
    parser.add_argument(
        "--conferir",
        action="store_true",
        help="Executa a conferência cruzada e sai com código 0 se tudo bater ou 1 se houver divergência.",
    )
    parser.add_argument("--calendario", type=Path, default=DEFAULT_CALENDARIO)
    parser.add_argument("--vetores", type=Path, default=DEFAULT_VETORES)
    parser.add_argument("--bin-rust", type=Path, default=DEFAULT_BIN_RUST)
    parser.add_argument("--lean-dir", type=Path, default=DEFAULT_LEAN_DIR)
    parser.add_argument("--janela", type=int, default=JANELA_PADRAO)
    args = parser.parse_args(argv)

    if not args.conferir:
        parser.print_help()
        return 2

    try:
        total, erros = conferir_vetores(
            calendario_path=args.calendario,
            vetores_path=args.vetores,
            bin_rust=args.bin_rust,
            lean_dir=args.lean_dir,
            janela=args.janela,
        )
    except (OSError, ValueError, RuntimeError, json.JSONDecodeError) as exc:
        print(f"erro na conferência cruzada Rust × Lean: {exc}", file=sys.stderr)
        return 1

    if erros:
        for err in erros:
            print(err, file=sys.stderr)
        return 1

    print(f"prazos Rust × Lean: ok ({total} vetores conferidos, 0 divergências)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
