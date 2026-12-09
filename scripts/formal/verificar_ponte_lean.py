import re
import sys
from pathlib import Path


REPO = Path(__file__).resolve().parents[2]
LEAN_DIR = REPO / "scripts/formal/lean/Formal"


def formatar_reais(centavos: int) -> str:
    reais, cents = divmod(centavos, 100)
    inteiro = f"{reais:,}".replace(",", ".")
    return f"R$ {inteiro},{cents:02d}"


def ler_linhas(relpath: str) -> list[str]:
    alvo = REPO / relpath
    if not alvo.is_file():
        raise SystemExit(f"ponte quebrada: norma inexistente {relpath}")
    return alvo.read_text(encoding="utf-8").splitlines()


def trecho_span(relpath: str, ini: int, fim: int) -> str:
    linhas = ler_linhas(relpath)
    if ini < 1 or fim < ini or fim > len(linhas):
        raise SystemExit(f"ponte quebrada: span {relpath}:{ini}-{fim} fora do arquivo (1..{len(linhas)})")
    return "\n".join(linhas[ini - 1 : fim])


def checar_fontes_em_modulos() -> int:
    padrao_direto = re.compile(r'⟨"(federal/[^"]+)",\s*"([^"]+)",\s*(\d+),\s*(\d+)⟩')
    padrao_14133 = re.compile(r'clausulaRegraArt55\s+"([^"]+)"\s+"([^"]+)"\s+(\d+)\s+(\d+)\s+\.\w+\s+(\d+)')
    total = 0
    for nome in ("Parametros14133.lean", "Licitacoes.lean", "DispensaMEEPP.lean"):
        texto = (LEAN_DIR / nome).read_text(encoding="utf-8")
        for m in padrao_direto.finditer(texto):
            rel, disp, ini, fim = m.group(1), m.group(2), int(m.group(3)), int(m.group(4))
            span = trecho_span(rel, ini, fim)
            if not span.strip():
                raise SystemExit(f"{nome}: span vazio em {rel}:{ini}-{fim} ({disp})")
            total += 1
        for m in padrao_14133.finditer(texto):
            regra_id, disp, ini, fim, dias = m.group(1), m.group(2), int(m.group(3)), int(m.group(4)), int(m.group(5))
            span = trecho_span("federal/edicoes/br-federal-lei-2021-04-01-14133-consolidada.md", ini, fim)
            esperado = f"{dias} ("
            if esperado not in span or "dias úteis" not in span:
                raise SystemExit(
                    f"{nome}: {regra_id} ({disp}) espera '{esperado}... dias úteis' em L{ini}-{fim}, obtido: {span!r}"
                )
            total += 1
    return total


def extrair_tabelas_centavos() -> dict[str, dict[str, int]]:
    texto = (LEAN_DIR / "Parametros14133.lean").read_text(encoding="utf-8")
    blocos = re.finditer(
        r"def\s+(tabela\w+)\s*:\s*TabelaValoresArt182\s*:=\s*\{(.*?)\}",
        texto,
        re.S,
    )
    out: dict[str, dict[str, int]] = {}
    for b in blocos:
        nome = b.group(1)
        campos: dict[str, int] = {}
        for c in re.finditer(r"(\w+)\s*:=\s*(?:some\s+)?(\d+)", b.group(2)):
            campos[c.group(1)] = int(c.group(2))
        out[nome] = campos
    return out


def checar_valores_art182() -> int:
    tabelas = extrair_tabelas_centavos()
    fontes_tabelas = {
        "tabelaLei14133Original": {
            "grandeVultoArt6XXII": ("federal/edicoes/br-federal-lei-2021-04-01-14133-consolidada.md", 216, 216),
            "art37Par2": ("federal/edicoes/br-federal-lei-2021-04-01-14133-consolidada.md", 942, 942),
            "art70III": ("federal/edicoes/br-federal-lei-2021-04-01-14133-consolidada.md", 1512, 1512),
            "art75I": ("federal/edicoes/br-federal-lei-2021-04-01-14133-consolidada.md", 1622, 1622),
            "art75II": ("federal/edicoes/br-federal-lei-2021-04-01-14133-consolidada.md", 1624, 1624),
            "art75IVc": ("federal/edicoes/br-federal-lei-2021-04-01-14133-consolidada.md", 1638, 1638),
            "art75Par7": ("federal/edicoes/br-federal-lei-2021-04-01-14133-consolidada.md", 1712, 1712),
            "art95Par2": ("federal/edicoes/br-federal-lei-2021-04-01-14133-consolidada.md", 2206, 2206),
        },
        "tabelaDecreto10922": ("federal/br-federal-decreto-2021-12-30-10922.md", 45, 52),
        "tabelaDecreto11317": ("federal/br-federal-decreto-2022-12-29-11317.md", 47, 54),
        "tabelaDecreto11871": ("federal/br-federal-decreto-2023-12-29-11871.md", 47, 54),
        "tabelaDecreto12343": ("federal/br-federal-decreto-2024-12-30-12343.md", 47, 55),
        "tabelaDecreto12807": ("federal/br-federal-decreto-2025-12-29-12807.md", 49, 57),
    }
    conferidos = 0
    for nome, alvo in fontes_tabelas.items():
        if nome not in tabelas:
            raise SystemExit(f"tabela ausente em Parametros14133.lean: {nome}")
        for campo, centavos in tabelas[nome].items():
            reais = formatar_reais(centavos)
            if isinstance(alvo, dict):
                rel, ini, fim = alvo[campo]
            else:
                rel, ini, fim = alvo
            span = trecho_span(rel, ini, fim)
            if reais not in span:
                raise SystemExit(
                    f"divergência de ponte: {nome}.{campo} = {centavos} ({reais}) ausente em {rel}:{ini}-{fim}"
                )
            conferidos += 1
    return conferidos


def checar_constantes_lc123_lc238() -> int:
    texto = (LEAN_DIR / "Parametros14133.lean").read_text(encoding="utf-8")
    m_me = re.search(r"def tetoReceitaMECentavos : Nat := (\d+)", texto)
    m_epp = re.search(r"def tetoReceitaEPPCentavos : Nat := (\d+)", texto)
    if not m_me or not m_epp:
        raise SystemExit("tetos ME/EPP ausentes em Parametros14133.lean")
    ancoras = [
        ("federal/edicoes/br-federal-lei-complementar-2006-12-14-123-planalto.md", 164, 164, formatar_reais(int(m_me.group(1)))),
        ("federal/edicoes/br-federal-lei-complementar-2006-12-14-123-planalto.md", 168, 168, formatar_reais(int(m_epp.group(1)))),
        ("federal/edicoes/br-federal-lei-complementar-2006-12-14-123-planalto.md", 1096, 1096, formatar_reais(8100000)),
        ("federal/edicoes/br-federal-lei-complementar-2006-12-14-123-planalto.md", 1986, 1986, formatar_reais(8000000)),
        ("federal/edicoes/br-federal-lei-complementar-2006-12-14-123-planalto.md", 2016, 2016, "arts. 24 e 25 da Lei nº 8.666"),
        ("federal/br-federal-lei-complementar-2026-10-21-238.md", 56, 56, formatar_reais(14000000)),
        ("federal/br-federal-lei-complementar-2026-10-21-238.md", 116, 116, "art. 75, caput, inciso I"),
        ("federal/br-federal-lei-complementar-2026-10-21-238.md", 120, 120, "metade do definido no"),
        ("federal/br-federal-lei-complementar-2026-10-21-238.md", 136, 136, "1º de janeiro de 2028"),
        ("federal/br-federal-lei-complementar-2026-10-21-238.md", 138, 138, "1º de janeiro de 2027"),
        ("federal/edicoes/br-federal-lei-2021-04-01-14133-consolidada.md", 3272, 3272, "Lei nº 8.666"),
        ("federal/br-federal-decreto-2025-12-29-12807.md", 33, 33, "1º de janeiro de 2026"),
    ]
    for rel, ini, fim, esperado in ancoras:
        span = trecho_span(rel, ini, fim)
        if esperado not in span:
            raise SystemExit(f"divergência de ponte: '{esperado}' ausente em {rel}:{ini}-{fim}")
    return len(ancoras)


def main() -> None:
    fontes = checar_fontes_em_modulos()
    valores = checar_valores_art182()
    ancoras = checar_constantes_lc123_lc238()
    print(f"ponte texto -> Lean ok: {fontes} fontes, {valores} valores art. 182 e {ancoras} âncoras LC 123/LC 238 conferidos contra o acervo")


if __name__ == "__main__":
    main()
