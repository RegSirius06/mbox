import Invariant

namespace MBoxPSK

/- Equality of messages is precisely the original equational theory.
   No injectivity or disjointness axioms are added to that theory. -/
def messageSetoid : Setoid (Term Nat) where
  r := Eqv
  iseqv := ⟨Eqv.refl, Eqv.symm, Eqv.trans⟩

abbrev Msg := Quotient messageSetoid

def q (t : Term Nat) : Msg := Quotient.mk messageSetoid t

theorem q_eq {a b : Term Nat} : q a = q b ↔ Eqv a b :=
  ⟨Quotient.exact (s := messageSetoid), Quotient.sound (s := messageSetoid)⟩

def bin (op : BOp) (x y : Msg) : Msg :=
  Quotient.liftOn₂ x y (fun a b => q (.binary op a b))
    (fun _ _ _ _ ha hb => q_eq.mpr (.binary op ha hb))

def un (op : UOp) (x : Msg) : Msg :=
  Quotient.liftOn x (fun a => q (.unary op a))
    (fun _ _ ha => q_eq.mpr (.unary op ha))

def atom (n : Nat) : Msg := q (.name n)
def lit (s : String) : Msg := q (.pub s)

def val (p c : Nat) (x : Msg) : Value :=
  Quotient.liftOn x (eval (color p c)) (fun _ _ h => equations_sound _ h)

theorem val_bin (p c : Nat) (op : BOp) (x y : Msg) :
    val p c (bin op x y) = apB op (val p c x) (val p c y) :=
  Quotient.inductionOn₂ x y (fun _ _ => rfl)

theorem val_un (p c : Nat) (op : UOp) (x : Msg) :
    val p c (un op x) = apU op (val p c x) :=
  Quotient.inductionOn x (fun _ => rfl)

theorem pair_inj {a b c d : Msg} (h : bin .pair a b = bin .pair c d) :
    a = c ∧ b = d := by
  have fst (x y : Msg) : un .fst (bin .pair x y) = x :=
    Quotient.inductionOn₂ x y (fun u v => q_eq.mpr (.fst_pair u v))
  have snd (x y : Msg) : un .snd (bin .pair x y) = y :=
    Quotient.inductionOn₂ x y (fun u v => q_eq.mpr (.snd_pair u v))
  exact ⟨by simpa only [fst] using congrArg (un .fst) h,
         by simpa only [snd] using congrArg (un .snd) h⟩

theorem atom_inj {m n : Nat} (h : atom m = atom n) : m = n := by
  apply Classical.byContradiction
  intro hn
  have he := congrArg (val m n) h
  change color m n m = color m n n at he
  rw [color_psk hn] at he
  exact not_good_secret (he.symm ▸ (color_other_good (p := m) (c := n) (Ne.symm hn)))

theorem atom_ne_pair (n : Nat) (x y : Msg) : atom n ≠ bin .pair x y := by
  intro h
  have eq := congrArg (val n n) h
  rw [val_bin] at eq
  have he := congrFun (congrArg Prod.fst eq) []
  change (color n n n).1 [] = bpair (val n n x).1 (val n n y).1 [] at he
  simp [color, bo, bpair] at he

/- A free MAC constructor can carry an arbitrary observation of its two
   argument classes. Congruence is the only rule touching a MAC head.
   All equations for the other operators remain valid for every observer. -/
private def observe (f : Msg → Msg → Value) : Term Nat → Value
  | .unary op t => apU op (observe f t)
  | .binary op x y =>
    if op = .mac then f (q x) (q y) else apB op (observe f x) (observe f y)
  | _ => zero

private theorem observe_sound (f : Msg → Msg → Value) {a b : Term Nat} (h : Eqv a b) :
    observe f a = observe f b := by
  induction h with
  | binary op h₁ h₂ ih₁ ih₂ =>
    simp only [observe, q_eq.mpr h₁, q_eq.mpr h₂, ih₁, ih₂]
  | mult_comm x y => exact vmul_comm (observe f x) (observe f y)
  | mult_assoc x y z => exact vmul_assoc (observe f x) (observe f y) (observe f z)
  | mult_unit x => exact vmul_unit (observe f x)
  | mult_inverse x => exact vmul_inverse (observe f x)
  | _ => simp_all [observe, apU, apB]

theorem mac_inj {a b c d : Msg} (h : bin .mac a b = bin .mac c d) :
    a = c ∧ b = d := by
  classical
  let f := fun x y : Msg => if a = x ∧ b = y then secret else zero
  let obs : Msg → Value := Quotient.lift (observe f) (fun _ _ he => observe_sound f he)
  have readMac (x y : Msg) : obs (bin .mac x y) = f x y :=
    Quotient.inductionOn₂ x y (fun _ _ => rfl)
  have he := congrArg obs h
  rw [readMac, readMac] at he
  apply Classical.byContradiction
  intro hn
  have bad : secret = zero := by simpa [f, hn] using he
  exact not_good_secret (bad.symm ▸ good_zero)

end MBoxPSK
