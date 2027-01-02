# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
"""which family a chat model belongs to, with its maker. Read from the model's own data, in this order: the original it was made from, the kind of model the file names, its official name.
A name somebody made up is never enough: what can't be told stands under "Other models"."""
import re

OTHER = ("other", "Other models", "Their files don't say which family they come from.")
# key: (title, what it is good at, who publishes it on huggingface.co, kinds of model in the file, how the official name begins)
ALL = {
    "qwen": ("Qwen by Alibaba", "All-rounders in every size, strong at many languages and at using tools.", ("qwen",), r"qwen\d*\w*", r"qw(?:en|q)[\d.\s_-]"),
    "gemma": ("Gemma by Google", "Friendly writers and good at everyday questions, also in small sizes.", ("google",), r"gemma\d*\w*", r"gemma[\d.\s_-]"),
    "lfm": ("LFM by Liquid AI", "Very small and quick, made for laptops and weak PCs.", ("liquidai",), r"lfm\d*\w*", r"lfm\d"),
    "mistral": ("Mistral by Mistral AI", "Strong at longer texts and European languages.", ("mistralai",), r"mistral\d*|mixtral|nemochonk", r"(?:mi[sx]tral|ministral|devstral|magistral|nemochonk)[\d.\s_-]"),
    "llama": ("Llama and Muse by Meta", "Well-known all-rounders with many versions.", ("meta-llama", "meta-models"), r"llama4|muse-?\w*", r"(?:(?:meta[\s_-])?llama[\d.\s_-]|muse(?:[\s_-]glimmer)?[\s_-])"),
    "glm": ("GLM by Z.ai", "Good at programs and at long jobs.", ("zai-org", "thudm"), r"glm\d*\w*|chatglm", r"(?:chat)?glm[\d.\s_-]"),
    "deepseek": ("DeepSeek", "Strong at thinking things through. Most of them are very big.", ("deepseek-ai",), r"deepseek\d*\w*", r"deepseek[\s_-]"),
    "nemotron": ("Nemotron by NVIDIA", "Made for quick work on NVIDIA cards.", ("nvidia",), r"nemotron\w*|dory\d*", r"(?:nvidia[\s_-])?nemotron[\s_-]"),
    "minicpm": ("MiniCPM by OpenBMB", "Small models that answer better than their size suggests.", ("openbmb",), r"minicpm\w*", r"minicpm[\d.\s_-]"),
    "phi": ("Phi by Microsoft", "Small models that are good at school questions and logic.", ("microsoft",), r"phi\d\w*", r"phi[\s_-]?\d"),
    "gptoss": ("gpt-oss by OpenAI", "Good at thinking and tools.", ("openai",), r"gpt-?oss", r"gpt[\s_-]oss"),
    "granite": ("Granite by IBM", "Plain and careful, for office work.", ("ibm-granite",), r"granite\w*", r"granite[\d.\s_-]"),
    "k2": ("K2 by IFM", "Small, open models.", ("ifm", "llm360"), r"k2-horizon", r"k2[\s_-]horizon"),
    "nanbeige": ("Nanbeige", "Small models with a strong side for thinking.", ("nanbeige",), r"nanbeige\w*", r"nanbeige[\d.\s_-]"),
    "ling": ("Ling by inclusionAI", "MoE models that stay quick for their size.", ("inclusionai",), r"bailing\w*", r"ling[\s_-]\d"),
    "spark": ("Spark by XHToken", "Small, quick models.", ("xhtoken",), r"spark\d\w*", r"spark[\s_-]x"),
}


def of(base=(), arch="", name=""):
    """base = the originals it was made from ("maker/model"), arch = the kind of model in the file, name = its official name -> (key, title, sentence)"""
    for b in base or ():
        maker, _, model = str(b or "").replace("https://huggingface.co/", "").partition("/")
        k = next((k for k, x in ALL.items() if maker.lower() in x[2]), None)
        if k and model:
            return (k,) + ALL[k][:2]
    for b in [str(b or "").rsplit("/", 1)[-1] for b in base or ()] + [str(name or "")]:
        k = next((k for k, x in ALL.items() if re.match(x[4], b, re.I)), None)
        if k:
            return (k,) + ALL[k][:2]
    k = next((k for k, x in ALL.items() if arch and re.fullmatch(x[3], str(arch), re.I)), None)
    return (k,) + ALL[k][:2] if k else OTHER


def file(facts):
    """The same for a file that was read (gguf.read(...)["facts"])."""
    base = [facts.get("general.base_model.%d.repo_url" % n) for n in range(4)]
    return of([b for b in base if b], facts.get("general.architecture") or "", facts.get("general.name") or "")


def root(tags):
    """A search result is often one of many packings of the same model -> the model they were all packed from, or None"""
    t = [str(x) for x in tags or []]
    return next((x[21:] for x in t if x.startswith("base_model:quantized:")), None)
