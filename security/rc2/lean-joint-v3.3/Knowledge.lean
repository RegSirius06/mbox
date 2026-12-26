import Shared

namespace MBoxPSK

/-!
Inverse deduction for *observed* MACs and ciphertexts in the v3.2 history.
No syntactic "last constructor" assumption is made: the intruder can use
inverse, projection, decryption, arbitrary public constructors, and equality
modulo E.  The observer extends Marker.lean to two independently tested heads.
A tag records lack of a witness in the fixed ambient history t. Every output
in every prefix of t has zero tag. We track visible subfields of plaintexts
even if the decryption key was never known.
-/

set_option maxHeartbeats 3200000
set_option maxRecDepth 8192

namespace Knowledge
variable (t : History)

def EncOrigin (m k : Msg) : Prop :=
  Has t (known k) ∨ (∃ p ep es, k = kOne p ep es) ∨
  (∃ ρ, Act.fire r06 ρ ∈ t ∧ bin .senc m k = ρ "ct2") ∨
  (∃ ρ, Act.fire r15 ρ ∈ t ∧ bin .senc m k = ρ "ct2")

def MacOrigin (k m : Msg) : Prop :=
  Has t (known k) ∨
  (∃ c s, Seen t ⟨"CarrierControlKeyRevealed",false,[c,s,bin .mac k m]⟩ ∧
    ∃ h sid, m = bin .pair (lit "MBOX-HTTP-CONTROL-V2-NUL-KEY-NUL") (bin .pair h sid)) ∨
  (∃ c s a, Seen t ⟨"ClientBindProofIssued",false,[c,s,a,k]⟩ ∧ m = bindMsg "client" a) ∨
  (∃ c s a, Seen t ⟨"ServerBindAccepted",false,[c,s,a,k]⟩ ∧ m = bindMsg "server" a) ∨
  (∃ c s ep, Seen t (issued c s ep k) ∧ m = resumeMsg s ep)

noncomputable section
open Classical

private def unary (op : UOp) (u : Bits) : Bits := (apU op (u,bz)).1

private def binary (op : BOp) (x y : Msg) (u v : Bits) : Bits :=
  match op with
  | .senc => bpair u (if EncOrigin t x y then bz else bo)
  | .sdec => bfst u
  | .mac => if MacOrigin t x y then bz else bo
  | _ => (apB op (u,bz) (v,bz)).1

private def bits : Term Nat → Bits
  | .unary op x => unary op (bits x)
  | .binary op x y => binary t op (q x) (q y) (bits x) (bits y)
  | _ => bz

private theorem sound {x y : Term Nat} (h : Eqv x y) : bits t x = bits t y := by
  induction h with
  | refl _ => rfl
  | symm _ ih => exact ih.symm
  | trans _ _ ih₁ ih₂ => exact ih₁.trans ih₂
  | unary op _ ih => exact congrArg (unary op) ih
  | binary op hx hy ihx ihy =>
    simp only [bits, q_eq.mpr hx, q_eq.mpr hy, ihx, ihy]
  | mult_comm x y => exact bmul_comm (bits t x) (bits t y)
  | mult_assoc x y z => exact bmul_assoc (bits t x) (bits t y) (bits t z)
  | mult_unit x => exact bmul_unit (bits t x)
  | mult_inverse x => exact bmul_inverse (bits t x)
  | _ => rfl

private def read (x : Msg) := Quotient.liftOn x (bits t) (fun _ _ h => sound t h)
private def Safe (x : Msg) : Prop := read t x = bz

private theorem read_un (op : UOp) (x : Msg) : read t (un op x) = unary op (read t x) :=
  Quotient.inductionOn x (fun _ => rfl)

private theorem read_bin (op : BOp) (x y : Msg) :
    read t (bin op x y) = binary t op x y (read t x) (read t y) :=
  Quotient.inductionOn₂ x y (fun _ _ => rfl)

private theorem atom_ok {x : Msg} (h : IsAtom x) : Safe t x := by
  obtain ⟨_,rfl⟩ := h
  rfl

private theorem pub_ok (x : Msg) : Safe t (bin .exp (lit "g") x) := by
  unfold Safe
  rw [read_bin]
  rfl

private theorem hash_ok (x : Msg) : Safe t (un .hash x) := by
  unfold Safe
  rw [read_un]
  rfl

private theorem pair_ok (x y : Msg) :
    Safe t (bin .pair x y) ↔ Safe t x ∧ Safe t y := by
  unfold Safe
  rw [read_bin]
  exact bpair_zero_iff _ _

private theorem pair {x y : Msg} (hx : Safe t x) (hy : Safe t y) :
    Safe t (bin .pair x y) := (pair_ok _ _ _).mpr ⟨hx,hy⟩

private theorem parts {x y : Msg} (h : Safe t (bin .pair x y)) :
    Safe t x ∧ Safe t y := (pair_ok _ _ _).mp h

private theorem enc_ok (x y : Msg) :
    Safe t (bin .senc x y) ↔ Safe t x ∧ EncOrigin t x y := by
  unfold Safe
  have ne : bo ≠ bz := not_good_secret
  by_cases h : EncOrigin t x y <;> simp [read_bin, binary, h, ne]

private theorem mac_ok (x y : Msg) :
    Safe t (bin .mac x y) ↔ MacOrigin t x y := by
  unfold Safe
  have ne : bo ≠ bz := not_good_secret
  by_cases h : MacOrigin t x y <;> simp [read_bin, binary, h, ne]

private theorem unary_ok (op : UOp) {x : Msg} (hx : Safe t x) :
    Safe t (un op x) := by
  unfold Safe at *
  rw [read_un, hx]
  cases op <;> rfl

private theorem binary_ok (op : BOp) {x y : Msg} (hx : Safe t x) (hy : Safe t y)
    (kx : Has t (known x)) (ky : Has t (known y)) :
    Safe t (bin op x y) := by
  unfold Safe at *
  rw [read_bin, hx, hy]
  cases op with
  | senc => simp [binary, show EncOrigin t x y from Or.inl ky]
  | mac => simp [binary, show MacOrigin t x y from Or.inl kx]
  | pair | mix | expand => exact (bpair_zero_iff bz bz).mpr ⟨rfl, rfl⟩
  | _ => rfl

-- Pending messages need a justified origin only when published. Their
-- plaintext subfields must already be safe, to rule out nested forgeries.
private def Pending (ct : Msg) := ∃ m k, ct = bin .senc m k ∧ Safe t m
private def Carrier (ck : Msg) := ∃ k h sid, ck = bin .mac k
  (bin .pair (lit "MBOX-HTTP-CONTROL-V2-NUL-KEY-NUL") (bin .pair h sid))

private def CheckFact (f : Item) : Prop :=
  match f.tag, f.args with
  | "Known", [m] => Safe t m
  | "Origin", [s] => Safe t s
  | "Cred", [c,_,_,id] => Safe t c ∧ Safe t id
  | "ServerCred", [c,_,p,_] => Safe t c ∧ Safe t p
  | "PendingInitialRoot", [c,sid,y,_,k,_,_,_,ct] =>
    Safe t c ∧ Safe t sid ∧ Safe t y ∧ Carrier k ∧ Pending t ct
  | "PendingResume", [c,_,_,_,_,sid,y,_,k,_,_,ct] =>
    Safe t c ∧ Safe t sid ∧ Safe t y ∧ Carrier k ∧ Pending t ct
  | "AuthorizedResume", [c,_,_,_,_,sid,y,_,k,_,_,ct] =>
    Safe t c ∧ Safe t sid ∧ Safe t y ∧ Carrier k ∧ Pending t ct
  | "ServerCarrierKey", [_,_,k,_,_] => Carrier k
  | "ServerRootPending", [_,root,_,_,_,_] => Safe t root
  | "ClientRootPending", [_,root,_,_,_,_] => Safe t root
  | "ClientBindSent", [_,root,_,_,_,_,_] => Safe t root
  | "ClientRootBound", [_,root,_,_,_,_,_] => Safe t root
  | _, _ => True

private def Check : List Item → Prop
  | [] => True
  | f :: fs => CheckFact t f ∧ Check fs

private theorem check_iff (fs : List Item) :
    Check t fs ↔ ∀ f ∈ fs, CheckFact t f := by
  induction fs with
  | nil => simp [Check]
  | cons a xs ih => simp only [Check, ih, List.forall_mem_cons]

private def Local (r : RuleSchema) : Prop := ∀ ρ : Env,
  Act.fire r ρ ∈ t → (∀ v ∈ r.fresh, IsAtom (ρ v)) →
  Check t (Act.fire r ρ).needs → Check t (Act.fire r ρ).gives

private theorem provOrigin : Local t r00 := by
  intro ρ _ fresh _
  exact ⟨atom_ok t (fresh "~s" (by decide)), pub_ok t _, True.intro⟩

private theorem provision : Local t r01 := by
  intro ρ _ fresh _
  have who := atom_ok t (fresh "~c" (by decide))
  have p := atom_ok t (fresh "~p" (by decide))
  have id := atom_ok t (fresh "~ident" (by decide))
  exact ⟨⟨who,id⟩,⟨who,p⟩,pair t who (pub_ok t _),id,True.intro⟩

private theorem revealPSK : Local t r02 := by
  intro ρ _ _ hp
  exact ⟨hp.1.2,True.intro⟩

private theorem revealStatic : Local t r03 := by
  intro ρ _ _ hp
  exact ⟨hp.1,True.intro⟩

private theorem short_ok {id : Msg} (hi : Safe t id) (u : Msg) :
    Safe t (shortPacket id (un .hash u)) :=
  pair t (pair t (x := lit "MBD3") rfl hi) (hash_ok t _)

private theorem client_enc {m : Msg} (hm : Safe t m) (p ep es : Msg) :
    Safe t (bin .senc m (kOne p ep es)) :=
  (enc_ok t _ _).mpr ⟨hm, Or.inr (Or.inl ⟨p,ep,es,rfl⟩)⟩

private theorem clientOpen : Local t r04 := by
  intro ρ _ _ hp
  exact ⟨True.intro, pair t hp.1.1 (pair t (pub_ok t _)
    (client_enc t (short_ok t hp.1.2 _) _ _ _)), True.intro⟩

private theorem serverOpen : Local t r05 := by
  intro ρ _ fresh hp
  have sid := atom_ok t (fresh "~sid" (by decide))
  exact ⟨⟨hp.1.1, sid, pub_ok t _, ⟨_,_,_,rfl⟩, ⟨_,_,rfl,short_ok t sid _⟩⟩, True.intro⟩

private theorem registerInitial : Local t r06 := by
  intro ρ hm _ hp
  obtain ⟨hc, hs, hy, hk, m, k, he, plain⟩ := hp.1
  have ct : Safe t (ρ "ct2") := by
    change ρ "ct2" = bin .senc m k at he
    rw [he]
    exact (enc_ok t _ _).mpr ⟨plain, Or.inr (Or.inr (Or.inl ⟨ρ,hm,he.symm⟩))⟩
  exact ⟨hs, hk, pair t hc (pair t hy ct), hs, True.intro⟩

private theorem shortId {id h k : Msg} (hc : Safe t (bin .senc (shortPacket id h) k)) :
    Safe t id :=
  (parts t (parts t ((enc_ok t _ _).mp hc).1).1).2

private theorem clientComplete : Local t r07 := by
  intro ρ _ _ hp
  exact ⟨shortId t (parts t (parts t hp.2.1).2).2, True.intro, True.intro⟩

private theorem revealCarrier : Local t r08 := by
  intro ρ hm _ hp
  obtain ⟨k,h,sid,he⟩ := hp.1
  let m := bin .pair (lit "MBOX-HTTP-CONTROL-V2-NUL-KEY-NUL") (bin .pair h sid)
  have out : Safe t (ρ "controlKey") := by
    change ρ "controlKey" = bin .mac k m at he
    rw [he]
    apply (mac_ok t _ _).mpr
    refine Or.inr (Or.inl ⟨ρ "c",ρ "sid",⟨.fire r08 ρ,hm,?_⟩,h,sid,rfl⟩)
    rw [← he]
    exact List.mem_cons_self ..
  exact ⟨out, True.intro⟩

private theorem clientBind : Local t r09 := by
  intro ρ hm fresh hp
  have proof : Safe t (bin .mac (ρ "rootKey") (bindMsg "client" (ρ "~aptcpSID"))) :=
    (mac_ok t _ _).mpr (Or.inr (Or.inr (Or.inl
      ⟨ρ "c",ρ "root",ρ "~aptcpSID",⟨_,hm,List.mem_cons_self ..⟩,rfl⟩)))
  exact ⟨hp.1, pair t hp.1 (pair t (atom_ok t (fresh "~aptcpSID" (by decide))) proof), True.intro⟩

private theorem serverBind : Local t r10 := by
  intro ρ hm _ hp
  have proof : Safe t (bin .mac (ρ "rootKey") (bindMsg "server" (ρ "aptcpSID"))) :=
    (mac_ok t _ _).mpr (Or.inr (Or.inr (Or.inr (Or.inl
      ⟨ρ "c",ρ "root",ρ "aptcpSID",⟨_,hm,List.mem_cons_self ..⟩,rfl⟩))))
  exact ⟨True.intro, pair t hp.1 (pair t (parts t (parts t hp.2.1).2).1 proof), True.intro⟩

private theorem clientAccept : Local t r11 := by
  intro ρ _ _ hp
  exact ⟨hp.1,True.intro⟩

private theorem clientResume : Local t r12 := by
  intro ρ hm _ hp
  let ep := bin .exp (lit "g") (ρ "~rx")
  have proof : Safe t (bin .mac (ρ "rootKey") (resumeMsg (ρ "root") ep)) :=
    (mac_ok t _ _).mpr (Or.inr (Or.inr (Or.inr (Or.inr
      ⟨ρ "c",ρ "root",ep,⟨_,hm,List.mem_cons_self ..⟩,rfl⟩))))
  have inner := pair t (x := lit "MBD3") rfl (pair t hp.1.2 (pair t hp.2.1 proof))
  exact ⟨True.intro,pair t hp.1.1 (pair t (pub_ok t _)
    (client_enc t (pair t inner (hash_ok t _)) _ _ _)),True.intro⟩

private theorem serverResume : Local t r13 := by
  intro ρ _ fresh hp
  have sid := atom_ok t (fresh "~sid2" (by decide))
  exact ⟨⟨hp.1.1, sid, pub_ok t _, ⟨_,_,_,rfl⟩, ⟨_,_,rfl,short_ok t sid _⟩⟩, True.intro⟩

private theorem authorize : Local t r14 := by
  intro ρ _ _ hp
  exact ⟨hp.1, True.intro⟩

private theorem registerResume : Local t r15 := by
  intro ρ hm _ hp
  obtain ⟨hc, hs, hy, hk, m, k, he, plain⟩ := hp.1
  have ct : Safe t (ρ "ct2") := by
    change ρ "ct2" = bin .senc m k at he
    rw [he]
    exact (enc_ok t _ _).mpr ⟨plain, Or.inr (Or.inr (Or.inr ⟨ρ,hm,he.symm⟩))⟩
  exact ⟨hk, pair t hc (pair t hy ct), hs, True.intro⟩

private theorem clientResumeComplete : Local t r16 := by
  intro ρ _ _ _
  exact ⟨True.intro, True.intro⟩

private theorem all_local : ∀ r ∈ rules, Local t r := by
  intro r hr
  simp only [rules,List.mem_cons,List.not_mem_nil,or_false] at hr
  rcases hr with h|h|h|h|h|h|h|h|h|h|h|h|h|h|h|h|h <;> subst r
  · exact provOrigin t
  · exact provision t
  · exact revealPSK t
  · exact revealStatic t
  · exact clientOpen t
  · exact serverOpen t
  · exact registerInitial t
  · exact clientComplete t
  · exact revealCarrier t
  · exact clientBind t
  · exact serverBind t
  · exact clientAccept t
  · exact clientResume t
  · exact serverResume t
  · exact authorize t
  · exact registerResume t
  · exact clientResumeComplete t

private theorem step {a : Act} (ok : a.allowed) (atoms : ∀ x ∈ a.alloc, IsAtom x)
    (here : a ∈ t) (given : ∀ f ∈ a.needs, Has t f)
    (check : Check t a.needs) : Check t a.gives := by
  cases a with
  | fire r ρ => exact all_local t r ok ρ here (fun _ hv => atoms _ (List.mem_map_of_mem hv)) check
  | nonce n => exact ⟨rfl, True.intro⟩
  | pub s => exact ⟨rfl, True.intro⟩
  | unit => exact ⟨rfl, True.intro⟩
  | neutral => exact ⟨rfl, True.intro⟩
  | unary op x => exact ⟨unary_ok t op check.1, True.intro⟩
  | binary op x y =>
    exact ⟨binary_ok t op check.1 check.2.1 (given _ (List.mem_cons_self ..))
      (given _ (List.mem_cons_of_mem _ (List.mem_cons_self ..))), True.intro⟩

private theorem invariant {past : History} (valid : Valid past) (incl : ∀ a ∈ past, a ∈ t) :
    ∀ f, Has past f → CheckFact t f := by
  induction valid with
  | nil =>
    rintro f ⟨_,ha,_⟩
    cases ha
  | @cons past a _ en ih =>
    have prev := ih (fun b hb => incl b (List.mem_cons_of_mem a hb))
    have given (f) (hf : f ∈ a.needs) : Has t f := by
      obtain ⟨b,hb,hg⟩ := en.pre f hf
      exact ⟨b,incl b (List.mem_cons_of_mem _ hb),hg⟩
    have check := (check_iff t _).mpr (fun f hf => prev f (en.pre f hf))
    have extra := step t en.allowed en.atoms (incl a (List.mem_cons_self ..)) given check
    rintro f ⟨b,hb,hf⟩
    rcases List.mem_cons.mp hb with rfl | old
    · exact (check_iff t _).mp extra f hf
    · exact prev f ⟨b,old,hf⟩

private theorem safe_known {x : Msg} (valid : Valid t) (h : Has t (known x)) : Safe t x :=
  invariant t valid (fun _ h => h) _ h

end
end Knowledge

open Knowledge

theorem known_mac {t : History} {k m : Msg} (v : Valid t)
    (h : Has t (known (bin .mac k m))) : MacOrigin t k m :=
  (mac_ok t _ _).mp (safe_known t v h)

theorem known_senc {t : History} {m k : Msg} (v : Valid t)
    (h : Has t (known (bin .senc m k))) : EncOrigin t m k :=
  ((enc_ok t _ _).mp (safe_known t v h)).2

theorem known_mac_packet {t : History} {k m x y : Msg} (v : Valid t)
    (h : Has t (known (bin .pair x (bin .pair y (bin .mac k m))))) : MacOrigin t k m :=
  (mac_ok t _ _).mp (parts t (parts t (safe_known t v h)).2).2

theorem known_senc_packet {t : History} {m k x y : Msg} (v : Valid t)
    (h : Has t (known (bin .pair x (bin .pair y (bin .senc m k))))) : EncOrigin t m k :=
  ((enc_ok t _ _).mp (parts t (parts t (safe_known t v h)).2).2).2

#print axioms MBoxPSK.known_mac
#print axioms MBoxPSK.known_senc
#print axioms MBoxPSK.known_mac_packet
#print axioms MBoxPSK.known_senc_packet

end MBoxPSK
