import Wire
import JointComposition
namespace MBoxPSK

def bindMsg (role : String) (a : Msg) :=
  bin .pair (lit "MBOX/MBD3/LOCAL-BINDING/v1-NUL")
    (bin .pair (lit role) (bin .pair (lit "NUL") a))

def resumeMsg (s ep : Msg) :=
  bin .pair (lit "MBOX/MBD3/LOCAL-BINDING/v1-NUL")
    (bin .pair (lit "carrier-resume-v2") (bin .pair (lit "NUL") (bin .pair s ep)))

namespace Wire
def eventsOf (atE : Item → Nat → Prop) : MBoxJointComposition.Events Msg where
  CarrierControlKeyRevealed a b c := atE ⟨"CarrierControlKeyRevealed", false, [a,b,c]⟩
  ClientAPTBound a b c d := atE ⟨"ClientAPTBound", false, [a,b,c,d]⟩
  ClientBindProofIssued a b c d := atE ⟨"ClientBindProofIssued", false, [a,b,c,d]⟩
  ClientNoiseComplete a b c d e f := atE ⟨"ClientNoiseComplete", false, [a,b,c,d,e,f]⟩
  JointCompleted a b c d e f g := atE ⟨"JointCompleted", false, [a,b,c,d,e,f,g]⟩
  JointRegistered a b c d e f g := atE ⟨"JointRegistered", false, [a,b,c,d,e,f,g]⟩
  Profile a b c := atE ⟨"Profile", false, [a,b,c]⟩
  ResumeAuthorized a b c d := atE ⟨"ResumeAuthorized", false, [a,b,c,d]⟩
  ResumeCandidate a b c d e f g h i j := atE ⟨"ResumeCandidate", false, [a,b,c,d,e,f,g,h,i,j]⟩
  ResumeProofIssued a b c d := atE ⟨"ResumeProofIssued", false, [a,b,c,d]⟩
  RevealPSK a := atE ⟨"RevealPSK", false, [a]⟩
  RevealStatic a := atE ⟨"RevealStatic", false, [a]⟩
  ServerBindAccepted a b c d := atE ⟨"ServerBindAccepted", false, [a,b,c,d]⟩
  ServerCandidate a b c d e f := atE ⟨"ServerCandidate", false, [a,b,c,d,e,f]⟩
  ServerResumeHandshakeComplete a b c d e f g h := atE ⟨"ServerResumeHandshakeComplete", false, [a,b,c,d,e,f,g,h]⟩

def ev (t : RawTrace) := eventsOf (At t)
end Wire
end MBoxPSK
