# Match the model to the work

Choose a model and how long it should think based on the work you need done. Use the tools and subscriptions you have. To choose a workflow, see [WORKFLOWS.md](WORKFLOWS.md).

## What each role needs

### Captain

Act as the persistent repository coordinator and run separate planning sessions. Own the outcome: decide what needs doing, in what order, and how we'll know it's finished. Think through the hard parts, hand separable builds to Executors, and answer for the quality of what they produce. A solo session with no workers that plans or works a hard problem uses this row too. Because a Captain runs continuously and steers downstream work, it prioritizes low hallucination, steering reliability, and sustainable unrationed quota. For a persistent per-repository fleet in Orca, [`repo-captain`](skills/repo-captain/SKILL.md) runs the Captain and its workers.

### Executor (hard)

Implement bounded complex, ambiguous, multi-file, or high-stakes builds — including held changes, heavy file rewrites, multi-PR stacks, and quality-bounce or `request changes` rework — guarded by plans, reviews, and tests. Top coding quality decides this row; cost sets each model's best-value effort.

### Executor (routine)

Implement well-scoped, low-stakes builds with automated checks, plus mechanical rebases and CI-only amendments on routine pull requests. Speed, token efficiency, and unrationed quota matter more than the last few points of ceiling.

### Design/taste

Produce or assess an interface that looks good and is easy to use. People's preferences decide this role, so rankings of what people preferred help choose a model. More thinking time does not automatically produce a better design.

### Writing

Draft or edit prose that people will read, such as documentation, posts, and messages. Readers judge it by preference and natural voice, as with design.

## Model recommendations

**Last reviewed: 2026-12-18** (benchmark data read 2026-12-13)

![Recommendations reviewed 2026-12-18 for Executor (hard) and 2026-12-13 for the other roles. For Captain, Gemini 4 Neon (gemini-4-neon) at high, then Claude Opus 5.5 (claude-opus-5-5) at high by judgment, then GPT-6.3 Astra (gpt-6.3-astra) at xhigh by judgment. For Executor (hard), Claude Opus 5.5 (claude-opus-5-5) at high by judgment, then Gemini 4 Neon (gemini-4-neon) at high, then GPT-6.3 Astra (gpt-6.3-astra) at xhigh by judgment. For Executor (routine), GPT-6.2 Sol (gpt-6.2-sol) at high, then Gemini 4 Neon (gemini-4-neon) at high, then Claude Opus 5.5 (claude-opus-5-5) at high by judgment. For Design/taste, Claude Fable 5.2 (claude-fable-5-2) at medium, then GPT-6.3 Astra (gpt-6.3-astra) at xhigh (marked with an asterisk; pick kept unchanged while the method now sets Astra's best-value effort to medium), then Gemini 4 Neon (gemini-4-neon) at high by judgment. For Writing, Gemini 4 Neon (gemini-4-neon) at high by judgment, then Claude Fable 5.2 (claude-fable-5-2) at medium, then GPT-6.3 Astra (gpt-6.3-astra) at xhigh by judgment.](docs/assets/routing-table.svg)

Each row names one model from each of three providers, best first, with its effort setting, so take the first one you can run. The same picks, with model ids for tools and agents, are in [`recommendations.csv`](docs/routing/recommendations.csv), and the figure is drawn from that file.

A pick marked \* departs from the current method output. Eight marks reflect my judgment from the December 13 and 18 reviews: Captain #2 (Claude Opus 5.5 at high), Captain #3 (GPT-6.3 Astra at xhigh), Executor (hard) #1 (Claude Opus 5.5 at high), Executor (hard) #3 (GPT-6.3 Astra at xhigh), Executor (routine) #3 (Claude Opus 5.5 at high), Design/taste #3 (Gemini 4 Neon at high), Writing #1 (Gemini 4 Neon at high), and Writing #3 (GPT-6.3 Astra at xhigh); the role notes explain what would change my mind. One additional mark — Design/taste #2 (GPT-6.3 Astra at xhigh) — keeps the existing pick unchanged after adding Sonnet 5.5 to the base chart shifted Astra's best-value effort from xhigh to medium, pending a separate routing review.

Claude plans that include Fable let it use up to half of the weekly limit, which the other Claude models share, according to Claude's [help center](https://support.claude.com/en/articles/15424964-claude-fable-models-on-your-plan). When that half runs out on Design/taste or Writing, use `claude-opus-5-5` at high in Fable's place (`Opus 5.5` is already Anthropic's unrationed pick on Captain, Executor (hard), and Executor (routine)).

The recommendations cover four providers: Anthropic, OpenAI, Google, and xAI. The suites also test models from other companies, such as DeepSeek, Qwen, and Mistral, and their results stay in `results.csv`, but this page charts and recommends only these four.

Grok 4.7 ranks fourth in Captain, Executor (hard), Executor (routine), and Design/taste, so it has no slot in those rows. In the base, GPT-6.2 Sol at high scores higher than Grok at any effort for a fraction of the cost (`53.2` at `0.29×` vs. `41.3` at `2.19×`). On Writing, Grok 4.7 ranks third by method (`48.1`), carried by The Slop Index (`72.2`) despite sitting last on Arena Creative Writing (`1421`) and base quality (`41.3`), where maintainer judgment selects GPT-6.3 Astra at xhigh \* instead.

If you only need a model for the task in front of you, stop here; the rest of this page covers the benchmark charts, evidence tables, and [update method](#how-i-update-the-table).

### What each model gains as you raise its effort

![One chart of combined quality against relative cost per task for nine models from four providers, each drawn as a line joining its efforts from lowest to highest. On data read 2026-12-13 across the three active base suites, Gemini 4 Neon at high scores 60.5 at 1.67 times the cost of a typical charted setting, Gemini 4 Carbon at high scores 58.8 at 2.40 times, and Opus 5.5 at xhigh scores 56.8 at 2.10 times. Fable 5.2 at medium scores 54.0 at 1.42 times, GPT-6.3 Astra at medium scores 53.6 at 0.49 times, and GPT-6.2 Sol at high scores 53.2 at 0.29 times a typical setting's cost. Gemini 4 Hydrogen at high scores 52.8 at 0.95 times, Sonnet 5.5 at xhigh scores 49.4 at 1.27 times, and Grok 4.7 at medium scores 41.3 at 2.19 times on two of three suites. Gemini 4 Carbon's line doubles back because its low effort costs more than its medium. A ring in the line's own color marks each model's best-value effort.](docs/assets/routing-base.svg)

The chart puts three active full-coverage benchmark suites (`FrontierCode`, `AA Index without coding`, and `CursorBench`) on one scale, so every model shares the same axes. Color names the provider, a dash tells one provider's models apart, and each marker's shape names the effort, as the key above the chart shows. The chart covers coding and general work, and it shows the current models from the four providers, whether or not I can run them today.

A soft ring in the line's own color marks each model's best-value effort, the last step up that costs at most 20% more per point of quality. [The rules](#the-rules) define it.

### Where the frontier sits among the top models

![One chart of combined quality against relative cost for the 15 highest-scoring current models that at least two of the three active base suites scored, on the same scale as the chart above. On data read 2026-12-13, the frontier runs from Muse Ember 1.1 from low through xhigh and GPT-6.1 Terra at xhigh, through GPT-6.2 Sol from medium to max, to GPT-6.3 Astra at high, xhigh, and max. GPT-6.2 Sol and GPT-6.3 Astra own the practical coding frontier, and GPT-6.3 Astra at max scores 62.5 at 2.46 times typical cost, above Fable 5.2 at max at 62.1 for 5.8 times less cost. Gemini 4 Neon, Gemini 4 Carbon, Fable 5.2, Opus 5.5, and Sonnet 5.5 sit below the frontier. The routed models have colored lines, and the other models have gray dotted lines. Outlined markers identify frontier settings, and bold names identify models with at least one.](docs/assets/routing-frontier.svg)

This chart widens the view beyond the four providers to every maker the suites score, so a cheaper or stronger model elsewhere shows up. A setting is on the [Pareto Frontier](GLOSSARY.md#pareto-frontier) when it scores higher than every cheaper setting among the models shown. It shows the 15 highest-scoring models that at least two active base suites scored, and leaves out releases a newer one in the same family replaces. Near-free models far below these, such as GPT-6 Luna at low, would otherwise join the frontier at its cheap end.

### Why these models

[How I update the table](#how-i-update-the-table) explains the method. The base table shows each charted model at its best-value effort across the three active base suites, in the 20% price order. Relative cost is a multiple of a typical charted setting's cost, and fewer suites means a less certain position.

| Model | Best value | FrontierCode | AA Index without coding | CursorBench | Combined quality | Relative cost | Suites |
|---|---|---|---|---|---|---|---|
| GPT-6.2 Sol | high | 39.7 | 57.3 | 53.0 | 53.2 | 0.29 | 3 of 3 |
| GPT-6.3 Astra | medium | 35.3 | 59.3 | 56.5 | 53.6 | 0.49 | 3 of 3 |
| Gemini 4 Neon | high | 46.2 | 62.6 | 63.7 | 60.5 | 1.67 | 3 of 3 |
| Gemini 4 Hydrogen | high | 38.2 | 53.2 | 57.3 | 52.8 | 0.95 | 3 of 3 |
| Gemini 4 Carbon | high | 42.6 | 63.2 | 61.5 | 58.8 | 2.40 | 3 of 3 |
| Opus 5.5 | xhigh | 44.7 | 59.9 | 56.7 | 56.8 | 2.10 | 3 of 3 |
| Fable 5.2 | medium | 38.8 | 59.6 | 54.2 | 54.0 | 1.42 | 3 of 3 |
| Sonnet 5.5 | xhigh | 36.5 | 51.8 | 49.9 | 49.4 | 1.27 | 3 of 3 |
| Grok 4.7 | medium | 26.1 | not listed | 42.5 | 41.3 | 2.19 | 2 of 3 |

FrontierCode 2.0 and CursorBench 4.1 now score GPT-6.3 Astra across all five efforts, giving every major routed model 3-of-3 coverage across the three active base suites. Moving archived VulcanBench v4 (missing GPT-6.3 Astra, Carbon, and Hydrogen, while live v5 holds only 3 unpriced max-only rows) and sparse Vals Index v2.3 (11 single-effort current-model entries) out of the base removes the uneven coverage that previously inflated Carbon over Neon and Fable 5.2 medium over Opus 5.5 xhigh.

#### Captain

Captain scores unrationed current models at their best-value effort on an equal-weight z-score composite (`50 + 10 × mean(z)`) of three inputs: Base combined quality, AA-Briefcase v1.1 (long multi-step knowledge work), and AA Omniscience Non-Hallucination (factual reliability on unanswerable questions), matched strictly on `(suite, model, effort)`. Rationed models (`Fable 5.2`) are excluded because persistent wake loops burn through a 50% shared weekly cap.

| Model | Effort | Base | AA-Briefcase | AA Omniscience Non-Hallucination | Inputs | Score |
|---|---|---|---|---|---|---|
| Gemini 4 Neon | high | 60.5 | 1632 | 86.1 | 3 of 3 | 58.5 |
| Gemini 4 Carbon | high | 58.8 | 1611 | 88.6 | 3 of 3 | 57.2 |
| Opus 5.5 | xhigh | 56.8 | 1753 | 35.0 | 3 of 3 | 53.3 |
| Gemini 4 Hydrogen | high | 52.8 | 1494 | 91.3 | 3 of 3 | 50.1 |
| Sonnet 5.5 | xhigh | 49.4 | 1731 | 38.3 | 3 of 3 | 48.7 |
| GPT-6.3 Astra | medium | 53.6 | 1489 | 50.0 | 3 of 3 | 44.7 |
| GPT-6.2 Sol | high | 53.2 | 1535 | 40.0 | 3 of 3 | 44.6 |
| Grok 4.7 | medium | 41.3 | not listed | not listed | 1 of 3 | 28.7 |

With Sonnet 5.5 in the base, the method orders the three providers as Gemini 4 Neon at high (`58.5`), Opus 5.5 at xhigh (`53.3`), then GPT-6.3 Astra at medium (`44.7`) — previously Neon (`56.4`), Astra at xhigh (`52.9`), then Opus at xhigh (`52.3`). Gemini 4 Neon wins first place by method on its balance of Base quality (`60.5`), Briefcase (`1632`), and non-hallucination (`86.1%`), and keeps the slot untouched. The December 13 picks keep Claude Opus 5.5 at high in second and GPT-6.3 Astra at xhigh in third:

- **Claude Opus 5.5 runs at high instead of xhigh \*.** The method now ranks Opus second on its own at `xhigh`, while the December 13 review moved it from third to second and stepped it down to `high`. Always-on Captain wake loops spend most turns checking state, reading diffs, and routing rather than solving 30-minute coding problems. Per Anthropic's guidance and last-30-days `r/ClaudeCode` and Hacker News reports, `xhigh` overthinks short turns and burns weekly limits roughly 1.8× faster than `high`. I'd reverse back to `xhigh` if Claude raises Opus limits or latency drops so `xhigh` no longer slows or caps wake turns, or drop Opus below Astra if Astra's reversal condition below is met.
- **GPT-6.3 Astra stays at xhigh in third \*.** In the December 13 review, Astra moved from second to third at `xhigh`, where it scores `41.8%` on AA Omniscience Non-Hallucination (half of Neon's `86.1%`), OpenAI's December 11 system card warns that higher persistence pushes past action-blocking warnings, and practitioner reports flag steering drift and unstated-invariant breaks when scope is loose — the exact failure modes a persistent Captain must avoid. With Sonnet 5.5 added to the base, the method now places Astra third at `medium` (`50.0%` non-hallucination, `1489` Briefcase), while the kept pick remains `xhigh` pending a separate routing review. I'd reverse the placement if OpenAI ships an update that closes the non-hallucination gap or eliminates steering drift in real Captain sessions.

Revisit when a new release moves the Captain composite, when OpenAI ships an Astra steering/non-hallucination update, or when a suite measures plan quality and downstream merge success with the same Executor.

#### Executor (hard)

Executor (hard) takes each provider's highest-quality current model at its best-value effort (allowing rationed models), ordered by combined quality with cheaper cost breaking ties. With Sonnet 5.5 in the base, the method orders the three picks as Gemini 4 Neon at high (`60.5`, `1.67×`), Claude Opus 5.5 at xhigh (`56.8`, `2.10×`), then GPT-6.3 Astra at medium (`53.6`, `0.49×`) — previously Astra at xhigh (`60.2`, `1.23×`), Neon at high (`59.9`, `1.56×`), then Opus at xhigh (`55.9`, `1.96×`). The December 18 picks keep Claude Opus 5.5 at high in first, Gemini 4 Neon at high in second, and GPT-6.3 Astra at xhigh in third:

- **Claude Opus 5.5 high takes first instead of the method's xhigh \*.** In day-to-day use I prefer Opus as my default for hard builds, even though at high it scores 9.1 points below Astra at xhigh (`51.7` at `1.16×` vs. `60.8` at `1.31×`, for about 11% less cost per task) and 8.8 points below Neon at high (`60.5` at `1.67×`). I'd reverse the move to first if real hard-build sessions favor Astra or Neon as the default, or if a newer release does better than Opus 5.5 in day-to-day hard builds. Running it at high instead of the method's `xhigh` is my judgment too. I'd go back to `xhigh` if Opus 5.5 at high fails hard builds that `xhigh` passes.
- **GPT-6.3 Astra stays at xhigh in third \*.** Astra at `xhigh` (`60.8`, `1.31×`) still scores highest among the routed settings in this row, so I switch to it by hand when a task calls for it instead of starting every hard build there. With Sonnet 5.5 added to the base, the method's best-value effort for Astra shifted to `medium` (`53.6`, `0.49×`), placing it third by method while the kept pick remains `xhigh` pending a separate routing review. I'd move it back to first if real hard-build sessions show it working better than Opus 5.5 as the default.

The benchmark evidence favors Opus 5.5 at `xhigh`. On the three active full-coverage base suites, unrationed Opus 5.5 at xhigh (`56.8`) beats rationed Fable 5.2 at medium (`54.0`) across FrontierCode (`44.7` vs. `38.8`), AA Index without coding (`59.9` vs. `59.6`), and CursorBench (`56.7` vs. `54.2`). Keeping the global 20% step-price cut point also puts Opus 5.5 at `xhigh` (`+5.1` points from `high` at `15.6%` per point), which matches Anthropic's guidance and practitioner reports that `xhigh` pays off on long-horizon complex builds.

This row now goes the other way and runs Opus 5.5 at high \*, as Captain and Executor (routine) do. That gives up those 5.1 points and leaves Opus 2.3 points below Fable 5.2 at medium (`51.7` vs. `54.0`). High costs about 45% less per task than `xhigh` (`1.16×` vs. `2.10×`), and the reports cited under Captain say `xhigh` burns weekly limits roughly 1.8× faster. Bounded plans, tests, and review gates neutralize Astra's loose-scope steering drift on hard builds.

Revisit when AA Coding Agent Index adds Opus 5.5 and Neon at their routed efforts, when a new Anthropic release at its best-value effort beats Opus 5.5 at `xhigh`, the method's Anthropic pick for this row, or if real hard-build sessions show Opus 5.5, Neon, or Astra regressing.

#### Executor (routine)

Executor (routine) takes each provider's best-value unrationed current model in the 20% price order, then orders providers by the same 20% price rule. Rationed models (`Fable 5.2`) are excluded so routine work does not exhaust capped quotas. The method orders the three picks as GPT-6.2 Sol at high (`53.2` at `0.29×`, 4.5× cheaper than Astra xhigh and 1.7× cheaper than Astra medium), Gemini 4 Neon at high (`60.5` at `1.67×`), then Claude Opus 5.5 at xhigh (`56.8` at `2.10×`). Sol and Neon follow the method; I step Opus 5.5 down one effort:

- **Claude Opus 5.5 runs at high instead of xhigh \*.** Routine leaves are well-scoped and guarded by automated checks; running `xhigh` overthinks straightforward changes and burns ~1.8× more weekly allowance for gains routine tasks rarely need. I'd reverse to `xhigh` if Opus 5.5 at high fails routine builds that `xhigh` passes, or if `xhigh` latency and quota burn stop mattering.

Revisit when a cheaper or stronger unrationed routine model enters the base (or if Google's Hydrogen closes the 20%-value gap on Neon).

#### Design/taste

Four sources score this row, weighted equally, and each provider's best-scoring model takes its slot. Each source is standardized over the current models it lists, where 50 is their average and 10 points is one standard deviation, and a model's score is the mean of its source scores. That mean isn't rescaled, so its spread can be narrower than 10 points per standard deviation.

Design Arena scores GPT-6.3 Astra (`1388` Elo), placing OpenAI's flagship second by method. Arena WebDev carries forward the November 24 snapshot because Cloudflare blocked the December 10, 11, and 13 reads without bypassing anti-bot checks. Frontier Design uses its November 25 snapshot (5,454 votes from 50 designers).

| Model | Arena WebDev | Design Arena | 21st.dev Design System Bench | Frontier Design | Score |
|---|---|---|---|---|---|
| Fable 5.2 | 1822 | 1375 | 85.2 | 1718 | 61.2 |
| GPT-6.3 Astra | not listed | 1388 | not listed | not listed | 59.8 |
| Opus 5.5 | 1820 | 1453 | 73.7 | 1693 | 59.6 |
| Gemini 4 Carbon | 1769 | 1309 | 82.9 | 1343 | 49.9 |
| GPT-6.2 Sol | 1755 | 1296 | not listed | 1596 | 49.8 |
| Gemini 4 Neon | 1765 | 1318 | not listed | 1447 | 48.8 |
| Sonnet 5.5 | not listed | 1300 | 68.5 | 1666 | 47.0 |
| Gemini 4 Hydrogen | 1701 | 1279 | not listed | 1303 | 40.3 |
| Grok 4.7 | 1639 | 1271 | 72.7 | 1242 | 37.4 |

The method orders the three picks as Fable 5.2 at medium (`61.2`), GPT-6.3 Astra at medium (`59.8`), then Gemini 4 Carbon at high (`49.9`). WebDev tested Fable at xhigh and Design Arena tested Astra at max, so raise effort when a design calls for more.

- **GPT-6.3 Astra remains at xhigh \* while the method now sets its best-value effort to medium.** Adding Sonnet 5.5 to the base chart shifted Astra's base best-value effort from `xhigh` to `medium`, so keeping the December 13 pick (`xhigh`) requires a mark in `recommendations.csv` pending a separate routing review.
- **Gemini 4 Neon high keeps Google's slot over Gemini 4 Carbon high \*.** The method picks Carbon at `49.9` to Neon's `48.8`, a 1.1-point gap created solely by 21st.dev Design System Bench (which has not tested Neon). Neon leads Carbon on Design Arena (`1318` vs. `1309`), leads by `+104` Elo on Frontier Design (`1447` vs. `1343`), costs 30% less (`1.67×` vs. `2.40×`), and performs better in my UX sessions. I'd reverse to Carbon if 21st.dev Design System Bench adds Neon and Carbon still leads by a meaningful margin, or if UX sessions stop bearing out Neon.

Revisit when Arena WebDev, Frontier Design, or 21st.dev Design System Bench scores GPT-6.3 Astra, when Design System Bench lists Neon, or when a fresh Arena WebDev read materially changes the scores.

#### Writing

Two sources score this row, weighted equally: Arena Creative Writing (carried forward from the November 24 snapshot because Cloudflare blocked the December 10, 11, and 13 reads) and [The Slop Index](https://theslopindex.com/leaderboard), which replaces Epoch-flagged LLM-judged Lechmazur Writing. The Slop Index evaluates 112 everyday prose scenarios (`email`, `social`, `essay`, `slack`), blending 40% live blind human arena votes (3,778 votes) with 60% mechanical anti-slop axes compared against pre-AI writing. Disclosure: Slashy operates The Slop Index and lists its own `Prose` (`echo`) model on the site; `Prose` is excluded from our imported table.

| Model | Arena Creative Writing | The Slop Index | Score |
|---|---|---|---|
| Fable 5.2 | 1525 | 65.7 | 58.2 |
| Gemini 4 Neon | 1504 | 70.6 | 58.0 |
| Gemini 4 Carbon | 1518 | 63.0 | 56.0 |
| Gemini 4 Hydrogen | 1492 | 57.6 | 50.0 |
| Grok 4.7 | 1421 | 72.2 | 48.1 |
| Opus 5.5 | 1518 | 46.0 | 47.5 |
| GPT-6.2 Sol | 1436 | 48.6 | 38.3 |
| Sonnet 5.5 | not listed | 46.5 | 37.8 |

The method puts Fable 5.2 (`58.2`) and Gemini 4 Neon (`58.0`) in a 0.2-point tie at the top, followed by Grok 4.7 (`48.1`) and GPT-6.2 Sol (`38.3`). Neither board has scored GPT-6.3 Astra yet. I make two judgment calls:

- **Gemini 4 Neon high moves from second to first \*.** Neon trails Fable 5.2 by 0.2 composite points while leading it by nearly 5 points on The Slop Index (`70.6` vs. `65.7`), and in practical docs, plans, and prose it is my preferred writer ahead of Fable 5.2 at medium. I'd reverse this move if a fresh Arena Creative Writing or Slop Index read drops Neon clearly behind Fable 5.2, or if practical docs and prose sessions stop bearing it out.
- **GPT-6.3 Astra xhigh takes third over method #3 Grok 4.7 \*.** Grok 4.7 reaches `48.1` solely on its Slop Index score (`72.2`) while sitting dead last on Arena Creative Writing (`1421`) and base quality (`41.3`). OpenAI's predecessor `GPT-6.2 Astra` beat `GPT-6.2 Sol` by `+11.4` points on The Slop Index (`60.0` vs. `48.6`), and launch feedback praises `GPT-6.3 Astra`'s prose over 6.2. I'd reverse to the method #3 pick if The Slop Index and/or Arena Creative Writing score GPT-6.3 Astra below that pick.

Revisit when The Slop Index or Arena Creative Writing scores GPT-6.3 Astra, when a fresh Arena Creative Writing read changes the order, or if Surge AI's Hemingway-bench or EQ-Bench Creative Writing adds the current routed releases.

## Choose effort and tools

Start with the effort setting in the table and change it when the task calls for it. API costs don't tell you how much of a subscription allowance a task will use, and time per task is often the better guide. I prefer each provider's official tools, signed in through my subscription.

## How I update the table

The method runs in four steps, from what is measured to what is judged. A refresh covers every row unless I name specific roles, and it considers every current model from the four providers.

1. **The base.** Three active full-coverage suites from three operators (`FrontierCode`, `AA Index without coding`, and `CursorBench`) measure quality and cost at several effort settings across coding and general work. A script puts them on one scale, finds each model's best-value effort, and computes the coding rows directly from data.
2. **Role inputs.** Captain combines Base quality equally with its configured non-base `captain_suites` (`AA-Briefcase` and `AA Omniscience Non-Hallucination`), Design/taste and Writing each average their standardized preference sources, and related coding suites check the coding rows. I record each input with its source and the date I read it.
3. **The practitioner view.** I run a structured three-pass `/last30days` scan of public posts for what people who use these models report. A report doesn't change a row by itself. It informs my judgment, and an adjustment that rests on one says so.
4. **My judgment.** I make the final call. Suites can be gamed or badly built, and my own use is evidence. My judgment can override the measurements. When it does, the cell carries an asterisk (\*), and the reasons say what would change my mind.

Each change to a row is an **adjustment**: one line that says from what, to what, which input or judgment justifies it, and what would reverse it. A row with no adjustment follows the method.

### The rules

- **Compare settings.** A setting is one model at one effort. A model is better when its listed setting scores higher, whatever it could reach at another effort.
- **Standardize every source.** Each active base suite, Captain suite, and preference source is put on its own scale over the current charted models it tested: 50 is their average and 10 points is one standard deviation. A setting's base score averages the active base suites that tested that setting, and no source is a reference for the others.
- **Three active full-coverage base suites.** `FrontierCode`, `AA Index without coding`, and `CursorBench` form the base because all three publish multi-effort quality and cost for current routed models. Archived `VulcanBench` (v4 missing current releases; v5 draft holds only 3 unpriced max-only rows) and sparse `Vals Index` (mostly single-effort in v2.3) stay as non-base historical data (`"base": false`) until they restore multi-effort priced coverage for current routed models.
- **A point of quality is worth up to 20% more cost.** This one figure sets both the best-value effort and the price order. A point is a tenth of a standard deviation among the charted settings.
- **The best-value effort is the last step worth its extra cost.** First drop any effort that a cheaper effort of the same model beats. Then climb from the cheapest and stop before the first step that costs more than 20% extra for each added point. Each model is listed at its best-value effort unless a judgment override says otherwise.
- **Captain scores unrationed models on Base plus `captain_suites`.** Across all unrationed current models at their best-value effort, Base combined quality and each suite in `chart.json`'s `captain_suites` (`AA-Briefcase`, `AA Omniscience Non-Hallucination`, matched strictly on `(suite, model, effort)`) are z-scored and averaged equally (`50 + 10 × mean(z)`). Each provider contributes its top unrationed model, ordered across providers by score with cheaper cost breaking ties. A vendor rations a model when its plans cap the model's use, count it faster against the allowance, or bill it to credits.
- **Executor (hard) takes each provider's highest-quality model.** Among all current models at their best-value effort (allowing rationed models), each provider contributes its highest-scoring model, ordered across providers by combined quality with cheaper cost breaking ties.
- **Executor (routine) follows the 20% price order over unrationed models.** Among unrationed current models at their best-value effort, each provider contributes its winner under the 20% price rule, and providers are ordered by the same rule: a setting at least as good for no more cost goes first; otherwise the better-scoring setting goes first only when it costs at most 20% more for each point it adds; past that, the cheaper one goes first (falling back to highest score on a cycle). The base table uses the same order.
- **Preference rows weigh their sources equally.** Design/taste and Writing each have their own sources, since cost doesn't measure taste, and each operator counts once. Each source is standardized across the current models it lists, taking a model's best score at any effort, and a model's score is the mean over the sources that list it. Each provider's best-scoring model takes its slot, best first, at its best-value effort.
- **Three providers per row, one model each.** A row takes the first three providers in its order.

### Where the evidence comes from

| Source | Operator | Feeds | Kind of evidence | What it is and how it's used |
|---|---|---|---|---|
| [FrontierCode](https://cognition.com/frontiercode) | Cognition | The base | Measured | Coding tasks run in each model's own tool, scored on merge quality with a pass rate and cost. One of the three active base suites. |
| [CursorBench](https://cursor.com/cursorbench) | Cursor | The base | Measured | Ambiguous multi-file coding tasks, with a score and cost per task. One of the three active base suites. |
| [AA Index without coding](https://artificialanalysis.ai/methodology/intelligence-benchmarking) | Artificial Analysis | The base | Measured | The AA Intelligence Index without its Coding category: seven evaluations of knowledge work, science, and general reasoning, with cost per task. Leaves out FrontierCode-AA 2.0 and Terminal-Bench 4.1. One of the three active base suites. |
| [AA-Briefcase](https://artificialanalysis.ai/evaluations/aa-briefcase) | Artificial Analysis | Captain composite | Proxy | Elo on 91 long, multi-step knowledge-work tasks across four projects. Combined equally with Base quality and AA Omniscience Non-Hallucination for Captain. |
| [AA Omniscience Non-Hallucination](https://artificialanalysis.ai/leaderboards/models) | Artificial Analysis | Captain composite | Measured | Non-hallucination rate across factual and unanswerable questions, matched by effort. Combined equally with Base quality and AA-Briefcase for Captain. |
| [AA Coding Agent Index](https://artificialanalysis.ai/agents/coding) | Artificial Analysis | Executor check | Measured | Each model in its maker's coding tool, scored on three coding suites with cost and time. Read beside the base when judging coding rows. |
| [Vals Terminal-Bench](https://www.vals.ai/benchmarks/terminal-bench-4-1) | Vals AI | Executor check | Measured | Terminal tasks with every model in one shared harness, with a separate by-effort chart. Read beside the base when judging coding rows. |
| [Arena WebDev](https://arena.ai/leaderboard/code/webdev) | Arena | Design/taste | Preference | People vote between finished web apps. One of four equal sources for Design/taste. |
| [Design Arena](https://www.designarena.ai/leaderboard) | Design Arena | Design/taste | Preference | People vote between generated interfaces, read from its overall agentic board. One of four equal sources for Design/taste. |
| [21st.dev Design System Bench](https://21st.dev/benchmarks/leaderboard) | 21st.dev | Design/taste | Measured | Agents build interfaces in a real repository, scored on how well they use its design system. One of four equal sources for Design/taste. |
| [Frontier Design](https://contralabs.com/frontierdesign/leaderboard) | Contra Labs and BenchFlow | Design/taste | Preference | Professional designers vote blind between websites built from real client briefs. One of four equal sources for Design/taste. |
| [Arena Creative Writing](https://arena.ai/leaderboard/text/creative-writing) | Arena | Writing | Preference | People vote between pieces of creative writing. One of two equal sources for Writing. |
| [The Slop Index](https://theslopindex.com/leaderboard) | Slashy | Writing | Preference | Everyday prose human-ness across 112 scenarios (email, social, essay, slack): 40% blind human arena + 60% mechanical anti-slop axes vs. pre-AI prose. Operator's own `Prose` (`echo`) model excluded. One of two equal sources for Writing. |
| Each vendor's plan and quota documentation | Anthropic, OpenAI, Google, xAI | Rationing & system-card warnings | Vendor guidance | Which models a vendor rations under tighter weekly caps or credit billing (`chart.json`'s `rationed` list), plus safety/persistence warnings from model system cards. |
| [VulcanBench](https://vulcanbench.com/leaderboard.html) | VulcanBench | Watch-list / historical | Measured | Archived v4 coding suite (v5 draft has only 3 unpriced max-only rows). Historical rows stay in `results.csv` with `"base": false`; revisit when v5 has multi-effort priced coverage. |
| [Vals Index](https://www.vals.ai/benchmarks/vals_index) | Vals AI | Watch-list / historical | Measured | Eight-evaluation composite now mostly single-effort in v2.3. Historical rows stay in `results.csv` with `"base": false`; revisit if multi-effort coverage returns. |
| [Lechmazur Writing](https://github.com/lechmazur/writing) | Lechmazur | Watch-list / historical | Proxy | Short stories scored by an LLM panel; Epoch rated it "Flawed" and Neon/Sol remain absent. Retired from Writing scoring; historical rows stay in `results.csv`. |
| Public posts from the last 30 days | Many | Any row | Report | Structured three-pass `/last30days` practitioner scan (broad role pulse, model movement, `xhigh`/`max` effort sanity). Informs judgment but never changes a row by itself. |
| My own use | Me | Any row | Judgment | What I have seen these models do. The basis for any pick marked \*. |

Measured means the suite reports quality and cost for the same model, effort, and tasks (or an objective per-effort score such as non-hallucination). Vendor guidance records plan rationing and system-card warnings. Proxy means it measures related work. Preference means people chose between results. Report and Judgment are the last two steps of the method.

A suite joins the base only when it publishes quality and cost at more than one effort per model for current routed releases, a different operator runs it, and it doesn't rerun a suite already there. When a composite contains a suite the base already counts, the base uses the composite without that part. Each operator counts once in the base, while additional suites from the same operator can serve as Captain inputs or role checks.

Every score and cost from these sources is a row in [`results.csv`](docs/routing/results.csv), so you can check the figures on this page against one table. Counts such as comparisons, ranks, and fallback attempts, and everything a source says in words, are in [`role-inputs.csv`](docs/routing/role-inputs.csv).

[Epoch's benchmark reviews](https://epoch.ai/data/benchmark-reviews-documentation/included-benchmarks) flag known problems with a suite. Check that a finding applies to the version tested before acting on it.

### Names and effort labels

Sources name some models and efforts differently. [`models.csv`](docs/routing/models.csv) maps every name a source uses to one model, with its maker and whether a newer release has replaced it. [`efforts.csv`](docs/routing/efforts.csv) maps each source's effort labels to the seven efforts the charts use. Two names become one model only when the sources show they are the same release; otherwise they stay apart, and the note column says why. FrontierCode's "Muse Wonder 1.0" stays separate for that reason. An effort label with no row stops the import, so a numeric scale such as Inkling's "0.99" is left out rather than guessed.

| Model | Maker | Other names the sources use |
|---|---|---|
| Amazon Ergo | Amazon | Ergo 1.0 |
| Beam 1.0 | Reflection | Reflection Beam |
| DeepSeek V4.1 Flash | DeepSeek | DeepSeek V4.1 Flash 1017, DeepSeek-V4.1-Flash (1017) |
| GLM-5.2 | Zhipu | GLM 5.2 |
| GLM-5.3 | Zhipu | GLM 5.3 |
| GLM-5.3-Flash | Zhipu | GLM 5.3 Flash |
| GLM-5.4 | Zhipu | GLM 5.4 |
| Hy4 | Tencent | Tencent Hy4 |
| Hy4 Flash | Tencent | Tencent Hy4 Flash |
| Ling 3.1 Flash | Ant Group | Ling-3.1-flash |
| MiMo-V2.6-Flash | Xiaomi | MiMo V2.6 Flash |
| MiMo-V2.6-Pro | Xiaomi | MiMo V2.6 Pro |
| MiniMax-M2.7 | MiniMax | MiniMax M2.7 |
| MiniMax-M3 | MiniMax | MiniMax M3 |
| MiniMax-M3.1-Flash | MiniMax | MiniMax M3.1 Flash |
| Muse Wonder | Meta | Wonder |
| Muse Wonder Full | Meta | Wonder Full |
| Qwen3.8 Max (0902) | Alibaba | Qwen 3.8 Max 0902 |
| Qwen4 Max | Alibaba | Qwen 4 Max, Qwen4-Max |
| Step 5 | StepFun | Step-5 |

| Effort | Labels the sources use |
|---|---|
| none | na (FrontierCode); none (FrontierCode, AA, Vals, Design Arena, The Slop Index) |
| minimal | minimal (FrontierCode) |
| low | low (every base suite) |
| medium | medium (every base suite) |
| high | high (every base suite) |
| xhigh | xhigh (FrontierCode, AA (Xhigh), Vals, Arena (xHigh)); extra-high (VulcanBench); extra high (CursorBench); extra (Google Antigravity model selector) |
| max | max (every base suite) |

### How I compare

The script standardizes each active base suite over the settings it tested for the current charted models. A setting's combined score averages the suites that tested that setting, where 50 is an average charted setting and 10 points is one standard deviation. Each suite's costs are taken as a multiple of its typical charted setting, the geometric mean of those settings' costs, and combined cost is the geometric mean across the same suites. The page shows it as relative cost, so a relative cost of 2 means twice a typical charted setting. It compares settings with each other and is not a bill. Time per task is each suite's own figure in minutes, where it publishes one.

These rules prevent the easiest mistakes:

- **Judge each release on its own results.** A predecessor's score doesn't establish a new release's score or its best effort. A missing result means untested, not poor.
- **Use third-party suites for measurement.** A provider's launch claims don't count as measurements. A provider's plan docs record rationing and system-card warnings as role inputs.
- **Don't rule a provider out before looking.** Whether I can run a model doesn't remove it from the chart or the rows.
- **Read the page's data before calling a figure missing.** Several suites keep efforts, per-effort results, and errors in the page's embedded data, which the visible text leaves out.
- **Compare settings, not models.** A ranking that tested two models at different efforts compares those two settings, not the models. Say which efforts were tested before saying one leads, and don't read a ranking that names an effort for one model and not the other as comparing them.
- **Note when another model could have answered.** Some runs fall back to another model, and those replies count in the score.
- **Don't read API cost as subscription cost.** Benchmark dollars don't show how much of a plan's allowance a task uses.
- **Choose even when evidence is thin.** Name the gap and what would change the choice.

### Running a refresh

Everything the script needs is in [`docs/routing/`](docs/routing/). `results.csv` holds every read of every suite. `role-inputs.csv` holds what each role input says beyond its figures. `chart.json` names the active base suites, `captain_suites`, preference sources, charted models, each vendor's `rationed` list and color, and the frontier chart's settings. `models.csv` and `efforts.csv` map the names and effort labels the sources use, as [Names and effort labels](#names-and-effort-labels) describes. The script reads local files only.

`results.csv` is append-only: an import adds a read and leaves earlier reads alone, and the report and charts use each suite's latest read. Importing a suite twice on one date replaces that day's read. When retiring a suite from active scoring, set `"base": false` or remove it from `captain_suites` / `preference` in `chart.json` while keeping its historical rows in `results.csv`.

1. **Fetch and import changed active suites.** Import only active suites that updated since the last read, and skip archived, retired, or coverage-empty watch-list boards (`VulcanBench`, `Vals Index`, `Lechmazur Writing`, `EQ-Bench`, `Hemingway`) until they score current routed models. Check Cloudflare-gated Arena WebDev and Arena Creative Writing once in a real browser (such as Orca's built-in browser; never use a summarizing reader and never bypass anti-bot challenges) before carrying them forward in `role-inputs.csv`.

   - **AA Index without coding:** score is the published Intelligence Index minus `15 × FrontierCode-AA 2.0` and `10 × Terminal-Bench 4.1` (each a fraction from the leaderboard's page data), divided by `0.75`. Cost is the index cost per task minus those two evaluations' weighted cost per task from each model page's `intelligenceIndexCostPerTask`, divided by `0.75`. Leave minutes empty; update the formula from AA's methodology page if weights change.
   - **The Slop Index:** compute human-ness as `0.40 * scaled_crowd_elo + 0.60 * (100 - mean(conciseness, templating, rhythm, tells))`, and exclude operator Slashy's own `Prose` (`echo`) model.
   - **Names, efforts, and notes:** add new aliases or releases to `models.csv` (marking replaced releases `superseded`), map any new effort labels in `efforts.csv` (leaving out unmapped numeric scales), and record dates, caveats, and blocks in `role-inputs.csv`.

2. **Update `chart.json` only on launches, rationing changes, or suite promotions.** Add new current models (and mark replaced releases `superseded`), update `vendors.<provider>.rationed` if plan caps change, or toggle `suites` / `captain_suites` / `preference`. No manual vendor `everyday` or `flagship` curation is needed.

3. **Run `changes` and `report`.** Inspect what moved since the previous read, review `# candidates`, `# rows` (`Captain`, `Executor (hard)`, `Executor (routine)`), `# preference` (`Design/taste`, `Writing`), and check the copy-paste Markdown tables in `# tables` and `# names`.

4. **Run the 3-pass `/last30days` practitioner scan and finalize `recommendations.csv`.**
   - *Pass 1 (Broad role pulse):* scan the last 30 days across the roles we route (`Captain`/coordinators, coding `Executors`, `Design/taste`, `Writing`).
   - *Pass 2 (Model-movement deep dive):* scan any model newly entering or changing rank in `# rows` or `# preference` for steering/invariant drift, quota or refusal issues, and real-codebase reliability.
   - *Pass 3 (Effort-sanity deep dive):* scan any routed model whose 20%-rule best-value effort lands at `xhigh` or `max` to catch overthinking, latency, or subscription burn (such as `Opus 5.5` `high` vs. `xhigh`).

   Record findings in `role-inputs.csv`. Write the five rows in `docs/routing/recommendations.csv` from `# rows` and `# preference`, apply maintainer judgment with `judgment=yes` and an explicit reversal condition for every override, and copy `docs/routing/recommendations.csv` byte-for-byte to `skills/repo-captain/assets/recommendations.csv`.

5. **Run `charts` and visually inspect the SVGs.** Regenerate `docs/assets/routing-{base,frontier,table}.svg` and inspect all three rendered charts for legibility, alignment, coverage labels, and zero overlapping text or clipped bars.

6. **Update `ROUTING.md`, verify, and optionally audit scheduled automations.** Paste `report`'s `# tables` and `# names` Markdown tables directly into this page, update role narratives, reversal conditions, chart alt text (naming every pick and the review date with no raw backticks), revisit conditions, and review date, then run `python3 tests/routing/fixtures/run-routing-checks.py`. Optionally, if you run scheduled Orca automations, run `orca automations list --json` and compare each job's `agentId`, `launchPreferences`, and `extraAgentArgs` (not `launchPreferences` alone) against the refreshed five-row table to catch unpinned defaults or stale cross-provider flags, updating saved automation settings only after operator confirmation.

```bash
python3 scripts/routing/evidence.py import --format frontiercode --file data.json --version 2.0 --date YYYY-MM-DD --url https://cognition.com/data/frontier-code-2.0/data.json
python3 scripts/routing/evidence.py import --format table --suite "CursorBench" --file cursorbench.csv --version 4.1 --date YYYY-MM-DD --url https://cursor.com/cursorbench
python3 scripts/routing/evidence.py import --format table --suite "AA Index without coding" --file aa.csv --version v5.0.2 --date YYYY-MM-DD --url https://artificialanalysis.ai/leaderboards/models
python3 scripts/routing/evidence.py import --format table --suite "AA-Briefcase" --file aa_briefcase.csv --version v1.1 --date YYYY-MM-DD --url https://artificialanalysis.ai/evaluations/aa-briefcase
python3 scripts/routing/evidence.py import --format table --suite "AA Omniscience Non-Hallucination" --file aa_non_hallucination.csv --version v5.0.2 --date YYYY-MM-DD --url https://artificialanalysis.ai/leaderboards/models
python3 scripts/routing/evidence.py import --format table --suite "The Slop Index" --file slop_index.csv --version v8-YYYY-MM-DD --date YYYY-MM-DD --url https://theslopindex.com/leaderboard
python3 scripts/routing/evidence.py changes
python3 scripts/routing/evidence.py report
python3 scripts/routing/evidence.py charts
cp docs/routing/recommendations.csv skills/repo-captain/assets/recommendations.csv
python3 tests/routing/fixtures/run-routing-checks.py
```

The repository checks fail when a committed chart no longer matches the data, when `recommendations.csv` drifts from the method without a `judgment` mark, when `repo-captain`'s copy of it differs, when the [Names and effort labels](#names-and-effort-labels) tables diverge from `models.csv` and `efforts.csv`, when `routing-table.svg` labels collide with its color bars, or when the recommendations figure's alt text misses a pick or review date.
