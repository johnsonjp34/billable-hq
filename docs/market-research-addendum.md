# Market Research Addendum — Hard Numbers Pass

Date: 2 August 2026. Supplements the initial validation in `Billable-Product-Briefing.docx`.
All GitHub figures pulled live from the GitHub REST API on this date; HN figures from the
Algolia HN Search API.

## 1. Competitor repositories (GitHub API, verified)

| Repo | Stars | Forks | License | Last push | Created | Reading |
|---|---|---|---|---|---|---|
| [ccusage/ccusage](https://github.com/ccusage/ccusage) | 17,680 | 773 | custom | 2026-08-02 | 2025-05-29 | Dominant, but cost/tokens only — not billable time |
| [Maciek-roboblog/Claude-Code-Usage-Monitor](https://github.com/Maciek-roboblog/Claude-Code-Usage-Monitor) | 8,573 | 447 | MIT | 2026-07-05 | 2025-06-19 | Real-time quota/cost monitor — same lane as ccusage |
| [wakatime/claude-code-wakatime](https://github.com/wakatime/claude-code-wakatime) | 88 | 15 | BSD-3 | 2026-07-11 | 2025-08-06 | The serious commercial incumbent (hosted dashboard, $14/mo Premium w/ invoices) |
| [martinambrus/claude_timings_wrapper](https://github.com/martinambrus/claude_timings_wrapper) | 10 | 2 | MIT | 2026-06-05 | 2026-03-11 | PTY wrapper; idle/typing/agent split; no billing layer |
| [RemoteCTO/claude-code-timelog](https://github.com/RemoteCTO/claude-code-timelog) | 5 | 0 | Apache-2.0 | **2026-02-13** | 2026-02-12 | Direct competitor, dormant ~6 months (pushed for 2 days, never again) |
| [adynato/protimer](https://github.com/adynato/protimer) | 1 | — | MIT | 2026-04-22 | — | **See §3 — the most instructive data point found** |

Long tail of near-zero-star attempts at this exact idea (GitHub search
"claude code time tracking billable"): `AISupplyGuy/claude-code-time-tracker` (0★,
billable time + Google Docs sync), `Alex-Zeo/chronos` (0★, "automated time-tracking &
billing engine — tracks Claude Code sessions"), `vikrantjain/time-tracker` (0★,
"wall-clock time per project for per-customer billing"), `moomooskycow/clauditor` (3★).

**Interpretation.** At least six independent builders identified this pain since
Feb 2026. None has cracked 10 stars. The problem is validated; distribution — not code —
is the entire game. This mirrors the bank-statement-converter saturation risk exactly,
and is the strongest argument for (a) shipping the best-in-class free plugin fast and
loudly, and (b) putting defensibility in the hosted layer and billing-policy depth,
never in the hook code.

## 2. Anthropic feature-request graveyard (GitHub API, verified)

| Issue | State | 👍 | Comments | Created | Last activity |
|---|---|---|---|---|---|
| [#34803](https://github.com/anthropics/claude-code/issues/34803) Per-project cumulative usage (tokens, cost, time) | **closed — not planned** | 0 | 5 | 2026-03-16 | 2026-07-19 |
| [#33978](https://github.com/anthropics/claude-code/issues/33978) Built-in `claude usage` analytics (consolidates 10+ issues) | open | 10 | 18 | 2026-03-13 | 2026-07-08 |
| [#18550](https://github.com/anthropics/claude-code/issues/18550) Automatic cost tracking & reporting | **closed — not planned** | 8 | 11 | 2026-01-16 | 2026-06-16 |
| [#47196](https://github.com/anthropics/claude-code/issues/47196) CLI billing access "for client billing reconciliation" | **closed — not planned** | 0 | 2 | 2026-04-13 | 2026-04-24 |
| [#56629](https://github.com/anthropics/claude-code/issues/56629) Session cost for claude.ai-authed enterprise users | **closed — not planned** | 1 | 1 | 2026-05-06 | 2026-06-03 |

Four of five closed "not planned." Engagement per issue is modest (0–10 reactions) —
demand is broad but shallow on the tracker; the louder signal is the number of
duplicates (#33978 alone consolidates 10+).

**Correction to the earlier brief:** Anthropic is NOT absent from analytics. Team and
Enterprise claude.ai plans now include an org [analytics dashboard](https://support.claude.com/en/articles/12157520-claude-code-usage-analytics)
(active devs, sessions, cost per commit, productivity estimates), and
[individual usage analytics](https://support.claude.com/en/articles/12883420-view-usage-analytics-for-team-and-enterprise-plans)
default-on from 11 July 2026. What remains uncovered — and where every closure above
points — is **client-side billing**: clients, hourly rates, billable-time policy,
invoices, audit trails. That is admin spend tooling vs. practitioner revenue tooling.
The niche narrows to freelancers/agencies, which was the target anyway, but the moat
against "Anthropic ships it" is thinner than the first brief implied for anything that
smells like *usage analytics*. Stay strictly on the *billing* side of the line.

## 3. The ProTimer case study (strongest single validation signal)

[adynato/protimer](https://github.com/adynato/protimer) — a desktop app doing almost
exactly Billable's spec: automatic tracking when Claude Code is active per project
directory, hourly rates per project, **PDF invoice generation**, 100% local,
"no cloud, no authentication, no subscription." Built by a contractor for their own
billing; they state they intended to develop it commercially, then wound down their
contracting business and open-sourced it (Feb 2026), explicitly inviting others to
"build on, modify, or commercialize."

Why this matters (per the original kill-criteria doctrine, an abandoned incumbent
beats an empty field):
- A real practitioner had this exact pain badly enough to build rates + invoices.
- They saw commercial potential before life circumstances killed it.
- It failed on **founder attrition**, not product-market rejection — 1 star also shows
  it never found distribution.
- Architecture lesson: it's a heavyweight desktop app (Bun toolchain, SQLite, its own
  UI). Billable's zero-install plugin (hooks + stdlib Python) is a materially lower
  adoption barrier for the same job.

## 4. Demand-side discourse (HN Algolia API, verified)

"Billable hours + AI" stories recur steadily but never break out: six stories
2024–2026, all ≤6 points ([46174397](https://news.ycombinator.com/item?id=46174397),
[44903205](https://news.ycombinator.com/item?id=44903205),
[42561623](https://news.ycombinator.com/item?id=42561623),
[46986205](https://news.ycombinator.com/item?id=46986205)). An
[Ask HN on agency pricing under AI](https://news.ycombinator.com/item?id=47231886)
(Mar 2026) got 1 point. A [Show HN for a calendar-based billable-hours tool](https://news.ycombinator.com/item?id=47353840)
(Mar 2026) got 3 points.

**Interpretation.** The theme has persistent low-grade presence, not virality. A
Show HN should be framed around the *engineering* hook (how do you honestly measure
billable time when three agents work in parallel?) rather than the billing hook —
measurement-honesty is the HN-compatible angle. Expect directories, Reddit, and search
to outperform HN for this product.

## 5. Pricing comparables (willingness-to-pay anchors)

| Tool | Relevant tier | Price | Invoicing? |
|---|---|---|---|
| [Clockify](https://clockify.me/blog/apps-tools/clockify-vs-toggl-vs-harvest/) | Standard | $5.49/user/mo | Yes |
| [Toggl Track](https://www.jobbers.io/best-time-tracking-apps-for-freelancers-2026-toggl-vs-harvest-vs-clockify-compared/) | Starter | ~$9/user/mo | No (exports only) |
| [Harvest](https://www.operating.app/blog-posts/harvest-alternatives-price-increase) | Teams | $9/seat/mo (2026 price increase) | Yes, from tracked time |
| [WakaTime](https://wakatime.com/pricing) | Premium | $14/mo | Yes, from code stats |

The generic market clears at **$5–14/user/mo**, and every tool with invoicing sits at
$5.49+. This validates the briefing's Solo target of **$9/mo** (mid-pack, undercuts
WakaTime, matches Harvest) and Team at **$19/seat** (justifiable only via
agency-specific value: cross-staff client rollups, exports, evidence trails). Toggl's
lack of invoicing at $9 shows invoice generation is a real tier-differentiator.

## 6. Revised risk picture

1. **Distribution, not cloning, is the binding risk.** Six near-zero-star clones prove
   code is cheap here. Win = README/SEO + directories + being the one with tests,
   overlap-correct math, and an audit story.
2. **Anthropic risk is asymmetric by feature.** Usage/cost analytics: high risk (already
   shipping for orgs). Client billing/invoices/rates: low risk (four "not planned"
   closures; invoicing is far off-strategy). Keep the product identity strictly
   "billing," never "analytics."
3. **WakaTime remains the incumbent to position against**, and the local-first/NDA
   wedge still holds — nothing found this pass weakens it.
4. **HN is a secondary channel** for this product; plan the launch around GitHub
   search terms, plugin directories, and r/ClaudeCode instead.

## Still unverified

- Reddit-native thread engagement (search engines surfaced no indexable r/ClaudeAI or
  r/freelance threads matching billing + Claude Code; Reddit's search opacity, not
  necessarily absence).
- Discord demand threads (not publicly indexable).
- Actual conversion of free plugin users → paid hosted tier (only a waitlist test
  answers this).
- WakaTime's Claude Code MAU (stars ≠ installs; no public install counter exists).
