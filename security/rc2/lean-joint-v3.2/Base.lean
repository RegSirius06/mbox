import Packet
import Fresh

namespace MBoxPSK.Target

variable (d : Target)

private theorem val_inst (ρ : Env) (t : Term String) :
    val d.p d.c (inst ρ t) = eval (fun v => val d.p d.c (ρ v)) t := by
  induction t with
  | unary op x ih => simp only [inst, eval, val_un, ih]
  | binary op x y ihx ihy => simp only [inst, eval, val_bin, ihx, ihy]
  | _ => rfl

private theorem good_inst (ρ : Env) (fs : List (Fact (Term String))) :
    (∀ f ∈ instantiate (inst ρ) fs, GoodFact (fmap (val d.p d.c) f)) ↔
    AllGood (instantiate (eval (fun v => val d.p d.c (ρ v))) fs) := by
  simp only [allGood_iff, instantiate, List.forall_mem_map, fmap_comp, val_inst]

-- Recover the guards needed by the previously checked 17-rule invariant.
-- Only RevealPSK requires information about an inherited (non-fresh) field.
private theorem fire_guard {r : RuleSchema} {ρ : Env}
    (ok : r ∈ rules) (atoms : ∀ x ∈ (Act.fire r ρ).alloc, IsAtom x)
    (slot : SlotOK d.p d.c (.fire r ρ)) (leak : d.leak ∉ (Act.fire r ρ).events)
    (check : d.Check (Act.fire r ρ).needs) :
    GuardGood r (fun v => val d.p d.c (ρ v)) := by
  have fresh (v : String) (mem : v ∈ r.fresh) (hne : ρ v ≠ atom d.p) :
      Good (val d.p d.c (ρ v)) := by
    obtain ⟨n, hn⟩ := atoms (ρ v) (List.mem_map_of_mem mem)
    rw [hn]
    exact color_other_good (fun eq => hne (hn.trans (congrArg atom eq)))
  refine ⟨?_, ?_, ?_⟩
  · intro v hv
    apply fresh v _ (slot.1 v hv)
    unfold guardedVars at hv
    split at hv
    · exact (List.mem_filter.mp hv).1
    · exact hv
  · split
    · next label =>
      have fields : ∀ s ∈ rules, s.label = "Provision" →
          "~p" ∈ s.fresh ∧ "~c" ∈ guardedVars s := by decide
      obtain ⟨hp, hc⟩ := fields r ok label
      by_cases eq : ρ "~p" = atom d.p
      · have clientEq := ((if_pos label).mp slot.2).mp eq
        have ne : d.p ≠ d.c := fun h =>
          slot.1 _ hc (clientEq.trans (congrArg atom h.symm))
        right
        change val d.p d.c (ρ "~c") = owner
        rw [clientEq]
        exact color_client ne
      · exact Or.inl (fresh _ hp eq)
    · trivial
  · split
    · next label =>
      have onlyReveal : ∀ s ∈ rules, s.label = "RevealPSK" → s = r02 := by decide
      have hr := onlyReveal r ok label
      subst r
      have who : IsAtom (ρ "c") := check.1.1
      obtain ⟨n, hn⟩ := who
      have ne : n ≠ d.c := by
        intro he
        apply leak
        change revealed (atom d.c) ∈ [revealed (ρ "c")]
        rw [hn, he]
        exact List.mem_singleton.mpr rfl
      change val d.p d.c (ρ "c") ≠ owner
      rw [hn]
      exact color_other_not_owner ne
    · trivial

private theorem good_known_val (x : Msg) :
    GoodFact (fmap (val d.p d.c) (known x)) ↔ Good (val d.p d.c x) :=
  known_good _

theorem base_step {a : Act} (ok : a.allowed) (atoms : ∀ x ∈ a.alloc, IsAtom x)
    (slot : SlotOK d.p d.c a) (leak : d.leak ∉ a.events) (check : d.Check a.needs)
    (pre : ∀ f ∈ a.needs, GoodFact (fmap (val d.p d.c) f)) :
    ∀ f ∈ a.gives, GoodFact (fmap (val d.p d.c) f) := by
  cases a with
  | fire r ρ =>
    exact (d.good_inst ρ (modelPost r)).mpr
      (allRulesSafe r ok _ (d.fire_guard ok atoms slot leak check)
        ((d.good_inst ρ (modelPre r)).mp pre))
  | nonce n =>
    simp only [Act.gives, List.forall_mem_singleton, good_known_val]
    exact color_other_good slot
  | unary op x =>
    simp only [Act.needs, Act.gives, List.forall_mem_singleton, good_known_val, val_un] at pre ⊢
    exact good_unary op pre
  | binary op x y =>
    simp only [Act.needs, Act.gives, List.forall_mem_singleton, List.forall_mem_cons,
      good_known_val, val_bin] at pre ⊢
    exact good_binary op pre.1 pre.2
  | _ =>
    simp only [Act.gives, List.forall_mem_singleton, good_known_val]
    exact good_zero

end MBoxPSK.Target
