import unittest

from detector import (
    classifier,
    compare,
    holm,
    kernel,
    ks,
    labels,
    np,
    rank_scores,
    review,
    standardized,
)
from samples import DATA, dataset, sample


class Inference(unittest.TestCase):
    def test_tied_ks_against_cdfs(self):
        x = np.array([[1, 0], [2, 1], [1, 1], [2, 1], [0, 1], [0, 1], [3, 1]])
        g = labels(3, 4, 79, np.random.default_rng(14))
        self.assertTrue((g.sum(1) == 3).all())
        mx, obs = ks(x, g, 3)
        direct = np.array(
            [
                [
                    max(abs((v[mask] <= t).mean() - (v[~mask] <= t).mean()) for t in v)
                    for v in x.T
                ]
                for mask in g
            ]
        )
        np.testing.assert_allclose(mx, direct.max(1))
        np.testing.assert_allclose(obs, direct[0])

    def test_kernel_and_mmd(self):
        x = np.random.default_rng(3).normal(size=(39, 3))
        z = standardized(x, x)
        k = np.exp(-((z[:, None] - z) ** 2).sum(-1) / 6)
        np.testing.assert_allclose(kernel(z, z), k)
        expected = k[:20, :20].mean() + k[20:, 20:].mean() - 2 * k[:20, 20:].mean()
        s = compare(x[:20], x[20:], 39, np.random.default_rng(77))[0]
        self.assertAlmostEqual(s[1][0], expected, 11)

    def test_classifier_held_out_and_ties(self):
        np.testing.assert_array_equal(
            rank_scores(np.array([2, 3, 1, 2.0])), [2.5, 4, 1, 2.5]
        )
        a = np.zeros((20, 2))
        b = np.ones((22, 2))
        self.assertEqual(classifier(a, b, 39, np.random.default_rng(5))[0], 1)
        # Modify only the held-out rows. A refit on test data could hide this inversion.
        rng = np.random.default_rng(5)
        a[rng.permutation(20)[10:]] = 1
        b[rng.permutation(22)[11:]] = 0
        self.assertEqual(classifier(a, b, 39, np.random.default_rng(5))[0], 0)

    def test_narrow_range(self):
        a = np.ones((19, 2))
        a[0, 0] = np.nextafter(1.0, 0.0)
        r = review(a, a, ["A", "B"], 1)
        self.assertEqual(sum(r["features"][0]["reference"]), 19)

    def test_constant_and_sparse(self):
        r = review(np.ones((22, 3)), np.ones((27, 3)), list("ABC"), 44)
        self.assertEqual([m["p"] for m in r["methods"]], [1, 1, 1])
        self.assertFalse(r["alarm"])
        self.assertNotIn("ks", r["slices"][1])

    def test_multiplicity_and_threshold(self):
        np.testing.assert_allclose(holm([0.04, 0.02, 0.005]), [0.04, 0.04, 0.015])
        for seed in range(10):
            a, b = sample("bean", "weak", 64, np.random.default_rng(seed))
            r = review(a, b, dataset("bean")[0], seed, reps=199)
            for m in r["methods"]:
                self.assertEqual(m["p"] <= 0.05, m["stat"] > m["critical"])
                self.assertGreaterEqual(m["p"], 0.005)
            self.assertEqual(r["alarm"], min(m["p"] for m in r["methods"]) <= 0.05 / 3)

    def test_splits_and_perturbation(self):
        for name in DATA:
            _, x, cut, sd, _digest = dataset(name)
            self.assertEqual(x.shape, (2, 350, 7))
            self.assertEqual(len(np.unique(x.reshape(-1, 7), axis=0)), 700)
            a, b = sample(name, "null", 128, np.random.default_rng(42))
            self.assertEqual(len(np.unique(np.vstack((a, b)), axis=0)), 256)
            _, c = sample(name, "shuffle", 128, np.random.default_rng(42))
            np.testing.assert_array_equal(np.sort(b, axis=0), np.sort(c, axis=0))
            _, d = sample(name, "local", 128, np.random.default_rng(42))
            np.testing.assert_allclose((d - b)[:, 5], sd * (b[:, 0] <= cut))
