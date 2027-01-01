# Contributing

This repository is public and takes pull requests. Three deterministic gates
decide whether a change is mergeable; a reviewer reads the diff only after they
pass.

How deep that read goes follows what the change can harm, not how many lines it
touches: a one-line change to the MCP server's writes, a hook script,
`.gitignore`, anything that writes into a user's workspace, or anything that
fetches gets the full read. A path the reviewer can trace from input the change
accepts to lost or exposed user data, or to a write outside the workspace, is a
finding even when the faulty code predates the change and the change newly runs
or exposes it, when the PR never mentions the risk, or when a piece on the path
is still a stub (an unbuilt piece does not break the trace). "Pre-existing" covers only code the change neither alters, runs, nor
exposes. (compound-engineering#2013)

## Before you open a PR

1. **Validator.** `uv run core/scripts/validate.py` must end with
   `✓ ALL CHECKS PASS`. Warnings are allowed only in the documented
   non-blocking classes listed in `CLAUDE.md` §Framework Self-Audit.
2. **Adapters.** After editing anything under `.claude/skills`, `.claude/agents`,
   or `.claude/commands`, run `uv run core/scripts/build_adapters.py` and commit
   the regenerated `.agents/`, `.codex/`, `.cursor/` trees and
   `.agents/skills.lock.json` in the same commit as the source.
   `uv run core/scripts/build_adapters.py --check` must exit 0 with no
   `missing`, `orphan`, `stale`, `leftover`, `manifest`, or `spec` lines. If
   the build refuses a file it did not generate, move the file or pass
   `--force`; never hand-edit generated output.
3. **Tests.** `uv run --with pytest --with pyyaml pytest core/scripts/tests/ -q`
   must pass. A behavior-bearing change ships its test in the same commit, and
   every test must be able to fail (name the production change that would
   break it). Doc-only changes earn no tests and say so.
4. **Disclosure.** Two lines in the PR description, both required, both
   answerable in one sentence:
   - **Security.** Whether the change touches a security-relevant surface —
     the validator's security checks, a hook script, `.gitignore`, the
     MCP server's writes, or anything that fetches — and what you checked if
     it does. "No security-relevant change" is a complete answer when true.
     (RW-2026-09-12-30)
   - **Agent.** Whether an AI agent wrote any part of the change, named by
     the tool it ran in (Claude Code, Codex CLI, Cursor), plus any subagent
     that wrote part of it, by its agent name. Never name a model, version or
     model family here or in a commit message, trailer or branch name: some
     harnesses show identities that are not public. A model id the change is
     about (the validator's roster, an adapter's model map) is its subject,
     not disclosure. "Written by hand" is the other valid answer.
     (RW-2026-09-12-30)
5. **Proof and reach.** Four more lines in the PR description:
   - **Proof.** How you showed the change works, kept apart from the tests:
     a reproduction that failed before and passes after, a temporary test run
     before you deleted it, a skill run on a sample workspace, or, for a
     change to skill or agent prose, the read-back below.
   - **Tests kept.** The tests the PR adds or changes. Item 3 still holds, so
     `Tests kept: none` is valid only for a doc-only change or one that
     touches nothing but skill or agent prose. (tstack 1a1d7b0)
   - **Reversibility.** `easy`, `hard`, or `irreversible`, the scale `/spec`
     §23 rates decisions on, with what the undo takes: a revert, or a
     migration of files already in users' workspaces. (mattpocock/skills#1455)
   - **Blast radius.** Who or what the change reaches: contributors only,
     every workspace on its next pull, scheduled runs, or the published site.

Quote the actual output of the three gates in the PR description. "Should
pass" is not evidence. Run them on a clean checkout of the PR's head commit
(`git status` empty) and name that commit beside the output: a working copy
can hold uncommitted edits that are not in the change, so its output may
describe code the PR does not contain. (addyosmani/agent-skills#795)

**PR-side checks.** There is no CI here: the gates run only where you run them,
and a failure means the validator exited non-zero on your machine. Which checks
exist, what each one scans, whether it fails or warns, and what none of them
cover are in [SECURITY.md](SECURITY.md). (RW-2026-09-12-29)

## Changes under `core/`

Read [core/CODING_STANDARDS.md](core/CODING_STANDARDS.md) first. Reviews cite
its headings; a finding that names a rule there is not a matter of taste.

## Changes to skill and agent prose

Before opening the PR, read the changed text back. Give two or more fresh
agents, on different models or hosts where you have them, the edited file and
one realistic request, without telling them what you meant, and have each say
what it would do and why. Compare their answers with your intent. A soft target
read as a hard cap or an offer read as a mandate is a misreading: fix the text
and read it back again. The read-back records what agents say they would do,
not what they did, so it is not an eval and never counts as one; list the
misreadings it caught under Proof. (compound-engineering#2119)

A change to a skill's `description` also needs the skill routing test before
and after it, with both scores quoted under Proof: see
[docs/self-audit.md](docs/self-audit.md#the-skill-routing-test). It spends
model usage, so `--case <id>` on the requests the change is about is enough
for a small edit. A new skill ships with at least two requests in
`core/evals/routing/cases.yaml`.

## Changes to the site (`docs/`)

`docs/` is the public GitHub Pages site. A PR that touches it includes:

- **An intent paragraph you wrote yourself.** A few sentences on what was wrong
  and why this fix, in your own words: not AI-generated, not AI-polished. Rough
  is fine. AI help with the change itself is welcome; only this paragraph has
  to be yours.
- **A screenshot** of the rendered page after the change, at the width the
  change targets (for a responsive fix, one per breakpoint you touched). Redact
  anything personal before attaching.

A PR missing either is sent back for them before review starts.

## Ground rules

- Report a vulnerability privately through the repository's Security tab,
  never in a public issue or pull request; the reporting path, the trust model
  behind installed skills, and the limits of the automated checks are in
  [SECURITY.md](SECURITY.md). (RW-2026-09-12-29)
- No personal data in commits. `knowledge/`, `tasks/`, and `projects/` are
  gitignored by design, and the host's memory directory lives outside the
  repo; see [docs/data-handling.md](docs/data-handling.md).
- `git add` explicit paths only, never `-A` or `.`.
- Keep additions generic and configurable. Follow the existing shape of
  skills, agents, and commands, and keep their bodies host-neutral (see
  [docs/portability.md](docs/portability.md)).
- Document a new feature where a user would look for it: `README.md` for
  users; a new skill, command or agent gets its `description` (the host's
  catalog) and its name in the `CLAUDE.md` registry.
- `setup.sh` must still run after your change; `bash -n setup.sh` is the
  minimum (validator check 15 covers syntax).
