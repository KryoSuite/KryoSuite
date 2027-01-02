"""TRELLIS image-large (Microsoft, MIT) and its picture reader DINOv2 (Meta, Apache 2.0) in plain PyTorch: no compiled extras (spconv, xformers, kaolin) and
nothing of the parts of the original that carry other licences (its picture renderers). Names of the weights are the makers' own, so their files load unchanged.
Shapes: a sparse thing is (features N x C, cells N x 3), one object at a time."""
import math

import torch
import torch.nn as nn
import torch.nn.functional as F


class Norm(nn.LayerNorm):
    def forward(self, x):
        return super().forward(x.float()).type(x.dtype)


class GroupNorm(nn.GroupNorm):
    def forward(self, x):                       # N x C, the whole object at once
        return super().forward(x.float().T[None])[0].T.type(x.dtype)


class ChannelNorm(Norm):
    def forward(self, x):                       # B x C x D x H x W
        return super().forward(x.permute(0, 2, 3, 4, 1)).permute(0, 4, 1, 2, 3)


def table(cells, res):
    """Cell -> row number, -1 where nothing is."""
    t = torch.full((res + 2,) * 3, -1, dtype=torch.int32, device=cells.device)
    c = cells.long() + 1
    t[c[:, 0], c[:, 1], c[:, 2]] = torch.arange(len(c), dtype=torch.int32, device=cells.device)
    return t


class Grid:
    """The cells of one resolution, and who is next to whom (looked up once)."""

    def __init__(self, cells, res):
        self.cells, self.res, self._near = cells, res, None

    def near(self):
        if self._near is None:
            t, c, out = table(self.cells, self.res), self.cells.long() + 1, []
            for i in range(3):
                for j in range(3):
                    for k in range(3):
                        out.append(t[c[:, 0] + i - 1, c[:, 1] + j - 1, c[:, 2] + k - 1])
            self._near = out
        return self._near


class _Weight(nn.Module):
    def __init__(self, cin, cout, k):
        super().__init__()
        self.weight, self.bias = nn.Parameter(torch.empty(k, k, k, cin, cout)), nn.Parameter(torch.empty(cout))


class Conv(nn.Module):
    """A 3D convolution that only looks at and only answers for cells that exist (the original uses spconv)."""

    def __init__(self, cin, cout, k):
        super().__init__()
        self.conv, self.k = _Weight(cin, cout, k), k

    def forward(self, x, grid):
        w, b = self.conv.weight, self.conv.bias
        if self.k == 1:
            return x @ w[0, 0, 0] + b
        out = b.expand(len(x), -1).clone()
        for n, idx in enumerate(grid.near()):
            m = w[n // 9, n // 3 % 3, n % 3]
            if n == 13:
                out += x @ m
                continue
            for a in range(0, len(x), 1 << 19):           # in pieces: at the finest size there are over a million cells
                i = idx[a:a + (1 << 19)].long()
                have = i >= 0
                out[a:a + (1 << 19)][have] += x[i[have]] @ m
        return out


def attend(q, k, v, mask=None):                 # B x N x heads x d
    return F.scaled_dot_product_attention(q.transpose(1, 2), k.transpose(1, 2), v.transpose(1, 2), attn_mask=mask).transpose(1, 2)


class RMS(nn.Module):
    def __init__(self, dim, heads):
        super().__init__()
        self.scale, self.gamma = dim ** 0.5, nn.Parameter(torch.empty(heads, dim))

    def forward(self, x):
        return (F.normalize(x.float(), dim=-1) * self.gamma * self.scale).to(x.dtype)


class Attention(nn.Module):
    def __init__(self, dim, heads, other=None, rms=False):
        super().__init__()
        self.heads, self.cross, self.rms = heads, other is not None, rms
        if self.cross:
            self.to_q, self.to_kv = nn.Linear(dim, dim), nn.Linear(other, dim * 2)
        else:
            self.to_qkv = nn.Linear(dim, dim * 3)
        if rms:
            self.q_rms_norm, self.k_rms_norm = RMS(dim // heads, heads), RMS(dim // heads, heads)
        self.to_out = nn.Linear(dim, dim)

    def forward(self, x, other=None, windows=None):          # 1 x N x C
        n = x.shape[1]
        if self.cross:
            q = self.to_q(x).view(1, n, self.heads, -1)
            k, v = self.to_kv(other).view(1, other.shape[1], 2, self.heads, -1).unbind(2)
        else:
            q, k, v = self.to_qkv(x).view(1, n, 3, self.heads, -1).unbind(2)
        if self.rms:
            q, k = self.q_rms_norm(q), self.k_rms_norm(k)
        if windows is None:
            return self.to_out(attend(q, k, v).reshape(1, n, -1))
        out = torch.empty_like(q[0])
        for rows, mask in windows:                           # only cells in the same block look at each other
            h = attend(q[0][rows], k[0][rows], v[0][rows], mask[:, None, None, :])
            out[rows[mask]] = h[mask]
        return self.to_out(out.reshape(1, n, -1))


def windows(cells, size, shift):
    """[(rows B x L, mask B x L)]: the cells of every size^3 block, blocks of similar fullness together so little is padded."""
    c = (cells.long() + shift) // size
    key = (c[:, 0] * 4096 + c[:, 1]) * 4096 + c[:, 2]
    order = torch.argsort(key, stable=True)
    count = torch.unique_consecutive(key[order], return_counts=True)[1]
    start = torch.cumsum(count, 0) - count
    by, out = torch.argsort(count, stable=True), []
    for a in range(0, len(by), 64):
        s, n = start[by[a:a + 64]], count[by[a:a + 64]]
        at = torch.arange(int(n.max()), device=cells.device)[None]
        mask = at < n[:, None]
        out.append((order[(s[:, None] + at).clamp(max=len(order) - 1)], mask))
    return out


class MLP(nn.Module):
    def __init__(self, dim):
        super().__init__()
        self.mlp = nn.Sequential(nn.Linear(dim, dim * 4), nn.GELU(approximate="tanh"), nn.Linear(dim * 4, dim))

    def forward(self, x):
        return self.mlp(x)


class FlowBlock(nn.Module):
    def __init__(self, dim, cond, heads):
        super().__init__()
        self.norm1, self.norm2, self.norm3 = Norm(dim, 1e-6, False), Norm(dim, 1e-6, True), Norm(dim, 1e-6, False)
        self.self_attn, self.cross_attn = Attention(dim, heads, rms=True), Attention(dim, heads, cond)
        self.mlp, self.adaLN_modulation = MLP(dim), nn.Sequential(nn.SiLU(), nn.Linear(dim, dim * 6))

    def forward(self, x, t, cond):
        s1, c1, g1, s2, c2, g2 = self.adaLN_modulation(t)[:, None].chunk(6, -1)
        x = x + self.self_attn(self.norm1(x) * (1 + c1) + s1) * g1
        x = x + self.cross_attn(self.norm2(x), cond)
        return x + self.mlp(self.norm3(x) * (1 + c2) + s2) * g2


class Time(nn.Module):
    def __init__(self, dim):
        super().__init__()
        self.mlp = nn.Sequential(nn.Linear(256, dim), nn.SiLU(), nn.Linear(dim, dim))

    def forward(self, t):
        a = t[:, None].float() * torch.exp(-math.log(10000) * torch.arange(128, dtype=torch.float32, device=t.device) / 128)[None]
        return self.mlp(torch.cat([a.cos(), a.sin()], -1))


def place(cells, dim):
    """Where a cell is, as sines and cosines."""
    n = dim // 6
    f = 1.0 / (10000 ** (torch.arange(n, dtype=torch.float32, device=cells.device) / n))
    a = cells.float().reshape(-1, 1) * f[None]
    return F.pad(torch.cat([a.sin(), a.cos()], -1).reshape(len(cells), -1), (0, dim - n * 6))


class StructureFlow(nn.Module):                 # which cells of a 64^3 grid the object touches
    def __init__(self):
        super().__init__()
        self.register_buffer("pos_emb", torch.empty(4096, 1024))
        self.t_embedder, self.input_layer, self.out_layer = Time(1024), nn.Linear(8, 1024), nn.Linear(1024, 8)
        self.blocks = nn.ModuleList(FlowBlock(1024, 1024, 16) for _ in range(24))

    def forward(self, x, t, cond):              # x: 4096 x 8, cells in the order x, y, z
        d = self.blocks[0].mlp.mlp[0].weight.dtype
        h, t, cond = (self.input_layer(x) + self.pos_emb)[None].type(d), self.t_embedder(t).type(d), cond.type(d)
        for b in self.blocks:
            h = b(h, t, cond)
        return self.out_layer(F.layer_norm(h.float(), h.shape[-1:]))[0]


class Res3d(nn.Module):
    def __init__(self, c):
        super().__init__()
        self.norm1, self.norm2 = ChannelNorm(c), ChannelNorm(c)
        self.conv1, self.conv2 = nn.Conv3d(c, c, 3, padding=1), nn.Conv3d(c, c, 3, padding=1)

    def forward(self, x):
        return x + self.conv2(F.silu(self.norm2(self.conv1(F.silu(self.norm1(x))))))


class Up3d(nn.Module):
    def __init__(self, a, b):
        super().__init__()
        self.conv = nn.Conv3d(a, b * 8, 3, padding=1)

    def forward(self, x):
        x = self.conv(x)
        b, c, h, w, d = x.shape
        return x.reshape(b, c // 8, 2, 2, 2, h, w, d).permute(0, 1, 5, 2, 6, 3, 7, 4).reshape(b, c // 8, h * 2, w * 2, d * 2)


class StructureDecoder(nn.Module):
    def __init__(self):
        super().__init__()
        self.input_layer = nn.Conv3d(8, 512, 3, padding=1)
        self.middle_block = nn.Sequential(Res3d(512), Res3d(512))
        self.blocks = nn.ModuleList([Res3d(512), Res3d(512), Up3d(512, 128), Res3d(128), Res3d(128), Up3d(128, 32), Res3d(32), Res3d(32)])
        self.out_layer = nn.Sequential(ChannelNorm(32), nn.SiLU(), nn.Conv3d(32, 1, 3, padding=1))

    def forward(self, x):
        h = self.middle_block(self.input_layer(x).type(self.blocks[0].conv1.weight.dtype))
        for b in self.blocks:
            h = b(h)
        return self.out_layer(h.float())


class SparseRes(nn.Module):
    def __init__(self, a, b, step=None):
        super().__init__()
        self.step, self.norm1, self.norm2 = step, Norm(a, 1e-6, True), Norm(b, 1e-6, False)
        self.conv1, self.conv2 = Conv(a, b, 3), Conv(b, b, 3)
        self.emb_layers = nn.Sequential(nn.SiLU(), nn.Linear(1024, 2 * b))
        self.skip_connection = nn.Linear(a, b) if a != b else nn.Identity()

    def forward(self, x, t, fine, coarse, idx):
        c, s = self.emb_layers(t).chunk(2, 1)
        grid = coarse if self.step == "down" else fine
        if self.step == "down":
            x = torch.zeros(len(coarse.cells), x.shape[1], device=x.device, dtype=x.dtype).index_reduce_(0, idx, x, "mean", include_self=False)
        elif self.step == "up":
            x = x[idx]
        h = self.conv1(F.silu(self.norm1(x)), grid)
        return self.conv2(F.silu(self.norm2(h) * (1 + c) + s), grid) + self.skip_connection(x)


class DetailFlow(nn.Module):                    # what is in those cells
    def __init__(self):
        super().__init__()
        self.t_embedder, self.input_layer, self.out_layer = Time(1024), nn.Linear(8, 128), nn.Linear(128, 8)
        self.input_blocks = nn.ModuleList([SparseRes(128, 128), SparseRes(128, 1024, "down")])
        self.blocks = nn.ModuleList(FlowBlock(1024, 1024, 16) for _ in range(24))
        self.out_blocks = nn.ModuleList([SparseRes(2048, 128, "up"), SparseRes(256, 128)])

    def prepare(self, cells):
        c = cells.long() // 2
        code, idx = torch.unique((c[:, 0] * 64 + c[:, 1]) * 64 + c[:, 2], return_inverse=True)
        low = torch.stack([code // 4096, code // 64 % 64, code % 64], 1)
        self.grids = Grid(cells, 64), Grid(low, 32), idx, place(low, 1024)

    def forward(self, x, t, cond):
        fine, coarse, idx, pos = self.grids
        d = self.blocks[0].mlp.mlp[0].weight.dtype
        h, t, cond, skips = self.input_layer(x).type(d), self.t_embedder(t).type(d), cond.type(d), []
        for b in self.input_blocks:
            h = b(h, t, fine, coarse, idx)
            skips.append(h)
        h = (h + pos.type(d))[None]
        for b in self.blocks:
            h = b(h, t, cond)
        h = h[0]
        for b in self.out_blocks:
            h = b(torch.cat([h, skips.pop()], 1), t, fine, coarse, idx)
        return self.out_layer(F.layer_norm(h.float(), h.shape[-1:]))


class DecoderBlock(nn.Module):
    def __init__(self, dim, heads):
        super().__init__()
        self.norm1, self.norm2 = Norm(dim, 1e-6, False), Norm(dim, 1e-6, False)
        self.attn, self.mlp = Attention(dim, heads), MLP(dim)

    def forward(self, x, win):
        x = x + self.attn(self.norm1(x), windows=win)
        return x + self.mlp(self.norm2(x))


class _Act(nn.Module):
    def __init__(self, c):
        super().__init__()
        self.add_module("0", GroupNorm(32, c))

    def forward(self, x):
        return F.silu(self._modules["0"](x))


class _Out(nn.Module):
    def __init__(self, a, b):
        super().__init__()
        for k, m in (("0", Conv(a, b, 3)), ("1", GroupNorm(32, b)), ("3", Conv(b, b, 3))):
            self.add_module(k, m)

    def forward(self, x, grid):
        m = self._modules
        return m["3"](F.silu(m["1"](m["0"](x, grid))), grid)


class Finer(nn.Module):                         # every cell becomes eight
    def __init__(self, a, b):
        super().__init__()
        self.act_layers, self.out_layers, self.skip_connection = _Act(a), _Out(a, b), Conv(a, b, 1)

    def forward(self, x, grid):
        c = torch.tensor([[i, j, k] for i in (0, 1) for j in (0, 1) for k in (0, 1)], device=x.device, dtype=grid.cells.dtype)
        new = Grid((grid.cells[:, None] * 2 + c[None]).reshape(-1, 3), grid.res * 2)
        h = self.out_layers(self.act_layers(x).repeat_interleave(8, 0), new)
        return h.add_(self.skip_connection(x, grid).repeat_interleave(8, 0)), new


class MeshDecoder(nn.Module):
    def __init__(self):
        super().__init__()
        self.input_layer, self.out_layer = nn.Linear(8, 768), nn.Linear(96, 101)
        self.blocks = nn.ModuleList(DecoderBlock(768, 12) for _ in range(12))
        self.upsample = nn.ModuleList([Finer(768, 192), Finer(192, 96)])

    def forward(self, x, cells):
        """-> (N x 101 numbers for the surface, cells of the 256^3 grid)"""
        h = (self.input_layer(x) + place(cells, 768)).type(self.blocks[0].mlp.mlp[0].weight.dtype)[None]
        win = [windows(cells, 8, 0), windows(cells, 8, 4)]
        for i, b in enumerate(self.blocks):
            h = b(h, win[i % 2])
        h, grid = h[0], Grid(cells, 64)
        for u in self.upsample:
            h, grid = u(h, grid)
        out = torch.empty(len(h), 101, device=h.device)
        for a in range(0, len(h), 1 << 19):
            out[a:a + (1 << 19)] = self.out_layer(h[a:a + (1 << 19)].float())
        return out, grid.cells


class ColourDecoder(nn.Module):
    """The makers' decoder for soft coloured dots, 32 in every cell. The colours of the shape decoder were never taught properly (they follow the direction of the surface), these are the ones the makers paint with, too."""
    def __init__(self):
        super().__init__()
        self.input_layer, self.out_layer = nn.Linear(8, 768), nn.Linear(768, 32 * 14)
        self.blocks = nn.ModuleList(DecoderBlock(768, 12) for _ in range(12))
        self.register_buffer("offset_perturbation", torch.empty(32, 3))

    def forward(self, x, cells):
        """-> places in -0.5..0.5, colours 0-1, how solid 0-1, three sizes, turn (w, x, y, z)"""
        h = (self.input_layer(x) + place(cells, 768)).type(self.blocks[0].mlp.mlp[0].weight.dtype)[None]
        win = [windows(cells, 8, 0), windows(cells, 8, 4)]
        for i, b in enumerate(self.blocks):
            h = b(h, win[i % 2])
        h = self.out_layer(F.layer_norm(h[0].float(), h.shape[-1:]))
        at, colour, size, turn, solid = (v.reshape(len(h), 32, -1) for v in h.split([96, 96, 96, 128, 32], 1))
        at = (cells[:, None].float() + 0.5) / 64 - 0.5 + torch.tanh(at + self.offset_perturbation) / 64 * 0.5 * 1.5
        size = (F.softplus(size + math.log(math.expm1(4e-3))) ** 2 + 9e-4 ** 2).sqrt()
        turn = F.normalize(turn * 0.1 + torch.tensor([1.0, 0, 0, 0], device=h.device), dim=-1)
        return at.flatten(0, 1), (colour * 0.28209479177387814 + 0.5).clamp(0, 1).flatten(0, 1), torch.sigmoid(solid + math.log(0.1 / 0.9)).flatten(), size.flatten(0, 1), turn.flatten(0, 1)


# ---------- the picture reader ----------
class _DinoAttention(nn.Module):
    def __init__(self, d):
        super().__init__()
        self.attention, self.output = nn.ModuleDict({k: nn.Linear(d, d) for k in ("query", "key", "value")}), nn.ModuleDict({"dense": nn.Linear(d, d)})

    def forward(self, x):
        q, k, v = (self.attention[n](x).view(1, x.shape[1], 16, -1) for n in ("query", "key", "value"))
        return self.output["dense"](attend(q, k, v).reshape(x.shape))


class _Scale(nn.Module):
    def __init__(self, d):
        super().__init__()
        self.lambda1 = nn.Parameter(torch.empty(d))


class _DinoLayer(nn.Module):
    def __init__(self, d):
        super().__init__()
        self.norm1, self.norm2, self.attention = Norm(d, 1e-6), Norm(d, 1e-6), _DinoAttention(d)
        self.layer_scale1, self.layer_scale2 = _Scale(d), _Scale(d)
        self.mlp = nn.ModuleDict({"fc1": nn.Linear(d, d * 4), "fc2": nn.Linear(d * 4, d)})

    def forward(self, x):
        x = x + self.attention(self.norm1(x)) * self.layer_scale1.lambda1.type(x.dtype)
        return x + self.mlp["fc2"](F.gelu(self.mlp["fc1"](self.norm2(x)))) * self.layer_scale2.lambda1.type(x.dtype)


class Reader(nn.Module):
    """DINOv2 large with registers, only for pictures of 518 x 518 (what TRELLIS was taught with)."""

    def __init__(self, d=1024):
        super().__init__()
        e = self.embeddings = nn.Module()
        e.cls_token, e.mask_token, e.register_tokens = (nn.Parameter(torch.empty(s)) for s in ((1, 1, d), (1, d), (1, 4, d)))
        e.position_embeddings = nn.Parameter(torch.empty(1, 37 * 37 + 1, d))
        e.patch_embeddings = nn.ModuleDict({"projection": nn.Conv2d(3, d, 14, 14)})
        self.encoder = nn.ModuleDict({"layer": nn.ModuleList(_DinoLayer(d) for _ in range(24))})
        self.layernorm = Norm(d, 1e-6)

    def forward(self, rgb):                     # 1 x 3 x 518 x 518, 0-1 -> 1 x 1374 x 1024
        e, w = self.embeddings, self.embeddings.patch_embeddings["projection"].weight
        m, s = (torch.tensor(v, device=rgb.device).view(1, 3, 1, 1) for v in ((0.485, 0.456, 0.406), (0.229, 0.224, 0.225)))
        x = e.patch_embeddings["projection"](((rgb - m) / s).type(w.dtype)).flatten(2).transpose(1, 2)
        x = torch.cat([e.cls_token.type(x.dtype), x], 1) + e.position_embeddings.type(x.dtype)
        x = torch.cat([x[:, :1], e.register_tokens.type(x.dtype), x[:, 1:]], 1)
        for layer in self.encoder["layer"]:
            x = layer(x)
        return F.layer_norm(x.float(), x.shape[-1:])


def load(cls, file, device, dtype):
    """A net with the maker's file in it. Only matrices are made smaller; norms stay exact, as in the original. Every name must fit."""
    from safetensors import safe_open
    with torch.device("meta"):
        net = cls()
    small = {id(p) for m in net.modules() if isinstance(m, (nn.Linear, nn.Conv3d, nn.Conv2d, _Weight)) for p in m.parameters(recurse=False)}
    if hasattr(net, "input_layer"):             # first and last layer exact, too
        small -= {id(p) for k in ("input_layer", "out_layer", "t_embedder") if hasattr(net, k) for p in getattr(net, k).parameters()}
    want, got = dict(net.state_dict(keep_vars=True)), {}
    with safe_open(file, "pt", device="cpu") as f:
        names = set(f.keys())
        if names != set(want):
            raise RuntimeError("This model file has other parts than expected: %s" % sorted(names ^ set(want))[:6])
        for k in names:
            t, p = f.get_tensor(k), want[k]
            if t.shape != p.shape and t.dim() == 5 and t.shape == (p.shape[4],) + tuple(p.shape[:4]):
                t = t.permute(1, 2, 3, 4, 0)    # spconv keeps "out" in front
            if t.shape != p.shape:
                raise RuntimeError("This model file has another shape than expected: %s %s" % (k, tuple(t.shape)))
            got[k] = t.to(device, dtype if id(p) in small else torch.float32)
    net.load_state_dict(got, strict=True, assign=True)
    return net.eval().requires_grad_(False)
