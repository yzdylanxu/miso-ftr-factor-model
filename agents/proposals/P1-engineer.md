# P1-engineer: Congestion-area fair value (the network split by corridor owner)

## Three-sentence summary
Congestion in MISO is concentrated in a few hundred active constraints per month, and their identities churn, but the owner areas they sit in (WAUE, OTP, ALTW, NSP, MEC, ...) are much steadier. For each path we split its pre-auction "network fair value" (exposure to each constraint times that constraint's trailing average shadow price) into a handful of owner-area pieces and ask whether the auction mis-prices some areas more than others. The probe shows that squeezing constraints into area factors with a single loading loses about 40% of the reconstruction correlation, so the areas are used as an exact accounting split of fair value rather than as a compressed factor model.

## The model
Plain words: label every constraint by the owner area written in its branch name, for example "(LN/WAUE/WAUE)" gives WAUE; if the name has no such tag, use the node-prefix region of the nodes with the largest |B| for that constraint. Fix 12 areas using 2020 shadow-price mass only; everything else is OTHER. For delivery month m, path i's contribution from area a is the sum, over constraints k in a, of its exposure e_ik = B[k,sink] - B[k,source] (from the ridge B for m) times the constraint's window-mean shadow price mubar_k (class-specific hours). Each month regress realized profit per MWh on the area contributions across paths (weighted by awarded MW).

    f_ia = sum_{k in a} e_ik * mubar_k ,   f_i = sum_a f_ia   (spreadsheet: SUMIF by area over B x prices)
    G_i = c + sum_a b_a * f_ia + noise     (one regression per month; b_a = 1 would mean fair pricing of area a in this sense, b_a < 0 means over-paying)

## Where the network enters
Directly: e_ik comes from B, mubar_k is the constraint's own trailing price, and the area label comes from the constraint's name. Without B and constraint identity there is nothing to split. The area contribution f_ia is a path's "exposure x recent price" to a recognizable corridor, which a desk can read off.

## Pre-registered test (fixed now)
- Hypothesis: the auction's over-dispersion of congestion value (profit falls as trailing fair value rises) is not uniform; area-specific slopes forecast profit better than one common slope.
- Setup: 12 areas fixed from 2020 data. For each delivery month m from 2022-01 to 2024-12 (36 months), estimate the area slopes b_a on months 2021-01 through m-2 only (expanding, pooled by month averages, slopes missing for an area treated as 0), predict G for month m paths, record MW-weighted MSE.
- Metric: monthly MSE(single-slope model) minus MSE(area-slope model); mean with Newey-West (3 lags) t-stat; share of months the area model wins.
- Benchmarks: (A) one slope on total f_i (no split); (B) same 12-way split by the path's sink node-prefix region (non-network labels). Both are fit the same expanding way.
- Pass, all required: mean gain over A > 0 with NW t >= 2.0; area model wins in at least 60% of months; gain over A is larger than gain of B over A; sign of the gain positive in both 2022-23 and 2024. Failure means a single slope or geography without constraints is as good; reported plainly.
- Reported regardless: mean slope per area with NW t, average MW-weighted profit, reconstruction correlation of the grouped model (labelled reconstruction, not forecast).

## Probe results (2021-2024 only; scratch code in work/agents/scratch/p1-engineer/)
- Concentration (48 months): share of monthly sum |mu| in the top 10 / 20 / 50 constraints averages 46.4% / 62.7% / 82.6% (ranges 30-65 / 46-76 / 69-89). About 365 constraints are active per month (280-499). Source: concentration.csv, conc.log (probe_conc.py).
- Stability: only 37% of a month's top-20 constraints were in the previous month's top-20 (range 10-60%); 25% of a month's |mu| mass (11-43%) comes from IDs not active in the 12-month window at all. Same files.
- Owner tags: parsed for 80.5% of |mu| mass (56-93%); 15 owner areas cover 90% of mass on average; top 5 owners hold 60%. Same files. Unnamed constraints ("UNK") are 19.5% of mass, so a node-prefix fallback is needed (stab.log).
- Areas are steadier than constraints: month-to-month correlation of share vectors is 0.79 for owner areas vs 0.52 for constraints. Source: stability.csv, stab.log (probe_stab.py). Biggest areas shift by year (MPS/DPC in 2021, WAUE 14-16% of mass in 2023-24).
- Compression is lossy (8 months, MW-weighted correlation with realized path congestion, reconstruction): full-B 0.74; 13 owner areas 0.41; 13 node-prefix areas 0.43; 13 single top constraints 0.44. Source: group_recon.csv, group.log (probe_group.py). With K = 12 / 30 / 100 areas (6 months): 0.41 / 0.42 / 0.48 against full 0.72. Source: k_curve.csv, k.log (probe_k.py). So one-loading-per-area is a poor factor model and I do not propose it.
- Pre-auction fair value correlates negatively with profit: mean corr(f_i, G) = -0.19 (range -0.40 to +0.08, 6 months), single-slope b_total averages -0.20. The 12-area regression has R2 = 0.18 (against a single slope not computed here). Source: k_curve.csv. Area slopes are mostly negative but unstable (e.g. WR -0.3 to -3.5, ALTW -1.1 to +1.6); only 6 months, no t-tests. Source: area_slopes.csv.

## Effort estimate
About 5 agent-hours: area labels and 2020-fixed list (1), 48-month contribution tables (1.5), expanding-window forecast and NW tests with both benchmarks (1.5), spreadsheet recipe and write-up (1).

## Risks
- Same information content as P2: the sum of the pieces is the trailing path average, so only the split can add anything. Overlap with P2 buckets should be coordinated by the PI.
- Owner tags are the line owner, not a geographic corridor; the node-prefix fallback splits one company into two labels (OTP and NP_OTP appear separately in the probe). A fixed label mapping must be settled first.
- Areas shift over years (WAUE grows after 2022), so a 2020-fixed list may miss 2023-24 corridors; 25% of congestion mass is on constraints B has never seen.
- Per-area slopes are noisy (6-month probe shows sign flips); expanding estimation may be dominated by a few big areas. Contractual target profit, not cash.
