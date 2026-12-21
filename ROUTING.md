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

**Last reviewed: 2026-12-21** (benchmark data read 2026-12-21)

![Recommendations last reviewed 2026-12-21, moving Captain's second pick and Executor (hard)'s first pick to Claude Opus 5.6, changing Executor (routine) and Design/taste, confirming Writing's order without its GPT-6.3 Astra mark, and keeping the other picks reviewed 2026-12-20. For Captain, Gemini 4 Neon (gemini-4-neon) at high by judgment, then Claude Opus 5.6 (claude-opus-5-6) at high by judgment, then GPT-6.3 Astra (gpt-6.3-astra) at medium. For Executor (hard), Claude Opus 5.6 (claude-opus-5-6) at high by judgment, then Gemini 4 Neon (gemini-4-neon) at high by judgment, then GPT-6.3 Astra (gpt-6.3-astra) at medium. For Executor (routine), Claude Opus 5.6 (claude-opus-5-6) at low, then GPT-6.2 Sol (gpt-6.2-sol) at medium, then Gemini 4 Neon (gemini-4-neon) at high by judgment. For Design/taste, Claude Opus 5.6 (claude-opus-5-6) at high by judgment, then GPT-6.3 Astra (gpt-6.3-astra) at high by judgment, then Gemini 4 Neon (gemini-4-neon) at high by judgment. For Writing, Gemini 4 Neon (gemini-4-neon) at high by judgment, then Claude Fable 5.2 (claude-fable-5-2) at medium, then GPT-6.3 Astra (gpt-6.3-astra) at medium.](docs/assets/routing-table.svg)

Each row names one model from each of three providers, best first, with its effort setting, so take the first one you can run. The same picks, with model ids for tools and agents, are in [`recommendations.csv`](docs/routing/recommendations.csv), and the figure is drawn from that file.

A pick marked \* is my judgment over the method. This review has nine marks: Captain #1 (Gemini 4 Neon at high), Captain #2 (Claude Opus 5.6 at high), Executor (hard) #1 (Claude Opus 5.6 at high), Executor (hard) #2 (Gemini 4 Neon at high), Executor (routine) #3 (Gemini 4 Neon at high), Design/taste #1 (Claude Opus 5.6 at high), Design/taste #2 (GPT-6.3 Astra at high), Design/taste #3 (Gemini 4 Neon at high), and Writing #1 (Gemini 4 Neon at high). The role notes explain what would change my mind.

I run every Gemini 4 Neon pick at high, one step above its best-value medium. It's a small override: Neon's medium-to-high step breaks even at about N = 5.5, just above the method's 5. The mark on each Neon row covers that effort.

The method gives Google's Captain and Executor (routine) slots to Gemini Helium at xhigh and its Executor (hard) slot to Gemini 4 Carbon at medium. Those three rows keep Gemini 4 Neon pending review, and the Neon marks there don't cover that choice of model. On Design/taste the method picks Neon itself, also third, so that mark covers only the effort. On Writing the method picks Gemini 4 Carbon at medium, second, so Neon's mark there covers its place, the model, and the effort.

On Captain and Executor (hard), the Claude Opus 5.6 marks also cover only the effort: the method picks the same model at low. Both picks ran Opus 5.5 at high until this review, and they keep that effort on the newer model. I'll check both against real use around January 10, 2027, after the doubled holiday usage limits end on January 3. On Design/taste, Opus 5.6's mark covers its place, the model, and the effort, because no design board has scored it.

Claude plans that include Fable let it use up to half of the weekly limit, which the other Claude models share, according to Claude's [help center](https://support.claude.com/en/articles/15424964-claude-fable-models-on-your-plan). Fable is a pick only on Writing. When that half runs out, use `claude-opus-5-6` at high in Fable's place. Neither writing source has scored Opus 5.6 yet, so that stand-in is untested.

Claude Opus 5.6 (`claude-opus-5-6`) and Claude Sonnet 5.6 (`claude-sonnet-5-6`) came out on 2026-12-21. On launch day, FrontierCode 2.0, CursorBench 4.1, AA Index without coding v5.1, AA-Briefcase, AA Omniscience Non-Hallucination, and AA Coding Agent Index scored both at all five efforts (low, medium, high, xhigh, and max), and Vals Terminal-Bench 4.1 scored both at one effort. Vals' model pages say it ran them at high, but the benchmark page's badge reads max. Arena WebDev, Design Arena, 21st.dev Design System Bench, Frontier Design, Arena Creative Writing, and The Slop Index haven't scored either one yet. So neither 5.6 model has a Design/taste or Writing score, and Opus 5.6 leads Design/taste by judgment alone.

By the method, Opus 5.6's best-value effort is low (`59.3` at `0.67×`), the highest combined quality of any model at its best-value effort, which makes it Anthropic's method pick on Captain, Executor (hard), and Executor (routine). Its FrontierCode score barely moves with effort (`55.7` to `57.6`), so the higher efforts add little for their cost. Sonnet 5.6's best-value effort is medium (`50.9` at `0.30×`). Opus 5.6 replaces Opus 5.5 and Sonnet 5.6 replaces Sonnet 5.5, so both older releases are marked superseded and leave the charts and tables. I don't see a scenario where Opus 5.5 is a better choice than the new versions. Artificial Analysis ran every Claude setting with Anthropic's default fallback, so some of its Claude answers may have come from an earlier Claude model.

The recommendations cover four providers: Anthropic, OpenAI, Google, and xAI. The suites also test models from other companies, such as DeepSeek, Qwen, and Mistral, and their results stay in `results.csv`, but this page charts and recommends only these four.

Grok 4.7 ranks fourth by method in every row, so it has no slot. In the base, GPT-6.2 Sol at medium scores higher than Grok at any effort for a fraction of the cost (`48.2` at `0.26×` vs. `39.5` at `2.61×` for Grok at medium). On Writing, Grok scores `42.2`: it is second among the charted models on The Slop Index (`56.4`) and last on Arena Creative Writing (`1419`).

If you only need a model for the task in front of you, stop here; the rest of this page covers the benchmark charts, evidence tables, and [update method](#how-i-update-the-table).

### What each model gains as you raise its effort

![One chart of combined quality against relative cost per task for 10 models from four providers, each drawn as a line joining its efforts from lowest to highest. On data read 2026-12-21 across the three active base suites, the best-value efforts are Opus 5.6 at low, scoring 59.3 at 0.67 times the cost of a typical charted setting; Sonnet 5.6 at medium, 50.9 at 0.30 times; GPT-6.2 Sol at medium, 48.2 at 0.26 times; GPT-6.3 Astra at medium, 51.2 at 0.59 times; Gemini Helium at xhigh, 52.7 at 0.88 times; Gemini 4 Neon at medium, 51.8 at 0.98 times; Gemini 4 Hydrogen at high, 50.2 at 1.15 times; Fable 5.2 at medium, 51.9 at 1.74 times; Gemini 4 Carbon at medium, 54.3 at 2.48 times; and Grok 4.7 at medium, 39.5 at 2.61 times on two of three suites. Opus 5.6's line runs above every other model's at nearly flat quality from low to xhigh. Gemini 4 Carbon's line doubles back because its low effort costs more than its medium. A ring in the line's own color marks each model's best-value effort, where 1% more quality is worth up to 5% more cost.](docs/assets/routing-base.svg)

The chart puts three active full-coverage benchmark suites (`FrontierCode`, `AA Index without coding`, and `CursorBench`) on one scale, so every model shares the same axes. Color names the provider, a dash tells one provider's models apart, and each marker's shape names the effort, as the key above the chart shows. The chart covers coding and general work, and it shows the current models from the four providers, whether or not I can run them today.

A soft ring in the line's own color marks each model's best-value effort: the one effort that is better value than every other effort of that model when 1% more quality is worth up to 5% more cost. [The rules](#the-rules) define it.

### Where the frontier sits among the top models

![One chart of combined quality against relative cost for the 15 highest-scoring current models that at least two of the three active base suites scored, on the same scale as the chart above. On data read 2026-12-21, the frontier runs from Muse Ember 1.1 at low, medium, and max and GPT-6.1 Terra at high and xhigh, through Sonnet 5.6 at low, medium, and high and GPT-6.2 Sol at medium and xhigh, to Opus 5.6 at low, high, xhigh, and max. Opus 5.6 at low scores 59.3 at 0.67 times typical cost, close to Fable 5.2 at max (59.5 at 17.8 times) and GPT-6.3 Astra at max (60.2 at 3.1 times), and Opus 5.6 at max tops the chart at 63.3. GPT-6.3 Astra, Gemini 4 Neon, Gemini 4 Carbon, Gemini Helium, and Fable 5.2 sit below the frontier. The routed models have colored lines, and the other models have gray dotted lines. Outlined markers identify frontier settings, and bold names identify models with at least one.](docs/assets/routing-frontier.svg)

This chart widens the view beyond the four providers to every maker the suites score, so a cheaper or stronger model elsewhere shows up. A setting is on the [Pareto Frontier](GLOSSARY.md#pareto-frontier) when it scores higher than every cheaper setting among the models shown. It shows the 15 highest-scoring models that at least two active base suites scored, and leaves out releases a newer one in the same family replaces. Near-free models far below these, such as GPT-6 Luna at low, would otherwise join the frontier at its cheap end.

### Why these models

[How I update the table](#how-i-update-the-table) explains the method. The base table shows each charted model at its best-value effort across the three active base suites, in value order. Relative cost is a multiple of a typical charted setting's cost, and fewer suites means a less certain position.

| Model | Best value | FrontierCode | AA Index without coding | CursorBench | Combined quality | Relative cost | Suites |
|---|---|---|---|---|---|---|---|
| Opus 5.6 | low | 56.2 | 58.8 | 58.9 | 59.3 | 0.67 | 3 of 3 |
| Sonnet 5.6 | medium | 46.6 | 48.8 | 51.1 | 50.9 | 0.30 | 3 of 3 |
| GPT-6.2 Sol | medium | 38.3 | 48.4 | 50.5 | 48.2 | 0.26 | 3 of 3 |
| GPT-6.3 Astra | medium | 35.3 | 54.5 | 56.5 | 51.2 | 0.59 | 3 of 3 |
| Gemini Helium | xhigh | 37.0 | 56.8 | 57.4 | 52.7 | 0.88 | 3 of 3 |
| Gemini 4 Neon | medium | 38.2 | 52.6 | 57.7 | 51.8 | 0.98 | 3 of 3 |
| Gemini 4 Hydrogen | high | 38.2 | 47.6 | 57.3 | 50.2 | 1.15 | 3 of 3 |
| Fable 5.2 | medium | 38.8 | 55.9 | 54.2 | 51.9 | 1.74 | 3 of 3 |
| Gemini 4 Carbon | medium | 40.9 | 55.1 | 60.4 | 54.3 | 2.48 | 3 of 3 |
| Grok 4.7 | medium | 26.1 | not listed | 42.5 | 39.5 | 2.61 | 2 of 3 |

All three active base suites scored Opus 5.6, Sonnet 5.6, and Gemini Helium within days of release, so every charted model except Grok 4.7 has 3-of-3 coverage. Artificial Analysis moved its Intelligence Index from v5.0.2 to v5.1 on 2026-12-21, replacing CritPt with FrontierPhysics at the same weight and keeping the coding weights the formula removes. Every charted model was re-read at v5.1. The new version lowers most models' AA Index without coding scores by 2 to 7 points, but on its own it changes no best-value effort and no pick.

#### Captain

Captain scores unrationed current models at their best-value effort on an equal-weight z-score composite (`50 + 10 × mean(z)`) of three inputs: Base combined quality, AA-Briefcase v1.1 (long multi-step knowledge work), and AA Omniscience Non-Hallucination (of the questions a model doesn't answer correctly, the share where it avoids giving a wrong answer), matched strictly on `(suite, model, effort)`. Rationed models (`Fable 5.2`) are excluded because persistent wake loops burn through a 50% shared weekly cap.

| Model | Effort | Base | AA-Briefcase | AA Omniscience Non-Hallucination | Inputs | Score |
|---|---|---|---|---|---|---|
| Gemini Helium | xhigh | 52.7 | 1753 | 81.9 | 3 of 3 | 60.6 |
| Gemini 4 Carbon | medium | 54.3 | 1602 | 95.8 | 3 of 3 | 58.3 |
| Opus 5.6 | low | 59.3 | 1616 | 63.7 | 3 of 3 | 56.7 |
| Gemini 4 Neon | medium | 51.8 | 1517 | 83.8 | 3 of 3 | 51.4 |
| Gemini 4 Hydrogen | high | 50.2 | 1496 | 91.3 | 3 of 3 | 50.8 |
| Sonnet 5.6 | medium | 50.9 | 1496 | 57.3 | 3 of 3 | 45.5 |
| GPT-6.3 Astra | medium | 51.2 | 1486 | 50.0 | 3 of 3 | 44.0 |
| GPT-6.2 Sol | medium | 48.2 | 1492 | 38.9 | 3 of 3 | 40.3 |
| Grok 4.7 | medium | 39.5 | not listed | not listed | 1 of 3 | 27.1 |

The method orders the three providers as Gemini Helium at xhigh (`60.6`), Opus 5.6 at low (`56.7`), then GPT-6.3 Astra at medium (`44.0`). Helium leads on AA-Briefcase (`1753`), Opus 5.6 on Base quality (`59.3`), and Gemini 4 Carbon at medium on non-hallucination (`95.8%`). The picks keep Gemini 4 Neon first at high \*, put Claude Opus 5.6 second at high \*, and keep GPT-6.3 Astra third at the method's medium. On Opus 5.6 the pick and the method differ only in effort. On Google's slot they differ in model: Neon at medium scores `51.4`, 9.2 points below Helium, and the row keeps Neon pending review.

- **Claude Opus 5.6 runs at high \*.** It replaces Opus 5.5 at the effort I had already chosen for this row. The method prefers low. Going from low to high costs 1.47× as much per task for about 2.7% more quality on the base suites, which breaks even only at about N = 15, against the method's 5. On this row's own inputs, high raises AA-Briefcase from `1616` to `1678`, non-hallucination from `63.7%` to `65.3%`, and Base quality from `59.3` to `60.8`. I chose high over `xhigh` on Opus 5.5 because Captain wake loops spend most turns checking state, reading diffs, and routing rather than solving 30-minute coding problems, and Anthropic's guidance and `r/ClaudeCode` and Hacker News reports said `xhigh` overthinks short turns and burns weekly limits roughly 1.8× faster than `high`. Those reports were about Opus 5.5. The launch-day scan found no reports on Opus 5.6's effort settings or usage, and the doubled limits hide its usage until January 3. The doubling is temporary, so it doesn't meet the limits condition here: I'd move to `xhigh` if Claude raises Opus limits or latency drops so `xhigh` no longer slows or caps wake turns, or drop Opus below Astra if Astra's reversal condition below is met.
- **GPT-6.3 Astra takes third at medium, as the method does.** In the December 13 review, Astra moved from second to third at `xhigh`, where it scores `41.8%` on AA Omniscience Non-Hallucination (half of Neon's `86.1%`), OpenAI's December 11 system card warns that higher persistence pushes past action-blocking warnings, and practitioner reports flag steering drift and unstated-invariant breaks when scope is loose — the exact failure modes a persistent Captain must avoid. At `medium` it scores `50.0%`. I'd reverse the placement if OpenAI ships an update that closes the non-hallucination gap or eliminates steering drift in real Captain sessions.

Revisit around January 10, 2027, when I check Opus 5.6 at high against real use, when a new release moves the Captain composite, when OpenAI ships an Astra steering/non-hallucination update, or when a suite measures plan quality and downstream merge success with the same Executor.

#### Executor (hard)

Executor (hard) takes each provider's highest-quality current model at its best-value effort (allowing rationed models), ordered by combined quality with cheaper cost breaking ties. The method orders the three picks as Opus 5.6 at low (`59.3`, `0.67×`), Gemini 4 Carbon at medium (`54.3`, `2.48×`), then GPT-6.3 Astra at medium (`51.2`, `0.59×`). The picks put Claude Opus 5.6 at high \* first, keep Gemini 4 Neon at high \* second, and keep GPT-6.3 Astra third at the method's medium:

- **Claude Opus 5.6 high takes first \*.** It replaces Opus 5.5 at the same effort. The method also puts Opus 5.6 first, so the mark covers only running it at high instead of low. In day-to-day use I already preferred Opus as my default for hard builds, on Opus 5.5. At high, Opus 5.6 has the highest combined quality of any setting routed in this row (`60.8` at `0.98×`). I'd reverse the move to first if real hard-build sessions favor Astra or Neon as the default. I'd go to `xhigh` if Opus 5.6 at high fails hard builds that `xhigh` passes.
- **GPT-6.3 Astra takes third at medium, as the method does.** I switch to it at `xhigh` by hand when a task calls for it instead of starting every hard build there. At `xhigh` (`58.2`, `1.63×`) it scores below Opus 5.6 at high overall but above it on CursorBench (`64.4` vs. `61.0`). I'd move it back to first if real hard-build sessions show it working better than Opus 5.6 as the default.

By the method, Anthropic's pick for this row is Opus 5.6 at low (`59.3` at `0.67×`), which replaces rationed Fable 5.2 at medium (`51.9` at `1.74×`). It scores above Fable 5.2 at medium on all three suites (FrontierCode `56.2` vs. `38.8`, AA Index without coding `58.8` vs. `55.9`, and CursorBench `58.9` vs. `54.2`).

Running Opus 5.6 at high instead of low costs 1.47× as much per task (`0.98×` vs. `0.67×`). It gains 3.1 points on AA Index without coding (`61.9` vs. `58.8`) and 2.1 on CursorBench (`61.0` vs. `58.9`), and loses 0.5 on FrontierCode (`55.7` vs. `56.2`). Its high-to-xhigh step adds 0.8 combined points for 1.55× the cost and breaks even only at about N = 29. As on Captain, the reports against `xhigh` were about Opus 5.5, and the launch-day scan found none on Opus 5.6's effort settings. Bounded plans, tests, and review gates neutralize Astra's loose-scope steering drift on hard builds.

AA Coding Agent Index, which checks this row without scoring it, added Opus 5.6 on 2026-12-21. Opus 5.6 scores `58.7` at high ($2.06 per task) and `57.5` at low ($1.56), against `55.2` for Gemini 4 Neon at high ($4.10) and `50.0` for GPT-6.3 Astra at medium ($1.05).

Revisit around January 10, 2027, when I check Opus 5.6 at high against real use, or if real hard-build sessions show Opus 5.6, Neon, or Astra regressing.

#### Executor (routine)

Executor (routine) takes each provider's best-value unrationed current model in value order, then orders providers the same way. Rationed models (`Fable 5.2`) are excluded so routine work does not exhaust capped quotas. The method orders the three picks as Claude Opus 5.6 at low (`59.3` at `0.67×`), GPT-6.2 Sol at medium (`48.2` at `0.26×`), then Gemini Helium at xhigh (`52.7` at `0.88×`). Opus 5.6 and Sol follow the method, and Google's slot keeps Gemini 4 Neon at high \*, as on every row, over the method's Helium at xhigh:

- **Claude Opus 5.6 at low takes first, as the method does.** It replaces Opus 5.5, which held third. Its lead over GPT-6.2 Sol depends on FrontierCode, where it scores `56.2` to Sol's `38.3`. Across all three base suites, choosing Opus 5.6 over Sol breaks even at about N = 3.9, inside the method's 5. Without FrontierCode it breaks even at about N = 6.5, and Sol would come first. Raising Opus 5.6 to high adds about 2.7% quality for 1.47× the cost, which breaks even only at about N = 15. Practitioner reports on Opus 5.6 are from launch day and don't yet cover routine builds.

Revisit when a cheaper or stronger unrationed routine model enters the base. Gemini Helium now leads Google's models in value order, the condition this note named for Hydrogen.

#### Design/taste

Four sources score this row, weighted equally, and each provider's best-scoring model takes its slot. Each source is standardized over the current models it lists, where 50 is their average and 10 points is one standard deviation, and a model's score is the mean of its source scores. That mean isn't rescaled, so its spread can be narrower than 10 points per standard deviation.

GPT-6.3 Astra has the highest score of any charted model on all three boards that list it. On Arena WebDev's December 18 board it scores `1942` at max effort from 1,875 votes, over 120 points above Fable 5.2 (`1818`). Frontier Design's December update (9,000 votes from 82 designers) puts it first at `1885`, from 120 votes against 923 for Fable 5.2. On Design Arena it leads Fable 5.2 by `1397` to `1377`. The superseded Opus 5.5 beats Astra on Design Arena (`1463` vs. `1397`) and trails it on Arena WebDev (`1819` vs. `1942`) and Frontier Design (`1709` vs. `1885`). 21st.dev Design System Bench hasn't tested it. No design board has scored Opus 5.6 or Sonnet 5.6.

| Model | Arena WebDev | Design Arena | 21st.dev Design System Bench | Frontier Design | Score |
|---|---|---|---|---|---|
| GPT-6.3 Astra | 1942 | 1397 | not listed | 1885 | 68.7 |
| Fable 5.2 | 1818 | 1377 | 85.2 | 1748 | 59.7 |
| GPT-6.2 Sol | 1755 | 1311 | not listed | 1632 | 50.2 |
| Gemini 4 Neon | 1759 | 1314 | not listed | 1522 | 48.9 |
| Gemini 4 Carbon | 1757 | 1308 | 82.9 | 1379 | 48.2 |
| Gemini Helium | 1755 | 1307 | not listed | not listed | 47.8 |
| Gemini 4 Hydrogen | 1698 | 1279 | not listed | 1395 | 41.6 |
| Grok 4.7 | 1640 | 1269 | 72.7 | 1250 | 36.1 |

The method orders the three picks as GPT-6.3 Astra at medium (`68.7`), Fable 5.2 at medium (`59.7`), then Gemini 4 Neon at medium (`48.9`). My order is Claude Opus 5.6, GPT-6.3 Astra, then Gemini 4 Neon, all at high. That order and Astra's effort are judgment, not scores. WebDev and Design Arena tested Astra at max, so raise effort when a design calls for more.

- **Claude Opus 5.6 high takes first \*.** I'm assuming Opus has taken the lead for now. No design board has scored Opus 5.6, so this row's sources don't yet support or contradict that. The method's Anthropic pick is Fable 5.2 at medium, second. I'd put Astra first if a design board scores Opus 5.6 below it.
- **GPT-6.3 Astra high takes second \*.** The method puts Astra first, at medium. On the base suites, high scores `55.7` at `1.16×` against `51.2` at `0.59×` for medium: almost double the price for roughly 5 points. I accept that because I have a lot of quota now.
- **Gemini 4 Neon runs at high \*.** The method also puts Neon third (`48.9` to Gemini 4 Carbon's `48.2`), so the mark covers only running it at high instead of medium. Neon leads Carbon on Arena WebDev (`1759` vs. `1757`), on Design Arena (`1314` vs. `1308`), and by 143 Elo on Frontier Design (`1522` vs. `1379`). Carbon has a 21st.dev Design System Bench score, which Neon lacks. The gap is under a point, small enough to flip. Neon at high also costs 18% less than Carbon at medium (`2.03×` vs. `2.48×`) and performs better in my UX sessions. I'd reverse to Carbon if 21st.dev Design System Bench adds Neon and Carbon leads by a meaningful margin, or if UX sessions stop bearing out Neon.

Revisit when any design source scores Opus 5.6 or Sonnet 5.6, when 21st.dev Design System Bench lists GPT-6.3 Astra or Neon, or when a fresh read materially changes the scores.

#### Writing

Two sources score this row, weighted equally: Arena Creative Writing (Arena's December 18 board) and [The Slop Index](https://theslopindex.com/leaderboard), which replaces Epoch-flagged LLM-judged Lechmazur Writing. The Slop Index evaluates 112 everyday prose scenarios (`email`, `social`, `essay`, `slack`), blending 40% live blind human arena votes (4,097 votes) with 60% mechanical anti-slop axes compared against pre-AI writing. It is a noisy source: each charted model it lists has only 53 to 81 crowd games. Its scores here follow the site's own formula, which the December 13 read didn't, so the two reads don't compare. Disclosure: Slashy operates The Slop Index and lists its own `Prose` (`echo`) model on the site; `Prose` is excluded from our imported table.

| Model | Arena Creative Writing | The Slop Index | Score |
|---|---|---|---|
| GPT-6.3 Astra | 1534 | not listed | 59.0 |
| GPT-6.2 Sol | 1436 | 68.3 | 53.4 |
| Gemini 4 Carbon | 1545 | 50.2 | 52.3 |
| Gemini Helium | 1497 | not listed | 50.3 |
| Fable 5.2 | 1523 | 49.9 | 49.5 |
| Gemini 4 Hydrogen | 1500 | 53.0 | 49.0 |
| Gemini 4 Neon | 1513 | 50.8 | 48.9 |
| Grok 4.7 | 1419 | 56.4 | 42.2 |

The method orders the three picks as GPT-6.3 Astra at medium (`59.0`), Gemini 4 Carbon at medium (`52.3`), then Fable 5.2 at medium (`49.5`). Astra's score rests on one board, Arena Creative Writing, and 874 votes at max effort; The Slop Index hasn't tested it. Neon (`48.9`) and Fable are half a point apart. My order is Neon, Fable 5.2, then Astra. Neither source has scored Opus 5.6 or Sonnet 5.6 yet.

- **Gemini 4 Neon high takes first \*.** The mark covers its place, the model, and the effort. The method's Google pick is Carbon at medium, which leads Neon on Arena Creative Writing (`1545` vs. `1513`) and trails it on The Slop Index (`50.2` vs. `50.8`). Gemini Helium (`50.3`) and Gemini 4 Hydrogen (`49.0`) also score above Neon. In practical docs, plans, and prose Neon is my preferred writer ahead of Fable 5.2 at medium. I'd move Fable back to first if a fresh Arena Creative Writing or Slop Index read drops Neon clearly behind it, or if practical docs and prose sessions stop bearing Neon out.
- **Fable 5.2 and GPT-6.3 Astra run at medium, as the method does.** Medium is the method's setting for both, so neither pick is marked. Their places in the row are my order, not the method's.

Revisit when The Slop Index scores GPT-6.3 Astra, when either source scores a 5.6 model, when a fresh read changes the order, or if Surge AI's Hemingway-bench or EQ-Bench Creative Writing adds the current routed releases.

## Choose effort and tools

Start with the effort setting in the table and change it when the task calls for it. API costs don't tell you how much of a subscription allowance a task will use, and time per task is often the better guide. I prefer each provider's official tools, signed in through my subscription.

## How I update the table

The method runs in four steps, from what is measured to what is judged. A refresh covers every row unless I name specific roles, and it considers every current model from the four providers.

1. **The base.** Three active full-coverage suites from three operators (`FrontierCode`, `AA Index without coding`, and `CursorBench`) measure quality and cost at several effort settings across coding and general work. A script puts them on one scale, finds each model's best-value effort, and computes the coding rows directly from data.
2. **Role inputs.** Captain combines Base quality equally with its configured non-base `captain_suites` (`AA-Briefcase` and `AA Omniscience Non-Hallucination`), Design/taste and Writing each average their standardized preference sources, and related coding suites check the coding rows. I record each input with its source and the date I read it.
3. **The practitioner view.** I run a structured three-pass `/last30days` scan of public posts for what people who use these models report. A report doesn't change a row by itself. It informs my judgment, and an override that rests on one says so.
4. **My judgment.** I make the final call. Suites can be gamed or badly built, and my own use is evidence. My judgment can override the measurements. When it does, the cell carries an asterisk (\*), and the reasons say what would change my mind.

Each change to a row is an **override**: one line that says from what, to what, which input or judgment justifies it, and what would reverse it. A row with no override follows the method.

### The rules

- **Compare settings.** A setting is one model at one effort. A model is better when its listed setting scores higher, whatever it could reach at another effort.
- **Standardize every source for scores.** Each active base suite, Captain suite, and preference source is put on its own scale over the current charted models it tested: 50 is their average and 10 points is one standard deviation. A setting's base score averages the active base suites that tested that setting, and no source is a reference for the others. The best-value effort and value order below skip this scale and use each suite's own scores and costs.
- **Three active full-coverage base suites.** `FrontierCode`, `AA Index without coding`, and `CursorBench` form the base because all three publish multi-effort quality and cost for current routed models. Archived `VulcanBench` (v4 missing current releases; v5 draft holds only 3 unpriced max-only rows) and sparse `Vals Index` (mostly single-effort in v2.3) stay as non-base historical data (`"base": false`) until they restore multi-effort priced coverage for current routed models.
- **1% more quality is worth up to 5% more cost.** This one figure, N = 5, sets both each model's best-value effort and the value order between models. It compounds: doubling the cost must buy about 15% more quality (2 to the power 1/5 is 1.149), and tripling it about 25% more. One setting is better value than another when, averaged over the active base suites both have scores and costs on, its quality ratio beats its cost ratio raised to the power 1/5.
- **Each model gets one best-value effort.** It is the effort that is better value than every other effort of the same model, found by comparing all of them, not by climbing step by step and stopping at the first poor step. If no effort beats every other, which can happen only when suites test some efforts and not others, the effort that beats the most others wins, and a tie goes to the cheaper one. Each model is listed at its best-value effort unless a judgment override says otherwise.
- **Charting a model can't move another model's pick.** The best-value effort and the value order use each suite's raw scores and costs, so they depend only on the two settings being compared. Adding or removing a charted model leaves every other model's best-value effort and value order alone, and the routing checks test that. One exception: when models cover different suites, three can beat each other in a circle. The order then puts the model with the most wins first, so it can depend on which models are charted; best-value efforts still can't move. Captain and Executor (hard) still rank by standardized scores, which do shift with the charted set.
- **Captain scores unrationed models on Base plus `captain_suites`.** Across all unrationed current models at their best-value effort, Base combined quality and each suite in `chart.json`'s `captain_suites` (`AA-Briefcase`, `AA Omniscience Non-Hallucination`, matched strictly on `(suite, model, effort)`) are z-scored and averaged equally (`50 + 10 × mean(z)`). Each provider contributes its top unrationed model, ordered across providers by score with cheaper cost breaking ties. A vendor rations a model when its plans cap the model's use, count it faster against the allowance, or bill it to credits.
- **Executor (hard) takes each provider's highest-quality model.** Among all current models at their best-value effort (allowing rationed models), each provider contributes its highest-scoring model, ordered across providers by combined quality with cheaper cost breaking ties.
- **Executor (routine) follows the value order over unrationed models.** Among unrationed current models at their best-value effort, each provider contributes its best-value model, and providers are ordered by the same test: the setting that is better value over the suites both share goes first. If the comparisons run in a circle, the setting that beats the most others goes first. The base table uses the same order.
- **Preference rows weigh their sources equally.** Design/taste and Writing each have their own sources, since cost doesn't measure taste, and each operator counts once. Each source is standardized across the current models it lists, taking a model's best score at any effort, and a model's score is the mean over the sources that list it. Each provider's best-scoring model takes its slot, best first, at its best-value effort.
- **Three providers per row, one model each.** A row takes the first three providers in its order.

### Where the evidence comes from

| Source | Operator | Feeds | Kind of evidence | What it is and how it's used |
|---|---|---|---|---|
| [FrontierCode](https://cognition.com/frontiercode) | Cognition | The base | Measured | Coding tasks run in each model's own tool, scored on merge quality with a pass rate and cost. One of the three active base suites. |
| [CursorBench](https://cursor.com/cursorbench) | Cursor | The base | Measured | Ambiguous multi-file coding tasks, with a score and cost per task. One of the three active base suites. |
| [AA Index without coding](https://artificialanalysis.ai/methodology/intelligence-benchmarking) | Artificial Analysis | The base | Measured | The AA Intelligence Index without its Coding category: seven evaluations of knowledge work, science, and general reasoning, with cost per task. Leaves out FrontierCode-AA 2.0 and Terminal-Bench 4.1. One of the three active base suites. |
| [AA-Briefcase](https://artificialanalysis.ai/evaluations/aa-briefcase) | Artificial Analysis | Captain composite | Proxy | Elo on 91 long, multi-step knowledge-work tasks across four projects. Combined equally with Base quality and AA Omniscience Non-Hallucination for Captain. |
| [AA Omniscience Non-Hallucination](https://artificialanalysis.ai/leaderboards/models) | Artificial Analysis | Captain composite | Measured | 1 minus AA-Omniscience v1.1's hallucination rate, matched by effort. That rate is incorrect answers over incorrect, partial, and not-attempted answers, so correct answers aren't counted. The `v5.1` in our data is the Intelligence Index version it was read with. Combined equally with Base quality and AA-Briefcase for Captain. |
| [AA Coding Agent Index](https://artificialanalysis.ai/agents/coding) | Artificial Analysis | Executor check | Measured | Each model in its maker's coding tool, scored on three coding suites with cost and time. Read beside the base when judging coding rows. |
| [Vals Terminal-Bench](https://www.vals.ai/benchmarks/terminal-bench-4-1) | Vals AI | Executor check | Measured | Terminal tasks with every model in one shared harness, with a separate by-effort chart. Read beside the base when judging coding rows. |
| [Arena WebDev](https://arena.ai/leaderboard/code/webdev) | Arena | Design/taste | Preference | People vote between finished web apps. Read from Arena's [open dataset](https://huggingface.co/datasets/lmarena-ai/leaderboard-dataset). One of four equal sources for Design/taste. |
| [Design Arena](https://www.designarena.ai/leaderboard) | Design Arena | Design/taste | Preference | People vote between generated interfaces, read from its overall agentic board. One of four equal sources for Design/taste. |
| [21st.dev Design System Bench](https://21st.dev/benchmarks/leaderboard) | 21st.dev | Design/taste | Measured | Agents build interfaces in a real repository, scored on how well they use its design system. One of four equal sources for Design/taste. |
| [Frontier Design](https://contralabs.com/frontierdesign/leaderboard) | Contra Labs and BenchFlow | Design/taste | Preference | Professional designers vote blind between websites built from real client briefs. One of four equal sources for Design/taste. |
| [Arena Creative Writing](https://arena.ai/leaderboard/text/creative-writing) | Arena | Writing | Preference | People vote between pieces of creative writing. Read from Arena's [open dataset](https://huggingface.co/datasets/lmarena-ai/leaderboard-dataset). One of two equal sources for Writing. |
| [The Slop Index](https://theslopindex.com/leaderboard) | Slashy | Writing | Preference | Everyday prose human-ness across 112 scenarios (email, social, essay, slack): 40% blind human arena + 60% mechanical anti-slop axes vs. pre-AI prose. Noisy, with 53 to 81 crowd games per charted model. Operator's own `Prose` (`echo`) model excluded. One of two equal sources for Writing. |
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

The script standardizes each active base suite over the settings it tested for the current charted models. A setting's combined score averages the suites that tested that setting, where 50 is an average charted setting and 10 points is one standard deviation. Each suite's costs are taken as a multiple of its typical charted setting, the geometric mean of those settings' costs, and combined cost is the geometric mean across the same suites. The page shows it as relative cost, so a relative cost of 2 means twice a typical charted setting. It compares settings with each other and is not a bill. The best-value effort and value order don't use these standardized figures; they compare raw suite scores and costs, as [the rules](#the-rules) describe. Time per task is each suite's own figure in minutes, where it publishes one.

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

1. **Fetch and import changed active suites.** Import only active suites that updated since the last read, and skip archived, retired, or coverage-empty watch-list boards (`VulcanBench`, `Vals Index`, `Lechmazur Writing`, `EQ-Bench`, `Hemingway`) until they score current routed models.

   - **AA Index without coding:** score is the published Intelligence Index minus `15 × FrontierCode-AA 2.0` and `10 × Terminal-Bench 4.1` (each a fraction from the leaderboard's page data), divided by `0.75`. Cost is the index cost per task minus those two evaluations' weighted cost per task from each model page's `intelligenceIndexCostPerTask`, divided by `0.75`. Leave minutes empty; update the formula from AA's methodology page if weights change.
   - **Arena WebDev and Arena Creative Writing:** read Arena's official [open dataset](https://huggingface.co/datasets/lmarena-ai/leaderboard-dataset) (CC BY 4.0), not the website. WebDev is `webdev/latest-*.parquet`, category `overall`. Creative Writing is `text_style_control/latest-*.parquet`, category `creative_writing`, because the site's default board controls for style. Open the files with `uv run --no-project --with pyarrow python`. Score is `rating`, and the version is `leaderboard_publish_date`. The dataset has no cost, so leave cost empty. Import the charted models and the tracked releases they replaced.
   - **The Slop Index:** follow `computeScores` in the leaderboard page's script, over `https://theslopindex.com/bench.json` and `https://theslopindex.com/api/leaderboard?mode=v1&domain=all`. Human-ness is `0.40 * crowd_elo + 0.15 * (conciseness + templating + rhythm + tells)`. First min-max scale each of the five to 0-100 across every model on the board, including superseded ones and operator Slashy's own `Prose` (`echo`), and invert the last four, whose raw values rise with slop. Then leave `Prose` out of the import. The site shows a Slop Score of 100 minus this figure, so check a few models against it.
   - **Names, efforts, and notes:** add new aliases or releases to `models.csv` (marking replaced releases `superseded`), map any new effort labels in `efforts.csv` (leaving out unmapped numeric scales), and record dates, caveats, and blocks in `role-inputs.csv`.
   - **Table columns:** a `--format table` file needs all six columns, `model,effort,score,pass_rate,cost_usd,minutes`. Leave a value empty when the source doesn't give it; the import stops if a column is missing.

2. **Update `chart.json` only on launches, rationing changes, or suite promotions.** Add new current models (and mark replaced releases `superseded`), update `vendors.<provider>.rationed` if plan caps change, or toggle `suites` / `captain_suites` / `preference`. No manual vendor `everyday` or `flagship` curation is needed.

3. **Run `changes` and `report`.** Inspect what moved since the previous read, review `# candidates`, `# rows` (`Captain`, `Executor (hard)`, `Executor (routine)`), `# preference` (`Design/taste`, `Writing`), and check the copy-paste Markdown tables in `# tables` and `# names`.

4. **Run the 3-pass `/last30days` practitioner scan and finalize `recommendations.csv`.**
   - *Pass 1 (Broad role pulse):* scan the last 30 days across the roles we route (`Captain`/coordinators, coding `Executors`, `Design/taste`, `Writing`).
   - *Pass 2 (Model-movement deep dive):* scan any model newly entering or changing rank in `# rows` or `# preference` for steering/invariant drift, quota or refusal issues, and real-codebase reliability.
   - *Pass 3 (Effort-sanity deep dive):* scan any routed model whose best-value effort lands at `xhigh` or `max` to catch overthinking, latency, or subscription burn (such as Opus at `high` vs. `xhigh`).

   Record findings in `role-inputs.csv`. Write the five rows in `docs/routing/recommendations.csv` from `# rows` and `# preference`, apply maintainer judgment with `judgment=yes` and an explicit reversal condition for every override, and copy `docs/routing/recommendations.csv` byte-for-byte to `skills/repo-captain/assets/recommendations.csv`.

5. **Run `charts` and visually inspect the SVGs.** Regenerate `docs/assets/routing-{base,frontier,table}.svg` and inspect all three rendered charts for legibility, alignment, coverage labels, and zero overlapping text or clipped bars.

6. **Update `ROUTING.md`, verify, and optionally audit scheduled automations.** Paste `report`'s `# tables` and `# names` Markdown tables directly into this page, update role narratives, reversal conditions, chart alt text (naming every pick and the review date with no raw backticks), revisit conditions, and review date, then run `python3 tests/routing/fixtures/run-routing-checks.py`. Optionally, if you run scheduled Orca automations, run `orca automations list --json` and compare each job's `agentId`, `launchPreferences`, and `extraAgentArgs` (not `launchPreferences` alone) against the refreshed five-row table to catch unpinned defaults or stale cross-provider flags, updating saved automation settings only after operator confirmation.

```bash
python3 scripts/routing/evidence.py import --format frontiercode --file data.json --version 2.0 --date YYYY-MM-DD --url https://cognition.com/data/frontier-code-2.0/data.json
python3 scripts/routing/evidence.py import --format table --suite "CursorBench" --file cursorbench.csv --version 4.1 --date YYYY-MM-DD --url https://cursor.com/cursorbench
python3 scripts/routing/evidence.py import --format table --suite "AA Index without coding" --file aa.csv --version v5.1 --date YYYY-MM-DD --url https://artificialanalysis.ai/leaderboards/models
python3 scripts/routing/evidence.py import --format table --suite "AA-Briefcase" --file aa_briefcase.csv --version v1.1 --date YYYY-MM-DD --url https://artificialanalysis.ai/evaluations/aa-briefcase
python3 scripts/routing/evidence.py import --format table --suite "AA Omniscience Non-Hallucination" --file aa_non_hallucination.csv --version v5.1 --date YYYY-MM-DD --url https://artificialanalysis.ai/leaderboards/models
python3 scripts/routing/evidence.py import --format table --suite "Arena WebDev" --file arena_webdev.csv --version YYYY-MM-DD --date YYYY-MM-DD --url https://huggingface.co/datasets/lmarena-ai/leaderboard-dataset
python3 scripts/routing/evidence.py import --format table --suite "Arena Creative Writing" --file arena_creative_writing.csv --version YYYY-MM-DD --date YYYY-MM-DD --url https://huggingface.co/datasets/lmarena-ai/leaderboard-dataset
python3 scripts/routing/evidence.py import --format table --suite "The Slop Index" --file slop_index.csv --version v8-YYYY-MM-DD --date YYYY-MM-DD --url https://theslopindex.com/leaderboard
python3 scripts/routing/evidence.py changes
python3 scripts/routing/evidence.py report
python3 scripts/routing/evidence.py charts
cp docs/routing/recommendations.csv skills/repo-captain/assets/recommendations.csv
python3 tests/routing/fixtures/run-routing-checks.py
```

The repository checks fail when a committed chart no longer matches the data, when `recommendations.csv` drifts from the method without a `judgment` mark, when `repo-captain`'s copy of it differs, when the [Names and effort labels](#names-and-effort-labels) tables diverge from `models.csv` and `efforts.csv`, when `routing-table.svg` labels collide with its color bars, when the frontier line crosses a label in `routing-frontier.svg`, when leaving any charted model out changes another model's best-value effort or value order, or when the recommendations figure's alt text misses a pick or review date.
