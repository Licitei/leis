# Brazilian legislation in Markdown

[Complementary Law 214/2025](federal/br-federal-lei-complementar-2025-01-16-214.md), part of Brazil's tax reform, set a deadline of "31 June 2026". June has 30 days, so that date does not exist. The error is in the [official text](https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp214.htm), and the provision was later repealed by Complementary Law 227/2026.

A program finds errors like this; a person checks each one against the official source. So far: <!-- n:erros_confirmados.registros -->706<!-- /n --> confirmed records (<!-- n:erros_confirmados.unicos -->697<!-- /n --> unique cases), each with source link and excerpt in [ERROS.md](ERROS.md). Errors that existed only in our own copy (bad PDF conversion) are kept out of that list.

The collection holds <!-- n:acervo.normas_total -->232.848<!-- /n --> federal, state and municipal acts copied from official sources ([COBERTURA.md](COBERTURA.md)). Coverage is partial and a file here does not mean the act is complete or in force. Missing your city? [Open an issue](https://github.com/Licitei/leis/issues).

## How it works

- Most error types are found by regular expressions and a parser of each act's structure; every case listed in ERROS.md was checked by hand against the official source.
- Only `condicao-impossivel` and `faixas-*` carry a certificate: an SMT-LIB formula emitted by the Rust checker and re-checked with the cvc5 solver. It certifies the arithmetic, not the reading of the text. Kani proves only the date, Roman numeral, currency and interval arithmetic.
- Lean is experimental and separate from detection: it proves properties of hand-written models of a few laws; whether a model matches the law is a human review. Aeneas translates the pure functions that the scan runs (calendar, date validity, validity periods, the interval decisions behind `faixas-*` and `condicao-impossivel`, and the weekend extension of deadlines in art. 183 of Law 14.133) into Lean, and Lean proves that, for inputs in the stated ranges, they compute the same as those models. This covers only those functions, not the detection of errors.

How the checker works, what is and is not proved, and how to reproduce everything from scratch with pinned tool versions: [scripts/formal/README.md](scripts/formal/README.md#reproduzir-do-zero) (in Portuguese). Similar projects and credits: [README.md](README.md#projetos-parecidos-e-créditos).

## License

Code and organization under [MIT](LICENSE). Official legislative texts are not subject to copyright in Brazil (Law 9,610/1998, art. 8, IV).
