# Contributing

Add or fix an entry by editing [`registry/focus-ecosystem.yaml`](registry/focus-ecosystem.yaml). Do not edit `README.md`, `docs/focus-index.md`, or the generated block of `docs/focus-index.html` directly.

1. Add an entry under `entries` with a unique `id`, a `category` from the list at the top of the file, a `kind`, the canonical `url`, a one-sentence `description`, the `owner`, a `status`, and today's date in `verified`.
2. Run `pip install pyyaml` then `python3 scripts/build_readme.py`.
3. Commit the YAML with the regenerated `README.md`, `docs/focus-index.md`, and `docs/focus-index.html`.
4. Open a pull request. CI checks that the README and the resource index page match the registry and that links resolve.

`registry/freshness.json` is generated weekly by `scripts/check_freshness.py`. Do not edit it by hand. A new link shows as not dated until the next weekly run.

The `providers` list is synced weekly from the [FOCUS provider directory](https://focus.finops.org/docs/implementation/get-started/get-started-with-focus-datasets/) by `scripts/sync_providers.py`. Fix a provider at the source, because hand edits to it are overwritten. Keep `providers` as the last key in the registry.

## Rules

- Link to the canonical source, not a mirror or a blog post about it, unless the post is the only documentation.
- Describe what the thing does. Leave out marketing language and opinions.
- Set `status: unverified` if you could not open the link or confirm the claim. Unverified entries are shown as such and listed in the backlog.
- Mark retired projects `status: archived` rather than deleting them, so people can find out why a link went stale.
- Keep descriptions to one sentence, and use plain text without em dashes.

## When the spec ships a release

Update the version line in `scripts/README.template.md`, add the new `spec-site-vX-Y` entry and its PDF if published, and refresh counts in the descriptions.
