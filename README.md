# Endfield Helper

A browser sign-in helper for Arknights: Endfield, with a Textual setup workspace in progress.

## Run the workspace

```powershell
uv sync
uv run endfield-helper
```

The workspace starts with a real Endfield task. Install Chromium with `uv run playwright install chromium` before running it. Use Log in to open the selected profile, then close the browser to retry the claim. Choose the `mock` automation when adding or editing a task to try the interface without opening a browser. The Profiles tab supports adding and editing saved browser identities: name, browser data directory, and Chrome profile directory. Its forms only change settings; they do not create or move browser files. Renaming preserves profile IDs and existing task links. Changing browser paths selects different login data, and profiles cannot be edited while an action is using them.

Add/edit task forms let you choose a name, automation, and saved profile. New tasks require explicit automation and profile choices. Profile and task edits update the in-memory configuration, keep IDs stable, and are discarded when the app closes.

Select a task in the sidebar to see its actions and optional automation controls. Mock tasks display a scenario dropdown; automations without extra controls display no such widget. Mock tasks simulate Run now and Log in. Real Endfield tasks use the selected browser profile. Schedule editing, configuration saving, and scheduler integration are still to come.

You can also launch it with `uv run python -m endfield_helper.ui.app`.

## Configuration model

- A **Profile** describes a saved identity: its label, browser user-data directory, and Chrome subprofile directory.
- A **Task** references one profile and one automation implementation, such as `endfield`.
- A **Schedule** references one task. Several schedules can reference the same task; tasks can also run manually with no schedule.

Profiles contain the browser settings Endfield needs today. The automation interprets those settings; the UI never chooses a different identity implicitly.

Configuration records round-trip through TOML. The workspace currently opens a sample configuration; it does not automatically load a config file yet. `Config.load(path)` resolves relative data directories against that file's parent, independent of the process working directory.

```toml
[[profiles]]
id = "main"
name = "Main account"
data_dir = "browser-data/main"
directory = "Default"

[[tasks]]
id = "endfield-main"
name = "Endfield — Main account"
automation_id = "endfield"
profile_id = "main"

[[schedules]]
id = "evening"
name = "Evening sign-in"
task_id = "endfield-main"
catch_up = true

[schedules.timing]
kind = "daily"
at = "23:00:10"

[schedules.retry]
count = 47
delay_seconds = 1800
```

The time and retry values above are examples, not selected defaults. A schedule requires an explicit daily local time and catch-up choice. Catch-up means one run when available after missing one or more scheduled runs. Omit the retry section to wait for the next scheduled run after failure; otherwise, count is the number of additional attempts, with a positive whole-second delay between them.

Saving a schedule does not register it with an operating-system scheduler. Execution of these policies is deferred to the Windows/systemd integrations. Existing flat schedule records must move `kind` and `at` under `timing` and explicitly choose `catch_up`.

## Run the existing browser workflow

The standalone sign-in workflow still runs independently of the mock workspace and its configuration:

```powershell
uv run playwright install chromium
uv run playwright-demo --manual-login
uv run playwright-demo --unattended
```

`--manual-login` opens a browser for authentication. `--unattended` claims headlessly and exits nonzero if login is required. The flags are mutually exclusive. Ctrl+C cleans up and returns exit code 130.

The legacy workflow uses the project's `chrome-data-dir` and its default Chrome profile. Its existing `LDA_CHROME_DATA_DIR` environment override selects the parent directory under which `chrome-data-dir` is stored. The new Profile records are not connected to this workflow yet.

### Windows Task Scheduler

For an existing manual setup, choose the schedule explicitly and use:

- Program: the absolute path to `.venv\Scripts\akef-signin.exe`.
- Arguments: `--unattended`.

This Windows entry point does not allocate a console window. When no console stream is available, logs go to `%LOCALAPPDATA%\endfield-helper\logs\signin.log`. Launch the login flow manually before scheduling unattended claims.

Keep the checkout and virtual environment at a stable location. After moving the project, run `uv sync` and update the scheduled action's executable path. Choose missed-run, wake, battery, and retry settings yourself; the setup workspace does not manage them yet.

## Development

- `config.py`: TOML parsing and reference validation.
- `tasks.py`: profile/task/schedule records, automation interface, and app model.
- `indexing.py`: shared ID lookups and reference validation for config and runtime.
- `automations/mock.py`: simulated automation behavior.
- `ui/app.py`: application shell.
- `ui/pages/`: one module per tab and its interactions.
- `ui/screens/`: dialogs and whole-screen interaction flows.
- `ui/components/`: optional automation controls supplied by the UI; automation implementations do not import Textual.
- `browser_workflow.py`: the Playwright workflow and standalone CLI.
- `signin.py`: compatibility entry point for existing scheduled tasks.

Local experiments live in the ignored `random shit/` directory.

## Copyright

Project code is dual-licensed under MIT or Apache-2.0; see `LICENSE`.
The Arknights: Endfield icon is a third-party asset excluded from those licenses.
