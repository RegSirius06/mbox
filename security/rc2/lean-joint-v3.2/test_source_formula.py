#!/usr/bin/env python3
import unittest
import run
from source_formula import Formula, generate

class FormulaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _,_,_,lm=run.load_guard(run.GUARD).split_original(run.SOURCE.read_text())
        cls.source=lm['joint_resume_authorization_origin'][1]
    def test_exact_four_alternatives(self):
        expected = '''(∀ (c : Msg) (root : Msg) (ep : Msg) (rk : Msg) (i : Nat), ((At t ⟨"ResumeAuthorized", false, [c, root, ep, rk]⟩ i) → ((∃ (j : Nat), ((At t ⟨"ResumeProofIssued", false, [c, root, ep, rk]⟩ j) ∧ (j < i))) ∨ ((∃ (r : Nat), ((At t ⟨"CarrierControlKeyRevealed", false, [c, root, rk]⟩ r) ∧ (r < i))) ∨ ((∃ (r : Nat), ((At t ⟨"RevealPSK", false, [c]⟩ r) ∧ (r < i))) ∨ (∃ (pk : Msg) (ident : Msg) (p : Nat) (r : Nat), ((At t ⟨"Profile", false, [c, pk, ident]⟩ p) ∧ ((At t ⟨"RevealStatic", false, [pk]⟩ r) ∧ (r < i)))))))))'''
        self.assertEqual(Formula(self.source).parse(),expected)
    def test_order_preserved(self):
        self.assertNotEqual(Formula(self.source).parse(), Formula(self.source.replace('#j < #i','#i < #j')).parse())
    def test_reject_bad_inputs(self):
        for s in [self.source.replace('ResumeAuthorized(c,root,ep,rk)','ResumeAuthorized(c,root,ep)'),self.source.replace('ResumeAuthorized(c,root,ep,rk)','ResumeAuthorized(c,root,ep,noSuch)'),self.source.replace('RevealPSK(c)','RevealUnknown(c)'),self.source+' trailing']:
            with self.subTest(s=s),self.assertRaises(ValueError): Formula(s).parse()
    def test_quantifier_order(self):
        self.assertIn('theorem original_resume_authorization',generate(self.source))

if __name__=='__main__': unittest.main(verbosity=2)
