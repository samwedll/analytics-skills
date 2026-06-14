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
