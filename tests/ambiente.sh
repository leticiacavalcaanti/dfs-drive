#!/usr/bin/env bash
# Referências do ambiente: rede (ping, iperf3) e disco (dd).
# Uso (na raiz do repositório, com o sistema no ar):  bash tests/ambiente.sh
export MSYS_NO_PATHCONV=1
cd "$(dirname "$0")/.."
OUT=tests/results/ambiente.txt
X="docker compose exec -T"
: > "$OUT"
log() { echo "$@" | tee -a "$OUT"; }

log "## data: $(date '+%Y-%m-%d %H:%M')"
for n in node1 node2; do $X $n sh -c "apt-get update -qq >/dev/null 2>&1 && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq iputils-ping iperf3 >/dev/null 2>&1"; done
log "## ping node1 -> node2 (20 pacotes)"
$X node1 ping -c 20 -i 0.2 -q node2 2>&1 | tee -a "$OUT"
log "## iperf3 node1 -> node2 (3 execucoes de 5 s)"
docker compose exec -d node2 iperf3 -s
sleep 2
for r in 1 2 3; do $X node1 iperf3 -c node2 -t 5 -f M 2>&1 | grep -E "sender|receiver|error" | tee -a "$OUT"; done
log "## dd: escrita e leitura de 256 MB no volume do node1 (3 execucoes, sem cache na escrita: conv=fdatasync)"
for r in 1 2 3; do
  $X node1 sh -c "dd if=/dev/zero of=/data/dd.tmp bs=1M count=256 conv=fdatasync 2>&1 | tail -1; dd if=/data/dd.tmp of=/dev/null bs=1M iflag=direct 2>&1 | tail -1; rm -f /data/dd.tmp" | tee -a "$OUT"
done

log "## recursos por componente: python tests/recursos.py"
