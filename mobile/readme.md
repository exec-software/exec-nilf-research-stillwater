# Stillwater on Android

![Stillwater on an Android emulator, with the lake and the touch controls](../artifacts/android.png)

The phone draws the scene locally. The APK includes native code for
Hivemind, Ny and Matrix. It requests no Android permissions. The only
picture packaged as an asset is the launcher mark.

* **New scene** steps through 10,000 seeds and keeps the camera position.
* **Drag** across the landscape to pan. The marker previews the position.
  Lift your finger to render. The arrows move by 24 pixels.
* **Tap** the art to fill the canvas. Tap again to bring the controls back.
* **Reset view** returns to seed 37 and camera 0.

The current seed and camera survive a restart. Both the six-byte setting
and the 512 × 288 working PNG stay in app-private storage. The image fills
its viewport with square pixels, cropping the edges to fit. The landscape
opens in landscape orientation on phones.

## Build a test APK

First [build the Hivemind toolchain](../readme.md#build-the-toolchain).
The [NIL mobile kit](https://github.com/exec-software/exec-nilf-mobile)
also needs an Android SDK, platform, build-tools, NDK and a JDK. The tested
host used Linux x86-64, JDK 21, LLVM 18, build-tools 37.0.0 and NDK 30.
Set `ANDROID_HOME` if your Android SDK is outside `~/Android/Sdk`.

From the Stillwater root, use a fresh sibling directory for the kit.
If you already have the prepared kit, set `NIL_MOBILE` to its path and
skip the clone and SDK setup.

```sh
export NIL_MOBILE="$(dirname "$(pwd -P)")/exec-nilf-mobile"
git clone https://github.com/exec-software/exec-nilf-mobile.git "$NIL_MOBILE"
(
  set -e
  cd "$NIL_MOBILE"
  git checkout --detach 73b71e557c9ef92e5852a8f2ef4c083790e43c05
  scripts/update-sdk.sh
)
```

Keep `NIL_SDK` pointed at the [Djinn host package](../readme.md#build-the-toolchain).
The mobile kit manages its
own [target runtime revision](https://github.com/exec-software/exec-nilf-mobile/blob/73b71e557c9ef92e5852a8f2ef4c083790e43c05/framework-revision.txt).
The helper accepts `--kit` and `--sdk` overrides, then checks `NIL_MOBILE`
and `NIL_SDK`. It recognizes both `exec-nilf-mobile` and the earlier
`exec-nil-framework-mobile` sibling directory. A temporary SDK directory
pairs the host compiler, assembler and project driver with the mobile kit's
standard library, platform headers, target runtimes and license notices.
The helper leaves both SDK installations intact.

```sh
python3 tools/build_mobile.py
adb="${ANDROID_HOME:-$HOME/Android/Sdk}/platform-tools/adb"
"$adb" devices -l
```

Choose the serial of your authorized device from that list. This first
install command refuses to replace an existing package.

```sh
device=SERIAL
"$adb" -s "$device" install -R --user current mobile/build/android/stillwater-debug.apk
"$adb" -s "$device" shell am start -W -n software.exec.stillwater/software.exec.nilmobile.HostActivity
```

The debug APK supports arm64-v8a and x86_64, starting at API 29.
Use `--abi arm64-v8a` for a smaller phone build, `--release` for an unsigned
APK or `--target desktop` for the same touch canvas on Linux. The native
Android build needs a rebuild for source changes. Live graph edits and VM
sessions are available through the desktop tools.

## Verify the port

The [emulator check](../tools/verify_android.py) uses Python with Pillow.
Install the debug APK on a disposable Android emulator, unlock it and
dismiss the first fullscreen hint. Replace the serial below with its own.

```sh
python3 tools/verify_android.py --device emulator-5554
```

The check requires an emulator and targets only that serial. It checks the
displayed pixels, private PNG, taps, swipes, full screen and saved settings.
It backgrounds and force-stops Stillwater to verify a cold restart, then
leaves the default scene selected.

## How the frame reaches the screen

[sculpt.py](../tools/sculpt.py) traces the same drawing functions into the
desktop entry point and [landscape.hvb](../code/terrain/landscape.hvb).
The [Ny host](src/main.ny) gives Hivemind reusable pixel and elevation
buffers. Hivemind calls the original Ny and Matrix terrain functions,
including both inline graphs. The [PNG writer](src/raster.ny) adapts
the RGB buffer to the kit's pixel-art loader. It reuses the output buffer
and only writes a new frame after an input change. While idle, the canvas
waits for events.
