import Results
import Reach

namespace MBoxPSK
set_option maxHeartbeats 3000000

/- A single proof object for all universal formulas, on the very same
   event relation. The only parameter of each top-level proof is a run. -/
structure Safety (E : Item → Nat → Prop) : Prop where
  server : Original.joint_server_root_chain E
  client : Original.joint_client_root_chain E
  scope : Original.joint_registered_output_scope E
  disjoint : Original.joint_registered_key_families_disjoint E
  matching : Original.joint_matching_bind_has_matching_noise E
  authorization : Original.joint_resume_authorization_origin E
  bind : Original.joint_bind_origin E
  completion : Original.joint_completed_origin_or_credentials E
  control : Original.joint_matched_control_knowledge_requires_reveal E
  directional : Original.joint_matched_directional_secrecy E
  chain : Original.joint_clean_resume_registration_chain E

theorem Wire.safety {t s f l} (run : Wire.Exec t s f l) : Safety (Wire.At t) :=
  ⟨Wire.joint_server_root_chain run, Wire.joint_client_root_chain run,
   Wire.joint_registered_output_scope run, Wire.joint_registered_key_families_disjoint run,
   Wire.joint_matching_bind_has_matching_noise run, Wire.original_resume_authorization run,
   Wire.joint_bind_origin run, Wire.joint_completed_origin_or_credentials run,
   Wire.joint_matched_control_knowledge_requires_reveal run,
   Wire.joint_matched_directional_secrecy run, Wire.joint_clean_resume_registration_chain run⟩

theorem Ground.safety {L st ledger} (run : Ground.Exec L st ledger) : Safety (Ground.At L) :=
  Ground.transfer (P := Safety) Wire.safety run

namespace Source
open Ground
variable {L : Labels} {st : List Item} {ledger : List Msg}

theorem safety (run : Exec L st ledger) : Safety (At L) := Ground.safety run.embed

theorem joint_bind_origin (run : Exec L st ledger) :
    Original.joint_bind_origin (At L) := (safety run).bind
theorem joint_completed_origin_or_credentials (run : Exec L st ledger) :
    Original.joint_completed_origin_or_credentials (At L) := (safety run).completion
theorem joint_matched_control_knowledge_requires_reveal (run : Exec L st ledger) :
    Original.joint_matched_control_knowledge_requires_reveal (At L) := (safety run).control
theorem joint_matched_directional_secrecy (run : Exec L st ledger) :
    Original.joint_matched_directional_secrecy (At L) := (safety run).directional
theorem joint_clean_resume_registration_chain (run : Exec L st ledger) :
    Original.joint_clean_resume_registration_chain (At L) := (safety run).chain

theorem certificate :
    (∀ {L st ledger}, Exec L st ledger → Safety (At L)) ∧
    (∃ L st ledger, Exec L st ledger ∧ Original.joint_honest_resume_reachable (At L)) :=
  ⟨safety, joint_honest_resume_reachable⟩

end Source
#print axioms MBoxPSK.Wire.safety
#print axioms MBoxPSK.Ground.safety
#print axioms MBoxPSK.Source.safety
#print axioms MBoxPSK.Source.joint_bind_origin
#print axioms MBoxPSK.Source.joint_completed_origin_or_credentials
#print axioms MBoxPSK.Source.joint_matched_control_knowledge_requires_reveal
#print axioms MBoxPSK.Source.joint_matched_directional_secrecy
#print axioms MBoxPSK.Source.joint_clean_resume_registration_chain
#print axioms MBoxPSK.Source.certificate
end MBoxPSK
