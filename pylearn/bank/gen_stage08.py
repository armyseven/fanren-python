"""L8 进阶：迭代器协议、上下文管理器、装饰器进阶、并发、性能、stdlib 精选。"""

from __future__ import annotations

import random

from pylearn.bank.core import Family, cf, ch, dbg, fb, run_code

WORDS = ["python", "hello", "world", "learn", "code", "data"]


def _iter_protocol(rng: random.Random) -> dict:
    nums = [rng.randint(1, 9) for _ in range(3)]
    return fb(
        prompt=f"迭代 {nums} 时，内置函数 ___() 用来取下一个元素。",
        answer="next",
        hints=["迭代器协议是两个方法", "取下一个用 next()", "返回自身用 __iter__"],
        explain="迭代器要有 __iter__（返回自身）和 __next__（返回下一个或抛 StopIteration）。",
    )


def _stopiteration(rng: random.Random) -> dict:
    return ch(
        prompt="迭代器耗尽时，__next__ 应该抛什么异常？",
        correct="StopIteration",
        distractors=["StopAsyncIteration", "IndexError", "EOFError"],
        rng=rng,
        explain="for 循环靠捕获 StopIteration 知道迭代结束。抛别的异常会中断循环。",
    )


def _context_manager(rng: random.Random) -> dict:
    return cf(
        prompt="补全上下文管理器，进入时打印「进入」，退出时打印「退出」。",
        skeleton=(
            "class Ctx:\n    def __enter__(self):\n        print('进入')\n        ___\n"
            "    def __exit__(self, exc_type, exc, tb):\n        print('退出')\n\n"
            "with Ctx() as c:\n    pass"
        ),
        answer="return self",
        hints=["__enter__ 的返回值会赋给 as 后面的变量", "不返回的话 c 是 None"],
        explain="__enter__ 返回的值就是 with ... as X 里的 X。__exit__ 负责清理。",
    )


def _contextlib(rng: random.Random) -> dict:
    return cf(
        prompt="用 contextlib 把生成器函数变成上下文管理器，补全装饰器。",
        skeleton=(
            "from contextlib import contextmanager\n\n@___\ndef my_ctx():\n    print('进入')\n    yield\n    print('退出')\n\n"
            "with my_ctx():\n    pass"
        ),
        answer="contextmanager",
        hints=["contextlib 里有个装饰器能做这件事", "函数里用 yield 分隔进入和退出"],
        explain="@contextmanager 把生成器函数包装成上下文管理器：yield 之前是 __enter__，之后是 __exit__。",
    )


def _decorator_functools_wraps(rng: random.Random) -> dict:
    # 定义完装饰器本身没有输出，必须真调用一次并打印 __name__ 才能判分。
    return cf(
        prompt="让装饰器不丢失原函数的 __name__，补全装饰器并输出函数名。",
        skeleton=(
            "import functools\n\n"
            "def deco(func):\n    @___ \n    def wrapper(*a, **kw):\n"
            "        return func(*a, **kw)\n    return wrapper\n\n"
            "@deco\ndef hello():\n    return 'hi'\n\n"
            "print(hello.__name__)"
        ),
        answer="functools.wraps(func)",
        hints=["functools 里有个工具专门干这个", "它接收原函数作参数"],
        explain="functools.wraps 把原函数的 __name__、__doc__ 等元信息复制到 wrapper 上。不加的话打印出来是 wrapper。",
    )


def _decorator_retry(rng: random.Random) -> dict:
    return cf(
        prompt="补全重试装饰器：失败最多重试 3 次，全部失败后输出「全部失败」。",
        skeleton=(
            "import functools\n\n"
            "def retry(times=3):\n    def deco(func):\n"
            "        @functools.wraps(func)\n        def wrapper(*a, **kw):\n"
            "            for i in range(times):\n                try:\n"
            "                    return func(*a, **kw)\n                except Exception:\n"
            "                    ___\n            return '全部失败'\n        return wrapper\n    return deco\n\n"
            "@retry()\ndef always_fail():\n    raise ValueError('x')\n\n"
            "print(always_fail())"
        ),
        answer="continue",
        hints=["失败后应该继续下一次循环", "break 会直接结束", "什么都写就白跑了"],
        explain="失败后 continue 进入下一轮重试。循环正常结束（试了 times 次都失败）才走后面的返回。",
    )


def _threading_vs_multiprocessing(rng: random.Random) -> dict:
    return ch(
        prompt="要并行处理 4 个 CPU 密集的纯 Python 计算任务，哪个方案有效？",
        correct="multiprocessing 起 4 个进程",
        distractors=["threading 起 4 个线程", "asyncio 起 4 个协程", "两个方案一样快"],
        rng=rng,
        explain="GIL 让同一时刻只有一个线程执行 Python 字节码，多线程对 CPU 密集无效。多进程各自有独立 GIL，能真正并行。",
    )


def _gil(rng: random.Random) -> dict:
    return fb(
        prompt="CPython 里限制同一时刻只有一个线程执行字节码的机制叫什么？填三个英文字母",
        answer="GIL",
        hints=["全称 Global Interpreter Lock", "全局解释器锁"],
        explain="GIL 是 CPython 的全局解释器锁，保护内存管理。它对 CPU 密集多线程是瓶颈，对 IO 密集影响很小。",
    )


def _asyncio_await(rng: random.Random) -> dict:
    return cf(
        prompt="补全异步函数：等待一个协程完成。",
        skeleton=(
            "import asyncio\n\nasync def work():\n    await asyncio.sleep(0.01)\n    return 'ok'\n\n"
            "async def main():\n    result = ___ work()\n    print(result)\n\nasyncio.run(main())"
        ),
        answer="await",
        hints=["调用协程要 await", "直接在 async 函数里写 work() 只会得到协程对象"],
        explain="await 挂起当前协程，让出控制权给事件循环。不 await 的话拿到的是协程对象而不是结果。",
    )


def _asyncio_gather(rng: random.Random) -> dict:
    return cf(
        prompt="并发跑三个协程并收集全部结果，补全写法。",
        skeleton=(
            "import asyncio\n\nasync def w(i):\n    return i * 2\n\nasync def main():\n"
            "    results = await asyncio.___(w(1), w(2), w(3))\n    print(results)\n\nasyncio.run(main())"
        ),
        answer="gather",
        hints=["gather 并发执行多个协程", "返回结果列表，顺序与传入一致"],
        explain="asyncio.gather 并发调度多个协程，返回按传入顺序排列的结果列表。",
    )


def _lru_cache(rng: random.Random) -> dict:
    return cf(
        prompt="给递归函数加缓存，避免重复计算。补全装饰器。",
        skeleton=(
            "import functools\n\n@___\ndef fib(n):\n    return n if n < 2 else fib(n - 1) + fib(n - 2)\n\nprint(fib(50))"
        ),
        answer="functools.lru_cache(maxsize=None)",
        hints=["lru_cache 会缓存函数结果", "不加 maxsize 参数时默认只缓存 128 条"],
        explain="lru_cache 把入参映射到结果。fib(50) 不缓存会算到天荒地老，缓存后几乎是瞬间。",
    )


def _timeit_usage(rng: random.Random) -> dict:
    return ch(
        prompt="要准确测量一小段代码的执行耗时，最合适的是？",
        correct="timeit.timeit()",
        distractors=["在代码前后各打一个 time.time() 再相减", "数代码行数", "看 CPU 温度"],
        rng=rng,
        explain="timeit 会多次执行取平均、禁用 GC 干扰，比手打时间戳准得多。",
    )


def _collections_namedtuple(rng: random.Random) -> dict:
    return cf(
        prompt="把元组换成有字段名的具名元组。补全定义。",
        skeleton=(
            "from collections import namedtuple\n\nPoint = namedtuple(___)\np = Point(3, 4)\nprint(p.x + p.y)"
        ),
        answer="'Point', ['x', 'y']",
        hints=["namedtuple(类型名, 字段列表)", "字段名是字符串列表"],
        explain="namedtuple 生成一个元组子类，可以用属性名访问，比普通元组可读性好。",
    )


def _heapq_topk(rng: random.Random) -> dict:
    nums = [rng.randint(1, 200) for _ in range(10)]
    got = str(sorted(nums, reverse=True)[:3])
    return cf(
        prompt="不用排序，用 heapq 取前三大的数，输出结果。",
        skeleton=f"import heapq\n\nnums = {nums}\nprint(heapq.___(3, nums))",
        answer="nlargest",
        hints=["nlargest(k, 序列) 取最大的 k 个", "nsmallest 取最小的 k 个"],
        explain=f"nlargest 用堆实现，数据量大时比全排序快得多。结果是 {got}",
    )


def _bisect_usage(rng: random.Random) -> dict:
    return fb(
        prompt="在已排序列表里找插入位置，bisect 模块里对应的函数叫什么（英文）？",
        answer="bisect_left",
        hints=["左插入是 bisect_left", "右插入是 bisect_right", "插入用 insort"],
        explain="bisect_left 返回保持有序的插入下标，时间复杂度 O(log n)。",
    )


def _re_basic(rng: random.Random) -> dict:
    text = rng.choice(["2026-01-15", "2025-12-31", "2024-06-08"])
    return cf(
        prompt=f"从 \"{text}\" 里取出年份，补全正则。",
        skeleton=f"import re\n\nm = re.search(___, \"{text}\")\nprint(m.group(1))",
        answer=r"r'(\d{4})-'",
        hints=["(\\d{4}) 匹配四位数字并捕获", "后面跟一个横线"],
        explain="圆括号是捕获组，group(1) 取第一个捕获内容。",
    )


def _re_sub(rng: random.Random) -> dict:
    text = "电话 138-0013-8000"
    return cf(
        prompt=f"把 \"{text}\" 里的横线全部换成空格，输出结果。",
        skeleton=f"import re\n\nprint(re.sub(___, \"{text}\"))",
        answer=r"r'-', ' '",
        hints=["re.sub(模式, 替换, 文本)", "横线匹配直接写 -"],
        explain="re.sub 把匹配到的内容换成指定的字符串，返回新字符串。",
    )


def _deepcopy_vs_copy(rng: random.Random) -> dict:
    return ch(
        prompt="嵌套列表要完全独立地复制一份，应该用？",
        correct="copy.deepcopy(lst)",
        distractors=["copy.copy(lst)", "lst[:]", "list(lst)"],
        rng=rng,
        explain="浅拷贝只复制最外层，内层列表还是同一个对象。deepcopy 递归复制所有内容。",
    )


def _dataclass_frozen(rng: random.Random) -> dict:
    return ch(
        prompt="想让 dataclass 的实例创建后不可修改，应该加什么？",
        correct="@dataclass(frozen=True)",
        distractors=["@dataclass(readonly=True)", "@dataclass(static=True)", "把字段都改成 __ 开头"],
        rng=rng,
        explain="frozen=True 让实例不可变，赋值会抛 FrozenInstanceError。frozen 实例还可哈希，能当字典键。",
    )


def _debug_mutable_default_arg(rng: random.Random) -> dict:
    broken = (
        "def add_item(item, items=[]):\n    items.append(item)\n    return items\n\n"
        "print(add_item(1))\nprint(add_item(2))"
    )
    fixed = (
        "def add_item(item, items=None):\n    if items is None:\n        items = []\n"
        "    items.append(item)\n    return items\n\nprint(add_item(1))\nprint(add_item(2))"
    )
    return dbg(
        prompt="下面代码第二次调用本应输出 [2]，实际输出 [1, 2]。请写出修复后的完整代码。",
        broken=broken,
        fixed=fixed,
        hints=["默认值在定义时只求值一次", "多个调用共享了同一个列表", "默认写成 None，函数里再建"],
        explain="默认参数列表在 def 时就创建了，之后所有调用共用它。改成 None 哨兵是标准解法。",
    )


def _debug_thread_unsafe(rng: random.Random) -> dict:
    broken = (
        "import threading\n\ncount = 0\n\ndef add():\n    global count\n"
        "    for _ in range(1000):\n        count += 1\n\nts = [threading.Thread(target=add) for _ in range(4)]\n"
        "[t.start() for t in ts]\n[t.join() for t in ts]\nprint(count)"
    )
    fixed = (
        "import threading\n\nlock = threading.Lock()\ncount = 0\n\ndef add():\n    global count\n"
        "    for _ in range(1000):\n        with lock:\n            count += 1\n\n"
        "ts = [threading.Thread(target=add) for _ in range(4)]\n[t.start() for t in ts]\n"
        "[t.join() for t in ts]\nprint(count)"
    )
    return dbg(
        prompt="下面多线程代码的结果可能小于 4000。请加上锁修复，写出修复后的完整代码。",
        broken=broken,
        fixed=fixed,
        hints=["count += 1 不是原子操作", "用 threading.Lock() 保护临界区"],
        explain="count += 1 会拆成读-加-写三步，多线程交错执行会丢失更新。用 Lock 保证互斥。",
    )


FAMILIES = [
    Family(8, "iter_protocol", "迭代器协议", 8, 2, _iter_protocol),
    Family(8, "stopiteration", "StopIteration", 5, 3, _stopiteration),
    Family(8, "context_manager", "__enter__/__exit__", 10, 4, _context_manager),
    Family(8, "contextlib", "contextmanager 装饰器", 8, 4, _contextlib),
    Family(8, "decorator_functools_wraps", "functools.wraps", 8, 4, _decorator_functools_wraps),
    Family(8, "decorator_retry", "重试装饰器", 6, 5, _decorator_retry),
    Family(8, "threading_vs_multiprocessing", "GIL 与并行选型", 8, 4, _threading_vs_multiprocessing),
    Family(8, "gil", "GIL 概念", 5, 4, _gil),
    Family(8, "asyncio_await", "await 协程", 8, 5, _asyncio_await),
    Family(8, "asyncio_gather", "asyncio.gather", 6, 5, _asyncio_gather),
    Family(8, "lru_cache", "lru_cache 缓存", 8, 4, _lru_cache),
    Family(8, "timeit_usage", "timeit 测性能", 5, 4, _timeit_usage),
    Family(8, "collections_namedtuple", "namedtuple", 6, 4, _collections_namedtuple),
    Family(8, "heapq_topk", "heapq 取 TopK", 6, 5, _heapq_topk),
    Family(8, "bisect_usage", "bisect 二分插入", 4, 5, _bisect_usage),
    Family(8, "re_basic", "正则捕获组", 8, 4, _re_basic),
    Family(8, "re_sub", "re.sub 替换", 6, 4, _re_sub),
    Family(8, "deepcopy_vs_copy", "深浅拷贝", 6, 4, _deepcopy_vs_copy),
    Family(8, "dataclass_frozen", "frozen dataclass", 5, 5, _dataclass_frozen),
    Family(8, "debug_mutable_default_arg", "改错：可变默认参数", 8, 4, _debug_mutable_default_arg),
    Family(8, "debug_thread_unsafe", "改错：线程不安全", 8, 5, _debug_thread_unsafe),
]
