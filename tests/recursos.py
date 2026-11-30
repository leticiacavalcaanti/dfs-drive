"""CPU, memória, rede e disco por contêiner (docker stats), em repouso e sob carga contínua.
Uso (no host, na raiz, com o sistema no ar):  python tests/recursos.py  ->  tests/results/recursos.csv"""
import json
import os
import subprocess
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ENV = {**os.environ, "MSYS_NO_PATHCONV": "1"}
EVENTS = os.path.join(HERE, "results", "recursos_carga_events.json")


def sample(fase, n, rows):
    for i in range(1, n + 1):
        r = subprocess.run(["docker", "stats", "--no-stream", "--format",
                            "{{.Name}},{{.CPUPerc}},{{.MemUsage}},{{.NetIO}},{{.BlockIO}}"], capture_output=True, text=True)
        rows += [f"{fase}-{i},{line}" for line in r.stdout.splitlines() if line.startswith("dfs-")]
        time.sleep(2)


def main():
    rows = ["amostra,container,cpu,memoria,rede,disco"]
    sample("repouso", 5, rows)
    if os.path.exists(EVENTS):
        os.remove(EVENTS)
    load = subprocess.Popen(["docker", "compose", "run", "--rm", "-T", "--entrypoint", "python", "client", "/tests/perf.py",
                             "loadgen", "60", "/tests/results/recursos_carga_events.json"],
                            cwd=ROOT, env=ENV, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    time.sleep(12)           # espera o contêiner de carga subir
    sample("carga", 6, rows)
    out, _ = load.communicate(timeout=180)
    events = json.load(open(EVENTS))
    ok = sum(e["ok"] for e in events)
    assert ok > 0, out[-2000:]
    open(os.path.join(HERE, "results", "recursos.csv"), "w", encoding="utf-8").write("\n".join(rows) + "\n")
    print(f"carga: {len(events)} operações, {ok} com sucesso")


if __name__ == "__main__":
    main()
