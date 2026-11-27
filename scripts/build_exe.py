from __future__ import annotations

import os
import shutil
import subprocess
import zipfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
WORKSPACE_ROOT = PROJECT_ROOT.parent

API_DIR = PROJECT_ROOT / "src" / "app" / "api"
API_BACKUP_DIR = PROJECT_ROOT / "packaging" / "_tmp_api_backup"
STATIC_OUT_DIR = PROJECT_ROOT / "out"
WEB_BUNDLE_ZIP = PROJECT_ROOT / "packaging" / "webbundle.zip"
ICO_PATH = PROJECT_ROOT / "packaging" / "Grimoreworth.ico"
CS_SOURCE = PROJECT_ROOT / "packaging" / "GrimoreworthLauncher.cs"

DIST_EXE = PROJECT_ROOT / "dist" / "Grimoreworth.exe"
ROOT_EXE = WORKSPACE_ROOT / "Grimoreworth.exe"

CSC_PATH = Path(r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe")


def build_static_export() -> None:
    print("[1/4] Building Next.js static export (STATIC_EXPORT=1)...")
    if STATIC_OUT_DIR.exists():
        shutil.rmtree(STATIC_OUT_DIR)
    if API_BACKUP_DIR.exists():
        shutil.rmtree(API_BACKUP_DIR)

    # Temporarily move dynamic Server API route out during static export
    moved = False
    if API_DIR.exists():
        shutil.move(str(API_DIR), str(API_BACKUP_DIR))
        moved = True

    try:
        env = os.environ.copy()
        env["STATIC_EXPORT"] = "1"
        npm_cmd = "npm.cmd" if os.name == "nt" else "npm"
        subprocess.run([npm_cmd, "run", "build"], cwd=str(PROJECT_ROOT), env=env, check=True)
    finally:
        if moved and API_BACKUP_DIR.exists():
            shutil.move(str(API_BACKUP_DIR), str(API_DIR))

    if not (STATIC_OUT_DIR / "index.html").exists():
        raise RuntimeError("Static export failed: out/index.html was not produced.")


def create_web_bundle_zip() -> None:
    print("[2/4] Compressing static web bundle into packaging/webbundle.zip...")
    if WEB_BUNDLE_ZIP.exists():
        WEB_BUNDLE_ZIP.unlink()

    file_count = 0
    with zipfile.ZipFile(WEB_BUNDLE_ZIP, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for file_path in sorted(STATIC_OUT_DIR.rglob("*")):
            if file_path.is_file():
                rel = file_path.relative_to(STATIC_OUT_DIR).as_posix()
                zf.write(file_path, arcname=rel)
                file_count += 1

    print(f"    Packed {file_count} files ({WEB_BUNDLE_ZIP.stat().st_size:,} bytes).")


def compile_standalone_exe() -> None:
    print("[3/4] Compiling standalone Windows executable Grimoreworth.exe...")
    if not CSC_PATH.exists():
        raise FileNotFoundError(f"C# compiler not found at {CSC_PATH}")
    if not ICO_PATH.exists():
        subprocess.run(["python", "scripts/generate_icons.py"], cwd=str(PROJECT_ROOT), check=True)

    DIST_EXE.parent.mkdir(parents=True, exist_ok=True)

    cmd = [
        str(CSC_PATH),
        "/nologo",
        "/optimize+",
        "/target:winexe",
        f"/out:{DIST_EXE}",
        f"/win32icon:{ICO_PATH}",
        f"/resource:{WEB_BUNDLE_ZIP},WebBundle.zip",
        "/r:System.dll",
        "/r:System.Drawing.dll",
        "/r:System.Windows.Forms.dll",
        "/r:System.IO.Compression.dll",
        str(CS_SOURCE),
    ]
    subprocess.run(cmd, cwd=str(PROJECT_ROOT), check=True)

    print("[4/4] Copying Grimoreworth.exe to workspace root...")
    shutil.copy2(DIST_EXE, ROOT_EXE)
    size_mb = ROOT_EXE.stat().st_size / (1024 * 1024)
    print(f"SUCCESS! Built standalone {ROOT_EXE} ({size_mb:.2f} MB)")


if __name__ == "__main__":
    build_static_export()
    create_web_bundle_zip()
    compile_standalone_exe()
