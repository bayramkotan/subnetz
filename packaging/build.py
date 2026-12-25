"""Portable desktop build: pip install . pyinstaller pillow && python packaging/build.py
Result: dist/subnetz-<version>-<system>-<machine>.zip (Windows, macOS) or .tar.gz (Linux)."""
import pathlib
import platform
import shutil
import subprocess
import sys

from subnetz import __version__

ROOT = pathlib.Path(__file__).resolve().parents[1]
system = {"Windows": "windows", "Darwin": "macos"}.get(platform.system(), "linux")
icon = ROOT / "packaging" / ("icon.ico" if system == "windows" else "icon.png")
# run outside the repository root so that the installed package with the compiled engine is collected
work = ROOT / "build"
work.mkdir(exist_ok=True)
subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed", "--name", "subnetz",
                "--icon", str(icon), "--collect-data", "subnetz", "--hidden-import", "subnetz._engine",
                "--exclude-module", "tkinter", "--exclude-module", "PySide6.QtNetwork", "--exclude-module", "PySide6.QtQml",
                "--exclude-module", "PySide6.QtQuick", "--distpath", str(ROOT / "dist"), "--workpath", str(work),
                "--specpath", str(work), str(ROOT / "packaging" / "subnetz_app.py")], check=True, cwd=work)
dist = ROOT / "dist"
folder = "subnetz.app" if system == "macos" else "subnetz"
if system == "macos":
    # keeps the links inside the bundle, which a plain zip would turn into copies
    out = dist / f"subnetz-{__version__}-macos-{platform.machine().lower()}.zip"
    subprocess.run(["ditto", "-c", "-k", "--keepParent", str(dist / folder), str(out)], check=True)
else:
    out = shutil.make_archive(str(dist / f"subnetz-{__version__}-{system}-{platform.machine().lower()}"),
                              "zip" if system == "windows" else "gztar", dist, folder)
print(out)
