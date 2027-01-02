# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# voice_fast.py - the same voice, sooner. For every 0.08 s of sound the voice package starts the general text maker of "transformers" anew for 15 tiny steps; most of the time goes into that preparation, not into the voice.
# Here the same steps run in two plain loops: the same model parts, the same numbers, the same draws by chance. Nothing in the package's files is changed; whatever looks different from what is expected here goes the package's own way.
#   KRYO_VOICE_FAST=0 the package's way, 1 only the small steps, 2 both loops, 3 and on a card the small steps are recorded once and played back by the card itself (normal; a recording that doesn't say exactly the same as the plain steps is not used)
import os, types
from common import log

STEP = 256                 # the talker's memory grows by so many steps (0.08 s each)


def _chance(scores, k, p, temperature, sample, torch):
    """One draw, exactly as the package does it: temperature, the k likeliest, chance."""
    if not sample:
        return scores.argmax(-1)
    if temperature and temperature != 1.0:
        scores = scores / temperature
    if k:
        scores = scores.masked_fill(scores < torch.topk(scores, min(k, scores.shape[-1]))[0][..., -1, None], float("-inf"))
    p = torch.nn.functional.softmax(scores, dim=-1)
    return (p / torch.empty_like(p).exponential_(1)).argmax(-1)          # what torch.multinomial does for one draw, without its two waits for the card


class Layers:
    """The layers of one model with room for what was said before, laid out once instead of glued together anew at each step."""
    def __init__(self, model, room, torch):
        self.t, self.model, self.room, self.k, self.v = torch, model, 0, [], []
        w = model.layers[0].self_attn.q_proj.weight
        self.on, self.type = w.device, w.dtype
        self.parts = [(x.input_layernorm, x.self_attn, x.post_attention_layernorm, x.mlp) for x in model.layers]
        self.grow(room)

    def grow(self, room):
        t, a = self.t, self.model.layers[0].self_attn
        new = lambda: t.empty((1, a.k_proj.out_features // a.head_dim, room, a.head_dim), device=self.on, dtype=self.type)
        for n in range(len(self.parts)):
            for x in (self.k, self.v):
                y = new()
                if self.room:
                    y[:, :, :self.room] = x[n]
                    x[n] = y
                else:
                    x.append(y)
        at = t.arange(room, device=self.on)[None]
        cos, sin = self.model.rotary_emb(t.empty(0, device=self.on, dtype=self.type), at if self.flat() else at[None].expand(3, 1, -1))
        self.cos, self.sin = [x.reshape(-1, room, x.shape[-1])[0] for x in (cos, sin)]                 # words only: all three positions are the same one
        self.room = room

    def flat(self):
        return "mrope_section" not in (self.model.config.rope_scaling or {})

    def step(self, x, at):
        """x = [1, n, size], the first of them at place `at` -> the last layer's result"""
        t, n = self.t, x.shape[1]
        if at + n > self.room:
            self.grow(max(at + n, self.room + STEP))
        cos, sin = self.cos[at:at + n], self.sin[at:at + n]

        def turned(q):
            a, b = q.chunk(2, -1)
            return q * cos + t.cat((-b, a), -1) * sin
        for i, (before, a, after, mlp) in enumerate(self.parts):
            y = before(x)
            shape = (1, n, -1, a.head_dim)
            q = turned(a.q_norm(a.q_proj(y).view(shape)).transpose(1, 2))
            self.k[i][:, :, at:at + n] = turned(a.k_norm(a.k_proj(y).view(shape)).transpose(1, 2))
            self.v[i][:, :, at:at + n] = a.v_proj(y).view(shape).transpose(1, 2)
            y = t.nn.functional.scaled_dot_product_attention(q, self.k[i][:, :, :at + n], self.v[i][:, :, :at + n], is_causal=n > 1, scale=a.scaling, enable_gqa=True)
            x = x + a.o_proj(y.transpose(1, 2).reshape(1, n, -1))
            x = x + mlp(after(x))
        return self.model.norm(x)


def _known(talker):
    """Is this the model these loops were written for?"""
    a, b = talker.config, talker.config.code_predictor_config
    return (type(talker).__name__ == "Qwen3TTSTalkerForConditionalGeneration" and a._attn_implementation == b._attn_implementation == "sdpa" and not a.sliding_window and set(b.layer_types) == {"full_attention"}
            and (a.rope_scaling or {}).get("rope_type", "default") == "default" and (a.rope_scaling or {}).get("interleaved") is True and not b.rope_scaling and not talker.training)


def speed(m):
    """m = the package's model, just loaded"""
    try:
        want = int(os.environ.get("KRYO_VOICE_FAST") or 3)
        import torch
        talker = m.model.talker
        for x in (talker, talker.code_predictor):
            x.__dict__.pop("generate", None)                    # called a second time: from the beginning
        if not want or not _known(talker):
            log("speaking the package's way")
            return m
        small, slow_small, slow_talk = talker.code_predictor, talker.code_predictor.generate, talker.generate
        layers, heads, into, words = Layers(small.model, small.config.num_code_groups, torch), list(small.lm_head), list(small.model.codec_embedding), small.small_to_mtp_projection
    except (AttributeError, KeyError, TypeError, ValueError) as e:
        log("speaking the package's way (%s)" % type(e).__name__)
        return m

    def fine(x, k, p, temperature, sample):
        """The 15 finer codes of one moment. x = [what the talker thinks, its code]"""
        out, at = [], 0
        for n, head in enumerate(heads):
            y = layers.step(words(x), at)
            at += x.shape[1]
            out.append(_chance(head(y[:, -1:])[:, -1].to(dtype=torch.float32, copy=True), k, p, temperature, sample, torch))
            if n + 1 < len(heads):
                x = into[n](out[-1][:, None])
        return torch.stack(out, 1)

    kept = {}

    def played(x, *how):
        """The same 15 steps, recorded at the first use: the card then does them in one go, without waiting for Python between them."""
        if want < 3 or x.device.type != "cuda" or kept.get("no"):
            return fine(x, *how)
        if kept.get("how") != how:
            kept.clear()
            chance = torch.cuda.get_rng_state(x.device)
            right = fine(x, *how)                               # everything is laid out before the recording
            try:
                with torch.cuda.device(x.device):               # the voice may sit on the second card, a recording is made on the current one
                    into_, graph = x.clone(), torch.cuda.CUDAGraph()
                    with torch.cuda.graph(graph, stream=torch.cuda.Stream(x.device)):
                        out = fine(into_, *how)
                    torch.cuda.set_rng_state(chance, x.device)
                    graph.replay()
                    if not torch.equal(out, right):             # the recording has to prove itself first: the same chance, the same codes
                        raise RuntimeError("the recording says something else")
                kept.update(how=how, x=into_, graph=graph, out=out)
                log("small steps recorded")
            except RuntimeError as e:
                kept.update(no=True)
                log("small steps not recorded: %s" % str(e)[:60])
                torch.cuda.set_rng_state(chance, x.device)
                return fine(x, *how)
            torch.cuda.set_rng_state(chance, x.device)          # the same seed gives the same sound, the first time too
        kept["x"].copy_(x)
        kept["graph"].replay()
        return kept["out"].clone()

    @torch.inference_mode()
    def small_steps(inputs_embeds=None, max_new_tokens=None, do_sample=None, top_p=None, top_k=None, temperature=None, **more):
        if inputs_embeds.shape[:2] != (1, 2) or max_new_tokens != len(heads) or (top_p or 1.0) < 1.0 or set(more) - {"output_hidden_states", "return_dict_in_generate"}:
            return slow_small(inputs_embeds=inputs_embeds, max_new_tokens=max_new_tokens, do_sample=do_sample, top_p=top_p, top_k=top_k, temperature=temperature, **more)
        return types.SimpleNamespace(sequences=played(inputs_embeds, top_k, top_p, temperature, do_sample))

    @torch.inference_mode()
    def talk(inputs_embeds=None, attention_mask=None, trailing_text_hidden=None, tts_pad_embed=None, max_new_tokens=None, min_new_tokens=0, do_sample=None, top_k=None, top_p=None, temperature=None, subtalker_dosample=None, subtalker_top_k=None,
             subtalker_top_p=None, subtalker_temperature=None, eos_token_id=None, repetition_penalty=1.0, suppress_tokens=(), **more):
        if inputs_embeds.shape[0] != 1 or not bool(attention_mask.all()) or (top_p or 1.0) < 1.0 or (subtalker_top_p or 1.0) < 1.0 or not isinstance(eos_token_id, int) or set(more) - {"output_hidden_states", "return_dict_in_generate"}:
            return slow_talk(inputs_embeds=inputs_embeds, attention_mask=attention_mask, trailing_text_hidden=trailing_text_hidden, tts_pad_embed=tts_pad_embed, max_new_tokens=max_new_tokens, min_new_tokens=min_new_tokens, do_sample=do_sample,
                             top_k=top_k, top_p=top_p, temperature=temperature, subtalker_dosample=subtalker_dosample, subtalker_top_k=subtalker_top_k, subtalker_top_p=subtalker_top_p, subtalker_temperature=subtalker_temperature,
                             eos_token_id=eos_token_id, repetition_penalty=repetition_penalty, suppress_tokens=suppress_tokens, **more)
        x, at, codes, out = inputs_embeds, 0, talker.model.codec_embedding, []
        body = Layers(talker.model, x.shape[1] + STEP, torch)
        never = torch.zeros(talker.config.vocab_size, dtype=torch.bool, device=x.device)
        never[torch.tensor(list(suppress_tokens), dtype=torch.long, device=x.device)] = True
        said = torch.zeros_like(never)[None]
        code = None
        for n in range(max_new_tokens):
            y = body.step(x, at)[:, -1:]
            at += x.shape[1]
            out.append(((y,), code))
            s = talker.codec_head(y)[:, -1].to(dtype=torch.float32, copy=True)
            if n % 16 == 0 and not bool(torch.isfinite(s).all()):
                raise RuntimeError("the voice model counted wrong")      # torch.multinomial would have noticed
            if repetition_penalty != 1.0:
                s = torch.where(said, torch.where(s < 0, s * repetition_penalty, s / repetition_penalty), s)
            if n < min_new_tokens:
                s[:, eos_token_id] = float("-inf")
            first = _chance(s.masked_fill(never, float("-inf")), top_k, top_p, temperature, do_sample, torch)
            if n + 1 == max_new_tokens or int(first) == eos_token_id:
                break
            said[0, first] = True
            e = codes(first[:, None])
            rest = played(torch.cat((y, e), 1), subtalker_top_k, subtalker_top_p, subtalker_temperature, subtalker_dosample)
            code = torch.cat((first[:, None], rest), -1)
            x = torch.cat([e] + [into[i](rest[:, i:i + 1]) for i in range(len(heads))], 1).sum(1, keepdim=True)
            x = x + (trailing_text_hidden[:, n][:, None] if n < trailing_text_hidden.shape[1] else tts_pad_embed)
        return types.SimpleNamespace(hidden_states=out)

    small.generate = small_steps
    if want > 1:
        talker.generate = talk
    return m
