import Lean

/-! Model of MBox RC.1 proposed hardening, not a refinement proof of Go.
    No unproved declarations. The crypto section is an ideal knowledge algebra,
    not a computational implementation of X25519 or HMAC. Run with Lean 4.19.0.
    This source is not machine-checked in the authoring environment. -/
namespace MBox

structure Sender where
  next : Nat
  used : Nat → Prop

def initialSender : Sender := ⟨0, fun _ => False⟩
def Range (s : Sender) (count n : Nat) : Prop := s.next ≤ n ∧ n < s.next + count
def Advance (s : Sender) (count : Nat) : Sender :=
  ⟨s.next + count, fun n => s.used n ∨ Range s count n⟩
def Good (cap : Nat) (s : Sender) : Prop :=
  s.next ≤ cap ∧ ∀ n, s.used n → n < s.next

-- The range for a newly encrypted bundle is disjoint from all prior ranges.
theorem nonce_fresh {cap : Nat} {s : Sender} {count n : Nat}
    (h : Good cap s) (hr : Range s count n) : ¬ s.used n := by
  intro hu
  have hlt := h.2 n hu
  exact Nat.not_lt_of_ge hr.1 hlt

theorem advance_good {cap : Nat} {s : Sender} {count : Nat}
    (h : Good cap s) (fits : s.next + count ≤ cap) : Good cap (Advance s count) := by
  constructor
  · exact fits
  · intro n hn
    change s.used n ∨ Range s count n at hn
    change n < s.next + count
    rcases hn with hu | hr
    · have hlt := h.2 n hu
      omega
    · exact hr.2

inductive SendStep (cap : Nat) : Sender → Sender → Prop where
  | encrypt (s : Sender) (count : Nat) (positive : 0 < count)
      (fits : s.next + count ≤ cap) : SendStep cap s (Advance s count)
  | retry (s : Sender) : SendStep cap s s

inductive Reachable (cap : Nat) : Sender → Prop where
  | start : Reachable cap initialSender
  | step {a b : Sender} : Reachable cap a → SendStep cap a b → Reachable cap b

theorem step_good {cap : Nat} {a b : Sender}
    (step : SendStep cap a b) (h : Good cap a) : Good cap b := by
  cases step with
  | encrypt s count positive fits => exact advance_good h fits
  | retry s => exact h

theorem every_reachable_sender_good {cap : Nat} {s : Sender}
    (h : Reachable cap s) : Good cap s := by
  induction h with
  | start => simp [Good, initialSender]
  | step _ hs ih => exact step_good hs ih

theorem reachable_nonce_unique {cap : Nat} {s : Sender} {count n : Nat}
    (h : Reachable cap s) (hr : Range s count n) : ¬ s.used n :=
  nonce_fresh (every_reachable_sender_good h) hr

-- UP and ordered DOWN delivery: last is the delivered prefix, not merely received.
def Delivered (last n : Nat) : Prop := 0 < n ∧ n ≤ last

theorem ordered_delivery_no_replay {last n : Nat} (h : n = last + 1) :
    ¬ Delivered last n := by
  intro hd
  have hle := hd.2
  omega

theorem ordered_prefix_extends {last n : Nat} (h : Delivered last n) :
    Delivered (last + 1) n := by
  exact ⟨h.1, Nat.le_trans h.2 (Nat.le_succ last)⟩

-- UDP: history is ghost state, and seen is the abstract 64-bit replay window.
-- At acceptance auth has succeeded. Actual Go bit shifts require refinement.
structure UDP where
  high : Nat
  seen : Nat → Prop
  delivered : Nat → Prop

def UDPGood (s : UDP) : Prop := ∀ n, s.delivered n →
  n ≤ s.high ∧ (s.high < n + 64 → s.seen n)
def UDPAllowed (s : UDP) (n : Nat) : Prop :=
  0 < n ∧ (s.high < n ∨ (s.high < n + 64 ∧ ¬ s.seen n))
def UDPAdvance (s : UDP) (n : Nat) : UDP :=
  ⟨max s.high n, fun j => (s.seen j ∨ j = n) ∧ max s.high n < j + 64,
    fun j => s.delivered j ∨ j = n⟩

theorem udp_no_duplicate {s : UDP} {n : Nat}
    (inv : UDPGood s) (allowed : UDPAllowed s n) : ¬ s.delivered n := by
  intro hd
  have old := inv n hd
  rcases allowed.2 with future | within
  · exact Nat.not_lt_of_ge old.1 future
  · exact within.2 (old.2 within.1)

theorem udp_advance_good (s : UDP) (n : Nat) (inv : UDPGood s) :
    UDPGood (UDPAdvance s n) := by
  intro j hj
  change s.delivered j ∨ j = n at hj
  change j ≤ max s.high n ∧ (max s.high n < j + 64 →
    (s.seen j ∨ j = n) ∧ max s.high n < j + 64)
  have hl : s.high ≤ max s.high n := Nat.le_max_left _ _
  have hr : n ≤ max s.high n := Nat.le_max_right _ _
  rcases hj with old | new
  · have ho := inv j old
    refine ⟨Nat.le_trans ho.1 hl, ?_⟩
    intro hw
    have hw' : s.high < j + 64 := Nat.lt_of_le_of_lt hl hw
    exact ⟨Or.inl (ho.2 hw'), hw⟩
  · subst j
    exact ⟨hr, fun hw => ⟨Or.inr rfl, hw⟩⟩

def initialUDP : UDP := ⟨0, fun _ => False, fun _ => False⟩

inductive UDPReachable : UDP → Prop where
  | start : UDPReachable initialUDP
  | accept {s : UDP} (n : Nat) : UDPReachable s → UDPAllowed s n →
      UDPReachable (UDPAdvance s n)
  | ignore {s : UDP} : UDPReachable s → UDPReachable s

theorem udp_reachable_good {s : UDP} (h : UDPReachable s) : UDPGood s := by
  induction h with
  | start => simp [UDPGood, initialUDP]
  | accept n _ _ ih => exact udp_advance_good _ n ih
  | ignore _ ih => exact ih

theorem udp_reachable_no_replay {s : UDP} {n : Nat}
    (h : UDPReachable s) (a : UDPAllowed s n) : ¬ s.delivered n :=
  udp_no_duplicate (udp_reachable_good h) a

-- Generation and per-key verification budgets are monotone and bounded.
def activate (old candidate : Nat) : Nat := if old ≤ candidate then candidate else old

theorem generation_monotone (old candidate : Nat) : old ≤ activate old candidate := by
  unfold activate
  split <;> omega

theorem exhausted_generation_rejected (g cap : Nat) (h : g = cap) : ¬ g < cap := by
  omega

def reserve (cap used : Nat) : Nat := if used < cap then used + 1 else used

theorem budget_bounded {cap used : Nat} (h : used ≤ cap) : reserve cap used ≤ cap := by
  unfold reserve
  split <;> omega

theorem budget_saturates (cap : Nat) : reserve cap cap = cap := by
  simp [reserve]

-- Direct QR and subscription URL are distinct trust roots. The TLS case
-- uses an explicit ideal authenticated-response contract; it does NOT prove TLS.
structure Profile where
  client : Nat
  originPublic : Nat
  psk : Nat
  route : Nat
  deriving DecidableEq

inductive ImportSource where
  | direct
  | subscriptionTLS (url : Nat)
  | subscriptionUnverified (url : Nat)

-- issuedAt is the trusted issuer's profile set for this exact URL, not a
-- predicate supplied by the received JSON. Unverified delivery can be arbitrary.
inductive Imported (directIssued : Profile → Prop)
    (issuedAt : Nat → Profile → Prop) (trustedURL : Nat → Prop) :
    ImportSource → Profile → Prop where
  | direct {p} : directIssued p → Imported directIssued issuedAt trustedURL .direct p
  | tls {u p} : trustedURL u → issuedAt u p →
      Imported directIssued issuedAt trustedURL (.subscriptionTLS u) p
  | unverified {u p} : trustedURL u →
      Imported directIssued issuedAt trustedURL (.subscriptionUnverified u) p

theorem direct_import_authentic {d : Profile → Prop} {i : Nat → Profile → Prop}
    {t : Nat → Prop} {p : Profile} (h : Imported d i t .direct p) : d p := by
  cases h with
  | direct hd => exact hd

theorem tls_import_authentic {d : Profile → Prop} {i : Nat → Profile → Prop}
    {t : Nat → Prop} {u : Nat} {p : Profile}
    (h : Imported d i t (.subscriptionTLS u) p) : i u p := by
  cases h with
  | tls _ hi => exact hi

-- A genuine URL alone is insufficient if response authenticity is lost.
def demoIssued (u : Nat) (p : Profile) : Prop := u = 1 ∧ p = ⟨1, 2, 3, 4⟩

theorem trusted_url_not_sufficient : ∃ p : Profile,
    Imported (fun _ => False) demoIssued (fun u => u = 1)
      (.subscriptionUnverified 1) p ∧ ¬ demoIssued 1 p := by
  refine ⟨⟨1, 99, 3, 4⟩, Imported.unverified rfl, ?_⟩
  intro h
  have hk : (99 : Nat) = 2 := congrArg Profile.originPublic h.2
  omega

-- SubscriptionStore.checkIdentity pins clientID and Origin public key,
-- not the PSK or routes. This is continuity, not response authentication.
def SameIdentity (old new : Profile) : Prop :=
  old.client = new.client ∧ old.originPublic = new.originPublic

theorem refresh_identity_does_not_pin_psk : ∃ old new : Profile,
    SameIdentity old new ∧ old.psk ≠ new.psk := by
  exact ⟨⟨1, 2, 3, 4⟩, ⟨1, 2, 5, 4⟩, ⟨rfl, rfl⟩, by decide⟩

-- A proof about ciphertext secrecy alone cannot prove secrecy before Seal
-- or after Open. These predicates represent independently tested capabilities,
-- not a claim that arbitrary apps can sniff loopback TCP.
inductive PlainBoundary where
  | clientSOCKS | clientAPTCP | originAPTCP | originSOCKS | egress

def WholePathSecret (wireSecret : Prop) (readable : PlainBoundary → Prop) : Prop :=
  wireSecret ∧ ∀ b, ¬ readable b

theorem origin_plain_read_breaks_whole_path {w : Prop} {r : PlainBoundary → Prop}
    (h : r .originSOCKS) : ¬ WholePathSecret w r := by
  intro safe
  exact safe.2 .originSOCKS h

theorem client_plain_read_breaks_whole_path {w : Prop} {r : PlainBoundary → Prop}
    (h : r .clientAPTCP) : ¬ WholePathSecret w r := by
  intro safe
  exact safe.2 .clientAPTCP h

-- Ideal knowledge for a specific pair of honestly completed sessions. Both
-- long-term credentials have leaked, but neither ephemeral secret has leaked.
-- Only target-secret derivations are modeled; these constructors are NOT an
-- implementation or reduction to computational DH/PRF security.
inductive Key where
  | psk | static | clientEphemeral | serverEphemeral | es | ee | chain
  | up | down | control | legacyControl | earlyOpen

inductive Known : Key → Prop where
  | revealPSK : Known .psk
  | revealStatic : Known .static
  | esFromClient : Known .clientEphemeral → Known .es
  | esFromServer : Known .static → Known .es
  | eeFromClient : Known .clientEphemeral → Known .ee
  | eeFromServer : Known .serverEphemeral → Known .ee
  | chain : Known .psk → Known .es → Known .ee → Known .chain
  | up : Known .chain → Known .up
  | down : Known .chain → Known .down
  | control : Known .chain → Known .control
  | legacy : Known .psk → Known .legacyControl
  | early : Known .psk → Known .es → Known .earlyOpen

def Exposed : Key → Prop
  | .psk | .static | .es | .legacyControl | .earlyOpen => True
  | _ => False

theorem known_exposed {k : Key} (h : Known k) : Exposed k := by
  induction h <;> simp_all [Exposed]

theorem old_control_exposed : Known .legacyControl := Known.legacy Known.revealPSK

theorem early_open_exposed : Known .earlyOpen :=
  Known.early Known.revealPSK (Known.esFromServer Known.revealStatic)

theorem ee_secret : ¬ Known .ee := fun h => known_exposed h

theorem transport_up_secret : ¬ Known .up := fun h => known_exposed h

theorem transport_down_secret : ¬ Known .down := fun h => known_exposed h

theorem control_v2_secret : ¬ Known .control := fun h => known_exposed h

-- An ideal MAC is known for a scope only through a recorded authentic tag or
-- possession of its secret key. This encodes, not proves, MAC unforgeability.
structure ResumeScope where
  root : Nat
  ephemeral : Nat
  deriving DecidableEq

inductive HasResumeTag (observed : ResumeScope → Prop) : ResumeScope → Prop where
  | copied {s} : observed s → HasResumeTag observed s
  | computed {s} : Known .control → HasResumeTag observed s

theorem resume_tag_origin {observed : ResumeScope → Prop} {s : ResumeScope}
    (h : HasResumeTag observed s) : observed s := by
  cases h with
  | copied h => exact h
  | computed h => exact False.elim (control_v2_secret h)

theorem resume_new_scope_unforgeable {observed : ResumeScope → Prop} {s : ResumeScope}
    (fresh : ¬ observed s) : ¬ HasResumeTag observed s := by
  intro h
  exact fresh (resume_tag_origin h)

end MBox

#print axioms MBox.reachable_nonce_unique
#print axioms MBox.udp_advance_good
#print axioms MBox.control_v2_secret
#print axioms MBox.resume_new_scope_unforgeable

#print axioms MBox.udp_reachable_no_replay
#print axioms MBox.generation_monotone
#print axioms MBox.budget_bounded
#print axioms MBox.direct_import_authentic
#print axioms MBox.tls_import_authentic
#print axioms MBox.trusted_url_not_sufficient
#print axioms MBox.refresh_identity_does_not_pin_psk
#print axioms MBox.origin_plain_read_breaks_whole_path
#print axioms MBox.client_plain_read_breaks_whole_path
