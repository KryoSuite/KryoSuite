# KryoSuite

**An AI that runs on your own Windows PC: chat, make programs, pictures, music, video and 3D models, without an account.**

This page is only for downloads and updates. KryoSuite is a beta, an early test version. Its source code isn't public yet; that is planned.

## Get it

1. Open **Releases** on this page and download `KryoSuite-Setup-0.2.25-x64.exe`.
2. Start it. It asks what you want to use and suggests an AI model that fits your PC.

You need Windows 10 or 11 (64-bit). A graphics card with 8 GB or more makes it much faster. Models are downloaded during the setup and can be many gigabytes.

## Windows may warn you

- **"Windows protected your PC":** the setup isn't signed yet. If you got it from this page, click "More info", then "Run anyway".
- **A virus scanner reports `KryoSuite.exe`:** stop there. Don't allow or restore the file and don't switch your scanner off. KryoSuite then opens in your browser, and your chats stay. Microsoft Defender removed this file in earlier versions. It was rewritten since 0.2.24 and hasn't been reported on our own PC so far. We can't promise that for yours.

To check your download, compare it with `SHA256SUMS.txt` in the same release. In PowerShell: `Get-FileHash .\KryoSuite-Setup-0.2.25-x64.exe`

## Updates

From version 0.2.24 on, KryoSuite looks here for a new version once a day. Nothing about you, your PC or your chats is sent with that question; like every website, GitHub (Microsoft) sees your internet address. To look right away: **Settings > New versions of KryoSuite > Look now**. You can switch it off in the same place.

## Good to know

- Keep copies of files that matter to you.
- This version was built and tested on one PC. A first setup with a real download and other PCs are not tested for it yet.
- Known problems are in the release notes and inside KryoSuite.
- Something goes wrong? Use **Tell us** inside KryoSuite. It saves a report on your PC, and you decide whether to send it. Never post chats or private files on GitHub.

## Licence

Free to use and test, please don't publish copies elsewhere. The short rules are in [LICENSE](LICENSE).
