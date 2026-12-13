#!/usr/bin/env python3
import unittest

from exact import Exact, Formula, WITNESS, generate, read_theory


class ExactTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.events, cls.lemmas = read_theory()

    def parse(self, text):
        return Exact(text, self.events).parse()

    def test_all_formulas(self):
        out = generate(self.events, self.lemmas)
        self.assertEqual(out.count('\ndef joint_'), 12)
        self.assertIn(f'def {WITNESS} (atE : Item → Nat → Prop) : Prop :=\n  (∃ ', out)
        self.assertIn('(¬ (root = sid))', out)
        self.assertIn('(¬ (rk = ck))', out)
        self.assertIn('(atE ⟨"ClientResumeComplete", false, [c, root, sid, ep, yp, hf, ck, uk, dk]⟩ j)', out)
        self.assertIn('(atE ⟨"K", false, [ck]⟩ k)', out)
        self.assertIn('(r < k)', out)
        for key in ('uk', 'dk'):
            self.assertIn(f'(¬ (∃ (k : Nat), (atE ⟨"K", false, [{key}]⟩ k)))', out)

    def test_matches_v32(self):
        auth = self.lemmas['joint_resume_authorization_origin'][1]
        self.assertEqual(self.parse(auth), Formula(auth).parse().replace('(At t ', '(atE '))

    def test_order_and_precedence(self):
        text = 'All a b #i #j. a = b & #i < #j ==> not (#i = #j) | b = a & a = b'
        self.assertEqual(self.parse(text),
                         '(∀ (a : Msg) (b : Msg) (i : Nat) (j : Nat), '
                         '(((a = b) ∧ (i < j)) → ((¬ (i = j)) ∨ ((b = a) ∧ (a = b)))))')

    def test_reject_ill_typed_or_malformed(self):
        for text in ('a = #j', 'a < b', '#i < a', 'K(a,b)@i', 'K(z)@i', 'K(#i)@j',
                     'K(a)@a', 'K(a)@k', 'Know(a)@i', 'K(a)@i trailing', 'Ex #a. a = b',
                     'Ex atE. a = b', 'not (a = b', 'a != b', '#i <= #j'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                self.parse('All a b #i #j. ' + text)

    def test_reject_missing_or_relabelled(self):
        for name, (kind, formula) in self.lemmas.items():
            flipped = 'all-traces' if kind == 'exists-trace' else 'exists-trace'
            replacements = dict(self.lemmas)
            replacements[name] = (flipped, formula)
            with self.assertRaises(ValueError):
                generate(self.events, replacements)
            del replacements[name]
            with self.assertRaises(ValueError):
                generate(self.events, replacements)


if __name__ == '__main__':
    unittest.main(verbosity=2)
