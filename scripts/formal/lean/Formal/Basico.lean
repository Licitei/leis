import Lean.Elab.Tactic.Decide

namespace Formal

inductive RotuloSegmento where
  | corpo | adct | anexo
  deriving DecidableEq

inductive Parte where
  | par (rotulo : String)
  | inc (rotulo : String)
  | ali (rotulo : String)
  | item (rotulo : String)
  deriving DecidableEq

/-- O número do segmento distingue inclusive dois anexos e reinícios sem cabeçalho. -/
structure DispositivoId where
  segmento : Nat
  artigo : String
  caminho : List Parte
  deriving DecidableEq

inductive Estado where
  | vivo | revogado | vetado
  deriving DecidableEq

structure Dispositivo where
  caminho : List Parte
  estado : Estado
  linha : Nat

structure Artigo where
  chave : String
  dispositivos : List Dispositivo

structure Segmento where
  rotulo : Option RotuloSegmento
  artigos : List Artigo

structure Remissao where
  linha : Nat
  origem : Option DispositivoId
  alvo : DispositivoId
  trecho : String

structure PosicaoRemissao where
  bloco : Nat
  item : Nat

structure Norma where
  id : String
  arquivo : String
  segmentos : Array Segmento
  /-- Blocos pequenos limitam o percurso de cada prova nas remissões da norma. -/
  remissoes : List (List Remissao)

def Norma.remissao? (n : Norma) (p : PosicaoRemissao) : Option Remissao := do
  let bloco ← n.remissoes[p.bloco]?
  bloco[p.item]?

/-- Cada linha do modelo pertence ao segmento e ao artigo em que está armazenada.
    A consulta percorre todos os grupos com a chave pedida, inclusive se repetida. -/
def temEstado (n : Norma) (id : DispositivoId) (aceita : Estado → Bool) : Bool :=
  match n.segmentos[id.segmento]? with
  | none => false
  | some segmento => segmento.artigos.any fun artigo =>
    decide (artigo.chave = id.artigo) && artigo.dispositivos.any fun d =>
      decide (d.caminho = id.caminho) && aceita d.estado

def existe (n : Norma) (id : DispositivoId) : Prop :=
  temEstado n id (fun _ => true) = true

instance (n : Norma) (id : DispositivoId) : Decidable (existe n id) :=
  inferInstanceAs (Decidable (temEstado n id (fun _ => true) = true))

def vigente (n : Norma) (id : DispositivoId) : Prop :=
  temEstado n id (fun e => decide (e = .vivo)) = true

instance (n : Norma) (id : DispositivoId) : Decidable (vigente n id) :=
  inferInstanceAs (Decidable (temEstado n id (fun e => decide (e = .vivo)) = true))

def remissao_resolve (n : Norma) (i : PosicaoRemissao) : Prop :=
  match n.remissao? i with
  | none => False
  | some r => existe n r.alvo ∧ vigente n r.alvo

instance (n : Norma) (i : PosicaoRemissao) : Decidable (remissao_resolve n i) := by
  unfold remissao_resolve
  split <;> infer_instance

inductive Quebra where
  | inexistente
  | deslocada (encontrado : DispositivoId)
  | revogada
  | vetada

private def cauda (id : DispositivoId) : List Parte :=
  id.caminho.filter fun
    | .par _ => false
    | _ => true

private def existeEstado (n : Norma) (id : DispositivoId) (estado : Estado) : Prop :=
  temEstado n id (fun e => decide (e = estado)) = true

private instance (n : Norma) (id : DispositivoId) (estado : Estado) :
    Decidable (existeEstado n id estado) :=
  inferInstanceAs (Decidable (temEstado n id (fun e => decide (e = estado)) = true))

def remissao_quebrada (n : Norma) (i : PosicaoRemissao) (quebra : Quebra) : Prop :=
  match n.remissao? i with
  | none => False
  | some r =>
    match quebra with
    | .inexistente => ¬ existe n r.alvo
    | .deslocada outro =>
      ¬ existe n r.alvo ∧ existe n outro ∧
      outro.segmento = r.alvo.segmento ∧ outro.artigo = r.alvo.artigo ∧
      outro.caminho ≠ r.alvo.caminho ∧ cauda outro = cauda r.alvo
    | .revogada =>
      existeEstado n r.alvo .revogado ∧ ¬ vigente n r.alvo ∧ ¬ existeEstado n r.alvo .vetado
    | .vetada =>
      existeEstado n r.alvo .vetado ∧ ¬ vigente n r.alvo

instance (n : Norma) (i : PosicaoRemissao) (quebra : Quebra) :
    Decidable (remissao_quebrada n i quebra) := by
  unfold remissao_quebrada
  split
  · infer_instance
  · cases quebra <;> infer_instance

private def designacoesVivas (segmento : Segmento) : List (String × List Parte) :=
  segmento.artigos.flatMap fun artigo =>
    (artigo.dispositivos.filter fun d => decide (d.estado = .vivo)).map fun d =>
      (artigo.chave, d.caminho)

def designacao_unica (n : Norma) : Prop :=
  n.segmentos.toList.all (fun s => decide (designacoesVivas s).Nodup) = true

instance (n : Norma) : Decidable (designacao_unica n) :=
  inferInstanceAs (Decidable (_ = true))

end Formal
