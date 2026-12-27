#!/usr/bin/env python3
"""box_check.py: is a freshly rented GPU box worth keeping? About 5 minutes, before anything is installed. Writes only to a temp file on the box.

  python3 -I box_check.py --host root@203.0.113.7 --port 22 [--need-disk 250] [--need-vram 90]
Checks: the card (name, memory), a real CUDA write and read of most of its memory, the utilization counter while nothing runs, CPU cores the
container may use, free disk, and the four roads data takes: PyPI, Hugging Face, one ssh stream and 8 ssh streams from here.
Last line: KEEP, KEEP WITH A DETOUR (a slow road has a way round, printed) or REPLACE. Exit 0, 0, 2.
"""
import argparse, os, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

MB = 1_000_000
REMOTE = r"""
IFS=, read -r name total used util power <<< "$(nvidia-smi --query-gpu=name,memory.total,memory.used,utilization.gpu,power.draw --format=csv,noheader,nounits | head -1)"
echo "GPU|$name|$total|$used|$util|$power|$(nvidia-smi --query-compute-apps=pid --format=csv,noheader | grep -c .)"
echo "DISK|$(df --output=avail -BG / | tail -1 | tr -dc 0-9)"
q=$(cut -d' ' -f1 /sys/fs/cgroup/cpu.max 2>/dev/null); p=$(cut -d' ' -f2 /sys/fs/cgroup/cpu.max 2>/dev/null)
case "$q" in ''|max) echo "CPU|$(nproc)";; *) echo "CPU|$((q / p))";; esac
if [ "${used// /}" -ge 1000 ]; then echo 'CUDA|0|not tried, the card is in use'; else python3 - <<'P'
import ctypes
try:
    c = ctypes.CDLL("libcuda.so.1"); r = [c.cuInit(0)]
    d, x, p, v, tot = ctypes.c_int(), ctypes.c_void_p(), ctypes.c_uint64(), ctypes.c_uint32(), ctypes.c_size_t()
    r.append(c.cuDeviceGet(ctypes.byref(d), 0)); r.append(c.cuDeviceTotalMem_v2(ctypes.byref(tot), d)); r.append(c.cuCtxCreate_v2(ctypes.byref(x), 0, d))
    n = int(tot.value * 0.8) >> 30 << 30
    r.append(c.cuMemAlloc_v2(ctypes.byref(p), ctypes.c_size_t(n))); r.append(c.cuMemsetD32_v2(p, 7, ctypes.c_size_t(n // 4))); c.cuCtxSynchronize()
    r.append(c.cuMemcpyDtoH_v2(ctypes.byref(v), ctypes.c_uint64(p.value + n - 4), 4))
    print(f"CUDA|{n >> 30}|{'ok' if not any(r) and v.value == 7 else 'failed ' + str(r)}")
except OSError as e:
    print(f"CUDA|0|failed {e}")
P
fi
u=$(curl -s -m 20 https://pypi.org/simple/torch/ | grep -o 'https://files[^"#]*cp312-manylinux[^"#]*x86_64.whl' | tail -1)
echo "PYPI|$(curl -sL -o /dev/null -m 12 -w '%{speed_download}' "$u")"
echo "HF|$(curl -sL -o /dev/null -m 12 -w '%{speed_download}' https://huggingface.co/openai-community/gpt2/resolve/main/model.safetensors)"
"""


def ssh(a, cmd, data=None, timeout=180):
    return subprocess.run(["ssh", "-p", str(a.port), "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", "-o", "LogLevel=ERROR", "-o",
                           "StrictHostKeyChecking=accept-new", a.host, cmd], input=data, capture_output=True, timeout=timeout)


def upload(a, streams, mb):
    """MB/s from here to the box with this many ssh streams at once (the connection time is left out by timing the bytes on the box)."""
    blob = os.urandom(mb * MB // streams)
    def one(_):
        r = ssh(a, "read -r -N 1 x; s=$(date +%s%N); cat > /dev/null; echo $(( ($(date +%s%N) - s) / 1000000 ))", b"x" + blob)
        return int(r.stdout.split()[-1]) / 1000 if r.returncode == 0 and r.stdout.split() else None
    with ThreadPoolExecutor(streams) as ex:
        t = list(ex.map(one, range(streams)))
    return None if None in t else mb / max(max(t), 0.001)


def verdict(f, need_vram, need_disk):
    """(rows, final word) from the measured facts: rows are (what, measured, PASS | SLOW | FAIL, what to do)."""
    rows = [("GPU memory", f"{f['vram']:.0f} GB, {f['name']}", "PASS" if f["vram"] >= need_vram else "FAIL", "" if f["vram"] >= need_vram else "rent a larger card"),
            ("CUDA write and read", f"{f['cuda_gb']} GB, {f['cuda']}", "PASS" if f["cuda"] == "ok" else "FAIL", "" if f["cuda"] == "ok" else "the card or its driver is broken"),
            ("Card free", f"{f['used']:.0f} MiB used, {f['procs']} processes", "PASS" if f["used"] < 1000 else "FAIL", "" if f["used"] < 1000 else "someone else is on this card")]
    lies = f["used"] < 1000 and not f["procs"] and f["util"] > 20
    rows.append(("Counter while idle", f"{f['util']:.0f}% at {f['power']:.0f} W", "SLOW" if lies else "PASS",
                 f"the counter is stuck: set idle_watts to {int(f['power'] * 1.15)} in the profile and trust power" if lies else ""))
    rows.append(("Free disk", f"{f['disk']} GB", "PASS" if f["disk"] >= need_disk else "FAIL", "" if f["disk"] >= need_disk else "rent again with a larger disk"))
    rows.append(("CPU cores", str(f["cpu"]), "PASS" if f["cpu"] >= 8 else "SLOW", "" if f["cpu"] >= 8 else "few loader workers"))
    for what, key, floor, way in (("PyPI", "pypi", 5, "download the wheels here and copy them over (pip download, uv --find-links)"),
                                  ("Hugging Face", "hf", 10, "copy the model folders from here"),
                                  ("One ssh stream", "one", 10, "send big files in parts over 16 streams"),
                                  ("8 ssh streams", "eight", 15, "nothing: this link is slow both ways")):
        v = f[key]
        rows.append((what, "no answer" if v is None else f"{v:.1f} MB/s", "PASS" if v is not None and v >= floor else "SLOW", "" if v is not None and v >= floor else way))
    slow = {r[0] for r in rows if r[2] == "SLOW"}
    if any(r[2] == "FAIL" for r in rows) or {"PyPI", "Hugging Face", "8 ssh streams"} <= slow:
        return rows, "REPLACE"
    return rows, "KEEP WITH A DETOUR" if slow else "KEEP"


def selftest():
    ok = {"name": "card", "vram": 96, "cuda": "ok", "cuda_gb": 76, "used": 1, "procs": 0, "util": 0, "power": 30, "disk": 300, "cpu": 24, "pypi": 80, "hf": 90, "one": 40, "eight": 90}
    cases = [(ok, "KEEP"), ({**ok, "pypi": 0.3, "one": 5, "util": 100, "power": 99}, "KEEP WITH A DETOUR"), ({**ok, "cuda": "failed"}, "REPLACE"),
             ({**ok, "used": 40000}, "REPLACE"), ({**ok, "pypi": 0.3, "hf": 1, "eight": 4}, "REPLACE"), ({**ok, "disk": 60}, "REPLACE")]
    bad = [i for i, (f, w) in enumerate(cases) if verdict(f, 90, 250)[1] != w]
    print(f"selftest {len(cases) - len(bad)} of {len(cases)} PASS" + (f"; FAILED {bad}" if bad else ""))
    return 1 if bad else 0


def main():
    if "--selftest" in sys.argv:
        return selftest()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", required=True)
    ap.add_argument("--port", type=int, default=22)
    ap.add_argument("--need-disk", type=int, default=100)
    ap.add_argument("--need-vram", type=int, default=20)
    a = ap.parse_args()
    t0 = time.time()
    r = ssh(a, "bash -s", REMOTE.encode())
    got = {ln.split("|")[0]: ln.split("|")[1:] for ln in r.stdout.decode().split("\n") if "|" in ln}
    if "GPU" not in got:
        print(f"REPLACE: no answer or no GPU ({r.stderr.decode().strip()[-200:]})")
        return 2
    g = got["GPU"]
    num = lambda x: float(re.sub(r"[^\d.]", "", x) or 0)  # noqa: E731
    f = {"name": g[0], "vram": num(g[1]) / 1024, "used": num(g[2]), "util": num(g[3]), "power": num(g[4]), "procs": int(g[5]), "disk": int(got["DISK"][0]),
         "cpu": int(got["CPU"][0]), "cuda_gb": got["CUDA"][0], "cuda": got["CUDA"][1], "pypi": num(got["PYPI"][0]) / MB, "hf": num(got["HF"][0]) / MB,
         "one": upload(a, 1, 40), "eight": upload(a, 8, 160)}
    rows, word = verdict(f, a.need_vram, a.need_disk)
    for what, m, st, do in rows:
        print(f"{st:4s}  {what:20s} {m:44s} {do}")
    print(f"{word}  ({time.time() - t0:.0f} s)")
    return 2 if word == "REPLACE" else 0


if __name__ == "__main__":
    sys.exit(main())
