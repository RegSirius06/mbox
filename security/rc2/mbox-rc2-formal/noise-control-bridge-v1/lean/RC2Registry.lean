import Lean

/-! One logical root lifetime; a generation denotes its registered object,
not its textual SID. Only committed registry changes are represented.
Authorization, identity/policy, resource admission and cryptographic
confirmation are external guards. No executable trace refinement claimed. -/
namespace MBoxRC2Registry

structure State where
  allocated : Nat
  watermark : Nat
  bound : Bool
  closed : Bool
  live : Nat → Prop

def initial : State := ⟨1, 1, false, false, fun g => g = 1⟩

def markBound (s : State) : State := { s with bound := true }

def register (s : State) : State :=
  { s with allocated := s.allocated + 1,
           live := fun g => g = s.allocated + 1 ∨ s.live g }

def activate (s : State) (g : Nat) : State :=
  { s with watermark := g,
           live := fun q => q = g ∨ (s.live q ∧ q ≠ s.watermark) }

def remove (s : State) (g : Nat) : State :=
  { s with live := fun q => s.live q ∧ q ≠ g }

def stop (s : State) : State := { s with closed := true, live := fun _ => False }

def CanRegister (s : State) : Prop :=
  s.closed = false ∧ s.bound = true ∧ s.allocated < 2^64 - 1

def CanActivate (s : State) (g : Nat) : Prop :=
  s.closed = false ∧ s.live g ∧ s.watermark ≤ g

def Current (s : State) (g : Nat) : Prop :=
  s.closed = false ∧ s.live g ∧ s.watermark = g

def CanDown (s : State) (g : Nat) : Prop := s.closed = false ∧ s.live g

def Good (s : State) : Prop :=
  s.watermark ≤ s.allocated ∧ ∀ g, s.live g → g ≤ s.allocated

-- All rejected operations are stutters in this projection. An HTTP failure
-- that closes a session is represented by a separate removal/shutdown.
inductive Step : State → State → Prop where
  | binding {s : State} : s.closed = false → Step s (markBound s)
  | registration {s : State} : CanRegister s → Step s (register s)
  | activation {s : State} {g : Nat} : CanActivate s g → Step s (activate s g)
  | removal (s : State) (g : Nat) : Step s (remove s g)
  | shutdown (s : State) : Step s (stop s)
  | down {s : State} {g : Nat} : CanDown s g → Step s s
  | reject (s : State) : Step s s

inductive Runs : State → State → Prop where
  | refl (s : State) : Runs s s
  | tail {a b c : State} : Runs a b → Step b c → Runs a c

theorem initial_good : Good initial := by
  refine ⟨Nat.le_refl _, ?_⟩
  intro g h
  change g = 1 at h
  subst g
  exact Nat.le_refl _

theorem initial_active_before_bind : Current initial 1 ∧ initial.bound = false :=
  ⟨⟨rfl, rfl, rfl⟩, rfl⟩

theorem step_good {a b : State} (st : Step a b) : Good a → Good b := by
  cases st with
  | binding => exact fun h => h
  | registration =>
    intro h
    refine ⟨Nat.le_trans h.1 (Nat.le_succ _), ?_⟩
    intro q hq
    rcases hq with he | hl
    · rw [he] <;> exact Nat.le_refl _
    · exact Nat.le_trans (h.2 q hl) (Nat.le_succ _)
  | activation ok =>
    intro h
    refine ⟨h.2 _ ok.2.1, ?_⟩
    intro q hq
    rcases hq with he | ⟨hl, _⟩
    · rw [he] <;> exact h.2 _ ok.2.1
    · exact h.2 q hl
  | removal => exact fun h => ⟨h.1, fun q hq => h.2 q hq.1⟩
  | shutdown => exact fun h => ⟨h.1, fun _ hq => False.elim hq⟩
  | down => exact fun h => h
  | reject => exact fun h => h

theorem step_allocated {a b : State} (st : Step a b) : a.allocated ≤ b.allocated := by
  cases st with
  | registration => exact Nat.le_succ _
  | binding => exact Nat.le_refl _
  | activation => exact Nat.le_refl _
  | removal => exact Nat.le_refl _
  | shutdown => exact Nat.le_refl _
  | down => exact Nat.le_refl _
  | reject => exact Nat.le_refl _

theorem step_watermark {a b : State} (st : Step a b) : a.watermark ≤ b.watermark := by
  cases st with
  | activation ok => exact ok.2.2
  | binding => exact Nat.le_refl _
  | registration => exact Nat.le_refl _
  | removal => exact Nat.le_refl _
  | shutdown => exact Nat.le_refl _
  | down => exact Nat.le_refl _
  | reject => exact Nat.le_refl _

theorem step_closed {a b : State} (st : Step a b) : a.closed = true → b.closed = true := by
  cases st with
  | shutdown => intro _; rfl
  | binding => exact fun hc => hc
  | registration => exact fun hc => hc
  | activation => exact fun hc => hc
  | removal => exact fun hc => hc
  | down => exact fun hc => hc
  | reject => exact fun hc => hc

theorem runs_good {a b : State} (r : Runs a b) : Good a → Good b := by
  induction r with
  | refl => exact fun h => h
  | tail _ st ih => exact fun h => step_good st (ih h)

theorem runs_allocated {a b : State} (r : Runs a b) : a.allocated ≤ b.allocated := by
  induction r with
  | refl => exact Nat.le_refl _
  | tail _ st ih => exact Nat.le_trans ih (step_allocated st)

theorem runs_watermark {a b : State} (r : Runs a b) : a.watermark ≤ b.watermark := by
  induction r with
  | refl => exact Nat.le_refl _
  | tail _ st ih => exact Nat.le_trans ih (step_watermark st)

theorem runs_closed {a b : State} (r : Runs a b) : a.closed = true → b.closed = true := by
  induction r with
  | refl => exact fun h => h
  | tail _ st ih => exact fun h => step_closed st (ih h)

-- A missing generation that has already been allocated cannot be recreated.
-- This is stronger than watermark monotonicity alone.
theorem step_no_resurrection {a b : State} (st : Step a b) {q : Nat}
    : q ≤ a.allocated → (¬ a.live q) → ¬ b.live q := by
  cases st with
  | binding => exact fun _ absent => absent
  | registration =>
    intro old absent hq
    rcases hq with he | hl
    · omega
    · exact absent hl
  | activation ok =>
    intro _ absent hq
    rcases hq with he | ⟨hl, _⟩
    · rw [he] at absent
      exact absent ok.2.1
    · exact absent hl
  | removal => exact fun _ absent hq => absent hq.1
  | shutdown => exact fun _ _ hq => hq
  | down => exact fun _ absent => absent
  | reject => exact fun _ absent => absent

theorem runs_no_resurrection {a b : State} (r : Runs a b) {q : Nat}
    : q ≤ a.allocated → (¬ a.live q) → ¬ b.live q := by
  induction r with
  | refl => exact fun _ absent => absent
  | tail prev st ih =>
    intro old absent
    exact step_no_resurrection st (Nat.le_trans old (runs_allocated prev)) (ih old absent)

theorem current_unique {s : State} {g h : Nat}
    (a : Current s g) (b : Current s h) : g = h := a.2.2.symm.trans b.2.2

theorem registration_keeps_current {s : State} {g : Nat}
    (h : Current s g) : Current (register s) g :=
  ⟨h.1, Or.inr h.2.1, h.2.2⟩

theorem activation_makes_current {s : State} {g : Nat}
    (h : CanActivate s g) : Current (activate s g) g :=
  ⟨h.1, Or.inl rfl, rfl⟩

theorem equal_generation_keeps_live {s : State}
    (h : Current s s.watermark) (q : Nat) :
    (activate s s.watermark).live q ↔ s.live q := by
  constructor
  · intro hl
    rcases hl with he | ⟨hq, _⟩
    · rw [he]
      exact h.2.1
    · exact hq
  · intro hl
    by_cases he : q = s.watermark
    · exact Or.inl he
    · exact Or.inr ⟨hl, he⟩

theorem removal_preserves_other_current {s : State} {g q : Nat}
    (h : Current s g) (hne : g ≠ q) : Current (remove s q) g :=
  ⟨h.1, ⟨h.2.1, hne⟩, h.2.2⟩

theorem removal_does_not_reset_watermark (s : State) (g : Nat) :
    (remove s g).watermark = s.watermark := rfl

theorem removal_clears_current (s : State) :
    ¬ Current (remove s s.watermark) s.watermark := by
  intro h
  exact h.2.1.2 rfl

theorem stale_generation_rejected {s : State} {g : Nat}
    (h : g < s.watermark) : ¬ CanActivate s g :=
  fun ok => Nat.not_lt_of_ge ok.2.2 h

theorem replacement_removes_old {s : State} {g : Nat}
    (h : s.watermark < g) : ¬ (activate s g).live s.watermark := by
  intro hl
  rcases hl with he | ⟨_, hn⟩
  · exact (Nat.ne_of_lt h) he
  · exact hn rfl

theorem retired_generation_never_activates {s t : State} {g : Nat}
    (good : Good s) (wasLive : s.live g) (r : Runs (remove s g) t) :
    ¬ CanActivate t g := by
  have gone : ¬ (remove s g).live g := fun h => h.2 rfl
  have absent := runs_no_resurrection r (good.2 g wasLive) gone
  exact fun h => absent h.2.1

theorem displaced_generation_never_activates {s t : State} {g : Nat}
    (good : Good s) (strict : s.watermark < g) (r : Runs (activate s g) t) :
    ¬ CanActivate t s.watermark := by
  have absent := runs_no_resurrection r good.1 (replacement_removes_old strict)
  exact fun h => absent h.2.1

-- A repeated successful activation at the same generation can be a stutter,
-- but it cannot again count as a first STRICT promotion.
theorem strict_promotion_never_repeats {s t : State} {g : Nat}
    (r : Runs (activate s g) t) : ¬ t.watermark < g := by
  have h := runs_watermark r
  exact Nat.not_lt_of_ge h

theorem closed_root_never_activates {s t : State} {g : Nat}
    (r : Runs (stop s) t) : ¬ CanActivate t g := by
  have hc : t.closed = true := runs_closed r rfl
  intro h
  have he : true = false := hc.symm.trans h.1
  cases he

-- Witness: a newer registration does not itself invalidate an older live
-- candidate. Server-side DOWN can still arrive after promotion, unlike the
-- honest client standby-emission event in the separate V4 model.
def twoCandidates : State := register (register (markBound initial))

theorem two_candidates_reachable : Runs initial twoCandidates := by
  have h1 : Runs initial (markBound initial) :=
    Runs.tail (Runs.refl initial) (Step.binding rfl)
  have h2 : Runs initial (register (markBound initial)) :=
    Runs.tail h1 (Step.registration ⟨rfl, rfl, by decide⟩)
  exact Runs.tail h2 (Step.registration ⟨rfl, rfl, by decide⟩)

theorem older_candidate_still_eligible : CanActivate twoCandidates 2 := by
  exact ⟨rfl, Or.inr (Or.inl rfl), by decide⟩

theorem newer_candidate_eligible_after_older : CanActivate (activate twoCandidates 2) 3 := by
  exact ⟨rfl, Or.inr ⟨Or.inl rfl, by decide⟩, by decide⟩

theorem down_after_promotion_allowed : CanDown (activate twoCandidates 2) 2 :=
  ⟨rfl, Or.inl rfl⟩

#print axioms initial_good
#print axioms initial_active_before_bind
#print axioms step_good
#print axioms step_allocated
#print axioms step_watermark
#print axioms step_closed
#print axioms runs_good
#print axioms runs_allocated
#print axioms runs_watermark
#print axioms runs_closed
#print axioms step_no_resurrection
#print axioms runs_no_resurrection
#print axioms current_unique
#print axioms registration_keeps_current
#print axioms activation_makes_current
#print axioms equal_generation_keeps_live
#print axioms removal_preserves_other_current
#print axioms removal_does_not_reset_watermark
#print axioms removal_clears_current
#print axioms stale_generation_rejected
#print axioms replacement_removes_old
#print axioms retired_generation_never_activates
#print axioms displaced_generation_never_activates
#print axioms strict_promotion_never_repeats
#print axioms closed_root_never_activates
#print axioms two_candidates_reachable
#print axioms older_candidate_still_eligible
#print axioms newer_candidate_eligible_after_older
#print axioms down_after_promotion_allowed

end MBoxRC2Registry
