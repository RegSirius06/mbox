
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
