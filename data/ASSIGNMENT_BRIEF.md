# Take-home assignment: LTV curves for a new market

## Background

Markets A and B are established markets with mature acquisition history. Market C is a newer market with a smaller and less mature user population.

The business needs cumulative Value to Date (VTD) curves for Market C at the following 17 horizons:

`D7, D14, D20, D30, D40, D50, D60, D90, D120, D150, D180, D210, D240, D270, D300, D330, D360`

Curves are required at acquisition-segment level. Segment aliases are consistent across markets: the same alias in two markets represents the same acquisition segment. Not every selected segment is available in every market.

Market C data is provided at user level. Markets A and B are provided as aggregated reference curves. All market and segment names have been anonymised.

## Existing methodology

The current production framework uses an FTD threshold of 500 to determine whether an observed segment/horizon value has sufficient support.

When a segment has enough reliable historical horizons, the production-style approach is:

1. Build the observed cumulative VTD curve from users who have matured to each horizon.
2. Apply a cumulative monotonicity constraint to the reliable historical points.
3. Fit a linear trend when at least four reliable horizon points are available.
4. Use that trend to extrapolate horizons without sufficient historical support, with extrapolated values lower-bounded at zero.
5. Apply a final non-decreasing constraint across the available and extrapolated curve.

The supplied Market A/B curves have already been processed using this framework. You do not need to reconstruct their raw pre-processing values.

## Your task

Recommend a Market C VTD curve through D360 for each of the eight supplied segments.

Your analysis should:

1. Calculate Market C's observed VTD and available FTD count at every horizon. A user may contribute to Dn only when `days_observed >= n`.
2. Assess which Market C segment/horizon observations have sufficient support and which are too immature or too sparse.
3. Evaluate whether the corresponding Market A and/or Market B curves provide useful evidence for unsupported Market C horizons.
4. Decide how to produce each recommended value. Depending on the evidence, this may use Market C history, Market C extrapolation, a mature-market reference, a combination of evidence, or no value.
5. Quantify the effect of extreme VTD values where they materially affect the conclusion. Do not automatically remove an extreme observation without justification.
6. Explain the uncertainty and limitations of the recommendation.

There is no requirement to force all values for every segment. Leaving a value unavailable is acceptable when the available evidence cannot support a defensible estimate, but the reason should be clearly stated.

## Use of AI

We encourage you to use AI tools where they help you work more effectively. We are interested in how you use these tools as part of your analytical process, including how you evaluate and validate their outputs. You remain responsible for the accuracy, reasoning, and conclusions in your submission.

## Expected deliverables

Please provide:

1. A reproducible notebook containing the analysis, checks, visualisations, and reasoning.
2. A concise written summary covering:
   - the recommended approach by segment;
   - the most important risks and assumptions;
3. A record of the AI prompts used during the assignment.

## What we are assessing

We are primarily assessing:

- correct treatment of horizon maturity and sample size;
- analytical judgement under limited data;
- appropriate use of evidence from mature markets;
- clarity, reproducibility, and practical usefulness of the recommendation.

The goal is not to produce the most complicated model. A simple, well-supported and clearly communicated approach is preferable to an unnecessarily complex one.

Please use only the supplied data. No knowledge of the real markets or acquisition channels is required.
