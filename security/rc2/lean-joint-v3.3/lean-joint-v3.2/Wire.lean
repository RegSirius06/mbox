import Linear

namespace MBoxPSK.Wire
set_option maxHeartbeats 3000000
set_option maxRecDepth 8192

/-! Explicit network and separate freshness semantics for the 17 original rule
schemas. `Known` conservatively merges KU and KD and forgets solver tags.
Receive/send are separate transitions; neither creates knowledge from nothing.
No bound, trace restriction or cryptographic premise is used. This is a
formal source-shaped MSR model, NOT a mechanized import of Tamarin's kernel. -/

def rawKnown (m : Msg) : Item := ⟨"Known", true, [m]⟩
def outgoing (m : Msg) : Item := ⟨"Out", false, [m]⟩
def incoming (m : Msg) : Item := ⟨"In", false, [m]⟩
def kEvent (m : Msg) : Item := ⟨"K", false, [m]⟩

-- Keep In/Out and persistence of every original protocol fact.
def coreNeed : Act → List Item
  | .fire r ρ => instantiate (inst ρ) (r.pre.filter fun f => f.tag != "Fr")
  | a => Linear.need a

def coreGive : Act → List Item
  | .fire r ρ => instantiate (inst ρ) r.post
  | a => Linear.give a

private theorem net_inst (ρ : Env) (fs : List (Fact (Term String))) :
    (instantiate (inst ρ) fs).map networkFact =
      instantiate (inst ρ) (fs.map networkFact) := by
  induction fs with
  | nil => rfl
  | cons f fs ih =>
    have h : networkFact (fmap (inst ρ) f) = fmap (inst ρ) (networkFact f) := by
      cases f
      rfl
    simp only [instantiate, List.map_cons] at ih ⊢
    rw [h, ih]

theorem core_need_map (a : Act) : (coreNeed a).map networkFact = a.needs := by
  cases a with
  | fire r ρ => exact net_inst ρ _
  | _ => rfl

theorem core_give_map (a : Act) : (coreGive a).map networkFact = a.gives := by
  cases a with
  | fire r ρ => exact net_inst ρ _
  | _ => rfl

inductive Action where
  | generate (n : Nat)
  | execute (a : Act)
  | receive (m : Msg)
  | send (m : Msg)

abbrev RawTrace := List Action

def Action.events : Action → List Item
  | .execute a => a.events
  | .send m => [kEvent m]
  | _ => []

def project : RawTrace → History
  | [] => []
  | .execute a :: xs => a :: project xs
  | _ :: xs => project xs

-- A raw move consumes exactly the linear premises, reads persistent ones,
-- and leaves an arbitrary multiset of unused facts.
structure Move (stock rest needs : List Item) : Prop where
  consume : stock.Perm (needs.filter (fun f => !f.persistent) ++ rest)
  read : ∀ f ∈ needs.filter (fun f => f.persistent), f ∈ rest

private theorem Move.rest_mem {stock rest needs : List Item} (h : Move stock rest needs)
    {f : Item} (hf : f ∈ rest) : f ∈ stock :=
  h.consume.mem_iff.mpr (List.mem_append_right _ hf)

private theorem Move.need_mem {stock rest needs : List Item} (h : Move stock rest needs)
    {f : Item} (hf : f ∈ needs) : f ∈ stock := by
  cases he : f.persistent with
  | true => exact h.rest_mem (h.read f (List.mem_filter.mpr ⟨hf,he⟩))
  | false =>
    have hm : f ∈ needs.filter (fun f => !f.persistent) := List.mem_filter.mpr ⟨hf,by simp [he]⟩
    exact h.consume.mem_iff.mpr (List.mem_append_left _ hm)

-- `available` is the multiset of unspent Fr tokens; `allocated` is the
-- global ledger. Freshness is checked on generation, not on delivery/use.
-- Each .execute consumes a.alloc tokens, including adversary .nonce.
inductive Exec : RawTrace → List Item → List Msg → List Msg → Prop where
  | nil : Exec [] [] [] []
  | generate {t stock available allocated} (n : Nat)
      (past : Exec t stock available allocated) (fresh : atom n ∉ allocated) :
      Exec (.generate n :: t) stock (atom n :: available) (atom n :: allocated)
  | execute {t stock available allocated a rest left}
      (past : Exec t stock available allocated) (allowed : a.allowed)
      (atoms : ∀ x ∈ a.alloc, IsAtom x)
      (tokens : available.Perm (a.alloc ++ left))
      (move : Move stock rest (coreNeed a)) :
      Exec (.execute a :: t) (coreGive a ++ rest) left allocated
  | receive {t stock available allocated m rest}
      (past : Exec t stock available allocated) (move : Move stock rest [outgoing m]) :
      Exec (.receive m :: t) (rawKnown m :: rest) available allocated
  | send {t stock available allocated m rest}
      (past : Exec t stock available allocated) (move : Move stock rest [rawKnown m]) :
      Exec (.send m :: t) (incoming m :: rest) available allocated

private theorem nodup_split {A : Type} {xs ys : List A} (h : (xs ++ ys).Nodup) :
    xs.Nodup ∧ ys.Nodup ∧ ∀ x ∈ xs, x ∉ ys := by
  induction xs with
  | nil => exact ⟨by simp, h, by simp⟩
  | cons x xs ih =>
    change (x :: (xs ++ ys)).Nodup at h
    obtain ⟨hn, htail⟩ := List.nodup_cons.mp h
    obtain ⟨hx, hy, hd⟩ := ih htail
    refine ⟨List.nodup_cons.mpr ⟨fun hm => hn (List.mem_append_left _ hm),hx⟩,hy,?_⟩
    intro z hz hzy
    rcases List.mem_cons.mp hz with rfl | hz
    · exact hn (List.mem_append_right _ hzy)
    · exact hd z hz hzy

-- Separate freshness invariant for actual Msg tokens, not internal facts.
structure Freshness (t : RawTrace) (available allocated : List Msg) : Prop where
  nodup : available.Nodup
  ready : ∀ x ∈ available, x ∈ allocated
  used : ∀ a ∈ project t, ∀ x ∈ a.alloc, x ∈ allocated
  disjoint : ∀ x ∈ available, ∀ a ∈ project t, x ∉ a.alloc

-- Kept together so the induction establishes all freshness and data
-- dependencies at once, without assuming the destination execution valid.
theorem simulation {t stock available allocated} (run : Exec t stock available allocated) :
    Valid (project t) ∧ (∀ f ∈ stock, Has (project t) (networkFact f)) ∧
      Freshness t available allocated := by
  induction run with
  | nil => exact ⟨.nil,by simp,⟨by simp,by simp,by simp [project],by simp [project]⟩⟩
  | @generate t stock available allocated n past fresh ih =>
    obtain ⟨hv,hfacts,hf⟩ := ih
    have notReady : atom n ∉ available := fun h => fresh (hf.ready _ h)
    refine ⟨hv,hfacts,⟨List.nodup_cons.mpr ⟨notReady,hf.nodup⟩,?_,?_,?_⟩⟩
    · intro x hx
      rcases List.mem_cons.mp hx with rfl | hx
      · exact List.mem_cons_self ..
      · exact List.mem_cons_of_mem _ (hf.ready x hx)
    · intro a ha x hx
      exact List.mem_cons_of_mem _ (hf.used a ha x hx)
    · intro x hx a ha hxa
      rcases List.mem_cons.mp hx with rfl | hx
      · exact fresh (hf.used a ha _ hxa)
      · exact hf.disjoint x hx a ha hxa
  | @execute t stock available allocated a rest left past allowed atoms tokens move ih =>
    obtain ⟨hv,hfacts,hf⟩ := ih
    obtain ⟨nd,ndLeft,sep⟩ := nodup_split (tokens.nodup hf.nodup)
    have allocReady (x : Msg) (hx : x ∈ a.alloc) : x ∈ available :=
      tokens.mem_iff.mpr (List.mem_append_left _ hx)
    have leftReady (x : Msg) (hx : x ∈ left) : x ∈ available :=
      tokens.mem_iff.mpr (List.mem_append_right _ hx)
    have pre (f : Item) (hm : f ∈ a.needs) : Has (project t) f := by
      rw [← core_need_map] at hm
      obtain ⟨g,hg,rfl⟩ := List.mem_map.mp hm
      exact hfacts g (move.need_mem hg)
    have en : Enabled (project t) a :=
      ⟨allowed,pre,atoms,nd,fun x hx b hb => hf.disjoint x (allocReady x hx) b hb⟩
    refine ⟨Valid.cons hv en,?_,⟨ndLeft,?_,?_,?_⟩⟩
    · intro f hm
      rcases List.mem_append.mp hm with hm | hm
      · exact ⟨a,List.mem_cons_self ..,(core_give_map a) ▸ List.mem_map_of_mem hm⟩
      · obtain ⟨b,hb,hout⟩ := hfacts f (move.rest_mem hm)
        exact ⟨b,List.mem_cons_of_mem _ hb,hout⟩
    · intro x hx
      exact hf.ready x (leftReady x hx)
    · intro b hb x hx
      change b ∈ a :: project t at hb
      rcases List.mem_cons.mp hb with rfl | hb
      · exact hf.ready x (allocReady x hx)
      · exact hf.used b hb x hx
    · intro x hx b hb hxb
      change b ∈ a :: project t at hb
      rcases List.mem_cons.mp hb with rfl | hb
      · exact sep x hxb hx
      · exact hf.disjoint x (leftReady x hx) b hb hxb
  | @receive t stock available allocated m rest past move ih =>
    obtain ⟨hv,hfacts,hf⟩ := ih
    refine ⟨hv,?_,⟨hf.nodup,hf.ready,?_,?_⟩⟩
    · intro f hm
      rcases List.mem_cons.mp hm with rfl | hm
      · exact hfacts (outgoing m) (move.need_mem (List.mem_singleton.mpr rfl))
      · exact hfacts f (move.rest_mem hm)
    · simpa only [project] using hf.used
    · simpa only [project] using hf.disjoint
  | @send t stock available allocated m rest past move ih =>
    obtain ⟨hv,hfacts,hf⟩ := ih
    refine ⟨hv,?_,⟨hf.nodup,hf.ready,?_,?_⟩⟩
    · intro f hm
      rcases List.mem_cons.mp hm with rfl | hm
      · exact hfacts (rawKnown m) (move.need_mem (List.mem_singleton.mpr rfl))
      · exact hfacts f (move.rest_mem hm)
    · simpa only [project] using hf.used
    · simpa only [project] using hf.disjoint

-- Number each raw step chronologically, counting even silent network/fresh
-- steps. Event order is unchanged by forgetting those steps.
def At (t : RawTrace) (e : Item) (i : Nat) : Prop :=
  ∃ (later : RawTrace) (a : Action) (before : RawTrace),
    t = later ++ a :: before ∧ e ∈ a.events ∧ i = before.length

private theorem at_extend (later : RawTrace) {t : RawTrace} {e : Item} {i : Nat}
    (h : At t e i) : At (later ++ t) e i := by
  obtain ⟨l,a,b,rfl,he,hi⟩ := h
  exact ⟨later ++ l,a,b,by simp [List.append_assoc],he,hi⟩

private theorem project_member {t : RawTrace} {a : Act} (h : a ∈ project t) :
    Action.execute a ∈ t := by
  induction t with
  | nil => cases h
  | cons w t ih =>
    cases w with
    | execute b =>
      change a ∈ b :: project t at h
      rcases List.mem_cons.mp h with rfl | h
      · exact List.mem_cons_self ..
      · exact List.mem_cons_of_mem _ (ih h)
    | _ => exact List.mem_cons_of_mem _ (ih h)

private theorem mem_event_at {t : RawTrace} {a : Action} {e : Item}
    (hm : a ∈ t) (he : e ∈ a.events) : ∃ i, At t e i ∧ i < t.length := by
  induction t with
  | nil => cases hm
  | cons b t ih =>
    rcases List.mem_cons.mp hm with rfl | hm
    · exact ⟨t.length,⟨[],_,t,rfl,he,rfl⟩,by simp⟩
    · obtain ⟨i,hi,hlt⟩ := ih hm
      refine ⟨i,at_extend [b] hi,?_⟩
      simp only [List.length_cons]
      omega

theorem seen_before {t : RawTrace} {e : Item} (h : Seen (project t) e) :
    ∃ i, At t e i ∧ i < t.length := by
  obtain ⟨a,ha,he⟩ := h
  exact mem_event_at (project_member ha) he

private theorem drop_head {a : Action} {t : RawTrace} {stock available allocated}
    (h : Exec (a :: t) stock available allocated) :
    ∃ s f l, Exec t s f l := by
  cases h <;> exact ⟨_,_,_,by assumption⟩

theorem execution_prefix {later before : RawTrace} {stock available allocated}
    (h : Exec (later ++ before) stock available allocated) :
    ∃ s f l, Exec before s f l := by
  induction later generalizing stock available allocated with
  | nil => exact ⟨_,_,_,h⟩
  | cons a later ih =>
    obtain ⟨s,f,l,hp⟩ := drop_head h
    exact ih hp

-- K observations on the source wire require prior deducible knowledge.
-- This is useful for all subsequent secrecy theorems.
theorem send_requires_knowledge {t : RawTrace} {m : Msg} {stock available allocated}
    (h : Exec (Action.send m :: t) stock available allocated) : Has (project t) (known m) := by
  cases h with
  | send past move => exact (simulation past).2.1 (rawKnown m) (move.need_mem (List.mem_singleton.mpr rfl))

private theorem resume_step {t : RawTrace} {a : Action} {stock available allocated}
    {c root ep rk : Msg} (h : Exec (a :: t) stock available allocated)
    (he : authorized c root ep rk ∈ a.events) :
    Seen (project t) (issued c root ep rk) ∨ Seen (project t) (revealed c) := by
  cases a with
  | execute b =>
    have hv := (simulation h).1
    change Valid (b :: project t) at hv
    cases hv with
    | cons prev step => exact resume_origin prev step he
  | send m =>
    have eq : authorized c root ep rk = kEvent m := List.mem_singleton.mp he
    have tags := congrArg Fact.tag eq
    change "ResumeAuthorized" = "K" at tags
    exact False.elim ((by decide : ("ResumeAuthorized" : String) ≠ "K") tags)
  | _ => cases he

-- Strong two-alternative result at EVERY event, not only the final step.
theorem resume_indexed {t : RawTrace} {stock available allocated}
    (run : Exec t stock available allocated) {c root ep rk : Msg} {i : Nat}
    (he : At t (authorized c root ep rk) i) :
    (∃ j, At t (issued c root ep rk) j ∧ j < i) ∨
    (∃ j, At t (revealed c) j ∧ j < i) := by
  obtain ⟨later,a,b,rfl,he,hi⟩ := he
  obtain ⟨s,f,l,hp⟩ := execution_prefix (later := later) (before := a :: b) run
  have lift {e : Item} {j : Nat} (h : At b e j) : At (later ++ a :: b) e j := by
    simpa [List.append_assoc] using at_extend (later ++ [a]) h
  rcases resume_step hp he with h | h
  · obtain ⟨j,hj,hlt⟩ := seen_before h
    exact Or.inl ⟨j,lift hj,by simpa only [hi] using hlt⟩
  · obtain ⟨j,hj,hlt⟩ := seen_before h
    exact Or.inr ⟨j,lift hj,by simpa only [hi] using hlt⟩

#print axioms MBoxPSK.Wire.simulation
#print axioms MBoxPSK.Wire.send_requires_knowledge
#print axioms MBoxPSK.Wire.resume_indexed


-- Reuse the v2 invariant over its already proved monotone history semantics.
-- This generalization is useful because Wire.simulation forgets consumption
-- only in the destination history, not in the source multiset execution.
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
theorem valid_kdf_origin {later before : History}
    {p c : Nat} {t : Term Nat}
    (v : Valid (later ++ before))
    (born : Born (later ++ before) (atom c) (atom p))
    (tree : FromPSK p t) (seen : Has before (known (q t))) :
    Seen before (revealed (atom c)) := by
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


private theorem project_append (xs ys : RawTrace) :
    project (xs ++ ys) = project xs ++ project ys := by
  induction xs with
  | nil => rfl
  | cons a xs ih => cases a <;> simp [project,ih]

-- A K observation at a wire send has a strictly earlier PSK reveal if the
-- observed message is a mix/expand tree rooted in that provisioned PSK.
-- The credential may have been allocated anywhere in the complete run.
theorem kdf_at_send {later before : RawTrace} {stock available allocated}
    {p c : Nat} {term : Term Nat}
    (run : Exec (later ++ Action.send (q term) :: before) stock available allocated)
    (born : Born (project (later ++ Action.send (q term) :: before)) (atom c) (atom p))
    (tree : FromPSK p term) :
    ∃ j, At (later ++ Action.send (q term) :: before) (revealed (atom c)) j ∧
      j < before.length := by
  have hv := (simulation run).1
  rw [project_append] at hv born
  change Valid (project later ++ project before) at hv
  change Born (project later ++ project before) (atom c) (atom p) at born
  obtain ⟨s,f,l,hp⟩ := execution_prefix (later := later) (before := Action.send (q term) :: before) run
  have seen := send_requires_knowledge hp
  have reveal := valid_kdf_origin hv born tree seen
  obtain ⟨j,hj,hlt⟩ := seen_before reveal
  have hExtended := at_extend (later ++ [Action.send (q term)]) hj
  refine ⟨j, ?_, hlt⟩
  simpa [List.append_assoc] using hExtended

#print axioms MBoxPSK.Wire.valid_kdf_origin
#print axioms MBoxPSK.Wire.kdf_at_send

end MBoxPSK.Wire
