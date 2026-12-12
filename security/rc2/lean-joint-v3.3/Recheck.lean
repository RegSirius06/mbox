import Lean
import Lean.Replay

/- Replay one module against its declared (already checked) imports.
   Do not submit axiom declarations, including compiler stubs.
   Every proof must be accepted anew by the same Lean kernel. -/
open Lean

def main (files : List String) : IO Unit := do
  initSearchPath (← findSysroot)
  let [file] := files | throw <| IO.userError "expected one module"
  let (mod, _) ← readModuleData file
  let env ← importModules mod.imports {}
  let mut defs : Std.HashMap Name ConstantInfo := {}
  let mut proofs := 0
  for c in mod.constants do
    if c.isAxiom || c.isUnsafe || c.isPartial then continue
    if env.contains c.name then throw <| IO.userError s!"duplicate declaration {c.name}"
    defs := defs.insert c.name c
    if c.isTheorem then proofs := proofs + 1
  let checked ← env.replay defs
  for (n, _) in defs do
    unless checked.contains n do throw <| IO.userError s!"missing declaration {n}"
  IO.println s!"REPLAY_OK {defs.size} {proofs}"
