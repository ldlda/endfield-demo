# Endfield Helper

Claim Arknights: Endfield sign-in rewards from a terminal workspace, the command line, or Windows Task Scheduler. Each task uses a saved browser profile, so you can keep accounts signed in separately.

![Tasks tab showing the starter Endfield task with Run now and Log in actions](docs/images/tasks.svg)

## Get started

**Portable Windows build.** Download `endfield-helper-windows.zip` from Releases, extract the whole folder, and open `endfield-helper.exe`. Chromium is included. Keep the folder in a stable location if you plan to register scheduled tasks.

**From source.** From the checkout, run:

```sh
uv sync --locked
uv run endfield-helper install-browser
uv run endfield-helper
```

1. In **Tasks**, select **Endfield — Main account** and choose **Log in**.
2. Sign in when Chromium opens, then close the browser window. The workspace keeps the session in that task’s browser profile.
3. Choose **Run now** to claim. Open **Logs** to see what happened.

Press **Ctrl+S** to save workspace edits and **q** to quit.

### Install as a uv tool

From the checkout, install the commands into an isolated environment managed by uv:

```sh
uv tool install .
endfield-helper install-browser
endfield-helper
```

If uv says its tool directory is missing from PATH, run `uv tool update-shell` and open a new terminal. Use `endfield-helper` directly for the CLI examples below.

## Schedule a daily claim on Windows

1. In **Schedule**, select **Evening sign-in** or add a schedule. Set the local time, linked tasks, and any retry or missed-start settings.
2. Apply the edit and press **Ctrl+S** to save.
3. In **Schedule → Overview**, choose **Register with Windows…** and select the tasks. **Validate** asks Windows to check their definitions without creating entries. **Register** creates one entry per selected task.

![Schedule tab showing linked tasks, retry settings, and the Windows Register and Update buttons](docs/images/schedule.svg)

The entries appear under **Task Scheduler Library → Endfield Helper** and run while you’re signed in. If you edit a registered schedule, save it, then use **Update in Windows…** in **Schedule → Overview**. Select the entries to update and confirm. Updates preserve whether each entry is enabled.

To stop a task from running on a schedule, look up its Windows entry with `schedule status SCHEDULE_ID TASK_ID` before unlinking it, then remove the entry in Task Scheduler. Unlinking only changes the saved workspace.

## Command line

These examples use the starter IDs. In the portable build, replace `uv run endfield-helper` with `.\endfield-helper.exe` in PowerShell.

```powershell
uv run endfield-helper run endfield-main
uv run endfield-helper schedule preview evening
uv run endfield-helper schedule register evening --validate-only
uv run endfield-helper schedule register evening
uv run endfield-helper schedule status evening
uv run endfield-helper schedule update evening
```

- Add task IDs after the schedule ID to register a subset. `status` and `update` take one task ID when the schedule has multiple linked tasks. Add `--xml` to `status` to inspect the definition stored by Windows.
- `run` uses the saved browser session. If it reports that login is required, use **Log in** in the workspace. Add `--notify` to get desktop notifications.
- Scheduled runs use `endfield-helper-gui.exe` to avoid opening a terminal. On Windows, background task logs go to `%LOCALAPPDATA%\endfield-helper\logs\tasks.log` when stderr is unavailable.

## Config and browser profiles

The first launch copies the [example TOML](endfield_helper/config/config.example.toml) into your per-user config directory. **Info** shows the active config path.

| Platform | Default config |
| --- | --- |
| Windows | `%LOCALAPPDATA%\endfield-helper\config.toml` |
| macOS | `~/Library/Application Support/endfield-helper/config.toml` |
| Linux | `$XDG_CONFIG_HOME/endfield-helper/config.toml`, with `~/.config` as the fallback root |

Put `--config PATH` before the command to select another TOML file. Launch with `--in-memory` for a scratch workspace.

A **profile** selects a browser data directory and a Chrome profile within it, usually `Default`. A **task** picks a profile and an automation. A **schedule** sets a daily time and can link several tasks. Relative browser data paths resolve against the saved TOML file’s parent directory. Create another profile and task for each additional account.

## Build and release

```sh
uv build
pwsh -File packaging/windows/build.ps1
```

`uv build` produces the Python wheel and source archive. Run the script on Windows with PowerShell 7.4 or newer to build the portable folder and ZIP under `dist/`.

On GitHub, run **Actions → Release Windows bundle → Run workflow** on `main`. The [workflow](.github/workflows/release-windows.yml) builds the ZIP and publishes it to the release tag derived from the version in `pyproject.toml`.

The workspace shell is in [`ui/`](endfield_helper/ui), the browser workflow is in [`automations/endfield/`](endfield_helper/automations/endfield), and the scheduler interface and Windows backend are in [`schedules/`](endfield_helper/schedules). Use the `mock` automation to exercise the workspace without opening a browser.

## Existing standalone installs

`uv run playwright-demo --manual-login` and `uv run playwright-demo --unattended` still use the standalone browser session. On Windows, existing scheduled tasks can keep using `akef-signin.exe --unattended`.

Set `LDA_CHROME_DATA_DIR` to the **parent** of the standalone `chrome-data-dir`. Workspace tasks use the paths saved in their profiles. When the standalone launcher has no console stream on Windows, it writes to `%LOCALAPPDATA%\endfield-helper\logs\signin.log`.

## License

Project code is dual-licensed under MIT or Apache-2.0. See [LICENSE](LICENSE). The Arknights: Endfield icon is a third-party asset excluded from those licenses.
