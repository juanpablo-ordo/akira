import math
import unittest
from akira.avatar_geometry import geometry, SHAPES
from akira.studio_palette import normalize


class AvatarGeometry(unittest.TestCase):
    def test_deterministic_bounded_connected_rigs(self):
        for shape in SHAPES:
            nodes,edges,outline = geometry(shape)
            self.assertEqual((nodes,edges,outline),geometry(shape))
            self.assertTrue(20<=outline<len(nodes)<160)
            self.assertTrue(all(math.isfinite(v) for n in nodes for v in n))
            self.assertTrue(all(abs(v)<=1.5 for n in nodes for v in n[:3]))
            self.assertEqual(len(edges),len(set(edges)))
            seen={0}
            for _ in nodes:
                for a,b in edges:
                    self.assertTrue(0<=a<b<len(nodes))
                    if a in seen or b in seen:seen.update((a,b))
            self.assertEqual(len(seen),len(nodes))

    def test_preference_survives_validation(self):
        for shape in SHAPES:
            self.assertEqual(normalize({"avatar_shape":shape})["avatar_shape"],shape)
        self.assertEqual(normalize({"avatar_shape":"Cerebro"})["avatar_shape"],"Cerebro")
        self.assertEqual(normalize({"avatar_shape":None})["avatar_shape"],"Cerebro")
        with self.assertRaises(ValueError):geometry("otro")
