# Record a competitor observation

Open [the sample form](../examples/capture.html) in a browser after extracting the demo. It starts with a fictional example. Add a second ad, leave coverage partial and choose **Download snapshot**. Nothing is uploaded.

To use a real source, generate a private form from your [own workspace](onboarding.md). Run the following command from the full kit after [installation](commands.md#install-the-cli).

```sh
python kit.py --workspace private/my-brand watch-form --output private/form.html
```

Open `private/form.html` locally. Keep the form private. It contains the workspace ID, taxonomy version and choices, including audience, customer need and theme IDs. It excludes private descriptions, names, claim texts and credentials. Regenerate it when your label set changes.

## One file per observation date and search

1. **Set the scope.** Choose one advertiser alias, source, two-letter country code, date and filter key. Use the same key when the selection criteria stay the same. Give changed filters a new key. Partial coverage is the default.
2. **Identify the listing.** Assign a neutral alias. Reuse that alias when you see the same listing again. Choose **Unknown** unless the source explicitly gives its status. If only the listing was visible, clear **Include an observation** to keep just the alias and status.
3. **Record evidence.** Keep the original source in your own authorized register. Enter a short reference alias and one sentence in your own words. Describe the opening, action or proof you could actually see. Omit names, contact details, original ad copy and links.
4. **Tag only supported fields.** Use **Skip** for fields you did not assess. Use **Unclear** when you checked but could not tell. Labels depend on the selected taxonomy. [Check the field guide](taxonomy.md) for difficult distinctions.
5. **Save the set together.** Add every ad in this observation to this form. Check complete coverage only if you inspected every listing matching the stated filter. Download the final JSON file before leaving the page. Keep only the final version of this scope and day in your watch folder.

## Compare two dates

Save the files together in a dedicated local folder. Choose a new output path every time.

```sh
python kit.py --workspace private/my-brand watch --inbox private/sightings --output private/review-sightings
```

Open `private/review-sightings/index.html`. The reader validates the files together and rejects conflicting records for the same scope and day. A missing listing may reflect the source or sample. Duration and repeated sightings alone do not establish results. Use [the research guide](field-research.md) to turn an observation into a test of your own.

This manual form records sightings only. API snapshots use the [archive workflow](archive-export.md) and its own source and scope rules.
