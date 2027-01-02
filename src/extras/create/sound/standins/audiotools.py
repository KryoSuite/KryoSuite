# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# Stand-in, KryoSuite: the sound model's code imports this package only for reading and writing files, which KryoSuite does itself.
import sys, types
import torch


class AudioSignal:
    def __init__(self, *a, **k):
        raise RuntimeError("not part of KryoSuite")


ml = types.ModuleType("audiotools.ml")
ml.BaseModel = torch.nn.Module
sys.modules["audiotools.ml"] = ml
