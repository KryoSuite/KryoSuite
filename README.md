# KryoSuite

**An AI that runs on your own Windows PC: chat, make programs, pictures, music, video and 3D models, without an account.**

![License: GPL-3.0-or-later](https://img.shields.io/badge/license-GPL--3.0--or--later-blue) ![Windows 11](https://img.shields.io/badge/Windows-11-blue) ![Status: beta](https://img.shields.io/badge/status-beta-orange)

![The start page: one box to type in](assets/start-page.png)

**This is a beta, and everybody who uses it is a tester.** It works, but it isn't finished, and it has only been tried on a few PCs. Please read [Known limits](#known-limits) before you rely on it, and [tell us](#tell-us-what-you-find) what you find.

You don't need to know anything about AI models to start. KryoSuite looks at your PC, suggests a model that fits and sets it up.

## What it does

- **Chat** with AI models that run on your PC. The setup looks at your hardware and suggests one that fits.
- **Make things by saying so:** small Windows programs, web pages, pictures, songs, voices, sounds, videos, 3D models and exact parts for 3D printing. Each maker is an add-on you choose under "Add features".
- **It explains while you use it.** For each model it shows how much memory it needs, how fast it is and whether it fits, with the numbers of your own PC. "How to read a model name" in Help takes a name apart and says what every piece means.
- **You choose the model,** uncensored ones included. You are responsible for what you make with it.
- **Two ways to use it:** *Magic* is one box and plain words. *Developer* shows projects, models, tools and settings.
- **Asks first.** Steps that could harm your PC or your files wait for your OK. A red "Full control" switch turns that off for one chat, after a clear warning.
- **Your files stay yours.** What you make goes into one folder, "My Creations". When a chat changes a file, KryoSuite keeps the version before.
- **Fifteen looks**, bigger text, stronger contrast and keyboard use.

| | |
| --- | --- |
| ![A look with soft waves](assets/look-silk.png) | ![A look with bubbles](assets/look-bubble.png) |

## What you need

- Windows 10 or 11, 64-bit. Windows Home and Windows 10 haven't been tested with the newest version.
- About 1 GB for KryoSuite, and more for models: about 3 GB for a small one, up to about 40 GB for a large one.
- A graphics card helps a lot. NVIDIA is tested best. Chat has run on one real AMD card, with an earlier version. Intel cards haven't been tried on a real PC yet. Without a card, small models run on the processor, slowly.
- Pictures were only made on NVIDIA cards so far. Songs, sounds, videos and 3D models need an NVIDIA card, most of them with 12 GB.
- Microsoft WebView2, which Windows 11 and most Windows 10 PCs already have.

## Install

1. Open **Releases** on the right side of this page and download `KryoSuite-Setup-<version>-x64.exe`.
2. Double-click it, choose a folder and click **Install**. No administrator rights are needed.
3. Click **Open KryoSuite**. It uses models you already have, or offers fitting ones to download.

The releases are **not signed yet**. Windows can say "Windows protected your PC", and a virus scanner can report the window program. What that means and what to do is in [docs/install.md](docs/install.md). Please don't switch your virus scanner off.

## Tell us what you find

- **Inside KryoSuite:** "Tell us" in Settings. You see everything that gets sent before you press Send.
- **On this page:** open **Issues** and pick a form. Everybody can read it, so leave out names and private things.

Helpful to know: what you did, what happened, what you expected, your graphics card and the model.

## Privacy

KryoSuite has no account and sends none of your chats or files anywhere. When the chat searches the web, the search words go to search sites. Everything that can leave your PC is listed in [PRIVACY.md](PRIVACY.md).

## Models have their own licenses

No large AI model is inside KryoSuite. Models and makers are downloaded only when you choose them, from their own pages and under their own licenses. Some don't allow commercial use. KryoSuite shows the license before the download; the list is in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Known limits

- Programs made by the AI can look finished and still be wrong. Type in a few entries you know and compare.
- Small models make more mistakes and often don't manage a whole Windows program.
- 3D models made from a photo guess the side the photo doesn't show.
- KryoSuite has been tested on few different PCs so far.
- Some parts were only tested with made-up answers or made-up PCs, not in daily use: Full control, "Every file in a folder", and moving everything to a new PC. Stay beside them the first time and keep your copies.
- More in [docs/troubleshooting.md](docs/troubleshooting.md) and in the notes of each release.

## Build it yourself

```powershell
.\build.cmd
```

It downloads the outside parts from their official addresses, compares their checksums and puts everything together. First build the window program, `KryoSuite.exe`, from `src/window`: [docs/build.md](docs/build.md) says how. GitHub doesn't build it yet, it only checks the rest. So far the whole build has only been tried on one PC.

## Take part

[CONTRIBUTING.md](CONTRIBUTING.md) · [SECURITY.md](SECURITY.md) · [SUPPORT.md](SUPPORT.md) · [CHANGELOG.md](CHANGELOG.md) · [Code signing policy](docs/code-signing-policy.md)

## License

KryoSuite is free software: you may use it, study it, change it and pass it on under the [GNU General Public License, version 3 or later](LICENSE). Who passes on a changed version passes on its source code, too. An extra permission covers a few Microsoft files that have no public source: [LICENSE-NOTICE.md](LICENSE-NOTICE.md). Parts made by others keep their own licenses, see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

Copyright (C) 2026-2027 KryoWare. KryoSuite comes without any warranty.

The theme sounds were calculated by our own scripts: [extras/sounds-source](extras/sounds-source).

KryoSuite was developed with the help of AI tools.
