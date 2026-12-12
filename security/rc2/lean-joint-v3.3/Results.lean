import Authentication
import Structure
import Scope
import ExactResume
import Exact

namespace MBoxPSK.Wire
open Shape
set_option maxHeartbeats 2000000
set_option maxRecDepth 8192
variable {t : RawTrace} {stock : List Item} {available allocated : List Msg}
  {e : Item} {i j : Nat} {c r s hf k u d : Msg}

private theorem past_lift (l : RawTrace) (a : Action) (b : RawTrace) :
    ∀ f, Seen (project b) f → ∃ j, At (l ++ a :: b) f j ∧ j < b.length := by
  intro f seen
  obtain ⟨j,⟨m,z,y,eq,mem,ord⟩,lt⟩ := seen_before seen
  exact ⟨j,⟨l ++ a :: m,z,y,by simp [eq],mem,ord⟩,lt⟩

private theorem incl (l : RawTrace) (a : Action) (b : RawTrace) :
    project b ⊆ project (l ++ a :: b) := by
  intro x mem
  induction l with
  | nil => cases a <;> first | exact mem | exact List.mem_cons_of_mem _ mem
  | cons z _ ih => cases z <;> first | exact ih | exact List.mem_cons_of_mem _ ih

private theorem previous (run : Exec t stock available allocated) (he : At t e i)
    (prot : e.tag ≠ "K") :
    ∃ b, Valid b ∧ Obs b e ∧ (∀ f, Seen b f → ∃ j, At t f j ∧ j < i) := by
  obtain ⟨l,a,b,rfl,mem,rfl⟩ := he
  obtain ⟨_,_,_,hp⟩ := execution_prefix (later := l) (before := a :: b) run
  cases a with
  | execute z =>
    have hv : Valid (z :: project b) := (simulation hp).1
    cases hv with
    | cons prev step => exact ⟨_,prev,current prev step mem,past_lift l _ b⟩
  | send m =>
    have eq : e = kEvent m := List.mem_singleton.mp mem
    exact False.elim (prot (congrArg Fact.tag eq))
  | _ => cases mem

private theorem history (he : At t e i) (prot : e.tag ≠ "K") : Seen (project t) e := by
  obtain ⟨l,a,b,rfl,mem,_⟩ := he
  cases a with
  | execute z =>
    refine ⟨z,?_,mem⟩
    induction l with
    | nil => exact List.mem_cons_self ..
    | cons w _ ih => cases w <;> first | exact ih | exact List.mem_cons_of_mem _ ih
  | send m =>
    have eq : e = kEvent m := List.mem_singleton.mp mem
    exact False.elim (prot (congrArg Fact.tag eq))
  | _ => cases mem

theorem joint_bind_origin (run : Exec t stock available allocated) :
    Original.joint_bind_origin (At t) := by
  constructor
  · intro c s a k i he
    obtain ⟨b,v,obs,lift⟩ := previous (e := accepted c s a k) run he (by simp [accepted, bound, completed])
    rcases server_bind v obs with h|h|h
    · exact Or.inl (lift _ h)
    · exact Or.inr (Or.inl (lift _ h))
    · exact Or.inr (Or.inr (Or.inl (lift _ h)))
  · intro c s a k i he
    obtain ⟨b,v,obs,lift⟩ := previous (e := bound c s a k) run he (by simp [accepted, bound, completed])
    rcases client_bind v obs with h|h|h
    · exact Or.inl (lift _ h)
    · exact Or.inr (Or.inl (lift _ h))
    · exact Or.inr (Or.inr (Or.inl (lift _ h)))

theorem joint_completed_origin_or_credentials (run : Exec t stock available allocated) :
    Original.joint_completed_origin_or_credentials (At t) := by
  intro c r s hf k u d i he
  obtain ⟨b,v,obs,lift⟩ := previous (e := completed c r s hf k u d) run he (by simp [accepted, bound, completed])
  rcases completion (c := c) (r := r) (s := s) (hf := hf) (k := k) (u := u) (d := d)
      v obs with h|h
  · exact Or.inl (lift _ h)
  · exact Or.inr (Or.inl (lift _ h))

theorem joint_clean_resume_registration_chain (run : Exec t stock available allocated) :
    Original.joint_clean_resume_registration_chain (At t) :=
  MBoxJointComposition.final_from_contracts (ev t)
    (joint_server_root_chain run) (joint_client_root_chain run)
    (joint_registered_output_scope run) (joint_matching_bind_has_matching_noise run)
    (original_resume_authorization run) (joint_bind_origin run)
    (joint_completed_origin_or_credentials run) (joint_aux_initial_observation_pairs run)

-- No rule of this theory emits K. K observes the message before an In
-- is delivered. In particular k is unrelated to the two matching times.
private theorem noK {a : Act} (ok : a.allowed) : kEvent k ∉ a.events := by
  cases a with
  | fire r ρ =>
    have clear : ∀ rule ∈ rules, ∀ f ∈ rule.actions, f.tag ≠ "K" := by decide
    intro he
    obtain ⟨f,hm,eq⟩ := List.mem_map.mp he
    exact clear r ok f hm (congrArg Fact.tag eq)
  | _ => exact List.not_mem_nil

private theorem k_prefix {m : Msg} (run : Exec t stock available allocated)
    (he : At t (kEvent m) i) :
    ∃ b, Valid b ∧ b ⊆ project t ∧ Has b (known m) ∧
      (∀ f, Seen b f → ∃ j, At t f j ∧ j < i) := by
  obtain ⟨l,a,b,rfl,mem,rfl⟩ := he
  obtain ⟨_,_,_,hp⟩ := execution_prefix (later := l) (before := a :: b) run
  cases a with
  | execute z =>
    have hv : Valid (z :: project b) := (simulation hp).1
    cases hv with
    | cons prev step => exact False.elim (noK step.allowed mem)
  | send m' =>
    have eq : kEvent m = kEvent m' := List.mem_singleton.mp mem
    simp [kEvent] at eq
    subst m'
    have kn := send_requires_knowledge hp
    have hv : Valid (project b) := (simulation hp).1
    exact ⟨_,hv,incl l _ b,kn,past_lift l _ b⟩
  | _ => cases mem

private theorem lift_has {b h : History} {f : Item} (sub : b ⊆ h) (m : Has b f) : Has h f := by
  obtain ⟨a,ha,hf⟩ := m
  exact ⟨a,sub ha,hf⟩

-- The equality of the two derived control keys fixes the first public
-- value via the KDF tree. The server's final ee is therefore (g^x)^y.
-- No honest-peer or matching-public-value assumption is added.
private theorem matched (run : Exec t stock available allocated)
    (hr : At t (registered c r s hf k u d) i)
    (hc : At t (completed c r s hf k u d) j) :
    Control (project t) c s k ∧ ∃ ck, k = ctl ck hf s ∧
      ¬ Has (project t) (known ck) ∧ ¬ Has (project t) (known u) ∧
      ¬ Has (project t) (known d) := by
  have v := (simulation run).1
  have reg : ∃ ct, Server (project t) c r s hf k u d ct :=
    Shape.observe v (history hr (by simp [registered]))
  have cli : Client (project t) c r s hf k u d :=
    Shape.observe v (history hc (by simp [completed]))
  obtain ⟨ct,h⟩ := reg
  refine ⟨h.key,?_⟩
  obtain ⟨_,ep,y,first,_,⟨p,es,_,_,_,_,rfl,_⟩,hy,_,⟨_,hk,hu,hd⟩,_⟩ := h
  obtain ⟨_,x,yp,first',_,⟨hx,_,_,_,_,_,_,rfl,_⟩,_,keys,_⟩ := cli
  have eq := (mac_inj (mac_inj (hk.symm.trans keys.2.1)).1).1
  have e := (start_inj (mix_inj (mix_inj eq).1).1).2.1
  subst ep
  refine ⟨_,hk,DH.mix_hidden v hx hy _,?_,?_⟩
  · rw [hu]
    exact DH.split_hidden v hx hy _ _
  · rw [hd]
    exact DH.split_hidden v hx hy _ _

theorem joint_matched_control_knowledge_requires_reveal (run : Exec t stock available allocated) :
    Original.joint_matched_control_knowledge_requires_reveal (At t) := by
  intro c r s hf k u d i j time evs
  obtain ⟨hr,hc,kn⟩ := evs
  obtain ⟨co,ck,rfl,hidden,_⟩ := matched (c := c) (r := r) (s := s) (hf := hf)
    (k := k) (u := u) (d := d) run hr hc
  obtain ⟨b,v,sub,h,lift⟩ := k_prefix run kn
  rcases known_control v h with bad|⟨c',s',seen⟩
  · exact False.elim (hidden (lift_has sub bad))
  · have full : Seen (project t) (leak c' s' (ctl ck hf s)) := by
      obtain ⟨a,ma,he⟩ := seen
      exact ⟨a,sub ma,he⟩
    have valid := (simulation run).1
    obtain ⟨rfl,rfl⟩ := control_scope (c' := c') (s' := s') valid co (Shape.observe valid full)
    exact lift _ seen

theorem joint_matched_directional_secrecy (run : Exec t stock available allocated) :
    Original.joint_matched_directional_secrecy (At t) := by
  intro c r s hf k u d i j evs
  obtain ⟨hr,hc⟩ := evs
  obtain ⟨_,_,_,_,hu,hd⟩ := matched (c := c) (r := r) (s := s) (hf := hf)
    (k := k) (u := u) (d := d) run hr hc
  constructor
  · rintro ⟨_,kn⟩
    obtain ⟨_,_,sub,h,_⟩ := k_prefix run kn
    exact hu (lift_has sub h)
  · rintro ⟨_,kn⟩
    obtain ⟨_,_,sub,h,_⟩ := k_prefix run kn
    exact hd (lift_has sub h)

#print axioms MBoxPSK.Wire.joint_bind_origin
#print axioms MBoxPSK.Wire.joint_completed_origin_or_credentials
#print axioms MBoxPSK.Wire.joint_matched_control_knowledge_requires_reveal
#print axioms MBoxPSK.Wire.joint_matched_directional_secrecy
#print axioms MBoxPSK.Wire.joint_clean_resume_registration_chain
end MBoxPSK.Wire
