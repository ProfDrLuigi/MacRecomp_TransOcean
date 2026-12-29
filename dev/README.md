# Build and test

The launcher uses Objective-C and AppKit. The sources are [launcher.m](launcher.m), [languages.inc](languages.inc) and [installation.m](installation.m). The native host and its frameworks come from a local PCNative build. The release ZIP contains the signed wrapper and the Quiver manifest.

## Local player

The [port sources](port/) are the TransOcean files from PCNative revision `86d5d968288a9b740bee39e64712e3da41371ff0`. Use a matching checkout and the native dependencies described in [PCNative's build guide](https://github.com/ProfDrLuigi/PCNative/blob/main/docs/BUILD.md). If your checkout predates the autosave fix, use the supplied port files in `ports/transocean` in a fresh checkout. The build needs the original German Windows installation, both Windows standalone player architectures from Unity 4.5.4f1, the Steamworks.NET 5.0.0 Plugins tree, the pinned DXVK distribution and MoltenVK.

Set `GAME` to the directory containing the original TransOcean.exe, `PLAYER` to the matching win64_nondevelopment directory and `SDK` to the Plugins directory. Set `OUT` to a new directory outside the repository. Use a fresh build directory without spaces.

```sh
export PCNATIVE_DEPS_ROOT=/Volumes/Swap/Recomp-Stuff/PCNative
BUILD="$PCNATIVE_DEPS_ROOT/builds/transocean-local"
SOURCE="$OUT/TransOcean - The Shipping Company.app"
PY="$PCNATIVE_DEPS_ROOT/python/bin/python"
"$PY" -B ports/transocean/build.py "$GAME" "$PLAYER" "$SDK" "$PCNATIVE_DEPS_ROOT/pagonia/moltenvk/libMoltenVK.dylib" "$BUILD" -j 12
"$PY" -B ports/transocean/package_app.py "$BUILD" "$GAME" "$SOURCE"
```

The above commands run in the PCNative checkout and produce a private local player. The following commands run in this repository. Use Python 3.11 or later and the Xcode command line tools.

```sh
python3 -B dev/build_mac.py "$SOURCE" "$OUT/Wrapper"
APP="$OUT/Wrapper/TransOcean - The Shipping Company.app"
LAUNCHER="$APP/Contents/MacOS/TransOceanLauncher"
codesign --verify --deep --strict "$APP"
"$LAUNCHER" --check --state "$OUT/TestProfile" --runtime "$SOURCE"
MTL_HUD_ENABLED=1 "$LAUNCHER" --play --diagnostics --state "$OUT/TestProfile" --runtime "$SOURCE"
python3 -B dev/build_mac.py --package "$APP" "$OUT/Release"
```

The diagnostic run uses muted audio, 1400 × 900 and the Metal HUD. Choose **FPS Only** in the Metal HUD menu and centre the game window. Normal launches use the game's own display settings. `--game` overrides automatic discovery with an absolute installation path, app or GameData folder. `--runtime` specifies the local compatible player. `--state` selects a profile. `--check` verifies every selected file without launching the game. A failed check exits with status 2.

## Files and validation

The launcher reads the Steam library configuration and app 289930's installation manifest. [inputs.json](inputs.json) pins the matching game, player and Steam Mac build fingerprints. The Mac installation stores the ports and language files alongside the Data directory. The Windows installation stores them under TransOcean_Data. The launcher links the selected paths in the profile. A prepared GameData directory can be used directly.

The release builder verifies the source signature, checks the player modules and produces an ad-hoc signed ARM64 app. It checks the ZIP and writes a SHA-256 sidecar. Keep private installations, game data, saves, logs and build caches outside the repository.
