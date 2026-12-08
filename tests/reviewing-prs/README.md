# Reviewing PRs checks

`fixtures/run-script-checks.py` exercises the shipped collector, assembler,
page builder and posting script from their command lines. Its GitHub stand-ins
return synthetic PRs, receipts, diffs and check results and record requested
writes. It checks that the collector stays read-only, assembly reproduces the
sample round, each repository’s audit checkpoint advances only after a
complete build, and confirmed verdicts can resume after a partial write.

It also checks the operator's earlier verdicts. The collector carries the
newest one on each card and in its reader input, with a later hold receipt
marked as superseding it. Assembly lets it stand for an unchanged head or an
unrelated update the reader judged untouched. It sends the card back for a
fresh decision after addressed rework, an author dispute, a hold receipt, a
failed read, or a merge verdict at an earlier head. A blank note stays blank.
Through the posting stand-in, a standing verdict alone writes nothing, an
identical verdict at the same head posts no second comment, and the page
rebuilt from the results leaves no decision. An identical verdict that a
later hold superseded is posted again on a fresh confirmation. A retry after a
lost reply credits that comment to the confirmation without posting twice, a
hold that lands between prepare and apply stops a planned skip, and the
collector then reads the new comment as the verdict in effect.

`fixtures/run-template-checks.py` checks the review page template in
`skills/reviewing-prs/assets/` and the build script in
`skills/reviewing-prs/scripts/build-review-page.py`. It checks behavior and
protected boundaries, not style rules or wording that a rewrite may change.

It builds the page from `fixtures/sample-round.json` with the command the
skill prescribes. The sample holds a hostile title, a hostile suggested note,
a reader failure, a weakened test, all three calls, and earlier verdicts:
two that stand and two that need a fresh decision. The runner then checks:

- **The build.** Tricky valid input (`${{ ... }}`, `</script>`, `&`, `<`,
  `>`), mode `0600`, a fresh nonce per build, head validation with and without
  `--heads`, unreadable input, and corrupted templates.
- **The template's rules.** One security policy with its nonce, one script, no
  HTML built from strings, nothing loaded from outside, and one live region.
- **The page as drawn.** It runs the page's own script in Node against a
  minimal stand-in for the DOM. Every card has the same parts in the same
  order, cards sort by call and then by verification effort times undo cost,
  no verdict starts selected, and text strangers wrote is drawn as text. It
  presses `Request changes with this note`, the copy controls, the verdict buttons, the
  keyboard shortcuts and `Clear saved`, and reads back the notes, the
  announcements, the copied text and what the browser keeps. It checks the
  in-flight rows, the merged audit, a round with no card, and rounds of 20
  and 41 cards.
- **Earlier verdicts.** Each one is shown with its short commit, date and
  note, and a blank note shows the reader's reason under the reader's label.
  Decided cards sit in their own section as closed rows. The bar counts only
  decisions left, and `n` and the rail skip decided cards. Nothing is copied
  for a decided card until the operator presses a verdict on it, and that
  verdict then shows on its closed row. A saved choice identical to the
  standing verdict is dropped once a post or a confirmation from apply
  acknowledged it. The same verdict pressed again after that survives a
  reload.
- **Failing safe.** Data the build refuses, such as an unknown call or a link
  that is not `https`, still draws safely.

Every build the runner performs records its audit state under a temporary
`XDG_STATE_HOME`, so it never touches the real state file. It needs `node` on
`PATH`, and it cannot tell whether the page looks right.

Run it through the complete repository gate:

```sh
lefthook run pre-push --force
```

The gate tests the shipped review page template and runs the offline
`node scripts/evals/check-fixtures.mjs reviewing-prs` conformance suite through
[`tests/evals/fixtures/run-eval-checks.py`](../evals/README.md). It does not
show that an agent obeys the skill, and nothing here runs a model.

To look at a built page, build the sample into a temporary directory with a
temporary `XDG_STATE_HOME`, then use Playwright's built-in CLI. Check 1440,
390 and 285 pixels wide, in `light` and `dark`:

```sh
XDG_STATE_HOME=$(mktemp -d) python3 skills/reviewing-prs/scripts/build-review-page.py tests/reviewing-prs/fixtures/sample-round.json /path/to/review.html
npx playwright screenshot --viewport-size=1440,900 --color-scheme=dark --full-page file:///path/to/review.html out.png
```
