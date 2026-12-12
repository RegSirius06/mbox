import Lean

/-! Generic finite traces and observation-preserving forward simulation.
A projection maps each concrete transition to a finite abstract fragment,
possibly empty. The simulation hypothesis is a real remaining obligation
for any executable or symbolic protocol to which this theorem is applied. -/
namespace MBoxRC2Trace

inductive Trace {S E : Type} (step : S → E → S → Prop) :
    S → List E → S → Prop where
  | nil (s : S) : Trace step s [] s
  | cons {a b c : S} {e : E} {es : List E} :
      step a e b → Trace step b es c → Trace step a (e :: es) c

theorem append {S E : Type} {step : S → E → S → Prop}
    {a b : S} {xs : List E} (h : Trace step a xs b) :
    ∀ {c : S} {ys : List E}, Trace step b ys c → Trace step a (xs ++ ys) c := by
  induction h with
  | nil => intro c ys h; exact h
  | cons st rest ih => intro c ys h; exact Trace.cons st (ih h)

def expand {E F : Type} (obs : E → List F) : List E → List F
  | [] => []
  | e :: es => obs e ++ expand obs es

-- Functional state projection; observation projection may erase stutters.
structure Simulation {S T E F : Type} (cs : S → E → S → Prop)
    (absStep : T → F → T → Prop) (project : S → T) (obs : E → List F) : Prop where
  step : ∀ a e b, cs a e b → Trace absStep (project a) (obs e) (project b)

theorem simulate {S T E F : Type} {cs : S → E → S → Prop}
    {absStep : T → F → T → Prop} {project : S → T} {obs : E → List F}
    (sim : Simulation cs absStep project obs) {a b : S} {es : List E}
    (h : Trace cs a es b) : Trace absStep (project a) (expand obs es) (project b) := by
  induction h with
  | nil => exact Trace.nil _
  | cons st rest ih => exact append (sim.step _ _ _ st) ih

theorem invariant {S E : Type} {step : S → E → S → Prop} {P : S → Prop}
    (preserve : ∀ a e b, step a e b → P a → P b)
    {a b : S} {es : List E} (h : Trace step a es b) : P a → P b := by
  induction h with
  | nil => exact fun p => p
  | cons st rest ih => exact fun p => ih (preserve _ _ _ st p)

theorem lift_invariant {S T E F : Type} {cs : S → E → S → Prop}
    {absStep : T → F → T → Prop} {project : S → T} {obs : E → List F}
    (sim : Simulation cs absStep project obs) {P : T → Prop}
    (preserve : ∀ a e b, absStep a e b → P a → P b)
    {a b : S} {es : List E} (h : Trace cs a es b) (p : P (project a)) :
    P (project b) := invariant preserve (simulate sim h) p

theorem lift_trace_property {S T E F : Type} {cs : S → E → S → Prop}
    {absStep : T → F → T → Prop} {project : S → T} {obs : E → List F}
    (sim : Simulation cs absStep project obs) {a : S} {P : List F → Prop}
    (safe : ∀ fs b, Trace absStep (project a) fs b → P fs)
    {es : List E} {b : S} (h : Trace cs a es b) : P (expand obs es) :=
  safe _ _ (simulate sim h)

theorem expand_append {E F : Type} (obs : E → List F) (xs ys : List E) :
    expand obs (xs ++ ys) = expand obs xs ++ expand obs ys := by
  induction xs with
  | nil => rfl
  | cons e es ih => simp [expand, ih, List.append_assoc]

-- Simulations can be stacked; no re-proof of the middle system is required.
theorem compose {S T U E F H : Type} {cs : S → E → S → Prop}
    {ms : T → F → T → Prop} {bs : U → H → U → Prop}
    {p : S → T} {q : T → U} {o : E → List F} {v : F → List H}
    (a : Simulation cs ms p o) (b : Simulation ms bs q v) :
    Simulation cs bs (fun x => q (p x)) (fun e => expand v (o e)) :=
  ⟨fun s e t h => simulate b (a.step s e t h)⟩

-- An observable event cannot disappear unless the specified projection does so.
theorem event_preserved {E F : Type} (obs : E → List F) {e : E} {f : F}
    {es : List E} (he : e ∈ es) (hf : f ∈ obs e) : f ∈ expand obs es := by
  induction es with
  | nil => simp at he
  | cons x xs ih =>
    rcases List.mem_cons.mp he with h | h
    · subst x
      exact List.mem_append.mpr (Or.inl hf)
    · exact List.mem_append.mpr (Or.inr (ih h))

-- A forbidden concrete event is excluded if it must remain observable
-- as an abstract forbidden event. This premise cannot erase attacker knowledge.
theorem lift_forbidden_event {S T E F : Type} {cs : S → E → S → Prop}
    {absStep : T → F → T → Prop} {project : S → T} {obs : E → List F}
    (sim : Simulation cs absStep project obs) {a b : S} {es : List E}
    (trace : Trace cs a es b) {bad : E} {badAbs : F}
    (visible : badAbs ∈ obs bad)
    (safe : ∀ fs z, Trace absStep (project a) fs z → badAbs ∉ fs) :
    bad ∉ es := by
  intro h
  exact safe _ _ (simulate sim trace) (event_preserved obs h visible)

-- Ordered events survive a mapping that preserves both observations.
theorem ordered_observations {E F : Type} (obs : E → List F)
    (before middle after : List E) (x y : E) :
    expand obs (before ++ (x :: (middle ++ (y :: after)))) =
      expand obs before ++ (obs x ++ (expand obs middle ++ (obs y ++ expand obs after))) := by
  simp only [expand_append, expand]

end MBoxRC2Trace

#print axioms MBoxRC2Trace.append
#print axioms MBoxRC2Trace.simulate
#print axioms MBoxRC2Trace.invariant
#print axioms MBoxRC2Trace.lift_invariant
#print axioms MBoxRC2Trace.lift_trace_property
#print axioms MBoxRC2Trace.expand_append
#print axioms MBoxRC2Trace.compose
#print axioms MBoxRC2Trace.event_preserved
#print axioms MBoxRC2Trace.lift_forbidden_event
#print axioms MBoxRC2Trace.ordered_observations
