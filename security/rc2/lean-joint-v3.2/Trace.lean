import Message
namespace MBoxPSK

abbrev Env := String → Msg
abbrev Item := Fact Msg

def inst (ρ : Env) : Term String → Msg
  | .name v => ρ v
  | .pub a => lit a
  | .unit => q .unit
  | .neutral => q .neutral
  | .unary op x => un op (inst ρ x)
  | .binary op x y => bin op (inst ρ x) (inst ρ y)

inductive Act where
  | fire (r : RuleSchema) (ρ : Env)
  | nonce (n : Nat)
  | pub (s : String)
  | unit
  | neutral
  | unary (op : UOp) (x : Msg)
  | binary (op : BOp) (x y : Msg)

def Act.needs : Act → List Item
  | .fire r ρ => instantiate (inst ρ) (modelPre r)
  | .unary _ x => [known x]
  | .binary _ x y => [known x, known y]
  | _ => []

def Act.gives : Act → List Item
  | .fire r ρ => instantiate (inst ρ) (modelPost r)
  | .nonce n => [known (atom n)]
  | .pub s => [known (lit s)]
  | .unit => [known (q .unit)]
  | .neutral => [known (q .neutral)]
  | .unary op x => [known (un op x)]
  | .binary op x y => [known (bin op x y)]

def Act.events : Act → List Item
  | .fire r ρ => instantiate (inst ρ) r.actions
  | _ => []

def Act.alloc : Act → List Msg
  | .fire r ρ => r.fresh.map ρ
  | .nonce n => [atom n]
  | _ => []

def Act.allowed : Act → Prop
  | .fire r _ => r ∈ rules
  | _ => True

abbrev History := List Act
def Has (t : History) (f : Item) : Prop := ∃ a ∈ t, f ∈ a.gives
def Seen (t : History) (e : Item) : Prop := ∃ a ∈ t, e ∈ a.events
def IsAtom (x : Msg) : Prop := ∃ n, x = atom n

-- Newest step first. Previous outputs remain usable, even for linear facts.
structure Enabled (t : History) (a : Act) : Prop where
  allowed : a.allowed
  pre : ∀ f ∈ a.needs, Has t f
  atoms : ∀ x ∈ a.alloc, IsAtom x
  distinct : a.alloc.Nodup
  fresh : ∀ x ∈ a.alloc, ∀ b ∈ t, x ∉ b.alloc

inductive Valid : History → Prop where
  | nil : Valid []
  | cons {t a} (past : Valid t) (step : Enabled t a) : Valid (a::t)

def issued (c root ep rk : Msg) : Item := ⟨"ResumeProofIssued", false, [c,root,ep,rk]⟩
def authorized (c root ep rk : Msg) : Item := ⟨"ResumeAuthorized", false, [c,root,ep,rk]⟩
def revealed (c : Msg) : Item := ⟨"RevealPSK", false, [c]⟩

def Born (t : History) (c p : Msg) : Prop :=
  ∃ ρ, Act.fire r01 ρ ∈ t ∧ ρ "~c" = c ∧ ρ "~p" = p

end MBoxPSK
