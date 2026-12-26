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

def mask (tag : String) : List Bool :=
  match tag with
  | "AuthorizedResume" => [true, true, true, true, true, true, true, true, true, false, false, true]
  | "ClientBindSent" => [true, true, true, false, false, true, true]
  | "ClientCarrierKey" => [true, true, true, false, false]
  | "ClientRootBound" => [true, true, true, false, false, true, true]
  | "ClientRootPending" => [true, true, true, false, false, true]
  | "Cred" => [true, true, false, true]
  | "IResume" => [true, true, true, true, false, true, true]
  | "IState" => [true, true, true, false, true, true]
  | "Known" => [true]
  | "Origin" => [true]
  | "PendingInitialRoot" => [true, true, true, true, true, false, false, true, true]
  | "PendingResume" => [true, true, true, true, true, true, true, true, true, false, false, true]
  | "ServerCarrierKey" => [true, true, true, false, false]
  | "ServerCred" => [true, true, false, true]
  | "ServerRootBound" => [true, true, true, false, false, true, true]
  | "ServerRootPending" => [true, true, true, false, false, true]
  | _ => []


def credentialLink (f : Fact Value) : Prop :=
  if f.tag = "ServerCred" then
    match f.args with
    | [c,_,p,_] => Good p ∨ c = owner
    | _ => False
  else True

def GoodFact (f : Fact Value) : Prop := goodArgs (mask f.tag) f.args ∧ credentialLink f

def AllGood : List (Fact Value) → Prop
  | [] => True
  | f::fs => GoodFact f ∧ AllGood fs

theorem allGood_iff (fs : List (Fact Value)) : AllGood fs ↔ ∀ f ∈ fs, GoodFact f := by
  induction fs with
  | nil => simp [AllGood]
  | cons a xs ih =>
    constructor
    · intro h f hm
      rcases List.mem_cons.mp hm with he | ht
      · subst f
        exact h.1
      · exact ih.mp h.2 f ht
    · intro h
      exact ⟨h a (by simp), ih.mpr (fun f hf => h f (List.mem_cons_of_mem _ hf))⟩

@[simp] theorem known_good (v : Value) : GoodFact (known v) ↔ Good v := by
  simp [GoodFact,known,mask,goodArgs,credentialLink]

def RuleSafe (r : RuleSchema) : Prop := ∀ (rho : String → Value),
  GuardGood r rho → AllGood (instantiate (eval rho) (modelPre r)) →
  AllGood (instantiate (eval rho) (modelPost r))

def r00 : RuleSchema := {
  label := "ProvisionOrigin"
  fresh := ["~s"]
  pre := [⟨"Fr", false, [(.name "~s")]⟩]
  actions := []
  post := [⟨"Origin", true, [(.name "~s")]⟩, ⟨"Out", false, [(.binary .exp (.pub "g") (.name "~s"))]⟩]
}

theorem r00_safe : RuleSafe r00 := by
  intro rho hg hp
  have g0 : Good (rho "~s") := hg.1 "~s" (by decide)
  exact ⟨⟨⟨g0, True.intro⟩, True.intro⟩, ⟨⟨⟨good_zero, True.intro⟩, True.intro⟩, True.intro⟩⟩

def r01 : RuleSchema := {
  label := "Provision"
  fresh := ["~c", "~p", "~ident"]
  pre := [⟨"Origin", true, [(.name "s")]⟩, ⟨"Fr", false, [(.name "~c")]⟩, ⟨"Fr", false, [(.name "~p")]⟩, ⟨"Fr", false, [(.name "~ident")]⟩]
  actions := [⟨"Profile", false, [(.name "~c"), (.binary .exp (.pub "g") (.name "s")), (.name "~ident")]⟩]
  post := [⟨"Cred", true, [(.name "~c"), (.binary .exp (.pub "g") (.name "s")), (.name "~p"), (.name "~ident")]⟩, ⟨"ServerCred", true, [(.name "~c"), (.name "s"), (.name "~p"), (.name "~ident")]⟩, ⟨"Out", false, [(.binary .pair (.name "~c") (.binary .exp (.pub "g") (.name "s")))]⟩, ⟨"Out", false, [(.name "~ident")]⟩]
}

theorem r01_safe : RuleSafe r01 := by
  intro rho hg hp
  have g0 : Good (rho "~c") := hg.1 "~c" (by decide)
  have g1 : Good (rho "~ident") := hg.1 "~ident" (by decide)
  have hs0_0 : Good (eval rho (.name "s")) := hp.1.1.1
  have g2 : Good (rho "s") := hs0_0
  have ownerLink : Good (rho "~p") ∨ rho "~c" = owner := hg.2.1
  exact ⟨⟨⟨g0, ⟨good_zero, ⟨g1, True.intro⟩⟩⟩, True.intro⟩, ⟨⟨⟨g0, ⟨g2, ⟨g1, True.intro⟩⟩⟩, ownerLink⟩, ⟨⟨⟨((pair_good (eval rho (.name "~c")) (eval rho (.binary .exp (.pub "g") (.name "s")))).mpr ⟨g0, good_zero⟩), True.intro⟩, True.intro⟩, ⟨⟨⟨g1, True.intro⟩, True.intro⟩, True.intro⟩⟩⟩⟩

def r02 : RuleSchema := {
  label := "RevealPSK"
  fresh := []
  pre := [⟨"ServerCred", true, [(.name "c"), (.name "s"), (.name "p"), (.name "ident")]⟩]
  actions := [⟨"RevealPSK", false, [(.name "c")]⟩]
  post := [⟨"Out", false, [(.name "p")]⟩]
}

theorem r02_safe : RuleSafe r02 := by
  intro rho hg hp
  have hs0_0 : Good (eval rho (.name "c")) := hp.1.1.1
  have g0 : Good (rho "c") := hs0_0
  have hs0_1 : Good (eval rho (.name "s")) := hp.1.1.2.1
  have g1 : Good (rho "s") := hs0_1
  have hs0_2 : Good (eval rho (.name "ident")) := hp.1.1.2.2.1
  have g2 : Good (rho "ident") := hs0_2
  have noOwner : rho "c" ≠ owner := hg.2.2
  have relation : Good (rho "p") ∨ rho "c" = owner := hp.1.2
  have g3 : Good (rho "p") := by
    rcases relation with ok | eq
    · exact ok
    · exact False.elim (noOwner eq)
  exact ⟨⟨⟨g3, True.intro⟩, True.intro⟩, True.intro⟩

def r03 : RuleSchema := {
  label := "RevealStatic"
  fresh := []
  pre := [⟨"Origin", true, [(.name "s")]⟩]
  actions := [⟨"RevealStatic", false, [(.binary .exp (.pub "g") (.name "s"))]⟩]
  post := [⟨"Out", false, [(.name "s")]⟩]
}

theorem r03_safe : RuleSafe r03 := by
  intro rho hg hp
  have hs0_0 : Good (eval rho (.name "s")) := hp.1.1.1
  have g0 : Good (rho "s") := hs0_0
  exact ⟨⟨⟨g0, True.intro⟩, True.intro⟩, True.intro⟩

def r04 : RuleSchema := {
  label := "ClientOpen"
  fresh := ["~x"]
  pre := [⟨"Cred", true, [(.name "c"), (.name "rs"), (.name "p"), (.name "ident")]⟩, ⟨"Fr", false, [(.name "~x")]⟩]
  actions := [⟨"ClientOpenIssued", false, [(.name "c"), (.binary .exp (.pub "g") (.name "~x"))]⟩]
  post := [⟨"IState", false, [(.name "c"), (.name "~x"), (.binary .exp (.pub "g") (.name "~x")), (.binary .mix (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.binary .exp (.pub "g") (.name "~x"))) (.binary .exp (.name "rs") (.name "~x"))), (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.name "rs"))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.binary .exp (.pub "g") (.name "~x")))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "ident")) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.name "rs"))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.binary .exp (.pub "g") (.name "~x"))))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.binary .exp (.pub "g") (.name "~x"))) (.binary .exp (.name "rs") (.name "~x")))))), (.name "ident")]⟩, ⟨"Out", false, [(.binary .pair (.name "c") (.binary .pair (.binary .exp (.pub "g") (.name "~x")) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "ident")) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.name "rs"))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.binary .exp (.pub "g") (.name "~x"))))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.binary .exp (.pub "g") (.name "~x"))) (.binary .exp (.name "rs") (.name "~x"))))))]⟩]
}

theorem r04_safe : RuleSafe r04 := by
  intro rho hg hp
  have g0 : Good (rho "~x") := hg.1 "~x" (by decide)
  have hs0_0 : Good (eval rho (.name "c")) := hp.1.1.1
  have g1 : Good (rho "c") := hs0_0
  have hs0_1 : Good (eval rho (.name "rs")) := hp.1.1.2.1
  have g2 : Good (rho "rs") := hs0_1
  have hs0_2 : Good (eval rho (.name "ident")) := hp.1.1.2.2.1
  have g3 : Good (rho "ident") := hs0_2
  exact ⟨⟨⟨g1, ⟨g0, ⟨good_zero, ⟨good_zero, ⟨g3, True.intro⟩⟩⟩⟩⟩, True.intro⟩, ⟨⟨⟨((pair_good (eval rho (.name "c")) (eval rho (.binary .pair (.binary .exp (.pub "g") (.name "~x")) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "ident")) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.name "rs"))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.binary .exp (.pub "g") (.name "~x"))))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.binary .exp (.pub "g") (.name "~x"))) (.binary .exp (.name "rs") (.name "~x"))))))).mpr ⟨g1, ((pair_good (eval rho (.binary .exp (.pub "g") (.name "~x"))) (eval rho (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "ident")) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.name "rs"))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.binary .exp (.pub "g") (.name "~x"))))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.binary .exp (.pub "g") (.name "~x"))) (.binary .exp (.name "rs") (.name "~x")))))).mpr ⟨good_zero, ((pair_good (eval rho (.binary .pair (.pub "MBD3") (.name "ident"))) (eval rho (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.name "rs"))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.binary .exp (.pub "g") (.name "~x")))))).mpr ⟨((pair_good (eval rho (.pub "MBD3")) (eval rho (.name "ident"))).mpr ⟨good_zero, g3⟩), good_zero⟩)⟩)⟩), True.intro⟩, True.intro⟩, True.intro⟩⟩

def r05 : RuleSchema := {
  label := "ServerOpenHandshake"
  fresh := ["~y", "~sid"]
  pre := [⟨"ServerCred", true, [(.name "c"), (.name "s"), (.name "p"), (.name "ident")]⟩, ⟨"In", false, [(.binary .pair (.name "c") (.binary .pair (.name "xpub") (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "ident")) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub")))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s"))))))]⟩, ⟨"Fr", false, [(.name "~y")]⟩, ⟨"Fr", false, [(.name "~sid")]⟩]
  actions := [⟨"NoiseSplit", false, [(.pub "server"), (.name "c"), (.name "~sid")]⟩, ⟨"ControlSecretExported", false, [(.pub "server"), (.name "c"), (.name "~sid"), (.binary .mac (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s"))) (.binary .exp (.pub "g") (.name "~y"))) (.binary .exp (.name "xpub") (.name "~y"))) (.pub "MBOX-NOISE-CONTROL-EXPORT-V1-NUL"))]⟩, ⟨"ControlKeyDerived", false, [(.pub "server"), (.name "c"), (.name "~sid"), (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub"))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "ident")) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub")))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s")))))) (.binary .exp (.pub "g") (.name "~y")))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "~sid")) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub"))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "ident")) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub")))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s")))))) (.binary .exp (.pub "g") (.name "~y"))))) (.binary .expand (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s"))) (.binary .exp (.pub "g") (.name "~y"))) (.binary .exp (.name "xpub") (.name "~y")))))), (.binary .mac (.binary .mac (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s"))) (.binary .exp (.pub "g") (.name "~y"))) (.binary .exp (.name "xpub") (.name "~y"))) (.pub "MBOX-NOISE-CONTROL-EXPORT-V1-NUL")) (.binary .pair (.pub "MBOX-HTTP-CONTROL-V2-NUL-KEY-NUL") (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub"))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "ident")) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub")))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s")))))) (.binary .exp (.pub "g") (.name "~y")))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "~sid")) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub"))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "ident")) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub")))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s")))))) (.binary .exp (.pub "g") (.name "~y"))))) (.binary .expand (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s"))) (.binary .exp (.pub "g") (.name "~y"))) (.binary .exp (.name "xpub") (.name "~y")))))) (.name "~sid")))), (.binary .expand (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s"))) (.binary .exp (.pub "g") (.name "~y"))) (.binary .exp (.name "xpub") (.name "~y"))) (.pub "split-c1")), (.binary .expand (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s"))) (.binary .exp (.pub "g") (.name "~y"))) (.binary .exp (.name "xpub") (.name "~y"))) (.pub "split-c2"))]⟩, ⟨"ServerNoiseHandshakeComplete", false, [(.name "c"), (.name "~sid"), (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub"))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "ident")) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub")))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s")))))) (.binary .exp (.pub "g") (.name "~y")))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "~sid")) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub"))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "ident")) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub")))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s")))))) (.binary .exp (.pub "g") (.name "~y"))))) (.binary .expand (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s"))) (.binary .exp (.pub "g") (.name "~y"))) (.binary .exp (.name "xpub") (.name "~y")))))), (.binary .mac (.binary .mac (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s"))) (.binary .exp (.pub "g") (.name "~y"))) (.binary .exp (.name "xpub") (.name "~y"))) (.pub "MBOX-NOISE-CONTROL-EXPORT-V1-NUL")) (.binary .pair (.pub "MBOX-HTTP-CONTROL-V2-NUL-KEY-NUL") (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub"))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "ident")) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub")))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s")))))) (.binary .exp (.pub "g") (.name "~y")))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "~sid")) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub"))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "ident")) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub")))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s")))))) (.binary .exp (.pub "g") (.name "~y"))))) (.binary .expand (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s"))) (.binary .exp (.pub "g") (.name "~y"))) (.binary .exp (.name "xpub") (.name "~y")))))) (.name "~sid")))), (.binary .expand (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s"))) (.binary .exp (.pub "g") (.name "~y"))) (.binary .exp (.name "xpub") (.name "~y"))) (.pub "split-c1")), (.binary .expand (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s"))) (.binary .exp (.pub "g") (.name "~y"))) (.binary .exp (.name "xpub") (.name "~y"))) (.pub "split-c2"))]⟩]
  post := [⟨"PendingInitialRoot", false, [(.name "c"), (.name "~sid"), (.binary .exp (.pub "g") (.name "~y")), (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub"))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "ident")) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub")))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s")))))) (.binary .exp (.pub "g") (.name "~y")))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "~sid")) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub"))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "ident")) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub")))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s")))))) (.binary .exp (.pub "g") (.name "~y"))))) (.binary .expand (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s"))) (.binary .exp (.pub "g") (.name "~y"))) (.binary .exp (.name "xpub") (.name "~y")))))), (.binary .mac (.binary .mac (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s"))) (.binary .exp (.pub "g") (.name "~y"))) (.binary .exp (.name "xpub") (.name "~y"))) (.pub "MBOX-NOISE-CONTROL-EXPORT-V1-NUL")) (.binary .pair (.pub "MBOX-HTTP-CONTROL-V2-NUL-KEY-NUL") (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub"))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "ident")) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub")))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s")))))) (.binary .exp (.pub "g") (.name "~y")))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "~sid")) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub"))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "ident")) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub")))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s")))))) (.binary .exp (.pub "g") (.name "~y"))))) (.binary .expand (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s"))) (.binary .exp (.pub "g") (.name "~y"))) (.binary .exp (.name "xpub") (.name "~y")))))) (.name "~sid")))), (.binary .expand (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s"))) (.binary .exp (.pub "g") (.name "~y"))) (.binary .exp (.name "xpub") (.name "~y"))) (.pub "split-c1")), (.binary .expand (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s"))) (.binary .exp (.pub "g") (.name "~y"))) (.binary .exp (.name "xpub") (.name "~y"))) (.pub "split-c2")), (.name "ident"), (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "~sid")) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub"))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "ident")) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub")))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s")))))) (.binary .exp (.pub "g") (.name "~y"))))) (.binary .expand (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s"))) (.binary .exp (.pub "g") (.name "~y"))) (.binary .exp (.name "xpub") (.name "~y"))))]⟩]
}

theorem r05_safe : RuleSafe r05 := by
  intro rho hg hp
  have g0 : Good (rho "~sid") := hg.1 "~sid" (by decide)
  have g1 : Good (rho "~y") := hg.1 "~y" (by decide)
  have hs0_0 : Good (eval rho (.name "c")) := hp.1.1.1
  have g2 : Good (rho "c") := hs0_0
  have hs0_1 : Good (eval rho (.name "s")) := hp.1.1.2.1
  have g3 : Good (rho "s") := hs0_1
  have hs0_2 : Good (eval rho (.name "ident")) := hp.1.1.2.2.1
  have g4 : Good (rho "ident") := hs0_2
  have hs1_0 : Good (eval rho (.binary .pair (.name "c") (.binary .pair (.name "xpub") (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "ident")) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub")))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s"))))))) := hp.2.1.1.1
  have g5 : Good (rho "xpub") := ((pair_good (eval rho (.name "xpub")) (eval rho (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "ident")) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub")))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s")))))).mp (((pair_good (eval rho (.name "c")) (eval rho (.binary .pair (.name "xpub") (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "ident")) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub")))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s"))))))).mp (hs1_0)).2)).1
  exact ⟨⟨⟨g2, ⟨g0, ⟨good_zero, ⟨good_zero, ⟨good_zero, ⟨g4, ⟨((pair_good (eval rho (.binary .pair (.pub "MBD3") (.name "~sid"))) (eval rho (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub"))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "ident")) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub")))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s")))))) (.binary .exp (.pub "g") (.name "~y")))))).mpr ⟨((pair_good (eval rho (.pub "MBD3")) (eval rho (.name "~sid"))).mpr ⟨good_zero, g0⟩), good_zero⟩), True.intro⟩⟩⟩⟩⟩⟩⟩, True.intro⟩, True.intro⟩

def r06 : RuleSchema := {
  label := "RegisterInitialRoot"
  fresh := []
  pre := [⟨"PendingInitialRoot", false, [(.name "c"), (.name "sid"), (.name "ypub"), (.name "hf"), (.name "controlKey"), (.name "upKey"), (.name "downKey"), (.name "ident"), (.name "ct2")]⟩]
  actions := [⟨"ServerCandidate", false, [(.name "c"), (.name "sid"), (.name "hf"), (.name "controlKey"), (.name "upKey"), (.name "downKey")]⟩, ⟨"JointRegistered", false, [(.name "c"), (.name "sid"), (.name "sid"), (.name "hf"), (.name "controlKey"), (.name "upKey"), (.name "downKey")]⟩]
  post := [⟨"ServerRootPending", false, [(.name "c"), (.name "sid"), (.name "controlKey"), (.name "upKey"), (.name "downKey"), (.name "ident")]⟩, ⟨"ServerCarrierKey", true, [(.name "c"), (.name "sid"), (.name "controlKey"), (.name "upKey"), (.name "downKey")]⟩, ⟨"Out", false, [(.binary .pair (.name "c") (.binary .pair (.name "ypub") (.name "ct2")))]⟩, ⟨"Out", false, [(.name "sid")]⟩]
}

theorem r06_safe : RuleSafe r06 := by
  intro rho hg hp
  have hs0_0 : Good (eval rho (.name "c")) := hp.1.1.1
  have g0 : Good (rho "c") := hs0_0
  have hs0_1 : Good (eval rho (.name "sid")) := hp.1.1.2.1
  have g1 : Good (rho "sid") := hs0_1
  have hs0_2 : Good (eval rho (.name "ypub")) := hp.1.1.2.2.1
  have g2 : Good (rho "ypub") := hs0_2
  have hs0_3 : Good (eval rho (.name "hf")) := hp.1.1.2.2.2.1
  have g3 : Good (rho "hf") := hs0_3
  have hs0_4 : Good (eval rho (.name "controlKey")) := hp.1.1.2.2.2.2.1
  have g4 : Good (rho "controlKey") := hs0_4
  have hs0_5 : Good (eval rho (.name "ident")) := hp.1.1.2.2.2.2.2.1
  have g5 : Good (rho "ident") := hs0_5
  have hs0_6 : Good (eval rho (.name "ct2")) := hp.1.1.2.2.2.2.2.2.1
  have g6 : Good (rho "ct2") := hs0_6
  exact ⟨⟨⟨g0, ⟨g1, ⟨g4, ⟨g5, True.intro⟩⟩⟩⟩, True.intro⟩, ⟨⟨⟨g0, ⟨g1, ⟨g4, True.intro⟩⟩⟩, True.intro⟩, ⟨⟨⟨((pair_good (eval rho (.name "c")) (eval rho (.binary .pair (.name "ypub") (.name "ct2")))).mpr ⟨g0, ((pair_good (eval rho (.name "ypub")) (eval rho (.name "ct2"))).mpr ⟨g2, g6⟩)⟩), True.intro⟩, True.intro⟩, ⟨⟨⟨g1, True.intro⟩, True.intro⟩, True.intro⟩⟩⟩⟩

def r07 : RuleSchema := {
  label := "ClientComplete"
  fresh := []
  pre := [⟨"IState", false, [(.name "c"), (.name "x"), (.name "xpub"), (.name "ck1"), (.name "after1"), (.name "ident")]⟩, ⟨"In", false, [(.binary .pair (.name "c") (.binary .pair (.name "ypub") (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "sid")) (.unary .hash (.binary .pair (.name "after1") (.name "ypub")))) (.binary .expand (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "x"))))))]⟩]
  actions := [⟨"NoiseSplit", false, [(.pub "client"), (.name "c"), (.name "sid")]⟩, ⟨"ControlSecretExported", false, [(.pub "client"), (.name "c"), (.name "sid"), (.binary .mac (.binary .mix (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "x"))) (.pub "MBOX-NOISE-CONTROL-EXPORT-V1-NUL"))]⟩, ⟨"ControlKeyDerived", false, [(.pub "client"), (.name "c"), (.name "sid"), (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.name "after1") (.name "ypub"))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "sid")) (.unary .hash (.binary .pair (.name "after1") (.name "ypub")))) (.binary .expand (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "x")))))), (.binary .mac (.binary .mac (.binary .mix (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "x"))) (.pub "MBOX-NOISE-CONTROL-EXPORT-V1-NUL")) (.binary .pair (.pub "MBOX-HTTP-CONTROL-V2-NUL-KEY-NUL") (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.name "after1") (.name "ypub"))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "sid")) (.unary .hash (.binary .pair (.name "after1") (.name "ypub")))) (.binary .expand (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "x")))))) (.name "sid")))), (.binary .expand (.binary .mix (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "x"))) (.pub "split-c1")), (.binary .expand (.binary .mix (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "x"))) (.pub "split-c2"))]⟩, ⟨"ClientNoiseComplete", false, [(.name "c"), (.name "sid"), (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.name "after1") (.name "ypub"))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "sid")) (.unary .hash (.binary .pair (.name "after1") (.name "ypub")))) (.binary .expand (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "x")))))), (.binary .mac (.binary .mac (.binary .mix (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "x"))) (.pub "MBOX-NOISE-CONTROL-EXPORT-V1-NUL")) (.binary .pair (.pub "MBOX-HTTP-CONTROL-V2-NUL-KEY-NUL") (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.name "after1") (.name "ypub"))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "sid")) (.unary .hash (.binary .pair (.name "after1") (.name "ypub")))) (.binary .expand (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "x")))))) (.name "sid")))), (.binary .expand (.binary .mix (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "x"))) (.pub "split-c1")), (.binary .expand (.binary .mix (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "x"))) (.pub "split-c2"))]⟩, ⟨"JointCompleted", false, [(.name "c"), (.name "sid"), (.name "sid"), (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.name "after1") (.name "ypub"))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "sid")) (.unary .hash (.binary .pair (.name "after1") (.name "ypub")))) (.binary .expand (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "x")))))), (.binary .mac (.binary .mac (.binary .mix (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "x"))) (.pub "MBOX-NOISE-CONTROL-EXPORT-V1-NUL")) (.binary .pair (.pub "MBOX-HTTP-CONTROL-V2-NUL-KEY-NUL") (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.name "after1") (.name "ypub"))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "sid")) (.unary .hash (.binary .pair (.name "after1") (.name "ypub")))) (.binary .expand (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "x")))))) (.name "sid")))), (.binary .expand (.binary .mix (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "x"))) (.pub "split-c1")), (.binary .expand (.binary .mix (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "x"))) (.pub "split-c2"))]⟩]
  post := [⟨"ClientRootPending", false, [(.name "c"), (.name "sid"), (.binary .mac (.binary .mac (.binary .mix (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "x"))) (.pub "MBOX-NOISE-CONTROL-EXPORT-V1-NUL")) (.binary .pair (.pub "MBOX-HTTP-CONTROL-V2-NUL-KEY-NUL") (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.name "after1") (.name "ypub"))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "sid")) (.unary .hash (.binary .pair (.name "after1") (.name "ypub")))) (.binary .expand (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "x")))))) (.name "sid")))), (.binary .expand (.binary .mix (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "x"))) (.pub "split-c1")), (.binary .expand (.binary .mix (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "x"))) (.pub "split-c2")), (.name "ident")]⟩, ⟨"ClientCarrierKey", true, [(.name "c"), (.name "sid"), (.binary .mac (.binary .mac (.binary .mix (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "x"))) (.pub "MBOX-NOISE-CONTROL-EXPORT-V1-NUL")) (.binary .pair (.pub "MBOX-HTTP-CONTROL-V2-NUL-KEY-NUL") (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.name "after1") (.name "ypub"))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "sid")) (.unary .hash (.binary .pair (.name "after1") (.name "ypub")))) (.binary .expand (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "x")))))) (.name "sid")))), (.binary .expand (.binary .mix (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "x"))) (.pub "split-c1")), (.binary .expand (.binary .mix (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "x"))) (.pub "split-c2"))]⟩]
}

theorem r07_safe : RuleSafe r07 := by
  intro rho hg hp
  have hs0_0 : Good (eval rho (.name "c")) := hp.1.1.1
  have g0 : Good (rho "c") := hs0_0
  have hs0_1 : Good (eval rho (.name "x")) := hp.1.1.2.1
  have g1 : Good (rho "x") := hs0_1
  have hs0_2 : Good (eval rho (.name "xpub")) := hp.1.1.2.2.1
  have g2 : Good (rho "xpub") := hs0_2
  have hs0_3 : Good (eval rho (.name "after1")) := hp.1.1.2.2.2.1
  have g3 : Good (rho "after1") := hs0_3
  have hs0_4 : Good (eval rho (.name "ident")) := hp.1.1.2.2.2.2.1
  have g4 : Good (rho "ident") := hs0_4
  have hs1_0 : Good (eval rho (.binary .pair (.name "c") (.binary .pair (.name "ypub") (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "sid")) (.unary .hash (.binary .pair (.name "after1") (.name "ypub")))) (.binary .expand (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "x"))))))) := hp.2.1.1.1
  have g5 : Good (rho "sid") := ((pair_good (eval rho (.pub "MBD3")) (eval rho (.name "sid"))).mp (((pair_good (eval rho (.binary .pair (.pub "MBD3") (.name "sid"))) (eval rho (.unary .hash (.binary .pair (.name "after1") (.name "ypub"))))).mp (((pair_good (eval rho (.name "ypub")) (eval rho (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "sid")) (.unary .hash (.binary .pair (.name "after1") (.name "ypub")))) (.binary .expand (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "x")))))).mp (((pair_good (eval rho (.name "c")) (eval rho (.binary .pair (.name "ypub") (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "sid")) (.unary .hash (.binary .pair (.name "after1") (.name "ypub")))) (.binary .expand (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "x"))))))).mp (hs1_0)).2)).2)).1)).2
  have g6 : Good (rho "ypub") := ((pair_good (eval rho (.name "ypub")) (eval rho (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "sid")) (.unary .hash (.binary .pair (.name "after1") (.name "ypub")))) (.binary .expand (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "x")))))).mp (((pair_good (eval rho (.name "c")) (eval rho (.binary .pair (.name "ypub") (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "sid")) (.unary .hash (.binary .pair (.name "after1") (.name "ypub")))) (.binary .expand (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "x"))))))).mp (hs1_0)).2)).1
  exact ⟨⟨⟨g0, ⟨g5, ⟨good_zero, ⟨g4, True.intro⟩⟩⟩⟩, True.intro⟩, ⟨⟨⟨g0, ⟨g5, ⟨good_zero, True.intro⟩⟩⟩, True.intro⟩, True.intro⟩⟩

def r08 : RuleSchema := {
  label := "RevealCarrierControlKey"
  fresh := []
  pre := [⟨"ServerCarrierKey", true, [(.name "c"), (.name "sid"), (.name "controlKey"), (.name "upKey"), (.name "downKey")]⟩]
  actions := [⟨"CarrierControlKeyRevealed", false, [(.name "c"), (.name "sid"), (.name "controlKey")]⟩]
  post := [⟨"Out", false, [(.name "controlKey")]⟩]
}

theorem r08_safe : RuleSafe r08 := by
  intro rho hg hp
  have hs0_0 : Good (eval rho (.name "c")) := hp.1.1.1
  have g0 : Good (rho "c") := hs0_0
  have hs0_1 : Good (eval rho (.name "sid")) := hp.1.1.2.1
  have g1 : Good (rho "sid") := hs0_1
  have hs0_2 : Good (eval rho (.name "controlKey")) := hp.1.1.2.2.1
  have g2 : Good (rho "controlKey") := hs0_2
  exact ⟨⟨⟨g2, True.intro⟩, True.intro⟩, True.intro⟩

def r09 : RuleSchema := {
  label := "ClientBindProof"
  fresh := ["~aptcpSID"]
  pre := [⟨"ClientRootPending", false, [(.name "c"), (.name "root"), (.name "rootKey"), (.name "upKey"), (.name "downKey"), (.name "ident")]⟩, ⟨"Fr", false, [(.name "~aptcpSID")]⟩]
  actions := [⟨"ClientBindProofIssued", false, [(.name "c"), (.name "root"), (.name "~aptcpSID"), (.name "rootKey")]⟩]
  post := [⟨"ClientBindSent", false, [(.name "c"), (.name "root"), (.name "rootKey"), (.name "upKey"), (.name "downKey"), (.name "ident"), (.name "~aptcpSID")]⟩, ⟨"Out", false, [(.binary .pair (.name "root") (.binary .pair (.name "~aptcpSID") (.binary .mac (.name "rootKey") (.binary .pair (.pub "MBOX/MBD3/LOCAL-BINDING/v1-NUL") (.binary .pair (.pub "client") (.binary .pair (.pub "NUL") (.name "~aptcpSID")))))))]⟩]
}

theorem r09_safe : RuleSafe r09 := by
  intro rho hg hp
  have g0 : Good (rho "~aptcpSID") := hg.1 "~aptcpSID" (by decide)
  have hs0_0 : Good (eval rho (.name "c")) := hp.1.1.1
  have g1 : Good (rho "c") := hs0_0
  have hs0_1 : Good (eval rho (.name "root")) := hp.1.1.2.1
  have g2 : Good (rho "root") := hs0_1
  have hs0_2 : Good (eval rho (.name "rootKey")) := hp.1.1.2.2.1
  have g3 : Good (rho "rootKey") := hs0_2
  have hs0_3 : Good (eval rho (.name "ident")) := hp.1.1.2.2.2.1
  have g4 : Good (rho "ident") := hs0_3
  exact ⟨⟨⟨g1, ⟨g2, ⟨g3, ⟨g4, ⟨g0, True.intro⟩⟩⟩⟩⟩, True.intro⟩, ⟨⟨⟨((pair_good (eval rho (.name "root")) (eval rho (.binary .pair (.name "~aptcpSID") (.binary .mac (.name "rootKey") (.binary .pair (.pub "MBOX/MBD3/LOCAL-BINDING/v1-NUL") (.binary .pair (.pub "client") (.binary .pair (.pub "NUL") (.name "~aptcpSID")))))))).mpr ⟨g2, ((pair_good (eval rho (.name "~aptcpSID")) (eval rho (.binary .mac (.name "rootKey") (.binary .pair (.pub "MBOX/MBD3/LOCAL-BINDING/v1-NUL") (.binary .pair (.pub "client") (.binary .pair (.pub "NUL") (.name "~aptcpSID"))))))).mpr ⟨g0, good_zero⟩)⟩), True.intro⟩, True.intro⟩, True.intro⟩⟩

def r10 : RuleSchema := {
  label := "ServerBindProof"
  fresh := []
  pre := [⟨"ServerRootPending", false, [(.name "c"), (.name "root"), (.name "rootKey"), (.name "upKey"), (.name "downKey"), (.name "ident")]⟩, ⟨"In", false, [(.binary .pair (.name "root") (.binary .pair (.name "aptcpSID") (.binary .mac (.name "rootKey") (.binary .pair (.pub "MBOX/MBD3/LOCAL-BINDING/v1-NUL") (.binary .pair (.pub "client") (.binary .pair (.pub "NUL") (.name "aptcpSID")))))))]⟩]
  actions := [⟨"ServerBindAccepted", false, [(.name "c"), (.name "root"), (.name "aptcpSID"), (.name "rootKey")]⟩, ⟨"RootBound", false, [(.name "c"), (.name "root"), (.name "rootKey"), (.name "aptcpSID")]⟩]
  post := [⟨"ServerRootBound", true, [(.name "c"), (.name "root"), (.name "rootKey"), (.name "upKey"), (.name "downKey"), (.name "ident"), (.name "aptcpSID")]⟩, ⟨"Out", false, [(.binary .pair (.name "root") (.binary .pair (.name "aptcpSID") (.binary .mac (.name "rootKey") (.binary .pair (.pub "MBOX/MBD3/LOCAL-BINDING/v1-NUL") (.binary .pair (.pub "server") (.binary .pair (.pub "NUL") (.name "aptcpSID")))))))]⟩]
}

theorem r10_safe : RuleSafe r10 := by
  intro rho hg hp
  have hs0_0 : Good (eval rho (.name "c")) := hp.1.1.1
  have g0 : Good (rho "c") := hs0_0
  have hs0_1 : Good (eval rho (.name "root")) := hp.1.1.2.1
  have g1 : Good (rho "root") := hs0_1
  have hs0_2 : Good (eval rho (.name "rootKey")) := hp.1.1.2.2.1
  have g2 : Good (rho "rootKey") := hs0_2
  have hs0_3 : Good (eval rho (.name "ident")) := hp.1.1.2.2.2.1
  have g3 : Good (rho "ident") := hs0_3
  have hs1_0 : Good (eval rho (.binary .pair (.name "root") (.binary .pair (.name "aptcpSID") (.binary .mac (.name "rootKey") (.binary .pair (.pub "MBOX/MBD3/LOCAL-BINDING/v1-NUL") (.binary .pair (.pub "client") (.binary .pair (.pub "NUL") (.name "aptcpSID")))))))) := hp.2.1.1.1
  have g4 : Good (rho "aptcpSID") := ((pair_good (eval rho (.name "aptcpSID")) (eval rho (.binary .mac (.name "rootKey") (.binary .pair (.pub "MBOX/MBD3/LOCAL-BINDING/v1-NUL") (.binary .pair (.pub "client") (.binary .pair (.pub "NUL") (.name "aptcpSID"))))))).mp (((pair_good (eval rho (.name "root")) (eval rho (.binary .pair (.name "aptcpSID") (.binary .mac (.name "rootKey") (.binary .pair (.pub "MBOX/MBD3/LOCAL-BINDING/v1-NUL") (.binary .pair (.pub "client") (.binary .pair (.pub "NUL") (.name "aptcpSID")))))))).mp (hs1_0)).2)).1
  exact ⟨⟨⟨g0, ⟨g1, ⟨g2, ⟨g3, ⟨g4, True.intro⟩⟩⟩⟩⟩, True.intro⟩, ⟨⟨⟨((pair_good (eval rho (.name "root")) (eval rho (.binary .pair (.name "aptcpSID") (.binary .mac (.name "rootKey") (.binary .pair (.pub "MBOX/MBD3/LOCAL-BINDING/v1-NUL") (.binary .pair (.pub "server") (.binary .pair (.pub "NUL") (.name "aptcpSID")))))))).mpr ⟨g1, ((pair_good (eval rho (.name "aptcpSID")) (eval rho (.binary .mac (.name "rootKey") (.binary .pair (.pub "MBOX/MBD3/LOCAL-BINDING/v1-NUL") (.binary .pair (.pub "server") (.binary .pair (.pub "NUL") (.name "aptcpSID"))))))).mpr ⟨g4, good_zero⟩)⟩), True.intro⟩, True.intro⟩, True.intro⟩⟩

def r11 : RuleSchema := {
  label := "ClientBindAccept"
  fresh := []
  pre := [⟨"ClientBindSent", false, [(.name "c"), (.name "root"), (.name "rootKey"), (.name "upKey"), (.name "downKey"), (.name "ident"), (.name "aptcpSID")]⟩, ⟨"In", false, [(.binary .pair (.name "root") (.binary .pair (.name "aptcpSID") (.binary .mac (.name "rootKey") (.binary .pair (.pub "MBOX/MBD3/LOCAL-BINDING/v1-NUL") (.binary .pair (.pub "server") (.binary .pair (.pub "NUL") (.name "aptcpSID")))))))]⟩]
  actions := [⟨"ClientAPTBound", false, [(.name "c"), (.name "root"), (.name "aptcpSID"), (.name "rootKey")]⟩]
  post := [⟨"ClientRootBound", true, [(.name "c"), (.name "root"), (.name "rootKey"), (.name "upKey"), (.name "downKey"), (.name "ident"), (.name "aptcpSID")]⟩]
}

theorem r11_safe : RuleSafe r11 := by
  intro rho hg hp
  have hs0_0 : Good (eval rho (.name "c")) := hp.1.1.1
  have g0 : Good (rho "c") := hs0_0
  have hs0_1 : Good (eval rho (.name "root")) := hp.1.1.2.1
  have g1 : Good (rho "root") := hs0_1
  have hs0_2 : Good (eval rho (.name "rootKey")) := hp.1.1.2.2.1
  have g2 : Good (rho "rootKey") := hs0_2
  have hs0_3 : Good (eval rho (.name "ident")) := hp.1.1.2.2.2.1
  have g3 : Good (rho "ident") := hs0_3
  have hs0_4 : Good (eval rho (.name "aptcpSID")) := hp.1.1.2.2.2.2.1
  have g4 : Good (rho "aptcpSID") := hs0_4
  have hs1_0 : Good (eval rho (.binary .pair (.name "root") (.binary .pair (.name "aptcpSID") (.binary .mac (.name "rootKey") (.binary .pair (.pub "MBOX/MBD3/LOCAL-BINDING/v1-NUL") (.binary .pair (.pub "server") (.binary .pair (.pub "NUL") (.name "aptcpSID")))))))) := hp.2.1.1.1
  exact ⟨⟨⟨g0, ⟨g1, ⟨g2, ⟨g3, ⟨g4, True.intro⟩⟩⟩⟩⟩, True.intro⟩, True.intro⟩

def r12 : RuleSchema := {
  label := "ClientResumeOpen"
  fresh := ["~rx"]
  pre := [⟨"Cred", true, [(.name "c"), (.name "rs"), (.name "p"), (.name "ident")]⟩, ⟨"ClientRootBound", true, [(.name "c"), (.name "root"), (.name "rootKey"), (.name "upRoot"), (.name "downRoot"), (.name "ident"), (.name "aptcpSID")]⟩, ⟨"Fr", false, [(.name "~rx")]⟩]
  actions := [⟨"ResumeProofIssued", false, [(.name "c"), (.name "root"), (.binary .exp (.pub "g") (.name "~rx")), (.name "rootKey")]⟩, ⟨"ResumeIssued", false, [(.name "c"), (.name "root"), (.binary .exp (.pub "g") (.name "~rx"))]⟩]
  post := [⟨"IResume", false, [(.name "c"), (.name "root"), (.name "~rx"), (.binary .exp (.pub "g") (.name "~rx")), (.binary .mix (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.binary .exp (.pub "g") (.name "~rx"))) (.binary .exp (.name "rs") (.name "~rx"))), (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.name "rs"))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.binary .exp (.pub "g") (.name "~rx")))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.binary .pair (.name "ident") (.binary .pair (.name "root") (.binary .mac (.name "rootKey") (.binary .pair (.pub "MBOX/MBD3/LOCAL-BINDING/v1-NUL") (.binary .pair (.pub "carrier-resume-v2") (.binary .pair (.pub "NUL") (.binary .pair (.name "root") (.binary .exp (.pub "g") (.name "~rx")))))))))) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.name "rs"))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.binary .exp (.pub "g") (.name "~rx"))))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.binary .exp (.pub "g") (.name "~rx"))) (.binary .exp (.name "rs") (.name "~rx")))))), (.name "ident")]⟩, ⟨"Out", false, [(.binary .pair (.name "c") (.binary .pair (.binary .exp (.pub "g") (.name "~rx")) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.binary .pair (.name "ident") (.binary .pair (.name "root") (.binary .mac (.name "rootKey") (.binary .pair (.pub "MBOX/MBD3/LOCAL-BINDING/v1-NUL") (.binary .pair (.pub "carrier-resume-v2") (.binary .pair (.pub "NUL") (.binary .pair (.name "root") (.binary .exp (.pub "g") (.name "~rx")))))))))) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.name "rs"))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.binary .exp (.pub "g") (.name "~rx"))))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.binary .exp (.pub "g") (.name "~rx"))) (.binary .exp (.name "rs") (.name "~rx"))))))]⟩]
}

theorem r12_safe : RuleSafe r12 := by
  intro rho hg hp
  have g0 : Good (rho "~rx") := hg.1 "~rx" (by decide)
  have hs0_0 : Good (eval rho (.name "c")) := hp.1.1.1
  have g1 : Good (rho "c") := hs0_0
  have hs0_1 : Good (eval rho (.name "rs")) := hp.1.1.2.1
  have g2 : Good (rho "rs") := hs0_1
  have hs0_2 : Good (eval rho (.name "ident")) := hp.1.1.2.2.1
  have g3 : Good (rho "ident") := hs0_2
  have hs1_0 : Good (eval rho (.name "c")) := hp.2.1.1.1
  have hs1_1 : Good (eval rho (.name "root")) := hp.2.1.1.2.1
  have g4 : Good (rho "root") := hs1_1
  have hs1_2 : Good (eval rho (.name "rootKey")) := hp.2.1.1.2.2.1
  have g5 : Good (rho "rootKey") := hs1_2
  have hs1_3 : Good (eval rho (.name "ident")) := hp.2.1.1.2.2.2.1
  have hs1_4 : Good (eval rho (.name "aptcpSID")) := hp.2.1.1.2.2.2.2.1
  have g6 : Good (rho "aptcpSID") := hs1_4
  exact ⟨⟨⟨g1, ⟨g4, ⟨g0, ⟨good_zero, ⟨good_zero, ⟨g3, True.intro⟩⟩⟩⟩⟩⟩, True.intro⟩, ⟨⟨⟨((pair_good (eval rho (.name "c")) (eval rho (.binary .pair (.binary .exp (.pub "g") (.name "~rx")) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.binary .pair (.name "ident") (.binary .pair (.name "root") (.binary .mac (.name "rootKey") (.binary .pair (.pub "MBOX/MBD3/LOCAL-BINDING/v1-NUL") (.binary .pair (.pub "carrier-resume-v2") (.binary .pair (.pub "NUL") (.binary .pair (.name "root") (.binary .exp (.pub "g") (.name "~rx")))))))))) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.name "rs"))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.binary .exp (.pub "g") (.name "~rx"))))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.binary .exp (.pub "g") (.name "~rx"))) (.binary .exp (.name "rs") (.name "~rx"))))))).mpr ⟨g1, ((pair_good (eval rho (.binary .exp (.pub "g") (.name "~rx"))) (eval rho (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.binary .pair (.name "ident") (.binary .pair (.name "root") (.binary .mac (.name "rootKey") (.binary .pair (.pub "MBOX/MBD3/LOCAL-BINDING/v1-NUL") (.binary .pair (.pub "carrier-resume-v2") (.binary .pair (.pub "NUL") (.binary .pair (.name "root") (.binary .exp (.pub "g") (.name "~rx")))))))))) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.name "rs"))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.binary .exp (.pub "g") (.name "~rx"))))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.binary .exp (.pub "g") (.name "~rx"))) (.binary .exp (.name "rs") (.name "~rx")))))).mpr ⟨good_zero, ((pair_good (eval rho (.binary .pair (.pub "MBD3") (.binary .pair (.name "ident") (.binary .pair (.name "root") (.binary .mac (.name "rootKey") (.binary .pair (.pub "MBOX/MBD3/LOCAL-BINDING/v1-NUL") (.binary .pair (.pub "carrier-resume-v2") (.binary .pair (.pub "NUL") (.binary .pair (.name "root") (.binary .exp (.pub "g") (.name "~rx"))))))))))) (eval rho (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.name "rs"))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.binary .exp (.pub "g") (.name "~rx")))))).mpr ⟨((pair_good (eval rho (.pub "MBD3")) (eval rho (.binary .pair (.name "ident") (.binary .pair (.name "root") (.binary .mac (.name "rootKey") (.binary .pair (.pub "MBOX/MBD3/LOCAL-BINDING/v1-NUL") (.binary .pair (.pub "carrier-resume-v2") (.binary .pair (.pub "NUL") (.binary .pair (.name "root") (.binary .exp (.pub "g") (.name "~rx"))))))))))).mpr ⟨good_zero, ((pair_good (eval rho (.name "ident")) (eval rho (.binary .pair (.name "root") (.binary .mac (.name "rootKey") (.binary .pair (.pub "MBOX/MBD3/LOCAL-BINDING/v1-NUL") (.binary .pair (.pub "carrier-resume-v2") (.binary .pair (.pub "NUL") (.binary .pair (.name "root") (.binary .exp (.pub "g") (.name "~rx")))))))))).mpr ⟨g3, ((pair_good (eval rho (.name "root")) (eval rho (.binary .mac (.name "rootKey") (.binary .pair (.pub "MBOX/MBD3/LOCAL-BINDING/v1-NUL") (.binary .pair (.pub "carrier-resume-v2") (.binary .pair (.pub "NUL") (.binary .pair (.name "root") (.binary .exp (.pub "g") (.name "~rx"))))))))).mpr ⟨g4, good_zero⟩)⟩)⟩), good_zero⟩)⟩)⟩), True.intro⟩, True.intro⟩, True.intro⟩⟩

def r13 : RuleSchema := {
  label := "ServerResumeHandshake"
  fresh := ["~ry", "~sid2"]
  pre := [⟨"ServerCred", true, [(.name "c"), (.name "s"), (.name "p"), (.name "ident")]⟩, ⟨"In", false, [(.binary .pair (.name "c") (.binary .pair (.name "xpub") (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.binary .pair (.name "ident") (.binary .pair (.name "root") (.name "proof")))) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub")))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s"))))))]⟩, ⟨"Fr", false, [(.name "~ry")]⟩, ⟨"Fr", false, [(.name "~sid2")]⟩]
  actions := [⟨"NoiseSplit", false, [(.pub "server"), (.name "c"), (.name "~sid2")]⟩, ⟨"ControlSecretExported", false, [(.pub "server"), (.name "c"), (.name "~sid2"), (.binary .mac (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s"))) (.binary .exp (.pub "g") (.name "~ry"))) (.binary .exp (.name "xpub") (.name "~ry"))) (.pub "MBOX-NOISE-CONTROL-EXPORT-V1-NUL"))]⟩, ⟨"ControlKeyDerived", false, [(.pub "server"), (.name "c"), (.name "~sid2"), (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub"))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.binary .pair (.name "ident") (.binary .pair (.name "root") (.name "proof")))) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub")))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s")))))) (.binary .exp (.pub "g") (.name "~ry")))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "~sid2")) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub"))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.binary .pair (.name "ident") (.binary .pair (.name "root") (.name "proof")))) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub")))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s")))))) (.binary .exp (.pub "g") (.name "~ry"))))) (.binary .expand (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s"))) (.binary .exp (.pub "g") (.name "~ry"))) (.binary .exp (.name "xpub") (.name "~ry")))))), (.binary .mac (.binary .mac (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s"))) (.binary .exp (.pub "g") (.name "~ry"))) (.binary .exp (.name "xpub") (.name "~ry"))) (.pub "MBOX-NOISE-CONTROL-EXPORT-V1-NUL")) (.binary .pair (.pub "MBOX-HTTP-CONTROL-V2-NUL-KEY-NUL") (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub"))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.binary .pair (.name "ident") (.binary .pair (.name "root") (.name "proof")))) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub")))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s")))))) (.binary .exp (.pub "g") (.name "~ry")))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "~sid2")) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub"))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.binary .pair (.name "ident") (.binary .pair (.name "root") (.name "proof")))) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub")))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s")))))) (.binary .exp (.pub "g") (.name "~ry"))))) (.binary .expand (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s"))) (.binary .exp (.pub "g") (.name "~ry"))) (.binary .exp (.name "xpub") (.name "~ry")))))) (.name "~sid2")))), (.binary .expand (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s"))) (.binary .exp (.pub "g") (.name "~ry"))) (.binary .exp (.name "xpub") (.name "~ry"))) (.pub "split-c1")), (.binary .expand (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s"))) (.binary .exp (.pub "g") (.name "~ry"))) (.binary .exp (.name "xpub") (.name "~ry"))) (.pub "split-c2"))]⟩, ⟨"ServerResumeHandshakeComplete", false, [(.name "c"), (.name "root"), (.name "~sid2"), (.name "xpub"), (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub"))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.binary .pair (.name "ident") (.binary .pair (.name "root") (.name "proof")))) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub")))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s")))))) (.binary .exp (.pub "g") (.name "~ry")))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "~sid2")) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub"))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.binary .pair (.name "ident") (.binary .pair (.name "root") (.name "proof")))) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub")))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s")))))) (.binary .exp (.pub "g") (.name "~ry"))))) (.binary .expand (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s"))) (.binary .exp (.pub "g") (.name "~ry"))) (.binary .exp (.name "xpub") (.name "~ry")))))), (.binary .mac (.binary .mac (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s"))) (.binary .exp (.pub "g") (.name "~ry"))) (.binary .exp (.name "xpub") (.name "~ry"))) (.pub "MBOX-NOISE-CONTROL-EXPORT-V1-NUL")) (.binary .pair (.pub "MBOX-HTTP-CONTROL-V2-NUL-KEY-NUL") (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub"))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.binary .pair (.name "ident") (.binary .pair (.name "root") (.name "proof")))) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub")))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s")))))) (.binary .exp (.pub "g") (.name "~ry")))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "~sid2")) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub"))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.binary .pair (.name "ident") (.binary .pair (.name "root") (.name "proof")))) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub")))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s")))))) (.binary .exp (.pub "g") (.name "~ry"))))) (.binary .expand (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s"))) (.binary .exp (.pub "g") (.name "~ry"))) (.binary .exp (.name "xpub") (.name "~ry")))))) (.name "~sid2")))), (.binary .expand (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s"))) (.binary .exp (.pub "g") (.name "~ry"))) (.binary .exp (.name "xpub") (.name "~ry"))) (.pub "split-c1")), (.binary .expand (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s"))) (.binary .exp (.pub "g") (.name "~ry"))) (.binary .exp (.name "xpub") (.name "~ry"))) (.pub "split-c2"))]⟩]
  post := [⟨"PendingResume", false, [(.name "c"), (.name "root"), (.name "xpub"), (.name "proof"), (.name "ident"), (.name "~sid2"), (.binary .exp (.pub "g") (.name "~ry")), (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub"))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.binary .pair (.name "ident") (.binary .pair (.name "root") (.name "proof")))) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub")))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s")))))) (.binary .exp (.pub "g") (.name "~ry")))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "~sid2")) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub"))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.binary .pair (.name "ident") (.binary .pair (.name "root") (.name "proof")))) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub")))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s")))))) (.binary .exp (.pub "g") (.name "~ry"))))) (.binary .expand (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s"))) (.binary .exp (.pub "g") (.name "~ry"))) (.binary .exp (.name "xpub") (.name "~ry")))))), (.binary .mac (.binary .mac (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s"))) (.binary .exp (.pub "g") (.name "~ry"))) (.binary .exp (.name "xpub") (.name "~ry"))) (.pub "MBOX-NOISE-CONTROL-EXPORT-V1-NUL")) (.binary .pair (.pub "MBOX-HTTP-CONTROL-V2-NUL-KEY-NUL") (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub"))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.binary .pair (.name "ident") (.binary .pair (.name "root") (.name "proof")))) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub")))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s")))))) (.binary .exp (.pub "g") (.name "~ry")))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "~sid2")) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub"))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.binary .pair (.name "ident") (.binary .pair (.name "root") (.name "proof")))) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub")))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s")))))) (.binary .exp (.pub "g") (.name "~ry"))))) (.binary .expand (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s"))) (.binary .exp (.pub "g") (.name "~ry"))) (.binary .exp (.name "xpub") (.name "~ry")))))) (.name "~sid2")))), (.binary .expand (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s"))) (.binary .exp (.pub "g") (.name "~ry"))) (.binary .exp (.name "xpub") (.name "~ry"))) (.pub "split-c1")), (.binary .expand (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s"))) (.binary .exp (.pub "g") (.name "~ry"))) (.binary .exp (.name "xpub") (.name "~ry"))) (.pub "split-c2")), (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "~sid2")) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub"))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.binary .pair (.name "ident") (.binary .pair (.name "root") (.name "proof")))) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub")))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s")))))) (.binary .exp (.pub "g") (.name "~ry"))))) (.binary .expand (.binary .mix (.binary .mix (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s"))) (.binary .exp (.pub "g") (.name "~ry"))) (.binary .exp (.name "xpub") (.name "~ry"))))]⟩]
}

theorem r13_safe : RuleSafe r13 := by
  intro rho hg hp
  have g0 : Good (rho "~ry") := hg.1 "~ry" (by decide)
  have g1 : Good (rho "~sid2") := hg.1 "~sid2" (by decide)
  have hs0_0 : Good (eval rho (.name "c")) := hp.1.1.1
  have g2 : Good (rho "c") := hs0_0
  have hs0_1 : Good (eval rho (.name "s")) := hp.1.1.2.1
  have g3 : Good (rho "s") := hs0_1
  have hs0_2 : Good (eval rho (.name "ident")) := hp.1.1.2.2.1
  have g4 : Good (rho "ident") := hs0_2
  have hs1_0 : Good (eval rho (.binary .pair (.name "c") (.binary .pair (.name "xpub") (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.binary .pair (.name "ident") (.binary .pair (.name "root") (.name "proof")))) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub")))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s"))))))) := hp.2.1.1.1
  have g5 : Good (rho "proof") := ((pair_good (eval rho (.name "root")) (eval rho (.name "proof"))).mp (((pair_good (eval rho (.name "ident")) (eval rho (.binary .pair (.name "root") (.name "proof")))).mp (((pair_good (eval rho (.pub "MBD3")) (eval rho (.binary .pair (.name "ident") (.binary .pair (.name "root") (.name "proof"))))).mp (((pair_good (eval rho (.binary .pair (.pub "MBD3") (.binary .pair (.name "ident") (.binary .pair (.name "root") (.name "proof"))))) (eval rho (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub"))))).mp (((pair_good (eval rho (.name "xpub")) (eval rho (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.binary .pair (.name "ident") (.binary .pair (.name "root") (.name "proof")))) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub")))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s")))))).mp (((pair_good (eval rho (.name "c")) (eval rho (.binary .pair (.name "xpub") (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.binary .pair (.name "ident") (.binary .pair (.name "root") (.name "proof")))) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub")))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s"))))))).mp (hs1_0)).2)).2)).1)).2)).2)).2
  have g6 : Good (rho "root") := ((pair_good (eval rho (.name "root")) (eval rho (.name "proof"))).mp (((pair_good (eval rho (.name "ident")) (eval rho (.binary .pair (.name "root") (.name "proof")))).mp (((pair_good (eval rho (.pub "MBD3")) (eval rho (.binary .pair (.name "ident") (.binary .pair (.name "root") (.name "proof"))))).mp (((pair_good (eval rho (.binary .pair (.pub "MBD3") (.binary .pair (.name "ident") (.binary .pair (.name "root") (.name "proof"))))) (eval rho (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub"))))).mp (((pair_good (eval rho (.name "xpub")) (eval rho (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.binary .pair (.name "ident") (.binary .pair (.name "root") (.name "proof")))) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub")))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s")))))).mp (((pair_good (eval rho (.name "c")) (eval rho (.binary .pair (.name "xpub") (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.binary .pair (.name "ident") (.binary .pair (.name "root") (.name "proof")))) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub")))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s"))))))).mp (hs1_0)).2)).2)).1)).2)).2)).1
  have g7 : Good (rho "xpub") := ((pair_good (eval rho (.name "xpub")) (eval rho (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.binary .pair (.name "ident") (.binary .pair (.name "root") (.name "proof")))) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub")))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s")))))).mp (((pair_good (eval rho (.name "c")) (eval rho (.binary .pair (.name "xpub") (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.binary .pair (.name "ident") (.binary .pair (.name "root") (.name "proof")))) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub")))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s"))))))).mp (hs1_0)).2)).1
  exact ⟨⟨⟨g2, ⟨g6, ⟨g7, ⟨g5, ⟨g4, ⟨g1, ⟨good_zero, ⟨good_zero, ⟨good_zero, ⟨((pair_good (eval rho (.binary .pair (.pub "MBD3") (.name "~sid2"))) (eval rho (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub"))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.binary .pair (.name "ident") (.binary .pair (.name "root") (.name "proof")))) (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.binary .pair (.pub "MBOX3-NOISE-CTRL2-RESUME2-NUL") (.name "c")))) (.binary .exp (.pub "g") (.name "s")))) (.binary .pskhash (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")))) (.name "xpub")))) (.binary .expand (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name "p")) (.name "xpub")) (.binary .exp (.name "xpub") (.name "s")))))) (.binary .exp (.pub "g") (.name "~ry")))))).mpr ⟨((pair_good (eval rho (.pub "MBD3")) (eval rho (.name "~sid2"))).mpr ⟨good_zero, g1⟩), good_zero⟩), True.intro⟩⟩⟩⟩⟩⟩⟩⟩⟩⟩, True.intro⟩, True.intro⟩

def r14 : RuleSchema := {
  label := "ServerAuthorizeResume"
  fresh := []
  pre := [⟨"PendingResume", false, [(.name "c"), (.name "root"), (.name "xpub"), (.binary .mac (.name "rootKey") (.binary .pair (.pub "MBOX/MBD3/LOCAL-BINDING/v1-NUL") (.binary .pair (.pub "carrier-resume-v2") (.binary .pair (.pub "NUL") (.binary .pair (.name "root") (.name "xpub")))))), (.name "ident"), (.name "sid2"), (.name "ypub"), (.name "hf2"), (.name "carrierKey2"), (.name "upKey2"), (.name "downKey2"), (.name "ct2")]⟩, ⟨"ServerRootBound", true, [(.name "c"), (.name "root"), (.name "rootKey"), (.name "upRoot"), (.name "downRoot"), (.name "ident"), (.name "aptcpSID")]⟩]
  actions := [⟨"ResumeAuthorized", false, [(.name "c"), (.name "root"), (.name "xpub"), (.name "rootKey")]⟩]
  post := [⟨"AuthorizedResume", false, [(.name "c"), (.name "root"), (.name "xpub"), (.name "rootKey"), (.name "ident"), (.name "sid2"), (.name "ypub"), (.name "hf2"), (.name "carrierKey2"), (.name "upKey2"), (.name "downKey2"), (.name "ct2")]⟩]
}

theorem r14_safe : RuleSafe r14 := by
  intro rho hg hp
  have hs0_0 : Good (eval rho (.name "c")) := hp.1.1.1
  have g0 : Good (rho "c") := hs0_0
  have hs0_1 : Good (eval rho (.name "root")) := hp.1.1.2.1
  have g1 : Good (rho "root") := hs0_1
  have hs0_2 : Good (eval rho (.name "xpub")) := hp.1.1.2.2.1
  have g2 : Good (rho "xpub") := hs0_2
  have hs0_3 : Good (eval rho (.binary .mac (.name "rootKey") (.binary .pair (.pub "MBOX/MBD3/LOCAL-BINDING/v1-NUL") (.binary .pair (.pub "carrier-resume-v2") (.binary .pair (.pub "NUL") (.binary .pair (.name "root") (.name "xpub"))))))) := hp.1.1.2.2.2.1
  have hs0_4 : Good (eval rho (.name "ident")) := hp.1.1.2.2.2.2.1
  have g3 : Good (rho "ident") := hs0_4
  have hs0_5 : Good (eval rho (.name "sid2")) := hp.1.1.2.2.2.2.2.1
  have g4 : Good (rho "sid2") := hs0_5
  have hs0_6 : Good (eval rho (.name "ypub")) := hp.1.1.2.2.2.2.2.2.1
  have g5 : Good (rho "ypub") := hs0_6
  have hs0_7 : Good (eval rho (.name "hf2")) := hp.1.1.2.2.2.2.2.2.2.1
  have g6 : Good (rho "hf2") := hs0_7
  have hs0_8 : Good (eval rho (.name "carrierKey2")) := hp.1.1.2.2.2.2.2.2.2.2.1
  have g7 : Good (rho "carrierKey2") := hs0_8
  have hs0_9 : Good (eval rho (.name "ct2")) := hp.1.1.2.2.2.2.2.2.2.2.2.1
  have g8 : Good (rho "ct2") := hs0_9
  have hs1_0 : Good (eval rho (.name "c")) := hp.2.1.1.1
  have hs1_1 : Good (eval rho (.name "root")) := hp.2.1.1.2.1
  have hs1_2 : Good (eval rho (.name "rootKey")) := hp.2.1.1.2.2.1
  have g9 : Good (rho "rootKey") := hs1_2
  have hs1_3 : Good (eval rho (.name "ident")) := hp.2.1.1.2.2.2.1
  have hs1_4 : Good (eval rho (.name "aptcpSID")) := hp.2.1.1.2.2.2.2.1
  have g10 : Good (rho "aptcpSID") := hs1_4
  exact ⟨⟨⟨g0, ⟨g1, ⟨g2, ⟨g9, ⟨g3, ⟨g4, ⟨g5, ⟨g6, ⟨g7, ⟨g8, True.intro⟩⟩⟩⟩⟩⟩⟩⟩⟩⟩, True.intro⟩, True.intro⟩

def r15 : RuleSchema := {
  label := "RegisterResumeCandidate"
  fresh := []
  pre := [⟨"AuthorizedResume", false, [(.name "c"), (.name "root"), (.name "xpub"), (.name "rootKey"), (.name "ident"), (.name "sid2"), (.name "ypub"), (.name "hf2"), (.name "carrierKey2"), (.name "upKey2"), (.name "downKey2"), (.name "ct2")]⟩]
  actions := [⟨"ResumeCandidate", false, [(.name "c"), (.name "root"), (.name "sid2"), (.name "xpub"), (.name "ypub"), (.name "hf2"), (.name "rootKey"), (.name "carrierKey2"), (.name "upKey2"), (.name "downKey2")]⟩, ⟨"JointRegistered", false, [(.name "c"), (.name "root"), (.name "sid2"), (.name "hf2"), (.name "carrierKey2"), (.name "upKey2"), (.name "downKey2")]⟩]
  post := [⟨"ServerCarrierKey", true, [(.name "c"), (.name "sid2"), (.name "carrierKey2"), (.name "upKey2"), (.name "downKey2")]⟩, ⟨"Out", false, [(.binary .pair (.name "c") (.binary .pair (.name "ypub") (.name "ct2")))]⟩, ⟨"Out", false, [(.name "sid2")]⟩]
}

theorem r15_safe : RuleSafe r15 := by
  intro rho hg hp
  have hs0_0 : Good (eval rho (.name "c")) := hp.1.1.1
  have g0 : Good (rho "c") := hs0_0
  have hs0_1 : Good (eval rho (.name "root")) := hp.1.1.2.1
  have g1 : Good (rho "root") := hs0_1
  have hs0_2 : Good (eval rho (.name "xpub")) := hp.1.1.2.2.1
  have g2 : Good (rho "xpub") := hs0_2
  have hs0_3 : Good (eval rho (.name "rootKey")) := hp.1.1.2.2.2.1
  have g3 : Good (rho "rootKey") := hs0_3
  have hs0_4 : Good (eval rho (.name "ident")) := hp.1.1.2.2.2.2.1
  have g4 : Good (rho "ident") := hs0_4
  have hs0_5 : Good (eval rho (.name "sid2")) := hp.1.1.2.2.2.2.2.1
  have g5 : Good (rho "sid2") := hs0_5
  have hs0_6 : Good (eval rho (.name "ypub")) := hp.1.1.2.2.2.2.2.2.1
  have g6 : Good (rho "ypub") := hs0_6
  have hs0_7 : Good (eval rho (.name "hf2")) := hp.1.1.2.2.2.2.2.2.2.1
  have g7 : Good (rho "hf2") := hs0_7
  have hs0_8 : Good (eval rho (.name "carrierKey2")) := hp.1.1.2.2.2.2.2.2.2.2.1
  have g8 : Good (rho "carrierKey2") := hs0_8
  have hs0_9 : Good (eval rho (.name "ct2")) := hp.1.1.2.2.2.2.2.2.2.2.2.1
  have g9 : Good (rho "ct2") := hs0_9
  exact ⟨⟨⟨g0, ⟨g5, ⟨g8, True.intro⟩⟩⟩, True.intro⟩, ⟨⟨⟨((pair_good (eval rho (.name "c")) (eval rho (.binary .pair (.name "ypub") (.name "ct2")))).mpr ⟨g0, ((pair_good (eval rho (.name "ypub")) (eval rho (.name "ct2"))).mpr ⟨g6, g9⟩)⟩), True.intro⟩, True.intro⟩, ⟨⟨⟨g5, True.intro⟩, True.intro⟩, True.intro⟩⟩⟩

def r16 : RuleSchema := {
  label := "ClientResumeComplete"
  fresh := []
  pre := [⟨"IResume", false, [(.name "c"), (.name "root"), (.name "rx"), (.name "xpub"), (.name "ck1"), (.name "after1"), (.name "ident")]⟩, ⟨"In", false, [(.binary .pair (.name "c") (.binary .pair (.name "ypub") (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "sid2")) (.unary .hash (.binary .pair (.name "after1") (.name "ypub")))) (.binary .expand (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "rx"))))))]⟩]
  actions := [⟨"NoiseSplit", false, [(.pub "client"), (.name "c"), (.name "sid2")]⟩, ⟨"ControlSecretExported", false, [(.pub "client"), (.name "c"), (.name "sid2"), (.binary .mac (.binary .mix (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "rx"))) (.pub "MBOX-NOISE-CONTROL-EXPORT-V1-NUL"))]⟩, ⟨"ControlKeyDerived", false, [(.pub "client"), (.name "c"), (.name "sid2"), (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.name "after1") (.name "ypub"))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "sid2")) (.unary .hash (.binary .pair (.name "after1") (.name "ypub")))) (.binary .expand (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "rx")))))), (.binary .mac (.binary .mac (.binary .mix (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "rx"))) (.pub "MBOX-NOISE-CONTROL-EXPORT-V1-NUL")) (.binary .pair (.pub "MBOX-HTTP-CONTROL-V2-NUL-KEY-NUL") (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.name "after1") (.name "ypub"))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "sid2")) (.unary .hash (.binary .pair (.name "after1") (.name "ypub")))) (.binary .expand (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "rx")))))) (.name "sid2")))), (.binary .expand (.binary .mix (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "rx"))) (.pub "split-c1")), (.binary .expand (.binary .mix (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "rx"))) (.pub "split-c2"))]⟩, ⟨"ClientResumeComplete", false, [(.name "c"), (.name "root"), (.name "sid2"), (.name "xpub"), (.name "ypub"), (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.name "after1") (.name "ypub"))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "sid2")) (.unary .hash (.binary .pair (.name "after1") (.name "ypub")))) (.binary .expand (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "rx")))))), (.binary .mac (.binary .mac (.binary .mix (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "rx"))) (.pub "MBOX-NOISE-CONTROL-EXPORT-V1-NUL")) (.binary .pair (.pub "MBOX-HTTP-CONTROL-V2-NUL-KEY-NUL") (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.name "after1") (.name "ypub"))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "sid2")) (.unary .hash (.binary .pair (.name "after1") (.name "ypub")))) (.binary .expand (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "rx")))))) (.name "sid2")))), (.binary .expand (.binary .mix (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "rx"))) (.pub "split-c1")), (.binary .expand (.binary .mix (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "rx"))) (.pub "split-c2"))]⟩, ⟨"JointCompleted", false, [(.name "c"), (.name "root"), (.name "sid2"), (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.name "after1") (.name "ypub"))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "sid2")) (.unary .hash (.binary .pair (.name "after1") (.name "ypub")))) (.binary .expand (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "rx")))))), (.binary .mac (.binary .mac (.binary .mix (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "rx"))) (.pub "MBOX-NOISE-CONTROL-EXPORT-V1-NUL")) (.binary .pair (.pub "MBOX-HTTP-CONTROL-V2-NUL-KEY-NUL") (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.name "after1") (.name "ypub"))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "sid2")) (.unary .hash (.binary .pair (.name "after1") (.name "ypub")))) (.binary .expand (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "rx")))))) (.name "sid2")))), (.binary .expand (.binary .mix (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "rx"))) (.pub "split-c1")), (.binary .expand (.binary .mix (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "rx"))) (.pub "split-c2"))]⟩]
  post := [⟨"ClientCarrierKey", true, [(.name "c"), (.name "sid2"), (.binary .mac (.binary .mac (.binary .mix (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "rx"))) (.pub "MBOX-NOISE-CONTROL-EXPORT-V1-NUL")) (.binary .pair (.pub "MBOX-HTTP-CONTROL-V2-NUL-KEY-NUL") (.binary .pair (.unary .hash (.binary .pair (.unary .hash (.binary .pair (.name "after1") (.name "ypub"))) (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "sid2")) (.unary .hash (.binary .pair (.name "after1") (.name "ypub")))) (.binary .expand (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "rx")))))) (.name "sid2")))), (.binary .expand (.binary .mix (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "rx"))) (.pub "split-c1")), (.binary .expand (.binary .mix (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "rx"))) (.pub "split-c2"))]⟩]
}

theorem r16_safe : RuleSafe r16 := by
  intro rho hg hp
  have hs0_0 : Good (eval rho (.name "c")) := hp.1.1.1
  have g0 : Good (rho "c") := hs0_0
  have hs0_1 : Good (eval rho (.name "root")) := hp.1.1.2.1
  have g1 : Good (rho "root") := hs0_1
  have hs0_2 : Good (eval rho (.name "rx")) := hp.1.1.2.2.1
  have g2 : Good (rho "rx") := hs0_2
  have hs0_3 : Good (eval rho (.name "xpub")) := hp.1.1.2.2.2.1
  have g3 : Good (rho "xpub") := hs0_3
  have hs0_4 : Good (eval rho (.name "after1")) := hp.1.1.2.2.2.2.1
  have g4 : Good (rho "after1") := hs0_4
  have hs0_5 : Good (eval rho (.name "ident")) := hp.1.1.2.2.2.2.2.1
  have g5 : Good (rho "ident") := hs0_5
  have hs1_0 : Good (eval rho (.binary .pair (.name "c") (.binary .pair (.name "ypub") (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "sid2")) (.unary .hash (.binary .pair (.name "after1") (.name "ypub")))) (.binary .expand (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "rx"))))))) := hp.2.1.1.1
  have g6 : Good (rho "sid2") := ((pair_good (eval rho (.pub "MBD3")) (eval rho (.name "sid2"))).mp (((pair_good (eval rho (.binary .pair (.pub "MBD3") (.name "sid2"))) (eval rho (.unary .hash (.binary .pair (.name "after1") (.name "ypub"))))).mp (((pair_good (eval rho (.name "ypub")) (eval rho (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "sid2")) (.unary .hash (.binary .pair (.name "after1") (.name "ypub")))) (.binary .expand (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "rx")))))).mp (((pair_good (eval rho (.name "c")) (eval rho (.binary .pair (.name "ypub") (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "sid2")) (.unary .hash (.binary .pair (.name "after1") (.name "ypub")))) (.binary .expand (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "rx"))))))).mp (hs1_0)).2)).2)).1)).2
  have g7 : Good (rho "ypub") := ((pair_good (eval rho (.name "ypub")) (eval rho (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "sid2")) (.unary .hash (.binary .pair (.name "after1") (.name "ypub")))) (.binary .expand (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "rx")))))).mp (((pair_good (eval rho (.name "c")) (eval rho (.binary .pair (.name "ypub") (.binary .senc (.binary .pair (.binary .pair (.pub "MBD3") (.name "sid2")) (.unary .hash (.binary .pair (.name "after1") (.name "ypub")))) (.binary .expand (.binary .mix (.name "ck1") (.name "ypub")) (.binary .exp (.name "ypub") (.name "rx"))))))).mp (hs1_0)).2)).1
  exact ⟨⟨⟨g0, ⟨g6, ⟨good_zero, True.intro⟩⟩⟩, True.intro⟩, True.intro⟩

def rules : List RuleSchema := [r00, r01, r02, r03, r04, r05, r06, r07, r08, r09, r10, r11, r12, r13, r14, r15, r16]

-- Finite source/provenance checks, over the actual generated rule data.
theorem exact_schema_count : rules.length = 17 := by decide

theorem server_cred_producer :
    (rules.filter fun r => r.post.any fun f => f.tag == "ServerCred").map (·.label) = ["Provision"] := by decide

theorem target_fresh_slot : r01.fresh = ["~c", "~p", "~ident"] := by decide

theorem allRulesSafe : ∀ r ∈ rules, RuleSafe r := by
  intro r hr
  simp only [rules,List.mem_cons,List.not_mem_nil,or_false] at hr
  rcases hr with he | he | he | he | he | he | he | he | he | he | he | he | he | he | he | he | he
  · subst r
    exact r00_safe
  · subst r
    exact r01_safe
  · subst r
    exact r02_safe
  · subst r
    exact r03_safe
  · subst r
    exact r04_safe
  · subst r
    exact r05_safe
  · subst r
    exact r06_safe
  · subst r
    exact r07_safe
  · subst r
    exact r08_safe
  · subst r
    exact r09_safe
  · subst r
    exact r10_safe
  · subst r
    exact r11_safe
  · subst r
    exact r12_safe
  · subst r
    exact r13_safe
  · subst r
    exact r14_safe
  · subst r
    exact r15_safe
  · subst r
    exact r16_safe

-- Equality modulo the full message congruence is permitted at every lookup.
inductive EqArgs : List (Term Nat) → List (Term Nat) → Prop where
  | nil : EqArgs [] []
  | cons {x y xs ys} : Eqv x y → EqArgs xs ys → EqArgs (x::xs) (y::ys)

theorem map_eqArgs (rho : Nat → Value) {xs ys} (h : EqArgs xs ys) :
    xs.map (eval rho) = ys.map (eval rho) := by
  induction h with
  | nil => rfl
  | cons he hr ih => simp [equations_sound rho he,ih]

def FactEq (a b : Fact (Term Nat)) : Prop :=
  a.tag = b.tag ∧ a.persistent = b.persistent ∧ EqArgs a.args b.args

theorem fmap_eq (rho : Nat → Value) {a b : Fact (Term Nat)} (h : FactEq a b) :
    fmap (eval rho) a = fmap (eval rho) b := by
  cases a with
  | mk an ap aa =>
    cases b with
    | mk bn bp ba =>
      obtain ⟨hn,hp,he⟩ := h
      change an = bn at hn
      change ap = bp at hp
      subst bn
      subst bp
      have hs := map_eqArgs rho he
      simp [fmap,hs]

def Present (f : Fact (Term Nat)) (s : List (Fact (Term Nat))) : Prop :=
  ∃ g ∈ s, FactEq f g

theorem fmap_comp {A B C : Type} (f : A → B) (g : B → C) (x : Fact A) :
    fmap g (fmap f x) = fmap (fun a => g (f a)) x := by
  cases x
  simp [fmap,List.map_map,Function.comp_def]

theorem instantiate_eval (rho : Nat → Value) (sigma : String → Term Nat)
    (fs : List (Fact (Term String))) :
    (instantiate (subst sigma) fs).map (fmap (eval rho)) =
      instantiate (eval (fun v => eval rho (sigma v))) fs := by
  simp [instantiate,List.map_map,Function.comp_def,fmap_comp,eval_subst]

abbrev RawFact := Fact (Term Nat)

-- Explicit unbounded monotone overapproximation of the 17 rule schemas.
-- No bounds on session count, message depth, or length of a run.
-- In/Out/K/KU/KD merged into Known, Fr handled by RawGuard; all public
-- operations (including destructors) may be applied to known terms.
inductive Run (p c : Nat) : List RawFact → Prop where
  | start : Run p c []
  | protocol (s : List RawFact) (r : RuleSchema) (prior : Run p c s)
      (hr : r ∈ rules) (sigma : String → Term Nat)
      (guard : RawGuard p c r sigma)
      (pre : ∀ f ∈ instantiate (subst sigma) (modelPre r), Present f s) :
      Run p c (instantiate (subst sigma) (modelPost r) ++ s)
  | pub (s : List RawFact) (prior : Run p c s) (name : String) :
      Run p c (known (.pub name) :: s)
  | fresh (s : List RawFact) (prior : Run p c s) (n : Nat) (hn : n ≠ p) :
      Run p c (known (.name n) :: s)
  | unit (s : List RawFact) (prior : Run p c s) : Run p c (known .unit :: s)
  | neutral (s : List RawFact) (prior : Run p c s) : Run p c (known .neutral :: s)
  | unary (s : List RawFact) (prior : Run p c s) (op : UOp) (x : Term Nat)
      (hx : Present (known x) s) : Run p c (known (.unary op x) :: s)
  | binary (s : List RawFact) (prior : Run p c s) (op : BOp) (x y : Term Nat)
      (hx : Present (known x) s) (hy : Present (known y) s) :
      Run p c (known (.binary op x y) :: s)

def GoodState (p c : Nat) (s : List RawFact) : Prop :=
  ∀ f ∈ s, GoodFact (fmap (eval (color p c)) f)

theorem present_good {p c : Nat} {s : List RawFact} (h : GoodState p c s)
    {f : RawFact} (hm : Present f s) : GoodFact (fmap (eval (color p c)) f) := by
  obtain ⟨g,hg,he⟩ := hm
  rw [fmap_eq (color p c) he]
  exact h g hg

theorem term_good {p c : Nat} {s : List RawFact} (h : GoodState p c s)
    {x : Term Nat} (hx : Present (known x) s) : Good (eval (color p c) x) := by
  have hf := present_good h hx
  change GoodFact (known (eval (color p c) x)) at hf
  exact (known_good _).mp hf

theorem prepend_good {p c : Nat} {s : List RawFact} (h : GoodState p c s)
    (x : Term Nat) (hx : Good (eval (color p c) x)) :
    GoodState p c (known x :: s) := by
  intro f hf
  rcases List.mem_cons.mp hf with he | ht
  · subst f
    change GoodFact (known (eval (color p c) x))
    exact (known_good _).mpr hx
  · exact h f ht

theorem run_invariant {p c : Nat} (distinct : p ≠ c) {s : List RawFact}
    (h : Run p c s) : GoodState p c s := by
  induction h with
  | start => simp [GoodState]
  | protocol s r prior hr sigma guard pre ih =>
    let rho := fun v => eval (color p c) (sigma v)
    have he := instantiate_eval (color p c) sigma (modelPre r)
    have hp : AllGood (instantiate (eval rho) (modelPre r)) := by
      apply (allGood_iff _).mpr
      intro f hf
      change f ∈ instantiate (eval (fun v => eval (color p c) (sigma v))) (modelPre r) at hf
      rw [← he] at hf
      obtain ⟨g,hg,heq⟩ := List.mem_map.mp hf
      rw [← heq]
      exact present_good ih (pre g hg)
    have hpost := (allGood_iff _).mp (allRulesSafe r hr rho (raw_guard_sound distinct r sigma guard) hp)
    intro f hf
    rcases List.mem_append.mp hf with hnew | hold
    · apply hpost
      change fmap (eval (color p c)) f ∈ instantiate (eval (fun v => eval (color p c) (sigma v))) (modelPost r)
      rw [← instantiate_eval (color p c) sigma (modelPost r)]
      exact List.mem_map.mpr ⟨f,hnew,rfl⟩
    · exact ih f hold
  | pub s prior name ih => exact prepend_good ih (.pub name) good_zero
  | fresh s prior n hn ih => exact prepend_good ih (.name n) (color_other_good hn)
  | unit s prior ih => exact prepend_good ih .unit good_zero
  | neutral s prior ih => exact prepend_good ih .neutral good_zero
  | unary s prior op x hx ih => exact prepend_good ih (.unary op x) (good_unary op (term_good ih hx))
  | binary s prior op x y hx hy ih =>
    exact prepend_good ih (.binary op x y) (good_binary op (term_good ih hx) (term_good ih hy))

-- The four obligations that blocked the previous Tamarin dependency DAG.
-- These consequences concern the guarded runs above. Authorization
-- is proved separately over event histories and linear executions.
def protocolName : Term Nat := .pub "Noise_NKpsk0_25519_AESGCM_SHA256"
def mixContext (p : Nat) : Term Nat := .binary .mix protocolName (.name p)
def ephemeralContext (p : Nat) (x : Term Nat) : Term Nat := .binary .mix (mixContext p) x
def firstKey (p : Nat) (x z : Term Nat) : Term Nat := .binary .expand (ephemeralContext p x) z

-- All finite KDF trees with a protected leaf, up to the encoded equations.
-- The other children are arbitrary terms, even ones unknown to the network.
inductive FromPSK (p : Nat) : Term Nat → Prop where
  | base : FromPSK p (.name p)
  | mixL {x} (y) : FromPSK p x → FromPSK p (.binary .mix x y)
  | mixR (x) {y} : FromPSK p y → FromPSK p (.binary .mix x y)
  | expandL {x} (y) : FromPSK p x → FromPSK p (.binary .expand x y)
  | expandR (x) {y} : FromPSK p y → FromPSK p (.binary .expand x y)
  | equivalent {x y} : Eqv x y → FromPSK p x → FromPSK p y

theorem derived_not_good {p c : Nat} (distinct : p ≠ c) {t : Term Nat}
    (h : FromPSK p t) : ¬ Good (eval (color p c) t) := by
  induction h with
  | base =>
    rw [eval, color_psk distinct]
    exact not_good_secret
  | mixL _ _ ih | expandL _ _ ih =>
    simp only [eval, apB, pair_good]
    exact fun h => ih h.1
  | mixR _ _ ih | expandR _ _ ih =>
    simp only [eval, apB, pair_good]
    exact fun h => ih h.2
  | equivalent eq _ ih =>
    rw [← equations_sound (color p c) eq]
    exact ih

theorem derived_not_known {p c : Nat} (distinct : p ≠ c) {s : List RawFact}
    (run : Run p c s) {t : Term Nat} (h : FromPSK p t) : ¬ Present (known t) s :=
  fun hk => derived_not_good distinct h (term_good (run_invariant distinct run) hk)

theorem psk_not_known {p c : Nat} (distinct : p ≠ c) {s : List RawFact}
    (run : Run p c s) : ¬ Present (known (.name p)) s :=
  derived_not_known distinct run .base

theorem mix_not_known {p c : Nat} (distinct : p ≠ c) {s : List RawFact}
    (run : Run p c s) : ¬ Present (known (mixContext p)) s :=
  derived_not_known distinct run (.mixR protocolName .base)

theorem ephemeral_not_known {p c : Nat} (distinct : p ≠ c) {s : List RawFact}
    (run : Run p c s) (x : Term Nat) : ¬ Present (known (ephemeralContext p x)) s :=
  derived_not_known distinct run (.mixL x (.mixR protocolName .base))

theorem first_key_not_known {p c : Nat} (distinct : p ≠ c) {s : List RawFact}
    (run : Run p c s) (x z : Term Nat) : ¬ Present (known (firstKey p x z)) s :=
  derived_not_known distinct run (.expandL z (.mixL x (.mixR protocolName .base)))

#print axioms MBoxPSK.derived_not_known
#print axioms MBoxPSK.equations_sound
#print axioms MBoxPSK.eval_subst
#print axioms MBoxPSK.raw_guard_sound
#print axioms MBoxPSK.allRulesSafe
#print axioms MBoxPSK.run_invariant
#print axioms MBoxPSK.psk_not_known
#print axioms MBoxPSK.mix_not_known
#print axioms MBoxPSK.ephemeral_not_known
#print axioms MBoxPSK.first_key_not_known

end MBoxPSK

