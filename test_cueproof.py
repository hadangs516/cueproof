from pathlib import Path
from unittest import TestCase
from cueproof import check, Invalid

SCRIPT = Path(__file__).with_name("rehearsal.cue").read_text(encoding="utf-8")
class TestCueProof(TestCase):
    def test_base(self):
        result = check(SCRIPT)
        self.assertEqual(result["duration"], 27)
        self.assertEqual([r["start"] for r in result["cues"]], [0, 10, 15, 23])
    def test_propagated_delay(self):
        self.assertEqual([r["start"] for r in check(SCRIPT, "long_intro")["cues"]], [2, 12, 17, 23])
    def test_collision(self):
        with self.assertRaisesRegex(Invalid, r"line 7: projection.*overlaps credits by 1s"):
            check(SCRIPT, "collision")
    def test_cut_parent(self):
        with self.assertRaisesRegex(Invalid, "title still depends on cut cue opener"):
            check(SCRIPT, "cut_opener")
    def test_cycle(self):
        with self.assertRaisesRegex(Invalid, "anchor cycle"):
            check(SCRIPT.replace("at 0", "after title + 0", 1))
    def test_forward_reference(self):
        lines = SCRIPT.splitlines()
        lines[3], lines[4] = lines[4], lines[3]
        self.assertEqual(check("\n".join(lines))["duration"], 27)
    def test_exact_boundary(self):
        self.assertEqual(check(SCRIPT.replace("at 23", "at 14"))["duration"], 21)
    def test_different_lanes_may_overlap(self):
        self.assertEqual(check(SCRIPT.replace("at 23", "at 0"))["duration"], 21)
    def test_unknown_lane(self):
        with self.assertRaisesRegex(Invalid, "unknown lane"):
            check(SCRIPT.replace("lane sound\n",""))
    def test_zero_duration(self):
        with self.assertRaisesRegex(Invalid, "duration must be positive"):
            check(SCRIPT.replace("for 8","for 0"))
    def test_unknown_variant(self):
        with self.assertRaisesRegex(Invalid, "unknown variant"):
            check(SCRIPT,"not_there")
    def test_unknown_anchor(self):
        with self.assertRaisesRegex(Invalid, "unknown anchor"):
            check(SCRIPT.replace("after opener","after mystery"))
