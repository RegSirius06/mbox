import Trace
import Marker

namespace MBoxPSK
set_option maxRecDepth 8192
set_option maxHeartbeats 2000000

structure Target where
  p : Nat
  c : Nat
  root : Msg
  ep : Msg
  rk : Msg

def token (root ep rk : Msg) :=
  bin .mac rk (bin .pair (lit "MBOX/MBD3/LOCAL-BINDING/v1-NUL")
    (bin .pair (lit "carrier-resume-v2") (bin .pair (lit "NUL") (bin .pair root ep))))

def packet (id root proof h : Msg) :=
  bin .pair (bin .pair (lit "MBD3") (bin .pair id (bin .pair root proof))) h

def shortPacket (id h : Msg) :=
  bin .pair (bin .pair (lit "MBD3") id) h

def kOne (psk ep es : Msg) :=
  bin .expand (bin .mix (bin .mix (lit "Noise_NKpsk0_25519_AESGCM_SHA256") psk) ep) es

namespace Target
variable (d : Target)
def client := atom d.c
def proof := token d.root d.ep d.rk
def issue := issued d.client d.root d.ep d.rk
def leak := revealed d.client
def safeKey (k : Msg) := Good (val d.p d.c k)
def flag (m k : Msg) : Prop :=
  ¬ d.safeKey k ∧ ∃ id h, m = packet id d.root d.proof h
def clean := Clear d.flag

def Identifies (who key : Msg) : Prop :=
  IsAtom who ∧ IsAtom key ∧ (key = atom d.p ↔ who = d.client)

theorem cleanAtom {x : Msg} (h : IsAtom x) : d.clean x := by
  obtain ⟨i,rfl⟩ := h
  exact clear_atom _ _

theorem cleanPublic (x : Msg) : d.clean (bin .exp (lit "g") x) :=
  (clear_exp _ _ _).mpr (clear_lit _ _)

theorem cleanPair {x y : Msg} (hx : d.clean x) (hy : d.clean y) :
    d.clean (bin .pair x y) := (clear_pair _ _ _).mpr ⟨hx,hy⟩

theorem parts {x y : Msg} (h : d.clean (bin .pair x y)) :
    d.clean x ∧ d.clean y := (clear_pair _ _ _).mp h

theorem cleanShort {id : Msg} (h : IsAtom id) (u k : Msg) :
    d.clean (bin .senc (shortPacket id (un .hash u)) k) := by
  apply (clear_senc _ _ _).mpr
  refine ⟨d.cleanPair (d.cleanPair (clear_lit _ _) (d.cleanAtom h)) (clear_hash _ _), ?_⟩
  rintro ⟨_,i,j,e⟩
  have cmp := (pair_inj (pair_inj e).1).2
  obtain ⟨n,rfl⟩ := h
  exact atom_ne_pair n _ _ cmp

theorem noForge {id h k : Msg} (hc : d.clean (bin .senc (packet id d.root d.proof h) k)) :
    d.safeKey k := by
  apply Classical.byContradiction
  intro hn
  exact ((clear_senc _ _ _).mp hc).2 ⟨hn,id,h,rfl⟩

theorem ownKey (ep es : Msg) (hne : d.p ≠ d.c) :
    ¬ d.safeKey (kOne (atom d.p) ep es) := by
  unfold kOne safeKey
  simp only [val_bin, apB, pair_good]
  intro h
  have g : Good (color d.p d.c d.p) := h.1.1.2
  rw [color_psk hne] at g
  exact not_good_secret g

-- If a marked first packet is output by ClientResumeOpen, it belongs
-- to the selected client and its MAC fixes the entire authorization tuple.
theorem cleanResume {who psk id root rk rs : Msg} (x u : Msg)
    (link : d.Identifies who psk) (hrs : d.safeKey rs)
    (hi : IsAtom id) (hr : d.clean root)
    (absent : issued who root (bin .exp (lit "g") x) rk ≠ d.issue) :
    d.clean (bin .senc
      (packet id root (token root (bin .exp (lit "g") x) rk) (un .hash u))
      (kOne psk (bin .exp (lit "g") x) (bin .exp rs x))) := by
  apply (clear_senc _ _ _).mpr
  refine ⟨d.cleanPair (d.cleanPair (clear_lit _ _)
    (d.cleanPair (d.cleanAtom hi) (d.cleanPair hr (clear_mac _ _ _)))) (clear_hash _ _), ?_⟩
  rintro ⟨bad,i,j,e⟩
  have hc : who = d.client := by
    apply link.2.2.mp
    obtain ⟨n,rfl⟩ := link.2.1
    by_cases hn : n = d.p
    · rw [hn]
    exfalso
    apply bad
    unfold kOne safeKey
    simp only [val_bin, apB, pair_good]
    exact ⟨⟨⟨good_zero,color_other_good hn⟩,good_zero⟩,hrs⟩
  have em := pair_inj (pair_inj (pair_inj (pair_inj e).1).2).2
  have hm := mac_inj em.2
  have he := (pair_inj (pair_inj (pair_inj (pair_inj hm.2).2).2).2).2
  exact absent (by rw [hc, em.1, he, hm.1]; rfl)

-- Only the extra fields used in the packet argument are constrained.
def Extra (f : Item) : Prop :=
  match f.tag, f.args with
  | "Known", [m] => d.clean m
  | "Origin", [s] => IsAtom s
  | "Cred", [c,rs,p,id] => d.Identifies c p ∧ IsAtom id ∧ d.safeKey rs
  | "ServerCred", [c,_,p,_] => d.Identifies c p
  | "PendingInitialRoot", [c,sid,y,_,k,_,_,_,ct] =>
    d.clean c ∧ d.clean sid ∧ d.clean y ∧ d.clean k ∧ d.clean ct
  | "PendingResume", [c,r,x,m,_,sid,y,_,k,_,_,ct] =>
    d.clean c ∧ d.clean sid ∧ d.clean y ∧ d.clean k ∧ d.clean ct ∧
    (c = d.client → r = d.root → x = d.ep → m ≠ d.proof)
  | "AuthorizedResume", [c,_,_,_,_,sid,y,_,k,_,_,ct] =>
    d.clean c ∧ d.clean sid ∧ d.clean y ∧ d.clean k ∧ d.clean ct
  | "ServerCarrierKey", [_,_,k,_,_] => d.clean k
  | "ServerRootPending", [_,root,_,_,_,_] => d.clean root
  | "ClientRootPending", [_,root,_,_,_,_] => d.clean root
  | "ClientBindSent", [_,root,_,_,_,_,_] => d.clean root
  | "ClientRootBound", [_,root,_,_,_,_,_] => d.clean root
  | _, _ => True

def Check : List Item → Prop
  | [] => True
  | f :: fs => d.Extra f ∧ Check fs

theorem check_iff (fs : List Item) : d.Check fs ↔ ∀ f ∈ fs, d.Extra f := by
  induction fs with
  | nil => simp [Check]
  | cons a xs ih => simp only [Check, ih, List.forall_mem_cons]

end Target
end MBoxPSK
