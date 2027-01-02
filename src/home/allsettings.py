# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""allsettings.py - every setting the AI engine has, for a model's page. Nothing here is a fixed list of settings: they are read from the engine's own help, so a newer engine brings its new ones along by itself.
What is used most stands on the page itself (modelpage.FIELDS). The rest is here, sorted by what it is about, the common before the rare. What KryoSuite must look after itself is shown too, with the reason, and can't be changed there.
An id is "x:" + the setting's long name. Values are text, as they stand in models.ini; the engine tries them before anything is written (inicheck.check)."""
import os
import re
import subprocess

_read = {}
TOPICS = [("answers", "How it answers"), ("format", "Thinking and chat format"), ("memory", "Memory and loading"), ("speed", "Speed and processor"), ("draft", "Drafters"), ("media", "Pictures, video and sound"), ("long", "Stretching the context"), ("special", "Special uses"), ("other", "Everything else"), ("ours", "Looked after by KryoSuite")]
# first match counts
LOCKED = ((r"host|port|reuse-port|api-.*|ssl-.*|timeout|threads-http|path|cors.*|static.*|webui.*|ui.*|no-ui.*|tools.*|agent.*|props|slots|metrics|slot-save-path|media-path|models-.*|sleep-.*|sse-.*|rpc|connect.*|mcp-.*|allow-unauth.*|media-allow.*|service-sock", "The connection between KryoSuite and the engine."),
          (r"log-.*|verbose.*|verbosity.*|help|usage|version|license.*|list-devices|cache-list|completion-bash|offline|show-timings|print-.*|check-.*|warmup|alias|tags", "How KryoSuite starts and watches the engine."),
          (r"model|model-url|docker-repo|hf-.*|mmproj-url|mmproj-auto|.*-hf.*|.*-default|fim-.*|spec-draft-(?:hf|model)|model-draft|model-vocoder|device|device-draft|spec-draft-device|mmproj|mmproj-device", "Which files and which graphics cards are used. KryoSuite sets that up, or you write it in models.ini."))
WHERE = ((r"reason.*|think.*|chat-template.*|jinja|prefill.*|skip-chat.*|special", "format"), (r"rope.*|yarn.*|grp-.*|context-shift|keep", "long"), (r"mmproj.*|image.*|mtmd.*|video.*|audio.*|tts.*|vocoder.*", "media"),
         (r"embed.*|embd.*|pooling|attention|rerank.*|spm-infill|lora.*|control-vector.*|cls-.*", "special"), (r"threads.*|cpu-(?!moe).*|prio.*|poll.*|batch.*|ubatch.*|flash-attn|parallel|cont-batching|numa|op-offload|perf|cache-reuse|repack", "speed"),
         (r"ctx.*|cache.*|kv.*|mmap|mlock|direct-io|load-mode|fit.*|gpu.*|n-gpu.*|split.*|main-gpu|tensor.*|override.*|swa.*|.*moe.*|no-host|host-mem.*|clear-idle.*", "memory"), (r"predict|n-predict|escape|reverse-prompt", "answers"))
# plain words for the ones people ask about; all others show the engine's own words
PLAIN = {"predict": "How long an answer may get, in tokens. -1 means no limit.", "seed": "The starting number for chance. The same number with the same question gives the same answer again.", "ignore-eos": "Keeps writing even when the model thinks it is finished. Mostly for tests.",
         "typical": "Prefers words that are about as likely as usual, neither too obvious nor too strange.", "typical-p": "Prefers words that are about as likely as usual, neither too obvious nor too strange.", "repeat-last-n": "How far back the repeat penalty looks, in tokens.", "frequency-penalty": "The more often a word was used, the less likely it comes again.",
         "dry-multiplier": "Stops the model from repeating whole phrases. 0 is off.", "dry-base": "How quickly the phrase penalty grows with the length of the phrase.", "dry-allowed-length": "Phrases up to this length may come again.", "dry-penalty-last-n": "How far back repeated phrases are looked for.",
         "xtc-probability": "Now and then leaves out the most expected words, so the text gets more surprising. 0 is off.", "xtc-threshold": "How likely a word must be to be left out by that.", "mirostat": "Steers by itself how predictable the text is, in place of Top K and Top P. 0 is off.", "mirostat-lr": "How fast that steering reacts.", "mirostat-ent": "How surprising the text should be with that steering.",
         "dynatemp-range": "Lets the temperature move up and down by this much, depending on how sure the model is.", "dynatemp-exp": "How strongly the temperature reacts to that.", "samplers": "In which order the rules for picking a word are used.", "logit-bias": "Makes single tokens more or less likely.", "grammar": "Forces answers into a fixed form.", "json-schema": "Forces answers into a fixed JSON form.",
         "reasoning": "Whether the model thinks before it answers. In KryoSuite the Think box does this for each chat.", "reasoning-budget": "How many tokens the model may think. -1 means no limit, 0 ends it at once.", "reasoning-format": "How the thinking is kept apart from the answer.", "jinja": "Uses the chat format that comes with the model. Tools need it.", "chat-template": "The chat format: how your words and the answers are packed for the model. A wrong one makes the model ramble.",
         "batch-size": "How many tokens are handed to the engine in one go while it reads.", "threads-batch": "Processor threads while it reads your text.", "flash-attn": "A faster way to work with the context that also needs less memory. Nearly always good.", "cont-batching": "Starts a new answer beside one that is still being written.", "numa": "For PCs with more than one processor.", "prio": "How important the engine is to Windows. High values can make the PC stutter.", "poll": "How eagerly the processor waits for work. Higher reacts sooner and uses more power.",
         "mmap": "Reads the model file straight from the drive when it is needed. Loads faster and keeps normal memory freer.", "mlock": "Keeps the model in normal memory, so Windows can't move it to the drive.", "load-mode": "How the model file gets into memory.", "fit": "Lets the engine make the settings smaller by itself until everything fits.", "fit-target": "How much graphics memory the engine leaves free when it does that.", "fit-ctx": "The smallest context size the engine may choose when it does that.",
         "split-mode": "How a model is shared between several graphics cards.", "tensor-split": "How much of the model each graphics card gets, for example 3,1.", "main-gpu": "The graphics card for the work that isn't shared.", "kv-offload": "Keeps the context on the graphics card. Off saves graphics memory and is much slower.", "kv-unified": "All chats share one context in place of a fixed part each.", "cache-ram": "How much normal memory may hold the contexts of other chats, so going back to them is quick.", "cache-prompt": "Remembers what was already read, so only the new part of a chat is read.", "cache-reuse": "Also reuses parts that have moved, from this many tokens on.", "swa-full": "Keeps the whole context for models that usually look back only a little. Needs more memory.", "cpu-moe": "Keeps all experts of the model in normal memory.",
         "context-shift": "When the context is full, drops its oldest part and goes on. KryoSuite sums it up instead.", "keep": "How many tokens from the beginning stay when the oldest part is dropped.", "rope-scaling": "Stretches the context beyond what the model was made for. Quality usually drops.", "rope-scale": "By how much the context is stretched.", "mmproj-offload": "Lets the graphics card look at pictures. Off saves graphics memory and is slower.", "image-max-tokens": "How finely a picture is looked at, at most. More sees small text better and takes longer.", "image-min-tokens": "How finely a picture is looked at, at least.",
         "spec-type": "Which kind of guessing ahead is used.", "spec-draft-n-min": "Guesses shorter than this aren't used.", "spec-draft-p-min": "How sure the drafter must be to go on guessing.", "lora": "Small add-on files that teach the model something extra.", "embedding": "Turns text into numbers for searching in place of answering.", "reranking": "Sorts found texts by how well they fit, in place of answering."}

COMMON = set(PLAIN)          # these come first
# and for everything else the engine has today; a newer setting shows the engine's own words until it gets its line here
PLAIN.update({
    "threads": "Processor threads while it writes. Only matters for the parts of a model that are in normal memory. -1 lets the engine choose.", "cpu-mask": "Which processor cores the engine may use while it writes, as a code number.", "cpu-range": "Which processor cores the engine may use while it writes, for example 0-7.", "cpu-strict": "Ties each thread to one processor core.", "cpu-mask-batch": "Which processor cores it may use while it reads your text, as a code number.", "cpu-range-batch": "Which processor cores it may use while it reads your text, for example 0-7.",
    "cpu-strict-batch": "Ties each thread to one processor core while it reads your text.", "prio-batch": "How important the engine is to Windows while it reads your text. High values can make the PC stutter.", "poll-batch": "How eagerly the processor waits for work while it reads your text.", "ctx-size": "How much text the model can keep in view at once, in tokens. Bigger needs more memory. 0 takes what the model was made for.", "ubatch-size": "How many tokens the graphics card works on at once while it reads. Higher reads faster and needs more graphics memory.",
    "kv-offload-dir": "Keeps part of the context in a file on the drive. Only for a few models, and not on Windows.", "perf": "Lets the engine measure its inner steps. For developers.", "escape": "Reads signs like \\n in a text as a line break.", "rope-freq-base": "A base number for how the model counts positions in a text. It comes with the model; a wrong one makes it ramble.", "rope-freq-scale": "Another way to stretch the context: 0.5 doubles it. Quality usually drops.", "yarn-orig-ctx": "YaRN is one way to stretch the context. This is the context size the model was made for.",
    "yarn-ext-factor": "YaRN: how much of the two ways of stretching is mixed. -1 takes the model's own.", "yarn-attn-factor": "YaRN: how strongly attention is adjusted to the longer text. -1 takes the model's own.", "yarn-beta-slow": "YaRN: fine adjustment for far-apart words. -1 takes the model's own.", "yarn-beta-fast": "YaRN: fine adjustment for words close together. -1 takes the model's own.", "repack": "Rearranges the parts of a model that are in normal memory, so the processor gets through them faster.",
    "no-host": "Skips one kind of buffer in normal memory so that others can be used. For special cases.", "cache-type-k": "How exactly the first half of the KV cache (the keys) is stored. f16 is full quality, q8_0 takes about half the memory, q4_0 about a quarter.", "cache-type-v": "How exactly the second half of the KV cache (the values) is stored. f16 is full quality, q8_0 takes about half the memory, q4_0 about a quarter.", "rpc": "Other PCs that help to run the model.",
    "lazy-mode": "Reads some large tables of a model (ngram tables, for example) from the drive only when they are needed. Saves memory.", "device": "Which graphics cards this model uses.", "list-devices": "Shows the graphics cards the engine can see.", "override-tensor": "Says for single parts of the model where they go: graphics card or normal memory. For experts.", "n-cpu-moe": "How many layers keep their experts in normal memory. Higher frees graphics memory and writes slower. Only for models with experts (MoE).",
    "moe-cache-mib": "Graphics memory set aside for the experts that are used most, when the experts are in normal memory. 0 is off.", "moe-cache-cpu-share": "When that space is full: how much of the rest the processor works out itself, from 0 to 1.", "moe-cache-fit": "Lets the engine choose the settings for experts in normal memory by itself, from what is free on this PC.", "n-cpu-ffn": "How many layers keep their largest part in normal memory. For models without experts. Frees graphics memory and writes slower.",
    "gpu-layers": "How many layers of the model are on the graphics card. All is fastest; fewer need less graphics memory and are much slower.", "check-tensors": "Checks the model file for damaged values while it loads. Loading takes longer.", "override-kv": "Overwrites facts that stand in the model file. A wrong one can break the model.", "op-offload": "Lets the graphics card help with parts that are in normal memory.", "lora-scaled": "Add-on files as with lora, each with its own strength.", "control-vector": "A small file that pushes the model in one direction, for example calmer.",
    "control-vector-scaled": "The same, each file with its own strength.", "control-vector-layer-range": "From which layer to which layer that push works.", "model": "The model's file.", "ple": "More parts of the model in files of their own, also on other drives.", "model-url": "An address the model is downloaded from.", "docker-repo": "A place on Docker Hub the model is downloaded from.", "hf-repo": "A place on Hugging Face the model is downloaded from.", "hf-file": "Which file is taken from there.", "hf-token": "Your key for Hugging Face.", "help": "Shows the engine's help and ends.",
    "version": "Shows the engine's version and ends.", "cache-list": "Shows the models the engine has downloaded itself.", "completion-bash": "Help for typing commands on Linux.", "log-disable": "No log.", "log-file": "The file the log goes into.", "log-jsonl": "Writes the log in a form programs can read.", "log-colors": "Colors in the log.", "verbose": "Writes everything into the log.", "verbosity": "How much goes into the log, from 0 to 5.", "log-prefix": "Puts the kind of message in front of each line in the log.", "log-timestamps": "Puts the time in front of each line in the log.",
    "offline": "The engine never goes on the internet.", "log-prompts-dir": "Saves everything you write to the model in a folder. Only for finding faults.", "spec-draft-type-k": "How exactly the first half of the drafter's KV cache is stored. q8_0 saves graphics memory.", "spec-draft-type-v": "How exactly the second half of the drafter's KV cache is stored. q8_0 saves graphics memory.", "sampler-seq": "The order of the rules for picking a word, in short letters.", "temp": "How freely words are picked. Low keeps to the most likely words, high dares more unusual ones.",
    "top-k": "Picks only from this many of the most likely words. 0 is off.", "top-p": "Picks only from the most likely words that together reach this share. 1 is off.", "min-p": "Leaves out words that are far less likely than the best one. 0 is off.", "top-nsigma": "Leaves out words that lie far below the best one, measured by how spread out they are. -1 is off.", "repeat-penalty": "Makes words that were just used less likely. 1 is off.", "presence-penalty": "Makes every word that was already used less likely, no matter how often. 0 is off.",
    "dry-sequence-breaker": "Signs at which the search for repeated phrases starts again, for example a line break.", "adaptive-target": "Picks words that are about this likely, so the text is neither stiff nor wild. Below 0 is off.", "adaptive-decay": "How slowly that adjusts. Lower reacts sooner, higher stays steadier.", "grammar-file": "A file with the fixed form an answer must have.", "json-schema-file": "A file with the fixed JSON form an answer must have.", "backend-sampling": "Lets the graphics card pick the words as well. Still being tried out by the engine's makers.",
    "spec-draft-hf": "A place on Hugging Face the drafter is downloaded from.", "spec-draft-threads": "Processor threads for the drafter while it guesses.", "spec-draft-threads-batch": "Processor threads for the drafter while it reads.", "spec-draft-cpu-mask": "Which processor cores the drafter may use, as a code number.", "spec-draft-cpu-range": "Which processor cores the drafter may use, for example 0-7.", "spec-draft-cpu-strict": "Ties each thread of the drafter to one processor core.", "spec-draft-prio": "How important the drafter is to Windows. High values can make the PC stutter.",
    "spec-draft-poll": "How eagerly the drafter waits for work.", "spec-draft-cpu-mask-batch": "Which processor cores the drafter may use while it reads, as a code number.", "spec-draft-cpu-strict-batch": "Ties each thread of the drafter to one processor core while it reads.", "spec-draft-prio-batch": "How important the drafter is to Windows while it reads.", "spec-draft-poll-batch": "How eagerly the drafter waits for work while it reads.", "spec-draft-override-tensor": "Says for single parts of the drafter where they go: graphics card or normal memory. For experts.",
    "spec-draft-cpu-moe": "Keeps all experts of the drafter in normal memory.", "spec-draft-n-cpu-moe": "How many layers of the drafter keep their experts in normal memory.", "spec-draft-n-max": "How many tokens the drafter guesses ahead at most. More helps with text that is easy to guess, such as code.", "spec-draft-n-ubatch": "How many tokens the drafter works on at once while it reads. Smaller saves graphics memory. 0 takes the model's value.", "spec-synth-len": "Pretends that guesses are right this often. Only for measuring the engine.",
    "spec-synth-rates": "Pretends how often each guess is right. Only for measuring the engine.", "spec-draft-p-split": "How likely a second guess must be for the drafter to follow it as well.", "spec-draft-backend-sampling": "Lets the graphics card pick the drafter's words.", "spec-draft-sampling": "How the drafter guesses: greedy always takes its most likely word, probabilistic picks by chance. Your model checks every guess either way.", "spec-draft-device": "Which graphics card the drafter uses.", "spec-draft-ngl": "How many layers of the drafter are on the graphics card.",
    "spec-draft-model": "The drafter's file.", "spec-ngram-mod-n-min": "ngram-mod guesses from text that is already in the chat. This is its shortest guess, in tokens.", "spec-ngram-mod-n-max": "The longest guess ngram-mod makes, in tokens.", "spec-ngram-mod-n-match": "How many tokens in a row must be the same as earlier before ngram-mod guesses.", "spec-ngram-simple-size-n": "ngram-simple: how many tokens in a row must be the same as earlier before it guesses.", "spec-ngram-simple-size-m": "ngram-simple: how long its guess is, in tokens.",
    "spec-ngram-simple-min-hits": "ngram-simple: how often that must have come before.", "spec-ngram-map-k-size-n": "ngram-map-k: how many tokens in a row must be the same as earlier before it guesses.", "spec-ngram-map-k-size-m": "ngram-map-k: how long its guess is, in tokens.", "spec-ngram-map-k-min-hits": "ngram-map-k: how often that must have come before.", "spec-ngram-map-k4v-size-n": "ngram-map-k4v: how many tokens in a row must be the same as earlier before it guesses.", "spec-ngram-map-k4v-size-m": "ngram-map-k4v: how long its guess is, in tokens.",
    "spec-ngram-map-k4v-min-hits": "ngram-map-k4v: how often that must have come before.", "lookup-cache-static": "A file with known word sequences to guess from. It stays as it is.", "lookup-cache-dynamic": "A file with known word sequences to guess from. It grows while the model writes.", "spec-default": "Switches on guessing ahead with the engine's own choice of settings.", "kv-unified-per-slot": "How much of the shared context one chat may take at most.", "ctx-checkpoints": "How many points in a chat it can go back to without reading everything again. More needs more memory.",
    "checkpoint-min-step": "How far apart those points are at least, in tokens.", "cache-disk": "A folder on the drive for the contexts of other chats, so they are quick again even after a restart.", "cache-disk-max-size": "How big that folder may get. The oldest goes first. -1 means no limit.", "cache-disk-min-tokens": "Chats shorter than this aren't saved there; reading them again is faster.", "cache-idle-slots": "Puts the context of a chat that is resting into normal memory when another one starts.",
    "kv-unified-preempt": "When the shared context is full, the newest answer waits and goes on later instead of failing.", "reverse-prompt": "Stops writing as soon as this text comes up.", "special": "Also shows the model's hidden control signs.", "warmup": "A short empty run after loading, so the first answer starts sooner.", "spm-infill": "Another order for filling in code in the middle of a file. Some code models need it.", "pooling": "How the numbers for a whole text are put together when it is made searchable.",
    "embd-normalize": "How the numbers for a text are brought to the same scale.", "parallel": "How many answers can be written at the same time. Each one needs its share of the context. -1 lets the engine choose.", "mmproj": "The file that lets the model see pictures.", "mmproj-url": "An address that file is downloaded from.", "mmproj-auto": "Uses that file by itself when it is there.", "mmproj-device": "Which graphics card looks at the pictures.", "mtmd-batch-max-tokens": "How much of a picture is looked at in one go. Lower needs less graphics memory.",
    "video-fps": "How many pictures per second of a video the model looks at. More sees quick movements and takes longer.", "video-timestamp-interval": "How often the model is told the time in a video, in milliseconds.", "video-ffmpeg-dir": "The folder with ffmpeg, the program that takes videos apart.", "alias": "Other names for this model.", "tags": "Labels for this model. They change nothing.", "host": "The address the engine listens on. 127.0.0.1 means: only this PC.", "port": "The number of the door the engine listens at.", "reuse-port": "Lets several programs share that door.",
    "path": "A folder with web pages the engine shows.", "cors-origins": "Which web pages may talk to the engine.", "cors-methods": "Which kinds of requests web pages may send.", "cors-headers": "Which extra lines those requests may have.", "cors-credentials": "Whether those requests may carry sign-in data.", "api-prefix": "A word in front of all the engine's addresses.", "ui-config": "Settings for the engine's own chat page. KryoSuite has its own.", "ui-config-file": "The same from a file.", "ui-mcp-proxy": "Lets the engine's own chat page reach tools on the internet.",
    "ui-mcp-proxy-allow-private-urls": "Lets it reach your home network as well.", "ui-agent": "No longer does anything.", "ui": "The engine's own chat page. KryoSuite has its own.", "tools": "The engine's own tools for files and commands. KryoSuite has its own and asks you first.", "tools-runtime": "Where those tools run.", "allow-unauthenticated-tools": "Lets others in the network use those tools without a key.", "mcp-servers-config": "A file with more tools for the engine. KryoSuite connects tools itself.", "mcp-servers-json": "The same written out.",
    "agent": "Switches all of the engine's own tools on.", "connect": "Opens a way to the engine from outside this PC.", "connect-code": "The code for that.", "api-key": "A password for the engine.", "api-key-file": "A file with such passwords.", "ssl-key-file": "The secret half of an encrypted connection.", "ssl-cert-file": "The public half of an encrypted connection.", "chat-template-kwargs": "Extra values for the chat format, for example whether it thinks.", "chat-template-file": "A file with another chat format.", "timeout": "After how many seconds without a sign a connection ends.",
    "sse-ping-interval": "How often the engine says that it is still there, in seconds.", "threads-http": "Processor threads for the connections.", "metrics": "Shows numbers about the engine to other programs.", "props": "Lets other programs change the engine's settings while it runs.", "slots": "Shows which answers are being written right now.", "slot-save-path": "A folder for saved contexts.", "media-path": "A folder the engine may open pictures from.", "media-allow-private-urls": "Lets it load pictures from your home network.", "models-dir": "A folder with models the engine offers.",
    "models-preset": "The list of models and their settings: models.ini.", "models-max": "How many models may be loaded at the same time.", "models-memory-margin": "How much graphics memory stays free. Models that haven't been used for longest make room.", "service-sock": "A connection for Linux.", "models-autoload": "Loads a model by itself when it is asked for.", "sleep-idle-seconds": "After how many seconds without work the engine frees its memory. -1 is never.", "prompt-hints": "Adds a short hint to the chat format that helps the model choose a tool.",
    "reasoning-effort": "How deeply it thinks. In KryoSuite the Think box does this for each chat.", "reasoning-budget-message": "What the model is told when its thinking has reached the limit.", "reasoning-preserve": "Keeps the thinking from all earlier answers in view, not only from the last one. Needs more context.", "skip-chat-parsing": "Shows everything as it comes, with thinking and tool calls mixed into the answer. Tools stop working.", "prefill-assistant": "Lets the model go on in an answer that was already begun.",
    "chat-input-special": "Reads control signs in your text as such, not as plain letters.", "slot-prompt-similarity": "How alike a new request and a remembered chat must be for that memory to be used, from 0 to 1.", "lora-init-without-apply": "Loads add-on files but leaves them switched off.", "tts-lang": "The language for speaking, as a short code such as en.", "tts-voice": "The voice for speaking. Which ones there are depends on the model."})
# the engine Chonk has a few of its own
PLAIN.update({"ludicrous": "Leaves out experts that hardly count and aren't on the graphics card. Writes faster; the makers measured a very small change in the answers.", "spec-rs-seq-max": "How many steps back the engine can go when a long guess was wrong. 0 follows the longest guess.", "profile": "A ready-made choice for many answers at the same time. It has no drafter.", "chonk-batch-coalesce-ms": "How long it waits for more questions, so it can answer them together, in milliseconds.", "chonk-decode-priority": "Answers that are being written go before new text that has to be read.", "chonk-multi-slot": "Works on several answers in one go in place of one after the other.", "chonk-suffix-hybrid": "Guesses from text that is already in the chat first, and with the drafter when that finds nothing.", "chonk-turbo": "A ready-made choice of this engine's own ways to write faster, with the same answers.", "chonk-bevy": "Lets two answers take turns with the experts. Still being tried out by the engine's makers.", "chonk-draft-cutoff": "From how many answers at the same time the drafter pauses. Works together with chonk-decode-priority.", "mmproj-on-demand": "Takes graphics memory for pictures only while it looks at one."})
READY_MADE = "Downloads and starts a ready-made choice of the engine's makers. KryoSuite sets models up itself."


def parse(text):
    """The engine's help -> [{"id", "names", "kind": switch|number|choice|text, "choices", "say", "default", "no", "part"}]"""
    out, part, seen = [], "", set(); text = text.replace("\r\n", "\n")
    for block in re.split(r"\n(?=--?[A-Za-z]|-----)", "\n" + text):
        block = block.strip("\n")
        if block.startswith("-----"):
            part = block.split("\n")[0].strip("- "); continue
        if not re.match(r"--?[A-Za-z]", block):
            continue
        ls = block.split("\n"); first = re.sub(r",\s+", ", ", ls[0].strip()); cut = re.split(r"\s{2,}", first, maxsplit=1); head, say = cut[0], " ".join([*cut[1:], *(l.strip() for l in ls[1:])])
        if len(cut) == 1 and " " in re.sub(r"(?:,\s*)?--?[A-Za-z][\w-]*", "", head).strip() and not re.search(r"[<\[{]", head):          # a long head runs straight into its text
            m = re.match(r"((?:--?[A-Za-z][\w-]*,? )+(?:[A-Z][A-Z_0-9]*|<[^>]*>|\[[^\]]*\]|\{[^}]*\})?)\s*(.*)", head)
            if m:
                head, say = m[1].strip(), (m[2] + " " + say).strip()
        names = re.findall(r"(?<![\w-])--?([A-Za-z][\w-]*)", head); long_ = [n for n in re.findall(r"(?<![\w-])--([A-Za-z][\w-]*)", head)]
        if not names:
            continue
        no = [n for n in long_ if n.startswith("no-")]; yes = [n for n in long_ if n not in no] or long_ or names; arg = re.sub(r"(?<![\w-])--?[A-Za-z][\w-]*,?", "", head).strip(" ,"); name = next((n for n in yes if n in PLAIN), yes[-1] if yes[-1] in ("n-predict",) else yes[0])
        if name in seen or re.search(r"(?:has|have) been removed", say):          # named by the engine only to say that it is gone
            continue
        seen.add(name); say = re.sub(r"\[?\(?more\s*info\)?\]?\s*\(https?://[^)]*\)|\(env:\s*[^)]*\)|https?://\S+", "", re.sub(r"\s+", " ", say)).replace("[ ]", "").strip(); ch = re.fullmatch(r"[<{\[]([^<>{}\[\]]+)[>}\]]", arg)
        opts = [c.strip() for c in re.split(r"[|,]", ch[1])] if ch and re.search(r"[|,]", ch[1]) and "..." not in ch[1] else []
        kind = "switch" if not arg else "choice" if len(opts) > 1 and all(re.fullmatch(r"[\w.+-]+", c) for c in opts) else "number" if re.fullmatch(r"N|<?[nN]>?|SEED|MiB|PORT", arg) else "text"
        m = re.search(r"default:\s*(?:'([^']*)'|([^\s,;)]+))", say); d = (m[1] if m and m[1] is not None else m[2] if m else "") or ""
        if not d and kind != "switch" and (m := re.search(r"([\w.+-]+) \(default\)", say)):
            d = m[1]
        if kind == "switch":
            d = "on" if re.match(r"(?:enabled|true|on|1)\b", d) else "off"
        out.append({"id": "x:" + name, "name": name, "names": names, "kind": kind, "choices": opts if kind == "choice" else [], "say": say[:1].upper() + say[1:], "default": d, "no": bool(no), "part": part, "arg": arg})
    return out


def options(exe):
    try:
        key = (exe, os.path.getmtime(exe))
        if key not in _read:
            got = parse(subprocess.run([exe, "--help"], capture_output=True, timeout=12, stdin=subprocess.DEVNULL, creationflags=0x08000000).stdout.decode("utf-8", "replace"))
            if not got:
                return []
            if len(_read) > 5:          # a router and an engine of its own are looked at in turn
                _read.clear()
            _read[key] = got
        return _read[key]
    except (OSError, subprocess.SubprocessError, TypeError):
        return []


def locked(o):
    """Why it isn't changed on the page, or ''."""
    why = next((w for rx, w in LOCKED if re.fullmatch(rx, o["name"])), "")
    return why or ("It takes a file, a folder or an address. Write it in models.ini." if re.search(r"FILE|PATH|DIR|FNAME|URL|REPO", o["arg"]) else "")


def topic(o):
    if locked(o):
        return "ours"
    return next((t for rx, t in WHERE if re.fullmatch(rx, o["name"])), "draft" if "speculative" in o["part"] or re.match(r"spec-|draft|ngram|lookup", o["name"]) else "answers" if "sampling" in o["part"] else "other")


def plain(name):
    return PLAIN.get(name) or (READY_MADE if re.match(r"(?:embd|fim|gpt-oss|vision)-.*(?:-default|-spec|-1)$", name) else "")


def _shown(o, v):
    """A value from models.ini as the page names it."""
    if v is None:
        return None
    v = str(v).strip()
    return ("on" if v.lower() in ("true", "on", "1", "yes", "enabled", "") else "off") if o["kind"] == "switch" else v


def _line(o, v):
    return {"on": "true", "off": "false"}[v] if o["kind"] == "switch" else v


def _in(o, sec):
    """-> (the line's name, its value as shown) or (None, None)"""
    for k in o["names"]:
        if k in sec:
            v = _shown(o, sec[k]); return k, ({"on": "off", "off": "on"}[v] if o["kind"] == "switch" and k.startswith("no-") and k != o["name"] else v)
    return None, None


def default(o, f):
    """-> (value, who says so, the line for it or None). The plan first, then the lines for all models, then the engine."""
    k, v = _in(o, f["plan"])
    if k:
        return v, "ours", _line(o, v)
    k, v = _in(o, f["star"])
    return (v, "list", None) if k else (o["default"], "engine", None)


def rows(f, opts, shown, mine):
    """Everything that doesn't stand on the page itself. shown = the option names that do; mine = the ids this page has written."""
    out = []
    for o in opts:
        if shown & set(o["names"]):
            continue
        k, v = _in(o, f["sec"]); d, who, _ = default(o, f); own = k is not None and v != d
        if re.search(r"key|token$|password|secret", o["name"]) and k:          # never shown, not even to its owner
            v = "set"
        out.append({"id": o["id"], "tech": o["name"], "names": [n for n in o["names"] if n != o["name"]], "topic": topic(o), "plain": plain(o["name"]), "say": o["say"], "kind": o["kind"], "choices": o["choices"] or (["on", "off"] if o["kind"] == "switch" else []), "value": v if k else d, "default": d, "from": who, "own": own, "mine": o["id"] in mine, "locked": locked(o)})
    order = [t for t, _ in TOPICS]
    return sorted(out, key=lambda r: (order.index(r["topic"]), r["tech"] not in COMMON, not r["plain"]))          # the common ones first


def check(o, v):
    """-> (value, None) or (None, why not)"""
    if o is None:
        return None, "This engine doesn\u2019t have that setting."
    if locked(o):
        return None, "\u201c%s\u201d can\u2019t be changed here. %s" % (o["name"], locked(o))
    v = v if isinstance(v, str) else "%g" % v if isinstance(v, (int, float)) and not isinstance(v, bool) else None
    v = v.strip() if v is not None else ""
    if not v or len(v) > 300 or re.search(r"[\r\n\0]|^\[|[;#]", v):
        return None, "\u201c%s\u201d needs a value in one line, without ; and #." % o["name"]
    if o["kind"] == "switch" and v not in ("on", "off") or o["kind"] == "choice" and v not in o["choices"]:
        return None, "\u201c%s\u201d is one of %s." % (o["name"], ", ".join(o["choices"] or ["on", "off"]))
    if o["kind"] == "switch" and v == "off" and not o["no"] and o["default"] == "off":
        return None, "\u201c%s\u201d is off by itself. Use its way back to the default." % o["name"]
    if o["kind"] == "number" and not re.fullmatch(r"-?\d+(?:\.\d+)?", v):
        return None, "\u201c%s\u201d needs a number." % o["name"]
    return v, None


def lines(o, v, f):
    k = _in(o, f["sec"])[0]; new = {k: None} if k and k != o["name"] else {}          # one line for one setting, under its long name
    new[o["name"]] = default(o, f)[2] if v is None else _line(o, v)
    return new
