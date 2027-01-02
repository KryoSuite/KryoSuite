# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# Stand-in, KryoSuite: the sound model uses only the names of these classes; it loads its weights itself.
import sys, types
import torch


class AutoencoderOobleck:
    pass


class ConfigMixin:
    pass


def register_to_config(init):
    return init


for name, things in {"diffusers.configuration_utils": {"ConfigMixin": ConfigMixin, "register_to_config": register_to_config},
                     "diffusers.models": {}, "diffusers.models.modeling_utils": {"ModelMixin": torch.nn.Module}}.items():
    m = sys.modules[name] = types.ModuleType(name)
    m.__dict__.update(things)
    m.__path__ = []
