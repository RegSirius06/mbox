import Knowledge
import Inject

namespace MBoxPSK.Shape

def ctlBody (hf s : Msg) :=
  bin .pair (lit "MBOX-HTTP-CONTROL-V2-NUL-KEY-NUL") (bin .pair hf s)

def exported (ck : Msg) := bin .mac ck (lit "MBOX-NOISE-CONTROL-EXPORT-V1-NUL")

def ctl (ck hf s : Msg) := bin .mac (exported ck) (ctlBody hf s)
def triple (x y z : Msg) := bin .pair x (bin .pair y z)

private theorem known_export {t : History} {ck : Msg} (valid : Valid t)
    (h : Has t (known (exported ck))) : Has t (known ck) := by
  rcases known_mac valid h with g|⟨_,_,_,_,_,e⟩|⟨_,_,_,_,e⟩|⟨_,_,_,_,e⟩|⟨_,_,_,_,e⟩
  · exact g
  all_goals exact False.elim (pair_ne_lit _ _ _ e.symm)

theorem known_control {t : History} {ck hf s : Msg} (valid : Valid t)
    (h : Has t (known (ctl ck hf s))) :
    Has t (known ck) ∨ ∃ c sid, Seen t ⟨"CarrierControlKeyRevealed",false,[c,sid,ctl ck hf s]⟩ := by
  rcases known_mac valid h with g|⟨_,_,g,_⟩|⟨_,_,_,_,e⟩|⟨_,_,_,_,e⟩|⟨_,_,_,_,e⟩
  · exact Or.inl (known_export valid g)
  · exact Or.inr ⟨_,_,g⟩
  all_goals exact False.elim ((by decide : ("MBOX-HTTP-CONTROL-V2-NUL-KEY-NUL" : String) ≠
                            "MBOX/MBD3/LOCAL-BINDING/v1-NUL") (lit_inj (pair_inj e).1))

private theorem bind_inj {a b : Msg} {r s : String} (h : bindMsg r a = bindMsg s b) :
    r = s ∧ a = b :=
  ⟨lit_inj (pair_inj (pair_inj h).2).1,(pair_inj (pair_inj (pair_inj h).2).2).2⟩

private theorem known_bind {t : History} {x y k a : Msg} {role : String} (valid : Valid t)
    (ne : role ≠ "carrier-resume-v2")
    (h : Has t (known (triple x y (bin .mac k (bindMsg role a))))) :
    Has t (known k) ∨
    (role = "client" ∧ ∃ c s, Seen t ⟨"ClientBindProofIssued",false,[c,s,a,k]⟩) ∨
    (role = "server" ∧ ∃ c s, Seen t ⟨"ServerBindAccepted",false,[c,s,a,k]⟩) := by
  rcases known_mac_packet valid h with g|⟨_,_,_,_,_,e⟩|⟨_,_,_,g,e⟩|⟨_,_,_,g,e⟩|⟨_,_,_,_,e⟩
  · exact Or.inl g
  · exact False.elim ((by decide : ("MBOX/MBD3/LOCAL-BINDING/v1-NUL" : String) ≠
                            "MBOX-HTTP-CONTROL-V2-NUL-KEY-NUL") (lit_inj (pair_inj e).1))
  · rw [(bind_inj e).2]
    exact Or.inr (Or.inl ⟨(bind_inj e).1,_,_,g⟩)
  · rw [(bind_inj e).2]
    exact Or.inr (Or.inr ⟨(bind_inj e).1,_,_,g⟩)
  · exact False.elim (ne (lit_inj (pair_inj (pair_inj e).2).1))

theorem known_bind_client {t : History} {r a ck hf : Msg} (valid : Valid t)
    (h : Has t (known (triple r a (bin .mac (ctl ck hf r) (bindMsg "client" a))))) :
    Has t (known (ctl ck hf r)) ∨
    ∃ c s, Seen t ⟨"ClientBindProofIssued",false,[c,s,a,ctl ck hf r]⟩ := by
  rcases known_bind valid (by decide : ("client" : String) ≠ "carrier-resume-v2") h with g|⟨_,g⟩|⟨e,_⟩
  · exact Or.inl g
  · exact Or.inr g
  · contradiction

theorem known_bind_server {t : History} {r a ck hf : Msg} (valid : Valid t)
    (h : Has t (known (triple r a (bin .mac (ctl ck hf r) (bindMsg "server" a))))) :
    Has t (known (ctl ck hf r)) ∨
    ∃ c s, Seen t ⟨"ServerBindAccepted",false,[c,s,a,ctl ck hf r]⟩ := by
  rcases known_bind valid (by decide : ("server" : String) ≠ "carrier-resume-v2") h with g|⟨e,_⟩|⟨_,g⟩
  · exact Or.inl g
  · contradiction
  · exact Or.inr g

#print axioms MBoxPSK.Shape.known_control
#print axioms MBoxPSK.Shape.known_bind_client
#print axioms MBoxPSK.Shape.known_bind_server

end MBoxPSK.Shape
