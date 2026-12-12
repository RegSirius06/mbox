import Trace

namespace MBoxPSK

/- The tag index is computed from all rule schemas. Keeping only the first
   field for credential provenance avoids expanding handshake expressions. -/
private abbrev Source := RuleSchema → List (Fact (Term String))

private def producers (src : Source) (tag : String) : List RuleSchema :=
  rules.filter fun r => (src r).any fun f => f.tag == tag

private theorem unique_producer {r target : RuleSchema} {ρ : Env} {tag : String}
    {src : Source} (hr : r ∈ rules) (unique : producers src tag = [target])
    {f : Item} (hf : f ∈ instantiate (inst ρ) (src r)) (ht : f.tag = tag) : r = target := by
  obtain ⟨g, hg, rfl⟩ := List.mem_map.mp hf
  have hm : r ∈ producers src tag :=
    List.mem_filter.mpr ⟨hr, List.any_eq_true.mpr ⟨g, hg, beq_iff_eq.mpr ht⟩⟩
  rw [unique] at hm
  exact List.mem_singleton.mp hm

private theorem earlier_step {t : History} {a : Act} (valid : Valid t) (ha : a ∈ t) :
    a.allowed ∧ ∀ f ∈ a.needs, Has t f := by
  induction valid with
  | nil => cases ha
  | @cons t b _ step ih =>
    have lift {f : Item} : Has t f → Has (b::t) f := by
      rintro ⟨u, hu, hg⟩
      exact ⟨u, List.mem_cons_of_mem _ hu, hg⟩
    rcases List.mem_cons.mp ha with rfl | old
    · exact ⟨step.allowed, fun f hf => lift (step.pre f hf)⟩
    · obtain ⟨ok, pre⟩ := ih old
      exact ⟨ok, fun f hf => lift (pre f hf)⟩

private def field (f : Item) := (f.tag, f.args.head?)

private theorem prior_producer {t : History} {tag : String} {c : Msg} {target : RuleSchema}
    (valid : Valid t) (unique : producers modelPost tag = [target])
    (internal : tag ≠ "Known") {f : Item} (hf : Has t f) (ht : field f = (tag, some c)) :
    ∃ ρ, Act.fire target ρ ∈ t ∧ (tag, some c) ∈ (Act.fire target ρ).gives.map field := by
  obtain ⟨a, ha, hout⟩ := hf
  have hh : f.tag = tag := congrArg Prod.fst ht
  cases a with
  | fire r ρ =>
    have hr := unique_producer (r := r) (ρ := ρ) (earlier_step valid ha).1 unique hout hh
    subst r
    exact ⟨ρ, ha, List.mem_map.mpr ⟨f, hout, ht⟩⟩
  | _ =>
    simp only [Act.gives, List.mem_singleton] at hout
    subst f
    exact False.elim (internal hh.symm)

private theorem pending_born {t : History} (valid : Valid t) (ρ : Env)
    (step : Enabled t (.fire r14 ρ)) : ∃ p, Born t (ρ "c") p := by
  have pending := step.pre _ (List.head_mem (l := (Act.fire r14 ρ).needs) (by simp [Act.needs, instantiate, modelPre, r14]))
  obtain ⟨σ, ha, hc⟩ := prior_producer (tag := "PendingResume") (target := r13)
    (c := ρ "c") valid (by rfl) (by decide) pending rfl
  change ("PendingResume", some (ρ "c")) ∈ [("PendingResume", some (σ "c"))] at hc
  have hσ : ρ "c" = σ "c" := Option.some.inj (congrArg Prod.snd (List.mem_singleton.mp hc))
  have cred := (earlier_step valid ha).2 _ (List.head_mem (l := (Act.fire r13 σ).needs) (by simp [Act.needs, instantiate, modelPre, r13]))
  obtain ⟨τ, hb, hd⟩ := prior_producer (tag := "ServerCred") (target := r01)
    (c := σ "c") valid (by rfl) (by decide) cred rfl
  change ("ServerCred", some (σ "c")) ∈ [("Cred", some (τ "~c")), ("ServerCred", some (τ "~c")),
    ("Known", some (bin .pair (τ "~c") (bin .exp (lit "g") (τ "s")))), ("Known", some (τ "~ident"))] at hd
  simp at hd
  exact ⟨τ "~p", τ, hb, hd.symm.trans hσ.symm, rfl⟩

theorem authorization_source {t : History} {a : Act} {c root ep rk : Msg}
    (valid : Valid t) (step : Enabled t a) (ha : authorized c root ep rk ∈ a.events) :
    (∃ p, Born t c p) ∧ ∃ (ρ : Env), a = .fire r14 ρ ∧ ρ "c" = c ∧
      ρ "root" = root ∧ ρ "xpub" = ep ∧ ρ "rootKey" = rk := by
  cases a with
  | fire r ρ =>
    have hr := unique_producer (r := r) (ρ := ρ) (src := RuleSchema.actions)
      (tag := "ResumeAuthorized") (target := r14) step.allowed (by rfl) ha rfl
    subst r
    change authorized c root ep rk ∈ [authorized (ρ "c") (ρ "root") (ρ "xpub") (ρ "rootKey")] at ha
    simp [authorized] at ha
    obtain ⟨rfl, rfl, rfl, rfl⟩ := ha
    exact ⟨pending_born valid ρ step, ρ, rfl, rfl, rfl, rfl, rfl⟩
  | _ => cases ha

end MBoxPSK
