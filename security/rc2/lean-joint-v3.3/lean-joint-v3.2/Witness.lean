import Linear
namespace MBoxPSK
namespace Honest
set_option maxRecDepth 8192
set_option maxHeartbeats 3000000

/- A ground execution through ServerAuthorizeResume. The only equalities
   requiring an equation rather than reduction are DH exchanges. -/
private def pub (n : Nat) := bin .exp (lit "g") (atom n)
private def shared (m n : Nat) := bin .exp (pub m) (atom n)
private theorem exchange (m n : Nat) : shared m n = shared n m :=
  q_eq.mpr ((Eqv.exp_exp (.pub "g") (.name m) (.name n)).trans
    ((Eqv.binary .exp (.refl _) (.mult_comm _ _)).trans (Eqv.exp_exp _ _ _).symm))

private def pair := bin .pair
private def hash := un .hash
private def proto := lit "Noise_NKpsk0_25519_AESGCM_SHA256"
private def ckE (n : Nat) := bin .mix (bin .mix proto (atom 2)) (pub n)
private def h1 (n : Nat) :=
  let prologue := pair (lit "MBOX3-NOISE-CTRL2-RESUME2-NUL") (atom 1)
  let pre := hash (pair (hash (pair proto prologue)) (pub 0))
  hash (pair (hash (pair pre (bin .pskhash proto (atom 2)))) (pub n))
private def ct1 (n : Nat) (body es : Msg) :=
  bin .senc (pair body (h1 n)) (bin .expand (ckE n) es)
private def wire (x : Msg) : Item := ⟨"Known", true, [x]⟩
private def packet1 (n : Nat) (body es : Msg) :=
  wire (pair (atom 1) (pair (pub n) (ct1 n body es)))
private def short := pair (lit "MBD3") (atom 3)
private def after1 (es : Msg) := hash (pair (h1 4) (ct1 4 short es))
private def h2 (es : Msg) := hash (pair (after1 es) (pub 5))
private def ckY (es : Msg) := bin .mix (bin .mix (ckE 4) es) (pub 5)
private def ct2 (es ee : Msg) :=
  bin .senc (pair (pair (lit "MBD3") (atom 6)) (h2 es)) (bin .expand (ckY es) ee)
private def packet2 (es ee : Msg) := wire (pair (atom 1) (pair (pub 5) (ct2 es ee)))
private def hf (es ee : Msg) := hash (pair (h2 es) (ct2 es ee))
private def ck2 (es ee : Msg) := bin .mix (ckY es) ee
private def key (es ee : Msg) :=
  bin .mac (bin .mac (ck2 es ee) (lit "MBOX-NOISE-CONTROL-EXPORT-V1-NUL"))
    (pair (lit "MBOX-HTTP-CONTROL-V2-NUL-KEY-NUL") (pair (hf es ee) (atom 6)))
private def up (es ee : Msg) := bin .expand (ck2 es ee) (lit "split-c1")
private def down (es ee : Msg) := bin .expand (ck2 es ee) (lit "split-c2")
private def pending (es ee : Msg) : Item :=
  ⟨"ClientRootPending", false, [atom 1,atom 6,key es ee,up es ee,down es ee,atom 3]⟩
private def rk := key (shared 4 0) (shared 4 5)
private def proof :=
  bin .mac rk (pair (lit "MBOX/MBD3/LOCAL-BINDING/v1-NUL")
    (pair (lit "carrier-resume-v2") (pair (lit "NUL") (pair (atom 6) (pub 8)))))
private def long := pair (lit "MBD3") (pair (atom 3) (pair (atom 6) proof))

private def env : Env
  | "~s" | "s" => atom 0
  | "~c" | "c" => atom 1
  | "~p" | "p" => atom 2
  | "~ident" | "ident" => atom 3
  | "~x" | "x" => atom 4
  | "~y" => atom 5
  | "~sid" | "sid" | "root" => atom 6
  | "~aptcpSID" | "aptcpSID" => atom 7
  | "~rx" => atom 8
  | "~ry" => atom 9
  | "~sid2" | "sid2" => atom 10
  | "rs" => pub 0
  | "xpub" => pub 4
  | "ypub" => pub 5
  | "ck1" => bin .mix (ckE 4) (shared 0 4)
  | "after1" => after1 (shared 0 4)
  | "ct2" => ct2 (shared 4 0) (shared 4 5)
  | "hf" => hf (shared 4 0) (shared 4 5)
  | "controlKey" | "rootKey" => rk
  | "upKey" | "upRoot" => up (shared 4 0) (shared 4 5)
  | "downKey" | "downRoot" => down (shared 4 0) (shared 4 5)
  | "proof" => proof
  | _ => q .unit

private def resume : Env
  | "xpub" => pub 8
  | v => env v

private def server := Act.fire r13 resume
private def reply (i : Nat) := ((server.gives[0]?.map Fact.args).getD [])[i]?.getD (q .unit)
private def authEnv : Env
  | "ypub" => reply 6
  | "hf2" => reply 7
  | "carrierKey2" => reply 8
  | "upKey2" => reply 9
  | "downKey2" => reply 10
  | "ct2" => reply 11
  | v => resume v


open Linear

/- Each input names a position in the actual stock. A linear input is moved
   to the front by permutation, consumed and excluded from subsequent reads.
   The reusable inputs are read from the remainder. -/
private theorem extractOne {xs : List Item} (i : Nat) {f : Item}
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

private def Ready (stock : List Item) : List Item → Prop
  | [] => True
  | f :: fs => f ∈ stock ∧ Ready stock fs

private theorem readAt {stock : List Item} (i : Nat) {f : Item}
    (h : stock[i]? = some f) : f ∈ stock := List.mem_of_getElem? h

private theorem move {t : History} {r : RuleSchema} {ρ : Env} {stock rest : List Item}
    (hr : r ∈ rules) (fresh old : List Nat) (now : (Act.fire r ρ).alloc = fresh.map atom)
    (past : t.flatMap Act.alloc = old.map atom) (nd : (fresh ++ old).Nodup)
    (consume : stock.Perm (spend (.fire r ρ) ++ rest))
    (ready : Ready rest (keep (.fire r ρ))) : Move t (.fire r ρ) stock rest := by
  have nodup : ((fresh ++ old).map atom).Nodup := nd.map atom (fun _ _ h e => h (atom_inj e))
  rw [List.map_append, ← now, ← past, List.Nodup, List.pairwise_append] at nodup
  refine ⟨hr, ?_, nodup.1, ?_, consume, ?_⟩
  · rw [now]
    intro x hx
    obtain ⟨n,_,rfl⟩ := List.mem_map.mp hx
    exact ⟨n,rfl⟩
  · intro x hx a ha hy
    exact nodup.2.2 x hx x (List.mem_flatMap.mpr ⟨a,ha,hy⟩) rfl
  · generalize keep (.fire r ρ) = fs at ready ⊢
    induction fs with
    | nil => simp
    | cons f fs ih =>
      rw [List.forall_mem_cons]
      exact ⟨ready.1, ih ready.2⟩

private def t0 : History := (Act.fire r00 env) :: ([] : History)
private def s0 : List Item := give (Act.fire r00 env) ++ ([] : List Item)
private theorem step0 : Exec t0 s0 := by
  refine Exec.cons Exec.nil (rest := ([] : List Item)) ?_
  refine move (List.getElem_mem (l := rules) (n := 0) (by decide))
    [0] [] rfl rfl (by decide)
    .rfl ?_
  exact True.intro

private def t1 : History := (Act.fire r01 env) :: t0
private def s1 : List Item := give (Act.fire r01 env) ++ s0
private theorem step1 : Exec t1 s1 := by
  refine Exec.cons step0 (rest := s0) ?_
  refine move (List.getElem_mem (l := rules) (n := 1) (by decide))
    [1, 2, 3] [0] rfl rfl (by decide)
    .rfl ?_
  exact ⟨readAt 0 rfl, True.intro⟩

private def t4 : History := (Act.fire r04 env) :: t1
private def s4 : List Item := give (Act.fire r04 env) ++ s1
private theorem step4 : Exec t4 s4 := by
  refine Exec.cons step1 (rest := s1) ?_
  refine move (List.getElem_mem (l := rules) (n := 4) (by decide))
    [4] [1, 2, 3, 0] rfl rfl (by decide)
    .rfl ?_
  exact ⟨readAt 0 rfl, True.intro⟩

private def t5 : History := (Act.fire r05 env) :: t4
private def s5 : List Item := give (Act.fire r05 env) ++ s4
private theorem step5 : Exec t5 s5 := by
  refine Exec.cons step4 (rest := s4) ?_
  refine move (List.getElem_mem (l := rules) (n := 5) (by decide))
    [5, 6] [4, 1, 2, 3, 0] rfl rfl (by decide)
    .rfl ?_
  exact ⟨readAt 3 rfl, ⟨readAt 1 (congrArg some (congrArg (packet1 4 short) (exchange 0 4))), True.intro⟩⟩

private def t6 : History := (Act.fire r06 env) :: t5
private def s6 : List Item := give (Act.fire r06 env) ++ (s5.eraseIdx 0)
private theorem step6 : Exec t6 s6 := by
  refine Exec.cons step5 (rest := (s5.eraseIdx 0)) ?_
  refine move (List.getElem_mem (l := rules) (n := 6) (by decide))
    [] [5, 6, 4, 1, 2, 3, 0] rfl rfl (by decide)
    (extractOne (xs := s5) 0 rfl) ?_
  exact True.intro

private def t7 : History := (Act.fire r07 env) :: t6
private def s7 : List Item := give (Act.fire r07 env) ++ (s6.eraseIdx 4)
private theorem step7 : Exec t7 s7 := by
  refine Exec.cons step6 (rest := (s6.eraseIdx 4)) ?_
  refine move (List.getElem_mem (l := rules) (n := 7) (by decide))
    [] [5, 6, 4, 1, 2, 3, 0] rfl rfl (by decide)
    (extractOne (xs := s6) 4 rfl) ?_
  exact ⟨readAt 2 (congrArg some (show packet2 (shared 4 0) (shared 4 5) = packet2 (shared 0 4) (shared 5 4) by rw [exchange 4 0, exchange 4 5])), True.intro⟩

private def t9 : History := (Act.fire r09 env) :: t7
private def s9 : List Item := give (Act.fire r09 env) ++ (s7.eraseIdx 0)
private theorem step9 : Exec t9 s9 := by
  refine Exec.cons step7 (rest := (s7.eraseIdx 0)) ?_
  refine move (List.getElem_mem (l := rules) (n := 9) (by decide))
    [7] [5, 6, 4, 1, 2, 3, 0] rfl rfl (by decide)
    (extractOne (xs := s7) 0 (congrArg some (show pending (shared 0 4) (shared 5 4) = pending (shared 4 0) (shared 4 5) by rw [exchange 0 4, exchange 5 4]))) ?_
  exact True.intro

private def t10 : History := (Act.fire r10 env) :: t9
private def s10 : List Item := give (Act.fire r10 env) ++ (s9.eraseIdx 3)
private theorem step10 : Exec t10 s10 := by
  refine Exec.cons step9 (rest := (s9.eraseIdx 3)) ?_
  refine move (List.getElem_mem (l := rules) (n := 10) (by decide))
    [] [7, 5, 6, 4, 1, 2, 3, 0] rfl rfl (by decide)
    (extractOne (xs := s9) 3 rfl) ?_
  exact ⟨readAt 1 rfl, True.intro⟩

private def t11 : History := (Act.fire r11 env) :: t10
private def s11 : List Item := give (Act.fire r11 env) ++ (s10.eraseIdx 2)
private theorem step11 : Exec t11 s11 := by
  refine Exec.cons step10 (rest := (s10.eraseIdx 2)) ?_
  refine move (List.getElem_mem (l := rules) (n := 11) (by decide))
    [] [7, 5, 6, 4, 1, 2, 3, 0] rfl rfl (by decide)
    (extractOne (xs := s10) 2 rfl) ?_
  exact ⟨readAt 1 rfl, True.intro⟩

private def t12 : History := (Act.fire r12 env) :: t11
private def s12 : List Item := give (Act.fire r12 env) ++ s11
private theorem step12 : Exec t12 s12 := by
  refine Exec.cons step11 (rest := s11) ?_
  refine move (List.getElem_mem (l := rules) (n := 12) (by decide))
    [8] [7, 5, 6, 4, 1, 2, 3, 0] rfl rfl (by decide)
    .rfl ?_
  exact ⟨readAt 9 rfl, ⟨readAt 0 rfl, True.intro⟩⟩

private def t13 : History := (Act.fire r13 resume) :: t12
private def s13 : List Item := give (Act.fire r13 resume) ++ s12
private theorem step13 : Exec t13 s13 := by
  refine Exec.cons step12 (rest := s12) ?_
  refine move (List.getElem_mem (l := rules) (n := 13) (by decide))
    [9, 10] [8, 7, 5, 6, 4, 1, 2, 3, 0] rfl rfl (by decide)
    .rfl ?_
  exact ⟨readAt 12 rfl, ⟨readAt 1 (congrArg some (congrArg (packet1 8 long) (exchange 0 8))), True.intro⟩⟩

private def t14 : History := (Act.fire r14 authEnv) :: t13
private def s14 : List Item := give (Act.fire r14 authEnv) ++ (s13.eraseIdx 0)
private theorem step14 : Exec t14 s14 := by
  refine Exec.cons step13 (rest := (s13.eraseIdx 0)) ?_
  refine move (List.getElem_mem (l := rules) (n := 14) (by decide))
    [] [9, 10, 8, 7, 5, 6, 4, 1, 2, 3, 0] rfl rfl (by decide)
    (extractOne (xs := s13) 0 rfl) ?_
  exact ⟨readAt 3 rfl, True.intro⟩

private theorem noLeak : ¬ Seen t13 (revealed (atom 1)) := by
  rintro ⟨a, ha, he⟩
  have ht : "RevealPSK" ∈ t13.flatMap (fun b => b.events.map Fact.tag) :=
    List.mem_flatMap.mpr ⟨a,ha,List.mem_map.mpr ⟨_,he,rfl⟩⟩
  exact (by decide : "RevealPSK" ∉ t13.flatMap (fun b => b.events.map Fact.tag)) ht

end Honest

open Honest in
theorem linear_authorization_reachable :
    ∃ t a stock c root ep rk, Linear.Exec (a::t) stock ∧
      authorized c root ep rk ∈ Act.events a ∧ ¬ Seen t (revealed c) :=
  ⟨t13, .fire r14 authEnv, s14, atom 1, atom 6, pub 8, rk, step14,
    List.mem_cons_self .., noLeak⟩

theorem honest_authorization_reachable :
    ∃ t a c root ep rk, Valid t ∧ Enabled t a ∧ authorized c root ep rk ∈ Act.events a ∧
      ¬ Seen t (revealed c) := by
  obtain ⟨t,a,stock,c,root,ep,rk,run,event,clean⟩ := linear_authorization_reachable
  cases (Linear.simulation run).1 with
  | cons valid step => exact ⟨t,a,c,root,ep,rk,valid,step,event,clean⟩

end MBoxPSK

#print axioms MBoxPSK.honest_authorization_reachable
#print axioms MBoxPSK.linear_authorization_reachable
