# Both executables use one dependency directory, including Playwright and Chromium.
from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, collect_submodules, copy_metadata

source = Path(SPECPATH)
project = source.parents[1]
icon = project / "resources" / "ef_icon.ico"
datas = [
    (str(icon), "endfield_helper/resources"),
    (str(project / "endfield_helper/config/config.example.toml"), "endfield_helper/config"),
    *collect_data_files("textual"),
    *copy_metadata("endfield-helper"),
]
# Textual's widget registry imports some widget modules by name at runtime.
widgets = collect_submodules("textual.widgets")

def analyze(entry):
    return Analysis(
        [str(source / entry)],
        pathex=[str(project)],
        datas=datas,
        hiddenimports=widgets,
    )

def launcher(analysis, name, *, console):
    return EXE(
        PYZ(analysis.pure),
        analysis.scripts,
        [],
        exclude_binaries=True,
        name=name,
        console=console,
        icon=str(icon),
        upx=False,
    )

cli = analyze("console.py")
gui = analyze("gui.py")
bundle = COLLECT(
    launcher(cli, "endfield-helper", console=True),
    launcher(gui, "endfield-helper-gui", console=False),
    cli.binaries,
    cli.datas,
    gui.binaries,
    gui.datas,
    upx=False,
    name="Endfield Helper",
)
