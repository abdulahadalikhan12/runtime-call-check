# runtime-call-check

Compares a [Graphify](https://github.com/Graphify-Labs/graphify) code graph with calls that really happen.

It runs a short driver script, records every function call inside one Python package, builds Graphify's graph of that package, then asks Graphify's `affected` walk about each function that was called. The question is simple: if this function changes, does the answer include the functions that were on the stack when it ran?

The recorded calls are the ground truth, so nothing is labelled by hand and no model or API key is used.

## Run

Needs Python 3.12 (the version I tested).

```sh
pip install -r requirements.txt
python runtime_check.py examples/shop examples/drive_shop.py
python runtime_check.py path/to/site-packages/packaging examples/drive_packaging.py --all
pytest
```

## Measured on graphifyy 0.9.132, 23 Dec 2026

| Package | Functions on the stack that `affected` lists | Direct links with no route in the graph |
|---|---|---|
| `examples/shop` (invented, written to include hard cases) | 68 of 88 (77.3%) | 7 of 46 |
| `packaging` 26.4 (public library) | 521 of 835 (62.4%) | 50 of 206 |

In `packaging`, the 50 missing links are:

- 31 operator or built-in calls. `a < b` runs `BoundaryVersion.__lt__`, but `affected "BoundaryVersion.__lt__"` finds nothing.
- 7 property reads. `filter_by_ranges` reads `parsed.is_prerelease`, but is not listed for `is_prerelease`.
- 12 other calls, mostly methods on loop variables and untyped values.

One missing link hides everything above it, which is why 50 links account for 314 missed dependencies.

In the invented shop, import aliases, re-exports, overrides, `super()`, `self` properties and callbacks passed as arguments were all found. The gaps were `functools.partial`, calling an instance, a property on a new instance, a dispatch table, a decorator registry and a callable parameter.

## Limits

- Static analysis can't know every type, so some of these gaps are expected. This shows where a recorded run would add links. It is not a list of bugs.
- It measures missed links only. It says nothing about extra or wrong links.
- It sees only the code the driver runs. A different driver gives different numbers.
- Walks go 50 levels deep. The CLI default is 2, so everyday answers list less.
- Wrapper functions inside decorators are not counted as callers. Counting them would make the result look worse.
- One Python version, two packages. This is not a benchmark.

Written by Ahad Ali Khan with AI assistance. Independent work. Not affiliated with or endorsed by Graphify Labs. The shop is synthetic.
