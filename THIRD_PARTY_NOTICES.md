# Third-party notices

KryoSuite uses parts made by others. Thank you! The full license texts are in [licenses/](licenses/), those of the fonts beside them in `src/home/web/fonts`.

## In the setup file

| Part | Made by | License |
| --- | --- | --- |
| Python 3.13.17 | Python Software Foundation | PSF License Version 2; it carries smaller parts with licences of their own (OpenSSL: Apache-2.0, libffi: MIT, SQLite: public domain, bzip2, expat, zlib, liblzma) |
| Microsoft Visual C++ runtime 14.52 (msvcp140*.dll, vcruntime140*.dll, concrt140.dll) | Microsoft | Microsoft Software License Terms, Distributable Code, https://aka.ms/vs/18/redistribution |
| psutil 7.2.2 | Giampaolo Rodola and others | BSD-3-Clause |
| Pillow 13.0.0 | Jeffrey A. Clark and others | MIT-CMU; the picture libraries inside (libjpeg-turbo, libpng, libtiff, libwebp, libavif, freetype, harfbuzz, lcms2, openjpeg, brotli, xz, zlib-ng) are listed in the same text |
| Sandflow's executor for modelling programs (Dust) | Sandflow | Apache-2.0 |
| rocm_sdk, two small files of AMD's package rocm 10.0.0 | Advanced Micro Devices, Inc. | MIT |
| TRELLIS image-large, its steps written anew for KryoSuite | Microsoft Corporation | MIT; the picture reader in it follows DINOv2 (Apache-2.0, Meta) |
| ComfyUI workflow templates for Tatami, two changed for KryoSuite | Comfy Org | MIT |
| FlexiCubes, changed for KryoSuite | NVIDIA CORPORATION & AFFILIATES | Apache-2.0 |
| three.js r188 (three-kit.js) | three.js authors | MIT |
| model-viewer (model-viewer.min.js) | Google | Apache-2.0; inside: three.js (MIT), Lit (BSD-3-Clause), meshoptimizer decoder (MIT), fflate (MIT) |
| llama.cpp b13683, the engine of the small guide | the ggml authors | MIT; inside: cpp-httplib (MIT), JSON for Modern C++ (MIT), BoringSSL (Apache-2.0), miniaudio (public domain or MIT-0), wuffs (Apache-2.0 or MIT), subprocess.h (public domain) |
| LLVM OpenMP (libomp.dll, comes with llama.cpp) | the LLVM project | Apache-2.0 with LLVM exceptions |
| Qwen3 0.6B, the small guide model | Alibaba Cloud (Qwen) | Apache-2.0 |
| PyNaCl 1.6.2, with libsodium inside: the lock for reports | the PyNaCl developers; Frank Denis | Apache-2.0; libsodium: ISC |
| cffi 2.1.1 (one file) | Armin Rigo, Maciej Fijalkowski | MIT-0 |
| Microsoft WebView2 SDK 1.0.4402.50: its loader is inside KryoSuite.exe | Microsoft | BSD-3-Clause |
| Microsoft WebView2 SDK 1.0.4402.50 (two .NET files and WebView2Loader.dll) | Microsoft | BSD-3-Clause form, see WebView2.txt |
| The plan for building a game engine, in `src/home/plans/game-engine-plan` | Basalt contributors | MIT, see the LICENSE in that folder |
| KryoSuite itself, with its theme sounds and the sample picture of the 3D maker | KryoWare | GPL-3.0-or-later, see LICENSE and LICENSE-NOTICE.md |
| Fonts: BigShouldersDisplay, BricolageGrotesque, ChakraPetch, Comfortaa, DelaGothicOne, Dosis, Figtree, Goldman, HankenGrotesk, Jost, Krub, MPLUSRounded1c, Michroma, Mulish, Oxanium, SairaCondensed, Sora, Tektur | see each text | SIL Open Font License 1.1 |

Not open source in the setup: Microsoft's Visual C++ runtime. It is passed on unchanged, as Microsoft's terms allow. An additional permission in LICENSE-NOTICE.md covers it. The WebView2 SDK files have an open license text, but Microsoft doesn't publish their source.

## Downloaded later, only when you add a feature

These are not part of KryoSuite. Each has its own license, and KryoSuite shows it before the download.

| What | License | Source |
| --- | --- | --- |
| Gemma 4 26B, uncensored | apache-2.0 | https://huggingface.co/SC117/gemma-4-26B-A4B-it-qat-heretic-GGUF |
| Gemma 4 26B, the maker's own | apache-2.0 | https://huggingface.co/google/gemma-4-26B-A4B-it-qat-q4_0-gguf |
| Gemma 4 12B, uncensored | apache-2.0 | https://huggingface.co/SC117/gemma-4-12B-it-heretic-QAT-GGUF |
| Gemma 4 12B, the maker's own | apache-2.0 | https://huggingface.co/google/gemma-4-12B-it-qat-q4_0-gguf |
| Gemma 4 E4B, uncensored | apache-2.0 | https://huggingface.co/SC117/gemma-4-E4B-it-heretic-QAT-GGUF |
| Gemma 4 E4B, the maker's own | apache-2.0 | https://huggingface.co/google/gemma-4-E4B-it-qat-q4_0-gguf |
| Gemma 4 E2B, uncensored | apache-2.0 | https://huggingface.co/llmfan46/gemma-4-E2B-it-ultra-uncensored-heretic-GGUF |
| Gemma 4 E2B, the maker's own | apache-2.0 | https://huggingface.co/google/gemma-4-E2B-it-qat-q4_0-gguf |
| Qwen3.5 9B, uncensored (Q6_K) | apache-2.0 | https://huggingface.co/mradermacher/Huihui-Qwen3.5-9B-abliterated-GGUF |
| Qwen3.5 9B, uncensored (Q4_K_M) | apache-2.0 | https://huggingface.co/mradermacher/Huihui-Qwen3.5-9B-abliterated-GGUF |
| Qwen3.5 4B, uncensored (Q4_K_M) | apache-2.0 | https://huggingface.co/mradermacher/Huihui-Qwen3.5-4B-abliterated-GGUF |
| Qwen4 35B (UD-Q4_K_M) | apache-2.0 | https://huggingface.co/SC117/Qwen4-35B-A3B-abliterated-UD-GGUF |
| Qwen4 35B (UD-IQ4_XS) | apache-2.0 | https://huggingface.co/SC117/Qwen4-35B-A3B-abliterated-UD-GGUF |
| Qwen4 35B (UD-Q2_K_XL) | apache-2.0 | https://huggingface.co/SC117/Qwen4-35B-A3B-abliterated-UD-GGUF |
| Qwen4 35B (UD-Q4_K_M) | apache-2.0 | https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF |
| Qwen4 35B (UD-IQ4_XS) | apache-2.0 | https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF |
| Qwen4 35B (UD-Q2_K_XL) | apache-2.0 | https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF |
| Muse Glimmer 1.5 30B (Q5_K_M) | apache-2.0 | https://huggingface.co/AtomicChat/Muse-Glimmer-1.5-30B-Uncensored-GGUF |
| Muse Glimmer 1.5 30B (Q4_K_M) | apache-2.0 | https://huggingface.co/AtomicChat/Muse-Glimmer-1.5-30B-Uncensored-GGUF |
| Muse Glimmer 1.5 30B (IQ4_XS) | apache-2.0 | https://huggingface.co/AtomicChat/Muse-Glimmer-1.5-30B-Uncensored-GGUF |
| Muse Glimmer 1.5 30B (IQ3_S) | apache-2.0 | https://huggingface.co/AtomicChat/Muse-Glimmer-1.5-30B-Uncensored-GGUF |
| Muse Glimmer 1.5 30B (IQ3_XXS) | apache-2.0 | https://huggingface.co/AtomicChat/Muse-Glimmer-1.5-30B-Uncensored-GGUF |
| Muse Glimmer 1.5 30B (IQ2_XS) | apache-2.0 | https://huggingface.co/AtomicChat/Muse-Glimmer-1.5-30B-Uncensored-GGUF |
| Muse Glimmer 1.5 30B (UD-Q5_K_M) | apache-2.0 | https://huggingface.co/unsloth/Muse-Glimmer-1.5-30B-GGUF |
| Muse Glimmer 1.5 30B (UD-IQ4_XS) | apache-2.0 | https://huggingface.co/unsloth/Muse-Glimmer-1.5-30B-GGUF |
| Muse Glimmer 1.5 30B (UD-IQ3_XXS) | apache-2.0 | https://huggingface.co/unsloth/Muse-Glimmer-1.5-30B-GGUF |
| Muse Glimmer 1.5 30B (UD-IQ2_XXS) | apache-2.0 | https://huggingface.co/unsloth/Muse-Glimmer-1.5-30B-GGUF |
| Qwen3.8 27B (UD-Q5_K_XL) | apache-2.0 | https://huggingface.co/huihui-ai/Huihui-Qwen3.8-27B-abliterated-GGUF |
| Qwen3.8 27B (UD-Q4_K_XL) | apache-2.0 | https://huggingface.co/huihui-ai/Huihui-Qwen3.8-27B-abliterated-GGUF |
| Qwen3.8 27B (UD-IQ4_XS) | apache-2.0 | https://huggingface.co/huihui-ai/Huihui-Qwen3.8-27B-abliterated-GGUF |
| Qwen3.8 27B (UD-IQ3_S) | apache-2.0 | https://huggingface.co/huihui-ai/Huihui-Qwen3.8-27B-abliterated-GGUF |
| Qwen3.8 27B (UD-IQ2_S) | apache-2.0 | https://huggingface.co/huihui-ai/Huihui-Qwen3.8-27B-abliterated-GGUF |
| Qwen3.8 27B (UD-Q5_K_XL) | apache-2.0 | https://huggingface.co/unsloth/Qwen3.8-27B-GGUF |
| Qwen3.8 27B (UD-Q4_K_XL) | apache-2.0 | https://huggingface.co/unsloth/Qwen3.8-27B-GGUF |
| Qwen3.8 27B (UD-IQ4_XS) | apache-2.0 | https://huggingface.co/unsloth/Qwen3.8-27B-GGUF |
| Qwen3.8 27B (UD-IQ3_S) | apache-2.0 | https://huggingface.co/unsloth/Qwen3.8-27B-GGUF |
| Qwen3.8 27B (UD-IQ2_S) | apache-2.0 | https://huggingface.co/unsloth/Qwen3.8-27B-GGUF |
| Qwen2.5 Coder 7B (Q6_K) | apache-2.0 | https://huggingface.co/bartowski/Qwen2.5-Coder-7B-Instruct-abliterated-GGUF |
| Qwen2.5 Coder 7B (Q4_K_M) | apache-2.0 | https://huggingface.co/bartowski/Qwen2.5-Coder-7B-Instruct-abliterated-GGUF |
| Speech reader | apache-2.0 (sherpa-onnx), PSF-2.0 (Python), bsd-3-clause (NumPy, PyAV; PyAV brings FFmpeg, lgpl) | https://github.com/k2-fsa/sherpa-onnx |
| Speech model | apache-2.0 (OpenAI Whisper small; the page of this ONNX form by the maker of sherpa-onnx names no license of its own) | https://huggingface.co/csukuangfj/sherpa-onnx-whisper-small |
| Python for the web search | PSF-2.0; the packages: bsd, mit, apache-2.0, mpl-2.0, isc | https://www.python.org |
| Web search (SearXNG) | agpl-3.0 | https://github.com/searxng/searxng/tree/83df62b08fba75f8bc54de31e44a105291cbd125 |
| Browser helper | apache-2.0 (Playwright), mit (Node.js) | https://pypi.org/project/playwright/1.66.1/ |
| Qwen4 35B (GSQ-RCO IQ3_S, table Q8_0) | apache-2.0 | https://huggingface.co/SC117/Qwen4-35B-A3B-abliterated-GSQ-RCO-GGUF |
| Qwen4 35B (GSQ-RCO IQ3_S, table IQ4_NL) | apache-2.0 | https://huggingface.co/SC117/Qwen4-35B-A3B-abliterated-GSQ-RCO-GGUF |
| Qwen4 35B (GSQ-RCO IQ3_XXS, table Q8_0) | apache-2.0 | https://huggingface.co/SC117/Qwen4-35B-A3B-abliterated-GSQ-RCO-GGUF |
| Qwen4 35B (GSQ-RCO IQ3_XXS, table IQ4_NL) | apache-2.0 | https://huggingface.co/SC117/Qwen4-35B-A3B-abliterated-GSQ-RCO-GGUF |
| Qwen4 35B (GSQ-RCO IQ2_S, table Q8_0) | apache-2.0 | https://huggingface.co/SC117/Qwen4-35B-A3B-abliterated-GSQ-RCO-GGUF |
| Qwen4 35B (GSQ-RCO IQ2_S, table IQ4_NL) | apache-2.0 | https://huggingface.co/SC117/Qwen4-35B-A3B-abliterated-GSQ-RCO-GGUF |
| Qwen4 35B (GSQ-RCO IQ3_S, table Q8_0) | apache-2.0 | https://huggingface.co/ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF |
| Qwen4 35B (GSQ-RCO IQ3_S, table IQ4_NL) | apache-2.0 | https://huggingface.co/ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF |
| Qwen4 35B (GSQ-RCO IQ3_XXS, table Q8_0) | apache-2.0 | https://huggingface.co/ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF |
| Qwen4 35B (GSQ-RCO IQ3_XXS, table IQ4_NL) | apache-2.0 | https://huggingface.co/ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF |
| Qwen4 35B (GSQ-RCO IQ2_S, table Q8_0) | apache-2.0 | https://huggingface.co/ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF |
| Qwen4 35B (GSQ-RCO IQ2_S, table IQ4_NL) | apache-2.0 | https://huggingface.co/ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF |
| Qwen3.8 27B (GSQ-RCO IQ3_S) | apache-2.0 | https://huggingface.co/huihui-ai/Huihui-Qwen3.8-27B-abliterated-GGUF |
| Qwen3.8 27B (GSQ-RCO IQ3_XXS) | apache-2.0 | https://huggingface.co/huihui-ai/Huihui-Qwen3.8-27B-abliterated-GGUF |
| Qwen3.8 27B (GSQ-RCO IQ3_S) | apache-2.0 | https://huggingface.co/ISTA-DASLab/Qwen3.8-27B-GSQ-RCO-GGUF |
| Qwen3.8 27B (GSQ-RCO IQ3_XXS) | apache-2.0 | https://huggingface.co/ISTA-DASLab/Qwen3.8-27B-GSQ-RCO-GGUF |
| Qwen3.8 27B (GSQ-RCO IQ2_S) | apache-2.0 | https://huggingface.co/ISTA-DASLab/Qwen3.8-27B-GSQ-RCO-GGUF |
| Muse Glimmer 1.5 30B (GSQ-RCO IQ3_S) | apache-2.0 | https://huggingface.co/ISTA-DASLab/Muse-Glimmer-1.5-30B-GSQ-RCO-GGUF |
| Muse Glimmer 1.5 30B (GSQ-RCO IQ3_XXS) | apache-2.0 | https://huggingface.co/ISTA-DASLab/Muse-Glimmer-1.5-30B-GSQ-RCO-GGUF |
| Muse Glimmer 1.5 30B (GSQ-RCO IQ2_XS) | apache-2.0 | https://huggingface.co/ISTA-DASLab/Muse-Glimmer-1.5-30B-GSQ-RCO-GGUF |
| Gemma 4 26B (Q4_K_M) | apache-2.0 | https://huggingface.co/llmfan46/gemma-4-26B-A4B-it-ultra-uncensored-heretic-GGUF |
| Gemma 4 26B (Q3_K_M) | apache-2.0 | https://huggingface.co/llmfan46/gemma-4-26B-A4B-it-ultra-uncensored-heretic-GGUF |
| Gemma 4 12B (Q6_K) | apache-2.0 | https://huggingface.co/llmfan46/gemma-4-12B-it-uncensored-heretic-GGUF |
| Gemma 4 12B (Q4_K_M) | apache-2.0 | https://huggingface.co/llmfan46/gemma-4-12B-it-uncensored-heretic-GGUF |
| Gemma 4 E4B (Q4_K_M) | apache-2.0 | https://huggingface.co/llmfan46/gemma-4-E4B-it-ultra-uncensored-heretic-GGUF |
| Drafter for Muse Glimmer 1.5 30B (writes faster) | apache-2.0 | https://huggingface.co/AtomicChat/Muse-Glimmer-1.5-30B-Uncensored-GGUF |
| Video cutter | lgpl-3.0-or-later | https://github.com/BtbN/FFmpeg-Builds/releases/tag/autobuild-2026-11-30-12-45 |
| Modeling tools | gpl-3.0-or-later (bpy, Blender's modeling library), apache-2.0 (sand3d, manifold3d), PSF-2.0 (Python), bsd-3-clause (NumPy, SciPy, networkx, zstandard), mit (trimesh, rtree), mit-cmu (Pillow) | https://pypi.org/project/bpy/4.5.18/ |
| KryoSuite's part workshop | apache-2.0 (Sandflow's executor, in the folder execute), KryoSuite (the rest) |  |
| PC control | mit (windows-mcp), PSF-2.0 (Python, pywin32); the packages: mit, apache-2.0, bsd, isc, mpl-2.0 (certifi), unlicense. No GPL parts. | https://github.com/CursorTouch/Windows-MCP |
| OpenCode | mit | https://github.com/anomalyco/opencode/releases/tag/v2.4.6 |
| Shared base for makers | BSD-3-Clause and others (each package brings its own), NVIDIA CUDA runtime license | https://pytorch.org |
| Picture maker | gpl-3.0 | https://github.com/Comfy-Org/ComfyUI/releases/tag/v0.49.0 |
| Song model | cc-by-nc-4.0 | https://huggingface.co/Comfy-Org/YuE2 |
| Part that listens to a song | cc-by-nc-4.0 | https://huggingface.co/Comfy-Org/YuE2 |
| Second song model | apache-2.0 | https://huggingface.co/Comfy-Org/ACE-Step-1.5 |
| Song splitter | cc-by-nc-4.0 | https://huggingface.co/HiDolen/Mini-BS-RoFormer-V2.5-46.2M |
| Shared base for makers (no card) | BSD-3-Clause and others (each package brings its own) | https://pytorch.org |
| Song splitter, other license | mit | https://huggingface.co/HiDolen/Mini-BS-RoFormer-18M |
| Sound model | apache-2.0 | https://huggingface.co/OpenMOSS-Team/MOSS-SoundEffect-v2.0 |
| Sound program | apache-2.0 | https://github.com/OpenMOSS/MOSS-TTS |
| Sound finisher | apache-2.0 | https://huggingface.co/AEmotionStudio/moss-soundeffect-models |
| Voice maker | Apache-2.0, with packages under MIT, BSD, ISC, MPL-2.0 and LGPL-2.1 | https://github.com/QwenLM/Qwen3-TTS |
| Turns it into sound | apache-2.0 | https://huggingface.co/Qwen/Qwen3-TTS-Tokenizer-12Hz |
| Built-in voices | apache-2.0 | https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice |
| New voices from words | apache-2.0 | https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign |
| Copies a voice | apache-2.0 | https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-Base |
| Built-in voices, small | apache-2.0 | https://huggingface.co/Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice |
| Copies a voice, small | apache-2.0 | https://huggingface.co/Qwen/Qwen3-TTS-12Hz-0.6B-Base |
| Video model | apache-2.0 | https://huggingface.co/Comfy-Org/Wan-2.2 |
| Reads your words | apache-2.0 | https://huggingface.co/Comfy-Org/Wan-2.2 |
| Video finisher | apache-2.0 | https://huggingface.co/Comfy-Org/Wan-2.2 |
| Makes videos smoother | apache-2.0 | https://huggingface.co/Comfy-Org/Frame-Interpolation |
| Finisher for bigger videos | apache-2.0 | https://huggingface.co/Comfy-Org/SeedVR2 |
| 3D model maker | mit | https://huggingface.co/microsoft/TRELLIS-image-large |
| Looks at your picture | apache-2.0 | https://huggingface.co/facebook/dinov2-with-registers-large |
| Finds the object in a picture | mit | https://huggingface.co/Comfy-Org/BiRefNet |
| Closes and measures 3D shapes | MIT (trimesh), Apache-2.0 (manifold3d) | https://pypi.org/project/trimesh/5.2.6/ |
| Shared base for makers (Radeon RX 6800/6900/6950) | BSD-3-Clause and others (each package brings its own), AMD ROCm 10.0.0 (MIT and others) | https://stable.repo.amd.com/rocm/whl-next/ |
| Shared base for makers (Radeon RX 6700/6750) | BSD-3-Clause and others (each package brings its own), AMD ROCm 10.0.0 (MIT and others) | https://stable.repo.amd.com/rocm/whl-next/ |
| Shared base for makers (Radeon RX 6600/6650) | BSD-3-Clause and others (each package brings its own), AMD ROCm 10.0.0 (MIT and others) | https://stable.repo.amd.com/rocm/whl-next/ |
| Shared base for makers (Radeon RX 7900) | BSD-3-Clause and others (each package brings its own), AMD ROCm 10.0.0 (MIT and others) | https://stable.repo.amd.com/rocm/whl-next/ |
| Shared base for makers (Radeon RX 7700/7800) | BSD-3-Clause and others (each package brings its own), AMD ROCm 10.0.0 (MIT and others) | https://stable.repo.amd.com/rocm/whl-next/ |
| Shared base for makers (Radeon RX 7600/7650) | BSD-3-Clause and others (each package brings its own), AMD ROCm 10.0.0 (MIT and others) | https://stable.repo.amd.com/rocm/whl-next/ |
| Shared base for makers (Radeon RX 9060) | BSD-3-Clause and others (each package brings its own), AMD ROCm 10.0.0 (MIT and others) | https://stable.repo.amd.com/rocm/whl-next/ |
| Shared base for makers (Radeon RX 9070) | BSD-3-Clause and others (each package brings its own), AMD ROCm 10.0.0 (MIT and others) | https://stable.repo.amd.com/rocm/whl-next/ |
| Picture maker | gpl-3.0 | https://github.com/Comfy-Org/ComfyUI/releases/tag/v0.48.0 |
| Picture model | apache-2.0 | https://huggingface.co/Comfy-Org/Z-Image-Turbo |
| Picture model, full size | apache-2.0 | https://huggingface.co/Comfy-Org/Z-Image-Turbo |
| Reads your words, small | apache-2.0 | https://huggingface.co/Comfy-Org/Z-Image-Turbo |
| Reads your words | apache-2.0 | https://huggingface.co/Comfy-Org/Z-Image-Turbo |
| Reads your words, full size | apache-2.0 | https://huggingface.co/Comfy-Org/Z-Image-Turbo |
| Picture finisher | apache-2.0 | https://huggingface.co/Comfy-Org/Z-Image-Turbo |
| Changes pictures | qwen-research (non-commercial, https://huggingface.co/Qwen/Qwen-Image-2.1/blob/main/LICENSE) | https://huggingface.co/Qwen/Qwen-Image-2.1 |
| Reads your words and the picture | qwen-research (non-commercial, https://huggingface.co/Qwen/Qwen-Image-2.1/blob/main/LICENSE) | https://huggingface.co/Qwen/Qwen-Image-2.1 |
| Reads your words and the picture, small | qwen-research (non-commercial, https://huggingface.co/Qwen/Qwen-Image-2.1/blob/main/LICENSE) | https://huggingface.co/Qwen/Qwen-Image-2.1 |
| Finisher for changed pictures | qwen-research (non-commercial, https://huggingface.co/Qwen/Qwen-Image-2.1/blob/main/LICENSE) | https://huggingface.co/Qwen/Qwen-Image-2.1 |
| Makes pictures bigger | apache-2.0 | https://huggingface.co/ByteDance-Seed/SeedVR2-7B |
| Makes pictures bigger, small | apache-2.0 | https://huggingface.co/ByteDance-Seed/SeedVR2-7B |
| Finisher for bigger pictures | apache-2.0 | https://huggingface.co/ByteDance-Seed/SeedVR2-7B |
| Finds what is in front | mit | https://huggingface.co/ZhengPeng7/BiRefNet |
| Changes pictures, keeps faces | apache-2.0 | https://huggingface.co/Qwen/Qwen-Image-Edit-2511 |
| Reads your words and the picture | apache-2.0 | https://huggingface.co/Qwen/Qwen-Image-Edit-2511 |
| Finisher for changed pictures | apache-2.0 | https://huggingface.co/Qwen/Qwen-Image-Edit-2511 |
| Fewer steps | apache-2.0 | https://huggingface.co/lightx2v/Qwen-Image-Edit-2511-Lightning |
| Pixel art | apache-2.0 | https://huggingface.co/tarn59/pixel_art_style_lora_z_image_turbo |
| Classic painting | apache-2.0 | https://huggingface.co/renderartist/Classic-Painting-Z-Image-Turbo-LoRA |
| Saturday morning cartoon | apache-2.0 | https://huggingface.co/renderartist/Saturday-Morning-Z-Image-Turbo |
| Children's drawing | apache-2.0 | https://huggingface.co/ostris/z_image_turbo_childrens_drawings |
| Coloring book | apache-2.0 | https://huggingface.co/renderartist/Coloring-Book-Z-Image-Turbo-LoRA |
| Makes the maps | apache-2.0 | https://huggingface.co/Comfy-Org/Comfy-Tatami |
| Material model | apache-2.0 | https://huggingface.co/Comfy-Org/Qwen-Image-Edit_ComfyUI |
| Video model for talking pictures | apache-2.0 | https://huggingface.co/Kijai/WanVideo_comfy_fp8_scaled |
| Moves lips and head to the sound | apache-2.0 | https://huggingface.co/Comfy-Org/Wan_2.1_ComfyUI_repackaged |
| Fewer steps | apache-2.0 | https://huggingface.co/lightx2v/Wan2.1-I2V-14B-480P-StepDistill-CfgDistill-Lightx2v |
| Listens to the sound | mit | https://huggingface.co/Kijai/wav2vec2_safetensors |
| Quick 2x | bsd-3-clause | https://huggingface.co/OzzyGT/RealESRGAN_general_x4v3 |
| LFM3 1.7B, uncensored (Q8_0) | lfm1.0 (LFM Open License v1.0, https://huggingface.co/LiquidAI/LFM3-1.7B/blob/main/LICENSE) | https://huggingface.co/bartowski/Vortecks_LFM3-1.7B-Heretic-Abliterated-GGUF |
| LFM3 1.7B, uncensored (Q6_K) | lfm1.0 (LFM Open License v1.0, https://huggingface.co/LiquidAI/LFM3-1.7B/blob/main/LICENSE) | https://huggingface.co/bartowski/Vortecks_LFM3-1.7B-Heretic-Abliterated-GGUF |
| LFM3 1.7B, uncensored (Q4_K_M) | lfm1.0 (LFM Open License v1.0, https://huggingface.co/LiquidAI/LFM3-1.7B/blob/main/LICENSE) | https://huggingface.co/bartowski/Vortecks_LFM3-1.7B-Heretic-Abliterated-GGUF |
| MiniCPM5 2B, uncensored (Q6_K) | apache-2.0 | https://huggingface.co/Abiray/MiniCPM5-2B-heretic-abliterated-GGUF |
| MiniCPM5 2B, uncensored (Q4_K_M) | apache-2.0 | https://huggingface.co/Abiray/MiniCPM5-2B-heretic-abliterated-GGUF |
| LFM3 1.7B, the original (Q6_K) | lfm1.0 (LFM Open License v1.0, https://huggingface.co/LiquidAI/LFM3-1.7B/blob/main/LICENSE) | https://huggingface.co/LiquidAI/LFM3-1.7B-GGUF |
| LFM3 1.7B, the original (Q4_K_M) | lfm1.0 (LFM Open License v1.0, https://huggingface.co/LiquidAI/LFM3-1.7B/blob/main/LICENSE) | https://huggingface.co/LiquidAI/LFM3-1.7B-GGUF |
| MiniCPM5 2B, the original (Q4_K_M) | apache-2.0 | https://huggingface.co/openbmb/MiniCPM5-2B-GGUF |
| Qwen3.5 2B, uncensored (Q6_K) | apache-2.0 | https://huggingface.co/mradermacher/Huihui-Qwen3.5-2B-abliterated-GGUF |
| Qwen3.5 2B, uncensored (Q4_K_M) | apache-2.0 | https://huggingface.co/mradermacher/Huihui-Qwen3.5-2B-abliterated-GGUF |
