#!/usr/bin/env python3
"""Check the balanced tree against the chain, exhaustively.

The colour resolution was changed from a walk over the shapes to a
balanced tree of pairwise selects. Both implement "the highest-numbered
shape that hit wins, and 0 if none hit", but the claim has to be
checked rather than assumed -- a tree that picks the wrong shape would
silently draw the wrong picture.

The first version of the tree was wrong: a leaf that did not hit still
carried its colour, so when no shape hit at all the tree returned the
leftmost leaf's colour instead of the background. The fix is that a
leaf which does not hit carries colour 0.

This checks the fixed tree against the chain over every combination of
hits and colours, for the shape counts the design uses.
"""
import itertools


def chain(hits, colours):
    """The original: walk the shapes, each later hit overriding."""
    acc = 0
    for i, h in enumerate(hits):
        if h:
            acc = colours[i]
    return acc


def tree(hits, colours, leaf_count):
    """The new: a balanced tree of pairwise selects.

    A leaf that does not hit carries colour 0, so the plain select is
    right: the select chooses by the hit flag, and a leaf that never
    hit only supplies its colour when nothing hit at all -- and then
    the answer has to be the background, which is 0.
    """
    red_hit = list(hits) + [0] * (leaf_count - len(hits))
    red_col = ([c if h else 0 for h, c in zip(hits, colours)]
                + [0] * (leaf_count - len(colours)))
    lvl_hit = [red_hit]
    lvl_col = [red_col]
    while len(lvl_hit[0]) > 1:
        h = lvl_hit[0]
        c = lvl_col[0]
        nh, nc = [], []
        for i in range(0, len(h), 2):
            if i + 1 < len(h):
                nh.append(h[i + 1] if h[i + 1] else h[i])
                nc.append(c[i + 1] if h[i + 1] else c[i])
            else:
                nh.append(h[i])
                nc.append(c[i])
        lvl_hit.insert(0, nh)
        lvl_col.insert(0, nc)
    return lvl_col[0][0]


for N, LEAF in ((3, 4), (5, 8), (6, 8)):
    bad = 0
    total = 0
    for bits in itertools.product([0, 1], repeat=N):
        for colours in itertools.product(range(4), repeat=N):
            hits = list(bits)
            a = chain(hits, list(colours))
            b = tree(hits, list(colours), LEAF)
            total += 1
            if a != b:
                bad += 1
                if bad <= 3:
                    print("  MISMATCH hits=%s colours=%s chain=%d tree=%d"
                          % (hits, colours, a, b))
    print("  %d shapes, %d leaves: %d combinations, %d mismatches"
          % (N, LEAF, total, bad))

# The shape count the design uses: 48 shapes, padded to 64 leaves.
import random
random.seed(7)
bad = 0
for _ in range(200000):
    hits = [random.randint(0, 1) for _ in range(48)]
    colours = [random.randint(0, 7) for _ in range(48)]
    if chain(hits, colours) != tree(hits, colours, 64):
        bad += 1
print("  48 shapes, 64 leaves: 200000 random patterns, %d mismatches" % bad)
