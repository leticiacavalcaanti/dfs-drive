# Relatório de testes — DFS

## 1. Ambiente e versão testada

- Versão testada: tag Git **`v1-parte2`** (commit `474c804`). Os commits posteriores alteram apenas a interface web (`frontend/`), o vídeo e a documentação; o código testado (`dfs/`, `tests/`) é o mesmo. A interface refeita depois da tag **não** passou por estes testes. Correção de registro: uma versão anterior deste relatório citava o commit `4c19da0`, de outro repositório, porque o relatório foi gerado antes da separação do código.
- Software: Docker version 28.3.2, build 578ccf6; Python 3.12 (imagem `python:3.12-slim`); FastAPI/uvicorn; SQLite; `cryptography` (AES-GCM).
- Topologia: **1 controlador (+ metadados) e 5 nós de armazenamento** (6º nó para os testes de entrada de nós), cada nó com seu volume Docker; disco simulado de 500 MB por nó (`NODE_CAPACITY_MB`). Cliente e gerador de carga rodam em contêiner na mesma rede.
- **Todos os contêineres compartilham uma única máquina física** (Docker Desktop, 5,8 GiB de RAM para o Docker): CPU, memória e disco são disputados entre controlador, nós e clientes, e a rede é a rede virtual do Docker (latência desprezível, sem limite de banda real). Isso favorece a vazão absoluta e **não representa uma rede real**; só as comparações relativas entre configurações são confiáveis.
- Hardware: notebook, CPU Intel(R) Core(TM) i5-10210U (4 núcleos, 8 threads), 20 GB de RAM, SSD NVMe; Docker Desktop com 5,8 GiB de RAM e 4 CPUs. Todos os contêineres rodam nesta única máquina.
- Rede (medida em 30/11, node1 → node2, rede virtual do Docker, mesma máquina): `ping` 20 pacotes, 0% de perda, RTT mín./média/máx. **0,046 / 0,075 / 0,350 ms**; `iperf3` 3 execuções de 5 s: **1997, 1889 e 1968 MB/s** (média 1951 MB/s).
- Disco (30/11, `dd` de 256 MB no volume do node1, 3 execuções): escrita com `fdatasync` **180, 531 e 311 MB/s** (variação grande); leitura direta **2,1, 2,1 e 3,6 GB/s** (provavelmente influenciada por cache da máquina virtual).
- Comparação com o sistema: a vazão medida no DFS (até ~70 MB/s) fica bem abaixo do `iperf3` e do `dd`, o que indica que o limite está no software e na CPU compartilhada, não na rede virtual.
- Repetições: 4 por configuração (a 1ª, de aquecimento, é descartada ⇒ 3 válidas); média ± intervalo de confiança de 95% (t de Student).

## 2. Testes funcionais e de integridade

| ID | Objetivo | Passos | Esperado | Obtido | Status | Evidência |
|---|---|---|---|---|---|---|
| F01 | Criar, listar e remover diretório (vazio vs não vazio) | mkdir pasta e subpasta; ls; rmdir da pasta cheia (esperado falhar); rmdir da vazia | rejeita remover não vazio | {'mkdir': True, 'ls_tem_sub': True, 'rmdir_nao_vazio_rejeitado': True, 'rmdir_vazio_ok': True} | passou | `functional.json`, id F01 |
| F02 | put + get de 10 MB devolve arquivo idêntico | put de 10 MB; get; comparar SHA-256 | sha256 igual | sha256 igual ao original: True | passou | `functional.json`, id F02 |
| F03 | Réplicas nunca no mesmo disco/máquina | stat do arquivo; conferir nó e máquina de cada réplica no status | 0 violações | 3 blocos x 3 réplicas em nós e máquinas distintos; violações: [] | passou | `functional.json`, id F03 |
| F04 | Consulta de metadados (tamanho, data, hash, réplicas, estado) | comando stat | campos presentes | ['  tamanho: 10485760 bytes', '  data: 2026-11-18 17:15:27', '  sha256: 8db4b46e4101e6f6b7e72ef2f6fbb60c90da96a5f1be87dcc02f7119cacb6ab8'] | passou | `functional.json`, id F04 |
| F05 | Renomear/mover e remover arquivo | mv; consultar origem e destino; rm | ok | mv=True novo existe=True antigo sumiu=True rm=True | passou | `functional.json`, id F05 |
| F06 | Menos nós que N: aceita como sub-replicada e informa claramente | put com --replicas 7 | AVISO + estado sub-replicado | ['AVISO: bloco 0: só 6 de 7 nós: gravação ficará SUB-REPLICADA', 'AVISO: bloco 1: só 6 de 7 nós: gravação ficará SUB-REPLICADA', 'AVISO: bloco 2: só 6 de 7 nós: gravação ficará SUB-REPLICADA', 'OK /t1795022112/sub.bin: 10485760 by | passou | `functional.json`, id F06 |
| F07 | Duas escritas simultâneas no mesmo arquivo: leitura nunca vê arquivo parcial/misto | dois put simultâneos no mesmo caminho; get; comparar com as duas versões | hash = v1 ou v2 | resultado é exatamente uma das duas versões (last-writer-wins), nunca mistura: True | passou | `functional.json`, id F07 |
| F08 | Criptografia ligada: nós só guardam dados cifrados; leitura devolve o original | put e get com ENCRYPTION=on; procurar o texto claro em /data dos nós | sem texto claro nos nós | round-trip ok=True; texto claro encontrado nos discos dos nós=False | passou | `functional.json`, id F08 |
| F09 | Réplica corrompida: leitura detecta, usa outra réplica e o sistema substitui a cópia ruim | anexar bytes a um bloco no disco; get; esperar N=3 | arquivo íntegro + N restaurado | detectada=True; arquivo íntegro=True; N=3 restaurado em 3.5s | passou | `functional.json`, id F09 |
| F10 | Scrubbing em segundo plano encontra réplica corrompida e a substitui | anexar bytes a um bloco; POST /scrub no nó; esperar N=3 | N restaurado | scrubbing detectou em 1.8s; réplica descartada e N=3 restaurado em 0.5s | passou | `functional.json`, id F10 |
| T01 | Queda de um nó: detecta (heartbeat), re-replica automaticamente e mantém leituras íntegras | docker compose stop de um nó; esperar morto e N=3; get | N restaurado, hash correto | node3: morto em 11.4s, N=3 restaurado ~22.9s após a falha; leitura íntegra=True | passou | `functional.json`, id T01 |
| T02 | Nó que volta é reconhecido e seus blocos reconciliados | docker compose start do nó; ler NODE_RECONCILED | reconhecido, sem excesso de réplicas | node3 voltou em 1.6s; reconciliação: 28 blocos aproveitados, 0 descartados | passou | `functional.json`, id T02 |
| T03 | Falha simultânea de N-1 nós: zero perda de dados | parar 2 nós; get; esperar N=3; religar | leitura íntegra | com ['node1', 'node2'] fora (N-1=2 falhas) a leitura devolveu hash correto=True; N restaurado=True | passou | `functional.json`, id T03 |
| T04 | Reinício do controlador: metadados persistem e nós se re-registram sozinhos | docker compose restart controller; comparar metadados; get | estado preservado | metadados recarregados do SQLite; nós se re-registraram em 3.1s; arquivo íntegro | passou | `functional.json`, id T04 |
| T05 | Drain: esvazia um nó de forma planejada antes de retirá-lo | drain do nó com mais blocos; conferir réplicas fora dele | 3 réplicas fora do nó drenado | drain de node6 (49 blocos): 49 cópias feitas; arquivo com 3 réplicas fora dele em 16.0s | passou | `functional.json`, id T05 |
| T06 | Nó novo é descoberto automaticamente e passa a receber dados | remover node6 e seu volume; subir; 4 put; contar réplicas nele | registrado sem reiniciar o sistema | node6 descoberto em 1.6s (contado após o `up`) sem reiniciar nada; recebeu 12 réplica(s) nas 4 gravações seguintes | passou | `functional.json`, id T06 |

Resumo: **16/16** passaram. Evidências: `tests/results/functional.json`, logs dos contêineres (`docker compose logs`). Reexecutável: `python tests/functional.py`.

## 3. Tolerância a falhas

Procedimento de cada teste: (1) gravar arquivos e guardar os hashes de referência; (2) injetar a falha anotando a hora; (3) observar detecção, re-replicação e estado final; (4) baixar e comparar o SHA-256.

| Teste | Resultado medido |
|---|---|
| F09 corrupção na leitura | detectada_por=cliente (hash na leitura); reposicao_s=3.51; bloco=49c50d14545b-0; no_corrompido=node3 |
| F10 corrupção no scrubbing | detectada_em_s=1.84; reposicao_s=0.54; bloco=49c50d14545b-1; no_corrompido=node3 |
| T01 queda de 1 nó | no=node3; detectado_morto_em_s=11.4; n_restaurado_em_s=22.9; bytes_copiados=82861560; min_replicas_vivas=0 |

**Sobre `min_replicas_vivas=0` no T01:** o valor não mede só a falha do T01. O contador `min_live_replicas_seen` é acumulado desde o início do controlador e nunca é zerado; logo após o controlador ser (re)criado, antes de os nós se registrarem de novo, todos os blocos contam 0 réplicas vivas. Pelo código, essa é a causa provável do 0 (não isolamos o instante). No T01 e no T03 todos os arquivos foram lidos com hash correto, portanto não houve perda. É uma falha da métrica: não serve como mínimo por experimento. Correção não aplicada para não alterar o código da versão testada.

**Janela de vulnerabilidade e custo da recuperação:** ver E7/E9 abaixo. O tempo de detecção (~10–11 s) é dominado pelo timeout de heartbeat (`HEARTBEAT_DEAD_S=12`), um parâmetro configurável: reduzi-lo detecta mais rápido, ao custo de mais falsos positivos.

Critérios de sucesso: zero perda enquanto falhas simultâneas < N (T03 derrubou N−1=2 nós e todos os arquivos foram lidos com hash correto); todo arquivo lido tem hash correto (F02, F09, T01–T04); nível de replicação restaurado automaticamente (T01, F09, F10); o sistema não entrega dado corrompido (F09).

## 4. Escalabilidade e desempenho

### E2 — mais clientes simultâneos (put+get de 1 MB, 5 nós, N=3)

| Configuração | operações/s | MB/s agregados | latência p50 (ms) | latência p95 (ms) |
|---|---|---|---|---|
| 1 cliente(s) | 29.78 ± 7.65 | 29.78 ± 7.65 | 31.8 ± 5.3 | 64.0 ± 25.9 |
| 2 cliente(s) | 32.48 ± 22.84 | 32.48 ± 22.84 | 48.9 ± 22.3 | 141.4 ± 137.6 |
| 4 cliente(s) | 44.60 ± 11.03 | 44.60 ± 11.03 | 82.4 ± 14.1 | 166.3 ± 58.5 |
| 8 cliente(s) | 46.50 ± 6.32 | 46.50 ± 6.32 | 158.7 ± 20.9 | 301.9 ± 76.6 |
| 16 cliente(s) | 46.81 ± 2.36 | 46.81 ± 2.36 | 302.6 ± 2.4 | 605.3 ± 66.8 |

![E2](../tests/results/E2_clientes.png)

### E3 — tamanho dos arquivos (4 clientes)

| Configuração | operações/s | MB/s agregados | p50 (ms) | p95 (ms) |
|---|---|---|---|---|
| 10KB | 78.01 ± 2.55 | 0.76 ± 0.02 | 48.6 ± 4.8 | 103.9 ± 2.1 |
| 100KB | 77.96 ± 8.68 | 7.61 ± 0.85 | 48.5 ± 6.2 | 97.7 ± 13.8 |
| 1MB | 39.90 ± 24.22 | 39.90 ± 24.22 | 78.3 ± 6.8 | 300.8 ± 565.2 |
| 10MB | 6.91 ± 4.62 | 69.14 ± 46.16 | 439.9 ± 102.0 | 2241.2 ± 4923.9 |
| 50MB | 0.62 ± 1.94 | 30.87 ± 96.86 | 10791.0 ± 19221.4 | 16856.0 ± 31427.1 |

![E3](../tests/results/E3_tamanho.png)

### E5 — custo da replicação (arquivo de 10 MB)

| Configuração | escrita (ms) | escrita (MB/s) | leitura (ms) | leitura (MB/s) | espaço gravado / original (×) |
|---|---|---|---|---|---|
| N=1 | 290.4 ± 382.2 | 41.21 ± 49.47 | 146.2 ± 75.0 | 70.29 ± 34.66 | 1.00 ± 0.00 |
| N=2 | 574.5 ± 1461.3 | 31.37 ± 51.60 | 155.2 ± 108.5 | 68.26 ± 51.06 | 2.00 ± 0.00 |
| N=3 | 233.9 ± 258.1 | 48.18 ± 46.34 | 118.6 ± 22.1 | 84.60 ± 15.75 | 3.00 ± 0.00 |
| N=4 | 288.1 ± 16.2 | 34.72 ± 1.96 | 188.2 ± 43.7 | 53.47 ± 12.71 | 4.00 ± 0.00 |

![E5](../tests/results/E5_replicacao.png)

### E6 — custo da criptografia (arquivo de 20 MB; CPU = tempo de processo do cliente)

| Configuração | escrita (MB/s) | leitura (MB/s) | CPU do cliente (s/MB) |
|---|---|---|---|
| cifra desligada | 49.46 ± 16.98 | 69.64 ± 13.74 | 0.01 ± 0.00 |
| cifra ligada | 42.51 ± 17.66 | 48.40 ± 40.62 | 0.02 ± 0.01 |

![E6](../tests/results/E6_cripto.png)

### E7 — recuperação em escala (derruba o nó com mais blocos; N=3; 5 nós)

| Volume | Limite de banda | Nó | Blocos no nó | Detecção (s) | Recuperado em (s) | Copiado (MB) | Vazão re-replicação (MB/s) |
|---|---|---|---|---|---|---|---|
| 50 MB | banda_livre | node2 | 24 | 10.4 | 15.8 | 44 | 8.1 |
| 50 MB | banda_livre | node2 | 23 | 12.0 | 16.9 | 44 | 9.0 |
| 50 MB | banda_livre | node1 | 23 | 9.8 | 15.8 | 44 | 7.3 |
| 100 MB | banda_livre | node3 | 30 | 9.8 | 17.0 | 69 | 9.7 |
| 100 MB | banda_livre | node3 | 30 | 9.9 | 17.0 | 69 | 9.6 |
| 100 MB | banda_livre | node3 | 30 | 9.9 | 17.5 | 69 | 9.0 |
| 200 MB | banda_livre | node3 | 44 | 11.4 | 22.6 | 119 | 10.6 |
| 200 MB | banda_livre | node3 | 44 | 9.9 | 22.0 | 119 | 9.8 |
| 200 MB | banda_livre | node3 | 45 | 11.4 | 23.0 | 119 | 10.3 |
| 100 MB | limite_8MBps | node3 | 30 | 11.4 | 20.0 | 69 | 8.0 |
| 100 MB | limite_8MBps | node3 | 30 | 11.4 | 19.0 | 69 | 9.1 |
| 100 MB | limite_8MBps | node4 | 31 | 11.9 | 19.9 | 69 | 8.6 |

![E7](../tests/results/E7_recuperacao.png)

### E8 — entrada de um nó novo durante a carga

- Nó descoberto (registrado e vivo) em **1.6 s** após `docker compose up node6`, sem reiniciar nada.
- Primeiro bloco recebido em **1.6 s**.
![E8](../tests/results/E8_no_novo.png)

### E9 — desempenho sob falha (carga contínua; um nó derrubado e religado)

- Falha injetada, detecção (+9.1 s), N réplicas restauradas (+12.5 s), nó volta (+50.0 s). Linha do tempo no gráfico.
![E9](../tests/results/E9_falha.png)

### Análise dos resultados

- **E2 (joelho):** a vazão sobe de ~30 para ~45 operações/s até 4 clientes e **satura em ~46–47 ops/s a partir de 8 clientes**, enquanto a latência continua crescendo (p50 de 32 ms com 1 cliente para 303 ms com 16; p95 605 ms): a partir de ~4–8 clientes só aumenta a fila, sem ganho de vazão. Como controlador, nós e clientes dividem a mesma máquina, não dá para separar se o limite é o lock/CPU do controlador, a CPU da máquina ou o disco. Os ICs com 1–2 clientes são largos (poucas operações por janela de 8 s).
- **E3 (tamanho):** arquivos pequenos (10–100 KB) rendem ~78 ops/s mas só 0,8–7,6 MB/s: o custo é de **metadados** (3 chamadas ao controlador por operação), a vazão em MB/s é baixa. Com 1–10 MB a vazão de dados sobe (40–69 MB/s) e o número de operações cai: passa a dominar a **transferência**. **Atenção: os resultados de 10 MB e principalmente 50 MB têm IC enorme** (poucas operações por repetição de 8 s: com 50 MB uma operação leva ~10 s), portanto só indicam a tendência; para conclusões seriam necessárias janelas maiores.
- **E5 (replicação):** o espaço gravado é exatamente **N× o original (1,00; 2,00; 3,00; 4,00)**, como esperado. Os tempos de escrita têm IC muito largo (a escrita com N=2 chegou a ± 1,4 s) e **não** mostram um padrão claro de piora com N (o cliente envia aos N nós em paralelo e a rede virtual do Docker não é gargalo); a leitura não piora com N de forma significativa (lê de uma réplica).
- **E6 (criptografia):** com AES-256-GCM a escrita caiu ~14% (49,5 para 42,5 MB/s) e a leitura ~30% (69,6 para 48,4 MB/s), mas **as diferenças estão dentro dos intervalos de confiança** (± 17 a 40 MB/s); o uso de CPU do cliente dobrou (0,01 para 0,02 s/MB). O hash SHA-256 é calculado nos dois casos (não variamos a etapa de hash).
- **E7 (recuperação em escala):** o tempo total até restabelecer N réplicas cresce com o volume do nó perdido: **~16 s (50 MB), ~17 s (100 MB), ~22–23 s (200 MB)**; dos quais ~10–11 s são a **detecção** (timeout de heartbeat 12 s) e o restante é cópia (5 s, 7 s e 11 s para 44, 69 e 119 MB: ~8–10 MB/s). **O limite de banda de 8 MB/s por cópia praticamente não alterou o resultado** (17–17,5 s sem limite vs 19–20 s com limite para 100 MB), porque a re-replicação já corre perto desse ritmo: o fator limitante é o laço de re-replicação (varre a cada 1 s e lança até 4 cópias) e não a banda; um teste com limite bem menor (ex.: 1–2 MB/s) mostraria o efeito. Não testamos o efeito de ter mais nós ajudando na cópia (só havia 5 nós).
- **E8 (nó novo):** descoberto em ~1,6 s após o `up` (limite do intervalo de heartbeat de 2 s + resolução de 0,5 s da medição) e já recebendo blocos de gravações novas na mesma janela, porque o posicionamento prefere o nó com mais espaço livre. O efeito do nó novo na latência não é distinguível no gráfico.
- **E9 (desempenho sob falha):** com carga contínua de 4 clientes, **nenhuma operação falhou** durante a queda do nó (disponibilidade 100%; leituras usam outra réplica, escritas usam W=2 de N=3). O gráfico mostra uma queda breve de vazão e um pico de p95 (~900 ms) **em torno da injeção da falha**; a vazão depois não fica abaixo da do início (a carga ainda estava aquecendo nos primeiros segundos). A marcação da falha pode ter ~1–2 s de deslocamento por diferença de relógio entre o contêiner e o host.

### Integridade e disponibilidade com falha (30/11)

20 arquivos (10 KB a 10 MB) com SHA-256 de referência, lidos em três fases; falha injetada: `docker compose stop node1`.
Uma execução (sem intervalo de confiança). Reexecutável: `python tests/integridade.py`.

| Fase | Hora | Leituras | Hash correto | Hash errado | Falhas | Integridade | Disponibilidade |
|---|---|---|---|---|---|---|---|
| normal | 13:31:51 | 20 | 20 | 0 | 0 | 100% | 100% |
| node1 parado, logo após a falha | 13:32:02 | 20 | 20 | 0 | 0 | 100% | 100% |
| node1 parado, após re-replicação | 13:32:35 | 20 | 20 | 0 | 0 | 100% | 100% |

### Uso de recursos por componente (30/11)

`docker stats`, 5 amostras em repouso e 6 sob carga contínua (4 clientes, arquivos de 1 MB; 2538 operações, todas com sucesso). Dados brutos, com rede e disco:
`tests/results/recursos.csv`. Reexecutável: `python tests/recursos.py`. Referências de rede e disco: `bash tests/ambiente.sh` (saída em `tests/results/ambiente.txt`).

| Contêiner | CPU % em repouso | CPU % sob carga | Memória MiB em repouso | Memória MiB sob carga |
|---|---|---|---|---|
| dfs-client-run-be81e05d24c5 | - | 120.8 (máx. 137.3) | - | 32.7 (máx. 34.9) |
| dfs-controller-1 | 0.7 (máx. 0.9) | 20.1 (máx. 23.0) | 38.9 (máx. 38.9) | 39.2 (máx. 39.2) |
| dfs-frontend-1 | 0.0 (máx. 0.0) | 0.0 (máx. 0.0) | 50.1 (máx. 50.1) | 50.1 (máx. 50.1) |
| dfs-node1-1 | 1.6 (máx. 6.1) | 35.5 (máx. 81.6) | 43.6 (máx. 44.6) | 58.0 (máx. 61.7) |
| dfs-node2-1 | 0.3 (máx. 0.4) | 4.9 (máx. 13.8) | 269.3 (máx. 271.7) | 261.4 (máx. 261.8) |
| dfs-node3-1 | 0.2 (máx. 0.4) | 19.7 (máx. 23.1) | 141.5 (máx. 141.5) | 144.8 (máx. 146.5) |
| dfs-node4-1 | 0.3 (máx. 0.4) | 8.8 (máx. 21.0) | 246.7 (máx. 254.6) | 242.5 (máx. 243.3) |
| dfs-node5-1 | 0.2 (máx. 0.4) | 7.7 (máx. 23.7) | 259.6 (máx. 265.6) | 261.4 (máx. 262.3) |

**Atenção:** o contêiner gerador de carga usou ~121% de CPU, mais que qualquer componente do DFS (controlador ~20%, nós 5–36%). Como roda na mesma máquina, ele provavelmente **limita ou perturba** as vazões medidas em E2 e E3; o ideal seria executá-lo em outra máquina. A memória dos nós inclui cache de arquivos, por isso varia entre eles.

*Estas medições de 30/11 foram feitas com o mesmo código de back-end da tag `v1-parte2`.*

### Não realizados

O que o enunciado pede e **não foi feito ou foi feito só em parte**:

| Pedido | O que foi feito | O que faltou e por quê |
|---|---|---|
| E1: escalabilidade horizontal (3, 5, 8, 12 nós) | Nada | Não executado. Contêineres são aceitos pelo enunciado, mas todos disputariam a mesma máquina, e não houve tempo. Sem E1 não há speedup nem eficiência. |
| E2: 1 a 32 clientes | 1, 2, 4, 8 e 16 | 32 clientes não executado (tempo) |
| E3: arquivos pequenos a grandes (100 MB a 1 GB) | 10 KB a 50 MB | Sem arquivos de 100 MB ou mais; o cliente carrega o arquivo inteiro em memória |
| E4: 1 mil, 10 mil e 100 mil arquivos | Nada | Não executado (tempo) |
| E6: criptografia e hash em diferentes etapas | Criptografia desligada x ligada | O hash não foi variado: é sempre calculado em todas as etapas |
| E7: 1, 5 e 10 GB; impacto nos clientes; mais nós ajudando | 50, 100 e 200 MB; um limite de banda | Volumes em GB não cabem nos discos simulados de 500 MB; efeito de mais nós não medido; impacto nos clientes só observado no E9 |
| Falhas: queda no meio de uma gravação, nó lento, falha de rede | Nada automatizado | Existe tratamento no código (gravação pendente expira), mas não foi injetado em teste |
| Limite de uso do disco (RF7) | Observado: gravações recusadas com os discos cheios | Sem teste automatizado |
| Logs estruturados em todos os componentes (RF12) | Controlador e nós | O cliente de linha de comando e a interface web não geram log estruturado |
| Janela de vulnerabilidade (mínimo de réplicas por experimento) | Contador acumulado | O contador não é zerado entre experimentos (ver seção 3) |
| Interface web refeita | Usada no vídeo | Não passou pela bateria de testes deste relatório |

## 5. Problemas encontrados, correções e limitações

| Problema | Causa | Correção |
|---|---|---|
| Controlador travou (CPU 100%, heartbeats expirando) na 1ª gravação | `posixpath.normpath` preserva `//` no início; `ensure_parents` entrou em laço infinito segurando o lock global | Normalização com `lstrip('/')` e laço de diretórios com condição de parada |
| F01 falhou numa execução logo após `docker compose up` | A 1ª execução do contêiner cliente logo após o `up` falhou no ambiente de teste (não reproduzível isolado) | Passo de aquecimento no início do teste |
| Sobrecarga de espaço negativa/ruidosa na 1ª versão do E5 | Medida via heartbeat (defasada, afetada por limpeza de blocos) | Passou a ser calculada pelos metadados: bytes × réplicas do arquivo |

**Limitações que permanecem:** controlador único (ponto único de *disponibilidade*, sem consenso); varredura O(blocos) a cada 1 s na re-replicação; cliente carrega o arquivo inteiro em memória; só diretórios vazios removíveis e só arquivos movíveis; sem domínios de falha (rack/zona); teste do limite de uso do disco (90%) e de queda no meio de uma gravação **não** automatizados; todos os nós na mesma máquina física.

## 6. Análise crítica

- **Gargalos:** com 1 controlador e tudo na mesma máquina, o limite observado vem de CPU compartilhada e do lock global do controlador (cada `allocate`/`commit`/`stat` serializa); para arquivos pequenos domina o custo de metadados (3 chamadas ao controlador por operação), para grandes domina a transferência.
- **Riscos:** o controlador é ponto único de disponibilidade (os dados e metadados sobrevivem a reinício, T04); o scrubbing relê todos os blocos (custo de E/S proporcional ao volume); a re-replicação rápida pode competir com os clientes (mitigada por `MAX_REREPL` e `REPLICATION_MBPS`).
- **Para 10×/100×:** metadados replicados com Raft (como HDFS HA/Ceph MON), particionados por subárvore ou por hash; re-replicação orientada a eventos por nó em vez de varredura; descoberta por gossip; *erasure coding* (MinIO) para reduzir o custo de espaço de N× para ~1,4×; posicionamento por domínio de falha (CRUSH, Ceph).
- **Comparação:** a arquitetura é a do GFS/HDFS (controlador/NameNode de metadados + nós/DataNodes de dados, blocos replicados, heartbeats, re-replicação); difere do Ceph (sem mapa de posicionamento determinístico, o controlador decide) e do MinIO (replicação inteira em vez de erasure coding).

## 7. Anexos

Scripts: `tests/functional.py`, `tests/perf.py`, `tests/recovery.py`, `tests/plots.py`, `tests/report.py`. Dados brutos e logs: `tests/results/` (`*.json`, `perf.log`, `E9_events.json`).
