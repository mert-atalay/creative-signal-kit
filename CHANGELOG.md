# Changelog

## 1.8.0 · 2027-01-01

- **[Drop a new ad on the page](docs/many-ads.md#drop-a-new-ad-on-the-page).** `desk` opens My ads with a place for pictures or a video and their words. It runs the same check as `check-ad`, on your computer only. You can change the words or the picture of a saved draft there too. If nobody knows yet whether you may use a picture, the draft says so.
- **Two ways to test the kit itself.** [A small pilot](docs/pilot.md) with made-up ads, a form and the rules for when to stop. And [the same assistant with and without the kit](docs/with-and-without.md), with twelve made-up questions. In a first small run, Claude got 11 of 12 right both ways. Nobody has taken part in the pilot yet.
- **[A clear answer needs enough results](docs/many-ads.md#what-works-well).** An ad works well or costs more only if the gap is at least 20% and it’s at least 90% sure to be real. Otherwise it’s “Not clear yet”, and the answer says which way it leans. Each ad shows its own answer on its card and its page, and **All ads** has a button for the ones to watch.
- **A label no longer “works well”.** One big ad could carry a whole group. Now each group counts how its ads do by themselves. It’s “worth a test” if at least five ads can be compared, most are in the cheaper half, and together they cost at least 20% less. The same goes for shared words, the table of themes and looks, `ask-ads works` and the proof of a brief. The same ad in several places counts once.
- **[A brief fixes its test before the ad runs](docs/brief-results.md#before-the-ad-runs).** It says from how many results on the answer is clear, and keeps the numbers it compares with, the days and how long to wait for late results. An outcome that luck can explain is `inconclusive`. Briefs you chose earlier keep their own rule.
- **[What you learned](docs/brief-results.md#when-you-make-the-next-brief) is a page in My ads.** Each test is a card: worked, missed, not clear, or no longer counted. A new brief names the tests it uses, and warns you if one of them changes. You can take back a wrong result with `--withdraw`.
- **[Check a new ad](docs/many-ads.md#check-a-new-ad) answers six questions.** Is it really different, what is it like, why, what to change, what to keep, and what to test next. Only a reading of two ads decides. Labels and files find the ads to read. Your assistant can look at all your pictures on numbered sheets with `--look-at-all`, so it also finds the same photo in another design. `compare-ads … --remember` keeps a whole reading without an opening form.
- **[How often are the labels right?](docs/evaluation.md#measure-your-own-labels)** `check-labels` makes a page for two people who judge up to 100 of your ads without seeing any label. Then it counts for each label what was right, wrong or left open, and counts finding two similar ads apart from judging them.
- **[One short question after the labels](docs/many-ads.md#labels-you-check).** A careful assistant is often not sure enough, and then most groups stayed empty. Now it asks you once about the customer questions, audiences and themes it isn’t sure of, and one yes settles them all. A yes counts only for the ads you were asked about, so an ad that joined them later is asked about again. What you don’t know stays open, and nobody asks for it again. If there are more than twelve, the kit says what comes after them. My ads and “Start” name this step first, and count what ads say only for the ads with clear labels.
- **[An offer that stands in the picture and in the text](docs/vision.md#amount-evidence) is no longer refused.** A line that repeats it goes under `not_terms`. If a line there names another saving, or something that can limit the offer, such as a minimum order, a date or “for members”, a person answers one question about it. A person can confirm the offer of a video that nobody watched in full.
- **A “no” to a label works at once.** A label that waits for your yes can get its right value without a yes first, one ad at a time. Before, the wrong label had to count for a moment.
- **Offers in the words shops use.** A German “3. Kurs” or “24. Dezember” no longer ends a sentence, and the number of a discount code is no amount. If a label sets words of the offer’s own sentence aside, a person is asked and the question names the words. A condition that the ad repeats with another star isn’t asked about again, and if an amount lacks its star, the reason shows how to copy it. A mistake that the assistant can correct is named before the sound of a video that nobody heard. For a new ad, `offer_to_fix` says why its offer isn’t compared yet.
- **The same ad once more is the answer.** If a new ad has the same file and the same words as one you loaded, nobody has to read or label anything for it, and no other reading pushes that ad down the list. If only the button differs, or if it’s a new ad you checked already, the answer says that. If loaded ads can’t be checked because a label waits for a yes, the reply lists those questions and no longer asks for labels that are there. A new ad that you check later no longer opens a finished answer again once somebody looked at both.
- **The next test starts from an ad that works well.** If several ads get the same answer, the kit names the one with clear good results to run next to, and the words that differ too. An ad with the same headline under other post text is named.
- **Pictures for other places are named.** Whoever labels an ad or looks at all your pictures now hears if the ad may have another picture in stories or elsewhere, and where the file is.
- **Fair spend for ads that began later.** An ad that ran only a part of the days is no longer said to get little spend, or more than before.
- **[Words from a product catalog](docs/many-ads.md#what-the-kit-does-with-each-ad).** In an ad from a catalog, your files have only the name of the field, such as `{{product.name}}`. The kit no longer takes that for the words of the ad. It says so, and goes by the picture.
- **Topics from your own ads.** `save-topics` without a file lists what your loaded ads say and the form for customer questions, audiences and themes. For a video it names the stills, because the post text leaves out what the video says.
- **Two videos that start the same way are named.** Their preview pictures can differ, so Variety check counted them as two different ads. Once both have stills, the page and `ask-ads alike` name them and say how long the same pictures go on.
- **Videos have a picture.** Once a video has stills, My ads and the board show one of them. The form for labels names the stills of each video, or the command that makes them.
- **Ads in any language on Windows.** The kit answers in UTF-8 there too. Before, a letter such as “ş” or “Ω” in the name of an ad could stop a command, curly quotes arrived broken in your assistant, and a local Hermes stopped at such words.
- **Say “Start”.** One command, `start`, finds your workspace, says where you are and gives one next step. Your assistant no longer has to read a long guide first, and it can go on where you stopped.
- **[Brand rules without editing a file](docs/onboarding.md#add-or-change-your-rules-later).** `brand-rules` adds forbidden words, approved promises, buttons and voice at any time. It shows the change first, and names the loaded ads that break it.
- **Ideas start from an ad.** An empty box becomes an idea next to an ad that works well by itself, and the idea names it.
- **[What Meta says](docs/meta-signals.md).** With your own Meta API access, `meta-signals` or `load-ads --meta-signals` asks Meta for its own signals about variety and tired ads. My ads and `ask-ads meta` show them next to the kit’s view, with the field, the level, the days and the reading date. A label or score stays Meta’s own word, because Meta doesn’t publish what counts as good. A value about an ad set is never shown as one about its ads. If Meta gives nothing, the page says why, and everything else works as before. This is tested with made-up answers only.
- **Hermes never stops a review.** An Advanced review is complete and saved before Hermes is asked. If Hermes is missing, broken, slow or gives an answer that isn’t allowed, you get the same review. Only the suggestion is missing, and you can repeat only that step. A review without its suggestion now also counts as an earlier reading for the next pair.
- **[Advanced comes with Hermes](docs/levels.md#agentic).** You decide once, in onboarding or with `harness init --adviser`. Each preview names the advice step and the most it can cost. `--main-only` leaves it out for one job. Older setups, jobs and approvals keep their meaning and their cost. There, advice still needs `--hermes`.
- **Before you update,** let waiting Advanced reviews finish. A review that an older version approved doesn’t run in this one. It sends nothing, says that the kit changed, and you approve it again.
- **You can see [what happened to the suggestion](docs/always-on.md#check-the-suggestion).** Status, health and the board tell “ready”, “not set up”, “doesn’t answer” and “not permitted” apart. `harness health` names the last job that worked and counts idle model calls. `harness status RUN_ID` lists each step with its model, tokens, cost, time and state.
- **[Advice in the hosted service](docs/hosted.md#advice-from-hermes).** A grant says with one versioned field whether advice is permitted. A grant without it works and costs as before. An unclear advice receipt no longer blocks the next pair. `/cancel` and `/health` are new, and there is a separate image with Hermes.
- **[Easy gets a suggestion without Hermes](docs/levels.md#easy).** The walkthrough prints two commands that show the form and attach a prepared answer. They work offline.
- **[What people see first](docs/many-ads.md#what-people-see-first).** `check-ad --in-order` goes through a carousel card by card, or through stills of a video’s first 3 seconds, and gives one thing to test next. It names ads that start the same way, and `--transcript` adds the spoken words from a file. A part nobody saw or heard is named, and until somebody has, the ad isn’t called a distinct concept.
- **[The same photo in another cut](docs/many-ads.md#one-photo-in-two-ads).** `check-ad` now finds a photo that was cut, mirrored, recolored, put in another design or used as the start of a video. It names that ad as the next one to read, and doesn’t call the new one a distinct concept before somebody did.
- **[The closest ads are read first](docs/many-ads.md#check-a-new-ad).** An ad can be close without the same photo, such as the same collection in another room. Whoever looks at all your pictures now names the one to three that come closest, and the new ad doesn’t count as a distinct concept before somebody read them, or while an ad that shares one of its cards is unread. The kit adds ads that share rare words with the new one. Videos with stills are on the sheets too.
- **Shorter steps when your assistant checks an ad.** The reply starts with the answer and the next step, `run_next` is the exact command for what is still open, and an ad that was read leaves the list.
- **[Luck among many ads](docs/many-ads.md#ask-your-ads) is in the first sentence.** “Which ads should I stop?” and “Which could get more money?” now say which ads would also stand out among all of yours, and which ones you should only watch. If a list is much longer than luck makes it, the answer says that too, and about how many of its ads luck alone can put there.
- **[A picture without words](docs/many-ads.md#check-a-new-ad) no longer leaves the check of a new ad open.** The look and the whole ads decide, and a new promise counts only if the new ad shows it at once. If two readings don’t agree about the look, it stays open until two more readers have looked at the openings by themselves. The page says for each pair what it still waits for.
- **[This week](docs/many-ads.md#ask-your-ads) in at most five lines.** `ask-ads week` and the top of My ads name what clearly changed in cost, one ad to look at for stopping or for more money, a test that is due, one thing to make, and what your numbers lack. The more ads you have, the clearer one has to be, because luck alone makes one of many stand out. If nothing is clear, it says so and names the ad that comes closest. It says which days it’s about, and if they’re old.
- **[Offers and claims of a new ad](docs/many-ads.md#offers-and-claims).** `check-ad` shows each price, discount, deadline, superlative and promise next to its sentence: covered by an approved claim, without a source, or against a brand rule. It also names a date that is over, another offer than in the closest ad, and an amount that may lack its condition. For savings, gifts and last days it also knows the usual words in seven other languages.
- **[A connection for an app without a terminal](docs/connections.md#an-app-without-a-terminal).** `mcp` answers the same questions about one workspace over the Model Context Protocol. It is off until you add it, and it only reads.

## 1.7.0 · 2026-12-29

- Compare first impressions separately from the full customer benefit. Similar openings with different or unknown benefits no longer raise a duplicate flag. A second reader can withhold a decision on either axis.
- Review audiences, topics, invitations, incentives and timing with [source-linked observations](docs/message-review.md). My ads shows missing inspections, review status, product disagreements and a separate delivery calendar.
- Keep verified individual fields visible on partial observations. Check offer terms, exact excerpts and missing amounts before grouping. Incomplete timing evidence stays out of confirmed evergreen labels.
- Keep earlier readings and measured results attached to their original revisions. Guard against timezone changes and conflicting daily ownership. Report missing counts separately from observed zero.
- Use Easy with an assistant, Advanced with an authorized project, or optional Hermes for suggestions. A stored comparison stays available when optional advice fails.
- Resume a confirmed quota refusal on the same run. Preserve earlier responses and hold ambiguous charges. The optional private worker uses compressed checkpoints. [Drain and upgrade both services together](docs/hosted.md#checkpoint-compatibility).

This update includes the work planned for 1.6.2. The kit does not automatically suppress, buy or publish ads. The hosted adapter remains a pilot. No compatibility with an ad platform’s internal ranking is claimed.

## 1.6.1 · 2026-12-24

This version is about numbers and answers you can trust. It adds no new page.

- **Unknown stays unknown.** An empty column no longer hides one with numbers, an empty spend cell no longer looks like a drop, and two columns that both have numbers stop the import. A spend or a number of results that your files don’t give is called unknown, or “at least” if only some days have it. That holds before you confirm, in My ads and in every answer. Zeros next to empty cells are unknown too, and clicks count on days without impressions. A share then counts the known spend, and an ad with a day missing has no share. It never shows as 0%. If one open day keeps an ad out of the average, [the page names the day](docs/many-ads.md#leads-purchases-and-what-one-costs).
- **An edited ad gets only its own results.** `ask-ads`, briefs and “more money” go by the version that runs now. `ad-001-v2` is only that version, and `ad-001-v1` the first one. `stop` and `more` never name an ad for what an earlier version did, and a brief can’t use that as its proof. Without a known status, no ad is named to stop. The four steps of an ad and the video numbers also use only the days of one format and length.
- **The page and the command say the same.** If you set what a result may cost, both say “near your goal” and not “about average”. `ask-ads` has `--running no`, and the kinds `mixed` and `by-placement`. A share is a part of the same total everywhere, so a group no longer has 55% on the page and 54% in an answer. The command shown on the page has every choice you made. Two campaigns or ads with one name stay apart.
- **[Who runs now](docs/many-ads.md#choose-the-days-and-the-ads) has a date.** An older file no longer makes a stopped ad run again. A status word that the kit doesn’t know is asked about.
- **[Check a new ad](docs/many-ads.md#check-a-new-ad) gives today’s answer** and says how many of your ads it could check. “New idea” now needs all of them. Otherwise it says “No match in 10 of 12 ads” and names the rest. It compares every card of a carousel, says so if it can’t compare a video’s look, and starts with another new ad that is nearly the same. “The same idea” now needs the question, the audience and the reason, clear in both ads. One shared question is called just that. New ads are compared two at a time with one answer for both, and shared words alone make no twin. If two ads have nearly the same words, the answer names the ones that differ, such as “free” and “not free”. It no longer claims that they say the same. The Headlines page names such words too, because a row adds up the results of both ads.
- **Labels stay with the words and pictures they were made for.** The question, the audience and the reason need the ad’s exact words, or the picture. Only whole words in the right order count, from the field that the label names, so “we can” isn’t in “we can’t”. Every quote is looked up, in every kind of quotation marks, and an amount with its sign: “20%” isn’t “$20”. Labels for an earlier version are refused, and a correction clears your yes to the old ones. Whoever writes label files adds the `code` from the list. Labels you already saved stay.
- **[A brief keeps what its cost counts](docs/many-ads.md#briefs):** the result, the rule, the currency and the amount. It warns you if you count something else later. A click target from ads with different goals is refused.
- **The right file and the right link.** The exact file name comes first, and two similar names count as missing. A link you corrected in `to-fix.csv` stays until a newer file brings one that is new since then. It also wins over the `ads.csv` you load with it, and so does a name or campaign you corrected. An older file no longer brings back an ad’s old name, campaign, goal or placements. It only fills in what is still empty, and of two older files the later one counts.
- **The order of your files doesn’t matter.** A new export that shows the same as before counts as seen that day, so an older file can’t undo it. If an ad went from one text to another and back, those are three versions, and none gets the results of another.
- **Too early means days with results.** One day with leads and a month without them is one day. My ads, the board, `ask-ads` and briefs name no winner until more than 7 days have the result you count, unless you set your own amount.
- **Numbers stay as the ad shows them.** “2½ hours”, “$29⁹⁹” and “3 100% cotton aprons” are never put together as “21/2”, “$2999” or “3100%”. An answer shows the ad’s own signs, “> 8” and “< 8” differ with any space, and a quote needs the number as it stands there.
- **Safe cells.** A text that starts with `=`, `+`, `-` or `@` gets an apostrophe in the sheets the kit writes, so a spreadsheet doesn’t run it. The kit takes it off again, and leaves an apostrophe of your own.
- **The [benchmark](docs/benchmark.md#read-the-results) shows usable answers** next to all answers. Its coverage check now uses the usable ones.

## 1.6.0 · 2026-12-23

- **Choose the days and the ads on every page.** [One bar](docs/many-ads.md#choose-the-days-and-the-ads) picks the last 7, 14 or 30 days or your own dates, a campaign, a kind, or only running ads. All numbers follow, and the days before stand next to them.
- **Ask your ads.** Say “Which ads should I stop?” or “What changed?”. [The new command `ask-ads`](docs/many-ads.md#ask-your-ads) works out the answer, so your assistant doesn’t add up a table by itself.
- **What to change first.** Each ad’s page follows people from the first seconds to the result and [names the weakest step](docs/many-ads.md#what-to-change-first), next to your own ads of the same goal and kind. For videos it shows how far people watched. The video numbers are tested with simulated replies, not on a real ad account.
- **New ads** counts [the ads you started](docs/many-ads.md#new-ads), week by week, how many got enough spend to judge, and how many of those cost your average or less per result. `good-cost` sets what a result may cost you. Then that counts instead.
- **More about each group.** A group’s page splits its ads by their other labels and counts the ones you started each month.
- **Which message works with which look.** The [Variety check](docs/many-ads.md#variety-check) puts your themes next to your visual formats. An empty box next to one that works becomes an idea, with what speaks for it and against it.
- **The same words.** The Headlines page adds up ads that share a headline or a post text.
- **What moved** also lists ads whose cost per result went up or down by 20% or more.
- **Briefs have a finish line.** [Each one says](docs/many-ads.md#briefs) which number it should move, when to look, what is good, and what to change first if it fails. The best reason comes first, and a brief names what works for you, with its cost. Briefs you saved before stay as they are.
- **Fixed:** an ad or a group could be called **Costs more** although its cost was fine. The rule also counted spend on days without a number of results. The cost next to it was right.
- **Fixed:** days that nobody loaded counted as days without spend. So ads looked stopped or new after a gap. The page now names the missing days and doesn’t compare across them.
- **Fixed:** in files without a Status column, no ad looked like it was running. Now the page says that your files don’t tell.
- **Fixed:** a cost of less than a cent showed as 0.00.
- **Fixed:** an ad that somebody edited showed its picture twice in some lists.
- **Fixed:** an ad whose spend grew by exactly 20% was missing from What moved, though the guide says it’s listed.

## 1.5.0 · 2026-12-23

- **Check a new ad before you publish it.** Say “Check my new ad” and give your assistant the picture and the words. My ads shows [the closest ads you already have](docs/many-ads.md#check-a-new-ad) and says if the new one is almost the same ad, a new look, a new message or a new idea. `check-ad` is the command. It compares your own ads. It isn’t a score from Meta, and it can’t promise how Meta will see the ad. [Open the example](https://mert-atalay.github.io/creative-signal-kit/my-ads.html#new).
- **Two ways to label, and the kit asks once.** The easy way is the assistant you already use. The advanced way is [your own vision agent](docs/many-ads.md#two-ways-to-label), with a Gemini key or one you host. You can change it with `save-labels --with`. A workspace that already has labels keeps the way it used.
- **Look-alike ads get the same labels.** The Labels page shows where nearly the same ads were labelled differently. [You choose once](docs/many-ads.md#labels-you-check), or say that they differ for a reason.
- A new ad you check goes first when your Gemini agent labels ads.
- **Clearer instructions for whoever labels.** An unsure label now goes to you with a number, and isn’t left out. `save-labels` names the ads that aren’t ready and the ones without a clear customer question. It also writes the whole list to `ads/to-label.json`.

## 1.4.0 · 2026-12-23

- **My ads has a menu.** After you load your ads, the page puts them in groups: [themes, customer questions, audiences, hooks, headlines, formats and more](docs/many-ads.md#whats-on-the-page). Each group shows its spend, its results and what one cost. [Open the example](https://mert-atalay.github.io/creative-signal-kit/my-ads.html).
- **Each group says how it’s doing**: works well, about average, costs more, or too early to say. [The rule](docs/many-ads.md#what-works-well) is on the page, and `minimum-spend` sets how much a group has to spend first. It’s a hint, not proof.
- **What moved** lists ads that are new, growing, dropping or stopped, ads with a good cost and little spend, and ads with a high cost and a lot of spend.
- **Not tried yet.** Each page lists what none of your ads does, with a plain sentence for each.
- **More pages** under More: what people know, story, who speaks, what’s on the screen, and landing pages. The kit saves a landing page without the part of the link that follows people.
- **A longer label list** for loaded ads, with 42 hooks and 34 visual formats. It’s the strategy list with ten more choices, such as meme, vlog, quiz and giveaway, as `strategy-v2`. Workspaces and labels that use `strategy-v1` stay as they are.
- **Variety check** looks at pictures and messages apart. It shows which ads look or say almost the same, and a table of customer questions and audiences with the share of spend and the gaps. It isn’t a score from Meta.
- **Briefs.** Say “Suggest my next briefs”, and your assistant writes three to five ideas from your own groups with `next-briefs`. The kit refuses an idea that says and shows the same as an ad you ran. You choose which ones to make. Nothing gets made before that.
- Labels that your assistant wasn’t sure about are on the Labels page with the ads’ pictures. One answer counts for all of them. You can also use your own vision agent, with Gemini or one you host yourself.
- **The draft editor is in development and off by default.** Loaded ads no longer open in a template. To try it, add `--with-editor` to `board` or `portfolio`.
- The board uses the real names of your campaigns, ad sets and ads. The start page shows four steps for loaded ads, and the rest is folded away.
- **Load my ads.** Say it to your coding assistant, and [it loads your Meta ads](docs/many-ads.md#load-your-meta-ads) with their pictures, words and results. You choose between Meta’s connector in your AI app (MCP) and your own Meta API access, and connect once. You don’t need a brand setup first.
- With your own API access, you paste your token in [one private file](docs/meta.md#save-it-once) on your computer, never in a chat. The kit only reads from Meta. This route is tested with simulated replies.
- My ads and the board show **leads or purchases and what one cost**. You pick one result, and it counts by one rule, 7 days after a click. [A missing number never counts as zero](docs/many-ads.md#leads-purchases-and-what-one-costs) without proof.
- An ad with other picture shapes for stories and other places stays one ad. If a shape looks like another picture, you can say it’s the same idea.
- Meta’s connector gives a quick look at 20 ads and 7 days. A week never names a winner. In Codex, use your own API access.
- `save-topics` adds customer questions, audiences and themes from your own ads, just before the labels.
- [How long a Meta token lasts](docs/meta.md#how-long-a-token-lasts) depends on its kind. The guide said about 60 days for all of them.
- [Bring in many ads at once](docs/many-ads.md#with-your-own-folder) from a folder, without code or an API key. Put their words, pictures and results in one folder and run `add-ads`. The first run saves nothing. It shows what it found, so you can compare it with Ads Manager. If it stops halfway, run it again and it carries on.
- My ads lists what each ad still needs. Pictures stay hidden until you say you may use them. You fill the gaps in one sheet.
- An ad you edit later keeps its old version, and its results are split at the day of the change. Newer results replace older ones for the same day.
- `save-labels` needs no batch file for these ads. My ads and the board show the labels straight away.
- [The prompt for Meta’s connector](docs/many-ads.md#let-metas-connector-make-the-folder) makes the same folder from your AI app. The connector still isn’t part of the kit. This way was tested on one real ad account, in Claude Code.

## 1.3.0 · 2026-12-22

- Start without past ads. Setup now asks if you’re making a new ad or comparing ads you already ran, says what each needs, and opens the workspace on that step. A new ad gets [`brief.html`](docs/onboarding.md#review-what-changed), one page for whoever designs it.
- Let a coding assistant [label many ads](docs/vision.md#let-an-assistant-label-many-ads) and save them with one command, `save-labels`, without an API key. It lists the words, pictures and choices, checks every label and saves all of them or none. It leaves out the brief and the results, which could sway the labels.
- Label two ads with an AI chat and keep the labels, without an API key. The [campaign form](docs/first-campaign.md#2--prepare-the-two-ads) copies a prompt with your own audiences, needs and themes in it. Paste the answer back, and [the form checks it](docs/vision.md#bring-a-chats-answer-into-the-kit) against your lists and your ad’s words. What it can’t check stays out until a person picks.
- The form asks before it uses an answer that looks like another ad’s. The record says which chat it was and which labels a person picked.
- The campaign form checks the language code. Current browsers were ignoring that rule. If something is missing, it points to the first ad with the problem.
- A form or campaign file made with an earlier version still works. [Make a fresh form](docs/history-upgrades.md#what-you-can-change-in-place) to get the new part. You can add colours, change the voice or rename an audience after you saved a campaign file from the new form.
- The start page lists what to do next. Once you have results, it counts how many ads have labels. `match` says the same before it saves anything. `pages` [builds the start page again](docs/history-upgrades.md#what-you-can-change-in-place) after you change your settings. An older workspace gets the new pages the same way. If you changed a page yourself, your version is kept in `earlier-pages`.
- Setup asks for three to five customer questions, and says so once if a list has only one. You can add more until your first results. Colours are optional, and you can add them later without losing history.
- [Three ways to get your results from Meta](docs/meta.md), with their limits: a CSV, Meta’s own connector in your AI app, or your own developer access. The kit doesn’t include Meta’s connector.
- Assistants [ask first](skills/start/SKILL.md) what you want to do and what you have. They show every answer they took from a document and wait for a yes before they create anything.
- Error messages say where the problem is and how to fix it. If a page can’t show a picture, the message says which one and why. If your CSV has an empty cell, Import results says which number is missing and where to look it up. Pages say ad version, ad idea and logo in place of internal names. The learning page lists each task once and keeps ads that still collect results, or that ended too early, apart. A confidence figure is called the labeller’s own estimate.

## 1.2.0 · 2026-12-22

- See what the [vision agent](https://mert-atalay.github.io/creative-signal-kit/#vision) found in an ad, and where. The front page shows a real AI reply for one made-up ad, with boxes on the picture, a quote for each label and a mark on the ones it wasn’t sure about. The [saved reply](examples/vision/bike.json) passes the kit’s own checks.
- Try it on your own ad without an API key. [Copy one prompt](examples/vision/prompt.txt) into an AI chat that takes pictures. It asks for the same 13 labels, and a test keeps its choices the same as the kit’s. The five-skill pack includes it.
- The front page and README list [what you need](README.md#what-you-need) for four ways to use the kit. Three of them need no API key.

## 1.1.0 · 2026-12-22

- Check two ads for luck on the [front page](https://mert-atalay.github.io/creative-signal-kit/#check). Type in spend, leads and qualified leads to see how often two identical ads would give a result that unusual, and how many leads would settle it. Everything is calculated in the browser.
- The compare window shows the same reading under its chart. It gives no verdict on combined campaigns or on ads from different locations, where luck is not the only other explanation. It says so when the export names no campaign or the ads ran on different days.
- The [campaign example](docs/case.md#why-the-combined-result-reverses) now uses realistic costs per qualified inquiry. The lead inside each campaign passes the luck check. `python examples/board/build.py` rebuilds it.
- Choose the metric a board opens on with `board --metric`, for example `cost_per_qualified_inquiry`. The [comparison](skills/compare/SKILL.md) and [diagnosis](skills/performance-diagnosis/SKILL.md) skills ask for a luck reading before naming a winner.
- Links to the demo show a title and a picture when shared. The demo and README say who made the kit.

## 1.0.3 · 2026-12-22

- [Try the demo](https://mert-atalay.github.io/creative-signal-kit/) to compare qualified inquiries, see a ranking reversal and trace a reviewed decision. The site uses reviewed fictional examples only.
- Start with [five Markdown skills](skills/README.md#five-core-skills) or [your own CSV](docs/first-campaign.md). Four installed actions and 13 extended skills remain available. Codex checkout discovery includes all 22 shortcuts.
- Route usage requests to the [assistant guide](docs/assistant-guide.md), organize the [documentation](docs/index.md) and show six core commands first in CLI help. Existing command names and engine behaviour are unchanged.
- Validate demo folder and archive permissions, links, skill discovery and both marketplace manifests. Keep the demo deployment separate from private workspaces.

## 1.0.2 · 2026-12-22

- Install Creative Signal Kit from one repository in [Claude Code or Codex](docs/agent-quickstart.md). Both load the same 22 canonical skills.
- Open the offline case or follow four actions across three steps, from brand setup through preflight and campaign comparisons to the next brief.
- Generate optional, checkout-local Codex shortcuts without symbolic links. Validate the shared instructions, plugin metadata, skill headers and release versions together.
- Existing workspaces, CLI commands, provider permissions and engine behaviour remain unchanged. No MCP service or startup hook is installed.

## 1.0.1 · 2026-12-22

- Separate campaign, ad-set and comparison groups at ingestion and in evidence, reporting and memory. The [campaign example](docs/board.md#when-the-overall-ranking-reverses) shows how pooled totals can reverse the order.
- Preserve sources beyond the five visible memory matches. Check active inbox problems and stale decisions across workspace routes. Report saved decisions separately from dashboard failures.
- Validate Gemini multipart answers, retain reported token counts and apply the active vocabulary. Keep late video evidence out of opening labels and recommendations.
- Support JPEG, PNG and WebP stills with new visual and joint embedding spaces. [Upgrade guidance](docs/history-upgrades.md#moving-from-100-to-101) covers older vectors, video records and ungrouped exports.
- Handle sparse Meta exports with explicit date-specific evidence. Preserve missing values as unknown by default.
- Mark synthetic portfolios consistently and make the demo ZIP readable under shared hosting. Add a project lockfile, hashed pip exports, lint, dependency and release checks. See the [dependency advisory and update procedure](CONTRIBUTING.md).

## 1.0.0 · 2026-12-22

- Start a [two-ad campaign](docs/first-campaign.md) with original files, manual evidence or optional Gemini tagging. Review coverage separately from delivery. Inspect missing evidence on the learning dashboard.
- [Map daily CSVs](docs/import-wizard.md) locally, reconcile totals and inspect excluded rows before importing. [Check connections](docs/connections.md) without generating creative.
- Retain reviewed guidance across unchanged re-exports. Daily corrections, stale evidence and differing scopes still require review. Rejected imports block decision writes. Receipts distinguish a saved decision from a failed dashboard refresh.
- Correct display labels and voice without invalidating history. [Upgrade an earlier workspace](docs/history-upgrades.md) before editing its original settings.
- Check offline demo links and verify packaged content against a reviewed manifest. Existing local HTML files need regeneration to display new controls.

## 0.9.0 · 2026-12-21

- Automatically import daily exports from a local workspace folder, deduplicate repeated inputs and preserve source corrections. A separate optional read-only Meta command can feed verified delivery.
- Apply relevant memory to creative briefs, copy and background requests. Preserve customer inputs and log which guidance was considered. Existing dashboards need regeneration to show editor guidance.
- Review next tests, human outcomes, decisions, memory use, performance and imports in a new learning dashboard. Download a decision, verify it and import it into the matching workspace.
- Keep existing SQLite history with a matching workspace and settings snapshot. [Read the upgrade and setup guide](docs/learning.md).

## 0.8.0 · 2026-12-21

- Compare two ads on one chart, inspect individual days with a pointer, touch or keyboard and change the metric inside the comparison. Percentage charts offer a zero baseline when the range is fitted.
- Show selected and prior periods together. Align totals and keep missing observations separate from zero.
- Improve editing on smaller devices, make table rows selectable and keep selected-ad actions accessible while scrolling.
- Update delivery, evidence history and benchmark reports with labelled bars and responsive layouts. Add browser regression and automated accessibility checks.

Regenerate old HTML exports to get these improvements. Existing inputs and reporting contracts are unchanged.

## 0.7.0 · 2026-12-21

- Explore a Strategy vocabulary with 26 whole-ad fields, 15 visual fields and definitions for hooks, mechanisms, voice and creative treatment. Existing Compact and Full workspaces retain their vocabulary.
- Compare competitor snapshots, inspect observations and report unknown coverage. Build independent challenges from supported patterns without importing external ads into your own results.
- Add a local capture form, a foreground inbox listener, a scoped EU listing exporter and a reviewed transfer for permitted external creative labels.
- Add ten original planning and research skills. The full library now contains 18. Review the [capability comparison](docs/motion-review.md) for provider boundaries.
- For existing teams, preserve the original batches and plan a separate evaluation before re-tagging with Strategy.

## 0.6.0 · 2026-12-21

- Browse all supplied ads by topic, opening and market. Inspect evidence, export a selection and create a scoped brief before an ad has delivery data.
- Check observations for missing intervals and incompatible evidence. Compare the actual message, proof, opening and reused cards. Test thresholds on labelled pairs without changing policy.
- Preview and confirm opt-in Gemini tagging for a batch. Create editable static designs from local inputs or optional generated copy and backgrounds.
- Rebuild old reports to use the current evidence checks. For legacy observation history [replay original inputs into a new database](docs/ledger.md#reading-a-history-created-before-06). Keep synthetic observations in the demo workspace.

## 0.5.0 · 2026-12-21

### Try it

- Start with an offline decision about two fictional ads. Switch the outcome, compare both versions and edit the detail ad. The workflow map also opens each task separately.
- Run `uv run kit.py launch` or check local tooling with `uv run kit.py doctor --html private/setup.html`.
- Review one permitted image with `first-ad`. Use `match` to inspect exact delivery links, excluded rows, dates, currency and timezone before confirming a new board.

### Trust the result

- Group selection now edits only the visible ads. Draft IDs reserve space for all existing revisions in the supplied inventory, including unmeasured versions.
- Objective filters apply to actual delivery as well as intent. JSONL includes snapshot metadata, evidence and versioned references.
- Repeated tagging trials accept a complete, active-only inventory. Stable identifiers preserve multilingual audience and theme labels. Sending display labels to vision requires an explicit choice.
- Browser regression tests, a cross-platform test workflow and a separate synthetic demo package accompany the release.

### Updating from earlier versions

Regenerate old HTML reports to pick up editor fixes. Re-export scoped history and rebuild any downstream index that used older packets. JSONL readers should handle `snapshot` and `evidence` records and use `stream_version`. Retain earlier snapshots for historical references. Existing brand IDs remain valid.

## 0.4.0

Added a bulk draft editor, design handoffs and dated history for humans and assistants.

## 0.3.0

Connected the brand interview to brief preparation, review and reporting.

## 0.2.0

Added performance comparisons, onboarding examples and model calibration tools.

## Initial release

Local preflight, vision observations and daily delivery analysis.
