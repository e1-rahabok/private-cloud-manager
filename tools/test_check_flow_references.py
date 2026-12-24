"""Unit tests of check_flow_references.py (T-REPO-015b)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_flow_references as check  # noqa: E402

FLOW = """# VM is slow

## Checks
### 2. Guest OS
2.1 Guest OS flows (VirtualMachine).
   - Read 3.9 GHz.

2.1.1 Why (Guest OS).

## Order rationale
9.9 is no step.
"""


class FlowReferences(unittest.TestCase):
    def setUp(self):
        self.flows = {"vm-slow": check.steps_of(FLOW)}

    def test_steps_of_a_flow(self):
        self.assertEqual(self.flows["vm-slow"], {"2.1", "2.1.1"})
        self.assertEqual(check.steps_of("## Checks, in order\n1. Read (VM).\n10. Stop.\n"), {"1", "10"})

    def test_right_references_pass(self):
        for text in ('flow: "vm-slow, step 2.1"', '"flow": "vm-slow, steps 2.1 and 2.1.1"', 'flow: "vm-slow"',
                     "step 2.1.1 of Agent E2's `vm-slow` flow", "Agent E2's `vm-slow` flow, step 2.1: read"):
            self.assertEqual(len(check.references(text)), 1, text)
            self.assertEqual(check.problems(text, self.flows), [], text)

    def test_wrong_references_fail(self):
        for text in ('flow: "vm-slow, step 4"', 'flow: "vm-slow, step 4: storage"', '"flow": "vm-slow, steps 2.1 to 2.7"',
                     'flow: "vnic-rx-drops"', "step 1 of Agent E2's vm-slow flow", "Agent E2's `vm-slow` flow, step 3: several"):
            self.assertEqual(len(check.problems(text, self.flows)), 1, text)

    def test_a_sentence_is_no_flow(self):
        self.assertEqual(check.references('flow: "NOC escalates inc-fr-s-02 (NOC page or API)"'), [])


if __name__ == "__main__":
    unittest.main()
