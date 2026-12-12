import RC2UDPBitmap

/-! Labelled receiver histories refine the existing counter/bitmap models.
The crypto relation is supplied from a single trace, for one exact key scope.
P includes the authenticated metadata and payload (not just a payload hash).
For the reliable lane the relation concerns a complete authenticated bundle;
the separate assembly theorem below states the required chunk correspondence.
This is not a proof of the existence of the Noise or Go trace projection. -/
namespace MBoxRC2Delivery

abbrev Evidence (P : Type) := Nat → P → Nat → Prop

structure Receipt (P : Type) where
  counter : Nat
  payload : P
  checkedAt : Nat
  deliveredAt : Nat

def Checked {P : Type} (verified : Evidence P) (d : Receipt P) : Prop :=
  verified d.counter d.payload d.checkedAt ∧ d.checkedAt ≤ d.deliveredAt

def Later {P : Type} (hist : List (Receipt P)) (d : Receipt P) : Prop :=
  ∀ x ∈ hist, x.deliveredAt < d.deliveredAt

def Chronological {P : Type} : List (Receipt P) → Prop
  | [] => True
  | d :: hist => Later hist d ∧ Chronological hist

-- The exact scope-specific origin formula from the symbolic crypto contract.
-- 'revealed' includes precisely the applicable key/ancestor disclosures.
structure Contract {P : Type} (verified sent : Evidence P)
    (revealed : Nat → Prop) : Prop where
  origin : ∀ n p v, verified n p v →
    (∃ t, t < v ∧ sent n p t) ∨ (∃ t, t < v ∧ revealed t)

theorem checked_origin {P : Type} {verified sent : Evidence P}
    {revealed : Nat → Prop} (contract : Contract verified sent revealed)
    {d : Receipt P} (h : Checked verified d) :
    (∃ t, t < d.checkedAt ∧ sent d.counter d.payload t) ∨
    (∃ t, t < d.checkedAt ∧ revealed t) :=
  contract.origin _ _ _ h.1

theorem clean_checked_origin {P : Type} {verified sent : Evidence P}
    {revealed : Nat → Prop} (contract : Contract verified sent revealed)
    {d : Receipt P} (h : Checked verified d)
    (clean : ∀ t, t < d.deliveredAt → ¬ revealed t) :
    ∃ t, t < d.checkedAt ∧ t < d.deliveredAt ∧ sent d.counter d.payload t := by
  rcases checked_origin contract h with ⟨t, lt, hs⟩ | ⟨t, lt, hr⟩
  · exact ⟨t, lt, Nat.lt_of_lt_of_le lt h.2, hs⟩
  · exact False.elim (clean t (Nat.lt_of_lt_of_le lt h.2) hr)

-- A unique counter in a history identifies the entire receipt, not just data.
theorem unique_counter {P : Type} (hist : List (Receipt P))
    (nd : (hist.map Receipt.counter).Nodup) :
    ∀ a ∈ hist, ∀ b ∈ hist, a.counter = b.counter → a = b := by
  induction hist with
  | nil => simp
  | cons x xs ih =>
    have nd' : (x.counter :: xs.map Receipt.counter).Nodup := nd
    obtain ⟨fresh, tail⟩ := List.nodup_cons.mp nd'
    intro a ha b hb eq
    rcases List.mem_cons.mp ha with he | hm
    · subst a
      rcases List.mem_cons.mp hb with he | hm'
      · subst b; rfl
      · exact False.elim (fresh (List.mem_map.mpr ⟨b, hm', eq.symm⟩))
    · rcases List.mem_cons.mp hb with he | hm'
      · subst b
        exact False.elim (fresh (List.mem_map.mpr ⟨a, hm, eq⟩))
      · exact ih tail a hm b hm' eq

-- UDP commit carries the verified exact receipt in the same transition that
-- updates the bitmap. Failed and rejected packets add no delivery receipt.
inductive DatagramRun {P : Type} (B : Nat) (verified : Evidence P) :
    MBoxRC2UDPBitmap.State → List (Receipt P) → Prop where
  | start : DatagramRun B verified MBoxRC2UDPBitmap.initial []
  | accept {s : MBoxRC2UDPBitmap.State} {hist : List (Receipt P)} {d : Receipt P} :
      DatagramRun B verified s hist → MBoxRC2UDPBitmap.Gate B s d.counter →
      s.attempts < 2*B → Checked verified d → Later hist d →
      DatagramRun B verified (MBoxRC2UDPBitmap.advance s d.counter) (d::hist)
  | bad {s : MBoxRC2UDPBitmap.State} {hist : List (Receipt P)} {n : Nat} :
      DatagramRun B verified s hist → MBoxRC2UDPBitmap.Gate B s n →
      s.attempts < 2*B → DatagramRun B verified (MBoxRC2UDPBitmap.failed s) hist
  | reject {s : MBoxRC2UDPBitmap.State} {hist : List (Receipt P)} :
      DatagramRun B verified s hist → DatagramRun B verified s hist

theorem udp_projection {P : Type} {B : Nat} {verified : Evidence P}
    {s : MBoxRC2UDPBitmap.State} {hist : List (Receipt P)}
    (r : DatagramRun B verified s hist) :
    MBoxRC2UDPBitmap.Run B s (hist.map Receipt.counter) := by
  induction r with
  | start => exact MBoxRC2UDPBitmap.Run.start
  | accept prev gate cap evidence later ih =>
    exact MBoxRC2UDPBitmap.Run.accept ih gate cap
  | bad prev gate cap ih => exact MBoxRC2UDPBitmap.Run.bad ih gate cap
  | reject prev ih => exact MBoxRC2UDPBitmap.Run.reject ih

theorem udp_checked {P : Type} {B : Nat} {verified : Evidence P}
    {s : MBoxRC2UDPBitmap.State} {hist : List (Receipt P)}
    (r : DatagramRun B verified s hist) : ∀ d ∈ hist, Checked verified d := by
  induction r with
  | start => simp
  | accept prev gate cap evidence later ih =>
    intro x hx
    rcases List.mem_cons.mp hx with he | hm
    · subst x; exact evidence
    · exact ih x hm
  | bad prev gate cap ih => exact ih
  | reject prev ih => exact ih

theorem udp_chronological {P : Type} {B : Nat} {verified : Evidence P}
    {s : MBoxRC2UDPBitmap.State} {hist : List (Receipt P)}
    (r : DatagramRun B verified s hist) : Chronological hist := by
  induction r with
  | start => trivial
  | accept prev gate cap evidence later ih => exact ⟨later, ih⟩
  | bad prev gate cap ih => exact ih
  | reject prev ih => exact ih

theorem udp_origin_or_reveal {P : Type} {B : Nat} {verified sent : Evidence P}
    {revealed : Nat → Prop} {s : MBoxRC2UDPBitmap.State} {hist : List (Receipt P)}
    (r : DatagramRun B verified s hist) (contract : Contract verified sent revealed)
    {d : Receipt P} (mem : d ∈ hist) :
    (∃ t, t < d.checkedAt ∧ sent d.counter d.payload t) ∨
    (∃ t, t < d.checkedAt ∧ revealed t) :=
  checked_origin contract (udp_checked r d mem)

theorem udp_counter_nodup {P : Type} {B : Nat} {verified : Evidence P}
    {s : MBoxRC2UDPBitmap.State} {hist : List (Receipt P)}
    (r : DatagramRun B verified s hist) : (hist.map Receipt.counter).Nodup :=
  MBoxRC2UDPBitmap.no_duplicate_acceptance (udp_projection r)

theorem udp_replay_rejected {P : Type} {B : Nat} {verified : Evidence P}
    {s : MBoxRC2UDPBitmap.State} {hist : List (Receipt P)}
    (r : DatagramRun B verified s hist) {d : Receipt P} (mem : d ∈ hist) :
    ¬ MBoxRC2UDPBitmap.Gate B s d.counter :=
  MBoxRC2UDPBitmap.replay_never_reenters_gate (udp_projection r)
    (List.mem_map.mpr ⟨d,mem,rfl⟩)

theorem udp_honest_delivery {P : Type} {B : Nat} {verified sent : Evidence P}
    {revealed : Nat → Prop} {s : MBoxRC2UDPBitmap.State} {hist : List (Receipt P)}
    (r : DatagramRun B verified s hist) (contract : Contract verified sent revealed)
    {d : Receipt P} (mem : d ∈ hist)
    (clean : ∀ t, t < d.deliveredAt → ¬ revealed t) :
    (∃ t, t < d.checkedAt ∧ t < d.deliveredAt ∧ sent d.counter d.payload t) ∧
    (∀ e ∈ hist, e.counter = d.counter → e = d) :=
  ⟨clean_checked_origin contract (udp_checked r d mem) clean,
    fun e he eq => unique_counter hist (udp_counter_nodup r) e he d mem eq⟩

theorem udp_delivery_budgets {P : Type} {B : Nat} {verified : Evidence P}
    {s : MBoxRC2UDPBitmap.State} {hist : List (Receipt P)}
    (r : DatagramRun B verified s hist) : s.high ≤ B ∧ s.attempts ≤ 2*B :=
  MBoxRC2UDPBitmap.counter_budgets (udp_projection r)

-- Reliable records advance a single contiguous successful-admission cursor.
-- Partial frame effects and application-level exactly-once are NOT modeled.
inductive ReliableRun {P : Type} (verified : Evidence P) : Nat → List (Receipt P) → Prop where
  | start : ReliableRun verified 0 []
  | accept {n : Nat} {hist : List (Receipt P)} {d : Receipt P} :
      ReliableRun verified n hist → d.counter = n+1 → Checked verified d →
      Later hist d → ReliableRun verified (n+1) (d::hist)
  | reject {n : Nat} {hist : List (Receipt P)} :
      ReliableRun verified n hist → ReliableRun verified n hist

theorem reliable_projection {P : Type} {verified : Evidence P}
    {n : Nat} {hist : List (Receipt P)} (r : ReliableRun verified n hist) :
    MBoxRC2OrderedRecords.Run n (hist.map Receipt.counter) := by
  induction r with
  | start => exact MBoxRC2OrderedRecords.Run.initial
  | accept prev hnext evidence later ih =>
    simp only [List.map_cons, hnext]
    exact MBoxRC2OrderedRecords.Run.accept ih
  | reject prev ih => exact MBoxRC2OrderedRecords.Run.stutter ih

theorem reliable_checked {P : Type} {verified : Evidence P}
    {n : Nat} {hist : List (Receipt P)} (r : ReliableRun verified n hist) :
    ∀ d ∈ hist, Checked verified d := by
  induction r with
  | start => simp
  | accept prev hnext evidence later ih =>
    intro x hx
    rcases List.mem_cons.mp hx with he | hm
    · subst x; exact evidence
    · exact ih x hm
  | reject prev ih => exact ih

theorem reliable_chronological {P : Type} {verified : Evidence P}
    {n : Nat} {hist : List (Receipt P)} (r : ReliableRun verified n hist) :
    Chronological hist := by
  induction r with
  | start => trivial
  | accept prev hnext evidence later ih => exact ⟨later, ih⟩
  | reject prev ih => exact ih

theorem reliable_origin_or_reveal {P : Type} {verified sent : Evidence P}
    {revealed : Nat → Prop} {n : Nat} {hist : List (Receipt P)}
    (r : ReliableRun verified n hist) (contract : Contract verified sent revealed)
    {d : Receipt P} (mem : d ∈ hist) :
    (∃ t, t < d.checkedAt ∧ sent d.counter d.payload t) ∨
    (∃ t, t < d.checkedAt ∧ revealed t) :=
  checked_origin contract (reliable_checked r d mem)

theorem reliable_counter_nodup {P : Type} {verified : Evidence P}
    {n : Nat} {hist : List (Receipt P)} (r : ReliableRun verified n hist) :
    (hist.map Receipt.counter).Nodup :=
  MBoxRC2OrderedRecords.accepted_nodup (reliable_projection r)

theorem reliable_honest_delivery {P : Type} {verified sent : Evidence P}
    {revealed : Nat → Prop} {n : Nat} {hist : List (Receipt P)}
    (r : ReliableRun verified n hist) (contract : Contract verified sent revealed)
    {d : Receipt P} (mem : d ∈ hist)
    (clean : ∀ t, t < d.deliveredAt → ¬ revealed t) :
    (∃ t, t < d.checkedAt ∧ t < d.deliveredAt ∧ sent d.counter d.payload t) ∧
    (∀ e ∈ hist, e.counter = d.counter → e = d) :=
  ⟨clean_checked_origin contract (reliable_checked r d mem) clean,
    fun e he eq => unique_counter hist (reliable_counter_nodup r) e he d mem eq⟩

theorem reliable_prefix_unique {P : Type} {verified : Evidence P}
    {n : Nat} {hist : List (Receipt P)} (r : ReliableRun verified n hist)
    {q : Nat} (pos : 0 < q) (cap : q ≤ n) :
    ∃ d ∈ hist, d.counter = q ∧ (∀ e ∈ hist, e.counter = q → e = d) := by
  have hm := MBoxRC2OrderedRecords.accepted_complete_prefix (reliable_projection r) q pos cap
  obtain ⟨d, mem, eq⟩ := List.mem_map.mp hm
  refine ⟨d,mem,eq,?_⟩
  intro e he eqe
  exact unique_counter hist (reliable_counter_nodup r) e he d mem (eqe.trans eq.symm)

-- One history per exact receiver key scope, not one history per transport name.
-- Equal key values across scopes are excluded only by the explicit separation
-- premise; this does not assert collision-free concrete finite-bit keys.
theorem scoped_udp_delivery_unique {E P K : Type}
    (key : MBoxRC2Nonce.Scope E → K)
    (sep : ∀ a b, key a = key b → a = b)
    (budget : MBoxRC2Nonce.Scope E → Nat)
    (verified : MBoxRC2Nonce.Scope E → Evidence P)
    (state : MBoxRC2Nonce.Scope E → MBoxRC2UDPBitmap.State)
    (hist : MBoxRC2Nonce.Scope E → List (Receipt P))
    (runs : ∀ a, DatagramRun (budget a) (verified a) (state a) (hist a))
    {a b : MBoxRC2Nonce.Scope E} {d e : Receipt P}
    (keys : key a = key b) (hd : d ∈ hist a) (he : e ∈ hist b)
    (eq : d.counter = e.counter) : a = b ∧ d = e := by
  have same := sep a b keys
  subst b
  exact ⟨rfl, unique_counter (hist a) (udp_counter_nodup (runs a)) d hd e he eq⟩

theorem scoped_reliable_delivery_unique {E P K : Type}
    (key : MBoxRC2Nonce.Scope E → K)
    (sep : ∀ a b, key a = key b → a = b)
    (verified : MBoxRC2Nonce.Scope E → Evidence P)
    (cursor : MBoxRC2Nonce.Scope E → Nat)
    (hist : MBoxRC2Nonce.Scope E → List (Receipt P))
    (runs : ∀ a, ReliableRun (verified a) (cursor a) (hist a))
    {a b : MBoxRC2Nonce.Scope E} {d e : Receipt P}
    (keys : key a = key b) (hd : d ∈ hist a) (he : e ∈ hist b)
    (eq : d.counter = e.counter) : a = b ∧ d = e := by
  have same := sep a b keys
  subst b
  exact ⟨rfl, unique_counter (hist a) (reliable_counter_nodup (runs a)) d hd e he eq⟩

-- Nonempty, completely checked reliable bundles: recover one exact sender
-- bundle from all per-chunk origins. H is the full authenticated header and
-- key scope; P is an authenticated chunk, including any needed metadata.
-- A successful chunk-to-bundle projection and unique sender allocation of
-- that header are explicit obligations, not consequences of AEAD alone.
theorem authenticated_assembly {H P : Type}
    (sent : H → List P → Nat → Prop) (header : H) (received : List P) (v : Nat)
    (nonempty : 0 < received.length)
    (each : ∀ (i : Nat) (p : P), received[i]? = some p →
      ∃ xs t, t < v ∧ sent header xs t ∧ xs.length = received.length ∧ xs[i]? = some p)
    (unique : ∀ xs ys t u, sent header xs t → sent header ys u → xs = ys) :
    ∃ xs t, t < v ∧ sent header xs t ∧ received = xs := by
  obtain ⟨head, tail, he⟩ := List.length_pos_iff_exists_cons.mp nonempty
  have first : received[0]? = some head := by simp [he]
  obtain ⟨xs,t,lt,hs,len,_⟩ := each 0 head first
  refine ⟨xs,t,lt,hs,?_⟩
  apply List.ext_getElem len.symm
  intro i hi hj
  have lookup : received[i]? = some received[i] := by simp [hi]
  obtain ⟨ys,u,_,hy,_,part⟩ := each i received[i] lookup
  have eq := unique xs ys t u hs hy
  rw [← eq] at part
  have hx : xs[i]? = some xs[i] := by simp [hj]
  rw [hx] at part
  exact Option.some.inj part.symm

end MBoxRC2Delivery

/-! Per-carrier, per-endpoint epoch consumption. An epoch is consumed even
when its attach attempt fails. The server may skip epochs. Creating an unused
Record object is not an ownership/activation event; actual use must map to a
unique consume transition. No assumption of continuous network availability. -/
namespace MBoxRC2EpochLedger

inductive Run (B : Nat) : Nat → List Nat → Prop where
  | start : Run B 0 []
  | consume {high e : Nat} {hist : List Nat} : Run B high hist →
      high < e → e ≤ B → Run B e (e::hist)
  | idle {high : Nat} {hist : List Nat} : Run B high hist → Run B high hist

theorem bounds {B high : Nat} {hist : List Nat} (r : Run B high hist) :
    high ≤ B ∧ (∀ e ∈ hist, 0 < e ∧ e ≤ high) := by
  induction r with
  | start => exact ⟨Nat.zero_le _, by simp⟩
  | consume prev newer cap ih =>
    refine ⟨cap,?_⟩
    intro q hq
    rcases List.mem_cons.mp hq with eq | mem
    · subst q; exact ⟨Nat.lt_of_le_of_lt (Nat.zero_le _) newer, Nat.le_refl _⟩
    · exact ⟨(ih.2 q mem).1, Nat.le_trans (ih.2 q mem).2 (Nat.le_of_lt newer)⟩
  | idle prev ih => exact ih

theorem prior_epoch_not_new {B high e : Nat} {hist : List Nat}
    (r : Run B high hist) (mem : e ∈ hist) : ¬ high < e :=
  Nat.not_lt_of_ge ((bounds r).2 e mem).2

theorem no_duplicate_consumption {B high : Nat} {hist : List Nat}
    (r : Run B high hist) : hist.Nodup := by
  induction r with
  | start => simp
  | consume prev newer cap ih =>
    exact List.nodup_cons.mpr ⟨fun mem => prior_epoch_not_new prev mem newer, ih⟩
  | idle prev ih => exact ih

-- Client consumes the next epoch before dialing, even on a failed attach.
theorem client_consumes_next {B high : Nat} {hist : List Nat}
    (r : Run B high hist) (room : high < B) : Run B (high+1) ((high+1)::hist) :=
  Run.consume r (Nat.lt_succ_self _) (Nat.succ_le_of_lt room)

-- A response lost after server consumption must not reuse that epoch.
theorem lost_accept_does_not_restore_epoch {B high e : Nat} {hist : List Nat}
    (r : Run B high hist) (newer : high < e) (cap : e ≤ B) :
    Run B e (e::hist) ∧ (∀ q ∈ e::hist, ¬ e < q) := by
  have advanced := Run.idle (Run.consume r newer cap)
  exact ⟨advanced, fun q hq => prior_epoch_not_new advanced hq⟩

theorem exhausted {B high e : Nat} {hist : List Nat}
    (r : Run B high hist) (full : B ≤ high) (cap : e ≤ B) : ¬ high < e :=
  Nat.not_lt_of_ge (Nat.le_trans cap full)

theorem production_epoch_bounds {high : Nat} {hist : List Nat}
    (r : Run 4096 high hist) : high < 2^32 ∧ (∀ e ∈ hist, 0 < e ∧ e < 2^32) := by
  have cap := bounds r
  refine ⟨Nat.lt_of_le_of_lt cap.1 (by decide),?_⟩
  intro e he
  exact ⟨(cap.2 e he).1,Nat.lt_of_le_of_lt (cap.2 e he).2 (Nat.lt_of_le_of_lt cap.1 (by decide))⟩

-- Server must allow gaps in the consumed client sequence, not just +1.
theorem skipped_epochs_reachable : Run 4096 5 [5,2] :=
  Run.consume (Run.consume Run.start (by decide) (by decide)) (by decide) (by decide)

end MBoxRC2EpochLedger

#print axioms MBoxRC2Delivery.checked_origin
#print axioms MBoxRC2Delivery.clean_checked_origin
#print axioms MBoxRC2Delivery.unique_counter
#print axioms MBoxRC2Delivery.udp_projection
#print axioms MBoxRC2Delivery.udp_checked
#print axioms MBoxRC2Delivery.udp_chronological
#print axioms MBoxRC2Delivery.udp_origin_or_reveal
#print axioms MBoxRC2Delivery.udp_counter_nodup
#print axioms MBoxRC2Delivery.udp_replay_rejected
#print axioms MBoxRC2Delivery.udp_honest_delivery
#print axioms MBoxRC2Delivery.udp_delivery_budgets
#print axioms MBoxRC2Delivery.reliable_projection
#print axioms MBoxRC2Delivery.reliable_checked
#print axioms MBoxRC2Delivery.reliable_chronological
#print axioms MBoxRC2Delivery.reliable_origin_or_reveal
#print axioms MBoxRC2Delivery.reliable_counter_nodup
#print axioms MBoxRC2Delivery.reliable_honest_delivery
#print axioms MBoxRC2Delivery.reliable_prefix_unique
#print axioms MBoxRC2Delivery.scoped_udp_delivery_unique
#print axioms MBoxRC2Delivery.scoped_reliable_delivery_unique
#print axioms MBoxRC2Delivery.authenticated_assembly
#print axioms MBoxRC2EpochLedger.bounds
#print axioms MBoxRC2EpochLedger.prior_epoch_not_new
#print axioms MBoxRC2EpochLedger.no_duplicate_consumption
#print axioms MBoxRC2EpochLedger.client_consumes_next
#print axioms MBoxRC2EpochLedger.lost_accept_does_not_restore_epoch
#print axioms MBoxRC2EpochLedger.exhausted
#print axioms MBoxRC2EpochLedger.production_epoch_bounds
#print axioms MBoxRC2EpochLedger.skipped_epochs_reachable
