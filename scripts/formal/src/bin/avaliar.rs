use serde_json::{json, Value};
use std::collections::{BTreeMap, BTreeSet, HashMap, HashSet};
use std::path::{Path, PathBuf};

type Chave = (String, String, String);

#[derive(Debug)]
enum Cli {
    Ajuda,
    Avaliar {
        achados: PathBuf,
        verificados: PathBuf,
        linha_base: Option<PathBuf>,
        gravar_linha_base: Option<PathBuf>,
        raiz: PathBuf,
    },
}

const fn uso() -> &'static str {
    "uso: avaliar ACHADOS.jsonl VERIFICADOS.jsonl [opções]\n\
     avalia ACHADOS contra o conjunto dourado pela chave (tipo, path, trecho).\n\n\
     opções:\n\
       --linha-de-base ARQ        compara falsos positivos em alta com a linha de base\n\
       --gravar-linha-de-base ARQ grava uma nova linha de base e a usa na avaliação\n\
       --raiz DIR                 raiz do checkout para testar a presença das normas\n\
       -h, --help                 mostra este uso\n\n\
     código de saída 1: confirmado fora da linha de base saiu de `alta` (ou do teto\n\
     do seu tipo), falsos positivos conhecidos em alta cresceram ou erros de captura\n\
     em alta cresceram."
}

fn interpretar(args: &[String]) -> Result<Cli, String> {
    if args.iter().any(|a| a == "-h" || a == "--help") {
        return Ok(Cli::Ajuda);
    }
    let mut pos = Vec::new();
    let mut linha_base = None;
    let mut gravar_linha_base = None;
    let mut raiz = PathBuf::from(".");
    let mut i = 0;
    while i < args.len() {
        match args[i].as_str() {
            "--linha-de-base" => {
                i += 1;
                let Some(v) = args.get(i) else {
                    return Err("--linha-de-base exige um arquivo".into());
                };
                linha_base = Some(PathBuf::from(v));
            }
            "--gravar-linha-de-base" => {
                i += 1;
                let Some(v) = args.get(i) else {
                    return Err("--gravar-linha-de-base exige um arquivo".into());
                };
                gravar_linha_base = Some(PathBuf::from(v));
            }
            "--raiz" => {
                i += 1;
                let Some(v) = args.get(i) else {
                    return Err("--raiz exige um diretório".into());
                };
                raiz = PathBuf::from(v);
            }
            a if a.starts_with('-') => return Err(format!("opção desconhecida: {a}")),
            a => pos.push(a.to_string()),
        }
        i += 1;
    }
    if pos.len() != 2 {
        return Err(uso().into());
    }
    Ok(Cli::Avaliar {
        achados: PathBuf::from(&pos[0]),
        verificados: PathBuf::from(&pos[1]),
        linha_base,
        gravar_linha_base,
        raiz,
    })
}

fn ler_jsonl(path: &Path) -> Result<Vec<Value>, String> {
    let texto = std::fs::read_to_string(path)
        .map_err(|e| format!("não foi possível ler {}: {e}", path.display()))?;
    let mut out = Vec::new();
    for (n, linha) in texto.lines().enumerate() {
        if linha.trim().is_empty() {
            continue;
        }
        let v = serde_json::from_str(linha)
            .map_err(|e| format!("{}:{}: JSON inválido: {e}", path.display(), n + 1))?;
        out.push(v);
    }
    Ok(out)
}

fn campo<'a>(v: &'a Value, nome: &str, arquivo: &str) -> Result<&'a str, String> {
    v.get(nome)
        .and_then(Value::as_str)
        .ok_or_else(|| format!("registro sem o campo string `{nome}` ({arquivo})"))
}

fn chave_achado(v: &Value) -> Result<Chave, String> {
    Ok((
        campo(v, "tipo", "achado")?.into(),
        campo(v, "path", "achado")?.into(),
        campo(v, "trecho", "achado")?.into(),
    ))
}

fn chave_verificado(v: &Value) -> Result<Chave, String> {
    Ok((
        campo(v, "tipo", "verificado")?.into(),
        campo(v, "norma_arquivo", "verificado")?.into(),
        campo(v, "trecho", "verificado")?.into(),
    ))
}

fn peso_conf(conf: &str) -> u8 {
    match conf {
        "alta" => 3,
        "media" => 2,
        "baixa" => 1,
        _ => 0,
    }
}

fn teto_confianca(tipo: &str) -> &'static str {
    match tipo {
        // conflito-constitucional: regex estreita sobre texto local; a vigência
        // da norma e o alcance do trecho dependem de conferência na fonte.
        "faixas-lacuna-fronteira" | "faixas-sobreposicao-fronteira" | "conflito-constitucional" => {
            "media"
        }
        _ => "alta",
    }
}

fn normalizar(s: &str) -> String {
    let mut out = String::new();
    let mut pendente_espaco = false;
    for c in s.chars().flat_map(char::to_lowercase) {
        if c.is_alphanumeric() {
            if pendente_espaco && !out.is_empty() {
                out.push(' ');
            }
            pendente_espaco = false;
            out.push(c);
        } else if c.is_whitespace() {
            pendente_espaco = true;
        }
    }
    out
}

fn prefixo_comum(a: &str, b: &str) -> usize {
    a.chars().zip(b.chars()).take_while(|(x, y)| x == y).count()
}

fn trecho_compativel(a: &str, b: &str) -> bool {
    let na = normalizar(a);
    let nb = normalizar(b);
    if na.is_empty() || nb.is_empty() {
        return false;
    }
    if na.starts_with(&nb) || nb.starts_with(&na) || prefixo_comum(&na, &nb) >= 30 {
        return true;
    }
    let ja: String = na.chars().filter(|c| *c != ' ').collect();
    let jb: String = nb.chars().filter(|c| *c != ' ').collect();
    ja.starts_with(&jb) || jb.starts_with(&ja)
}

fn limites_de_faixas(trecho: &str) -> BTreeSet<String> {
    let mut out = BTreeSet::new();
    let chars: Vec<char> = trecho.chars().collect();
    let mut i = 0;
    while i < chars.len() {
        if chars[i].is_ascii_digit() {
            let mut j = i;
            while j < chars.len()
                && (chars[j].is_ascii_digit() || chars[j] == '.' || chars[j] == ',')
            {
                j += 1;
            }
            let bruto: String = chars[i..j].iter().collect();
            let percentual = chars.get(j) == Some(&'%');
            if let Some(mut norm) = normalizar_numero(&bruto) {
                if percentual {
                    norm.push('%');
                }
                out.insert(norm);
            }
            i = j;
        } else {
            i += 1;
        }
    }
    out
}

fn normalizar_numero(bruto: &str) -> Option<String> {
    let (inteiro, decimal) = match bruto.rsplit_once(',') {
        Some((i, d)) if !d.is_empty() && d.chars().all(|c| c.is_ascii_digit()) => (i, d),
        _ => (bruto, ""),
    };
    let inteiro: String = inteiro.chars().filter(char::is_ascii_digit).collect();
    if inteiro.is_empty() {
        return None;
    }
    let decimal = decimal.trim_end_matches('0');
    let mut out = inteiro.trim_start_matches('0').to_string();
    if out.is_empty() {
        out.push('0');
    }
    if !decimal.is_empty() {
        out.push(',');
        out.push_str(decimal);
    }
    Some(out)
}

#[derive(Default, Clone)]
struct ResumoScan {
    melhor_conf: String,
    ocorrencias: usize,
    algarismos: Option<String>,
}

struct IndiceScan {
    exato: HashMap<Chave, ResumoScan>,
    por_tipo_path: HashMap<(String, String), Vec<(String, ResumoScan)>>,
}

fn indexar_scan(vals: &[Value]) -> Result<IndiceScan, String> {
    let mut exato: HashMap<Chave, ResumoScan> = HashMap::new();
    for v in vals {
        let k = chave_achado(v)?;
        let conf = campo(v, "confianca", "achado")?;
        let e = exato.entry(k).or_default();
        e.ocorrencias += 1;
        if e.melhor_conf.is_empty() || peso_conf(conf) > peso_conf(&e.melhor_conf) {
            e.melhor_conf = conf.to_string();
        }
        if e.algarismos.is_none() {
            e.algarismos = v
                .get("algarismos")
                .and_then(Value::as_str)
                .map(str::to_string);
        }
    }
    let mut por_tipo_path: HashMap<(String, String), Vec<(String, ResumoScan)>> = HashMap::new();
    for (k, r) in &exato {
        por_tipo_path
            .entry((k.0.clone(), k.1.clone()))
            .or_default()
            .push((k.2.clone(), r.clone()));
    }
    for v in por_tipo_path.values_mut() {
        v.sort_by(|a, b| a.0.cmp(&b.0));
    }
    Ok(IndiceScan {
        exato,
        por_tipo_path,
    })
}

#[derive(Clone)]
struct Verificado {
    id: String,
    veredito: String,
    chave: Chave,
    confianca_minima: &'static str,
    algarismos: Option<String>,
}

impl Verificado {
    fn ref_base(&self) -> String {
        format!("{}:{}", self.chave.0, self.id)
    }
}

/// O `id` do dourado só é único dentro do tipo: cada lote de revisão numerou os
/// seus casos a partir de zero. A referência estável é `tipo:id`.
fn verificados_unicos(vals: &[Value]) -> Result<(Vec<Verificado>, usize), String> {
    let mut vistos = HashSet::new();
    let mut refs = HashSet::new();
    let mut out = Vec::new();
    let mut duplicados = 0;
    for v in vals {
        let chave = chave_verificado(v)?;
        if let Some(id) = v.get("id") {
            if !refs.insert((chave.0.clone(), id.to_string())) {
                return Err(format!("{}:{id}: referência repetida no dourado", chave.0));
            }
        }
        if !vistos.insert(chave.clone()) {
            duplicados += 1;
            continue;
        }
        let id = v
            .get("id")
            .map_or_else(|| "?".into(), std::string::ToString::to_string);
        let veredito = campo(v, "veredito", "verificado")?;
        let confianca_minima = match v.get("confianca_minima") {
            None => teto_confianca(&chave.0),
            Some(valor) if veredito == "confirmado" && valor.as_str() == Some("media") => "media",
            // Remissão a alvo revogado sem nota explícita com data exata
            // anterior à redação remetente sai em baixa por construção.
            Some(valor)
                if veredito == "confirmado"
                    && chave.0 == "remissao-nao-vigente"
                    && valor.as_str() == Some("baixa") =>
            {
                "baixa"
            }
            Some(_) => {
                return Err(format!(
                    "{}:{id}: confiança mínima inválida no dourado",
                    chave.0
                ))
            }
        };
        out.push(Verificado {
            id,
            veredito: veredito.into(),
            confianca_minima,
            chave,
            algarismos: v
                .get("algarismos")
                .and_then(Value::as_str)
                .map(str::to_string),
        });
    }
    Ok((out, duplicados))
}

#[derive(Clone, PartialEq, Eq, Debug)]
enum Estado {
    Ausente,
    Perdido,
    Rebaixado(String),
    Alta,
}

impl Estado {
    const fn nome(&self) -> &'static str {
        match self {
            Self::Ausente => "ausente",
            Self::Perdido => "perdido",
            Self::Rebaixado(_) => "rebaixado",
            Self::Alta => "alta",
        }
    }
}

#[derive(Default, Clone)]
struct Contagens {
    total: usize,
    ausente: usize,
    alta: usize,
    rebaixado: usize,
    perdido: usize,
}

impl Contagens {
    const fn add(&mut self, estado: &Estado) {
        self.total += 1;
        match estado {
            Estado::Ausente => self.ausente += 1,
            Estado::Perdido => self.perdido += 1,
            Estado::Rebaixado(_) => self.rebaixado += 1,
            Estado::Alta => self.alta += 1,
        }
    }
}

struct Caso<'a> {
    verificado: &'a Verificado,
    estado: Estado,
    correspondencia: Option<Correspondencia>,
}

#[derive(Clone, PartialEq, Eq)]
enum Correspondencia {
    Exata,
    Fallback(&'static str),
}

impl Correspondencia {
    const fn nome(&self) -> &'static str {
        match self {
            Self::Exata => "exata",
            Self::Fallback(m) => m,
        }
    }
}

struct Relatorio<'a> {
    total_registros: usize,
    duplicados: usize,
    casos: Vec<Caso<'a>>,
    por_veredito: BTreeMap<String, Contagens>,
    por_tipo: BTreeMap<String, Contagens>,
}

fn caminho_existe(raiz: &Path, rel: &str) -> bool {
    let p = Path::new(rel);
    if p.is_absolute() {
        p.is_file()
    } else {
        raiz.join(p).is_file()
    }
}

fn buscar_fallback(
    v: &Verificado,
    candidatos: &[(String, ResumoScan)],
    consumidos: &HashSet<Chave>,
) -> Option<(Chave, &'static str)> {
    let (tipo, path, trecho) = &v.chave;
    let faixas = tipo.starts_with("faixas-");
    let limites_gold = if faixas {
        limites_de_faixas(trecho)
    } else {
        BTreeSet::new()
    };
    let algarismos_gold = v.algarismos.as_deref().map(normalizar_algarismos);

    let prio = |m: &'static str| match m {
        "algarismos" | "limites-de-faixas" => 1,
        _ => 0,
    };
    let mut melhor: Option<(usize, usize, &String, &'static str)> = None;
    for (t_scan, resumo) in candidatos {
        let chave_scan = (tipo.clone(), path.clone(), t_scan.clone());
        if consumidos.contains(&chave_scan) {
            continue;
        }
        let mecanismo =
            if faixas && !limites_gold.is_empty() && limites_de_faixas(t_scan) == limites_gold {
                Some("limites-de-faixas")
            } else if tipo == "extenso-divergente" && algarismos_gold.is_some() {
                let scan_alg = resumo.algarismos.as_deref().map(normalizar_algarismos);
                if scan_alg.is_some() && scan_alg == algarismos_gold {
                    Some("algarismos")
                } else if trecho_compativel(trecho, t_scan) {
                    Some("trecho-normalizado")
                } else {
                    None
                }
            } else if trecho_compativel(trecho, t_scan) {
                Some("trecho-normalizado")
            } else {
                None
            };
        let Some(mec) = mecanismo else { continue };
        let afinidade = prefixo_comum(&normalizar(trecho), &normalizar(t_scan));
        let supera = match melhor {
            None => true,
            Some((p_atual, af_atual, _, _)) => (prio(mec), afinidade) > (p_atual, af_atual),
        };
        if supera {
            melhor = Some((prio(mec), afinidade, t_scan, mec));
        }
    }
    melhor.map(|(_, _, t, mec)| ((tipo.clone(), path.clone(), t.clone()), mec))
}

fn normalizar_algarismos(s: &str) -> String {
    s.chars().filter(|c| !c.is_whitespace()).collect()
}

fn avaliar_dados<'a>(
    scan: &IndiceScan,
    verificados: &'a [Verificado],
    total_registros: usize,
    duplicados: usize,
    raiz: &Path,
) -> Relatorio<'a> {
    let mut consumidos: HashSet<Chave> = HashSet::new();
    let mut casos = Vec::new();
    let mut por_veredito: BTreeMap<String, Contagens> = BTreeMap::new();
    let mut por_tipo: BTreeMap<String, Contagens> = BTreeMap::new();

    let mut pendentes = Vec::new();
    for v in verificados {
        if !caminho_existe(raiz, &v.chave.1) {
            casos.push(Caso {
                verificado: v,
                estado: Estado::Ausente,
                correspondencia: None,
            });
            continue;
        }
        if scan.exato.contains_key(&v.chave) {
            consumidos.insert(v.chave.clone());
            casos.push(Caso {
                verificado: v,
                estado: estado_de(scan.exato[&v.chave].melhor_conf.clone(), v.confianca_minima),
                correspondencia: Some(Correspondencia::Exata),
            });
        } else {
            pendentes.push(v);
        }
    }

    for v in pendentes {
        let vazio = Vec::new();
        let candidatos = scan
            .por_tipo_path
            .get(&(v.chave.0.clone(), v.chave.1.clone()))
            .unwrap_or(&vazio);
        let achado = buscar_fallback(v, candidatos, &consumidos);
        let (estado, correspondencia) = match achado {
            Some((chave_scan, mecanismo)) => {
                consumidos.insert(chave_scan.clone());
                let conf = scan.exato[&chave_scan].melhor_conf.clone();
                (
                    estado_de(conf, v.confianca_minima),
                    Some(Correspondencia::Fallback(mecanismo)),
                )
            }
            None => (Estado::Perdido, None),
        };
        casos.push(Caso {
            verificado: v,
            estado,
            correspondencia,
        });
    }

    let ordem: HashMap<*const Verificado, usize> = verificados
        .iter()
        .enumerate()
        .map(|(i, v)| (std::ptr::from_ref(v), i))
        .collect();
    casos.sort_by_key(|c| ordem[&std::ptr::from_ref(c.verificado)]);

    for c in &casos {
        por_veredito
            .entry(c.verificado.veredito.clone())
            .or_default()
            .add(&c.estado);
        por_tipo
            .entry(c.verificado.chave.0.clone())
            .or_default()
            .add(&c.estado);
    }
    Relatorio {
        total_registros,
        duplicados,
        casos,
        por_veredito,
        por_tipo,
    }
}

fn estado_de(conf: String, minima: &str) -> Estado {
    if peso_conf(&conf) >= peso_conf(minima) {
        Estado::Alta
    } else {
        Estado::Rebaixado(conf)
    }
}

fn contagem(r: &Relatorio<'_>, veredito: &str) -> Contagens {
    r.por_veredito.get(veredito).cloned().unwrap_or_default()
}

fn falsos_positivos_alta(r: &Relatorio<'_>) -> BTreeMap<String, u64> {
    let mut out: BTreeMap<String, u64> = BTreeMap::new();
    for c in &r.casos {
        if c.verificado.veredito == "falso-positivo" && c.estado == Estado::Alta {
            *out.entry(c.verificado.chave.0.clone()).or_insert(0) += 1;
        }
    }
    out
}

fn erros_de_captura_alta(r: &Relatorio<'_>) -> u64 {
    r.casos
        .iter()
        .filter(|c| c.verificado.veredito == "erro-de-captura" && c.estado == Estado::Alta)
        .count() as u64
}

fn total_fp_alta(por_tipo: &BTreeMap<String, u64>) -> u64 {
    por_tipo.values().sum()
}

#[derive(Clone)]
struct LinhaBase {
    fp_alta: u64,
    por_tipo: BTreeMap<String, u64>,
    captura_alta: Option<u64>,
    confirmados_fora: BTreeSet<String>,
}

fn carregar_linha_base(path: &Path) -> Result<LinhaBase, String> {
    let texto = std::fs::read_to_string(path)
        .map_err(|e| format!("não foi possível ler {}: {e}", path.display()))?;
    let v: Value = serde_json::from_str(&texto)
        .map_err(|e| format!("{}: JSON inválido: {e}", path.display()))?;
    let fp_alta = v
        .get("falso_positivo_em_alta")
        .and_then(Value::as_u64)
        .ok_or_else(|| format!("{} sem `falso_positivo_em_alta` numérico", path.display()))?;
    let mut por_tipo = BTreeMap::new();
    if let Some(obj) = v.get("por_tipo").and_then(Value::as_object) {
        for (k, x) in obj {
            let Some(n) = x.as_u64() else {
                return Err(format!("{}: por_tipo.{k} não é número", path.display()));
            };
            por_tipo.insert(k.clone(), n);
        }
    }
    let captura_alta = v.get("erro_de_captura_em_alta").and_then(Value::as_u64);
    let mut confirmados_fora = BTreeSet::new();
    if let Some(arr) = v.get("confirmados_fora_de_alta").and_then(Value::as_array) {
        for x in arr {
            let Some(s) = x.as_str() else {
                return Err(format!(
                    "{}: confirmados_fora_de_alta deve conter strings",
                    path.display()
                ));
            };
            confirmados_fora.insert(s.to_string());
        }
    }
    Ok(LinhaBase {
        fp_alta,
        por_tipo,
        captura_alta,
        confirmados_fora,
    })
}

fn gravar_linha_base(
    path: &Path,
    por_tipo: &BTreeMap<String, u64>,
    captura_alta: u64,
    confirmados_fora: &BTreeSet<String>,
) -> Result<(), String> {
    if let Some(pai) = path.parent().filter(|p| !p.as_os_str().is_empty()) {
        std::fs::create_dir_all(pai)
            .map_err(|e| format!("não foi possível criar {}: {e}", pai.display()))?;
    }
    let v = json!({
        "versao": 2,
        "criterio": "catraca: falha se um confirmado fora de `confirmados_fora_de_alta` sai de alta (ou do teto do tipo), se falsos positivos em alta crescem no total ou por tipo, ou se erros de captura em alta crescem; reduções são sempre aceitas",
        "falso_positivo_em_alta": total_fp_alta(por_tipo),
        "por_tipo": por_tipo,
        "erro_de_captura_em_alta": captura_alta,
        "confirmados_fora_de_alta": confirmados_fora,
    });
    let texto = serde_json::to_string_pretty(&v).map_err(|e| e.to_string())?;
    std::fs::write(path, format!("{texto}\n"))
        .map_err(|e| format!("não foi possível gravar {}: {e}", path.display()))
}

#[expect(
    clippy::cast_precision_loss,
    reason = "contagens do dourado e da varredura ficam muito abaixo de 2^52"
)]
fn pct(parte: usize, total: usize) -> f64 {
    if total == 0 {
        0.0
    } else {
        100.0 * parte as f64 / total as f64
    }
}

fn encurtar(s: &str, max: usize) -> String {
    let mut it = s.chars();
    let out: String = it.by_ref().take(max).collect();
    if it.next().is_some() {
        format!("{out}…")
    } else {
        out
    }
}

fn descrever_caso(c: &Caso<'_>) -> String {
    let (tipo, path, trecho) = &c.verificado.chave;
    let via = match &c.correspondencia {
        Some(Correspondencia::Fallback(m)) => format!(" (fallback: {m})"),
        _ => String::new(),
    };
    match &c.estado {
        Estado::Rebaixado(conf) => format!(
            "id {} [rebaixado para {}]{} {} {} — {}",
            c.verificado.id,
            conf,
            via,
            tipo,
            path,
            encurtar(trecho, 180)
        ),
        _ => format!(
            "id {} [{}]{} {} {} — {}",
            c.verificado.id,
            c.estado.nome(),
            via,
            tipo,
            path,
            encurtar(trecho, 180)
        ),
    }
}

#[expect(
    clippy::too_many_lines,
    reason = "relatório de texto linear: cada bloco imprime uma seção, na ordem em que aparece"
)]
fn imprimir(r: &Relatorio<'_>, linha_base: Option<&LinhaBase>) {
    let confirmado = contagem(r, "confirmado");
    let fp = contagem(r, "falso-positivo");
    let captura = contagem(r, "erro-de-captura");
    let inconclusivo = contagem(r, "inconclusivo");
    let conf_presentes = confirmado.total - confirmado.ausente;
    let fp_atual = fp.alta as u64;

    println!("Avaliação do conjunto dourado");
    println!(
        "registros: {} ({} únicos; {} duplicados ignorados pela chave tipo/path/trecho)",
        r.total_registros,
        r.casos.len(),
        r.duplicados
    );
    println!();
    println!("confirmados presentes no checkout: {conf_presentes}");
    println!(
        "  em alta ou no teto do tipo: {} ({:.1}%)",
        confirmado.alta,
        pct(confirmado.alta, conf_presentes)
    );
    println!("  rebaixados:    {}", confirmado.rebaixado);
    println!("  perdidos:      {}", confirmado.perdido);
    println!("  ausentes do checkout (ignorados): {}", confirmado.ausente);

    let fallbacks: Vec<&Caso<'_>> = r
        .casos
        .iter()
        .filter(|c| matches!(c.correspondencia, Some(Correspondencia::Fallback(_))))
        .collect();
    if !fallbacks.is_empty() {
        println!();
        println!(
            "correspondências aproximadas (fallback): {}",
            fallbacks.len()
        );
        for c in &fallbacks {
            let Some(corr) = c.correspondencia.as_ref() else {
                continue;
            };
            let mec = corr.nome();
            println!(
                "  - id {} [{}] {} {} — {}",
                c.verificado.id,
                mec,
                c.verificado.chave.0,
                c.verificado.chave.1,
                encurtar(&c.verificado.chave.2, 120)
            );
        }
    }

    println!();
    println!("falsos positivos conhecidos ainda em alta: {fp_atual}");
    if let Some(base) = linha_base {
        println!("  linha de base: {}", base.fp_alta);
        if !base.por_tipo.is_empty() {
            let tipos = base
                .por_tipo
                .iter()
                .map(|(tipo, n)| format!("{tipo}={n}"))
                .collect::<Vec<_>>()
                .join(", ");
            println!("  linha de base por tipo: {tipos}");
        }
    } else {
        println!("  linha de base: não informada (sem portão de regressão)");
    }
    println!(
        "erros de captura ainda em alta: {} de {} presentes",
        captura.alta,
        captura.total - captura.ausente
    );
    if let Some(base) = linha_base {
        if let Some(b) = base.captura_alta {
            println!("  linha de base: {b}");
        }
    }
    println!(
        "inconclusivos ainda em alta: {} de {} presentes",
        inconclusivo.alta,
        inconclusivo.total - inconclusivo.ausente
    );
    println!();
    println!("por tipo:");
    println!("  tipo                           total  ausente  conf/alta  conf/rebaix.  conf/perdido  fp/alta");
    for (tipo, c) in &r.por_tipo {
        let do_tipo = |veredito: &str, estado: fn(&Estado) -> bool| {
            r.casos
                .iter()
                .filter(|x| {
                    x.verificado.veredito == veredito
                        && x.verificado.chave.0 == *tipo
                        && estado(&x.estado)
                })
                .count()
        };
        let conf_alta = do_tipo("confirmado", |e| *e == Estado::Alta);
        let conf_rebaixado = do_tipo("confirmado", |e| matches!(e, Estado::Rebaixado(_)));
        let conf_perdido = do_tipo("confirmado", |e| *e == Estado::Perdido);
        let fp_tipo = do_tipo("falso-positivo", |e| *e == Estado::Alta);
        println!(
            "  {tipo:<30} {:>5} {:>8} {:>9} {:>13} {:>13} {:>7}",
            c.total, c.ausente, conf_alta, conf_rebaixado, conf_perdido, fp_tipo
        );
    }

    let problemas_conf: Vec<&Caso<'_>> = r
        .casos
        .iter()
        .filter(|c| {
            c.verificado.veredito == "confirmado"
                && matches!(&c.estado, Estado::Perdido | Estado::Rebaixado(_))
        })
        .collect();
    if !problemas_conf.is_empty() {
        println!();
        println!("confirmados fora de alta:");
        for c in problemas_conf {
            let tolerado =
                linha_base.is_some_and(|b| b.confirmados_fora.contains(&c.verificado.ref_base()));
            let marca = if tolerado {
                " (tolerado pela linha de base)"
            } else {
                ""
            };
            println!("  - {}{marca}", descrever_caso(c));
        }
    }

    if let Some(base) = linha_base {
        let melhoraram: Vec<&Caso<'_>> = r
            .casos
            .iter()
            .filter(|c| {
                c.verificado.veredito == "confirmado"
                    && c.estado == Estado::Alta
                    && base.confirmados_fora.contains(&c.verificado.ref_base())
            })
            .collect();
        if !melhoraram.is_empty() {
            println!();
            println!("confirmados que melhoraram (a linha de base pode ser apertada):");
            for c in melhoraram {
                println!(
                    "  - id {} {} {} — {}",
                    c.verificado.id,
                    c.verificado.chave.0,
                    c.verificado.chave.1,
                    encurtar(&c.verificado.chave.2, 120)
                );
            }
        }
    }
}

/// Campos de proveniência cuja cobertura é informada para os `confirmado`.
const CAMPOS_PROVENIENCIA: [&str; 5] = [
    "fonte_url",
    "evidencia",
    "introduzido_por",
    "corrigido_depois",
    "origem",
];

/// Um campo conta como preenchido quando é texto não vazio; em
/// `corrigido_depois`, "desconhecido" conta como vazio.
fn campo_preenchido(v: &Value, nome: &str) -> bool {
    match v.get(nome) {
        Some(Value::String(s)) => {
            let s = s.trim();
            !s.is_empty() && (nome != "corrigido_depois" || s != "desconhecido")
        }
        Some(Value::Null) | None => false,
        Some(_) => true,
    }
}

/// (campo, preenchidos, total) sobre os registros `confirmado` do dourado.
fn cobertura_campos(gold_vals: &[Value]) -> Vec<(&'static str, usize, usize)> {
    let confirmados: Vec<&Value> = gold_vals
        .iter()
        .filter(|v| v.get("veredito").and_then(Value::as_str) == Some("confirmado"))
        .collect();
    CAMPOS_PROVENIENCIA
        .iter()
        .map(|&c| {
            let n = confirmados
                .iter()
                .filter(|v| campo_preenchido(v, c))
                .count();
            (c, n, confirmados.len())
        })
        .collect()
}

#[expect(
    clippy::too_many_lines,
    reason = "roteiro da CLI: ler argumentos, carregar, avaliar, imprimir e decidir o portão, em sequência"
)]
fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let cli = match interpretar(&args) {
        Ok(c) => c,
        Err(e) => {
            eprintln!("{e}");
            std::process::exit(2);
        }
    };
    let Cli::Avaliar {
        achados,
        verificados,
        linha_base,
        gravar_linha_base: gravar_base,
        raiz,
    } = cli
    else {
        eprintln!("{}", uso());
        std::process::exit(0);
    };
    if linha_base.is_some() && gravar_base.is_some() {
        eprintln!("use apenas uma entre --linha-de-base e --gravar-linha-de-base");
        std::process::exit(2);
    }

    let resultado = (|| -> Result<i32, String> {
        let scan_vals = ler_jsonl(&achados)?;
        let gold_vals = ler_jsonl(&verificados)?;
        let scan = indexar_scan(&scan_vals)?;
        let (gold, duplicados) = verificados_unicos(&gold_vals)?;
        let rel = avaliar_dados(&scan, &gold, gold_vals.len(), duplicados, &raiz);
        let fp_por_tipo = falsos_positivos_alta(&rel);
        let captura_alta = erros_de_captura_alta(&rel);
        let confirmados_fora: BTreeSet<String> = rel
            .casos
            .iter()
            .filter(|c| {
                c.verificado.veredito == "confirmado"
                    && matches!(&c.estado, Estado::Perdido | Estado::Rebaixado(_))
            })
            .map(|c| c.verificado.ref_base())
            .collect();

        let base = if let Some(p) = &gravar_base {
            gravar_linha_base(p, &fp_por_tipo, captura_alta, &confirmados_fora)?;
            Some(carregar_linha_base(p)?)
        } else if let Some(p) = &linha_base {
            Some(carregar_linha_base(p)?)
        } else {
            None
        };

        imprimir(&rel, base.as_ref());

        println!("\ncobertura dos campos nos registros confirmado do dourado:");
        for (campo, n, total) in cobertura_campos(&gold_vals) {
            let pct = pct(n, total);
            println!("  {campo:<17} {n:>4} de {total} ({pct:.1}%)");
        }

        let fp_atual = total_fp_alta(&fp_por_tipo);
        let mut falhas = Vec::new();

        let novos_fora: Vec<&Caso<'_>> = rel
            .casos
            .iter()
            .filter(|c| {
                c.verificado.veredito == "confirmado"
                    && matches!(&c.estado, Estado::Perdido | Estado::Rebaixado(_))
                    && base
                        .as_ref()
                        .is_none_or(|b| !b.confirmados_fora.contains(&c.verificado.ref_base()))
            })
            .collect();
        if !novos_fora.is_empty() {
            let refs: Vec<String> = novos_fora.iter().map(|c| c.verificado.ref_base()).collect();
            let listagem = if refs.len() > 30 {
                format!("{}, … e mais {}", refs[..30].join(", "), refs.len() - 30)
            } else {
                refs.join(", ")
            };
            falhas.push(format!(
                "{} confirmado(s) fora da linha de base saíram de alta ou desapareceram: {}",
                novos_fora.len(),
                listagem
            ));
        }

        if let Some(b) = &base {
            if fp_atual > b.fp_alta {
                falhas.push(format!(
                    "falsos positivos conhecidos em alta subiram de {} para {fp_atual}",
                    b.fp_alta
                ));
            }
            for (tipo, n) in &fp_por_tipo {
                let permitido = b.por_tipo.get(tipo).copied().unwrap_or(0);
                if *n > permitido {
                    falhas.push(format!(
                        "falsos positivos de {tipo} em alta subiram de {permitido} para {n}"
                    ));
                }
            }
            if let Some(captura_base) = b.captura_alta {
                if captura_alta > captura_base {
                    falhas.push(format!(
                        "erros de captura em alta subiram de {captura_base} para {captura_alta}"
                    ));
                }
            }
        }

        if falhas.is_empty() {
            println!("\nportão de regressão: ok");
            Ok(0)
        } else {
            println!("\nportão de regressão: FALHOU");
            for f in falhas {
                println!("  - {f}");
            }
            Ok(1)
        }
    })();

    match resultado {
        Ok(code) => std::process::exit(code),
        Err(e) => {
            eprintln!("{e}");
            std::process::exit(2);
        }
    }
}

#[cfg(test)]
mod tests {
    #[test]
    fn cobertura_conta_so_confirmados_e_ignora_desconhecido() {
        let gold = vec![
            serde_json::json!({"veredito": "confirmado", "fonte_url": "u", "evidencia": "e",
                "introduzido_por": null, "corrigido_depois": "desconhecido", "origem": "lei"}),
            serde_json::json!({"veredito": "confirmado", "fonte_url": "", "evidencia": "e",
                "introduzido_por": "Lei 1", "corrigido_depois": "não"}),
            serde_json::json!({"veredito": "falso-positivo", "fonte_url": "u", "evidencia": "e",
                "introduzido_por": "Lei 2", "corrigido_depois": "não", "origem": "lei"}),
        ];
        let cob: std::collections::BTreeMap<_, _> = super::cobertura_campos(&gold)
            .into_iter()
            .map(|(c, n, t)| (c, (n, t)))
            .collect();
        assert_eq!(cob["fonte_url"], (1, 2));
        assert_eq!(cob["evidencia"], (2, 2));
        assert_eq!(cob["introduzido_por"], (1, 2));
        assert_eq!(cob["corrigido_depois"], (1, 2));
        assert_eq!(cob["origem"], (1, 2));
    }

    use super::*;

    fn scan_json(tipo: &str, path: &str, trecho: &str, conf: &str) -> Value {
        json!({"tipo": tipo, "path": path, "trecho": trecho, "confianca": conf})
    }

    fn gold_json(id: u64, tipo: &str, path: &str, trecho: &str, veredito: &str) -> Value {
        json!({"id": id, "tipo": tipo, "norma_arquivo": path, "trecho": trecho, "veredito": veredito})
    }

    struct Fixture {
        dir: PathBuf,
    }

    impl Fixture {
        fn nova() -> Self {
            let dir = std::env::temp_dir().join(format!(
                "formal-avaliar-test-{}-{:?}",
                std::process::id(),
                std::thread::current().id()
            ));
            std::fs::create_dir_all(dir.join("federal")).unwrap();
            std::fs::write(dir.join("federal/x.md"), "norma").unwrap();
            Self { dir }
        }
    }

    impl Drop for Fixture {
        fn drop(&mut self) {
            let _ = std::fs::remove_dir_all(&self.dir);
        }
    }

    fn avaliar(scan: &[Value], gold: &[Value], f: &Fixture) -> Relatorio<'static> {
        let idx = indexar_scan(scan).unwrap();
        let (gold, dup) = verificados_unicos(gold).unwrap();
        let gold: &'static _ = Box::leak(gold.into_boxed_slice());
        avaliar_dados(&idx, gold, gold.len(), dup, &f.dir)
    }

    #[test]
    fn confianca_ordena_alta_acima_de_media() {
        assert!(peso_conf("alta") > peso_conf("media"));
        assert!(peso_conf("media") > peso_conf("baixa"));
    }

    #[test]
    fn correspondencia_nao_usa_linha_e_dedupica() {
        let f = Fixture::nova();
        let scan = vec![
            json!({"tipo":"data-impossivel","path":"federal/x.md","trecho":"31 de junho","confianca":"alta","linha":99}),
        ];
        let gold_vals = vec![
            gold_json(
                1,
                "data-impossivel",
                "federal/x.md",
                "31 de junho",
                "confirmado",
            ),
            gold_json(
                2,
                "data-impossivel",
                "federal/x.md",
                "31 de junho",
                "confirmado",
            ),
        ];
        let idx = indexar_scan(&scan).unwrap();
        let (gold, dup) = verificados_unicos(&gold_vals).unwrap();
        assert_eq!(dup, 1);
        let rel = avaliar_dados(
            &idx,
            Box::leak(gold.into_boxed_slice()),
            gold_vals.len(),
            dup,
            &f.dir,
        );
        let conf = contagem(&rel, "confirmado");
        assert_eq!(conf.alta, 1);
        assert_eq!(conf.perdido, 0);
    }

    #[test]
    fn melhor_confidence_de_duplicatas_do_scan() {
        let scan = vec![
            scan_json("x", "p", "t", "media"),
            scan_json("x", "p", "t", "alta"),
        ];
        let idx = indexar_scan(&scan).unwrap();
        assert_eq!(
            idx.exato[&("x".into(), "p".into(), "t".into())].melhor_conf,
            "alta"
        );
    }

    #[test]
    fn normalizacao_remove_pontuacao_e_colapsa_espacos() {
        assert_eq!(
            normalizar("Decreto-lei nº 3.763,  de 1941"),
            "decretolei nº 3763 de 1941"
        );
        assert_eq!(normalizar("  R$ 1.000,00  "), "r 100000");
    }

    #[test]
    fn trecho_compativel_por_prefixo() {
        assert!(trecho_compativel(
            "Decreto-lei n 3.763, de 26 de outubro de 1941",
            "decreto-lei n 3.763, de 26 de outubro de 1941, combinado com o art. 10"
        ));
        assert!(!trecho_compativel(
            "inciso II do art. 3º",
            "inciso IV do art. 9º"
        ));
    }

    #[test]
    fn trecho_compativel_por_trinta_caracteres() {
        let a = "R$ 16.597.795,04 (dezesseis milhões, quinhentos e nove e sete mil, setecentos";
        let b = "R$ 16.597.795,04 (dezesseis milhões, quinhentos e nove e sete mil…";
        assert!(trecho_compativel(a, b));
    }

    #[test]
    fn trecho_compativel_ignora_espacos() {
        assert!(trecho_compativel(
            "Lei Federal nº 14.133, de 1º de abril de 2023",
            "Lei Federal nº14.133, de 1º de abril de 2023"
        ));
        assert!(!trecho_compativel(
            "Lei Federal nº 14.133, de 1º de abril de 2023",
            "Lei Federal nº 14.134, de 1º de abril de 2023"
        ));
    }

    #[test]
    fn limites_de_faixas_normalizam_milhares_e_zeros() {
        let a = limites_de_faixas("inc:1: ≥ R$ 100,00 e ≤ R$ 300,00; inc:2: ≥ R$ 301,00");
        let b = limites_de_faixas("inc:1: ≥ R$ 100,0 e ≤ R$ 300,0; inc:2: ≥ R$ 301,0");
        assert_eq!(a, b);
        assert!(a.contains("100"));
        assert!(a.contains("300"));
        assert!(a.contains("301"));
    }

    #[test]
    fn limites_de_faixas_diferenciam_percentual() {
        let a = limites_de_faixas("inc:1: ≥ 25,60%");
        assert!(a.contains("25,6%"));
        assert!(!a.contains("25,6"));
    }

    #[test]
    fn fallback_casa_trecho_deslocado_mesmo_tipo_e_path() {
        let f = Fixture::nova();
        let scan = vec![scan_json(
            "interna-inexistente",
            "federal/x.md",
            "inciso II do § 4º deste artigo, na redação dada",
            "alta",
        )];
        let gold = vec![gold_json(
            7,
            "interna-inexistente",
            "federal/x.md",
            "inciso II do § 4º deste artigo",
            "confirmado",
        )];
        let rel = avaliar(&scan, &gold, &f);
        let conf = contagem(&rel, "confirmado");
        assert_eq!(
            conf.alta, 1,
            "perdido={} rebaixado={}",
            conf.perdido, conf.rebaixado
        );
        assert!(matches!(
            rel.casos[0].correspondencia,
            Some(Correspondencia::Fallback(_))
        ));
    }

    #[test]
    fn fallback_nao_reusa_achado_para_dois_dourados() {
        let f = Fixture::nova();
        let scan = vec![scan_json(
            "interna-inexistente",
            "federal/x.md",
            "inciso II do art. 3º desta lei complementar",
            "alta",
        )];
        let gold = vec![
            gold_json(
                7,
                "interna-inexistente",
                "federal/x.md",
                "inciso II do art. 3º desta lei",
                "confirmado",
            ),
            gold_json(
                8,
                "interna-inexistente",
                "federal/x.md",
                "inciso II do art. 3º desta lei complementar",
                "confirmado",
            ),
        ];
        let rel = avaliar(&scan, &gold, &f);
        let conf = contagem(&rel, "confirmado");
        assert_eq!(
            conf.alta, 1,
            "um único achado não pode cobrir dois registros"
        );
        assert_eq!(conf.perdido, 1);
    }

    #[test]
    fn fallback_extenso_casa_por_algarismos() {
        let f = Fixture::nova();
        let scan = vec![
            json!({"tipo":"extenso-divergente","path":"federal/x.md","trecho":"R$ 105,50 (cento e cinco reais e cinquenta centavos)","confianca":"alta","algarismos":"R$ 105,50"}),
        ];
        let gold = vec![
            json!({"id":9,"tipo":"extenso-divergente","norma_arquivo":"federal/x.md","trecho":"R$ 105,50 (cento e cinco e cinco reais e cinqüenta centavos)","veredito":"confirmado","algarismos":"R$ 105,50"}),
        ];
        let rel = avaliar(&scan, &gold, &f);
        assert_eq!(contagem(&rel, "confirmado").alta, 1);
        assert!(matches!(
            rel.casos[0].correspondencia,
            Some(Correspondencia::Fallback("algarismos"))
        ));
    }

    #[test]
    fn fallback_faixas_casa_por_conjunto_de_limites() {
        let f = Fixture::nova();
        let scan = vec![scan_json(
            "faixas-lacuna-fronteira",
            "federal/x.md",
            "inc:1: ≥ R$ 100,00 e ≤ R$ 300,00; inc:2: ≥ R$ 301,00 e ≤ R$ 600,00",
            "media",
        )];
        let gold = vec![gold_json(
            10,
            "faixas-lacuna-fronteira",
            "federal/x.md",
            "inc:1: ≥ R$ 100,0 e ≤ R$ 300,00 ; inc:2: ≥ R$ 301,00 e ≤ R$ 600,0",
            "confirmado",
        )];
        let rel = avaliar(&scan, &gold, &f);
        assert_eq!(contagem(&rel, "confirmado").alta, 1);
        assert!(matches!(
            rel.casos[0].correspondencia,
            Some(Correspondencia::Fallback("limites-de-faixas"))
        ));
    }

    #[test]
    fn readme_do_dourado_informa_o_total_de_registros() {
        let dir = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("avaliacao");
        let total = std::fs::read_to_string(dir.join("verificados.jsonl"))
            .unwrap()
            .lines()
            .filter(|l| !l.trim().is_empty())
            .count();
        // O número vem de results/counts.json por marcador (exportar_erros.py),
        // com separador de milhar em ponto.
        let digitos = total.to_string();
        let mut total_fmt = String::new();
        for (i, c) in digitos.chars().enumerate() {
            if i > 0 && (digitos.len() - i) % 3 == 0 {
                total_fmt.push('.');
            }
            total_fmt.push(c);
        }
        let readme = std::fs::read_to_string(dir.join("README.md")).unwrap();
        assert!(
            readme.contains(&format!(
                "conjunto dourado com <!-- n:dourado.registros -->{total_fmt}<!-- /n --> achados"
            )),
            "avaliacao/README.md deve informar {total_fmt} achados no marcador dourado.registros"
        );
    }

    #[test]
    fn id_e_unico_por_tipo_e_nao_no_dourado_inteiro() {
        let gold = [
            gold_json(
                7,
                "data-impossivel",
                "federal/x.md",
                "31 de junho",
                "confirmado",
            ),
            gold_json(
                7,
                "citacao-data",
                "federal/x.md",
                "Lei nº 1, de 2 de março de 1990",
                "confirmado",
            ),
        ];
        let (verificados, _) = verificados_unicos(&gold).unwrap();
        let refs: Vec<_> = verificados.iter().map(Verificado::ref_base).collect();
        assert_eq!(refs, ["data-impossivel:7", "citacao-data:7"]);
        let repetido = [
            gold[0].clone(),
            gold_json(
                7,
                "data-impossivel",
                "federal/x.md",
                "30 de fevereiro",
                "confirmado",
            ),
        ];
        assert!(verificados_unicos(&repetido).is_err());
    }

    #[test]
    fn minimo_de_confianca_explicito_exige_deteccao_e_preserva_a_catraca_de_fp() {
        let trecho = "85% (oitenta e seis por cento)";
        let path = "estaduais/GO/br-go-norma-108381.md";
        let mut gold = gold_json(15, "extenso-divergente", path, trecho, "confirmado");
        gold["confianca_minima"] = json!("media");
        let (verificados, _) = verificados_unicos(&[gold.clone()]).unwrap();
        assert_eq!(
            estado_de("media".into(), verificados[0].confianca_minima),
            Estado::Alta
        );
        assert_eq!(
            estado_de("baixa".into(), verificados[0].confianca_minima),
            Estado::Rebaixado("baixa".into())
        );
        gold["veredito"] = json!("falso-positivo");
        assert!(verificados_unicos(&[gold]).is_err());
    }

    #[expect(
        clippy::too_many_lines,
        reason = "teste de cenário com fixture JSON literal extensa"
    )]
    #[test]
    fn confirmado_no_teto_do_tipo_nao_e_rebaixado() {
        let f = Fixture::nova();
        let scan = vec![
            scan_json(
                "faixas-lacuna-fronteira",
                "federal/x.md",
                "inc:1: ≥ R$ 100,00",
                "media",
            ),
            scan_json(
                "citacao-data",
                "federal/x.md",
                "Lei nº 1.234, de 5 de março de 1990",
                "media",
            ),
            scan_json(
                "remissao-nao-vigente",
                "federal/x.md",
                "art. 65 da Lei nº 8.666",
                "baixa",
            ),
            scan_json(
                "remissao-nao-vigente",
                "federal/x.md",
                "art. 66 da Lei nº 8.666",
                "baixa",
            ),
            scan_json(
                "conflito-constitucional",
                "federal/x.md",
                "compulsoriamente, aos setenta anos de idade",
                "media",
            ),
            scan_json(
                "conflito-constitucional",
                "federal/x.md",
                "vedada a reeleição",
                "baixa",
            ),
        ];
        let gold = vec![
            gold_json(
                11,
                "faixas-lacuna-fronteira",
                "federal/x.md",
                "inc:1: ≥ R$ 100,00",
                "confirmado",
            ),
            gold_json(
                12,
                "citacao-data",
                "federal/x.md",
                "Lei nº 1.234, de 5 de março de 1990",
                "confirmado",
            ),
            {
                let mut g = gold_json(
                    13,
                    "remissao-nao-vigente",
                    "federal/x.md",
                    "art. 65 da Lei nº 8.666",
                    "confirmado",
                );
                g["confianca_minima"] = json!("baixa");
                g
            },
            gold_json(
                14,
                "remissao-nao-vigente",
                "federal/x.md",
                "art. 66 da Lei nº 8.666",
                "confirmado",
            ),
            gold_json(
                15,
                "conflito-constitucional",
                "federal/x.md",
                "compulsoriamente, aos setenta anos de idade",
                "confirmado",
            ),
            gold_json(
                16,
                "conflito-constitucional",
                "federal/x.md",
                "vedada a reeleição",
                "confirmado",
            ),
        ];
        let rel = avaliar(&scan, &gold, &f);
        let caso_faixas = rel.casos.iter().find(|c| c.verificado.id == "11").unwrap();
        let caso_citacao = rel.casos.iter().find(|c| c.verificado.id == "12").unwrap();
        assert_eq!(
            caso_faixas.estado,
            Estado::Alta,
            "fronteira em media está no teto"
        );
        assert!(
            matches!(&caso_citacao.estado, Estado::Rebaixado(_)),
            "citacao-data em media é rebaixado: teto é alta"
        );
        let caso_remissao = rel.casos.iter().find(|c| c.verificado.id == "13").unwrap();
        assert_eq!(
            caso_remissao.estado,
            Estado::Alta,
            "remissao-nao-vigente com confianca_minima baixa é coberta em baixa"
        );
        let sem_minima = rel.casos.iter().find(|c| c.verificado.id == "14").unwrap();
        assert!(
            matches!(&sem_minima.estado, Estado::Rebaixado(_)),
            "remissao-nao-vigente sem confianca_minima tem teto alta"
        );
        let caso_conflito = rel.casos.iter().find(|c| c.verificado.id == "15").unwrap();
        assert_eq!(
            caso_conflito.estado,
            Estado::Alta,
            "conflito-constitucional em media está no teto"
        );
        let caso_conflito_baixa = rel.casos.iter().find(|c| c.verificado.id == "16").unwrap();
        assert!(
            matches!(&caso_conflito_baixa.estado, Estado::Rebaixado(_)),
            "conflito-constitucional em baixa fica abaixo do teto"
        );
    }

    #[test]
    fn catraca_tolera_conhecidos_e_rejeita_novos() {
        let dir = std::env::temp_dir().join(format!("formal-base-test-{}", std::process::id()));
        let base_path = dir.join("base.json");
        std::fs::create_dir_all(&dir).unwrap();
        let mut fora = BTreeSet::new();
        fora.insert("extenso-divergente:59".to_string());
        gravar_linha_base(&base_path, &BTreeMap::new(), 3, &fora).unwrap();
        let base = carregar_linha_base(&base_path).unwrap();
        assert_eq!(base.captura_alta, Some(3));
        assert!(base.confirmados_fora.contains("extenso-divergente:59"));
        assert!(!base.confirmados_fora.contains("extenso-divergente:60"));
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn linha_base_antiga_sem_campos_novos_carrega() {
        let dir = std::env::temp_dir().join(format!("formal-base-v1-test-{}", std::process::id()));
        std::fs::create_dir_all(&dir).unwrap();
        let p = dir.join("base.json");
        std::fs::write(
            &p,
            r#"{"versao":1,"criterio":"x","falso_positivo_em_alta":30,"por_tipo":{"citacao-data":7}}"#,
        )
        .unwrap();
        let base = carregar_linha_base(&p).unwrap();
        assert_eq!(base.fp_alta, 30);
        assert_eq!(base.captura_alta, None);
        assert!(base.confirmados_fora.is_empty());
        let _ = std::fs::remove_dir_all(&dir);
    }
}
