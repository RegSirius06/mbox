import Wire

/-! A two-colour Diffie–Hellman invariant on v3.2 histories.
For any chosen initiator exponent x and responder exponent y, mark only those
two allocated atoms. A public base has two coordinates u,v, translated by the
parities of x,y in an exponent. A change of coordinates (twist) makes the
combined point g^(x*y) unsafe, while both individual public shares are safe.
The complete vector, including this "bad" bit, has XOR multiplication. Thus
multiplying the public shares is safe too. Soundness only needs a model of E,
not a complete normal form. All adversary operations of v3.2 are retained. -/
namespace MBoxPSK.DH
set_option maxHeartbeats 3200000
set_option maxRecDepth 8192
noncomputable section
open Classical

def Client (t : History) (x : Msg) : Prop :=
  (∃ ρ, Act.fire r04 ρ ∈ t ∧ ρ "~x" = x) ∨ ∃ ρ, Act.fire r12 ρ ∈ t ∧ ρ "~rx" = x

def Server (t : History) (y : Msg) : Prop :=
  (∃ ρ, Act.fire r05 ρ ∈ t ∧ ρ "~y" = y) ∨ ∃ ρ, Act.fire r13 ρ ∈ t ∧ ρ "~ry" = y

private structure Cell where
  l : Bool := false
  r : Bool := false
  bad : Bool := false
  base : Bool := false
  u : Bool := false
  v : Bool := false

private def nilC : Cell := {}

private def mul (a b : Cell) : Cell :=
  ⟨bxor a.l b.l, bxor a.r b.r, bxor a.bad b.bad, bxor a.base b.base,
   bxor a.u b.u, bxor a.v b.v⟩

private def twist (a : Cell) : Cell := { a with bad := bxor a.bad (a.u && a.v) }
private def shift (a b : Cell) : Cell :=
  if a.base then { a with u := bxor a.u b.l, v := bxor a.v b.r } else a
private def pow (a b : Cell) := twist (shift (twist a) b)

private theorem comm (x y : Bool) : bxor x y = bxor y x := by cases x <;> cases y <;> rfl
private theorem assoc (x y z : Bool) : bxor (bxor x y) z = bxor x (bxor y z) := by
  cases x <;> cases y <;> cases z <;> rfl
private theorem cancel (x y : Bool) : bxor (bxor x y) y = x := by cases x <;> cases y <;> rfl
private theorem ident (x : Bool) : bxor x false = x := by cases x <;> rfl
private theorem inverse (x : Bool) : bxor x x = false := by cases x <;> rfl
private theorem twist_twice (a : Cell) : twist (twist a) = a := by
  simp only [twist, cancel]
private theorem shift_add (a b c : Cell) : shift (shift a b) c = shift a (mul b c) := by
  cases h : a.base <;> simp [shift, h, mul, assoc]
private theorem pow_pow (a b c : Cell) : pow (pow a b) c = pow a (mul b c) := by
  simp only [pow, twist_twice, shift_add]
private theorem pow_fixed (a b : Cell) (hl : b.l = false) (hr : b.r = false) : pow a b = a := by
  have shift_id (z : Cell) : shift z b = z := by simp [shift, hl, hr, ident]
  simp only [pow, shift_id, twist_twice]

private abbrev Vec := List Bool → Cell
private def empty : Vec := fun _ => nilC
private def branch (a b : Vec) : Vec
  | [] => nilC
  | false :: ps => a ps
  | true :: ps => b ps

private def unary : UOp → Vec → Vec
  | .hash,_ => empty
  | .inv,a => a
  | .fst,a => fun ps => a (false :: ps)
  | .snd,a => fun ps => a (true :: ps)

-- Encryption exposes the whole plaintext. We forget only data that the
-- deduction system does not need to be able to recover by an equation.
private def binary : BOp → Vec → Vec → Vec
  | .pair,a,b | .mix,a,b | .expand,a,b => branch a b
  | .senc,a,_ | .sdec,a,_ => a
  | .exp,a,b => fun ps => pow (a ps) (b ps)
  | .mult,a,b => fun ps => mul (a ps) (b ps)
  | .mac,_,_ | .pskhash,_,_ => empty

variable (x y : Msg)
private def paint : Term Nat → Vec
  | .name n => fun _ => { l := decide (atom n = x), r := decide (atom n = y) }
  | .pub _ => fun _ => { base := true }
  | .unit | .neutral => empty
  | .unary op a => unary op (paint a)
  | .binary op a b => binary op (paint a) (paint b)

private theorem sound {a b : Term Nat} (h : Eqv a b) : paint x y a = paint x y b := by
  induction h with
  | refl _ => rfl
  | symm _ ih => exact ih.symm
  | trans _ _ i j => exact i.trans j
  | unary op _ i => exact congrArg (unary op) i
  | binary op _ _ i j => simp only [paint, i, j]
  | exp_exp a b c => funext p; exact pow_pow (paint x y a p) (paint x y b p) (paint x y c p)
  | exp_unit a => funext p; exact pow_fixed (paint x y a p) nilC rfl rfl
  | mult_comm a b =>
    funext p
    change mul (paint x y a p) (paint x y b p) = mul (paint x y b p) (paint x y a p)
    simp only [mul,comm]
  | mult_assoc a b c => funext p; simp only [paint, binary, mul, assoc]
  | mult_unit a => funext p; simp only [paint, binary, mul, empty, nilC, ident]
  | mult_inverse a => funext p; simp only [paint, binary, unary, mul, empty, nilC, inverse]
  | _ => rfl

private def value (m : Msg) : Vec :=
  Quotient.liftOn m (paint x y) (fun _ _ h => sound x y h)
private theorem vbin (op : BOp) (a b : Msg) :
    value x y (bin op a b) = binary op (value x y a) (value x y b) :=
  Quotient.inductionOn₂ a b (fun _ _ => rfl)
private theorem vun (op : UOp) (a : Msg) :
    value x y (un op a) = unary op (value x y a) :=
  Quotient.inductionOn a (fun _ => rfl)

private def Clean (a : Cell) : Prop := a.l = false ∧ a.r = false ∧ a.bad = false
private def Safe (m : Msg) : Prop := ∀ p, Clean (value x y m p)

private theorem safe_zero : Clean nilC := ⟨rfl,rfl,rfl⟩
private theorem safe_lit (s : String) : Safe x y (lit s) := fun _ => ⟨rfl,rfl,rfl⟩
private theorem safe_atom {m : Msg} (ha : IsAtom m) (hx : m ≠ x) (hy : m ≠ y) : Safe x y m := by
  obtain ⟨n,rfl⟩ := ha
  intro p
  change decide (atom n = x) = false ∧ decide (atom n = y) = false ∧ false = false
  simp [hx,hy]
private theorem safe_pub (ne : x ≠ y) {m : Msg} (ha : IsAtom m) :
    Safe x y (bin .exp (lit "g") m) := by
  obtain ⟨n,rfl⟩ := ha
  rw [Safe, vbin]
  intro p
  change Clean (pow {base := true} {l := decide (atom n = x), r := decide (atom n = y)})
  by_cases hx : atom n = x
  · rw [hx, decide_eq_true rfl, decide_eq_false ne]
    exact ⟨rfl,rfl,rfl⟩
  · rw [decide_eq_false hx]
    exact ⟨rfl,rfl,rfl⟩

private theorem unsafe_ee (ne : x ≠ y) (ax : IsAtom x) (ay : IsAtom y) :
    ¬ Safe x y (bin .exp (bin .exp (lit "g") x) y) := by
  obtain ⟨i,rfl⟩ := ax
  obtain ⟨j,rfl⟩ := ay
  intro h
  have bad := (h []).2.2
  change (pow (pow {base := true}
    {l := decide (atom i = atom i), r := decide (atom i = atom j)})
    {l := decide (atom j = atom i), r := decide (atom j = atom j)}).bad = false at bad
  simp only [decide_eq_true rfl, decide_eq_false ne, decide_eq_false (Ne.symm ne)] at bad
  cases bad

private theorem safe_un (op : UOp) {a : Msg} (ha : Safe x y a) : Safe x y (un op a) := by
  rw [Safe, vun]
  intro p
  cases op with
  | inv => exact ha p
  | hash => exact safe_zero
  | fst => exact ha (false :: p)
  | snd => exact ha (true :: p)
private theorem safe_bin (op : BOp) {a b : Msg} (ha : Safe x y a) (hb : Safe x y b) :
    Safe x y (bin op a b) := by
  rw [Safe,vbin]
  intro p
  cases op with
  | pair | mix | expand =>
    cases p with
    | nil => exact safe_zero
    | cons h t => cases h; exact ha t; exact hb t
  | senc | sdec => exact ha p
  | mac | pskhash => exact safe_zero
  | exp =>
    simp only [binary, pow_fixed _ _ (hb p).1 (hb p).2.1]
    exact ha p
  | mult =>
    simp only [Clean, binary, mul, (ha p).1, (ha p).2.1, (ha p).2.2,
      (hb p).1, (hb p).2.1, (hb p).2.2, ident, and_self]

private theorem pair {a b : Msg} (ha : Safe x y a) (hb : Safe x y b) :
    Safe x y (bin .pair a b) := safe_bin x y .pair ha hb
private theorem parts {a b : Msg} (h : Safe x y (bin .pair a b)) : Safe x y a ∧ Safe x y b := by
  rw [Safe,vbin] at h
  exact ⟨fun p => h (false :: p),fun p => h (true :: p)⟩
private theorem hash (a : Msg) : Safe x y (un .hash a) := by
  rw [Safe,vun]
  exact fun _ => safe_zero
private theorem mac (a b : Msg) : Safe x y (bin .mac a b) := by
  rw [Safe,vbin]
  exact fun _ => safe_zero
private theorem senc (a k : Msg) : Safe x y (bin .senc a k) ↔ Safe x y a := by
  rw [Safe,vbin]
  rfl

-- The four ephemeral rules put the ephemeral exponent first. The global
-- freshness ledger and within-step Nodup separate it from *every* other
-- fresh output, including the SID allocated in the same responder step.
private def side : Act → Nat
  | .fire r _ =>
    if r.label = "ClientOpen" ∨ r.label = "ClientResumeOpen" then 1
    else if r.label = "ServerOpenHandshake" ∨ r.label = "ServerResumeHandshake" then 2
    else 0
  | _ => 0
private def exposed (a : Act) := if side a = 0 then a.alloc else a.alloc.tail

private def Selected (t : History) (i : Nat) (m : Msg) : Prop :=
  ∃ a ∈ t, side a = i ∧ ∃ rest, a.alloc = m :: rest
private theorem client_selected {t : History} (h : Client t x) : Selected t 1 x := by
  rcases h with ⟨ρ,ha,rfl⟩ | ⟨ρ,ha,rfl⟩ <;> exact ⟨_,ha,rfl,[],rfl⟩
private theorem server_selected {t : History} (h : Server t y) : Selected t 2 y := by
  rcases h with ⟨ρ,ha,rfl⟩ | ⟨ρ,ha,rfl⟩
  · exact ⟨_,ha,rfl,[ρ "~sid"],rfl⟩
  · exact ⟨_,ha,rfl,[ρ "~sid2"],rfl⟩

private theorem allocation {t : History} (v : Valid t) {i : Nat} {m : Msg}
    (hi : i ≠ 0) (sel : Selected t i m) :
    IsAtom m ∧ ∀ a ∈ t, (m ∈ a.alloc → side a = i) ∧ m ∉ exposed a := by
  induction v with
  | nil => obtain ⟨a,ha,_⟩ := sel; cases ha
  | @cons t a _ step ih =>
    obtain ⟨b,hb,hside,w,hw⟩ := sel
    have mem : m ∈ b.alloc := hw.symm ▸ List.mem_cons_self ..
    have out (u : Act) (hu : m ∉ u.alloc) : (m ∈ u.alloc → side u = i) ∧ m ∉ exposed u := by
      refine ⟨fun hm => False.elim (hu hm),?_⟩
      unfold exposed
      split
      · exact hu
      · intro hm
        exact hu (List.mem_of_mem_tail hm)
    rcases List.mem_cons.mp hb with rfl | old
    · refine ⟨step.atoms _ mem,?_⟩
      intro c hc
      rcases List.mem_cons.mp hc with rfl | hc
      · refine ⟨fun _ => hside,?_⟩
        have hnd := step.distinct
        rw [hw] at hnd
        simpa only [exposed,hside,if_neg hi,hw,List.tail_cons] using (List.nodup_cons.mp hnd).1
      · exact out c (step.fresh _ mem c hc)
    · obtain ⟨atomM,prev⟩ := ih ⟨b,old,hside,w,hw⟩
      refine ⟨atomM,?_⟩
      intro c hc
      rcases List.mem_cons.mp hc with rfl | hc
      · exact out _ (fun hm => step.fresh _ hm b old mem)
      · exact prev _ hc

private def Fields (f : Item) : Prop :=
  match f.tag, f.args with
  | "Known", [m] => Safe x y m
  | "Origin", [s] => Safe x y s
  | "Cred", [c,_,_,id] => Safe x y c ∧ Safe x y id
  | "ServerCred", [c,_,p,_] => Safe x y c ∧ Safe x y p
  | "PendingInitialRoot", [c,sid,u,_,k,_,_,_,ct]
  | "PendingResume", [c,_,_,_,_,sid,u,_,k,_,_,ct]
  | "AuthorizedResume", [c,_,_,_,_,sid,u,_,k,_,_,ct] =>
    Safe x y c ∧ Safe x y sid ∧ Safe x y u ∧ Safe x y k ∧ Safe x y ct
  | "ServerCarrierKey", [_,_,k,_,_] => Safe x y k
  | "ServerRootPending", [_,root,_,_,_,_]
  | "ClientRootPending", [_,root,_,_,_,_]
  | "ClientBindSent", [_,root,_,_,_,_,_]
  | "ClientRootBound", [_,root,_,_,_,_,_] => Safe x y root
  | _, _ => True

private def Check : List Item → Prop
  | [] => True
  | f :: fs => Fields x y f ∧ Check fs

private theorem check_iff (fs : List Item) : Check x y fs ↔ ∀ f ∈ fs, Fields x y f := by
  induction fs with
  | nil => simp [Check]
  | cons a xs ih => simp only [Check, ih, List.forall_mem_cons]

private def Local (r : RuleSchema) : Prop := ∀ ρ : Env,
  (∀ m ∈ (Act.fire r ρ).alloc, IsAtom m) →
  (∀ m ∈ exposed (.fire r ρ), Safe x y m) →
  Check x y (Act.fire r ρ).needs → Check x y (Act.fire r ρ).gives

private theorem short {id : Msg} (h : Safe x y id) (u k : Msg) :
    Safe x y (bin .senc (shortPacket id (un .hash u)) k) :=
  (senc x y _ _).mpr (pair x y (pair x y (safe_lit x y _) h) (hash x y _))

private theorem short_id {id h k : Msg} (hc : Safe x y (bin .senc (shortPacket id h) k)) :
    Safe x y id :=
  (parts x y (parts x y ((senc x y _ _).mp hc)).1).2

private theorem locals (ne : x ≠ y) : ∀ r ∈ rules, Local x y r := by
  intro r hr
  simp only [rules,List.mem_cons,List.not_mem_nil,or_false] at hr
  rcases hr with h|h|h|h|h|h|h|h|h|h|h|h|h|h|h|h|h <;> subst r <;> intro ρ atoms fresh hp
  · exact ⟨fresh _ (List.mem_cons_self ..),safe_pub x y ne (atoms _ (List.mem_cons_self ..)),trivial⟩
  · change ∀ m ∈ [ρ "~c",ρ "~p",ρ "~ident"], Safe x y m at fresh
    have c := fresh _ (List.mem_cons_self ..)
    have p := fresh _ (List.mem_cons_of_mem _ (List.mem_cons_self ..))
    have id := fresh _ (List.mem_cons_of_mem _ (List.mem_cons_of_mem _ (List.mem_cons_self ..)))
    have gs := safe_bin x y .exp (safe_lit x y "g") hp.1
    exact ⟨⟨c,id⟩,⟨c,p⟩,pair x y c gs,id,trivial⟩
  · exact ⟨hp.1.2,trivial⟩
  · exact ⟨hp.1,trivial⟩
  · exact ⟨trivial,pair x y hp.1.1 (pair x y (safe_pub x y ne (atoms _ (List.mem_cons_self ..)))
      (short x y hp.1.2 _ _)),trivial⟩
  · have sid : Safe x y (ρ "~sid") := fresh _ (List.mem_cons_self ..)
    exact ⟨⟨hp.1.1,sid,safe_pub x y ne (atoms _ (List.mem_cons_self ..)),mac x y _ _,
      short x y sid _ _⟩,trivial⟩
  · obtain ⟨hc,hs,hy,hk,hct⟩ := hp.1
    exact ⟨hs,hk,pair x y hc (pair x y hy hct),hs,trivial⟩
  · exact ⟨short_id x y (parts x y (parts x y hp.2.1).2).2,trivial,trivial⟩
  · exact ⟨hp.1,trivial⟩
  · exact ⟨hp.1,pair x y hp.1 (pair x y (fresh _ (List.mem_cons_self ..)) (mac x y _ _)),trivial⟩
  · exact ⟨trivial,pair x y hp.1 (pair x y (parts x y (parts x y hp.2.1).2).1
      (mac x y _ _)),trivial⟩
  · exact ⟨hp.1,trivial⟩
  · have ep := safe_pub x y ne (atoms _ (List.mem_cons_self ..))
    exact ⟨trivial,pair x y hp.1.1 (pair x y ep ((senc x y _ _).mpr
      (pair x y (pair x y (safe_lit x y _) (pair x y hp.1.2 (pair x y hp.2.1 (mac x y _ _))))
        (hash x y _)))),trivial⟩
  · have sid : Safe x y (ρ "~sid2") := fresh _ (List.mem_cons_self ..)
    exact ⟨⟨hp.1.1,sid,safe_pub x y ne (atoms _ (List.mem_cons_self ..)),mac x y _ _,
      short x y sid _ _⟩,trivial⟩
  · exact ⟨hp.1,trivial⟩
  · obtain ⟨hc,hs,hy,hk,hct⟩ := hp.1
    exact ⟨hk,pair x y hc (pair x y hy hct),hs,trivial⟩
  · exact ⟨trivial,trivial⟩

private theorem invariant {t : History} (valid : Valid t) (ne : x ≠ y)
    (slots : ∀ a ∈ t, x ∉ exposed a ∧ y ∉ exposed a) : ∀ f, Has t f → Fields x y f := by
  induction valid with
  | nil => rintro f ⟨_,h,_⟩; cases h
  | @cons t a _ step ih =>
    have prev := ih (fun b hb => slots b (List.mem_cons_of_mem _ hb))
    have pre := (check_iff x y a.needs).mpr (fun f hf => prev f (step.pre f hf))
    have fresh (m : Msg) (hm : m ∈ exposed a) : Safe x y m := by
      have ha : m ∈ a.alloc := by
        unfold exposed at hm
        split at hm
        · exact hm
        · exact List.mem_of_mem_tail hm
      obtain ⟨nx,ny⟩ := slots _ (List.mem_cons_self ..)
      exact safe_atom x y (step.atoms _ ha) (fun h => nx (h ▸ hm)) (fun h => ny (h ▸ hm))
    have post : Check x y a.gives := by
      cases a with
      | fire r ρ => exact locals x y ne r step.allowed ρ step.atoms fresh pre
      | nonce n => exact ⟨fresh _ (List.mem_cons_self ..),trivial⟩
      | pub s => exact ⟨safe_lit x y s,trivial⟩
      | unit | neutral => exact ⟨fun _ => safe_zero,trivial⟩
      | unary op a => exact ⟨safe_un x y op pre.1,trivial⟩
      | binary op a b => exact ⟨safe_bin x y op pre.1 pre.2.1,trivial⟩
    rintro f ⟨b,hb,hf⟩
    rcases List.mem_cons.mp hb with rfl | old
    · exact (check_iff x y _).mp post _ hf
    · exact prev _ ⟨b,old,hf⟩

private theorem separation {t : History} (valid : Valid t) (hx : Client t x) (hy : Server t y) :
    (∀ m, Has t (known m) → Safe x y m) ∧
    ¬ Safe x y (bin .exp (bin .exp (lit "g") x) y) := by
  have xs := client_selected x hx
  have ys := server_selected y hy
  obtain ⟨ax,hx'⟩ := allocation valid (by decide : 1 ≠ 0) xs
  obtain ⟨ay,hy'⟩ := allocation valid (by decide : 2 ≠ 0) ys
  have ne : x ≠ y := by
    obtain ⟨a,ha,hs,rest,hh⟩ := xs
    intro e
    have mem : y ∈ a.alloc := by rw [hh,e]; exact List.mem_cons_self ..
    exact (by decide : (1:Nat) ≠ 2) (hs.symm.trans ((hy' a ha).1 mem))
  have inv := invariant x y valid ne (fun a ha => ⟨(hx' a ha).2,(hy' a ha).2⟩)
  exact ⟨fun m hm => inv _ hm,unsafe_ee x y ne ax ay⟩

variable {x y : Msg} {t : History}

theorem mix_hidden (valid : Valid t) (hx : Client t x) (hy : Server t y) (ck : Msg) :
    ¬ Has t (known (bin .mix ck (bin .exp (bin .exp (lit "g") x) y))) := by
  obtain ⟨inv,bad⟩ := separation x y valid hx hy
  intro h
  have good := inv _ h
  rw [Safe, vbin] at good
  exact bad (fun p => good (true :: p))

theorem split_hidden (valid : Valid t) (hx : Client t x) (hy : Server t y) (ck label : Msg) :
    ¬ Has t (known (bin .expand (bin .mix ck (bin .exp (bin .exp (lit "g") x) y)) label)) := by
  obtain ⟨inv,bad⟩ := separation x y valid hx hy
  intro h
  have good := inv _ h
  rw [Safe, vbin, vbin] at good
  exact bad (fun p => good (false :: true :: p))

#print axioms MBoxPSK.DH.mix_hidden
#print axioms MBoxPSK.DH.split_hidden

end
end MBoxPSK.DH
