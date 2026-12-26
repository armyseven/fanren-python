"""L5 进阶数据：生成器、推导式进阶、collections、json、文件读写、异常。"""

from __future__ import annotations

import random

from pylearn.bank.core import Family, cf, ch, dbg, fb

NAMES = ["小明", "小红", "阿强", "小白", "老李", "小美"]
WORDS = ["python", "hello", "world", "learn", "code", "data"]


def _gen_yield(rng: random.Random) -> dict:
    n = rng.randint(4, 9)
    return cf(
        prompt=f"把 count_up 改成生成器，逐个产出 1 到 {n}，输出最后一个。",
        skeleton=f"def count_up(n):\n    for i in range(1, n + 1):\n        ___ i\n\nprint(list(count_up({n}))[-1])",
        answer="yield",
        hints=["生成器用 yield 产出值", "yield 会暂停并保存现场"],
        explain="yield 让函数变成生成器，每次调用 next() 恢复执行。",
    )


def _gen_expression(rng: random.Random) -> dict:
    n = rng.randint(5, 20)
    return cf(
        prompt=f"用生成器表达式求 1 到 {n} 的平方和，输出结果。",
        skeleton=f"n = {n}\nprint(sum(___))",
        answer="(i * i for i in range(1, n + 1))",
        hints=["生成器表达式用圆括号", "比列表推导式省内存"],
        explain="生成器表达式惰性求值，只在需要时产出下一个值。",
    )


def _gen_vs_list(rng: random.Random) -> dict:
    return ch(
        prompt="关于生成器和列表，哪个说法正确？",
        correct="生成器只能遍历一次，第二次遍历得到空",
        distractors=[
            "生成器会一次性把所有元素放进内存",
            "生成器可以像列表一样用下标索引",
            "生成器支持 len() 求长度",
        ],
        rng=rng,
        explain="生成器是迭代器，元素用完就没了，不能索引也不能 len()。优点是省内存。",
    )


def _counter_most_common(rng: random.Random) -> dict:
    items = [rng.choice(WORDS[:4]) for _ in range(8)]
    from collections import Counter
    c = Counter(items)
    top = c.most_common(1)[0]
    return cf(
        prompt=f"统计 {items} 里出现最多的元素，输出这个元素。",
        skeleton=f"from collections import Counter\n\nitems = {items}\nc = Counter(items)\nprint(___)",
        answer="c.most_common(1)[0][0]",
        hints=["most_common(n) 返回出现次数最多的 n 个", "每个元素是 (值, 次数) 二元组"],
        explain=f"Counter 统计后 {top[0]} 出现最多（{top[1]} 次）。",
    )


def _defaultdict_group(rng: random.Random) -> dict:
    pairs = [(rng.choice(["a", "b", "c"]), rng.randint(1, 20)) for _ in range(6)]
    from collections import defaultdict
    g = defaultdict(list)
    for k, v in pairs:
        g[k].append(v)
    got = str(dict(g))
    return cf(
        prompt="把键值对按 key 分组，输出分组结果。",
        skeleton=f"from collections import defaultdict\n\npairs = {pairs}\ng = defaultdict(list)\nfor k, v in pairs:\n    g[k].append(v)\nprint(___)",
        answer="dict(g)",
        hints=["defaultdict 访问不存在的 key 会自动建默认值", "打印前转成普通 dict 更好看"],
        explain=f"分组结果是 {got}",
    )


def _deque_usage(rng: random.Random) -> dict:
    return ch(
        prompt="需要频繁在序列两端增删元素，应该用哪个容器？",
        correct="collections.deque",
        distractors=["list", "tuple", "str"],
        rng=rng,
        explain="list 的头部插入删除是 O(n)，deque 两端都是 O(1)。",
    )


def _json_dumps(rng: random.Random) -> dict:
    d = {"name": rng.choice(NAMES), "age": rng.randint(18, 50)}
    return cf(
        prompt="把字典编码成 JSON 字符串并输出。",
        skeleton=f"import json\n\nd = {d}\nprint(___)",
        answer="json.dumps(d, ensure_ascii=False)",
        hints=["编码用 dumps", "中文要正常显示得加 ensure_ascii=False"],
        explain="json.dumps 把 Python 对象编码成 JSON 字符串。ensure_ascii=False 才能让中文原样输出。",
    )


def _json_loads(rng: random.Random) -> dict:
    n = rng.randint(10, 99)
    return cf(
        prompt=f'把 JSON 字符串 \'{{"score": {n}}}\' 解码，输出 score 的值。',
        skeleton=f'import json\n\ns = \'{{"score": {n}}}\'\ndata = json.loads(s)\nprint(___)',
        answer='data["score"]',
        hints=["解码用 loads", "解码后是普通字典"],
        explain=f"json.loads 把 JSON 字符串解成 Python 对象，结果是 {n}。",
    )


def _json_vs_eval(rng: random.Random) -> dict:
    return ch(
        prompt="为什么不建议用 eval() 解析 JSON 字符串？",
        correct="eval 会执行任意代码，有安全风险",
        distractors=["eval 比 json 慢", "eval 不支持中文", "eval 不能解析嵌套结构"],
        rng=rng,
        explain="eval 会执行传入的任意 Python 代码。解析不可信来源的数据必须用 json.loads。",
    )


def _file_read_lines(rng: random.Random) -> dict:
    # 题目自己造文件：执行环境是临时目录，不能假设已有 data.txt。
    return cf(
        prompt="补全代码：按行读文件，统计非空行数并输出。",
        skeleton=(
            "lines = ['第一行', '', '第二行', '   ', '第三行']\n"
            "with open('data.txt', 'w', encoding='utf-8') as f:\n"
            "    f.write('\\n'.join(lines))\n\n"
            "count = 0\nwith open('data.txt', encoding='utf-8') as f:\n"
            "    for line in f:\n        if line.___():\n            count += 1\nprint(count)"
        ),
        answer="strip",
        hints=["行末有换行符，要先去掉空白再判断", "strip() 返回去掉首尾空白的新字符串"],
        explain="迭代文件对象就是按行读。line.strip() 去掉换行和空白，空字符串才是 False，所以 5 行里有 3 行非空。",
    )


def _file_write(rng: random.Random) -> dict:
    return cf(
        prompt="补全代码：把三行内容写入文件，再读回来打印。",
        skeleton=(
            "lines = ['第一行', '第二行', '第三行']\n"
            "with open('out.txt', 'w', encoding='utf-8') as f:\n"
            "    ___\n\n"
            "with open('out.txt', encoding='utf-8') as f:\n"
            "    print(f.read())"
        ),
        answer="f.write('\\n'.join(lines))",
        hints=["写字符串用 f.write(...)", "多行要自己加换行符", "也可以 print(*lines, file=f)"],
        explain="f.write 一次写入整个字符串，不会自动加换行。多行内容要自己拼 \\n 或用 writelines。",
    )


def _with_statement(rng: random.Random) -> dict:
    return ch(
        prompt="with open(...) as f: 这个写法的主要好处是什么？",
        correct="无论是否抛异常，退出 with 块时都会关闭文件",
        distractors=["with 块里读文件更快", "with 会自动创建不存在的文件", "with 能避免编码问题"],
        rng=rng,
        explain="with 是上下文管理器，退出时调用 __exit__，文件对象保证被关闭，即使中间抛了异常。",
    )


def _encoding_utf8(rng: random.Random) -> dict:
    return ch(
        prompt="读取含中文的文本文件，open() 里必须指定什么参数才能避免乱码？",
        correct="encoding='utf-8'",
        distractors=["mode='r'", "buffering=1", "newline=''"],
        rng=rng,
        explain="不指定 encoding 时用系统默认编码，Windows 上常是 gbk，读 UTF-8 文件会乱码或报错。",
    )


def _try_except_valueerror(rng: random.Random) -> dict:
    return cf(
        prompt="补全异常处理：把输入转成整数，转换失败时输出「请输入数字」。",
        skeleton=(
            "s = 'abc'\ntry:\n    n = int(s)\nexcept ___:\n    print('请输入数字')"
        ),
        answer="ValueError",
        hints=["int('abc') 抛的是 ValueError", "还有 TypeError、KeyError 等"],
        explain="int('abc') 抛 ValueError。except 后面跟要捕获的异常类型。",
    )


def _try_finally(rng: random.Random) -> dict:
    return ch(
        prompt="try/except/finally 里，哪一段无论是否发生异常都会执行？",
        correct="finally",
        distractors=["try", "except", "else"],
        rng=rng,
        explain="finally 无论有没有异常都执行，常用来释放资源。但有了 with 语句，通常不需要手动写。",
    )


def _except_tuple(rng: random.Random) -> dict:
    return fb(
        prompt="要一次捕获 ValueError 和 KeyError 两种异常，except 后面应该怎么写？（只填括号内的内容，含括号）",
        answer="(ValueError, KeyError)",
        hints=["多个异常类型用元组", "写成一个元组：except (A, B):"],
        explain="except 可以接受一个异常类型元组，同时捕获多种异常。",
    )


def _custom_exception(rng: random.Random) -> dict:
    # 原来题目最后不打印任何东西，expectedStdout 就是空字符串 —— 空字符串会被
    # grader 当成「没有期望输出」，判分形同虚设。这里补一行 print。
    return cf(
        prompt="定义一个自定义异常 TooShort，并在长度不足时抛出。补全 class 定义。",
        skeleton=(
            "class ___:\n    pass\n\n"
            "def check(s):\n    if len(s) < 3:\n        raise TooShort('太短了')\n    return True\n\n"
            "try:\n    check('ab')\nexcept TooShort as e:\n    print('捕获：', e)"
        ),
        answer="TooShort(Exception)",
        hints=["自定义异常继承自 Exception", "class 名后面跟基类"],
        explain="自定义异常继承 Exception，可以带说明信息，让错误语义更清晰。",
    )


def _sorted_by_abs(rng: random.Random) -> dict:
    nums = [rng.randint(-50, 50) for _ in range(6)]
    got = str(sorted(nums, key=abs))
    return cf(
        prompt="按绝对值从小到大排序，输出结果。",
        skeleton=f"nums = {nums}\nprint(sorted(nums, key=___))",
        answer="abs",
        hints=["key 可以传函数名", "内置 abs 就是求绝对值"],
        explain=f"key=abs 按绝对值比较，结果是 {got}",
    )


def _itertools_chain(rng: random.Random) -> dict:
    a = [rng.randint(1, 9) for _ in range(3)]
    b = [rng.randint(1, 9) for _ in range(3)]
    got = str(a + b)
    return cf(
        prompt="把两个列表拼成一个序列（不创建中间列表），输出结果。",
        skeleton=f"from itertools import chain\n\na = {a}\nb = {b}\nprint(list(chain(___)))",
        answer="a, b",
        hints=["chain 接收多个可迭代对象", "chain(a, b) 把两个序列串起来"],
        explain=f"chain 惰性拼接，不生成中间列表，结果是 {got}",
    )


def _debug_generator_return(rng: random.Random) -> dict:
    n = rng.randint(3, 6)
    broken = f"def gen(n):\n    for i in range(n):\n        return i\n\nprint(list(gen({n})))"
    fixed = f"def gen(n):\n    for i in range(n):\n        yield i\n\nprint(list(gen({n})))"
    return dbg(
        prompt=f"下面代码只想产出 1 个数，但本意是产出 {n} 个数。请写出修复后的完整代码。",
        broken=broken,
        fixed=fixed,
        hints=["函数里第一次 return 就整体返回了", "要逐个产出得用 yield"],
        explain="return 直接结束整个函数。要多次产出值必须用 yield，让函数变成生成器。",
    )


def _debug_unclosed_file(rng: random.Random) -> dict:
    broken = (
        "open('test.txt', 'w', encoding='utf-8').write('hello')\n"
        "print('done')"
    )
    fixed = (
        "with open('test.txt', 'w', encoding='utf-8') as f:\n"
        "    f.write('hello')\n"
        "print('done')"
    )
    return dbg(
        prompt="下面代码写入文件但没关闭句柄，数据可能还在缓冲区里。请改用 with 语句，写出修复后的完整代码。",
        broken=broken,
        fixed=fixed,
        hints=["with 退出时会自动 flush 并关闭文件", "不关文件的内容可能没落盘"],
        explain="不关闭文件时缓冲区可能没刷盘，异常退出就会丢数据。with 保证 flush + close。",
    )


FAMILIES = [
    Family(5, "gen_yield", "yield 生成器", 8, 3, _gen_yield),
    Family(5, "gen_expression", "生成器表达式", 8, 3, _gen_expression),
    Family(5, "gen_vs_list", "生成器与列表对比", 5, 3, _gen_vs_list),
    Family(5, "counter_most_common", "Counter 计数", 8, 3, _counter_most_common),
    Family(5, "defaultdict_group", "defaultdict 分组", 8, 4, _defaultdict_group),
    Family(5, "deque_usage", "deque 双端队列", 5, 4, _deque_usage),
    Family(5, "json_dumps", "json 编码", 8, 2, _json_dumps),
    Family(5, "json_loads", "json 解码", 8, 2, _json_loads),
    Family(5, "json_vs_eval", "json 与 eval", 5, 4, _json_vs_eval),
    Family(5, "file_read_lines", "按行读文件", 10, 2, _file_read_lines),
    Family(5, "file_write", "写文件", 8, 2, _file_write),
    Family(5, "with_statement", "with 上下文管理", 8, 2, _with_statement),
    Family(5, "encoding_utf8", "编码问题", 8, 2, _encoding_utf8),
    Family(5, "try_except_valueerror", "try/except", 10, 2, _try_except_valueerror),
    Family(5, "try_finally", "finally 用途", 5, 3, _try_finally),
    Family(5, "except_tuple", "多异常捕获", 5, 4, _except_tuple),
    Family(5, "custom_exception", "自定义异常", 6, 4, _custom_exception),
    Family(5, "sorted_by_abs", "sorted 的 key", 6, 3, _sorted_by_abs),
    Family(5, "itertools_chain", "itertools.chain", 5, 4, _itertools_chain),
    Family(5, "debug_generator_return", "改错：生成器用 return", 8, 4, _debug_generator_return),
    Family(5, "debug_unclosed_file", "改错：文件没关", 8, 3, _debug_unclosed_file),
]
