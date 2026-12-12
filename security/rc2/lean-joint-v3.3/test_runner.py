import unittest

from verify import check_module

SRC = "#print axioms Goal"
OK = "'Goal' depends on axioms: [propext,\n Classical.choice,\n Quot.sound]\nREPLAY_OK 134 16\n"


class Audit(unittest.TestCase):
    def test_wrapped_and_empty(self):
        counts, reports = check_module("Goal", SRC, OK)
        self.assertEqual(counts, ("134", "16"))
        self.assertEqual(reports, ["Goal\tClassical.choice,Quot.sound,propext"])
        check_module("Goal", SRC, "'Goal' does not depend on any axioms\nREPLAY_OK 1 1\n")

    def test_reject_bad_dependency(self):
        for bad in ("sorryAx", "extra", "Lean.ofReduceBool"):
            with self.assertRaises(ValueError):
                check_module("Goal", SRC, OK.replace("propext", bad))

    def test_reject_partial_or_duplicate(self):
        for log in ("", OK.split("REPLAY_OK")[0], OK + OK, OK.replace("Goal", "Other"),
                    OK + "PANIC", OK + "REPLAY_OK 1 1\n", OK + "error: incorrect"):
            with self.assertRaises(ValueError):
                check_module("Goal", SRC, log)

    def test_reject_shortcuts(self):
        for token in ("sorry", "admit", "axiom", "native_decide", "debug.skipKernelTC"):
            with self.assertRaises(ValueError):
                check_module("Goal", token + "\n" + SRC, OK)


if __name__ == "__main__":
    unittest.main(verbosity=2)
