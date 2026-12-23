# Synthetic data and test harness
**Status:** tested (generator 0.6.0), 2026-12-22 · **Legacy:** `tests/smoke_test.py` (stub-based;
do not copy its stubs)
**Related:** [dataset](dataset.md) (time model, joins) · [target factory](target_factory.md) ·
[EDA](eda.md) · [feature checks](feature_checks.md) · [evaluation](evaluation.md) (the acceptance
tests) · [model bundle](model_bundle.md) (the run folder's contract) ·
[environment](environment.md) · [config](config.md) · [tests](../../tests/README.md) (what runs
when, timings) · D-003, D-011, D-014, D-020, D-029, D-041, D-064, D-083, D-100, D-129, D-137,
D-139 · OD-17, OD-26

Read it in three levels: Level 1 gives the essentials, Level 2 how the parts connect, Level 3
every number and rule, in Level 2's order.

## Level 1: Summary
**What it is.** Real data never leaves the bank, so everything outside it runs on synthetic data
with **known ground truth**. The dev-only `synthetic/` package plays the upstream data owner. Every
stage, test, notebook and demo reads its output through real local PySpark, exactly as it will read
real data. The package goes into the bank as code, with the tests, and never as data (D-041).

**What it writes**, deterministic from a seed:
- **The feature mart** (`mart/`): one row per client per month, 166 columns: the client description,
  holdings, balances, flows, logins, 3- and 6-month rollups and trap columns. It holds no targets:
  Target Factory builds them, so that stage is tested too.
- **The holdings table** (`holdings/`): the client key, the month and six 0/1 flags; the target
  source of the examples.
- **The feature-store extract** (`fs_extract/`): a second feature source with its own key names.
- **The oracle** (`oracle/`) and **`truth.json`**: each client's hidden traits, the true chance
  behind every event, the spec and the best AUC any model can reach. Never mapped as a source.

**The book.** A UAE-style retail book in 4 profiles: Private 1%, Priority 4%, Affluent 9% and Mass
86% of clients. Five hidden traits (wealth, activity, digital, credit appetite, cross-border) decide
what each client holds, adopts, uses and drops, and how large its amounts are. Holdings are sticky,
amounts heavy-tailed, and there is seasonality, drift and turnover.

**What it is for.**
- **Traps the framework must catch** (leaks, shifted columns, drift, constants, …) and **controls it
  must leave alone**, close to a check's threshold on the safe side.
- **A ceiling:** a model that beats the oracle's AUC on one of the 12 standard targets by more than
  about two standard errors is leaking (D-100 (e)).

**How it is trusted.** Ten check families compare 1,374 statistics with this spec, without calling
the code that makes the data, and all pass at 100k. `notebooks/review/00_synthetic_data.ipynb` is a
visual tour, with the check tables in an appendix.

**Run it:** `python -m synthetic --preset dev --out data/01_raw/synthetic_dev` writes the 20k-client
dataset (about 72 s); `--preset canonical --out data/01_raw/synthetic_canonical --checks` the shared
100k one (about 400 s, plus the checks). The tests generate the 5k `unit` preset themselves.

## Level 2: How it fits together

### Who the clients are
- **Segments:** 9 subsegments in 4 profiles, ordered by wealth. A profile sets its subsegments'
  mixes (nationality, employment, emirate), turnover and trait spread. Segments never change.
- **Income:** a client's true income is its subsegment's median, times an employment multiplier,
  higher with its wealth trait, with noise. Declared income is the true income where declared, and
  is missing not at random.
- **Hidden traits:** each subsegment has its own trait means, shifted by nationality (expatriates
  are more cross-border) and employment (the retired are wealthier and less digital). They drift
  slowly, so behaviour changes gradually.
- **Turnover:** 0.7% (Private) to 1.1% (Mass) of clients leave each month, at random, and slightly
  more join. The book is in its steady state, so shares, ages and tenure stay flat over the panel.

### Who holds which product, and who picks one up
Every move (adopting, opening, losing, waking up, lapsing) has a monthly chance per client, in two
parts: a **profile intercept**, calibrated so that each profile holds its spec share, sets how many
hold the product; the **client's score**, from traits, age, descriptors, the income threshold and
the calendar, sets who does. What ties the products together:
- **Shared traits make products correlate:** wealthy clients hold deposits, wealth and home loans
  together, credit-hungry ones cards, personal loans and revolving balances.
- **Most client-months see no change**, so events are rare.
- **Half-strict income thresholds:** below a card's or loan's minimum income the odds of adopting
  are a fifth; some clients without a declared income are exempt.
- **History matters:** a client who held a deposit or wealth product before re-adopts at twice the
  odds, so the `never / churned / active` status carries signal.
- **Loans close only at maturity**, so a loan's closing is known in advance and is no useful target.

### How amounts follow the holdings
- **One formula for every amount:** the profile's median multiple of a hidden base (true income for
  flows, a wealth base for balances), times a persistent client effect, monthly noise, the client's
  trait deviations and, for balances, a persistent power-law multiplier.
- **Balances persist, flows vary more**; non-holders and dormant months have exactly 0.
- **The account ties out:** inflow − outflow equals the change in the current/savings balance, with
  card repayments and loan instalments among the outflow.
- **Time effects:** travel and FX rise in July–August, spending in December, school fees fall in
  September, January and April, and bonuses in January–April lift deposit and wealth adoption.
- **Two drifts:** digital wake-ups trend up, and an app relaunch multiplies mobile logins by 1.8.

### What the mart holds
- **Names follow one grammar**, so a name says what the column is: `spend_cc_travel_vol`,
  `casa_bal_0_5_months_avg`, `months_since_last_spend_cc`.
- **Nulls appear only where retail data has them:** missing income, utilisation without a card, a
  rollup whose window reaches before the client joined.
- **Collinear by construction**, as real marts are: rollups of one measure move together, and
  subcategories sum to their total.

### Traps and the oracle
- **Trap columns** exist only to test the framework; their names end in `_trap_<kind>`. **Traps in
  real columns** (age's inverted U, a rare nationality, the login drift) keep their real names, as
  the framework would meet them in real data. Framework code never reads the `_trap_` suffix.
- **Where they sit:** mostly on credit card acquisition, the first run-through's use case, which
  meets every trap-column kind; some on personal-loan opening, one each on the term deposit and the
  card spend, and a few on no product.
- **Controls** make a check that over-fires fail the trap test as surely as one that misses.
- **The oracle prices the truth:** for an observation at month `t` and a target window of `w`
  months, the window probability is the client's true chance of the event, with its state frozen at
  `t`. Its AUC is the ceiling for that target and window. Each leak beats it on the window it was
  built for; the null controls score about 0.5 on every target.
- **For regression**, the oracle gives the true mean and quantiles of next-3-month card spend.

### How a month runs, and where the code is
The generator loops over months, vectorised over clients. It starts 13 months before the panel: 12
burn-in months fill the 6-month histories and settle the book. Each month:
1. Clients leave and join, and the hidden traits take a small random step.
2. Holdings move, and every chance is recorded.
3. Amounts follow: balances, the card, account flows, FX and logins.
4. Rollups, recency and ratios are updated from each client's 6-month history.
5. The month's trap columns are drawn; each client gets a mart row and an oracle row.
6. The look-ahead trap columns are filled once the next 3 months exist; then the month is written.

The code is under `synthetic/src/synthetic/`: `spec/` (the rules as plain data), `mechanisms/` (what
simulates), `truth/` (the oracle and `truth.json`), `checks/` (the families), and at the top
`generate.py` (the loop), `output.py` (writing and reading) and `__main__.py` (the CLI).

### How it is checked
- **The data against this spec:** ten families, one table each: `population`, `holdings`,
  `amount_rules`, `amount_levels`, `seasons`, `mart`, `traps`, `controls`, `oracle`, `extract`. A
  row that must always hold has tolerance 0; a statistical one 4.5 standard errors, so a correct
  generator fails a family about once in a thousand runs.
- **The generator's code:** `tests/test_synthetic_*.py`: the same seed gives the same data, Spark
  recomputes every rollup, stale or misplaced output is refused. The default suite judges the rule
  rows on `unit`; the slow tests regenerate the 100k dataset and judge every row.
- **The framework against the truth:** `tests/test_traps.py` (traps and controls),
  `tests/test_modelling_acceptance.py` (no model beats the oracle), `tests/test_source_mistakes.py`
  (planted join mistakes), `tests/test_run_contract.py` (damaged run folders).
- What runs when, and how long it takes: [tests](../../tests/README.md).

## Level 3: Details
The values live as plain data in `synthetic/src/synthetic/spec/` and are saved in `truth.json`; the
tables here explain them. Another domain or entity is another spec, not new code.

### Requirements and design constraints
1. **An upstream-style feature mart**, one wide table per entity, one row per client per month from
   the client's first month until exit. **No targets**, except one built "upstream" as a trap.
2. **Backward windows of at most 6 months.** The generator assumes no observation window (D-064).
3. **Deterministic from a seed.** A month never depends on later months, except in the declared
   look-ahead trap columns.
4. **One random stream per mechanism** (`STREAMS` in `generate.py`). New columns draw from streams
   appended last, so older columns stay byte-identical at the same seed.
5. **Every mechanism has its term in the oracle**; one it doesn't know about would stop it being the
   ceiling.
6. **Simplicity by measured effect** (D-003): a mechanism stays only if it is worth its code.
7. Libraries: numpy, pandas, pyarrow and scipy (pinned, D-012). Spark only reads what was written.

### Population and client description

#### Segment mix
| Segment | Subsegments (wealthiest first) | Share of clients | Median declared income, employed (AED a month) |
|---|---|---|---|
| Private | Upper / Lower | 0.25 / 0.75% | 150k / 90k |
| Priority | Upper / Lower | 1 / 3% | 60k / 40k |
| PSB (everyone else; a made-up code, no bank's) | UA / A / UM / MM / LM | 4.3 / 4.3 / 20.5 / 61.6 / 4.3% | 30k / 20k / 12k / 6k / 3k |

`segment` has these 3 levels and `subsegment` 9. The four profiles are Private, Priority, Affluent
(UA, A) and Mass (UM, MM, LM). The smallest stratum, 250 clients at 100k, still exercises the
minimum support per stratum (D-050).

#### Mix by profile
Ballpark values, close to public UAE figures without copying any bank's book. ARAB means Arab
nationalities outside the UAE and GCC.

| Profile | Nationality: ASIA / ARAB / WESTERN / UAE / GCC / AFRICA / OTHER | Employment: Employed / Self-employed / Unemployed / Retired / Other | Salary transfer (employed) | Exit / entry a month |
|---|---|---|---|---|
| private | 15 / 8 / 20 / 40 / 12 / 3 / 2 | 25 / 30 / 10 / 20 / 15 | 30% | 0.7 / 0.9% |
| priority | 30 / 12 / 28 / 18 / 6 / 3 / 3 | 55 / 22 / 8 / 7 / 8 | 50% | 0.8 / 1.0% |
| affluent | 50 / 14 / 12 / 14 / 3 / 4 / 3 | 76 / 13 / 4 / 3 / 4 | 65% | 0.9 / 1.1% |
| mass | 74 / 12 / 1.5 / 4 / 0.5 / 7 / 1 | 91 / 5 / 1.5 / 1 / 1.5 | 70% | 1.1 / 1.3% |

- **Exits are random**, so the null targets of leavers (D-029 (c)) carry no signal here, as they
  will on real data. Every profile grows about 0.2% a month, so the mix stays flat.
- **Tenure and age are the turnover's steady state** ([maths §2](#2-persistence-over-time)), so the
  shares of products that build up over tenure stay flat too. The spec's subsegment ages are the
  book's mean ages; the youngest subsegments come out 1–2 years older, since nobody joins before 18.
- `n_clients` is the size 13 months before the panel starts (about 103k at month 1 for 100k).
- **Income is missing** for 2% of Employed, 10% of Self-employed, 80% of Unemployed, 60% of Retired
  and 85% of Other clients, and for 30% more of Private clients.

#### Client description
| Field | How it is made |
|---|---|
| `age` | The age at joining (truncated normal, 18–85) plus the tenure; whole years |
| `relationship_days` | Days since the relationship started; 0 for a new client; at most the residence of a resident |
| `residence_days` | Days since arrival in the country; null for UAE nationals and non-residents. 60% open an account within months of arriving, the rest after about 4 years |
| `nationality_group`, `nationality` | 7 groups; about 60 countries, Zipf within the group, so there are rare levels |
| `income` | Declared monthly income, static; the hidden true income where declared |
| `salary_transfer_flag` | Employed only; the salary credit equals the true income |
| `onboarding_channel` | `branch`, or `digital` for 15 / 30 / 45 / 55% (private → mass) |

**Hidden attributes** (oracle only): the true income; the wealth base (the subsegment's median
income × the client's wealth-trait effect, with no employment multiplier, so a retired Private
client has small flows but large balances); the remitter flag, bonus month, school fees and card
repayment share; and each amount's persistent effects.

#### Income thresholds (half-strict eligibility)
Below a product's minimum income the odds of adopting are a fifth. A client without a declared
income counts as above it if Private, Priority, Retired or Other, and as below it otherwise. A plain
`income >= X` filter therefore drops the exempt clients silently, since Spark treats a comparison
with null as not true: a realistic trap that the eligibility step log must make visible.

### Products and holdings
As few numbers as possible per product (D-064), in `spec/products.py`: the share held per profile,
plus one volume or duration. The rest is derived.

| Product | Minimum income (AED) | Held or active (private / priority / affluent / mass) | Set | Likelier to pick it up |
|---|---|---|---|---|
| Current/savings (`casa`) | — | 99% everywhere | — | — |
| Credit card (`cc`) | 5,000 | 85 / 80 / 65 / 30% | 500 adoptions a month after onboarding (held ≈ 6 years) | Credit appetite, activity, digital trait, salary transfer; less if onboarded digitally |
| E-banking | — | 80 / 90 / 90 / 75% | 120 registrations a month after onboarding | Digital trait, younger, onboarded digitally |
| Term deposit (`td`) | — | 40 / 30 / 15 / 4% | 260 a month (≈ 2.7 years) | Wealth, older, less digital; after a bonus |
| Digital wealth | — | 10 / 20 / 12 / 2% | 400 a month (≈ 10 months) | Digital trait, wealth, younger; after a bonus |
| Traditional wealth | — | 60 / 35 / 10 / 1% | 42 a month (≈ 33 years) | Wealth, older, less digital, Retired; after a bonus |
| Personal loan | 5,000 | 5 / 10 / 20 / 20% | 48-month term | Credit appetite, less wealth, salary transfer, mid-30s; one rare nationality |
| Auto loan | 5,000 | 3 / 8 / 12 / 6% | 60-month term | Credit appetite, wealth, mid-30s |
| Home loan | 15,000 | 15 / 20 / 10 / 2% | 300-month term | Wealth, age around 42; UAE, GCC and Western nationals |
| FX activity | — | 60 / 45 / 30 / 12% | 24-month active spell | Cross-border trait; summer |
| Digital activity | — | 80% of e-banking clients | 36-month spell | Digital trait, younger, onboarded digitally |
| Card activity | — | 85 / 85 / 80 / 75% of card holders | 24-month spell | Activity |
| Current/savings activity | — | 91 / 93 / 94 / 96% | 180-month spell | Activity, salary transfer |
| Revolver (hidden) | — | 10 / 20 / 30 / 45% of card holders | 24-month spell | Credit appetite, less wealth |

- **Volumes include refills:** adoptions that replace the holdings of clients who left the bank.
- **Onboarding wave** (card, e-banking): many new clients take the product in their first 3 months.
- **Never / churned / active** (term deposit, both wealth products): history runs from relationship
  start, so some clients held the product before month 1. Acquisition is one target (0 → 1) for
  both.
- **Bonus trigger:** half of salary-transfer clients get a bonus once a year, in a month of their
  own between January and April; it doubles the odds of adopting a deposit or wealth product for 2
  months.
- **Ballpark sources**, partly dated; the dynamics matter more than the levels:
  [cards](https://thenationalnews.com/business/uae-credit-cards-among-costliest-1.494195), [personal
  loans](https://arabianbusiness.com/gcc/lending-less-407739), [home
  ownership](https://gulfnews.com/business/property/70-of-uae-residents-still-opt-to-rent-rather-than-buy-homes-1.1863459),
  [mobile
  banking](https://expatica.com/ae/finance/banking/mobile-banking-in-the-united-arab-emirates-72232),
  [investment products](https://www.marmoremena.com/uae-asset-management-industry-an-overview/).

**What an event is in the mart** (the oracle prices exactly these, D-029):
- **A 0/1 product is acquired** when its flag is 1 in any month of the window, for a non-holder at
  the observation month. An end-of-window rule misses about 1–10% (lost again).
- **A loan opens** when its count rises in any month of the window. An account maturing in the same
  month hides an opening (about 0.5% of personal loans).
- **A usage chain activates** when its active flag is 1 in any month of the window, for a client
  dormant at the observation month who holds the required product.
- **A loan's closing** is fixed by `maturity_months`: such a target would score AUC 1 from an as-of
  feature, so it is degenerate, not a leak.

### Amounts
Values live in `spec/amounts.py`, formulas in [maths §4–§6](#4-amounts), and each mechanism in the
docstring of its module. All amounts are AED, rounded to 0.01; counts are whole numbers.

#### Levels
Median multiple of the base per profile, in a non-seasonal month. A lower tail index is a heavier
tail; flows inherit a thinner one through their link to the balance.

| Measure | Base | Private | Priority | Affluent | Mass | Tail index |
|---|---|---|---|---|---|---|
| Current/savings balance (monthly average) | wealth | 40 | 4 | 1.5 | 0.5 | 2.0 |
| Inflow | income | 1.5 | 1.3 | 1.15 | 1.05 | through the balance |
| Card spend (before the limit) | income | 0.4 | 0.3 | 0.3 | 0.35 | through the balance |
| Card limit (then a product tier) | income | 3 | 2.5 | 2 | 1.5 | — |
| Term deposit (at least AED 10k) | wealth | 20 | 10 | 6 | 3 | 1.8 |
| Traditional wealth | wealth | 60 | 15 | 8 | 4 | 1.5 |
| Digital wealth | wealth | 10 | 4 | 2 | 1 | 1.5 |
| FX volume | income | 1.0 | 0.6 | 0.4 | 0.3 | through the balance |

- Clients without salary transfer bank their salary elsewhere: account flows × 0.4, balance × 0.6.
- Month-to-month correlation of the log amounts: at least 0.9 for balances, 0.6–0.8 for flows.
- **Segment overlap:** 20–30% of MM clients hold more than the UM median; fewer than 5% of Upper
  Priority clients sit above the Lower Private median.

#### Current/savings account
- **Balance first:** the monthly average balance follows its own path, and any change beyond the
  month's flows is booked as a transfer. So **inflow − outflow equals the change exactly**.
- **Inflow** = salary + transfers + other; **outflow** = remittance + cash + bills + transfers. Card
  repayments and loan instalments leave as transfers; deposit and wealth top-ups stay out.
- **Dormant months:** every flow and count is 0 and the balance stays frozen.

#### Subcategories
A client's shares are its profile's, tilted by its traits; they vary by month and add up to the
total exactly. Only remitters remit, and no UAE or GCC national does. Card travel happens in travel
months only, likelier in July–August.

| Profile | Outflow: remittance / cash / bills / transfers | Card spend: travel / retail / online / dining |
|---|---|---|
| Private | 5 / 3 / 12 / 80 | 45 / 25 / 15 / 15 |
| Priority | 12 / 8 / 20 / 60 | 30 / 32 / 20 / 18 |
| Affluent | 20 / 15 / 25 / 40 | 18 / 40 / 24 / 18 |
| Mass | 30 / 30 / 25 / 15 | 6 / 50 / 24 / 20 |

#### Credit card
- **Limit:** the largest product tier (AED 5k to 500k) at or below the limit multiple × true income,
  for some new cards one tier up or down; redrawn only when the client takes a card again.
- **Transactors** repay last month's balance in full. **Revolvers** (a hidden chain) repay a fixed
  share of it (5–30%), pay 3% interest a month on what they carry, and spend less as the card fills
  up. Interest above 0 therefore reveals a revolver.
- **Utilisation** = month-end balance / limit, null without a card. Spend never exceeds the limit.

#### Loans, term deposit, wealth
Loans are annuities per account (principal 8 / 5 / 60 × true income for personal / auto / home, at 7 /
4 / 5% a year), summed per loan type. A term deposit is drawn at adoption and at each 12-month
rollover. Wealth follows the stock formula × one shared market index, recorded in the truth.

#### FX and logins
- **FX** is an activity of its own; remittances stay in the account's outflow.
- **Logins:** 7 / 10 / 13 / 16 a month (private → mass) for an active user, twice as many if
  onboarded digitally, split into mobile and online. Clients registered but dormant at the start are
  taken to have logged in 30–720 days before.

#### Time effects
| Effect | When | Private | Priority | Affluent | Mass |
|---|---|---|---|---|---|
| Card travel spend × | July–August | 1.6 | 1.5 | 1.4 | 1.15 |
| FX volume × | July–August | 1.4 | 1.3 | 1.25 | 1.1 |
| FX wake-up log-odds + | July, August | 0.5 | 0.4 | 0.3 | 0.1 |
| Current/savings balance × | July–August | 0.90 | 0.92 | 0.94 | 0.98 |
| Card spend other than travel × | December | 1.15 | 1.12 | 1.12 | 1.08 |
| School-fee payers | — | 50% | 50% | 45% | 15% |
| School fees a year (AED) | 40% September, 30% January, 30% April | 120k | 80k | 50k | 12k |

- **Bonuses** are worth 1–2 × income and booked in salary inflow. Ramadan is not modelled.
- **Drift:** digital wake-up odds rise by a factor of 1.2 a year; an app relaunch at panel month 16
  (2026-01) multiplies mobile logins by 1.8, set so that the PSI clears 0.25.

### Feature mart

#### Names
All names are lowercase and come from one grammar (`parse_column` in `mechanisms/mart.py`):
- **Product state:** `{product}_{kind}`, e.g. `cc_flag`, `loan_home_maturity_months`, `casa_bal`.
- **Activity:** `{measure}_{product}[_{subcat}]_{kind}`, kind `vol` or `cnt`, e.g.
  `outflow_casa_remittance_vol`, `login_digital_mobile_cnt`.
- **Rollups:** `{base}_{a}_{b}_months_{agg}`, months back `a` to `b`, the current month (0) included
  (T8); `agg` is `avg`, `sum`, `max`, `min`, `std` (sample) or `nz` (months with a non-zero value).
- **Recency:** `months_since_last_{measure}_{product}[_{subcat}]`, `days_since_last_login_digital`.
- **Ratio:** `{base}_0_2_vs_3_5_months_ratio` (average of months 0–2 over months 3–5).
- **Trap columns:** `…_trap_{kind}` ([trap summary](#trap-summary)); the optional extra columns are
  `extra_{nnnn}_trap_weak` and `extra_{nnnn}_trap_noise`.

#### Columns
166 columns, in this order (`tests/data/synthetic_mart_columns.txt` lists every name):

| Group | Columns |
|---|---|
| Keys and description (14) | `client_id`, `snapshot_month`, `segment`, `subsegment` and the [client description](#client-description) |
| Holdings and states (20) | `<product>_flag`, `_active_flag` and `_status`, `loan_{personal,auto,home}_cnt` and `_maturity_months`, `product_cnt` |
| Current/savings (13) | `casa_bal`; `inflow_casa_vol` and `outflow_casa_vol` with their subcategories and counts |
| Card (11) | `cc_limit`, `cc_bal`, `cc_utilisation_ratio`; `spend_cc_vol`, its count and subcategories; `repayment_cc_vol`, `interest_cc_vol` |
| Loans, deposit, wealth (9) | `loan_*_bal`, `instalment_loan_*_vol`, `td_bal`, `wealth_digital_bal`, `wealth_trad_bal` |
| FX and digital (5) | `fx_vol`, `fx_cnt`, `login_digital_{mobile,online}_cnt`, `days_since_last_login_digital` |
| Rollups (56) | 3- and 6-month averages of 18 measures; 6-month averages of 4 slow balances; 16 other 6-month aggregates |
| Recency (5), ratios (4) | `months_since_last_*`; `*_0_2_vs_3_5_months_ratio` |
| Trap columns (29) | [Trap summary](#trap-summary) |

#### Null rule, history and types
- **Nulls appear only** in: missing income; residence of nationals and non-residents; utilisation
  without a card; months to maturity without an account; recency without an earlier event; ratios
  whose 3–5 average is 0; and the trap columns built with nulls. A null is a true null in pandas,
  parquet and Spark.
- **A rollup whose window reaches before relationship start is null.** Spark's `avg` ignores nulls,
  so a recompute counts the months in the window explicitly. Utilisation's rollups average the
  months with a card. Clients on the books at month 1 have complete windows from the burn-in.
- **Types:** flags `int`; counts `bigint`; amounts `double`; `cc_limit` `decimal(18,2)`, the one
  decimal column; categoricals strings; `snapshot_month` a date (T18).

#### Physical form
Under the output folder:
- `mart/`, `oracle/`: parquet partitioned by `snapshot_month`, tagged with the month's **first**
  day.
- `holdings/`: the same months tagged with their **last** day, so the two sources exercise the
  framework's month conversion (D-129); `client_id` and the six holding flags, copied from the mart.
- `fs_extract/part-0.parquet`: one unpartitioned file.
- `truth.json`, and with `--checks` the check tables, `checks/<family>.parquet`.

`conf/local/environment.yml` maps the logical sources (`retail_mart`, `retail_holdings`,
`retail_fs_extract`) to the canonical dataset, `data/01_raw/synthetic_canonical/`; the example is
`conf/base/environment.example.yml`. The oracle and `truth.json` are never mapped.

### Feature-store extract
A second feature source, joined like any other source (OD-26's leaning); spec in `spec/extract.py`.
- **Keys named unlike the mart's:** `customer_no` is `client_id` as a string, so the framework's id
  cast is exercised; `as_of_date` is the month's last day.
- **Coverage:** 85% of the clients, drawn once per client; a covered client has a row in every one
  of its mart months.
- **Six features without nulls**, each a proxy of one hidden trait at a rank correlation of about
  0.5: `app_sessions_30d` and `preferred_channel` (digital), `bureau_score` (credit),
  `external_assets_band` (wealth), `travel_spend_share` (cross-border), `salary_regularity_score`
  (activity).
- **The look-ahead trap** `holding_cnt_trap_lookahead`: the number of holding flags in the client's
  last panel month, stamped on every month, as when a store's "current" value is written over
  history.

### Merges and mistake tests
The two example configs join the extract after the mart, so every stage runs on a merged model
input. `tests/test_source_mistakes.py` plants one mistake per variant of the clean extract (in the
test, not the generator, D-041); the join rules are in [dataset](dataset.md). What the framework
does:
- **Refused, naming the source:** undeclared key names; repeated rows; weekly rows on the monthly
  spine; a null id; a `YYYY-MM` string period; a column shared with the mart, in either case;
  another id system.
- **Printed only:** the clean extract's matched share (about 85%); periods tagged on the 15th.
- **Accepted by design:** a validation period missing from the extract leaves its columns null
  there.
- **Not caught:** half the ids zero-padded only lower the matched share. The look-ahead column
  passes the join and is Feature Checks' to flag.

### Trap summary
The list is `spec/traps.py`, saved in `truth.json` (`spec.traps`); each column's construction is in
the docstrings of `mechanisms/traps.py` and `controls.py`. Names below leave out the `_trap_<kind>`
ending. The tests' mappings from trap to finding are in `tests/test_traps.py`, so finding names have
one owner and this package stays framework-agnostic (D-064).

**Trap columns:**

| Target | Kind | Column | What it is | Caught by |
|---|---|---|---|---|
| Card | `leak` | `cc_preapproval_score` | Acquisition in the next 3 months plus noise, AUC 0.97 | `too_strong` |
| Card | `leak` | `cc_campaign_response_score` | The same at a fixed AUC of 0.875, just above the oracle: "implausibly strong for this target" | `too_strong` |
| Card | `leak` | `cc_review_score` | U-shaped: acquirers pushed away from the centre; AUC 0.5 in value order | `too_strong`, in best order |
| Card | `upstream_target` | `cc_acquire_next_3_months_flag` | The target built upstream, leavers counted as 0 (T12) | `too_strong` |
| Card | `missing_leak` | `cc_offer_code` | A random code filled for 80% of coming acquirers and 1% of the others | `missingness_leak` |
| Card | `process_leak` | `application_cc_cnt`, `application_cc_status` | An application the month before 80% of openings; 30% of applications are declined | `rare_value_leak` |
| Card | `shifted` | `cc_limit` | Next month's value; null without a next month, as in a real misaligned join | `lagged_signal_drop` |
| Card | `unstable` | `cc_vendor_score` | Signal in even months, noise in odd ones | `concordance_unstable` |
| Card | `redundant` | `relationship_months` | Tenure in months beside tenure in days | `correlated_pair` |
| Card | `honest` | `cc_propensity_score` | This month's oracle score with noise: strong and legitimate | nothing (control) |
| Card spend | `spend_leak` | `cc_spend_review` | 1 for holders whose next-3-month spend exceeds 60,000 | `rare_value_leak` (Cohen's d) |
| Personal loan | `process_leak`, `shifted` | `application_loan_personal_cnt`, `loan_personal_bal` | The card kinds' loan twins | not tested: no loan config |
| Term deposit | `missing_leak` | `td_offer_rate` | Blanked for half the converters, so its null share is outside EDA's null-share range | `missingness_leak`; never on the card config |
| Any | `null_control` | `insurance_premium_vol`, `branch_visit_cnt`, `preferred_language`, `marketing_consent_flag` | Independent of everything | nothing (control) |
| Any | `near_constant`, `all_null` | `paper_statement_flag`, `legacy_risk_grade` | 99.9% zeros; all null | the same-named findings |
| Any | `constant` | `booking_country`, `statement_cycle_days` | One string; one number | `constant` |
| Any | `low_fill` | `loyalty_points_bal`, `complaint_category` | Filled for 1% of clients; for 0.3% of rows | `high_missing` |
| Any | `high_cardinality` | `referral_branch_code` | 300 levels without signal | `high_cardinality` |
| Any | `drift_window` | `support_wait_min` | Level × 1.6 from 2025-06, inside the example window; 30% null, never 0 | `psi_window_large`, `nulls_may_be_zeros` |
| Any | `drift_moderate` | `contact_channel` | Shares shift from 2025-06; a new level from 2026-03 | `psi_window`, `psi_latest`, `new_levels` |
| Any | `one_value` | `statement_format` | One value on 98% of rows, just short of near-constant | nothing (control) |
| Any | `lookahead` | `holding_cnt` (in the extract) | The last panel month's holdings on every month | `client_constant` |

**Traps in real columns:**

| Target | Trap | Column | What it is | Caught by |
|---|---|---|---|---|
| Card | Simpson's reversal | logins, `onboarding_channel` | Logins rank card uptake upwards within each channel and downwards pooled | EDA view |
| Card | Null income | `income` | [The threshold](#income-thresholds-half-strict-eligibility) | the eligibility step log |
| Card | Onboarding wave | `relationship_days` | Most adoption in the first 3 months | EDA view |
| Card | Eligibility-defining | card amounts, `cc_active_flag` | 0 for every non-holder | `constant` |
| Card | Decimal | `cc_limit` | Python objects in pandas unless cast | read as numeric |
| Personal loan | Rare level | `nationality` = Ghana | A high rate on 0.35% of clients | not tested: no loan config |
| Personal loan | Inverted U | `age` | Peak in the mid-30s, rank correlation about 0 | a unit test on a built column |
| Personal loan | Hidden openings, eligibility-defining | `loan_personal_maturity_months` | Predictive under a "count at the end" rule; all null for first loans | not tested: no loan config |
| Any | Drift | login columns | [The app relaunch](#time-effects) | `psi_latest_large`, on the column or a rollup |
| Any | Collinearity | rollups, `<product>_status` and `_flag` | Identities and shared windows | `associated_pair` |

**Natural controls**, real columns close to a threshold (target: card acquisition). Many trap
columns are controls for other findings too.

| Kind | Columns | Why it is close | Must raise | Must not raise |
|---|---|---|---|---|
| `static_attribute` | `emirate`, `employment_status`, `salary_transfer_flag` | Fixed within a client, almost no signal | — | `client_constant` |
| `dominant_level` | `segment`, the card travel rollups | One dominant value beside a real minority | — | `rare_value_leak` |
| `shared_null_set` | six-month averages of `casa_bal`, `inflow_casa_vol` | Null for new clients, who take the card more | `nulls_informative` | `missingness_leak` |
| `recency_null_zero` | `months_since_last_spend_cc` | About 91% null, never 0 | `nulls_may_be_zeros` | `high_missing` |
| `recency_with_zeros` | `months_since_last_fx` | About 79% null, with zeros among the values | — | `nulls_may_be_zeros`, `high_missing` |
| `weak_nulls` | `residence_days`, `income` | Nulls with a cause but almost no signal | — | `nulls_informative`, `missingness_leak` |

**Off by default:**
- `--dirty` (`unit` size only): duplicate client-months, a month of null logins, income × 12 from
  one month on, a few balance typos × 1,000. The defects are recorded in `truth.json`.
- `--extra-columns N`: 10% weak columns, the rest noise, for scale tests.

**Not planted, on purpose**, and unit-tested on built cells instead: a value whose order flips when
lagged (under a 3-month target the windows at `t−1` and `t` share two months, so the window would
flip too) and a rare value with few events (seed-fragile either way).

### Ground truth and oracle
- **Oracle file**, on the mart's keys: the hidden traits `z_*`; every event's chance that month
  (`p_*`); each product's score without intercept (`score_*`) and each chain's `lapse_*`; the loan
  slots' months to maturity; the hidden attributes; and the regression oracle. Row `t` holds the
  chance of the move **into** month `t`, which month `t`'s features already show: never join it to
  an observation at `t`.
- **Window probability** (`window_probability`, D-029): keyed to the observation month, so no
  consumer shifts rows. It is `1 − ∏(1 − p̃_s)` over `s = t+1 … t+w`, where `p̃_s` is the chance
  with the client's state frozen at `t`, on the realised trait path.
  - It does not multiply the recorded chances: that conditions on the outcome and understates the
    ceiling (card acquisition about 0.77 instead of 0.84 at `w` = 3).
  - It is null where the target is: not eligible at `t`, the client leaves before `t+w`, or the
    window runs past the panel.
  - It stays the ceiling although it knows the realised traits, because traits and exits get no
    feedback from holdings.
- **Regression oracle** (D-050): the true mean and 10 / 50 / 90% quantiles of next-3-month card
  spend per card holder, from 200 simulated forward paths, conditioned on the client staying. It
  takes more than half the generation time, kept because regression is the second task type (D-020).
- **`truth.json`** holds what can't be recomputed from the tables: the generator, numpy, scipy,
  pandas and pyarrow versions, the seed and sizes, the spec, the calibration, the market index, one
  entry per column (type and kind), the oracle's metrics per target, and the dirty defects.

**A leak need not win on every window.** Card acquisition at `w` = 3 (one month): the strong leak
0.967 and the moderate one 0.877 against the oracle's 0.842; the moderate one only ties at `w` = 1
and falls below at `w` = 6. The process leaks and shifted columns win at `w` = 1 only (personal
loan: 0.899 and 0.945 against 0.766).

#### Standard targets
Oracle AUC with all months pooled, and sizing, on the canonical dataset (100k clients, seed 0):

| Target | Event in the window | Eligible at `t` | Oracle AUC, `w` = 1 / 3 / 6 | Positive rows a month (`w` = 3) | Events in 6 months |
|---|---|---|---|---|---|
| `cc_acquire` | flag 1 in any month | flag 0 | 0.867 / 0.846 / 0.833 | ≈ 1,900 | ≈ 4,700 |
| `td_acquire` | as above | as above | 0.747 / 0.745 / 0.743 | ≈ 830 | ≈ 1,700 |
| `wealth_digital_acquire` | as above | as above | 0.795 / 0.793 / 0.791 | ≈ 1,250 | ≈ 2,600 |
| `wealth_trad_acquire` | as above | as above | 0.885 / 0.882 / 0.881 | ≈ 130 | ≈ 280 |
| `ebanking_acquire` | as above | as above | 0.951 / 0.926 / 0.900 | ≈ 900 | ≈ 3,200 |
| `loan_personal_open` | the count rises | everyone | 0.766 / 0.766 / 0.768 | ≈ 2,100 | ≈ 4,400 |
| `loan_auto_open` | as above | everyone | 0.718 / 0.716 / 0.714 | ≈ 510 | ≈ 1,000 |
| `loan_home_open` | as above | everyone | 0.830 / 0.828 / 0.828 | ≈ 140 | ≈ 290 |
| `fx_activate` | active flag 1 in any month | dormant | 0.744 / 0.743 / 0.740 | ≈ 1,740 | ≈ 3,500 |
| `digital_activate` | as above | registered, dormant | 0.826 / 0.795 / 0.799 | ≈ 5,140 | ≈ 15,900 |
| `cc_activate` | as above | card holder, dormant card | 0.771 / 0.712 / 0.703 | ≈ 3,440 | ≈ 10,900 |
| `casa_reactivate` | as above | dormant account | 0.717 / 0.700 / 0.693 | ≈ 1,450 | ≈ 3,900 |

The regression target is `spend_cc_next_3_months`: the sum of `spend_cc_vol` over the next 3 months,
for card holders at `t`. A target below 200 expected events in 6 months is flagged `low_confidence`:
none at 100k; at 50k `wealth_trad_acquire` and `loan_home_open` would be (about 140 each).

**Known limitations:**
- **The oracle under-predicts slightly**, since it ignores two rare paths: losing and re-adopting a
  required product inside the window, and an opening hidden by a maturity when a client's 4 loan
  slots are full. Boosting on every mart column on top of the oracle never beat it.
- **The statistical check rows are sized for 100k.** On the `dev` dataset 4 of the 1,374 rows fail,
  all statistical: the digital share's rise over the panel, the fewest auto- and home-loan openings
  in 6 months, and one comparison of login levels. Every rule row passes there.
- **Per-segment oracle AUCs are reported, not judged below 100k:** a small segment's can dip below
  0.5 by chance.
- **Dirty defects don't reach the rollups**, whereas a real upstream mart would roll up its own bad
  values.

### Framework tests assert against the ground truth
The tests compare with the spec and the oracle, never with stored values, so the same tests run
inside the bank without a dataset (D-041).

**The trap acceptance test** (`tests/test_traps.py`, D-064, D-137) runs EDA and Feature Checks for
the card and term-deposit examples on the `dev` preset; at 5k clients a null control is too noisy to
judge.
- **`truth.json`'s trap list is the acceptance list.** Each row, by kind and target, must be caught
  by its findings (`TRAP_FINDINGS`), stay clear of the ones it must not raise (`CONTROL_FINDINGS`),
  or be listed with a reason (`NOT_CHECKS`: the EDA views, the loan rows, the spend leak, the
  off-by-default kinds). An unmapped row fails the test, so a new trap cannot slip past it.
- **A control passes only if it was measured:** its columns were read and the forbidden finding's
  measure was computed.
- **Assertions read the window's statistics**: single periods hold too few events.
- **The look-ahead column** is asserted on `client_constant` only: its strength sits at
  `too_strong`'s threshold and would flap.
- **False positives:** null controls stay below a concordance of 0.55 and unflagged, and no
  legitimate card column raises `too_strong`, `missingness_leak` or `lagged_signal_drop`
  (`NEVER_ON_LEGITIMATE`). The number of legitimate features held is not bounded: static attributes
  or a drifting rollup are a person's to keep.
- **Bins:** every numeric candidate has at least min(distinct values, `eda.bins // 2`) bins, and no
  bin but a single value holds more than 5% of its rows (T25).

**The modelling acceptance tests** (`tests/test_modelling_acceptance.py`): no model beats the
oracle, one trained on a kept leak does, and the scores sit at the true level; the four checks are
in [evaluation](evaluation.md#how-it-is-checked). The regression variant is checked on the `unit`
preset: predicted to observed within 15% of 1 on test, and an r2 above 0 on test and validation, so
better than any constant.

### The run folder's contract
The contract itself is [the model bundle's](model_bundle.md#the-run-folders-contract).
`tests/test_run_contract.py` checks it on the run the suite writes:
- the folder opens as one run across its pieces, the per-run ledger and the `analysis/` copy
  included, and holds every key and column that `tests/test_stored_formats.py` pins;
- a copy damaged in 14 ways (a file deleted, a version changed, a key removed, a JSON truncated, …)
  is refused each time, the error naming the damage;
- a folder holding another run's bundle is refused, and no file `register` copies names a run.

No run folder is stored in the repo until 1.0, since 0.x promises no older format (D-007). From
1.0's first run in the bank, one frozen folder per format version joins the tests, and every later
version must load it and reproduce its scores (D-139 (f)).

### Code map
`synthetic/` is an editable package of its own (D-041), never part of `core_modelling`. Under
`synthetic/src/synthetic/`:
- **Top level:** `generate.py` (the month loop: `run_months`, `advance_simulation`), `output.py`
  (writes month by month, reads back, refuses stale data), `__main__.py` (the CLI).
- **`spec/`**, rules and numbers without logic: `presets.py` (population, presets), `products.py`,
  `amounts.py` (levels, seasons), `traps.py`, `extract.py`.
- **`mechanisms/`**, what simulates:
  - `clients.py` (clients, income, hidden traits), `holdings.py` (every product's chance, the
    calibration, the moves: `step_holdings`), `seasons.py` (calendar effects);
  - `amounts.py` (the month's amounts: `step_amounts`) with `accounts.py`, `cards.py`, `logins.py`
    and `variation.py` (the random parts);
  - `mart.py` (names, rollups, recency, ratios, written types), `traps.py` (trap columns, dirty
    data), `controls.py` (the monthly controls), `extract.py` (the feature-store extract).
- **`truth/`:** `oracle.py` (standard targets, window probability), `regression.py` (the simulated
  card spend), `truth_file.py` (`truth.json`).
- **`checks/`:** one module per family; `suite.py` runs them, `table.py` builds rows and tolerances,
  `events.py` reads events from the mart independently, `switches.py` checks the off-by-default
  data. The checks call only two generator functions, both under test themselves: `parse_column` and
  `window_probability`.

### Interface
Python, for tests and notebooks:
- `synthetic.generate`: `generate_mart` (mart, oracle and truth in memory, small presets),
  `generate_extract` (the extract of a clean panel).
- `synthetic.output`: `write_mart` (a dataset to disk, month by month), `read_output` (a table, some
  columns or a client sample), `load_truth`.
- `synthetic.truth.oracle`: `STANDARD_TARGETS`, `realised_target`, `window_probability`,
  `oracle_metrics`.
- `synthetic.checks.suite`: `run_checks`, `write_checks`, `read_checks`, `CHECK_FAMILIES`.
- `synthetic.mechanisms.traps`: `trap_summary`.

```bash
python -m synthetic --preset canonical --seed 0 --out data/01_raw/synthetic_canonical --checks
#   --n-clients 50000 (half the memory) · --n-months · --dirty · --extra-columns N
```
- The output folder must be new or empty.
- `--checks` runs each family in a process of its own, since one needs several GB, and exits with
  status 1 if a row fails. It is refused with `--dirty`: the families hold on clean data only.

**Budgets** and presets, measured on the 8 GB Mac; a slow test enforces the canonical budget:

| Preset | Clients × months | Budget | Measured | Use |
|---|---|---|---|---|
| `unit` | 5k × 24 | 20 s | 16–19 s | The tests, generated in the test run, inside the bank too |
| `dev` | 20k × 24 | — | 72 s, 1.2 GB peak | Daily work; the acceptance tests generate their own |
| `canonical` | 100k × 24 | 10 min, 3 GB peak | 400 s, 2.5 GB peak | Notebooks and demos, outside the bank only; the slow tests generate their own |

**When to regenerate.** `load_truth` refuses a dataset written by another generator version or
another numpy or scipy minor version, since the seed-to-data mapping depends on them. So **a numpy
or scipy pin change, or a new `synthetic.__version__` (raised whenever the output changes), means
regenerating both datasets**: about 72 s for `dev` and 400 s for `canonical`, plus the checks.

### The maths
Notation: client `i`, month `t`, subsegment `s`, profile `p`, product `k`, hidden trait `d`; `σ(x)`
is the logistic function.

#### 1. Hidden traits
`z_i ~ N(μ_s + shift(nationality_group, employment), Σ_p)`: a mean per subsegment, scales and
correlations (within [0, 0.2]) per profile.

#### 2. Persistence over time
```
z_i,t = m_i + ρ (z_i,t−1 − m_i) + sqrt(1 − ρ²) · L_p ε_i,t,   ε ~ N(0, I),   L_p = chol(Σ_p),   ρ = 0.95
```
`m_i` is the client's mean from §1, and `Δz = z − m` the deviation the amounts use. In a book
growing at entry − exit, tenure is exponential at the entry rate `e` (mean `1 / e`). Clients join
younger than the book's mean age by that mean tenure, so age and tenure are jointly stationary.

#### 3. Holdings and accounts
```
logit p_i,k,t = α_k,p + score_i,k,t + log(2) · churned_i,k
score_i,k,t   = Σ_d β_k,d · z_i,d,t + age_k(age_i,t) + effects_k(descriptors_i)
                + log(0.2) · below_threshold_k(i) + time_k,p(t) + log(2) · after_bonus_i,k,t
```
- **0/1 products:** a non-holder adopts with `p`; a holder leaves with a constant chance derived
  from the spec's volume and holders.
- **Loans:** accounts close at their term, then at most one opens with `p`.
- **Usage:** a dormant client wakes with `p`; an active one lapses with
  `σ(logit(1 / mean active months) − 0.5 · (score − mean score))`.
- **Onboarding wave:** for 3 months the constant chance that reaches the client's steady-state
  share.
- **Calibration:** `α` is solved per product and profile so that the starting book, drawn in closed
  form from each client's tenure, holds the spec's share. Calendar terms are left out, so the shares
  wobble slightly with the season.

#### 4. Amounts
```
N_i,k,t = λ_k · Δz_i,d(k),t + η_i,k + ν_i,k,t,    η ~ N(0, e_k²) once,   ν AR(1)
stock   = m_k,p · base_i · adj_i · ramp_i,t · season_k,p(t) · market_t · exp(N_i,k,t − c_k,p) · W_i,k
flow    = m_k,p · income_i · adj_i · season_k,p(t) · exp(N_i,k,t + φ · D_i,t − c_k,p)
```
`W ~ Pareto(1, a_k)` is drawn once per client, so the tail is a true power law and balances don't
jump. `D` is the log of the current/savings balance's random part. The offset `c` makes the random
part's median exactly 1 (`scipy.stats.exponnorm`), so the levels table can be read and checked
directly.

#### 5. Counts, subcategories, card balance
```
count  = active · (1 + Poisson(μ_k · exp(0.3 Δz_activity) · G)),   G ~ Gamma(2, 1/2)
shares ~ Dirichlet(50 · tilted base shares);   the total is the sum of the rounded sub-amounts
card   M_t = carried_t + 0.03 · carried_t + spend_t,   carried_t = revolver · (1 − k_i) · M_t−1
loan   instalment = P r / (1 − (1 + r)^−n)
```

#### 6. Seasonality and drift
[Time effects](#time-effects) are multiplicative on amounts and additive on log-odds; the drift's
parameters are `seasons.drift` in the spec.

## Open questions
None.

### Deferred
- **A survival-coded coverage trap:** an extract covering only the clients alive at extract time, so
  that its nulls encode future exits, the commonest look-ahead of a real feature store. The
  extract's coverage is drawn independently today.
- **An interaction-only feature**, strong only together with another.
