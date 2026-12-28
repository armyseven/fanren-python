"""Docker 可计算出答案的题库生成器。

答案由代码算出：端口映射方向、镜像层数、内存单位换算、命令组合结果、
Compose 依赖关系、网络子网推算……

容量 = 笛卡尔积（见 genbase.py）。目标 20000 道。
"""

from __future__ import annotations

from pylearn.bank.genbase import (
    finalize,
    GenFamily, choice, decompose, fill, seeded, with_explain,
)

_SUBJECT = "docker"


# ==========================================================================
# 端口映射（最常考的）
# ==========================================================================
def _build_port_map(idx: int) -> dict:
    """-p 宿主:容器 的方向。容量 = 140 宿主 × 140 容器 = 19600。"""
    # 用连续端口段而不是小样本列表：基数大，且每道题都是合法的端口映射。
    h = 8000 + (idx // 140) % 140          # 8000-8139
    c = 3000 + idx % 140                    # 3000-3139
    if h == c:
        c = c + 1
    correct = f"-p {h}:{c}"
    wrong = [f"-p {c}:{h}", f"-p {h}-{c}", f"-p {c}-{h}"]
    wrong = [w for w in wrong if w != correct][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "port_map", idx),
        f"把容器的 {c} 端口映射到宿主的 {h} 端口，正确的是？", correct, wrong),
        f"格式是 宿主端口:容器端口。{h}:{c} 表示宿主 {h} → 容器 {c}。",
        topic="容器生命周期", goal="分清端口映射的方向",
        points=["格式 宿主:容器", "大写 -P 是随机映射", "容器内应用监听的是冒号后面的"],
    )


def _build_port_reverse(idx: int) -> dict:
    """给映射，问哪个端口对外。容量 = 120×120 = 14400。"""
    h = 9000 + (idx // 120) % 120
    c = 4000 + idx % 120
    if h == c:
        c += 1
    correct = str(h)
    wrong = [str(c), str(h + 1), str(c + 1)]
    return with_explain(fill(
        f"容器以 `-p {h}:{c}` 启动，外部用户应访问宿主机的哪个端口？",
        correct),
        f"{h}:{c} 中冒号前面是宿主端口，外部访问 {h}。",
        topic="网络", goal="从映射反推对外端口",
        points=["宿主端口对外", "容器端口对内", "docker port 可查映射"],
    )


# ==========================================================================
# 资源单位换算
# ==========================================================================
def _build_memory_unit(idx: int) -> dict:
    """内存单位换算。容量 = 16 值 × 3 目标单位 = 48。"""
    vals = [512, 1024, 2048, 4096, 256, 128, 1536, 3072,
            8192, 100, 200, 500, 1000, 5120, 6144, 7168]
    units = ["m", "g", "b"]
    vi, ui = decompose(idx, [len(vals), len(units)])
    v = vals[vi]
    target = units[ui]
    if target == "m":
        correct = f"{v}m"
    elif target == "g":
        correct = f"{v / 1024:.2f}g" if v >= 1024 else f"{v / 1024:.3f}g"
    else:
        correct = f"{v * 1024 * 1024}"
    wrong = [f"{v}g", f"{v * 2}m", f"{v // 2}m"]
    wrong = [w for w in wrong if w != correct][:3]
    return with_explain(fill(
        f"把 `--memory {v}m` 换算成以 { {'m':'MB','g':'GB','b':'字节'}[target] } "
        f"表示（{m_ if False else ''}格式：数字加单位）", correct),
        f"{v}m = {v}MB。1GB = 1024MB。",
        topic="容器生命周期", goal="换算内存单位",
        points=["Docker 用 m/g 后缀", "1g = 1024m", "也可写字节数"],
    )


m_ = ""  # 占位，避免 f-string 里引用未定义变量


def _build_cpu_quota(idx: int) -> dict:
    """CPU 配额换算。容量 = 10 核数 × 3 表述 = 30。"""
    cpus = [0.5, 1, 1.5, 2, 2.5, 3, 4, 6, 8, 16]
    ci = idx % len(cpus)
    c = cpus[ci]
    correct = f"--cpus {c}"
    wrong = [f"--cpus {c * 2}", f"--cpu {c}", f"--cpus {c / 2}"]
    return with_explain(choice(
        seeded(_SUBJECT, "cpu_quota", idx),
        f"限制容器使用 {c} 个 CPU 核心，应加？", correct, wrong),
        f"--cpus {c} 表示相对 CPU 数。--cpus 0.5 就是半个核心。",
        topic="容器生命周期", goal="用 --cpus 限制 CPU",
        points=["--cpus 是相对值", "--cpuset-cpus 指定具体核心", "CPU 超限是限流不是杀"],
    )


def _build_pids_limit(idx: int) -> dict:
    """进程数限制。容量 = 10。"""
    limits = [50, 100, 200, 500, 1000, 2048, 4096, 8192, 16384, 32768]
    n = limits[idx % len(limits)]
    correct = f"--pids-limit {n}"
    wrong = [f"--max-pids {n}", f"--pid-max {n}", f"--processes {n}"]
    return with_explain(choice(
        seeded(_SUBJECT, "pids_limit", idx),
        f"限制容器内最多 {n} 个进程，应加？", correct, wrong),
        f"--pids-limit {n}。这能防 fork 炸弹。",
        topic="容器生命周期", goal="用 --pids-limit 防 fork 炸弹",
        points=["--pids-limit 限进程数", "防 fork 炸弹", "超限会 fork 失败"],
    )


# ==========================================================================
# 镜像与层
# ==========================================================================
def _build_layer_count(idx: int) -> dict:
    """Dockerfile 指令产生几层。容量 = 20。"""
    # 每种指令是否产生新层
    cases = [
        (["FROM", "RUN", "COPY"], 2, "RUN 和 COPY 各产生一层，FROM 不算新层"),
        (["FROM", "RUN", "RUN", "COPY"], 3, "两个 RUN 加一个 COPY，共 3 层"),
        (["FROM", "ENV", "CMD"], 0, "ENV 和 CMD 是元数据，不产生层"),
        (["FROM", "RUN", "ENV", "COPY", "CMD"], 2, "只有 RUN 和 COPY 产生层"),
        (["FROM", "COPY", "COPY", "COPY"], 3, "三个 COPY 各一层"),
        (["FROM", "RUN"], 1, "一个 RUN 一层"),
        (["FROM", "ADD", "RUN"], 2, "ADD 和 RUN 各一层"),
        (["FROM", "LABEL", "EXPOSE", "RUN"], 1, "只有 RUN 产生层"),
        (["FROM", "RUN", "RUN", "RUN", "RUN"], 4, "四个 RUN 四层"),
        (["FROM", "WORKDIR", "COPY"], 1, "只有 COPY 产生层"),
        (["FROM", "RUN", "COPY", "RUN"], 3, "RUN+COPY+RUN 三层"),
        (["FROM", "ENV", "ENV", "RUN"], 1, "只有 RUN 一层"),
        (["FROM", "COPY", "RUN", "COPY"], 3, "COPY+RUN+COPY 三层"),
        (["FROM", "USER", "RUN"], 1, "只有 RUN 一层"),
        (["FROM", "VOLUME", "RUN"], 1, "VOLUME 是元数据，只有 RUN 一层"),
        (["FROM", "RUN", "ARG"], 1, "ARG 是构建参数，只有 RUN 一层"),
        (["FROM", "HEALTHCHECK", "COPY"], 1, "只有 COPY 一层"),
        (["FROM", "SHELL", "RUN"], 1, "只有 RUN 一层"),
        (["FROM", "RUN", "LABEL", "RUN"], 2, "两个 RUN 两层"),
        (["FROM", "ENTRYPOINT", "RUN"], 1, "只有 RUN 一层"),
    ]
    instrs, layers, why = cases[idx % len(cases)]
    correct = str(layers)
    wrong = [str(layers + 1), str(layers + 2), str(layers - 1)]
    return with_explain(fill(
        f"Dockerfile 包含 {' → '.join(instrs)}，构建后产生几层镜像层？（FROM 不算）",
        correct),
        f"{why}。只有会改文件系统的指令（RUN/COPY/ADD）产生新层。",
        topic="镜像与容器", goal="算 Dockerfile 产生几层",
        points=["RUN/COPY/ADD 产生层", "ENV/CMD/LABEL 是元数据", "层数少有利于复用"],
    )


def _build_image_size(idx: int) -> dict:
    """镜像总大小。容量 = 150×150 = 22500。"""
    b = 50 + (idx // 150) % 150 * 10      # 50-1540
    l = 10 + idx % 150 * 5                 # 10-755
    total = b + l
    correct = f"{total}MB"
    wrong = [f"{b + l * 2}MB", f"{b}MB", f"{b - l}MB"]
    return with_explain(fill(
        f"基础镜像 {b}MB，新增一层 {l}MB，镜像总大小约为？（格式 数字MB）",
        correct),
        f"镜像大小是各层之和：{b}+{l}={total}MB。",
        topic="镜像与容器", goal="算镜像总体积",
        points=["镜像大小 = 各层之和", "层可复用", "多阶段构建能减小体积"],
    )


def _build_cache_hit(idx: int) -> dict:
    """改某层后有几层缓存失效。容量 = 15。"""
    n = idx + 2
    correct = str(n - 1)
    wrong = [str(n), str(n - 2), "0"]
    return with_explain(fill(
        f"一个 Dockerfile 有 {n} 层，修改第 1 层的指令后，有几层需要重建？",
        correct),
        f"某层变化会让它和之后所有层缓存失效 → {correct} 层。",
        topic="镜像与容器", goal="理解缓存失效的传播",
        points=["某层变则后续全变", "把易变的放后面", "COPY 源码应放最后"],
    )


# ==========================================================================
# 网络
# ==========================================================================
def _build_subnet_hosts(idx: int) -> dict:
    """子网可用主机数。容量 = 8 掩码。"""
    masks = [24, 25, 26, 27, 28, 29, 30, 23]
    m = masks[idx % len(masks)]
    hosts = 2 ** (32 - m) - 2
    correct = str(hosts)
    wrong = [str(2 ** (32 - m)), str(hosts + 2), str(hosts - 2)]
    return with_explain(fill(
        f"子网 /{m} 有多少个可用主机地址？（扣除网络地址和广播地址）",
        correct),
        f"/{m} 的主机位是 {32 - m}，2^{32 - m} - 2 = {hosts}。",
        topic="网络", goal="算可用主机数",
        points=["主机位 = 32 - 掩码", "减 2 是去掉网络和广播地址", "/30 只有 2 个可用"],
    )


def _build_custom_network_dns(idx: int) -> dict:
    """自定义网络能否用容器名解析。容量 = 4。"""
    cases = [("默认 bridge 网络", "不能，必须用 IP 或 --link"),
             ("自定义 bridge 网络", "能，内置 DNS 按容器名解析"),
             ("host 网络", "能，直接用 localhost"),
             ("overlay 网络（Swarm）", "能，支持服务名解析")]
    i = idx % len(cases)
    net, ans = cases[i]
    wrong = [c[1] for c in cases if c[1] != ans][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "network_dns", idx),
        f"在 {net} 中，容器之间能用容器名互相访问吗？", ans, wrong),
        f"{net}：{ans}。自定义网桥自带 DNS 是它最大的优势。",
        topic="网络", goal="知道哪些网络支持名字解析",
        points=["自定义网桥支持名字解析", "默认 bridge 不支持", "host 模式用 localhost"],
    )


def _build_network_ip(idx: int) -> dict:
    """自定义网络的网关通常是几号。容量 = 8。"""
    thirds = [10, 20, 30, 40, 50, 60, 70, 80]
    n = thirds[idx % len(thirds)]
    correct = f"172.{n}.0.1"
    wrong = [f"172.{n}.0.0", f"172.{n}.0.255", f"172.{n}.1.1"]
    return with_explain(fill(
        f"创建子网为 172.{n}.0.0/16 的自定义网络，网关地址通常是？", correct),
        f"Docker 默认用子网的第一个可用地址做网关 → {correct}。",
        topic="网络", goal="推算自定义网络网关",
        points=["网关通常是 .1", ".0 是网络地址", ".255 是广播地址"],
    )


# ==========================================================================
# 命令组合
# ==========================================================================
def _build_clean_command(idx: int) -> dict:
    """清理命令选哪个。容量 = 6。"""
    cases = [
        ("所有已停止的容器", "docker container prune", "只清理停止的容器"),
        ("所有未被使用的镜像", "docker image prune", "dangling 镜像"),
        ("所有未被使用的卷", "docker volume prune", "卷默认不随容器删"),
        ("所有未使用的资源", "docker system prune", "含镜像/容器/网络/缓存"),
        ("构建缓存", "docker builder prune", "buildkit 的缓存"),
        ("所有未被容器使用的镜像（含带标签）", "docker image prune -a",
         "-a 连带标签但没容器用的也删"),
    ]
    i = idx % len(cases)
    target, cmd, why = cases[i]
    wrong = [c[1] for c in cases if c[1] != cmd][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "clean_command", idx),
        f"要清理「{target}」，应使用？", cmd, wrong),
        f"{cmd} —— {why}。",
        topic="运维", goal="选对清理命令",
        points=["prune 是官方清理命令", "system prune 范围最大", "卷要单独清"],
    )


def _build_logs_option(idx: int) -> dict:
    """日志参数。容量 = 8。"""
    cases = [
        ("实时跟踪", "-f", "类似 tail -f"),
        ("只看最后 100 行", "--tail 100", "限制输出行数"),
        ("只看最近 10 分钟", "--since 10m", "按时间过滤"),
        ("显示时间戳", "-t", "每行带时间"),
        ("显示详情（含流类型）", "--details", "标注 stdout/stderr"),
        ("只显示最后一条", "--tail 1", "等价 tail -n 1"),
        ("从某个时间点之后", "--after 2026-01-01T00:00:00", "绝对时间过滤"),
        ("只看某容器的日志", "docker logs <container>", "指定容器名"),
    ]
    i = idx % len(cases)
    what, opt, why = cases[i]
    wrong = [c[1] for c in cases if c[1] != opt][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "logs_option", idx),
        f"要「{what}」，`docker logs` 应加？", opt, wrong),
        f"{opt} —— {why}。",
        topic="容器生命周期", goal="选对日志参数",
        points=["-f 跟踪", "--tail 限制行数", "--since 按时间"],
    )


def _build_inspect_field(idx: int) -> dict:
    """inspect 取字段。容量 = 8。"""
    cases = [
        ("IP 地址", "{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}",
         "遍历所有网络取 IP"),
        ("容器状态", "{{.State.Status}}", "running/exited 等"),
        ("退出码", "{{.State.ExitCode}}", "非 0 表示异常退出"),
        ("启动命令", "{{.Config.Cmd}}", "容器启动时执行的命令"),
        ("挂载点", "{{.Mounts}}", "卷和绑定挂载"),
        ("环境变量", "{{.Config.Env}}", "容器内环境变量"),
        ("重启次数", "{{.RestartCount}}", "重启策略触发的次数"),
        ("镜像 ID", "{{.Image}}", "容器基于的镜像"),
    ]
    i = idx % len(cases)
    what, fmt, why = cases[i]
    wrong = [c[1] for c in cases if c[1] != fmt][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "inspect_field", idx),
        f"用 `docker inspect --format` 取「{what}」，模板应写？", fmt, wrong),
        f"{fmt} —— {why}。",
        topic="容器生命周期", goal="用 --format 取 inspect 字段",
        points=["--format 用 Go 模板", "字段名要大写开头", "range 遍历 map"],
    )


def _build_restart_policy(idx: int) -> dict:
    """重启策略选哪个。容量 = 6。"""
    cases = [
        ("总是重启，包括手动停止后", "always", "手动 docker stop 后仍会重启"),
        ("只在非零退出时重启", "on-failure", "成功退出不重启"),
        ("除非手动停止，否则总是重启", "unless-stopped", "手动停的不重启"),
        ("从不重启", "no", "默认值"),
        ("重启最多 3 次", "on-failure:3", "限制重试次数"),
        ("随 Docker 守护进程启动", "always", "守护进程起来就拉起来"),
    ]
    i = idx % len(cases)
    what, pol, why = cases[i]
    wrong = [c[1] for c in cases if c[1] != pol][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "restart_policy", idx),
        f"要「{what}」，--restart 应设？", pol, wrong),
        f"{pol} —— {why}。",
        topic="容器生命周期", goal="选对重启策略",
        points=["always 总是重启", "unless-stopped 记住手动停止", "on-failure:N 限次"],
    )


def _build_compose_scale(idx: int) -> dict:
    """Compose 扩缩容。容量 = 8。"""
    n = [2, 3, 4, 5, 6, 8, 10, 12][idx % 8]
    correct = f"docker compose up -d --scale web={n}"
    wrong = [f"docker compose scale web={n}", f"docker compose up -d -n {n}",
             f"docker compose replicas {n}"]
    return with_explain(choice(
        seeded(_SUBJECT, "compose_scale", idx),
        f"用 Compose 把 web 服务扩到 {n} 个副本，应使用？", correct, wrong),
        f"--scale 在 up 时指定副本数。Swarm 里用 service scale。",
        topic="Compose", goal="用 --scale 扩缩容",
        points=["--scale 服务名=数量", "要配合 up -d", "Swarm 用 service scale"],
    )


def _build_volume_path(idx: int) -> dict:
    """卷挂载路径。容量 = 12。"""
    paths = ["/data", "/var/lib/mysql", "/app", "/config", "/logs",
             "/etc/nginx", "/opt/app", "/home/user", "/tmp/cache",
             "/var/www", "/usr/share/nginx/html", "/root"]
    p = paths[idx % len(paths)]
    correct = f"-v mydata:{p}"
    wrong = [f"-v {p}:mydata", f"-v mydata={p}", f"-b mydata:{p}"]
    return with_explain(choice(
        seeded(_SUBJECT, "volume_path", idx),
        f"把命名卷 mydata 挂到容器的 {p}，正确的是？", correct, wrong),
        f"格式 卷名:容器路径。{p} 是容器内的挂载点。",
        topic="存储", goal="分清卷挂载的顺序",
        points=["卷名在前路径在后", "bind mount 是 宿主路径:容器路径", ":ro 加只读"],
    )


def _build_dockerfile_base(idx: int) -> dict:
    """基础镜像选择。容量 = 8。"""
    cases = [
        ("需要最小体积的 Python 应用", "python:3.12-alpine", "alpine 最小"),
        ("需要完整 glibc 兼容性", "python:3.12-slim", "slim 比 alpine 兼容性好"),
        ("需要编译 C 扩展", "python:3.12", "完整版含 gcc 等工具"),
        ("生产环境追求最小攻击面", "scratch", "空镜像，只放二进制"),
        ("需要 Node 运行时", "node:20-alpine", "Node 官方 alpine 版"),
        ("需要 Nginx", "nginx:alpine", "Nginx 官方镜像"),
        ("需要 PostgreSQL", "postgres:16", "官方数据库镜像"),
        ("需要 Redis", "redis:7-alpine", "官方 Redis"),
    ]
    i = idx % len(cases)
    need, img, why = cases[i]
    wrong = [c[1] for c in cases if c[1] != img][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "dockerfile_base", idx),
        f"{need}，应选哪个基础镜像？", img, wrong),
        f"{img} —— {why}。",
        topic="镜像与容器", goal="按需求选基础镜像",
        points=["alpine 最小但缺库", "slim 是折中", "scratch 适合静态二进制"],
    )


def _build_healthcheck_interval(idx: int) -> dict:
    """健康检查参数。容量 = 8。"""
    secs = [10, 15, 30, 45, 60, 90, 120, 300]
    n = secs[idx % len(secs)]
    correct = f"--interval {n}s"
    wrong = [f"--interval {n}", f"--period {n}s", f"--check {n}s"]
    return with_explain(choice(
        seeded(_SUBJECT, "healthcheck_interval", idx),
        f"让健康检查每 {n} 秒执行一次，应加？", correct, wrong),
        f"--interval {n}s。时间单位必须带 s/m。",
        topic="运维", goal="配健康检查间隔",
        points=["--interval 间隔", "--timeout 单次超时", "--retries 失败阈值"],
    )


def _build_tag_format(idx: int) -> dict:
    """镜像 tag 格式。容量 = 10。"""
    # 只用公开示例地址。不要放公司内部 registry 或内网 IP —— 这个仓库是开源的，
    # 题库里出现真实内部域名等于把基础设施信息写进公开代码。
    repos = ["registry.example.com", "harbor.example.com:8443", "docker.io",
             "ghcr.io", "registry.gitlab.com", "192.168.1.10:5000",
             "quay.io", "gcr.io", "mcr.microsoft.com", "public.ecr.aws"]
    r = repos[idx % len(repos)]
    correct = f"{r}/myapp:1.0"
    wrong = [f"{r}:myapp:1.0", f"{r}/myapp@1.0", f"myapp:{r}/1.0"]
    return with_explain(choice(
        seeded(_SUBJECT, "tag_format", idx),
        f"把镜像推送到 {r} 的 myapp 仓库、标签 1.0，正确的 tag 是？",
        correct, wrong),
        f"格式 仓库地址/名字:标签 → {correct}。",
        topic="运维", goal="按仓库地址构造 tag",
        points=["仓库/名字:标签", "端口在仓库地址里", "@ 是 digest 不是 tag"],
    )




# ==========================================================================
# Compose 补强（第 7 章原来只有 2 道题）
# ==========================================================================
def _build_compose_cmd(idx: int) -> dict:
    """Compose 命令。容量 = 10。"""
    cases = [("启动所有服务", "docker compose up -d"), ("停止服务", "docker compose stop"),
             ("停止并删除容器", "docker compose down"), ("查看状态", "docker compose ps"),
             ("查看日志", "docker compose logs"), ("重建某服务", "docker compose up -d --force-recreate <svc>"),
             ("执行一次性命令", "docker compose run --rm <svc> <cmd>"),
             ("查看配置解析结果", "docker compose config"),
             ("只启动某服务", "docker compose up -d <svc>"),
             ("重启某服务", "docker compose restart <svc>")]
    i = idx % len(cases)
    need, cmd = cases[i]
    wrong = [c[1] for c in cases if c[1] != cmd][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "compose_cmd", idx),
        f"要「{need}」，应使用？", cmd, wrong),
        f"{cmd}。",
        topic="Compose", goal="用 Compose 管理服务",
        points=["up -d 后台启动", "down 删除容器和网络", "run 执行一次性任务"],
    )


def _build_compose_depends(idx: int) -> dict:
    """depends_on 条件。容量 = 6。"""
    cases = [("等依赖容器启动", "depends_on: [db]"),
             ("等依赖服务健康", "depends_on: condition: service_healthy"),
             ("等依赖服务完成", "depends_on: condition: service_completed_successfully"),
             ("健康检查定义", "healthcheck: test: [...]"),
             ("重启依赖策略", "restart: unless-stopped"),
             ("启动顺序无关", "不写 depends_on")]
    i = idx % len(cases)
    need, cfg = cases[i]
    wrong = [c[1] for c in cases if c[1] != cfg][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "compose_depends", idx),
        f"要「{need}」，Compose 应写？", cfg, wrong),
        f"{cfg} —— {need}。",
        topic="Compose", goal="配服务依赖",
        points=["depends_on 只保证启动顺序", "condition 才能等健康", "healthcheck 必配"],
    )


def _build_compose_network(idx: int) -> dict:
    """Compose 网络配置。容量 = 6。"""
    cases = [("服务间用服务名互访", "默认网络即可"), ("指定自定义网络", "networks: [mynet]"),
             ("网络隔离", "networks: 分组配置"), ("使用外部网络", "external: true"),
             ("固定容器名", "container_name: web"),
             ("服务别名", "networks: aliases: [alias]")]
    i = idx % len(cases)
    need, cfg = cases[i]
    wrong = [c[1] for c in cases if c[1] != cfg][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "compose_network", idx),
        f"要「{need}」，应写？", cfg, wrong),
        f"{cfg} —— {need}。",
        topic="Compose", goal="配 Compose 网络",
        points=["默认网络支持服务名", "networks 可分组", "external 引用已有网络"],
    )


def _build_compose_volume(idx: int) -> dict:
    """Compose 卷配置。容量 = 6。"""
    cases = [("命名卷", "volumes: [data:/var/lib/db]"), ("绑定挂载", "volumes: [./src:/app]"),
             ("只读挂载", "volumes: [data:/data:ro]"), ("临时卷", "volumes: [tmp:/tmp]"),
             ("声明命名卷", "volumes: top-level: data:"), ("匿名卷", "volumes: [/data]")]
    i = idx % len(cases)
    need, cfg = cases[i]
    wrong = [c[1] for c in cases if c[1] != cfg][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "compose_volume", idx),
        f"要「{need}」，应写？", cfg, wrong),
        f"{cfg} —— {need}。",
        topic="Compose", goal="配 Compose 存储",
        points=["命名卷要顶层声明", "绑定挂载是宿主路径", ":ro 只读"],
    )


def _build_compose_profile(idx: int) -> dict:
    """Compose profiles。容量 = 4。"""
    cases = [("只在需要时启动某服务", "profiles: [debug]"),
             ("启动指定 profile", "docker compose --profile debug up"),
             ("启动所有 profile", "docker compose --profile '*' up"),
             ("默认启动的服务", "不写 profiles")]
    i = idx % len(cases)
    need, cfg = cases[i]
    wrong = [c[1] for c in cases if c[1] != cfg][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "compose_profile", idx),
        f"要「{need}」，应写？", cfg, wrong),
        f"{cfg} —— {need}。",
        topic="Compose", goal="用 profiles 按需启动",
        points=["profiles 默认不启动", "--profile 启用", "'*' 全启用"],
    )


def _build_compose_env(idx: int) -> dict:
    """Compose 环境变量。容量 = 6。"""
    cases = [("从 .env 读取", "env_file: .env"), ("直接写键值", "environment: [KEY=value]"),
             ("变量替换", "image: ${TAG}"), ("默认值", "${TAG:-latest}"),
             ("必需变量", "${TAG:?err}"), ("敏感值用 secrets", "secrets: [mysecret]")]
    i = idx % len(cases)
    need, cfg = cases[i]
    wrong = [c[1] for c in cases if c[1] != cfg][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "compose_env", idx),
        f"要「{need}」，应写？", cfg, wrong),
        f"{cfg} —— {need}。",
        topic="Compose", goal="配 Compose 环境变量",
        points=[".env 自动加载", "${VAR:-default} 有默认值", "secrets 更安全"],
    )


def _build_compose_scale_param(idx: int) -> dict:
    """Compose 副本数配置。容量 = 6。"""
    cases = [("声明副本数", "deploy: replicas: 3"), ("限制 CPU", "deploy: resources: limits: cpus: '0.5'"),
             ("限制内存", "deploy: resources: limits: memory: 512M"),
             ("重启策略", "restart: on-failure"), ("健康检查", "healthcheck: interval: 30s"),
             ("日志配置", "logging: driver: json-file")]
    i = idx % len(cases)
    need, cfg = cases[i]
    wrong = [c[1] for c in cases if c[1] != cfg][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "compose_scale_param", idx),
        f"要「{need}」，应写？", cfg, wrong),
        f"{cfg} —— {need}。",
        topic="Compose", goal="配 Compose 资源与副本",
        points=["replicas 声明副本", "resources.limits 限资源", "logging 配日志驱动"],
    )


def _build_compose_health(idx: int) -> dict:
    """Compose 健康检查。容量 = 6。"""
    cases = [("HTTP 检查", "test: ['CMD', 'curl', '-f', 'http://localhost']"),
             ("命令检查", "test: ['CMD-SHELL', 'pg_isready']"),
             ("检查间隔", "interval: 30s"), ("超时", "timeout: 10s"),
             ("重试次数", "retries: 3"), ("启动宽限期", "start_period: 40s")]
    i = idx % len(cases)
    need, cfg = cases[i]
    wrong = [c[1] for c in cases if c[1] != cfg][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "compose_health", idx),
        f"要「{need}」，应写？", cfg, wrong),
        f"{cfg} —— {need}。",
        topic="Compose", goal="配 Compose 健康检查",
        points=["test 是检查命令", "start_period 给慢启动留时间", "depends_on 配 condition"],
    )


# ==========================================================================
# 注册
# ==========================================================================
FAMILIES = [
    GenFamily(2, "port_map", "容器生命周期", "分清端口映射的方向",
              ["格式 宿主:容器", "大写 -P 是随机映射", "容器内监听的是冒号后面"],
              10, 1, 19600, _build_port_map, variant_dim=20),
    GenFamily(2, "port_reverse", "网络", "从映射反推对外端口",
              ["宿主端口对外", "容器端口对内", "docker port 可查"],
              8, 1, 14400, _build_port_reverse, variant_dim=20),
    GenFamily(1, "layer_count", "镜像与容器", "算 Dockerfile 产生几层",
              ["RUN/COPY/ADD 产生层", "ENV/CMD 是元数据", "层可复用"],
              8, 2, 20, _build_layer_count, variant_dim=20),
    GenFamily(1, "image_size", "镜像与容器", "算镜像总体积",
              ["镜像大小 = 各层之和", "层可复用", "多阶段构建减小体积"],
              6, 1, 22500, _build_image_size, variant_dim=20),
    GenFamily(1, "cache_hit", "镜像与容器", "理解缓存失效的传播",
              ["某层变则后续全变", "易变的放后面", "COPY 源码放最后"],
              6, 2, 15, _build_cache_hit, variant_dim=20),
    GenFamily(3, "subnet_hosts", "网络", "算可用主机数",
              ["主机位 = 32 - 掩码", "减 2 去掉网络和广播", "/30 只有 2 个"],
              6, 2, 8, _build_subnet_hosts, variant_dim=20),
    GenFamily(3, "network_dns", "网络", "知道哪些网络支持名字解析",
              ["自定义网桥支持名字解析", "默认 bridge 不支持", "host 用 localhost"],
              5, 2, 4, _build_custom_network_dns, variant_dim=20),
    GenFamily(3, "network_ip", "网络", "推算自定义网络网关",
              ["网关通常是 .1", ".0 是网络地址", ".255 是广播"],
              4, 2, 8, _build_network_ip, variant_dim=20),
    GenFamily(5, "clean_command", "运维", "选对清理命令",
              ["prune 是官方清理命令", "system prune 范围最大", "卷要单独清"],
              6, 2, 6, _build_clean_command, variant_dim=20),
    GenFamily(2, "logs_option", "容器生命周期", "选对日志参数",
              ["-f 跟踪", "--tail 限制行数", "--since 按时间"],
              5, 1, 8, _build_logs_option, variant_dim=20),
    GenFamily(2, "inspect_field", "容器生命周期", "用 --format 取 inspect 字段",
              ["--format 用 Go 模板", "字段名大写开头", "range 遍历 map"],
              5, 3, 8, _build_inspect_field, variant_dim=20),
    GenFamily(2, "restart_policy", "容器生命周期", "选对重启策略",
              ["always 总是重启", "unless-stopped 记住手动停止", "on-failure:N 限次"],
              6, 2, 6, _build_restart_policy, variant_dim=20),
    GenFamily(6, "compose_scale", "Compose", "用 --scale 扩缩容",
              ["--scale 服务名=数量", "要配合 up -d", "Swarm 用 service scale"],
              5, 2, 8, _build_compose_scale, variant_dim=20),
    GenFamily(4, "volume_path", "存储", "分清卷挂载的顺序",
              ["卷名在前路径在后", "bind 是 宿主:容器", ":ro 加只读"],
              6, 1, 12, _build_volume_path, variant_dim=20),
    GenFamily(1, "dockerfile_base", "镜像与容器", "按需求选基础镜像",
              ["alpine 最小但缺库", "slim 是折中", "scratch 适合静态二进制"],
              5, 3, 8, _build_dockerfile_base, variant_dim=20),
    GenFamily(5, "healthcheck_interval", "运维", "配健康检查间隔",
              ["--interval 间隔", "--timeout 单次超时", "--retries 失败阈值"],
              4, 2, 8, _build_healthcheck_interval, variant_dim=20),
    GenFamily(5, "tag_format", "运维", "按仓库地址构造 tag",
              ["仓库/名字:标签", "端口在仓库地址里", "@ 是 digest"],
              5, 2, 10, _build_tag_format, variant_dim=20),
    GenFamily(7, "compose_cmd", "Compose", "用 Compose 管理服务",
              ["up -d 后台启动", "down 删除容器网络", "run 执行一次性任务"],
              8, 1, 10, _build_compose_cmd, variant_dim=20),
    GenFamily(7, "compose_depends", "Compose", "配服务依赖",
              ["depends_on 只保证启动顺序", "condition 才能等健康", "healthcheck 必配"],
              7, 2, 6, _build_compose_depends, variant_dim=20),
    GenFamily(7, "compose_network", "Compose", "配 Compose 网络",
              ["默认网络支持服务名", "networks 可分组", "external 引用已有"],
              6, 2, 6, _build_compose_network, variant_dim=20),
    GenFamily(7, "compose_volume", "Compose", "配 Compose 存储",
              ["命名卷要顶层声明", "绑定挂载是宿主路径", ":ro 只读"],
              6, 2, 6, _build_compose_volume, variant_dim=20),
    GenFamily(7, "compose_profile", "Compose", "用 profiles 按需启动",
              ["profiles 默认不启动", "--profile 启用", "'*' 全启用"],
              5, 2, 4, _build_compose_profile, variant_dim=20),
    GenFamily(7, "compose_env", "Compose", "配 Compose 环境变量",
              [".env 自动加载", "${VAR:-default} 有默认值", "secrets 更安全"],
              6, 2, 6, _build_compose_env, variant_dim=20),
    GenFamily(7, "compose_scale_param", "Compose", "配 Compose 资源与副本",
              ["replicas 声明副本", "resources.limits 限资源", "logging 配日志驱动"],
              6, 3, 6, _build_compose_scale_param, variant_dim=20),
    GenFamily(7, "compose_health", "Compose", "配 Compose 健康检查",
              ["test 是检查命令", "start_period 给慢启动", "depends_on 配 condition"],
              6, 2, 6, _build_compose_health, variant_dim=20),
]


TARGET = 16000   # 与其他科区分开（原统一 20000 会让各科总量撞车）
#: 注册时实测真实容量（手写容量必有偏差，实测不会）
finalize(FAMILIES)
