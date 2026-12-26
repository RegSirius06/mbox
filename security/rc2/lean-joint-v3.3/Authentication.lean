import Shapes

namespace MBoxPSK.Shape
set_option maxHeartbeats 2000000
set_option maxRecDepth 8192
variable {t : History} {c r s hf k u d a c' s' p ep es yp ee : Msg}

theorem owner_eq (v : Valid t) (b : Born t c p) (b' : Born t c' p) : c = c' := by
  obtain ⟨i,j,rfl,rfl,_,slots⟩ := born_slots v b
  obtain ⟨ρ,hm,rfl,he⟩ := b'
  exact (((if_pos (show r01.label = "Provision" from rfl)).mp (slots _ hm).2).mp he).symm

theorem start_inj {p' ep' es' : Msg} (eq : start p ep es = start p' ep' es') :
    p = p' ∧ ep = ep' ∧ es = es' :=
  ⟨(mix_inj (mix_inj (mix_inj eq).1).1).2,(mix_inj (mix_inj eq).1).2,(mix_inj eq).2⟩

theorem control_scope (v : Valid t) (x : Control t c s k) (y : Control t c' s' k) :
    c = c' ∧ s = s' := by
  obtain ⟨p,ep,es,yp,ee,hf,b,rfl⟩ := x
  obtain ⟨p',ep',es',yp',ee',hf',b',eq⟩ := y
  have he := mac_inj eq
  have e := (mix_inj (mix_inj (mac_inj he.1).1).1).1
  obtain rfl := (start_inj e).1
  exact ⟨owner_eq v b b',(pair_inj (pair_inj he.2).2).2⟩

def leak (c s k : Msg) : Item := ⟨"CarrierControlKeyRevealed",false,[c,s,k]⟩
def proofSent (c s a k : Msg) : Item := ⟨"ClientBindProofIssued",false,[c,s,a,k]⟩
def accepted (c s a k : Msg) : Item := ⟨"ServerBindAccepted",false,[c,s,a,k]⟩
def bound (c s a k : Msg) : Item := ⟨"ClientAPTBound",false,[c,s,a,k]⟩
def registered (c r s hf k u d : Msg) : Item := ⟨"JointRegistered",false,[c,r,s,hf,k,u,d]⟩
def completed (c r s hf k u d : Msg) : Item := ⟨"JointCompleted",false,[c,r,s,hf,k,u,d]⟩

-- Use the checked PSK invariant only for authentication, never for secrecy
-- after compromise. Both the ciphertext key and the final chain qualify.
private theorem kdf (v : Valid t) (b : Born t c p) (op : BOp)
    (which : op = .expand ∨ op = .mix)
    (kn : Has t (known (bin op (bin .mix (start p ep es) yp) ee))) :
    Seen t (revealed c) := by
  obtain ⟨i,j,rfl,rfl,_⟩ := born_slots v b
  obtain ⟨x,rfl⟩ := Quotient.exists_rep ep
  obtain ⟨z,rfl⟩ := Quotient.exists_rep es
  obtain ⟨y,rfl⟩ := Quotient.exists_rep yp
  obtain ⟨w,rfl⟩ := Quotient.exists_rep ee
  let first : Term Nat := .binary .mix
    (.binary .mix (.binary .mix (.pub "Noise_NKpsk0_25519_AESGCM_SHA256") (.name i)) x) z
  have tree : FromPSK i (.binary .mix first y) := .mixL _ (.mixL _ (.mixL _ (.mixR _ .base)))
  refine Wire.valid_kdf_origin (later := []) (t := .binary op (.binary .mix first y) w) v b ?_ kn
  rcases which with rfl | rfl
  · exact .expandL _ tree
  · exact .mixL _ tree

private theorem exposed (v : Valid t) (shape : Control t c s k) (kn : Has t (known k)) :
    Seen t (leak c s k) ∨ Seen t (revealed c) := by
  obtain ⟨p,ep,es,yp,ee,hf,b,rfl⟩ := shape
  rcases known_control v kn with key | ⟨c',s',event⟩
  · exact Or.inr (kdf v b .mix (Or.inr rfl) key)
  · obtain ⟨rfl,rfl⟩ := control_scope (c := c) (s := s) (c' := c') (s' := s') v
      ⟨p,ep,es,yp,ee,hf,b,rfl⟩ (observe v event)
    exact Or.inl event

theorem server_bind (v : Valid t) (step : Obs t (accepted c s a k)) :
    Seen t (proofSent c s a k) ∨ Seen t (leak c s k) ∨ Seen t (revealed c) := by
  obtain ⟨h,net⟩ := step
  obtain ⟨p,ep,es,yp,ee,hf,b,rfl⟩ := h
  have key : Control t c s (ctl (chain (start p ep es) yp ee) hf s) := ⟨_,_,_,_,_,_,b,rfl⟩
  rcases known_bind_client v net with kn | ⟨c',s',event⟩
  · exact Or.inr (exposed v key kn)
  · obtain ⟨rfl,rfl⟩ := control_scope (c' := c') (s' := s') v key (observe v event)
    exact Or.inl event

theorem client_bind (v : Valid t) (step : Obs t (bound c s a k)) :
    Seen t (accepted c s a k) ∨ Seen t (leak c s k) ∨ Seen t (revealed c) := by
  obtain ⟨h,net⟩ := step
  obtain ⟨p,ep,es,yp,ee,hf,b,rfl⟩ := h
  have key : Control t c s (ctl (chain (start p ep es) yp ee) hf s) := ⟨_,_,_,_,_,_,b,rfl⟩
  rcases known_bind_server v net with kn | ⟨c',s',event⟩
  · exact Or.inr (exposed v key kn)
  · have act : Control t c' s' (ctl (chain (start p ep es) yp ee) hf s) ∧ _ := observe v event
    obtain ⟨rfl,rfl⟩ := control_scope v key act.1
    exact Or.inl event

private theorem mode_eq {m n : Option Msg} {b : Msg} (x : Payload m b) (y : Payload n b) :
    m = n := by
  cases m <;> cases n
  · rfl
  · obtain ⟨i,rfl⟩ := x
    obtain ⟨_,_,e⟩ := y
    exact False.elim (atom_ne_pair i _ _ e)
  · obtain ⟨i,rfl⟩ := y
    obtain ⟨_,_,e⟩ := x
    exact False.elim (atom_ne_pair i _ _ e)
  · obtain ⟨_,_,rfl⟩ := x
    obtain ⟨_,_,e⟩ := y
    exact congrArg some (pair_inj (pair_inj e).2).1

-- If two second ciphertexts agree, so do both transcripts up to the
-- first payload, including the branch, root, profile and full key tuple.
private theorem align {m n : Option Msg} {ep' first first' a1 a1' yp' ee' : Msg}
    {hf' k' u' d' : Msg}
    (v : Valid t) (f : First t c m ep first a1) (g : First t c' n ep' first' a1')
    (keys : Keys s a1 first yp ee hf k u d) (keys' : Keys s' a1' first' yp' ee' hf' k' u' d')
    (eq : second s a1 first yp ee = second s' a1' first' yp' ee') :
    registered c (m.getD s) s hf k u d = registered c' (n.getD s') s' hf' k' u' d' := by
  obtain ⟨plain,key⟩ := senc_inj eq
  obtain ⟨rfl,rfl⟩ := mix_inj (expand_inj key).1
  obtain rfl := (expand_inj key).2
  obtain rfl := (pair_inj (pair_inj plain).1).2
  obtain rfl := (pair_inj (hash_inj (pair_inj plain).2)).1
  obtain ⟨rfl,rfl,rfl,rfl⟩ := keys
  obtain ⟨rfl,rfl,rfl,rfl⟩ := keys'
  obtain ⟨p,z,body,h,b,md,rfl,rfl⟩ := f
  obtain ⟨p',z',body',h',b',md',fstEq,aEq⟩ := g
  obtain rfl := (start_inj fstEq).1
  obtain rfl := owner_eq v b b'
  have ct := (pair_inj (hash_inj aEq)).2
  obtain rfl := (pair_inj (pair_inj (senc_inj ct).1).1).2
  rw [mode_eq md md']

private theorem reg_source {ct : Msg} (v : Valid t)
    (out : (∃ ρ, Act.fire r06 ρ ∈ t ∧ ct = ρ "ct2") ∨
           (∃ ρ, Act.fire r15 ρ ∈ t ∧ ct = ρ "ct2")) :
    ∃ c r s hf k u d, Server t c r s hf k u d ct ∧ Seen t (registered c r s hf k u d) := by
  rcases out with ⟨ρ,hm,rfl⟩ | ⟨ρ,hm,rfl⟩
  · exact ⟨ρ "c",ρ "sid",ρ "sid",ρ "hf",ρ "controlKey",ρ "upKey",ρ "downKey",
      (prior v hm).2.2.1,_,hm,List.mem_cons_of_mem _ (List.mem_cons_self ..)⟩
  · exact ⟨ρ "c",ρ "root",ρ "sid2",ρ "hf2",ρ "carrierKey2",ρ "upKey2",ρ "downKey2",
      (prior v hm).2.2.1,_,hm,List.mem_cons_of_mem _ (List.mem_cons_self ..)⟩

theorem completion (v : Valid t) (step : Client t c r s hf k u d) :
    Seen t (registered c r s hf k u d) ∨ Seen t (revealed c) := by
  obtain ⟨m,x,yp,first,a1,⟨_,f⟩,rfl,keys,net⟩ := step
  rcases known_senc_packet v net with kn | ⟨p,ep,es,e⟩ | server
  · obtain ⟨p,z,_,_,b,_,rfl,_⟩ := f
    exact Or.inr (kdf v b .expand (Or.inl rfl) kn)
  · obtain ⟨_,_,_,_,_,_,rfl,_⟩ := f
    exact False.elim (mix_ne_lit _ _ _ (mix_inj (mix_inj (expand_inj e).1).1).1)
  · obtain ⟨c',r',s',hf',k',u',d',⟨n,ep,y,first',a1',g,_,rfl,keys',eq⟩,event⟩ :=
      reg_source v server
    left
    rw [align v f g keys keys' eq]
    exact event

#print axioms MBoxPSK.Shape.server_bind
#print axioms MBoxPSK.Shape.client_bind
#print axioms MBoxPSK.Shape.completion
end MBoxPSK.Shape
