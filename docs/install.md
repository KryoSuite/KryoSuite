# Install, update, remove

## Install

1. Download `KryoSuite-Setup-<version>-x64.exe` from **Releases**.
2. Optional, but good: compare the checksum. In PowerShell: `Get-FileHash .\KryoSuite-Setup-<version>-x64.exe`. The result must be the one in `SHA256SUMS.txt`.
3. Double-click the file, choose a folder, click **Install**. No administrator rights are needed.
4. Click **Open KryoSuite** and choose a model.

## When Windows or a virus scanner says something

The releases aren't signed yet, so Windows doesn't know who made them.

- **"Windows protected your PC":** click *More info*, then *Run anyway*. Only do that when you got the file from this page and the checksum is right.
- **Smart App Control:** it allows no exception for a single program. KryoSuite doesn't run while it is on.
- **A virus is reported, or a file disappears:** stop. Don't allow or restore the file. Please send us the exact message in an issue. Microsoft Defender has reported the window program of earlier versions as `Trojan:Win32/Bearfoos.B!ml`. We build that file ourselves and think it was a false alarm, but we can't prove that. Since 0.2.23 the program is built differently and wasn't reported in our own tests; on other PCs it still can be. When only that file is gone, KryoSuite opens in your browser instead.
- Please never switch your virus scanner off for KryoSuite.

## Update

Press **Exit** in KryoSuite, start the new setup file and choose the same folder. Chats, settings and models stay.

## Remove

Windows Settings > Apps > Installed apps > KryoSuite > Uninstall. The setup asks whether chats and models go, too. Your creations folder stays. Only creations still inside KryoSuite's own folder can be deleted, and only when you tick that. At the end it lists what is still there. Models you put on another drive stay, and it tells you where.
