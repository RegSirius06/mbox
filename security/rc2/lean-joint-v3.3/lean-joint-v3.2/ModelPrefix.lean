import Algebra
namespace MBoxPSK

set_option maxRecDepth 8192
set_option maxHeartbeats 4000000

structure Fact (A : Type) where
  tag : String
  persistent : Bool
  args : List A
  deriving Repr, DecidableEq

def fmap {A B : Type} (f : A → B) (x : Fact A) : Fact B :=
  ⟨x.tag,x.persistent,x.args.map f⟩

def instantiate {A : Type} (f : Term String → A) (xs : List (Fact (Term String))) : List (Fact A) :=
  xs.map (fmap f)

def known {A : Type} (x : A) : Fact A := ⟨"Known",false,[x]⟩

structure RuleSchema where
  label : String
  fresh : List String
  pre : List (Fact (Term String))
  actions : List (Fact (Term String))
  post : List (Fact (Term String))
  deriving Repr, DecidableEq

-- Forget consumption/persistence and merge network inputs, outputs, and
-- adversary knowledge. This adds behaviours; it cannot remove an actual
-- multiset execution. Fr is handled separately, using freshness conditions.
def networkFact {A : Type} (f : Fact A) : Fact A :=
  ⟨if f.tag = "In" ∨ f.tag = "Out" then "Known" else f.tag,false,f.args⟩

def modelPre (r : RuleSchema) : List (Fact (Term String)) :=
  (r.pre.filter fun f => f.tag != "Fr").map networkFact

def modelPost (r : RuleSchema) : List (Fact (Term String)) := r.post.map networkFact

def guardedVars (r : RuleSchema) : List String :=
  if r.label = "Provision" then r.fresh.filter (· != "~p") else r.fresh

-- The one exceptional fresh allocation is the selected PSK itself. Its
-- client must then be the selected owner. There is NO assumption that any
-- key, adversary input or received term is unknown. A disclosure of the
-- selected client is excluded only because this is the prefix BEFORE such
-- a disclosure. All other profiles may reveal their PSKs without limitation.
def GuardGood (r : RuleSchema) (rho : String → Value) : Prop :=
  (∀ v ∈ guardedVars r, Good (rho v)) ∧
  (if r.label = "Provision" then Good (rho "~p") ∨ rho "~c" = owner else True) ∧
  (if r.label = "RevealPSK" then rho "c" ≠ owner else True)

def otherAtom (n : Nat) (t : Term Nat) : Prop :=
  ∃ k, k ≠ n ∧ Eqv t (.name k)

-- Concrete guards express freshness and absence of the selected reveal;
-- they are not statements about deducibility or cryptographic security.
def RawGuard (p c : Nat) (r : RuleSchema) (sigma : String → Term Nat) : Prop :=
  (∀ v ∈ guardedVars r, otherAtom p (sigma v)) ∧
  (if r.label = "Provision" then otherAtom p (sigma "~p") ∨ Eqv (sigma "~c") (.name c) else True) ∧
  (if r.label = "RevealPSK" then otherAtom c (sigma "c") else True)

theorem other_atom_good {p c : Nat} {t : Term Nat} (h : otherAtom p t) :
    Good (eval (color p c) t) := by
  obtain ⟨k,hk,he⟩ := h
  rw [equations_sound (color p c) he]
  exact color_other_good hk

theorem raw_guard_sound {p c : Nat} (distinct : p ≠ c) (r : RuleSchema)
    (sigma : String → Term Nat) (h : RawGuard p c r sigma) :
    GuardGood r (fun v => eval (color p c) (sigma v)) := by
  rcases h with ⟨hf,hp,hr⟩
  refine ⟨?_,?_,?_⟩
  · intro v hv
    exact other_atom_good (hf v hv)
  · by_cases e : r.label = "Provision"
    · simp only [e,if_true] at hp ⊢
      rcases hp with hgood | howner
      · exact Or.inl (other_atom_good hgood)
      · exact Or.inr ((equations_sound (color p c) howner).trans (color_client distinct))
    · simp [e]
  · by_cases e : r.label = "RevealPSK"
    · simp only [e,if_true] at hr ⊢
      obtain ⟨k,hk,he⟩ := hr
      rw [equations_sound (color p c) he]
      exact color_other_not_owner hk
    · simp [e]

-- For the scalar safety component, these masks are inferred by a greatest
-- fixed point on the *actual* rule schemas, not selected by hand. The
-- extra ServerCred invariant records the target credential's owner.
def goodArgs : List Bool → List Value → Prop
  | [],[] => True
  | true::ms,x::xs => Good x ∧ goodArgs ms xs
  | false::ms,_::xs => goodArgs ms xs
  | _,_ => False
