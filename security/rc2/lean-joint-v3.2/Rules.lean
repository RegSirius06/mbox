import Packet
import Fresh
namespace MBoxPSK.Target
set_option maxHeartbeats 3200000
set_option maxRecDepth 8192
variable (d : Target)

def Local (r : RuleSchema) : Prop := ∀ ρ : Env,
  (∀ v ∈ r.fresh, IsAtom (ρ v)) →
  SlotOK d.p d.c (.fire r ρ) → d.issue ∉ (Act.fire r ρ).events →
  d.Check (Act.fire r ρ).needs → d.Check (Act.fire r ρ).gives

private theorem provisionOrigin : d.Local r00 := by
  intro ρ fresh _ _ _
  exact ⟨fresh "~s" (by decide), d.cleanPublic _, True.intro⟩

private theorem provision : d.Local r01 := by
  intro ρ fresh slot _ _
  have who := fresh "~c" (by decide)
  have link : d.Identifies (ρ "~c") (ρ "~p") := ⟨who, fresh "~p" (by decide), slot.2⟩
  have id := fresh "~ident" (by decide)
  have pub : d.safeKey (bin .exp (lit "g") (ρ "s")) := by
    unfold safeKey
    rw [val_bin]
    exact good_zero
  exact ⟨⟨link, id, pub⟩, link, d.cleanPair (d.cleanAtom who) (d.cleanPublic _),
    d.cleanAtom id, True.intro⟩

private theorem revealPSK : d.Local r02 := by
  intro ρ _ _ _ hp
  exact ⟨d.cleanAtom hp.1.2.1, True.intro⟩

private theorem revealStatic : d.Local r03 := by
  intro ρ _ _ _ hp
  exact ⟨d.cleanAtom hp.1, True.intro⟩

private theorem clientOpen : d.Local r04 := by
  intro ρ _ _ _ hp
  exact ⟨True.intro, d.cleanPair (d.cleanAtom hp.1.1.1)
    (d.cleanPair (d.cleanPublic _) (d.cleanShort hp.1.2.1 _ _)), True.intro⟩

private theorem serverOpen : d.Local r05 := by
  intro ρ fresh _ _ hp
  have sid := fresh "~sid" (by decide)
  exact ⟨⟨d.cleanAtom hp.1.1, d.cleanAtom sid, d.cleanPublic _, clear_mac _ _ _,
    d.cleanShort sid _ _⟩, True.intro⟩

private theorem registerInitial : d.Local r06 := by
  intro ρ _ _ _ hp
  obtain ⟨hc, hs, hy, hk, hct⟩ := hp.1
  exact ⟨hs, hk, d.cleanPair hc (d.cleanPair hy hct), hs, True.intro⟩

private theorem shortId {id h k : Msg} (hc : d.clean (bin .senc (shortPacket id h) k)) :
    d.clean id :=
  (d.parts (d.parts ((clear_senc _ _ _).mp hc).1).1).2

private theorem clientComplete : d.Local r07 := by
  intro ρ _ _ _ hp
  exact ⟨d.shortId (d.parts (d.parts hp.2.1).2).2, True.intro, True.intro⟩

private theorem revealCarrier : d.Local r08 := by
  intro ρ _ _ _ hp
  exact ⟨hp.1, True.intro⟩

private theorem clientBind : d.Local r09 := by
  intro ρ fresh _ _ hp
  exact ⟨hp.1, d.cleanPair hp.1 (d.cleanPair (d.cleanAtom (fresh "~aptcpSID" (by decide)))
    (clear_mac _ _ _)), True.intro⟩

private theorem serverBind : d.Local r10 := by
  intro ρ _ _ _ hp
  exact ⟨True.intro, d.cleanPair hp.1 (d.cleanPair (d.parts (d.parts hp.2.1).2).1
    (clear_mac _ _ _)), True.intro⟩

private theorem clientAccept : d.Local r11 := by
  intro ρ _ _ _ hp
  exact ⟨hp.1, True.intro⟩

private theorem clientResume : d.Local r12 := by
  intro ρ _ _ hno hp
  have absent : issued (ρ "c") (ρ "root") (bin .exp (lit "g") (ρ "~rx")) (ρ "rootKey") ≠ d.issue :=
    fun e => hno (e ▸ List.mem_cons_self ..)
  exact ⟨True.intro, d.cleanPair (d.cleanAtom hp.1.1.1) (d.cleanPair (d.cleanPublic _)
    (d.cleanResume _ _ hp.1.1 hp.1.2.2 hp.1.2.1 hp.2.1 absent)), True.intro⟩

private theorem forbidden {who psk id r m x h es : Msg} (ne : d.p ≠ d.c)
    (link : d.Identifies who psk)
    (net : d.clean (bin .senc (packet id r m h) (kOne psk x es))) :
    who = d.client → r = d.root → x = d.ep → m ≠ d.proof := by
  intro hc hr he hm
  rw [link.2.2.mpr hc, hr, he, hm] at net
  exact d.ownKey _ _ ne (d.noForge net)

private theorem serverResume (ne : d.p ≠ d.c) : d.Local r13 := by
  intro ρ fresh _ _ hp
  have sid := fresh "~sid2" (by decide)
  exact ⟨⟨d.cleanAtom hp.1.1, d.cleanAtom sid, d.cleanPublic _, clear_mac _ _ _,
    d.cleanShort sid _ _, d.forbidden ne hp.1 (d.parts (d.parts hp.2.1).2).2⟩, True.intro⟩

private theorem authorize : d.Local r14 := by
  intro ρ _ _ _ hp
  obtain ⟨hc, hs, hy, hk, hct, _⟩ := hp.1
  exact ⟨⟨hc, hs, hy, hk, hct⟩, True.intro⟩

private theorem registerResume : d.Local r15 := by
  intro ρ _ _ _ hp
  obtain ⟨hc, hs, hy, hk, hct⟩ := hp.1
  exact ⟨hk, d.cleanPair hc (d.cleanPair hy hct), hs, True.intro⟩

private theorem clientResumeComplete : d.Local r16 := by
  intro ρ _ _ _ _
  exact ⟨True.intro, True.intro⟩

theorem all_local (ne : d.p ≠ d.c) : ∀ r ∈ rules, d.Local r := by
  intro r hr
  simp only [rules,List.mem_cons,List.not_mem_nil,or_false] at hr
  rcases hr with h|h|h|h|h|h|h|h|h|h|h|h|h|h|h|h|h <;> subst r
  · exact d.provisionOrigin
  · exact d.provision
  · exact d.revealPSK
  · exact d.revealStatic
  · exact d.clientOpen
  · exact d.serverOpen
  · exact d.registerInitial
  · exact d.clientComplete
  · exact d.revealCarrier
  · exact d.clientBind
  · exact d.serverBind
  · exact d.clientAccept
  · exact d.clientResume
  · exact d.serverResume ne
  · exact d.authorize
  · exact d.registerResume
  · exact d.clientResumeComplete

theorem block_authorization {ρ : Env} (hc : ρ "c" = d.client) (hr : ρ "root" = d.root)
    (he : ρ "xpub" = d.ep) (hk : ρ "rootKey" = d.rk)
    (hp : d.Check (Act.fire r14 ρ).needs) : False := by
  apply hp.1.2.2.2.2.2 hc hr he
  exact congrArg (fun z : Msg × Msg × Msg => token z.1 z.2.1 z.2.2)
    (show (ρ "root", ρ "xpub", ρ "rootKey") = (d.root,d.ep,d.rk) by rw [hr, he, hk])

end MBoxPSK.Target
