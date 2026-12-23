# Dashboard audit · 0.8.0

Review date 21 December 2026. The tests use the fictional Driftloom batch, its [daily records](../examples/board/delivery.csv) and controlled test fixtures. This report concerns the offline product. It makes no claims about live providers, advertising impact or permission to publish.

## What changed

| Finding | Correction | Reproduction |
|---|---|---|
| Independent scales made two small plots misleading. | Both ads now use the same dates, units and vertical scale. Each has its own marker shape. | Open the [comparison](../examples/board.html#compare-example) locally. Switch the metric and inspect the daily table. |
| Oversized previews pushed the comparison below the fold. | Place the two totals and compact previews above a common chart. Click an image to enlarge it. | [Desktop](comparison-preview.png) · [Phone](comparison-mobile.png) |
| Small movements filled the full height of every miniature chart. | Miniatures use a common ceiling and zero baseline within the displayed set. Larger percentage charts show the axis and offer a zero-baseline toggle when fitted. | In the [board](board.md), choose outbound CTR and select Start at zero. |
| A blank result and a zero could be easy to confuse. | Missing days and undefined ratios break the curve. A genuine zero stays on the axis. A lone day has one marker. | The chart regression suite tests an absent day, zero denominator, blank outcomes and a separate one-day currency scope. |
| Editing controls and long labels overlapped on small screens. | Keep the action bar available, use ad names for switching drafts and hide unavailable card controls. | The editor is in development. Build a board with `--with-editor`, compare two ads, open Edit both drafts and switch from the preview to the form. |
| Tables overflowed on phones. | Delivery, context and benchmark rows use compact layouts with labelled values. | [Delivery](metrics-preview.png) · [History](context-preview.png) · [Benchmark](benchmark-preview.png) |

## Visual choices

The design uses the existing editorial style. Georgia headings distinguish the report from the numbers. The performance board uses Avenir Next or a local fallback for data, with tabular numerals. Dark green anchors the selected metric. Green circles and copper squares identify the two ads. The chart is the only place where an interaction changes the visible day. Gaps and the exact totals stay available without relying on colour or animation.

## Verification and limits

- [Chart tests](../tests/trends_browser.cjs) compare the two daily cost series to the source CSV, check resizing, keyboard controls, touch, filtering, missing days, isolated observations and scope changes.
- [Editor tests](../tests/studio_browser.cjs) build their own pages with the editor on. They exercise controls, bulk edits and focus on desktop and phone-sized viewports.
- [Delivery checks](../tests/metrics_browser.cjs) verify the mobile tables, charts and disclosures.
- [Accessibility checks](../tests/accessibility_browser.cjs) now apply automated WCAG checks to 26 browser states, including the learning dashboard, at widths of 390 and 1366 CSS pixels. No violations were reported in the local scan. Browser interaction checks use Chromium. They do not certify accessibility or replace testing with assistive technologies and physical devices.

See [the test commands](../CONTRIBUTING.md#test-and-package-a-release). Regenerate prior HTML snapshots from your permitted inputs to update the interface. Reports still contain all supplied data regardless of filters.
