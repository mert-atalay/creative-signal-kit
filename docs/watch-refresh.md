# Refresh competitor reports from a local inbox

A colleague drops a finished, permitted capture into a private directory. The next refresh rebuilds the comparison and keeps earlier reports intact. The listener reads local files only. It never opens a competitor site, calls an API, sends a message or installs a background service.

## Run once

From the project root with the [Python environment active](commands.md#install-the-cli), choose three separate folders. Use your own [configured workspace](onboarding.md), a dedicated inbox and a separate reports folder. Create the inbox first. Keep one writer per reports folder.

```sh
python tools/watch_refresh.py --workspace private/brand --inbox private/captures --reports private/reports
```

This uses the same capture validation and reporting method as `kit.py watch --inbox`. Put only trusted watch captures or supported archive exports in the inbox. Save each under a new name so the next comparison still has its history. Write the file with a temporary suffix such as `.part`, close it and rename it to `.json` when complete. The tool reads direct, visible `.json` files. It skips nested folders and dotfiles and rejects symlink inputs.

- **updated** creates a dated folder with `index.html`, `intel.json` and `assignment.txt`. Open `private/reports/latest.html` and follow the link to the current report.
- **unchanged** means the validated report data matches the previous result. A reformatted input alone creates no new report.
- **empty** leaves the last valid report in place.
- **rejected** preserves the previous link. Check the newest file, annotations, scope and write access. A single invalid capture can prevent the next update. In single-run mode this exits with code 2.

The report digest describes the current validated observation set. A change may reflect source coverage. Ad visibility does not establish a campaign result.

## Keep watching while the command runs

Append `--interval 60` to check every minute until you press **Ctrl+C**. The foreground loop retries after rejected inputs. It prints a status when it changes. Reload the local pointer to open a newer report. Any external collection, file transfer or scheduling requires your own separately authorized workflow.

Use `--notes private/notes.json` for reviewed archive annotations and `--country US` to filter supplied observations by country. To compare your own verified inventory, supply `--own-batch private/verified-batch.json --country US --market northport --objective consideration` with your actual country, configured market and objective. Keep annotations and inventory outside the inbox and reports directory. Use a dedicated reports folder for each workspace and scope.

Share only approved extracts. The report files may include internal annotations even when a browser filter hides them. Review [the research guide](field-research.md) before turning a pattern into a test.
