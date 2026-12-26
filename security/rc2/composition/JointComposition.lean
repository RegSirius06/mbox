import Lean
namespace MBoxJointComposition
structure Events (A : Type) where
  CarrierControlKeyRevealed : A → A → A → Nat → Prop
  ClientAPTBound : A → A → A → A → Nat → Prop
  ClientBindProofIssued : A → A → A → A → Nat → Prop
  ClientNoiseComplete : A → A → A → A → A → A → Nat → Prop
  JointCompleted : A → A → A → A → A → A → A → Nat → Prop
  JointRegistered : A → A → A → A → A → A → A → Nat → Prop
  Profile : A → A → A → Nat → Prop
  ResumeAuthorized : A → A → A → A → Nat → Prop
  ResumeCandidate : A → A → A → A → A → A → A → A → A → A → Nat → Prop
  ResumeProofIssued : A → A → A → A → Nat → Prop
  RevealPSK : A → Nat → Prop
  RevealStatic : A → Nat → Prop
  ServerBindAccepted : A → A → A → A → Nat → Prop
  ServerCandidate : A → A → A → A → A → A → Nat → Prop
  ServerResumeHandshakeComplete : A → A → A → A → A → A → A → A → Nat → Prop

def joint_server_root_chain {A : Type} (E : Events A) : Prop :=
  (∀ (c : A) (root : A) (sid : A) (ep : A) (yp : A) (hf : A) (rk : A) (ck : A) (uk : A) (dk : A) (i : Nat), ((E.ResumeCandidate c root sid ep yp hf rk ck uk dk i) → (∃ (a : A) (rhf : A) (ru : A) (rd : A) (p : Nat) (b : Nat) (h : Nat) (z : Nat), ((E.ServerCandidate c root rhf rk ru rd p) ∧ ((E.ServerBindAccepted c root a rk b) ∧ ((E.ServerResumeHandshakeComplete c root sid ep hf ck uk dk h) ∧ ((E.ResumeAuthorized c root ep rk z) ∧ ((p < b) ∧ ((b < z) ∧ ((h < z) ∧ (z < i)))))))))))

def joint_client_root_chain {A : Type} (E : Events A) : Prop :=
  (∀ (c : A) (root : A) (ep : A) (rk : A) (i : Nat), ((E.ResumeProofIssued c root ep rk i) → (∃ (a : A) (hf : A) (uk : A) (dk : A) (n : Nat) (b : Nat), ((E.ClientNoiseComplete c root hf rk uk dk n) ∧ ((E.ClientAPTBound c root a rk b) ∧ ((n < b) ∧ (b < i)))))))

def joint_registered_output_scope {A : Type} (E : Events A) : Prop :=
  (∀ (c1 : A) (r1 : A) (s1 : A) (h1 : A) (ck1 : A) (uk1 : A) (dk1 : A) (c2 : A) (r2 : A) (s2 : A) (h2 : A) (ck2 : A) (uk2 : A) (dk2 : A) (i : Nat) (j : Nat), (((E.JointRegistered c1 r1 s1 h1 ck1 uk1 dk1 i) ∧ ((E.JointRegistered c2 r2 s2 h2 ck2 uk2 dk2 j) ∧ ((ck1 = ck2) ∨ ((uk1 = uk2) ∨ (dk1 = dk2))))) → ((c1 = c2) ∧ ((r1 = r2) ∧ ((s1 = s2) ∧ ((h1 = h2) ∧ ((ck1 = ck2) ∧ ((uk1 = uk2) ∧ ((dk1 = dk2) ∧ (i = j))))))))))

def joint_matching_bind_has_matching_noise {A : Type} (E : Events A) : Prop :=
  (∀ (c : A) (root : A) (a : A) (rk : A) (i : Nat) (j : Nat), (((E.ServerBindAccepted c root a rk i) ∧ (E.ClientAPTBound c root a rk j)) → (∃ (hf : A) (uk : A) (dk : A) (p : Nat) (q : Nat), ((E.ServerCandidate c root hf rk uk dk p) ∧ ((E.ClientNoiseComplete c root hf rk uk dk q) ∧ ((p < i) ∧ (q < j)))))))

def joint_resume_authorization_origin {A : Type} (E : Events A) : Prop :=
  (∀ (c : A) (root : A) (ep : A) (rk : A) (i : Nat), ((E.ResumeAuthorized c root ep rk i) → ((∃ (j : Nat), ((E.ResumeProofIssued c root ep rk j) ∧ (j < i))) ∨ ((∃ (r : Nat), ((E.CarrierControlKeyRevealed c root rk r) ∧ (r < i))) ∨ ((∃ (r : Nat), ((E.RevealPSK c r) ∧ (r < i))) ∨ (∃ (pk : A) (ident : A) (p : Nat) (r : Nat), ((E.Profile c pk ident p) ∧ ((E.RevealStatic pk r) ∧ (r < i)))))))))

def joint_bind_origin {A : Type} (E : Events A) : Prop :=
  ((∀ (c : A) (root : A) (a : A) (rk : A) (i : Nat), ((E.ServerBindAccepted c root a rk i) → ((∃ (j : Nat), ((E.ClientBindProofIssued c root a rk j) ∧ (j < i))) ∨ ((∃ (r : Nat), ((E.CarrierControlKeyRevealed c root rk r) ∧ (r < i))) ∨ ((∃ (r : Nat), ((E.RevealPSK c r) ∧ (r < i))) ∨ (∃ (pk : A) (ident : A) (p : Nat) (r : Nat), ((E.Profile c pk ident p) ∧ ((E.RevealStatic pk r) ∧ (r < i))))))))) ∧ (∀ (c : A) (root : A) (a : A) (rk : A) (i : Nat), ((E.ClientAPTBound c root a rk i) → ((∃ (j : Nat), ((E.ServerBindAccepted c root a rk j) ∧ (j < i))) ∨ ((∃ (r : Nat), ((E.CarrierControlKeyRevealed c root rk r) ∧ (r < i))) ∨ ((∃ (r : Nat), ((E.RevealPSK c r) ∧ (r < i))) ∨ (∃ (pk : A) (ident : A) (p : Nat) (r : Nat), ((E.Profile c pk ident p) ∧ ((E.RevealStatic pk r) ∧ (r < i))))))))))

def joint_completed_origin_or_credentials {A : Type} (E : Events A) : Prop :=
  (∀ (c : A) (root : A) (sid : A) (hf : A) (ck : A) (uk : A) (dk : A) (i : Nat), ((E.JointCompleted c root sid hf ck uk dk i) → ((∃ (j : Nat), ((E.JointRegistered c root sid hf ck uk dk j) ∧ (j < i))) ∨ ((∃ (r : Nat), ((E.RevealPSK c r) ∧ (r < i))) ∨ (∃ (pk : A) (ident : A) (p : Nat) (r : Nat), ((E.Profile c pk ident p) ∧ ((E.RevealStatic pk r) ∧ (r < i))))))))

def joint_clean_resume_registration_chain {A : Type} (E : Events A) : Prop :=
  (∀ (c : A) (root : A) (sid : A) (ep : A) (yp : A) (hf : A) (rk : A) (ck : A) (uk : A) (dk : A) (i : Nat), (((E.ResumeCandidate c root sid ep yp hf rk ck uk dk i) ∧ ((¬ (∃ (r : Nat), ((E.RevealPSK c r) ∧ (r < i)))) ∧ ((¬ (∃ (pk : A) (ident : A) (p : Nat) (r : Nat), ((E.Profile c pk ident p) ∧ ((E.RevealStatic pk r) ∧ (r < i))))) ∧ (¬ (∃ (r : Nat), ((E.CarrierControlKeyRevealed c root rk r) ∧ (r < i))))))) → (∃ (a : A) (rhf : A) (ru : A) (rd : A) (p : Nat) (q : Nat) (b : Nat) (cb : Nat) (e : Nat) (z : Nat), ((E.ServerCandidate c root rhf rk ru rd p) ∧ ((E.ClientNoiseComplete c root rhf rk ru rd q) ∧ ((E.ServerBindAccepted c root a rk b) ∧ ((E.ClientAPTBound c root a rk cb) ∧ ((E.ResumeProofIssued c root ep rk e) ∧ ((E.ResumeAuthorized c root ep rk z) ∧ ((p < q) ∧ ((q < cb) ∧ ((p < b) ∧ ((b < cb) ∧ ((cb < e) ∧ ((e < z) ∧ (z < i))))))))))))))))

def joint_aux_initial_observation_pairs {A : Type} (E : Events A) : Prop :=
  ((∀ (c : A) (root : A) (hf : A) (rk : A) (uk : A) (dk : A) (p : Nat), ((E.ServerCandidate c root hf rk uk dk p) → (E.JointRegistered c root root hf rk uk dk p))) ∧ (∀ (c : A) (root : A) (hf : A) (rk : A) (uk : A) (dk : A) (q : Nat), ((E.ClientNoiseComplete c root hf rk uk dk q) → (E.JointCompleted c root root hf rk uk dk q))))

-- This is a logical implication between exact event formulas on ONE trace.
-- It does not assert that any of its open cryptographic premises holds.
theorem final_from_contracts {A : Type} (E : Events A)
    (server : joint_server_root_chain E)
    (client : joint_client_root_chain E)
    (scope : joint_registered_output_scope E)
    (matching : joint_matching_bind_has_matching_noise E)
    (auth : joint_resume_authorization_origin E)
    (bindOrigin : joint_bind_origin E)
    (completed : joint_completed_origin_or_credentials E)
    (cooccur : joint_aux_initial_observation_pairs E) :
    joint_clean_resume_registration_chain E := by
  unfold joint_server_root_chain at server
  unfold joint_client_root_chain at client
  unfold joint_registered_output_scope at scope
  unfold joint_matching_bind_has_matching_noise at matching
  unfold joint_resume_authorization_origin at auth
  unfold joint_bind_origin at bindOrigin
  unfold joint_completed_origin_or_credentials at completed
  unfold joint_aux_initial_observation_pairs at cooccur
  unfold joint_clean_resume_registration_chain
  intro c root sid ep yp hf rk ck uk dk i h
  rcases h with ⟨cand, noPSK, noStatic, noRK⟩
  obtain ⟨a0, rhf0, ru0, rd0, p0, b0, h0, z,
    sp0, sb0, sh0, az, hpb0, hbz, hhz, hzi⟩ :=
    server c root sid ep yp hf rk ck uk dk i cand
  have issued : ∃ e, E.ResumeProofIssued c root ep rk e ∧ e < z := by
    rcases auth c root ep rk z az with ok | bad | bad | bad
    · exact ok
    · obtain ⟨r, hr, hrz⟩ := bad
      exact False.elim (noRK ⟨r, hr, Nat.lt_trans hrz hzi⟩)
    · obtain ⟨r, hr, hrz⟩ := bad
      exact False.elim (noPSK ⟨r, hr, Nat.lt_trans hrz hzi⟩)
    · obtain ⟨pk, ident, p, r, hp, hr, hrz⟩ := bad
      exact False.elim (noStatic ⟨pk, ident, p, r, hp, hr, Nat.lt_trans hrz hzi⟩)
  obtain ⟨e, he, hez⟩ := issued
  have hei : e < i := Nat.lt_trans hez hzi
  obtain ⟨a, hf0, uk0, dk0, q0, cb, cq0, hcb, hq0cb, hcbe⟩ :=
    client c root ep rk e he
  have hcbi : cb < i := Nat.lt_trans hcbe hei
  have bound : ∃ b, E.ServerBindAccepted c root a rk b ∧ b < cb := by
    rcases bindOrigin.2 c root a rk cb hcb with ok | bad | bad | bad
    · exact ok
    · obtain ⟨r, hr, hrt⟩ := bad
      exact False.elim (noRK ⟨r, hr, Nat.lt_trans hrt hcbi⟩)
    · obtain ⟨r, hr, hrt⟩ := bad
      exact False.elim (noPSK ⟨r, hr, Nat.lt_trans hrt hcbi⟩)
    · obtain ⟨pk, ident, p, r, hp, hr, hrt⟩ := bad
      exact False.elim (noStatic ⟨pk, ident, p, r, hp, hr, Nat.lt_trans hrt hcbi⟩)
  obtain ⟨b, hb, hbcb⟩ := bound
  obtain ⟨rhf, ru, rd, p, q, sp, cq, hpb, hqcb⟩ :=
    matching c root a rk b cb ⟨hb, hcb⟩
  have hqi : q < i := Nat.lt_trans hqcb hcbi
  have registered : ∃ j, E.JointRegistered c root root rhf rk ru rd j ∧ j < q := by
    rcases completed c root root rhf rk ru rd q
      (cooccur.2 c root rhf rk ru rd q cq) with ok | bad | bad
    · exact ok
    · obtain ⟨r, hr, hrq⟩ := bad
      exact False.elim (noPSK ⟨r, hr, Nat.lt_trans hrq hqi⟩)
    · obtain ⟨pk, ident, p1, r, hp, hr, hrq⟩ := bad
      exact False.elim (noStatic ⟨pk, ident, p1, r, hp, hr, Nat.lt_trans hrq hqi⟩)
  obtain ⟨j, hreg, hjq⟩ := registered
  have hregp := cooccur.1 c root rhf rk ru rd p sp
  obtain ⟨_, _, _, _, _, _, _, hpj⟩ :=
    scope c root root rhf rk ru rd c root root rhf rk ru rd p j
      ⟨hregp, hreg, Or.inl rfl⟩
  have hpq : p < q := by simpa only [hpj] using hjq
  exact ⟨a, rhf, ru, rd, p, q, b, cb, e, z,
    sp, cq, hb, hcb, he, az, hpq, hqcb, hpb, hbcb, hcbe, hez, hzi⟩

#print axioms MBoxJointComposition.final_from_contracts
end MBoxJointComposition
