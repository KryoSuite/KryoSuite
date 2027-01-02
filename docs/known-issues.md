# Known issues

## The five that matter most at the start

- A virus scanner can remove KryoSuite's window file, KryoSuite.exe. KryoSuite then opens in your browser and goes on working. Don't allow or restore the file, and don't switch your scanner off. More below.
- The setup isn't signed yet, so Windows can say "Windows protected your PC". What to do is below, under "If Windows stops the setup".
- Programs made by the AI can look finished and still be wrong. Type in a few entries you know, close the program, open it again and compare.
- Small models (about 9B and smaller) make more mistakes and often don't manage a whole Windows program. A bigger model works much better, if your PC has room for one.
- Songs, sounds, videos and 3D models need an NVIDIA card, most of them with 12 GB. Chat also runs on AMD cards and without a card; Intel cards haven't been tried on a real PC yet.

## A virus scanner removes the window file

Windows Defender or another virus scanner may remove one file of KryoSuite: KryoSuite's window file, KryoSuite.exe. It only draws KryoSuite's own window. With earlier versions it happened several times on our own PC. Defender called it "Trojan:Win32/Bearfoos.B!ml". We build this file ourselves and think it was a false alarm, but we can't prove that. It also took the one of 0.2.23, on 29 December 2026. The file in 0.2.24 is written new, in another way, and Defender hasn't reported it here so far. That is one PC and only a short time. The file isn't signed yet, and we can't promise that a scanner will leave it alone on yours.

- What you see: the window closes, and after some seconds KryoSuite opens in your browser by itself. If nothing comes within a minute, open KryoSuite from the Start menu; it then opens in your browser too. If the setup isn't finished yet, the setup opens in your browser, too.
- What to do: go on in the browser. Your chats and files are not touched. Don't allow or restore the file, and don't switch your virus scanner off.
- In a normal browser tab (Firefox, for example), an extension that you allowed to read all pages can also read what stands in KryoSuite. In Brave, Edge, Chrome and Vivaldi, KryoSuite uses a window with a profile of its own, without your extensions.
- The setup file contains the same file, so a scanner may complain about the setup too. If that happens, stop there and tell us.
- The file isn't signed yet.

## What the window sends to Microsoft

- KryoSuite's window is drawn by Microsoft WebView2, a part of Windows. WebView2's own safety check (SmartScreen) is left as Microsoft sets it and can send addresses or file details to Microsoft. WebView2 also asks Microsoft for its own settings, also while you do nothing. The window tells it not to look for updates of its small parts. KryoSuite itself sends Microsoft nothing. More in "Privacy".

## New in this version, and what isn't tested

- The new settings for graphics cards with 2 to 4 GB were measured with part of a bigger card's memory, and by hand on one laptop with an NVIDIA MX250. This version itself hasn't been tried on such a laptop yet. Please tell us what you see.
- LFM3 1.7B and MiniCPM5 2B are quick, but they know less and make more mistakes than bigger models. Check what matters to you.
- When a very long chat is summed up, the AI can leave single facts out. The chat itself keeps everything.
- Sending a report with "Tell us" was tested with a stand-in mailbox, not yet with the real one from a second PC. If it doesn't go through, the report stays saved on your PC.
- If a new version doesn't start, the version before comes back by itself. That can take about 4 minutes, and the small window only says "Opening KryoSuite". Please wait.
- The new rules (finding the right maker, starting a program once, comparing with your wish, long chats) were mostly tested with made-up answers. Please tell us where they get in your way.
- What came with the last versions ("Kill everything", long chats, half files, waiting for a build) was tested with made-up answers. Real jobs with a big model for many hours are still to come. Please tell us what you see.
- The AI can still say that it ran a test although it didn't. KryoSuite notices many of these cases, not all. If it matters, ask: "Show me what the test printed just now."

## If Windows stops the setup

- "Windows protected your PC": click "More info", then "Run anyway". Only if you got the file from KryoSuite's own page on GitHub, or directly from someone you know.
- A message that names "Smart App Control": Windows allows no exception for one program there. KryoSuite isn't signed yet, so it only runs with Smart App Control off (Windows Security > App & browser control > Smart App Control settings). That lowers the protection for ALL programs, so it is your decision. Newer Windows versions let you switch it on again, but then KryoSuite is blocked until it is signed.
- Please don't switch off your virus scanner or anything else. KryoSuite never changes these settings.

## Not repaired yet

- A very big model that has an engine of its own can be started twice when it loads slowly and you send your message again. You see it by the PC getting very full and slow. Until then: wait until the model is loaded, and don't send the message again. If it happened: press "Kill everything", then ask again. Repaired in 0.2.28.
- Going back with "Versions" in Settings puts back almost everything. Three small program files and the version number shown stay the newer ones, and the page doesn't reload by itself. KryoSuite still starts and works. Until then: close KryoSuite and open it again afterwards. A repair is planned for 0.2.28.
- Very small models can still mix up "I" and "you", less often than before. Until then: choose a bigger model if your PC has room for one.
- Pictures are made with about 1 megapixel, for example 1248x832. "8K" in your wish doesn't change that. Until then: "make it bigger" enlarges the finished picture up to four times. That isn't the same as a picture made in that size.
- Nobody looks at a finished video before the AI says it's done. Doors, hands and faces can be wrong. Until then: look at it yourself and say what is wrong.
- The first sentence of an answer can take a while, because the model loads or thinks first. Until then: a smaller model or "Think: low" answers sooner.
- "Read aloud" can take most of a minute to start. Until then: let it read a longer piece at once, the next parts come faster. Planned for a later version.

## Windows programs you make

- Programs: a timer that counts your rounds by itself and a coffee list with an amount for each person came out with flaws. A forecast ("when will I have saved it") from only one or two entries is not realistic.
- Card games made in the chat: who has won was wrong in our test. We added a rule for it, but haven't tested it again.
- Programs made by the program maker can look finished and still drop or change something you typed in. "Ready" means that it opens, its buttons do something and nothing crashed. It doesn't mean that every number is right. Type in a few entries you know, close the program, open it again and compare. The next version is planned to check this by itself.
- A program that renames photos can leave some out without saying so, or rename other files too. Try it on a copy of the folder first.
- Programs made with an older version can still lose entries when they are open twice. While another program, for example a backup, is holding their file, they can show an empty or older list. Don't type anything new then. Close it, wait a minute and open it again. Once you have such a program changed, it gets the repair.
- If you have a page turned into a Windows program, a price, opening time, address or color can still differ from the page. Please compare them and tell KryoSuite what to change.
- Text size, contrast and keyboard were tested in a browser, not with a real screen reader program and not with a real change of the text size in Windows.
- When a program was changed, look it over once: something that worked before can be missing.
- KryoSuite can call a program done although it doesn't open. If that happens, you can try writing: "It doesn't open. Start it yourself, read the error and fix it."
- KryoSuite can say a finished program does things it doesn't, even when you ask. Open the program and check it. If something is missing, you can try writing: "Look at the program itself. Add what is missing:" and name each point.
- How good are the programs? We had everyday programs made with Qwen4 35B, a large model, and judged each one. Version 0.2.19 (December 25, 2026), ten wishes, each made twice: 2 good, 7 with a small flaw, 11 not usable. After repairs, version 0.2.20 (December 26, 2026), twenty new wishes: 10 good, 5 with a small flaw, 5 not usable. Newer versions, this one included, haven't been measured this way yet.
- Small chat models (about 9B and smaller) often don't manage a whole Windows program. You then get what opens, with a sentence about what isn't right yet, or a plain "no program". A bigger model works much better.
- If a program fails its test, KryoSuite says so and offers "Try again". Even with a big model that happens now and then.
- Programs made by the AI run like any other program: they can read files and use the internet.
- If a file is open in another program, removing may stop. Close that program and try again.

## Pictures, video, 3D and sound

- 3D models of real things: the side you can't see in the photo is still guessed. Small writing and badges come out as shapes. The number of spokes on the wheels of 3D cars isn't reliable, also when you name it. Other fine parts are not always right either. Write what is wrong, then it tries again with another photo. Name the color you want, otherwise the new one can have another color. Models with the free 3D maker have less detail than those with the bigger one.
- 3D models of real things take longer than before, about 4 minutes on our card with 16 GB, and about 6 to 7 when a second try is needed. Cards with 12 GB haven't been timed with the new way.
- Without "Change pictures" from "Add features", the 3D model is built straight from the photo. It is the right thing then, but light and reflections of the photo stay on it.
- Talking pictures, materials and bigger videos were only tried on two NVIDIA cards, with 12 and 16 GB. Smaller cards haven't been tried.
- Talking pictures: for a longer video the parts are joined. We only tried one join.
- On graphics cards with less than 8 GB, and without one, small models can still misread numbers in pictures. Please check important numbers yourself.
- Pictures on AMD cards: not tried on a real card yet. NVIDIA cards with 8 GB haven't been tried either.
- Changing a picture, keeping who is in it and making it bigger were tried on one NVIDIA card with 12 GB: about 1 to 2 minutes each. Other cards haven't been tried.
- The picture styles oil painting, cartoon and coloring book aren't in "Add features" yet.
- Exact parts were tested with made-up answers, not with a real AI model. Measure a part before you rely on it.
- Songs, covers and the second song maker need an NVIDIA card. They were measured on one card with 12 GB: about 45 seconds for a song of 40 seconds. Cards with less memory are offered them, too, but haven't been tried.
- A cover without lyrics sings syllables that are no words. Write the lyrics into the form.
- Splitting and mixing songs: without an NVIDIA card they run on the processor, about 2.5 minutes to split one minute of music and about 9 minutes to mix two such songs on our test PC. NVIDIA cards under 12 GB haven't been tried.
- Songs, covers, splitting and mixing are free for private use only. The second song maker's songs may be sold. Read the line below each feature before you use it for business.
- Sounds: needs an NVIDIA card with 12 GB. A sound of 10 seconds takes about 2 minutes.
- Voices: only copy a voice when the person has said yes. A strange noise at the start of a long text can still get through; make that part again.
- Voices without an NVIDIA card run on the processor. That is slower, and making up or copying a voice hasn't been tried that way.
- 3D models: needs an NVIDIA card with 12 GB. Something made up takes about 2 to 3 minutes. Look at a model in your printer's program before you print it; we haven't printed one ourselves yet.
- Videos: needs an NVIDIA card with 12 GB. 5 seconds take about 17 minutes. Faces and hands can change while they move.
- Not tried yet: long videos, and sound together with a video. Smoother and bigger were tried with clips of 5 seconds.
- Setup of an earlier version went well on one real AMD card. What is new for AMD and Intel in this version was only tested with pretend cards. Songs, sounds, videos and 3D models need an NVIDIA card in this version. Please tell us what you see.

## Private things and safety

- Full control in Claude Code chats was only tested with a test program in its place, not with the real Claude Code. Please tell us when it still asks.
- Commands that Claude Code starts can't download anything, also with Full control on. KryoSuite's own chat and OpenCode can.
- Magic can only look at web pages on this PC that are in the project, the working folder or the folder with the results, also with Full control on.
- Private chats and private plans, and what was made while they were at work, stay out of the saved file unless you tick "Private chats too". The page shows how many private chats stay out.
- A script that the AI writes and starts itself can still reach another computer in your network if the name is put together inside the script. KryoSuite usually asks when the name is written out. With Full control on, it never asks.
- Blocked folders: a command that names a blocked folder inside the chat's own folder can still get past. When you block a folder, a running answer of Claude Code or OpenCode ends; send the message again. With these two, blocked folders were only tested with test programs in their place. Don't rely on it for private things yet.
- When the model searches the web by itself, it chooses the search words. Names of people you know are taken out, but one without any hint ("my son", "a letter to") can still get through.
- Full control is new and was only tested with made-up answers so far, not with a real AI model. Please tell us when a step still asks, or when something runs that you didn't expect.
- Projects that set up git hooks while installing ask for your OK once per chat, unless Full control is on.

## OpenCode, Claude Code and long jobs

- The loop stop was tested with made-up answers. In Claude Code chats only a test program stood in for Claude Code.
- In Claude Code and OpenCode chats the program isn't told which file a button made.
- With small models, a job can end too early. KryoSuite goes on by itself once. After that, write "go on".
- KryoSuite can stop and ask which method to use. You can try writing: "Choose the best method yourself and finish the job."
- On a very busy PC, OpenCode can ask for an OK it doesn't need.
- If a very long job ever seems stuck (the step number doesn't move for more than 10 minutes): press Stop and try writing: "Go on with the job. Look at the files first." Please report it.
- A very long job whose progress is hard to check can still stop at step 300. Then press Continue, or try writing: "Go on from where you stopped."
- "Use this PC for you" and OpenCode were only tested with made-up answers so far, not with a real AI model. Stay beside it the first time.
- While a waiting message goes out, words you are just typing in the box can disappear.

## Install, update, move

- The new window wasn't tested on a PC without Microsoft's WebView2, and not with an older button pinned to the taskbar. If a pinned button does nothing, pin KryoSuite again from the Start menu.
- Updating from the real setups of 0.2.23 and older wasn't tested: they hold the file that Windows Defender takes away, so we didn't open them again. The update was tested from a rebuilt 0.2.22 and 0.2.23 with harmless stand-ins for that file. To be safe, copy the folder "data" inside your KryoSuite folder before you update.
- Not tested with this version: Windows 10, Windows Home, Smart App Control switched on, installing on a FAT32 or network drive, a real power cut during the setup, and a real small download in the setup.
- "Save or bring back everything" was tested with made-up PCs only. Not tested: a real second PC, a USB drive, a network drive, a full drive, and more than 700 MB. Keep the old PC until you have seen that everything is there. A lost password can't be recovered.
- You can't go back to a copy of KryoSuite itself that was saved before 0.2.19: only a part of it was kept then. KryoSuite says so and changes nothing.
- A saved file with a password takes about 1.5 minutes for each GB.
- Seen in our tests: an amount was rounded without a word, "45 min" was saved as 30, a price that was typed in was ignored, and stars went to the wrong recipe.
- Looks remembered only by the old browser window start fresh once. Chats and saved settings stay.
- An older version stays in its folder when you choose another one for the update.
- What you added on another drive ("KryoSuite models", "KryoSuite features") stays when you remove KryoSuite. It tells you where.

## Everything else

- The one card before a download was tested up to the card, and with a made-up download. A real download after a real click is not tested yet.
- Putting older creations in order was tested with made-up folders, not with a really full drive.
- If your working folder and "My Creations" are on two different drives, a finished creation can fail to move there. The usual folders are on one drive, where this doesn't happen.
- The NVIDIA setting was tested with a pretend driver only.
- If KryoSuite restarts in the middle of an answer, the answer goes on, but the page can show a network error for a moment.
- Not tested: dragging from Windows into the window with a real mouse, and dropped files over 700 MB.
- A change you ask for isn't always made completely. Read what the chat says about it, and look for yourself. If something is wrong, write in the chat what you typed, what came out and what should have come out.
- When you drop a folder into a chat, KryoSuite's copies of files whose name begins with a dot, a line or a minus lose that sign (.gitignore becomes gitignore). Copied program code may not run then. Your own files stay as they are.
- "Every Monday at 9" was only tested with made-up answers, not with a real AI model. It only works while KryoSuite is running. KryoSuite doesn't start by itself with Windows, so after a restart please open it once.
- "Every file in a folder" was only tested with made-up answers, not with a real AI model. Look at the first result. It only understands English wishes. PDF and Word files come back as simple Word files, without pictures and layout. Not tested: PDFs written by Word, and files that are only in the cloud. It doesn't do sound, films or old .doc and .xls files. A folder you drop can have up to 5000 files and 20 GB; a single file over 1.5 GB is left out.
- "Add it and carry on" hasn't been tried with a real download yet.
- If "Go back to the version before" finds no copy of your entries from then, it says so and asks first.
- In bigger projects Magic can ask more often than it needs to.
- Without a graphics card, the speeds were measured on one PC with 32 GB. Yours can be slower.
- The note "There is room again" can stay away in a few cases where loading again would help.
- Longer chats were measured on one NVIDIA card with 12 GB. Other sizes were tried on that card with part of its memory, or calculated.
- The new buttons were tested by a program, not with a real mouse and keyboard.
- Rarely, a web page is called ready although something in it doesn't work.
- "Normal" at the top right does not yet say when a model is too big for the graphics card.
- Making a program can take long with a slow model. Stop ends it at any time.
- Asked for a better model, small models can still answer vaguely.
- After a game, the model stays at its smaller size until it is loaded again.
- On a very slow or fully busy PC, KryoSuite can take a model for stuck when nothing has come for 2 to 5 minutes, and ask it again or load it again. What is written is kept. If the job pauses, press the button to go on.
- Words you add just after an answer ends, or while you change chats at that moment, can be lost.
- KryoSuite opens and tests every Windows program before handing it over, but mistakes can remain, for example a wrong result after pressing a new button. Check results that matter to you, and tell the chat what is wrong: it changes the program. Ask in the same chat where the program was made.
- In the Developer view, pages and games aren't checked before they're shown. In Magic they are.
- When the graphics card is completely busy, the moving background may stand still for a while. It moves again by itself.
- Help doesn't explain everything yet.
- Changing a program: if another program, such as a virus scanner, holds a file at that very moment, no copy of your entries is kept. Your entries stay in the program and the chat says so, but "go back to the version before" then can't bring back the entries from then. Seen once in 7 tests; it is older than this version.

## Coming from 0.2.16 or older

Until you have updated, don't open web projects from strangers while KryoSuite runs. There is one more reason to update. When the AI read a specially made text or web page, KryoSuite could contact another computer before asking you. That computer could have received words from your chat. Depending on your Windows settings, Windows may also have sent it your sign-in name and a scrambled form of your Windows password, never the password itself in plain text. We don't know of any case. This version asks first. 0.2.13 to 0.2.16 have been checked and have it; please update from any older version too. If you let KryoSuite read files or pages from people you don't trust and want to be safe, change your Windows password after updating.
