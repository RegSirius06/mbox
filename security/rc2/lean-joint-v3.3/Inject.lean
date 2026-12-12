import Message

namespace MBoxPSK

/-! Constructor discrimination in the *existing* quotient. The algebra below
admits an arbitrary test of a constructor and its actual argument classes.
Encryption stores the test alongside the plaintext observation, so sdec/senc
remains sound. The exponent action adds parity on the marked component and
fixes the neutral element. Only soundness, never faithfulness, is used. -/
private inductive Mark where
  | name (n : Nat)
  | pub (s : String)
  | hash (x : Msg)
  | app (op : BOp) (x y : Msg)

private def power (x y : Value) : Value :=
  if x.2 [] then (bmul x.1 y.1, x.2) else x

private theorem power_mul (x y z : Value) :
    power (power x y) z = power x (vmul y z) := by
  cases h : x.2 [] <;> simp [power, h, vmul, bmul_assoc]

private theorem power_unit (x : Value) : power x zero = x := by
  cases h : x.2 [] <;> simp [power, zero, h]

private def combine (f : Mark → Value) (op : BOp) (a b : Msg) (x y : Value) : Value :=
  match op with
  | .pair => vpair x y
  | .sdec => vfst x
  | .mult => vmul x y
  | .exp => power x y
  | _ => vpair x (f (.app op a b))

private def probe (f : Mark → Value) : Term Nat → Value
  | .name n => f (.name n)
  | .pub s => f (.pub s)
  | .unary op t =>
      if op = .hash then f (.hash (q t)) else apU op (probe f t)
  | .binary op x y => combine f op (q x) (q y) (probe f x) (probe f y)
  | _ => zero

private theorem sound (f : Mark → Value) {a b : Term Nat} (h : Eqv a b) :
    probe f a = probe f b := by
  induction h with
  | unary op h ih => simp only [probe, q_eq.mpr h, ih]
  | binary op hx hy ix iy => simp only [probe, q_eq.mpr hx, q_eq.mpr hy, ix, iy]
  | exp_exp x y z => exact power_mul (probe f x) (probe f y) (probe f z)
  | exp_unit x => exact power_unit (probe f x)
  | neutral_exp x => rfl
  | mult_comm x y => exact vmul_comm (probe f x) (probe f y)
  | mult_assoc x y z => exact vmul_assoc (probe f x) (probe f y) (probe f z)
  | mult_unit x => exact vmul_unit (probe f x)
  | mult_inverse x => exact vmul_inverse (probe f x)
  | _ => simp_all [probe, combine, apU]

private def read (f : Mark → Value) : Msg → Value :=
  Quotient.lift (probe f) (fun _ _ h => sound f h)

private theorem read_bin (f : Mark → Value) (op : BOp) (x y : Msg) :
    read f (bin op x y) = combine f op x y (read f x) (read f y) :=
  Quotient.inductionOn₂ x y (fun _ _ => rfl)

private theorem read_hash (f : Mark → Value) (x : Msg) :
    read f (un .hash x) = f (.hash x) :=
  Quotient.inductionOn x (fun _ => rfl)

private theorem separate {a b : Mark} (h : ∀ f : Mark → Value, f a = f b) : a = b := by
  classical
  apply Classical.byContradiction
  intro hn
  have bad : secret = zero := by
    simpa [hn] using h (fun u => if a = u then secret else zero)
  exact not_good_secret (bad.symm ▸ good_zero)

theorem mix_inj {a b c d : Msg} (h : bin .mix a b = bin .mix c d) :
    a = c ∧ b = d := by
  suffices Mark.app .mix a b = Mark.app .mix c d by simpa using this
  apply separate
  intro f
  simpa only [read_bin, combine, second_pair] using congrArg vsnd (congrArg (read f) h)

theorem expand_inj {a b c d : Msg} (h : bin .expand a b = bin .expand c d) :
    a = c ∧ b = d := by
  suffices Mark.app .expand a b = Mark.app .expand c d by simpa using this
  apply separate
  intro f
  simpa only [read_bin, combine, second_pair] using congrArg vsnd (congrArg (read f) h)

theorem senc_inj {a b c d : Msg} (h : bin .senc a b = bin .senc c d) :
    a = c ∧ b = d := by
  suffices Mark.app .senc a b = Mark.app .senc c d by simpa using this
  apply separate
  intro f
  simpa only [read_bin, combine, second_pair] using congrArg vsnd (congrArg (read f) h)

theorem hash_inj {a b : Msg} (h : un .hash a = un .hash b) : a = b := by
  apply Mark.hash.inj
  apply separate
  intro f
  simpa only [read_hash] using congrArg (read f) h

theorem lit_inj {a b : String} (h : lit a = lit b) : a = b :=
  Mark.pub.inj (separate (fun f => congrArg (read f) h))

theorem g_atom_inj {x y : Nat}
    (h : bin .exp (lit "g") (atom x) = bin .exp (lit "g") (atom y)) : x = y := by
  let f : Mark → Value := fun m => match m with
    | .name n => if n = x then secret else zero
    | _ => owner
  have he := congrArg (read f) h
  rw [read_bin, read_bin] at he
  change power owner (if x = x then secret else zero) =
    power owner (if y = x then secret else zero) at he
  apply Classical.byContradiction
  intro hn
  simp only [if_pos rfl, if_neg (Ne.symm hn)] at he
  have bad : true = false := congrFun (congrArg Prod.fst he) []
  cases bad

theorem atom_ne_lit (n : Nat) (s : String) : atom n ≠ lit s := by
  intro h
  have eq : Mark.name n = Mark.pub s := separate (fun f => congrArg (read f) h)
  cases eq

theorem lit_ne_hash (s : String) (a : Msg) : lit s ≠ un .hash a := by
  intro h
  have eq : Mark.pub s = Mark.hash a := by
    apply separate
    intro f
    exact (congrArg (read f) h).trans (read_hash f a)
  cases eq

theorem mac_ne_expand (a b c d : Msg) : bin .mac a b ≠ bin .expand c d := by
  intro h
  have eq : Mark.app .mac a b = Mark.app .expand c d := by
    apply separate
    intro f
    simpa only [read_bin, combine, second_pair] using congrArg vsnd (congrArg (read f) h)
  cases eq

private theorem app_ne_lit {op : BOp} (a b : Msg) (s : String)
    (h : op ≠ .sdec) (g : op ≠ .exp) (m : op ≠ .mult) : bin op a b ≠ lit s := by
  intro eq
  have he := congrArg (read (fun _ => secret)) eq
  rw [read_bin] at he
  have bad := congrFun (congrArg Prod.fst he) []
  cases op <;> first | contradiction | exact Bool.false_ne_true bad

theorem pair_ne_lit (a b : Msg) (s : String) : bin .pair a b ≠ lit s :=
  app_ne_lit a b s (by decide) (by decide) (by decide)

theorem mix_ne_lit (a b : Msg) (s : String) : bin .mix a b ≠ lit s :=
  app_ne_lit a b s (by decide) (by decide) (by decide)

theorem expand_ne_lit (a b : Msg) (s : String) : bin .expand a b ≠ lit s :=
  app_ne_lit a b s (by decide) (by decide) (by decide)

end MBoxPSK
