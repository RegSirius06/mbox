import Certificate
import Formula

namespace MBoxPSK.Source
open Ground Syntax Syntax.Form

def Holds (entry : Interpreted) : Prop :=
  match entry.2.1 with
  | .universal => ∀ {L st ledger}, Exec L st ledger → entry.2.2 (At L)
  | .existential => ∃ L st ledger, Exec L st ledger ∧ entry.2.2 (At L)

private theorem checked : ∀ c ∈ targets, Holds c := by
  simp only [targets, List.forall_mem_cons, List.forall_mem_nil, and_true]
  exact ⟨fun h => (safety h).server, fun h => (safety h).client,
    fun h => (safety h).scope, fun h => (safety h).disjoint,
    fun h => (safety h).matching, joint_honest_resume_reachable,
    fun h => (safety h).authorization, fun h => (safety h).bind,
    fun h => (safety h).completion, fun h => (safety h).control,
    fun h => (safety h).directional, fun h => (safety h).chain,by simp⟩

-- This statement covers each input lemma, not just a list of theorem names.
theorem all_claims : ∀ text ∈ sections, ∃ claim, interpret text = some claim ∧ Holds claim := by
  intro text hm
  have h : interpret text ∈ sections.map interpret := List.mem_map_of_mem hm
  rw [exactFormulas.2.2] at h
  obtain ⟨entry,he,eq⟩ := List.mem_map.mp h
  exact ⟨entry,eq.symm,checked entry he⟩

theorem verified_theory :
    input = String.mk ((block0 :: ruleTexts ++ [block18]).flatMap String.toList) ∧
    ruleTexts.length = 17 ∧ ruleTexts.map parse = rules.map some ∧
    block18 = String.mk ((c0 :: sections ++ ["\nend\n"]).flatMap String.toList) ∧
    sections.length = 12 ∧ sections.map interpret = targets.map some ∧
    (∀ text ∈ sections, ∃ claim, interpret text = some claim ∧ Holds claim) :=
  ⟨exactInput,rfl,exactRules,exactFormulas.1,rfl,exactFormulas.2.2,all_claims⟩

#print axioms MBoxPSK.Source.all_claims
#print axioms MBoxPSK.Source.verified_theory
end MBoxPSK.Source
