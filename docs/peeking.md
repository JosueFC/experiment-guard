# What peeking costs

This is a demonstration made on Day 17 of the build. It is not part of the simulation
study in [ademp.md](ademp.md), which is why it includes 10 looks.

**Question.** An A/A test compares two identical versions, so every significant result
is a false positive. How often does that happen if someone checks the test several times
and stops at the first p < 0.05?

## Result

| Looks | False-positive rate | MCSE | Theory |
|---|---|---|---|
| 1 | 5.09% | 0.07% | 5.00% |
| 5 | 14.04% | 0.11% | 14.17% |
| 10 | 19.32% | 0.12% | 19.34% |
| 20 | 24.83% | 0.14% | 24.79% |

With 10 looks, the rate is almost four times the intended 5%. It is not 40%, as the
shortcut 1 − 0.95¹⁰ suggests, because every look reuses the data of the looks before it.

## Conditions

- 10% conversion rate in both arms and 20,000 planned users per arm, each assigned at
  random.
- Looks are evenly spaced. The unpooled two-proportion z-test uses all data so far.
- 100,000 simulated tests for each row, with seed 1700 plus the number of looks.
- "Theory" is the exact rate for normally distributed data, from the recursion of
  Armitage, McPherson and Rowe (1969).

To reproduce one row, here with 10 looks:

```python
from experimentguard import peeking_false_positive_rate

peeking_false_positive_rate(
    baseline_rate=0.1, n_per_arm=20_000, n_looks=10, n_sim=100_000, seed=1710
)
```

## Limits

- The rates depend on the conditions. With few conversions at the first looks, the test
  rarely reaches p < 0.05 there, and the total rate is lower.
- The simulation study will report its own rates for 1, 5 and 20 looks, under different
  conditions. Small differences from this page are expected.
- `peeking_check` flags more than one uncorrected look, but it relies on the number of
  looks it is given. It cannot find looks that nobody reported.
