import Bridge

namespace MBoxPSK.Syntax
set_option maxHeartbeats 6000000
set_option maxRecDepth 8192

-- A small independent reader for the exact rule grammar used by V1.
private def push (rev : List Char) (ts : List String) : List String :=
  match rev with | [] => ts | _ => String.mk rev.reverse :: ts

private def scan : List Char → List Char → Bool → List String
  | [], rev, false => push rev []
  | [], _, true => ["invalid"]
  | c::cs, rev, true =>
    if c == '\'' then push rev (scan cs [] false)
    else scan cs (c::rev) true
  | c::cs, rev, false =>
    if c == '\'' then push rev (scan cs [c] true)
    else if c == ' ' || c == '\n' || c == '\t' then push rev (scan cs [] false)
    else if c == '~' || c == '_' || c.isAlphanum then scan cs (c::rev) false
    else push rev (String.singleton c :: scan cs [] false)

private abbrev P := StateT (List String) Option
private abbrev Expr := Term String
private abbrev Aliases := List (String × Expr)

private def failP {α : Type} : P α := fun _ => none
private def takeTok : P String
  | x :: xs => some (x,xs)
  | [] => none

private def expect (s : String) : P Unit := do
  unless (← takeTok) == s do failP

private def maybeTok (s : String) : P Bool
  | x :: xs => if x == s then some (true,xs) else some (false,x::xs)
  | [] => some (false,[])

private def call (s : String) (args : List Expr) : P Expr :=
  match s, args with
  | "h",[x] => pure (.unary .hash x)
  | "mix",[x,y] => pure (.binary .mix x y)
  | "mac",[x,y] => pure (.binary .mac x y)
  | "pskhash",[x,y] => pure (.binary .pskhash x y)
  | "expand",[x,y] => pure (.binary .expand x y)
  | "senc",[x,y] => pure (.binary .senc x y)
  | _,_ => failP

private def tuple (args : List Expr) : P Expr :=
  match args.reverse with
  | x::y::xs => pure ((y::xs).foldl (fun r l => .binary .pair l r) x)
  | _ => failP

private def varName (s : String) (env : Aliases) : Expr :=
  match s.toList with
  | '\''::cs => .pub (String.mk cs)
  | _ => (env.lookup s).getD (.name s)

private def commaList {α : Type} (p : P α) : Nat → P (List α)
  | 0 => failP
  | n+1 => do
    let x ← p
    if ← maybeTok "," then return x :: (← commaList p n)
    else return [x]

private def term (env : Aliases) : Nat → P Expr
  | 0 => failP
  | n+1 => do
    let s ← takeTok
    let argList := commaList (term env n) 16
    let a ← if s == "<" then do
        let args ← argList
        expect ">"
        tuple args
      else if ← maybeTok "(" then do
        let args ← argList
        expect ")"
        call s args
      else pure (varName s env)
    if ← maybeTok "^" then return .binary .exp a (← term env n)
    else return a

-- Fuel is only for the finite source grammar. The theorem below checks
-- that every pinned rule parses completely. No execution bound is imposed.
private def aliases : Nat → Aliases → P Aliases
  | 0, _ => failP
  | n+1, env => do
    if ← maybeTok "in" then return env
    let key ← takeTok
    expect "="
    let val ← term env 16
    aliases n ((key,val)::env)

private def fact (env : Aliases) : P (Fact Expr) := do
  let pers ← maybeTok "!"
  let tag ← takeTok
  expect "("
  let args ← commaList (term env 16) 16
  expect ")"
  if ← maybeTok "[" then
    expect "no_precomp"
    expect "]"
  return ⟨tag,pers,args⟩

private def takeActions (facts : P (List (Fact Expr))) : P (List (Fact Expr)) := do
  if ← maybeTok "[" then
    let xs ← facts
    expect "]"
    expect "-"
    pure xs
  else pure []

private noncomputable def schema : P RuleSchema := do
  expect "rule"
  let label ← takeTok
  expect ":"
  let env : Aliases ← if ← maybeTok "let" then aliases 48 [] else pure []
  let facts : P (List (Fact Expr)) := commaList (fact env) 8
  expect "["
  let pre : List (Fact Expr) ← facts
  expect "]"
  expect "-"
  expect "-"
  let actions : List (Fact Expr) ← takeActions facts
  expect ">"
  expect "["
  let post : List (Fact Expr) ← facts
  expect "]"
  let fresh := pre.filterMap fun f =>
    match f.tag,f.persistent,f.args with
    | "Fr", false, [.name name] => some name
    | _,_,_ => none
  return ⟨label,fresh,pre,actions,post⟩

noncomputable def parse (s : String) : Option RuleSchema :=
  match schema.run (scan s.toList [] false) with
  | some (r,[]) => some r
  | _ => none

-- Compile this module using ./Parser.lean or the absolute path.
def input : String := include_str "lean-joint-v3.2/inputs/original.spthy"


-- Produce candidate rule boundaries at elaboration time. The kernel checks
-- both exact reconstruction of the entire source and every parsed schema.
private def chunks : Array String := Id.run do
  let parts := input.splitOn "/* Structural prerequisites."
  let a := parts[0]!.splitOn "\nrule "
  let rs := a.tail.map fun b => "\nrule " ++ b
  return ([a[0]!] ++ rs ++ ["/* Structural prerequisites." ++ parts[1]!]).toArray

local macro "chunk% " n:num : term => return Lean.Syntax.mkStrLit (chunks[n.getNat]!)
-- Keep the expected signature explicit. This is the entire text preceding
-- the first rule, including the introductory comment.
def block0 : String := "theory MBox_RC2_Joint_Noise_Bind_Resume_V1\nbegin\n\nbuiltins: diffie-hellman, symmetric-encryption, hashing\nfunctions: mix/2, pskhash/2, expand/2, mac/2\n\n/* Actual symbolic OPEN and RESUME in one theory. Same provisioning,\n   handshake expressions and key outputs as 06 and 07, without ImportBoundRoot.\n   The three Bind rules connect the actual endpoint output states.\n   JointRegistered/JointCompleted are observation-only action facts.\n   no_precomp annotations affect the solver, never the transition relation.\n   No imported lemmas, source restrictions, or fresh replacement keys.\n   As before, only direct control-key reveals, long-term PSK/static reveals;\n   ephemeral/final chaining-key and split-key reveals are out of scope.\n   The Bind messages are exposed to the network (an explicit overapproximation\n   of the protected local exchange). No HTTP, activation or data traffic here.\n*/\n"
def block1 : String := chunk% 1
def block2 : String := chunk% 2
def block3 : String := chunk% 3
def block4 : String := chunk% 4
def block5 : String := chunk% 5
def block6 : String := chunk% 6
def block7 : String := chunk% 7
def block8 : String := chunk% 8
def block9 : String := chunk% 9
def block10 : String := chunk% 10
def block11 : String := chunk% 11
def block12 : String := chunk% 12
def block13 : String := chunk% 13
def block14 : String := chunk% 14
def block15 : String := chunk% 15
def block16 : String := chunk% 16
def block17 : String := chunk% 17
def block18 : String := chunk% 18

def ruleTexts := [block1, block2, block3, block4, block5, block6, block7, block8, block9, block10, block11, block12, block13, block14, block15, block16, block17]
theorem exactInput :
    input = String.mk ((block0 :: ruleTexts ++ [block18]).flatMap String.toList) := by
  decide +kernel

private theorem parse00 : parse block1 = some r00 := by decide +kernel
private theorem parse01 : parse block2 = some r01 := by decide +kernel
private theorem parse02 : parse block3 = some r02 := by decide +kernel
private theorem parse03 : parse block4 = some r03 := by decide +kernel
private theorem parse04 : parse block5 = some r04 := by decide +kernel
private theorem parse05 : parse block6 = some r05 := by decide +kernel
private theorem parse06 : parse block7 = some r06 := by decide +kernel
private theorem parse07 : parse block8 = some r07 := by decide +kernel
private theorem parse08 : parse block9 = some r08 := by decide +kernel
private theorem parse09 : parse block10 = some r09 := by decide +kernel
private theorem parse10 : parse block11 = some r10 := by decide +kernel
private theorem parse11 : parse block12 = some r11 := by decide +kernel
private theorem parse12 : parse block13 = some r12 := by decide +kernel
private theorem parse13 : parse block14 = some r13 := by decide +kernel
private theorem parse14 : parse block15 = some r14 := by decide +kernel
private theorem parse15 : parse block16 = some r15 := by decide +kernel
private theorem parse16 : parse block17 = some r16 := by decide +kernel
theorem exactRules : ruleTexts.map parse = rules.map some := by
  simp only [ruleTexts,rules,List.map_cons,List.map_nil,
    parse00,parse01,parse02,parse03,parse04,parse05,parse06,parse07,parse08,parse09,parse10,parse11,parse12,parse13,parse14,parse15,parse16]

theorem member_iff (r : RuleSchema) :
    (∃ text ∈ ruleTexts, parse text = some r) ↔ r ∈ rules := by
  rw [← List.mem_map, exactRules]
  simp

theorem every_rule {text : String} (h : text ∈ ruleTexts) :
    ∃ r, parse text = some r ∧ ∀ σ,
      Ground.Rule (Ground.ground σ r.pre) (Ground.ground σ r.actions) (Ground.ground σ r.post) := by
  have result : parse text ∈ rules.map some := by
    rw [← exactRules]
    exact List.mem_map_of_mem h
  obtain ⟨r,hr,e⟩ := List.mem_map.mp result
  exact ⟨r,e.symm,Ground.Rule.protocol r hr⟩

#print axioms MBoxPSK.Syntax.exactInput
#print axioms MBoxPSK.Syntax.exactRules
#print axioms MBoxPSK.Syntax.member_iff
#print axioms MBoxPSK.Syntax.every_rule
end MBoxPSK.Syntax
