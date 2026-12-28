"""Linux 可计算出答案的题库生成器（确定性枚举版）。

每道题的答案由代码算出（chmod 数字→rwx、umask→默认权限、算术展开、
cron 下次触发时间、字段切分……），不是背出来的。

**容量 = 笛卡尔积，不是估算。** `build(idx)` 用 `decompose()` 把索引拆成各维度
取值，所以 0..capacity-1 一一映射到唯一组合。第一版用随机采样，声明 512 的族
实测只出 81 道（随机在有限空间里反复撞同一个值）—— 见 genbase.py 的说明。
"""

from __future__ import annotations

from pylearn.bank.genbase import (
    finalize,
    GenFamily, choice, decompose, fill, seeded, with_explain,
)

# ==========================================================================
# 权限
# ==========================================================================
_SUBJECT = "linux"
_PERM_CHARS = [("r", 4), ("w", 2), ("x", 1)]


def _digit_perm(d: int) -> str:
    return "".join(ch if d & bit else "-" for ch, bit in _PERM_CHARS)


def _num_to_sym(mode: int) -> str:
    """三位数字 → rwxr-xr--。"""
    return "".join(_digit_perm((mode // 100) % 10),
                   ) + _digit_perm((mode // 10) % 10) + _digit_perm(mode % 10)


# 所有合法的三位权限组合（第一位 4-7，后两位 0-7）
_ALL_MODES = [d * 100 + g * 10 + o
              for d in range(4, 8) for g in range(8) for o in range(8)]


def _build_chmod_num_sym(idx: int) -> dict:
    """chmod 数字 → 权限字符串。容量 = 4×8×8 = 256。"""
    mode = _ALL_MODES[idx]
    correct = _num_to_sym(mode)
    # 干扰项：相邻的几个模式，保证不同
    wrong_modes = [_ALL_MODES[(idx + k) % len(_ALL_MODES)]
                   for k in (1, 2, 3)]
    wrong = [_num_to_sym(m) for m in wrong_modes if _num_to_sym(m) != correct][:3]
    d, g, o = (mode // 100) % 10, (mode // 10) % 10, mode % 10
    return with_explain(choice(
        seeded(_SUBJECT, "chmod_num_sym", idx),
        f"`chmod {mode} file` 设置的权限是？", correct, wrong),
        f"第一位 {d} → {_digit_perm(d)}，第二位 {g} → {_digit_perm(g)}，"
        f"第三位 {o} → {_digit_perm(o)}，合起来 {correct}。r=4 w=2 x=1。",
        topic="权限管理", goal="把数字权限读成 rwx 形式",
        points=["r=4 w=2 x=1", "三位分别是所有者/组/其他人", "每位是三个位的和"],
    )


def _build_umask_file(idx: int) -> dict:
    """umask → 新文件默认权限（基准 666）。容量 = 6 种 umask。"""
    masks = [0o002, 0o007, 0o022, 0o027, 0o033, 0o077]
    m = masks[idx % len(masks)]
    perm = 0o666 & ~m
    correct = oct(perm)[2:].zfill(3)
    wrong = [oct(0o666 & ~x)[2:].zfill(3) for x in masks
             if oct(0o666 & ~x)[2:].zfill(3) != correct][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "umask_file", idx),
        f"umask 为 {oct(m)[2:]} 时，新建普通文件的默认权限是？",
        correct, wrong or ["755", "777", "600"]),
        f"文件基准 666：666 & ~{oct(m)[2:]} = {correct}。目录基准是 777。",
        topic="权限管理", goal="算 umask 对默认权限的影响",
        points=["文件基准 666，目录基准 777", "umask 是屏蔽位，取反后相与",
                "022 得 644，077 得 600"],
    )


def _build_umask_dir(idx: int) -> dict:
    """umask → 新目录默认权限（基准 777）。容量 = 5。"""
    masks = [0o002, 0o007, 0o022, 0o027, 0o077]
    m = masks[idx % len(masks)]
    correct = oct(0o777 & ~m)[2:].zfill(3)
    wrong = [oct(0o777 & ~x)[2:].zfill(3) for x in masks
             if oct(0o777 & ~x)[2:].zfill(3) != correct][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "umask_dir", idx),
        f"umask 为 {oct(m)[2:]} 时，新建目录的默认权限是？", correct,
        wrong or ["644", "600", "755"]),
        f"目录基准 777：777 & ~{oct(m)[2:]} = {correct}。目录要有 x 才能进入。",
        topic="权限管理", goal="区分文件和目录的计算基准",
        points=["目录基准 777", "目录需要 x 才能 cd", "文件基准是 666"],
    )


def _build_sym_to_num(idx: int) -> dict:
    """rwx 字符串 → 数字。容量 = 256。"""
    mode = _ALL_MODES[idx]
    perm = _num_to_sym(mode)
    correct = oct(mode)[2:]
    wrong = [oct(_ALL_MODES[(idx + k) % len(_ALL_MODES)])[2:] for k in (1, 2, 3)]
    wrong = [w for w in wrong if w != correct][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "sym_to_num", idx),
        f"权限 `{perm}` 对应的数字是？", correct, wrong),
        f"{perm} 拆三段：{_digit_perm((mode//100)%10)}={((mode//100)%10)}，"
        f"{_digit_perm((mode//10)%10)}={((mode//10)%10)}，"
        f"{_digit_perm(mode%10)}={mode%10} → {correct}。",
        topic="权限管理", goal="反向把 rwx 读成数字",
        points=["每段三位相加", "rwx=7", "r-x=5", "r--=4"],
    )


def _build_chmod_symbolic(idx: int) -> dict:
    """符号模式修改后的权限。容量 = 6(基础) × 4(who) × 2(op) × 3(perm) = 144。"""
    bases = [0o600, 0o640, 0o644, 0o664, 0o750, 0o755]
    whos = ["u", "g", "o", "a"]
    ops = ["+", "-"]
    perms = ["r", "w", "x"]
    base, who, op, pi = decompose(idx, [6, 4, 2, 3])
    base_mode = bases[base]
    who_c, op_c, perm_c = whos[who], ops[op], perms[pi]
    bit = {"r": 4, "w": 2, "x": 1}[perm_c]
    shifts = {"u": [6], "g": [3], "o": [0], "a": [6, 3, 0]}[who_c]

    result = base_mode
    for s in shifts:
        if op_c == "+":
            result |= (bit << s)
        else:
            result &= ~(bit << s)

    correct = oct(result)[2:]
    wrong = [oct(x)[2:] for x in [0o600, 0o644, 0o666, 0o700, 0o755, 0o777]
             if x != result][:3]
    who_cn = {"u": "所有者", "g": "组", "o": "其他人", "a": "全部"}[who_c]
    return with_explain(choice(
        seeded(_SUBJECT, "chmod_symbolic", idx),
        f"对权限为 {oct(base_mode)[2:]} 的文件执行 `chmod {who_c}{op_c}{perm_c}`，"
        f"结果是？", correct, wrong),
        f"{who_c}={who_cn}，{op_c} 表示{'增加' if op_c=='+' else '移除'} {perm_c}（={bit}），"
        f"{oct(base_mode)[2:]} → {correct}。",
        topic="权限管理", goal="算符号模式修改后的权限",
        points=["u/g/o/a 分别代表谁", "+/- 增删权限", "r/w/x 对应 4/2/1"],
    )


# ==========================================================================
# Shell 算术与条件
# ==========================================================================
def _build_arith_expand(idx: int) -> dict:
    """$(( )) 整数运算。容量 = 99×11×4 = 4356。"""
    a, b, opi = decompose(idx, [200, 50, 4])
    a += 1
    b += 1
    op = ["+", "-", "*", "%"][opi]
    if op == "+":
        val = a + b
    elif op == "-":
        val = a - b
    elif op == "*":
        val = a * b
    else:
        val = a % b
    correct = str(val)
    wrong = [str(v) for v in [val + 1, val - 1, a + b, a * b] if str(v) != correct][:3]
    return with_explain(fill(
        f"`echo $(({a} {op} {b}))` 的输出是？（填数字）", correct),
        f"bash 算术展开是**整数运算**，{a} {op} {b} = {correct}。",
        topic="Shell 脚本", goal="算 $(( )) 的整数结果",
        points=["$(( )) 是整数运算", "除法截断不四舍五入", "支持 + - * / % **"],
    )


def _build_arith_nested(idx: int) -> dict:
    """带优先级的算术。容量 = 8×8×8 = 512。"""
    a, b, c = decompose(idx, [20, 20, 20])
    a, b, c = a + 2, b + 2, c + 2
    correct = str(a + b * c)
    wrong = [str(v) for v in [a * b + c, (a + b) * c, a + b + c] if str(v) != correct][:3]
    return with_explain(fill(
        f"`echo $(({a} + {b} * {c}))` 的输出是？", correct),
        f"先乘后加：{b}*{c}={b*c}，再加 {a} 得 {correct}。",
        topic="Shell 脚本", goal="注意算术展开里的优先级",
        points=["先乘除后加减", "括号可改变顺序", "结果仍是整数"],
    )


def _build_test_cond(idx: int) -> dict:
    """[ ] 条件判断。容量 = 20×20×4 = 1600。"""
    a, b, opi = decompose(idx, [50, 50, 4])
    a, b = a + 1, b + 1
    op, sym = [("-eq", "=="), ("-ne", "!="), ("-gt", ">"), ("-lt", "<")][opi]
    res = {"-eq": a == b, "-ne": a != b, "-gt": a > b, "-lt": a < b}[op]
    correct = "true" if res else "false"
    return with_explain(fill(
        f"a={a} b={b}；`[ $a {op} $b ] && echo true || echo false` 输出？",
        correct),
        f"{a} {sym} {b} 是{'真' if res else '假'}，所以输出 {correct}。",
        topic="Shell 脚本", goal="判断 test 条件的结果",
        points=["-eq/-ne 比较相等", "-gt/-lt 比较大小", "&& 成功时执行"],
    )


def _build_exit_code(idx: int) -> dict:
    """命令退出码。容量 = 6。"""
    cases = [("true", 0), ("false", 1), ("test 1 -eq 1", 0),
             ("test 1 -eq 2", 1), ("grep root /etc/passwd", 0),
             ("ls /nonexistent", 2)]
    cmd, code = cases[idx % len(cases)]
    return with_explain(fill(
        f"执行 `{cmd}` 后，`echo $?` 输出什么？（填数字）", str(code)),
        f"{cmd} 的退出码是 {code}。0 成功，非 0 失败（1 一般错误，2 用法错误）。",
        topic="Shell 脚本", goal="读命令退出码",
        points=["0 = 成功", "非 0 = 失败", "$? 保存上一条的退出码"],
    )


def _build_loop_count(idx: int) -> dict:
    """循环次数。容量 = 19。"""
    n = idx + 2
    return with_explain(fill(
        f"`for i in $(seq 1 {n}); do echo $i; done` 会输出几行？", str(n)),
        f"seq 1 {n} 产生 1 到 {n} 共 {n} 个数，循环体执行 {n} 次。",
        topic="Shell 脚本", goal="算循环次数",
        points=["seq 生成序列", "循环次数 = 序列长度", "$( ) 是命令替换"],
    )


# ==========================================================================
# 文本处理
# ==========================================================================
_WORDS = ["apple", "banana", "cherry", "date", "elder", "fig", "grape",
          "honey", "iris", "jade"]


def _build_cut_field(idx: int) -> dict:
    """cut 取字段。容量 = 10 词 × 7 字段位置 = 70。"""
    wi, fi = decompose(idx, [len(_WORDS), 7])
    fields = [_WORDS[wi], "x", "1000", "1001", "root", "/home/x", "/bin/bash"]
    correct = fields[fi]
    wrong = [f for i, f in enumerate(fields) if i != fi][:3]
    line = ":".join(fields)
    return with_explain(fill(
        f"`echo '{line}' | cut -d: -f{fi+1}` 输出什么？", correct),
        f"-d: 指定冒号分隔，-f{fi+1} 取第 {fi+1} 个字段 → {correct}。",
        topic="文本处理", goal="用 cut 精确取字段",
        points=["-d 指定分隔符", "-f 字段号从 1 开始", "-f1,3 可取多个"],
    )


def _build_awk_field(idx: int) -> dict:
    """awk 取字段。容量 = 10×10×3 = 300。"""
    wi, ni, fi = decompose(idx, [len(_WORDS), 9, 3])
    parts = [_WORDS[wi], str(ni * 7 + 1), ["red", "blue", "green"][fi]]
    correct = parts[fi]
    wrong = [p for i, p in enumerate(parts) if i != fi][:3]
    return with_explain(fill(
        f"`echo '{' '.join(parts)}' | awk '{{print ${fi+1}}}'` 输出什么？",
        correct),
        f"awk 默认空白分字段，${fi+1} 是第 {fi+1} 个 → {correct}。",
        topic="文本处理", goal="用 awk 取字段",
        points=["$1 是第一个字段", "$0 是整行", "默认分隔符是空白"],
    )


def _build_sed_sub(idx: int) -> dict:
    """sed 替换。容量 = 9 对词 × 4 结尾 = 36。"""
    pairs = [("foo", "bar"), ("abc", "xyz"), ("hello", "hi"),
             ("cat", "dog"), ("big", "small"), ("old", "new"),
             ("up", "down"), ("left", "right"), ("red", "blue")]
    tails = ["end", "here", "now", "ok"]
    pi, ti = decompose(idx, [len(pairs), len(tails)])
    old, new = pairs[pi]
    text = f"{old} {old} {tails[ti]}"
    correct = text.replace(old, new)
    return with_explain(fill(
        f"`echo '{text}' | sed 's/{old}/{new}/g'` 输出什么？", correct),
        "g 表示全局替换；不加 g 只替换第一个匹配。",
        topic="文本处理", goal="算 sed 替换的结果",
        points=["s/old/new/ 替换第一个", "加 g 替换全部", "sed 默认输出到 stdout"],
    )


def _build_wc_lines(idx: int) -> dict:
    """wc -l 行数。容量 = 40。"""
    n = idx + 3
    return with_explain(fill(
        f"一个文件有 {n} 行，`wc -l < file` 输出什么？", str(n)),
        "wc -l 统计换行符个数，等于行数。",
        topic="文本处理", goal="理解 wc 的统计口径",
        points=["-l 行数", "-w 单词数", "-c 字节数"],
    )


def _build_pipe_grep_wc(idx: int) -> dict:
    """grep + wc 组合。容量 = 100 总数 × 10 保留 = 1000。"""
    # 三角枚举：total 从 10 起，每个 total 占 total 个槽位（keep=1..total）
    rem = idx
    total = 10
    while rem >= total:
        rem -= total
        total += 1
    keep = rem + 1
    return with_explain(fill(
        f"文件有 {total} 行，其中 {keep} 行含 ERROR。"
        f"`grep ERROR file | wc -l` 输出什么？", str(keep)),
        f"grep 过滤出 {keep} 行，wc -l 统计行数 → {keep}。",
        topic="文本处理", goal="组合管道命令算结果",
        points=["| 把前一个输出给后一个", "grep 过滤", "wc -l 数行"],
    )


def _build_regex_digit(idx: int) -> dict:
    """正则提取数字。容量 = 8 样本。"""
    import re as _re
    samples = ["abc123", "123abc", "a1b2c3", "999", "no digits",
               "x42y", "7-8-9", "ID: 007"]
    text = samples[idx % len(samples)]
    m = _re.search(r"\d+", text)
    correct = m.group(0) if m else "无匹配"
    return with_explain(fill(
        f"`echo '{text}' | grep -oE '[0-9]+'` 输出什么？（无匹配填「无匹配」）",
        correct),
        f"正则 [0-9]+ 匹配连续数字。{text} 中"
        f"{'匹配到 ' + correct if m else '没有数字'}。",
        topic="文本处理", goal="用正则提取数字",
        points=["[0-9]+ 匹配连续数字", "-o 只输出匹配部分", "-E 扩展正则"],
    )


# ==========================================================================
# 磁盘 / cron / 网络 / 杂项
# ==========================================================================
def _build_df_usage(idx: int) -> dict:
    """磁盘使用率。容量 = 20 容量档 × 20 用量档 = 400。"""
    # (total, pct) 二维枚举：题干给 total 和 pct，问 used —— 保证唯一
    t, p = decompose(idx, [60, 40])
    total = 20 + t * 50
    pct = 15 + p * 2
    used = round(total * pct / 100)
    correct = f"{used}G"
    wrong = [f"{round(total*(pct+5)/100)}G", f"{round(total*(pct-5)/100)}G",
             f"{total - used}G"]
    wrong = [w for w in wrong if w != correct][:3]
    return with_explain(fill(
        f"文件系统总容量 {total}G，使用率 {pct}%，已用多少 G？（格式：数字G）",
        correct),
        f"{total}×{pct}% = {used}G。df 的 Use% 就是 used/total。",
        topic="磁盘管理", goal="算磁盘使用率",
        points=["Use% = used/total", "可用 = total - used", "inode 也会耗尽"],
    )


def _build_du_sum(idx: int) -> dict:
    """du 汇总。容量 = 20×20×20 = 8000（截到 2000）。"""
    a, b, c = decompose(idx, [20, 20, 20])
    s = [a * 7 + 10, b * 11 + 20, c * 13 + 30]
    total = sum(s)
    correct = f"{total}M"
    wrong = [f"{total+50}M", f"{total-50}M", f"{max(s)}M"]
    return with_explain(fill(
        f"目录下三个文件分别 {s[0]}M、{s[1]}M、{s[2]}M，"
        f"`du -sh` 显示的总计约为？（格式 数字M）", correct),
        f"{s[0]}+{s[1]}+{s[2]}={total}M。du 统计磁盘占用。",
        topic="磁盘管理", goal="理解 du 的汇总",
        points=["du 按块统计", "-s 只输出总计", "-h 人类可读"],
    )


def _build_cron_next(idx: int) -> dict:
    """cron 下次触发。容量 = 8 小时 × 4 分钟 = 32。"""
    hours = [0, 2, 3, 6, 9, 12, 18, 23]
    mins = [0, 15, 30, 45]
    h, m = decompose(idx, [len(hours), len(mins)])
    hh, mm = hours[h], mins[m]
    correct = f"{hh:02d}:{mm:02d}"
    wrong = [f"{(hh+1)%24:02d}:{mm:02d}", f"{hh:02d}:{(mm+15)%60:02d}",
             f"{(hh+6)%24:02d}:{mm:02d}"]
    wrong = [w for w in wrong if w != correct][:3]
    return with_explain(fill(
        f"cron 表达式 `{mm} {hh} * * *` 表示每天几点执行？（格式 HH:MM）",
        correct),
        f"五个字段是 分 时 日 月 周。{mm} 分 {hh} 时 → {correct}。",
        topic="服务管理", goal="读 cron 表达式",
        points=["分 时 日 月 周", "0 0 * * * 是每天零点", "* 表示任意"],
    )


def _build_cron_interval(idx: int) -> dict:
    """*/N 间隔。容量 = 6。"""
    steps = [5, 10, 15, 20, 30, 60]
    s = steps[idx % len(steps)]
    correct = f"每 {s} 分钟"
    wrong = [f"每 {x} 分钟" for x in steps if x != s][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "cron_interval", idx),
        f"cron 表达式 `*/{s} * * * *` 的含义是？", correct, wrong),
        f"*/{s} 表示从 0 开始每 {s} 个单位一次。第一个字段是分钟。",
        topic="服务管理", goal="读 */N 间隔表达式",
        points=["*/N 表示每隔 N", "第一个字段是分钟", "0,30 * * * * 可写离散时间"],
    )


def _build_cron_dow(idx: int) -> dict:
    """星期字段。容量 = 8（0-7）。"""
    names = {0: "周日", 1: "周一", 2: "周二", 3: "周三", 4: "周四",
             5: "周五", 6: "周六", 7: "周日"}
    d = idx % 8
    correct = names[d]
    wrong = [v for k, v in names.items() if v != correct][:3]
    return with_explain(fill(
        f"cron 表达式 `0 9 * * {d}` 是每周几执行？", correct),
        f"星期字段 0 和 7 都是周日，1-6 是周一到周六。{d} = {correct}。",
        topic="服务管理", goal="读 cron 的星期字段",
        points=["0 和 7 都是周日", "1-5 是工作日", "也可写 mon/tue 等"],
    )


_TCP = [("SSH", 22), ("HTTP", 80), ("HTTPS", 443), ("DNS", 53),
        ("MySQL", 3306), ("PostgreSQL", 5432), ("Redis", 6379),
        ("SMTP", 25), ("NTP", 123), ("LDAP", 389)]


def _build_tcp_port(idx: int) -> dict:
    """服务端口。容量 = 10。"""
    name, port = _TCP[idx % len(_TCP)]
    correct = str(port)
    wrong = [str(p) for _, p in _TCP if p != port][:3]
    return with_explain(fill(
        f"{name} 服务默认使用哪个端口？（填数字）", correct),
        f"{name} 默认端口 {port}。这些是约定俗成的标准端口。",
        topic="网络", goal="记住常见服务端口",
        points=["SSH=22 HTTP=80 HTTPS=443", "数据库端口各不相同",
                "见 /etc/services"],
    )


def _build_find_size(idx: int) -> dict:
    """find -size。容量 = 8 大小 × 3 关系 = 24。"""
    sizes = [1, 5, 10, 50, 100, 200, 500, 1000]
    s, rel = decompose(idx, [len(sizes), 3])
    size = sizes[s]
    sym = ["+", "-", ""][rel]
    rel_cn = ["大于", "小于", "恰好等于"][rel]
    correct = f"{sym}{size}M"
    wrong = [f"{'+' if sym!='+' else '-'}{size}M", f"{size}M",
             f"+{size*2}M"]
    wrong = [w for w in wrong if w != correct][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "find_size", idx),
        f"要查找**{rel_cn}** {size}MB 的文件，`find /data -size` 后面写？",
        correct, wrong),
        f"{correct} 表示{rel_cn} {size}MB。+ 大于，- 小于，不带符号是恰好。",
        topic="文件查找", goal="用 find -size 表达大小条件",
        points=["+ 大于", "- 小于", "M/G/k 是单位"],
    )


def _build_pid_max(idx: int) -> dict:
    """pid_max 含义。容量 = 3。"""
    n = [32768, 65536, 4194304][idx % 3]
    return with_explain(choice(
        seeded(_SUBJECT, "pid_max", idx),
        f"`cat /proc/sys/kernel/pid_max` 显示 {n}，表示？",
        f"系统允许的最大 PID 是 {n}",
        ["系统最多运行 10 个进程", "PID 从 1 开始编号", "进程内存上限"]),
        "pid_max 是系统允许的最大 PID 值，间接决定能有多少进程。",
        topic="进程管理", goal="理解 pid_max 的含义",
        points=["pid_max 是最大 PID", "进程耗尽导致 fork 失败", "可临时调整"],
    )


def _build_uid_range(idx: int) -> dict:
    """uid 分段。容量 = 1（单题）。"""
    return with_explain(choice(
        seeded(_SUBJECT, "uid_range", idx),
        "Linux 上第一个普通用户的 UID 通常从多少开始？", "1000",
        ["0", "1", "65535"]),
        "root 是 0，系统用户 1-999，普通用户从 1000 开始（多数发行版）。",
        topic="权限管理", goal="记住 uid 分段约定",
        points=["0 = root", "1-999 = 系统用户", "1000+ = 普通用户"],
    )




# ==========================================================================
# 扩充：文本处理与系统查询（提高容量）
# ==========================================================================
def _build_awk_sum(idx: int) -> dict:
    """awk 累加。容量 = 20×20 = 400。"""
    a, b = decompose(idx, [20, 20])
    x, y = a + 1, b + 1
    correct = str(x + y)
    return with_explain(fill(
        f"两行分别是 {x} 和 {y}，`awk '{{s+=$1}} END{{print s}}'` 输出？", correct),
        f"awk 累加每行第一字段：{x}+{y}={correct}。",
        topic="文本处理", goal="用 awk 做累加",
        points=["$1 是第一字段", "END 块处理完后执行", "s+=$1 累加"],
    )


def _build_sort_unique(idx: int) -> dict:
    """sort | uniq -c 统计。容量 = 30。"""
    n = idx + 2
    correct = f"{n}"
    return with_explain(fill(
        f"一个文件有 {n} 行，全部相同。`sort file | uniq -c` 输出的计数是？",
        correct),
        f"所有行相同，uniq -c 会合并成一行并计数 {n}。",
        topic="文本处理", goal="理解 uniq -c 的计数",
        points=["uniq 只合并相邻重复", "必须先 sort", "-c 带计数"],
    )


def _build_head_tail_n(idx: int) -> dict:
    """head -n 输出行数。容量 = 40。"""
    n = idx + 1
    total = n + 20
    correct = str(n)
    return with_explain(fill(
        f"文件有 {total} 行，`head -n {n} file | wc -l` 输出？", correct),
        f"head -n {n} 取前 {n} 行，wc -l 统计 → {n}。",
        topic="文本处理", goal="理解 head 的截取",
        points=["head -n 取前 N 行", "tail -n 取后 N 行", "tail -f 跟踪追加"],
    )


def _build_tr_replace(idx: int) -> dict:
    """tr 字符替换。容量 = 10。"""
    pairs = [("a", "A"), ("0", "9"), ("x", "y"), ("1", "2"), ("-", "_"),
             (" ", "."), ("e", "E"), ("s", "S"), ("t", "T"), ("o", "O")]
    frm, to = pairs[idx % len(pairs)]
    text = f"a{frm}b"
    correct = f"a{to}b"
    return with_explain(fill(
        f"`echo '{text}' | tr '{frm}' '{to}'` 输出什么？", correct),
        f"tr 做字符映射：{frm} → {to}，所以 {text} → {correct}。",
        topic="文本处理", goal="用 tr 做字符替换",
        points=["tr 逐字符映射", "tr -d 删除字符", "tr -s 压缩重复"],
    )


def _build_grep_count(idx: int) -> dict:
    """grep -c 计数。容量 = 50。"""
    n = idx + 1
    total = n + 10
    return with_explain(fill(
        f"文件 {total} 行中有 {n} 行含 ERROR，`grep -c ERROR file` 输出？",
        str(n)),
        f"grep -c 只输出匹配行数 → {n}。",
        topic="文本处理", goal="用 grep -c 计数",
        points=["-c 只输出计数", "-v 反向匹配", "-l 只输出文件名"],
    )


def _build_df_inode(idx: int) -> dict:
    """inode 使用率。容量 = 20。"""
    total = 1000000
    used = (idx + 1) * 30000
    pct = round(used / total * 100)
    correct = f"{pct}%"
    return with_explain(fill(
        f"文件系统有 {total} 个 inode，已用 {used} 个，IUse% 是多少？", correct),
        f"{used}/{total} = {pct}%。小文件多时 inode 会先耗尽。",
        topic="磁盘管理", goal="算 inode 使用率",
        points=["inode 存文件元数据", "小文件多会耗尽 inode", "df -i 查看"],
    )


def _build_mount_option(idx: int) -> dict:
    """挂载选项含义。容量 = 6。"""
    opts = [("ro", "只读挂载"), ("noexec", "禁止执行该分区上的程序"),
            ("nosuid", "忽略 SUID/SGID 位"), ("nodev", "不解释设备文件"),
            ("sync", "同步写入"), ("remount", "重新挂载已有文件系统")]
    o, desc = opts[idx % len(opts)]
    wrong = [d for _, d in opts if d != desc][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "mount_option", idx),
        f"挂载选项 `{o}` 的作用是？", desc, wrong),
        f"{o} 表示「{desc}」。安全加固常用 noexec/nosuid/nodev 组合。",
        topic="磁盘管理", goal="理解常见挂载选项",
        points=["ro 只读", "noexec/nosuid/nodev 是加固三件套", "remount 重新挂载"],
    )


def _build_systemd_state(idx: int) -> dict:
    """systemd 状态含义。容量 = 6。"""
    states = [("active (running)", "服务正在运行"),
              ("inactive (dead)", "服务已停止"),
              ("failed", "服务启动失败"),
              ("activating", "服务正在启动中"),
              ("reloading", "服务正在重载配置"),
              ("active (exited)", "一次性任务已成功完成")]
    st, desc = states[idx % len(states)]
    wrong = [d for _, d in states if d != desc][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "systemd_state", idx),
        f"`systemctl status` 显示 `{st}`，表示？", desc, wrong),
        f"{st} → {desc}。active 不等于 running，要看到 (running) 才是真在跑。",
        topic="服务管理", goal="读 systemd 服务状态",
        points=["active (running) 才是运行", "failed 要看日志", "inactive 是已停止"],
    )


def _build_sysctl_read(idx: int) -> dict:
    """sysctl 参数值含义。容量 = 5。"""
    params = [("net.ipv4.ip_forward", "0", "转发关闭（默认）"),
              ("net.ipv4.ip_forward", "1", "转发开启"),
              ("fs.file-max", "65535", "系统文件句柄上限"),
              ("kernel.pid_max", "32768", "最大 PID"),
              ("vm.swappiness", "60", "swap 使用倾向")]
    pi = idx % len(params)
    p, v, desc = params[pi]
    wrong = [d for _, _, d in params if d != desc][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "sysctl_read", idx),
        f"`sysctl {p}` 输出 `{p} = {v}`，含义是？", desc, wrong),
        f"{p}={v} 表示「{desc}」。",
        topic="网络", goal="读懂 sysctl 参数值",
        points=["sysctl 查内核参数", "写入配置文件才永久", "ip_forward=1 开转发"],
    )


def _build_archive_extract(idx: int) -> dict:
    """压缩包解压命令。容量 = 6。"""
    cases = [(".tar.gz", "tar -xzf", "gzip 压缩的 tar 包"),
             (".tar.bz2", "tar -xjf", "bzip2 压缩的 tar 包"),
             (".tar.xz", "tar -xJf", "xz 压缩的 tar 包"),
             (".zip", "unzip", "zip 格式压缩包"),
             (".gz", "gunzip", "单个 gzip 文件"),
             (".tar", "tar -xf", "未压缩的 tar 包")]
    ext, cmd, desc = cases[idx % len(cases)]
    correct = f"{cmd} file{ext}"
    wrong = [f"{c} file{e}" for e, c, _ in cases if e != ext][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "archive_extract", idx),
        f"解压 `file{ext}`（{desc}）应使用？", correct, wrong),
        f"{ext} 用 `{cmd}`。tar 的 z/j/J 分别对应 gzip/bzip2/xz。",
        topic="压缩与打包", goal="按扩展名选解压命令",
        points=["z=gzip j=bzip2 J=xz", "c 创建 x 解压", "f 指定文件"],
    )


def _build_chmod_readable(idx: int) -> dict:
    """从 rwx 判断能否做某操作。容量 = 8 模式 × 3 操作 = 24。"""
    modes = [0o700, 0o755, 0o644, 0o600, 0o777, 0o400, 0o200, 0o100]
    ops = [("读", 4), ("写", 2), ("执行", 1)]
    mi, oi = decompose(idx, [len(modes), len(ops)])
    m = modes[mi]
    op_name, bit = ops[oi]
    owner_can = bool(((m // 100) % 10) & bit)
    correct = "能" if owner_can else "不能"
    perm = _num_to_sym(m)
    return with_explain(fill(
        f"文件权限为 {perm}，所有者{op_name}这个文件吗？（填「能」或「不能」）",
        correct),
        f"{perm} 的第一段是 {_digit_perm((m//100)%10)}，"
        f"{'包含' if owner_can else '不含'} {op_name}位（{bit}），所以{correct}。",
        topic="权限管理", goal="从权限判断能做哪些操作",
        points=["第一段是所有者", "r/w/x 对应 4/2/1", "位运算判断"],
    )


def _build_chown_result(idx: int) -> dict:
    """chown 后的属主。容量 = 8 用户 × 8 组 = 64。"""
    users = ["alice", "bob", "carol", "dave", "erin", "frank", "grace", "henry"]
    groups = ["dev", "ops", "test", "qa", "admin", "staff", "wheel", "docker"]
    ui, gi = decompose(idx, [len(users), len(groups)])
    u, g = users[ui], groups[gi]
    correct = f"{u}:{g}"
    wrong = [f"{users[(ui+1)%8]}:{g}", f"{u}:{groups[(gi+1)%8]}", f"{u}:{u}"]
    return with_explain(choice(
        seeded(_SUBJECT, "chown_result", idx),
        f"执行 `chown {u}:{g} file` 后，文件的属主和属组是？", correct, wrong),
        f"chown user:group 同时改属主和属组 → {correct}。",
        topic="权限管理", goal="理解 chown 的参数格式",
        points=["user:group 同时改", "只写 user 只改属主", "需要 root 权限"],
    )


def _build_link_count(idx: int) -> dict:
    """硬链接数计算。容量 = 10。"""
    n = idx + 2
    correct = str(n)
    return with_explain(fill(
        f"一个文件有 {n} 个硬链接，`ls -l` 第二列显示的数字是？", correct),
        f"第二列是硬链接计数，每建一个硬链接加 1 → {n}。",
        topic="文件与目录", goal="理解硬链接计数",
        points=["ls -l 第二列是链接数", "硬链接共享 inode", "目录的链接数含 . 和 .."],
    )


def _build_umask_reverse(idx: int) -> dict:
    """从权限反推 umask。容量 = 5（每组权限互不相同）。"""
    # 注意：0o002 和 0o033 都产生 644 —— 不能同时收录，否则题干重复
    # （实测被 check_capacity 抓到）。这里只收权限互不相同的一组。
    uniq = [(0o022, "644"), (0o027, "640"), (0o077, "600"),
            (0o002, "664"), (0o007, "660")]
    m, perm = uniq[idx % len(uniq)]
    correct = oct(m)[2:]
    wrong = [oct(x)[2:] for x, _ in uniq if oct(x)[2:] != correct][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "umask_reverse", idx),
        f"新建文件默认权限是 {perm}，umask 是多少？", correct, wrong),
        f"666 按位与 ~{correct} 得 {perm}，所以 umask 是 {correct}。",
        topic="权限管理", goal="从权限反推 umask",
        points=["umask 与 666 相与得权限", "umask 是屏蔽位", "077 得 600"],
    )


def _build_cron_minutes(idx: int) -> dict:
    """一天内执行次数。容量 = 12。"""
    steps = [1, 2, 5, 10, 15, 20, 30, 60, 120, 240, 360, 720]
    s = steps[idx % len(steps)]
    n = 1440 // s
    correct = str(n)
    wrong = [str(n + 1), str(n - 1), str(1440 // (s * 2))]
    return with_explain(fill(
        f"`*/{s} * * * *` 一天执行多少次？（一天 1440 分钟）", correct),
        f"1440/{s} = {n} 次。",
        topic="服务管理", goal="算 cron 一天执行次数",
        points=["一天 1440 分钟", "*/N 每隔 N 分钟", "*/60 是每小时"],
    )


def _build_cpu_count(idx: int) -> dict:
    """从 /proc/cpuinfo 推断核心数。容量 = 8。"""
    n = [1, 2, 4, 8, 16, 32, 64, 128][idx % 8]
    return with_explain(fill(
        f"`grep -c ^processor /proc/cpuinfo` 输出 {n}，表示这台机器有几个逻辑 CPU？",
        str(n)),
        f"每个 processor 条目对应一个逻辑 CPU → {n} 个。",
        topic="进程管理", goal="读 cpuinfo 判断核心数",
        points=["grep -c 计数", "逻辑 CPU 含超线程", "nproc 也能看"],
    )


def _build_umask_persistency(idx: int) -> dict:
    """umask 持久化位置。容量 = 4（每种「目标范围」一题）。"""
    # 题干必须随 idx 变化，否则 4 道题题干相同（实测被 check_capacity 抓到）。
    cases = [
        ("所有用户登录时都生效", "/etc/profile",
         "/etc/profile 是全局登录配置，所有用户都读"),
        ("只对当前用户的交互式 shell 生效", "~/.bashrc",
         "~/.bashrc 只影响当前用户的交互式 bash"),
        ("按模块拆分、便于多团队维护的全局配置", "/etc/profile.d/*.sh",
         "/etc/profile.d/ 下的脚本会被 /etc/profile 逐个加载"),
        ("系统级 bash 的通用配置", "/etc/bashrc",
         "/etc/bashrc 是系统级 bash 配置，非登录 shell 也会读"),
    ]
    want, loc, why = cases[idx % len(cases)]
    wrong = [c[1] for c in cases if c[1] != loc][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "umask_persist", idx),
        f"想让 umask 设置「{want}」，应写在？", loc, wrong),
        f"{loc} —— {why}。",
        topic="Shell 脚本", goal="知道 umask 该写在哪",
        points=["/etc/profile 全局", "~/.bashrc 当前用户", "改完需重新登录"],
    )




# ==========================================================================
# 高基数扩充：进程/用户/网络/软件包（把弱章补起来）
# ==========================================================================
def _build_ps_sort(idx: int) -> dict:
    """按内存排序取前 N。容量 = 100（N 值）。"""
    n = idx + 1
    return with_explain(fill(
        f"`ps aux --sort=-%mem | head -{n + 1}` 会显示多少行进程？"
        f"（含标题行）", str(n)),
        f"head -{n + 1} 含 1 行标题，所以是 {n} 个进程。",
        topic="进程管理", goal="用 ps 排序取前 N",
        points=["--sort=-%mem 按内存降序", "第一行是标题", "head 控制行数"],
    )


def _build_kill_signal(idx: int) -> dict:
    """信号编号。容量 = 8。"""
    cases = [(9, "SIGKILL 强制终止"), (15, "SIGTERM 优雅终止"),
             (1, "SIGHUP 重载配置"), (2, "SIGINT 中断（Ctrl+C）"),
             (19, "SIGSTOP 暂停"), (18, "SIGCONT 继续"),
             (11, "SIGSEGV 段错误"), (3, "SIGQUIT 退出并转储")]
    i = idx % len(cases)
    num, desc = cases[i]
    wrong = [c[1] for c in cases if c[1] != desc][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "kill_signal", idx),
        f"`kill -{num}` 发送的是哪个信号？", desc, wrong),
        f"{num} 号信号是 {desc}。",
        topic="进程管理", goal="记住常见信号编号",
        points=["9 强制终止", "15 优雅终止（默认）", "1 重载配置"],
    )


def _build_nice_value(idx: int) -> dict:
    """nice 值优先级。容量 = 20。"""
    n = idx % 20 - 10          # -10..9
    desc = "更高优先级" if n < 0 else ("更低优先级" if n > 0 else "默认优先级")
    correct = desc
    wrong = [v for v in ["更高优先级", "更低优先级", "默认优先级"] if v != desc][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "nice_value", idx),
        f"进程的 nice 值是 {n}，它的调度优先级？", correct, wrong),
        f"nice {n} → {desc}。nice 范围 -20（最高）到 19（最低）。",
        topic="进程管理", goal="理解 nice 值与优先级",
        points=["-20 最高 19 最低", "负值需 root", "nice 19 最低优先"],
    )


def _build_proc_count(idx: int) -> dict:
    """进程状态统计。容量 = 100。"""
    n = idx + 1
    return with_explain(fill(
        f"`ps -e --no-headers | wc -l` 输出 {n}，表示系统有多少个进程？", str(n)),
        f"ps -e 列出所有进程，--no-headers 去掉标题，wc -l 计数 → {n} 个。",
        topic="进程管理", goal="统计进程数量",
        points=["ps -e 所有进程", "--no-headers 去标题", "wc -l 计数"],
    )


def _build_free_mem(idx: int) -> dict:
    """内存使用率。容量 = 20×20=400。"""
    total = 2048 + (idx // 40) % 60 * 1024      # 2-61 GB
    used = int(total * (0.1 + idx % 40 * 0.022))
    pct = round(used / total * 100)
    correct = f"{pct}%"
    return with_explain(fill(
        f"系统总内存 {total}MB，已用 {used}MB，使用率是多少？", correct),
        f"{used}/{total} = {pct}%。可用内存要看 available 不是 free。",
        topic="进程管理", goal="算内存使用率",
        points=["看 available 不看 free", "buff/cache 可回收", "free -h 人类可读"],
    )


def _build_user_groups(idx: int) -> dict:
    """用户所属组数。容量 = 20（组数 1-20）。"""
    n = idx + 1
    allg = ["alice", "dev", "ops", "test", "qa", "docker", "wheel",
            "sudo", "admin", "staff", "users", "disk", "audio", "video",
            "render", "input", "kvm", "libvirt", "netdev", "systemd-journal"]
    grp = allg[:n]
    correct = str(n)
    return with_explain(fill(
        f"`groups alice` 输出 `alice : {' '.join(grp)}`，alice 属于几个组？",
        correct),
        f"冒号后是所属组，共 {n} 个（第一个 alice 是主组）。",
        topic="权限管理", goal="读 groups 命令输出",
        points=["第一个是主组", "其余是附加组", "id 命令也能看"],
    )


def _build_passwd_field(idx: int) -> dict:
    """passwd 字段位置。容量 = 7。"""
    fields = ["用户名", "密码占位", "UID", "GID", "描述", "家目录", "登录 shell"]
    i = idx % 7
    correct = fields[i]
    wrong = [f for j, f in enumerate(fields) if j != i][:3]
    return with_explain(fill(
        f"/etc/passwd 的第 {i + 1} 个字段是什么？（用冒号分隔）", correct),
        f"/etc/passwd 格式：用户名:密码:UID:GID:描述:家目录:shell。"
        f"第 {i + 1} 个是 {correct}。",
        topic="权限管理", goal="记住 passwd 的字段顺序",
        points=["7 个字段", "密码位是 x", "第 3 是 UID"],
    )


def _build_shadow_field(idx: int) -> dict:
    """shadow 字段位置。容量 = 9。"""
    fields = ["用户名", "加密密码", "最近改密日期", "最短使用天数",
              "最长使用天数", "警告天数", "不活跃天数", "过期日期", "保留"]
    i = idx % 9
    correct = fields[i]
    wrong = [f for j, f in enumerate(fields) if j != i][:3]
    return with_explain(fill(
        f"/etc/shadow 的第 {i + 1} 个字段是什么？", correct),
        f"/etc/shadow 有 9 个字段，第 {i + 1} 个是 {correct}。",
        topic="权限管理", goal="记住 shadow 的字段顺序",
        points=["9 个字段", "密码是加密的", "只有 root 可读"],
    )


def _build_yum_install(idx: int) -> dict:
    """包管理命令。容量 = 8。"""
    cases = [("安装软件包", "dnf install <pkg>"), ("卸载软件包", "dnf remove <pkg>"),
             ("搜索软件包", "dnf search <pkg>"), ("更新所有包", "dnf update"),
             ("查看包信息", "dnf info <pkg>"), ("列出已安装", "dnf list installed"),
             ("清理缓存", "dnf clean all"), ("查看包来自哪个仓库", "dnf repoquery -i <pkg>")]
    i = idx % len(cases)
    need, cmd = cases[i]
    wrong = [c[1] for c in cases if c[1] != cmd][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "yum_install", idx),
        f"要「{need}」，应使用？", cmd, wrong),
        f"{cmd}。dnf 是 yum 的后继，命令兼容。",
        topic="软件包管理", goal="用 dnf 管理包",
        points=["dnf/yum 命令兼容", "install 安装", "remove 卸载"],
    )


def _build_apt_install(idx: int) -> dict:
    """apt 命令。容量 = 8。"""
    cases = [("安装软件包", "apt install <pkg>"), ("卸载", "apt remove <pkg>"),
             ("彻底卸载含配置", "apt purge <pkg>"), ("更新索引", "apt update"),
             ("升级所有包", "apt upgrade"), ("搜索", "apt search <pkg>"),
             ("查看包信息", "apt show <pkg>"), ("清理", "apt autoremove")]
    i = idx % len(cases)
    need, cmd = cases[i]
    wrong = [c[1] for c in cases if c[1] != cmd][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "apt_install", idx),
        f"在 Debian/Ubuntu 上要「{need}」，应使用？", cmd, wrong),
        f"{cmd}。Debian 系用 apt，RHEL 系用 dnf。",
        topic="软件包管理", goal="用 apt 管理包",
        points=["apt install 安装", "purge 删配置", "autoremove 清孤儿"],
    )


def _build_service_cmd(idx: int) -> dict:
    """systemctl 命令。容量 = 8。"""
    cases = [("启动服务", "systemctl start <svc>"), ("停止", "systemctl stop <svc>"),
             ("重启", "systemctl restart <svc>"), ("平滑重载配置", "systemctl reload <svc>"),
             ("开机自启", "systemctl enable <svc>"), ("取消自启", "systemctl disable <svc>"),
             ("查看状态", "systemctl status <svc>"), ("查看日志", "journalctl -u <svc>")]
    i = idx % len(cases)
    need, cmd = cases[i]
    wrong = [c[1] for c in cases if c[1] != cmd][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "service_cmd", idx),
        f"要「{need}」，应使用？", cmd, wrong),
        f"{cmd}。reload 不中断服务，restart 会重启。",
        topic="服务管理", goal="用 systemctl 管理服务",
        points=["start/stop/restart", "reload 不中断", "enable 开机自启"],
    )


def _build_ssh_option(idx: int) -> dict:
    """ssh 参数。容量 = 8。"""
    cases = [("指定端口", "-p 2222"), ("指定私钥", "-i ~/.ssh/id_ed25519"),
             ("端口转发", "-L 8080:localhost:80"), ("免密登录", "ssh-copy-id user@host"),
             ("执行远程命令", "ssh user@host 'ls'"), ("详细调试", "-v"),
             ("压缩传输", "-C"), ("禁止伪终端", "-T")]
    i = idx % len(cases)
    need, opt = cases[i]
    wrong = [c[1] for c in cases if c[1] != opt][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "ssh_option", idx),
        f"要「{need}」，ssh 应加？", opt, wrong),
        f"{opt}。注意 ssh 的端口参数是小写 -p，scp 是大写 -P。",
        topic="网络", goal="记住 ssh 常用参数",
        points=["ssh -p 小写", "scp -P 大写", "-L 本地转发"],
    )


def _build_firewall_cmd(idx: int) -> dict:
    """firewalld 命令。容量 = 8。"""
    cases = [("查看已开放端口", "firewall-cmd --list-all"),
             ("永久开放端口", "firewall-cmd --permanent --add-port=8080/tcp"),
             ("重新加载", "firewall-cmd --reload"),
             ("开放服务", "firewall-cmd --permanent --add-service=http"),
             ("移除端口", "firewall-cmd --permanent --remove-port=8080/tcp"),
             ("查看区域", "firewall-cmd --get-zones"),
             ("添加源地址", "firewall-cmd --permanent --add-source=10.0.0.0/24"),
             ("查看运行时", "firewall-cmd --list-ports")]
    i = idx % len(cases)
    need, cmd = cases[i]
    wrong = [c[1] for c in cases if c[1] != cmd][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "firewall_cmd", idx),
        f"要「{need}」，应使用？", cmd, wrong),
        f"{cmd}。--permanent 改配置，--reload 才生效。",
        topic="网络", goal="用 firewalld 管理防火墙",
        points=["--permanent 永久", "--reload 生效", "运行时立即生效但不持久"],
    )


def _build_disk_partition(idx: int) -> dict:
    """分区方案。容量 = 6。"""
    cases = [("/boot", "1GB（存放内核和引导）"), ("/", "剩余空间（根分区）"),
             ("swap", "内存的 1-2 倍（或 8-16GB）"), ("/home", "用户数据（单独分区便于重装）"),
             ("/var", "日志和数据库（避免撑爆根）"), ("/tmp", "临时文件（可独立加 noexec）")]
    i = idx % len(cases)
    part, desc = cases[i]
    wrong = [c[1] for c in cases if c[1] != desc][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "disk_partition", idx),
        f"分区 {part} 的典型规划是？", desc, wrong),
        f"{part} → {desc}。",
        topic="磁盘管理", goal="记住常见分区规划",
        points=["/boot 1GB", "swap 8-16GB", "关键目录独立分区"],
    )


def _build_lvm_cmd(idx: int) -> dict:
    """LVM 命令。容量 = 8。"""
    cases = [("创建物理卷", "pvcreate /dev/sdb1"), ("创建卷组", "vgcreate vg0 /dev/sdb1"),
             ("创建逻辑卷", "lvcreate -L 10G -n lv0 vg0"), ("扩展逻辑卷", "lvextend -L +5G /dev/vg0/lv0"),
             ("扩展文件系统", "xfs_growfs /data"), ("查看卷组", "vgs"),
             ("查看逻辑卷", "lvs"), ("缩小前必须卸载", "umount /data")]
    i = idx % len(cases)
    need, cmd = cases[i]
    wrong = [c[1] for c in cases if c[1] != cmd][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "lvm_cmd", idx),
        f"要「{need}」，应使用？", cmd, wrong),
        f"{cmd}。LVM 三层：PV → VG → LV。",
        topic="磁盘管理", goal="用 LVM 管理存储",
        points=["PV→VG→LV 三层", "xfs 只能扩不能缩", "扩容后要扩文件系统"],
    )


def _build_cron_perm(idx: int) -> dict:
    """cron 文件权限。容量 = 6。"""
    cases = [("/etc/crontab", "root 可读写的系统 crontab"),
             ("/var/spool/cron/<user>", "用户私有 crontab"),
             ("/etc/cron.d/", "第三方包的定时任务"),
             ("/etc/cron.daily/", "每天执行一次的脚本"),
             ("/etc/cron.hourly/", "每小时执行一次"),
             ("/etc/cron.weekly/", "每周执行一次")]
    i = idx % len(cases)
    path, desc = cases[i]
    wrong = [c[1] for c in cases if c[1] != desc][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "cron_perm", idx),
        f"{path} 的用途是？", desc, wrong),
        f"{path} → {desc}。",
        topic="服务管理", goal="知道 cron 各目录用途",
        points=["/etc/cron.d 第三方", "cron.daily 每天", "spool/cron 是用户私有"],
    )


def _build_tar_compress(idx: int) -> dict:
    """压缩命令选哪个。容量 = 6。"""
    cases = [("创建 .tar.gz", "tar -czf out.tar.gz dir/"),
             ("解压 .tar.gz", "tar -xzf out.tar.gz"),
             ("创建 .tar.bz2", "tar -cjf out.tar.bz2 dir/"),
             ("解压 .tar.xz", "tar -xJf out.tar.xz"),
             ("只查看内容不解压", "tar -tzf out.tar.gz"),
             ("解压到指定目录", "tar -xzf out.tar.gz -C /data")]
    i = idx % len(cases)
    need, cmd = cases[i]
    wrong = [c[1] for c in cases if c[1] != cmd][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "tar_compress", idx),
        f"要「{need}」，应使用？", cmd, wrong),
        f"{cmd}。z=gzip，j=bzip2，J=xz，t=列表，C=指定目录。",
        topic="压缩与打包", goal="用 tar 压缩解压",
        points=["c 创建 x 解压 t 列表", "z/j/J 对应压缩算法", "-C 指定目录"],
    )


def _build_grep_options(idx: int) -> dict:
    """grep 参数。容量 = 8。"""
    cases = [("忽略大小写", "-i"), ("递归目录", "-r"), ("反向匹配", "-v"),
             ("只输出匹配部分", "-o"), ("显示行号", "-n"), ("计数", "-c"),
             ("只输出文件名", "-l"), ("匹配整个单词", "-w")]
    i = idx % len(cases)
    need, opt = cases[i]
    wrong = [c[1] for c in cases if c[1] != opt][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "grep_options", idx),
        f"要「{need}」，grep 应加？", opt, wrong),
        f"{opt}。",
        topic="文本处理", goal="记住 grep 常用参数",
        points=["-i 忽略大小写", "-v 反向", "-o 只输出匹配"],
    )


def _build_find_perm(idx: int) -> dict:
    """find 权限查找。容量 = 6。"""
    cases = [("恰好 777", "-perm 777"), ("至少包含 u+w", "-perm -200"),
             ("任意一位匹配", "-perm /111"), ("SUID 文件", "-perm -4000"),
             ("SGID 文件", "-perm -2000"), ("全局可写", "-perm -002")]
    i = idx % len(cases)
    need, opt = cases[i]
    wrong = [c[1] for c in cases if c[1] != opt][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "find_perm", idx),
        f"要查找「{need}」的文件，find -perm 应写？", opt, wrong),
        f"{opt}。- 表示至少包含，/ 表示任意一位，无符号表示恰好。",
        topic="文件查找", goal="用 find -perm 查权限",
        points=["无符号=恰好", "- = 至少包含", "/ = 任意一位"],
    )




# ==========================================================================
# 弱章补强：文件查找 / 服务 / 网络 / 打包（高基数）
# ==========================================================================
def _build_find_exec(idx: int) -> dict:
    """find -exec 占位符。容量 = 6。"""
    cases = [("对每个结果执行命令", "\\;"), ("批量传给命令", "+"),
             ("当前文件路径占位", "{}"), ("只匹配文件名", "-name"),
             ("按修改时间", "-mtime"), ("按类型", "-type")]
    i = idx % len(cases)
    need, opt = cases[i]
    wrong = [c[1] for c in cases if c[1] != opt][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "find_exec", idx),
        f"要「{need}」，find 应使用？", opt, wrong),
        f"{opt}。`\\;` 每个结果执行一次，`+` 批量传给命令。",
        topic="文件查找", goal="用 find -exec",
        points=["{} 是占位符", "\\; 逐个执行", "+ 批量执行"],
    )


def _build_locate_vs_find(idx: int) -> dict:
    """locate 与 find 区别。容量 = 4。"""
    cases = [("速度快，靠预建数据库", "locate", "locate 快但依赖 mlocate.db"),
             ("实时遍历文件系统", "find", "find 实时但慢"),
             ("需要 updatedb 更新数据库", "locate", "updatedb 刷新 mlocate.db"),
             ("可按 inode 查找", "find", "find -inum 按 inode")]
    i = idx % len(cases)
    need, cmd, why = cases[i]
    wrong = [c[1] for c in cases if c[1] != cmd][:3]
    wrong += ["which", "whereis"]
    return with_explain(choice(
        seeded(_SUBJECT, "locate_find", idx),
        f"{need}的是哪个命令？", cmd, wrong),
        f"{cmd}。locate 快但依赖数据库，find 实时但慢。",
        topic="文件查找", goal="区分 locate 和 find",
        points=["locate 查数据库", "find 实时", "updatedb 更新库"],
    )


def _build_journalctl_filter(idx: int) -> dict:
    """journalctl 参数。容量 = 10。"""
    cases = [("只看某服务", "-u nginx"), ("只看本次启动", "-b"),
             ("看内核消息", "-k"), ("按优先级", "-p err"),
             ("实时跟踪", "-f"), ("看最近 100 行", "-n 100"),
             ("按时间范围", "--since '1 hour ago'"), ("看某个进程", "_PID=1234"),
             ("只显示字段", "-o json"), ("看启动耗时", "--list-boots")]
    i = idx % len(cases)
    need, opt = cases[i]
    wrong = [c[1] for c in cases if c[1] != opt][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "journalctl_filter", idx),
        f"要「{need}」，journalctl 应加？", opt, wrong),
        f"{opt}。",
        topic="服务管理", goal="用 journalctl 过滤日志",
        points=["-u 指定服务", "-b 本次启动", "-p 优先级"],
    )


def _build_sysctl_config(idx: int) -> dict:
    """sysctl 配置文件位置。容量 = 4。"""
    cases = [("推荐的新式位置", "/etc/sysctl.d/*.conf"),
             ("传统主配置", "/etc/sysctl.conf"),
             ("运行时立即生效", "sysctl -w"),
             ("查看当前值", "sysctl -a")]
    i = idx % len(cases)
    need, path = cases[i]
    wrong = [c[1] for c in cases if c[1] != path][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "sysctl_config", idx),
        f"{need}应使用？", path, wrong),
        f"{path}。写入配置文件重启后仍生效，sysctl -w 只临时。",
        topic="网络", goal="知道 sysctl 配置写在哪",
        points=["/etc/sysctl.d 推荐", "sysctl -w 临时", "sysctl -p 重载"],
    )


def _build_ss_option(idx: int) -> dict:
    """ss 参数。容量 = 10。"""
    cases = [("监听中的端口", "ss -tlnp"), ("所有连接", "ss -a"),
             ("只 TCP", "ss -t"), ("只 UDP", "ss -u"),
             ("显示进程", "ss -p"), ("数字显示", "ss -n"),
             ("按状态过滤", "ss state established"), ("统计摘要", "ss -s"),
             ("显示扩展信息", "ss -e"), ("持续监控", "ss -m")]
    i = idx % len(cases)
    need, opt = cases[i]
    wrong = [c[1] for c in cases if c[1] != opt][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "ss_option", idx),
        f"要「{need}」，ss 应使用？", opt, wrong),
        f"{opt}。l=监听，n=数字，p=进程，t=TCP，u=UDP。",
        topic="网络", goal="用 ss 查网络连接",
        points=["-l 监听", "-n 数字", "-p 进程"],
    )


def _build_netstat_legacy(idx: int) -> dict:
    """netstat 与 ss 的关系。容量 = 4。"""
    cases = [("现代发行版推荐", "ss"), ("传统工具，已逐渐废弃", "netstat"),
             ("ss 来自哪个包", "iproute2"), ("netstat 来自", "net-tools")]
    i = idx % len(cases)
    need, ans = cases[i]
    wrong = [c[1] for c in cases if c[1] != ans][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "netstat_legacy", idx),
        f"{need}？", ans, wrong),
        f"{ans}。新发行版默认只有 iproute2（含 ss）。",
        topic="网络", goal="知道 ss 取代 netstat",
        points=["ss 是现代工具", "netstat 已废弃", "都在 iproute2/net-tools"],
    )


def _build_package_query(idx: int) -> dict:
    """查包属于哪个文件。容量 = 4。"""
    cases = [("Debian 系查文件属主", "dpkg -S /usr/bin/nginx"),
             ("RHEL 系查文件属主", "rpm -qf /usr/bin/nginx"),
             ("Debian 系列出包内文件", "dpkg -L nginx"),
             ("RHEL 系列出包内文件", "rpm -ql nginx")]
    i = idx % len(cases)
    need, cmd = cases[i]
    wrong = [c[1] for c in cases if c[1] != cmd][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "package_query", idx),
        f"{need}应使用？", cmd, wrong),
        f"{cmd}。-S/-qf 反查，-L/-ql 正查。",
        topic="软件包管理", goal="用包管理器查文件归属",
        points=["dpkg -S 反查", "rpm -qf 反查", "dpkg -L 正查"],
    )


def _build_repo_config(idx: int) -> dict:
    """repo 文件位置。容量 = 4。"""
    cases = [("RHEL/CentOS", "/etc/yum.repos.d/*.repo"),
             ("Debian/Ubuntu", "/etc/apt/sources.list.d/*.list"),
             ("RHEL 主配置", "/etc/dnf/dnf.conf"),
             ("APT 主配置", "/etc/apt/apt.conf.d/")]
    i = idx % len(cases)
    sysname, path = cases[i]
    wrong = [c[1] for c in cases if c[1] != path][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "repo_config", idx),
        f"{sysname} 的软件源配置在？", path, wrong),
        f"{path}。",
        topic="软件包管理", goal="知道软件源配置位置",
        points=["yum.repos.d 是 RHEL", "sources.list.d 是 Debian", "改完要 refresh"],
    )


def _build_sed_delete(idx: int) -> dict:
    """sed 删除行。容量 = 4。"""
    cases = [("删除第 5 行", "sed '5d'"), ("删除含 pattern 的行", "sed '/pattern/d'"),
             ("删除空行", "sed '/^$/d'"), ("删除最后一行", "sed '$d'")]
    i = idx % len(cases)
    need, cmd = cases[i]
    wrong = [c[1] for c in cases if c[1] != cmd][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "sed_delete", idx),
        f"要「{need}」，应使用？", cmd, wrong),
        f"{cmd}。d 是删除命令。",
        topic="文本处理", goal="用 sed 删除行",
        points=["d 删除", "/pattern/d 按模式", "$ 是最后一行"],
    )


def _build_awk_condition(idx: int) -> dict:
    """awk 条件过滤。容量 = 4。"""
    cases = [("只处理第 3 列大于 100 的行", "awk '$3 > 100'"),
             ("打印第 1 和第 3 列", "awk '{print $1, $3}'"),
             ("按逗号分隔", "awk -F, '{print $1}'"),
             ("统计行数", "awk 'END{print NR}'")]
    i = idx % len(cases)
    need, cmd = cases[i]
    wrong = [c[1] for c in cases if c[1] != cmd][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "awk_condition", idx),
        f"要「{need}」，应使用？", cmd, wrong),
        f"{cmd}。",
        topic="文本处理", goal="用 awk 条件过滤",
        points=["条件放最后", "-F 指定分隔符", "NR 是行号"],
    )


def _build_crontab_edit(idx: int) -> dict:
    """crontab 命令。容量 = 6。"""
    cases = [("编辑当前用户任务", "crontab -e"), ("列出任务", "crontab -l"),
             ("删除所有任务", "crontab -r"), ("编辑指定用户的", "crontab -u user -e"),
             ("查看某个用户的", "crontab -u user -l"), ("查看 cron 服务状态", "systemctl status crond")]
    i = idx % len(cases)
    need, cmd = cases[i]
    wrong = [c[1] for c in cases if c[1] != cmd][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "crontab_edit", idx),
        f"要「{need}」，应使用？", cmd, wrong),
        f"{cmd}。注意 -r 是删除不是重载。",
        topic="服务管理", goal="用 crontab 管理定时任务",
        points=["-e 编辑", "-l 列出", "-r 删除（危险）"],
    )


def _build_rsync_option(idx: int) -> dict:
    """rsync 参数。容量 = 8。"""
    cases = [("归档模式（含权限时间）", "-a"), ("显示进度", "--progress"),
             ("删除目标端多余文件", "--delete"), ("压缩传输", "-z"),
             ("干跑（只看不动）", "-n"), ("只同步更新", "-u"),
             ("排除某目录", "--exclude 'logs/'"), ("显示版本", "--version")]
    i = idx % len(cases)
    need, opt = cases[i]
    wrong = [c[1] for c in cases if c[1] != opt][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "rsync_option", idx),
        f"要「{need}」，rsync 应加？", opt, wrong),
        f"{opt}。-a 已含 -rlptgoD。",
        topic="压缩与打包", goal="记住 rsync 常用参数",
        points=["-a 归档", "--delete 镜像", "-n 干跑"],
    )


def _build_chmod_special(idx: int) -> dict:
    """特殊权限位。容量 = 4。"""
    cases = [("SUID（4）", "以文件属主身份执行"), ("SGID（2）", "以文件属组身份执行"),
             ("Sticky（1）", "只有属主能删自己的文件"), ("SGID 在目录上", "新文件继承该目录的组")]
    i = idx % len(cases)
    bit, meaning = cases[i]
    wrong = [c[1] for c in cases if c[1] != meaning][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "chmod_special", idx),
        f"特殊权限位 {bit} 的作用是？", meaning, wrong),
        f"{bit} → {meaning}。",
        topic="权限管理", goal="理解 SUID/SGID/Sticky",
        points=["4=SUID 2=SGID 1=Sticky", "SUID 以属主执行", "Sticky 防误删"],
    )




# ==========================================================================
# 弱章补容量（L3/L6/L7/L8/L9）
# ==========================================================================
def _build_find_size_mb(idx: int) -> dict:
    """按大小查文件（数值化）。容量 = 100。"""
    mb = 1 + idx
    correct = f"+{mb}M"
    wrong = [f"-{mb}M", f"{mb}M", f"+{mb}k"]
    return with_explain(choice(
        seeded(_SUBJECT, "find_size_mb", idx),
        f"查找**大于** {mb}MB 的文件，find -size 应写？", correct, wrong),
        f"+{mb}M 表示大于 {mb}MB。+ 大于、- 小于、无符号恰好。",
        topic="文件查找", goal="按大小精确查找文件",
        points=["+ 大于", "- 小于", "M 是兆"],
    )


def _build_find_mtime(idx: int) -> dict:
    """按修改时间查。容量 = 30。"""
    days = idx + 1
    correct = f"-mtime +{days}"
    wrong = [f"-mtime -{days}", f"-mtime {days}", f"-mmin +{days}"]
    return with_explain(choice(
        seeded(_SUBJECT, "find_mtime", idx),
        f"查找**{days} 天前**修改过的文件，find 应写？", correct, wrong),
        f"-mtime +{days} 表示 {days} 天前修改。+ 表示更早。",
        topic="文件查找", goal="按修改时间查找",
        points=["-mtime 按天", "+ 更早 - 更新", "-mmin 按分钟"],
    )


def _build_find_name_glob(idx: int) -> dict:
    """按名字模式查。容量 = 8。"""
    exts = [".log", ".conf", ".txt", ".py", ".sh", ".tar.gz", ".db", ".bak"]
    e = exts[idx % len(exts)]
    correct = f"-name '*{e}'"
    wrong = [f"-name '{e}'", f"-type f {e}", f"-iname '{e}'"]
    return with_explain(choice(
        seeded(_SUBJECT, "find_name_glob", idx),
        f"查找所有 {e} 文件，find 应写？", correct, wrong),
        f"-name '*{e}'。通配符要加引号，否则被 shell 展开。",
        topic="文件查找", goal="按扩展名查找",
        points=["* 通配符", "要加引号", "-iname 忽略大小写"],
    )


def _build_find_type(idx: int) -> dict:
    """文件类型。容量 = 8。"""
    cases = [("普通文件", "f"), ("目录", "d"), ("符号链接", "l"),
             ("块设备", "b"), ("字符设备", "c"), ("管道", "p"),
             ("socket", "s"), ("空文件", "f -empty")]
    i = idx % len(cases)
    what, t = cases[i]
    wrong = [c[1] for c in cases if c[1] != t][:3]
    return with_explain(fill(
        f"find -type 里，查找{what}用哪个字母？", t),
        f"{what} → {t}。",
        topic="文件查找", goal="记住 find 的文件类型字母",
        points=["f 普通文件", "d 目录", "l 符号链接"],
    )


def _build_journal_prio(idx: int) -> dict:
    """日志优先级。容量 = 8。"""
    cases = [(0, "emerg 系统不可用"), (1, "alert 必须立即处理"),
             (2, "crit 严重"), (3, "err 错误"), (4, "warning 警告"),
             (5, "notice 需注意"), (6, "info 信息"), (7, "debug 调试")]
    i = idx % len(cases)
    n, desc = cases[i]
    wrong = [c[1] for c in cases if c[1] != desc][:3]
    return with_explain(fill(
        f"syslog 优先级 {n} 对应哪个级别？", desc),
        f"{n} = {desc}。数字越小越严重。",
        topic="服务管理", goal="记住 syslog 优先级",
        points=["0 最严重 7 最轻", "emerg 是系统不可用", "err 是错误"],
    )


def _build_systemd_target(idx: int) -> dict:
    """target 与运行级别。容量 = 6。"""
    cases = [("multi-user.target", "多用户命令行模式（相当于运行级别 3）"),
             ("graphical.target", "图形界面模式（相当于运行级别 5）"),
             ("poweroff.target", "关机（相当于运行级别 0）"),
             ("reboot.target", "重启（相当于运行级别 6）"),
             ("rescue.target", "救援模式（相当于运行级别 1）"),
             ("emergency.target", "紧急模式（最小环境）")]
    i = idx % len(cases)
    tgt, desc = cases[i]
    wrong = [c[1] for c in cases if c[1] != desc][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "systemd_target", idx),
        f"{tgt} 对应？", desc, wrong),
        f"{tgt} → {desc}。",
        topic="服务管理", goal="记住 systemd target 与运行级别",
        points=["multi-user 是级别 3", "graphical 是级别 5", "poweroff 是级别 0"],
    )


def _build_systemd_analyze(idx: int) -> dict:
    """启动耗时分析。容量 = 6。"""
    cases = [("查看启动总耗时", "systemd-analyze"),
             ("查看各服务启动耗时", "systemd-analyze blame"),
             ("生成启动图", "systemd-analyze plot > boot.svg"),
             ("查看关键链", "systemd-analyze critical-chain"),
             ("查看内核耗时", "systemd-analyze | head -1"),
             ("查看固件耗时", "systemd-analyze | tail -3")]
    i = idx % len(cases)
    need, cmd = cases[i]
    wrong = [c[1] for c in cases if c[1] != cmd][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "systemd_analyze", idx),
        f"要「{need}」，应使用？", cmd, wrong),
        f"{cmd}。",
        topic="服务管理", goal="用 systemd-analyze 分析启动",
        points=["blame 看各服务", "critical-chain 关键链", "plot 生成图"],
    )


def _build_tcp_flags(idx: int) -> dict:
    """TCP 标志位。容量 = 6。"""
    cases = [("SYN", "发起连接"), ("ACK", "确认"), ("FIN", "正常关闭"),
             ("RST", "强制重置"), ("PSH", "推送数据"), ("URG", "紧急数据")]
    i = idx % len(cases)
    flag, meaning = cases[i]
    wrong = [c[1] for c in cases if c[1] != meaning][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "tcp_flags", idx),
        f"TCP 标志位 {flag} 的作用是？", meaning, wrong),
        f"{flag} → {meaning}。三次握手用 SYN/SYN-ACK/ACK。",
        topic="网络", goal="记住 TCP 标志位",
        points=["SYN 发起", "FIN 正常关闭", "RST 强制重置"],
    )


def _build_osi_layer(idx: int) -> dict:
    """OSI 层次。容量 = 7。"""
    layers = ["物理层", "数据链路层", "网络层", "传输层",
              "会话层", "表示层", "应用层"]
    i = idx % 7
    correct = layers[i]
    wrong = [l for j, l in enumerate(layers) if j != i][:3]
    return with_explain(fill(
        f"OSI 七层模型的第 {i + 1} 层是什么？", correct),
        f"OSI 七层从下到上：物理、数据链路、网络、传输、会话、表示、应用。"
        f"第 {i + 1} 层是 {correct}。",
        topic="网络", goal="记住 OSI 七层",
        points=["下四层是传输相关", "上三层是应用相关", "TCP/IP 是四层"],
    )


def _build_ip_class(idx: int) -> dict:
    """IP 地址分类。容量 = 5。"""
    cases = [("10.0.0.0/8", "A 类私有地址"), ("172.16.0.0/12", "B 类私有地址"),
             ("192.168.0.0/16", "C 类私有地址"), ("127.0.0.0/8", "环回地址"),
             ("224.0.0.0/4", "组播地址")]
    i = idx % len(cases)
    net, desc = cases[i]
    wrong = [c[1] for c in cases if c[1] != desc][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "ip_class", idx),
        f"{net} 属于？", desc, wrong),
        f"{net} → {desc}。私有地址不会在公网路由。",
        topic="网络", goal="记住私有地址段",
        points=["10/8 是 A 类私有", "172.16/12 是 B 类", "192.168/16 是 C 类"],
    )


def _build_subnet_mask(idx: int) -> dict:
    """子网掩码与 CIDR 换算。容量 = 12。"""
    masks = {24: "255.255.255.0", 16: "255.255.0.0", 8: "255.0.0.0",
             25: "255.255.255.128", 26: "255.255.255.192",
             27: "255.255.255.224", 28: "255.255.255.240",
             29: "255.255.255.248", 30: "255.255.255.252",
             20: "255.255.240.0", 22: "255.255.252.0", 12: "255.240.0.0"}
    keys = sorted(masks)
    cidr = keys[idx % len(keys)]
    correct = masks[cidr]
    wrong = [masks[k] for k in keys if k != cidr][:3]
    return with_explain(fill(
        f"/{cidr} 对应的子网掩码是什么？", correct),
        f"/{cidr} → {correct}。掩码是网络位的 1。",
        topic="网络", goal="CIDR 与掩码换算",
        points=["掩码 = 网络位全 1", "/24 是 255.255.255.0", "/16 是 255.255.0.0"],
    )


def _build_dns_record(idx: int) -> dict:
    """DNS 记录类型。容量 = 8。"""
    cases = [("A", "IPv4 地址"), ("AAAA", "IPv6 地址"), ("CNAME", "别名"),
             ("MX", "邮件服务器"), ("TXT", "文本记录"), ("NS", "权威服务器"),
             ("PTR", "反向解析"), ("SOA", "区域起始授权")]
    i = idx % len(cases)
    rec, meaning = cases[i]
    wrong = [c[1] for c in cases if c[1] != meaning][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "dns_record", idx),
        f"DNS 记录类型 {rec} 表示？", meaning, wrong),
        f"{rec} → {meaning}。",
        topic="网络", goal="记住 DNS 记录类型",
        points=["A 是 IPv4", "AAAA 是 IPv6", "CNAME 是别名"],
    )


def _build_http_status(idx: int) -> dict:
    """HTTP 状态码。容量 = 8。"""
    cases = [(200, "成功"), (301, "永久重定向"), (403, "禁止访问"),
             (404, "未找到"), (500, "服务器内部错误"), (502, "网关错误"),
             (503, "服务不可用"), (302, "临时重定向")]
    i = idx % len(cases)
    code, meaning = cases[i]
    wrong = [c[1] for c in cases if c[1] != meaning][:3]
    return with_explain(fill(
        f"HTTP 状态码 {code} 表示？", meaning),
        f"{code} → {meaning}。",
        topic="网络", goal="记住 HTTP 状态码",
        points=["2xx 成功", "4xx 客户端错", "5xx 服务端错"],
    )


def _build_gzip_vs_bzip(idx: int) -> dict:
    """压缩算法对比。容量 = 4。"""
    cases = [("速度快、通用", "gzip"), ("压缩率更高、更慢", "bzip2"),
             ("压缩率最高、最慢", "xz"), ("几乎不压缩、只打包", "tar")]
    i = idx % len(cases)
    need, alg = cases[i]
    wrong = [c[1] for c in cases if c[1] != alg][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "gzip_vs_bzip", idx),
        f"{need}的压缩工具是？", alg, wrong),
        f"{alg} —— {need}。",
        topic="压缩与打包", goal="按需求选压缩算法",
        points=["gzip 最快", "bzip2 折中", "xz 压缩率最高"],
    )


def _build_archive_list(idx: int) -> dict:
    """查看压缩包内容。容量 = 6。"""
    cases = [(".tar.gz", "tar -tzf f.tar.gz"), (".tar.bz2", "tar -tjf f.tar.bz2"),
             (".tar.xz", "tar -tJf f.tar.xz"), (".zip", "unzip -l f.zip"),
             (".gz", "zcat f.gz | head"), (".tar", "tar -tf f.tar")]
    i = idx % len(cases)
    ext, cmd = cases[i]
    wrong = [c[1] for c in cases if c[1] != cmd][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "archive_list", idx),
        f"查看 {ext} 的内容而不解压，应使用？", cmd, wrong),
        f"{cmd}。t 是 list，配合 z/j/J。",
        topic="压缩与打包", goal="查看压缩包内容",
        points=["t 是列表", "z=j=gzip bzip2", "unzip -l 看 zip"],
    )


def _build_ssh_tunnel(idx: int) -> dict:
    """ssh 隧道类型。容量 = 6。"""
    cases = [("把远程端口映射到本地", "-L 8080:localhost:80", "本地转发"),
             ("把本地端口映射到远程", "-R 9000:localhost:3000", "远程转发"),
             ("建 SOCKS 代理", "-D 1080", "动态转发"),
             ("只建隧道不执行命令", "-N", "配合 -f 后台"),
             ("后台运行", "-f", "配合 -N"),
             ("跳板机中转", "-J user@jump", "ProxyJump")]
    i = idx % len(cases)
    need, opt, why = cases[i]
    wrong = [c[1] for c in cases if c[1] != opt][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "ssh_tunnel", idx),
        f"要「{need}」，ssh 应加？", opt, wrong),
        f"{opt} —— {why}。",
        topic="综合实战", goal="用 ssh 建隧道",
        points=["-L 本地转发", "-R 远程转发", "-D SOCKS 代理"],
    )


def _build_log_rotation(idx: int) -> dict:
    """logrotate 参数。容量 = 6。"""
    cases = [("每天轮转", "daily"), ("每周轮转", "weekly"),
             ("保留 7 份", "rotate 7"), ("压缩旧日志", "compress"),
             ("不轮转空文件", "notifempty"), ("轮转后重载服务", "postrotate")]
    i = idx % len(cases)
    need, opt = cases[i]
    wrong = [c[1] for c in cases if c[1] != opt][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "log_rotation", idx),
        f"要「{need}」，logrotate 应写？", opt, wrong),
        f"{opt}。logrotate 配置在 /etc/logrotate.d/。",
        topic="服务管理", goal="配置 logrotate",
        points=["daily/weekly/monthly", "rotate 保留份数", "compress 压缩"],
    )


# ==========================================================================
# 注册
# ==========================================================================
FAMILIES = [
    GenFamily(1, "chmod_num_sym", "权限管理", "把数字权限读成 rwx 形式",
              ["r=4 w=2 x=1", "三位分别是所有者/组/其他人", "每位是三个位的和"],
              10, 1, 256, _build_chmod_num_sym),
    GenFamily(1, "sym_to_num", "权限管理", "反向把 rwx 读成数字",
              ["每段三位相加", "rwx=7", "r-x=5", "r--=4"],
              8, 1, 256, _build_sym_to_num),
    GenFamily(1, "umask_file", "权限管理", "算 umask 对默认权限的影响",
              ["文件基准 666", "umask 是屏蔽位", "022 得 644"],
              8, 2, 6, _build_umask_file, variant_dim=20),
    GenFamily(1, "umask_dir", "权限管理", "区分文件和目录的计算基准",
              ["目录基准 777", "目录需要 x 位", "文件基准 666"],
              6, 2, 100, _build_umask_dir),
    GenFamily(1, "chmod_symbolic", "权限管理", "算符号模式修改后的权限",
              ["u/g/o/a 分别代表谁", "+/- 增删权限", "r/w/x 对应 4/2/1"],
              8, 2, 96, _build_chmod_symbolic, variant_dim=20),
    GenFamily(2, "arith_expand", "Shell 脚本", "算 $(( )) 的整数结果",
              ["$(( )) 是整数运算", "除法截断不四舍五入", "支持 + - * / % **"],
              10, 1, 40000, _build_arith_expand),
    GenFamily(2, "arith_nested", "Shell 脚本", "注意算术展开里的优先级",
              ["先乘除后加减", "括号可改变顺序", "结果仍是整数"],
              6, 2, 8000, _build_arith_nested),
    GenFamily(2, "test_cond", "Shell 脚本", "判断 test 条件的结果",
              ["-eq/-ne 比较相等", "-gt/-lt 比较大小", "&& 成功时执行"],
              8, 2, 10000, _build_test_cond),
    GenFamily(2, "exit_code", "Shell 脚本", "读命令退出码",
              ["0 = 成功", "非 0 = 失败", "$? 保存上一条的退出码"],
              6, 1, 6, _build_exit_code, variant_dim=20),
    GenFamily(2, "loop_count", "Shell 脚本", "算循环次数",
              ["seq 生成序列", "循环次数 = 序列长度", "$( ) 是命令替换"],
              4, 1, 19, _build_loop_count, variant_dim=20),
    GenFamily(2, "cut_field", "文本处理", "用 cut 精确取字段",
              ["-d 指定分隔符", "-f 字段号从 1 开始", "-f1,3 可取多个"],
              8, 2, 70, _build_cut_field, variant_dim=20),
    GenFamily(2, "awk_field", "文本处理", "用 awk 取字段",
              ["$1 是第一个字段", "$0 是整行", "默认分隔符是空白"],
              8, 2, 270, _build_awk_field),
    GenFamily(2, "sed_sub", "文本处理", "算 sed 替换的结果",
              ["s/old/new/ 替换第一个", "加 g 替换全部", "sed 默认输出到 stdout"],
              8, 2, 36, _build_sed_sub, variant_dim=20),
    GenFamily(2, "wc_lines", "文本处理", "理解 wc 的统计口径",
              ["-l 行数", "-w 单词数", "-c 字节数"],
              4, 1, 40, _build_wc_lines, variant_dim=20),
    GenFamily(2, "pipe_grep_wc", "文本处理", "组合管道命令算结果",
              ["| 把前一个输出给后一个", "grep 过滤", "wc -l 数行"],
              8, 2, 4200, _build_pipe_grep_wc),
    GenFamily(3, "find_size", "文件查找", "用 find -size 表达大小条件",
              ["+ 大于", "- 小于", "M/G/k 是单位"],
              6, 1, 24, _build_find_size, variant_dim=20),
    GenFamily(5, "df_usage", "磁盘管理", "算磁盘使用率",
              ["Use% = used/total", "可用 = total - used", "inode 也会耗尽"],
              6, 1, 2400, _build_df_usage),
    GenFamily(5, "du_sum", "磁盘管理", "理解 du 的汇总",
              ["du 按块统计", "-s 只输出总计", "-h 人类可读"],
              6, 2, 8000, _build_du_sum),
    GenFamily(6, "cron_next", "服务管理", "读 cron 表达式",
              ["分 时 日 月 周", "0 0 * * * 是每天零点", "* 表示任意"],
              8, 2, 32, _build_cron_next, variant_dim=20),
    GenFamily(6, "cron_interval", "服务管理", "读 */N 间隔表达式",
              ["*/N 表示每隔 N", "第一个字段是分钟", "可写离散时间"],
              6, 2, 6, _build_cron_interval, variant_dim=20),
    GenFamily(6, "cron_dow", "服务管理", "读 cron 的星期字段",
              ["0 和 7 都是周日", "1-5 是工作日", "也可写 mon/tue"],
              4, 2, 8, _build_cron_dow, variant_dim=20),
    GenFamily(7, "tcp_port", "网络", "记住常见服务端口",
              ["SSH=22 HTTP=80 HTTPS=443", "数据库端口各不相同", "见 /etc/services"],
              6, 1, 10, _build_tcp_port, variant_dim=20),
    GenFamily(4, "pid_max", "进程管理", "理解 pid_max 的含义",
              ["pid_max 是最大 PID", "进程耗尽导致 fork 失败", "可临时调整"],
              3, 2, 60, _build_pid_max, variant_dim=20),
    GenFamily(4, "uid_range", "权限管理", "记住 uid 分段约定",
              ["0 = root", "1-999 = 系统用户", "1000+ = 普通用户"],
              3, 1, 20, _build_uid_range, variant_dim=20),
    GenFamily(2, "awk_sum", "文本处理", "用 awk 做累加",
              ["$1 是第一字段", "END 块处理完后执行", "s+=$1 累加"],
              6, 2, 20, _build_awk_sum, variant_dim=20),
    GenFamily(2, "sort_unique", "文本处理", "理解 uniq -c 的计数",
              ["uniq 只合并相邻重复", "必须先 sort", "-c 带计数"],
              4, 2, 30, _build_sort_unique, variant_dim=20),
    GenFamily(2, "head_tail_n", "文本处理", "理解 head 的截取",
              ["head -n 取前 N 行", "tail -n 取后 N 行", "tail -f 跟踪追加"],
              4, 1, 40, _build_head_tail_n, variant_dim=20),
    GenFamily(2, "tr_replace", "文本处理", "用 tr 做字符替换",
              ["tr 逐字符映射", "tr -d 删除字符", "tr -s 压缩重复"],
              4, 2, 10, _build_tr_replace, variant_dim=20),
    GenFamily(2, "grep_count", "文本处理", "用 grep -c 计数",
              ["-c 只输出计数", "-v 反向匹配", "-l 只输出文件名"],
              4, 1, 50, _build_grep_count, variant_dim=20),
    GenFamily(1, "chmod_readable", "权限管理", "从权限判断能做哪些操作",
              ["第一段是所有者", "r/w/x 对应 4/2/1", "位运算判断"],
              6, 1, 24, _build_chmod_readable, variant_dim=20),
    GenFamily(1, "chown_result", "权限管理", "理解 chown 的参数格式",
              ["user:group 同时改", "只写 user 只改属主", "需要 root 权限"],
              5, 1, 64, _build_chown_result, variant_dim=20),
    GenFamily(1, "link_count", "文件与目录", "理解硬链接计数",
              ["ls -l 第二列是链接数", "硬链接共享 inode", "目录链接数含 . 和 .."],
              4, 2, 10, _build_link_count, variant_dim=20),
    GenFamily(1, "umask_reverse", "权限管理", "从权限反推 umask",
              ["umask = 666 - 实际权限", "umask 是屏蔽位", "077 得 600"],
              5, 2, 100, _build_umask_reverse),
    GenFamily(5, "df_inode", "磁盘管理", "算 inode 使用率",
              ["inode 存文件元数据", "小文件多会耗尽 inode", "df -i 查看"],
              4, 2, 20, _build_df_inode, variant_dim=20),
    GenFamily(5, "mount_option", "磁盘管理", "理解常见挂载选项",
              ["ro 只读", "noexec/nosuid/nodev 是加固三件套", "remount 重新挂载"],
              5, 2, 6, _build_mount_option, variant_dim=20),
    GenFamily(6, "systemd_state", "服务管理", "读 systemd 服务状态",
              ["active (running) 才是运行", "failed 要看日志", "inactive 是已停止"],
              5, 1, 6, _build_systemd_state, variant_dim=20),
    GenFamily(6, "cron_minutes", "服务管理", "算 cron 一天执行次数",
              ["一天 1440 分钟", "*/N 每隔 N 分钟", "*/60 是每小时"],
              4, 2, 12, _build_cron_minutes, variant_dim=20),
    GenFamily(7, "sysctl_read", "网络", "读懂 sysctl 参数值",
              ["sysctl 查内核参数", "写入配置文件才永久", "ip_forward=1 开转发"],
              4, 2, 100, _build_sysctl_read),
    GenFamily(8, "archive_extract", "压缩与打包", "按扩展名选解压命令",
              ["z=gzip j=bzip2 J=xz", "c 创建 x 解压", "f 指定文件"],
              5, 1, 6, _build_archive_extract, variant_dim=20),
    GenFamily(9, "cpu_count", "进程管理", "读 cpuinfo 判断核心数",
              ["grep -c 计数", "逻辑 CPU 含超线程", "nproc 也能看"],
              3, 1, 8, _build_cpu_count, variant_dim=20),
    GenFamily(9, "umask_persist", "Shell 脚本", "知道 umask 该写在哪",
              ["/etc/profile 全局", "~/.bashrc 当前用户", "改完需重新登录"],
              3, 2, 80, _build_umask_persistency, variant_dim=20),
    GenFamily(4, "ps_sort", "进程管理", "用 ps 排序取前 N",
              ["--sort=-%mem 按内存降序", "第一行是标题", "head 控制行数"],
              5, 1, 100, _build_ps_sort),
    GenFamily(4, "kill_signal", "进程管理", "记住常见信号编号",
              ["9 强制终止", "15 优雅终止", "1 重载配置"],
              5, 2, 8, _build_kill_signal, variant_dim=20),
    GenFamily(4, "nice_value", "进程管理", "理解 nice 值与优先级",
              ["-20 最高 19 最低", "负值需 root", "nice 19 最低优先"],
              4, 2, 20, _build_nice_value, variant_dim=20),
    GenFamily(4, "proc_count", "进程管理", "统计进程数量",
              ["ps -e 所有进程", "--no-headers 去标题", "wc -l 计数"],
              3, 1, 100, _build_proc_count),
    GenFamily(4, "free_mem", "进程管理", "算内存使用率",
              ["看 available 不看 free", "buff/cache 可回收", "free -h 人类可读"],
              5, 1, 2400, _build_free_mem),
    GenFamily(1, "user_groups", "权限管理", "读 groups 命令输出",
              ["第一个是主组", "其余是附加组", "id 也能看"],
              4, 1, 20, _build_user_groups, variant_dim=20),
    GenFamily(1, "passwd_field", "权限管理", "记住 passwd 的字段顺序",
              ["7 个字段", "密码位是 x", "第 3 是 UID"],
              5, 2, 7, _build_passwd_field, variant_dim=20),
    GenFamily(1, "shadow_field", "权限管理", "记住 shadow 的字段顺序",
              ["9 个字段", "密码是加密的", "只有 root 可读"],
              5, 3, 9, _build_shadow_field, variant_dim=20),
    GenFamily(8, "yum_install", "软件包管理", "用 dnf 管理包",
              ["dnf/yum 兼容", "install 安装", "remove 卸载"],
              6, 1, 8, _build_yum_install, variant_dim=20),
    GenFamily(8, "apt_install", "软件包管理", "用 apt 管理包",
              ["apt install 安装", "purge 删配置", "autoremove 清孤儿"],
              6, 1, 8, _build_apt_install, variant_dim=20),
    GenFamily(6, "service_cmd", "服务管理", "用 systemctl 管理服务",
              ["start/stop/restart", "reload 不中断", "enable 开机自启"],
              7, 1, 8, _build_service_cmd, variant_dim=20),
    GenFamily(7, "ssh_option", "网络", "记住 ssh 常用参数",
              ["ssh -p 小写", "scp -P 大写", "-L 本地转发"],
              6, 2, 8, _build_ssh_option, variant_dim=20),
    GenFamily(7, "firewall_cmd", "网络", "用 firewalld 管理防火墙",
              ["--permanent 永久", "--reload 生效", "运行时不即时"],
              7, 2, 8, _build_firewall_cmd, variant_dim=20),
    GenFamily(5, "disk_partition", "磁盘管理", "记住常见分区规划",
              ["/boot 1GB", "swap 8-16GB", "关键目录独立分区"],
              4, 3, 6, _build_disk_partition, variant_dim=20),
    GenFamily(5, "lvm_cmd", "磁盘管理", "用 LVM 管理存储",
              ["PV→VG→LV 三层", "xfs 只能扩不能缩", "扩容后扩文件系统"],
              5, 3, 8, _build_lvm_cmd, variant_dim=20),
    GenFamily(6, "cron_perm", "服务管理", "知道 cron 各目录用途",
              ["/etc/cron.d 第三方", "cron.daily 每天", "spool/cron 用户私有"],
              4, 3, 6, _build_cron_perm, variant_dim=20),
    GenFamily(8, "tar_compress", "压缩与打包", "用 tar 压缩解压",
              ["c 创建 x 解压 t 列表", "z/j/J 对应算法", "-C 指定目录"],
              5, 1, 6, _build_tar_compress, variant_dim=20),
    GenFamily(2, "grep_options", "文本处理", "记住 grep 常用参数",
              ["-i 忽略大小写", "-v 反向", "-o 只输出匹配"],
              5, 1, 8, _build_grep_options, variant_dim=20),
    GenFamily(3, "find_perm", "文件查找", "用 find -perm 查权限",
              ["无符号=恰好", "- = 至少包含", "/ = 任意一位"],
              5, 3, 6, _build_find_perm, variant_dim=20),
    GenFamily(3, "find_exec", "文件查找", "用 find -exec",
              ["{} 是占位符", "分号转义逐个执行", "+ 批量执行"],
              5, 2, 6, _build_find_exec, variant_dim=20),
    GenFamily(3, "locate_find", "文件查找", "区分 locate 和 find",
              ["locate 查数据库", "find 实时", "updatedb 更新库"],
              4, 2, 80, _build_locate_vs_find, variant_dim=20),
    GenFamily(6, "journalctl_filter", "服务管理", "用 journalctl 过滤日志",
              ["-u 指定服务", "-b 本次启动", "-p 优先级"],
              7, 2, 10, _build_journalctl_filter, variant_dim=20),
    GenFamily(7, "sysctl_config", "网络", "知道 sysctl 配置写在哪",
              ["/etc/sysctl.d 推荐", "sysctl -w 临时", "sysctl -p 重载"],
              4, 2, 80, _build_sysctl_config, variant_dim=20),
    GenFamily(7, "ss_option", "网络", "用 ss 查网络连接",
              ["-l 监听", "-n 数字", "-p 进程"],
              7, 2, 10, _build_ss_option, variant_dim=20),
    GenFamily(7, "netstat_legacy", "网络", "知道 ss 取代 netstat",
              ["ss 是现代工具", "netstat 已废弃", "iproute2/net-tools"],
              3, 3, 80, _build_netstat_legacy, variant_dim=20),
    GenFamily(8, "package_query", "软件包管理", "用包管理器查文件归属",
              ["dpkg -S 反查", "rpm -qf 反查", "dpkg -L 正查"],
              5, 3, 80, _build_package_query, variant_dim=20),
    GenFamily(8, "repo_config", "软件包管理", "知道软件源配置位置",
              ["yum.repos.d 是 RHEL", "sources.list.d 是 Debian", "改完要 refresh"],
              4, 3, 80, _build_repo_config, variant_dim=20),
    GenFamily(2, "sed_delete", "文本处理", "用 sed 删除行",
              ["d 删除", "/pattern/d 按模式", "$ 是最后一行"],
              5, 2, 80, _build_sed_delete, variant_dim=20),
    GenFamily(2, "awk_condition", "文本处理", "用 awk 条件过滤",
              ["条件放最后", "-F 指定分隔符", "NR 是行号"],
              5, 2, 80, _build_awk_condition, variant_dim=20),
    GenFamily(6, "crontab_edit", "服务管理", "用 crontab 管理定时任务",
              ["-e 编辑", "-l 列出", "-r 删除（危险）"],
              5, 1, 6, _build_crontab_edit, variant_dim=20),
    GenFamily(8, "rsync_option", "压缩与打包", "记住 rsync 常用参数",
              ["-a 归档", "--delete 镜像", "-n 干跑"],
              5, 2, 8, _build_rsync_option, variant_dim=20),
    GenFamily(1, "chmod_special", "权限管理", "理解 SUID/SGID/Sticky",
              ["4=SUID 2=SGID 1=Sticky", "SUID 以属主执行", "Sticky 防误删"],
              5, 3, 80, _build_chmod_special, variant_dim=20),
    GenFamily(3, "find_size_mb", "文件查找", "按大小精确查找文件",
              ["+ 大于", "- 小于", "M 是兆"],
              8, 1, 100, _build_find_size_mb),
    GenFamily(3, "find_mtime", "文件查找", "按修改时间查找",
              ["-mtime 按天", "+ 更早 - 更新", "-mmin 按分钟"],
              7, 2, 30, _build_find_mtime, variant_dim=20),
    GenFamily(3, "find_name_glob", "文件查找", "按扩展名查找",
              ["* 通配符", "要加引号", "-iname 忽略大小写"],
              6, 1, 8, _build_find_name_glob, variant_dim=20),
    GenFamily(3, "find_type", "文件查找", "记住 find 的文件类型字母",
              ["f 普通文件", "d 目录", "l 符号链接"],
              5, 1, 8, _build_find_type, variant_dim=20),
    GenFamily(6, "journal_prio", "服务管理", "记住 syslog 优先级",
              ["0 最严重 7 最轻", "emerg 系统不可用", "err 是错误"],
              5, 2, 8, _build_journal_prio, variant_dim=20),
    GenFamily(6, "systemd_target", "服务管理", "记住 target 与运行级别",
              ["multi-user 是级别 3", "graphical 是级别 5", "poweroff 是级别 0"],
              6, 2, 6, _build_systemd_target, variant_dim=20),
    GenFamily(6, "systemd_analyze", "服务管理", "用 systemd-analyze 分析启动",
              ["blame 看各服务", "critical-chain 关键链", "plot 生成图"],
              5, 3, 6, _build_systemd_analyze, variant_dim=20),
    GenFamily(6, "log_rotation", "服务管理", "配置 logrotate",
              ["daily/weekly/monthly", "rotate 保留份数", "compress 压缩"],
              5, 2, 6, _build_log_rotation, variant_dim=20),
    GenFamily(7, "tcp_flags", "网络", "记住 TCP 标志位",
              ["SYN 发起", "FIN 正常关闭", "RST 强制重置"],
              6, 2, 6, _build_tcp_flags, variant_dim=20),
    GenFamily(7, "osi_layer", "网络", "记住 OSI 七层",
              ["下四层是传输相关", "上三层是应用相关", "TCP/IP 是四层"],
              6, 1, 7, _build_osi_layer, variant_dim=20),
    GenFamily(7, "ip_class", "网络", "记住私有地址段",
              ["10/8 是 A 类私有", "172.16/12 是 B 类", "192.168/16 是 C 类"],
              6, 2, 100, _build_ip_class),
    GenFamily(7, "subnet_mask", "网络", "CIDR 与掩码换算",
              ["掩码 = 网络位全 1", "/24 是 255.255.255.0", "/16 是 255.255.0.0"],
              6, 2, 12, _build_subnet_mask, variant_dim=20),
    GenFamily(7, "dns_record", "网络", "记住 DNS 记录类型",
              ["A 是 IPv4", "AAAA 是 IPv6", "CNAME 是别名"],
              5, 2, 8, _build_dns_record, variant_dim=20),
    GenFamily(7, "http_status", "网络", "记住 HTTP 状态码",
              ["2xx 成功", "4xx 客户端错", "5xx 服务端错"],
              5, 1, 8, _build_http_status, variant_dim=20),
    GenFamily(8, "gzip_vs_bzip", "压缩与打包", "按需求选压缩算法",
              ["gzip 最快", "bzip2 折中", "xz 压缩率最高"],
              5, 1, 80, _build_gzip_vs_bzip, variant_dim=20),
    GenFamily(8, "archive_list", "压缩与打包", "查看压缩包内容",
              ["t 是列表", "z/j/J 对应算法", "unzip -l 看 zip"],
              5, 1, 6, _build_archive_list, variant_dim=20),
    GenFamily(9, "ssh_tunnel", "综合实战", "用 ssh 建隧道",
              ["-L 本地转发", "-R 远程转发", "-D 动态 SOCKS"],
              5, 3, 6, _build_ssh_tunnel, variant_dim=20),
]

TARGET = 26000   # 与其他科区分开（原统一 20000 会让各科总量撞车）
#: 注册时实测真实容量（手写容量必有偏差，实测不会）
finalize(FAMILIES)
