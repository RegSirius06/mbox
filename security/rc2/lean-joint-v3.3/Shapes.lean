import Control
import DH

/- Shapes of actual pending facts and events, derived from the generated
   rule terms. The server's peer public value, and the client's response
   public value and session identifier, are arbitrary messages. -/
namespace MBoxPSK.Shape
set_option maxHeartbeats 3500000
set_option maxRecDepth 8192

def pub (x : Msg) := bin .exp (lit "g") x
def hp (x y : Msg) := un .hash (bin .pair x y)
def start (p ep es : Msg) :=
  bin .mix (bin .mix (bin .mix (lit "Noise_NKpsk0_25519_AESGCM_SHA256") p) ep) es
def after (payload h k : Msg) := hp h (bin .senc (shortPacket payload h) k)
def hOne (c rs p ep : Msg) :=
  let proto := lit "Noise_NKpsk0_25519_AESGCM_SHA256"
  hp (hp (hp (hp proto (bin .pair (lit "MBOX3-NOISE-CTRL2-RESUME2-NUL") c)) rs)
          (bin .pskhash proto p)) ep
def up (ck : Msg) := bin .expand ck (lit "split-c1")
def down (ck : Msg) := bin .expand ck (lit "split-c2")
def chain (first yp ee : Msg) := bin .mix (bin .mix first yp) ee
def second (s a1 first yp ee : Msg) :=
  bin .senc (shortPacket s (hp a1 yp)) (bin .expand (bin .mix first yp) ee)
def finalH (s a1 first yp ee : Msg) := hp (hp a1 yp) (second s a1 first yp ee)

def Payload (m : Option Msg) (body : Msg) : Prop :=
  match m with
  | none => IsAtom body
  | some r => ∃ id proof, body = triple id r proof

def First (t : History) (c : Msg) (m : Option Msg) (ep first a1 : Msg) : Prop :=
  ∃ p es body h, Born t c p ∧ Payload m body ∧ first = start p ep es ∧
    a1 = after body h (kOne p ep es)

def Init (t : History) (c : Msg) (m : Option Msg) (x first a1 : Msg) :=
  DH.Client t x ∧ First t c m (pub x) first a1

def Control (t : History) (c s k : Msg) :=
  ∃ p ep es yp ee hf, Born t c p ∧ k = ctl (chain (start p ep es) yp ee) hf s

def Keys (s a1 first yp ee hf k u d : Msg) :=
  hf = finalH s a1 first yp ee ∧ k = ctl (chain first yp ee) hf s ∧
  u = up (chain first yp ee) ∧ d = down (chain first yp ee)

def Server (t : History) (c r s hf k u d ct : Msg) :=
  ∃ m ep y first a1, First t c m ep first a1 ∧ DH.Server t y ∧ r = m.getD s ∧
    Keys s a1 first (pub y) (bin .exp ep y) hf k u d ∧
    ct = second s a1 first (pub y) (bin .exp ep y)

def Client (t : History) (c r s hf k u d : Msg) :=
  ∃ m x yp first a1, Init t c m x first a1 ∧ r = m.getD s ∧
    Keys s a1 first yp (bin .exp yp x) hf k u d ∧
    Has t (known (triple c yp (second s a1 first yp (bin .exp yp x))))

def Typed (t : History) (f : Item) : Prop :=
  match f.tag, f.args with
  | "Cred", [c,_,p,id] | "ServerCred", [c,_,p,id] => Born t c p ∧ IsAtom id
  | "IState", [c,x,_,first,a1,_] => Init t c none x first a1
  | "IResume", [c,r,x,_,first,a1,_] => Init t c (some r) x first a1
  | "PendingInitialRoot", [c,s,_,hf,k,u,d,_,ct] => Server t c s s hf k u d ct
  | "PendingResume", [c,r,_,_,_,s,_,hf,k,u,d,ct]
  | "AuthorizedResume", [c,r,_,_,_,s,_,hf,k,u,d,ct] => Server t c r s hf k u d ct
  | "ServerCarrierKey", [c,s,k,_,_] | "ServerRootPending", [c,s,k,_,_,_]
  | "ClientRootPending", [c,s,k,_,_,_] | "ClientBindSent", [c,s,k,_,_,_,_] => Control t c s k
  | _, _ => True

def Obs (t : History) (e : Item) : Prop :=
  match e.tag, e.args with
  | "JointRegistered", [c,r,s,hf,k,u,d] => ∃ ct, Server t c r s hf k u d ct
  | "JointCompleted", [c,r,s,hf,k,u,d] => Client t c r s hf k u d
  | "CarrierControlKeyRevealed", [c,s,k] | "ClientBindProofIssued", [c,s,_,k] => Control t c s k
  | "ServerBindAccepted", [c,s,a,k] =>
      Control t c s k ∧ Has t (known (triple s a (bin .mac k (bindMsg "client" a))))
  | "ClientAPTBound", [c,s,a,k] =>
      Control t c s k ∧ Has t (known (triple s a (bin .mac k (bindMsg "server" a))))
  | _, _ => True

def Check (P : Item → Prop) : List Item → Prop
  | [] => True
  | f :: fs => P f ∧ Check P fs

theorem check (P : Item → Prop) (fs : List Item) :
    Check P fs ↔ ∀ f ∈ fs, P f := by
  induction fs <;> simp [Check, *]

variable {t : History} {c r s hf k u d ct : Msg}

theorem Server.key (h : Server t c r s hf k u d ct) : Control t c s k := by
  obtain ⟨_,ep,y,first,_,⟨p,es,_,_,born,_,rfl,_⟩,_,_,keys,_⟩ := h
  exact ⟨p,ep,es,pub y,bin .exp ep y,hf,born,keys.2.1⟩

private theorem initKey {x first a1 : Msg} (h : Init t c none x first a1) (s yp : Msg) :
    Control t c s (ctl (chain first yp (bin .exp yp x)) (finalH s a1 first yp (bin .exp yp x)) s) := by
  obtain ⟨_,p,es,_,_,born,_,rfl,_⟩ := h
  exact ⟨p,pub x,es,yp,bin .exp yp x,_,born,rfl⟩

private def Local (t : History) (rule : RuleSchema) : Prop := ∀ ρ : Env,
  Act.fire rule ρ ∈ t → (∀ v ∈ rule.fresh, IsAtom (ρ v)) →
    Check (Typed t) (Act.fire rule ρ).needs → Check (Typed t) (Act.fire rule ρ).gives

private theorem post (r : RuleSchema) (hr : r ∈ rules) : Local t r := by
  simp only [rules,List.mem_cons,List.not_mem_nil,or_false] at hr
  rcases hr with h|h|h|h|h|h|h|h|h|h|h|h|h|h|h|h|h <;> subst r <;> intro ρ mem fr pre
  · exact ⟨trivial,trivial,trivial⟩
  · have cr : Born t (ρ "~c") (ρ "~p") ∧ IsAtom (ρ "~ident") :=
      ⟨⟨ρ,mem,rfl,rfl⟩,fr "~ident" (by decide)⟩
    exact ⟨cr,cr,trivial,trivial,trivial⟩
  · exact ⟨trivial,trivial⟩
  · exact ⟨trivial,trivial⟩
  · exact ⟨⟨Or.inl ⟨ρ,mem,rfl⟩,ρ "p",bin .exp (ρ "rs") (ρ "~x"),ρ "ident",
      hOne (ρ "c") (ρ "rs") (ρ "p") (pub (ρ "~x")),pre.1.1,pre.1.2,rfl,rfl⟩,trivial,trivial⟩
  · exact ⟨⟨none,ρ "xpub",ρ "~y",start (ρ "p") (ρ "xpub") (bin .exp (ρ "xpub") (ρ "s")),
      after (ρ "ident") (hOne (ρ "c") (pub (ρ "s")) (ρ "p") (ρ "xpub"))
        (kOne (ρ "p") (ρ "xpub") (bin .exp (ρ "xpub") (ρ "s"))),
      ⟨ρ "p",bin .exp (ρ "xpub") (ρ "s"),ρ "ident",hOne (ρ "c") (pub (ρ "s")) (ρ "p") (ρ "xpub"),
        pre.1.1,pre.1.2,rfl,rfl⟩,Or.inl ⟨ρ,mem,rfl⟩,rfl,⟨rfl,rfl,rfl,rfl⟩,rfl⟩,trivial⟩
  · have h : Server t (ρ "c") (ρ "sid") (ρ "sid") (ρ "hf") (ρ "controlKey") (ρ "upKey")
        (ρ "downKey") (ρ "ct2") := pre.1
    exact ⟨h.key,h.key,trivial,trivial,trivial⟩
  · exact ⟨initKey pre.1 (ρ "sid") (ρ "ypub"),trivial,trivial⟩
  · exact ⟨trivial,trivial⟩
  · exact ⟨pre.1,trivial,trivial⟩
  · exact ⟨trivial,trivial,trivial⟩
  · exact ⟨trivial,trivial⟩
  · exact ⟨⟨Or.inr ⟨ρ,mem,rfl⟩,ρ "p",bin .exp (ρ "rs") (ρ "~rx"),
      triple (ρ "ident") (ρ "root") (token (ρ "root") (pub (ρ "~rx")) (ρ "rootKey")),
      hOne (ρ "c") (ρ "rs") (ρ "p") (pub (ρ "~rx")),pre.1.1,⟨_,_,rfl⟩,rfl,rfl⟩,trivial,trivial⟩
  · let es := bin .exp (ρ "xpub") (ρ "s")
    let body := triple (ρ "ident") (ρ "root") (ρ "proof")
    let h1 := hOne (ρ "c") (pub (ρ "s")) (ρ "p") (ρ "xpub")
    exact ⟨⟨some (ρ "root"),ρ "xpub",ρ "~ry",start (ρ "p") (ρ "xpub") es,
      after body h1 (kOne (ρ "p") (ρ "xpub") es),
      ⟨ρ "p",es,body,h1,pre.1.1,⟨_,_,rfl⟩,rfl,rfl⟩,Or.inr ⟨ρ,mem,rfl⟩,
      rfl,⟨rfl,rfl,rfl,rfl⟩,rfl⟩,trivial⟩
  · exact ⟨pre.1,trivial⟩
  · have h : Server t (ρ "c") (ρ "root") (ρ "sid2") (ρ "hf2") (ρ "carrierKey2")
        (ρ "upKey2") (ρ "downKey2") (ρ "ct2") := pre.1
    exact ⟨h.key,trivial,trivial,trivial⟩
  · exact ⟨trivial,trivial⟩

private theorem past_shapes {b : History} (v : Valid b) (sub : b ⊆ t) :
    ∀ f, Has b f → Typed t f := by
  induction v with
  | nil => rintro f ⟨a,ha,_⟩; cases ha
  | @cons b a _ en ih =>
    have prev := ih (fun _ hm => sub (List.mem_cons_of_mem _ hm))
    have pre := (check (Typed t) a.needs).mpr (fun f hf => prev _ (en.pre f hf))
    have out : Check (Typed t) a.gives := by
      cases a with
      | fire r ρ =>
        exact post r en.allowed ρ (sub (List.mem_cons_self ..))
          (fun v hv => en.atoms _ (List.mem_map_of_mem hv)) pre
      | _ => exact ⟨trivial,trivial⟩
    rintro f ⟨a',ha',hf⟩
    rcases List.mem_cons.mp ha' with rfl | old
    · exact (check _ _).mp out _ hf
    · exact prev _ ⟨a',old,hf⟩

theorem prior {a : Act} (v : Valid t) (ha : a ∈ t) :
    a.allowed ∧ Check (Has t) a.needs ∧ Check (Typed t) a.needs := by
  suffices a.allowed ∧ ∀ f ∈ a.needs, Has t f from
    ⟨this.1,(check _ _).mpr this.2,(check _ _).mpr
      (fun f hf => past_shapes v (fun _ h => h) f (this.2 f hf))⟩
  induction v with
  | nil => cases ha
  | @cons b z _ en ih =>
    have lift {f : Item} : Has b f → Has (z :: b) f := by
      rintro ⟨x,hx,hf⟩
      exact ⟨x,List.mem_cons_of_mem _ hx,hf⟩
    rcases List.mem_cons.mp ha with rfl | old
    · exact ⟨en.allowed,fun f hf => lift (en.pre _ hf)⟩
    · exact ⟨(ih old).1,fun f hf => lift ((ih old).2 f hf)⟩

private theorem events {a : Act} (allow : a.allowed)
    (needs : Check (Has t) a.needs) (pre : Check (Typed t) a.needs) :
    Check (Obs t) a.events := by
  cases a with
  | fire r ρ =>
    change r ∈ rules at allow
    simp only [rules,List.mem_cons,List.not_mem_nil,or_false] at allow
    rcases allow with h|h|h|h|h|h|h|h|h|h|h|h|h|h|h|h|h <;> subst r
    · trivial
    · exact ⟨trivial,trivial⟩
    · exact ⟨trivial,trivial⟩
    · exact ⟨trivial,trivial⟩
    · exact ⟨trivial,trivial⟩
    · exact ⟨trivial,trivial,trivial,trivial,trivial⟩
    · exact ⟨trivial,⟨ρ "ct2",pre.1⟩,trivial⟩
    · exact ⟨trivial,trivial,trivial,trivial,⟨none,ρ "x",ρ "ypub",ρ "ck1",
        ρ "after1",pre.1,rfl,⟨rfl,rfl,rfl,rfl⟩,needs.2.1⟩,trivial⟩
    · exact ⟨pre.1,trivial⟩
    · exact ⟨pre.1,trivial⟩
    · exact ⟨⟨pre.1,needs.2.1⟩,trivial,trivial⟩
    · exact ⟨⟨pre.1,needs.2.1⟩,trivial⟩
    · exact ⟨trivial,trivial,trivial⟩
    · exact ⟨trivial,trivial,trivial,trivial,trivial⟩
    · exact ⟨trivial,trivial⟩
    · exact ⟨trivial,⟨ρ "ct2",pre.1⟩,trivial⟩
    · exact ⟨trivial,trivial,trivial,trivial,⟨some (ρ "root"),ρ "rx",ρ "ypub",ρ "ck1",
        ρ "after1",pre.1,rfl,⟨rfl,rfl,rfl,rfl⟩,needs.2.1⟩,trivial⟩
  | _ => trivial

theorem observe {e : Item} (v : Valid t) (h : Seen t e) : Obs t e := by
  obtain ⟨a,ha,he⟩ := h
  obtain ⟨ok,needs,pre⟩ := prior v ha
  exact (check _ _).mp (events ok needs pre) _ he

theorem current {a : Act} {e : Item} (v : Valid t) (en : Enabled t a)
    (he : e ∈ a.events) : Obs t e :=
  (check _ _).mp (events en.allowed ((check _ _).mpr en.pre)
    ((check _ _).mpr (fun f hf => past_shapes v (fun _ h => h) f (en.pre _ hf)))) _ he

#print axioms MBoxPSK.Shape.current
#print axioms MBoxPSK.Shape.observe
end MBoxPSK.Shape
