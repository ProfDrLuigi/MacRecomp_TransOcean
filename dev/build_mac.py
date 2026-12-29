#!/usr/bin/env python3
"""Build a signed launcher from a local PCNative app and package its release."""
import argparse
import hashlib
import json
from pathlib import Path
import plistlib
import shutil
import subprocess
import tempfile
import zipfile

DEV = Path(__file__).resolve().parent
PROJECT = DEV.parent
APP = "TransOcean - The Shipping Company.app"
PROFILE = json.loads((DEV / "inputs.json").read_text())
ARCHIVE = f"TransOcean-{PROFILE['wrapper']}-macos-arm64.zip"


def run(*arguments):
    subprocess.run(arguments, check=True)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify(bundle):
    run("/usr/bin/codesign", "--verify", "--deep", "--strict", bundle)


def build(source, destination):
    verify(source)
    base = source / "Contents"
    info = plistlib.loads((base / "Info.plist").read_bytes())
    if (info["PCNativeGameVersion"] != PROFILE["game"] or
            info["CFBundleShortVersionString"] != PROFILE["wrapper"] or
            info["CFBundleExecutable"] != "TransOceanLauncher" or
            info["CFBundleIdentifier"] != "org.pcnative.transocean"):
        raise ValueError("Unexpected PCNative player")
    for path, value in PROFILE["player"].items():
        if digest(base / "Resources/GameData" / path) != value:
            raise ValueError(f"Incorrect player module {path}")
    info["CFBundleIdentifier"] = "org.pcnative.transocean.wrapper"
    target = destination / APP
    destination.mkdir(parents=True, exist_ok=True)
    if target.exists():
        raise FileExistsError(target)
    with tempfile.TemporaryDirectory(dir=destination) as tmp:
        bundle = Path(tmp) / APP
        contents = bundle / "Contents"
        mac = contents / "MacOS"
        resources = contents / "Resources"
        mac.mkdir(parents=True)
        resources.mkdir()
        (contents / "Info.plist").write_bytes(plistlib.dumps(info))
        for folder in ("Frameworks", "Resources/Licenses"):
            shutil.copytree(base / folder, contents / folder)
        for file in ("Defaults.reg", "AppIcon.icns"):
            shutil.copyfile(base / "Resources" / file, resources / file)
        shutil.copyfile(DEV / "inputs.json", resources / "inputs.json")
        shutil.copy2(base / "MacOS/transocean-arm64", mac / "transocean-arm64")
        launcher = mac / "TransOceanLauncher"
        run("/usr/bin/clang", "-arch", "arm64", "-mmacosx-version-min=26.6", "-O2",
            "-fobjc-arc", "-Wall", "-Wextra", "-framework", "AppKit", "-framework", "Security",
            DEV / "launcher.m", DEV / "installation.m", "-o", launcher)
        run("/usr/bin/codesign", "--force", "--sign", "-", launcher)
        run("/usr/bin/codesign", "--force", "--sign", "-", bundle)
        verify(bundle)
        bundle.rename(target)
    print(target)


def package(bundle, destination):
    verify(bundle)
    if bundle.name != APP or (bundle / "Contents/Resources/GameData").exists():
        raise ValueError("Expected the standalone launcher")
    if (bundle / "Contents/Resources/inputs.json").read_bytes() != (DEV / "inputs.json").read_bytes():
        raise ValueError("The launcher is out of date")
    destination.mkdir(parents=True, exist_ok=True)
    path = destination / ARCHIVE
    with zipfile.ZipFile(path, "x", zipfile.ZIP_DEFLATED, compresslevel=5) as archive:
        for file in sorted(bundle.rglob("*")):
            if file.is_symlink() or file.suffix.lower() in {".dll", ".exe", ".loca", ".sav", ".assets", ".crgl"}:
                raise ValueError(f"Unexpected launcher file {file.name}")
            if file.is_file() and file.name != ".DS_Store":
                archive.write(file, file.relative_to(bundle.parent))
        for name in ("README.md", "LICENSE", "QUIVER.md", "recomplauncher.json"):
            archive.write(PROJECT / name, name)
    with zipfile.ZipFile(path) as archive:
        if archive.testzip() is not None:
            raise ValueError("ZIP verification failed")
    (destination / (ARCHIVE + ".sha256")).write_text(f"{digest(path)}  {ARCHIVE}\n")
    print(path, path.stat().st_size)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--package", action="store_true", help="Package an existing launcher for release")
    args = parser.parse_args()
    action = package if args.package else build
    action(args.source.resolve(strict=True), args.destination.resolve())
