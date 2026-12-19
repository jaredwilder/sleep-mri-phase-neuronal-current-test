"""EEG-locked fMRI phase coupling, one run at a time, streamed from OpenNeuro ds005127.

Frozen method (registered on OracleHope question ask_b05da21ce474 before any sleep-run value was read):

  signal   complex fMRI (func-complex). Each volume z_t is divided by the complex mean of the 20
           surrounding volumes (t-10..t+10, t excluded). phase = angle of that ratio (radians);
           magnitude = |z_t| / mean|z_s| - 1.
  voxels   brain = mean magnitude of the run's first 20 volumes > 0.3 x its 98th percentile;
           outside = < 0.05 x that 98th percentile.
  EEG      Fz (else mean of F3, F4) from derivatives/eeg_gac_cbc, FFT band-pass 0.5-2.0 Hz, sampled at
           the R128 volume trigger plus offset k*0.25 s, k = 0..11 (one of them is each slice's
           acquisition time; the slice order is not in the metadata).
  conds    true; circular shifts +-30, 60, 90 s; lag (EEG 4 s before acquisition).
  stages   sleep = AASM N2 or N3 (score 3 or 2, REM flag 0); wake = W (score 6). A volume counts in
           the stage of the 30-s epoch holding its trigger, and only if t-10..t+10 exist in the run.
  stat     per voxel r = Pearson(EEG regressor, signal) over the stage's volumes; per slice the mean
           r^2 over the voxel set; per slice the best of the 12 offsets (same rule for every
           condition); S = voxel-count-weighted mean over slices x 1e4.

Usage:  python phase_eeg_coupling.py RUN_PREFIX OUT.json      (RUN_PREFIX = sub-X/ses-Y/..._acq-Z)
        python phase_eeg_coupling.py --selftest
Reads only public HTTPS (S3 openneuro.org). numpy only.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import re
import struct
import sys
import time
import urllib.request

import numpy as np

S3 = "https://s3.amazonaws.com/openneuro.org/ds005127/"
FS_EEG = 250.0
TR = 3.0
HALF = 10
OFFSETS = [0.25 * k for k in range(12)]
SHIFTS_S = [30, 60, 90, -30, -60, -90]
LAG_S = -4.0
COND_NAMES = ["true"] + [f"shift{s:+d}" for s in SHIFTS_S] + ["lag-4"]
BATCH = 64


def _read_deadline(r, deadline_s: float) -> bytes:
    """Read a whole response, but give up if it trickles past the deadline (a slow S3 connection never times out
    on its own: each small read succeeds). The caller retries on a fresh connection."""
    t0, buf = time.time(), bytearray()
    while True:
        chunk = r.read(1 << 20)
        if not chunk:
            return bytes(buf)
        buf += chunk
        if time.time() - t0 > deadline_s:
            raise TimeoutError("slow connection")


def _get(url: str, rng: tuple[int, int] | None = None) -> bytes:
    req = urllib.request.Request(url)
    if rng:
        req.add_header("Range", f"bytes={rng[0]}-{rng[1]}")
    for attempt in range(12):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                data = _read_deadline(r, 90) if rng else r.read()
            if rng and len(data) != rng[1] - rng[0] + 1:
                raise IOError("short range read")
            return data
        except Exception:
            if attempt == 11:
                raise
            time.sleep(min(5 * (attempt + 1), 30))
    raise RuntimeError("unreachable")


# ---------------- EEG ----------------
def read_vhdr(text: str) -> tuple[list[str], int, str, str]:
    chans = re.findall(r"^Ch\d+=([^,]*),", text, re.M)
    npts = int(re.search(r"^DataPoints=(\d+)", text, re.M).group(1))
    orient = re.search(r"^DataOrientation=(\w+)", text, re.M).group(1)
    fmt = re.search(r"^BinaryFormat=(\w+)", text, re.M).group(1)
    if fmt != "IEEE_FLOAT_32":
        raise ValueError(f"EEG format {fmt}")
    return chans, npts, orient, fmt


def frontal_channel(base: str, vhdr: str, datname: str) -> np.ndarray:
    chans, npts, orient, _ = read_vhdr(vhdr)
    want = ["Fz"] if "Fz" in chans else ["F3", "F4"]
    if not all(w in chans for w in want):
        raise ValueError("no frontal channel")
    out = []
    for w in want:
        i = chans.index(w)
        if orient != "VECTORIZED":
            raise ValueError("multiplexed EEG not supported")
        raw = _get(base + datname, (i * npts * 4, (i + 1) * npts * 4 - 1))
        out.append(np.frombuffer(raw, "<f4").astype(np.float64))
    return np.mean(out, axis=0)


def bandpass(x: np.ndarray, lo: float = 0.5, hi: float = 2.0, fs: float = FS_EEG) -> np.ndarray:
    x = x - x.mean()
    n = len(x)
    f = np.fft.rfftfreq(n, 1 / fs)
    X = np.fft.rfft(x)
    X[(f < lo) | (f > hi)] = 0
    return np.fft.irfft(X, n)


def triggers(vmrk: str) -> np.ndarray:
    pos = [int(m.group(1)) - 1 for m in re.finditer(r"^Mk\d+=Response,R128,(\d+),", vmrk, re.M)]
    return np.array(pos, dtype=np.int64)


def stages_per_volume(score_txt: str, trig: np.ndarray) -> np.ndarray:
    """0 = other, 1 = sleep (N2/N3), 2 = wake. Epoch i covers EEG samples [i*7500, (i+1)*7500)."""
    rows = [l.split() for l in score_txt.strip().splitlines()[1:] if l.strip()]
    code = []
    for r in rows:
        s, rem = int(r[1]), int(r[2])
        code.append(1 if (s in (2, 3) and rem == 0) else 2 if (s == 6 and rem == 0) else 0)
    code = np.array(code, dtype=np.int8)
    ep = trig // int(30 * FS_EEG)
    out = np.zeros(len(trig), dtype=np.int8)
    ok = ep < len(code)
    out[ok] = code[ep[ok]]
    return out


def regressors(eeg_bp: np.ndarray, trig: np.ndarray) -> np.ndarray:
    """(n_vol, n_cond, n_offset)."""
    n = len(eeg_bp)
    R = np.zeros((len(trig), len(COND_NAMES), len(OFFSETS)))
    for ci, cname in enumerate(COND_NAMES):
        if cname == "true":
            sh = 0.0
        elif cname.startswith("shift"):
            sh = float(cname[5:])
        else:
            sh = LAG_S
        for ki, off in enumerate(OFFSETS):
            idx = np.rint(trig + (off + sh) * FS_EEG).astype(np.int64) % n
            R[:, ci, ki] = eeg_bp[idx]
    return R


# ---------------- NIfTI stream ----------------
class RangeReader:
    """File-like, in-order reader that fetches CHUNK-byte ranges with WORKERS parallel HTTP requests.
    One S3 stream was measured at 2 MB/s while four ranges on the same file gave 21 MB/s (2026-12-19)."""
    CHUNK = 16_000_000
    WORKERS = 4

    def __init__(self, url: str):
        import concurrent.futures as cf
        req = urllib.request.Request(url, method="HEAD")
        self.size = int(urllib.request.urlopen(req, timeout=120).headers["Content-Length"])
        self.url = url
        self.ex = cf.ThreadPoolExecutor(self.WORKERS)
        self.starts = list(range(0, self.size, self.CHUNK))
        self.next_submit = 0
        self.pending = []
        self.buf = b""
        self.pos = 0
        for _ in range(self.WORKERS):
            self._submit()

    def _submit(self):
        if self.next_submit < len(self.starts):
            a = self.starts[self.next_submit]
            b = min(a + self.CHUNK, self.size) - 1
            self.pending.append(self.ex.submit(_get, self.url, (a, b)))
            self.next_submit += 1

    def read(self, n: int = -1) -> bytes:
        while (n < 0 or len(self.buf) - self.pos < n) and self.pending:
            chunk = self.pending.pop(0).result()
            self._submit()
            self.buf = self.buf[self.pos:] + chunk
            self.pos = 0
        if n < 0:
            n = len(self.buf) - self.pos
        out = self.buf[self.pos:self.pos + n]
        self.pos += len(out)
        return out


class NiftiStream:
    def __init__(self, url: str):
        self.resp = RangeReader(url)
        self.gz = gzip.GzipFile(fileobj=self.resp)
        hdr = self._read(348)
        endian = "<" if struct.unpack("<i", hdr[:4])[0] == 348 else ">"
        dim = struct.unpack(endian + "8h", hdr[40:56])
        self.dtype_code = struct.unpack(endian + "h", hdr[70:72])[0]
        vox_offset = int(struct.unpack(endian + "f", hdr[108:112])[0])
        self.shape = dim[1:4]
        self.nvol = dim[4]
        dt = {32: "c8", 1792: "c16", 16: "f4"}[self.dtype_code]
        self.np_dtype = np.dtype(endian + dt)
        self._read(vox_offset - 348)
        self.vsize = int(np.prod(self.shape)) * self.np_dtype.itemsize

    def _read(self, n: int) -> bytes:
        buf = bytearray()
        while len(buf) < n:
            chunk = self.gz.read(n - len(buf))
            if not chunk:
                raise EOFError("truncated NIfTI")
            buf += chunk
        return bytes(buf)

    def volumes(self):
        for _ in range(self.nvol):
            v = np.frombuffer(self._read(self.vsize), self.np_dtype)
            yield v.reshape(self.shape[::-1]).astype(np.complex64)  # (z, y, x)


# ---------------- accumulation ----------------
class Acc:
    def __init__(self, nvox: int, nreg: int):
        self.n = 0
        self.sy = np.zeros(nvox)
        self.syy = np.zeros(nvox)
        self.sey = np.zeros((nvox, nreg))
        self.se = np.zeros(nreg)
        self.see = np.zeros(nreg)

    def add(self, Y: np.ndarray, E: np.ndarray) -> None:  # Y (b, nvox), E (b, nreg)
        self.n += Y.shape[0]
        self.sy += Y.sum(0)
        self.syy += (Y * Y).sum(0)
        self.sey += Y.T @ E
        self.se += E.sum(0)
        self.see += (E * E).sum(0)

    def r2(self) -> np.ndarray:
        n = self.n
        cov = self.sey - np.outer(self.sy, self.se) / n
        vy = self.syy - self.sy ** 2 / n
        ve = self.see - self.se ** 2 / n
        with np.errstate(invalid="ignore", divide="ignore"):
            r = cov / np.sqrt(np.outer(vy, ve))
        return np.nan_to_num(r ** 2)


def slice_stat(r2: np.ndarray, slice_of: np.ndarray, nz: int) -> dict:
    """r2 (nvox, n_cond*n_off) -> S per condition (x1e4) and the best offset per slice for 'true'."""
    nc, no = len(COND_NAMES), len(OFFSETS)
    r2 = r2.reshape(-1, nc, no)
    S = np.zeros(nc)
    wsum = 0
    best_true = []
    for z in range(nz):
        m = slice_of == z
        cnt = int(m.sum())
        if cnt == 0:
            best_true.append(None)
            continue
        mean_r2 = r2[m].mean(0)  # (nc, no)
        S += cnt * mean_r2.max(1)
        wsum += cnt
        best_true.append(int(mean_r2[0].argmax()))
    S = S / max(wsum, 1) * 1e4
    return {"S": dict(zip(COND_NAMES, S.round(6).tolist())), "nvox": wsum, "best_offset_true": best_true}


def analyse(vol_iter, nvol: int, shape_zyx, R: np.ndarray, stage: np.ndarray) -> dict:
    nz = shape_zyx[0]
    nreg = R.shape[1] * R.shape[2]
    Rf = R.reshape(len(R), nreg)
    ring: list[np.ndarray] = []
    first = []
    accs = None
    pend = {k: ([], []) for k in ("sleep", "wake")}
    t_center = 0
    valid = {"sleep": 0, "wake": 0}

    def flush(key):
        Ys, Es = pend[key]
        if not Ys:
            return
        Y = np.stack(Ys)
        E = np.stack(Es)
        nb, no = len(brain_idx), len(out_idx)
        accs[key]["brain_phase"].add(Y[:, :nb], E)
        accs[key]["brain_mag"].add(Y[:, nb:2 * nb], E)
        accs[key]["out_phase"].add(Y[:, 2 * nb:], E)
        pend[key] = ([], [])

    for t, v in enumerate(vol_iter):
        flat = v.reshape(-1)
        if t < 20:
            first.append(np.abs(flat))
            if t == 19:
                mm = np.mean(first, 0)
                p98 = np.percentile(mm, 98)
                brain_idx = np.where(mm > 0.3 * p98)[0]
                out_idx = np.where(mm < 0.05 * p98)[0]
                first = None
                accs = {k: {"brain_phase": Acc(len(brain_idx), nreg), "brain_mag": Acc(len(brain_idx), nreg),
                            "out_phase": Acc(len(out_idx), nreg)} for k in ("sleep", "wake")}
                sel = np.concatenate([brain_idx, out_idx])
                nb = len(brain_idx)
                ring = [r[sel].astype(np.complex128) for r in ring]
                csum = np.sum(ring, 0) if ring else np.zeros(len(sel), np.complex128)
                asum = np.sum(np.abs(ring), 0) if ring else np.zeros(len(sel))
        if accs is None:
            ring.append(flat)
            continue
        # running sums over the 21-volume window (identical to the mean of the 20 neighbours)
        new = flat[sel].astype(np.complex128)
        ring.append(new)
        csum += new
        asum += np.abs(new)
        if len(ring) > 2 * HALF + 1:
            old = ring.pop(0)
            csum -= old
            asum -= np.abs(old)
        if t % 500 == 0:  # refresh the sums exactly, so rounding cannot drift over a night
            csum = np.sum(ring, 0)
            asum = np.sum(np.abs(ring), 0)
        if len(ring) == 2 * HALF + 1:
            tc = t - HALF
            st = stage[tc] if tc < len(stage) else 0
            if st in (1, 2) and tc < len(Rf):
                key = "sleep" if st == 1 else "wake"
                zc = ring[HALF]
                ref = (csum - zc) / (2 * HALF)
                magref = (asum - np.abs(zc)) / (2 * HALF)
                with np.errstate(invalid="ignore", divide="ignore"):
                    ph = np.angle(zc * np.conj(ref))
                    mg = np.abs(zc) / magref - 1.0
                y = np.concatenate([ph[:nb], np.nan_to_num(mg[:nb]), ph[nb:]])
                pend[key][0].append(y.astype(np.float64))
                pend[key][1].append(Rf[tc])
                valid[key] += 1
                if len(pend[key][0]) >= BATCH:
                    flush(key)
    for k in ("sleep", "wake"):
        flush(k)
    zyx = np.indices(shape_zyx).reshape(3, -1)
    res = {"valid_volumes": valid}
    for k in ("sleep", "wake"):
        res[k] = {}
        for name, acc in accs[k].items():
            idx = out_idx if name == "out_phase" else brain_idx
            if acc.n < 30:
                res[k][name] = None
                continue
            res[k][name] = slice_stat(acc.r2(), zyx[0][idx], nz)
    return res


def run(prefix: str, out_path: str) -> dict:
    sub, ses = prefix.split("/")[:2]
    stem = prefix.split("/")[-1]
    eeg_base = f"{S3}derivatives/eeg_gac_cbc/{sub}/{ses}/"
    vhdr = _get(eeg_base + stem + "_eeg.vhdr").decode("utf-8", "replace")
    vmrk = _get(eeg_base + stem + "_eeg.vmrk").decode("utf-8", "replace")
    datname = stem + "_eeg.dat"
    eeg = frontal_channel(eeg_base, vhdr, datname)
    trig = triggers(vmrk)
    score_stem = stem.replace("_bold", "")
    score = _get(f"{S3}derivatives/sleep_scoring_mr/{sub}/{ses}/{score_stem}.txt").decode()
    ns = NiftiStream(f"{S3}{sub}/{ses}/func-complex/{stem}_bold.nii.gz")
    out = {"run": prefix, "nvol": ns.nvol, "shape_xyz": list(ns.shape), "n_triggers": int(len(trig)),
           "eeg_points": int(len(eeg)), "score_epochs": len(score.strip().splitlines()) - 1,
           "conds": COND_NAMES, "offsets_s": OFFSETS}
    if abs(len(trig) - ns.nvol) > 2:
        out["dropped"] = f"trigger count {len(trig)} vs volumes {ns.nvol}"
        json.dump(out, open(out_path, "w"), indent=1)
        return out
    trig = trig[: ns.nvol]
    stage = stages_per_volume(score, trig)
    R = regressors(bandpass(eeg), trig)
    out.update(analyse(ns.volumes(), ns.nvol, tuple(ns.shape[::-1]), R, stage))
    out["method_sha256"] = hashlib.sha256(open(__file__, "rb").read()).hexdigest()
    json.dump(out, open(out_path, "w"), indent=1)
    return out


def selftest() -> None:
    """Planted truth: phase in one slice follows the EEG at offset k=4; must be found, nulls must not."""
    rng = np.random.default_rng(1)
    nz, ny, nx, nv = 4, 8, 8, 400
    n_eeg = int(nv * TR * FS_EEG) + 1000
    eeg = bandpass(rng.standard_normal(n_eeg))
    eeg /= eeg.std()
    trig = (np.arange(nv) * TR * FS_EEG + 100).astype(np.int64)
    R = regressors(eeg, trig)
    stage = np.ones(nv, dtype=np.int8)
    base = np.zeros((nz, ny, nx), np.complex64)
    base[:, 2:6, 2:6] = 100.0
    base[:, 0:2, :] = 1.0
    vols = []
    for t in range(nv):
        noise = (rng.standard_normal(base.shape) + 1j * rng.standard_normal(base.shape)) * 2.0
        ph = np.zeros(base.shape)
        ph[2] = 0.05 * R[t, 0, 4]
        vols.append(((base * np.exp(1j * ph)) + noise).astype(np.complex64))
    res = analyse(iter(vols), nv, (nz, ny, nx), R, stage)
    bp = res["sleep"]["brain_phase"]
    S = bp["S"]
    null = np.mean([S[c] for c in COND_NAMES if c.startswith("shift")])
    assert S["true"] > 5 * null, (S, null)
    assert bp["best_offset_true"][2] == 4, bp["best_offset_true"]
    bm = res["sleep"]["brain_mag"]["S"]
    assert bm["true"] < 3 * np.mean([bm[c] for c in COND_NAMES if c.startswith("shift")]), bm
    # null run: no planted signal -> true within the shift spread
    vols0 = [(base + (rng.standard_normal(base.shape) + 1j * rng.standard_normal(base.shape)) * 2.0).astype(np.complex64)
             for _ in range(nv)]
    S0 = analyse(iter(vols0), nv, (nz, ny, nx), R, stage)["sleep"]["brain_phase"]["S"]
    sh0 = [S0[c] for c in COND_NAMES if c.startswith("shift")]
    assert S0["true"] < max(sh0) * 1.5, (S0, sh0)
    print("SELFTEST PASS", round(S["true"], 2), round(null, 2), "null-run", round(S0["true"], 2), [round(x, 2) for x in sh0])


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]:
        selftest()
    else:
        run(sys.argv[1], sys.argv[2])
