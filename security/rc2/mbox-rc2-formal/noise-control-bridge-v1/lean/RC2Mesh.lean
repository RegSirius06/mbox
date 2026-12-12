import RC2Trace
import RC2RecordInvariants
import RC2Composition

/-! Abstract directed multigraph. Each edge identifies a single logical-root
lifetime (not a physical transport, gateway descriptor generation or node).
Changing carrier within an edge preserves that edge identity. A new root
lifetime requires a different edge identity. No mesh protocol is implemented. -/
namespace MBoxRC2Mesh

structure Graph (V E : Type) where
  src : E → V
  dst : E → V
  allowed : E → Prop

-- Route is stored in reverse order, newest/last edge first.
inductive Walk {V E : Type} (g : Graph V E) : V → List E → V → Prop where
  | empty (a : V) : Walk g a [] a
  | extend {a : V} {p : List E} {e : E} :
      Walk g a p (g.src e) → g.allowed e → Walk g a (e::p) (g.dst e)

theorem walk_edges_allowed {V E : Type} {g : Graph V E} {a b : V}
    {p : List E} (w : Walk g a p b) : ∀ e ∈ p, g.allowed e := by
  induction w with
  | empty => simp
  | extend prev ok ih =>
    intro e he
    rcases List.mem_cons.mp he with eq | mem
    · subst e; exact ok
    · exact ih e mem

theorem walk_empty_endpoints {V E : Type} {g : Graph V E} {a b : V}
    (w : Walk g a [] b) : a = b := by cases w; rfl

theorem walk_concat {V E : Type} {g : Graph V E} {a b c : V}
    {q : List E} (v : Walk g b q c) :
    ∀ {p : List E}, Walk g a p b → Walk g a (q ++ p) c := by
  induction v with
  | empty => intro p w; exact w
  | extend prev ok ih => intro p w; exact Walk.extend (ih w) ok

theorem walk_policy_mono {V E : Type} {g : Graph V E} (allowed : E → Prop)
    (incl : ∀ e, g.allowed e → allowed e) {a b : V} {p : List E}
    (w : Walk g a p b) : Walk ({ g with allowed := allowed }) a p b := by
  induction w with
  | empty => exact Walk.empty _
  | extend prev ok ih => exact Walk.extend ih (incl _ ok)

theorem forbidden_edge_excludes_walk {V E : Type} {g : Graph V E}
    {a b : V} {p : List E} {e : E} (mem : e ∈ p) (denied : ¬ g.allowed e) :
    ¬ Walk g a p b := fun w => denied (walk_edges_allowed w e mem)

-- RC2's current two-endpoint abstraction is a one-edge instance.
def singleLink : Graph Bool Unit := ⟨fun _ => false, fun _ => true, fun _ => True⟩

theorem rc2_single_link_reachable : Walk singleLink false [()] true :=
  Walk.extend (Walk.empty false) trivial

/-! Network registry: all roots have independent local registry objects.
Each abstract committed event changes one edge, leaving others untouched.
This is the interleaving model; the code-to-interleaving projection is open. -/
namespace Registry
open MBoxRC2Registry

abbrev Network (E : Type) := E → State

def start {E : Type} : Network E := fun _ => initial

inductive StepNet {E : Type} : Network E → Network E → Prop where
  | local {a b : Network E} (e : E) : Step (a e) (b e) →
      (∀ f, f ≠ e → b f = a f) → StepNet a b
  | idle (a : Network E) : StepNet a a

inductive RunNet {E : Type} : Network E → Network E → Prop where
  | refl (a : Network E) : RunNet a a
  | tail {a b c : Network E} : RunNet a b → StepNet b c → RunNet a c

theorem project_step {E : Type} {a b : Network E} (s : StepNet a b) (e : E) :
    Step (a e) (b e) := by
  classical
  cases s with
  | «local» f st unchanged =>
    by_cases h : e = f
    · subst e; exact st
    · rw [unchanged e h]; exact Step.reject _
  | idle => exact Step.reject _

theorem project_run {E : Type} {a b : Network E} (r : RunNet a b) (e : E) :
    Runs (a e) (b e) := by
  induction r with
  | refl => exact Runs.refl _
  | tail prev st ih => exact Runs.tail ih (project_step st e)

theorem all_good {E : Type} {b : Network E} (r : RunNet start b) :
    ∀ e, Good (b e) := fun e => runs_good (project_run r e) initial_good

theorem watermarks_mono {E : Type} {a b : Network E} (r : RunNet a b) :
    ∀ e, (a e).watermark ≤ (b e).watermark := fun e => runs_watermark (project_run r e)

theorem allocations_mono {E : Type} {a b : Network E} (r : RunNet a b) :
    ∀ e, (a e).allocated ≤ (b e).allocated := fun e => runs_allocated (project_run r e)

theorem removed_stays_removed {E : Type} {a b : Network E} (r : RunNet a b)
    (e : E) {q : Nat} (old : q ≤ (a e).allocated) (absent : ¬ (a e).live q) :
    ¬ (b e).live q := runs_no_resurrection (project_run r e) old absent

theorem closed_stays_closed {E : Type} {a b : Network E} (r : RunNet a b)
    (e : E) (closed : (a e).closed = true) : (b e).closed = true :=
  runs_closed (project_run r e) closed

theorem current_per_edge_unique {E : Type} (a : Network E) (e : E) {x y : Nat}
    (hx : Current (a e) x) (hy : Current (a e) y) : x = y := current_unique hx hy

theorem stale_on_route_rejected {V E : Type} {g : Graph V E} {a b : V}
    {p : List E} (_w : Walk g a p b) {s t : Network E} (r : RunNet s t)
    (old : E → Nat) (past : ∀ e ∈ p, old e < (s e).watermark) :
    ∀ e ∈ p, ¬ CanActivate (t e) (old e) := by
  intro e mem
  exact stale_generation_rejected (Nat.lt_of_lt_of_le (past e mem) (watermarks_mono r e))

end Registry

/-! Reuse the checked RC2 activation theorem on every graph edge, not a
fresh postulated "secure edge" predicate. Family carries the existing
Projection assumptions explicitly; no new evidence for them is asserted. -/
namespace Links
open MBoxRC2Composition
open MBoxRC2Registry

structure Family (E A : Type) where
  events : E → Events A
  client : E → A
  root : E → A
  projection : ∀ e, Projection (events e) (client e) (root e)

structure Activation {E A : Type} (f : Family E A) (e : E) where
  ep : A
  rk : A
  sid : A
  ck : A
  uk : A
  nonce : A
  time : Nat
  event : (f.events e).activated (f.client e) (f.root e) ep rk sid ck uk nonce time
  secret : Unrevealed (f.events e) (f.client e) (f.root e) rk sid ck uk time

def SecurePromotion {E A : Type} {f : Family E A} {e : E} (x : Activation f e) : Prop :=
  ExactChain (f.events e) (f.client e) (f.root e) x.ep x.rk x.sid x.ck x.uk x.nonce x.time ∧
  Current ((f.projection e).registryAt (x.time+1)) ((f.projection e).generation x.sid) ∧
  (∀ j, x.time < j →
    ¬ ((f.projection e).registryAt j).live ((f.projection e).registryAt x.time).watermark ∧
    ¬ CanActivate ((f.projection e).registryAt j) ((f.projection e).registryAt x.time).watermark ∧
    ¬ ((f.projection e).registryAt j).watermark < (f.projection e).generation x.sid)

theorem edge_promotion_safety {E A : Type} {f : Family E A} {e : E}
    (x : Activation f e) : SecurePromotion x :=
  promotion_safety (f.projection e) x.event x.secret

theorem route_promotion_safety {V E A : Type} {g : Graph V E} {a b : V}
    {p : List E} (w : Walk g a p b) (f : Family E A)
    (act : ∀ e, e ∈ p → Activation f e) :
    ∀ e (mem : e ∈ p), g.allowed e ∧ SecurePromotion (act e mem) :=
  fun e mem => ⟨walk_edges_allowed w e mem, edge_promotion_safety (act e mem)⟩

theorem edge_registry_good {E A : Type} (f : Family E A) (e : E) (i : Nat) :
    Good ((f.projection e).registryAt i) := by
  have run := (f.projection e).registryPath 0 i (Nat.zero_le i)
  rw [(f.projection e).registryStart] at run
  exact runs_good run initial_good

theorem edge_registry_mono {E A : Type} (f : Family E A) (e : E) {i j : Nat}
    (order : i ≤ j) : ((f.projection e).registryAt i).watermark ≤
                      ((f.projection e).registryAt j).watermark :=
  runs_watermark ((f.projection e).registryPath i j order)

end Links

/-! Route provenance contract. The route token R, packet identity P, message
M and path prefix are bound to each event by this *future* routing interface.
They do not currently occur as mesh headers in RC2. The public-network key
reveal and intermediate-node compromise are distinct capabilities.
No claim of confidentiality at hop-by-hop plaintext forwarding nodes. -/
namespace Provenance

structure Events (V E R P M : Type) where
  injected : V → R → P → M → Nat → Prop
  sent : R → List E → P → M → Nat → Prop
  received : R → List E → P → M → Nat → Prop
  keyReveal : E → Nat → Prop
  nodeBroken : V → Nat → Prop

-- The empty prefix refers to original injection, not a network receipt.
def Previous {V E R P M : Type} (t : Events V E R P M) (a : V)
    (route : R) (pkt : P) (msg : M) (p : List E) (i : Nat) : Prop :=
  match p with
  | [] => t.injected a route pkt msg i
  | e::es => t.received route (e::es) pkt msg i

structure Contract {V E R P M : Type} (g : Graph V E) (t : Events V E R P M) : Prop where
  linkOrigin : ∀ e p route pkt msg i, t.received route (e::p) pkt msg i →
    (∃ j, t.sent route (e::p) pkt msg j ∧ j < i) ∨
    (∃ j, t.keyReveal e j ∧ j < i)
  forwarding : ∀ a e p route pkt msg i, Walk g a p (g.src e) →
    t.sent route (e::p) pkt msg i →
    (∃ j, Previous t a route pkt msg p j ∧ j < i) ∨
    (∃ j, t.nodeBroken (g.src e) j ∧ j < i)

def Clean {V E R P M : Type} (g : Graph V E) (t : Events V E R P M)
    (p : List E) (i : Nat) : Prop :=
  ∀ e ∈ p, (¬ ∃ j, t.keyReveal e j ∧ j < i) ∧
            (¬ ∃ j, t.nodeBroken (g.src e) j ∧ j < i)

def Chain {V E R P M : Type} (t : Events V E R P M) (a : V)
    (route : R) (pkt : P) (msg : M) : List E → Nat → Prop
  | [], i => t.injected a route pkt msg i
  | e::p, i => t.received route (e::p) pkt msg i ∧
      ∃ s r, t.sent route (e::p) pkt msg s ∧ r < s ∧ s < i ∧
        Chain t a route pkt msg p r

theorem clean_prefix {V E R P M : Type} {g : Graph V E} {t : Events V E R P M}
    {e : E} {p : List E} {i j : Nat} (h : Clean g t (e::p) i) (le : j ≤ i) :
    Clean g t p j := by
  intro f mem
  obtain ⟨hk, hn⟩ := h f (List.mem_cons.mpr (Or.inr mem))
  exact ⟨fun ⟨k, ev, ord⟩ => hk ⟨k,ev,Nat.lt_of_lt_of_le ord le⟩,
         fun ⟨k, ev, ord⟩ => hn ⟨k,ev,Nat.lt_of_lt_of_le ord le⟩⟩

theorem exact_route_chain {V E R P M : Type} {g : Graph V E} {t : Events V E R P M}
    (contract : Contract g t) {a b : V} {p : List E} (w : Walk g a p b)
    (route : R) (pkt : P) (msg : M) : ∀ i, Clean g t p i →
      Previous t a route pkt msg p i → Chain t a route pkt msg p i := by
  induction w with
  | empty => intro i clean received; exact received
  | @extend p e prev ok ih =>
    intro i clean received
    have hr : t.received route (e::p) pkt msg i := received
    obtain ⟨hk, hn⟩ := clean e (List.mem_cons.mpr (Or.inl rfl))
    rcases contract.linkOrigin e p route pkt msg i hr with ⟨s,hs,hsi⟩ | compromised
    · rcases contract.forwarding _ e p route pkt msg s prev hs with ⟨r,hprev,hrs⟩ | broken
      · exact ⟨hr, s, r, hs, hrs, hsi,
          ih r (clean_prefix clean (Nat.le_of_lt (Nat.lt_trans hrs hsi))) hprev⟩
      · obtain ⟨j,hb,hjs⟩ := broken
        exact False.elim (hn ⟨j,hb,Nat.lt_trans hjs hsi⟩)
    · exact False.elim (hk compromised)

theorem chain_has_source {V E R P M : Type} {t : Events V E R P M}
    {a : V} {route : R} {pkt : P} {msg : M} {p : List E} {i : Nat}
    (h : Chain t a route pkt msg p i) :
    ∃ j, t.injected a route pkt msg j ∧ j ≤ i := by
  induction p generalizing i with
  | nil => exact ⟨i,h,Nat.le_refl _⟩
  | cons e p ih =>
    obtain ⟨_,s,r,_,hrs,hsi,tail⟩ := h
    obtain ⟨j,src,hjr⟩ := ih tail
    exact ⟨j,src,Nat.le_trans hjr (Nat.le_of_lt (Nat.lt_trans hrs hsi))⟩

theorem received_has_honest_source {V E R P M : Type} {g : Graph V E}
    {t : Events V E R P M} (contract : Contract g t) {a b : V} {p : List E}
    (w : Walk g a p b) {route : R} {pkt : P} {msg : M} {i : Nat}
    (safe : Clean g t p i) (received : Previous t a route pkt msg p i) :
    ∃ j, t.injected a route pkt msg j ∧ j ≤ i :=
  chain_has_source (exact_route_chain contract w route pkt msg i safe received)

-- A route receipt with no source injection requires some prior link-key or
-- forwarding-node compromise (or a failure of the explicit Contract).
theorem no_source_implies_compromise {V E R P M : Type} {g : Graph V E}
    {t : Events V E R P M} (contract : Contract g t) {a b : V} {p : List E}
    (w : Walk g a p b) {route : R} {pkt : P} {msg : M} {i : Nat}
    (received : Previous t a route pkt msg p i)
    (none : ¬ ∃ j, t.injected a route pkt msg j ∧ j ≤ i) :
    ∃ e ∈ p, (∃ j, t.keyReveal e j ∧ j < i) ∨
             (∃ j, t.nodeBroken (g.src e) j ∧ j < i) := by
  classical
  by_cases bad : ∃ e ∈ p, (∃ j, t.keyReveal e j ∧ j < i) ∨
                           (∃ j, t.nodeBroken (g.src e) j ∧ j < i)
  · exact bad
  · have safe : Clean g t p i := by
      intro e mem
      exact ⟨fun k => bad ⟨e,mem,Or.inl k⟩, fun n => bad ⟨e,mem,Or.inr n⟩⟩
    exact False.elim (none (received_has_honest_source contract w safe received))

-- Hop-wise confidentiality has a separate plaintext trust boundary.
-- An intermediate plaintext reader defeats end-to-end confidentiality
-- even when all adjacent-link keys are kept secret.
theorem intermediate_plaintext_excludes_endpoint_only {V : Type}
    (source dest middle : V) (readable : V → Prop) (h : readable middle)
    (notSource : middle ≠ source) (notDest : middle ≠ dest) :
    ¬ ∀ v, readable v → v = source ∨ v = dest := by
  intro e2e
  rcases e2e middle h with eq | eq
  · exact notSource eq
  · exact notDest eq

-- Non-vacuity: a concrete three-node directed graph and a trace contract
-- whose source/send/receive events are all explicitly inhabited.
def exampleGraph : Graph Nat Bool :=
  ⟨fun e => if e then 1 else 0, fun e => if e then 2 else 1, fun _ => True⟩

def exampleEvents : Events Nat Bool Unit Unit Unit where
  injected := fun _ _ _ _ i => i = 0
  sent := fun _ p _ _ i => i = 2*p.length-1
  received := fun _ p _ _ i => i = 2*p.length
  keyReveal := fun _ _ => False
  nodeBroken := fun _ _ => False

theorem example_walk : Walk exampleGraph 0 [true,false] 2 :=
  Walk.extend (Walk.extend (Walk.empty 0) True.intro) True.intro

theorem example_contract : Contract exampleGraph exampleEvents := by
  constructor
  · intro e p route pkt msg i received
    change i = 2*(e::p).length at received
    refine Or.inl ⟨2*(e::p).length-1,rfl,?_⟩
    simp only [List.length_cons] at received ⊢
    omega
  · intro a e p route pkt msg i w sent
    change i = 2*(e::p).length-1 at sent
    refine Or.inl ⟨2*p.length,?_,?_⟩
    · cases p <;> rfl
    · simp only [List.length_cons] at sent
      omega

theorem example_clean (p : List Bool) (i : Nat) : Clean exampleGraph exampleEvents p i := by
  intro e mem
  constructor <;> intro h <;> obtain ⟨j, hfalse, _⟩ := h <;> exact hfalse

theorem two_hop_chain_reachable : Chain exampleEvents 0 () () () [true,false] 4 :=
  exact_route_chain example_contract example_walk () () () 4 (example_clean _ _) rfl

-- A deliberately altered abstract event family: all link origins still
-- hold, all link keys remain secret, but there is no source injection.
-- The missing forwarding premise matters; link-origin alone is insufficient.
def noInjection : Events Nat Bool Unit Unit Unit :=
  { exampleEvents with injected := fun _ _ _ _ _ => False }

theorem link_origin_without_source_possible :
    (∀ e p route pkt msg i, noInjection.received route (e::p) pkt msg i →
       (∃ j, noInjection.sent route (e::p) pkt msg j ∧ j < i) ∨
       (∃ j, noInjection.keyReveal e j ∧ j < i)) ∧
    Previous noInjection 0 () () () [true,false] 4 ∧
    (¬ ∃ j, noInjection.injected 0 () () () j) := by
  refine ⟨?_,rfl,?_⟩
  · exact example_contract.linkOrigin
  · intro h
    obtain ⟨_,falsehood⟩ := h
    exact falsehood

end Provenance
end MBoxRC2Mesh

#print axioms MBoxRC2Mesh.walk_edges_allowed
#print axioms MBoxRC2Mesh.walk_empty_endpoints
#print axioms MBoxRC2Mesh.walk_concat
#print axioms MBoxRC2Mesh.walk_policy_mono
#print axioms MBoxRC2Mesh.forbidden_edge_excludes_walk
#print axioms MBoxRC2Mesh.rc2_single_link_reachable
#print axioms MBoxRC2Mesh.Registry.project_step
#print axioms MBoxRC2Mesh.Registry.project_run
#print axioms MBoxRC2Mesh.Registry.all_good
#print axioms MBoxRC2Mesh.Registry.watermarks_mono
#print axioms MBoxRC2Mesh.Registry.allocations_mono
#print axioms MBoxRC2Mesh.Registry.removed_stays_removed
#print axioms MBoxRC2Mesh.Registry.closed_stays_closed
#print axioms MBoxRC2Mesh.Registry.current_per_edge_unique
#print axioms MBoxRC2Mesh.Registry.stale_on_route_rejected
#print axioms MBoxRC2Mesh.Links.edge_promotion_safety
#print axioms MBoxRC2Mesh.Links.route_promotion_safety
#print axioms MBoxRC2Mesh.Links.edge_registry_good
#print axioms MBoxRC2Mesh.Links.edge_registry_mono
#print axioms MBoxRC2Mesh.Provenance.clean_prefix
#print axioms MBoxRC2Mesh.Provenance.exact_route_chain
#print axioms MBoxRC2Mesh.Provenance.chain_has_source
#print axioms MBoxRC2Mesh.Provenance.received_has_honest_source
#print axioms MBoxRC2Mesh.Provenance.no_source_implies_compromise
#print axioms MBoxRC2Mesh.Provenance.intermediate_plaintext_excludes_endpoint_only
#print axioms MBoxRC2Mesh.Provenance.example_walk
#print axioms MBoxRC2Mesh.Provenance.example_contract
#print axioms MBoxRC2Mesh.Provenance.example_clean
#print axioms MBoxRC2Mesh.Provenance.two_hop_chain_reachable
#print axioms MBoxRC2Mesh.Provenance.link_origin_without_source_possible
