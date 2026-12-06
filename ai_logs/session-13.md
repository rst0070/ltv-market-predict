## Session 13: 2026-12-05T11:14 UTC (8a0156c5)

### Me (2026-12-05T11:14:54)

<command-message>wonbin:pr-comment</command-message>
<command-name>/wonbin:pr-comment</command-name>
<command-args>https://github.com/rst0070/ltv-market-predict/pull/16 follow the spec link in the PR description to check the spec.
directly post the comments to the PR</command-args>

### Claude (2026-12-05T11:15:03)

HEAD matches. Loading the review skill and fetching the spec.

### Claude (2026-12-05T11:15:33)

Meanwhile I'll load show-me and save the diff for anchoring.

### Claude (2026-12-05T11:15:48)

All new files are fully in-diff; stubs.py lines 42–55 are anchorable. Waiting for the two reviewers.

### Claude (2026-12-05T11:15:51)

Both reviewers (Standards and Spec) are still running. When they finish, I'll check each finding's line against the PR diff and post everything as one review on PR #16.

### Claude (2026-12-05T11:16:17)

The Spec reviewer has finished. The Standards reviewer is still running.

### Claude (2026-12-05T11:17:15)

I posted the review on PR #16 as one comment-only review: 7 inline comments plus a review body. It does not approve or request changes. https://github.com/rst0070/ltv-market-predict/pull/16#pullrequestreview-6202635425

The tests pass. The spec's QA command prints aurora truth `[10.2, 13.13, 13.97, 13.97]`, which matches the spec. AC-1 to AC-4 each have a test that checks what the AC says.

**Spec (against issue #15, 4 findings)**
- `base.py:52`: two different configurations can get the same name. Fill names are joined without quoting, so a fill named `'p, b=q'` gives the same name as two fills `p` and `q`. The name becomes the fixture id. I suggested a one-click fix that quotes each part with `!r`.
- `base.py:49-50`: nothing checks the spec's rule that a fill name is non-blank. I suggested a check in `__init__`.
- `base.py:74`: a negative seed raises a plain `ValueError` when the fixture is built, even with `Plateau`, which never uses the rng. Marked needs-human.
- In the review body (no single line): the PR adds 219 lines against the spec's "Budget: 200 lines". The gate passed because it counts only lines outside tests (104), and the spec doesn't say tests are excluded. Marked needs-human.

**Standards (5 findings, all judgement calls, no broken documented rules)**
- `base.py:37`: `SegmentFill.name` is never checked, while `Strategy` checks its name when the class is defined. Should the check be per class or per instance? Marked needs-human.
- `base.py:63-69`: `parts` means two different things in the same class. Suggested renames.
- `plateau.py:9`: the list of `vtd` columns is built again here. Suggested moving it into `horizons.py`.
- `test_scenario_contract.py:17`: `g` names a segment but reads like "generator". Suggested a rename.
- In the review body: the spec isn't in `docs/specs/`, and the spec doesn't say which PR should add it. Marked needs-human.

Four of the comments mention `@rst0070`. You are the PR author, so those questions are for you.

The Standards reviewer also reported that `per_segment` only calls the `Scenario` constructor ("possible Middle Man"). I didn't post that one, because the spec defines `per_segment` as returning a `Scenario`.

### Me (2026-12-05T11:21:15)

questions about the reviews you mentioned me:
1. what is the meaning of "seed" here?
2. does it mean how to force per-scenario naming? explain the option A - how it works

### Claude (2026-12-05T11:21:35)

## 1. What `seed` means

`seed` is the integer you pass to `per_segment(fills, seed)`. Every random draw a fill makes starts from it. Each segment gets its own random generator, built from the seed plus a hash of the segment name:

```python
# base.py:74
np.random.default_rng([self._seed, zlib.crc32(segment.encode())])
```

```text
per_segment(fills, seed=0)
  segment_aurora   → rng(0, crc32("segment_aurora"))   → aurora's fill
  segment_borealis → rng(0, crc32("borealis"))         → borealis's fill
```

- The same seed always gives the same draws, so a fixture can be rebuilt exactly.
- A different seed gives different draws. That is why the seed is part of `scenario.name`, so `seed=0` and `seed=1` become different fixtures.
- Each segment's draws depend only on the seed and its own name, never on another segment's fill.

Today nothing uses the rng: `Plateau` is deterministic and ignores it. The spec put `seed` in the contract now so that later random generators (such as `donor` sampling users) don't have to change `per_segment`.

The negative-seed comment exists because numpy rejects negative seeds. `per_segment(..., seed=-1)` builds without error and then fails when the fixture is built. That happens even with `Plateau`, which never uses the rng. The question is whether to reject a negative seed right away in `per_segment`.

## 2. Option A on `base.py:37`

That comment isn't about how the scenario name is formatted. It's about who guarantees that each fill's `name` is non-blank, since those names make up the scenario name.

Option A copies what `Strategy` does (`strategy.py:55-63`). Python calls `__init_subclass__` the moment a subclass is defined, so the check runs at import time, before anyone creates an instance:

```python
class SegmentFill(ABC):
    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        name = getattr(cls, "name", None)          # reads the CLASS attribute
        if not (isinstance(name, str) and name.strip()):
            raise TypeError(f"{cls.__qualname__} must set a non-empty str 'name'")

class Plateau(SegmentFill):
    name = "plateau"        # ✅ passes at import

class Oops(SegmentFill):
    pass                    # ❌ TypeError at import, before any test runs
```

**My comment on the PR was wrong about Option A.** It said fills with parameters could build their name in a `@property`. They can't under this check. At class level, `cls.name` is a `property` object, not a `str`, so the check rejects the class. With Option A, every fill's name has to be a fixed string. A future `RefShape(min_users=30)` couldn't put `30` in its name. That breaks the spec's "`name`… encoding the fill's parameters", and in turn the rule that "different configurations give different names". `ConstantFill` in `tests/stubs.py` would also fail, because it sets `name` in `__init__`.

So Option B fits the spec better. B checks each fill's name when `per_segment` builds the scenario, and allows the name to be set per instance:

```text
per_segment(fills, seed)
  for each fill: name must be a non-blank str  → else TypeError
  build scenario.name from the fill names
```

The trade-off: a fill with a blank name is caught when a scenario is built, not at import. That is still before any fixture or score exists.

Should I post a reply on the `base.py:37` thread that corrects the Option A description and recommends B?

### Me (2026-12-05T11:23:07)

1. okay then, for negavtive seed, reject it when the scenario is built.
2. okay go with option A

for this decisions, comment that i confirmed

### Claude (2026-12-05T11:23:30)

I posted both decisions as replies on their review threads, each marked as confirmed by you.

1. **Negative seed:** a negative seed is now rejected when the scenario is built (Option A), with the `if seed < 0: raise ValueError(...)` check in `Scenario.__init__`. https://github.com/rst0070/ltv-market-predict/pull/16#discussion_r4810702454
2. **Fill name:** `SegmentFill` checks `name` when a subclass is defined, the same way `Strategy` does (Option A). https://github.com/rst0070/ltv-market-predict/pull/16#discussion_r4810702637

The second reply also corrects my original comment, which wrongly said a fill could build its name in a `@property`. It also lists what Option A means in practice:
- **`ConstantFill` needs a change:** the stub in `tests/stubs.py` sets `name` in `__init__`, so it will fail the new check.
- **Parameterized fills lose a rule:** a fill like a future `RefShape(min_users=30)` can't put its parameters in its name. That breaks the spec's rule that "different configurations give different names". I said this should be settled in the spec for the first such generator.
- **The `base.py:49-50` comment is no longer needed:** with the class-level check in place, the per-instance check suggested there isn't needed.

If parameterized fills come soon, that rule will need another answer, such as building the name from the class name plus its parameters inside `per_segment`. That's where Option B would have been simpler.
