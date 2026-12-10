//! Conflito entre norma estadual ou municipal e a Constituição Federal
//! emendada (`conflito-constitucional`).
//!
//! Cada âncora em `dados/ancoras-constitucionais.json` registra uma mudança
//! da CF (ou da jurisprudência do STF que a interpreta) conferida na fonte
//! oficial. A varredura procura, em texto vigente da norma local, a redação
//! antiga que a mudança tornou incompatível. São expressões regulares
//! estreitas: não há prova de que a norma ainda vigore nem de que o trecho
//! regule o caso coberto pela âncora. Por isso a confiança nunca passa de
//! `media`, e o achado só vira `confirmado` no dourado depois de conferido
//! na fonte oficial da norma local.

use crate::estrutura::Norma;
use regex::Regex;
use serde::Deserialize;
use std::sync::LazyLock;

const DADOS: &str = include_str!("../dados/ancoras-constitucionais.json");

#[derive(Deserialize)]
pub struct Ancora {
    pub id: String,
    pub fonte: String,
    pub fonte_url: String,
    pub dispositivo_cf: String,
    pub vigencia_mudanca: String,
}

/// Tabela embutida na compilação; o teste `ancoras_carregam_e_cobrem_os_padroes`
/// garante que ela é válida e cobre todos os padrões.
pub static ANCORAS: LazyLock<Vec<Ancora>> =
    LazyLock::new(|| serde_json::from_str(DADOS).unwrap_or_default());

fn ancora(id: &str) -> Option<&'static Ancora> {
    ANCORAS.iter().find(|a| a.id == id)
}

#[derive(Clone, Debug)]
pub struct Achado {
    pub ancora: &'static str,
    pub confianca: &'static str,
    pub linha: usize,
    pub caminho: String,
    pub trecho: String,
    pub detalhe: String,
    pub anotado: bool,
}

pub const APOSENTADORIA: &str = "aposentadoria-compulsoria-75";
pub const ESTABILIDADE: &str = "estabilidade-tres-anos";
pub const IMUNIDADE_DEPUTADO: &str = "imunidade-processual-deputado-estadual";
pub const GOVERNADOR: &str = "autorizacao-previa-processo-governador";
pub const REELEICAO: &str = "reeleicao-chefe-executivo";

/// Data de promulgação da CF/88: constituições estaduais anteriores foram
/// substituídas pelas de 1989 e ficam fora da varredura.
const CF88: &str = "1988-10-05";

struct Padrao {
    ancora: &'static str,
    re: &'static LazyLock<Regex>,
    /// Termos (no texto dobrado) que, perto do achado, mostram que o trecho
    /// já traz a redação nova ou é regra de transição legítima.
    compativel_perto: &'static [&'static str],
    /// Redação nova em qualquer ponto da norma: a antiga pode ser histórico
    /// não riscado. Rebaixa para `baixa`.
    compativel_na_norma: &'static LazyLock<Regex>,
}

// Os padrões operam sobre o texto dobrado (minúsculas, sem acento), que
// preserva a contagem de caracteres do original.
static RE_APOSENTADORIA: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(concat!(
        r"compulsoriamente,?\s+(?:com\s+proventos[^;.]{0,90}?,\s*)?",
        r"aos\s+(?:70\s*\(\s*setenta\s*\)|setenta)\s+anos(?:\s+de\s+idade)?",
        r"(?:\s*[,;.:)]|\s+(?:de|com|ou|e|se|nas?|por)\b|\s*$)"
    ))
});
static RE_APOSENTADORIA_NOVA: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(concat!(
        r"compulsoriamente[^.;]{0,120}?(?:75\s*\(\s*setenta\s+e\s+cinco|setenta\s+e\s+cinco\s+anos)",
        // Artigo reescrito para remeter à CF: a redação de setenta anos que
        // sobra na norma é anterior.
        r"|compulsoriamente,?\s+nos\s+termos\s+da\s+constituicao\s+(?:federal|da\s+republica)"
    ))
});
static RE_ESTABILIDADE: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(concat!(
        r"(?:sao\s+estaveis|estabilidade)[^.;]{0,60}?apos\s+(?:o\s+periodo\s+de\s+)?",
        r"(?:dois|2\s*\(\s*dois\s*\))\s+anos\s+de\s+efetivo\s+exercicio",
        r"|(?:dois|2\s*\(\s*dois\s*\))\s+anos\s+de\s+efetivo\s+exercicio[^.;]{0,40}?",
        r"(?:adquir\w+|aquisicao\s+d[ae])\s+(?:a\s+)?estabilidade"
    ))
});
static RE_ESTABILIDADE_NOVA: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(
        r"(?:sao\s+estaveis|estabilidade)[^.;]{0,60}?apos\s+(?:tres|3\s*\(\s*tres\s*\))\s+anos\s+de\s+efetivo\s+exercicio",
    )
});
static RE_IMUNIDADE: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(concat!(
        r"deputados?[^.]{0,200}?\bnem\s+processad[oa]s?,?(?:\s+criminalmente,?)?\s+sem\s+",
        r"(?:previa\s+)?(?:licenca|autorizacao)(?:\s+previa)?\s+d[ao]\s+(?:assembleia|casa)"
    ))
});
static RE_IMUNIDADE_NOVA: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(
        r"recebida\s+a\s+denuncia\s+contra\s+(?:o\s+)?deputado|sustar\s+o\s+andamento\s+da\s+acao",
    )
});
static RE_GOVERNADOR: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(concat!(
        r"(?:admitida\s+a\s+acusacao\s+contra\s+o\s+governador[^.]{0,80}?",
        r"|o\s+governador,?\s+admitida\s+a\s+acusacao\s+)",
        r"(?:por|pelo\s+voto\s+de)\s+(?:dois\s+tercos|2/3|maioria\s+absoluta)"
    ))
});
static RE_GOVERNADOR_NOVA: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(
        r"(?:independe|sem\s+necessidade)\s+de\s+(?:previa\s+)?autorizacao\s+d[ao]\s+assembleia",
    )
});
static RE_REELEICAO: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(concat!(
        r"vedada\s+a\s+(?:sua\s+)?reeleicao",
        r"|inelegive(?:l|is)\s+para\s+(?:os\s+mesmos\s+cargos|o\s+mesmo\s+cargo),?\s+no\s+periodo\s+subseq\w+"
    ))
});
static RE_REELEICAO_NOVA: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"reeleitos?\s+para\s+um\s+unico\s+periodo\s+subseq"));

/// Algum padrão começa por um destes termos (texto dobrado); filtra linhas
/// antes de montar a janela.
const GATILHOS: [&str; 11] = [
    "deputad",
    "governador",
    "compulsori",
    "estave",
    "estabilidade",
    "dois anos",
    "2 (dois)",
    "processad",
    "admitida a acusacao",
    "reeleicao",
    "inelegive",
];

static RE_PROXIMO_ARTIGO: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"\bart(?:igo)?\.?\s*\d+"));
static RE_ANO_NO_NOME: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"(?:constituicao|lei-organica)-((?:18|19|20)\d\d)\b"));
static RE_CRIME_COMUM: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"infracoes\s+penais\s+comuns|crimes?\s+comu(?:m|ns)"));
static RE_SUJEITO_EXECUTIVO: LazyLock<Regex> =
    LazyLock::new(|| crate::compilar_regex(r"\b(?:governador|prefeito)\b"));
static RE_OUTRO_SUJEITO: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(concat!(
        r"\b(?:presidente|mesa|vereador|deputad|conselh|diretor|reitor|tribunal|corregedor|",
        r"procurador|membros?\b|comissao|secretari|turma|camara|juiz|ouvidor|coordenador)"
    ))
});
/// Marcadores de redação antiga, revogação ou anotação próximos ao trecho.
static RE_HISTORICO: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(concat!(
        r"redacao\s+(?:original|anterior|primitiva|antiga)|texto\s+original|",
        r"\brevogad|\bsuprimid|vigencia\s+encerrada|<revogado>"
    ))
});
static RE_ANOTACAO: LazyLock<Regex> = LazyLock::new(|| {
    crate::compilar_regex(
        r"\badi(?:n|s)?\b|inconstituciona|incompativel|\bstf\b|supremo\s+tribunal",
    )
});

static PADROES: [Padrao; 5] = [
    Padrao {
        ancora: APOSENTADORIA,
        re: &RE_APOSENTADORIA,
        compativel_perto: &[
            "setenta e cinco",
            "75 (",
            "75 anos",
            "lei complementar federal",
        ],
        compativel_na_norma: &RE_APOSENTADORIA_NOVA,
    },
    Padrao {
        ancora: ESTABILIDADE,
        re: &RE_ESTABILIDADE,
        // EC 19/1998, art. 28: quem já estava em estágio probatório manteve os
        // dois anos. Normas que reproduzem essa transição não conflitam.
        compativel_perto: &[
            "assegurad",
            "atuais servidores",
            "vitalic",
            "tres anos",
            "3 (tres)",
        ],
        compativel_na_norma: &RE_ESTABILIDADE_NOVA,
    },
    Padrao {
        ancora: IMUNIDADE_DEPUTADO,
        re: &RE_IMUNIDADE,
        compativel_perto: &["sustar"],
        compativel_na_norma: &RE_IMUNIDADE_NOVA,
    },
    Padrao {
        ancora: GOVERNADOR,
        re: &RE_GOVERNADOR,
        compativel_perto: &[],
        compativel_na_norma: &RE_GOVERNADOR_NOVA,
    },
    Padrao {
        ancora: REELEICAO,
        re: &RE_REELEICAO,
        compativel_perto: &["unico periodo"],
        compativel_na_norma: &RE_REELEICAO_NOVA,
    },
];

/// Minúsculas sem acento, um caractere de saída por caractere de entrada.
fn dobrar(c: char) -> char {
    let c = c.to_lowercase().next().unwrap_or(c);
    match c {
        'á' | 'à' | 'â' | 'ã' | 'ä' => 'a',
        'é' | 'è' | 'ê' | 'ë' => 'e',
        'í' | 'ì' | 'î' | 'ï' => 'i',
        'ó' | 'ò' | 'ô' | 'õ' | 'ö' => 'o',
        'ú' | 'ù' | 'û' | 'ü' => 'u',
        'ç' => 'c',
        '\u{a0}' => ' ',
        c => c,
    }
}

/// Texto dobrado e, para cada caractere, o byte correspondente no original.
struct Dobrado {
    texto: String,
    /// Byte no dobrado → byte no original (só em fronteiras de caractere).
    mapa: Vec<(usize, usize)>,
}

impl Dobrado {
    fn novo(s: &str) -> Self {
        let mut texto = String::with_capacity(s.len());
        let mut mapa = Vec::with_capacity(s.len());
        for (b, c) in s.char_indices() {
            mapa.push((texto.len(), b));
            texto.push(dobrar(c));
        }
        mapa.push((texto.len(), s.len()));
        Self { texto, mapa }
    }

    fn original(&self, b: usize) -> usize {
        let i = self.mapa.partition_point(|&(d, _)| d < b);
        self.mapa
            .get(i)
            .or_else(|| self.mapa.last())
            .map_or(0, |&(_, o)| o)
    }
}

fn recorte(s: &str, ini: usize, fim: usize) -> &str {
    let mut a = ini.min(s.len());
    while !s.is_char_boundary(a) {
        a -= 1;
    }
    let mut b = fim.min(s.len());
    while !s.is_char_boundary(b) {
        b += 1;
    }
    &s[a..b]
}

/// Uma aspa de abertura sem fechamento antes do trecho indica redação citada
/// (de outra norma, da própria CF ou da redação original).
fn dentro_de_aspas(antes: &str) -> bool {
    let abre = antes.rfind('“');
    let fecha = antes.rfind('”');
    if abre.is_some() && abre > fecha {
        return true;
    }
    antes.matches('"').count() % 2 == 1
}

fn caminho_da_linha(n: &Norma, linha: usize) -> Option<(&str, bool)> {
    let i = n.dispositivos.partition_point(|d| d.linha <= linha);
    let d = n.dispositivos.get(i.checked_sub(1)?)?;
    Some((d.caminho.as_str(), d.revogado || d.vetado))
}

/// `tipo` e `data` vêm dos metadados da norma; `id` é o identificador do
/// arquivo (para reconhecer leis orgânicas).
#[expect(
    clippy::too_many_lines,
    clippy::many_single_char_names,
    reason = "varredura linear linha a linha; n é a norma e i a linha, como no resto do crate"
)]
pub fn analisar(n: &Norma, tipo: &str, data: &str, id: &str) -> Vec<Achado> {
    // Constituições e leis orgânicas sem metadados (`br-rs-constituicao-1989`)
    // trazem só o ano no nome do arquivo.
    let lei_maior =
        tipo == "constituicao" || id.contains("lei-organica") || id.contains("constituicao");
    let tipo = if tipo.is_empty() && id.contains("-constituicao-") {
        "constituicao"
    } else {
        tipo
    };
    let data_do_nome;
    let data = if data.is_empty() && lei_maior {
        data_do_nome = RE_ANO_NO_NOME
            .captures(id)
            .map(|c| format!("{}-12-31", &c[1]))
            .unwrap_or_default();
        data_do_nome.as_str()
    } else {
        data
    };
    // Constituições anteriores à CF/88 foram substituídas; emendas são atos
    // modificadores cujo texto vive na constituição consolidada.
    if tipo == "emenda-constitucional"
        || (tipo == "constituicao" && !data.is_empty() && data < CF88)
    {
        return Vec::new();
    }
    let norma_dobrada = std::cell::OnceCell::new();
    let dobrar_norma = || -> String { n.corpo.join("\n").chars().map(dobrar).collect() };
    let mut out = Vec::new();
    for (i0, linha) in n.corpo.iter().enumerate() {
        let i = i0 + 1;
        if linha.is_empty() || n.linhas_riscadas.contains(&i) || n.linhas_citadas.contains(&i) {
            continue;
        }
        let linha_d: String = linha.chars().map(dobrar).collect();
        if !GATILHOS.iter().any(|g| linha_d.contains(g)) {
            continue;
        }
        // Janela: linha anterior, a linha e as duas seguintes, para texto
        // quebrado em colunas. O achado precisa começar na própria linha.
        let viva = |j: usize| {
            n.corpo
                .get(j.wrapping_sub(1))
                .filter(|_| !n.linhas_riscadas.contains(&j) && !n.linhas_citadas.contains(&j))
                .map_or("", String::as_str)
        };
        let anterior = viva(i - 1);
        let mut janela = String::new();
        janela.push_str(anterior);
        janela.push(' ');
        let ini_linha = janela.len();
        janela.push_str(linha);
        let fim_linha = janela.len();
        for j in [i + 1, i + 2] {
            janela.push(' ');
            janela.push_str(viva(j));
        }
        let d = Dobrado::novo(&janela);
        for p in &PADROES {
            for m in p.re.find_iter(&d.texto) {
                let (a, b) = (d.original(m.start()), d.original(m.end()));
                if a < ini_linha || a >= fim_linha {
                    continue;
                }
                let antes = recorte(&janela, a.saturating_sub(360), a);
                let antes_d: String = recorte(&janela, a.saturating_sub(160), a)
                    .chars()
                    .map(dobrar)
                    .collect();
                let depois_d: String = recorte(&janela, b, b + 260).chars().map(dobrar).collect();
                let achado_d = &d.texto[m.start()..m.end()];
                if dentro_de_aspas(recorte(&janela, ini_linha.max(a.saturating_sub(360)), a))
                    || dentro_de_aspas(antes) && antes.contains(':')
                {
                    continue;
                }
                if let Some(&(ini, fim)) = n.citacoes_inline.get(&i) {
                    let off = a - ini_linha;
                    if off >= ini && off < fim {
                        continue;
                    }
                }
                if RE_HISTORICO.is_match(&antes_d) || RE_HISTORICO.is_match(&depois_d) {
                    continue;
                }
                let perto = format!("{antes_d} {achado_d} {depois_d}");
                if p.compativel_perto.iter().any(|t| perto.contains(t)) {
                    continue;
                }
                if !contexto_ok(p.ancora, &antes_d, achado_d, &depois_d) {
                    continue;
                }
                let (caminho, extinto) = caminho_da_linha(n, i).unwrap_or(("", false));
                if extinto {
                    continue;
                }
                let anotado = RE_ANOTACAO.is_match(recorte(
                    &antes_d,
                    antes_d.len().saturating_sub(80),
                    antes_d.len(),
                )) || {
                    // Nota editorial do mesmo dispositivo: até o próximo artigo.
                    let nota: String = recorte(&janela, b, b + 700).chars().map(dobrar).collect();
                    let fim = RE_PROXIMO_ARTIGO
                        .find(&nota)
                        .map_or(nota.len(), |m| m.start());
                    RE_ANOTACAO.is_match(&nota[..fim])
                };
                let compativel = p
                    .compativel_na_norma
                    .is_match(norma_dobrada.get_or_init(dobrar_norma));
                let Some(anc) = ancora(p.ancora) else {
                    continue;
                };
                let antes_da_cf = !data.is_empty() && data < CF88;
                let confianca = if anotado
                    || compativel
                    || antes_da_cf
                    || !lei_maior && p.ancora != APOSENTADORIA
                {
                    "baixa"
                } else {
                    "media"
                };
                let regime = if data.is_empty() {
                    "data da norma desconhecida"
                } else if data < anc.vigencia_mudanca.as_str() {
                    "norma anterior à mudança e não adaptada"
                } else {
                    "norma posterior à mudança que repete a redação antiga"
                };
                let mut detalhe = format!(
                    "{}: texto vigente na cópia local ainda traz a redação anterior a {} ({}, CF); {}",
                    p.ancora, anc.fonte, anc.dispositivo_cf, regime
                );
                if anotado {
                    detalhe.push_str("; a própria fonte anota decisão ou incompatibilidade");
                }
                if compativel {
                    detalhe.push_str("; a norma também traz a redação nova em outro ponto");
                }
                out.push(Achado {
                    ancora: p.ancora,
                    confianca,
                    linha: i,
                    caminho: caminho.to_string(),
                    trecho: recorte(&janela, a, b)
                        .trim()
                        .trim_end_matches([',', ';', '.', ':', ')'])
                        .trim()
                        .to_string(),
                    detalhe,
                    anotado,
                });
            }
        }
    }
    out
}

fn contexto_ok(ancora: &str, antes: &str, achado: &str, depois: &str) -> bool {
    match ancora {
        GOVERNADOR => {
            // Só a condição para processo por crime comum foi afastada pelo
            // STF; a admissão da acusação por crime de responsabilidade não.
            RE_CRIME_COMUM.is_match(recorte(depois, 0, 260))
        }
        REELEICAO => {
            // O sujeito precisa ser o chefe do Executivo, na mesma frase.
            let frase_antes = antes.rsplit(['.', ';']).next().unwrap_or(antes);
            let frase_antes = recorte(
                frase_antes,
                frase_antes.len().saturating_sub(220),
                frase_antes.len(),
            );
            let sujeito = format!("{frase_antes} {achado}");
            let frase_depois = depois.split(['.', ';']).next().unwrap_or("");
            let sujeito_completo = format!("{sujeito} {frase_depois}");
            RE_SUJEITO_EXECUTIVO.is_match(&sujeito_completo) && !RE_OUTRO_SUJEITO.is_match(&sujeito)
        }
        IMUNIDADE_DEPUTADO => !antes.contains("vereador") && !achado.contains("vereador"),
        _ => true,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::estrutura::parse;

    fn achar(texto: &str, tipo: &str, data: &str) -> Vec<Achado> {
        analisar(&parse(texto), tipo, data, "br-xx-constituicao-1989")
    }

    #[test]
    fn ancoras_carregam_e_cobrem_os_padroes() {
        serde_json::from_str::<Vec<Ancora>>(DADOS).expect("tabela de âncoras inválida");
        assert_eq!(ANCORAS.len(), PADROES.len());
        for p in &PADROES {
            let a = ancora(p.ancora).expect("âncora ausente da tabela");
            assert!(a.fonte_url.starts_with("https://"), "{}", a.id);
            assert!(!a.dispositivo_cf.is_empty());
        }
    }

    #[test]
    fn aposentadoria_aos_setenta_vigente() {
        let r = achar(
            "Art. 40. O servidor será aposentado:\n\nII - compulsoriamente, aos setenta anos de idade, com proventos proporcionais ao tempo de serviço;\n",
            "constituicao",
            "1989-10-05",
        );
        assert_eq!(r.len(), 1);
        assert_eq!(r[0].ancora, APOSENTADORIA);
        assert_eq!(r[0].confianca, "media");
        assert!(r[0].detalhe.contains("não adaptada"));
        let r = achar(
            "Art. 16. O segurado será aposentado compulsoriamente aos 70 (setenta) anos de idade.\n",
            "lei",
            "2018-03-01",
        );
        assert_eq!(r.len(), 1);
        assert!(r[0].detalhe.contains("posterior"));
    }

    #[test]
    fn aposentadoria_negativos() {
        // Riscado.
        assert!(achar(
            "~~II - compulsoriamente, aos setenta anos de idade;~~\n",
            "constituicao",
            "1989-10-05"
        )
        .is_empty());
        // Já adaptado: setenta ou setenta e cinco.
        assert!(achar(
            "II - compulsoriamente, com proventos proporcionais ao tempo de contribuição, aos 70 (setenta) anos de idade, ou aos 75 (setenta e cinco) anos de idade, na forma de lei complementar;\n",
            "constituicao",
            "1989-10-05"
        )
        .is_empty());
        // Redação original citada.
        assert!(achar(
            "(Redação dada pela EC nº 40/2015). REDAÇÃO ORIGINAL: “II – compulsoriamente, aos setenta anos de idade, com proventos proporcionais ao tempo de serviço;”\n",
            "constituicao",
            "1989-10-05"
        )
        .is_empty());
        // Revogado.
        assert!(achar(
            "**<Revogado> II -** compulsoriamente, aos setenta anos de idade, com proventos;\n",
            "lei",
            "2000-01-01"
        )
        .is_empty());
        // Citação histórica da CF.
        assert!(achar(
            "Art. 5º Nos termos do art. 40 da Constituição Federal, com redação da Emenda Constitucional nº 41: \"II - compulsoriamente, aos setenta anos de idade, com proventos proporcionais\".\n",
            "lei",
            "2004-01-01"
        )
        .is_empty());
        // Artigo reescrito para remeter à CF: a redação antiga que sobrou cai para baixa.
        let r = achar(
            "Art. 91. O servidor público será aposentado por invalidez permanente, voluntariamente ou compulsoriamente, nos termos da Constituição Federal. (NR)\n\nArt. 92. Texto.\n\nArt. 93. Texto.\n\nArt. 94. Texto.\n\nIII - compulsoriamente, aos setenta anos de idade, com proventos proporcionais ao tempo de serviço.\n",
            "lei-organica",
            "1990-04-05",
        );
        assert_eq!(r.len(), 1);
        assert_eq!(r[0].confianca, "baixa");
        // Constituição anterior a 1988 e emenda constitucional estadual.
        assert!(achar(
            "II – compulsoriamente, aos setenta anos de idade.\n",
            "constituicao",
            "1947-07-14"
        )
        .is_empty());
        assert!(achar(
            "II – compulsoriamente, aos setenta anos de idade.\n",
            "emenda-constitucional",
            "2010-12-22"
        )
        .is_empty());
    }

    #[test]
    fn estabilidade_dois_anos() {
        let r = achar(
            "Art. 90 - São estáveis, após dois anos de efetivo exercício, os servidores nomeados em virtude de concurso público.\n",
            "constituicao",
            "1989-10-05",
        );
        assert_eq!(r.len(), 1);
        assert_eq!(r[0].ancora, ESTABILIDADE);
        // Transição da EC 19, art. 28.
        assert!(achar(
            "Art. 58. É assegurado o prazo de dois anos de efetivo exercício para aquisição da estabilidade aos atuais servidores em estágio probatório.\n",
            "constituicao",
            "1989-10-05"
        )
        .is_empty());
        // Riscado e já adaptado.
        assert!(achar(
            "~~Art. 29. São estáveis, após dois anos de efetivo exercício, os servidores.~~\n",
            "constituicao",
            "1989-10-05"
        )
        .is_empty());
        assert!(achar(
            "Art. 29. São estáveis, após três anos de efetivo exercício, os servidores.\n",
            "constituicao",
            "1989-10-05"
        )
        .is_empty());
        // Vitaliciedade de magistrado continua em dois anos.
        assert!(achar(
            "I - vitaliciedade, após dois anos de efetivo exercício, não podendo perder o cargo;\n",
            "constituicao",
            "1989-10-05"
        )
        .is_empty());
    }

    #[test]
    fn imunidade_de_deputado_estadual() {
        let r = achar(
            "§ 1º Desde a expedição do diploma, os Deputados não poderão ser presos, salvo em flagrante de crime inafiançável, nem processados criminalmente, sem prévia licença da Assembleia Legislativa.\n",
            "constituicao",
            "1989-10-05",
        );
        assert_eq!(r.len(), 1);
        assert_eq!(r[0].ancora, IMUNIDADE_DEPUTADO);
        // Licença para ausentar-se não é processo.
        assert!(achar(
            "Art. 85. O Governador não poderá, sem licença da Assembleia Legislativa, ausentar-se do País por mais de quinze dias.\n",
            "constituicao",
            "1989-10-05"
        )
        .is_empty());
        // Redação original e revogada.
        assert!(achar(
            "REDAÇÃO ORIGINAL: “§ 1º Os Deputados Estaduais não poderão ser presos nem processados criminalmente sem prévia licença da Assembleia Legislativa.”\n",
            "constituicao",
            "1989-10-05"
        )
        .is_empty());
    }

    #[test]
    fn autorizacao_previa_para_processar_governador() {
        let r = achar(
            "Art. 39. Admitida a acusação contra o Governador, por dois terços da Assembleia Legislativa, será ele submetido a julgamento perante o Superior Tribunal de Justiça, nas infrações penais comuns.\n",
            "constituicao",
            "1989-10-05",
        );
        assert_eq!(r.len(), 1);
        assert_eq!(r[0].ancora, GOVERNADOR);
        assert_eq!(r[0].confianca, "media");
        // Texto quebrado em linhas.
        let r = achar(
            "Admitida a acusação contra o Governador, por dois terços da Assembleia\nLegislativa, será ele submetido a julgamento perante o Superior Tribunal de\nJustiça, nas infrações penais comuns.\n",
            "constituicao",
            "1989-10-05",
        );
        assert_eq!(r.len(), 1);
        // Só crime de responsabilidade: admissão pela Assembleia é válida.
        assert!(achar(
            "Art. 40. Admitida a acusação contra o Governador, por dois terços da Assembleia Legislativa, será ele submetido a julgamento perante Tribunal Especial, nos crimes de responsabilidade.\n",
            "constituicao",
            "1989-10-05"
        )
        .is_empty());
        // Anotado pela fonte: sai, mas em baixa.
        let r = achar(
            "Art. 81. Admitida a acusação contra o Governador do Estado, por dois terços da Assembleia Legislativa, é ele submetido a julgamento perante o Superior Tribunal de Justiça, nos crimes comuns. (Vide ADI nº 4764)\n",
            "constituicao",
            "1989-10-05",
        );
        assert_eq!(r.len(), 1);
        assert_eq!(r[0].confianca, "baixa");
        assert!(r[0].anotado);
        // Nota de ADI longa depois do dispositivo.
        let r = achar(
            "Art. 68 O Governador, admitida a acusação pelo voto de dois terços dos Deputados, será submetido a julgamento perante o Superior Tribunal de Justiça, nas infrações penais comuns, ou perante a Assembleia Legislativa, nos crimes de responsabilidade. (Expressões “O Governador, admitida a acusação pelo voto de dois terços dos Deputados” e “ou perante a Assembleia Legislativa, nos crimes de responsabilidade” declaradas inconstitucionais)\n",
            "constituicao",
            "1989-10-05",
        );
        assert_eq!(r.len(), 1);
        assert!(r[0].anotado);
        // Riscado.
        assert!(achar(
            "~~Artigo 49 - Admitida a acusação contra o Governador, por dois terços da Assembleia Legislativa, será ele submetido a julgamento perante o Superior Tribunal de Justiça, nas infrações penais comuns.~~\n",
            "constituicao",
            "1989-10-05"
        )
        .is_empty());
    }

    #[test]
    fn reeleicao_vedada_ao_chefe_do_executivo() {
        let r = achar(
            "Parágrafo único. O mandato do Governador é de quatro anos, vedada a reeleição para o período subsequente.\n",
            "constituicao",
            "1989-10-05",
        );
        assert_eq!(r.len(), 1);
        assert_eq!(r[0].ancora, REELEICAO);
        let r = achar(
            "Art. 61 São inelegíveis para os mesmos cargos, no período subsequente, o Prefeito e quem o houver sucedido.\n",
            "lei-organica",
            "1990-04-04",
        );
        assert_eq!(r.len(), 1);
        // Mesa diretora, tribunal e presidente de turma: outra regra.
        for t in [
            "Art. 6º O Presidente e Vice-Presidente serão eleitos por seus pares e servirão por um ano, vedada a reeleição.\n",
            "§ 1º O Presidente, os Vice-Presidentes e o Corregedor-Geral terão mandato de dois anos, vedada a reeleição.\n",
            "Art. 10. A Mesa será eleita para mandato de dois anos, vedada a reeleição.\n",
        ] {
            assert!(achar(t, "constituicao", "1989-10-05").is_empty(), "{t}");
        }
        // Riscado e redação revogada.
        assert!(achar("~~§ 3° O mandato do Governador é de quatro anos, vedada a reeleição para o período subsequente.~~\n", "constituicao", "1993-06-08").is_empty());
        assert!(achar(
            "§ 3º - O mandato do Governador é de quatro anos, vedada a reeleição para o período subsequente. * Parágrafo revogado pela Emenda Constitucional nº 10.\n",
            "constituicao",
            "1989-10-05"
        )
        .is_empty());
        // Norma que já traz a regra nova em outro ponto: baixa.
        let r = achar(
            "Art. 118. É de quatro anos o mandato do Governador, vedada a reeleição no período subsequente.\n\nArt. 119. Texto intermediário.\n\nArt. 120. Outro texto.\n\nArt. 121. Mais um.\n\nArt. 140. O Governador e quem o houver sucedido poderão ser reeleitos para um único período subsequente.\n",
            "constituicao",
            "1991-10-05",
        );
        assert_eq!(r.len(), 1);
        assert_eq!(r[0].confianca, "baixa");
    }

    #[test]
    fn dobrado_preserva_offsets() {
        let d = Dobrado::novo("Ação É árvore");
        let m = d.texto.find("arvore").unwrap();
        assert_eq!(&"Ação É árvore"[d.original(m)..], "árvore");
    }
}
