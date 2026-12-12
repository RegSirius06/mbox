import Lean

/-! Record-local mathematical models. The state is indexed externally by
(root lifetime, physical carrier, direction, lane, epoch). Reliable nonce
ranges are zero-based, datagram nonces use the same allocation positions
plus one. Retry/reject transitions do not count as encryption. The premise
that a real execution is a Run includes single ownership of the counter,
correct preflight, and no restart of a used key/counter state. -/
namespace MBoxRC2Nonce

structure Span where
  first : Nat
  count : Nat

def Inside (s : Span) (n : Nat) : Prop := s.first ≤ n ∧ n < s.first + s.count

def Before (xs : List Span) (n : Nat) : Prop :=
  ∀ s ∈ xs, 0 < s.count ∧ s.first + s.count ≤ n

-- Newest range first. The comparison is between distinct encryption calls.
def Ordered : List Span → Prop
  | [] => True
  | s :: xs => Before xs s.first ∧ Ordered xs

inductive Run (budget : Nat) : Nat → List Span → Prop where
  | initial : Run budget 0 []
  | seal {n k : Nat} {xs : List Span} : Run budget n xs →
      0 < k → n + k ≤ budget → Run budget (n+k) (⟨n,k⟩ :: xs)
  | stutter {n : Nat} {xs : List Span} : Run budget n xs → Run budget n xs

theorem before_mono {xs : List Span} {n m : Nat} (h : Before xs n)
    (le : n ≤ m) : Before xs m := by
  intro s hs
  exact ⟨(h s hs).1, Nat.le_trans (h s hs).2 le⟩

theorem run_bounds {B n : Nat} {xs : List Span} (h : Run B n xs) :
    n ≤ B ∧ Before xs n ∧ Ordered xs := by
  induction h with
  | initial => exact ⟨Nat.zero_le _, by simp [Before], trivial⟩
  | «seal» prev pos fit ih =>
    refine ⟨fit, ?_, ih.2.1, ih.2.2⟩
    intro s hs
    rcases List.mem_cons.mp hs with eq | mem
    · subst s; exact ⟨pos, Nat.le_refl _⟩
    · exact before_mono ih.2.1 (Nat.le_add_right _ _) s mem
  | stutter prev ih => exact ih

theorem nonce_budget {B n x : Nat} {xs : List Span} {s : Span}
    (r : Run B n xs) (hs : s ∈ xs) (hx : Inside s x) : x < B :=
  Nat.lt_of_lt_of_le hx.2 (Nat.le_trans ((run_bounds r).2.1 s hs).2 (run_bounds r).1)

theorem later_range_excludes_old_nonce {s t : Span} {x : Nat}
    (h : t.first + t.count ≤ s.first) (old : Inside t x) : ¬ Inside s x := by
  intro new
  have p := old.2
  have q := new.1
  omega

theorem ordered_disjoint {xs : List Span} (ord : Ordered xs)
    {s t : Span} (hs : s ∈ xs) (ht : t ∈ xs) (ne : s ≠ t) {x : Nat}
    (a : Inside s x) : ¬ Inside t x := by
  induction xs with
  | nil => simp at hs
  | cons head tail ih =>
    change Before tail head.first ∧ Ordered tail at ord
    rcases List.mem_cons.mp hs with he | hm
    · subst s
      rcases List.mem_cons.mp ht with he | ht
      · exact False.elim (ne he.symm)
      · intro b
        exact later_range_excludes_old_nonce (ord.1 t ht).2 b a
    · rcases List.mem_cons.mp ht with he | ht
      · subst t
        exact later_range_excludes_old_nonce (ord.1 s hm).2 a
      · exact ih ord.2 hm ht

theorem ordered_nodup {xs : List Span} (ord : Ordered xs) : xs.Nodup := by
  induction xs with
  | nil => simp
  | cons s tail ih =>
    change Before tail s.first ∧ Ordered tail at ord
    apply List.nodup_cons.mpr
    refine ⟨?_, ih ord.2⟩
    intro hs
    obtain ⟨p, q⟩ := ord.1 s hs
    omega

theorem nonce_unique {B n x : Nat} {xs : List Span} {s t : Span}
    (r : Run B n xs) (hs : s ∈ xs) (ht : t ∈ xs)
    (a : Inside s x) (b : Inside t x) : s = t := by
  classical
  by_cases h : s = t
  · exact h
  · exact False.elim (ordered_disjoint (run_bounds r).2.2 hs ht h a b)

theorem no_duplicate_encryption_call {B n : Nat} {xs : List Span}
    (r : Run B n xs) : xs.Nodup := ordered_nodup (run_bounds r).2.2

theorem udp_nonce_in_budget {B n x : Nat} {xs : List Span} {s : Span}
    (r : Run B n xs) (hs : s ∈ xs) (hx : Inside s x) :
    0 < x+1 ∧ x+1 ≤ B := ⟨Nat.succ_pos _, Nat.succ_le_of_lt (nonce_budget r hs hx)⟩

-- Sender at its cap cannot allocate a further nonempty span.
theorem exhausted_no_seal {B k : Nat} (pos : 0 < k) : ¬ B+k ≤ B := by omega

theorem two_seals_reachable : Run 8 5 [⟨2,3⟩, ⟨0,2⟩] :=
  Run.seal (n := 2) (k := 3)
    (Run.seal (n := 0) (k := 2) Run.initial (by decide) (by decide))
    (by decide) (by decide)

-- A key scope is NOT the root ID alone. Generation denotes a fresh physical
-- object lifetime; reliable and each UDP epoch are separate lanes.
inductive Direction where | up | down
  deriving DecidableEq
inductive Lane where | reliable | udp (epoch : Nat)
  deriving DecidableEq
structure Scope (Edge : Type) where
  linkLifetime : Edge
  carrier : Nat
  direction : Direction
  lane : Lane
  deriving DecidableEq

-- Key injectivity is an ideal symbolic/conditional assumption, not a proof
-- that finite concrete AES/HMAC keys never collide.
theorem scoped_nonce_unique {E K : Type} (key : Scope E → K)
    (sep : ∀ a b, key a = key b → a = b)
    (budget cursor : Scope E → Nat) (hist : Scope E → List Span)
    (runs : ∀ a, Run (budget a) (cursor a) (hist a))
    {a b : Scope E} {s t : Span} {x : Nat}
    (same : key a = key b) (hs : s ∈ hist a) (ht : t ∈ hist b)
    (p : Inside s x) (q : Inside t x) : a = b ∧ s = t := by
  have eq := sep a b same
  subst b
  exact ⟨rfl, nonce_unique (runs a) hs ht p q⟩

/-- Actual wire nonce numbers: reliable starts at 0, UDP at 1. -/
def wireNonce (lane : Lane) (x : Nat) : Nat :=
  match lane with
  | .reliable => x
  | .udp _ => x+1

theorem wire_nonce_injective (lane : Lane) {x y : Nat}
    (eq : wireNonce lane x = wireNonce lane y) : x = y := by
  cases lane with
  | reliable => exact eq
  | udp epoch => exact Nat.succ.inj eq

theorem scoped_wire_nonce_unique {E K : Type} (key : Scope E → K)
    (sep : ∀ a b, key a = key b → a = b)
    (budget cursor : Scope E → Nat) (hist : Scope E → List Span)
    (runs : ∀ a, Run (budget a) (cursor a) (hist a))
    {a b : Scope E} {s t : Span} {x y : Nat}
    (same : key a = key b) (hs : s ∈ hist a) (ht : t ∈ hist b)
    (p : Inside s x) (q : Inside t y)
    (wire : wireNonce a.lane x = wireNonce b.lane y) :
    a = b ∧ s = t ∧ x = y := by
  have eq := sep a b same
  subst b
  have xy := wire_nonce_injective a.lane wire
  subst y
  exact ⟨rfl, nonce_unique (runs a) hs ht p q, rfl⟩

-- Concrete budget bounds at the audited revision. These specialize the
-- generic induction; they do not prove that the Go call sites refine Run.
theorem reliable_wire_bound {n x : Nat} {xs : List Span} {s : Span}
    (run : Run (2^20) n xs) (mem : s ∈ xs) (p : Inside s x) :
    wireNonce .reliable x < 2^20 := nonce_budget run mem p

theorem udp_wire_bound {n x epoch : Nat} {xs : List Span} {s : Span}
    (run : Run (2^24) n xs) (mem : s ∈ xs) (p : Inside s x) :
    0 < wireNonce (.udp epoch) x ∧ wireNonce (.udp epoch) x ≤ 2^24 :=
  udp_nonce_in_budget run mem p

end MBoxRC2Nonce

/-! Ordered successful outer-record admission/delivery, not exactly-once TCP
or application effects. A terminal frame-processing failure does not allow
another continuing delivery under the same receiver. -/
namespace MBoxRC2OrderedRecords

inductive Run : Nat → List Nat → Prop where
  | initial : Run 0 []
  | accept {n : Nat} {xs : List Nat} : Run n xs → Run (n+1) ((n+1)::xs)
  | stutter {n : Nat} {xs : List Nat} : Run n xs → Run n xs

theorem accepted_bounds {n : Nat} {xs : List Nat} (r : Run n xs) :
    ∀ q ∈ xs, 0 < q ∧ q ≤ n := by
  induction r with
  | initial => simp
  | accept prev ih =>
    intro q hq
    rcases List.mem_cons.mp hq with he | hm
    · subst q; exact ⟨Nat.succ_pos _, Nat.le_refl _⟩
    · exact ⟨(ih q hm).1, Nat.le_trans (ih q hm).2 (Nat.le_succ _)⟩
  | stutter prev ih => exact ih

theorem no_old_counter {n q : Nat} {xs : List Nat} (r : Run n xs)
    (h : q ∈ xs) : q ≠ n+1 := by
  have hle := (accepted_bounds r q h).2
  omega

theorem accepted_nodup {n : Nat} {xs : List Nat} (r : Run n xs) : xs.Nodup := by
  induction r with
  | initial => simp
  | accept prev ih =>
    apply List.nodup_cons.mpr
    exact ⟨fun h => no_old_counter prev h rfl, ih⟩
  | stutter prev ih => exact ih

-- Every counter in the contiguous prefix has occurred, not merely a
-- monotone subsequence. Rejects/retries do not add a counter to history.
theorem accepted_complete_prefix {n : Nat} {xs : List Nat} (r : Run n xs) :
    ∀ q, 0 < q → q ≤ n → q ∈ xs := by
  induction r with
  | initial => intro q pos cap; omega
  | @accept n xs prev ih =>
    intro q pos cap
    by_cases eq : q = n+1
    · exact List.mem_cons.mpr (Or.inl eq)
    · exact List.mem_cons.mpr (Or.inr (ih q pos (by omega)))
  | stutter prev ih => exact ih

theorem accepted_length {n : Nat} {xs : List Nat} (r : Run n xs) :
    xs.length = n := by
  induction r with
  | initial => rfl
  | accept prev ih => simp only [List.length_cons, ih]
  | stutter prev ih => exact ih

theorem positive_counter {n : Nat} {xs : List Nat} (r : Run n xs) :
    0 ∉ xs := fun h => (Nat.lt_irrefl 0) ((accepted_bounds r 0 h).1)

end MBoxRC2OrderedRecords

/-! UDP 64-position replay window, represented by a mathematical set of
seen positions rather than uint64 bit operations. Failed authentication
consumes a verification attempt but cannot move the window. -/
namespace MBoxRC2UDPWindow

structure State where
  high : Nat
  seen : Nat → Prop
  attempts : Nat

def initial : State := ⟨0, fun _ => False, 0⟩

def Eligible (B : Nat) (s : State) (n : Nat) : Prop :=
  0 < n ∧ n ≤ B ∧ (s.high < n ∨
    (n ≤ s.high ∧ s.high - n < 64 ∧ ¬ s.seen n))

def Blocked (s : State) (n : Nat) : Prop :=
  n ≤ s.high ∧ (64 ≤ s.high - n ∨ s.seen n)

def commit (s : State) (n : Nat) : State :=
  ⟨max s.high n, fun q => q = n ∨
    (s.seen q ∧ q ≤ max s.high n ∧ max s.high n - q < 64), s.attempts+1⟩

def badAuth (s : State) : State := { s with attempts := s.attempts+1 }

inductive Run (B : Nat) : State → List Nat → Prop where
  | initial : Run B MBoxRC2UDPWindow.initial []
  | accept {s : State} {h : List Nat} {n : Nat} : Run B s h →
      Eligible B s n → s.attempts < 2*B → Run B (commit s n) (n::h)
  | failAuth {s : State} {h : List Nat} {n : Nat} : Run B s h →
      Eligible B s n → s.attempts < 2*B → Run B (badAuth s) h
  | reject {s : State} {h : List Nat} : Run B s h → Run B s h

theorem blocked_not_eligible {B n : Nat} {s : State} (h : Blocked s n) :
    ¬ Eligible B s n := by
  intro a
  rcases a.2.2 with future | within
  · exact Nat.not_lt_of_ge h.1 future
  · rcases h.2 with old | seen
    · exact Nat.not_lt_of_ge old within.2.1
    · exact within.2.2 seen

theorem commit_blocks_self (s : State) (n : Nat) : Blocked (commit s n) n :=
  ⟨Nat.le_max_right _ _, Or.inr (Or.inl rfl)⟩

theorem commit_preserves_blocked {s : State} {q n : Nat} (old : Blocked s q) :
    Blocked (commit s n) q := by
  have high : s.high ≤ max s.high n := Nat.le_max_left _ _
  have le : q ≤ max s.high n := Nat.le_trans old.1 high
  refine ⟨le, ?_⟩
  change 64 ≤ max s.high n - q ∨ (q = n ∨
    (s.seen q ∧ q ≤ max s.high n ∧ max s.high n - q < 64))
  rcases old.2 with outside | marked
  · exact Or.inl (by omega)
  · by_cases aged : 64 ≤ max s.high n - q
    · exact Or.inl aged
    · exact Or.inr (Or.inr ⟨marked, le, by omega⟩)

theorem bad_auth_preserves_window (s : State) :
    (badAuth s).high = s.high ∧ (badAuth s).seen = s.seen ∧
    (badAuth s).attempts = s.attempts+1 := ⟨rfl, rfl, rfl⟩

theorem commit_high_mono (s : State) (n : Nat) : s.high ≤ (commit s n).high :=
  Nat.le_max_left _ _

theorem prior_accepted_blocked {B : Nat} {s : State} {h : List Nat}
    (r : Run B s h) : ∀ q ∈ h, Blocked s q := by
  induction r with
  | initial => simp
  | accept prev eligible cap ih =>
    intro q hq
    rcases List.mem_cons.mp hq with eq | mem
    · subst q; exact commit_blocks_self _ _
    · exact commit_preserves_blocked (ih q mem)
  | failAuth prev eligible cap ih => exact ih
  | reject prev ih => exact ih

theorem replay_rejected {B : Nat} {s : State} {h : List Nat} {q : Nat}
    (r : Run B s h) (mem : q ∈ h) : ¬ Eligible B s q :=
  blocked_not_eligible (prior_accepted_blocked r q mem)

theorem accepted_nodup {B : Nat} {s : State} {h : List Nat} (r : Run B s h) : h.Nodup := by
  induction r with
  | initial => simp
  | accept prev ok cap ih =>
    exact List.nodup_cons.mpr ⟨fun mem => replay_rejected prev mem ok, ih⟩
  | failAuth prev ok cap ih => exact ih
  | reject prev ih => exact ih

theorem run_budgets {B : Nat} {s : State} {h : List Nat} (r : Run B s h) :
    s.high ≤ B ∧ s.attempts ≤ 2*B := by
  induction r with
  | initial => exact ⟨Nat.zero_le _, Nat.zero_le _⟩
  | accept prev ok cap ih => exact ⟨Nat.max_le.mpr ⟨ih.1,ok.2.1⟩, Nat.succ_le_of_lt cap⟩
  | failAuth prev ok cap ih => exact ⟨ih.1, Nat.succ_le_of_lt cap⟩
  | reject prev ih => exact ih

theorem too_old_rejected {B : Nat} {s : State} {q : Nat}
    (le : q ≤ s.high) (old : 64 ≤ s.high-q) : ¬ Eligible B s q :=
  blocked_not_eligible ⟨le, Or.inl old⟩

theorem out_of_order_allowed (B : Nat) (s : State) (n : Nat)
    (pos : 0 < n) (cap : n ≤ B) (older : n ≤ s.high)
    (within : s.high-n < 64) (fresh : ¬ s.seen n) : Eligible B s n :=
  ⟨pos, cap, Or.inr ⟨older,within,fresh⟩⟩

theorem exhausted_no_verify {B : Nat} {s : State} (cap : 2*B ≤ s.attempts) :
    ¬ s.attempts < 2*B := Nat.not_lt_of_ge cap

-- At high=65 the 64-position window admits the unseen 2 but not 1.
theorem udp_reorder_boundary :
    Eligible 128 (commit initial 65) 2 ∧
    ¬ Eligible 128 (commit initial 65) 1 := by
  constructor
  · apply out_of_order_allowed
    · decide
    · decide
    · decide
    · decide
    · intro seen
      rcases seen with eq | ⟨falsehood, _, _⟩
      · exact (by decide : (2 : Nat) ≠ 65) eq
      · exact falsehood
  · apply too_old_rejected
    · decide
    · decide

end MBoxRC2UDPWindow

#print axioms MBoxRC2Nonce.before_mono
#print axioms MBoxRC2Nonce.run_bounds
#print axioms MBoxRC2Nonce.nonce_budget
#print axioms MBoxRC2Nonce.later_range_excludes_old_nonce
#print axioms MBoxRC2Nonce.ordered_disjoint
#print axioms MBoxRC2Nonce.ordered_nodup
#print axioms MBoxRC2Nonce.nonce_unique
#print axioms MBoxRC2Nonce.no_duplicate_encryption_call
#print axioms MBoxRC2Nonce.udp_nonce_in_budget
#print axioms MBoxRC2Nonce.exhausted_no_seal
#print axioms MBoxRC2Nonce.two_seals_reachable
#print axioms MBoxRC2Nonce.scoped_nonce_unique
#print axioms MBoxRC2Nonce.wire_nonce_injective
#print axioms MBoxRC2Nonce.scoped_wire_nonce_unique
#print axioms MBoxRC2Nonce.reliable_wire_bound
#print axioms MBoxRC2Nonce.udp_wire_bound
#print axioms MBoxRC2OrderedRecords.accepted_bounds
#print axioms MBoxRC2OrderedRecords.no_old_counter
#print axioms MBoxRC2OrderedRecords.accepted_nodup
#print axioms MBoxRC2OrderedRecords.accepted_complete_prefix
#print axioms MBoxRC2OrderedRecords.accepted_length
#print axioms MBoxRC2OrderedRecords.positive_counter
#print axioms MBoxRC2UDPWindow.blocked_not_eligible
#print axioms MBoxRC2UDPWindow.commit_blocks_self
#print axioms MBoxRC2UDPWindow.commit_preserves_blocked
#print axioms MBoxRC2UDPWindow.bad_auth_preserves_window
#print axioms MBoxRC2UDPWindow.commit_high_mono
#print axioms MBoxRC2UDPWindow.prior_accepted_blocked
#print axioms MBoxRC2UDPWindow.replay_rejected
#print axioms MBoxRC2UDPWindow.accepted_nodup
#print axioms MBoxRC2UDPWindow.run_budgets
#print axioms MBoxRC2UDPWindow.too_old_rejected
#print axioms MBoxRC2UDPWindow.out_of_order_allowed
#print axioms MBoxRC2UDPWindow.exhausted_no_verify
#print axioms MBoxRC2UDPWindow.udp_reorder_boundary
