# Quiver integration

The [manifest](recomplauncher.json) starts the Apple silicon launcher with the profile selected by Quiver. The app and manifest are at the root of the release archive.

- Leave the optional game folder blank for Steam library discovery. To override it, select the directory containing TransOcean.app.
- The app includes the ARM64 player. The launcher reads game data directly from the Steam Mac installation through links in the selected profile.
- Quiver starts the launcher with `--play --state "{data}" --game "{input:game}"`. The app uses the profile's preferences and the game's own display settings. The standalone launcher offers language selection and the Metal HUD.
- Saves are under `{data}/users/wintomac/Documents/TransOcean/Savegames`. Launcher preferences are in `{data}/Launcher.plist`.

Direct tests covered automatic Steam discovery, the full file check, a failed folder check and online gameplay. The Quiver application itself still needs an end-to-end test.
