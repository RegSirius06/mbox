# Existing conditional composition

`JointComposition.lean` is the exact generated source of
`MBoxJointComposition.final_from_contracts`, accepted by Lean without axioms
in the lab. Its premises are seven original properties and
`joint_aux_initial_observation_pairs`, on the same event trace. This is a
conditional theorem, not an unconditional proof of the final original goal.
The latter needs RESUME, Bind and completion agreement on the common trace,
plus the structural premises. Secrecy remains independently required for the
overall research, but is not a premise of this particular implication.

`cooccurrence.spthy` preserves the original 17 rules and proves the observation
pairs. The saved Tamarin replay certificate and compact run evidence are in
`../evidence/composition/`. To reproduce the conditional theorem use
`lean JointComposition.lean`; to check the observation pairs reload the saved
Tamarin proof and check the exact lemma, successful wellformedness and version.
Do not import unproved lemmas or count this implication as an established
unconditional theorem. No solver settings or original protocol rules changed.
