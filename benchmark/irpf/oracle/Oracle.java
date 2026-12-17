import com.google.gson.*;
import java.math.BigDecimal;
import java.nio.file.*;
import java.util.*;
import serpro.ppgd.irpf.calculos.*;
import serpro.ppgd.irpf.negocio.*;
import serpro.ppgd.irpf.negocio.dependentes.*;
import serpro.ppgd.irpf.negocio.pagamentos.*;
import serpro.ppgd.irpf.negocio.rendacm.*;
import serpro.ppgd.irpf.negocio.rendpf.*;
import serpro.ppgd.irpf.negocio.rendpj.*;
import serpro.ppgd.irpf.negocio.resumo.*;
import serpro.ppgd.irpf.negocio.tabelas.*;
import serpro.ppgd.negocio.*;

/**
 * Driver headless sobre as classes de negócio do PGD IRPF 2026 (Receita Federal, v1.5).
 *
 * Nunca versiona o programa da Receita nem código descompilado dele: o runner
 * (`benchmark/irpf/executar.py`) baixa `IRPF2026-1.5.zip` fora da árvore git,
 * confere o SHA-256 e compila/executa este arquivo com `-Djava.awt.headless=true`.
 */
public class Oracle {
  static String brl(JsonElement e) {
    BigDecimal b = e.getAsBigDecimal().setScale(2, java.math.RoundingMode.HALF_UP);
    return b.toPlainString().replace('.', ',');
  }

  static String num(Valor v) {
    if (v == null || v.naoFormatado() == null || v.naoFormatado().isBlank()) {
      return "0.00";
    }
    return v.naoFormatado().replace(".", "").replace(',', '.');
  }

  static String cpf(int seed) {
    int[] d = new int[11];
    String base = String.format("%09d", 100000000 + (seed * 7919) % 800000000);
    for (int i = 0; i < 9; i++) d[i] = base.charAt(i) - '0';
    int s = 0;
    for (int i = 0; i < 9; i++) s += d[i] * (10 - i);
    int r = (s * 10) % 11;
    d[9] = r == 10 ? 0 : r;
    s = 0;
    for (int i = 0; i < 10; i++) s += d[i] * (11 - i);
    r = (s * 10) % 11;
    d[10] = r == 10 ? 0 : r;
    StringBuilder sb = new StringBuilder();
    for (int x : d) sb.append(x);
    return sb.toString();
  }

  static void recalc(DeclaracaoIRPF d) {
    for (int k = 0; k < 3; k++) {
      d.getModeloCompleta().resumoRendimentosTributaveis();
      d.getModeloCompleta().resumoCalculoImposto();
      d.getModeloCompleta().resumoOutrasInformacoes();
      d.getModeloSimplificada().resumoRendimentosTributaveis();
      d.getModeloSimplificada().resumoCalculoImposto();
      d.getModeloSimplificada().resumoOutrasInformacoes();
      d.getResumo()
          .getRendimentosTributaveisDeducoes()
          .getTotalRendimentos()
          .setConteudo(d.getModeloCompleta().getTotalRendimentos());
      CalculosPagamentos.calculaTotalContribuicaoEstatico(d);
    }
  }

  static JsonObject run(JsonObject c) {
    IdentificadorDeclaracao id = new IdentificadorDeclaracao();
    id.getCpf().setConteudo(cpf(1));
    id.getExercicio().setConteudo("2026");
    id.getTipoDeclaracao().setConteudo("0");
    DeclaracaoIRPF d = new DeclaracaoIRPF(id);
    if (c.has("nascimento")) {
      d.getContribuinte().getDataNascimento().setConteudo(c.get("nascimento").getAsString());
    }

    // Dependentes (mapa nome -> CPF determinístico para vincular rendimentos de dependentes)
    Map<String, String> depCpfs = new LinkedHashMap<>();
    int dn = 0;
    if (c.has("dependentes")) {
      for (JsonElement e : c.getAsJsonArray("dependentes")) {
        JsonObject o = e.getAsJsonObject();
        Dependente dep = new Dependente(d);
        dep.getCodigo().setConteudo(o.has("codigo") ? o.get("codigo").getAsString() : "21");
        String nome = o.get("nome").getAsString();
        String depCpf = cpf(100 + (++dn));
        depCpfs.put(nome, depCpf);
        dep.getNome().setConteudo(nome);
        dep.getCpfDependente().setConteudo(depCpf);
        dep.getDataNascimento().setConteudo(o.get("nascimento").getAsString());
        d.getDependentes().add(dep);
      }
    }

    // Rendimentos PJ do titular
    int n = 0;
    if (c.has("rendimentos_pj")) {
      for (JsonElement e : c.getAsJsonArray("rendimentos_pj")) {
        JsonObject o = e.getAsJsonObject();
        RendPJTitular r = d.getColecaoRendPJTitular().instanciaNovoObjeto();
        r.getNIFontePagadora()
            .setConteudo(o.has("cnpj") ? o.get("cnpj").getAsString() : "11222333000181");
        r.getNomeFontePagadora().setConteudo("FONTE " + (++n));
        r.getRendRecebidoPJ().setConteudo(brl(o.get("rendimento")));
        if (o.has("prev_oficial")) r.getContribuicaoPrevOficial().setConteudo(brl(o.get("prev_oficial")));
        if (o.has("irrf")) r.getImpostoRetidoFonte().setConteudo(brl(o.get("irrf")));
        if (o.has("decimo_terceiro")) r.getDecimoTerceiro().setConteudo(brl(o.get("decimo_terceiro")));
        if (o.has("irrf_13")) r.getIRRFDecimoTerceiro().setConteudo(brl(o.get("irrf_13")));
        d.getColecaoRendPJTitular().add(r);
      }
    }

    // Rendimentos PJ de dependentes
    if (c.has("rendimentos_pj_dependentes")) {
      for (JsonElement e : c.getAsJsonArray("rendimentos_pj_dependentes")) {
        JsonObject o = e.getAsJsonObject();
        RendPJDependente r = d.getColecaoRendPJDependente().instanciaNovoObjeto();
        String depNome = o.get("dependente").getAsString();
        String depCpf = depCpfs.get(depNome);
        if (depCpf == null) {
          throw new IllegalArgumentException("dependente desconhecido em rendimentos_pj_dependentes: " + depNome);
        }
        r.getCpfDependente().setConteudo(depCpf);
        r.getNIFontePagadora()
            .setConteudo(o.has("cnpj") ? o.get("cnpj").getAsString() : "11222333000181");
        r.getNomeFontePagadora().setConteudo("FONTE DEP " + (++n));
        r.getRendRecebidoPJ().setConteudo(brl(o.get("rendimento")));
        if (o.has("prev_oficial")) r.getContribuicaoPrevOficial().setConteudo(brl(o.get("prev_oficial")));
        if (o.has("irrf")) r.getImpostoRetidoFonte().setConteudo(brl(o.get("irrf")));
        if (o.has("decimo_terceiro")) r.getDecimoTerceiro().setConteudo(brl(o.get("decimo_terceiro")));
        if (o.has("irrf_13")) r.getIRRFDecimoTerceiro().setConteudo(brl(o.get("irrf_13")));
        d.getColecaoRendPJDependente().add(r);
      }
    }

    // Carnê-leão do titular
    if (c.has("carne_leao")) {
      for (JsonElement e : c.getAsJsonArray("carne_leao")) {
        JsonObject o = e.getAsJsonObject();
        MesRendPF m = d.getRendPFTitular().getMesRendPFPorIndice(o.get("mes").getAsInt() - 1);
        if (o.has("pessoa_fisica")) m.getPessoaFisica().setConteudo(brl(o.get("pessoa_fisica")));
        if (o.has("alugueis")) m.getAlugueis().setConteudo(brl(o.get("alugueis")));
        if (o.has("outros")) m.getOutros().setConteudo(brl(o.get("outros")));
        if (o.has("previdencia")) m.getPrevidencia().setConteudo(brl(o.get("previdencia")));
        if (o.has("livro_caixa")) m.getLivroCaixa().setConteudo(brl(o.get("livro_caixa")));
        if (o.has("darf_pago")) m.getDarfPago().setConteudo(brl(o.get("darf_pago")));
      }
    }

    // Carnê-leão de dependentes
    if (c.has("carne_leao_dependentes")) {
      Map<String, ItemRendPFDependente> pfPorDep = new LinkedHashMap<>();
      for (JsonElement e : c.getAsJsonArray("carne_leao_dependentes")) {
        JsonObject o = e.getAsJsonObject();
        String depNome = o.get("dependente").getAsString();
        String depCpf = depCpfs.get(depNome);
        if (depCpf == null) {
          throw new IllegalArgumentException("dependente desconhecido em carne_leao_dependentes: " + depNome);
        }
        ItemRendPFDependente item = pfPorDep.get(depCpf);
        if (item == null) {
          item = new ItemRendPFDependente();
          item.getCpf().setConteudo(depCpf);
          item.setRendimentos(new RendPF());
          d.getRendPFDependente().add(item);
          pfPorDep.put(depCpf, item);
        }
        MesRendPF m = item.getRendimentos().getMesRendPFPorIndice(o.get("mes").getAsInt() - 1);
        if (o.has("pessoa_fisica")) m.getPessoaFisica().setConteudo(brl(o.get("pessoa_fisica")));
        if (o.has("alugueis")) m.getAlugueis().setConteudo(brl(o.get("alugueis")));
        if (o.has("outros")) m.getOutros().setConteudo(brl(o.get("outros")));
        if (o.has("previdencia")) m.getPrevidencia().setConteudo(brl(o.get("previdencia")));
        if (o.has("livro_caixa")) m.getLivroCaixa().setConteudo(brl(o.get("livro_caixa")));
        if (o.has("darf_pago")) m.getDarfPago().setConteudo(brl(o.get("darf_pago")));
      }
    }

    // RRA — Rendimentos Recebidos Acumuladamente (titular)
    if (c.has("rra")) {
      for (JsonElement e : c.getAsJsonArray("rra")) {
        JsonObject o = e.getAsJsonObject();
        RendAcmTitular rra = d.getColecaoRendAcmTitular().instanciaNovoObjeto();
        String opcao = o.has("opcao") ? o.get("opcao").getAsString() : "exclusiva";
        rra.getOpcaoTributacao()
            .setConteudo(
                opcao.equalsIgnoreCase("ajuste")
                    ? RendAcm.OPCAO_TRIBUTACAO_AJUSTE
                    : RendAcm.OPCAO_TRIBUTACAO_EXCLUSIVA);
        rra.getNiFontePagadora()
            .setConteudo(o.has("cnpj") ? o.get("cnpj").getAsString() : "11222333000181");
        rra.getNomeFontePagadora().setConteudo("FONTE RRA " + (++n));
        rra.getRendRecebidos().setConteudo(brl(o.get("rendimento")));
        if (o.has("prev_oficial")) rra.getContribuicaoPrevOficial().setConteudo(brl(o.get("prev_oficial")));
        if (o.has("pensao")) rra.getPensaoAlimenticia().setConteudo(brl(o.get("pensao")));
        if (o.has("irrf")) rra.getImpostoRetidoFonte().setConteudo(brl(o.get("irrf")));
        int mesRec = o.has("mes_recebimento") ? o.get("mes_recebimento").getAsInt() : 6;
        rra.getMesRecebimento().setConteudo(String.format("%02d", mesRec));
        int numMeses = o.has("num_meses") ? o.get("num_meses").getAsInt() : 12;
        rra.getNumMeses().setConteudo(String.format("%d,0", numMeses));
        d.getColecaoRendAcmTitular().add(rra);
      }
    }

    // Pagamentos dedutíveis
    if (c.has("pagamentos")) {
      for (JsonElement e : c.getAsJsonArray("pagamentos")) {
        JsonObject o = e.getAsJsonObject();
        Pagamento p = new Pagamento(d);
        p.getCodigo().setConteudo(o.get("codigo").getAsString());
        String tipo = o.has("tipo") ? o.get("tipo").getAsString() : "T";
        p.getTipo().setConteudo(tipo);
        if (o.has("beneficiario")) {
          p.getDependenteOuAlimentando().setConteudo(o.get("beneficiario").getAsString());
        }
        p.getNiBeneficiario().setConteudo("11222333000181");
        p.getNomeBeneficiario().setConteudo("PRESTADOR");
        p.getValorPago().setConteudo(brl(o.get("valor")));
        if (o.has("nao_dedutivel")) {
          p.getParcelaNaoDedutivel().setConteudo(brl(o.get("nao_dedutivel")));
        }
        d.getPagamentos().add(p);
      }
    }

    recalc(d);
    d.getModeloCompleta().aplicaValoresNaDeclaracao();
    JsonObject ip = new JsonObject();
    ip.addProperty("irrf_titular", num(d.getImpostoPago().getImpostoRetidoFonteTitular()));
    ip.addProperty("irrf_dependentes", num(d.getImpostoPago().getImpostoRetidoFonteDependentes()));
    ip.addProperty("carne_leao_titular", num(d.getImpostoPago().getCarneLeaoTitular()));
    ip.addProperty("carne_leao_dependentes", num(d.getImpostoPago().getCarneLeaoDependentes()));
    ModeloCompleta mc = d.getModeloCompleta();
    ModeloSimplificada ms = d.getModeloSimplificada();
    JsonObject out = new JsonObject();
    out.addProperty("id", c.get("id").getAsString());
    JsonObject jc = new JsonObject();
    jc.addProperty("total_rendimentos_tributaveis", num(mc.getTotalRendimentos()));
    jc.addProperty("previdencia_oficial", num(mc.getPrevidenciaOficial()));
    jc.addProperty("previdencia_complementar", num(mc.getPrevidencia()));
    jc.addProperty("deducao_dependentes", num(mc.getDeducaoDependentes()));
    jc.addProperty("despesas_instrucao", num(mc.getDespesasInstrucao()));
    jc.addProperty("despesas_medicas", num(mc.getDespesasMedicas()));
    jc.addProperty("pensao_alimenticia", num(mc.getPensaoAlimenticia()));
    jc.addProperty("livro_caixa", num(mc.getLivroCaixa()));
    jc.addProperty("pensao_escritura", num(mc.getPensaoCartoral()));
    jc.addProperty("total_deducoes", num(mc.getTotalDeducoes()));
    jc.addProperty("base_calculo", num(mc.getBaseCalculo()));
    jc.addProperty("imposto_devido", num(mc.getImpostoDevido()));
    jc.addProperty("imposto_pago", num(mc.recuperarTotalImpostoPago()));
    jc.addProperty("saldo_pagar", num(mc.getSaldoImpostoPagar()));
    jc.addProperty("imposto_restituir", num(mc.getImpostoRestituir()));
    out.add("completa", jc);
    JsonObject js = new JsonObject();
    js.addProperty("total_rendimentos_tributaveis", num(ms.getTotalResultadosTributaveis()));
    js.addProperty("desconto_simplificado", num(ms.getDescontoSimplificado()));
    js.addProperty("base_calculo", num(ms.getBaseCalculo()));
    js.addProperty("imposto_devido", num(ms.getImpostoDevido()));
    js.addProperty("imposto_pago", num(ms.recuperarTotalImpostoPago()));
    js.addProperty("saldo_pagar", num(ms.getSaldoImpostoPagar()));
    js.addProperty("imposto_restituir", num(ms.getImpostoRestituir()));
    out.add("simplificada", js);
    out.addProperty("imposto_rra_exclusivo", num(d.getColecaoRendAcmTitular().getTotaisImpostoDevidoRRA()));
    out.add("imposto_pago_ficha", ip);
    out.addProperty("n_dependentes", d.getDependentes().itens().size());
    out.addProperty("n_pagamentos", d.getPagamentos().itens().size());
    return out;
  }

  public static void main(String[] a) throws Exception {
    if (a.length > 0 && a[0].equals("--tabela")) {
      IdentificadorDeclaracao id = new IdentificadorDeclaracao();
      id.getCpf().setConteudo(cpf(1));
      id.getExercicio().setConteudo("2026");
      id.getTipoDeclaracao().setConteudo("0");
      DeclaracaoIRPF d = new DeclaracaoIRPF(id);
      StringBuilder sb = new StringBuilder();
      for (String l : Files.readAllLines(Paths.get(a[1]))) {
        if (l.isBlank()) continue;
        long cents = Long.parseLong(l.trim());
        Valor v = new Valor();
        v.setConteudo(String.format("%d,%02d", cents / 100, cents % 100));
        sb.append(cents)
            .append(' ')
            .append(num(d.getModeloCompleta().calculaImposto(v)).replace(".", ""))
            .append('\n');
      }
      Files.write(Paths.get(a[2]), sb.toString().getBytes("UTF-8"));
      System.out.println("ok tabela");
      return;
    }
    if (a.length > 0 && a[0].equals("--codigos")) {
      for (Object o : CadastroTabelasIRPF.recuperarTipoPagamentos()) {
        ElementoTabela t = (ElementoTabela) o;
        System.out.println("PAG " + t.getConteudo(0) + " " + t.getConteudo(1));
      }
      for (Object o : CadastroTabelasIRPF.recuperarDependencias()) {
        ElementoTabela t = (ElementoTabela) o;
        System.out.println("DEP " + t.getConteudo(0) + " " + t.getConteudo(1));
      }
      return;
    }
    JsonArray cases =
        new JsonParser()
            .parse(new String(Files.readAllBytes(Paths.get(a[0])), "UTF-8"))
            .getAsJsonArray();
    Gson g = new GsonBuilder().disableHtmlEscaping().create();
    StringBuilder sb = new StringBuilder();
    for (JsonElement e : cases) sb.append(g.toJson(run(e.getAsJsonObject()))).append("\n");
    Files.write(Paths.get(a[1]), sb.toString().getBytes("UTF-8"));
    System.out.println("ok " + cases.size());
  }
}
