"""L3 流程：if / for / while / 循环控制 / 推导式条件。"""

from __future__ import annotations

import random

from pylearn.bank.core import Family, cf, ch, dbg, fb, run_code

WORDS = ["python", "hello", "world", "learn", "code", "data"]
NAMES = ["小明", "小红", "阿强", "小白", "老李", "小美"]


def _if_else_value(rng: random.Random) -> dict:
    n = rng.randint(1, 200)
    from pylearn.bank.core import run_code
    got = run_code(f"n = {n}\nprint('偶数' if n % 2 == 0 else '奇数')").strip()
    return cf(
        prompt=f"n = {n}。用条件表达式判断奇偶，输出「偶数」或「奇数」。",
        skeleton=f"n = {n}\nprint('偶数' if ___ else '奇数')",
        answer="n % 2 == 0",
        hints=["取余等于 0 就是偶数", "条件表达式格式：A if 条件 else B"],
        explain=f"{n} % 2 = {n % 2}，所以输出「{got}」。",
    )


def _if_multi_branch(rng: random.Random) -> dict:
    score = rng.randint(40, 100)

    def grade(s):
        return "A" if s >= 90 else "B" if s >= 80 else "C" if s >= 60 else "D"

    return cf(
        prompt=f"score = {score}。90 以上 A，80 以上 B，60 以上 C，其余 D。补全 elif 条件，输出等级。",
        skeleton=(
            f"score = {score}\nif score >= 90:\n    print('A')\n"
            "elif ___:\n    print('B')\nelif score >= 60:\n    print('C')\nelse:\n    print('D')"
        ),
        answer="score >= 80",
        hints=["elif 是 else if 的缩写", "条件要从高到低判断", "答案：elif score >= 80:"],
        explain=f"{score} 落在「{grade(score)}」这一档。多分支从上往下匹配，命中就停。",
    )


def _if_truthy_container(rng: random.Random) -> dict:
    items = rng.sample(WORDS, rng.randint(0, 3))
    return cf(
        prompt="列表不为空时输出「有数据」，否则输出「空」。补全 if 条件。",
        skeleton=f"items = {items}\nif ___:\n    print('有数据')\nelse:\n    print('空')",
        answer="items",
        hints=["空列表是 False，非空是 True", "不需要写 len(items) > 0"],
        explain="直接用容器本身做条件：空容器为 False，非空为 True。",
    )


def _for_range_sum(rng: random.Random) -> dict:
    n = rng.randint(5, 50)
    return cf(
        prompt=f"用 for 循环累加 1 到 {n}，输出总和。",
        skeleton=f"total = 0\nfor i in ___:\n    total += i\nprint(total)",
        answer=f"range(1, {n + 1})",
        hints=["range 右开，要写 n+1", "range(1, n) 会漏掉 n"],
        explain=f"range(1, {n + 1}) 生成 1 到 {n}，累加得 {n * (n + 1) // 2}。",
    )


def _for_enumerate(rng: random.Random) -> dict:
    items = rng.sample(WORDS, 3)
    return cf(
        prompt="每行输出「序号: 元素」，序号从 1 开始。补全 for 语句。",
        skeleton=f"items = {items}\nfor i, w in ___:\n    print(f'{{i}}: {{w}}')",
        answer="enumerate(items, 1)",
        hints=["enumerate 能同时拿下标和元素", "第二个参数是起始序号"],
        explain="enumerate(可迭代, start) 返回 (序号, 元素)，start 默认 0。",
    )


def _for_zip(rng: random.Random) -> dict:
    names = rng.sample(NAMES, 3)
    scores = [rng.randint(60, 100) for _ in names]
    return cf(
        prompt="把两个列表配对，每行输出「名字-分数」。补全 for 语句。",
        skeleton=f"names = {names}\nscores = {scores}\nfor n, s in ___:\n    print(f'{{n}}-{{s}}')",
        answer="zip(names, scores)",
        hints=["zip 把多个可迭代对象按位置配对", "长度不同时以短的为准"],
        explain="zip 并行遍历多个序列，常用于把键和值合起来。",
    )


def _for_break(rng: random.Random) -> dict:
    n = rng.randint(10, 97)
    hits = next(i for i in range(n) if i % 7 == 0)
    return fb(
        prompt=f"在 for i in range({n}) 里找第一个能被 7 整除的数，找到就 break。循环体执行几次？",
        answer=str(hits + 1),
        hints=["第一次 i % 7 == 0 就 break", "注意问的是「执行次数」不是「i 的值」"],
        explain=f"i 从 0 数到 {hits}，一共执行 {hits + 1} 次循环体后 break。",
    )


def _while_countdown(rng: random.Random) -> dict:
    n = rng.randint(3, 15)
    return cf(
        prompt=f"用 while 从 {n} 倒数到 1，每行一个数。补全 while 条件。",
        skeleton=f"n = {n}\nwhile ___:\n    print(n)\n    n -= 1",
        answer="n >= 1",
        hints=["条件是循环继续的条件", "n 变成 0 就该停"],
        explain="while 条件为真就继续。n 减到 0 时条件为假，循环结束。",
    )


def _while_infinite_guard(rng: random.Random) -> dict:
    return ch(
        prompt="下面哪个是 while True 死循环的安全写法？",
        correct="while True:\n    if done:\n        break",
        distractors=[
            "while True:\n    pass",
            "while 1:\n    continue",
            "while True:\n    if done:\n        continue",
        ],
        rng=rng,
        explain="无限循环必须有出口。continue 会跳回开头，不检查 done 就会永远转下去。",
    )


def _loop_continue(rng: random.Random) -> dict:
    nums = [rng.randint(1, 30) for _ in range(6)]
    total = sum(x for x in nums if x % 3 != 0)
    return fb(
        prompt=f"nums = {nums}，跳过能被 3 整除的数，其余求和，结果是？",
        answer=str(total),
        hints=["continue 跳过本次循环剩下的部分", "不是结束整个循环"],
        explain=f"跳过 3 的倍数后求和得 {total}。break 才是结束整个循环。",
    )


def _nested_loop_triangle(rng: random.Random) -> dict:
    n = rng.randint(3, 6)
    return cf(
        prompt=f"打印 {n} 行直角三角形（第 i 行 i 个星号）。补全 print 的内容。",
        skeleton=f"n = {n}\nfor i in range(1, n + 1):\n    print(___)",
        answer="'*' * i",
        hints=["字符串乘数字表示重复", "第 i 行输出 i 个星号"],
        explain="字符串 * 整数 表示重复拼接，比内层循环更简洁。",
    )


def _list_comp_filter(rng: random.Random) -> dict:
    nums = [rng.randint(1, 40) for _ in range(8)]
    got = [x for x in nums if x % 2 == 0]
    return cf(
        prompt="用列表推导式筛出所有偶数，输出这个列表。",
        skeleton=f"nums = {nums}\nprint(___)",
        answer="[x for x in nums if x % 2 == 0]",
        hints=["格式：[表达式 for 变量 in 序列 if 条件]", "条件放在 for 后面"],
        explain=f"筛选后是 {got}",
    )


def _dict_comp(rng: random.Random) -> dict:
    n = rng.randint(3, 6)
    return cf(
        prompt=f"用字典推导式生成 {{1: 1, 2: 4, ...}} 到 {n}，输出这个字典。",
        skeleton=f"n = {n}\nprint(___)",
        answer="{i: i * i for i in range(1, n + 1)}",
        hints=["字典推导式用冒号分隔键值", "格式：{键: 值 for 变量 in 序列}"],
        explain="字典推导式一次生成所有键值对，比循环赋值紧凑。",
    )


def _match_case(rng: random.Random) -> dict:
    cmd = rng.choice(["start", "stop"])
    return cf(
        prompt=f'cmd = "{cmd}"。用 match 语句按命令输出对应中文说明。补全 case 的值。',
        skeleton=(
            f'cmd = "{cmd}"\nmatch cmd:\n    case "start":\n        print("启动服务")\n'
            '    case ___:\n        print("停止服务")\n    case _:\n        print("未知命令")'
        ),
        answer='"stop"',
        hints=["case 后面是要匹配的字面量", "case _ 是兜底分支，类似 else"],
        explain="match 是 Python 3.10+ 的结构化模式匹配，case _ 匹配所有剩余情况。",
    )


def _debug_off_by_one(rng: random.Random) -> dict:
    n = rng.randint(4, 9)
    broken = f"n = {n}\nfor i in range(n):\n    print(i)"
    fixed = f"n = {n}\nfor i in range(1, n + 1):\n    print(i)"
    return dbg(
        prompt=f"下面代码想输出 1 到 {n}，但输出的是 0 到 {n - 1}。请写出修复后的完整代码。",
        broken=broken,
        fixed=fixed,
        hints=["range(n) 从 0 开始", "要 1 到 n 就写 range(1, n + 1)"],
        explain="range(n) 等价于 range(0, n)，右开。要 1..n 必须写 range(1, n+1)。",
    )


def _debug_infinite_loop(rng: random.Random) -> dict:
    n = rng.randint(3, 8)
    broken = f"i = 0\nwhile i < {n}:\n    print(i)"
    fixed = f"i = 0\nwhile i < {n}:\n    print(i)\n    i += 1"
    return dbg(
        prompt="下面代码会一直循环下去（运行会超时）。请补上缺少的一行，写出修复后的完整代码。",
        broken=broken,
        fixed=fixed,
        hints=["循环变量要自己推进", "每次循环得让 i 变大，否则条件永远成立"],
        explain="while 循环必须让条件最终变假。这里忘了 i += 1，会一直打印 0。",
    )


def _debug_for_else(rng: random.Random) -> dict:
    nums = [rng.randint(4, 40) for _ in range(5)]
    target = rng.choice([3, 7, 11, 13])
    broken = (
        f"nums = {nums}\nfor x in nums:\n    if x == {target}:\n        print('找到了')\n"
        "        break\n    else:\n        print('没找到')"
    )
    fixed = (
        f"nums = {nums}\nfor x in nums:\n    if x == {target}:\n        print('找到了')\n"
        "        break\nelse:\n    print('没找到')"
    )
    return dbg(
        prompt=f"下面代码想判断 {target} 是否在列表里，但输出的行数不对。请写出修复后的完整代码。",
        broken=broken,
        fixed=fixed,
        hints=["else 应该和 for 对齐，不是和 if 对齐", "for...else 的 else 在循环正常结束时才执行"],
        explain="缩进错了：else 挂在 if 上，每次不匹配都打印。for...else 的 else 在循环没被 break 时执行。",
    )


FAMILIES = [
    Family(3, "if_else_value", "条件表达式", 8, 1, _if_else_value),
    Family(3, "if_multi_branch", "多分支 elif", 10, 1, _if_multi_branch),
    Family(3, "if_truthy_container", "真值判断", 6, 1, _if_truthy_container),
    Family(3, "for_range_sum", "for 循环累加", 10, 1, _for_range_sum),
    Family(3, "for_enumerate", "enumerate 带序号", 8, 2, _for_enumerate),
    Family(3, "for_zip", "zip 并行遍历", 8, 2, _for_zip),
    Family(3, "for_break", "break 提前退出", 6, 3, _for_break),
    Family(3, "while_countdown", "while 循环", 10, 1, _while_countdown),
    Family(3, "while_infinite_guard", "死循环与出口", 5, 3, _while_infinite_guard),
    Family(3, "loop_continue", "continue 跳过", 6, 3, _loop_continue),
    Family(3, "nested_loop_triangle", "循环与字符串重复", 6, 2, _nested_loop_triangle),
    Family(3, "list_comp_filter", "推导式带条件", 8, 3, _list_comp_filter),
    Family(3, "dict_comp", "字典推导式", 6, 3, _dict_comp),
    Family(3, "match_case", "match 结构匹配", 5, 4, _match_case),
    Family(3, "debug_off_by_one", "改错：差一错误", 8, 2, _debug_off_by_one),
    Family(3, "debug_infinite_loop", "改错：死循环", 8, 2, _debug_infinite_loop),
    Family(3, "debug_for_else", "改错：for-else 缩进", 8, 4, _debug_for_else),
]
