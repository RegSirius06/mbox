import Wire
namespace MBoxPSK.Wire
set_option maxHeartbeats 1000000

def original_resume_formula (t : RawTrace) : Prop :=
  (∀ (c : Msg) (root : Msg) (ep : Msg) (rk : Msg) (i : Nat), ((At t ⟨"ResumeAuthorized", false, [c, root, ep, rk]⟩ i) → ((∃ (j : Nat), ((At t ⟨"ResumeProofIssued", false, [c, root, ep, rk]⟩ j) ∧ (j < i))) ∨ ((∃ (r : Nat), ((At t ⟨"CarrierControlKeyRevealed", false, [c, root, rk]⟩ r) ∧ (r < i))) ∨ ((∃ (r : Nat), ((At t ⟨"RevealPSK", false, [c]⟩ r) ∧ (r < i))) ∨ (∃ (pk : Msg) (ident : Msg) (p : Nat) (r : Nat), ((At t ⟨"Profile", false, [c, pk, ident]⟩ p) ∧ ((At t ⟨"RevealStatic", false, [pk]⟩ r) ∧ (r < i)))))))))

-- Four original alternatives, in their original order.
theorem original_resume_authorization {t stock available allocated}
    (run : Exec t stock available allocated) : original_resume_formula t := by
  unfold original_resume_formula
  intro c root ep rk i h
  have stronger := resume_indexed run (show At t (authorized c root ep rk) i from h)
  rcases stronger with good | leak
  · exact Or.inl good
  · exact Or.inr (Or.inr (Or.inl leak))

#print axioms MBoxPSK.Wire.original_resume_authorization
end MBoxPSK.Wire
