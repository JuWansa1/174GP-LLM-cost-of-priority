# 正式实验结果 & 改报告用的对照表

正式设计：40 次重复（种子 2000），k = 0 到 10 全部跑；选出的 k\* 再用另外 40 次（种子 3000）独立验证。
所有数字都是 **高峰小时（14:00–15:00）、峰值负载 0.9、平均耐心 30 秒**，除非另外说明。± 是 95% 置信区间半宽。

---

## 一、已经改好的（不用再动）

| 位置 | 改了什么 |
|---|---|
| `report/sections/03_workload.tex` | GPT-4 参数那段（排除 >1,600 token 的异常组） |
| `report/sections/02_model.tex` 2.4 节末尾 | 新加一段 “Why a constrained objective”，回应老师说的“先定义目标” |
| `report/sections/04_framework.tex` 4.4 节 | 新加 “Priority benchmark” 一段（Cobham 公式 + 守恒定律 0.43） |
| `report/sections/10_appendix.tex` | 新加 Cobham 验证表；代码说明里加上了新脚本 |
| `report/references.bib` | 加了 Cobham (1954) |
| `README.md` | 加了正式实验的运行步骤 |

---

## 二、要把 pilot 数字换成正式数字的地方（第 5–7 章、摘要、结论）

### 主要策略对比（第 5 章，原表 5）

| 指标 | Pilot | **正式** |
|---|---|---|
| 付费 95 分位等待，FCFS | 5.65 s | **6.23 ± 0.29 s** |
| 付费 95 分位等待，Priority | 0.93 s | **0.95 ± 0.03 s** |
| 降幅 | 84% | **85%** |
| 免费流失率，FCFS | 4.1% | **4.5 ± 0.2%** |
| 免费流失率，Priority | 4.8% | **5.3 ± 0.2%** |
| 付费 95 分位等待，k = 5 | 0.24 s | **0.26 ± 0.02 s** |
| 免费流失率，k = 5 | 23.2% | **24.2 ± 0.6%** |
| 总利用率，Priority | 86.0% | **86.7%** |
| 总利用率，k = 5 | 74.5% | **74.9%** |
| 预留服务器利用率，k = 5 | 50% | **51%** |
| 免费流失率，k = 8 | 67.8% | **68.4%** |
| Cost of priority，Priority | 0.19 | **0.17** |
| Cost of priority，k = 2 | 0.66 | **0.61** |
| Cost of priority，k = 5 | 4.90 | **4.56** |

结论不变：Priority 用很小的代价换来大幅改善；预留很贵。

**新的理论参照（可以写进 5.2）**：没有放弃时，守恒定律给出 cost ratio = q/(1−q) = 0.43（第 4.4 节已验证）。实测 0.17 低于 0.43，因为等得最久的免费用户中途离开了。

### 选 k（第 6 章，原表 6）

| 峰值负载 | τ | Pilot k\* | **正式 k\*（搜索）** | **正式 k\*（独立验证后）** |
|---|---|---|---|---|
| 0.90 | 0.25 s | — | 6 | **6** |
| 0.90 | 0.5 s | 4 | 5 | **5** |
| 0.90 | 1 s | 0 | 0 | **0** |
| 0.90 | 2 s | 0 | 0 | **0** |
| 1.08 | 0.25 s | — | 6 | **7**（验证没通过，自动升到 7） |
| 1.08 | 0.5 s | 6 | 6 | **6** |
| 1.08 | 1 s | 4 | 3 | **3** |
| 1.08 | 2 s | 0 | 0 | **0** |

**要改的关键句**：“1 秒目标下，基准需求 k\* = 0，需求 +20% 时 k\* = **3**”（pilot 写的是 4）。

**值得写进报告的两点**：
1. 基准、1 秒：k = 0 能通过，但独立验证的 UCB 是 4.93%，离 5% 界限很近，属于“刚好达标”。
2. 需求 +20%、0.25 秒：搜索选出 6，独立验证没通过，升到 7。这说明独立验证这一步确实有必要（防止“运气好”被选中）。

### 敏感性分析（第 7 章，原表 7 → 决策图）

决策图：`figures/fig8_decision_map.png`，表格：`report/tables/formal_decision_map.tex`

| 情景 | τ = 0.25 | τ = 0.5 | τ = 1 | τ = 2 | Priority 下付费 p95 | Priority 下免费流失 |
|---|---|---|---|---|---|---|
| 峰值负载 0.80 | 5 | 4 | 0 | 0 | 0.74 s | 2.5% |
| **基准 0.90** | 6 | 5 | 0 | 0 | 0.95 s | 5.3% |
| 峰值负载 1.00 | 6 | 5 | 2 | 0 | 1.15 s | 10.0% |
| 峰值负载 1.08 | 6 | 6 | 3 | 0 | 1.27 s | 15.0% |
| 付费比例 0.1 | 3 | 2 | 0 | 0 | 0.71 s | 4.3% |
| 付费比例 0.5 | 9 | 8 | 6 | 0 | 1.47 s | 7.2% |
| 服务时间 ×0.75 | 2 | 0 | 0 | 0 | 0.33 s | 0.7% |
| 服务时间 ×1.25 | 7 | 6 | 5 | 0 | 1.69 s | 19.3% |

（这张表是搜索阶段的 k\*；只有基准和 1.08 做了独立验证。）

**主要发现**：
- **付费比例影响最大**：付费用户占一半时，1 秒目标也要预留 6 台；占 10% 时完全不用预留。
- **服务时间第二**：服务时间慢 25%，1 秒目标需要 5 台；快 25% 时 0.5 秒目标都不用预留。
- **需求**：负载从 0.9 升到 1.0，1 秒目标就从 0 台变成 2 台。
- **2 秒目标**：所有情景下都不用预留，光靠 Priority 就够了。
- 耐心的影响最小（权衡曲线在不同耐心下几乎重合，见 fig6）。

---

## 三、要替换的图和表

| 原来（pilot） | 换成（正式） |
|---|---|
| `fig5_pilot_policy_comparison.png` | `fig5_policy_comparison.png` |
| `fig6_pilot_frontier.png` | `fig6_frontier.png` |
| `fig7_pilot_reservation_curves.png` | `fig7_reservation_curves.png` |
| （新） | `fig8_decision_map.png` |
| `tables/policy_comparison.tex` | `tables/formal_policy_comparison.tex` |
| `tables/sla_kstar.tex` | `tables/formal_sla_kstar.tex`（多了“验证后 k\*”一列） |
| `tables/k_table_demand1.tex` | `tables/formal_k_table_baseline.tex` |
| （新） | `tables/formal_decision_map.tex` |

换完后：删掉所有 `\pilot` 标记、图表标题里的 “PILOT”、Discussion 末尾的 “[Further lessons…]”，把 “10 replications” 改成 “40 replications”。

## 四、扩展：重放真实 burst（Burst replay）

脚本：`scripts/run_replay.py`（约 30 秒），代码：`src/replay.py`，图：`figures/fig9_burst_replay.png`，结果：`results/replay/`

**做法**：用 BurstGPT_1 里流量排中位数的那天（第 17 天，14,296 条请求，最忙的一小时是 23:00）。对比两种到达方式：
- **Trace replay**：直接用这天的真实时间戳，保留所有 burst
- **Hourly NHPP**：用这天每小时的请求数生成，小时内是均匀随机的（和主模型的做法一样）

两者每小时的请求总数完全一样，唯一区别是小时内的 burst。两者都按同一比例压缩时间，让最忙那小时的负载 = 0.9。请求长度、付费标签、耐心两边共用同一组随机数（CRN），各跑 40 次。

**为什么用压缩时间，而不是复制请求**：原始流量太小，必须放大约 10 倍。如果把每条请求复制 10 份，会把原始数据里的随机噪声也放大 10 倍，凭空制造出 burst，对 NHPP 不公平。压缩时间能保持真实 burst 的相对形状。代价是每个 burst 持续的时间也缩短为原来的 1/10，这一点要在报告里说明。

**结果（最忙那小时，40 次重复）**

| | NHPP | **Replay** |
|---|---|---|
| 每分钟请求数的方差/均值（泊松 = 1） | 0.82 | **4.24** |
| FCFS 付费 p95 等待 | 6.24 s | **10.65 s** |
| Priority 付费 p95 等待 | 0.99 s | **1.21 s** |
| Priority 免费流失率 | 5.6% | **12.0%** |
| k = 5 免费流失率 | 24.5% | **29.5%** |
| k\*（τ = 1 s） | 1 | **3** |
| k\*（τ = 0.5 s / 0.25 s） | 5 / 6 | 5 / 6 |

**结论**：
1. **按小时的 NHPP 确实低估了拥堵**：保留 burst 后，免费流失率翻了一倍多，FCFS 下付费等待增加 70%。
2. **1 秒目标需要更多预留**：从 1 台变成 3 台。更严格的目标（0.5 s、0.25 s）不受影响，因为那时本来就需要预留很多台。
3. **主要结论不变**：在 burst 下，Priority 仍然以很小的代价（流失率 10.5% → 12.0%）把付费等待从 10.65 秒降到 1.21 秒。预留依然昂贵。
4. **局限**：只用了一天；时间压缩让 burst 变短了。

**可以直接放进报告的英文段落**：

> \paragraph{Burst-preserving replay.} To measure what the hourly NHPP misses, we replay the real arrival timestamps of the median-volume day of BurstGPT\_1 (day 17, 14{,}296 requests) and compare them with an hourly NHPP built from the same day's hourly counts. Both have identical hourly volumes and differ only within each hour. To reach a peak load of 0.9 on ten servers, both are compressed in time by the same factor ($\alpha = 10.87$). We compress time rather than duplicate requests, because duplication would multiply the trace's own Poisson noise into artificial bursts; the cost is that each burst also becomes $\alpha$ times shorter. Within the busiest hour, the variance-to-mean ratio of per-minute counts is 4.24 under replay and 0.82 under the NHPP. With 40 replications sharing request sizes, labels and patience times, replay raises the FCFS paid 95th-percentile wait from 6.24 to 10.65\,s and free abandonment under strict priority from 5.6\% to 12.0\%. The smallest reservation for a 1\,s paid target rises from one server to three, while the targets of 0.5 and 0.25\,s still need five and six. The ranking of policies does not change: under replay, priority still cuts the paid tail from 10.65 to 1.21\,s at a cost of 1.5 points of free abandonment. The hourly NHPP therefore understates congestion, and $k^*$ for moderate targets, but not the qualitative conclusions. This uses a single day, so it illustrates the size of the effect rather than estimating it precisely.

## 五、还没做的

- 把上面这些改进报告（第 5–7 章换数字、新加 burst replay 一节、换图表）
- 10 分钟视频
