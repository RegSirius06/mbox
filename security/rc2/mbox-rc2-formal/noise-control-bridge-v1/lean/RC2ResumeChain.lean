import Lean

/-!
  Logical composition of the *same* 14-rule symbolic contract.
  The event predicates below are parameters, not defined as True.
  The proof consumes explicit propositions corresponding to the nine
  Tamarin lemmas (five existing, four new). The runner checks their logs.
  Nat models trace positions; term equality is interpreted in the symbolic
  theory. This file is not a trace-refinement proof of Go or Noise.
-/
namespace MBoxRC2ResumeChain

structure Events (A : Type) where
  post : A
  up : A
  serverBind : A → A → A → A → Nat → Prop
  clientBind : A → A → A → A → Nat → Prop
  resumeIssued : A → A → A → A → Nat → Prop
  authorized : A → A → A → A → Nat → Prop
  candidate : A → A → A → A → A → A → A → Nat → Prop
  completed : A → A → A → A → A → A → Nat → Prop
  frame : A → A → A → A → A → Nat → Prop
  activated : A → A → A → A → A → A → A → A → Nat → Prop
  httpIssued : A → A → A → A → A → A → A → A → Nat → Prop
  httpAccepted : A → A → A → A → A → A → A → A → Nat → Prop
  rootReveal : A → A → A → Nat → Prop
  upReveal : A → A → A → Nat → Prop
  controlReveal : A → A → A → Nat → Prop

structure Contract {A : Type} (t : Events A) : Prop where
  -- resume_origin_or_root_reveal
  resumeOrigin : ∀ c root ep rk i, t.authorized c root ep rk i →
    (∃ j, t.resumeIssued c root ep rk j ∧ j < i) ∨
    (∃ r, t.rootReveal c root rk r ∧ r < i)
  -- activation_has_bound_root_and_authorization
  activationChain : ∀ c root ep rk sid ck uk n i,
    t.activated c root ep rk sid ck uk n i →
    ∃ aptcp b a j, t.serverBind c root aptcp rk b ∧
      t.authorized c root ep rk a ∧ t.candidate c root ep rk sid ck uk j ∧
      b < a ∧ a < j ∧ j < i
  -- activation_frame_origin_or_up_reveal
  frameOrigin : ∀ c root ep rk sid ck uk n i,
    t.activated c root ep rk sid ck uk n i →
    (∃ j, t.frame c root sid uk n j ∧ j < i) ∨
    (∃ r, t.upReveal c sid uk r ∧ r < i)
  -- activation_http_origin_or_control_reveal
  httpOrigin : ∀ c sid ck method purpose max seq ack i,
    t.httpAccepted c sid ck method purpose max seq ack i →
    (∃ j, t.httpIssued c sid ck method purpose max seq ack j ∧ j < i) ∨
    (∃ r, t.controlReveal c sid ck r ∧ r < i)
  -- frame_open_requires_matching_client_completion
  frameComplete : ∀ c root sid uk n i, t.frame c root sid uk n i →
    ∃ ep ck j, t.completed c root ep sid ck uk j ∧ j < i
  -- resume_issued_after_matching_bind_or_reveal
  issueBind : ∀ c root ep rk i, t.resumeIssued c root ep rk i →
    (∃ aptcp b k, t.serverBind c root aptcp rk b ∧
      t.clientBind c root aptcp rk k ∧ b < k ∧ k < i) ∨
    (∃ r, t.rootReveal c root rk r ∧ r < i)
  -- resume_completion_has_candidate
  completeCandidate : ∀ c root ep sid ck uk i,
    t.completed c root ep sid ck uk i →
    ∃ rk j, t.candidate c root ep rk sid ck uk j ∧ j < i
  -- candidate_sid_agreement
  candidateAgreement : ∀ c root sid uk ep1 rk1 ck1 ep2 rk2 ck2 i j,
    t.candidate c root ep1 rk1 sid ck1 uk i →
    t.candidate c root ep2 rk2 sid ck2 uk j →
    ep1 = ep2 ∧ rk1 = rk2 ∧ ck1 = ck2 ∧ i = j
  -- activation_emits_authenticated_up
  activationHTTP : ∀ c root ep rk sid ck uk n i,
    t.activated c root ep rk sid ck uk n i →
    ∃ max seq ack, t.httpAccepted c sid ck t.post t.up max seq ack i

/-- Exact, non-injective agreement at first promotion, with a matching bound
    root, authorized attempt, candidate, new carrier keys, and authenticated UP.
    No extra assumption about the ordering of HTTP signing and OPEN issuance. -/
theorem honest_activation_exact_chain {A : Type} {t : Events A}
    (h : Contract t) {c root ep rk sid ck uk n : A} {i : Nat}
    (act : t.activated c root ep rk sid ck uk n i)
    (noRoot : ¬ ∃ r, t.rootReveal c root rk r ∧ r < i)
    (noUP : ¬ ∃ r, t.upReveal c sid uk r ∧ r < i)
    (noControl : ¬ ∃ r, t.controlReveal c sid ck r ∧ r < i) :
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
      f < i ∧ tag < i := by
  obtain ⟨aptcp0, b0, a, reg, hb0, ha, hreg, hba, har, hri⟩ :=
    h.activationChain c root ep rk sid ck uk n i act
  have ha_i : a < i := Nat.lt_trans har hri
  have hIssue : ∃ p, t.resumeIssued c root ep rk p ∧ p < a := by
    rcases h.resumeOrigin c root ep rk a ha with good | ⟨r, hr, hra⟩
    · exact good
    · exact False.elim (noRoot ⟨r, hr, Nat.lt_trans hra ha_i⟩)
  obtain ⟨p, hp, hpa⟩ := hIssue
  have hBind : ∃ aptcp b cb, t.serverBind c root aptcp rk b ∧
      t.clientBind c root aptcp rk cb ∧ b < cb ∧ cb < p := by
    rcases h.issueBind c root ep rk p hp with good | ⟨r, hr, hrp⟩
    · exact good
    · exact False.elim (noRoot ⟨r, hr, Nat.lt_trans hrp (Nat.lt_trans hpa ha_i)⟩)
  obtain ⟨aptcp, b, cb, hb, hcb, hbc, hcp⟩ := hBind
  have hFrame : ∃ f, t.frame c root sid uk n f ∧ f < i := by
    rcases h.frameOrigin c root ep rk sid ck uk n i act with good | bad
    · exact good
    · exact False.elim (noUP bad)
  obtain ⟨f, hf, hfi⟩ := hFrame
  obtain ⟨ep2, ck2, comp, hcomp, hcf⟩ := h.frameComplete c root sid uk n f hf
  obtain ⟨rk2, reg2, hreg2, hr2c⟩ := h.completeCandidate c root ep2 sid ck2 uk comp hcomp
  obtain ⟨he, hk, hc, ht⟩ :=
    h.candidateAgreement c root sid uk ep2 rk2 ck2 ep rk ck reg2 reg hreg2 hreg
  subst ep2
  subst rk2
  subst ck2
  subst reg2
  obtain ⟨max, seq, ack, haccept⟩ := h.activationHTTP c root ep rk sid ck uk n i act
  have hTag : ∃ tag, t.httpIssued c sid ck t.post t.up max seq ack tag ∧ tag < i := by
    rcases h.httpOrigin c sid ck t.post t.up max seq ack i haccept with good | bad
    · exact good
    · exact False.elim (noControl bad)
  obtain ⟨tag, htag, hti⟩ := hTag
  exact ⟨aptcp, b, cb, p, a, reg, comp, f, max, seq, ack, tag,
    hb, hcb, hp, ha, hreg, hcomp, hf, htag, haccept,
    hbc, hcp, hpa, har, hr2c, hcf, hfi, hti⟩

#print axioms MBoxRC2ResumeChain.honest_activation_exact_chain

end MBoxRC2ResumeChain
