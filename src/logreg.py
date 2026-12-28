"""L2-regularised logistic regression in plain Python (no packages), with standardisation.
Small enough to export as JSON and run in the browser in a few lines of JavaScript."""
import math


class LogReg:
    def __init__(self, l2=1.0, epochs=300, lr=0.5):
        self.l2, self.epochs, self.lr = l2, epochs, lr

    def fit(self, X, y, names):
        n, d = len(X), len(names)
        self.names = list(names)
        self.mean = [sum(r[j] for r in X) / n for j in range(d)]
        self.sd = [max(1e-9, math.sqrt(sum((r[j] - self.mean[j]) ** 2 for r in X) / n)) for j in range(d)]
        Z = [[(r[j] - self.mean[j]) / self.sd[j] for j in range(d)] for r in X]
        w, b = [0.0] * d, 0.0
        p0 = min(max(sum(y) / n, 1e-6), 1 - 1e-6)
        b = math.log(p0 / (1 - p0))
        for _ in range(self.epochs):  # full-batch gradient descent (convex; converges for standardised inputs)
            gw, gb = [0.0] * d, 0.0
            for z, t in zip(Z, y):
                e = _sig(b + sum(wj * zj for wj, zj in zip(w, z))) - t
                gb += e
                for j in range(d):
                    gw[j] += e * z[j]
            b -= self.lr * gb / n
            w = [wj - self.lr * (g / n + self.l2 * wj / n) for wj, g in zip(w, gw)]
        self.w, self.b = w, b
        return self

    def predict(self, x):
        return _sig(self.b + sum(wj * (xj - m) / s for wj, xj, m, s in zip(self.w, x, self.mean, self.sd)))

    def to_json(self):
        return {"names": self.names, "mean": self.mean, "sd": self.sd, "w": self.w, "b": self.b}


def _sig(z):
    return 1 / (1 + math.exp(-z)) if z > -30 else 1e-13


def auc(p, y):
    pairs = sorted(zip(p, y))
    pos = sum(y)
    neg = len(y) - pos
    rank_sum, i = 0.0, 0
    while i < len(pairs):  # average ranks for ties
        j = i
        while j < len(pairs) and pairs[j][0] == pairs[i][0]:
            j += 1
        r = (i + j + 1) / 2
        rank_sum += r * sum(t for _, t in pairs[i:j])
        i = j
    return (rank_sum - pos * (pos + 1) / 2) / (pos * neg) if pos and neg else float("nan")


def log_loss(p, y):
    return -sum(t * math.log(max(q, 1e-12)) + (1 - t) * math.log(max(1 - q, 1e-12)) for q, t in zip(p, y)) / len(y)
