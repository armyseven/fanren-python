"""L4 复用：函数定义、参数、返回值、作用域、递归、装饰器、lambda。"""

from __future__ import annotations

import random

from pylearn.bank.core import Family, cf, ch, dbg, fb, run_code

NAMES = ["小明", "小红", "阿强", "小白", "老李", "小美"]


def _def_return(rng: random.Random) -> dict:
    a, b = rng.randint(2, 30), rng.randint(2, 30)
    return cf(
        prompt=f"定义函数 add，返回两数之和，并输出 add({a}, {b})。补全 return 的内容。",
        skeleton=f"def add(x, y):\n    return ___\n\nprint(add({a}, {b}))",
        answer="x + y",
        hints=["return 把结果交回调用处", "没有 return 的函数返回 None"],
        explain=f"return x + y 把 {a} + {b} = {a + b} 返回给调用处。",
    )


def _default_param(rng: random.Random) -> dict:
    name = rng.choice(NAMES)
    return cf(
        prompt=f"给 greet 加一个默认参数 greeting，默认值是 \"你好\"，让 greet('{name}') 输出「你好，{name}」。补全默认值。",
        skeleton=f'def greet(name, greeting=___):\n    return f"{{greeting}}，{{name}}"\n\nprint(greet("{name}"))',
        answer='"你好"',
        hints=["默认值写在等号右边", "是个字符串", '答案：greeting="你好"'],
        explain="带默认值的参数可以不传，调用处省略时用默认值。",
    )


def _default_mutable_trap(rng: random.Random) -> dict:
    return ch(
        prompt="下面哪个函数定义有「默认参数是可变对象」的坑？",
        correct="def f(items=[]):\n    items.append(1)\n    return items",
        distractors=[
            "def f(items=None):\n    items = items or []\n    return items",
            "def f(items=()):\n    return list(items)",
            "def f(items=0):\n    return items + 1",
        ],
        rng=rng,
        explain="默认值在函数定义时求值一次，不是每次调用。默认传 [] 会导致多次调用共享同一个列表。正确写法是默认 None，函数内再建列表。",
    )


def _args_kwargs(rng: random.Random) -> dict:
    nums = [rng.randint(1, 9) for _ in range(4)]
    call = ", ".join(str(n) for n in nums)
    skeleton = f"def total(*___):\n    return sum(nums)\n\nprint(total({call}))"
    return cf(
        prompt=f"定义函数 total 接收任意个位置参数并求和，输出 total({call}) 的结果。",
        skeleton=skeleton,
        answer="nums",
        hints=["* 收集多余的位置参数", "收集到的类型是元组"],
        explain="*args 把多余的位置参数收成一个元组，可以直接交给 sum()。",
    )


def _scope_global(rng: random.Random) -> dict:
    n = rng.randint(10, 50)
    return cf(
        prompt=f"在函数里修改全局变量 count，让输出是 {n + 1}。补全缺少的语句。",
        skeleton=f"count = {n}\n\ndef bump():\n    ___ count\n    count += 1\n\nbump()\nprint(count)",
        answer="global",
        hints=["函数内要给全局变量赋值，必须声明 global", "只读不用声明"],
        explain="函数内赋值会默认创建局部变量。要改全局的，必须 global 声明。",
    )


def _scope_local_shadow(rng: random.Random) -> dict:
    return ch(
        prompt="下面代码的输出是什么？\nx = 10\ndef f():\n    x = 20\n    return x\nprint(f(), x)",
        correct="20 10",
        distractors=["10 20", "20 20", "10 10"],
        rng=rng,
        explain="函数内的 x 是局部变量，赋值不会影响外面的 x。所以 f() 返回 20，外面 x 仍是 10。",
    )


def _recursion_factorial(rng: random.Random) -> dict:
    n = rng.randint(3, 10)
    return cf(
        prompt=f"用递归求阶乘，输出 factorial({n})。补全 return。",
        skeleton=f"def factorial(n):\n    if n <= 1:\n        return 1\n    return ___\n\nprint(factorial({n}))",
        answer="n * factorial(n - 1)",
        hints=["递归要往出口方向推进", "n 的阶乘 = n × (n-1) 的阶乘"],
        explain=f"递归靠出口（n <= 1）终止，每层把问题缩小一档。",
    )


def _recursion_fib(rng: random.Random) -> dict:
    n = rng.randint(5, 15)
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return fb(
        prompt=f"斐波那契数列 0, 1, 1, 2, 3, 5, ... 第 {n} 项（从第 0 项开始算）是多少？",
        answer=str(a),
        hints=["f(0)=0, f(1)=1", "f(n) = f(n-1) + f(n-2)"],
        explain=f"第 {n} 项是 {a}。递归写法会重复计算，实际项目里要用循环或记忆化。",
    )


def _lambda_basic(rng: random.Random) -> dict:
    a, b = rng.randint(2, 20), rng.randint(2, 20)
    return cf(
        prompt=f"用 lambda 定义一个函数，返回两数之积，输出结果。",
        skeleton=f"mul = lambda x, y: ___\nprint(mul({a}, {b}))",
        answer="x * y",
        hints=["lambda 后面直接跟表达式", "lambda 只能写一行表达式"],
        explain="lambda 是匿名函数的简写，只能是一个表达式，不能写多条语句。",
    )


def _lambda_sorted_key(rng: random.Random) -> dict:
    pairs = [(rng.choice(NAMES), rng.randint(60, 100)) for _ in range(4)]
    got = str(sorted(pairs, key=lambda p: p[1], reverse=True))
    return cf(
        prompt="按分数从高到低排序，输出排序后的列表。补全 sorted 的关键字参数。",
        skeleton=f"data = {pairs}\nprint(sorted(data, key=lambda p: ___, reverse=True))",
        answer="p[1]",
        hints=["key 告诉 sorted 用哪个值来比较", "每个元素是 (名字, 分数) 二元组"],
        explain=f"key=lambda p: p[1] 按分数排序，结果是 {got}",
    )


def _decorator_basic(rng: random.Random) -> dict:
    return cf(
        prompt="补全装饰器，让被装饰的函数在调用前后各打印一行「begin」「end」。",
        skeleton=(
            "def log(func):\n    def wrapper(*args, **kwargs):\n"
            "        print('begin')\n        result = func(*args, **kwargs)\n"
            "        print('end')\n        ___\n    return wrapper\n\n"
            "@log\ndef hello():\n    print('hello')\n\nhello()"
        ),
        answer="return result",
        hints=["wrapper 要返回原函数的返回值", "不返回的话调用方拿不到结果"],
        explain="装饰器返回的 wrapper 必须 return 原函数的结果，否则原返回值会丢。",
    )


def _closure_counter(rng: random.Random) -> dict:
    return cf(
        prompt="补全闭包计数器，连续调用三次后输出 3。",
        skeleton=(
            "def make_counter():\n    n = 0\n    def inc():\n        nonlocal n\n        ___\n        return n\n"
            "    return inc\n\nc = make_counter()\nc()\nc()\nprint(c())"
        ),
        answer="n += 1",
        hints=["要改外层变量得用 nonlocal", "在 inc 里让 n 加 1"],
        explain="闭包让内层函数记住外层变量。nonlocal 声明后才能修改它。",
    )


def _debug_return_none(rng: random.Random) -> dict:
    a, b = rng.randint(2, 20), rng.randint(2, 20)
    broken = f"def add(x, y):\n    print(x + y)\n\nresult = add({a}, {b})\nprint(result + 1)"
    fixed = f"def add(x, y):\n    return x + y\n\nresult = add({a}, {b})\nprint(result + 1)"
    return dbg(
        prompt="下面代码想输出两数之和再加 1，但会报 TypeError。请写出修复后的完整代码。",
        broken=broken,
        fixed=fixed,
        hints=["函数没有 return 时返回 None", "print 只是输出，不会把值交回调用处"],
        explain="没有 return 的函数返回 None。None + 1 会报 TypeError。",
    )


def _debug_param_order(rng: random.Random) -> dict:
    broken = "def show(name, greeting=\"你好\", age):\n    return f\"{greeting}，{name} {age}岁\"\n\nprint(show(\"小明\", age=20))"
    fixed = "def show(name, age, greeting=\"你好\"):\n    return f\"{greeting}，{name} {age}岁\"\n\nprint(show(\"小明\", 20))"
    return dbg(
        prompt="下面函数定义会报 SyntaxError。请写出修复后的完整代码。",
        broken=broken,
        fixed=fixed,
        hints=["带默认值的参数必须放在没有默认值的参数后面", "调整参数顺序"],
        explain="Python 规定有默认值的参数必须在后面，否则解释器无法判断实参对应哪个形参。",
    )


def _star_args_unpack(rng: random.Random) -> dict:
    nums = [rng.randint(1, 9) for _ in range(5)]
    return cf(
        prompt="把一个列表解开成位置参数传给函数，输出求和结果。补全调用。",
        skeleton=f"def total(a, b, c, d, e):\n    return a + b + c + d + e\n\nnums = {nums}\nprint(total(___))",
        answer="*nums",
        hints=["调用时用 * 解开可迭代对象", "*nums 等于 total(nums[0], nums[1], ...)"],
        explain="调用处的 * 是解包，把序列拆成多个位置参数。",
    )


FAMILIES = [
    Family(4, "def_return", "def 与 return", 10, 1, _def_return),
    Family(4, "default_param", "默认参数", 8, 1, _default_param),
    Family(4, "default_mutable_trap", "可变默认参数陷阱", 6, 4, _default_mutable_trap),
    Family(4, "args_kwargs", "*args 收集参数", 8, 3, _args_kwargs),
    Family(4, "scope_global", "global 全局变量", 8, 3, _scope_global),
    Family(4, "scope_local_shadow", "局部变量遮蔽", 5, 3, _scope_local_shadow),
    Family(4, "recursion_factorial", "递归：阶乘", 8, 3, _recursion_factorial),
    Family(4, "recursion_fib", "递归：斐波那契", 5, 4, _recursion_fib),
    Family(4, "lambda_basic", "lambda 表达式", 8, 2, _lambda_basic),
    Family(4, "lambda_sorted_key", "lambda 作 key", 8, 3, _lambda_sorted_key),
    Family(4, "decorator_basic", "装饰器", 8, 4, _decorator_basic),
    Family(4, "closure_counter", "闭包与 nonlocal", 6, 4, _closure_counter),
    Family(4, "debug_return_none", "改错：缺 return", 8, 2, _debug_return_none),
    Family(4, "debug_param_order", "改错：参数顺序", 8, 3, _debug_param_order),
    Family(4, "star_args_unpack", "* 解包调用", 6, 3, _star_args_unpack),
]
