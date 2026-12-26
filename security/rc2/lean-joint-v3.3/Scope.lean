import Shared
import Inject
namespace MBoxPSK.Wire.Scope

set_option maxHeartbeats 3500000
set_option maxRecDepth 8192

/- Track one entry from each server handshake. Initially it lives in an
unspent linear fact. Authorization preserves the entry and registration moves
it into the event history. Only a fresh server exponent can add an entry. -/
structure Entry where
  c : Msg
  root : Msg
  sid : Msg
  hf : Msg
  ck : Msg
  uk : Msg
  dk : Msg

def pick (f : Item) : List Entry :=
  match f.tag, f.persistent, f.args with
  | "PendingInitialRoot", false, [c,s,_,h,k,u,d,_,_] => [⟨c,s,s,h,k,u,d⟩]
  | "PendingResume", false, [c,r,_,_,_,s,_,h,k,u,d,_]
  | "AuthorizedResume", false, [c,r,_,_,_,s,_,h,k,u,d,_]
  | "JointRegistered", false, [c,r,s,h,k,u,d] => [⟨c,r,s,h,k,u,d⟩]
  | _,_,_ => []

def Shape (e : Entry) (y : Msg) : Prop :=
  ∃ first ee lab info : Msg,
    let k := bin .mix (bin .mix first (bin .exp (lit "g") y)) ee
    e.ck = bin .mac (bin .mac k lab) info ∧
    e.uk = bin .expand k (lit "split-c1") ∧ e.dk = bin .expand k (lit "split-c2")

def Clash (a b : Entry) : Prop :=
  a.ck = b.ck ∨ a.uk = b.uk ∨ a.dk = b.dk

theorem flip {a b : Entry} (h : Clash a b) : Clash b a :=
  h.imp Eq.symm (Or.imp Eq.symm Eq.symm)

def Emitted (a : Act) := (coreGive a).flatMap pick ++ a.events.flatMap pick
def Spent (a : Act) := ((coreNeed a).filter (fun f => !f.persistent)).flatMap pick

theorem flow (a : Act) (ha : a.allowed) :
    Emitted a = Spent a ∨
    ∃ (e : Entry) (y : Msg), y ∈ a.alloc ∧ Shape e y ∧
      Emitted a = e :: Spent a := by
  cases a with
  | fire r ρ =>
    change r ∈ rules at ha
    simp only [rules,List.mem_cons,List.not_mem_nil,or_false] at ha
    rcases ha with h|h|h|h|h|h|h|h|h|h|h|h|h|h|h|h|h <;> subst r
    all_goals first | exact Or.inl rfl | skip
    · refine Or.inr ⟨_,ρ "~y",List.mem_cons_self ..,?_,rfl⟩
      exact ⟨_,_,_,_,rfl,rfl,rfl⟩
    · refine Or.inr ⟨_,ρ "~ry",List.mem_cons_self ..,?_,rfl⟩
      exact ⟨_,_,_,_,rfl,rfl,rfl⟩
  | _ => exact Or.inl rfl

def Log (t : RawTrace) := t.flatMap (fun a => a.events.flatMap pick)
def ledger (t : RawTrace) (stock : List Item) := stock.flatMap pick ++ Log t

structure Sound (t : RawTrace) (es : List Entry) : Prop where
  shape : ∀ e ∈ es, ∃ n : Nat, Shape e (atom n) ∧ ∃ a ∈ project t, atom n ∈ a.alloc
  separate : es.Pairwise (fun a b => ¬ Clash a b)

theorem Sound.perm {t : RawTrace} {es fs : List Entry} (h : Sound t es)
    (p : es.Perm fs) : Sound t fs :=
  ⟨fun e he => h.shape e (p.mem_iff.mpr he),
    p.pairwise h.separate (fun h c => h (flip c))⟩

theorem before_perm {stock rest needs : List Item} (t : RawTrace)
    (move : Move stock rest needs) :
    (ledger t stock).Perm (((needs.filter fun f => !f.persistent).flatMap pick) ++ ledger t rest) := by
  have p := (move.consume.flatMap_right pick).append_right (Log t)
  simpa only [ledger,List.flatMap_append,List.append_assoc] using p

theorem after_perm (t : RawTrace) (a : Act) (rest : List Item) :
    (Emitted a ++ ledger t rest).Perm (ledger (.execute a :: t) (coreGive a ++ rest)) := by
  have p : (a.events.flatMap pick ++ rest.flatMap pick).Perm
      (rest.flatMap pick ++ a.events.flatMap pick) := List.perm_append_comm
  have h := (p.append_right (Log t)).append_left ((coreGive a).flatMap pick)
  simpa only [Emitted,ledger,Log,List.flatMap_cons,Action.events,List.flatMap_append,
    List.append_assoc] using h

-- Injectivity is used solely to recover the fresh server exponent from a
-- collision of the same family. No secrecy assumption enters this invariant.
theorem recover {e f : Entry} {n m : Nat}
    (he : Shape e (atom n)) (hf : Shape f (atom m)) (h : Clash e f) : n = m := by
  obtain ⟨_,_,_,_,ec,eu,ed⟩ := he
  obtain ⟨_,_,_,_,fc,fu,fd⟩ := hf
  unfold Clash at h
  rw [ec,eu,ed,fc,fu,fd] at h
  rcases h with hc | hu | hd
  · exact g_atom_inj (mix_inj (mix_inj (mac_inj (mac_inj hc).1).1).1).2
  · exact g_atom_inj (mix_inj (mix_inj (expand_inj hu).1).1).2
  · exact g_atom_inj (mix_inj (mix_inj (expand_inj hd).1).1).2

theorem invariant {t stock available allocated}
    (run : Exec t stock available allocated) : Sound t (ledger t stock) := by
  induction run with
  | nil => exact ⟨by simp [ledger, Log], List.Pairwise.nil⟩
  | @generate t stock available allocated n past fresh ih =>
    exact ⟨ih.shape, ih.separate⟩
  | @execute t stock available allocated a rest left past allowed atoms tokens move ih =>
    have old : Sound t (Spent a ++ ledger t rest) := ih.perm (before_perm t move)
    have extended : Sound (.execute a :: t) (Spent a ++ ledger t rest) := by
      refine ⟨?_, old.separate⟩
      intro e he
      obtain ⟨n,hs,b,hb,hx⟩ := old.shape e he
      exact ⟨n,hs,b,List.mem_cons_of_mem _ hb,hx⟩
    refine Sound.perm ?_ (after_perm t a rest)
    rcases flow a allowed with same | ⟨e,y,hy,hs,eq⟩
    · rw [same]
      exact extended
    obtain ⟨n,rfl⟩ := atoms y hy
    rw [eq, List.cons_append]
    refine ⟨?_, List.pairwise_cons.mpr ⟨?_,extended.separate⟩⟩
    · intro f hf
      rcases List.mem_cons.mp hf with rfl | hf
      · exact ⟨n,hs,a,List.mem_cons_self ..,hy⟩
      · exact extended.shape f hf
    · intro f hf hc
      obtain ⟨m,hs',b,hb,hx⟩ := old.shape f hf
      have eqnm := recover hs hs' hc
      subst m
      have hm := tokens.mem_iff.mpr (List.mem_append_left left hy)
      exact (simulation past).2.2.disjoint _ hm b hb hx
  | @receive t stock available allocated m rest past move ih =>
    have h : Sound t (ledger t rest) := ih.perm (before_perm t move)
    exact ⟨h.shape,h.separate⟩
  | @send t stock available allocated m rest past move ih =>
    have h : Sound t (ledger t rest) := ih.perm (before_perm t move)
    exact ⟨h.shape,h.separate⟩

def observation (e : Entry) : Item :=
  ⟨"JointRegistered", false, [e.c,e.root,e.sid,e.hf,e.ck,e.uk,e.dk]⟩

theorem observe {t : RawTrace} {e : Entry} {i : Nat}
    (h : At t (observation e) i) : e ∈ Log t := by
  obtain ⟨later,a,b,rfl,ha,_⟩ := h
  exact List.mem_flatMap.mpr ⟨a,List.mem_append_right _ (List.mem_cons_self ..),
    List.mem_flatMap.mpr ⟨_,ha,List.mem_cons_self ..⟩⟩

theorem collide {es : List Entry} (hp : es.Pairwise (fun a b => ¬ Clash a b))
    {e f : Entry} (he : e ∈ es) (hf : f ∈ es) (h : Clash e f) : e = f := by
  induction es with
  | nil => cases he
  | cons g es ih =>
    obtain ⟨sep,tail⟩ := List.pairwise_cons.mp hp
    rcases List.mem_cons.mp he with rfl | he1 <;> rcases List.mem_cons.mp hf with rfl | hf1
    · rfl
    · exact False.elim (sep _ hf1 h)
    · exact False.elim (sep _ he1 (flip h))
    · exact ih tail he1 hf1

theorem first_or_later {a : Action} {t : RawTrace} {e : Entry} {i : Nat}
    (h : At (a::t) (observation e) i) :
    (e ∈ a.events.flatMap pick ∧ i = t.length) ∨ At t (observation e) i := by
  obtain ⟨l,b,u,eq,hb,hi⟩ := h
  cases l with
  | nil =>
    obtain ⟨rfl,rfl⟩ := List.cons.inj eq
    exact Or.inl ⟨List.mem_flatMap.mpr ⟨_,hb,List.mem_cons_self ..⟩,hi⟩
  | cons d l =>
    exact Or.inr ⟨l,b,u,(List.cons.inj eq).2,hb,hi⟩

theorem no_repeat {t : RawTrace} (hp : (Log t).Pairwise (fun a b => ¬ Clash a b))
    {e : Entry} {i j : Nat} (hi : At t (observation e) i)
    (hj : At t (observation e) j) : i = j := by
  induction t with
  | nil => cases observe hi
  | cons a t ih =>
    change List.Pairwise _ (a.events.flatMap pick ++ Log t) at hp
    obtain ⟨_,tail,sep⟩ := List.pairwise_append.mp hp
    rcases first_or_later hi with ⟨h,i'⟩ | h <;> rcases first_or_later hj with ⟨g,j'⟩ | g
    · exact i'.trans j'.symm
    · exact False.elim (sep e h e (observe g) (Or.inl rfl))
    · exact False.elim (sep e g e (observe h) (Or.inl rfl))
    · exact ih tail h g
end MBoxPSK.Wire.Scope

namespace MBoxPSK.Wire
open Scope

theorem joint_registered_output_scope {t stock available allocated}
    (run : Exec t stock available allocated) :
    MBoxJointComposition.joint_registered_output_scope (ev t) := by
  intro c r s h k u d c' r' s' h' k' u' d' i j p
  let e : Entry := ⟨c,r,s,h,k,u,d⟩
  let f : Entry := ⟨c',r',s',h',k',u',d'⟩
  obtain ⟨hi,hj,hc⟩ := p
  change At t (observation e) i at hi
  change At t (observation f) j at hj
  have hp := (List.pairwise_append.mp (invariant run).separate).2.1
  have eq := collide hp (observe hi) (observe hj) hc
  have same := no_repeat hp hi (eq.symm ▸ hj : At t (observation e) j)
  exact ⟨congrArg Entry.c eq,congrArg Entry.root eq,congrArg Entry.sid eq,
    congrArg Entry.hf eq,congrArg Entry.ck eq,congrArg Entry.uk eq,congrArg Entry.dk eq,same⟩

theorem joint_registered_key_families_disjoint {t stock available allocated}
    (run : Exec t stock available allocated) :
    ∀ c r s h k u d c' r' s' h' k' u' d' i j,
      (ev t).JointRegistered c r s h k u d i ∧ (ev t).JointRegistered c' r' s' h' k' u' d' j →
      ¬ k = u' ∧ ¬ k = d' ∧ ¬ u = d' := by
  intro c r s h k u d c' r' s' h' k' u' d' i j p
  let e : Entry := ⟨c,r,s,h,k,u,d⟩
  let f : Entry := ⟨c',r',s',h',k',u',d'⟩
  obtain ⟨hi,hj⟩ := p
  change At t (observation e) i at hi
  change At t (observation f) j at hj
  have sound := invariant run
  obtain ⟨_,⟨_,_,_,_,ec,eu,_⟩,_⟩ := sound.shape e (List.mem_append_right _ (observe hi))
  obtain ⟨_,⟨_,_,_,_,_,fu,fd⟩,_⟩ := sound.shape f (List.mem_append_right _ (observe hj))
  change e.ck ≠ f.uk ∧ e.ck ≠ f.dk ∧ e.uk ≠ f.dk
  rw [ec,eu,fu,fd]
  exact ⟨mac_ne_expand _ _ _ _,mac_ne_expand _ _ _ _,
    fun eq => (by decide : ("split-c1" : String) ≠ "split-c2") (lit_inj (expand_inj eq).2)⟩

#print axioms MBoxPSK.Wire.joint_registered_output_scope
#print axioms MBoxPSK.Wire.joint_registered_key_families_disjoint
end MBoxPSK.Wire
