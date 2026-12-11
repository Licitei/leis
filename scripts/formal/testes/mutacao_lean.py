#!/usr/bin/env python3
"""Teste de mutação determinístico sobre constantes numéricas das regras em Lean.

Gera exatamente 1 mutante por constante numérica relevante de regra (ano, alíquota,
limite, prazo ou fator) em:
  - Formal/Lindb.lean
  - Formal/DispensaMEEPP.lean
  - Formal/Parametros14133.lean
  - Formal/ReformaTributaria.lean

Cada mutante é avaliado em cópia temporária isolada sob `$TMPDIR` (quando fora de `/tmp`)
ou `~/.cache/ci-tmp/mutacao-lean` — nunca em `/tmp`. Para cada mutante:
  1. Aplica a mutação determinística na cópia isolada.
  2. Executa `lake build` no módulo mutado e no fecho de módulos dependentes.
  3. Se o `lake build` passar e o módulo afetar `cenarios`, executa `lake exe --quiet cenarios`
     e compara a saída com `results/cenarios-reforma.json`.
  4. Classifica o mutante como `morto_build`, `morto_cenarios` ou `sobrevivente`
     (sem ocultar nem filtrar sobreviventes).

Uso:
  python3 scripts/formal/testes/mutacao_lean.py --listar
  python3 scripts/formal/testes/mutacao_lean.py --jobs 4
  python3 scripts/formal/testes/mutacao_lean.py --modulo Lindb.lean
  python3 scripts/formal/testes/mutacao_lean.py --jobs 4 --json ~/.cache/ci-tmp/mutacao-lean-report.json
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import uuid

REPO = Path(__file__).resolve().parents[3]
LEAN_DIR = REPO / "scripts/formal/lean"
FORMAL_DIR = LEAN_DIR / "Formal"
CENARIOS_JSON = REPO / "results/cenarios-reforma.json"

MODULOS_ALVO = (
    "Lindb.lean",
    "DispensaMEEPP.lean",
    "Parametros14133.lean",
    "ReformaTributaria.lean",
)

# Fecho de targets Lean que dependem de cada módulo mutado.
DEPENDENTES_BUILD: dict[str, tuple[str, ...]] = {
    "Lindb.lean": ("Formal.Lindb", "Formal.Habitacao"),
    "DispensaMEEPP.lean": ("Formal.DispensaMEEPP", "Formal.Habitacao"),
    "Parametros14133.lean": ("Formal.Parametros14133", "Formal.DispensaMEEPP", "Formal.Habitacao"),
    "ReformaTributaria.lean": ("Formal.ReformaTributaria", "Formal.CenariosReforma", "Formal.Habitacao"),
}

AFETA_CENARIOS = frozenset({"ReformaTributaria.lean"})


@dataclass(frozen=True)
class Mutante:
    id: str
    modulo: str
    categoria: str
    linha: int
    descricao: str
    original: str
    mutado: str
    inicio_char: int
    fim_char: int


@dataclass(frozen=True)
class ResultadoMutante:
    id: str
    modulo: str
    categoria: str
    linha: int
    descricao: str
    original: str
    mutado: str
    status: str  # "morto_build" | "morto_cenarios" | "sobrevivente"
    duracao_s: float
    detalhe: str


def diretorio_temporario_base() -> Path:
    """Retorna diretório base sob $TMPDIR (se fora de /tmp) ou ~/.cache/ci-tmp/mutacao-lean."""
    tmp_path = Path("/tmp").resolve()
    env_tmp = os.environ.get("TMPDIR", "").strip()
    if env_tmp:
        candidato = Path(env_tmp).expanduser().resolve()
        if candidato != tmp_path and not candidato.is_relative_to(tmp_path):
            base = candidato / "mutacao-lean"
            base.mkdir(parents=True, exist_ok=True)
            return base
    base = (Path.home() / ".cache" / "ci-tmp" / "mutacao-lean").resolve()
    if base == tmp_path or base.is_relative_to(tmp_path):
        raise RuntimeError(f"diretório temporário proibido sob /tmp: {base}")
    base.mkdir(parents=True, exist_ok=True)
    return base


def numero_linha(texto: str, offset: int) -> int:
    return texto.count("\n", 0, offset) + 1


def localizar_lake() -> str:
    encontrado = shutil.which("lake")
    if encontrado:
        return encontrado
    elan_lake = Path.home() / ".elan/bin/lake"
    if elan_lake.is_file():
        return str(elan_lake)
    raise RuntimeError("executável `lake` não encontrado no PATH nem em ~/.elan/bin/lake")


def env_com_elan() -> dict[str, str]:
    env = os.environ.copy()
    elan_bin = str(Path.home() / ".elan/bin")
    if elan_bin not in env.get("PATH", "").split(os.pathsep):
        env["PATH"] = f"{elan_bin}{os.pathsep}{env.get('PATH', '')}"
    return env


def _mut_match(
    texto: str,
    modulo: str,
    mut_id: str,
    categoria: str,
    descricao: str,
    padrao: str,
    grupo: int,
    novo_valor: str,
) -> Mutante:
    matches = list(re.finditer(padrao, texto, re.S))
    if len(matches) != 1:
        raise RuntimeError(
            f"{modulo}: padrão para mutante `{mut_id}` encontrou {len(matches)} ocorrência(s), esperado 1"
        )
    m = matches[0]
    ini, fim = m.span(grupo)
    orig = m.group(grupo)
    if orig == novo_valor:
        raise RuntimeError(f"{modulo}: mutante `{mut_id}` não altera valor ({orig!r})")
    return Mutante(
        id=mut_id,
        modulo=modulo,
        categoria=categoria,
        linha=numero_linha(texto, ini),
        descricao=descricao,
        original=orig,
        mutado=novo_valor,
        inicio_char=ini,
        fim_char=fim,
    )


def extrair_mutantes_lindb(texto: str) -> list[Mutante]:
    mod = "Lindb.lean"
    return [
        _mut_match(
            texto, mod, "lindb-prazo-padrao-45", "prazo",
            "LINDB art. 1º, caput: prazo padrão de vacatio (45 -> 44 dias)",
            r"def prazoPadraoLindb : Int := (\d+)", 1, "44",
        ),
        _mut_match(
            texto, mod, "lindb-ultimo-dia-vacatio-sub-1", "prazo",
            "LC 95 art. 8º, § 1º: deslocamento de ultimoDiaVacatio (- 1 -> - 2)",
            r"def ultimoDiaVacatio \(publicacao prazoDias : Int\) : Int :=\s*publicacao \+ prazoDias - (\d+)",
            1, "2",
        ),
        _mut_match(
            texto, mod, "lindb-inicio-vigencia-soma-1", "prazo",
            "LC 95 art. 8º, § 1º: dia subsequente em inicioVigenciaVacatio (+ 1 -> + 2)",
            r"def inicioVigenciaVacatio \(publicacao prazoDias : Int\) : Int :=\s*ultimoDiaVacatio publicacao prazoDias \+ (\d+)",
            1, "2",
        ),
        _mut_match(
            texto, mod, "lindb-exterior-3-meses", "prazo",
            "LINDB art. 1º, § 1º: prazo no exterior (3 -> 4 meses)",
            r"def inicioVigenciaExterior \(a m d : Int\) : Int × Int × Int :=\s*somarMesesLei810 a m d (\d+)",
            1, "4",
        ),
    ]


def extrair_mutantes_dispensa(texto: str) -> list[Mutante]:
    mod = "DispensaMEEPP.lean"
    return [
        _mut_match(
            texto, mod, "dispensa-consorcio-fator-2", "limite",
            "Lei 14.133 art. 75, § 2º: dobra do teto para consórcio/agência (2 -> 3)",
            r"\| \.consorcioOuAgenciaExecutiva => (\d+) \* base", 1, "3",
        ),
        _mut_match(
            texto, mod, "dispensa-art4-plurianual-limiar-12", "prazo",
            "Lei 14.133 art. 4º, § 3º: limiar plurianual em meses (> 12 -> > 13)",
            r"if prazoMeses > (\d+) then \(valorTotalCentavos \* 12\) / prazoMeses", 1, "13",
        ),
        _mut_match(
            texto, mod, "dispensa-art4-plurianual-fator-12", "prazo",
            "Lei 14.133 art. 4º, § 3º: fator de anualização (* 12 -> * 11)",
            r"if prazoMeses > 12 then \(valorTotalCentavos \* (\d+)\) / prazoMeses", 1, "11",
        ),
        _mut_match(
            texto, mod, "dispensa-empate-pregao-num-20", "aliquota",
            "LC 123 art. 44, § 2º: margem de 5% no pregão (20 -> 19)",
            r"\| \.pregao => (\d+) \* propostaMEEPPCentavos ≤ 21 \* melhorPropostaCentavos", 1, "19",
        ),
        _mut_match(
            texto, mod, "dispensa-empate-pregao-den-21", "aliquota",
            "LC 123 art. 44, § 2º: margem de 5% no pregão (21 -> 22)",
            r"\| \.pregao => 20 \* propostaMEEPPCentavos ≤ (\d+) \* melhorPropostaCentavos", 1, "22",
        ),
        _mut_match(
            texto, mod, "dispensa-empate-outras-num-10", "aliquota",
            "LC 123 art. 44, § 1º: margem de 10% nas demais modalidades (10 -> 9)",
            r"\| \.outrasModalidades => (\d+) \* propostaMEEPPCentavos ≤ 11 \* melhorPropostaCentavos", 1, "9",
        ),
        _mut_match(
            texto, mod, "dispensa-empate-outras-den-11", "aliquota",
            "LC 123 art. 44, § 1º: margem de 10% nas demais modalidades (11 -> 12)",
            r"\| \.outrasModalidades => 10 \* propostaMEEPPCentavos ≤ (\d+) \* melhorPropostaCentavos", 1, "12",
        ),
        _mut_match(
            texto, mod, "dispensa-revogacao-lei8666-ano-2023", "ano",
            "Data de revogação da Lei 8.666/1993 em dataRevogacaoLei8666 (2023 -> 2024)",
            r"def dataRevogacaoLei8666 : Int :=\s*diasNucleo (\d+) 12 30", 1, "2024",
        ),
    ]


def extrair_mutantes_parametros(texto: str) -> list[Mutante]:
    mod = "Parametros14133.lean"
    mutantes: list[Mutante] = []

    # 1. Todos os campos numéricos das 6 tabelas do art. 182
    for bloco in re.finditer(
        r"def (tabela\w+) : TabelaValoresArt182 := \{(.*?)\}",
        texto,
        re.S,
    ):
        nome_tabela = bloco.group(1)
        corpo_ini = bloco.start(2)
        for campo in re.finditer(r"(\w+)\s*:=\s*(?:some\s+)?(\d+)", bloco.group(2)):
            nome_campo = campo.group(1)
            val_orig = campo.group(2)
            val_mut = str(int(val_orig) + 1)
            ini = corpo_ini + campo.start(2)
            fim = corpo_ini + campo.end(2)
            mutantes.append(
                Mutante(
                    id=f"param-{nome_tabela}-{nome_campo}",
                    modulo=mod,
                    categoria="limite",
                    linha=numero_linha(texto, ini),
                    descricao=f"{nome_tabela}.{nome_campo} ({val_orig} -> {val_mut})",
                    original=val_orig,
                    mutado=val_mut,
                    inicio_char=ini,
                    fim_char=fim,
                )
            )

    # 2. Anos de efeitosInicio e vigenciaFim em versoesArt182
    m_v182 = re.search(
        r"def versoesArt182 : List \(VersaoParametro TabelaValoresArt182\) := \[(.*?)\n\]",
        texto,
        re.S,
    )
    if not m_v182:
        raise RuntimeError("Parametros14133.lean: versoesArt182 não encontrado")
    v182_ini = m_v182.start(1)
    for item in re.finditer(r"\{(.*?)\}", m_v182.group(1), re.S):
        item_ini = v182_ini + item.start(1)
        item_txt = item.group(1)
        m_ato = re.search(r'atoId := "([^"]+)"', item_txt)
        if not m_ato:
            continue
        ato_id = m_ato.group(1)
        for campo_data in ("efeitosInicio", "vigenciaFim"):
            m_d = re.search(rf"{campo_data} := (?:some \()?diasNucleo (\d+) (\d+) (\d+)", item_txt)
            if m_d:
                ano_orig = m_d.group(1)
                ano_mut = str(int(ano_orig) + 1)
                ini = item_ini + m_d.start(1)
                fim = item_ini + m_d.end(1)
                mutantes.append(
                    Mutante(
                        id=f"param-versoesArt182-{ato_id}-{campo_data}",
                        modulo=mod,
                        categoria="ano",
                        linha=numero_linha(texto, ini),
                        descricao=f"versoesArt182[{ato_id}].{campo_data} ano ({ano_orig} -> {ano_mut})",
                        original=ano_orig,
                        mutado=ano_mut,
                        inicio_char=ini,
                        fim_char=fim,
                    )
                )

    # 3. Tetos ME e EPP (LC 123 art. 3º)
    mutantes.append(
        _mut_match(
            texto, mod, "param-teto-receita-me", "limite",
            "LC 123 art. 3º, I: tetoReceitaMECentavos (36000000 -> 36000001)",
            r"def tetoReceitaMECentavos : Nat := (\d+)", 1, "36000001",
        )
    )
    mutantes.append(
        _mut_match(
            texto, mod, "param-teto-receita-epp", "limite",
            "LC 123 art. 3º, II: tetoReceitaEPPCentavos (480000000 -> 480000001)",
            r"def tetoReceitaEPPCentavos : Nat := (\d+)", 1, "480000001",
        )
    )

    # 4. versoesTetoReceitaMEI e versoesRegimeLC48I
    for lista_nome in ("versoesTetoReceitaMEI", "versoesRegimeLC48I"):
        m_lista = re.search(rf"def {lista_nome} : List .*? := \[(.*?)\n\]", texto, re.S)
        if not m_lista:
            raise RuntimeError(f"Parametros14133.lean: {lista_nome} não encontrado")
        lista_ini = m_lista.start(1)
        for item in re.finditer(r"\{(.*?)\}", m_lista.group(1), re.S):
            item_ini = lista_ini + item.start(1)
            item_txt = item.group(1)
            m_ato = re.search(r'atoId := "([^"]+)"', item_txt)
            if not m_ato:
                continue
            ato_id = m_ato.group(1)
            for campo_data in ("efeitosInicio", "vigenciaFim"):
                m_d = re.search(rf"{campo_data} := (?:some \()?diasNucleo (\d+) (\d+) (\d+)", item_txt)
                if m_d:
                    ano_orig = m_d.group(1)
                    ano_mut = str(int(ano_orig) + 1)
                    ini = item_ini + m_d.start(1)
                    fim = item_ini + m_d.end(1)
                    mutantes.append(
                        Mutante(
                            id=f"param-{lista_nome}-{ato_id}-{campo_data}",
                            modulo=mod,
                            categoria="ano",
                            linha=numero_linha(texto, ini),
                            descricao=f"{lista_nome}[{ato_id}].{campo_data} ano ({ano_orig} -> {ano_mut})",
                            original=ano_orig,
                            mutado=ano_mut,
                            inicio_char=ini,
                            fim_char=fim,
                        )
                    )
            m_val = re.search(r"valor := (?:\.fixoCentavos )?(\d+)", item_txt)
            if m_val:
                val_orig = m_val.group(1)
                val_mut = str(int(val_orig) + 1)
                ini = item_ini + m_val.start(1)
                fim = item_ini + m_val.end(1)
                mutantes.append(
                    Mutante(
                        id=f"param-{lista_nome}-{ato_id}-valor",
                        modulo=mod,
                        categoria="limite",
                        linha=numero_linha(texto, ini),
                        descricao=f"{lista_nome}[{ato_id}].valor ({val_orig} -> {val_mut})",
                        original=val_orig,
                        mutado=val_mut,
                        inicio_char=ini,
                        fim_char=fim,
                    )
                )

    return mutantes


def extrair_mutantes_reforma(texto: str) -> list[Mutante]:
    mod = "ReformaTributaria.lean"
    mutantes: list[Mutante] = []

    # 1. 10 regras de transição em regrasTransicaoCond (anos e alíquotas)
    m_rc = re.search(
        r"def regrasTransicaoCond : List \(RegraCond FatoTransicao Aliquota\) := \[(.*?)\n\]",
        texto,
        re.S,
    )
    if not m_rc:
        raise RuntimeError("ReformaTributaria.lean: regrasTransicaoCond não encontrado")
    rc_ini = m_rc.start(1)
    padrao_regra = re.compile(
        r'regraTransicao "([^"]+)"\s*⟨"federal/[^"]+", "[^"]+", \d+, \d+⟩\s*'
        r"\.(\w+) (\d+) (\d+) \(\.(fixa|referenciaMenos) (\d+)\)"
    )
    for m in padrao_regra.finditer(m_rc.group(1)):
        rid = m.group(1)
        a0, a1, aliq = m.group(3), m.group(4), m.group(6)
        ini_a0, fim_a0 = rc_ini + m.start(3), rc_ini + m.end(3)
        mutantes.append(
            Mutante(
                id=f"reforma-{rid}-ano-ini",
                modulo=mod,
                categoria="ano",
                linha=numero_linha(texto, ini_a0),
                descricao=f"{rid}: ano inicial ({a0} -> {int(a0) + 1})",
                original=a0,
                mutado=str(int(a0) + 1),
                inicio_char=ini_a0,
                fim_char=fim_a0,
            )
        )
        if a1 != a0:
            ini_a1, fim_a1 = rc_ini + m.start(4), rc_ini + m.end(4)
            mutantes.append(
                Mutante(
                    id=f"reforma-{rid}-ano-fim",
                    modulo=mod,
                    categoria="ano",
                    linha=numero_linha(texto, ini_a1),
                    descricao=f"{rid}: ano final ({a1} -> {int(a1) + 1})",
                    original=a1,
                    mutado=str(int(a1) + 1),
                    inicio_char=ini_a1,
                    fim_char=fim_a1,
                )
            )
        ini_al, fim_al = rc_ini + m.start(6), rc_ini + m.end(6)
        mutantes.append(
            Mutante(
                id=f"reforma-{rid}-aliquota",
                modulo=mod,
                categoria="aliquota",
                linha=numero_linha(texto, ini_al),
                descricao=f"{rid}: alíquota em centésimos ({aliq} -> {int(aliq) + 1})",
                original=aliq,
                mutado=str(int(aliq) + 1),
                inicio_char=ini_al,
                fim_char=fim_al,
            )
        )

    # 2. Tabelas de redução gradual ICMS/ISS (2029–2032)
    for nome_tab, rotulo_val in (
        ("tabelaADCT128", "decimos"),
        ("tabelaLC87Art31A", "reducao-pct"),
        ("tabelaLC116Art8B", "reducao-pct"),
    ):
        m_tab = re.search(rf"def {nome_tab} : List \(Int × Nat × Nat\) :=\s*\[(.*?)\]", texto, re.S)
        if not m_tab:
            raise RuntimeError(f"ReformaTributaria.lean: {nome_tab} não encontrada")
        tab_ini = m_tab.start(1)
        for m in re.finditer(r"\((\d+), (\d+), (\d+)\)", m_tab.group(1)):
            ano, val = m.group(1), m.group(2)
            ini_a, fim_a = tab_ini + m.start(1), tab_ini + m.end(1)
            ini_v, fim_v = tab_ini + m.start(2), tab_ini + m.end(2)
            mutantes.append(
                Mutante(
                    id=f"reforma-{nome_tab}-{ano}-ano",
                    modulo=mod,
                    categoria="ano",
                    linha=numero_linha(texto, ini_a),
                    descricao=f"{nome_tab}: ano ({ano} -> {int(ano) + 1})",
                    original=ano,
                    mutado=str(int(ano) + 1),
                    inicio_char=ini_a,
                    fim_char=fim_a,
                )
            )
            mutantes.append(
                Mutante(
                    id=f"reforma-{nome_tab}-{ano}-{rotulo_val}",
                    modulo=mod,
                    categoria="aliquota",
                    linha=numero_linha(texto, ini_v),
                    descricao=f"{nome_tab}[{ano}]: {rotulo_val} ({val} -> {int(val) + 1})",
                    original=val,
                    mutado=str(int(val) + 1),
                    inicio_char=ini_v,
                    fim_char=fim_v,
                )
            )

    # 3. fatorRemanescenteIcmsIss (anos e percentuais 2028..2033)
    m_fat = re.search(r"def fatorRemanescenteIcmsIss \(ano : Int\) : Nat :=(.*?)\n\n", texto, re.S)
    if not m_fat:
        raise RuntimeError("ReformaTributaria.lean: fatorRemanescenteIcmsIss não encontrado")
    fat_ini = m_fat.start(1)
    for m in re.finditer(r"ano (?:≤|==) (\d+) then (\d+)", m_fat.group(1)):
        ano, pct = m.group(1), m.group(2)
        ini_a, fim_a = fat_ini + m.start(1), fat_ini + m.end(1)
        ini_p, fim_p = fat_ini + m.start(2), fat_ini + m.end(2)
        mutantes.append(
            Mutante(
                id=f"reforma-fatorIcmsIss-{ano}-ano",
                modulo=mod,
                categoria="ano",
                linha=numero_linha(texto, ini_a),
                descricao=f"fatorRemanescenteIcmsIss: limite ano ({ano} -> {int(ano) + 1})",
                original=ano,
                mutado=str(int(ano) + 1),
                inicio_char=ini_a,
                fim_char=fim_a,
            )
        )
        mutantes.append(
            Mutante(
                id=f"reforma-fatorIcmsIss-{ano}-pct",
                modulo=mod,
                categoria="aliquota",
                linha=numero_linha(texto, ini_p),
                descricao=f"fatorRemanescenteIcmsIss[{ano}]: percentual ({pct} -> {int(pct) - 1})",
                original=pct,
                mutado=str(int(pct) - 1),
                inicio_char=ini_p,
                fim_char=fim_p,
            )
        )
    m_else = re.search(r"else (\d+)", m_fat.group(1))
    if not m_else:
        raise RuntimeError("ReformaTributaria.lean: ramo else de fatorRemanescenteIcmsIss não encontrado")
    ini_e, fim_e = fat_ini + m_else.start(1), fat_ini + m_else.end(1)
    mutantes.append(
        Mutante(
            id="reforma-fatorIcmsIss-2033-extincao-pct",
            modulo=mod,
            categoria="aliquota",
            linha=numero_linha(texto, ini_e),
            descricao="fatorRemanescenteIcmsIss[>=2033]: extinção (0 -> 1)",
            original="0",
            mutado="1",
            inicio_char=ini_e,
            fim_char=fim_e,
        )
    )

    # 4. Marcos cronológicos (EC 132, LC 214, LC 227, 2025..2033)
    marcos_defs = [
        ("reforma-marco-ec132-dou-ano", "ano", "dataEC132DOU ano (2023 -> 2024)",
         r"def dataEC132DOU : Int := diasNucleo (\d+) 12 21", "2024"),
        ("reforma-marco-inicio-2025", "ano", "dataInicio2025 ano (2025 -> 2024)",
         r"def dataInicio2025 : Int := diasNucleo (\d+) 1 1", "2024"),
        ("reforma-marco-lc214-pub-dia", "prazo", "dataLC214Pub dia (16 -> 17)",
         r"def dataLC214Pub : Int := diasNucleo 2025 1 (\d+)", "17"),
        ("reforma-marco-lc214-art544-incI-meses", "prazo", "dataLC214Art544IncI quarto mês (4 -> 5)",
         r"primeiroDiaMesSubsequente 2025 1 (\d+)", "5"),
        ("reforma-marco-inicio-2026", "ano", "dataInicio2026 ano (2026 -> 2027)",
         r"def dataInicio2026 : Int := diasNucleo (\d+) 1 1", "2027"),
        ("reforma-marco-lc227-dou-dia", "prazo", "dataLC227DOU dia (14 -> 15)",
         r"def dataLC227DOU : Int := diasNucleo 2026 1 (\d+)", "15"),
        ("reforma-marco-inicio-2027", "ano", "dataInicio2027 ano (2027 -> 2028)",
         r"def dataInicio2027 : Int := diasNucleo (\d+) 1 1", "2028"),
        ("reforma-marco-inicio-2029", "ano", "dataInicio2029 ano (2029 -> 2030)",
         r"def dataInicio2029 : Int := diasNucleo (\d+) 1 1", "2030"),
        ("reforma-marco-inicio-2033", "ano", "dataInicio2033 ano (2033 -> 2034)",
         r"def dataInicio2033 : Int := diasNucleo (\d+) 1 1", "2034"),
    ]
    for mid, cat, desc, pad, novo in marcos_defs:
        mutantes.append(_mut_match(texto, mod, mid, cat, desc, pad, 1, novo))

    return mutantes


def coletar_mutantes(modulos: tuple[str, ...] = MODULOS_ALVO) -> list[Mutante]:
    extratores = {
        "Lindb.lean": extrair_mutantes_lindb,
        "DispensaMEEPP.lean": extrair_mutantes_dispensa,
        "Parametros14133.lean": extrair_mutantes_parametros,
        "ReformaTributaria.lean": extrair_mutantes_reforma,
    }
    todos: list[Mutante] = []
    ids_vistos: set[str] = set()
    for mod in modulos:
        texto = (FORMAL_DIR / mod).read_text(encoding="utf-8")
        for mut in extratores[mod](texto):
            if mut.id in ids_vistos:
                raise RuntimeError(f"id de mutante duplicado: {mut.id}")
            ids_vistos.add(mut.id)
            todos.append(mut)
    return todos


def aplicar_mutante_texto(texto: str, mut: Mutante) -> str:
    atual = texto[mut.inicio_char : mut.fim_char]
    if atual != mut.original:
        raise RuntimeError(
            f"mutante {mut.id}: trecho esperado {mut.original!r}, encontrado {atual!r}"
        )
    return texto[: mut.inicio_char] + mut.mutado + texto[mut.fim_char :]


def preparar_copia_worker(destino: Path) -> None:
    """Copia scripts/formal/lean (incluindo .lake/build/lib e ir, sem os binários de 237 MB)."""
    if destino.exists():
        shutil.rmtree(destino)

    def ignorar(diretorio: str, nomes: list[str]) -> set[str]:
        rel = Path(diretorio).resolve().relative_to(LEAN_DIR.resolve())
        if rel == Path(".lake/build"):
            return {"bin"}
        return set()

    shutil.copytree(LEAN_DIR, destino, ignore=ignorar)


def resumir_erro(stdout: str, stderr: str) -> str:
    combinado = (stderr + "\n" + stdout).splitlines()
    for linha in combinado:
        if "error:" in linha:
            return linha.strip()[:220]
    for linha in reversed(combinado):
        if linha.strip():
            return linha.strip()[:220]
    return "build falhou sem mensagem"


def executar_lote_worker(
    worker_dir: Path,
    mutantes: list[Mutante],
    lake: str,
    env: dict[str, str],
    cenarios_esperado: str,
) -> list[ResultadoMutante]:
    preparar_copia_worker(worker_dir)
    originais = {
        mod: (FORMAL_DIR / mod).read_text(encoding="utf-8")
        for mod in MODULOS_ALVO
    }
    resultados: list[ResultadoMutante] = []

    for mut in mutantes:
        t0 = time.monotonic()
        alvo = worker_dir / "Formal" / mut.modulo
        orig_txt = originais[mut.modulo]
        mut_txt = aplicar_mutante_texto(orig_txt, mut)
        targets = DEPENDENTES_BUILD[mut.modulo]
        try:
            alvo.write_text(mut_txt, encoding="utf-8")
            proc = subprocess.run(
                [lake, "build", *targets],
                cwd=worker_dir,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            if proc.returncode != 0:
                status = "morto_build"
                detalhe = resumir_erro(proc.stdout, proc.stderr)
            elif mut.modulo in AFETA_CENARIOS:
                proc_cen = subprocess.run(
                    [lake, "exe", "--quiet", "cenarios"],
                    cwd=worker_dir,
                    env=env,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                if proc_cen.returncode != 0:
                    status = "morto_cenarios"
                    detalhe = resumir_erro(proc_cen.stdout, proc_cen.stderr)
                elif proc_cen.stdout != cenarios_esperado:
                    status = "morto_cenarios"
                    detalhe = "saída de `lake exe --quiet cenarios` divergiu de results/cenarios-reforma.json"
                else:
                    status = "sobrevivente"
                    detalhe = "passou `lake build` e `lake exe cenarios` sem divergência"
            else:
                status = "sobrevivente"
                detalhe = "passou `lake build` nos módulos dependentes (constante não travada por teorema Lean)"
        finally:
            alvo.write_text(orig_txt, encoding="utf-8")

        dur = round(time.monotonic() - t0, 2)
        resultados.append(
            ResultadoMutante(
                id=mut.id,
                modulo=mut.modulo,
                categoria=mut.categoria,
                linha=mut.linha,
                descricao=mut.descricao,
                original=mut.original,
                mutado=mut.mutado,
                status=status,
                duracao_s=dur,
                detalhe=detalhe,
            )
        )
    return resultados


def executar_mutacoes(
    mutantes: list[Mutante],
    jobs: int = 1,
    manter_tmp: bool = False,
) -> list[ResultadoMutante]:
    lake = localizar_lake()
    env = env_com_elan()
    cenarios_esperado = CENARIOS_JSON.read_text(encoding="utf-8")

    base_tmp = diretorio_temporario_base()
    run_dir = base_tmp / f"run-{os.getpid()}-{uuid.uuid4().hex[:8]}"
    run_dir.mkdir(parents=True, exist_ok=True)
    if run_dir.resolve().is_relative_to(Path("/tmp").resolve()):
        raise RuntimeError(f"diretório de execução proibido sob /tmp: {run_dir}")

    n_workers = max(1, min(jobs, len(mutantes))) if mutantes else 1
    lotes: list[list[Mutante]] = [[] for _ in range(n_workers)]
    for idx, mut in enumerate(mutantes):
        lotes[idx % n_workers].append(mut)

    resultados_por_id: dict[str, ResultadoMutante] = {}
    try:
        if n_workers == 1:
            for r in executar_lote_worker(run_dir / "w0", lotes[0], lake, env, cenarios_esperado):
                resultados_por_id[r.id] = r
        else:
            with ThreadPoolExecutor(max_workers=n_workers) as pool:
                futs = [
                    pool.submit(
                        executar_lote_worker,
                        run_dir / f"w{i}",
                        lote,
                        lake,
                        env,
                        cenarios_esperado,
                    )
                    for i, lote in enumerate(lotes)
                ]
                for fut in as_completed(futs):
                    for r in fut.result():
                        resultados_por_id[r.id] = r
    finally:
        if not manter_tmp:
            shutil.rmtree(run_dir, ignore_errors=True)

    return [resultados_por_id[m.id] for m in mutantes]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--modulo",
        action="append",
        choices=MODULOS_ALVO,
        help="restringe a um ou mais módulos (padrão: todos os 4)",
    )
    parser.add_argument(
        "--listar",
        action="store_true",
        help="apenas lista os mutantes determinísticos gerados, sem executar o Lean",
    )
    parser.add_argument(
        "--jobs",
        type=int,
        default=1,
        help="número de cópias isoladas em paralelo (padrão: 1)",
    )
    parser.add_argument(
        "--json",
        type=Path,
        default=None,
        help="grava relatório JSON completo neste caminho",
    )
    parser.add_argument(
        "--manter-tmp",
        action="store_true",
        help="não remove o diretório temporário ao final (para depuração)",
    )
    parser.add_argument(
        "--exigir-zero-sobreviventes",
        action="store_true",
        help="retorna código de saída 1 se houver qualquer mutante sobrevivente",
    )
    args = parser.parse_args(argv)

    modulos = tuple(args.modulo) if args.modulo else MODULOS_ALVO
    mutantes = coletar_mutantes(modulos)

    if args.listar:
        por_mod: dict[str, int] = {}
        for m in mutantes:
            por_mod[m.modulo] = por_mod.get(m.modulo, 0) + 1
            print(f"{m.id}\t{m.modulo}:L{m.linha}\t[{m.categoria}]\t{m.original} -> {m.mutado}\t{m.descricao}")
        print(f"\nTotal determinístico: {len(mutantes)} mutante(s) ({por_mod})")
        return 0

    t_inicio = time.monotonic()
    resultados = executar_mutacoes(mutantes, jobs=args.jobs, manter_tmp=args.manter_tmp)
    dur_total = round(time.monotonic() - t_inicio, 2)

    mortos_build = [r for r in resultados if r.status == "morto_build"]
    mortos_cen = [r for r in resultados if r.status == "morto_cenarios"]
    sobreviventes = [r for r in resultados if r.status == "sobrevivente"]
    total_mortos = len(mortos_build) + len(mortos_cen)

    for r in resultados:
        tag = "MORTO(build)" if r.status == "morto_build" else (
            "MORTO(cenarios)" if r.status == "morto_cenarios" else "SOBREVIVENTE"
        )
        print(f"[{tag}] {r.id} ({r.modulo}:L{r.linha}, {r.original}->{r.mutado}, {r.duracao_s}s): {r.detalhe}")

    print("\n=== RESUMO MUTAÇÃO LEAN ===")
    print(f"Total: {len(resultados)} | Mortos: {total_mortos} (build={len(mortos_build)}, cenarios={len(mortos_cen)}) | Sobreviventes: {len(sobreviventes)} | Tempo: {dur_total}s")
    for mod in modulos:
        rm = [r for r in resultados if r.modulo == mod]
        m_ok = sum(1 for r in rm if r.status != "sobrevivente")
        m_sob = sum(1 for r in rm if r.status == "sobrevivente")
        print(f"  - {mod}: {len(rm)} mutantes, {m_ok} mortos, {m_sob} sobreviventes")

    if sobreviventes:
        print("\nSobreviventes:")
        for r in sobreviventes:
            print(f"  - {r.id} ({r.modulo}:L{r.linha}): {r.descricao}")

    if args.json:
        relatorio = {
            "total": len(resultados),
            "mortos": total_mortos,
            "mortos_build": len(mortos_build),
            "mortos_cenarios": len(mortos_cen),
            "sobreviventes": len(sobreviventes),
            "duracao_total_s": dur_total,
            "resultados": [asdict(r) for r in resultados],
        }
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(relatorio, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if args.exigir_zero_sobreviventes and sobreviventes:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
