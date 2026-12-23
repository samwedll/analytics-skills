# Contributing

Thanks for your interest in `analytics-skills`. This framework grows by accumulating
methodology skills and domain-specific *vertical packs*, and contributions are welcome.

## Ways to contribute

- **Improve an existing skill** — sharpen a trigger description, tighten a gate, fix an
  example. The `description` field of a `SKILL.md` is the primary triggering mechanism;
  small wording changes there have outsized effect.
- **Add a new methodology skill** — a new enforcement gate that applies across domains.
- **Propose a vertical pack** — domain-specific confounds, source-of-truth registries,
  and skills (e.g. e-commerce, healthcare, fintech) that live in their own plugin and
  *depend on* `analytics-skills` rather than fork it.

Before authoring or editing a skill, read the **`writing-analytical-skills`** skill
(`plugins/analytics-skills/skills/writing-analytical-skills/SKILL.md`). It is the source
of truth for conventions: one-skill-one-gate, explicit handoffs, logging to the
methodology DB, and naming the failure mode each skill exists to prevent.

## Development setup

No third-party dependencies. The methodology DB (`plugins/analytics-skills/scripts/db.py`)
is pure Python standard library and requires Python 3.10+.

```bash
git clone https://github.com/samwedll/analytics-skills.git
cd analytics-skills
```

## Updating after editing skills locally

The Skill tool reads from the install cache, not your source repo. If you edit skill files in this repo and start a new Claude Code session, the running session will keep loading the *previously installed* version until you refresh:

```
/plugin update analytics-skills
/reload-plugins
```

`/plugin install` is not enough on its own — if it reports "already installed", nothing has been refreshed. You need `update` then `reload`.

To verify which version is actually loaded, check `~/.claude/plugins/installed_plugins.json`. The `installPath` field for `analytics-skills` is the directory the Skill tool is reading from; compare it against `marketplace.json`'s `version` to confirm.

The install cache at `~/.claude/plugins/cache/analytics-skills/analytics-skills/` accumulates one subdirectory per version installed over time (`0.1.0/`, `0.2.0/`, `0.3.0/`, …). The bootstrap in `getting-started` picks the highest version automatically, so stale cache dirs are harmless — but you can delete old version subdirs by hand if you want a clean slate.

## Running the tests

```bash
python -m unittest discover -s plugins/analytics-skills/scripts -p 'test_*.py' -v
```

CI runs this same command on every push and pull request across Python 3.10–3.12.
Please keep the test suite green and add tests for any behavior you change in `db.py`.

## Pull requests

- Keep changes focused — one skill or one concern per PR.
- For skill changes, explain the failure mode the change addresses.
- Make sure `python -m unittest` passes locally before opening the PR.

## License

By contributing, you agree that your contributions will be licensed under the
project's [MIT License](LICENSE).
