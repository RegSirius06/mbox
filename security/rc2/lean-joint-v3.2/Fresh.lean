import Trace

namespace MBoxPSK

def SlotOK (p c : Nat) (a : Act) : Prop :=
  match a with
  | .fire r ρ =>
    (∀ v ∈ guardedVars r, ρ v ≠ atom p) ∧
    (if r.label = "Provision" then (ρ "~p" = atom p ↔ ρ "~c" = atom c) else True)
  | .nonce n => n ≠ p
  | _ => True

private theorem enabled_mem {t : History} (valid : Valid t) {a : Act} (ha : a ∈ t) :
    ∃ u, Enabled u a := by
  induction valid with
  | nil => cases ha
  | cons _ step ih =>
    rcases List.mem_cons.mp ha with rfl | old
    · exact ⟨_, step⟩
    · exact ih old

-- Across distinct steps, freshness rules out any shared allocated atom.
private theorem unique_alloc {t : History} (valid : Valid t)
    {a b : Act} (ha : a ∈ t) (hb : b ∈ t) {x : Msg} (xa : x ∈ a.alloc) (xb : x ∈ b.alloc) :
    a = b := by
  induction valid with
  | nil => cases ha
  | cons _ step ih =>
    rcases List.mem_cons.mp ha with rfl | olda <;>
      rcases List.mem_cons.mp hb with rfl | oldb
    · rfl
    · exact False.elim (step.fresh x xa b oldb xb)
    · exact False.elim (step.fresh x xb a olda xa)
    · exact ih olda oldb

theorem born_slots {t : History} {c p : Msg} (valid : Valid t) (born : Born t c p) :
    ∃ i j : Nat, p = atom i ∧ c = atom j ∧ i ≠ j ∧ ∀ a ∈ t, SlotOK i j a := by
  obtain ⟨ρ, birth, rfl, rfl⟩ := born
  obtain ⟨_, step⟩ := enabled_mem valid birth
  have ps : ρ "~p" ∈ (Act.fire r01 ρ).alloc := List.mem_map_of_mem (by decide)
  have cs : ρ "~c" ∈ (Act.fire r01 ρ).alloc := List.mem_map_of_mem (by decide)
  obtain ⟨i, hi⟩ := step.atoms _ ps
  obtain ⟨j, hj⟩ := step.atoms _ cs
  have nd := step.distinct
  change [ρ "~c", ρ "~p", ρ "~ident"].Nodup at nd
  simp only [List.nodup_cons, List.mem_cons, List.not_mem_nil, or_false, not_or] at nd
  have cp : ρ "~c" ≠ ρ "~p" := nd.1.1
  have pd : ρ "~p" ≠ ρ "~ident" := nd.2.1
  refine ⟨i, j, hi, hj, fun eq => cp (hj.trans ((congrArg atom eq).symm.trans hi.symm)), ?_⟩
  intro a ha
  by_cases same : a = .fire r01 ρ
  · subst a
    change (∀ v ∈ ["~c", "~ident"], ρ v ≠ atom i) ∧ _
    constructor
    · intro v hv
      simp only [List.mem_cons, List.not_mem_nil, or_false] at hv
      rcases hv with rfl | rfl
      · exact fun h => cp (h.trans hi.symm)
      · exact fun h => pd (hi.trans h.symm)
    · exact if_pos (show r01.label = "Provision" from rfl) |>.mpr ⟨fun _ => hj, fun _ => hi⟩
  have np : atom i ∉ a.alloc := fun h =>
    same (unique_alloc valid ha birth h (hi ▸ ps))
  have nc : atom j ∉ a.alloc := fun h =>
    same (unique_alloc valid ha birth h (hj ▸ cs))
  cases a with
  | nonce n => exact fun h => np (List.mem_singleton.mpr (congrArg atom h.symm))
  | fire r σ =>
    constructor
    · intro v hv h
      have mem : v ∈ r.fresh := by
        unfold guardedVars at hv
        split at hv
        · exact (List.mem_filter.mp hv).1
        · exact hv
      exact np (List.mem_map.mpr ⟨v, mem, h⟩)
    · split
      · next label =>
        obtain ⟨_, en⟩ := enabled_mem valid ha
        have fields : ∀ s ∈ rules, s.label = "Provision" → "~p" ∈ s.fresh ∧ "~c" ∈ s.fresh := by decide
        obtain ⟨pfield, cfield⟩ := fields r en.allowed label
        exact ⟨fun h => False.elim (np (List.mem_map.mpr ⟨_, pfield, h⟩)),
               fun h => False.elim (nc (List.mem_map.mpr ⟨_, cfield, h⟩))⟩
      · trivial
  | _ => trivial

end MBoxPSK
