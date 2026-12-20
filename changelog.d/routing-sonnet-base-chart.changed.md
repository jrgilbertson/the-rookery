- Replace the routing method's best-value rule in `scripts/routing/evidence.py`.
  "1% more quality is worth up to 5% more cost" (N = 5, compounding) now picks
  one best-value effort per model and orders models by value, comparing each
  suite's raw scores and costs, so charting or dropping a model can't move
  another model's pick. A new routing check leaves out each charted model in
  turn and fails if any other model's best-value effort or value order moves.
- Add Sonnet 5.5 as the ninth current model on `ROUTING.md`'s base benchmark
  chart (`docs/assets/routing-base.svg`) using the existing December 13 reads,
  and regenerate the routing charts, tables, alt text, and role notes.
- Move every GPT-6.3 Astra pick from xhigh to medium and Executor (routine)'s
  GPT-6.2 Sol pick from high to medium, the method's new best-value efforts.
  Gemini 4 Neon picks stay at high as a marked override of its best-value
  medium. Every row keeps its model and order.
