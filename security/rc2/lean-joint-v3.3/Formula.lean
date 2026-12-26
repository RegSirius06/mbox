import Exact
import Parser

/-! Independent reading of the lemma section from the same include_str input
as the rules. Message and time variables occupy separate de Bruijn stacks.
Only the grammar occurring in this pinned theory is needed. The natural
numbers used as parser fuel below bound source nesting, never executions. -/
namespace MBoxPSK.Syntax
namespace Form
set_option maxHeartbeats 6000000
set_option maxRecDepth 8192

inductive F where
  | event (tag : String) (args : List Nat) (i : Nat)
  | eqM (a b : Nat)
  | eqT (i j : Nat)
  | before (i j : Nat)
  | neg (p : F)
  | conj (p q : F)
  | disj (p q : F)
  | imp (p q : F)
  | allM (p : F)
  | exM (p : F)
  | allT (p : F)
  | exT (p : F)
  deriving DecidableEq, Repr, Lean.ToExpr

abbrev Obs := Item → Nat → Prop

-- lookups below are in bounds: the reader constructs indices only by
-- finding a binder of the corresponding sort. The comparison with the
-- exact formula is checked definitionally, for every observation relation.
def denotes (e : Obs) : F → List Msg → List Nat → Prop
  | .event tag args i, m, t =>
    e ⟨tag,false,args.map (fun j => m[j]?.getD (q .unit))⟩ (t[i]?.getD 0)
  | .eqM i j, m, _ => m[i]?.getD (q .unit) = m[j]?.getD (q .unit)
  | .eqT i j, _, t => t[i]?.getD 0 = t[j]?.getD 0
  | .before i j, _, t => t[i]?.getD 0 < t[j]?.getD 0
  | .neg a, m, t => ¬ denotes e a m t
  | .conj a b, m, t => denotes e a m t ∧ denotes e b m t
  | .disj a b, m, t => denotes e a m t ∨ denotes e b m t
  | .imp a b, m, t => denotes e a m t → denotes e b m t
  | .allM a, m, t => ∀ x : Msg, denotes e a (x::m) t
  | .exM a, m, t => ∃ x : Msg, denotes e a (x::m) t
  | .allT a, m, t => ∀ i : Nat, denotes e a m (i::t)
  | .exT a, m, t => ∃ i : Nat, denotes e a m (i::t)

private def emit (acc : List Char) (ts : List String) : List String :=
  if acc.isEmpty then ts else String.mk acc.reverse :: ts

-- Comments in this section are non-nested and occur outside quoted bodies.
private def lex : List Char → List Char → Bool → List String
  | [], rev, false => emit rev []
  | [], _, true => ["invalid"]
  | '*'::'/'::cs, _, true => lex cs [] false
  | _::cs, _, true => lex cs [] true
  | '/'::'*'::cs, rev, false => emit rev (lex cs [] true)
  | '='::'='::'>'::cs, rev, false => emit rev ("==>"::lex cs [] false)
  | c::cs, rev, false =>
    if c.isAlphanum || c == '_' || c == '-' then lex cs (c::rev) false
    else if c.isWhitespace then emit rev (lex cs [] false)
    else emit rev (String.singleton c :: lex cs [] false)

private abbrev P := StateT (List String) Option
private abbrev Names := List String
private def err {α : Type} : P α := fun _ => none
private def tok : P String
  | [] => none
  | x :: xs => some (x,xs)
private def accept (s : String) : P Bool
  | [] => some (false,[])
  | x::xs => if x == s then some (true,xs) else some (false,x::xs)
private def require (s : String) : P Unit := do
  unless ← accept s do err

private def findName (s : String) : Names → Option Nat
  | [] => none
  | x::xs => if s == x then some 0 else (findName s xs).map Nat.succ

private def idx (names : Names) (s : String) : P Nat :=
  match findName s names with
  | none => err
  | some i => pure i

private def args (m : Names) : Nat → P (List Nat)
  | 0 => err
  | n+1 => do
    let x ← idx m (← tok)
    if ← accept "," then return x :: (← args m n)
    else return [x]

private def quant (univ : Bool) (body : Names → Names → P F) :
    Nat → Names → Names → P F
  | 0, _, _ => err
  | n+1, m, t => do
    let time ← accept "#"
    let x ← tok
    if m.contains x || t.contains x then err
    let (a,b) := if time then (m,x::t) else (x::m,t)
    let rest ← if ← accept "." then body a b else quant univ body n a b
    if time then return if univ then .allT rest else .exT rest
    else return if univ then .allM rest else .exM rest

private def chain (s : String) (op : F → F → F) (p : P F) : Nat → P F
  | 0 => err
  | n+1 => do
    let a ← p
    if ← accept s then return op a (← chain s op p n)
    else return a

private def simple (sub : Names → Names → P F) (m t : Names) : P F := do
  let x ← tok
  if x == "All" || x == "Ex" then quant (x == "All") sub 32 m t
  else if x == "(" || x == "not" then do
    if x == "not" then require "("
    let f ← sub m t
    require ")"
    return if x == "not" then .neg f else f
  else if x == "#" then do
    let i ← idx t (← tok)
    let op ← tok
    require "#"
    let j ← idx t (← tok)
    if op == "<" then return .before i j
    else if op == "=" then return .eqT i j
    else err
  else if ← accept "(" then do
    let vs ← args m 16
    require ")"
    require "@"
    return .event x vs (← idx t (← tok))
  else do
    let i ← idx m x
    require "="
    return .eqM i (← idx m (← tok))

private def expr : Nat → Names → Names → P F
  | 0, _, _ => err
  | n+1, m, t =>
    let atom := simple (expr n) m t
    chain "==>" .imp (chain "|" .disj (chain "&" .conj atom 32) 16) 8

inductive Kind where
  | universal | existential
  deriving DecidableEq, Repr, Lean.ToExpr

abbrev Claim := String × Kind × F

private def claim : P Claim := do
  require "lemma"
  let name ← tok
  if ← accept "[" then
    require "reuse"
    require "]"
  require ":"
  let k ← if ← accept "all-traces" then pure Kind.universal else do
    require "exists-trace"
    pure Kind.existential
  require "\""
  let f ← expr 16 [] []
  require "\""
  return (name,k,f)

def parseClaim (s : String) : Option Claim :=
  match claim.run (lex s.toList [] false) with
  | some (c,[]) => some c
  | _ => none

private def splitClaims : Array String := Id.run do
  let parts := block18.splitOn "\nlemma "
  let tail := parts.tail.map fun s => "\nlemma " ++ s
  return ([parts[0]!] ++ tail.dropLast ++ [(tail.getLast!).splitOn "\nend" |>.head!]).toArray

local macro "fragment% " n:num : term => return Lean.Syntax.mkStrLit (splitClaims[n.getNat]!)
def c0 : String := fragment% 0
def c1 : String := fragment% 1
def c2 : String := fragment% 2
def c3 : String := fragment% 3
def c4 : String := fragment% 4
def c5 : String := fragment% 5
def c6 : String := fragment% 6
def c7 : String := fragment% 7
def c8 : String := fragment% 8
def c9 : String := fragment% 9
def c10 : String := fragment% 10
def c11 : String := fragment% 11
def c12 : String := fragment% 12

def sections := [c1,c2,c3,c4,c5,c6,c7,c8,c9,c10,c11,c12]
theorem sectionText :
    block18 = String.mk ((c0 :: sections ++ ["\nend\n"]).flatMap String.toList) ∧
    lex c0.toList [] false = [] := by decide +kernel

open Lean in
elab "tree% " n:num : term => do
  let some (_,_,f) := parseClaim splitClaims[n.getNat]! | throwError "bad claim"
  return toExpr f

private def f1 : F := tree% 1
private theorem parse1 : parseClaim c1 = some ("joint_server_root_chain", .universal, f1) := by decide +kernel
private def f2 : F := tree% 2
private theorem parse2 : parseClaim c2 = some ("joint_client_root_chain", .universal, f2) := by decide +kernel
private def f3 : F := tree% 3
private theorem parse3 : parseClaim c3 = some ("joint_registered_output_scope", .universal, f3) := by decide +kernel
private def f4 : F := tree% 4
private theorem parse4 : parseClaim c4 = some ("joint_registered_key_families_disjoint", .universal, f4) := by decide +kernel
private def f5 : F := tree% 5
private theorem parse5 : parseClaim c5 = some ("joint_matching_bind_has_matching_noise", .universal, f5) := by decide +kernel
private def f6 : F := tree% 6
private theorem parse6 : parseClaim c6 = some ("joint_honest_resume_reachable", .existential, f6) := by decide +kernel
private def f7 : F := tree% 7
private theorem parse7 : parseClaim c7 = some ("joint_resume_authorization_origin", .universal, f7) := by decide +kernel
private def f8 : F := tree% 8
private theorem parse8 : parseClaim c8 = some ("joint_bind_origin", .universal, f8) := by decide +kernel
private def f9 : F := tree% 9
private theorem parse9 : parseClaim c9 = some ("joint_completed_origin_or_credentials", .universal, f9) := by decide +kernel
private def f10 : F := tree% 10
private theorem parse10 : parseClaim c10 = some ("joint_matched_control_knowledge_requires_reveal", .universal, f10) := by decide +kernel
private def f11 : F := tree% 11
private theorem parse11 : parseClaim c11 = some ("joint_matched_directional_secrecy", .universal, f11) := by decide +kernel
private def f12 : F := tree% 12
private theorem parse12 : parseClaim c12 = some ("joint_clean_resume_registration_chain", .universal, f12) := by decide +kernel

abbrev Interpreted := String × Kind × (Obs → Prop)

def interpret (s : String) : Option Interpreted :=
  (parseClaim s).map fun c => (c.1,c.2.1, fun e => denotes e c.2.2 [] [])

def targets : List Interpreted :=
  [("joint_server_root_chain", .universal, Original.joint_server_root_chain),
   ("joint_client_root_chain", .universal, Original.joint_client_root_chain),
   ("joint_registered_output_scope", .universal, Original.joint_registered_output_scope),
   ("joint_registered_key_families_disjoint", .universal, Original.joint_registered_key_families_disjoint),
   ("joint_matching_bind_has_matching_noise", .universal, Original.joint_matching_bind_has_matching_noise),
   ("joint_honest_resume_reachable", .existential, Original.joint_honest_resume_reachable),
   ("joint_resume_authorization_origin", .universal, Original.joint_resume_authorization_origin),
   ("joint_bind_origin", .universal, Original.joint_bind_origin),
   ("joint_completed_origin_or_credentials", .universal, Original.joint_completed_origin_or_credentials),
   ("joint_matched_control_knowledge_requires_reveal", .universal, Original.joint_matched_control_knowledge_requires_reveal),
   ("joint_matched_directional_secrecy", .universal, Original.joint_matched_directional_secrecy),
   ("joint_clean_resume_registration_chain", .universal, Original.joint_clean_resume_registration_chain)]

-- The meta code only proposes trees. Kernel reduction independently checks
-- each complete section and the equality of meanings as functions of the
-- event relation. No assumption on that relation enters this theorem.
theorem exactFormulas :
    block18 = String.mk ((c0 :: sections ++ ["\nend\n"]).flatMap String.toList) ∧
    lex c0.toList [] false = [] ∧ sections.map interpret = targets.map some := by
  refine ⟨sectionText.1, sectionText.2, ?_⟩
  simp only [sections, List.map_cons, List.map_nil, interpret,
    parse1, parse2, parse3, parse4, parse5, parse6, parse7, parse8, parse9, parse10, parse11, parse12]
  rfl

#print axioms MBoxPSK.Syntax.Form.exactFormulas
end Form
end MBoxPSK.Syntax
