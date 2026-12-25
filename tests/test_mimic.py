import unittest, random
from mimic.device import *
from mimic.probe import Probe
from mimic.learn import Learner, difference
from mimic.clone import compile_image, Clone

class T(unittest.TestCase):
    def learn(self, dev, al=ALPHABET):
        return Learner(Probe(dev), al).learn()

    def test_known_answers(self):
        """Hand-written expectations: the device itself, not clone-vs-device."""
        got = Probe(flash_like()).query([UNLOCK1, UNLOCK2, ERASE, STATUS, STATUS, ID])
        self.assertEqual(got, ((0x00, 2), (0x00, 2), (0x00, 40), (0x01, 2), (0x80, 2), (0xC2, 2)))
        self.assertEqual(Probe(flash_like()).query([ERASE]), ((0xEE, 2),))

    def test_quirk_known_answer(self):
        w = [UNLOCK1, STATUS, UNLOCK2, ERASE]
        self.assertEqual(Probe(flash_like()).query(w)[-1], (0x00, 40))
        self.assertEqual(Probe(flash_like(quirk=True)).query(w)[-1], (0xEE, 2))

    def test_flash_states(self):
        self.assertEqual(len(self.learn(flash_like())), 5)

    def test_clone_matches_replies_and_timing(self):
        c = Probe(Clone(compile_image(self.learn(flash_like()))))
        d = Probe(flash_like())
        r = random.Random(7)
        for _ in range(300):
            w = [r.choice(ALPHABET) for _ in range(30)]
            self.assertEqual(c.query(w), d.query(w))

    def test_identical_parts_have_no_difference(self):
        self.assertIsNone(difference(self.learn(flash_like()), self.learn(flash_like())))

    def test_timing_only_difference_is_found(self):
        word, a, b = difference(self.learn(flash_like(40)), self.learn(flash_like(41)))
        self.assertEqual(word[-1], ERASE)
        self.assertEqual(b[1] - a[1], 1)

    def test_clone_rejects_unknown_command(self):
        c = Probe(Clone(compile_image(self.learn(flash_like()))))
        self.assertEqual(c.command(0x33)[0], 0xFF)

if __name__ == "__main__":
    unittest.main()
