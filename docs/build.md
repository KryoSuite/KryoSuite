# Build KryoSuite

## What you need

- Windows 10 or 11, 64-bit, about 3 GB free, internet for the first build.
- [Python](https://www.python.org/downloads/) 3.11 or newer.
- Microsoft's **Build Tools for Visual Studio** with the C++ build tools. The window program is built with them, and the runtime files are taken from them (`VC\Redist`); Microsoft allows passing them on only that way.

## The window program first

`src/window` is a normal Visual Studio project. It needs the files of Microsoft's WebView2 SDK 1.0.4402.50 in `src/sdk`. Build it, test it, then tell the build which file you tested:

```powershell
$env:KRYO_WINDOW = "<your KryoSuite.exe>"
$env:KRYO_WINDOW_SHA = (Get-FileHash $env:KRYO_WINDOW).Hash.ToLower()
```

So the file in the setup is exactly the tested one.

## Build

```powershell
.\build.cmd
```

The result is in `out\release`: the setup file, `SHA256SUMS.txt` and the release notes.

| Command | What it does |
| --- | --- |
| `python scripts/test.py` | Tests, without a model or a graphics card |
| `python scripts/fetch.py` | Only downloads the outside parts into `.cache` and compares the checksums |
| `python scripts/build.py --check` | Puts everything together except the window program and checks it. Makes no setup file |
| `python scripts/build.py --folder` | Puts the program together as a folder, `out\KryoSuite`, without a setup file |
| `python scripts/build.py` | Everything |

The outside parts, their addresses and checksums are in [scripts/parts.json](../scripts/parts.json). A part with another checksum stops the build.

## The same source, the same files

The setup file holds Microsoft's runtime files of your Build Tools, so its checksum can differ from the released one.

## What GitHub checks

After each upload, GitHub runs the tests and `build.py --check` ([build.yml](../.github/workflows/build.yml)). It doesn't build the window program, `KryoSuite.exe`, and makes no setup file. The setup in a release is built and tested on our own PC. Until GitHub builds the window program too, a green mark there says nothing about the window. To check it yourself, build it from `src/window` as described above.

## Not tested yet

The whole build has only been tried on one PC.
