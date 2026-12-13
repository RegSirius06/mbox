import Shared

namespace MBoxPSK.Wire
set_option maxHeartbeats 3200000
set_option maxRecDepth 8192

/-! Indexed provenance of internal premises. Projection forgets consumption only
    when finding *a* producer. All event times refer to the original wire. -/
namespace Provenance

private abbrev Source := RuleSchema → List (Fact (Term String))

private def producers (src : Source) (tag : String) : List RuleSchema :=
  rules.filter fun r => (src r).any fun f => f.tag == tag

private def fields (tag : String) (fs : List Item) :=
  (fs.filter fun f => f.tag == tag).map Fact.args

private theorem select {r target : RuleSchema} {ρ : Env} {tag : String}
    {src : Source} (hr : r ∈ rules) (unique : producers src tag = [target])
    {args : List Msg} (hf : (⟨tag,false,args⟩ : Item) ∈ instantiate (inst ρ) (src r)) :
    r = target ∧ args ∈ fields tag (instantiate (inst ρ) (src r)) := by
  refine ⟨?_,List.mem_map.mpr ⟨_,List.mem_filter.mpr ⟨hf,beq_iff_eq.mpr rfl⟩,rfl⟩⟩
  obtain ⟨g, hg, he⟩ := List.mem_map.mp hf
  have hm : r ∈ producers src tag :=
    List.mem_filter.mpr ⟨hr, List.any_eq_true.mpr ⟨g,hg,beq_iff_eq.mpr (congrArg Fact.tag he)⟩⟩
  rw [unique] at hm
  exact List.mem_singleton.mp hm

private def Step (t : RawTrace) (i : Nat) (r : RuleSchema) (ρ : Env) :=
  ∃ l b, t = l ++ Action.execute (.fire r ρ) :: b ∧ i = b.length

variable {t : RawTrace} {stock available allocated : List _} {i : Nat}
    {r : RuleSchema} {ρ : Env}

private theorem Step.fire (run : Exec t stock available allocated) (h : Step t i r ρ) :
    ∃ b l, t = l ++ Action.execute (.fire r ρ) :: b ∧ i = b.length ∧
      Enabled (project b) (.fire r ρ) := by
  obtain ⟨l,b,rfl,rfl⟩ := h
  obtain ⟨_,_,_,hp⟩ := execution_prefix (later := l) run
  have hv := (simulation hp).1
  change Valid (.fire r ρ :: project b) at hv
  cases hv with
  | cons _ step => exact ⟨b,l,rfl,rfl,step⟩

private theorem Step.emit {e : Item} (h : Step t i r ρ) (he : e ∈ (Act.fire r ρ).events) :
    At t e i := by
  obtain ⟨l,b,rfl,rfl⟩ := h
  exact ⟨l,_,b,rfl,he,rfl⟩

private theorem event (run : Exec t stock available allocated) (r : RuleSchema)
    {tag : String} {args : List Msg} (he : At t ⟨tag,false,args⟩ i)
    (internal : tag ≠ "K") (unique : producers RuleSchema.actions tag = [r]) :
    ∃ ρ, Step t i r ρ ∧ args ∈ fields tag (Act.fire r ρ).events := by
  obtain ⟨l,a,b,rfl,he,rfl⟩ := he
  cases a with
  | execute u =>
    cases u with
    | fire s σ =>
      have hs : Step (l ++ Action.execute (.fire s σ) :: b) b.length s σ := ⟨l,b,rfl,rfl⟩
      obtain ⟨_,_,_,_,en⟩ := hs.fire run
      obtain ⟨rfl,hf⟩ := select (r := s) (ρ := σ) en.allowed unique he
      exact ⟨σ,hs,hf⟩
    | _ => cases he
  | send m =>
    have eq : (⟨tag,false,args⟩ : Item) = kEvent m := List.mem_singleton.mp he
    exact False.elim (internal (congrArg Fact.tag eq))
  | _ => cases he

private theorem find {u : Act} {b : RawTrace} (h : u ∈ project b) :
    ∃ l v, b = l ++ Action.execute u :: v ∧ v.length < b.length := by
  induction b with
  | nil => cases h
  | cons a b ih =>
    have lift (hm : u ∈ project b) :
        ∃ l v, a :: b = l ++ Action.execute u :: v ∧ v.length < (a :: b).length := by
      obtain ⟨l,v,hb,hv⟩ := ih hm
      exact ⟨a :: l,v,by rw [hb]; rfl, Nat.lt_succ_of_lt hv⟩
    cases a with
    | execute w =>
      change u ∈ w :: project b at h
      rcases List.mem_cons.mp h with rfl | old
      · exact ⟨[],b,rfl,Nat.lt_succ_self _⟩
      · exact lift old
    | _ => exact lift h

private theorem Step.prev (run : Exec t stock available allocated) (h : Step t i r ρ)
    (target : RuleSchema) (tag : String) (args : List Msg)
    (hf : (⟨tag,false,args⟩ : Item) ∈ (Act.fire r ρ).needs)
    (internal : tag ≠ "Known") (unique : producers modelPost tag = [target]) :
    ∃ j σ, Step t j target σ ∧ j < i ∧ args ∈ fields tag (Act.fire target σ).gives := by
  obtain ⟨b,l,rfl,rfl,en⟩ := h.fire run
  obtain ⟨u,hu,hg⟩ := en.pre _ hf
  obtain ⟨k,v,hb,hv⟩ := find hu
  cases u with
  | fire s σ =>
    have hs : Step (l ++ Action.execute (.fire r ρ) :: b) v.length s σ :=
      ⟨l ++ Action.execute (.fire r ρ) :: k,v,by simp [hb,List.append_assoc],rfl⟩
    obtain ⟨_,_,_,_,prior⟩ := hs.fire run
    obtain ⟨rfl,hm⟩ := select (r := s) (ρ := σ) prior.allowed unique hg
    exact ⟨_,σ,hs,hv,hm⟩
  | _ =>
    simp only [Act.gives,List.mem_singleton] at hg
    exact False.elim (internal (congrArg Fact.tag hg))

private def part (xs : List Msg) (n : Nat) : Msg := xs[n]?.getD (lit "")
private def out (r : RuleSchema) (ρ : Env) := ((Act.fire r ρ).gives[0]?.map Fact.args).getD []
private def noise (ρ : Env) := ((Act.fire r07 ρ).events[3]?.map Fact.args).getD []

private def Shape (sid hf rk up down : Msg) : Prop :=
  ∃ k, rk = bin .mac (bin .mac k (lit "MBOX-NOISE-CONTROL-EXPORT-V1-NUL"))
        (bin .pair (lit "MBOX-HTTP-CONTROL-V2-NUL-KEY-NUL") (bin .pair hf sid)) ∧
    up = bin .expand k (lit "split-c1") ∧ down = bin .expand k (lit "split-c2")

private theorem unique_shape {sid h h' rk u u' d d' : Msg}
    (hs : Shape sid h rk u d) (hc : Shape sid h' rk u' d') : h = h' ∧ u = u' ∧ d = d' := by
  obtain ⟨k, h1, rfl, rfl⟩ := hs
  obtain ⟨k', h2, rfl, rfl⟩ := hc
  obtain ⟨a,b⟩ := mac_inj (h1.symm.trans h2)
  obtain rfl := (mac_inj a).1
  exact ⟨(pair_inj (pair_inj b).2).1, rfl, rfl⟩

private theorem pending_shape (σ : Env) :
    let l := out r05 σ
    Shape (part l 1) (part l 3) (part l 4) (part l 5) (part l 6) := by
  exact ⟨_,rfl,rfl,rfl⟩

private theorem prior_server (run : Exec t stock available allocated) (h : Step t i r10 ρ) :
    ∃ hf uk dk p,
      (ev t).ServerCandidate (ρ "c") (ρ "root") hf (ρ "rootKey") uk dk p ∧ p < i ∧
      Shape (ρ "root") hf (ρ "rootKey") uk dk := by
  obtain ⟨p,σ,hs,lt,eq⟩ := h.prev run r06 "ServerRootPending"
    [ρ "c", ρ "root", ρ "rootKey", ρ "upKey", ρ "downKey", ρ "ident"]
    (List.mem_cons_self ..) (by decide) rfl
  change _ ∈ [[σ "c",σ "sid",σ "controlKey",σ "upKey",σ "downKey",σ "ident"]] at eq
  simp only [List.mem_singleton,List.cons.injEq] at eq
  obtain ⟨hc,hr,hk,_⟩ := eq
  rw [hc,hr,hk]
  refine ⟨σ "hf", σ "upKey", σ "downKey", p, hs.emit (List.mem_cons_self ..), lt, ?_⟩
  obtain ⟨_,τ,_,_,hp⟩ := hs.prev run r05 "PendingInitialRoot"
    [σ "c",σ "sid",σ "ypub",σ "hf",σ "controlKey",σ "upKey",σ "downKey",σ "ident",σ "ct2"]
    (List.mem_cons_self ..) (by decide) rfl
  change _ ∈ [out r05 τ] at hp
  have shape := pending_shape τ
  dsimp only at shape
  rw [← List.mem_singleton.mp hp] at shape
  exact shape

private theorem prior_client (run : Exec t stock available allocated) (h : Step t i r11 ρ) :
    ∃ hf uk dk q,
      (ev t).ClientNoiseComplete (ρ "c") (ρ "root") hf (ρ "rootKey") uk dk q ∧ q < i ∧
      Shape (ρ "root") hf (ρ "rootKey") uk dk := by
  obtain ⟨j,σ,hs,lt,eq⟩ := h.prev run r09 "ClientBindSent"
    [ρ "c",ρ "root",ρ "rootKey",ρ "upKey",ρ "downKey",ρ "ident",ρ "aptcpSID"]
    (List.mem_cons_self ..) (by decide) rfl
  change _ ∈ [[σ "c",σ "root",σ "rootKey",σ "upKey",σ "downKey",σ "ident",σ "~aptcpSID"]] at eq
  simp only [List.mem_singleton,List.cons.injEq] at eq
  obtain ⟨hc,hr,hk,_⟩ := eq
  rw [hc,hr,hk]
  obtain ⟨q,τ,ht,lt',eq'⟩ := hs.prev run r07 "ClientRootPending"
    [σ "c",σ "root",σ "rootKey",σ "upKey",σ "downKey",σ "ident"]
    (List.mem_cons_self ..) (by decide) rfl
  let f := part (noise τ)
  change _ ∈ [[τ "c",τ "sid",f 3,f 4,f 5,τ "ident"]] at eq'
  simp only [List.mem_singleton,List.cons.injEq] at eq'
  obtain ⟨hc',hr',hk',_⟩ := eq'
  rw [hc',hr',hk']
  exact ⟨f 2, f 4, f 5, q, ht.emit (List.mem_cons_of_mem _ (List.mem_cons_of_mem _
    (List.mem_cons_of_mem _ (List.mem_cons_self ..)))),Nat.lt_trans lt' lt,⟨_,rfl,rfl,rfl⟩⟩

end Provenance

open Provenance
variable {t : RawTrace} {stock available allocated : List _}

theorem joint_matching_bind_has_matching_noise (run : Exec t stock available allocated) :
    MBoxJointComposition.joint_matching_bind_has_matching_noise (ev t) := by
  rintro c root a rk i j ⟨hi,hj⟩
  obtain ⟨ρ,hs,es⟩ := event run r10 hi (by decide) rfl
  obtain ⟨σ,hc,ec⟩ := event run r11 hj (by decide) rfl
  change _ ∈ [[ρ "c",ρ "root",ρ "aptcpSID",ρ "rootKey"]] at es
  change _ ∈ [[σ "c",σ "root",σ "aptcpSID",σ "rootKey"]] at ec
  simp only [List.mem_singleton,List.cons.injEq] at es ec
  obtain ⟨sc,sr,_,sk,_⟩ := es
  obtain ⟨cc,cr,_,ck,_⟩ := ec
  have sv := prior_server run hs
  have cl := prior_client run hc
  rw [← sc, ← sr, ← sk] at sv
  rw [← cc, ← cr, ← ck] at cl
  obtain ⟨hf,uk,dk,p,hp,hpi,sp⟩ := sv
  obtain ⟨_,_,_,q,hq,hqj,sq⟩ := cl
  obtain ⟨rfl,rfl,rfl⟩ := unique_shape sp sq
  exact ⟨_,_,_,p,q,hp,hq,hpi,hqj⟩

theorem joint_aux_initial_observation_pairs (run : Exec t stock available allocated) :
    MBoxJointComposition.joint_aux_initial_observation_pairs (ev t) := by
  constructor
  · intro c root hf rk uk dk i h
    obtain ⟨ρ,hs,eq⟩ := event run r06 h (by decide) rfl
    change _ ∈ [[ρ "c",ρ "sid",ρ "hf",ρ "controlKey",ρ "upKey",ρ "downKey"]] at eq
    simp only [List.mem_singleton,List.cons.injEq] at eq
    obtain ⟨rfl,rfl,rfl,rfl,rfl,rfl,_⟩ := eq
    exact hs.emit (List.mem_cons_of_mem _ (List.mem_cons_self ..))
  · intro c root hf rk uk dk i h
    obtain ⟨ρ,hs,eq⟩ := event run r07 h (by decide) rfl
    let f := part (noise ρ)
    change _ ∈ [[ρ "c",ρ "sid",f 2,f 3,f 4,f 5]] at eq
    simp only [List.mem_singleton,List.cons.injEq] at eq
    obtain ⟨rfl,rfl,rfl,rfl,rfl,rfl,_⟩ := eq
    exact hs.emit (List.mem_cons_of_mem _ (List.mem_cons_of_mem _ (List.mem_cons_of_mem _
      (List.mem_cons_of_mem _ (List.mem_cons_self ..)))))

theorem joint_client_root_chain (run : Exec t stock available allocated) :
    MBoxJointComposition.joint_client_root_chain (ev t) := by
  intro c root ep rk i h
  obtain ⟨ρ,hs,eq⟩ := event run r12 h (by decide) rfl
  change _ ∈ [[ρ "c",ρ "root",bin .exp (lit "g") (ρ "~rx"),ρ "rootKey"]] at eq
  simp only [List.mem_singleton,List.cons.injEq] at eq
  obtain ⟨rfl,rfl,rfl,rfl,_⟩ := eq
  obtain ⟨b,σ,hb,hbi,pre⟩ := hs.prev run r11 "ClientRootBound"
    [ρ "c",ρ "root",ρ "rootKey",ρ "upRoot",ρ "downRoot",ρ "ident",ρ "aptcpSID"]
    (List.mem_cons_of_mem _ (List.mem_cons_self ..)) (by decide) rfl
  change _ ∈ [[σ "c",σ "root",σ "rootKey",σ "upKey",σ "downKey",σ "ident",σ "aptcpSID"]] at pre
  simp only [List.mem_singleton,List.cons.injEq] at pre
  obtain ⟨hc,hr,hk,_⟩ := pre
  rw [hc,hr,hk]
  obtain ⟨hf,uk,dk,n,hn,hnb,_⟩ := prior_client run hb
  exact ⟨σ "aptcpSID",hf,uk,dk,n,b,hn,hb.emit (List.mem_cons_self ..),hnb,hbi⟩

private theorem resume_step_chain {i : Nat} {ρ : Env} (run : Exec t stock available allocated)
    (hs : Step t i r14 ρ) :
    ∃ h, (ev t).ServerResumeHandshakeComplete (ρ "c") (ρ "root") (ρ "sid2") (ρ "xpub")
            (ρ "hf2") (ρ "carrierKey2") (ρ "upKey2") (ρ "downKey2") h ∧ h < i := by
  obtain ⟨h,τ,ht,hhi,pre⟩ := hs.prev run r13 "PendingResume"
    [ρ "c",ρ "root",ρ "xpub",bin .mac (ρ "rootKey") (resumeMsg (ρ "root") (ρ "xpub")),
     ρ "ident",ρ "sid2",ρ "ypub",ρ "hf2",ρ "carrierKey2",ρ "upKey2",ρ "downKey2",ρ "ct2"]
    (List.mem_cons_self ..) (by decide) rfl
  let f := part (out r13 τ)
  change _ ∈ [[τ "c",τ "root",τ "xpub",τ "proof",τ "ident",τ "~sid2",
               f 6,f 7,f 8,f 9,f 10,f 11]] at pre
  simp only [List.mem_singleton,List.cons.injEq] at pre
  obtain ⟨hc,hr,he,_,_,hsid,_,hf,hk,hu,hd,_⟩ := pre
  rw [hc,hr,he,hsid,hf,hk,hu,hd]
  exact ⟨h,ht.emit (List.mem_cons_of_mem _ (List.mem_cons_of_mem _
    (List.mem_cons_of_mem _ (List.mem_cons_self ..)))),hhi⟩

theorem joint_server_root_chain (run : Exec t stock available allocated) :
    MBoxJointComposition.joint_server_root_chain (ev t) := by
  intro c root sid ep yp hf rk ck uk dk i h
  obtain ⟨ρ,hs,eq⟩ := event run r15 h (by decide) rfl
  change _ ∈ [[ρ "c",ρ "root",ρ "sid2",ρ "xpub",ρ "ypub",ρ "hf2",ρ "rootKey",
    ρ "carrierKey2",ρ "upKey2",ρ "downKey2"]] at eq
  simp only [List.mem_singleton,List.cons.injEq] at eq
  obtain ⟨rfl,rfl,rfl,rfl,rfl,rfl,rfl,rfl,rfl,rfl,_⟩ := eq
  obtain ⟨z,σ,hz,hzi,pre⟩ := hs.prev run r14 "AuthorizedResume"
    [ρ "c",ρ "root",ρ "xpub",ρ "rootKey",ρ "ident",ρ "sid2",ρ "ypub",ρ "hf2",
     ρ "carrierKey2",ρ "upKey2",ρ "downKey2",ρ "ct2"] (List.mem_cons_self ..) (by decide) rfl
  change _ ∈ [[σ "c",σ "root",σ "xpub",σ "rootKey",σ "ident",σ "sid2",σ "ypub",σ "hf2",
     σ "carrierKey2",σ "upKey2",σ "downKey2",σ "ct2"]] at pre
  simp only [List.mem_singleton,List.cons.injEq] at pre
  obtain ⟨hc,hr,he,hk,_,hsid,_,hf,hck,hu,hd,_⟩ := pre
  rw [hc,hr,he,hk,hsid,hf,hck,hu,hd]
  obtain ⟨h0,hhs,hhz⟩ := resume_step_chain run hz
  obtain ⟨b,τ,hb,hbz,prev⟩ := hz.prev run r10 "ServerRootBound"
    [σ "c",σ "root",σ "rootKey",σ "upRoot",σ "downRoot",σ "ident",σ "aptcpSID"]
    (List.mem_cons_of_mem _ (List.mem_cons_self ..)) (by decide) rfl
  change _ ∈ [[τ "c",τ "root",τ "rootKey",τ "upKey",τ "downKey",τ "ident",τ "aptcpSID"]] at prev
  simp only [List.mem_singleton,List.cons.injEq] at prev
  obtain ⟨hc',hr',hk',_⟩ := prev
  obtain ⟨rhf,ru,rd,p,hp,hpb,_⟩ := prior_server run hb
  refine ⟨τ "aptcpSID",rhf,ru,rd,p,b,h0,z,?_,?_,hhs,hz.emit (List.mem_cons_self ..),
    hpb,hbz,hhz,hzi⟩
  · rw [hc',hr',hk']
    exact hp
  · rw [hc',hr',hk']
    exact hb.emit (List.mem_cons_self ..)

#print axioms MBoxPSK.Wire.joint_server_root_chain
#print axioms MBoxPSK.Wire.joint_client_root_chain
#print axioms MBoxPSK.Wire.joint_aux_initial_observation_pairs
#print axioms MBoxPSK.Wire.joint_matching_bind_has_matching_noise
end MBoxPSK.Wire
