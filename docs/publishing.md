# Publish the fictional demo

The [live site](https://mert-atalay.github.io/creative-signal-kit/) contains only the reviewed demo files. It runs in the browser. No hosted workspace, client data, API keys or analytics integration are required. Never open real client files in a public demo. Use a local checkout for your own data.

## Review before publishing

1. Use a clean checkout. Review the inputs listed in [the packager](../tools/package_demo.py) and [hash manifest](../tools/demo_manifest.json), including embedded media, exports and the five Markdown skills. Keep customer material and generated workspaces outside the checkout.
2. Run [the release checks](../CONTRIBUTING.md#test-and-package-a-release). A manifest mismatch requires a review. Never approve unknown files automatically. The packager refuses linked inputs or an existing destination.
3. Use this fresh output directory for a local rehearsal.

```sh
python tools/package_demo.py dist/demo
python -m http.server 8080 --bind 127.0.0.1 --directory dist/demo/site
```

Open the local address. Switch from clicks to qualified inquiries, open the campaign comparison and select **All groups**, then trace a reviewed decision in Learning. Check the links on a narrow screen. Stop the server after the review.

## Deploy

Select **GitHub Actions** as the Pages source under the repository’s Pages settings. From **Actions → Publish fictional demo**, run the workflow manually on the public main branch. Authenticated maintainers can also run `gh workflow run pages.yml --ref main`. Review the deployment URL in the workflow summary. Forks should update the example site URLs to their own host.

The [workflow](../.github/workflows/pages.yml) builds a new site, checks links and permissions and uploads only `dist/demo/site`. It never receives a private workspace. Pull requests and ordinary pushes cannot publish the site. Only the deployment job has Pages write access. Public demo files are readable at mode 0644 and directories at 0755 on POSIX. No client file permissions change.

## Verify the release

Open the deployed site while signed out. Check the cost switch, campaign warning, reviewed outcome and [five-skill ZIP](https://mert-atalay.github.io/creative-signal-kit/five-skills.zip). Extract the offline archive separately and repeat the tour. Verify release checksums and the exact tag before announcing. For rollback, restore the last reviewed inputs on main, verify them and run the workflow again.
