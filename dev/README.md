# Build and test

End users need the [release app](../README.md) and their Steam Mac installation. The following instructions are for rebuilding the player.

## Inputs

Use Python 3.11 or later, the Xcode command line tools, `ld64.lld`, a matching PCNative checkout and the dependencies in [PCNative's build guide](https://github.com/ProfDrLuigi/PCNative/blob/main/docs/BUILD.md). The port starts from PCNative revision `86d5d968288a9b740bee39e64712e3da41371ff0`. Set `PCNATIVE_ROOT` to the checkout and `PCNATIVE_DEPS_ROOT` to the external dependencies. The [port](port/) builds separately from that checkout.

- `STEAM` is the installed Mac game's TransOcean.app/Contents directory.
- `WINDOWS` is the local Windows edition's root containing TransOcean_Data. The renderer generator uses its D3D9 programs to match the OpenGL variants in the Steam installation. Only the six matching shader inputs are needed from this edition.
- `PLAYER` is the win64_nondevelopment directory from Unity 4.6.1f1. The [Unity archive](https://discussions.unity.com/t/early-unity-versions-downloads/927331) lists the installer. The verified installer SHA-256 is `2261ca8ab80920c56ce3c7ebc305c04eb5a5690457c10ce6fb3cc5ab38c8e775`.
- `SDK` is the Steamworks.NET 5.0.0 Plugins tree. The builder also uses DXVK 3.1.1-macos.3 and the MoltenVK library from the Pagonia dependency tree.
- `SOURCE` is the signed v1.0.0 launcher app used for the icon, notices, initial registry settings and bundle template. A signed local PCNative app also works as the template.

[Player hashes](port/inputs.json) pin the six modules, the shader inputs and MoltenVK. [Launcher hashes](inputs.json) cover the Steam files and runtime modules. Keep private installations, logs, saves, generated code and binaries outside Git.

## Build

Run from the root of this repository, with the input variables above set. Use a fresh build directory without spaces.

```sh
export PCNATIVE_DEPS_ROOT=/Volumes/Swap/Recomp-Stuff/PCNative
export PCNATIVE_ROOT="$HOME/Documents/GitHub/PCNative"
PY="$PCNATIVE_DEPS_ROOT/python/bin/python"
OUT="$PCNATIVE_DEPS_ROOT/builds/transocean-distribution"
BUILD="$OUT/player"
"$PY" -B dev/port/build.py "$STEAM" "$WINDOWS" "$PLAYER" "$SDK" \
    "$PCNATIVE_DEPS_ROOT/pagonia/moltenvk/libMoltenVK.dylib" "$BUILD" -j 12
"$PY" -B dev/build_mac.py "$SOURCE" "$OUT/app" --player "$BUILD"
APP="$OUT/app/TransOcean - The Shipping Company.app"
LAUNCHER="$APP/Contents/MacOS/TransOceanLauncher"
codesign --verify --deep --strict "$APP"
"$LAUNCHER" --check --state "$OUT/TestProfile"
MTL_HUD_ENABLED=1 "$LAUNCHER" --play --diagnostics --state "$OUT/TestProfile"
"$PY" -B dev/build_mac.py --package "$APP" "$OUT/release"
```

[renderer.py](port/renderer.py) checks matching pass keywords and emits only the rendering programs and offsets into the external build directory. [render.c](port/render.c) serves the adjusted object tables and shaders in memory while reading the original Steam files. The launcher links the installation into the selected profile. The release builder includes only the pinned player modules, the native host, frameworks and launcher resources.

The diagnostic run uses muted audio, 1400 × 900 and the Metal HUD. Choose **FPS Only** in the Metal HUD menu and centre the game window. Normal launches use the game's own display settings. `--game` overrides discovery with an absolute Mac game path. `--state` selects a profile. `--check` verifies the files without launching the game. A failed check exits with status 2. The release builder tests the ZIP and writes a SHA-256 sidecar.
