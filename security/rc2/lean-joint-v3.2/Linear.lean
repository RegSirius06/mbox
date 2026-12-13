import Authorization

namespace MBoxPSK
namespace Linear

/- Normalize network messages to reusable knowledge. Freshness is checked
   on allocation. Internal facts retain the original persistence flag.
   We represent a multiset by a list modulo permutation. -/
def store (x : Item) : Item :=
  if x.tag = "In" ∨ x.tag = "Out" ∨ x.tag = "Known" then
    ⟨"Known", true, x.args⟩
  else x

def need (a : Act) : List Item :=
  match a with
  | .fire r ρ => (instantiate (inst ρ) (r.pre.filter fun f => f.tag != "Fr")).map store
  | _ => a.needs.map store

def give (a : Act) : List Item :=
  match a with
  | .fire r ρ => (instantiate (inst ρ) r.post).map store
  | _ => a.gives.map store

def spend (a : Act) := (need a).filter fun f => !f.persistent
def keep (a : Act) := (need a).filter fun f => f.persistent

structure Move (t : History) (a : Act) (stock rest : List Item) : Prop where
  allowed : a.allowed
  atoms : ∀ x ∈ a.alloc, IsAtom x
  distinct : a.alloc.Nodup
  fresh : ∀ x ∈ a.alloc, ∀ b ∈ t, x ∉ b.alloc
  consume : stock.Perm (spend a ++ rest)
  read : ∀ f ∈ keep a, f ∈ rest

inductive Exec : History → List Item → Prop where
  | nil : Exec [] []
  | cons {t a stock rest} (past : Exec t stock) (move : Move t a stock rest) :
      Exec (a::t) (give a ++ rest)

private theorem store_map (ρ : Env) (fs : List (Fact (Term String))) :
    ((instantiate (inst ρ) fs).map store).map networkFact =
      instantiate (inst ρ) (fs.map networkFact) := by
  induction fs with
  | nil => rfl
  | cons f fs ih =>
    have h : networkFact (store (fmap (inst ρ) f)) = fmap (inst ρ) (networkFact f) := by
      by_cases hn : f.tag = "In" ∨ f.tag = "Out"
      · rcases hn with e|e <;> simp [store, fmap, networkFact, e]
      · by_cases hk : f.tag = "Known"
        · simp [store, fmap, networkFact, hk]
        · simp [store, fmap, networkFact, hn, hk]
    simp only [instantiate, List.map_cons] at ih ⊢
    rw [h,ih]

theorem need_map (a : Act) : (need a).map networkFact = a.needs := by
  cases a with
  | fire r ρ => exact store_map ρ _
  | _ => rfl

theorem give_map (a : Act) : (give a).map networkFact = a.gives := by
  cases a with
  | fire r ρ => exact store_map ρ _
  | _ => rfl

theorem simulation {t stock} (h : Exec t stock) :
    Valid t ∧ ∀ f ∈ stock, Has t (networkFact f) := by
  induction h with
  | nil => exact ⟨.nil, by simp⟩
  | @cons t a stock rest _ move ih =>
    have old {f : Item} (hf : f ∈ rest) := ih.2 f
      (move.consume.mem_iff.mpr (List.mem_append_right _ hf))
    refine ⟨.cons ih.1 ⟨move.allowed, ?_, move.atoms, move.distinct, move.fresh⟩, ?_⟩
    · intro f hf
      rw [← need_map] at hf
      obtain ⟨x,hx,rfl⟩ := List.mem_map.mp hf
      cases he : x.persistent with
      | true => exact old (move.read x (List.mem_filter.mpr ⟨hx,he⟩))
      | false =>
        have mem : x ∈ spend a := List.mem_filter.mpr ⟨hx,by simp [he]⟩
        exact ih.2 x (move.consume.mem_iff.mpr (List.mem_append_left _ mem))
    · intro f hf
      rcases List.mem_append.mp hf with newf | oldf
      · exact ⟨a, List.mem_cons_self .., (give_map a) ▸ List.mem_map_of_mem newf⟩
      · obtain ⟨b,hb,hout⟩ := old oldf
        exact ⟨b,List.mem_cons_of_mem _ hb,hout⟩

end Linear

-- Every occurrence, including a non-final event of a longer trace.
-- History is reversed, so "before" is exactly the strictly earlier prefix.
theorem joint_resume_authorization_origin {later before : History} {a : Act}
    {stock : List Item} {c root ep rk : Msg}
    (run : Linear.Exec (later ++ a :: before) stock)
    (event : authorized c root ep rk ∈ a.events) :
    Seen before (issued c root ep rk) ∨ Seen before (revealed c) := by
  have v := (Linear.simulation run).1
  clear run
  induction later with
  | nil =>
    cases v with
    | cons prev step => exact resume_origin prev step event
  | cons _ _ ih =>
    cases v with
    | cons prev _ => exact ih prev


-- A finite event log omits some fresh name. We may choose this dummy
-- root to use the joint invariant with no condition on previous RESUME.
private theorem outside (xs : List Msg) : ∃ k : Nat, ∀ n ≥ k, atom n ∉ xs := by
  induction xs with
  | nil => exact ⟨0,fun _ _ => List.not_mem_nil⟩
  | cons a xs ih =>
    obtain ⟨k,hk⟩ := ih
    by_cases h : IsAtom a
    · obtain ⟨m,rfl⟩ := h
      refine ⟨max k (m+1), ?_⟩
      intro n hn hm
      rcases List.mem_cons.mp hm with e | old
      · have := atom_inj e
        omega
      · exact hk n (by omega) old
    · refine ⟨k, ?_⟩
      intro n hn hm
      rcases List.mem_cons.mp hm with e | old
      · exact h ⟨n,e.symm⟩
      · exact hk n hn old

private theorem earlier_valid {later before : History} (h : Valid (later ++ before)) :
    Valid before := by
  induction later with
  | nil => exact h
  | cons _ _ ih =>
    cases h with
    | cons prev _ => exact ih prev

-- For a credential allocated anywhere in the execution, even after the
-- observation, knowing any such KDF tree in a prefix implies a PSK reveal
-- in that prefix. No guard hypotheses and no prohibition of RESUME.
theorem linear_kdf_origin {later before : History} {stock : List Item}
    {p c : Nat} {t : Term Nat}
    (run : Linear.Exec (later ++ before) stock)
    (born : Born (later ++ before) (atom c) (atom p))
    (tree : FromPSK p t) (seen : Has before (known (q t))) :
    Seen before (revealed (atom c)) := by
  have v := (Linear.simulation run).1
  obtain ⟨i,j,hp,hc,ne,slots⟩ := born_slots v born
  obtain rfl := atom_inj hp
  obtain rfl := atom_inj hc
  let fields := before.flatMap (fun a => a.events.flatMap Fact.args)
  obtain ⟨k,hk⟩ := outside fields
  let d : Target := ⟨p,c,atom k,q .unit,q .unit⟩
  have quiet : ¬ Seen before d.issue := by
    rintro ⟨a,ha,he⟩
    exact hk k (Nat.le_refl k) (List.mem_flatMap.mpr ⟨a,ha,List.mem_flatMap.mpr
      ⟨d.issue,he,List.mem_cons_of_mem _ (List.mem_cons_self ..)⟩⟩)
  apply Classical.byContradiction
  intro clean
  have inv := d.invariant (earlier_valid v) ne
    (fun a ha => slots a (List.mem_append_right _ ha)) quiet clean
  exact derived_not_good ne tree ((known_good _).mp (inv _ seen).1)

#print axioms MBoxPSK.linear_kdf_origin
#print axioms MBoxPSK.Linear.simulation
#print axioms MBoxPSK.joint_resume_authorization_origin
end MBoxPSK
