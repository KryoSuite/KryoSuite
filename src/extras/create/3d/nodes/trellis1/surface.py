"""Turns the numbers of the 256^3 grid into a surface with colours. After FlexiCubes (Copyright (c) 2025 NVIDIA CORPORATION & AFFILIATES, Apache License 2.0,
LICENSE-flexicubes.txt) in the version TRELLIS uses, changed: only the cells near the surface are kept, not the full 256^3 grid (hundreds of MB instead of several GB); no kaolin."""
import torch

from .tables import check_table, dmc_table, num_vd_table

CORNERS = [[0, 0, 0], [1, 0, 0], [0, 1, 0], [1, 1, 0], [0, 0, 1], [1, 0, 1], [0, 1, 1], [1, 1, 1]]
EDGES = [0, 1, 1, 5, 4, 5, 0, 4, 2, 3, 3, 7, 6, 7, 2, 6, 2, 0, 3, 1, 7, 5, 6, 4]


def _key(c, n):
    return (c[..., 0] * n + c[..., 1]) * n + c[..., 2]


def _cells(key, n):
    return torch.stack([key // (n * n), key // n % n, key % n], -1)


def _find(keys, want):
    """Row of each wanted key in the sorted keys, -1 when it isn't there."""
    i = torch.searchsorted(keys, want).clamp(max=len(keys) - 1)
    return torch.where(keys[i] == want, i, torch.full_like(i, -1))


def _cross(s, x):
    """Where the value is 0 between two corners; s: N x 2 x 1, x: N x 2 x C"""
    w = torch.stack([s[:, 1], -s[:, 0]], 1)
    return (x * w).sum(1) / w.sum(1)


@torch.no_grad()
def surface(cells, f, res=256):
    """cells: N x 3, f: N x 101 -> (points in -0.5..0.5, triangles, colours 0-1)"""
    dev, T = f.device, lambda x: torch.tensor(x, dtype=torch.long, device=f.device)
    corners, edges, V, cells = T(CORNERS), T(EDGES), res + 1, cells.long()
    # what neighbouring cells say about a shared corner is averaged
    vkey, inv = torch.unique(_key(cells[:, None] + corners[None], V), return_inverse=True)
    val = torch.cat([f[:, 0:8, None] - 1.0 / res, f[:, 8:32].reshape(-1, 8, 3), f[:, 53:101].reshape(-1, 8, 6)[..., :3]], -1).reshape(-1, 7)
    acc = torch.zeros(len(vkey), 7, device=dev).index_add_(0, inv.reshape(-1), val)
    acc /= torch.bincount(inv.reshape(-1), minlength=len(vkey))[:, None]
    del val, inv
    # an inside corner also reaches into cells nobody described; outside counts as 1
    inside = _cells(vkey[acc[:, 0] < 0], V)
    if not len(inside):
        raise RuntimeError("No object came out of this picture")
    around = (inside[:, None] - corners[None]).reshape(-1, 3)
    around = torch.unique(_key(around[((around >= 0) & (around < res)).all(1)], res))
    own, order = torch.sort(_key(cells, res))
    row = _find(own, around)
    cube, verts = _cells(around, res), _key(_cells(around, res)[:, None] + corners[None], V)
    allv = torch.unique(torch.cat([vkey, verts.reshape(-1)]))
    v = torch.zeros(len(allv), 7, device=dev)
    v[:, 0] = 1
    v[_find(allv, vkey)] = acc
    cube_v = _find(allv, verts.reshape(-1)).reshape(-1, 8)
    occ = v[cube_v.reshape(-1), 0].reshape(-1, 8) < 0
    keep = ~occ.all(1)
    around, cube, cube_v, occ, row = around[keep], cube[keep], cube_v[keep], occ[keep], row[keep]
    w = torch.zeros(len(row), 21, device=dev)
    w[row >= 0] = f[order[row[row >= 0]], 32:53]
    beta, alpha, gamma = torch.tanh(w[:, :12]) * 0.99 + 1, torch.tanh(w[:, 12:20]) * 0.99 + 1, torch.sigmoid(w[:, 20]) * 0.99 + 0.005
    pos = _cells(allv, V).float() / res - 0.5 + (1 - 1e-8) / (res * 2) * torch.tanh(v[:, 1:4])
    sdf, colour = v[:, :1], torch.sigmoid(v[:, 4:])
    # which of the 256 ways the surface runs through a cell; two unclear neighbours are turned round together
    case = (occ * (2 ** torch.arange(8, device=dev))[None]).sum(1)
    rule = T(check_table)[case]
    q = torch.nonzero(rule[:, 0] == 1)[:, 0]
    nb = cube[q] + rule[q, 1:4]
    ok = ((nb >= 0) & (nb < res)).all(1)
    q, nb = q[ok], _find(around, _key(nb[ok], res))
    turn = q[(nb >= 0) & (rule[nb.clamp(min=0), 0] == 1)]
    new = case.clone()
    new[turn] = rule[turn, 4]
    case = new
    # the edges the surface crosses
    e = cube_v[:, edges].reshape(-1, 2)
    big = len(allv)
    ekey, einv, ecount = torch.unique(e[:, 0] * big + e[:, 1], return_inverse=True, return_counts=True)
    ends = torch.stack([ekey // big, ekey % big], 1)
    hit = (sdf[ends[:, 0], 0] < 0) != (sdf[ends[:, 1], 0] < 0)
    # one point per piece of surface in a cell
    num, dmc = T(num_vd_table)[case], T(dmc_table)
    which = torch.arange(4, device=dev)[None] < num[:, None]
    group = dmc[case][which]                                  # points x 7 edges, -1 = none
    cube_of = torch.arange(len(case), device=dev)[:, None].expand(-1, 4)[which]
    used = group >= 0
    point = torch.arange(len(group), device=dev)[:, None].expand(-1, 7)[used]
    slot = (cube_of[:, None] * 12 + group)[used]
    pair, a = ends[einv[slot]], alpha[:, edges].reshape(-1, 2)[slot]
    s, b = sdf[pair, 0] * a, beta.reshape(-1)[slot][:, None]
    both = _cross(s[..., None], torch.cat([pos[pair], colour[pair]], -1))
    total = torch.zeros(len(group), 1, device=dev).index_add_(0, point, b)
    out = torch.zeros(len(group), 6, device=dev).index_add_(0, point, both * b) / total
    at = torch.zeros(len(case) * 12, dtype=torch.long, device=dev)
    at[slot] = point
    # four cells round a crossed edge make a four-sided face
    m = (ecount[einv] == 4) & hit[einv]
    g, o = torch.sort(einv[m], stable=True)
    quad, first = at[m][o].reshape(-1, 4), sdf[ends[g.reshape(-1, 4)[:, 0], 0], 0] > 0
    quad = torch.cat([quad[first][:, [0, 1, 3, 2]], quad[~first][:, [2, 3, 1, 0]]])
    gq = gamma[cube_of[quad]]
    cut = gq[:, 0] * gq[:, 2] > gq[:, 1] * gq[:, 3]
    tri = torch.where(cut[:, None], quad[:, [0, 1, 2, 0, 2, 3]], quad[:, [0, 1, 3, 3, 1, 2]]).reshape(-1, 3)
    return out[:, :3], tri, out[:, 3:]
