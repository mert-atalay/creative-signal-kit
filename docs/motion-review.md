# What we learned from Motion’s public tools

The useful question for a creative team is what should change in the next ad. Three separate kinds of evidence help answer it. A viewer can describe what appeared. An analyst can compare recorded results. A designer can propose a change. The kit keeps the three records separate so that an attractive execution never becomes its own proof of effectiveness.

This review concerns public materials available on 21 December 2026. Repository revisions below identify what was inspected. No private account data, prompts, course transcripts, media, API credentials or upstream code are bundled.

## Sources and provenance

| Source reviewed | Practical takeaway | Boundary |
|---|---|---|
| [Motion Creative plugin](https://github.com/Motion-Creative/motion-creative-plugin/tree/c9e97d1018741ca92de9be3009e46dfcf77215cf) | Start with workspace context, distinguish diagnosis from production, and keep a baseline for the next competitor scan. | MIT at the reviewed commit. The [Motion-Creative organization](https://github.com/Motion-Creative) is verified for motionapp.com. |
| [Creative strategy skills](https://github.com/motion-team/creative-strategy-skills/tree/8e467a3547dcd2118e4d08fa58099553677d52ff) | Treat the opening, the argument, the speaker and the visual format as different decisions. | MIT at this revision. The [publisher account](https://github.com/motion-team) identifies itself as a strategy team. It is a GitHub user, separate from the verified organization. |
| [Motion skills](https://github.com/Motion-Creative/skills/tree/5d031702c7b8c7bbc8ac1b2dee9378e6f9f53db6) | Make hooks, creator scripts and concept development callable on their own. | MIT at this revision. This kit supplies independently written prompts and exercises. |
| [Bootcamp index](https://github.com/Motion-Creative/bootcamp/tree/b66245b0ae532ec74718759c4410e29ee5e52ac3) | Teach a complete learning cycle, from a customer question to a production check and another test. | The repository notes missing sessions and no formal license. Read as a reference. |
| [SaaS Reverse](https://github.com/veyralabsgroup/saas-reverse/tree/d19430c0f0bdb6c9be694b3c08c1e2c43d05cedd) | Compare the actual product and destination with the advertising promise. | The README badge links to a missing license file at the reviewed revision. No app, crawler or source was imported. |

## Capability map

The [plugin catalogue](https://github.com/Motion-Creative/motion-creative-plugin/blob/c9e97d1018741ca92de9be3009e46dfcf77215cf/README.md) covers planning, creative, measurement and research. The mapping below describes how the kit tackles each job. A skill is a procedure for a person or an assistant. A command performs a local action. A provider requires its own access.

| Job in the reviewed material | Path through the kit | What still needs an external source or person |
|---|---|---|
| Brand context and customization | [Brand interview](../skills/brand-onboarding/SKILL.md), `onboard`, `doctor` | Confirm facts, rights, current offers and thresholds. |
| Morning briefing and weekly review | [Performance diagnosis](../skills/performance-diagnosis/SKILL.md) in daily or weekly mode, `analyze`, `watch` | Supply comparable, dated exports. No scheduled messaging. |
| Performance and individual ad analysis | [Creative board](board.md), [ad breakdown](../skills/ad-breakdown/SKILL.md), analyst packet | The board uses normalized daily results. Retention, demographic breakdowns, reach and platform-specific attribution need additional evidence. |
| Grouping ads by theme, hook, headline and format | [My ads](many-ads.md#whats-on-the-page) with a menu, `save-labels` with your assistant or [your own vision agent](many-ads.md#two-ways-to-label) | The kit has its own words and design for the groups. A person checks the labels the labeller wasn’t sure about, and those that differ between look-alike ads. |
| Creative variety, before an ad goes live | [Variety check](many-ads.md#variety-check) and [Check a new ad](many-ads.md#check-a-new-ad), `check-ad` | It compares your own ads. Meta doesn’t publish how it groups them. |
| Launch and comparative analysis | [New ads](many-ads.md#new-ads), [What works well](many-ads.md#what-works-well) and [What moved](many-ads.md#what-moved) in My ads, for [the days you choose](many-ads.md#choose-the-days-and-the-ads), `minimum-spend`, `good-cost` | The rule is on the page and you can change the amounts. It’s a hint from past spend, not a test. |
| Finding where an ad loses people | [What to change first](many-ads.md#what-to-change-first) on each ad | It compares four steps with your own ads of the same goal and kind. It gives no score, and it doesn’t know the reason. |
| Asking questions about the account | [Ask your ads](many-ads.md#ask-your-ads) with `ask-ads` | The kit works out the numbers and your assistant puts them in words. It answers a fixed list of questions. |
| Audience and review research | [Audience insight](../skills/audience-insight/SKILL.md) | Supply approved de-identified feedback with sampling context. |
| Concept workshop, idea generation and briefs | [Briefs](many-ads.md#briefs) from your own groups with `next-briefs`, [Brief synthesis](../skills/brief-synthesis/SKILL.md), [concept diversification](../skills/concept-diversification/SKILL.md), [portfolio](portfolio.md) | Each brief says what speaks for it and when it counts as good. Prove the premise and select what should go into production. |
| Iteration discovery | [Controlled iteration](../skills/controlled-iteration/SKILL.md), matched control checks | Deliver a controlled comparison and evaluate its result. |
| Hooks, voice and headline tactics | [Hook lab](../skills/hook-lab/SKILL.md), [strategy labels](taxonomy.md) | Review emerging language and actual audience fit. |
| Creator scripts and production formats | [Creator script](../skills/creator-script/SKILL.md), [storyboard](../skills/video-storyboard/SKILL.md), [stills](../skills/still-carousel/SKILL.md) | Record real testimony with permission. The kit does not render full videos. |
| Quality review and critique | [Editable rules](workflow.md), [creative critique](../skills/creative-critique/SKILL.md), [vision audit](vision-audit.md) | A person checks the actual claim, mark, safe region, rights and final export. |
| Competitor watch, brand comparison and industry patterns | [Dated watch](watch.md), [single-ad analysis](../skills/competitor-analysis/SKILL.md), [market patterns](../skills/market-patterns/SKILL.md) | Collect permitted inputs. Other advertisers’ revenue, results and budgets remain unknown. |
| Updating and customization | Versioned releases, [change history](../CHANGELOG.md) and [tests](../CONTRIBUTING.md) | Inspect changes and upgrade deliberately. No unattended self-updates. |

## Where the implementation diverges

**Do not turn persistence into performance.** The [competitor watch](https://github.com/Motion-Creative/motion-creative-plugin/blob/c9e97d1018741ca92de9be3009e46dfcf77215cf/Plugin/skills/competitor-watch/SKILL.md) suggests combining recent and older listings. That can broaden a sample. Two capped pulls cannot prove that everything in the middle was collected. Require a source-specific coverage check. Preserve every missed date and disclose partial capture.

**Check the denominator.** An advertiser running many versions can dominate listing counts. The kit also reports how many distinct advertisers show each feature, among those with evidence for that feature. Owned comparisons count local ads separately. No estimated budget is assigned to competitors.

**Separate tactic from interpretation.** A question can introduce a demonstration, a warning or a comparison. Those are distinct fields. Voice style describes words or delivery, never the speaker's personal traits. The awareness label describes what the opening assumes, never a viewer's actual knowledge. The [strategy codebook](../config/strategy-guide.json) explains ambiguous choices. The [research guide](diversification.md) distinguishes these local definitions from Meta's internal systems.

**Ask where the ad leads.** The [GitHub Copilot community example](https://github.com/github/awesome-copilot/blob/main/skills/competitor-ad-intelligence/SKILL.md) and [ad library analysis workflow](https://github.com/ScrapeCreators/social-media-research-skills/blob/main/skills/ad-library-teardown/SKILL.md) highlight destination, offer, format and hook. Preserve the observed destination category and any promise mismatch without copying their code, scraping private material or inferring an advertiser’s margins. [A separate snapshot project](https://github.com/subrotofbd/meta-competitor-intelligence) illustrates the value of retaining observation dates.

## If you already use Motion

Motion documents a read-only MCP service and its tool categories in the [official setup guide](https://help.motionapp.com/articles/5554437222-motion-mcp). It requires separate authentication. The public plugin and help pages describe how to request information. They do not expose an authenticated workspace’s exact vocabulary or a guarantee about live response shapes.

For an authorized host, start with the correct workspace. Resolve tracked competitors and ambiguous brands. Review creative listings, transcripts when available, and the workspace glossary. Keep the original identifiers in an approved private register. Enter the permitted observations through the [capture form](capture.md) or map them to the [watch contract](watch.md). The kit does not silently call Motion, subscribe to a trial, sync saved reports, send messages or migrate a customer’s library.

Choose a managed system for a hosted data connection and team reporting. Choose the kit when you need to change the vocabulary, inspect exactly why a label counted, evaluate a rule against independent examples or preserve an export you can reproduce. These are different operating choices. The work here does not establish superiority in a live benchmark.
