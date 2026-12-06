# Android ARM64 toolchain

## Install and check

Use Python 3, Git, and GitHub CLI. The local verifier was tested with Python **3.14.0 on Windows**. GitHub Actions uses `python3` on `ubuntu-24.04`. The matching verifier uses Python's standard library.

Install Android NDK **27.3.13750724 (r27d)** through Android Studio's SDK Manager or run `sdkmanager --install "ndk;27.3.13750724"`. The verifier requires Android Clang **18.0.4** (`r522817d`, LLVM revision `d8003a456d14a3deb8054cdaa529ffbf02d9b262`). It uses `clang++`, `llvm-readelf`, and `llvm-objcopy` from that NDK. Use the same NDK's `llvm-objdump` for local diagnostics. The [shared profile](toolchain.json) targets `aarch64-linux-android24` with C++17 and `-O2`. Each task's compile settings come from the pinned profile and its catalog entry. [Android NDK r27d release](https://github.com/android/ndk/releases/tag/r27d)

From the repository root, confirm the toolchain and read the task. On Linux, use `python3` in these commands if `python` is unavailable.

```text
python --version
python -m tools.match_core smoke-test
python -m tools.match_core list
python -m tools.match_core task ARM64-010
```

The verifier looks for `ndk/27.3.13750724` under `ANDROID_HOME` or `ANDROID_SDK_ROOT`. On Windows it can also look under `%LOCALAPPDATA%\Android\Sdk`. If your SDK lives elsewhere or the environment redirects application data, pass `--ndk` with the actual `27.3.13750724` directory containing `source.properties`. Example paths for Windows and Linux follow.

```powershell
python -m tools.match_core smoke-test --ndk 'C:\Android\Sdk\ndk\27.3.13750724'
python -m tools.match_core check ARM64-010 --ndk 'C:\Android\Sdk\ndk\27.3.13750724' --candidate matching/candidates/ARM64-010.cpp
```

```bash
python3 -m tools.match_core smoke-test --ndk "$HOME/Android/Sdk/ndk/27.3.13750724"
python3 -m tools.match_core check ARM64-010 --ndk "$HOME/Android/Sdk/ndk/27.3.13750724" --candidate matching/candidates/ARM64-010.cpp
```

A successful candidate check prints `PASS` followed by the task ID. The smoke test also prints `PASS` for its expected mismatch and relocation rejections. Use `llvm-readelf` and `llvm-objdump` from the host folder under `toolchains/llvm/prebuilt/` in the installed NDK. The older `tools.verify_fixture` command serves synthetic fixture IDs. Use `tools.match_core` for current `ARM64-*` contributions. [Contributor runbook](MATCHING.md)

## What the shipped library establishes

The original ARM64 split's `libcocos2dcpp.so` matches the engine fingerprint in `baseline.json`. `llvm-readelf -h -S -n -d` reports ELF64, AArch64, Android system libraries, and GNU build ID `4827fc26f4545795631badaff072a30540761f4b`. A scan of the packaged library found strings for Android Clang 18.0.4 (`r522817d`, build `13691557`), Android Clang 17.0.2 (`r487747e`), and an LLVM 5.0-based Clang. The r27d pin is a reproducible project choice based on the 18.0.4 compiler evidence. The original build settings for each function remain unknown. [Android NDK r27 changelog](https://github.com/android/ndk/wiki/Changelog-r27)
