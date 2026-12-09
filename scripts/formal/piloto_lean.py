import argparse
from collections import Counter
import json
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory


REPO = Path(__file__).resolve().parents[2]
EDICOES = [
    "federal/br-federal-lei-2021-04-01-14133.md",
    "federal/edicoes/br-federal-lei-2021-04-01-14133-consolidada.md",
    "federal/edicoes/br-federal-lei-complementar-2006-12-14-123-planalto.md",
    "federal/br-federal-constituicao-1988-10-05.md",
]
CONFIRMADOS = {
    "estaduais/AC/br-ac-norma-4167.md": [
        (0, 23, "art:10", None),
    ],
    "estaduais/BA/br-ba-norma-112434.md": [
        (2, 57, "art:1/inc:2", "art:1/par:unico/inc:2"),
    ],
    "estaduais/GO/br-go-norma-111980.md": [
        (16, 237, "art:8/par:1", None),
        (17, 257, "art:8/par:1", None),
    ],
    "estaduais/MG/br-mg-decreto-2014-12-15-46668.md": [
        (36, 535, "art:70/inc:2/ali:c", None),
        (37, 537, "art:70/inc:1/ali:b", None),
    ],
    "estaduais/PE/br-pe-norma-60965.md": [
        (50, 85, "art:3-A/inc:1/ali:c", None),
        (51, 89, "art:3/inc:2/ali:c", None),
    ],
    "federal/br-federal-lei-2023-06-14-14596.md": [
        (85, 239, "art:16/inc:1", "art:16/par:2/inc:1"),
    ],
    "municipais/5218805/br-municipal-5218805-norma-115923.md": [
        (117, 57, "art:30", None),
        (118, 279, "art:3/inc:9", None),
    ],
}
TIPOS = {"interna-inexistente", "interna-deslocada", "interna-revogada", "interna-vetada"}


def registros(path):
    with path.open(encoding="utf-8") as arquivo:
        return [json.loads(linha) for linha in arquivo]


def chave(r):
    return tuple(
        r.get(c) for c in (
            "path", "linha", "tipo", "origem", "alvo", "trecho", "quebra", "encontrado_em", "confianca"
        )
    )


def conferir_teoremas(saida, certificados):
    construtores = {
        "resolvida": "",
        "interna-inexistente": ".inexistente",
        "interna-revogada": ".revogada",
        "interna-vetada": ".vetada",
    }

    def construtor(r):
        if r["tipo"] != "interna-deslocada":
            return construtores[r["tipo"]]
        artigo, *subordinados = r["encontrado_em"].split("/")
        partes = ", ".join(
            f".{tipo} {json.dumps(rotulo, ensure_ascii=False)}"
            for tipo, rotulo in (parte.split(":", 1) for parte in subordinados)
        )
        return f'(.deslocada ⟨{r["segmento"]}, {json.dumps(artigo, ensure_ascii=False)}, [{partes}]⟩)'

    esperados = Counter(
        (r["teorema"], "resolve" if r["tipo"] == "resolvida" else "quebrada",
         r["bloco"], r["item"], construtor(r))
        for r in certificados
    )
    declaracao = re.compile(
        r"^theorem (\w+) : remissao_(resolve|quebrada) norma ⟨(\d+), (\d+)⟩"
        r"(.*?) := by decide \+kernel$", re.MULTILINE
    )
    raiz = (saida / "Formal.lean").read_text(encoding="utf-8")
    obtidos = Counter()
    for modulo in re.findall(r"^import (\S+)$", raiz, re.MULTILINE):
        fonte = saida.joinpath(*modulo.split(".")).with_suffix(".lean")
        obtidos.update(
            (f"{modulo}.{nome}", forma, int(bloco), int(item), quebra.strip())
            for nome, forma, bloco, item, quebra in declaracao.findall(fonte.read_text(encoding="utf-8"))
        )
    if obtidos != esperados:
        raise SystemExit("as declarações Lean divergem do catálogo de certificados")


def conferir_confirmados(certificados, golden):
    if golden is not None:
        ids = {
            (r["norma_arquivo"], r["id"]) for r in golden
            if r["veredito"] == "confirmado" and r["norma_arquivo"] in CONFIRMADOS
            and r["tipo"] in TIPOS - {"interna-vetada"}
        }
        esperados = {(path, caso[0]) for path, casos in CONFIRMADOS.items() for caso in casos}
        if ids != esperados:
            raise SystemExit(f"cobertura do golden divergente: {ids ^ esperados}")
    for path, amostra in CONFIRMADOS.items():
        for numero, linha, alvo, outro in amostra:
            tipo = "interna-deslocada" if outro else "interna-inexistente"
            iguais = [
                r for r in certificados
                if (r["path"], r["linha"], r["tipo"], r["alvo"], r["encontrado_em"])
                == (path, linha, tipo, alvo, outro)
            ]
            if len(iguais) != 1:
                raise SystemExit(f"golden {numero}: esperada uma quebra para {path}:{linha}")
            if golden is not None and not any(
                r["id"] == numero and r["veredito"] == "confirmado"
                and (r["norma_arquivo"], r["tipo"], r.get("alvo"), r.get("encontrado_em"), r["trecho"])
                == (path, tipo, alvo, outro, iguais[0]["trecho"])
                for r in golden
            ):
                raise SystemExit(f"golden {numero}: divergência com o registro revisado")
            print(f"golden {numero} → {iguais[0]['teorema']}")


PLS = {
    "scripts/formal/testes/pl/pl-01-acrescimo-colisao.txt": [
        "integridade_referencial_com_achados",
        "violacao_precondicoes",
        "violacao_designacao_unica",
        "aplicacao_violada",
    ],
    "scripts/formal/testes/pl/pl-02-alvo-inexistente.txt": [
        "integridade_referencial_com_achados",
        "violacao_precondicoes",
        "aplicacao_violada",
    ],
    "scripts/formal/testes/pl/pl-03-remissao-quebrada.txt": [
        "integridade_referencial_com_achados",
        "violacao_integridade_referencial",
        "aplicacao_violada",
    ],
    "scripts/formal/testes/pl/pl-04-revoga-remetido.txt": [
        "integridade_referencial_com_achados",
        "violacao_integridade_referencial",
        "aplicacao_violada",
    ],
    "scripts/formal/testes/pl/pl-05-tecnica-lc95.txt": [
        "integridade_referencial_com_achados",
        "violacao_tecnica_lc95",
        "aplicacao_violada",
    ],
    "scripts/formal/testes/pl/piloto/pl-4315-2025.txt": [
        "integridade_referencial_com_achados",
        "aplicacao_correta",
    ],
}
BASE_LEAN = [
    "lean-toolchain",
    "lakefile.toml",
    "Formal/Basico.lean",
    "Formal/Auditoria.lean",
    "Formal/Constituicao.lean",
    "Formal/PatchPL.lean",
]


def modulo_pl(path):
    return "PL_" + "".join(c if c.isascii() and c.isalnum() else "_" for c in path.stem)[:100]


def pilotar_pls(formal, saida, grafo):
    agregado = saida / "pl"
    modulos = []
    with TemporaryDirectory(prefix="certificados-pl-", dir=saida.parent) as temp:
        for numero, (nome, teoremas) in enumerate(sorted(PLS.items())):
            pl = REPO / nome
            individual = Path(temp) / f"pl-{numero}"
            subprocess.run(
                [
                    formal,
                    "lint-pl",
                    pl,
                    "--em",
                    "2025-12-01",
                    "--raiz",
                    REPO,
                    "--grafo",
                    grafo,
                    "--jsonl",
                    individual / "resultado.jsonl",
                    "--lean",
                    individual / "projeto",
                ],
                cwd=REPO,
                stdout=subprocess.DEVNULL,
                check=True,
            )
            modulo = modulo_pl(pl)
            fonte = individual / "projeto" / "Formal" / "Projetos" / f"{modulo}.lean"
            texto = fonte.read_text(encoding="utf-8")
            faltando = [t for t in teoremas if f"theorem {t} :" not in texto]
            if faltando:
                raise SystemExit(f"{nome}: teoremas ausentes no certificado: {faltando}")
            destino = agregado / "Formal" / "Projetos" / fonte.name
            destino.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(fonte, destino)
            shutil.copyfile(individual / "projeto" / "modelo-pl.jsonl", agregado / f"{modulo}.jsonl")
            if not modulos:
                for relativo in BASE_LEAN:
                    alvo = agregado / relativo
                    alvo.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(individual / "projeto" / relativo, alvo)
            modulos.append(f"Formal.Projetos.{modulo}")
    (agregado / "Formal.lean").write_text(
        "".join(f"import {modulo}\n" for modulo in modulos), encoding="utf-8"
    )
    print(f"{len(modulos)} PLs certificados em {agregado}")


def main():
    parser = argparse.ArgumentParser(description="Gera o piloto Lean e confere a correspondência com a varredura Rust.")
    parser.add_argument("formal", type=Path)
    parser.add_argument("saida", type=Path)
    parser.add_argument("--golden", type=Path)
    parser.add_argument("--grafo", type=Path)
    args = parser.parse_args()
    formal = args.formal.resolve(strict=True)
    saida = args.saida.resolve()
    saida.mkdir(parents=True, exist_ok=True)
    normas = EDICOES + list(CONFIRMADOS)

    with (saida / "resumo.jsonl").open("w", encoding="utf-8") as resumo:
        subprocess.run([formal, "lean", saida, *normas], cwd=REPO, stdout=resumo, check=True)

    achados = saida / "achados-rust.jsonl"
    with TemporaryDirectory(prefix="acervo-piloto-", dir=saida.parent) as temp:
        for norma in normas:
            link = Path(temp) / norma
            link.parent.mkdir(parents=True, exist_ok=True)
            link.symlink_to(REPO / norma)
        subprocess.run([formal, achados], cwd=temp, stdout=subprocess.DEVNULL, check=True)

    certificados = registros(saida / "certificados.jsonl")
    conferir_teoremas(saida, certificados)
    obtidos = Counter(chave(r) for r in certificados if r["tipo"] in TIPOS)
    esperados = Counter(chave(r) for r in registros(achados) if r["tipo"] in TIPOS)
    if obtidos != esperados:
        raise SystemExit(
            f"quebras divergentes: só no Lean {obtidos - esperados}, só no Rust {esperados - obtidos}"
        )
    conferir_confirmados(certificados, registros(args.golden) if args.golden else None)
    print(f"{len(normas)} normas, {len(certificados)} remissões, {obtidos.total()} quebras iguais ao Rust")
    grafo = args.grafo.resolve() if args.grafo else saida.parent / "grafo-piloto"
    pilotar_pls(formal, saida, grafo)


if __name__ == "__main__":
    main()
