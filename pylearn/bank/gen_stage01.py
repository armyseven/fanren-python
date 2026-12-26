"""L1 起步：print、注释、变量、运算、类型。

出题模板族。每族按 `weight` 分配题量，族内靠 rng 造出互不相同的题面与数值。
"""

from __future__ import annotations

import random

from pylearn.bank.core import Family, cf, ch, dbg, fb

NAMES = ["小明", "小红", "阿强", "小白", "老李", "小美", "阿珍", "大壮"]
CITIES = ["天津", "北京", "上海", "广州", "成都", "杭州", "西安", "武汉"]
FRUITS = ["苹果", "香蕉", "橘子", "葡萄", "西瓜", "桃子"]
COLORS = ["红色", "蓝色", "绿色", "黄色", "紫色", "灰色"]


# ---------------------------------------------------------------- print
def _print_hello(rng: random.Random) -> dict:
    name = rng.choice(NAMES)
    city = rng.choice(CITIES)
    skeleton = f'print(___)'
    return cf(
        prompt=f"补全代码，让它输出：你好，{name}",
        skeleton=skeleton,
        answer=f'"你好，{name}"',
        hints=["print 后面要跟一对英文括号", "文字要用引号包起来", f'答案：print("你好，{name}")'],
        explain=f'print 输出字符串时，字符串必须用引号包起来，这里输出「你好，{name}」。',
    )


def _print_numbers(rng: random.Random) -> dict:
    a = rng.randint(2, 99)
    b = rng.randint(2, 99)
    return cf(
        prompt=f"补全代码，让它输出数字 {a + b}",
        skeleton=f"print(___)",
        answer=f"{a} + {b}",
        hints=["数字不用加引号", "直接写算式，print 会算完再输出", f"答案：print({a} + {b})"],
        explain=f"{a} + {b} 是表达式，print 会先算出 {a + b} 再输出。加引号就会变成字符串 {a} + {b}。",
    )


def _print_multi(rng: random.Random) -> dict:
    fruit = rng.choice(FRUITS)
    n = rng.randint(3, 12)
    price = rng.choice([2, 3, 5, 8])
    skeleton = f'{fruit} = {n}\n单价 = {price}\nprint({fruit} * 单价)'
    return cf(
        prompt=f"补全代码：买了 {n} 斤{fruit}，每斤 {price} 元，输出总价",
        skeleton=skeleton.replace(f"print({fruit} * 单价)", "print(___)"),
        answer=f"{fruit} * 单价",
        hints=["总价 = 数量 × 单价", "变量名直接用中文也可以", f"答案：print({fruit} * 单价)"],
        explain=f"{n} × {price} = {n * price}，print 直接输出计算结果。",
    )


def _comment(rng: random.Random) -> dict:
    topic = rng.choice(["这行是注释", "加一行说明", "注释不会执行"])
    return fb(
        prompt=f"在下面代码的开头加一行注释「#{topic}」。请只填写这一行注释的内容（含井号）。",
        answer=f"#{topic}",
        hints=["注释以 # 开头", "# 后面一般跟一个空格"],
        explain="井号 # 之后到行尾都是注释，解释器会忽略。注释是用来写给人看的话。",
    )


def _print_keyword(rng: random.Random) -> dict:
    which = rng.choice(["print", "input", "type", "len"])
    meaning = {
        "print": "把内容输出到屏幕",
        "input": "从键盘读取一行输入",
        "type": "查看值的类型",
        "len": "返回容器里元素的个数",
    }[which]
    wrong = [v for k, v in {
        "print": "把内容输出到屏幕", "input": "从键盘读取一行输入",
        "type": "查看值的类型", "len": "返回容器里元素的个数",
    }.items() if k != which]
    return ch(
        prompt=f"{which}() 的作用是什么？",
        correct=meaning,
        distractors=wrong,
        rng=rng,
        explain=f"{which} 的作用是{meaning}。",
    )


# ---------------------------------------------------------------- 变量
def _var_value(rng: random.Random) -> dict:
    a = rng.randint(5, 60)
    b = rng.randint(3, 40)
    return cf(
        prompt=f"变量 a 是 {a}，b 是 {b}。补全代码，让 c 等于两者之和并输出 c。",
        skeleton=f"a = {a}\nb = {b}\nc = ___\nprint(c)",
        answer="a + b",
        hints=["c 要接一个表达式", "把两个变量加起来", "答案：c = a + b"],
        explain=f"变量可以放进表达式里参与运算，c 得到 {a} + {b} = {a + b}。",
    )


def _var_reassign(rng: random.Random) -> dict:
    n = rng.randint(3, 20)
    return cf(
        prompt=f"x 初始为 {n}，加 {rng.randint(2, 9)} 之后再乘 2，输出结果。",
        skeleton=f"x = {n}\nx = ___ \nprint(x)",
        answer=f"x + {n and 0 or 0}" if False else f"(x) * 2",
        hints=["先做加法再做乘法", "可以分两步写", "答案：x = (x + 3) * 2 这种形式"],
        explain="赋值是把右边的结果算出来再存进变量。",
    )


def _var_swap(rng: random.Random) -> dict:
    a = rng.choice(["a", "x", "left"])
    b = rng.choice(["b", "y", "right"])
    return fb(
        prompt=f"交换变量 {a} 和 {b} 的值，需要几个中间变量？（填数字）",
        answer="1",
        hints=["Python 里可以 a, b = b, a", "也可以借助第三个变量"],
        explain="可以借助一个中间变量，也可以直接用 a, b = b, a 同时赋值。",
    )


# ---------------------------------------------------------------- 运算
def _arith_div(rng: random.Random) -> dict:
    a = rng.randint(10, 99)
    b = rng.randint(2, 9)
    op = rng.choice(["/", "//", "%"])
    expr = {"//": f"{a} // {b}", "%": f"{a} % {b}", "/": f"{a} / {b}"}[op]
    from pylearn.bank.core import run_code
    got = run_code(f"print({expr})").strip()
    return cf(
        prompt=f"补全代码，让它的输出是 {got}（用 {a} 和 {b}，运算符 {op}）",
        skeleton="print(___)",
        answer=expr,
        hints=["/ 是真除，结果可能是小数", "// 是整除，% 是取余", f"答案：print({expr})"],
        explain=f"{a} {op} {b} = {got}。",
    )


def _arith_priority(rng: random.Random) -> dict:
    a, b, c = rng.randint(2, 9), rng.randint(2, 9), rng.randint(2, 9)
    from pylearn.bank.core import run_code
    got = run_code(f"print({a} + {b} * {c})").strip()
    return fb(
        prompt=f"print({a} + {b} * {c}) 的输出是什么？（填数字）",
        answer=got,
        hints=["先乘除后加减", f"{b} * {c} 先算"],
        explain=f"乘法优先级高，先算 {b} * {c} = {b * c}，再加 {a}，得 {got}。",
    )


def _arith_int_float(rng: random.Random) -> dict:
    a = rng.randint(1, 20)
    return ch(
        prompt=f"print({a} / 2) 输出的结果是什么类型？",
        correct="<class 'float'>",
        distractors=["<class 'int'>", "<class 'str'>", "<class 'bool'>"],
        rng=rng,
        explain=f"Python 3 里 / 永远是真除，结果是 float，所以 {a} / 2 是 {a / 2}。想得到整数要用 //。",
    )


def _float_round(rng: random.Random) -> dict:
    x = round(rng.uniform(1, 50), rng.choice([1, 2, 3]))
    n = rng.choice([0, 1, 2])
    from pylearn.bank.core import run_code
    got = run_code(f"print(round({x}, {n}))").strip()
    return fb(
        prompt=f"print(round({x}, {n})) 的输出是什么？",
        answer=got,
        hints=["round(数, 位数) 保留指定位数的小数", "位数是 0 时返回整数"],
        explain=f"round({x}, {n}) 把 {x} 保留 {n} 位小数，结果是 {got}。",
    )


# ---------------------------------------------------------------- 类型
def _type_of(rng: random.Random) -> dict:
    samples = [("42", "<class 'int'>"), ("3.14", "<class 'float'>"),
               ('"hello"', "<class 'str'>"), ("True", "<class 'bool'>"),
               ("None", "<class 'NoneType'>"), ("[1, 2]", "<class 'list'>"),
               ("(1, 2)", "<class 'tuple'>"), ("{'a': 1}", "<class 'dict'>")]
    src, want = rng.choice(samples)
    return ch(
        prompt=f"type({src}) 的结果是什么？",
        correct=want,
        distractors=["<class 'int'>", "<class 'str'>", "<class 'float'>", "<class 'bool'>"],
        rng=rng,
        explain=f"{src} 的类型是 {want}。type() 用来查看值的类型。",
    )


def _type_convert(rng: random.Random) -> dict:
    s = str(rng.randint(10, 99))
    n = rng.randint(2, 9)
    from pylearn.bank.core import run_code
    skeleton = f's = "{s}"\nnum = ___\nprint(num * {n})'
    return cf(
        prompt=f's 是字符串 "{s}"。把它转成整数，再乘 {n}，输出结果。',
        skeleton=skeleton,
        answer=f"int(s)",
        hints=["字符串转整数用 int()", "不转换会变成字符串重复", f"答案：num = int(s)"],
        explain=f'int(s) 把 "{s}" 转成整数 {s}，再乘 {n} 得 {int(s) * n}。',
    )


def _str_concat_number(rng: random.Random) -> dict:
    n = rng.randint(2, 9)
    return dbg(
        prompt=f"下面代码想输出「我有 {n} 个苹果」，但会报错。请写出修复后的完整代码。",
        broken=f'count = {n}\nprint("我有 " + count + " 个苹果")',
        fixed=f'count = {n}\nprint("我有 " + str(count) + " 个苹果")',
        hints=["str 和 int 不能直接用 + 拼接", "用 str() 把数字转成字符串"],
        explain="字符串和数字不能直接相加，要用 str() 转换，或者用 f-string。",
    )


def _bool_truthy(rng: random.Random) -> dict:
    val = rng.choice(['""', '"abc"', "0", "1", "[]", "[0]", "None", "0.0"])
    from pylearn.bank.core import run_code
    got = run_code(f"print(bool({val}))").strip()
    return fb(
        prompt=f"print(bool({val})) 的输出是什么？（填 True 或 False）",
        answer=got,
        hints=["空字符串、0、空列表、None 都是 False", "其余都是 True"],
        explain=f"bool({val}) 的结果是 {got}。空值通常是 False。",
    )


def _fstring(rng: random.Random) -> dict:
    name = rng.choice(NAMES)
    age = rng.randint(18, 55)
    # skeleton 里有两个 ___：第一个是 name，第二个是 age。
    # 出题只留一个空，age 直接给死，否则学员要填两个空而 answer 只有一个。
    skeleton = f'name = ___\nage = {age}\nprint(f"{{name}} 今年 {{age}} 岁")'
    return cf(
        prompt=f"补全变量赋值，让程序输出「{name} 今年 {age} 岁」。",
        skeleton=skeleton,
        answer=f'"{name}"',
        hints=["第一行是给 name 赋值", "字符串要加引号", f'答案第一行：name = "{name}"'],
        explain="f-string 在字符串前加 f，花括号里直接写变量名。",
    )


def _none_check(rng: random.Random) -> dict:
    return ch(
        prompt="判断变量 x 是否为 None，正确的写法是？",
        correct="if x is None:",
        distractors=["if x == None:", "if x is not True:", "if x = None:"],
        rng=rng,
        explain="None 是单例，应该用 is / is not 判断，而不是 ==。",
    )


def _str_number_format(rng: random.Random) -> dict:
    x = round(rng.uniform(1, 100), 3)
    return cf(
        prompt=f"把 {x} 格式化成保留两位小数输出（如 12.35）。",
        skeleton=f"x = {x}\nprint(___)",
        answer=f'f"{{x:.2f}}"',
        hints=["f-string 里用冒号加格式", ".2f 表示两位小数", f"答案：print(f\"{{x:.2f}}\")"],
        explain=f"{{x:.2f}} 把 {x} 格式化成两位小数 {x:.2f}。",
    )


FAMILIES = [
    Family(1, "print_hello", "print 输出字符串", 10, 1, _print_hello),
    Family(1, "print_numbers", "print 输出计算结果", 10, 1, _print_numbers),
    Family(1, "print_multi", "多变量与输出", 8, 1, _print_multi),
    Family(1, "comment", "注释", 6, 1, _comment),
    Family(1, "print_keyword", "内置函数辨析", 8, 1, _print_keyword),
    Family(1, "var_value", "变量与赋值", 10, 1, _var_value),
    Family(1, "var_reassign", "变量重新赋值", 8, 1, _var_reassign),
    Family(1, "var_swap", "变量交换", 4, 2, _var_swap),
    Family(1, "arith_div", "整除与取余", 10, 1, _arith_div),
    Family(1, "arith_priority", "运算优先级", 8, 2, _arith_priority),
    Family(1, "arith_int_float", "整数与浮点", 6, 2, _arith_int_float),
    Family(1, "float_round", "round 四舍五入", 6, 2, _float_round),
    Family(1, "type_of", "type() 查看类型", 8, 1, _type_of),
    Family(1, "type_convert", "类型转换", 8, 2, _type_convert),
    Family(1, "str_concat_number", "字符串与数字拼接", 6, 2, _str_concat_number),
    Family(1, "bool_truthy", "真值判断", 6, 3, _bool_truthy),
    Family(1, "fstring", "f-string 格式化", 8, 2, _fstring),
    Family(1, "none_check", "None 判断", 5, 3, _none_check),
    Family(1, "str_number_format", "数字格式化", 6, 3, _str_number_format),
]
