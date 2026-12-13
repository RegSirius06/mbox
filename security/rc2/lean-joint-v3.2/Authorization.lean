import Rules
import Base
import Origin

namespace MBoxPSK
set_option maxHeartbeats 1600000
set_option maxRecDepth 8192
namespace Target
variable (d : Target)

def Both (f : Item) := GoodFact (fmap (val d.p d.c) f) ∧ d.Extra f

private theorem extra_step {a : Act} (ne : d.p ≠ d.c) (ok : a.allowed)
    (atoms : ∀ x ∈ a.alloc, IsAtom x) (slot : SlotOK d.p d.c a)
    (absence : d.issue ∉ a.events) (check : d.Check a.needs)
    (pre : ∀ f ∈ a.needs, GoodFact (fmap (val d.p d.c) f)) : d.Check a.gives := by
  cases a with
  | fire r ρ =>
    exact d.all_local ne r ok ρ (fun v hv => atoms _ (List.mem_map_of_mem hv)) slot absence check
  | nonce n => exact ⟨clear_atom _ _, True.intro⟩
  | pub s => exact ⟨clear_lit _ _, True.intro⟩
  | unit => exact ⟨clear_unit _, True.intro⟩
  | neutral => exact ⟨clear_neutral _, True.intro⟩
  | unary op x => exact ⟨clear_un _ op check.1, True.intro⟩
  | binary op x y =>
    have hy : d.safeKey y := (known_good _).mp
      (pre (known y) (List.mem_cons_of_mem _ (List.mem_cons_self ..)))
    exact ⟨clear_bin _ op check.1 check.2.1 (fun _ flagged => flagged.1 hy), True.intro⟩

-- Induct over the actual prefix. A secret slot and the ciphertext bit are
-- tracked together. Nothing here assumes a packet's origin or secrecy.
theorem invariant {t : History} (valid : Valid t) (ne : d.p ≠ d.c)
    (slots : ∀ a ∈ t, SlotOK d.p d.c a)
    (quiet : ¬ Seen t d.issue) (cleanPSK : ¬ Seen t d.leak) :
    ∀ f, Has t f → d.Both f := by
  induction valid with
  | nil =>
    rintro f ⟨a,ha,_⟩
    cases ha
  | @cons past a _ step ih =>
    have prev := ih (fun b hb => slots b (List.mem_cons_of_mem a hb))
      (fun ⟨b,hb,he⟩ => quiet ⟨b,List.mem_cons_of_mem a hb,he⟩)
      (fun ⟨b,hb,he⟩ => cleanPSK ⟨b,List.mem_cons_of_mem a hb,he⟩)
    have pre (f) (hf : f ∈ a.needs) := prev f (step.pre f hf)
    have check := (d.check_iff _).mpr (fun f hf => (pre f hf).2)
    have slot := slots a (List.mem_cons_self ..)
    have base := d.base_step step.allowed step.atoms slot
      (fun he => cleanPSK ⟨a,List.mem_cons_self ..,he⟩) check (fun f hf => (pre f hf).1)
    have extra := d.extra_step ne step.allowed step.atoms slot
      (fun he => quiet ⟨a,List.mem_cons_self ..,he⟩) check (fun f hf => (pre f hf).1)
    rintro f ⟨b,hb,hf⟩
    rcases List.mem_cons.mp hb with rfl | old
    · exact ⟨base f hf, (d.check_iff _).mp extra f hf⟩
    · exact prev f ⟨b,old,hf⟩

end Target

-- The two alternatives refer strictly to the prefix before authorization.
-- No exclusion of static-key or carrier control-key disclosure is needed.
theorem resume_origin {t : History} {a : Act} {c root ep rk : Msg}
    (valid : Valid t) (step : Enabled t a) (ha : authorized c root ep rk ∈ a.events) :
    Seen t (issued c root ep rk) ∨ Seen t (revealed c) := by
  obtain ⟨⟨p,born⟩,ρ,rfl,hc,hr,he,hk⟩ := authorization_source valid step ha
  obtain ⟨i,j,rfl,rfl,ne,slots⟩ := born_slots valid born
  let d : Target := ⟨i,j,root,ep,rk⟩
  by_cases issuedBefore : Seen t d.issue
  · exact Or.inl issuedBefore
  by_cases disclosed : Seen t d.leak
  · exact Or.inr disclosed
  have inv := d.invariant valid ne slots issuedBefore disclosed
  exact False.elim (d.block_authorization hc hr he hk
    ((d.check_iff _).mpr (fun f hf => (inv f (step.pre f hf)).2)))

#print axioms MBoxPSK.born_slots
#print axioms MBoxPSK.authorization_source
#print axioms MBoxPSK.Target.all_local
#print axioms MBoxPSK.Target.invariant
#print axioms MBoxPSK.resume_origin
end MBoxPSK
