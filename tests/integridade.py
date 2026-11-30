"""Taxa de integridade e disponibilidade com falha: grava 20 arquivos, derruba um nó, lê todos (3 rodadas) e compara SHA-256.
Uso (no host, na raiz, com o sistema no ar):  python tests/integridade.py"""
import hashlib
import json
import os
import subprocess
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ENV = {**os.environ, "MSYS_NO_PATHCONV": "1"}

INNER = r'''
import contextlib, hashlib, io, json, os, sys
sys.path.insert(0, "/srv")
from dfs import client
mode = sys.argv[1]
sizes = [10*1024, 100*1024, 1024*1024, 5*1024*1024, 10*1024*1024] * 4
ref_path = "/tests/results/integridade_ref.json"
if mode == "put":
    ref = {}
    for i, s in enumerate(sizes):
        data = os.urandom(s); open("/tmp/f", "wb").write(data)
        with contextlib.redirect_stdout(io.StringIO()):
            client.put("/tmp/f", f"/integridade/f{i}.bin")
        ref[f"/integridade/f{i}.bin"] = hashlib.sha256(data).hexdigest()
    json.dump(ref, open(ref_path, "w"))
else:
    ref = json.load(open(ref_path)); ok = wrong = failed = 0
    for path, h in ref.items():
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                client.get(path, "/tmp/g")
            if hashlib.sha256(open("/tmp/g", "rb").read()).hexdigest() == h: ok += 1
            else: wrong += 1
        except (SystemExit, Exception):
            failed += 1
    print("RESULT", json.dumps({"total": len(ref), "corretos": ok, "hash_errado": wrong, "falhas": failed}))
'''


def sh(*cmd):
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, env=ENV, encoding="utf-8", errors="replace", timeout=600)
    return r.stdout + r.stderr


def inner(mode):
    return sh("docker", "compose", "run", "--rm", "-T", "--entrypoint", "python", "client", "/tests/_integridade_inner.py", mode)


def read_round(label):
    out = inner("get")
    res = json.loads(next(l for l in out.splitlines() if l.startswith("RESULT"))[7:])
    res.update(fase=label, hora=time.strftime("%H:%M:%S"))
    print(res, flush=True)
    return res


def main():
    inner_path = os.path.join(HERE, "_integridade_inner.py")
    open(inner_path, "w", encoding="utf-8").write(INNER)
    try:
        inner("put")
        rounds = [read_round("normal")]
        sh("docker", "compose", "stop", "node1")
        rounds.append(read_round("node1 parado, logo após a falha"))
        time.sleep(30)
        rounds.append(read_round("node1 parado, após re-replicação"))
        sh("docker", "compose", "start", "node1")
        json.dump(rounds, open(os.path.join(HERE, "results", "integridade.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    finally:
        os.remove(inner_path)


if __name__ == "__main__":
    main()
