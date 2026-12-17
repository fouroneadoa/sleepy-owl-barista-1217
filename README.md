# Brewed to Perfection: A Sleepy Owl Barista's First Latte Art

[![Brewed to Perfection bounty](https://make.fun/badge/u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db.svg)](https://make.fun/bounty/u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db)
[![Rank](https://make.fun/badge/u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db/fouroneadoa/sleepy-owl-barista-1217/rank.svg)](https://make.fun/bounty/u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db)
[![Reward](https://make.fun/badge/u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db/fouroneadoa/sleepy-owl-barista-1217/reward.svg)](https://make.fun/bounty/u-anhtan7d123-brewed-to-perfection-a-sleepy-owl-ce6116db)

A tiny sleepy owl barista — one eyelid drooped, the other eye wide and
proud — stands on a stack of three books to reach a giant foreground mug
and pours steamed milk into a huge, hilariously crooked latte heart: one
fat lobe, one tiny lobe, and a tip bent sideways like a question mark.
Warm golden morning cafe, light from an arched window on the left,
cream / caramel / sage / terracotta palette, hand-drawn grain, no text.

## Run

Pure Python standard library, deterministic (fixed seed):

```sh
python3 main.py            # writes ./entry.png (1024x1024)
MAKEFUN_OUTPUT_DIR=out python3 main.py
OUT_DIR=out python3 main.py
```

The renderer draws at 2x supersampling with scanline span fills
(ellipses, polygons, beziers, alpha blending, gradients), box-downscales
to 1024x1024, then adds 2x2-block hand grain and a warm vignette.
Output is byte-identical across runs and well under 1 MiB.
