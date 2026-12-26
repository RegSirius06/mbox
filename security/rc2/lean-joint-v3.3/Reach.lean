import Source
import Exact

namespace MBoxPSK.Source
open Ground
namespace Replay

set_option maxHeartbeats 3200000
set_option maxRecDepth 8192

/-! A checked run of the full ground theory including all network transfers.
The substitution pattern extends v3.2 Witness.lean (same names 0..10).
Sorting nested DH powers only simplifies comparison of this certificate.
The replay proves the original ground rules modulo E, without a new equation. -/
private def swapDH : T → T
  | .binary .exp (.binary .exp (.pub "g") (.name i)) (.name j) =>
    .binary .exp (.binary .exp (.pub "g") (.name (min i j))) (.name (max i j))
  | v => v

private theorem swap_eq (v : T) : q (swapDH v) = q v := by
  unfold swapDH
  split
  · next i j =>
      by_cases h : i ≤ j
      · rw [Nat.min_eq_left h, Nat.max_eq_right h]
      · have g := Nat.le_of_not_ge h
        rw [Nat.min_eq_right g, Nat.max_eq_left g]
        exact q_eq.mpr ((Eqv.exp_exp _ _ _).trans
          ((Eqv.binary .exp (.refl _) (.mult_comm _ _)).trans (Eqv.exp_exp _ _ _).symm))
  · rfl

private def norm : T → T
  | .unary op x => .unary op (norm x)
  | .binary op x y => swapDH (.binary op (norm x) (norm y))
  | x => x

private theorem norm_eq (x : T) : q (norm x) = q x := by
  induction x with
  | unary op x ih => exact q_eq.mpr (.unary op (q_eq.mp ih))
  | binary op x y ih jh =>
    rw [norm, swap_eq]
    exact q_eq.mpr (.binary op (q_eq.mp ih) (q_eq.mp jh))
  | _ => rfl

private structure Edge where
  need : List Item
  actions : List Item
  give : List Item
  valid : Rule need actions give

private abbrev Sub := String → T

private def rows (σ : Sub) (fs : List (Fact (Term String))) :=
  (instantiate (subst σ) fs).map (fmap (q ∘ norm))

private def fire (r : RuleSchema) (σ : Sub) (hr : r ∈ rules) (hs : sorted r σ = true) : Edge :=
  ⟨rows σ r.pre, rows σ r.actions, rows σ r.post, by
    unfold rows
    rw [show (q ∘ norm) = q from funext norm_eq]
    exact Rule.protocol r ((parsed_iff r).mpr hr) σ hs⟩

private def recv (m : Msg) : Edge := ⟨_,_,_,Rule.recv m⟩
private def send (m : Msg) : Edge := ⟨_,_,_,Rule.send m⟩

private def base : Sub
  | "~s" | "s" => .name 0
  | "~c" | "c" => .name 1
  | "~p" | "p" => .name 2
  | "~ident" | "ident" => .name 3
  | "~x" | "x" => .name 4
  | "~y" => .name 5
  | "~sid" | "sid" | "root" => .name 6
  | "~aptcpSID" | "aptcpSID" => .name 7
  | "~rx" | "rx" => .name 8
  | "~ry" => .name 9
  | "~sid2" | "sid2" => .name 10
  | "rs" => .binary .exp (.pub "g") (.name 0)
  | "xpub" => .binary .exp (.pub "g") (.name 4)
  | _ => .unit

-- Arguments from the matching output row; the replay checks every index.
private def arg (r : RuleSchema) (σ : Sub) (i j : Nat) : T :=
  subst σ (((r.post[i]?.map Fact.args).getD [])[j]?.getD .unit)

private def init : Sub
  | "ck1" => arg r04 base 0 3
  | "after1" => arg r04 base 0 4
  | "ypub" => arg r05 base 0 2
  | "hf" => arg r05 base 0 3
  | "controlKey" | "rootKey" => arg r05 base 0 4
  | "upKey" | "upRoot" => arg r05 base 0 5
  | "downKey" | "downRoot" => arg r05 base 0 6
  | "ct2" => arg r05 base 0 8
  | v => base v

private def resume : Sub
  | "xpub" => .binary .exp (.pub "g") (.name 8)
  | "proof" => .binary .mac (init "rootKey")
      (.binary .pair (.pub "MBOX/MBD3/LOCAL-BINDING/v1-NUL")
        (.binary .pair (.pub "carrier-resume-v2") (.binary .pair (.pub "NUL")
          (.binary .pair (.name 6) (.binary .exp (.pub "g") (.name 8))))))
  | v => init v

private def finish : Sub
  | "ck1" => arg r12 init 0 4
  | "after1" => arg r12 init 0 5
  | "ypub" => arg r13 resume 0 6
  | "hf2" => arg r13 resume 0 7
  | "carrierKey2" => arg r13 resume 0 8
  | "upKey2" => arg r13 resume 0 9
  | "downKey2" => arg r13 resume 0 10
  | "ct2" => arg r13 resume 0 11
  | v => resume v

private def del (st : List Item) : List Nat → List Item
  | [] => st
  | i :: is => del (st.eraseIdx i) is

private def Match (consume : Bool) (st : List Item) : List Item → List Nat → Prop
  | [], [] => True
  | x :: xs, i :: is => st[i]? = some x ∧ Match consume (if consume then st.eraseIdx i else st) xs is
  | _, _ => False

private theorem extract {xs : List Item} (i : Nat) {f : Item}
    (h : xs[i]? = some f) : xs.Perm (f :: xs.eraseIdx i) := by
  induction i generalizing xs with
  | zero =>
    cases xs with
    | nil => cases h
    | cons x xs =>
      have he : x = f := Option.some.inj h
      subst x
      exact .rfl
  | succ i ih =>
    cases xs with
    | nil => cases h
    | cons x xs => exact ((ih (xs := xs) h).cons x).trans (.swap _ _ _)

private theorem spend {st xs is} (h : Match true st xs is) : st.Perm (xs ++ del st is) := by
  induction xs generalizing st is with
  | nil => cases is <;> first | exact .rfl | cases h
  | cons x xs ih =>
    cases is with
    | nil => cases h
    | cons i is => exact (extract i h.1).trans ((ih h.2).cons x)

private theorem read {st xs is} (h : Match false st xs is) : ∀ f ∈ xs, f ∈ st := by
  induction xs generalizing is with
  | nil => simp
  | cons x xs ih =>
    cases is with
    | nil => cases h
    | cons i is =>
      rw [List.forall_mem_cons]
      exact ⟨List.mem_of_getElem? h.1, ih h.2⟩

private abbrev Row := Edge × List Nat × List Nat
private def check (st : List Item) : List Row → Prop
  | [] => True
  | (x,is,js) :: xs => Match true st (linear x.need) is ∧
      Match false st (x.need.filter Fact.persistent) js ∧ check (x.give ++ del st is) xs

private theorem walk {L st ledger xs} (run : Exec L st ledger) (ok : check st xs) :
    ∃ tail, Exec (xs.reverse.map (fun x => x.1.actions) ++ L) tail ledger := by
  induction xs generalizing L st with
  | nil => exact ⟨_,run⟩
  | cons row xs ih =>
    obtain ⟨x,is,js⟩ := row
    have next := Exec.step run x.valid (spend ok.1)
      (fun f hf hp => read ok.2.1 f (List.mem_filter.mpr ⟨hf,hp⟩)) (.refl _)
    simp only [List.reverse_cons,List.map_append,List.map_cons,List.map_nil,List.append_assoc,
      List.cons_append,List.nil_append]
    exact ih next ok.2.2

private theorem fresh (ns : List Nat) (h : ns.Nodup) :
    Exec (ns.map (fun _ => [])) (ns.map (fun n => fr (atom n))) (ns.map atom) := by
  induction ns with
  | nil => exact .nil
  | cons n ns ih =>
    obtain ⟨hn,hs⟩ := List.nodup_cons.mp h
    refine .newName n (ih hs) ?_
    intro hm
    obtain ⟨m,hmem,he⟩ := List.mem_map.mp hm
    exact hn ((atom_inj he) ▸ hmem)
private def msg (r : RuleSchema) (σ : Sub) (i : Nat) := q (norm (arg r σ i 0))
-- Each row specifies a rule, successive linear indices after removals,
-- then persistent reads in the original stock. Only the abstract K rules
-- are used. No KU/KD coercions or additional attacker operations are needed.
private def plan : List Row := [
  (fire r00 base (List.getElem_mem (l := rules) (n := 0) (by decide)) rfl, [0], []),
  (fire r01 base (List.getElem_mem (l := rules) (n := 1) (by decide)) rfl, [2, 2, 2], [0]),
  (fire r04 base (List.getElem_mem (l := rules) (n := 4) (by decide)) rfl, [6], [0]),
  (recv (msg r04 base 1), [1], []),
  (send (msg r04 base 1), [], [0]),
  (fire r05 base (List.getElem_mem (l := rules) (n := 5) (by decide)) rfl, [0, 8, 8], [4]),
  (fire r06 init (List.getElem_mem (l := rules) (n := 6) (by decide)) rfl, [0], []),
  (recv (msg r06 init 2), [2], []),
  (send (msg r06 init 2), [], [0]),
  (fire r07 init (List.getElem_mem (l := rules) (n := 7) (by decide)) rfl, [6, 0], []),
  (fire r09 init (List.getElem_mem (l := rules) (n := 9) (by decide)) rfl, [0, 12], []),
  (recv (msg r09 init 1), [1], []),
  (send (msg r09 init 1), [], [0]),
  (fire r10 init (List.getElem_mem (l := rules) (n := 10) (by decide)) rfl, [5, 0], []),
  (recv (msg r10 init 1), [1], []),
  (send (msg r10 init 1), [], [0]),
  (fire r11 init (List.getElem_mem (l := rules) (n := 11) (by decide)) rfl, [4, 0], []),
  (fire r12 init (List.getElem_mem (l := rules) (n := 12) (by decide)) rfl, [15], [9, 0]),
  (recv (msg r12 init 1), [1], []),
  (send (msg r12 init 1), [], [0]),
  (fire r13 resume (List.getElem_mem (l := rules) (n := 13) (by decide)) rfl, [0, 17, 17], [13]),
  (fire r14 finish (List.getElem_mem (l := rules) (n := 14) (by decide)) rfl, [0], [5]),
  (fire r15 finish (List.getElem_mem (l := rules) (n := 15) (by decide)) rfl, [0], []),
  (recv (msg r15 finish 1), [1], []),
  (send (msg r15 finish 1), [], [0]),
  (fire r16 finish (List.getElem_mem (l := rules) (n := 16) (by decide)) rfl, [5, 0], [])]
private def ns := [0,1,2,3,4,5,6,7,8,9,10]
private def trace := plan.reverse.map (fun x => x.1.actions) ++ ns.map (fun _ => [])
private theorem valid : ∃ tail, Exec trace tail (ns.map atom) := by
  apply walk (xs := plan) (fresh ns (by decide))
  repeat' first | exact True.intro | exact rfl | apply And.intro

-- Events are indexed chronologically. Both network and freshness rows count.
private theorem locate {e : Item} {i : Nat} (n j : Nat)
    (he : (((trace)[n]?).getD [])[j]? = some e) (hi : i = (trace.drop (n+1)).length)
    (row : trace = trace.take n ++ ((trace)[n]?).getD [] :: trace.drop (n+1)) :
    At trace e i :=
  ⟨_,_,_,row,List.mem_of_getElem? he,hi⟩

private def tags := trace.flatMap (fun row => row.map Fact.tag)

private theorem present {e i} (he : At trace e i) : e.tag ∈ tags := by
  obtain ⟨l,row,b,h,hm,_⟩ := he
  exact List.mem_flatMap.mpr ⟨row,by rw [h]; exact List.mem_append_right _ (List.mem_cons_self ..),
    List.mem_map.mpr ⟨e,hm,rfl⟩⟩

private def initial (i : Nat) := q (norm (arg r05 base 0 i))
private def resumed (i : Nat) := q (norm (arg r13 resume 0 i))

private theorem witness : Original.joint_honest_resume_reachable (At trace) := by
  have ne : atom 6 ≠ atom 10 := fun h => (by decide : (6:Nat) ≠ 10) (atom_inj h)
  refine ⟨atom 1,atom 6,atom 7,initial 3,initial 4,initial 5,initial 6,atom 10,
    resumed 2,resumed 6,resumed 7,resumed 8,resumed 9,resumed 10,
    17,20,24,27,28,32,33,36,?_,?_,?_,?_,?_,?_,?_,?_,by decide,by decide,by decide,
    by decide,by decide,by decide,by decide,ne,?_,?_,?_,?_⟩
  · exact locate 19 0 rfl rfl rfl
  · exact locate 16 3 rfl rfl rfl
  · exact locate 12 0 rfl rfl rfl
  · exact locate 9 0 rfl rfl rfl
  · exact locate 8 0 rfl rfl rfl
  · exact locate 4 0 rfl rfl rfl
  · exact locate 3 0 rfl rfl rfl
  · exact locate 0 3 rfl rfl rfl
  · intro eq
    have ctl : ∀ a b h k, bin .mac a (bin .pair (lit "MBOX-HTTP-CONTROL-V2-NUL-KEY-NUL")
        (bin .pair h (atom 6))) ≠ bin .mac b (bin .pair (lit "MBOX-HTTP-CONTROL-V2-NUL-KEY-NUL")
        (bin .pair k (atom 10))) :=
      fun _ _ _ _ h => ne (pair_inj (pair_inj (mac_inj h).2).2).2
    let key (r : RuleSchema) (σ : Sub) := q (norm (subst σ
      (((r.actions[1]?.map Fact.args).getD [])[3]?.getD .unit)))
    exact ctl (key r05 base) (key r13 resume) (initial 3) (resumed 7) eq
  · rintro ⟨_,h⟩
    exact (by decide : "RevealPSK" ∉ tags) (present h)
  · rintro ⟨_,_,h⟩
    exact (by decide : "RevealStatic" ∉ tags) (present h)
  · rintro ⟨_,_,_,h⟩
    exact (by decide : "CarrierControlKeyRevealed" ∉ tags) (present h)

end Replay

theorem joint_honest_resume_reachable :
    ∃ L st ledger, Exec L st ledger ∧ Original.joint_honest_resume_reachable (At L) := by
  obtain ⟨tail,run⟩ := Replay.valid
  exact ⟨_,tail,_,run,Replay.witness⟩

end MBoxPSK.Source

namespace MBoxPSK.Ground
theorem joint_honest_resume_reachable :
    ∃ L st ledger, Exec L st ledger ∧ Original.joint_honest_resume_reachable (At L) := by
  obtain ⟨L,st,ledger,run,w⟩ := Source.joint_honest_resume_reachable
  exact ⟨L,st,ledger,run.embed,w⟩
end MBoxPSK.Ground
#print axioms MBoxPSK.Source.joint_honest_resume_reachable

namespace MBoxPSK.Wire

theorem joint_honest_resume_reachable :
    ∃ t st avail ledger, Exec t st avail ledger ∧ Original.joint_honest_resume_reachable (At t) := by
  obtain ⟨L,_,_,run,w⟩ := Ground.joint_honest_resume_reachable
  obtain ⟨t,s,f,l,hw,eq⟩ := Ground.simulation run
  rw [show Ground.At L = At t from funext fun e => funext fun i => propext (eq e i)] at w
  exact ⟨t,s,f,l,hw,w⟩

end MBoxPSK.Wire

#print axioms MBoxPSK.Ground.joint_honest_resume_reachable
#print axioms MBoxPSK.Wire.joint_honest_resume_reachable
