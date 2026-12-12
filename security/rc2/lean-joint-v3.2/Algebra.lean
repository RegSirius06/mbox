import Lean

/-! A deliberately coarse algebra for proving PSK/KDF non-deducibility.
    Equality of original messages implies equality of their interpretations;
    the converse is NOT required or asserted.  The adversary can decrypt
    any ciphertext in this abstraction, even without its encryption key.
    Hash and MAC outputs carry no marker. No assumption of secrecy is made
    about a key, a ciphertext, a received identifier, or an adversary input. -/
namespace MBoxPSK

abbrev Bits := List Bool → Bool
abbrev Value := Bits × Bits

def bz : Bits := fun _ => false
def bo : Bits := fun _ => true
def zero : Value := (bz,bz)
def secret : Value := (bo,bz)
def owner : Value := (bz,bo)
def Good (x : Value) : Prop := x.1 = bz

def bpair (x y : Bits) : Bits := fun p =>
  match p with
  | [] => false
  | false :: ps => x ps
  | true :: ps => y ps

def bfst (x : Bits) : Bits := fun p => x (false :: p)
def bsnd (x : Bits) : Bits := fun p => x (true :: p)
def bxor : Bool → Bool → Bool
  | false,b => b
  | true,b => !b

def bmul (x y : Bits) : Bits := fun p => bxor (x p) (y p)
def vpair (x y : Value) : Value := (bpair x.1 y.1,bpair x.2 y.2)
def vfst (x : Value) : Value := (bfst x.1,bfst x.2)
def vsnd (x : Value) : Value := (bsnd x.1,bsnd x.2)
def vmul (x y : Value) : Value := (bmul x.1 y.1,bmul x.2 y.2)

@[simp] theorem good_zero : Good zero := rfl

theorem not_good_secret : ¬ Good secret := by
  intro h
  have h' := congrFun h []
  change true = false at h'
  cases h'

@[simp] theorem bpair_zero_iff (x y : Bits) : bpair x y = bz ↔ x = bz ∧ y = bz := by
  constructor
  · intro h
    constructor
    · funext p
      have hp := congrFun h (false :: p)
      simpa [bpair,bz] using hp
    · funext p
      have hp := congrFun h (true :: p)
      simpa [bpair,bz] using hp
  · rintro ⟨rfl,rfl⟩
    funext p
    cases p with
    | nil => rfl
    | cons a ps => cases a <;> rfl

@[simp] theorem pair_good (x y : Value) : Good (vpair x y) ↔ Good x ∧ Good y := by
  exact bpair_zero_iff x.1 y.1

@[simp] theorem first_pair (x y : Value) : vfst (vpair x y) = x := by
  cases x
  rfl
@[simp] theorem second_pair (x y : Value) : vsnd (vpair x y) = y := by
  cases y
  rfl

theorem bmul_comm (x y : Bits) : bmul x y = bmul y x := by
  funext p
  change bxor (x p) (y p) = bxor (y p) (x p)
  cases x p <;> cases y p <;> rfl

theorem bmul_assoc (x y z : Bits) : bmul (bmul x y) z = bmul x (bmul y z) := by
  funext p
  change bxor (bxor (x p) (y p)) (z p) = bxor (x p) (bxor (y p) (z p))
  cases x p <;> cases y p <;> cases z p <;> rfl

@[simp] theorem bmul_unit (x : Bits) : bmul x bz = x := by
  funext p
  change bxor (x p) false = x p
  cases x p <;> rfl

@[simp] theorem bmul_inverse (x : Bits) : bmul x x = bz := by
  funext p
  change bxor (x p) (x p) = false
  cases x p <;> rfl

theorem vmul_comm (x y : Value) : vmul x y = vmul y x := by
  exact Prod.ext (bmul_comm x.1 y.1) (bmul_comm x.2 y.2)

theorem vmul_assoc (x y z : Value) : vmul (vmul x y) z = vmul x (vmul y z) := by
  exact Prod.ext (bmul_assoc x.1 y.1 z.1) (bmul_assoc x.2 y.2 z.2)

@[simp] theorem vmul_unit (x : Value) : vmul x zero = x := by
  exact Prod.ext (bmul_unit x.1) (bmul_unit x.2)

@[simp] theorem vmul_inverse (x : Value) : vmul x x = zero := by
  exact Prod.ext (bmul_inverse x.1) (bmul_inverse x.2)

inductive UOp where
  | hash | fst | snd | inv
  deriving DecidableEq, Repr
inductive BOp where
  | pair | senc | sdec | exp | mult | mix | pskhash | expand | mac
  deriving DecidableEq, Repr

def apU : UOp → Value → Value
  | .hash,_ => zero
  | .fst,x => vfst x
  | .snd,x => vsnd x
  | .inv,x => x

def apB : BOp → Value → Value → Value
  | .pair,x,y => vpair x y
  | .senc,x,_ => x
  | .sdec,x,_ => x
  | .exp,x,_ => x
  | .mult,x,y => vmul x y
  | .mix,x,y => vpair x y
  | .pskhash,_,_ => zero
  | .expand,x,y => vpair x y
  | .mac,_,_ => zero

theorem good_unary (op : UOp) {x : Value} (h : Good x) : Good (apU op x) := by
  cases op with
  | hash => exact good_zero
  | fst =>
    change bfst x.1 = bz
    change x.1 = bz at h
    rw [h] <;> rfl
  | snd =>
    change bsnd x.1 = bz
    change x.1 = bz at h
    rw [h] <;> rfl
  | inv => exact h

theorem good_binary (op : BOp) {x y : Value} (hx : Good x) (hy : Good y) :
    Good (apB op x y) := by
  cases op with
  | pair => exact (pair_good x y).mpr ⟨hx,hy⟩
  | senc => exact hx
  | sdec => exact hx
  | exp => exact hx
  | mult =>
    change bmul x.1 y.1 = bz
    change x.1 = bz at hx
    change y.1 = bz at hy
    rw [hx,hy] <;> rfl
  | mix => exact (pair_good x y).mpr ⟨hx,hy⟩
  | pskhash => exact good_zero
  | expand => exact (pair_good x y).mpr ⟨hx,hy⟩
  | mac => exact good_zero

inductive Term (A : Type) where
  | name (a : A)
  | pub (s : String)
  | unit
  | neutral
  | unary (op : UOp) (x : Term A)
  | binary (op : BOp) (x y : Term A)
  deriving Repr, DecidableEq

def eval {A : Type} (rho : A → Value) : Term A → Value
  | .name a => rho a
  | .pub _ => zero
  | .unit => zero
  | .neutral => zero
  | .unary op x => apU op (eval rho x)
  | .binary op x y => apB op (eval rho x) (eval rho y)

def subst {A B : Type} (sigma : A → Term B) : Term A → Term B
  | .name a => sigma a
  | .pub s => .pub s
  | .unit => .unit
  | .neutral => .neutral
  | .unary op x => .unary op (subst sigma x)
  | .binary op x y => .binary op (subst sigma x) (subst sigma y)

theorem eval_subst {A B : Type} (rho : B → Value) (sigma : A → Term B) (t : Term A) :
    eval rho (subst sigma t) = eval (fun a => eval rho (sigma a)) t := by
  induction t <;> simp only [subst, eval, *]

/-! The congruence generated by the pairing, symmetric-encryption and
    Diffie-Hellman equations listed in the Tamarin manual. Hash/mix/expand/
    pskhash/mac have no equations. Additional group identities are included
    explicitly, though they already follow from the group axioms. -/
inductive Eqv {A : Type} : Term A → Term A → Prop where
  | refl (a : Term A) : Eqv a a
  | symm {a b} : Eqv a b → Eqv b a
  | trans {a b c} : Eqv a b → Eqv b c → Eqv a c
  | unary (op : UOp) {a b} : Eqv a b → Eqv (.unary op a) (.unary op b)
  | binary (op : BOp) {a b c d} : Eqv a b → Eqv c d → Eqv (.binary op a c) (.binary op b d)
  | fst_pair (x y : Term A) : Eqv (.unary .fst (.binary .pair x y)) x
  | snd_pair (x y : Term A) : Eqv (.unary .snd (.binary .pair x y)) y
  | dec_enc (m k : Term A) : Eqv (.binary .sdec (.binary .senc m k) k) m
  | exp_exp (x y z : Term A) : Eqv (.binary .exp (.binary .exp x y) z) (.binary .exp x (.binary .mult y z))
  | exp_unit (x : Term A) : Eqv (.binary .exp x .unit) x
  | mult_comm (x y : Term A) : Eqv (.binary .mult x y) (.binary .mult y x)
  | mult_assoc (x y z : Term A) : Eqv (.binary .mult (.binary .mult x y) z) (.binary .mult x (.binary .mult y z))
  | mult_unit (x : Term A) : Eqv (.binary .mult x .unit) x
  | mult_inverse (x : Term A) : Eqv (.binary .mult x (.unary .inv x)) .unit
  | neutral_exp (x : Term A) : Eqv (.binary .exp .neutral x) .neutral
  | inv_inv (x : Term A) : Eqv (.unary .inv (.unary .inv x)) x
  | inv_mult (x y : Term A) : Eqv (.unary .inv (.binary .mult x y)) (.binary .mult (.unary .inv x) (.unary .inv y))
  | inv_unit : Eqv (.unary .inv .unit) .unit

theorem equations_sound {A : Type} (rho : A → Value) {a b : Term A} (h : Eqv a b) :
    eval rho a = eval rho b := by
  induction h with
  | mult_comm x y => exact vmul_comm (eval rho x) (eval rho y)
  | mult_assoc x y z => exact vmul_assoc (eval rho x) (eval rho y) (eval rho z)
  | mult_unit x => exact vmul_unit (eval rho x)
  | mult_inverse x => exact vmul_inverse (eval rho x)
  | _ => simp_all [eval, apU, apB]

-- Distinguish the protected PSK from every other fresh name, and separately
-- identify its client (public, hence not marked as secret).
def color (p c n : Nat) : Value :=
  (if n = p then bo else bz, if n = c then bo else bz)

theorem color_other_good {p c n : Nat} (h : n ≠ p) : Good (color p c n) := by
  simp [Good,color,h]

theorem color_psk {p c : Nat} (h : p ≠ c) : color p c p = secret := by
  simp [color,secret,h]

theorem color_client {p c : Nat} (h : p ≠ c) : color p c c = owner := by
  simp [color,owner,Ne.symm h]

theorem color_other_not_owner {p c n : Nat} (h : n ≠ c) : color p c n ≠ owner := by
  intro he
  have hp := congrArg Prod.snd he
  have hq := congrFun hp []
  simp [color,owner,h,bz,bo] at hq

end MBoxPSK
