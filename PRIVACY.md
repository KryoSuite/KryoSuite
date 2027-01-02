# Privacy

KryoSuite runs on your PC. It has no account, no usage statistics. The only thing it ever sends to its makers is a report you wrote and sent yourself.

## What can leave your PC

| When | What | To whom |
| --- | --- | --- |
| The chat searches the web | The search words. The model chooses them, so words from your message can be in them. Names of people you know are taken out where KryoSuite recognizes them; it doesn't recognize all of them. | Search sites, and the pages it opens |
| You add a model or a feature | A normal download request | The page of that model or feature, for example Hugging Face or GitHub |
| When you open KryoSuite, every four hours while it is open, and when you press the button in Settings | The question for the newest version of KryoSuite, and its download when there is one. Nothing about you or your chats; like every website, GitHub sees your internet address. | GitHub, which belongs to Microsoft |
| KryoSuite looks for news about models | A normal request to public pages, nothing about you | Those pages |
| A program or command made by the AI runs | Whatever that program sends. Such programs can use the internet like any other program. | Depends on the program |
| You press **Send** under "Tell us" | What you wrote, your contact line if you wrote one, and facts about this PC: KryoSuite version, Windows, graphics card, memory, model, how the last answers ended. "See what gets sent" shows all of it. Never chats, files or keys. | KryoSuite's maker. It is locked on your PC, and only the maker can open it. Cloudflare, which carries it, sees a locked block, its size and time, and your internet address, like every website does. We don't get that address. It is deleted there when it was picked up, after 60 days at the latest. |
| You press "Open Suno" under Music | Only what you paste there yourself | suno.com, in your browser |
| KryoSuite's window is open | The window is drawn by Microsoft WebView2. Microsoft says it collects required diagnostic data that an app can't switch off. WebView2's own safety check (SmartScreen) is left as Microsoft sets it and can send addresses or file details to Microsoft. WebView2 also asks Microsoft for its own settings, also while you do nothing. The window tells it not to look for updates of its small parts. | Microsoft ([its privacy statement](https://privacy.microsoft.com/privacystatement)) |

A **private chat** never searches the web unless you switch Browser on in that chat.

## What you can switch off

- Looking for a new version: Settings, "New versions of KryoSuite", "Don't look".
- Web search: take it out under "Add features", or use a private chat.
- Pictures, music and the other makers: they are only there when you add them.

## What stays on your PC

Chats, projects, settings, what you make, and the list "Problems on this PC" in Settings with the full text of each error. A report under "Tell us" stays on your PC until you press Send, and is never sent by itself. "Copy problem report" only copies.

A report never holds the text of an error, because a file name or a word of yours could stand in it. It holds fixed words from a list (what kind of problem, in which part), numbers, the KryoSuite version, a few facts about your PC, and what you write yourself. You see all of it before you send it.

*Draft. If we find that something else leaves the PC, this page is corrected and the changelog says so.*
