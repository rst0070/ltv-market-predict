## Session 1: 2026-12-04T07:14 UTC (dfd3491f)

### Me (2026-12-04T07:14:08)

Read the assignment and understand the data files.
im going to do the assignment, and before doing it, i wanna understand the existing methodology.
how it works. how it can be expressed.

using examples, explain that.
use /show-me stye and write a temporary markdown file here

### Me (2026-12-04T07:14:22)

keep going

### Claude (2026-12-04T07:14:44)

Confirmed exact reproduction: OLS on all reliable points (after cummax), clip ≥0, then cummax. Now one Market C walk-through.

### Claude (2026-12-04T07:15:24)

I wrote the explainer to `tmp/methodology-explained.md`. `tmp/` is gitignored, so it stays out of the repo.

**How the method works, in pseudocode:**

```text
for each horizon n:
  matured = users with days_observed >= n
  ftd[n] = count(matured);  vtd[n] = mean(matured.vtd_dn)
reliable = horizons with ftd >= 500
y = cummax(vtd[reliable])                       # history can't go down
if fewer than 4 reliable points → NA
line = OLS(y ~ day) over ALL reliable points
fill the other horizons with max(0, line(n))
final curve = cummax(history + filled-in horizons)
```

**Check against the supplied curves:** this recipe reproduces Market A/B's extrapolated values exactly. For example, Market A aurora fits as `1.05 + 0.0866×day`. That line gives 24.44 at D270, which is below the D240 value of 25.46, so the final cummax lifts it to 25.46. That matches the supplied number. The fit uses all reliable points, not just the last few.

**What happens when the same method runs on Market C:**
- **Maturity matters.** Aurora's D180 value is 14.23 if you naively average all users, and 30.71 if you only count users who have actually reached D180.
- **Four segments get nothing.** Ember, fjord, grove and harbor have fewer than 500 users in total, so they can never pass the threshold. This is where the Market A/B curves become the real question.
- **One user can flatten a whole curve.** In borealis, a single user at −27,656 turns the D60 average negative (−3.12; it's 6.02 without them). The cummax step hides this by freezing the curve at 4.47, so it ends at only 7.11 by D360, compared with 46.54 for the same segment in Market A. Cobalt has the same problem.
- **The straight line can overshoot.** Aurora's early slope carries it to 74.41 at D360, against 32.24 in Market A.

The file also has a flowchart of the steps, the full baseline output for Market C, and how each of these weak spots lines up with tasks 2–5 in the brief.

### Me (2026-12-04T07:23:27)

in this session, our goal is just focusing on the @tmp/methodology-explained.md to make me understand the method.

now im focusing on the algorithm as pseudocode section.
add explanation about "meaning of ftd", "how cummulative_max calculates", and exact shape of each variables (such as dimensions) especially the input and output

### Claude (2026-12-04T07:24:08)

I rewrote the "Algorithm as pseudocode" section of `tmp/methodology-explained.md` into four parts. The flowchart is still at the end of the section.

- **§2.1 What FTD means:** the files never define the acronym. In acquisition/LTV data it almost always means **First-Time Deposit**, the day a user first pays and becomes an acquired customer. So `ftd_count` at Dn is the number of users who have been active for at least n days since that day. That count is the sample size behind the average, and the "500 threshold" is a minimum sample size. The count can only fall as n grows, so the reliable horizons are always the first k horizons, never scattered ones.
- **§2.2 Shapes:**
  - The input for one segment is a table of `n_users × 18` (days observed plus the 17 VTD columns). For aurora that's 6,227 × 18.
  - `ftd` and `vtd` are vectors of length 17.
  - `reliable`, `x` and `y` have length k, the number of horizons with at least 500 users (0 to 17).
  - `slope` and `intercept` are single numbers.
  - The output is a non-decreasing vector of length 17, or 17 NAs if k < 4. Across all segments that makes a segments × 17 table, the same shape as the 272 Market A/B rows.
- **§2.3 How `cumulative_max` works:** a running maximum, worked through on aurora's real dips at D14 and D150. There's a short table showing why it runs twice: once to clean the history before fitting, and once at the end so the line can't start below the last observed point.
- **§2.4 Full trace on Market C aurora:** every variable's value and length, step by step. It shows how the flattened D180 value of 31.90 jumps to 44.13 at D210 once the fitted line takes over.
