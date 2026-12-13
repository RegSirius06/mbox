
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
