//! Avalia uma varredura do `formal` contra o conjunto dourado verificado manualmente.
//!
//! A correspondência é pela chave estável `(tipo, path, trecho)`, nunca pela linha:
//! edições no texto da norma podem deslocar o achado sem que ele deixe de ser o mesmo.

use serde_json::{json, Value};
use std::collections::{BTreeMap, HashMap, HashSet};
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

fn uso() -> &'static str {
    "uso: avaliar ACHADOS.jsonl VERIFICADOS.jsonl [opções]\n\
     avalia ACHADOS contra o conjunto dourado pela chave (tipo, path, trecho).\n\n\
     opções:\n\
       --linha-de-base ARQ        compara falsos positivos em alta com a linha de base\n\
       --gravar-linha-de-base ARQ grava uma nova linha de base e a usa na avaliação\n\
       --raiz DIR                 raiz do checkout para testar a presença das normas\n\
       -h, --help                 mostra este uso\n\n\
     código de saída 1: confirmado presente no checkout saiu de `alta` ou há mais\n\
     falsos positivos conhecidos em alta do que a linha de base permite."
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

#[derive(Default)]
struct ResumoScan {
    melhor_conf: String,
    ocorrencias: usize,
}

fn indexar_scan(vals: &[Value]) -> Result<HashMap<Chave, ResumoScan>, String> {
    let mut out: HashMap<Chave, ResumoScan> = HashMap::new();
    for v in vals {
        let k = chave_achado(v)?;
        let conf = campo(v, "confianca", "achado")?;
        let e = out.entry(k).or_default();
        e.ocorrencias += 1;
        if e.melhor_conf.is_empty() || peso_conf(conf) > peso_conf(&e.melhor_conf) {
            e.melhor_conf = conf.to_string();
        }
    }
    Ok(out)
}

#[derive(Clone)]
struct Verificado {
    id: String,
    veredito: String,
    chave: Chave,
}

fn verificados_unicos(vals: &[Value]) -> Result<(Vec<Verificado>, usize), String> {
    let mut vistos = HashSet::new();
    let mut out = Vec::new();
    let mut duplicados = 0;
    for v in vals {
        let chave = chave_verificado(v)?;
        if !vistos.insert(chave.clone()) {
            duplicados += 1;
            continue;
        }
        let id = v
            .get("id")
            .map(|x| x.to_string())
            .unwrap_or_else(|| "?".into());
        out.push(Verificado {
            id,
            veredito: campo(v, "veredito", "verificado")?.into(),
            chave,
        });
    }
    Ok((out, duplicados))
}

#[derive(Clone, PartialEq, Eq)]
enum Estado {
    Ausente,
    Perdido,
    Rebaixado(String),
    Alta,
}

impl Estado {
    fn nome(&self) -> &'static str {
        match self {
            Estado::Ausente => "ausente",
            Estado::Perdido => "perdido",
            Estado::Rebaixado(_) => "rebaixado",
            Estado::Alta => "alta",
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
    fn add(&mut self, estado: &Estado) {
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

fn avaliar_dados<'a>(
    scan: &HashMap<Chave, ResumoScan>,
    verificados: &'a [Verificado],
    total_registros: usize,
    duplicados: usize,
    raiz: &Path,
) -> Relatorio<'a> {
    let mut casos = Vec::new();
    let mut por_veredito: BTreeMap<String, Contagens> = BTreeMap::new();
    let mut por_tipo: BTreeMap<String, Contagens> = BTreeMap::new();
    for v in verificados {
        let estado = if !caminho_existe(raiz, &v.chave.1) {
            Estado::Ausente
        } else if let Some(a) = scan.get(&v.chave) {
            if a.melhor_conf == "alta" {
                Estado::Alta
            } else {
                Estado::Rebaixado(a.melhor_conf.clone())
            }
        } else {
            Estado::Perdido
        };
        por_veredito
            .entry(v.veredito.clone())
            .or_default()
            .add(&estado);
        por_tipo.entry(v.chave.0.clone()).or_default().add(&estado);
        casos.push(Caso {
            verificado: v,
            estado,
        });
    }
    Relatorio {
        total_registros,
        duplicados,
        casos,
        por_veredito,
        por_tipo,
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

fn total_fp_alta(por_tipo: &BTreeMap<String, u64>) -> u64 {
    por_tipo.values().sum()
}

#[derive(Clone)]
struct LinhaBase {
    fp_alta: u64,
    por_tipo: BTreeMap<String, u64>,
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
    Ok(LinhaBase { fp_alta, por_tipo })
}

fn gravar_linha_base(path: &Path, por_tipo: &BTreeMap<String, u64>) -> Result<(), String> {
    if let Some(pai) = path.parent().filter(|p| !p.as_os_str().is_empty()) {
        std::fs::create_dir_all(pai)
            .map_err(|e| format!("não foi possível criar {}: {e}", pai.display()))?;
    }
    let v = json!({
        "versao": 1,
        "criterio": "número de entradas únicas do conjunto dourado com veredito falso-positivo, presentes no checkout e ainda encontradas com confianca alta",
        "falso_positivo_em_alta": total_fp_alta(por_tipo),
        "por_tipo": por_tipo,
    });
    let texto = serde_json::to_string_pretty(&v).map_err(|e| e.to_string())?;
    std::fs::write(path, format!("{texto}\n"))
        .map_err(|e| format!("não foi possível gravar {}: {e}", path.display()))
}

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
    match &c.estado {
        Estado::Rebaixado(conf) => format!(
            "id {} [rebaixado para {}] {} {} — {}",
            c.verificado.id,
            conf,
            tipo,
            path,
            encurtar(trecho, 180)
        ),
        _ => format!(
            "id {} [{}] {} {} — {}",
            c.verificado.id,
            c.estado.nome(),
            tipo,
            path,
            encurtar(trecho, 180)
        ),
    }
}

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
        "  ainda em alta: {} ({:.1}%)",
        confirmado.alta,
        pct(confirmado.alta, conf_presentes)
    );
    println!("  rebaixados:    {}", confirmado.rebaixado);
    println!("  perdidos:      {}", confirmado.perdido);
    println!("  ausentes do checkout (ignorados): {}", confirmado.ausente);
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
            println!("  - {}", descrever_caso(c));
        }
    }
}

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

        let base = if let Some(p) = &gravar_base {
            gravar_linha_base(p, &fp_por_tipo)?;
            Some(carregar_linha_base(p)?)
        } else if let Some(p) = &linha_base {
            Some(carregar_linha_base(p)?)
        } else {
            None
        };

        imprimir(&rel, base.as_ref());

        let confirmado = contagem(&rel, "confirmado");
        let fp_atual = total_fp_alta(&fp_por_tipo);
        let mut falhas = Vec::new();
        if confirmado.rebaixado + confirmado.perdido > 0 {
            falhas.push(format!(
                "{} confirmado(s) presentes no checkout saíram de alta ({} rebaixado(s), {} perdido(s))",
                confirmado.rebaixado + confirmado.perdido,
                confirmado.rebaixado,
                confirmado.perdido
            ));
        }
        if let Some(b) = &base {
            if fp_atual > b.fp_alta {
                falhas.push(format!(
                    "falsos positivos conhecidos em alta subiram de {} para {fp_atual}",
                    b.fp_alta
                ));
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
    use super::*;

    #[test]
    fn confianca_ordena_alta_acima_de_media() {
        assert!(peso_conf("alta") > peso_conf("media"));
        assert!(peso_conf("media") > peso_conf("baixa"));
    }

    #[test]
    fn correspondencia_nao_usa_linha_e_dedupica() {
        let dir = std::env::temp_dir().join(format!("formal-avaliar-test-{}", std::process::id()));
        std::fs::create_dir_all(dir.join("federal")).unwrap();
        std::fs::write(dir.join("federal/x.md"), "norma").unwrap();
        let scan = vec![
            json!({"tipo":"data-impossivel","path":"federal/x.md","trecho":"31 de junho","confianca":"alta","linha":99}),
        ];
        let gold_vals = vec![
            json!({"id":1,"tipo":"data-impossivel","norma_arquivo":"federal/x.md","trecho":"31 de junho","veredito":"confirmado"}),
            json!({"id":2,"tipo":"data-impossivel","norma_arquivo":"federal/x.md","trecho":"31 de junho","veredito":"confirmado"}),
        ];
        let scan_idx = indexar_scan(&scan).unwrap();
        let (gold, dup) = verificados_unicos(&gold_vals).unwrap();
        assert_eq!(dup, 1);
        let rel = avaliar_dados(&scan_idx, &gold, gold_vals.len(), dup, &dir);
        let conf = contagem(&rel, "confirmado");
        assert_eq!(conf.alta, 1);
        assert_eq!(conf.perdido, 0);
        let _ = std::fs::remove_dir_all(&dir);
    }

    #[test]
    fn melhor_confidence_de_duplicatas_do_scan() {
        let scan = vec![
            json!({"tipo":"x","path":"p","trecho":"t","confianca":"media"}),
            json!({"tipo":"x","path":"p","trecho":"t","confianca":"alta"}),
        ];
        let idx = indexar_scan(&scan).unwrap();
        assert_eq!(
            idx[&("x".into(), "p".into(), "t".into())].melhor_conf,
            "alta"
        );
    }
}
