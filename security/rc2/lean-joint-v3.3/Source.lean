import Bridge
import Parser

/- Public message deduction (MD), with a single persistent knowledge
   predicate, on the 17 actual input blocks. No modes or coercion edges.
   Source -> Ground -> Wire suffices for all universal properties. For
   existence we instead check a concrete execution here, before lifting. -/
namespace MBoxPSK.Source
open Ground
set_option maxHeartbeats 1500000

def parsed (r : RuleSchema) := some r ∈ Syntax.ruleTexts.map Syntax.parse

theorem parsed_iff (r : RuleSchema) : parsed r ↔ r ∈ rules := by
  rw [parsed, Syntax.exactRules]
  simp

def sorted (r : RuleSchema) (σ : String → T) :=
  r.fresh.all (fun v => match σ v with | .name _ => true | _ => false)

abbrev K := know .abstractK

inductive Rule : List Item → List Item → List Item → Prop where
  | protocol (r : RuleSchema) (hr : parsed r) (σ : String → T) (hs : sorted r σ = true) :
      Rule (ground σ r.pre) (ground σ r.actions) (ground σ r.post)
  | recv (x : Msg) : Rule [⟨"Out",false,[x]⟩] [] [K x]
  | send (x : Msg) : Rule [K x] [⟨"K",false,[x]⟩] [⟨"In",false,[x]⟩]
  | fresh (n : Nat) : Rule [fr (atom n)] [] [K (atom n)]
  | pub (v : String) : Rule [] [] [K (lit v)]
  | unit : Rule [] [] [K (q .unit)]
  | neutral : Rule [] [] [K (q .neutral)]
  | unary (op : UOp) (x : Msg) : Rule [K x] [] [K (un op x)]
  | binary (op : BOp) (x y : Msg) : Rule [K x, K y] [] [K (bin op x y)]

theorem Rule.embed {l a r} (h : Rule l a r) : Ground.Rule l a r := by
  cases h with
  | protocol p hp σ _ => exact .protocol p ((parsed_iff p).mp hp) σ
  | recv x => exact .recv x .abstractK
  | send x => exact .send x .abstractK
  | fresh n => exact .fresh n .abstractK
  | pub s => exact .pub s .abstractK
  | unit => exact .unit .abstractK
  | neutral => exact .neutral .abstractK
  | unary op x => exact .unary op x .abstractK .abstractK
  | binary op x y => exact .binary op x y .abstractK .abstractK .abstractK

inductive Exec : Labels → List Item → List Msg → Prop where
  | nil : Exec [] [] []
  | newName {L st ledger} (n : Nat) (past : Exec L st ledger) (new : atom n ∉ ledger) :
      Exec ([] :: L) (fr (atom n) :: st) (atom n :: ledger)
  | step {L st ledger need ev give rest next}
      (past : Exec L st ledger) (r : Rule need ev give)
      (consume : st.Perm (linear need ++ rest))
      (read : ∀ f ∈ need, f.persistent = true → f ∈ st)
      (update : next.Perm (give ++ rest)) :
      Exec (ev :: L) next ledger

theorem Exec.embed {L st ledger} (run : Exec L st ledger) : Ground.Exec L st ledger := by
  induction run with
  | nil => exact .nil
  | newName n _ h ih => exact .newName n ih h
  | step _ r c p u ih => exact .step ih r.embed c p u

theorem simulation {L st ledger} (run : Exec L st ledger) :
    ∃ t s f l, Wire.Exec t s f l ∧ (∀ e i, At L e i ↔ Wire.At t e i) :=
  Ground.simulation run.embed

#print axioms MBoxPSK.Source.parsed_iff
#print axioms MBoxPSK.Source.simulation
end MBoxPSK.Source
