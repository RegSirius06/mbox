import Std

set_option autoImplicit false
set_option maxRecDepth 10000
set_option maxHeartbeats 0

namespace MBoxProjection

-- A fact over a term domain (which may already be quotiented by E).
structure Fact (T : Type) where
  name : String
  persistent : Bool
  args : List T
  deriving DecidableEq

-- Textual schema: names, let context, argument expressions, and fact lists.
structure Schema where
  name : String
  context : String
  pre : List (Fact String)
  acts : List (Fact String)
  post : List (Fact String)
  deriving DecidableEq

-- Ground instances, including the shared adversary and freshness rules.
structure Ground (T N : Type) where
  pre : List (Fact T)
  acts : List (Fact T)
  post : List (Fact T)
  fresh : Option N

abbrev Keep := String → Bool
abbrev Bag (T : Type) := Fact T → Nat

def kept {T : Type} (k : Keep) (f : Fact T) : Bool := k f.name

def erase {T : Type} (k : Keep) (xs : List (Fact T)) : List (Fact T) :=
  xs.filter (kept k)

def eraseSchema (k : Keep) (r : Schema) : Schema :=
  ⟨r.name, r.context, erase k r.pre, erase k r.acts, erase k r.post⟩

def eraseGround {T N : Type} (k : Keep) (r : Ground T N) : Ground T N :=
  ⟨erase k r.pre, erase k r.acts, erase k r.post, r.fresh⟩

def eraseBag {T : Type} (k : Keep) (s : Bag T) : Bag T :=
  fun f => if kept k f then s f else 0

def zeroBag {T : Type} : Bag T := fun _ => 0

def multiplicity {T : Type} [DecidableEq T] (f : Fact T) : List (Fact T) → Nat
  | [] => 0
  | x :: xs => (if x = f then 1 else 0) + multiplicity f xs

theorem multiplicity_erase {T : Type} [DecidableEq T] (k : Keep)
    (f : Fact T) (xs : List (Fact T)) :
    multiplicity f (erase k xs) = if kept k f then multiplicity f xs else 0 := by
  induction xs with
  | nil => simp [erase, multiplicity]
  | cons x xs ih =>
    by_cases h : x = f
    · subst x
      cases hk : kept k f <;>
        simp [erase, List.filter_cons, hk, multiplicity, erase] at ih ⊢ <;>
        simp_all
    · cases hx : kept k x <;> cases hf : kept k f <;>
        simp [erase, List.filter_cons, hx, hf, h, multiplicity] at ih ⊢ <;>
        simp_all

-- Persistent premises require presence; only linear facts are consumed.
def consumed {T N : Type} [DecidableEq T] (r : Ground T N) (f : Fact T) : Nat :=
  if f.persistent then 0 else multiplicity f r.pre

def Enabled {T N : Type} [DecidableEq T] (s : Bag T) (r : Ground T N) : Prop :=
  (∀ f, consumed r f ≤ s f) ∧
  (∀ f, f.persistent = true → 0 < multiplicity f r.pre → 0 < s f)

def fire {T N : Type} [DecidableEq T] (s : Bag T) (r : Ground T N) : Bag T :=
  fun f => s f - consumed r f + multiplicity f r.post

theorem enabled_erase {T N : Type} [DecidableEq T] (k : Keep)
    (s : Bag T) (r : Ground T N) (h : Enabled s r) :
    Enabled (eraseBag k s) (eraseGround k r) := by
  constructor
  · intro f
    cases hk : kept k f with
    | false => simp [consumed, eraseBag, eraseGround, multiplicity_erase, hk]
    | true => simpa [consumed, eraseBag, eraseGround, multiplicity_erase, hk] using h.1 f
  · intro f hp hc
    cases hk : kept k f with
    | false => simp [eraseGround, multiplicity_erase, hk] at hc
    | true =>
      have hc' : 0 < multiplicity f r.pre := by
        simpa [eraseGround, multiplicity_erase, hk] using hc
      simpa [eraseBag, hk] using h.2 f hp hc'

theorem fire_erase {T N : Type} [DecidableEq T] (k : Keep)
    (s : Bag T) (r : Ground T N) :
    eraseBag k (fire s r) = fire (eraseBag k s) (eraseGround k r) := by
  funext f
  cases hk : kept k f <;>
    simp [fire, eraseBag, eraseGround, consumed, multiplicity_erase, hk]

def freshOK {T N : Type} (r : Ground T N) (seen : List N) : Prop :=
  match r.fresh with
  | none => True
  | some n => n ∉ seen

def nextSeen {T N : Type} (r : Ground T N) (seen : List N) : List N :=
  match r.fresh with
  | none => seen
  | some n => n :: seen

def RunFrom {T N : Type} [DecidableEq T] (rules : Ground T N → Prop)
    (s : Bag T) (seen : List N) : List (Ground T N) → Prop
  | [] => True
  | r :: rs => rules r ∧ Enabled s r ∧ freshOK r seen ∧
      RunFrom rules (fire s r) (nextSeen r seen) rs

theorem run_erase {T N : Type} [DecidableEq T] (k : Keep)
    (base reduced : Ground T N → Prop)
    (hrules : ∀ r, reduced r → base (eraseGround k r))
    (s : Bag T) (seen : List N) (rs : List (Ground T N))
    (h : RunFrom reduced s seen rs) :
    RunFrom base (eraseBag k s) seen (rs.map (eraseGround k)) := by
  induction rs generalizing s seen with
  | nil => trivial
  | cons r rs ih =>
    change reduced r ∧ Enabled s r ∧ freshOK r seen ∧
      RunFrom reduced (fire s r) (nextSeen r seen) rs at h
    change base (eraseGround k r) ∧ Enabled (eraseBag k s) (eraseGround k r) ∧
      freshOK (eraseGround k r) seen ∧
      RunFrom base (fire (eraseBag k s) (eraseGround k r))
        (nextSeen (eraseGround k r) seen) (rs.map (eraseGround k))
    refine ⟨hrules r h.1, enabled_erase k s r h.2.1, h.2.2.1, ?_⟩
    rw [← fire_erase k s r]
    exact ih (fire s r) (nextSeen r seen) h.2.2.2

-- Grounding commutes with erasing by predicate name. The interpretation of
-- terms is universally quantified, not a free-algebra approximation of DH.
-- The evaluator receives the rule name and its exact let-context.
abbrev Eval (S T : Type) := S → String → String → String → T
abbrev Admissible (S : Type) := S → String → String → Prop

def groundFact {T : Type} (ev : String → T) (f : Fact String) : Fact T :=
  ⟨f.name, f.persistent, f.args.map ev⟩

def instantiate {S T N : Type} (ev : Eval S T) (v : S) (r : Schema) : Ground T N :=
  let f := groundFact (ev v r.name r.context)
  ⟨r.pre.map f, r.acts.map f, r.post.map f, none⟩

theorem erase_groundFacts {T : Type} (k : Keep) (ev : String → T)
    (xs : List (Fact String)) :
    erase k (xs.map (groundFact ev)) = (erase k xs).map (groundFact ev) := by
  induction xs with
  | nil => rfl
  | cons x xs ih =>
    cases hk : kept k x <;>
      simp [erase, List.filter_cons, kept, groundFact] at hk ih ⊢ <;>
      simp_all <;> rfl

theorem instantiate_erase {S T N : Type} (k : Keep) (ev : Eval S T)
    (v : S) (r : Schema) :
    eraseGround k (instantiate (N := N) ev v r) = instantiate ev v (eraseSchema k r) := by
  simp [eraseGround, instantiate, eraseSchema, erase_groundFacts]

def Allowed {S T N : Type} (schemas : List Schema) (ambient : Ground T N → Prop)
    (ev : Eval S T) (ok : Admissible S) (r : Ground T N) : Prop :=
  ambient r ∨ ∃ sc, sc ∈ schemas ∧ ∃ v, ok v sc.name sc.context ∧ instantiate ev v sc = r

-- The built-in DY and Fresh rule instances are shared. They use no auxiliary
-- predicate. This is a separate, explicit interface to Tamarin semantics.
def AmbientFixed {T N : Type} (k : Keep) (ambient : Ground T N → Prop) : Prop :=
  ∀ r, ambient r → eraseGround k r = r

theorem allowed_erase {S T N : Type} (k : Keep) (orig sub : List Schema)
    (ambient : Ground T N → Prop) (ev : Eval S T) (ok : Admissible S)
    (hm : sub.map (eraseSchema k) = orig) (ha : AmbientFixed k ambient)
    (r : Ground T N) (h : Allowed sub ambient ev ok r) :
    Allowed orig ambient ev ok (eraseGround k r) := by
  rcases h with har | ⟨sc, hs, v, hv, he⟩
  · rw [ha r har]
    exact Or.inl har
  · refine Or.inr ⟨eraseSchema k sc, ?_, v, hv, ?_⟩
    · rw [← hm]
      exact List.mem_map.mpr ⟨sc, hs, rfl⟩
    · rw [← he, instantiate_erase]

-- A trace is a sequence of labels. Silent labels are not observable.
def labels {T N : Type} (rs : List (Ground T N)) : List (List (Fact T)) :=
  rs.map (fun r => r.acts)

def compact {T : Type} (tr : List (List (Fact T))) : List (List (Fact T)) :=
  tr.filter (fun a => !a.isEmpty)

def observe {T : Type} (k : Keep) (tr : List (List (Fact T))) : List (List (Fact T)) :=
  compact (tr.map (erase k))

theorem observe_append {T : Type} (k : Keep) (a b : List (List (Fact T))) :
    observe k (a ++ b) = observe k a ++ observe k b := by
  simp [observe, compact, List.filter_append]

theorem observe_cons {T : Type} (k : Keep) (a : List (Fact T))
    (tr : List (List (Fact T))) :
    observe k (a :: tr) =
      if (erase k a).isEmpty then observe k tr else erase k a :: observe k tr := by
  cases h : (erase k a).isEmpty <;>
    simp [observe, compact, List.filter_cons, h]

theorem observe_compact {T : Type} (k : Keep) (tr : List (List (Fact T))) :
    observe k (compact tr) = observe k tr := by
  induction tr with
  | nil => rfl
  | cons a tr ih =>
    cases a with
    | nil =>
      have hc : compact (([] : List (Fact T)) :: tr) = compact tr := by
        simp [compact, List.filter_cons]
      simp [hc, observe_cons, erase, ih]
    | cons f fs =>
      have hc : compact ((f :: fs) :: tr) = (f :: fs) :: compact tr := by
        simp [compact, List.filter_cons]
      simp only [hc, observe_cons, ih]

theorem observe_labels {T N : Type} (k : Keep) (rs : List (Ground T N)) :
    compact (labels (rs.map (eraseGround k))) = observe k (labels rs) := by
  simp [labels, observe, List.map_map, Function.comp_def, eraseGround]

-- Ordered events require DISTINCT label positions in increasing order.
-- The intervening labels are arbitrary; no concrete witness is supplied.
def Ordered {T : Type} : List (Fact T) → List (List (Fact T)) → Prop
  | [], _ => True
  | f :: fs, tr => ∃ xsBefore actLabel xsAfter,
      tr = xsBefore ++ actLabel :: xsAfter ∧ f ∈ actLabel ∧ Ordered fs xsAfter

def Visible {T : Type} (k : Keep) (fs : List (Fact T)) : Prop :=
  ∀ f, f ∈ fs → kept k f = true

theorem erase_eq_self {T : Type} (k : Keep) (fs : List (Fact T))
    (hv : Visible k fs) : erase k fs = fs := by
  induction fs with
  | nil => rfl
  | cons f fs ih =>
    have hf := hv f (by simp)
    have ht : Visible k fs := by
      intro x hx
      exact hv x (by simp [hx])
    have hh := ih ht
    simpa [erase, List.filter_cons, hf] using congrArg (List.cons f) hh

theorem ambient_fixed_of_visible {T N : Type} (k : Keep)
    (ambient : Ground T N → Prop)
    (hv : ∀ r, ambient r → Visible k r.pre ∧ Visible k r.acts ∧ Visible k r.post) :
    AmbientFixed k ambient := by
  intro r hr
  rcases hv r hr with ⟨hp, ha, hq⟩
  have ep := erase_eq_self k r.pre hp
  have ea := erase_eq_self k r.acts ha
  have eo := erase_eq_self k r.post hq
  cases r
  simp [eraseGround, ep, ea, eo]

theorem ordered_observe {T : Type} (k : Keep) (fs : List (Fact T))
    (tr : List (List (Fact T))) (hv : Visible k fs) (h : Ordered fs tr) :
    Ordered fs (observe k tr) := by
  induction fs generalizing tr with
  | nil => trivial
  | cons f fs ih =>
    rcases h with ⟨xsBefore, a, xsAfter, he, hf, hrest⟩
    have hk : kept k f = true := hv f (by simp)
    have hm : f ∈ erase k a := List.mem_filter.mpr ⟨hf, hk⟩
    have hne : (erase k a).isEmpty = false := by
      cases ha : erase k a with
      | nil => simp [ha] at hm
      | cons x xs => rfl
    have ht : Visible k fs := by
      intro x hx
      exact hv x (by simp [hx])
    refine ⟨observe k xsBefore, erase k a, observe k xsAfter, ?_, hm, ih xsAfter ht hrest⟩
    rw [he, observe_append]
    simp [observe_cons, hne]

def Absent {T : Type} (bad : Fact T → Prop) (tr : List (List (Fact T))) : Prop :=
  ∀ a, a ∈ tr → ∀ f, f ∈ a → ¬ bad f

theorem absent_observe {T : Type} (k : Keep) (bad : Fact T → Prop)
    (tr : List (List (Fact T))) (h : Absent bad tr) : Absent bad (observe k tr) := by
  intro a ha f hf
  change a ∈ (tr.map (erase k)).filter (fun a => !a.isEmpty) at ha
  have hm : a ∈ tr.map (erase k) := (List.mem_filter.mp ha).1
  rcases List.mem_map.mp hm with ⟨b, hb, he⟩
  subst a
  exact h b hb f (List.mem_filter.mp hf).1

-- A goal in the supported fragment: existential term variables, ordered
-- positive events, term disequalities, and absent existential events.
-- none denotes an independently quantified message in a negative event.
structure Pattern where
  name : String
  args : List (Option String)
  deriving DecidableEq

structure Goal where
  events : List (Fact String)
  distinct : List (String × String)
  forbidden : List Pattern
  deriving DecidableEq

def matchArgs {T : Type} (w : String → T) : List (Option String) → List T → Prop
  | [], [] => True
  | none :: ps, _ :: ts => matchArgs w ps ts
  | some x :: ps, t :: ts => w x = t ∧ matchArgs w ps ts
  | _, _ => False

def forbiddenFact {T : Type} (g : Goal) (w : String → T) (f : Fact T) : Prop :=
  ∃ p, p ∈ g.forbidden ∧ p.name = f.name ∧ f.persistent = false ∧ matchArgs w p.args f.args

def Holds {T : Type} (g : Goal) (tr : List (List (Fact T))) : Prop :=
  ∃ w : String → T,
    (∀ p, p ∈ g.distinct → w p.1 ≠ w p.2) ∧
    Ordered (g.events.map (groundFact w)) tr ∧
    Absent (forbiddenFact g w) tr

theorem holds_observe {T : Type} (k : Keep) (g : Goal)
    (tr : List (List (Fact T))) (hv : Visible k g.events) (h : Holds g tr) :
    Holds g (observe k tr) := by
  rcases h with ⟨w, hd, ho, ha⟩
  refine ⟨w, hd, ordered_observe k _ _ ?_ ho, absent_observe k _ _ ha⟩
  intro f hf
  rcases List.mem_map.mp hf with ⟨s, hs, he⟩
  subst f
  exact hv s hs

-- The end-to-end logical transfer in the MSR semantic interface. No bound
-- on executions, no prescribed fresh names, no axiom asserting reachability.
theorem transfer_exists {S T N : Type} [DecidableEq T]
    (k : Keep) (orig sub : List Schema) (ambient : Ground T N → Prop)
    (ev : Eval S T) (ok : Admissible S) (g : Goal)
    (hm : sub.map (eraseSchema k) = orig) (ha : AmbientFixed k ambient)
    (hv : Visible k g.events)
    (h : ∃ rs, RunFrom (Allowed sub ambient ev ok) zeroBag [] rs ∧
      Holds g (compact (labels rs))) :
    ∃ rs, RunFrom (Allowed orig ambient ev ok) zeroBag [] rs ∧
      Holds g (compact (labels rs)) := by
  rcases h with ⟨rs, hr, hg⟩
  refine ⟨rs.map (eraseGround k), ?_, ?_⟩
  · have hh := run_erase k (Allowed orig ambient ev ok) (Allowed sub ambient ev ok)
      (allowed_erase k orig sub ambient ev ok hm ha) zeroBag [] rs hr
    have hz : eraseBag k (zeroBag : Bag T) = zeroBag := by
      funext f
      simp [eraseBag, zeroBag]
    rwa [hz] at hh
  · rw [observe_labels]
    have hh := holds_observe k g (compact (labels rs)) hv hg
    rwa [observe_compact] at hh

end MBoxProjection
