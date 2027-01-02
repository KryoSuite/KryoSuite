# How it is made

```mermaid
flowchart LR
  P[You] --> W[Window: KryoSuite.exe or your browser]
  W -->|127.0.0.1 only| S[Server: src/home/home_server.py]
  S --> E[Chat engine: llama.cpp]
  S --> M[Makers: pictures, music, video, 3D]
  S --> F[Your files: the KryoSuite folder]
```

| Folder | What is in it |
| --- | --- |
| `src/home` | The server (Python) and the pages (`web`) |
| `src/setup` | First setup, "Add features", choice of models |
| `src/extras` | Scripts for the makers. Their engines and models are downloaded later. |
| `src/window` | KryoSuite.exe (C++): window, icon beside the clock, starts and ends the server |
| `src/engine` | Start of the chat engine, readable PowerShell |
| `installer` | The setup program (C#) |
| `scripts` | Build, tests, checks |
| `licenses` | License texts of the parts made by others |

## Start

1. The Start menu entry opens the window program, or KryoSuite in the browser when that isn't there.
2. The window looks for its server. The server writes a note with its number, its port and a key that is new at every start. The window asks the port a random question; only the real server can answer it.
3. When there is no server, the window starts one, and the server starts the engine.
4. When you close the window, the server stays ready. *Exit* ends everything.

A part that doesn't respond is only ended after you say yes.
