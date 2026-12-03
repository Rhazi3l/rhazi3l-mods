"""Offline checks for the gousto-picker script. Run: python3 -I mods/gousto-picker/tests/test_gousto.py"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skills/gousto-picker/scripts"))
import gousto as g  # noqa: E402


class Terms(unittest.TestCase):
    def test_apple_not_pineapple(self):
        self.assertFalse(g.has("apple", "pineapple salsa"))
        self.assertTrue(g.has("apple", "grated apple"))

    def test_pulse_beans_only(self):
        self.assertTrue(g.has("pulse beans", "Black beans (200g)"))
        for t in ("fine green beans", "soya bean, wheat", "runner beans", "French beans"):
            self.assertFalse(g.has("pulse beans", t), t)

    def test_red_wine_not_rice_wine(self):
        self.assertTrue(g.has("red wine", "Red wine paste"))
        self.assertTrue(g.has("red wine", "red wine vinegar"))
        self.assertFalse(g.has("red wine", "rice wine vinegar"))

    def test_plurals_and_basics(self):
        for t, x in (("prawn", "king prawns"), ("chickpea", "chickpeas"), ("balsamic", "Balsamic vinegar"),
                     ("feta", "Feta (30g)"), ("cucumber", "Cucumber (0.5pcs)")):
            self.assertTrue(g.has(t, x), t)


class Watch(unittest.TestCase):
    def test_soy_sauce_is_not_bean(self):
        self.assertNotIn("bean", g.watch("soy sauce soya bean wheat").get("galactans", []))

    def test_plant_milks_not_lactose(self):
        self.assertNotIn("lactose", g.watch("coconut milk, oat milk"))

    def test_real_milk(self):
        self.assertIn("lactose", g.watch("whole milk"))

    def test_pea_not_pepper_or_peanut(self):
        self.assertNotIn("galactans", g.watch("pepper peanut"))


class Kinds(unittest.TestCase):
    def test_types(self):
        for t, k in (("Chicken, Bacon & Red Wine Chasseur", "chicken"), ("Bacon Wrapped Cod With Asparagus", "fish"),
                     ("Honey & Stout Glazed Gammon", "pork"), ("Classic Kedgeree", "fish"), ("Beef Bourguignon", "beef"),
                     ("Mushroom Risotto", "other"), ("Sea Bass With Potatoes", "fish"), ("Bacon Mac", "pork")):
            self.assertEqual(g.protein_type(t), k, t)


def dish(title, kind, pen):
    return {"title": title, "kind": kind, "penalty": pen}


class Picking(unittest.TestCase):
    def test_close_call_favours_fish(self):
        keep = [dish("Basa", "fish", 1.0), dish("Chicken", "chicken", 0.9), dish("Beef", "beef", 1.2)]
        self.assertIn("Basa", [a["title"] for a in g.pick_final(keep, 2)])

    def test_nutrition_beats_fish(self):
        keep = [dish("Cod", "fish", 3.0), dish("Chicken", "chicken", 0.5), dish("Beef", "beef", 0.6), dish("Pork", "pork", 0.7)]
        self.assertEqual(sum(a["kind"] == "fish" for a in g.pick_final(keep, 3)), 0)

    def test_same_species_allowed(self):
        keep = [dish(f"Basa {c}", "fish", 1 + i / 10) for i, c in enumerate("ABC")] + [dish("Chicken", "chicken", 1.3)]
        self.assertEqual(sum(a["kind"] == "fish" for a in g.pick_final(keep, 3)), 3)

    def test_fewer_candidates_than_n(self):
        self.assertEqual(len(g.pick_final([dish("Cod", "fish", 1)], 4)), 1)
        self.assertEqual(g.pick_final([], 4), [])


class Penalty(unittest.TestCase):
    base = {"nutrition": {"sat": 1, "salt": 1, "protein": 35, "fibre": 8, "sugar": 5}, "spice": [], "mins": 10}

    def test_faster_scores_better(self):
        self.assertLess(g.penalty({**self.base, "mins": 10}), g.penalty({**self.base, "mins": 50}))

    def test_hot_adds(self):
        self.assertGreater(g.penalty({**self.base, "spice": ["Hot"]}), g.penalty(self.base))

    def test_missing_data_does_not_crash(self):
        g.penalty({"nutrition": {}, "spice": [], "mins": None})

    def test_misses_lists_failures(self):
        a = {"nutrition": {"sat": 5, "salt": 1, "protein": 25, "fibre": 8, "sugar": 5}}
        self.assertEqual(g.misses(a), ["sat 5", "protein 25"])


def ex(title, nutri, misses=(), pen=None):
    return {"title": title, "kind": "chicken", "penalty": nutri if pen is None else pen,
            "nutriPenalty": nutri, "misses": list(misses)}


class OverTime(unittest.TestCase):
    quick = [ex("A", 0.2), ex("B", 0.4), ex("C", 0.6), ex("D", 1.5)]

    def test_fills_short_week(self):
        out = g.with_exception(self.quick[:2], [ex("Slow", 2.0, ["sat 5"])], 4)
        self.assertEqual([a["title"] for a in out], ["A", "B", "Slow"])

    def test_amazing_replaces_weakest(self):
        out = g.with_exception(self.quick, [ex("Slow", 0.1)], 4)
        self.assertEqual(sorted(a["title"] for a in out), ["A", "B", "C", "Slow"])

    def test_small_gain_not_enough(self):
        out = g.with_exception(self.quick, [ex("Slow", 1.2)], 4)
        self.assertNotIn("Slow", [a["title"] for a in out])

    def test_any_miss_blocks(self):
        out = g.with_exception(self.quick, [ex("Slow", 0.1, ["sugar 11"])], 4)
        self.assertNotIn("Slow", [a["title"] for a in out])

    def test_at_most_one(self):
        out = g.with_exception(self.quick, [ex("S1", 0.0), ex("S2", 0.05)], 4)
        self.assertEqual(sum(a["title"].startswith("S") for a in out), 1)

    def test_penalty_untimed_ignores_minutes(self):
        a = {"nutrition": {"sat": 1, "salt": 1, "protein": 35, "fibre": 8, "sugar": 5}, "spice": []}
        self.assertEqual(g.penalty({**a, "mins": 40}, timed=False), g.penalty({**a, "mins": 10}, timed=False))


class Exempt(unittest.TestCase):
    def test_hoisin_exempt_from_pulse_beans(self):
        self.assertTrue(g.exempt("pulse beans", "Hoisin sauce (40g)"))
        self.assertFalse(g.exempt("pulse beans", "Kidney beans (1 tin)"))
        self.assertFalse(g.exempt("red wine", "Hoisin sauce (40g)"))


class Olive(unittest.TestCase):
    def test_olives_not_olive_oil(self):
        self.assertTrue(g.has("olive", "Pitted Kalamata olives (30g)"))
        self.assertTrue(g.has("olive", "Olive & Tomato Basa Stew"))
        self.assertFalse(g.has("olive", "Olive oil (10ml)"))
        self.assertFalse(g.has("olive", "water, extra virgin olive oil, salt"))


class Norm(unittest.TestCase):
    def test_apostrophes_and_case(self):
        self.assertEqual(g.norm("Sole With Maître D’Hôtel Butter "), g.norm("sole with maître d'hôtel butter"))


if __name__ == "__main__":
    unittest.main()
