import Lean.Elab.Tactic.Decide
import Formal.Auditoria

namespace Formal.PatchPL

structure NoDispositivo where
  id : Nat
  artigo : Nat
  deriving DecidableEq, BEq

inductive OperacaoPL where
  | novaRedacao | acrescimo | revogacao | renumeracaoImplicita | substituicaoTrecho
  deriving DecidableEq, BEq

structure InstrucaoPL where
  operacao : OperacaoPL
  integral : Bool
  dispositivos : List NoDispositivo

structure EstadoPL where
  vivos : List NoDispositivo
  mascara : Nat

structure ModeloPL where
  totalIds : Nat
  vigentesIniciais : List NoDispositivo
  historicos : List Nat
  instrucoes : List InstrucaoPL
  remissoesFinais : List Nat
  achadosRemissao : List Nat
  trechosTecnica : List String

def bit (id : Nat) : Nat :=
  Nat.shiftLeft 1 id

def mascaraCheia (total : Nat) : Nat :=
  Nat.shiftLeft 1 total - 1

def mascaraLiga (mascara id : Nat) : Nat :=
  Nat.lor mascara (bit id)

def mascaraTesta (mascara id : Nat) : Bool :=
  Nat.land mascara (bit id) != 0

def mascaraDesliga (total mascara id : Nat) : Nat :=
  Nat.land mascara (Nat.xor (mascaraCheia total) (bit id))

def inserirNo (novo : NoDispositivo) : List NoDispositivo → List NoDispositivo
  | [] => [novo]
  | x :: xs =>
    if Nat.ble novo.id x.id then novo :: x :: xs else x :: inserirNo novo xs

def removerIdLista (id : Nat) (xs : List NoDispositivo) : List NoDispositivo :=
  xs.filter fun n => !(Nat.beq n.id id)

def removerArtigoLista (artigo : Nat) (xs : List NoDispositivo) : List NoDispositivo :=
  xs.filter fun n => !(Nat.beq n.artigo artigo)

def removerArtigoMascara (total : Nat) (artigo : Nat) (mascara : Nat) : List NoDispositivo → Nat
  | [] => mascara
  | n :: rest =>
    let mascara := if Nat.beq n.artigo artigo then mascaraDesliga total mascara n.id else mascara
    removerArtigoMascara total artigo mascara rest

def inserirEstado (novo : NoDispositivo) (e : EstadoPL) : EstadoPL :=
  ⟨inserirNo novo e.vivos, mascaraLiga e.mascara novo.id⟩

def removerIdEstado (total id : Nat) (e : EstadoPL) : EstadoPL :=
  ⟨removerIdLista id e.vivos, mascaraDesliga total e.mascara id⟩

def removerArtigoEstado (total artigo : Nat) (e : EstadoPL) : EstadoPL :=
  ⟨removerArtigoLista artigo e.vivos, removerArtigoMascara total artigo e.mascara e.vivos⟩

def contemEstado (e : EstadoPL) (id : Nat) : Bool :=
  mascaraTesta e.mascara id

def cobertaPorArtigoInteiro (e : EstadoPL) (i : InstrucaoPL) (d : NoDispositivo) : Bool :=
  !(Nat.beq d.id d.artigo) &&
    i.dispositivos.any (fun x => Nat.beq x.id d.artigo) &&
    contemEstado e d.artigo

def aplicarDispositivo (total : Nat) (i : InstrucaoPL) (d : NoDispositivo) (e : EstadoPL) : EstadoPL :=
  match i.operacao with
  | .novaRedacao =>
    if contemEstado e d.id || cobertaPorArtigoInteiro e i d then
      let e := if Nat.beq d.id d.artigo then removerArtigoEstado total d.artigo e else removerIdEstado total d.id e
      inserirEstado d e
    else e
  | .acrescimo => inserirEstado d e
  | .revogacao => removerIdEstado total d.id e
  | .renumeracaoImplicita | .substituicaoTrecho => e

def aplicarRenumeracoesImplicitas (total : Nat) : List NoDispositivo → EstadoPL → EstadoPL
  | [], e => e
  | [_], e => e
  | antigo :: novo :: rest, e =>
    let proximo := if contemEstado e antigo.id then
      let semAntigo := removerIdEstado total antigo.id e
      if contemEstado semAntigo novo.id then semAntigo else inserirEstado novo semAntigo
    else e
    aplicarRenumeracoesImplicitas total rest proximo

def aplicarInstrucao (total : Nat) (i : InstrucaoPL) (e : EstadoPL) : EstadoPL :=
  if i.integral && i.operacao == .revogacao then ⟨[], 0⟩ else
    if i.operacao == .renumeracaoImplicita then aplicarRenumeracoesImplicitas total i.dispositivos e else
      i.dispositivos.foldl (fun acc d => aplicarDispositivo total i d acc) e

def aplicarInstrucoes (total : Nat) (instrucoes : List InstrucaoPL) (e : EstadoPL) : EstadoPL :=
  instrucoes.foldl (fun acc i => aplicarInstrucao total i acc) e

def mascaraDeLista : List NoDispositivo → Nat
  | [] => 0
  | n :: rest => mascaraLiga (mascaraDeLista rest) n.id

def estadoInicial (m : ModeloPL) : EstadoPL :=
  ⟨m.vigentesIniciais, mascaraDeLista m.vigentesIniciais⟩

def estadoFinal (m : ModeloPL) : EstadoPL :=
  aplicarInstrucoes m.totalIds m.instrucoes (estadoInicial m)

def precondicaoDispositivo (e : EstadoPL) (i : InstrucaoPL) (d : NoDispositivo) : Bool :=
  match i.operacao with
  | .novaRedacao => contemEstado e d.id || cobertaPorArtigoInteiro e i d
  | .acrescimo => !contemEstado e d.id
  | .revogacao => contemEstado e d.id
  | .renumeracaoImplicita => true
  | .substituicaoTrecho => contemEstado e d.id

def precondicaoRenumeracao (e : EstadoPL) : List NoDispositivo → Bool
  | [] => true
  | [_] => false
  | antigo :: _ :: rest =>
    contemEstado e antigo.id && precondicaoRenumeracao e rest

def precondicaoInstrucao (e : EstadoPL) (i : InstrucaoPL) : Bool :=
  if i.integral && i.operacao == .revogacao then e.vivos != [] else
    if i.operacao == .renumeracaoImplicita then precondicaoRenumeracao e i.dispositivos else
      i.dispositivos.all fun d => precondicaoDispositivo e i d

def precondicoesAoLongo (total : Nat) : List InstrucaoPL → EstadoPL → Bool
  | [], _ => true
  | i :: rest, e =>
    precondicaoInstrucao e i && precondicoesAoLongo total rest (aplicarInstrucao total i e)

def precondicoesCumpridasPL (m : ModeloPL) : Prop :=
  precondicoesAoLongo m.totalIds m.instrucoes (estadoInicial m) = true

instance (m : ModeloPL) : Decidable (precondicoesCumpridasPL m) :=
  inferInstanceAs (Decidable (_ = true))

def ordenadoNos : List NoDispositivo → Bool
  | [] => true
  | [_] => true
  | a :: b :: rest => Nat.ble a.id b.id && ordenadoNos (b :: rest)

def adjacentesDiferentes : List NoDispositivo → Bool
  | [] => true
  | [_] => true
  | a :: b :: rest => !(Nat.beq a.id b.id) && adjacentesDiferentes (b :: rest)

def designacaoUnicaPosPL (m : ModeloPL) : Prop :=
  ordenadoNos (estadoFinal m).vivos = true ∧ adjacentesDiferentes (estadoFinal m).vivos = true

instance (m : ModeloPL) : Decidable (designacaoUnicaPosPL m) := by
  unfold designacaoUnicaPosPL
  infer_instance

def integridadeReferencialEstritaPL (m : ModeloPL) : Prop :=
  m.remissoesFinais.all (fun id => contemEstado (estadoFinal m) id) = true

instance (m : ModeloPL) : Decidable (integridadeReferencialEstritaPL m) :=
  inferInstanceAs (Decidable (_ = true))

def coberturaAchadosRemissaoPL (m : ModeloPL) : Prop :=
  m.remissoesFinais.all (fun id =>
    contemEstado (estadoFinal m) id || m.achadosRemissao.any (fun x => Nat.beq x id)) = true

instance (m : ModeloPL) : Decidable (coberturaAchadosRemissaoPL m) :=
  inferInstanceAs (Decidable (_ = true))

def contemHistorico (historicos : List Nat) (id : Nat) : Bool :=
  historicos.any fun x => Nat.beq x id

def incluirHistorico (historicos : List Nat) (id : Nat) : List Nat :=
  if contemHistorico historicos id then historicos else id :: historicos

def historicoAposInstrucao (i : InstrucaoPL) (e : EstadoPL) (historicos : List Nat) : List Nat :=
  if i.operacao == .revogacao then
    if i.integral then
      e.vivos.foldl (fun acc n => incluirHistorico acc n.id) historicos
    else
      i.dispositivos.foldl (fun acc d => incluirHistorico acc d.id) historicos
  else historicos

def semReusoAoLongo (total : Nat) : List InstrucaoPL → EstadoPL → List Nat → Bool
  | [], _, _ => true
  | i :: rest, e, historicos =>
    let livre := if i.operacao == .acrescimo then
      i.dispositivos.all fun d => !contemHistorico historicos d.id
    else true
    let proximo := aplicarInstrucao total i e
    livre && semReusoAoLongo total rest proximo (historicoAposInstrucao i e historicos)

def semReusoNumeroRevogadoVetadoLC95Art12IIIc (m : ModeloPL) : Prop :=
  semReusoAoLongo m.totalIds m.instrucoes (estadoInicial m) m.historicos = true

instance (m : ModeloPL) : Decidable (semReusoNumeroRevogadoVetadoLC95Art12IIIc m) :=
  inferInstanceAs (Decidable (_ = true))

def prefixoListaChar : List Char → List Char → Bool
  | [], _ => true
  | _ :: _, [] => false
  | a :: restA, b :: restB => a == b && prefixoListaChar restA restB

def contemSubListaChar (padrao : List Char) : List Char → Bool
  | [] => padrao.isEmpty
  | c :: rest => prefixoListaChar padrao (c :: rest) || contemSubListaChar padrao rest

def contemSubstr (texto padrao : String) : Bool :=
  contemSubListaChar padrao.toList texto.toList

def tecnicaLc95SemErroPL (m : ModeloPL) : Prop :=
  let texto := String.join m.trechosTecnica
  (contemSubstr texto "entra em vigor" &&
    !(contemSubstr texto "revog" &&
      (contemSubstr texto "disposições em contrário" || contemSubstr texto "disposicoes em contrario")) &&
    !(contemSubstr texto "passa a vigorar" && !contemSubstr texto "(nr)")) = true

instance (m : ModeloPL) : Decidable (tecnicaLc95SemErroPL m) := by
  unfold tecnicaLc95SemErroPL
  infer_instance

def estadoConsistente (e : EstadoPL) : Prop :=
  mascaraDeLista e.vivos = e.mascara

instance (e : EstadoPL) : Decidable (estadoConsistente e) :=
  inferInstanceAs (Decidable (_ = _))

def aplicacaoCorretaPL (m : ModeloPL) : Prop :=
  precondicoesCumpridasPL m ∧
  semReusoNumeroRevogadoVetadoLC95Art12IIIc m ∧
  tecnicaLc95SemErroPL m ∧
  estadoConsistente (estadoFinal m) ∧
  designacaoUnicaPosPL m ∧
  integridadeReferencialEstritaPL m

instance (m : ModeloPL) : Decidable (aplicacaoCorretaPL m) := by
  unfold aplicacaoCorretaPL
  infer_instance

namespace ExemplosInternos

def renumeracaoAplicada : ModeloPL := {
  totalIds := 3
  vigentesIniciais := [⟨0, 0⟩, ⟨1, 0⟩]
  historicos := []
  instrucoes := [⟨.renumeracaoImplicita, false, [⟨1, 0⟩, ⟨2, 0⟩]⟩]
  remissoesFinais := [2]
  achadosRemissao := []
  trechosTecnica := ["entra em vigor na data de sua publicação"]
}

theorem renumeracao_aplicada_corretamente : aplicacaoCorretaPL renumeracaoAplicada := by
  decide +kernel

def renumeracaoSemOrigem : ModeloPL := {
  totalIds := 3
  vigentesIniciais := [⟨0, 0⟩]
  historicos := []
  instrucoes := [⟨.renumeracaoImplicita, false, [⟨1, 0⟩, ⟨2, 0⟩]⟩]
  remissoesFinais := []
  achadosRemissao := []
  trechosTecnica := ["entra em vigor na data de sua publicação"]
}

theorem renumeracao_sem_origem_viola_precondicoes :
    ¬ precondicoesCumpridasPL renumeracaoSemOrigem := by
  decide +kernel

def reusoAposRevogacao : ModeloPL := {
  totalIds := 1
  vigentesIniciais := [⟨0, 0⟩]
  historicos := []
  instrucoes := [
    ⟨.revogacao, false, [⟨0, 0⟩]⟩,
    ⟨.acrescimo, false, [⟨0, 0⟩]⟩
  ]
  remissoesFinais := []
  achadosRemissao := []
  trechosTecnica := ["entra em vigor na data de sua publicação"]
}

theorem reuso_apos_revogacao_vedado :
    ¬ semReusoNumeroRevogadoVetadoLC95Art12IIIc reusoAposRevogacao := by
  decide +kernel

end ExemplosInternos

#auditar_axiomas

end Formal.PatchPL
