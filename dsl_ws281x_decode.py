#!/usr/bin/env python3
"""
dsl_ws281x_decode.py - Decode WS281x-style one-wire LED data straight from a DSView .dsl capture.

Works with DSLogic captures at any sample rate. No DSView or sigrok needed.

Usage:
  python3 dsl_ws281x_decode.py capture.dsl                  # summary + per-frame pixel dump
  python3 dsl_ws281x_decode.py capture.dsl --order BGR      # label channels in wire order
  python3 dsl_ws281x_decode.py capture.dsl --csv out.csv    # frame,pixel,b0,b1,b2 (+ named channels)
  python3 dsl_ws281x_decode.py capture.dsl --probe 1 --bits 32 --timing

Notes:
  * Bit = width of HIGH pulse. HIGH > --thresh ns (default 560) -> 1, else 0. MSB first.
  * Pixels are cut every --bits bits from the start of a frame, which is how the LED ICs
    see it. Inter-byte/inter-pixel LOW gaps shorter than --reset are ignored, like the chips do.
  * A LOW longer than --reset us (default 50) ends a frame.
  * Glitches shorter than --glitch ns (default 100) are removed before decoding.
"""
import argparse, collections, csv, io, re, sys, zipfile
import numpy as np


def load_dsl(path, probe):
    z = zipfile.ZipFile(path)
    hdr = z.read("header").decode(errors="replace")
    m = re.search(r"samplerate\s*=\s*([\d.]+)\s*([kMG]?)Hz", hdr)
    if not m:
        sys.exit("samplerate not found in header")
    sr = float(m.group(1)) * {"": 1, "k": 1e3, "M": 1e6, "G": 1e9}[m.group(2)]
    names = sorted((n for n in z.namelist() if n.startswith(f"L-{probe}/")),
                   key=lambda n: int(n.split("/")[-1]))
    if not names:
        sys.exit(f"no data for probe {probe} (found: {sorted(set(n.split('/')[0] for n in z.namelist()))})")
    raw = b"".join(z.read(n) for n in names)
    total = re.search(r"total samples\s*=\s*(\d+)", hdr)
    bits = np.unpackbits(np.frombuffer(raw, dtype=np.uint8), bitorder="little").astype(np.int8)
    if total:
        bits = bits[: int(total.group(1))]
    return bits, sr


def to_runs(bits, min_len):
    e = np.flatnonzero(np.diff(bits)) + 1
    lv = bits[np.r_[0, e]]
    rl = np.diff(np.r_[0, e, len(bits)])
    while min_len > 1:
        small = np.flatnonzero(rl < min_len)
        small = small[(small > 0) & (small < len(rl) - 1)]
        if not len(small):
            break
        lv = lv.copy()
        lv[small] = lv[small - 1]
        keep = np.r_[True, lv[1:] != lv[:-1]]
        grp = np.cumsum(keep) - 1
        rl = np.bincount(grp, weights=rl).astype(np.int64)
        lv = lv[keep]
    return lv, rl


def decode(lv, rl, ns, thresh, reset_ns, max_high_ns=5000):
    t = np.r_[0, np.cumsum(rl)][:-1] * ns
    frames, cur, start = [], [], None
    stats = collections.defaultdict(list)
    for j in range(len(lv)):
        if lv[j] != 1:
            continue
        H = rl[j] * ns
        L = rl[j + 1] * ns if j + 1 < len(lv) else float("inf")
        if H > max_high_ns:          # idle-high / not data
            continue
        if start is None:
            start = t[j]
        bit = 1 if H > thresh else 0
        cur.append(bit)
        stats[f"T{bit}H"].append(H)
        if L < 1300:
            stats[f"T{bit}L"].append(L)
        elif L < reset_ns:
            stats["gap"].append(L)
        if L >= reset_ns:
            frames.append((start, t[j] + H, cur))
            cur, start = [], None
    if cur:
        frames.append((start, t[-1], cur))
    return frames, stats


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dsl")
    ap.add_argument("--probe", type=int, default=0)
    ap.add_argument("--bits", type=int, default=24, help="bits per pixel (24 RGB, 32 RGBW)")
    ap.add_argument("--order", default="", help="wire order of channels, e.g. GRB, BGR, RGBW")
    ap.add_argument("--thresh", type=float, default=560, help="HIGH width (ns) splitting 0/1")
    ap.add_argument("--reset", type=float, default=50, help="LOW (us) that ends a frame")
    ap.add_argument("--glitch", type=float, default=100, help="drop pulses shorter than this (ns)")
    ap.add_argument("--csv")
    ap.add_argument("--timing", action="store_true", help="print timing statistics")
    ap.add_argument("--quiet", action="store_true", help="no per-pixel dump")
    a = ap.parse_args()

    bits, sr = load_dsl(a.dsl, a.probe)
    ns = 1e9 / sr
    lv, rl = to_runs(bits, max(1, int(round(a.glitch / ns))))
    frames, st = decode(lv, rl, ns, a.thresh, a.reset * 1000)
    nbytes = a.bits // 8
    order = a.order.upper() if a.order and len(a.order) == nbytes else ""

    print(f"# {a.dsl}\n# {sr/1e6:g} MHz, {len(bits)} samples ({len(bits)*ns/1e6:.2f} ms), "
          f"{len(frames)} frame(s)")
    if a.timing:
        for k in ("T0H", "T0L", "T1H", "T1L", "gap"):
            v = np.array(st.get(k, []))
            if len(v):
                print(f"#  {k:4s} median {np.median(v):7.0f} ns  p5-p95 {np.percentile(v,5):.0f}-{np.percentile(v,95):.0f}  n={len(v)}")

    w = None
    if a.csv:
        fh = open(a.csv, "w", newline="")
        w = csv.writer(fh)
        w.writerow(["frame", "start_ms", "pixel"] + [f"b{i}" for i in range(nbytes)] + list(order))

    for fi, (s, e, fb) in enumerate(frames):
        npx, extra = divmod(len(fb), a.bits)
        px = []
        for p in range(npx):
            chunk = fb[p * a.bits:(p + 1) * a.bits]
            px.append([int("".join(map(str, chunk[k*8:(k+1)*8])), 2) for k in range(nbytes)])
        print(f"\nframe {fi}: {s/1e6:.3f}-{e/1e6:.3f} ms ({(e-s)/1e6:.3f} ms), {len(fb)} bits = "
              f"{npx} px" + (f" + {extra} leftover bits" if extra else ""))
        if order:
            print("  wire order:", order)
        if not a.quiet:
            line = []
            for p, v in enumerate(px):
                line.append("".join(f"{x:02X}" for x in v))
                if len(line) == 16:
                    print(f"  {p-15:4d}: " + " ".join(line)); line = []
            if line:
                print(f"  {npx-len(line):4d}: " + " ".join(line))
        if w:
            for p, v in enumerate(px):
                w.writerow([fi, f"{s/1e6:.4f}", p] + v + (v if order else []))
    if w:
        fh.close()
        print(f"\n# wrote {a.csv}")


if __name__ == "__main__":
    main()
