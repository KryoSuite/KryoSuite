# Changelog

All releases of KryoSuite, newest first. The form follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions count up as in [Semantic Versioning](https://semver.org/) and start with 0 while KryoSuite is a beta.

## [0.2.30] - 2027-01-02

**Your creations in a folder you can find, and problems that no longer get lost.** Reports are more private, too.

### Added

- **Creations folder:** what you make goes into "KryoSuite" in your user folder, next to Documents, not into a hidden folder of Windows. The first setup shows it and lets you change it. If you have KryoSuite already, it asks once; nothing moves without your yes. Pictures in old chats still open after the move. Later: Settings, "Creations folder".
- **Problems on this PC** in Settings: every problem is written down by itself, also when its message is gone, when KryoSuite was cut off, or when something took far too long. You can report one or all of them, or delete them. The list stays on your PC.
- A message about a failure stays until you close it, and has "Report this" when it isn't something you can put right yourself.
- Words you typed but didn't send come back after closing KryoSuite, a crash or a power cut. Private chats are left out.

### Changed

- **Reports hold no error text any more,** because a file name or a word of yours could stand in it. Only fixed words, numbers and what you write yourself. Before, a report from the setup window could hold error text and the last lines of its notes, and a report could name a model file of your own. Both only went out after you pressed Send.
- **A pressed button shows at once that KryoSuite works on it,** also on a slow PC.
- Without a model, the model field says "No model yet" and leads to Add features.
- Gray buttons on a model's page say why they can't be pressed.
- Opening KryoSuite asks fewer things twice.

### Fixed

- **Removing KryoSuite** says "gone" only for what it checked, and lists what is still there with its place. Before, a few small files could stay although it said everything was gone.
- Removing KryoSuite never deletes a creations folder outside its own program folder.

## [0.2.29] - 2027-01-02

**Your settings, in your hands.** Every setting of a model in plain words, with presets, a check and a way back. And a page that shows where your tokens go.

### Added

- **A settings page for each model** ("Change presets…" in the model list): every setting of its AI engine in plain words with its technical name, what higher and lower do, its default and a way back. The most used are on top, the rest by topic, with a search. Memory and speed follow while you move a slider.
- **Presets in the model list:** yours first, then KryoSuite's (Safe start, Long chats, Faster answers), each with what it costs and when to pick it. Save your settings under a name; ideas for the name fit what you changed.
- "Check it now" loads a model with its settings, asks three test questions and measures the speed. Each preset says whether it was checked on this PC.
- Click the context bar below the chat to change the context size, KV cache quality and temperature. Each size says whether it fits this PC.
- If a model doesn't load with new settings, the ones from before come back by themselves.
- "Make it faster" on a model's card looks for drafters that fit, on your PC and online, tries them, and keeps one only if answers finish sooner and stay just as right.
- "Compare the two": you have the same model in two packings? Both get the same questions, and KryoSuite says which is the better choice on your PC.
- A model's page finds the same model packed by others, judged for this PC.
- A model with an engine of its own has a settings page and presets, too.
- **"View my usage":** how many tokens this chat and all of KryoSuite have used, and where they went: reading, thinking, writing. One button in the context panel, also in Settings and by search. The numbers stay on this PC.
- **Automatic backups** of chats, settings, your own rules, learned skills and the model list. Small and quiet, with a limit you can change, an off switch, and another drive if you like.
- Dice, stopwatch, timer, notes, to-do and shopping lists start from finished, tested programs. The answer says so, and what the AI changed. "Write it from scratch" gives you one of its own.
- Setup: when Microsoft's Visual C++ files are missing, a button opens Microsoft's own download page.
- Qwen3.5 2B, uncensored, in the model list: for weak PCs, and it reads pictures.

### Changed

- **Add features fits on one screen.** Every box is closed at the start and says in one line what is in it. Searching opens what matches; a running or failed download stands at the top.
- Every box, list and section in KryoSuite starts closed, each time you open its page. Menus close with their own button, a click beside them, Esc and Tab.
- Times are written in everyday words: "8 minutes" instead of "463 s".
- "Back to default" stands at every setting, also for theme, glow, startup movie, sounds, text size, Create's "More choices", automatic backups and storage. Settings says how many you changed and shows only those at a click.
- Thinking levels: only those the model really has. A missing one is never replaced in silence.
- A speed is called "measured" only for exactly the settings it was measured with.
- Ask for a "look up table" or "ngram tables" in any spelling: the chat explains it and gives both names.
- Small models answer short questions directly instead of opening a tool, and know their own drafter.
- Small programs get the name of what they are, not "small program".

### Fixed

- **Update shows at once what it does,** also on a slow PC: "Checking the file (40%)". More clicks do nothing. Before, nothing seemed to happen, and a second click could take the update back: "The new version didn't start here". If you saw that with 0.2.28, it was most likely only the second click.
- **Settings on a slow PC:** right after the start, a click on Settings could end with "Cannot read properties of null". Now KryoSuite says "Still starting", keeps your click and opens it as soon as it can. If its first answer fails, it asks again by itself.
- **Exit** says "Closing" at the first click, also when KryoSuite is busy.
- **"The first try didn't work" in Add features** (for example "Search the web"): KryoSuite cleans up and tries once more by itself, gives a slow PC more time, and says what was in the way. Damaged parts are fetched anew with "Try again".
- The word "Harness" stood alone on a PC with only KryoSuite's own agent. Now the picker stays and names it.
- "A download stopped" is only said when a download stopped. The download list has the "Report this" button, too.
- Looking for a new version: at every opening and every four hours while KryoSuite is open. Before, it was once a day, so a repair could reach you a day late.
- When KryoSuite hangs in the background, opening it again asks if it should be ended and opened anew. Before, it only said to try again in a moment.
- "Try again" for a damaged feature waits when another program holds one of its files for a moment.
- "Versions" in Settings: after going back, KryoSuite shows the right version number again and says plainly that it has to be closed and opened once. Two versions saved in the same second no longer overwrite each other.
- Updates: when Windows doesn't say which programs are open, the setup still notices that the new version runs.
- On a slow PC the model list is checked with more time. If it still couldn't be checked, you are asked before anything is saved, and the last working list comes back by itself if the engine doesn't start.
- "When I close KryoSuite": the update no longer shows KryoSuite's window for a few seconds.
- A big engine that is still loading is waited for, never started a second time.
- Asking for "a timer for work" is no longer treated as a special order.

## [0.2.28] - 2027-01-02

**Two repairs: the preview beside the chat goes where you put it, and searching for a model finds and shows it.** Everything else is 0.2.27.

### Fixed

- The preview beside the chat was stuck near the top in KryoSuite's own look: its handle moved only a little, and in a low or narrow window it was missing. Now it is always there. Drag it up or down and the preview stays where you let go; the box above it fills the space. Double-click: normal size. KryoSuite remembers the place.
- Add features, your own chat model: "Look at it" often seemed to do nothing. Many pages with a good model were refused because of one small extra file beside it. Now every size on the page is shown, also models that come in two parts.
- Every size on a page has its own line: how large the whole download is, and a green, yellow or red light with the reason. The one that suits your PC best is marked, and you can choose any other.
- "Look at it" always opens the page, right where you clicked. If KryoSuite can't run what is there, you see the files and one plain line why. If it isn't sure, it says so and you decide. Models made for another program stand further down, marked.
- The search understands a size in any spelling and any order, for example "qwen4 iq3_xxs heretic-v3" or "q4km", marks the pages that have it and chooses it for you. If nothing has all your words, it shows the closest ones and says so.

## [0.2.27] - 2027-01-01

**The first version for everybody.** KryoSuite is now free software under the GNU General Public License, version 3 or later, and its source code is public. It stays a beta: everybody who uses it is a tester. The versions before could be downloaded, but their source code wasn't public.

### Added

- New for weak PCs: LFM3 1.7B and MiniCPM5 2B, each in several sizes.
- A model you already have can show its other sizes, with memory, speed and the best one for this PC.
- Downloads can be seen everywhere: where you clicked Add, on top of Add features, in the Jobs tab, in the model list and as a small button at the top. Pause, cancel, try again and "Use it now" are right there.
- The model list is sorted by family and opens with the models only. A click on a model shows its versions. It says if the loaded model is whole on the graphics card.
- "Can you write a program for me?" gets one short question with examples first. A clear wish ("a dice roller") starts at once, as before. The same for pictures, songs, videos, games, pages and 3D models.
- KryoSuite says how long a program will take, from the speed your model really has on your PC.
- Messages only, or Show the work: you choose how much of the AI's steps you see.
- Each method says in an empty chat what it does. Other switches say in one line what changed and from when it counts.
- After work on program files one quiet line says "Not checked" when nobody started or tested them.
- On a slow PC a small model answers right away instead of thinking for minutes. One line says so, with the button "Think longer about this". A thinking level you pick yourself always wins.
- Developer: "How to read a model name" in Help. Paste a name, and every piece is explained, with what fits this PC. Questions like "what does Q4_K_M mean?" are answered from the same list, without the model guessing.
- Developer: Edit models (models.ini) checks each line before it is saved. A wrong one is named in plain words and the engine keeps running. "Bring back the last working list" is one click away. If the PC is too busy to check the lines, you are told before anything is saved, and the last working list comes back by itself if the engine doesn't start. An entry that isn't in the model list says why.
- Developer: a drafter (the small second model that guesses ahead) is recognized and explained, and the model's card says whether it is really working.

### Changed

- Work Mode is now **Priority: AI**. Desk Mode is now **Priority: Shared**.
- The list Chat, Workflow, Plan is now called **Method**.
- "Chat engine" is now **Harness**: the program around the model that opens files, runs programs and brings back results. "AI engine" only means the program that runs the model.
- "Game Mode: free up my PC" is now **Free up my PC**. "Game mode" can mean two things, so KryoSuite asks which one where both exist.
- "Context size" (how many tokens the model keeps in mind) and "KV cache" (the memory that holds them) are no longer both called chat memory.
- None of these new names changes your settings. Typing the old words still works.
- Gallery: the tab is there on a new PC from the start, with one button for each kind. "Show older ones" reaches everything you made.
- Plan changes nothing before you say yes.
- "Free up my PC" also ends voices, picture makers and the shared engine.
- Full control no longer stops with "Press Continue". It tries another way, or ends with a plain summary: done, didn't work, what would help.
- Self-improve copies KryoSuite's own files before a job starts. Afterwards KryoSuite itself says what changed and whether it is faster, with numbers. A change that brings nothing goes back.
- Very long chats get one tidy summary that says nothing twice. The chat itself keeps every message, as before.
- While the AI changes a program, KryoSuite looks at once whether the file still loads and whether something other files need is gone. (Python and JSON are really read, for other languages only the names are compared. Not in OpenCode and Claude Code chats.)
- Small models (Qwen3.5 0.8B to 9B, LFM3 1.7B) are asked the way their makers recommend.
- Plain questions get a plain answer: small models no longer look through folders first. "How capable are you?" and "Are you faster now?" are answered with the real numbers.
- An exported chat lists every step, if it worked, how long it took and the numbers of each answer. What a step found can be added with a tick.
- Models download over several connections at once where the publisher allows it. An address that runs out in the middle is renewed by itself.
- Every size is counted the same way, as Windows does (1 GB = 1,024 MB). Hugging Face shows slightly larger numbers for the same file.
- Exit asks when a download is still running. What has arrived is kept.
- The status page keeps what is finished in one closed line and says why something waits.

### Fixed

- A question in a small box keeps the keyboard until it is answered. Renaming something right after the start no longer lands in the chat.
- KryoSuite opens when another program, or a second KryoSuite, already uses its connection (its port). It takes a free one by itself. Before, it said "KryoSuite didn't start".
- A model that couldn't use tools on this PC is told so. It no longer offers files, settings or commands so easily.
- The first page says how much of a model goes into normal memory, instead of "fits completely on your graphics cards" when a part of it doesn't.
- With a drafter on, the mark `</think>` could stand at the start of an answer. It doesn't any more.
- A graphics card with 2 to 4 GB and no screen on it was left out or used only in part. KryoSuite now uses nearly all of it, so small models write clearly faster there.
- Ling 3.0 tiny was called too big for a PC with 8 GB. Its memory was counted more than ten times too large.
- The warning about memory names what a model really used on this PC, no longer the much higher amount it only reserved.
- A model that repeats itself is stopped after a few lines, also when a few words or the number differ. A small model that keeps trying a step that doesn't work, or searches without finding anything, answers in words instead.
- Thinking ends in time on slower PCs and with little memory, and "Answer now" ends it at once. It no longer shows up in the answer although it is off.
- Very small models mix up "I" and "you" much less often, and a model knows the name you see in the list.
- Stop ends the work itself, not only the answer: tools that hang, long file searches, mouse and keyboard steps, pictures, videos, long spoken texts and building a small program. Another chat's picture goes on.
- The side panel can be made smaller again after it was pulled all the way up.
- The first tour no longer takes the keyboard away while you type.
- What KryoSuite learned and you deleted stays deleted, also after a restart.
- A model on a drive that isn't plugged in says so, and is back by itself once the drive is. The chat goes on with another model meanwhile and says which.
- A refused download says why: sign-in or terms, too many requests, or really gone.
- The picture maker tries a second time by itself when it doesn't start, and then says why.
- When another program takes KryoSuite's connection, its name is shown.
- A call, or a program that keeps the microphone open, no longer holds an update back in silence. KryoSuite says what it waits for, and "Load it now" goes ahead. This counts from the next update on, too.
- After "When I close KryoSuite", the update goes in and KryoSuite stays closed. That counts from the next update on: the version you have now carries out this one.
- When an engine lacks Microsoft's Visual C++ files, a button opens Microsoft's own download page.
- No more false warning that a harmless question could harm the PC. A risky step is still checked when it comes.
- While a model only reads, the line below the chat no longer says it may be stuck.
- KryoSuite's log no longer holds your Windows name.
- The model list keeps its room in a narrow window, and searching in Help shows results also when the side panel is low.
- After the very first start the page no longer hangs now and then.

## [0.2.26] - 2027-01-01

### Added

- "Tell us" can send. What you wrote is locked on your PC, so that only the maker of KryoSuite can read it, and goes out only when you press Send. "See what gets sent" shows all of it first. The mailbox is a small service at Cloudflare; a report is deleted there once it was picked up, at the latest after 60 days.
- A small "Report this" button beside messages about a problem.
- Fastest settings: KryoSuite tries on your PC with which settings a model finishes its answers soonest, and keeps them only if the answers are just as right. You are asked at the first start. It stops as soon as you, a game or an answer needs the PC, and one click brings the old settings back.
- After a model is set up, it does one short real job. If it can't use tools, KryoSuite takes the next best one instead of leaving you with it.

### Changed

- Long chats are summed up in one go instead of piece by piece. What you decided in a chat is kept word for word.
- When the AI says that it ran or tested something, KryoSuite compares it with its own records and asks it to put that right. It doesn't catch every case.
- The first setup goes on by itself after a short dropout of the internet.
- The log says when an update went back, and why.

### Fixed

- Updating with the button to 0.2.25 didn't work: its setup asked for the version under a wrong name and put the old version back. From 0.2.24 and 0.2.25 you now get straight to this version.
- Closing the window in the first seconds stays closed.
- When nobody sees KryoSuite's window (minimized or wholly covered), its moving background rests at once. Before, it went on for up to a minute.
- The small window of an update shows its whole text on screens with large scaling.
- Uninstalling waits until KryoSuite's window has really closed, instead of stopping halfway.

## [0.2.25] - 2026-12-31

### Security

- KryoSuite also watches small Python programs the AI writes and runs: if one tries to open a folder you blocked, or to reach another PC, it is stopped or you are asked first. This stops mistakes. It is no wall against a program made to do harm, and it doesn't cover programs in other languages, chats in OpenCode or Claude Code, or Full control.

### Added

- A model that can't see pictures or use tools borrows that part from a model that can, only for the job that needs it. You don't switch anything.
- A list of what KryoSuite downloaded and what it is for. It suggests only parts that were replaced by newer ones; one click removes them, one click brings them back.
- One sentence says where the model is loaded and why, for example that it is too big for one card alone.
- The chat names the folders the AI looked into.
- A big model with its own engine (Nano) gives the graphics card back when it isn't used: after 15 minutes, or after about 2 when another program needs the card. The next message brings it back. The minutes are in Settings, 0 means never.
- Know-how for online games with several players and for big builds such as a game engine: the AI opens it when the job needs it, with a plan in steps that must have run before the next one starts.
- 3D films and animations: the AI plans the shots, builds in a Blender scene of its own for each job and looks at pictures of it. A scene you have open in Blender is only changed when you ask for it, and a copy is saved first.

### Changed

- Qwen4 looks at pictures more closely and reads small text in them better: 47 of 48 texts right in our test, 37 before.
- In a plain talk the AI no longer hunts through one folder after another. After two looks without a find it says so.
- For models that go through their layers twice (Nanbeige), enough room is kept on the card.

### Fixed

- After "Kill everything" nothing loads the AI again by itself. Before, a chat that was being summed up could start a big model again seconds later. Your next message, or a button that needs the AI, starts it.
- The AI no longer quietly replaces a longer file with half of it. When an answer was cut off or text is missing, the old file stays and the AI does it again.
- A long chat that is full is no longer read again from the beginning at every step, so big jobs go on much faster.
- Summing up a chat stays in sight and can be stopped. A message you send meanwhile stays on the screen and is answered once.
- While a build or a download of the job is still running, looking at it again no longer counts as going round in circles.
- The AI is told correctly how a build ended. Before, KryoSuite could say that parts were still running although all was done, and the AI waited for nothing.
- When you say no to starting programs in a chat (or press No twice), KryoSuite doesn't ask again there. It goes on, checks by reading, and says plainly what was never run. "You may run it" brings it back.
- A chat with one very long old message no longer ends with "too long" on a model with little memory. The model gets a shorter summary, and your chat keeps everything.
- A long file is read to its end. Before, the model got only the first 30,000 characters of a file or a long result, and nothing told it so. Now it reads on in parts, and every cut is named.
- When the same step brings nothing new, KryoSuite doesn't stop at once any more. It tries up to two different ways by itself and says so. Only then it asks you, with one clear question.
- When a long chat was shortened in the middle of a job, the AI can open a file again and really gets its text. Before, KryoSuite could answer "you have read this already" although that text was gone, and the job went in circles.
- Say "Remember this everywhere: ..." and KryoSuite shows you the rule word for word. After your click it counts in every chat, with every model and in every project, also in OpenCode and Claude Code chats. See, change or remove your rules under Settings, "Rules for every chat", or write "show my rules".
- KryoSuite now gives every chat the same short working rules for files and programs: build after each change, repair the first error first, change parts instead of whole files. You can switch them off in the same place.
- "That went wrong twice" no longer appears when the AI only went round in circles. It stays for real faults.
- "Changed ... Put it back" lists the files you care about: what a build writes for itself (.pdb, .obj, .tlog and others) is left out, and files the AI changed with its file tools outside the chat's folder are in it.
- The line "Summing up the older messages" now ends with how full the chat is and about how long the next reading takes.
- Pictures attached in OpenCode and Claude Code chats reach the model now.
- My Creations can be moved to another drive: everything is copied and compared before the old one goes.
- A missing or cut-short model file is noticed before the maker stops, and only that file is loaded again.
- The AI engine starts again when an old start file is missing, for example because a virus scanner took it.
- When you close the window in the first seconds after the start, it stays closed. Before, KryoSuite could open it again once.
- The last chat opens again at the start, every time.
- The working sound no longer stops in the middle of a job. When the sound output went to sleep, it wakes up again by itself.

### Removed

- A small helper script no longer has a mode that stays running in the background. It was never used. The "Fix it" button works as before.

### Known issues

- Plan: the AI is told to show its plan first and wait for your yes, but KryoSuite doesn't enforce it yet. A model can start too early. A real lock is planned.
- The ticks Files, Studio, Desktop, PC control and Browser only decide in KryoSuite's own chat engine. OpenCode and Claude Code bring their own file tools, whatever is ticked.
- Private: the AI's web search and web pages are off. A command or program that the AI starts could still go online by itself. Look at the card before you press Allow, and don't use Full control in a private chat if that matters to you.
- A tick you take off, or Private switched on, while an answer is being written may only count from your next message. Press Stop if it should count now.
- In a very long chat the summaries of the older parts add up. The AI then reads their beginning and their newest part, but not the middle. With a small memory (32K) it also has to make room more and more often, and gets slower. The chat itself keeps every message. A repair is being tested.
- When a very long chat is summed up, the AI can leave single facts out. In our test with a large memory it still knew between 123 and 144 of 144 facts. The chat itself keeps every message. A repair is being tested.
- Not tested for this version: a first setup with a real download, a PC without WebView2, and any PC other than the one it was built on.
- Not signed yet: Windows can say "Windows protected your PC" when you open the setup.
- A virus scanner can still remove KryoSuite.exe, the program that only draws the window. If it happens, KryoSuite opens in your browser and your chats stay. Don't restore the file, and tell us the exact message.

## [0.2.24] - 2026-12-30

### Added

- KryoSuite looks once a day whether there is a newer version, loads it quietly and puts it in with one click or when you close KryoSuite, never in the middle of a job. Your chats, settings and models stay. In Settings you choose: by itself, ask me, or off. It finds nothing yet, because our page on GitHub is still private.
- This page: what's new, known issues, what we're working on, privacy and how to report, inside KryoSuite.
- "Tell us": write an idea or a fault in a simple box. It is saved on your PC and you send it to us. Nothing goes out by itself.
- An edge above the preview in every Developer look: drag it up and the preview gets taller. Double-click for the normal size. KryoSuite remembers it.
- A short walk along the switches the first time you open Developer. Skip it with Esc.
- Most games are noticed by themselves: planned jobs and KryoSuite's own work wait until you're done playing.
- If one of several graphics cards stops answering, the AI goes on with the others by itself, and uses all of them again when it is back.

### Changed

- An order is the approval: the AI works through to the last piece without asking in between. "One piece at a time" is the order of the work, not a stop. Values it had to choose are marked and listed once at the end. It still stops when you say so ("wait for me", "show me first"), and permission cards stay as they are.
- When a wish needs a switch that is off (Studio, Files, Browser), KryoSuite uses it for that one job and says so. Private chats stay offline, and what you set to "Keep off" stays off.
- A new file in the chat's own folder needs no OK any more. What was there before still does.
- Before the AI says "ready", a program it wrote is started once, failing tests count, and the result is compared with each point of your wish.
- Everything made in one chat lies in one folder with one name.
- A long chat is no longer read from the beginning again each time the AI does something on the side.
- Models with little memory get the same rules and tools in fewer words, so more room is left for your chat.
- Exit says "Closing KryoSuite…" and closes the search helper, too. Another page that is still open says that KryoSuite is not running.

### Fixed

- "HTTP Error 500" while a long chat was summed up: KryoSuite now asks again in clearer words, then in smaller parts. If that fails too, the chat stays complete and you can go on.
- When the AI engine couldn't read an answer, its text stayed in the engine's log. That text is taken out now.
- An endless repeat is also noticed when a file search brings the same names in another order.
- The same command with the same result is stopped after three times, also when it has a time limit. Before, up to 60 repeats were possible and filled the chat's memory. A long result that is the same again now stands in the chat only once.
- Summing up a nearly full chat no longer goes round in circles without freeing room.
- When a very long chat gets full, all of it is summed up now. Before, only the last part was, and older answers of the AI were dropped without a word. Your own messages were kept. In our test with a chat of about 95,000 tokens, 24 of 24 facts stayed, before 1. It takes longer: about 40 to 60 seconds.
- "Do this again" makes a new picture instead of enlarging the old one.
- Pictures and videos that the AI made with a command or a script of its own show in the chat and in the preview.
- Asked how fast it is, the AI gives the numbers measured on your PC.
- Names of people you know also stay out of web searches in OpenCode and Claude Code chats.
- Words you add while an answer runs arrive exactly once, also with two windows open.
- After a very long chat was summed up, your own words still stand there letter for letter.
- A picture you add after "Change it" is used, or KryoSuite says that it wasn't.
- The speed (words per second) also shows when KryoSuite runs in your browser.
- "New chat" inside a project starts a new chat in that project.
- The working sound goes on when you switch to a look with sound while the AI is working.
- KryoSuite's window is written new. It is there right away and shows KryoSuite's page a few seconds later, takes over the place and size of the old one, has its own icon beside the clock, and says in plain words when Microsoft's WebView2 is missing or doesn't work.
- "Kill everything" and Exit also end a big model that runs in an engine of its own, and the graphics card is free at once.
- A model with an engine of its own keeps its chat. Before, the first message could move the chat to another model and say that the first one "isn't here any more".
- When something is too long and only a part is used (project knowledge, a folder's list, a search), KryoSuite says so.

### Known issues

- Microsoft Defender removed the window program of 0.2.22 and earlier versions, and on 29 December 2026 also the one of 0.2.23. The window of this version is new and wasn't reported on our own PC so far, but we can't promise that for other PCs.
- Not signed yet: Windows can say "Windows protected your PC" when you open the setup.
- A virus scanner can still remove KryoSuite.exe, the program that only draws the window. If it happens, KryoSuite opens in your browser and your chats stay. Don't restore the file, and tell us the exact message.

## [0.2.23] - 2026-12-28

### Security

- Please update, also from 0.2.22: a page that another program shows on this PC, once it was open in your browser, could give KryoSuite orders in your name. Pages from the internet couldn't. That is closed now.

### Added

- A button with the word "Exit", always in sight, in every look. One click closes all of KryoSuite and frees the graphics card and the memory. If something is still being made, it asks once and names it. What stands in the message box is kept.
- The X only closes the window. KryoSuite stays ready beside the clock then, and a running job goes on. If KryoSuite runs in your browser, there's no icon beside the clock: use Exit.
- If KryoSuite's window ever crashes, it doesn't come back by itself. Open KryoSuite again, your chats are there.
- With Game Mode on, nothing loads by itself any more, also not when you open KryoSuite. The page says "Game Mode is on" with one button.

### Changed

- When the AI begins to write or think the same thing over and over, KryoSuite stops it, takes the repeats away and lets it go on another way. When that doesn't help, the answer ends with one sentence and a button. The same goes for a step that brings the same result three times. This works in KryoSuite's own chats and in OpenCode and Claude Code chats.
- Words you add while a long job runs are kept, also when KryoSuite or the PC crashes.
- The Stop button is there again when an answer is picked up after a restart.
- After an unexpected restart of the PC nothing of KryoSuite starts by itself. It waits until you open it.
- Text from web pages, files and attachments is marked for the AI as information, not as orders.
- Names of people you know stay out of web searches (see "My choices").
- A switch you turn off is off, also when you click several quickly. Before, the second click could get lost.
- KryoSuite opens in the browser you normally use, not in Edge by force. A short note says what happened and that your chats and files are safe.
- A loose wish ("a picture of a castle or something") is turned into a clear plan in Developer too, not only in Magic.
- OpenCode now gets told how hard the model should think. Before, some models always thought as long as they could.
- The model list shows the speed that was measured on your own PC during the setup, and says "estimated" when nothing was measured.
- A program you had changed while another program was holding its file: your entries from then are kept, and "go back" works.
- KryoSuite.exe, the program that draws the window, does its work in the usual, documented Windows ways: it finds its own window by name, asks before it ends a frozen part, and proves by a check value that it talks to its own server.
- Microsoft's check of web addresses is no longer blocked by address. It stays switched off with Microsoft's own setting, because the window only shows KryoSuite's own pages.

### Known issues

- A virus scanner can still remove KryoSuite.exe, the program that only draws the window. Microsoft Defender did that with earlier versions on our own PC. The program in this version is built differently and wasn't reported in our tests on that one PC, but we can't promise that for other PCs. If it happens, KryoSuite opens in your browser and your chats stay. Don't restore the file, and tell us the exact message.
- Not signed yet: Windows can say "Windows protected your PC" when you open the setup.
- The update was tested over a rebuilt copy of 0.2.22 without its window program, not over a real installed 0.2.22.
- KryoSuite's own agent forgets its earlier thinking between the steps of a long job with some models. The answers and results stay. Repaired in the next version.
- When a file search brings the same names in another order, KryoSuite can notice an endless repeat later than it should. Repaired in the next version.

## [0.2.22] - 2026-12-27

### Fixed

- Exact 3D parts: "make it a bit taller" started from nothing instead of from the finished part. Now it starts from that part again.
- A model with very little memory (8K) could answer "This chat is too long" to one very long, very dense text. Now it has the room it had before.
- A picture or another creation that you renamed, or that was put in order, is found when you ask for a change by chat. Before, "put it in the page" could say that the file can't be used.

## [0.2.21] - 2026-12-27

### Added

- 3D models of real things: KryoSuite looks for real photos of the thing by itself, makes one clean picture from the best one and builds from that. A real car now looks like that car. Afterwards it compares the model with the photos, tries once more if something is wrong, and tells you when it still isn't right.
- Looking things up on the web needs no question and opens no window any more. Before something is downloaded or installed there is one card with everything on it, and one OK is enough.
- Everything you make goes into one folder, "My Creations": first what it is, then its name, then the day. For example: 3D models, Classic car, 2026-12-27.
- KryoSuite's window program is new. It starts everything itself, without hidden scripts.
- The Gallery has a button for older creations, "Put them in order". It shows first what it would do, nothing is deleted, and "Undo" puts everything back.
- You can rename a creation in the Gallery and in the file menu.
- The Gallery has its own tabs for music, 3D models and more.

### Changed

- Say what you want in your own words. KryoSuite keeps your whole first wish; what you write afterwards is only added. "The wheels are wrong" is understood as a complaint and never as a description.
- If you don't say what it should be, KryoSuite asks one short question.
- A 3D wish always goes to the 3D tool, in every kind of chat.
- Small loose pieces, and a second copy beside the model, are taken away. If you asked for several things, they stay.
- Metal stays metal: the shine of a die-cast car is no longer taken away.
- Only the name of the thing goes to the web search, nothing else from your chat. In a private chat nothing is searched.
- The AI reads pages in the background. A browser window only opens when you ask for one.
- Photos it finds are saved with the name of the thing.
- A download says beforehand how big it is, where it comes from and under which license. It is checked afterwards.

### Fixed

- Removing KryoSuite: if the PC goes off in the last moment, removing it again now finishes the job.
- The setup waits for a slow answer from Windows instead of giving up.
- A graphics card that Windows has lost is named, and KryoSuite goes on with the others.
- A part with a special license shows it once, before the download.
- The right side panel keeps its close button in every look, also when a look has wider letters.

## [0.2.20] - 2026-12-27

### Added

- Programs you make in the chat: the AI now describes the program, and a tested core builds it. What you type stays right much more often.
- First setup: one button, "Set it up for me". Pick a look while it downloads, then KryoSuite opens by itself.
- Drop any file or a whole folder into the window: a small card says what it is and what KryoSuite can do with it.
- "Put it back": when the AI's helpers changed or deleted files of yours, one line under the answer says so, and one click brings them back. It covers the folder of the chat, up to 200 MB plus finished pictures, videos and 3D models up to 1 GB, for 14 days.
- What you type while an answer runs is kept and sent exactly once, also when you close the window.
- Every look has everything now, in Developer and in Magic.
- Under a finished result are buttons for the next step, for example "Change it" or "Make a video of it". Everything else is behind "More".
- Put a picture into a chat and say "make it bigger", "cut it out" or "change it": the AI now works on exactly that picture.
- A long answer can be saved as a Word document.
- Materials: surfaces for 3D programs and games, from words or from a picture. NVIDIA card with 12 GB, about 39 GB to download.
- Pictures that talk or sing: a photo and a voice become a video. NVIDIA card with 12 GB, 32 GB of memory, about 30 GB to download. 3 seconds took about 6 minutes on our card with 12 GB.
- Bigger or smoother videos on their own, with a quick button for double size. NVIDIA card with 12 GB, about 11 GB to download.
- Making a video bigger now uses the larger model: skin looks natural, without blotches.

### Changed

- Twenty everyday wishes nobody had used before, each with one change afterwards, graded by eye: 10 good, 5 with a small flaw, 5 not usable. The causes were then fixed for all programs, and nine of those ten were tried again: 6 good, 2 with a small flaw, 1 still wrong (card games: who won). So look at the first results of a new program before you rely on it.
- If the description can't do what you ask for, the AI writes the program itself, as before.
- Programs with tabs: a screen reader can now read what is inside the tabs.
- The preview beside the chat is bigger. Its edge has a handle you can see: drag it, or double-click it for the normal size. KryoSuite remembers the size. "Full window" fills the whole window, one more press goes back.
- A finished picture, sound, video or 3D model is never replaced by a command of the AI: the old one stays, the new one gets -2, and your pages load the new one.
- Magic has a paper clip to add a photo or a file.
- What the AI does, and what it asks, now stands there in words instead of program text. Errors of the AI, too.
- "Pause background tests" stops for one hour what KryoSuite does by itself.
- For every PC: the Self-improve tab with news about new models, and more entries in the Help.
- NVIDIA cards: a setting for when the card is full. KryoSuite asks first, and can undo it.
- The KryoSuite folder can be moved after the setup.
- Full control: the commands the AI runs can use the internet, and what they send can contain words from this chat.

### Fixed

- Reminders: "every 5 pm" now means 5 o'clock, and "in 90 minutes to call Tom at noon" keeps "at noon".
- Translating a picture without words now says that there is no text in it.
- A full drive, a changed clock or a restarted graphics driver no longer stop reminders and jobs.
- After "Kill everything", words you had added go back into your box and are not sent by themselves.

## [0.2.19] - 2026-12-26

### Security

- Another website can no longer hide KryoSuite inside its own page to catch your clicks.

### Added

- When a program you made in the chat is changed, the version before is kept with all your entries, and you can go back to it.
- Save everything in one file and bring it all back, for example on a new PC.
- "Every Monday at 9 ...": say it in the chat, say yes once, and KryoSuite does it by itself.
- Do something with every file in a folder. Your own files are never changed.
- Full control now also counts in Claude Code chats. This isn't tested with the real Claude Code yet.
- "Every Monday at 9, write me a shopping list": one card shows what, when and the next time. Nothing is set before you say yes. "Remind me on Friday at 5" works, too. When a date is over or can't be read, KryoSuite says so and sets nothing.
- Each plan has its own chat. As soon as you have a plan, the button "By itself" is there: at the top, or in Magic below the box. It shows all plans; you can pause or delete them. To change one, write it in a chat.
- KryoSuite must be running at that time. If it is up to 15 minutes late, it simply does it. Later than that, it asks you once. A missed reminder is just shown.
- Drop a folder or more than 8 files into the chat, or write where the folder is, and say in English what to do with each file: translate it, sum it up, give it a good name.
- You see the first result for 20 seconds. Say what should be different, or let it go on.
- The results go into a new folder. After Stop, press "Go on". If KryoSuite was closed in the middle, it goes on by itself.
- Settings, "Save or bring back everything": your chats, projects, settings and the things you made go into one file. You choose what goes in, and you can lock the file with a password.
- Bringing back only adds. When two things have the same name, you keep both. The AI models aren't in the file; the new PC gets the ones that suit it.

### Changed

- To be honest: new programs aren't clearly better at being right yet. But when you have a program changed, the version before is now kept with your entries.
- Ten everyday wishes, graded by somebody who didn't know which version made what. 0.2.18: none good, 5 with a small flaw, 5 not usable. This version, first round: none good, 4 with a small flaw, 6 not usable. Second round: 2 good, 3 with a small flaw, 5 not usable.
- When KryoSuite notices that a change would lose what you typed, it doesn't hand the change over, or it says which detail has no place any more. It doesn't notice everything, so please look at your entries after a change. The version before is kept with everything in it.
- "Go back to the version before": write it in the same chat, or press the button with that name. What you had until then is put aside too, so you can go forward again. Close the program first.
- Lists in new programs are real tables with headings. Dates and amounts of money follow the settings of your Windows.
- When a chat has made a program, what you ask for next changes that program. A web page is made when you ask for one, or offered when a program doesn't work out. Then it is called a page.
- When a change turns dates you typed as text into real dates, day and month are no longer guessed. If it isn't clear which is which, that change isn't handed over.
- More wrong results are found before you get the program, for example 10,50 read as 1050. Not all of them are found.
- "Now make it a Windows program": the program is made from the text of the page and compared with it. What is found missing is sent back to be repaired. Please compare the two yourself as well.
- Ask for a picture, song or video when that feature isn't there yet: "Add it and carry on" adds it and then does your wish. If that fails, it says so and you can try again.
- Magic: "Earlier" has your old chats, the things you made and the steps that wait, with a search. Every answer has Copy, and a small lock makes a chat private.
- Delete a chat with one click. "Undo" is there for 9 seconds, and "Deleted chats" at the end of the list brings it back later.
- Settings count at once. The button is now called Done. Only changed folders are asked about.
- A moving dot in the chat list: still writing. A still dot: finished, not read yet.
- A short note in Windows when a long job is finished or waits for you. The switch in Settings is called "Tell me in Windows when a long job is finished or waits for me".
- Ctrl+K also finds settings, help, models, chats and files.
- After two errors in a row, the button "Check and fix" is right at the answer.
- "Open Magic" is the first button in View, "Open Developer" the first line behind the gear.
- Bigger or smaller text (90 to 200 percent) and stronger contrast: in Settings under "Easy to read", or say "make KryoSuite's text bigger". "Undo" is there for about 10 seconds.
- More of KryoSuite works with the keyboard alone, and it has more words for screen readers.
- KryoSuite now picks the longest chat that should still be quick on your graphics card. On some PCs that is as long as before. If you already have the model and nobody changed its settings, KryoSuite makes the change once, by itself.
- When the AI thinks and then gives an empty answer, KryoSuite asks again without thinking. If nothing comes again, it says so.
- The note about slow answers in long chats promises less speed than before.
- Without a graphics card, the setup suggests a small, quick model first. The big one is called slow.
- With the red button on, KryoSuite no longer asks or refuses in Claude Code chats either. We tested this with a test program in its place, not with the real Claude Code. The commands it starts can't download anything yet. Blocked folders are open in that chat, too, and the warning says so.
- Two things stay: in Plan, the plan waits for your "go", and nothing sexual that involves anyone under 18 is made.

### Fixed

- A file over 300 MB dropped into a chat is refused, and KryoSuite says so. In 0.2.18 such a file could arrive empty, without a word.
- Programs made or changed with this version open only once, so two windows can't overwrite each other's entries. If another program is holding the file with your entries, the program says so instead of showing an empty list.
- Two changes to the same file within one second: the first safety copy was written over, and the original was lost. This was in every version up to 0.2.18.
- "Something else is using the model" now has a button that asks you: wait, or load it anyway.
- Projects that you make, rename or delete in one window show in the other window at once.
- A message you typed while the AI was writing goes out in its own chat, also when you have just clicked another one.
- The list "Waiting for your OK" no longer opens again after you close it.
- "There is room again, load it again" no longer comes when loading again wouldn't help.
- The first line and key words of a deleted or private Magic chat no longer stay in Magic's own lists. What older versions left there is cleared at the first start.
- A message you add while the AI writes no longer goes out twice after Stop.
- The memory shown before the download of a Gemma model is counted more exactly.
- Small models look at pictures more finely on graphics cards with 8 GB or more. In our test with 24 pictures of our own, the two small Qwen3.5 models read 11 and 12 numbers right before, and all 24 now.

## [0.2.18] - 2026-12-25

### Added

- The setup opens in KryoSuite's own window, not in a browser.
- Make pictures, songs, voices, videos and 3D models on this PC: see "Add features".
- AMD and Intel graphics cards are shown, and the setup suggests a model that fits them.
- Projects have colors, and you can move chats into them.
- New in "Add features": describe a picture, or change one you have, and it is made on this PC. The first one took 28 seconds on a 16 GB card and 39 seconds on a 12 GB card, the start of the picture maker included.
- Ask in the chat for a picture, a song, a sound, a voice, a video or a 3D model. If the maker isn't there yet, the chat offers to add it. What nobody has tried on a card like yours says so before the download.
- Magic keeps its chat when you ask a follow-up question. If it does start a new chat, a small button says "Back to the last one".
- Magic: the start page shows how many things wait for your OK. One click takes you there.
- While the AI works, a soft light breathes around the whole window, in a color that fits your look. When it waits for you, the light stands still in another color. You can switch it off in Settings.
- The KryoSuite look has its own soft sounds. Startup movie, sounds and light are on from the start; the switches are in Settings, below the looks.
- Projects are easier: each one has its own color, opening one shows its newest chat, and an empty project opens a new chat. You can move a chat into a project and take it back with one click.
- "Show me a ..." now finds real photos and says where they come from. "Paint" or "draw" still makes a new picture.
- New in "Add features": change a picture by your words and keep who is in it.
- New in "Add features": two styles for pictures, pixel art and a child's drawing.
- New in "Add features": make a picture bigger and sharper, or cut out what is in front.
- New in "Add features": voices. KryoSuite reads answers aloud, speaks your texts, makes up new voices and copies a voice from a recording.
- The voice reads numbers, prices, dates and short forms as words. The text you see stays the same.
- New in "Add features": type a style and your lyrics and get a whole song, or just music.
- New in "Add features": hear the melody of a song in another style.
- New in "Add features": a second song maker. You may also sell its songs or use them for business.
- New in "Add features": split a song into voice, drums, bass and the rest.
- New in "Add features": put the voice of one song over the music of another, in time.
- New in "Add features": describe a sound, like rain or a door, and get it as a file of up to 30 seconds.
- New in "Add features": describe a short video, or give it a picture to start with, and it is made on this PC.
- New in "Add features": turn a picture into a 3D model you can turn around or print.
- New in "Add features": cut and join videos, make GIFs and slideshows.
- New in "Add features": exact parts for 3D printing. Say what you need and the sizes; KryoSuite builds it, measures it and gives you a file for your printer.
- New in "Add features": let KryoSuite use this PC for you. It asks before it clicks, types or opens something, unless Full control is on in that chat.
- New in "Add features": OpenCode, another helper that writes and changes programs in a folder.
- The setup now opens in KryoSuite's own window instead of a browser, and KryoSuite follows in the same window. If you close it during a download, it asks whether to keep going.
- Updating, repairing or removing KryoSuite while the setup is still open: the setup is closed first. What it has downloaded so far stays.
- AMD and Intel graphics cards: KryoSuite now shows the card, its memory and how busy it is. The setup suggests a model that fits the card right away, not a small one for the processor.
- NVIDIA card, but the AI ran on the processor because of an older engine on the PC? The setup now gets the right engine.
- Magic: the card for a waiting step now has the red button "Full control", too.
- Claude Code and OpenCode now also answer while a folder is blocked. They get the list of blocked folders when they start.
- Small windows: the red button "Full control" is always whole and in sight, also with Windows set to 125 or 150 %.
- "Kill everything", Cancel and quitting KryoSuite now also end the makers added in "Add features".
- Without internet, the setup says so after a few seconds instead of trying for more than a minute.

### Fixed

- Stop right after a yes, and Try again right after Stop.
- "Try again" right after Stop could lose your newest message. Now it stays, and two quick clicks count once.
- Words you send right after choosing another chat always go to that chat.
- Yes, then Stop at once. On a busy PC the approved step could still run (older versions). Now Stop takes the yes back, and the step waits for you again.
- On a slow PC, a question you had answered could stay on the screen.

## [0.2.17] - 2026-12-25

### Security

- Please update from 0.2.16 or older. When the AI read a specially made text or web page, KryoSuite could contact another computer before asking you. 0.2.13 to 0.2.16 have been checked and have it; please update from any older version too. This version asks first. What is still open stands in "Start here.txt" under Known issues.

### Known issues

- Known issue of 0.2.17, repaired in 0.2.18: Yes, then Stop at once. On a busy PC the approved step could still run.

## [0.2.16] - 2026-12-25

### Changed

- Steps that wait for your OK now show in the chat, with a quiet sound and "Approve all". Say yes while the AI is still working: it uses your yes at its next step. You don't have to press Stop any more.
- Normal installs inside a project's own folder no longer wait for an OK.
- A job no longer stands still because a program it started is still open.
- When the model goes silent, KryoSuite notices, says so and tries again. If that doesn't help, it stops and tells you.
- A long job no longer stops at step 300. It keeps going while it makes real progress. If it goes round in circles, it stops and says why.
- Programs: your whole request reaches the program builder, also when you spread it over several messages. The answer names what is not in it yet.
- When the AI has changed a program's files but not built the program again, it no longer just says "Done". It is sent back to build it first.
- A program that opens is handed over even when a part isn't right yet. One sentence says what is missing, and "go on" repairs exactly that. A window that cuts something off makes room by itself.
- When a program is changed, KryoSuite checks that entries you made earlier still work.
- The chat follows a long answer to its end. Scroll up and it stays where you are.
- "Full control": one red button in each chat, in place of Hands-off and Executive. While it is on, the AI does everything in that chat by itself and never asks: deleting files, installing programs, changing Windows. That includes blocked folders and KryoSuite's own files. The first time, you see a clear warning. What it does is your responsibility. It is best used in a sandbox: Windows Sandbox, a virtual machine, or a PC without anything important on it.
- Full control is off in every new chat. In older chats Hands-off is off now, and one line shows you the new button.
- Without Full control, looking never asks: reading, listing and searching just happen. Changes still ask.

## [0.2.15] - 2026-12-25

### Changed

- KryoSuite now looks at your graphics card each time it loads a chat model. If other programs need the space, it uses a shorter chat memory instead of getting slow, and says so.
- Web search is set up from the start. The chat looks things up by itself when it needs current facts. Only the search words go out, never your chats.
- Ask which model you have, or whether there is a better one: you get a straight answer.
- The button "Add features" is now on the main screen.
- Blocked folders hold much better. While a folder is blocked, Claude Code and OpenCode don't answer: use KryoSuite's own chat.
- With a proxy or VPN set in Windows, your chat text stays on your PC.
- Glimmer also gets its speed helper when you add it in "Add features", if your graphics card has room for it.
- While a program is being made, you see what is happening and for how long. If nothing moves forward any more, KryoSuite stops and says what works and what doesn't.
- Setup opens again on a PC that doesn't have KryoSuite yet. In 0.2.14 it only worked as an update.

## [0.2.14] - 2026-12-24

### Added

- New button "Copy problem report" (Settings, and Jobs in the Developer look): it copies numbers and settings, never your chats or file names.

### Changed

- A job no longer stops silently before it's done. If the model stops too early or the chat's memory gets full, KryoSuite makes room and carries on by itself. If that doesn't help, it says so and shows a Continue button.
- Long files are written in parts when the chat's memory is nearly full.

## [0.2.13] - 2026-12-24

### Added

- New button "Game Mode: free up my PC" at the top (in Magic under Settings): it unloads the AI model, so games and other programs get the whole graphics card. A message or the same button brings the AI back.

### Changed

- The setup and Add features now suggest uncensored models first. The makers' originals come below them.
- Models that fit your graphics card now really stay on it, so they write faster.
- Ask the chat which model is better or what to use instead, and it answers with the models on your PC and where to get more.
- While a program is being made, KryoSuite now says honestly how long that can take.
- KryoSuite sets no topic limits, and the chat now says so when you ask. An original model can still turn things down because of its own training.
- Blocking a folder in Settings now catches many more ways of writing its path. It is not complete yet: a command that names a blocked folder inside the chat's own folder can still get past. Don't rely on it for private things yet.
- Looking at a web page no longer changes the file.
- Ordinary requests are much less often mistaken for a program wish, and the answer is no longer lost.
- Hands-off puts changes to KryoSuite's own settings, chats and program files on the "waiting for you" list.
- The version number is in the file name, in the setup and in Settings.

## [0.2.9] - 2026-12-24

### Known issues

- Opening your own existing web page in KryoSuite can damage the file. Repaired in 0.2.13.
- "Blocked folders" can be got around.
- A question with "app" or "program" in it can lose its answer. Repaired in 0.2.13.

## [0.2.5] - 2026-12-24

### Added

- First test version of the setup.
