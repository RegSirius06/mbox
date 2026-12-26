import Message

namespace MBoxPSK

/- The predicate sees messages modulo Eqv. A ciphertext stores its plaintext
   marker in one branch and the predicate bit in the other. Decryption reads
   only the first branch, so even an arbitrary key preserves clear messages. -/
noncomputable section
open Classical

variable (F : Msg → Msg → Prop)

private def markU (op : UOp) (u : Bits) : Bits := (apU op (u, bz)).1

private def markB (op : BOp) (x y : Msg) (u v : Bits) : Bits :=
  match op with
  | .senc => bpair u (if F x y then bo else bz)
  | .sdec => bfst u
  | _ => (apB op (u, bz) (v, bz)).1

private def markRaw : Term Nat → Bits
  | .unary op x => markU op (markRaw x)
  | .binary op x y => markB F op (q x) (q y) (markRaw x) (markRaw y)
  | _ => bz

private theorem mark_sound {a b : Term Nat} (h : Eqv a b) :
    markRaw F a = markRaw F b := by
  induction h with
  | refl _ => rfl
  | symm _ ih => exact ih.symm
  | trans _ _ ih₁ ih₂ => exact ih₁.trans ih₂
  | unary op _ ih => exact congrArg (markU op) ih
  | binary op hx hy ihx ihy =>
    simp only [markRaw, q_eq.mpr hx, q_eq.mpr hy, ihx, ihy]
  | mult_comm x y => exact bmul_comm (markRaw F x) (markRaw F y)
  | mult_assoc x y z => exact bmul_assoc (markRaw F x) (markRaw F y) (markRaw F z)
  | mult_unit x => exact bmul_unit (markRaw F x)
  | mult_inverse x => exact bmul_inverse (markRaw F x)
  | _ => rfl

def mark (x : Msg) : Bits :=
  Quotient.liftOn x (markRaw F) (fun _ _ h => mark_sound F h)

def Clear (x : Msg) : Prop := mark F x = bz

private theorem mark_un (op : UOp) (x : Msg) :
    mark F (un op x) = markU op (mark F x) :=
  Quotient.inductionOn x (fun _ => rfl)

private theorem mark_bin (op : BOp) (x y : Msg) :
    mark F (bin op x y) = markB F op x y (mark F x) (mark F y) :=
  Quotient.inductionOn₂ x y (fun _ _ => rfl)

theorem clear_atom (n : Nat) : Clear F (atom n) := rfl
theorem clear_lit (s : String) : Clear F (lit s) := rfl
theorem clear_unit : Clear F (q .unit) := rfl
theorem clear_neutral : Clear F (q .neutral) := rfl

theorem clear_un (op : UOp) {x : Msg} (hx : Clear F x) : Clear F (un op x) := by
  unfold Clear at *
  rw [mark_un, hx]
  cases op <;> rfl

theorem clear_pair (x y : Msg) : Clear F (bin .pair x y) ↔ Clear F x ∧ Clear F y := by
  unfold Clear
  rw [mark_bin]
  exact bpair_zero_iff _ _

theorem clear_senc (x y : Msg) : Clear F (bin .senc x y) ↔ Clear F x ∧ ¬ F x y := by
  unfold Clear
  have h : bo ≠ bz := not_good_secret
  by_cases e : F x y <;> simp [mark_bin, markB, e, h]

theorem clear_hash (x : Msg) : Clear F (un .hash x) := by
  unfold Clear
  rw [mark_un]
  rfl

theorem clear_mac (x y : Msg) : Clear F (bin .mac x y) := by
  unfold Clear
  rw [mark_bin]
  rfl

theorem clear_exp (x y : Msg) : Clear F (bin .exp x y) ↔ Clear F x := by
  unfold Clear
  rw [mark_bin]
  rfl

theorem clear_bin (op : BOp) {x y : Msg} (hx : Clear F x) (hy : Clear F y)
    (ok : op = .senc → ¬ F x y) : Clear F (bin op x y) := by
  unfold Clear at *
  rw [mark_bin, hx, hy]
  cases op with
  | senc => simp [markB, ok rfl]
  | pair | mix | expand => exact (bpair_zero_iff bz bz).mpr ⟨rfl, rfl⟩
  | _ => rfl

end
end MBoxPSK
