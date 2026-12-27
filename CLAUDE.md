@AGENTS.md

## Commits

- Commits and pull requests: no credit line, no session link.
- When you commit for the owner of this repository, the author is `RedFive <22562938+ctacquet@users.noreply.github.com>`: if `git config user.name` says `Claude`, set this identity before the first commit.
- Every push to `main` publishes a release by itself (`.github/release.sh`), whose notes are the titles of the commits: write them for the people who use the tool. The start of the title gives the number: `feat: ` something new (1.2.3 -> 1.3.0), `fix: ` a correction (1.2.4), `feat!: ` when existing recipes or commands must change (2.0.0). `docs: `, `test: `, `ci: `, `chore: `, `refactor: ` publish nothing. A change to `AGENTS.md` or `guide/` that changes what an assistant does is a `fix` or a `feat`. Without any of these, it counts as a correction.
