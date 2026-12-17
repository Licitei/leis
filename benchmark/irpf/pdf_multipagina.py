#!/usr/bin/env python3
"""Gerador determinístico de PDF 1.4 multipágina (biblioteca padrão) e extrator via pdftotext.

Características:
- Apenas biblioteca padrão do Python para geração de PDF (zero dependências externas).
- Formato A4 (595 x 842 pt), quebra automática de linhas longas (sem truncar na margem) e
  paginação ilimitada (sem o corte antigo de 68 linhas).
- Codificação `WinAnsiEncoding` (cp1252) preservando acentuação do português, `º`, `ª`, `§`,
  `—`, `–` e `R$`.
- Metadados fixos (sem timestamp do relógio) para SHA-256 100% reprodutível entre execuções.
- Extração determinística de texto via `pdftotext -layout -enc UTF-8` (Poppler).
"""

from __future__ import annotations

import hashlib
import re
import shutil
import subprocess
import textwrap
from pathlib import Path

LARGURA_A4 = 595
ALTURA_A4 = 842
MARGEM_ESQ = 36
MARGEM_DIR = 36
TOPO_TEXTO = 796
BASE_TEXTO = 52
TAMANHO_FONTE = 8.5
ENTRELINHA = 11.0
MAX_COLUNAS = 94
LINHAS_POR_PAGINA = int((TOPO_TEXTO - BASE_TEXTO) // ENTRELINHA)  # 67 linhas úteis por página

DATA_PDF_FIXA = "D:20260227120000-03'00'"
RODAPE_PAGINA_RE = re.compile(r"^\s*Página\s+\d+\s+de\s+\d+\s*$")

# Mapeia caracteres Unicode raros fora de cp1252 para equivalentes ASCII/cp1252 seguros.
_SUBSTITUICOES_CP1252 = str.maketrans(
    {
        "\u00a0": " ",
        "\u2010": "-",
        "\u2011": "-",
        "\u2012": "-",
        "\u2212": "-",
        "\u2500": "-",
        "\u2502": "|",
        "\u250c": "+",
        "\u2510": "+",
        "\u2514": "+",
        "\u2518": "+",
        "\u251c": "+",
        "\u2524": "+",
        "\u252c": "+",
        "\u2534": "+",
        "\u253c": "+",
        "\u2550": "=",
    }
)


def _sanitizar_cp1252(texto: str) -> str:
    limpo = texto.translate(_SUBSTITUICOES_CP1252)
    return limpo.encode("cp1252", "replace").decode("cp1252")


def _escapar_pdf_bytes(linha: str) -> bytes:
    b = _sanitizar_cp1252(linha).encode("cp1252")
    return b.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")


def _quebrar_linhas(texto: str, max_colunas: int = MAX_COLUNAS) -> list[str]:
    """Quebra linhas excedendo `max_colunas` sem descartar nenhum caractere."""
    saida: list[str] = []
    for bruta in texto.splitlines():
        linha = bruta.rstrip()
        if len(linha) <= max_colunas:
            saida.append(linha)
            continue
        indent_len = len(linha) - len(linha.lstrip(" "))
        indent = " " * min(indent_len, 12)
        embrulhadas = textwrap.wrap(
            linha,
            width=max_colunas,
            subsequent_indent=indent,
            break_long_words=True,
            break_on_hyphens=False,
            replace_whitespace=False,
            drop_whitespace=False,
        )
        saida.extend(p.rstrip() for p in embrulhadas)
    return saida or [""]


def gerar_pdf_bytes(texto: str, titulo: str = "Documento IRPF AC 2025") -> tuple[bytes, int]:
    """Gera bytes de um PDF 1.4 multipágina determinístico e retorna `(bytes_pdf, num_paginas)`."""
    linhas = _quebrar_linhas(texto)
    paginas_linhas: list[list[str]] = [
        linhas[i : i + LINHAS_POR_PAGINA] for i in range(0, len(linhas), LINHAS_POR_PAGINA)
    ]
    total_paginas = len(paginas_linhas)

    # Numeração fixa de objetos:
    # 1: Catalog, 2: Pages, 3: Font (/F1 Courier WinAnsi), 4: Info
    # Depois, para cada página p (0..N-1):
    #   page_obj = 5 + 2*p, content_obj = 6 + 2*p
    kids_refs = " ".join(f"{5 + 2 * p} 0 R" for p in range(total_paginas))
    titulo_esc = _escapar_pdf_bytes(titulo)

    objetos: list[bytes] = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        f"2 0 obj << /Type /Pages /Kids [{kids_refs}] /Count {total_paginas} >> endobj\n".encode(
            "ascii"
        ),
        (
            b"3 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Courier "
            b"/Encoding /WinAnsiEncoding >> endobj\n"
        ),
        (
            b"4 0 obj << /Title ("
            + titulo_esc
            + b") /Producer (benchmark-irpf-pdf-1.4) /CreationDate ("
            + DATA_PDF_FIXA.encode("ascii")
            + b") /ModDate ("
            + DATA_PDF_FIXA.encode("ascii")
            + b") >> endobj\n"
        ),
    ]

    for idx_pag, bloco in enumerate(paginas_linhas, start=1):
        page_num = 5 + 2 * (idx_pag - 1)
        content_num = page_num + 1

        # Linha divisória discreta acima do rodapé + corpo de texto + rodapé de página
        cmds: list[bytes] = [
            b"0.6 w",
            f"{MARGEM_ESQ} 40 m {LARGURA_A4 - MARGEM_DIR} 40 l S".encode("ascii"),
            b"BT",
            f"/F1 {TAMANHO_FONTE:.1f} Tf".encode("ascii"),
            f"{MARGEM_ESQ} {TOPO_TEXTO} Td".encode("ascii"),
            f"{ENTRELINHA:.1f} TL".encode("ascii"),
        ]
        for idx_l, linha in enumerate(bloco):
            prefix = b"" if idx_l == 0 else b"T* "
            cmds.append(prefix + b"(" + _escapar_pdf_bytes(linha) + b") Tj")
        cmds.append(b"ET")

        rodape = f"Página {idx_pag} de {total_paginas}"
        cmds.extend(
            [
                b"BT",
                b"/F1 8.0 Tf",
                f"{LARGURA_A4 - MARGEM_DIR - 95} 26 Td".encode("ascii"),
                b"(" + _escapar_pdf_bytes(rodape) + b") Tj",
                b"ET",
            ]
        )
        stream = b"\n".join(cmds)

        objetos.append(
            (
                f"{page_num} 0 obj << /Type /Page /Parent 2 0 R "
                f"/MediaBox [0 0 {LARGURA_A4} {ALTURA_A4}] "
                f"/Resources << /Font << /F1 3 0 R >> >> "
                f"/Contents {content_num} 0 R >> endobj\n"
            ).encode("ascii")
        )
        objetos.append(
            f"{content_num} 0 obj << /Length {len(stream)} >> stream\n".encode("ascii")
            + stream
            + b"\nendstream endobj\n"
        )

    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for obj in objetos:
        offsets.append(len(out))
        out.extend(obj)

    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objetos) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))

    # ID determinístico derivado do conteúdo já escrito para estabilidade em leitores PDF
    file_id = hashlib.sha256(out).hexdigest()[:32].upper()
    out.extend(
        (
            f"trailer << /Size {len(objetos) + 1} /Root 1 0 R /Info 4 0 R "
            f"/ID [<{file_id}> <{file_id}>] >>\n"
            f"startxref\n{xref_pos}\n%%EOF\n"
        ).encode("ascii")
    )
    return bytes(out), total_paginas


def escrever_pdf_multipagina(
    texto: str, destino: Path, titulo: str = "Documento IRPF AC 2025"
) -> tuple[int, str]:
    """Escreve o PDF multipágina em `destino` e retorna `(num_paginas, sha256_hex)`."""
    dados, num_paginas = gerar_pdf_bytes(texto, titulo=titulo)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(dados)
    return num_paginas, hashlib.sha256(dados).hexdigest()


def localizar_pdftotext() -> str:
    """Retorna o caminho de `pdftotext` (Poppler) ou lança erro explicativo."""
    caminho = shutil.which("pdftotext")
    if not caminho:
        raise RuntimeError(
            "Binário `pdftotext` (Poppler / poppler-utils) não encontrado no PATH. "
            "Instale `poppler-utils` para executar a extração determinística de texto dos PDFs."
        )
    return caminho


def extrair_texto_pdf(caminho_pdf: Path, *, remover_rodape_pagina: bool = True) -> str:
    """Extrai texto de um PDF deterministicamente usando `pdftotext -layout -enc UTF-8`."""
    binario = localizar_pdftotext()
    proc = subprocess.run(
        [binario, "-layout", "-enc", "UTF-8", str(caminho_pdf), "-"],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"pdftotext falhou em {caminho_pdf}: {proc.stderr.strip()}")
    bruto = proc.stdout.replace("\r\n", "\n").replace("\r", "\n")
    linhas_limpas: list[str] = []
    for pagina in bruto.split("\x0c"):
        for linha in pagina.splitlines():
            if remover_rodape_pagina and RODAPE_PAGINA_RE.match(linha):
                continue
            linhas_limpas.append(linha.rstrip())
    # Remove linhas vazias extras no final preservando uma quebra final única
    while linhas_limpas and not linhas_limpas[-1]:
        linhas_limpas.pop()
    return "\n".join(linhas_limpas) + "\n"


def sha256_bytes(dados: bytes) -> str:
    return hashlib.sha256(dados).hexdigest()
