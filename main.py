# Exact 0/1 knapsack batch solver, built for speed.
# Reads the only file in /input, writes answers to /output/<id>.out.
# Method per case, cheapest first: all-fit sum, packed-field (SWAR)
# big-int DP over capacities, packed DP over values, meet in the middle.
# Every answer is the exact optimum; speed comes from C-level bulk work.
import os

_masks = {}


def _rep(lanes, b):
    key = (lanes, b)
    r = _masks.get(key)
    if r is None:
        rep = ((1 << (b * lanes)) - 1) // ((1 << b) - 1)
        r = (rep, rep << (b - 1), (1 << (b * lanes)) - 1)
        _masks[key] = r
    return r


def _dp_cap(pairs, cap, total_v):
    # dp lane c = best value within capacity c, lanes packed in one int.
    b = total_v.bit_length() + 1
    lanes = cap + 1
    rep, guard, full = _rep(lanes, b)
    dp = 0
    for w, v in pairs:
        cand = ((dp + v * rep) << (w * b)) & full
        t = ((dp | guard) - cand) & guard
        m = t - (t >> (b - 1))
        dp = (dp & m) | (cand & ~m)
    return (dp >> (cap * b)) & ((1 << (b - 1)) - 1)


def _dp_val(pairs, cap, total_v, total_w):
    # dp lane x = least weight achieving value x (capped lanes stay big).
    inf = cap + 1
    b = (inf + total_w).bit_length() + 1
    lanes = total_v + 1
    rep, guard, full = _rep(lanes, b)
    dp = inf * (rep - 1)
    low = {}
    for w, v in pairs:
        cand = ((dp + w * rep) << (v * b)) & full
        fill = low.get(v)
        if fill is None:
            fill = inf * (rep & ((1 << (v * b)) - 1))
            low[v] = fill
        cand |= fill
        t = ((cand | guard) - dp) & guard
        m = t - (t >> (b - 1))
        dp = (dp & m) | (cand & ~m)
    t = (((cap * rep) | guard) - dp) & guard
    return (t.bit_length() - b) // b


def _mitm(pairs, cap):
    from bisect import bisect_right

    half = len(pairs) // 2
    shift = 36
    left = [0]
    for w, v in pairs[:half]:
        d = (w << shift) + v
        left += [e + d for e in left if (e >> shift) + w <= cap]
    right = [0]
    for w, v in pairs[half:]:
        d = (w << shift) + v
        right += [e + d for e in right if (e >> shift) + w <= cap]
    right.sort()
    ws = []
    best = []
    top = -1
    mask = (1 << shift) - 1
    for e in right:
        v = e & mask
        if v > top:
            top = v
            ws.append(e >> shift)
            best.append(v)
    ans = 0
    for e in left:
        i = bisect_right(ws, cap - (e >> shift)) - 1
        cand = (e & mask) + best[i]
        if cand > ans:
            ans = cand
    return ans


def _frontier(pairs, cap):
    # Pareto frontier of (weight, value); exact fallback for odd shapes.
    front = [(0, 0)]
    for w, v in pairs:
        shifted = [(fw + w, fv + v) for fw, fv in front if fw + w <= cap]
        merged = []
        i = j = 0
        top = -1
        while i < len(front) or j < len(shifted):
            if j == len(shifted) or (i < len(front) and front[i][0] <= shifted[j][0]):
                item = front[i]
                i += 1
            else:
                item = shifted[j]
                j += 1
            if item[1] > top:
                top = item[1]
                merged.append(item)
        front = merged
    return front[-1][1]


def _prune_by_weight(pairs, cap):
    # At most cap//w items of weight w can ever be taken: keep the best.
    groups = [[] for _ in range(cap + 1)]
    for w, v in pairs:
        groups[w].append(v)
    out = []
    for w, vs in enumerate(groups):
        if not vs:
            continue
        k = cap // w
        if len(vs) > k:
            vs.sort(reverse=True)
            vs = vs[:k]
        out += [(w, v) for v in vs]
    return out


def _solve_case(seg, n, cap):
    if n == 0 or cap == 0:
        return 0
    weights = seg[0::2]
    values = seg[1::2]
    if sum(weights) <= cap:
        return sum(values)
    pairs = [(w, v) for w, v in zip(weights, values) if w <= cap and v > 0]
    if not pairs:
        return 0
    total_w = 0
    total_v = 0
    for w, v in pairs:
        total_w += w
        total_v += v
    if total_w <= cap:
        return total_v
    m = len(pairs)
    if m > 400 and cap <= 100000:
        pairs = _prune_by_weight(pairs, cap)
        m = len(pairs)
        total_v = sum(v for _, v in pairs)
    # Rough packed-DP byte-work vs meet-in-the-middle element work.
    cap_work = m * cap * (total_v.bit_length() + 1)
    val_work = m * total_v * ((cap + total_w).bit_length() + 1)
    mitm_work = (1 << ((m + 1) // 2)) * 400 if m <= 34 else None
    if mitm_work is not None and mitm_work <= cap_work and mitm_work <= val_work:
        return _mitm(pairs, cap)
    if cap > 4000000 and total_v > 4000000:
        return _frontier(pairs, cap)
    if cap_work <= val_work:
        return _dp_cap(pairs, cap, total_v)
    return _dp_val(pairs, cap, total_v, total_w)


def main():
    in_dir = os.environ.get("INPUT_DIR", "/input")
    out_dir = os.environ.get("OUTPUT_DIR", "/output")
    name = os.listdir(in_dir)[0]
    with open(os.path.join(in_dir, name), "rb") as f:
        nums = list(map(int, f.read().split()))
    out = []
    i = 1
    for _ in range(nums[0]):
        n = nums[i]
        cap = nums[i + 1]
        i += 2
        out.append(str(_solve_case(nums[i:i + 2 * n], n, cap)))
        i += 2 * n
    stem = name[:-3] if name.endswith(".in") else name
    with open(os.path.join(out_dir, stem + ".out"), "w") as f:
        f.write("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
