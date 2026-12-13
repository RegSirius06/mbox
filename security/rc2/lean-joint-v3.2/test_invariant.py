#!/usr/bin/env python3
import argparse
import copy
from pathlib import Path
import unittest
import run

ORIGINAL=run.SOURCE
GUARD=run.GUARD

class InvariantTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        run.need(run.sha(ORIGINAL)==run.ORIGINAL,'Original pin mismatch')
        g=run.load_guard(GUARD)
        _,_,raw,_=g.split_original(ORIGINAL.read_text())
        cls.rules=run.parse_rules(raw)
    def test_exact_input(self):
        self.assertEqual(len(self.rules),17)
        self.assertEqual(self.rules[1]['fresh'],['~c','~p','~ident'])
        self.assertEqual(self.rules[2]['actions'],[('RevealPSK',False,(('v','c'),))])
    def test_tuple(self):
        self.assertEqual(run.parse_term("<'a',x,y>"),('b','pair',('p','a'),('b','pair',('v','x'),('v','y'))))
    def test_let_expansion(self):
        e=run.let_env("let a = mix('p',~p)\n b = expand(a,x)\nin")
        self.assertEqual(e['b'],('b','expand',('b','mix',('p','p'),('v','~p')),('v','x')))
    def test_reject_unknown(self):
        with self.assertRaises(ValueError): run.parse_term('invalid(x)')
        with self.assertRaises(ValueError): run.parse_term('x [y]')
    def test_fixed_point(self):
        m,c=run.infer(self.rules)
        self.assertEqual((c['total_slots'],c['good_slots'],c['rounds']),(99,75,5))
        self.assertEqual(m['Known'],[True]); self.assertFalse(m['ServerCred'][2]); self.assertFalse(m['Cred'][2])
        self.assertEqual(sum(len(x['obligations']) for x in c['rule_checks']),94)
        s=run.generate(self.rules,m)
        self.assertEqual(s.count(' : RuleSafe r'),17)
        self.assertIn('theorem first_key_not_known',s)
    def test_reject_direct_psk_leak(self):
        rs=copy.deepcopy(self.rules)
        rs[1]['post'].append(('Out',False,(('v','~p'),)))
        with self.assertRaises(ValueError): run.infer(rs)
    def test_reject_leak_via_identifier(self):
        rs=copy.deepcopy(self.rules)
        r=next(r for r in rs if r['name']=='ClientOpen')
        r['post'].append(('Out',False,(('v','p'),)))
        with self.assertRaises(ValueError): run.infer(rs)
    def test_reject_wrong_credential_owner(self):
        rs=copy.deepcopy(self.rules)
        r=rs[1]
        for i,(n,per,ts) in enumerate(r['post']):
            if n=='ServerCred': r['post'][i]=(n,per,(('v','~ident'),*ts[1:]))
        with self.assertRaises(ValueError): run.infer(rs)
    def test_reject_second_credential_producer(self):
        rs=copy.deepcopy(self.rules)
        rs[0]['post'].append(rs[1]['post'][1])
        with self.assertRaises(ValueError): run.infer(rs)

    def test_audit_rejects_missing_duplicate_and_extra_axioms(self):
        lines=["'MBoxPSK."+n+"' depends on axioms: [propext, Quot.sound]" for n in run.AXIOM_REPORTS]
        log="\n".join(lines)
        self.assertTrue(run.audit(log))
        for bad in ["\n".join(lines[:-1]), log+"\n"+lines[0], log.replace("propext", "sorryAx", 1),
                    log.replace("Quot.sound", "ExtraAxiom", 1), log.replace("Target.", "TargetX", 1),
                    log+"\nwarning: declaration uses 'sorry'"]:
            self.assertFalse(run.audit(bad))
    def test_resume_event_shape(self):
        self.assertEqual(self.rules[12]['actions'][0][0], 'ResumeProofIssued')
        self.assertEqual(self.rules[14]['actions'], [('ResumeAuthorized',False,
            tuple(('v',v) for v in ['c','root','xpub','rootKey']))])
        self.assertEqual(self.rules[13]['post'][0][0], 'PendingResume')
        self.assertEqual(self.rules[14]['pre'][0][0], 'PendingResume')

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--original',type=Path,default=ORIGINAL); p.add_argument('--guard',type=Path,default=GUARD)
    a=p.parse_args(); ORIGINAL=a.original; GUARD=a.guard
    unittest.main(argv=[__file__],verbosity=2)
