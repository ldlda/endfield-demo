# Endfield Helper

A browser sign-in helper for Arknights: Endfield, with a Textual setup workspace in progress.

## Run the workspace

```powershell
uv sync
uv run endfield-helper
```

The workspace starts with a real Endfield task. Install Chromium with `uv run playwright install chromium` before running it. Use Log in to open the selected profile. After signing in and closing the browser, choose Run now to claim. Choose the `mock` automation when adding or editing a task to try the interface without opening a browser. The Profiles tab supports adding and editing saved browser identities: name, browser data directory, and Chrome profile directory. Its forms only change settings; they do not create or move browser files. Renaming preserves profile IDs and existing task links. Changing browser paths selects different login data, and profiles cannot be edited while an action is using them.

Add/edit task forms let you choose a name, automation, and saved profile. Add task preselects an automation or profile when only one is available. Starting from the Profiles tab preselects that specific profile. Profile and task edits keep IDs stable. Press Ctrl+S to save them to an open TOML file before closing the app.

Select a task in the sidebar to see its actions and optional automation controls. Mock tasks display a scenario dropdown and simulate Run now and Log in. Real Endfield tasks use the selected browser profile.

You can also launch it with `uv run python -m endfield_helper.ui.app`.

## Configuration model

- A **Profile** describes a saved identity: its label, browser user-data directory, and Chrome subprofile directory.
- A **Task** references one profile and one automation implementation, such as `endfield`.
- A **Schedule** can reference any number of tasks through `task_ids`. Edit the relationship from either Tasks or Schedule. Older schedules with a single `task_id` still load.

Profiles contain the browser settings Endfield needs today. The automation interprets those settings; the UI never chooses a different identity implicitly.

Launch with `uv run endfield-helper` to open your per-user workspace. The first launch creates a starter TOML file under `%LOCALAPPDATA%\endfield-helper` on Windows, `~/Library/Application Support/endfield-helper` on macOS, or `$XDG_CONFIG_HOME/endfield-helper` on Linux (`~/.config/endfield-helper` by default). Info shows the active file.

Use `--config path/to/config.toml` to open another workspace, or `--in-memory` for a scratch session. Relative profile data directories in TOML resolve against the file’s parent. Press `Ctrl+S` to write edits back to that file. CLI commands use the same per-user config when you omit `--config`.

The first launch copies the checked-in [example config](endfield_helper/config/config.example.toml), including its sample schedule. You can copy it elsewhere to customize another workspace. Use `schedule register` to register it with Windows.

```powershell
uv run endfield-helper --config path/to/config.toml
```

To run one configured task without opening the TUI, use its ID from TOML:

```sh
uv run endfield-helper --config path/to/config.toml run endfield-main
```

The command runs the claim using the task's configured profile. It exits with 0 for success or an already claimed reward, 1 for a failed claim or required login, 2 for invalid arguments or configuration, and 130 when interrupted. Use the TUI's **Log in** action to authenticate the profile.

On Windows, launch `endfield-helper-gui.exe` to open the workspace in the default terminal host. For a background task, use `endfield-helper-gui.exe --config path/to/config.toml run endfield-main`. The `run` command does not open a terminal and writes to `%LOCALAPPDATA%/endfield-helper/logs/tasks.log` when no stderr is available.

The workspace shows automation reports in its **Logs** tab and in-app flyouts. Add `--notify` after `run` to enable ordinary desktop notifications for a CLI or background run. Windows controls when to show their banners.

Choose a theme in **Settings → UI** or from Textual’s command palette. Ctrl+S saves the theme in the open TOML file under `[ui]`.

Choose a daily local time for each schedule. The editor’s “Run task as soon as possible after a scheduled start is missed” checkbox sets `catch_up` and starts unchecked for new schedules. Omit the retry section to wait for the next scheduled run after failure. If you enable retries, count is the number of additional attempts, with a positive whole-second delay between them.

Save schedule edits with Ctrl+S. On Windows, choose **Register with Windows…** in **Schedule → Overview**, then select the linked tasks. **Validate** asks Windows Task Scheduler to check their definitions without creating entries. **Register** creates one entry per selected task. From the CLI, `schedule preview` shows the launch actions and `schedule register` submits them.

```powershell
uv run endfield-helper --config config.toml schedule register evening
uv run endfield-helper --config config.toml schedule register evening endfield-main
```

Omit the task IDs to register all linked tasks. Add `--validate-only` to check the definitions with Windows before registering. Each entry runs for the signed-in user. If an entry already exists, registration reports it and continues with the other selected tasks. Existing flat schedule records must move `kind` and `at` under `timing` and explicitly choose `catch_up`.

After saving edits, run `uv run endfield-helper --config config.toml schedule update evening` to apply them to Windows. The update preserves whether the entry is enabled and replaces the other Windows task settings with the generated definition. For a schedule with multiple linked tasks, add the task ID after the schedule ID in both `update` and `status`.

Run `uv run endfield-helper --config config.toml schedule status evening` to read the state and run history summary from Windows. Add `--xml` to see the effective actions, triggers, and settings stored in Task Scheduler.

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

### Windows portable build

`uv build` produces the installable Python wheel and source archive through Hatchling.

From the checkout, run `pwsh -File packaging/windows/build.ps1`. The build uses the locked Python dependencies and includes the matching Chromium build. It produces `dist/endfield-helper-windows.zip` and the unpacked `dist/Endfield Helper` folder. Both launchers need the `_internal` directory.

Open `endfield-helper.exe` for the workspace or CLI. Pass `--config path/to/config.toml` to open a saved workspace. Task Scheduler uses `endfield-helper-gui.exe` from the same folder. Keep the bundle at a stable path once you register tasks.

On GitHub, run **Actions → Release Windows bundle → Run workflow** on `main`. The workflow builds the portable ZIP and attaches it to a GitHub Release tagged with the version from `pyproject.toml` (for example, `v0.1.0`).

### Code layout

- `config/`: TOML loading and saving.
- `tasks/`, `profiles/`, and `schedules/`: each feature's saved records, Textual page, and editor where available.
- `app/`: the shared app model, cross-feature ID lookups, and automation setup.
- `cli.py`: the workspace and task-run command line.
- `automations/endfield/`: the Playwright workflow and workspace adapter.
- `reporting/`: the automation report interface, logs, and flyout delivery.
- `automations/mock.py`: simulated automation behavior.
- `ui/app.py`: application shell.
- `ui/pages/`: workspace-wide tabs such as Info and Settings.
- `ui/components/`: optional automation controls supplied by the UI; automation implementations do not import Textual.
- `signin.py`: compatibility entry point for existing scheduled tasks.

Local experiments live in the ignored `random shit/` directory.

## Copyright

Project code is dual-licensed under MIT or Apache-2.0; see `LICENSE`.
The Arknights: Endfield icon is a third-party asset excluded from those licenses.
