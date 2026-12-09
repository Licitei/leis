import Formal.Basico
import Formal.Auditoria
import Formal.Nucleo
import Formal.Parametros14133
import Formal.Constituicao
import Formal.Licitacoes
import Formal.DispensaMEEPP
import Formal.PatchPL
import Formal.ReformaTributaria

namespace Formal.Exemplo

def norma : Norma := {
  id := "exemplo"
  arquivo := "exemplo.md"
  segmentos := #[
    ⟨some .corpo, [
      ⟨"art:1", [⟨[], .vivo, 1⟩, ⟨[], .revogado, 2⟩, ⟨[.par "1", .inc "1"], .vivo, 3⟩]⟩,
      ⟨"art:2", [⟨[], .revogado, 4⟩]⟩,
      ⟨"art:3", [⟨[], .vetado, 5⟩]⟩
    ]⟩,
    ⟨some .adct, [⟨"art:2", [⟨[], .vivo, 6⟩]⟩]⟩
  ]
  remissoes := [[
    ⟨1, none, ⟨0, "art:1", []⟩, "art. 1º"⟩,
    ⟨1, none, ⟨0, "art:2", []⟩, "art. 2º do corpo"⟩,
    ⟨1, none, ⟨0, "art:3", []⟩, "art. 3º"⟩,
    ⟨1, none, ⟨0, "art:4", []⟩, "art. 4º"⟩,
    ⟨1, none, ⟨0, "art:1", [.inc "1"]⟩, "inciso I do caput"⟩,
    ⟨1, none, ⟨1, "art:2", []⟩, "art. 2º do ADCT"⟩
  ]]
}

theorem resolve : remissao_resolve norma ⟨0, 0⟩ := by decide
theorem revogada : remissao_quebrada norma ⟨0, 1⟩ .revogada := by decide
theorem vetada : remissao_quebrada norma ⟨0, 2⟩ .vetada := by decide
theorem ausente : remissao_quebrada norma ⟨0, 3⟩ .inexistente := by decide
theorem deslocada :
    remissao_quebrada norma ⟨0, 4⟩ (.deslocada ⟨0, "art:1", [.par "1", .inc "1"]⟩) := by decide
theorem adct : remissao_resolve norma ⟨0, 5⟩ := by decide
theorem designacoes : designacao_unica norma := by decide

theorem duplicata : ¬ designacao_unica
    { norma with segmentos := #[⟨none, [⟨"art:1", [⟨[], .vivo, 1⟩, ⟨[], .vivo, 2⟩]⟩]⟩] } := by decide

#auditar_axiomas

end Formal.Exemplo
