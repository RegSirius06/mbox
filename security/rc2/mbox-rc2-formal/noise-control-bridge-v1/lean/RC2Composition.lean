import RC2Registry
import RC2ResumeChain

/-! A local client attempt, projected at supervisor call/return boundaries.
    `install` is the worker-start/bridge installation call, NOT evidence of
    physical attachment. `established` is an observed APTCP state (possibly
    stale). `pong n` is acceptance of the matching logical nonce; it does not
    identify a physical carrier. `checks` records the successful deadline
    and cancellation checks after the probe. No claim about concurrent
    failure after these checks is made. One Run describes one attempt only. -/
namespace MBoxRC2Recovery

inductive Phase where
  | idle | ready | installed | established
  | waiting (nonce : Nat) | echoed (nonce : Nat) | checked (nonce : Nat)
  | published (nonce : Nat) | failed

inductive Event where
  | ready | install | established | probe (nonce : Nat) | pong (nonce : Nat)
  | checks | publish (nonce : Nat) | http204 | ignore | abort
  deriving DecidableEq

inductive Step : Phase → Event → Phase → Prop where
  | ready : Step .idle .ready .ready
  | install : Step .ready .install .installed
  | established : Step .installed .established .established
  | probe (n : Nat) : Step .established (.probe n) (.waiting n)
  | pong (n : Nat) : Step (.waiting n) (.pong n) (.echoed n)
  | checks (n : Nat) : Step (.echoed n) .checks (.checked n)
  | publish (n : Nat) : Step (.checked n) (.publish n) (.published n)
  | http204 (p : Phase) : Step p .http204 p
  | ignore (p : Phase) : Step p .ignore p
  | abort (p : Phase) : Step p .abort .failed

-- Newest event first. Arbitrarily many HTTP status/ignored events are allowed.
inductive Run : List Event → Phase → Prop where
  | start : Run [] .idle
  | snoc {h : List Event} {p q : Phase} {e : Event} :
      Run h p → Step p e q → Run (e :: h) q

-- Ordered subsequence, with strictly distinct positions.
inductive Ordered : List Event → List Event → Prop where
  | nil (h : List Event) : Ordered [] h
  | skip (e : Event) {a b : List Event} : Ordered a b → Ordered a (e :: b)
  | take (e : Event) {a b : List Event} : Ordered a b → Ordered (e :: a) (e :: b)

def required : Phase → List Event
  | .idle => []
  | .ready => [.ready]
  | .installed => [.install, .ready]
  | .established => [.established, .install, .ready]
  | .waiting n => [.probe n, .established, .install, .ready]
  | .echoed n => [.pong n, .probe n, .established, .install, .ready]
  | .checked n => [.checks, .pong n, .probe n, .established, .install, .ready]
  | .published n => [.publish n, .checks, .pong n, .probe n,
                     .established, .install, .ready]
  | .failed => []

theorem run_required {h : List Event} {p : Phase} (r : Run h p) :
    Ordered (required p) h := by
  induction r with
  | start => exact Ordered.nil _
  | snoc prev st ih =>
    cases st with
    | ready => exact Ordered.take _ ih
    | install => exact Ordered.take _ ih
    | established => exact Ordered.take _ ih
    | probe => exact Ordered.take _ ih
    | pong => exact Ordered.take _ ih
    | checks => exact Ordered.take _ ih
    | publish => exact Ordered.take _ ih
    | http204 => exact Ordered.skip _ ih
    | ignore => exact Ordered.skip _ ih
    | abort => exact Ordered.nil _

theorem ordered_mem {a b : List Event} (r : Ordered a b) {e : Event} :
    e ∈ a → e ∈ b := by
  induction r with
  | nil => intro hm; cases hm
  | skip x prev ih =>
    intro hm
    exact List.mem_cons.mpr (Or.inr (ih hm))
  | take x prev ih =>
    intro hm
    rcases List.mem_cons.mp hm with he | ht
    · exact List.mem_cons.mpr (Or.inl he)
    · exact List.mem_cons.mpr (Or.inr (ih ht))

theorem publication_has_ordered_probe {h : List Event} {n : Nat}
    (r : Run h (.published n)) :
    Ordered [.publish n, .checks, .pong n, .probe n,
             .established, .install, .ready] h :=
  run_required r

theorem no_matching_pong_no_publication {h : List Event} {n : Nat}
    (absent : Event.pong n ∉ h) : ¬ Run h (.published n) := by
  intro r
  exact absent (ordered_mem (publication_has_ordered_probe r) (by simp))

-- Existence of a complete successful attempt, including the logical probe.
theorem successful_attempt_reachable (n : Nat) :
    Run [.publish n, .checks, .pong n, .probe n,
         .established, .install, .ready] (.published n) := by
  have a : Run [.ready] .ready := Run.snoc Run.start Step.ready
  have b : Run [.install, .ready] .installed := Run.snoc a Step.install
  have c : Run [.established, .install, .ready] .established :=
    Run.snoc b Step.established
  have d : Run [.probe n, .established, .install, .ready] (.waiting n) :=
    Run.snoc c (Step.probe n)
  have e : Run [.pong n, .probe n, .established, .install, .ready] (.echoed n) :=
    Run.snoc d (Step.pong n)
  have f : Run [.checks, .pong n, .probe n, .established, .install, .ready]
      (.checked n) := Run.snoc e (Step.checks n)
  exact Run.snoc f (Step.publish n)

end MBoxRC2Recovery

/-! Final scoped composition. We IMPORT the already checked chain and registry
    theorems rather than asserting their conclusions as new axioms.

    Projection is an EXPLICIT hypothesis about a single common trace and one
    root object lifetime. It is not automatically satisfied by Go code or by
    any arbitrary Noise execution. In particular it requires the nine event
    formulas of the ideal post-handshake contract on that trace, plus a
    time-preserving registry projection and a client attempt projection.
    No theorem below proves those hypotheses for the executable. -/
namespace MBoxRC2Composition
open MBoxRC2Registry
abbrev Events := MBoxRC2ResumeChain.Events

-- Exact event formula previously proved by honest_activation_exact_chain.
def ExactChain {A : Type} (t : Events A)
    (c root ep rk sid ck uk n : A) (i : Nat) : Prop :=
    ∃ aptcp b cb p a reg comp f max seq ack tag,
      t.serverBind c root aptcp rk b ∧
      t.clientBind c root aptcp rk cb ∧
      t.resumeIssued c root ep rk p ∧
      t.authorized c root ep rk a ∧
      t.candidate c root ep rk sid ck uk reg ∧
      t.completed c root ep sid ck uk comp ∧
      t.frame c root sid uk n f ∧
      t.httpIssued c sid ck t.post t.up max seq ack tag ∧
      t.httpAccepted c sid ck t.post t.up max seq ack i ∧
      b < cb ∧ cb < p ∧ p < a ∧ a < reg ∧ reg < comp ∧ comp < f ∧
      f < i ∧ tag < i

def Unrevealed {A : Type} (t : Events A)
    (c root rk sid ck uk : A) (i : Nat) : Prop :=
  (¬ ∃ r, t.rootReveal c root rk r ∧ r < i) ∧
  (¬ ∃ r, t.controlReveal c sid ck r ∧ r < i) ∧
  (¬ ∃ r, t.upReveal c sid uk r ∧ r < i)

structure Projection {A : Type} (t : Events A) (c root : A) where
  crypto : MBoxRC2ResumeChain.Contract t
  -- State at position i is before the event; i+1 is after it.
  registryAt : Nat → State
  generation : A → Nat
  registryStart : registryAt 0 = initial
  registryPath : ∀ i j, i ≤ j → Runs (registryAt i) (registryAt j)
  -- The carrier SID refers to one generation within this root lifetime.
  -- Only first strict promotions, not equal-generation repeats, are events.
  promotion : ∀ ep rk sid ck uk n i, t.activated c root ep rk sid ck uk n i →
    CanActivate (registryAt i) (generation sid) ∧
    (registryAt i).watermark < generation sid ∧
    registryAt (i+1) = activate (registryAt i) (generation sid)
  -- One client attempt projected up to publication (not future states).
  published : A → Nat → Prop
  history : A → Nat → List MBoxRC2Recovery.Event
  nonce : A → Nat → Nat
  recoveryPath : ∀ sid j, published sid j →
    MBoxRC2Recovery.Run (history sid j) (.published (nonce sid j))

theorem promotion_safety {A : Type} {t : Events A} {c root : A}
    (p : Projection t c root) {ep rk sid ck uk n : A} {i : Nat}
    (ev : t.activated c root ep rk sid ck uk n i)
    (secret : Unrevealed t c root rk sid ck uk i) :
    ExactChain t c root ep rk sid ck uk n i ∧
    Current (p.registryAt (i+1)) (p.generation sid) ∧
    (∀ j, i < j →
      (¬ (p.registryAt j).live (p.registryAt i).watermark) ∧
      (¬ CanActivate (p.registryAt j) (p.registryAt i).watermark) ∧
      (¬ (p.registryAt j).watermark < p.generation sid)) := by
  obtain ⟨ok, strict, hAfter⟩ := p.promotion ep rk sid ck uk n i ev
  have hBefore := p.registryPath 0 i (Nat.zero_le i)
  rw [p.registryStart] at hBefore
  have good := runs_good hBefore initial_good
  have chain : ExactChain t c root ep rk sid ck uk n i :=
    MBoxRC2ResumeChain.honest_activation_exact_chain p.crypto ev
      secret.1 secret.2.2 secret.2.1
  have current : Current (p.registryAt (i+1)) (p.generation sid) := by
    rw [hAfter]
    exact activation_makes_current ok
  refine ⟨chain, current, ?_⟩
  intro j hj
  have path := p.registryPath (i+1) j (Nat.succ_le_of_lt hj)
  rw [hAfter] at path
  exact ⟨runs_no_resurrection path good.1 (replacement_removes_old strict),
    displaced_generation_never_activates good strict path,
    strict_promotion_never_repeats path⟩

theorem recovery_publication_safety {A : Type} {t : Events A} {c root : A}
    (p : Projection t c root) {sid : A} {j : Nat}
    (pub : p.published sid j) :
    MBoxRC2Recovery.Ordered
      [.publish (p.nonce sid j), .checks, .pong (p.nonce sid j),
       .probe (p.nonce sid j), .established, .install, .ready]
      (p.history sid j) :=
  MBoxRC2Recovery.publication_has_ordered_probe (p.recoveryPath sid j pub)

-- The event correspondence at the same SID and the earlier promotion are
-- hypotheses; a logical PONG alone does not establish them. The conclusion
-- deliberately does NOT say the carrier remains current at client publication.
theorem matched_recovery_safety {A : Type} {t : Events A} {c root : A}
    (p : Projection t c root) {ep rk sid ck uk n : A} {i j : Nat}
    (ev : t.activated c root ep rk sid ck uk n i)
    (secret : Unrevealed t c root rk sid ck uk i)
    (pub : p.published sid j) (earlier : i < j) :
    ExactChain t c root ep rk sid ck uk n i ∧
    Current (p.registryAt (i+1)) (p.generation sid) ∧
    (¬ (p.registryAt j).live (p.registryAt i).watermark) ∧
    (¬ CanActivate (p.registryAt j) (p.registryAt i).watermark) ∧
    (¬ (p.registryAt j).watermark < p.generation sid) ∧
    MBoxRC2Recovery.Ordered
      [.publish (p.nonce sid j), .checks, .pong (p.nonce sid j),
       .probe (p.nonce sid j), .established, .install, .ready]
      (p.history sid j) := by
  obtain ⟨chain, cur, future⟩ := promotion_safety p ev secret
  obtain ⟨absent, noOld, noRepeat⟩ := future j earlier
  exact ⟨chain, cur, absent, noOld, noRepeat, recovery_publication_safety p pub⟩

end MBoxRC2Composition

#print axioms MBoxRC2Recovery.run_required
#print axioms MBoxRC2Recovery.ordered_mem
#print axioms MBoxRC2Recovery.publication_has_ordered_probe
#print axioms MBoxRC2Recovery.no_matching_pong_no_publication
#print axioms MBoxRC2Recovery.successful_attempt_reachable
#print axioms MBoxRC2Composition.promotion_safety
#print axioms MBoxRC2Composition.recovery_publication_safety
#print axioms MBoxRC2Composition.matched_recovery_safety
