#!/usr/bin/env python3
"""Translate the pinned original authorization formula to the indexed Lean trace.
The parser intentionally handles just the first-order event fragment of this
formula; all unrecognized syntax, free variables and incorrect arities fail.
"""
import re
import json
from pathlib import Path

NAME = 'joint_resume_authorization_origin'
TOKEN = re.compile(r'\s*(==>|#[A-Za-z][A-Za-z0-9_]*|[A-Za-z][A-Za-z0-9_]*|[(),.@&|<=])')
EVENTS = {'ResumeAuthorized':4, 'ResumeProofIssued':4,
          'CarrierControlKeyRevealed':3, 'RevealPSK':1,
          'Profile':3, 'RevealStatic':1}

class Formula:
    def __init__(self, source):
        self.tokens = []
        pos=0
        while source[pos:].strip():
            m = TOKEN.match(source,pos)
            if not m: raise ValueError(f'Unsupported token at {source[pos:pos+50]!r}')
            self.tokens.append(m[1]); pos=m.end()
        self.pos=0
    def peek(self):
        return self.tokens[self.pos] if self.pos<len(self.tokens) else ''
    def take(self, want=None):
        t=self.peek()
        if not t or (want is not None and t!=want): raise ValueError(f'Expected {want!r}, got {t!r}')
        self.pos+=1; return t
    def variable(self,t,ctx,sort):
        if ctx.get(t)!=sort: raise ValueError('Unbound or wrong-sort variable: '+t)
        return t.removeprefix('#')
    def parse(self):
        result=self.expr(0,{})
        if self.peek(): raise ValueError('Trailing tokens')
        return result
    def expr(self,prec,ctx):
        t=self.take()
        if t in ('All','Ex'):
            local=dict(ctx); bs=[]
            while self.peek()!='.':
                b=self.take(); name=b.removeprefix('#')
                if not re.fullmatch(r'#?[A-Za-z][A-Za-z0-9_]*',b) or name in [x.removeprefix('#') for x in local]:
                    raise ValueError('Invalid/shadowed binder '+b)
                ty='Nat' if b.startswith('#') else 'Msg'
                local[b]=ty; bs.append(f'({name} : {ty})')
            self.take('.')
            if not bs: raise ValueError('Empty binder')
            left=f'({"∀" if t=="All" else "∃"} {" ".join(bs)}, {self.expr(0,local)})'
        elif t=='(':
            left=self.expr(0,ctx); self.take(')')
        elif self.peek()=='(':
            if t not in EVENTS: raise ValueError('Unknown event '+t)
            self.take('('); a=[]
            while True:
                a.append(self.variable(self.take(),ctx,'Msg'))
                if self.peek()!=',': break
                self.take(',')
            self.take(')'); self.take('@'); time=self.take()
            if not time.startswith('#'): time='#'+time
            time=self.variable(time,ctx,'Nat')
            if len(a)!=EVENTS[t]: raise ValueError('Event arity mismatch '+t)
            left=f'(At t ⟨{json.dumps(t)}, false, [{", ".join(a)}]⟩ {time})'
        else:
            a=self.variable(t,ctx,'Nat'); self.take('<'); b=self.variable(self.take(),ctx,'Nat')
            left=f'({a} < {b})'
        ops={'==>':(1,'→'),'|':(2,'∨'),'&':(3,'∧')}
        while self.peek() in ops and ops[self.peek()][0]>=prec:
            op=self.take(); n,s=ops[op]
            right=self.expr(n,ctx)
            left=f'({left} {s} {right})'
        return left

# Parse the original formula with explicit quantifier scope and right-assoc
# propositional operators. The actual generated definition is checked by Lean
# against a proof using precisely the two stronger alternatives.
def generate(source):
    f=Formula(source).parse()
    return '''import Wire
namespace MBoxPSK.Wire
set_option maxHeartbeats 1000000

def original_resume_formula (t : RawTrace) : Prop :=
  '''+f+'''

-- Four original alternatives, in their original order.
theorem original_resume_authorization {t stock available allocated}
    (run : Exec t stock available allocated) : original_resume_formula t := by
  unfold original_resume_formula
  intro c root ep rk i h
  have stronger := resume_indexed run (show At t (authorized c root ep rk) i from h)
  rcases stronger with good | leak
  · exact Or.inl good
  · exact Or.inr (Or.inr (Or.inl leak))

#print axioms MBoxPSK.Wire.original_resume_authorization
end MBoxPSK.Wire
'''
