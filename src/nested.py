"""Nested leave-one-subject-out for the tuned Phase 2 models (Q and L), development set only.

Inside each outer fold, a setting is chosen by inner LOSO over that fold's training subjects, never
using the held-out subject. Every fit stops early on one more training subject, never the subject it
is scored on. Scores here are exploratory.

fit(train_idx, stop_idx, setting, seed) returns predict(idx) -> probabilities, one column per class
of the whole condition. A setting's inner score is the mean per-subject balanced accuracy, as for C's
weight; a tie goes to the earlier setting in the declared grid, which is the smaller one.
"""
import numpy as np
from sklearn.metrics import balanced_accuracy_score


def stop_subject(pool, seed, avoid=()):
    """The training subject used for early stopping: fixed by the pool, the seed and what must be
    avoided, never by a score. pool holds at least two subjects."""
    pool = [s for s in sorted(int(p) for p in pool) if s not in avoid]
    return pool[np.random.default_rng(seed + 1000 * pool[0] + len(pool)).integers(len(pool))]


def split_stop(idx, groups, seed, avoid=()):
    """(rows to train on, rows to stop on) from the rows idx."""
    s = stop_subject(np.unique(groups[idx]), seed, avoid)
    return idx[groups[idx] != s], idx[groups[idx] == s]


def inner_scores(fit, y, groups, idx, settings, seed, classes):
    """For each setting, the mean per-subject balanced accuracy by inner LOSO over the rows idx."""
    subs = np.unique(groups[idx])
    out = []
    for setting in settings:
        vals = []
        for h in subs:
            te = idx[groups[idx] == h]
            rest = idx[groups[idx] != h]
            tr, stop = split_stop(rest, groups, seed, avoid=(int(h),))
            if len(np.unique(y[tr])) < 2:
                continue
            pred = classes[fit(tr, stop, setting, seed)(te).argmax(1)]
            vals.append(balanced_accuracy_score(y[te], pred))
        out.append(float(np.mean(vals)))
    return out


def select(fit, y, groups, idx, settings, seed, classes):
    """(chosen setting, its index, every setting's inner score)."""
    scores = inner_scores(fit, y, groups, idx, settings, seed, classes)
    best = int(np.argmax(np.round(scores, 12)))     # argmax takes the first of equal scores
    return settings[best], best, scores


def outer_fold(fit, y, groups, g, settings, seed):
    """One outer fold: select on the training subjects, refit, predict subject g. Returns (rows of g,
    probabilities, chosen index, inner scores)."""
    classes = np.unique(y)
    tr_all = np.flatnonzero(groups != g)
    te = np.flatnonzero(groups == g)
    setting, best, scores = select(fit, y, groups, tr_all, settings, seed, classes)
    tr, stop = split_stop(tr_all, groups, seed)
    return te, fit(tr, stop, setting, seed)(te), best, scores
