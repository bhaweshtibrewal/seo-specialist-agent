<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/header-dark.png">
  <img src="assets/header-light.png" alt="SEO Specialist Agent: Weekly technical SEO checks and a monthly AI-answer run. A free, open-source AI agent by Bhawesh Tibrewal." width="100%">
</picture>

# SEO Specialist Agent: AI SEO agent for technical audits

<h3>Find the two of your pages competing for one search before they split your clicks.</h3>

Works in Claude Code, ChatGPT, Gemini, Codex, Cursor and GitHub Copilot.

<a href="LICENSE"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/badge-licence-dark.svg"><img src="assets/badge-licence-light.svg" alt="Licence: APACHE-2.0" height="30"></picture></a> <a href="CHANGELOG.md"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/badge-version-dark.svg"><img src="assets/badge-version-light.svg" alt="Version: 0.4.1" height="30"></picture></a> <a href="https://www.npmjs.com/package/bhaweshtibrewal-crew"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/badge-mcp-dark.svg"><img src="assets/badge-mcp-light.svg" alt="Mcp: ON NPM" height="30"></picture></a> <a href="https://bhaweshtibrewal.com/ai-agents/seo-specialist-agent/"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/badge-site-dark.svg"><img src="assets/badge-site-light.svg" alt="Website of the crew" height="30"></picture></a>

<h3><a href="#quick-install">Install</a> &nbsp;·&nbsp; <a href="https://github.com/bhaweshtibrewal/ai-agents">The whole AI crew</a></h3>

<p><picture><source media="(max-width: 600px)" srcset="assets/demo-phone.svg"><img src="assets/demo.svg" alt="A captured run of search_jobs.py: one search query where two pages each take about half of the impressions." width="100%"></picture></p>

</div>

**SEO Specialist Agent** is a free, open-source AI agent skill. It runs repeatable SEO checks: weekly technical check, monthly fixed-question AI-answer run on a shared schema, console reads, per-publish checks and small metadata fixes. It works in any agent that loads the open Agent Skills format: Claude Code and the Claude apps, ChatGPT, Gemini, Codex, Cursor, GitHub Copilot and local agents (see [Use it with](#use-it-with)). An `AGENTS.md` copy covers other coding agents.

## What it does

<h3>Descriptions that are too short</h3>

<img align="right" src="assets/row-1.svg" alt="Descriptions that are too short: a captured run" width="470">

It checks the title, SEO title and description lengths of every Markdown file and names the file that is out of range.

<br clear="all">

<h3>A weekly check with a hand-back</h3>

<img align="right" src="assets/row-2.svg" alt="A weekly check with a hand-back: quoted from the worked example" width="470">

Each finding is listed with its page, and the raw files are saved so every number can be traced.

<br clear="all">

<h3>Code changes go to the right person</h3>

<img align="right" src="assets/row-3.svg" alt="Code changes go to the right person: quoted from the worked example" width="470">

A metadata fix is done here. Anything that needs code is handed on with the reason.

<br clear="all">

**What it won't do:** fixes beyond metadata (use the [SEO Implementation Engineer Agent](https://github.com/bhaweshtibrewal/seo-implementation-engineer-agent)) or SEO strategy (use the [Head of SEO Agent](https://github.com/bhaweshtibrewal/head-of-seo-agent)).

**What the script does not see:** `seo_check.py` reads the HTML the server sends, so it does not see tags that JavaScript adds later. It reads only pages in the sitemap and it does not test that hreflang links answer.
`search_jobs.py` sees only the queries in your export, and the console hides rare ones.

<details>
<summary><b>Everything it does, in full</b></summary>

The SEO Specialist agent runs the repeatable checks behind search and AI visibility and traces every number to a saved
file.

1. **Weekly technical check script.** `seo_check.py site` reads robots.txt and every sitemap, sitemap index files
   included, then checks each URL's redirect chain, status, title, description, canonical, noindex and hreflang.
2. **Duplicate and chain findings.** Duplicate titles or descriptions and redirect chains longer than one hop.
3. **Per-publish check.** `seo_check.py frontmatter` reads front matter lengths safely.
4. **Monthly AI-answer run.** On the crew's shared question sheet and columns, so months compare.
5. **Search Console and Bing reads.** Only with access the owner set up.
6. **Small metadata fixes.** On a branch, handed to a reviewer.
7. **IndexNow and cannibalisation.** `search_jobs.py` pings IndexNow with only the URLs that changed and flags queries split across two or more of your pages. Every readout states that query rows leave out hidden queries.
8. **Self-setup.** On first use it reads `.crew/profile.md` and `.crew/seo-specialist-agent.md`, detects what it can
   and asks at most 5 questions with defaults (never a secret, never over your edits).

</details>

<details>
<summary><b>Repeat the runs on this page</b></summary>

Every terminal on this page is a captured run of the files in this repo. Nothing in it was edited, long lines are only
wrapped. To repeat them:

```bash
git clone https://github.com/bhaweshtibrewal/seo-specialist-agent
cd seo-specialist-agent/examples
python3 ../skills/seo-specialist-agent/scripts/search_jobs.py cannibal --csv query-page.csv
python3 ../skills/seo-specialist-agent/scripts/seo_check.py frontmatter content/
```

</details>

## Quick install

```bash
npx skills add bhaweshtibrewal/seo-specialist-agent
```

It works as a Claude skill and a Claude Code plugin. The routes for ChatGPT, Gemini, Codex, Cursor, GitHub Copilot
and local agents are under [Use it with](#use-it-with). Every install route is under [Install](#install).

## Use it over MCP

Load this agent, or the whole AI crew, into any MCP client (Claude Code, Claude Desktop, Cursor, Codex,
Gemini CLI and more) with the free local MCP server [bhaweshtibrewal-crew](https://github.com/bhaweshtibrewal/bhaweshtibrewal-crew).
It runs on your own machine and checks every file against the hub catalogue.

```bash
# this agent only
claude mcp add seo-specialist -- npx -y bhaweshtibrewal-crew --only seo-specialist-agent
# the whole crew
claude mcp add crew -- npx -y bhaweshtibrewal-crew
```

Setup lines for other clients are in the [MCP server README](https://github.com/bhaweshtibrewal/bhaweshtibrewal-crew#readme).

<details>
<summary><b>First run, how it works and the rules it follows</b></summary>

## First run

Install it and ask for a task. The first time, it looks for `.crew/profile.md` (facts every crew member shares) and
`.crew/seo-specialist-agent.md` (this role's answers). If they are missing it detects what it can from your project,
asks at most 5 short questions with a default for each and shows what it will save before saving it. Say "skip" to use
the defaults and get the task done now, or "reconfigure" later to change the answers. It never stores a secret (only
the name of an environment variable) and never overwrites a line you edited.

## How it works

1. The skill is one folder: `skills/seo-specialist-agent/SKILL.md` plus 6 reference files and 2 standard-library scripts that load only when a step needs them.
2. The agent loads it when a request matches the skill's description, or when it is asked for by name.
3. It follows the written workflow step by step and asks only for what is missing.
4. The skill is plain Markdown: no binary, no background process and no account.

## Rules it follows

From `SKILL.md`, word for word:

- Work in short, plain sentences.
- Ask only what you need. If the task gave enough, go ahead and say what you assumed.
- Never invent facts, numbers or quotes. Never report from memory.
- Save raw output first, then write the summary from it. Re-count the summary's numbers from the raw files.
- If a step cannot run (a quota, a 429, a missing login), write down what failed with the exact error text and go on with the rest.
- Label anything you inferred but did not see as unverified.

</details>

<details>
<summary><b>When to use it and example prompts</b></summary>

## When to use it

The skill loads when a request looks like one of these:

- "Run this week's technical SEO check."
- "Run the monthly AI-answer check with our fixed questions."
- "Does our sitemap index cover every page, and are any URLs redirecting or noindexed?"
- "Check the article we published yesterday."
- "Fix the duplicate meta descriptions on these two pages."
- "Pull this week's Search Console numbers."

## Example prompts

```text
Run this week's technical SEO check on https://www.example.com with scripts/seo_check.py and compare it with last week's run folder.

Check the article we published yesterday: sitemap, status, canonical, front matter lengths and whether it is indexable.

Run the monthly AI-answer check with the shared question sheet and score it against last month.

Run a dry IndexNow ping for the blog section, then check last month's query-by-page export for cannibalisation.
```

</details>

<details>
<summary><b>Use it with Claude, ChatGPT, Gemini, Codex, Cursor, GitHub Copilot and local agents</b></summary>

## Use it with

SEO Specialist Agent is one folder in the open Agent Skills format (`skills/seo-specialist-agent/SKILL.md`), so any agent that loads that format can use it as a skill. The routes below follow each tool's own docs. This repo's CI checks the format with the Agent Skills validator.

| Where | How to add it | Docs |
|---|---|---|
| Claude Code | Run `/plugin marketplace add bhaweshtibrewal/ai-agents` then `/plugin install seo-specialist-agent@bhaweshtibrewal` or copy `skills/seo-specialist-agent/` into `~/.claude/skills/` | [Skills](https://code.claude.com/docs/en/skills) |
| Claude apps (web, desktop, mobile) | Zip `skills/seo-specialist-agent/` and upload it as a skill, with code execution on | [Using skills](https://support.claude.com/en/articles/12512180-using-skills-in-claude) |
| Claude API | Upload the folder with the Skills API (`/v1/skills`) | [Agent Skills](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/overview) |
| ChatGPT (Business, Enterprise, Healthcare and Edu) | Skills, then Add, then Upload from your computer | [Skills in ChatGPT](https://help.openai.com/en/articles/20001066-skills-in-chatgpt) |
| ChatGPT (other plans) | Add `SKILL.md` to a Project (or as a skill where your plan has them) and ask it to follow the file | n/a |
| Gemini app (web, Mac, mobile; 18 or over) | Upload `SKILL.md`, the folder or a `.zip` of it on the Skills page | [Skills for Gemini Apps](https://support.google.com/gemini/answer/17094296) |
| Codex (CLI, IDE extension, app) | Copy the folder into `.agents/skills/` in the repo or `~/.agents/skills/` | [Codex skills](https://learn.chatgpt.com/docs/build-skills) |
| Antigravity and Gemini CLI | Copy the folder into `.agents/skills/` in the workspace or `~/.agents/skills/` | [Antigravity skills](https://antigravity.google/docs/skills), [Gemini CLI skills](https://geminicli.com/docs/cli/skills/) |
| Cursor (now Grok Build) | Copy the folder into `.agents/skills/` or `~/.cursor/skills/` | [Skills](https://docs.grok.com/build/agents-window/skills) |
| GitHub Copilot (VS Code, CLI, cloud agent, JetBrains) | Copy the folder into `.github/skills/`, `.agents/skills/` or `~/.copilot/skills/` | [About agent skills](https://docs.github.com/en/copilot/concepts/agents/about-agent-skills) |
| Windsurf (now Devin Desktop) | Copy the folder into `.agents/skills/` or `~/.agents/skills/` | [Skills](https://docs.devin.ai/desktop/cascade/skills) |
| OpenCode, goose and other local agents | Copy the folder into `.agents/skills/` or `~/.agents/skills/`; on a local model run `ollama launch opencode` | [OpenCode skills](https://opencode.ai/docs/skills/), [goose skills](https://goose-docs.ai/docs/guides/context-engineering/using-skills), [Ollama](https://docs.ollama.com/integrations) |
| Any other agent | Point it at `AGENTS.md`, or paste `SKILL.md` into its instructions | [AGENTS.md](https://agents.md) |

One copy into the shared `.agents/skills/` folder serves Codex, Antigravity, Gemini CLI, GitHub Copilot, Devin Desktop, OpenCode and goose:

```bash
git clone https://github.com/bhaweshtibrewal/seo-specialist-agent
mkdir -p ~/.agents/skills && cp -R seo-specialist-agent/skills/seo-specialist-agent ~/.agents/skills/
```

Helper scripts run only where the agent can run code. The Gemini app and the Claude API give them no internet access.

</details>

<details>
<summary><b>FAQ</b></summary>

## FAQ

### What is SEO Specialist Agent?

SEO Specialist Agent is a free, open-source AI agent skill published as part of Bhawesh Tibrewal's AI Crew. It runs repeatable SEO checks: weekly technical check, monthly fixed-question AI-answer run on a shared schema, console reads, per-publish checks and small metadata fixes.

### Is SEO Specialist Agent a Claude skill?

Yes. SEO Specialist Agent is a Claude skill in the open Agent Skills format: Claude Code, the Claude apps and the Claude API all load `SKILL.md` folders. It also installs as a Claude Code plugin from the crew marketplace.

### Does SEO Specialist Agent work with ChatGPT and Gemini?

Yes. ChatGPT Business, Enterprise, Healthcare and Edu workspaces can upload it as a skill. The Gemini app (web, Mac and mobile, signed in, 18 or over) takes a `SKILL.md`, folder or `.zip` upload. On other ChatGPT plans, add `SKILL.md` to a Project (or as a skill where your plan has them) and ask it to follow the file. Every route is under [Use it with](#use-it-with).

### Does SEO Specialist Agent work with Codex, Cursor, GitHub Copilot or Gemini CLI?

Yes. Each of them loads Agent Skills folders, per its own docs. Copy `skills/seo-specialist-agent/` into `.agents/skills/` in your project, or into `~/.agents/skills/` for every project. Cursor is now called Grok Build, and Gemini CLI is being replaced by Antigravity, which reads the same folder. Any other coding agent can follow `AGENTS.md`.

### Can SEO Specialist Agent run with a local model?

Yes, through a local agent that loads skills, such as OpenCode or goose. Copy the folder into `~/.agents/skills/`, then start the agent on a local model, for example with `ollama launch opencode`.

### How is SEO Specialist Agent installed?

Run `npx skills add bhaweshtibrewal/seo-specialist-agent`. The other routes are under [Install](#install): the Claude Code plugin marketplace, a manual copy or `AGENTS.md`.

### Is SEO Specialist Agent free?

Yes. It is licensed under Apache-2.0, so it can be used, changed and shared, in commercial work too.

</details>

<details>
<summary><b>Every install route</b></summary>

## Install

### 1. From the crew marketplace (all agents)

```text
/plugin marketplace add bhaweshtibrewal/ai-agents
/plugin install seo-specialist-agent@bhaweshtibrewal
```

### 2. From this repo alone

```text
/plugin marketplace add bhaweshtibrewal/seo-specialist-agent
/plugin install seo-specialist-agent@seo-specialist-agent
```

### 3. `npx skills add`

```bash
npx skills add bhaweshtibrewal/seo-specialist-agent
```

### 4. Manual copy

```bash
git clone https://github.com/bhaweshtibrewal/seo-specialist-agent
cp -R seo-specialist-agent/skills/seo-specialist-agent ~/.claude/skills/
```

For one project only, copy into `<project>/.claude/skills/` instead.

### 5. Codex, Gemini CLI, Cursor, Copilot and other agents

Copy `skills/seo-specialist-agent/` into `.agents/skills/` (one project) or `~/.agents/skills/` (all projects). The route for each
tool is under [Use it with](#use-it-with). An agent that does not load skills can follow `AGENTS.md`.

Installer commands change between versions. If one fails, check it against your tool's docs.

</details>

<details>
<summary><b>Repo layout and checks</b></summary>

## Repo layout

```text
skills/seo-specialist-agent/SKILL.md          the workflow (Agent Skills format)
skills/seo-specialist-agent/references/   playbooks, templates and checklists the skill loads on demand
skills/seo-specialist-agent/scripts/          standard-library helper scripts
tests/                            tests for the scripts (python3 -I tests/run_all.py)
AGENTS.md                         the same workflow for other agents
tools/check_repo.py               lint: leaks, ids, contact details, house style
.claude-plugin/plugin.json        plugin manifest
.claude-plugin/marketplace.json   single-plugin marketplace
.github/workflows/check.yml       CI: lint, skill format check, gitleaks
CHANGELOG.md                      release notes
assets/                           header, demo and social preview images
llms.txt                          a short map of this repo for coding agents
CITATION.cff                      how to cite this repo
.github/repo-meta.json            GitHub description and topics
```

## Checking the repo

```bash
export CHECK_BANNED_WORDS=path/to/banned-words.txt   # your own private list, one word per line, never committed
python3 tools/check_repo.py --generic   # --generic turns off checks that only apply to video-study repos
gitleaks detect --source .
pip install skills-ref && agentskills validate skills/seo-specialist-agent   # the skills-ref package installs agentskills
```

In CI the word list comes from the `CHECK_BANNED_WORDS` repo secret (the words themselves, one per line) and the
allow list from the `CHECK_ALLOW_PATTERNS` repo secret (one pattern per line).

</details>

## About the maker

Built by **Bhawesh Tibrewal**, an AI entrepreneur helping the world adapt to AI. His ventures:

- **[Xtarvrse](https://xtarvrse.com)**: starts and runs AI companies, one for each problem people face with AI.
- **[Quayutec](https://quayutec.com)**: one room where AI agents, tools and people work together.
- **[Xtarwall](https://xtarwall.com)**: agentic security for everything you ship.

Want help getting more from this skill, or a version tuned to your team? Connect with Bhawesh on
[LinkedIn](https://www.linkedin.com/in/bhaweshtibrewal), [GitHub](https://github.com/bhaweshtibrewal) or
[bhaweshtibrewal.com](https://bhaweshtibrewal.com).

## Licence

Apache License 2.0. See `LICENSE` and `NOTICE`. To cite this repo, use `CITATION.cff`.

SEO Specialist Agent, Copyright 2026 Bhawesh Tibrewal.

> **See every agent in Bhawesh Tibrewal's AI Crew:** [the crew hub](https://github.com/bhaweshtibrewal/ai-agents) · [the website with every agent](https://bhaweshtibrewal.com/ai-agents/)
