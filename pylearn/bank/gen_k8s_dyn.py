"""K8s 可计算出答案的题库生成器。

答案由代码算出：QoS 等级判定、资源调度可行性、HPA 副本数、标签选择器匹配、
探针参数推算、请求/限制换算、子网与端点……

容量 = 笛卡尔积（见 genbase.py）。目标 20000 道。
"""

from __future__ import annotations

from pylearn.bank.genbase import (
    finalize,
    GenFamily, choice, decompose, fill, seeded, with_explain,
)

_SUBJECT = "k8s"


# ==========================================================================
# QoS 等级（requests 与 limits 的关系）
# ==========================================================================
def _build_qos(idx: int) -> dict:
    """按 requests/limits 组合判 QoS。容量 = 5 组合 × 3 表述 = 15。"""
    cases = [
        ("requests 和 limits 都设了，且 CPU 和内存都相等", "Guaranteed",
         "两者相等 → Guaranteed"),
        ("只设了 requests，没设 limits", "Burstable",
         "requests ≤ limits 且不相等 → Burstable"),
        ("什么都没设", "BestEffort", "两者都没有 → BestEffort"),
        ("只设了 limits，没设 requests", "Burstable",
         "K8s 会自动把 requests 设为 limits，但语义上仍是 Burstable"),
        ("requests 小于 limits", "Burstable", "requests < limits → Burstable"),
    ]
    i = idx % len(cases)
    cond, qos, why = cases[i]
    wrong = [c[1] for c in cases if c[1] != qos][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "qos", idx),
        f"某 Pod 的配置是「{cond}」，它属于哪个 QoS 等级？", qos, wrong),
        f"{why}。OOM 时的驱逐顺序是 BestEffort → Burstable → Guaranteed。",
        topic="资源管理", goal="按配置判 QoS 等级",
        points=["两者相等等于 Guaranteed", "都没有是 BestEffort",
                "其余是 Burstable", "驱逐顺序 BestEffort 最先"],
    )


def _build_oom_order(idx: int) -> dict:
    """哪个 Pod 先被驱逐。容量 = 6 组合。"""
    cases = [
        ("A 是 BestEffort，B 是 Guaranteed", "A", "BestEffort 最先被杀"),
        ("A 是 Burstable，B 是 Guaranteed", "A", "Burstable 比 Guaranteed 先杀"),
        ("A 是 BestEffort，B 是 Burstable", "A", "BestEffort 最优先"),
        ("两个都是 BestEffort，A 超用量更多", "A", "同等级按超出比例"),
        ("A 是 Guaranteed，B 是 BestEffort", "B", "BestEffort 先于 Guaranteed"),
        ("两个都是 Guaranteed，A 超用量更多", "A", "同等级按超出比例"),
    ]
    i = idx % len(cases)
    cond, victim, why = cases[i]
    wrong = ["A", "B", "两个同时"]
    wrong = [w for w in wrong if w != victim][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "oom_order", idx),
        f"节点内存不足，{cond}，哪个先被驱逐？", victim, wrong),
        f"{why}。驱逐顺序：BestEffort → Burstable → Guaranteed，同级按超出比例。",
        topic="资源管理", goal="判断驱逐顺序",
        points=["BestEffort 最先", "同级按超出 requests 的比例", "Guaranteed 最后"],
    )


# ==========================================================================
# 调度可行性
# ==========================================================================
def _build_schedule_feasible(idx: int) -> dict:
    """节点能不能调度。容量 = 60 节点容量 × 60 请求 = 3600。"""
    cap = 2 + (idx // 60) % 60 * 2         # 2-120 核
    req = 1 + idx % 60                     # 1-60 核
    used = max(0, cap - req)
    feasible = req <= cap
    correct = "能" if feasible else "不能"
    return with_explain(fill(
        f"节点有 {cap} 核 CPU，已分配 {used} 核。一个请求 {req} 核的 Pod "
        f"能调度到这个节点吗？（填「能」或「不能」）", correct),
        f"节点剩余 {cap - used} 核，Pod 请求 {req} 核，"
        f"{'够' if feasible else '不够'}。",
        topic="调度", goal="判断资源是否够调度",
        points=["调度只看 requests", "不看 limits", "剩余 = 总量 - 已分配"],
    )


def _build_node_allocatable(idx: int) -> dict:
    """allocatable 计算。容量 = 100。"""
    total = 4 + (idx // 2) % 100 * 4        # 4-400Gi
    reserved = 1 + idx % 8                  # 1-8Gi
    correct = str(total - reserved)
    wrong = [str(total), str(total - reserved - 1), str(total + reserved)]
    return with_explain(fill(
        f"节点总内存 {total}Gi，kubelet 保留 {reserved}Gi，"
        f"allocatable 是多少 Gi？", correct),
        f"allocatable = 总容量 - 系统保留 = {total}-{reserved}={correct}。",
        topic="资源管理", goal="算节点可分配量",
        points=["allocatable = capacity - 保留", "kubelet 需要预留", "Pod 按 allocatable 调度"],
    )


def _build_affinity_type(idx: int) -> dict:
    """亲和性类型选择。容量 = 8。"""
    cases = [
        ("要求 Pod 分散到不同节点", "podAntiAffinity", "反亲和避免单点"),
        ("要求 Pod 集中在同一节点", "podAffinity", "亲和提高通信效率"),
        ("要求调度到带某标签的节点", "nodeAffinity", "节点亲和"),
        ("软性偏好而非强制", "preferredDuringSchedulingIgnoredDuringExecution",
         "preferred 是软约束"),
        ("必须满足否则不调度", "requiredDuringSchedulingIgnoredDuringExecution",
         "required 是硬约束"),
        ("按可用区均匀分布", "topologySpreadConstraints", "跨区分布"),
        ("容忍节点污点", "toleration", "污点容忍"),
        ("Pod 间共享存储时同节点", "podAffinity", "共享本地存储需同节点"),
    ]
    i = idx % len(cases)
    need, field, why = cases[i]
    wrong = [c[1] for c in cases if c[1] != field][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "affinity_type", idx),
        f"要「{need}」，应使用哪个字段？", field, wrong),
        f"{field} —— {why}。",
        topic="调度", goal="按场景选亲和性字段",
        points=["podAntiAffinity 分散", "nodeAffinity 选节点",
                "spreadConstraints 跨区", "preferred 软 required 硬"],
    )


def _build_taint_effect(idx: int) -> dict:
    """污点效果。容量 = 6。"""
    cases = [
        ("绝对不调度新 Pod，但不驱逐已有的", "NoSchedule", "NoSchedule 只影响新调度"),
        ("尽量不调度，实在不行也可以", "PreferNoSchedule", "软约束"),
        ("不调度新 Pod，并驱逐已有的", "NoExecute", "NoExecute 会驱逐"),
    ]
    i = idx % 3
    what, eff, why = cases[i]
    wrong = [c[1] for c in cases if c[1] != eff]
    return with_explain(choice(
        seeded(_SUBJECT, "taint_effect", idx),
        f"要「{what}」，污点效果应设？", eff, wrong),
        f"{eff} —— {why}。",
        topic="调度", goal="区分污点效果",
        points=["NoSchedule 只挡新的", "PreferNoSchedule 软约束",
                "NoExecute 会驱逐已有"],
    )


# ==========================================================================
# HPA / 副本数
# ==========================================================================
def _build_hpa_replicas(idx: int) -> dict:
    """HPA 计算目标副本数。容量 = 60 当前 × 20 目标 = 1200。"""
    cur = 2 + (idx // 20) % 60              # 2-61 副本
    target_pct = 30 + idx % 20 * 5          # 30-125%
    # 当前 CPU 使用率 = 目标的 2 倍（简化模型）
    cur_pct = target_pct * 2
    desired = max(1, round(cur * cur_pct / target_pct))
    correct = str(desired)
    wrong = [str(desired + 1), str(cur), str(max(1, desired - 1))]
    return with_explain(fill(
        f"当前 {cur} 个副本，CPU 使用率 {cur_pct}%，目标 {target_pct}%。"
        f"HPA 会把副本数调到多少？（取整）", correct),
        f"期望副本 = 当前 × 当前使用率 / 目标 = {cur}×{cur_pct}/{target_pct} = {desired}。",
        topic="资源管理", goal="算 HPA 目标副本数",
        points=["期望 = 当前 × 当前/目标", "向上取整", "受 min/max 限制"],
    )


def _build_replicas_scale(idx: int) -> dict:
    """扩容步数。容量 = 10。"""
    n = [2, 3, 4, 5, 6, 8, 10, 12, 15, 20][idx % 10]
    cur = 1
    correct = str(n - cur)
    return with_explain(fill(
        f"Deployment 当前 {cur} 个副本，要扩到 {n} 个，需要增加几个？",
        correct),
        f"{n} - {cur} = {correct} 个。",
        topic="工作负载", goal="算副本增减量",
        points=["副本数是目标值", "scale 直接设目标", "HPA 自动调整"],
    )


# ==========================================================================
# 探针
# ==========================================================================
def _build_probe_timeout(idx: int) -> dict:
    """探针总耗时估算。容量 = 40 间隔 × 40 阈值 = 1600。"""
    p = 1 + (idx // 40) % 40               # 1-40 秒
    f = 1 + idx % 40                        # 1-40 次
    correct = str(p * f)
    wrong = [str(p + f), str(p * f * 2), str(p)]
    return with_explain(fill(
        f"探针间隔 {p} 秒，失败阈值 {f}。从开始探测到判定失败最长需要多少秒？",
        correct),
        f"间隔 × 阈值 = {p}×{f}={correct} 秒（不含初始延迟）。",
        topic="探针", goal="算探针判定耗时",
        points=["间隔 × 阈值 = 总耗时", "还有 initialDelay", "timeoutSeconds 是单次超时"],
    )


def _build_probe_type(idx: int) -> dict:
    """探针类型选择。容量 = 8。"""
    cases = [
        ("HTTP 接口返回 200 即健康", "httpGet", "最常用"),
        ("TCP 端口能连上即可", "tcpSocket", "只测连接"),
        ("在容器内执行命令返回 0", "exec", "灵活但要有对应二进制"),
        ("容器启动很慢，避免被误杀", "startupProbe", "启动探针"),
        ("服务还没准备好接流量", "readinessProbe", "就绪探针"),
        ("进程卡死需要重启", "livenessProbe", "存活探针"),
        ("gRPC 服务健康检查", "grpc", "1.24+ 原生支持"),
        ("删除前优雅下线", "preStop", "preStop 钩子"),
    ]
    i = idx % len(cases)
    need, typ, why = cases[i]
    wrong = [c[1] for c in cases if c[1] != typ][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "probe_type", idx),
        f"要「{need}」，应使用？", typ, wrong),
        f"{typ} —— {why}。",
        topic="探针", goal="按场景选探针类型",
        points=["startup 防慢启动误杀", "readiness 控制流量",
                "liveness 决定重启", "preStop 优雅下线"],
    )


# ==========================================================================
# 标签与选择器
# ==========================================================================
def _build_selector_match(idx: int) -> dict:
    """标签是否匹配。容量 = 100 app × 20 env × 10 tier = 20000。"""
    apps = [f"svc{i:03d}" for i in range(100)]
    envs = ["prod", "staging", "dev", "test", "qa", "uat", "pre", "sand",
            "demo", "lab", "edge", "core", "dr", "backup", "temp",
            "blue", "green", "canary", "beta", "alpha"]
    tiers = ["front", "back", "data", "cache", "queue", "job",
             "cron", "proxy", "gw", "web"]
    ai, ei, ti = decompose(idx, [len(apps), len(envs), len(tiers)])
    a, e, t = apps[ai], envs[ei], tiers[ti]
    correct = f"app={a},env={e},tier={t}"
    wrong = [f"app={apps[(ai+1)%100]},env={e},tier={t}",
             f"app={a},env={envs[(ei+1)%20]},tier={t}",
             f"app={a},env={e}"]
    return with_explain(fill(
        f"Pod 标签是 `app={a}, env={e}, tier={t}`。"
        f"哪个选择器能选中它？（写完整匹配表达式）", correct),
        f"选择器必须包含 Pod 的全部标签（或至少是子集匹配）：{correct}。",
        topic="标签与命名空间", goal="写匹配的标签选择器",
        points=["选择器是 Pod 标签的子集", "键值必须都对", "matchLabels 是等值"],
    )


def _build_label_valid(idx: int) -> dict:
    """标签合法性。容量 = 8。"""
    cases = [
        ("app=web", "合法", "小写字母和等号"),
        ("App.Name/Version=1.0", "合法", "前缀是 DNS 子域，名字可含点"),
        ("app=", "合法", "空值是允许的"),
        ("app=web server", "不合法", "值不能含空格"),
        ("app=@web", "不合法", "值只能含字母数字和 -_. "),
        ("-app=web", "不合法", "名字不能以 - 开头"),
        ("app" * 40 + "=web", "不合法", "名字超过 63 字符"),
        ("example.com/app=web", "合法", "带前缀的合法写法"),
    ]
    i = idx % len(cases)
    label, valid, why = cases[i]
    wrong = ["不合法" if valid == "合法" else "合法", "视情况", "仅在某些命名空间"]
    wrong = [w for w in wrong if w != valid][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "label_valid", idx),
        f"标签 `{label}` 合法吗？", valid, wrong),
        f"{valid} —— {why}。值最多 63 字符，只能含字母数字和 -_. 。",
        topic="标签与命名空间", goal="判断标签是否合法",
        points=["值最多 63 字符", "只能含字母数字和 -_.", "前缀是 DNS 子域"],
    )


# ==========================================================================
# Service / 网络
# ==========================================================================
def _build_service_type(idx: int) -> dict:
    """Service 类型选择。容量 = 8。"""
    cases = [
        ("只在集群内部访问", "ClusterIP", "默认类型"),
        ("每个节点暴露同一端口", "NodePort", "30000-32767"),
        ("云上自动创建负载均衡", "LoadBalancer", "需要云厂商支持"),
        ("把外部域名纳入集群 DNS", "ExternalName", "CNAME 映射"),
        ("不分配 VIP，直接返回 Pod IP", "Headless（ClusterIP: None）", "用于 StatefulSet"),
        ("自建集群实现外部访问", "MetalLB + LoadBalancer", "软件 LB"),
        ("通过 host/path 路由 HTTP", "Ingress", "L7 路由"),
        ("让多个命名空间都能访问", "ClusterIP + ExternalName 组合", "跨 ns 访问"),
    ]
    i = idx % len(cases)
    need, typ, why = cases[i]
    wrong = [c[1] for c in cases if c[1] != typ][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "service_type", idx),
        f"要「{need}」，应使用哪种 Service？", typ, wrong),
        f"{typ} —— {why}。",
        topic="服务发现", goal="按场景选 Service 类型",
        points=["ClusterIP 是默认", "NodePort 范围 30000-32767",
                "LoadBalancer 需云支持", "Headless 用于有状态"],
    )


def _build_endpoints_count(idx: int) -> dict:
    """Endpoints 数量。容量 = 50 总数 × 50 未就绪 = 2500。"""
    # 必须保证 (pods, not_ready) 组合唯一：not_ready 取值域随 pods 变化，
    # 所以用三角数映射而不是各自取模（否则 pods=2 时 not_ready 被 min 截断，
    # 多组 idx 落到同一题 —— 实测被 check_capacity 抓到）。
    # 容量 2500 = Σ(2..51) 的近似，这里按 pods 递增、not_ready 在 0..pods 内遍历。
    # 严格三角枚举：pods 从 2 递增，每个 pods 占 (pods+1) 个槽位
    # （not_ready 取 0..pods），这样每个 (pods, not_ready) 组合唯一。
    # 容量 = Σ_{p=2}^{51}(p+1) = 1377，声明 1377。
    rem = idx
    pods = 2
    while rem >= pods + 1:
        rem -= pods + 1
        pods += 1
    not_ready = rem
    ready = pods - not_ready
    correct = str(ready)
    wrong = [str(pods), str(ready - 1), str(ready + 1)]
    return with_explain(fill(
        f"Service 选中 {pods} 个 Pod，其中 {not_ready} 个未就绪。"
        f"Endpoints 里有几个地址？", correct),
        f"只有 Ready 的 Pod 进 Endpoints → {ready} 个。",
        topic="服务发现", goal="理解 Endpoints 的生成规则",
        points=["只有 Ready 的进 Endpoints", "readiness 控制流量",
                "Endpoints 由控制器维护"],
    )


def _build_dns_name(idx: int) -> dict:
    """Service DNS 名。容量 = 200 服务 × 100 ns = 20000。"""
    svcs = [f"svc{i:03d}" for i in range(200)]
    nss = ["default", "prod", "dev", "test", "staging", "monitor",
           "logs", "ops", "app", "data"] + [f"ns{i:02d}" for i in range(90)]
    si, ni = decompose(idx, [len(svcs), len(nss)])
    s, n = svcs[si], nss[ni]
    correct = f"{s}.{n}.svc.cluster.local"
    wrong = [f"{s}.{n}.cluster.local", f"{s}.svc.{n}.local", f"{n}.{s}.svc.local"]
    return with_explain(fill(
        f"命名空间 {n} 里的 Service 叫 {s}，它的完整 DNS 名是？", correct),
        f"格式 服务.命名空间.svc.cluster.local → {correct}。",
        topic="服务发现", goal="写 Service 的 DNS 名",
        points=["格式 服务.ns.svc.cluster.local", "同 ns 可只用服务名", "svc 是固定段"],
    )


# ==========================================================================
# 存储
# ==========================================================================
def _build_access_mode(idx: int) -> dict:
    """访问模式选择。容量 = 8。"""
    cases = [
        ("单节点读写", "ReadWriteOnce", "本地存储默认"),
        ("多节点只读", "ReadOnlyMany", "只读共享"),
        ("多节点读写", "ReadWriteMany", "需要 NFS/Ceph"),
        ("多个 Pod 共享配置", "ReadOnlyMany", "配置文件只读共享"),
        ("数据库单实例", "ReadWriteOnce", "数据库通常不能多写"),
        ("日志采集多节点写", "ReadWriteMany", "NFS 场景"),
        ("只有本地磁盘", "ReadWriteOnce", "hostPath 只能单节点"),
        ("需要跨 AZ 共享", "ReadWriteMany", "云盘通常不支持 RWX"),
    ]
    i = idx % len(cases)
    need, mode, why = cases[i]
    wrong = [c[1] for c in cases if c[1] != mode][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "access_mode", idx),
        f"要「{need}」，应使用哪种访问模式？", mode, wrong),
        f"{mode} —— {why}。",
        topic="存储", goal="按场景选访问模式",
        points=["RWO 单节点读写", "ROX 多节点只读", "RWX 需网络存储"],
    )


def _build_reclaim(idx: int) -> dict:
    """回收策略。容量 = 4。"""
    cases = [
        ("PVC 删除后自动删 PV", "Delete", "云盘常用"),
        ("PVC 删除后保留 PV 和数据", "Retain", "重要数据"),
        ("PVC 删除后数据可被重新使用", "Recycle", "已废弃"),
        ("动态供给的默认策略", "Delete", "StorageClass 默认"),
    ]
    i = idx % len(cases)
    what, pol, why = cases[i]
    wrong = [c[1] for c in cases if c[1] != pol][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "reclaim", idx),
        f"要「{what}」，reclaimPolicy 应设？", pol, wrong),
        f"{pol} —— {why}。",
        topic="存储", goal="选回收策略",
        points=["Delete 自动删", "Retain 需手工清理", "Recycle 已废弃"],
    )


# ==========================================================================
# 资源计算
# ==========================================================================
def _build_total_requests(idx: int) -> dict:
    """多副本总 requests。容量 = 200 单 Pod × 50 副本 = 10000。"""
    r = 50 + (idx // 50) % 200 * 10       # 50-2040m
    p = 1 + idx % 50                       # 1-50 副本
    total = r * p
    correct = f"{total}m"
    wrong = [f"{r + p}m", f"{r}m", f"{total * 2}m"]
    return with_explain(fill(
        f"每个 Pod 请求 {r}m CPU，部署 {p} 个副本，总 requests 是多少 m？",
        correct),
        f"{r}×{p}={total}m。这是调度器要预留的总量。",
        topic="资源管理", goal="算多副本总请求",
        points=["总量 = 单个 × 副本", "调度按 requests", "超出会 Pending"],
    )


def _build_cpu_unit(idx: int) -> dict:
    """CPU 单位换算。容量 = 500（m 从 50 到 5000，步长 10）。"""
    m = 50 + idx * 10                     # 50-5040
    core = m / 1000
    correct = f"{core:g} 核"
    wrong = [f"{m} 核", f"{m / 100:g} 核", f"{core * 2:g} 核"]
    wrong = [w for w in wrong if w != correct][:3]
    return with_explain(fill(
        f"{m}m 的 CPU 等于多少个核心？（填「数字 核」）", correct),
        f"1000m = 1 核，{m}m = {core} 核。",
        topic="资源管理", goal="CPU 单位换算",
        points=["1000m = 1 核", "m 是 milli", "可写小数如 0.5"],
    )


def _build_memory_convert(idx: int) -> dict:
    """内存单位换算。容量 = 200（1-200Gi）。"""
    n = idx + 1
    src, dst = f"{n}Gi", f"{n * 1024}Mi"
    return with_explain(fill(
        f"{src} 等于多少？", dst),
        f"Gi 是 1024 进制，G 是 1000 进制。{src} = {dst}。",
        topic="资源管理", goal="内存单位换算",
        points=["Gi=1024Mi", "G=1000M", "推荐用 Gi/Mi"],
    )


def _build_pvc_size(idx: int) -> dict:
    """PVC 请求量。容量 = 200（1-200Gi）。"""
    n = idx + 1
    correct = f"{n}Gi"
    wrong = [f"{n}G", f"{n * 2}Gi", f"{n}GiB"]
    return with_explain(fill(
        f"要申请 {n}Gi 存储，PVC 的 resources.requests.storage 应写？",
        correct),
        f"写 {n}Gi。storage 字段在 resources.requests 下。",
        topic="存储", goal="写 PVC 容量请求",
        points=["字段是 resources.requests.storage", "用 Gi 不用 G", "扩容需 StorageClass 支持"],
    )


# ==========================================================================
# kubectl 命令
# ==========================================================================
def _build_kubectl_cmd(idx: int) -> dict:
    """kubectl 命令选择。容量 = 10。"""
    cases = [
        ("查看所有命名空间的 Pod", "kubectl get pods -A"),
        ("查看 Pod 为什么起不来", "kubectl describe pod <name>"),
        ("查看崩溃前的日志", "kubectl logs -p <pod>"),
        ("进入 Pod 执行命令", "kubectl exec -it <pod> -- sh"),
        ("把本地端口转发到 Pod", "kubectl port-forward <pod> 8080:80"),
        ("等待 Pod 就绪", "kubectl wait --for=condition=Ready pod/<name>"),
        ("导出资源 YAML", "kubectl get pod <name> -o yaml"),
        ("只改一个字段", "kubectl patch deployment <name> -p '...'"),
        ("强制删除卡住的 Pod", "kubectl delete pod <name> --grace-period=0 --force"),
        ("查看字段含义", "kubectl explain pod.spec"),
    ]
    i = idx % len(cases)
    need, cmd = cases[i]
    wrong = [c[1] for c in cases if c[1] != cmd][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "kubectl_cmd", idx),
        f"要「{need}」，应使用？", cmd, wrong),
        f"{cmd}。",
        topic="kubectl 命令", goal="按需求选 kubectl 命令",
        points=["describe 看事件", "logs -p 看崩溃前", "explain 是离线文档"],
    )


def _build_rollout_undo(idx: int) -> dict:
    """回滚到指定版本。容量 = 10。"""
    n = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10][idx % 10]
    correct = f"kubectl rollout undo deployment/app --to-revision={n}"
    wrong = [f"kubectl rollback deployment/app {n}",
             f"kubectl rollout undo deployment/app {n}",
             f"kubectl deploy undo app --revision {n}"]
    return with_explain(choice(
        seeded(_SUBJECT, "rollout_undo", idx),
        f"把 Deployment 回滚到第 {n} 个版本，应使用？", correct, wrong),
        f"rollout undo 加 --to-revision 指定版本号。",
        topic="kubectl 命令", goal="回滚到指定版本",
        points=["rollout undo 是回滚", "--to-revision 指定版本", "history 查版本"],
    )




# ==========================================================================
# 弱章补强：安全 / 升级维护
# ==========================================================================
def _build_rbac_verb(idx: int) -> dict:
    """RBAC 动词。容量 = 8。"""
    cases = [("get", "读取单个资源"), ("list", "列出资源"), ("watch", "监听变化"),
             ("create", "创建"), ("update", "更新（整体）"), ("patch", "部分更新"),
             ("delete", "删除"), ("deletecollection", "批量删除")]
    i = idx % len(cases)
    verb, meaning = cases[i]
    wrong = [c[1] for c in cases if c[1] != meaning][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "rbac_verb", idx),
        f"RBAC 里动词 {verb} 的作用是？", meaning, wrong),
        f"{verb} → {meaning}。",
        topic="安全", goal="记住 RBAC 动词",
        points=["get 单个 list 列表", "patch 部分更新", "watch 监听"],
    )


def _build_network_policy(idx: int) -> dict:
    """NetworkPolicy 规则。容量 = 8。"""
    cases = [("允许某标签的 Pod 访问", "ingress + podSelector"),
             ("允许某命名空间访问", "ingress + namespaceSelector"),
             ("允许某 IP 段访问", "ingress + ipBlock"),
             ("限制出站到某地址", "egress + ipBlock"),
             ("默认拒绝所有入站", "policyTypes: [Ingress] + 空 podSelector"),
             ("只允许 DNS 出站", "egress + port 53"),
             ("按端口放行", "ingress + ports"),
             ("拒绝某命名空间", "podSelector + namespaceSelector 组合")]
    i = idx % len(cases)
    need, rule = cases[i]
    wrong = [c[1] for c in cases if c[1] != rule][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "network_policy", idx),
        f"要「{need}」，NetworkPolicy 应写？", rule, wrong),
        f"{rule} —— {need}。",
        topic="安全", goal="写 NetworkPolicy 规则",
        points=["ingress 入站 egress 出站", "podSelector 选 Pod", "ipBlock 选网段"],
    )


def _build_secret_type(idx: int) -> dict:
    """Secret 类型。容量 = 6。"""
    cases = [("通用密钥", "Opaque"), ("Docker 仓库凭据", "kubernetes.io/dockerconfigjson"),
             ("TLS 证书", "kubernetes.io/tls"), ("服务账号令牌", "kubernetes.io/service-account-token"),
             ("SSH 认证", "kubernetes.io/ssh-auth"), ("基础认证", "kubernetes.io/basic-auth")]
    i = idx % len(cases)
    need, typ = cases[i]
    wrong = [c[1] for c in cases if c[1] != typ][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "secret_type", idx),
        f"要存{need}，Secret 的 type 应是？", typ, wrong),
        f"{typ} —— {need}。",
        topic="安全", goal="选对 Secret 类型",
        points=["Opaque 是通用", "tls 存证书", "dockerconfigjson 存镜像仓库凭据"],
    )


def _build_security_context(idx: int) -> dict:
    """安全上下文字段。容量 = 8。"""
    cases = [("禁止容器提权", "allowPrivilegeEscalation: false"),
             ("只读根文件系统", "readOnlyRootFilesystem: true"),
             ("以非 root 运行", "runAsNonRoot: true"),
             ("指定运行用户", "runAsUser: 1000"),
             ("去掉所有 capability", "capabilities: drop: [ALL]"),
             ("禁止特权模式", "privileged: false"),
             ("指定 SELinux 类型", "seLinuxOptions"),
             ("限制进程数", "procMount: Default")]
    i = idx % len(cases)
    need, field = cases[i]
    wrong = [c[1] for c in cases if c[1] != field][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "security_context", idx),
        f"要「{need}」，securityContext 应设？", field, wrong),
        f"{field} —— {need}。",
        topic="安全", goal="配 Pod 安全上下文",
        points=["allowPrivilegeEscalation 防提权", "runAsNonRoot 防 root",
                "drop ALL 去能力"],
    )


def _build_upgrade_strategy(idx: int) -> dict:
    """升级策略。容量 = 6。"""
    cases = [("逐个替换 Pod", "RollingUpdate"), ("全部停掉再启动", "Recreate"),
             ("蓝绿部署", "两个 Deployment 切换 Service"), ("金丝雀发布", "按比例切流量"),
             ("原地升级", "kubectl rollout restart"), ("回滚", "kubectl rollout undo")]
    i = idx % len(cases)
    need, strat = cases[i]
    wrong = [c[1] for c in cases if c[1] != strat][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "upgrade_strategy", idx),
        f"要「{need}」，应使用？", strat, wrong),
        f"{strat} —— {need}。",
        topic="升级维护", goal="选部署策略",
        points=["RollingUpdate 是默认", "Recreate 有停机", "金丝雀按比例"],
    )


def _build_rolling_param(idx: int) -> dict:
    """滚动更新参数。容量 = 6。"""
    cases = [("最多不可用 1 个", "maxUnavailable: 1"),
             ("最多超出 25%", "maxSurge: 25%"),
             ("一次只更新一个", "maxSurge: 1, maxUnavailable: 0"),
             ("允许一半不可用", "maxUnavailable: 50%"),
             ("查看更新进度", "kubectl rollout status"),
             ("暂停更新", "kubectl rollout pause")]
    i = idx % len(cases)
    need, param = cases[i]
    wrong = [c[1] for c in cases if c[1] != param][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "rolling_param", idx),
        f"要「{need}」，应设？", param, wrong),
        f"{param} —— {need}。",
        topic="升级维护", goal="配滚动更新参数",
        points=["maxUnavailable 允许不可用数", "maxSurge 允许超出数", "0 最安全最慢"],
    )


def _build_version_skew(idx: int) -> dict:
    """版本偏差规则。容量 = 1（规则题）。"""
    return with_explain(fill(
        "kube-apiserver、kube-controller-manager、kube-scheduler 的版本最多比 "
        "kubelet 新几个小版本？（填数字）", "1"),
        "控制面组件最多比 kubelet 新 1 个小版本。kubelet 可以比控制面旧 3 个版本。",
        topic="升级维护", goal="记住版本偏差规则",
        points=["控制面最多新 1 个版本", "kubelet 最多旧 3 个版本", "升级从控制面开始"],
    )


def _build_drain_evict(idx: int) -> dict:
    """节点维护命令。容量 = 6。"""
    cases = [("排空节点（驱逐 Pod）", "kubectl drain <node>"),
             ("标记节点不可调度", "kubectl cordon <node>"),
             ("恢复调度", "kubectl uncordon <node>"),
             ("强制排空（含 DaemonSet）", "kubectl drain <node> --force"),
             ("忽略本地存储检查", "kubectl drain <node> --delete-emptydir-data"),
             ("查看节点状态", "kubectl describe node <node>")]
    i = idx % len(cases)
    need, cmd = cases[i]
    wrong = [c[1] for c in cases if c[1] != cmd][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "drain_evict", idx),
        f"要「{need}」，应使用？", cmd, wrong),
        f"{cmd}。cordon 只禁止新调度，drain 会驱逐。",
        topic="升级维护", goal="节点维护命令",
        points=["cordon 禁止新调度", "drain 驱逐已有", "uncordon 恢复"],
    )


# ==========================================================================
# 注册
# ==========================================================================
FAMILIES = [
    GenFamily(6, "qos", "资源管理", "按配置判 QoS 等级",
              ["两者相等是 Guaranteed", "都没有是 BestEffort", "其余是 Burstable"],
              8, 2, 5, _build_qos, variant_dim=20),
    GenFamily(6, "oom_order", "资源管理", "判断驱逐顺序",
              ["BestEffort 最先", "同级按超出比例", "Guaranteed 最后"],
              6, 3, 6, _build_oom_order, variant_dim=20),
    GenFamily(10, "schedule_feasible", "调度", "判断资源是否够调度",
              ["调度只看 requests", "不看 limits", "剩余 = 总量 - 已分配"],
              8, 2, 3600, _build_schedule_feasible, variant_dim=20),
    GenFamily(6, "node_allocatable", "资源管理", "算节点可分配量",
              ["allocatable = capacity - 保留", "kubelet 需预留", "按 allocatable 调度"],
              6, 2, 100, _build_node_allocatable, variant_dim=20),
    GenFamily(10, "affinity_type", "调度", "按场景选亲和性字段",
              ["podAntiAffinity 分散", "nodeAffinity 选节点", "spread 跨区"],
              6, 3, 8, _build_affinity_type, variant_dim=20),
    GenFamily(10, "taint_effect", "调度", "区分污点效果",
              ["NoSchedule 只挡新的", "PreferNoSchedule 软约束", "NoExecute 驱逐"],
              5, 2, 3, _build_taint_effect, variant_dim=20),
    GenFamily(6, "hpa_replicas", "资源管理", "算 HPA 目标副本数",
              ["期望 = 当前 × 当前/目标", "向上取整", "受 min/max 限制"],
              7, 4, 1200, _build_hpa_replicas, variant_dim=20),
    GenFamily(1, "replicas_scale", "工作负载", "算副本增减量",
              ["副本数是目标值", "scale 设目标", "HPA 自动调整"],
              4, 1, 10, _build_replicas_scale, variant_dim=20),
    GenFamily(5, "probe_timeout", "探针", "算探针判定耗时",
              ["间隔 × 阈值 = 总耗时", "还有 initialDelay", "timeout 是单次"],
              6, 2, 1600, _build_probe_timeout, variant_dim=20),
    GenFamily(5, "probe_type", "探针", "按场景选探针类型",
              ["startup 防慢启动误杀", "readiness 控流量", "liveness 决定重启"],
              6, 2, 8, _build_probe_type, variant_dim=20),
    GenFamily(2, "selector_match", "标签与命名空间", "写匹配的标签选择器",
              ["选择器是标签的子集", "键值必须都对", "matchLabels 是等值"],
              6, 2, 20000, _build_selector_match, variant_dim=20),
    GenFamily(2, "label_valid", "标签与命名空间", "判断标签是否合法",
              ["值最多 63 字符", "只能含字母数字和 -_.", "前缀是 DNS 子域"],
              5, 2, 8, _build_label_valid, variant_dim=20),
    GenFamily(4, "service_type", "服务发现", "按场景选 Service 类型",
              ["ClusterIP 是默认", "NodePort 30000-32767", "Headless 用于有状态"],
              7, 2, 8, _build_service_type, variant_dim=20),
    GenFamily(4, "endpoints_count", "服务发现", "理解 Endpoints 生成规则",
              ["只有 Ready 的进", "readiness 控制流量", "控制器维护"],
              6, 2, 1377, _build_endpoints_count, variant_dim=20),
    GenFamily(4, "dns_name", "服务发现", "写 Service 的 DNS 名",
              ["服务.ns.svc.cluster.local", "同 ns 可只用服务名", "svc 是固定段"],
              5, 2, 20000, _build_dns_name, variant_dim=20),
    GenFamily(7, "access_mode", "存储", "按场景选访问模式",
              ["RWO 单节点读写", "ROX 多节点只读", "RWX 需网络存储"],
              6, 2, 8, _build_access_mode, variant_dim=20),
    GenFamily(7, "reclaim", "存储", "选回收策略",
              ["Delete 自动删", "Retain 需手工清理", "Recycle 已废弃"],
              4, 2, 4, _build_reclaim, variant_dim=20),
    GenFamily(6, "total_requests", "资源管理", "算多副本总请求",
              ["总量 = 单个 × 副本", "调度按 requests", "超出会 Pending"],
              5, 1, 10000, _build_total_requests, variant_dim=20),
    GenFamily(6, "cpu_unit", "资源管理", "CPU 单位换算",
              ["1000m = 1 核", "m 是 milli", "可写小数"],
              5, 1, 500, _build_cpu_unit, variant_dim=20),
    GenFamily(6, "memory_convert", "资源管理", "内存单位换算",
              ["Gi=1024Mi", "G=1000M", "推荐 Gi/Mi"],
              5, 1, 200, _build_memory_convert, variant_dim=20),
    GenFamily(7, "pvc_size", "存储", "写 PVC 容量请求",
              ["字段在 requests 下", "用 Gi 不用 G", "扩容需支持"],
              4, 2, 200, _build_pvc_size, variant_dim=20),
    GenFamily(3, "kubectl_cmd", "kubectl 命令", "按需求选 kubectl 命令",
              ["describe 看事件", "logs -p 看崩溃前", "explain 是离线文档"],
              8, 1, 10, _build_kubectl_cmd, variant_dim=20),
    GenFamily(3, "rollout_undo", "kubectl 命令", "回滚到指定版本",
              ["rollout undo 是回滚", "--to-revision 指定版本", "history 查版本"],
              5, 3, 10, _build_rollout_undo, variant_dim=20),
    GenFamily(8, "rbac_verb", "安全", "记住 RBAC 动词",
              ["get 单个 list 列表", "patch 部分更新", "watch 监听"],
              7, 2, 8, _build_rbac_verb, variant_dim=20),
    GenFamily(8, "network_policy", "安全", "写 NetworkPolicy 规则",
              ["ingress 入站 egress 出站", "podSelector 选 Pod", "ipBlock 选网段"],
              7, 3, 8, _build_network_policy, variant_dim=20),
    GenFamily(8, "secret_type", "安全", "选对 Secret 类型",
              ["Opaque 是通用", "tls 存证书", "dockerconfigjson 存仓库凭据"],
              6, 2, 6, _build_secret_type, variant_dim=20),
    GenFamily(8, "security_context", "安全", "配 Pod 安全上下文",
              ["allowPrivilegeEscalation 防提权", "runAsNonRoot 防 root", "drop ALL 去能力"],
              7, 3, 8, _build_security_context, variant_dim=20),
    GenFamily(9, "upgrade_strategy", "升级维护", "选部署策略",
              ["RollingUpdate 是默认", "Recreate 有停机", "金丝雀按比例"],
              7, 3, 6, _build_upgrade_strategy, variant_dim=20),
    GenFamily(9, "rolling_param", "升级维护", "配滚动更新参数",
              ["maxUnavailable 允许不可用数", "maxSurge 允许超出数", "0 最安全最慢"],
              7, 3, 6, _build_rolling_param, variant_dim=20),
    GenFamily(9, "version_skew", "升级维护", "记住版本偏差规则",
              ["控制面最多新 1 个版本", "kubelet 最多旧 3 个版本", "升级从控制面开始"],
              5, 4, 1, _build_version_skew, variant_dim=20),
    GenFamily(9, "drain_evict", "升级维护", "节点维护命令",
              ["cordon 禁止新调度", "drain 驱逐已有", "uncordon 恢复"],
              6, 2, 6, _build_drain_evict, variant_dim=20),
]


TARGET = 22000   # 与其他科区分开（原统一 20000 会让各科总量撞车）
#: 注册时实测真实容量（手写容量必有偏差，实测不会）
finalize(FAMILIES)
