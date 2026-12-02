- Eval record export now scrubs a run directory to `<run>` under every path
  that names it: the path the caller gave, its resolved form, and the macOS
  `/var` spelling of a `/private/var` run. Before, a transcript that logged
  the unresolved macOS temp path lost its `<run>/...` paths to `<private>`.
