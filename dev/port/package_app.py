#!/usr/bin/env python3
"""Package a private, version-checked TransOcean build for Apple Silicon."""
import argparse
from pathlib import Path
import plistlib
import runpy
import shutil
import subprocess
import tempfile
from types import SimpleNamespace

from build import DATA, DEPS, DXVK, PORT, PROFILE, REPO, verify

APP_NAME = "TransOcean - The Shipping Company"
APP_VERSION = "1.0.0"
APP_ID = "org.pcnative.transocean"
DEPLOYMENT_TARGET = "26.6"


def require_arm64(path):
    architectures = subprocess.check_output(["/usr/bin/lipo", "-archs", path], text=True).split()
    if "arm64" not in architectures:
        raise ValueError(f"Missing ARM64 architecture: {path}")


def package(build, source, output, diagnostic=False):
    deps = DEPS
    game = build / "GameData"
    verify(source / "TransOcean.exe", PROFILE["original"]["TransOcean.exe"])
    for name, expected in (PROFILE["images"] | PROFILE["metadata"]).items():
        if name != "UnityEngine.dll":
            verify(game / name, expected)
    for name, path in (("UnityEngine.dll", "Managed/UnityEngine.dll"), ("CSteamworks.dll", "Plugins/CSteamworks.dll"),
                       ("mono.dll", "Mono/mono.dll")):
        verify(game / DATA / path, (PROFILE["images"] | PROFILE["metadata"])[name])
    for name, expected in PROFILE["original"].items():
        if name.startswith(DATA) and Path(name).name not in ("UnityEngine.dll", "mono.dll", "CSteamworks.dll"):
            verify(game / name, expected)
    host = build / "transocean-arm64"
    require_arm64(host)
    framework_sources = build / "Frameworks"
    verify(framework_sources / "libMoltenVK.dylib", PROFILE["moltenvk"])
    require_arm64(framework_sources / "libMoltenVK.dylib")
    shared = runpy.run_path(str(REPO / "tools/package_app.py"))
    run = shared["run"]
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".transocean-build-", dir=output.parent) as temp:
        app = Path(temp) / output.name
        contents = app / "Contents"
        macos = contents / "MacOS"
        resources = contents / "Resources"
        frameworks = contents / "Frameworks"
        for directory in (macos, resources, frameworks):
            directory.mkdir(parents=True)

        binary = macos / "transocean-arm64"
        launcher = macos / "TransOceanLauncher"
        shutil.copy2(host, binary)
        # The relocated diagnostic host resolves its runtime through
        # @executable_path/Frameworks. Keep that path available while the
        # shared packager copies the tested libraries into Contents/Frameworks.
        bootstrap_frameworks = macos / "Frameworks"
        bootstrap_frameworks.symlink_to(framework_sources, target_is_directory=True)
        try:
            driver = Path(temp) / "libMoltenVK.dylib"
            run(["/usr/bin/lipo", "-thin", "arm64", str(framework_sources / driver.name), "-output", str(driver)])
            libraries = shared["bundle_dylibs"](
                str(binary), str(frameworks),
                [str(driver)],
                search_paths=(framework_sources, deps / "native-deps/install/lib",
                              deps / "wintomac/third_party/vkd3d/install/lib",
                              deps / "wintomac/third_party/spirv-cross/install/lib"),
            )
        finally:
            bootstrap_frameworks.unlink()
        run(["/usr/bin/clang", "-arch", "arm64", f"-mmacosx-version-min={DEPLOYMENT_TARGET}",
             "-O2", "-fobjc-arc", str(PORT / "launcher.m"),
             "-framework", "Security", "-framework", "AppKit", "-o", str(launcher)])
        payload = resources / "GameData"
        shutil.copytree(game, payload, ignore=shutil.ignore_patterns(
            ".DS_Store", "output_log.txt", "Player.log", "wintomac_*.txt", "frames.tsv", "tmp"))
        # Seed only the first launch, without importing personal settings or saves.
        key = "Software\\Deck 13 Hamburg\\TransOcean - The Shipping Company"
        lines = ["wintomac-registry 1", "K " + key.encode().hex()]
        for name, value in PROFILE["graphics_defaults"].items():
            lines.append(f"V {name.encode().hex()}- 4 {value.to_bytes(4, 'little').hex()}")
        for name in ("Volume Music_h337360748", "Volume SFX_h1069150432", "Volume Environment_h4249255512"):
            lines.append(f"V {name.encode().hex()}- 4 000000a09999e93f")
        (resources / "Defaults.reg").write_text("\n".join(lines) + "\n")
        icon = resources / "AppIcon.icns"
        icon_result = shared["install_icon"](
            SimpleNamespace(icon=None),
            str(source / "TransOcean.exe"), str(icon), temp,
        )
        notices = resources / "Licenses"
        notices.mkdir()
        for source in (REPO / "LICENSE", REPO / "THIRD_PARTY_NOTICES.md", REPO / "licenses/LGPL-2.1.txt"):
            shutil.copyfile(source, notices / source.name)

        for name, relative in {
            "DXVK.txt": DXVK.parent / "LICENSE",
            "dxbc-spirv.txt": DXVK.parent / "LICENSE.dxbc-spirv",
            "MoltenVK.txt": "pagonia/moltenvk/LICENSE.MoltenVK",
            "SDL3.txt": "native-deps/src/SDL3-3.4.20/LICENSE.txt",
            "FAudio.txt": "native-deps/intel-26.6/FAudio-26.11/LICENSE",
            "Vulkan.txt": "native-deps/src/Vulkan-Loader-vulkan-sdk-1.4.363.0/LICENSE.txt",
            "vkd3d.txt": "wintomac/third_party/vkd3d/work/vkd3d-1.19/COPYING",
            "SPIRV-Cross.txt": "wintomac/third_party/spirv-cross/src/LICENSE",
            "Zydis.txt": "third_party/zydis/zydis-4.1.1/LICENSE",
            "Zycore.txt": "third_party/zydis/zycore-c-0b2432ced0884fd152b471d97ecf0258ff4d859f/LICENSE",
        }.items():
            shutil.copyfile(deps / relative, notices / name)
        binaries = [binary, launcher, *(frameworks / name for name in libraries)]
        for executable in binaries:
            require_arm64(executable)
        target = shared["min_macos"]([str(executable) for executable in binaries])
        if target != DEPLOYMENT_TARGET:
            raise ValueError(f"Unexpected minimum macOS version {target}")

        info = {
            "CFBundleName": APP_NAME,
            "CFBundleDisplayName": APP_NAME,
            "CFBundleIdentifier": APP_ID + (".diagnostic" if diagnostic else ""),
            "CFBundleExecutable": launcher.name,
            "CFBundlePackageType": "APPL",
            "CFBundleVersion": APP_VERSION,
            "CFBundleShortVersionString": APP_VERSION,
            "PCNativeGameVersion": PROFILE["game_version"],
            "PCNativeRenderer": "DXVK D3D9 / MoltenVK",
            "LSMinimumSystemVersion": DEPLOYMENT_TARGET,
            "LSApplicationCategoryType": "public.app-category.games",
            "NSHighResolutionCapable": True,
        }
        if not icon_result:
            raise ValueError("Missing game icon")
        info["CFBundleIconFile"] = icon.name
        (contents / "Info.plist").write_bytes(plistlib.dumps(info))

        entitlements = Path(temp) / "jit.plist"
        entitlements.write_bytes(plistlib.dumps({"com.apple.security.cs.allow-jit": True}))
        for executable in binaries:
            command = ["/usr/bin/codesign", "--force", "--sign", "-"]
            if executable == binary:
                command.extend(["--entitlements", str(entitlements)])
            run([*command, str(executable)])
        run(["/usr/bin/codesign", "--force", "--sign", "-", str(app)])
        run(["/usr/bin/codesign", "--verify", "--deep", "--strict", str(app)])
        if output.exists():
            if output.is_symlink() or plistlib.loads((output / "Contents/Info.plist").read_bytes()).get(
                    "CFBundleIdentifier") != info["CFBundleIdentifier"]:
                raise FileExistsError(output)
            # Replace only a verified bundle of this port, keeping the previous
            # copy available until the new bundle has moved into place.
            previous = Path(temp) / "previous.app"
            output.rename(previous)
            try:
                app.rename(output)
            except OSError:
                previous.rename(output)
                raise
        else:
            app.rename(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("build", "source", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--diagnostic", action="store_true")
    args = parser.parse_args()
    package(args.build.resolve(strict=True), args.source.resolve(strict=True), args.output.absolute(), args.diagnostic)


if __name__ == "__main__":
    main()
