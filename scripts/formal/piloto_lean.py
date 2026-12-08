"""Gera o piloto Lean e confere a correspondência com a varredura Rust."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory


REPO = Path(__file__).resolve().parents[2]
EDICOES = [
    "federal/br-federal-lei-2021-04-01-14133.md",
    "federal/edicoes/br-federal-lei-2021-04-01-14133-consolidada.md",
    "federal/edicoes/br-federal-lei-complementar-2006-12-14-123-planalto.md",
    "federal/br-federal-constituicao-1988-10-05.md",
]
# ID no golden set, linha no Markdown, alvo e eventual caminho deslocado.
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("formal", type=Path)
    parser.add_argument("saida", type=Path)
    parser.add_argument("--golden", type=Path)
    args = parser.parse_args()
    formal = args.formal.resolve(strict=True)
    saida = args.saida.resolve()
    saida.mkdir(parents=True, exist_ok=True)
    normas = EDICOES + list(CONFIRMADOS)

    with (saida / "resumo.jsonl").open("w", encoding="utf-8") as resumo:
        subprocess.run([formal, "lean", saida, *normas], cwd=REPO, stdout=resumo, check=True)

    # A varredura normal recebe diretórios. Os links mantêm a edição e o
    # caminho relativo sem copiar nem varrer o restante do acervo.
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


if __name__ == "__main__":
    main()
