#!/usr/bin/env python3
"""Parser/certificate regression tests (not Tamarin or Lean verification)."""
import unittest
import run

FORMULA = '''Ex c root a rhf rk ru rd sid ep yp hf ck uk dk #p #q #b #cb #e #z #i #j.
    ServerCandidate(c,root,rhf,rk,ru,rd)@p
    & ClientNoiseComplete(c,root,rhf,rk,ru,rd)@q
    & ServerBindAccepted(c,root,a,rk)@b & ClientAPTBound(c,root,a,rk)@cb
    & ResumeProofIssued(c,root,ep,rk)@e & ResumeAuthorized(c,root,ep,rk)@z
    & ResumeCandidate(c,root,sid,ep,yp,hf,rk,ck,uk,dk)@i
    & ClientResumeComplete(c,root,sid,ep,yp,hf,ck,uk,dk)@j
    & #p < #q & #q < #b & #b < #cb & #cb < #e & #e < #z & #z < #i & #i < #j
    & not (root = sid) & not (rk = ck)
    & not (Ex #r. RevealPSK(c)@r)
    & not (Ex pk #r. RevealStatic(pk)@r)
    & not (Ex s k #r. CarrierControlKeyRevealed(c,s,k)@r)'''

HEADER = '''theory MBox_RC2_Joint_Noise_Bind_Resume_V1
begin
builtins: diffie-hellman, symmetric-encryption, hashing
functions: mix/2, pskhash/2, expand/2, mac/2
'''
RULE = '''rule R{}:
  let foo = senc(<<'MBD3',ident>,h1>,k1)
  in
  [ !Cred(c,'g'^s,p,ident), In(<c,xpub,foo>)[no_precomp], Fr(~y) ]
  --[ Act(c,~y) ]-> [ Out(<c,xpub,foo>), State(c,~y) ]
'''


def fixture():
    return HEADER+'\n'.join(RULE.format(i) for i in range(17))+'\nlemma '+run.TARGET+':\n  exists-trace\n  "'+FORMULA+'"\nend\n'


def erase_schema(r):
    return (*r[:2], *([f for f in fs if f[0] not in run.AUX] for fs in r[2:]))


class ParserTests(unittest.TestCase):
    def test_exact_target(self):
        ev,neq,forb=run.parse_goal(FORMULA)
        self.assertEqual(len(ev),8)
        self.assertEqual(neq,[('root','sid'),('rk','ck')])
        self.assertEqual(forb,[('RevealPSK',['c']),('RevealStatic',[None]),('CarrierControlKeyRevealed',['c',None,None])])

    def test_target_rejects_bad_order(self):
        with self.assertRaises(ValueError):
            run.parse_goal(FORMULA.replace('#p < #q','#q < #p'))

    def test_target_rejects_unbound(self):
        with self.assertRaises(ValueError):
            run.parse_goal(FORMULA.replace('RevealPSK(c)','RevealPSK(x)'))

    def test_target_rejects_dependent_wildcard(self):
        with self.assertRaises(ValueError):
            run.parse_goal(FORMULA.replace('CarrierControlKeyRevealed(c,s,k)','CarrierControlKeyRevealed(c,s,s)'))

    def test_projection(self):
        src=fixture()
        sub=src.replace('In(<c,xpub,foo>)[no_precomp]', 'In(<c,xpub,foo>)[-,no_precomp], F_MBoxAutoWire1(<c,xpub,foo>)[+,no_precomp]')
        sub=sub.replace('Act(c,~y)', "Act(c,~y), MBoxAutoUse('R')")
        sub=sub.replace('Out(<c,xpub,foo>)', 'Out(<c,xpub,foo>), F_MBoxAutoWire1(<c,xpub,foo>)')
        a,b=run.parse_model(src),run.parse_model(sub)
        self.assertEqual(a[1],[erase_schema(r) for r in b[1]])
        self.assertEqual(a[3],b[3])
        self.assertIn('rc2_reachability_transfer',run.certificate(src,sub))
        for old,new in [('senc(','h('),('!Cred(','Cred('),('State(c,~y)','State(c,c)'),('In(<c,xpub,foo>)','In(<c,foo,xpub>)')]:
            changed=run.parse_model(sub.replace(old,new,1))
            self.assertNotEqual(a[1],[erase_schema(r) for r in changed[1]])

    def test_unknown_annotation(self):
        with self.assertRaises(ValueError):
            run.parse_model(fixture().replace('[no_precomp]','[unknown]',1))

    def test_unlabeled_rule(self):
        r=run.parse_rule('rule R: [ Fr(~s) ] --> [ !Origin(~s), Out(\'g\'^~s) ]')
        self.assertEqual(r[3],[])
        self.assertEqual(r[4][1],('Out',False,["'g'^~s"]))


if __name__=='__main__':
    unittest.main(verbosity=2)
