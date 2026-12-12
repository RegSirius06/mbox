import RC2RecordInvariants

/-! Fixed-width replay bitmap for the UDP Record.Open algorithm.
The counter and attempt fields are Nat: callers must establish the concrete
uint64 bounds, which are separately preserved here. AEAD validity is an
external observation, not established by this bitmap proof. -/
namespace MBoxRC2UDPBitmap

structure State where
  high : Nat
  bits : BitVec 64
  attempts : Nat

def initial : State := ⟨0, 0, 0⟩

-- Go: n <= high && (high-n >= 64 || seen & (1 << (high-n)) != 0)
def Replay (s : State) (n : Nat) : Prop :=
  n ≤ s.high ∧ (64 ≤ s.high-n ∨
    s.bits &&& ((1 : BitVec 64) <<< (s.high-n)) ≠ 0)

def Gate (B : Nat) (s : State) (n : Nat) : Prop :=
  0 < n ∧ n ≤ B ∧ ¬ Replay s n

-- Only after successful authentication. The newer branch is a truncated
-- uint64 shift, not a rotation. In the older branch the gate bounds the shift.
def advance (s : State) (n : Nat) : State :=
  if s.high < n then
    ⟨n, (s.bits <<< (n-s.high)) ||| 1, s.attempts+1⟩
  else
    ⟨s.high, s.bits ||| ((1 : BitVec 64) <<< (s.high-n)), s.attempts+1⟩

def failed (s : State) : State := { s with attempts := s.attempts+1 }

-- Forget the representation; keep the exact set represented by the bits.
def project (s : State) : MBoxRC2UDPWindow.State :=
  ⟨s.high, fun q => q ≤ s.high ∧ s.high-q < 64 ∧
      s.bits.getLsbD (s.high-q) = true, s.attempts⟩

theorem shifted_bit (m : BitVec 64) (d i : Nat) :
    (m <<< d).getLsbD i = true ↔
    i < 64 ∧ d ≤ i ∧ m.getLsbD (i-d) = true := by
  rw [BitVec.getLsbD_shiftLeft]
  by_cases hi : i < 64
  · have h1 : decide (i < 64) = true := by simp [hi]
    by_cases hd : d ≤ i
    · have hn : ¬ i < d := by omega
      have h2 : decide (i < d) = false := by simp [hn]
      rw [h1, h2]
      change m.getLsbD (i-d) = true ↔ _
      exact ⟨fun h => ⟨hi, hd, h⟩, fun h => h.2.2⟩
    · have hl : i < d := by omega
      have h2 : decide (i < d) = true := by simp [hl]
      rw [h1, h2]
      constructor
      · intro h
        change false = true at h
        cases h
      · intro h
        exact False.elim (hd h.2.1)
  · have h1 : decide (i < 64) = false := by simp [hi]
    rw [h1]
    constructor
    · intro h
      change false = true at h
      cases h
    · intro h
      exact False.elim (hi h.1)

theorem one_bit (i : Nat) : (1 : BitVec 64).getLsbD i = true ↔ i = 0 := by
  simp [BitVec.getLsbD_one]

theorem one_shift_bit (d i : Nat) :
    ((1 : BitVec 64) <<< d).getLsbD i = true ↔ i < 64 ∧ i = d := by
  rw [shifted_bit, one_bit]
  omega

theorem mask_test (m : BitVec 64) (d : Nat) (hd : d < 64) :
    (m &&& ((1 : BitVec 64) <<< d) ≠ 0) ↔ m.getLsbD d = true := by
  constructor
  · intro hn
    by_cases h : m.getLsbD d = true
    · exact h
    · exfalso
      apply hn
      apply BitVec.eq_of_getLsbD_eq
      intro i hi
      have hz : (0 : BitVec 64).getLsbD i = false := by
        change (0#64).getLsbD i = false
        exact BitVec.getLsbD_zero
      rw [BitVec.getLsbD_and, hz]
      by_cases eq : i = d
      · subst i
        simp only [Bool.eq_false_iff.mpr h, Bool.false_and]
      · have hb : ((1 : BitVec 64) <<< d).getLsbD i = false :=
          Bool.eq_false_iff.mpr (fun z => eq ((one_shift_bit d i).mp z).2)
        simp only [hb, Bool.and_false]
  · intro h eq
    have hb := (one_shift_bit d d).mpr ⟨hd, rfl⟩
    have hz : (0 : BitVec 64).getLsbD d = false := by
      change (0#64).getLsbD d = false
      exact BitVec.getLsbD_zero
    have p := congrArg (fun w : BitVec 64 => w.getLsbD d) eq
    change (m &&& ((1 : BitVec 64) <<< d)).getLsbD d =
      (0 : BitVec 64).getLsbD d at p
    rw [BitVec.getLsbD_and, h, hb, hz] at p
    change true = false at p
    cases p

theorem replay_equiv (s : State) (n : Nat) :
    Replay s n ↔ MBoxRC2UDPWindow.Blocked (project s) n := by
  by_cases le : n ≤ s.high
  · by_cases old : 64 ≤ s.high-n
    · simp [Replay, MBoxRC2UDPWindow.Blocked, project, le, old]
    · have within : s.high-n < 64 := by omega
      simp only [Replay, MBoxRC2UDPWindow.Blocked, project, le, old, within,
        true_and, false_or, mask_test s.bits (s.high-n) within]
  · simp [Replay, MBoxRC2UDPWindow.Blocked, project, le]

theorem gate_equiv (B : Nat) (s : State) (n : Nat) :
    Gate B s n ↔ MBoxRC2UDPWindow.Eligible B (project s) n := by
  unfold Gate
  rw [replay_equiv]
  by_cases future : s.high < n
  · have notle : ¬ n ≤ s.high := by omega
    simp [MBoxRC2UDPWindow.Eligible, MBoxRC2UDPWindow.Blocked, project,
      future, notle]
  · have older : n ≤ s.high := by omega
    by_cases aged : 64 ≤ s.high-n
    · have outside : ¬ s.high-n < 64 := by omega
      simp [MBoxRC2UDPWindow.Eligible, MBoxRC2UDPWindow.Blocked, project,
        future, older, aged, outside]
    · have within : s.high-n < 64 := by omega
      simp [MBoxRC2UDPWindow.Eligible, MBoxRC2UDPWindow.Blocked, project,
        future, older, aged, within]

theorem state_ext {a b : MBoxRC2UDPWindow.State}
    (hi : a.high = b.high) (bits : a.seen = b.seen)
    (cap : a.attempts = b.attempts) : a = b := by
  cases a
  cases b
  simp_all

theorem initial_projection : project initial = MBoxRC2UDPWindow.initial := by
  apply state_ext
  · rfl
  · funext q
    apply propext
    simp [project, initial, MBoxRC2UDPWindow.initial]
  · rfl

-- All natural shift distances are allowed, including distances >= 64.
theorem newer_seen (s : State) (n q : Nat) (h : s.high < n) :
    (project (advance s n)).seen q ↔
    (MBoxRC2UDPWindow.commit (project s) n).seen q := by
  simp only [advance, if_pos h, project, MBoxRC2UDPWindow.commit,
    Nat.max_eq_right (Nat.le_of_lt h), BitVec.getLsbD_or,
    Bool.or_eq_true_iff, shifted_bit, one_bit]
  constructor
  · intro hit
    obtain ⟨le,within,hit⟩ := hit
    rcases hit with sh | fresh
    · obtain ⟨_,dle,bit⟩ := sh
      have qle : q ≤ s.high := by omega
      have delta : n-q-(n-s.high) = s.high-q := by omega
      rw [delta] at bit
      exact Or.inr ⟨⟨qle,by omega,bit⟩,le,within⟩
    · exact Or.inl (by omega)
  · intro hit
    rcases hit with eq | ⟨⟨oldle,oldwin,bit⟩,le,within⟩
    · subst q
      exact ⟨Nat.le_refl _,by omega,Or.inr (by omega)⟩
    · have delta : n-q-(n-s.high) = s.high-q := by omega
      exact ⟨le,within,Or.inl ⟨within,by omega,by rw [delta]; exact bit⟩⟩

theorem older_seen (s : State) (n q : Nat) (h : n ≤ s.high)
    (win : s.high-n < 64) :
    (project (advance s n)).seen q ↔
    (MBoxRC2UDPWindow.commit (project s) n).seen q := by
  have hn : ¬ s.high < n := by omega
  simp only [advance, if_neg hn, project, MBoxRC2UDPWindow.commit,
    Nat.max_eq_left h, BitVec.getLsbD_or, Bool.or_eq_true_iff, one_shift_bit]
  constructor
  · intro hit
    obtain ⟨le,within,hit⟩ := hit
    rcases hit with old | fresh
    · exact Or.inr ⟨⟨le,within,old⟩,le,within⟩
    · exact Or.inl (by have same := fresh.2; omega)
  · intro hit
    rcases hit with eq | ⟨⟨le,within,old⟩,_,_⟩
    · subst q
      exact ⟨h,win,Or.inr ⟨win,rfl⟩⟩
    · exact ⟨le,within,Or.inl old⟩

theorem advance_projection {B n : Nat} {s : State}
    (ok : MBoxRC2UDPWindow.Eligible B (project s) n) :
    project (advance s n) = MBoxRC2UDPWindow.commit (project s) n := by
  rcases ok.2.2 with future | older
  · change s.high < n at future
    apply state_ext
    · simp [advance, project, MBoxRC2UDPWindow.commit, future,
        Nat.max_eq_right (Nat.le_of_lt future)]
    · funext q
      exact propext (newer_seen s n q future)
    · simp [advance, project, MBoxRC2UDPWindow.commit, future]
  · have le : n ≤ s.high := older.1
    have hn : ¬ s.high < n := by omega
    apply state_ext
    · simp [advance, project, MBoxRC2UDPWindow.commit, hn, Nat.max_eq_left le]
    · funext q
      exact propext (older_seen s n q le older.2.1)
    · simp [advance, project, MBoxRC2UDPWindow.commit, hn]

theorem failed_projection (s : State) :
    project (failed s) = MBoxRC2UDPWindow.badAuth (project s) := rfl

theorem failed_preserves_bitmap (s : State) :
    (failed s).high = s.high ∧ (failed s).bits = s.bits ∧
    (failed s).attempts = s.attempts+1 := ⟨rfl,rfl,rfl⟩

theorem jump_clears_bitmap (s : State) (n : Nat) (h : s.high+64 ≤ n) :
    (advance s n).bits = 1 := by
  have future : s.high < n := by omega
  have gap : 64 ≤ n-s.high := by omega
  simp [advance, future, BitVec.shiftLeft_eq_zero (x := s.bits) gap]

inductive Run (B : Nat) : State → List Nat → Prop where
  | start : Run B initial []
  | accept {s : State} {h : List Nat} {n : Nat} : Run B s h →
      Gate B s n → s.attempts < 2*B → Run B (advance s n) (n::h)
  | bad {s : State} {h : List Nat} {n : Nat} : Run B s h →
      Gate B s n → s.attempts < 2*B → Run B (failed s) h
  | reject {s : State} {h : List Nat} : Run B s h → Run B s h

-- This is the actual new representation refinement theorem. It imports the
-- existing set-valued Run and proves projection for arbitrary finite runs.
theorem run_projection {B : Nat} {s : State} {hist : List Nat}
    (r : Run B s hist) : MBoxRC2UDPWindow.Run B (project s) hist := by
  induction r with
  | start =>
    rw [initial_projection]
    exact MBoxRC2UDPWindow.Run.initial
  | accept prev ok cap ih =>
    have eligible := (gate_equiv _ _ _).mp ok
    rw [advance_projection eligible]
    exact MBoxRC2UDPWindow.Run.accept ih eligible cap
  | bad prev ok cap ih =>
    rw [failed_projection]
    exact MBoxRC2UDPWindow.Run.failAuth ih ((gate_equiv _ _ _).mp ok) cap
  | reject prev ih => exact ih

theorem prior_replays {B n : Nat} {s : State} {hist : List Nat}
    (r : Run B s hist) (mem : n ∈ hist) : Replay s n :=
  (replay_equiv s n).mpr (MBoxRC2UDPWindow.prior_accepted_blocked (run_projection r) n mem)

theorem no_duplicate_acceptance {B : Nat} {s : State} {hist : List Nat}
    (r : Run B s hist) : hist.Nodup :=
  MBoxRC2UDPWindow.accepted_nodup (run_projection r)

theorem replay_never_reenters_gate {B n : Nat} {s : State} {hist : List Nat}
    (r : Run B s hist) (mem : n ∈ hist) : ¬ Gate B s n :=
  fun ok => ok.2.2 (prior_replays r mem)

theorem counter_budgets {B : Nat} {s : State} {hist : List Nat}
    (r : Run B s hist) : s.high ≤ B ∧ s.attempts ≤ 2*B :=
  MBoxRC2UDPWindow.run_budgets (run_projection r)

-- Bounds specialized to the production datagram budget: uint64 arithmetic
-- on accepted counters and verification attempts cannot wrap within Run.
theorem production_uint64_bounds {s : State} {hist : List Nat}
    (r : Run (2^24) s hist) : s.high < 2^64 ∧ s.attempts < 2^64 := by
  have b := counter_budgets r
  constructor
  · exact Nat.lt_of_le_of_lt b.1 (by decide)
  · exact Nat.lt_of_le_of_lt b.2 (by decide)

-- Positive counterexample to a strict-order receiver: reordered UDP packets
-- 65 then 2 are accepted, while 1 and a second 2 are rejected.
theorem reordered_witness :
    Run 128 (advance (advance initial 65) 2) [2,65] := by
  apply Run.accept (n := 2)
  · apply Run.accept (n := 65) Run.start
    · simp only [Gate, Replay]; decide
    · decide
  · simp only [Gate, Replay]; decide
  · decide

theorem reorder_boundary :
    Gate 128 (advance initial 65) 2 ∧
    ¬ Gate 128 (advance initial 65) 1 ∧
    ¬ Gate 128 (advance (advance initial 65) 2) 2 := by
  simp only [Gate, Replay]
  decide

end MBoxRC2UDPBitmap

#print axioms MBoxRC2UDPBitmap.shifted_bit
#print axioms MBoxRC2UDPBitmap.one_bit
#print axioms MBoxRC2UDPBitmap.one_shift_bit
#print axioms MBoxRC2UDPBitmap.mask_test
#print axioms MBoxRC2UDPBitmap.replay_equiv
#print axioms MBoxRC2UDPBitmap.gate_equiv
#print axioms MBoxRC2UDPBitmap.state_ext
#print axioms MBoxRC2UDPBitmap.initial_projection
#print axioms MBoxRC2UDPBitmap.newer_seen
#print axioms MBoxRC2UDPBitmap.older_seen
#print axioms MBoxRC2UDPBitmap.advance_projection
#print axioms MBoxRC2UDPBitmap.failed_projection
#print axioms MBoxRC2UDPBitmap.failed_preserves_bitmap
#print axioms MBoxRC2UDPBitmap.jump_clears_bitmap
#print axioms MBoxRC2UDPBitmap.run_projection
#print axioms MBoxRC2UDPBitmap.prior_replays
#print axioms MBoxRC2UDPBitmap.no_duplicate_acceptance
#print axioms MBoxRC2UDPBitmap.replay_never_reenters_gate
#print axioms MBoxRC2UDPBitmap.counter_budgets
#print axioms MBoxRC2UDPBitmap.production_uint64_bounds
#print axioms MBoxRC2UDPBitmap.reordered_witness
#print axioms MBoxRC2UDPBitmap.reorder_boundary
