#!/usr/bin/env python3
"""生成 L4–L10 的骨架课程（每阶段 2 课）。

为什么用脚本生成：demo.expected 必须与真实 stdout **逐字节一致**。手写的
expected 迟早会和代码对不上，而 `validate_all.py` 会全部判红。这里直接跑真实
解释器取输出，从源头上消灭这类错误。

用法：python scripts/generate_stages.py     # 只补不存在的 stage-XX.json
      python scripts/generate_stages.py --force   # 覆盖重写
"""

from __future__ import annotations

import argparse
import io
import contextlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CURRICULUM = ROOT / "data" / "curriculum"


def run(code: str, stdin_text: str = "") -> str:
    """用真实解释器执行，返回 stdout。"""
    import os
    import subprocess
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "demo.py"
        path.write_text(code, encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, "-u", "-X", "utf8", str(path)],
            input=stdin_text,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=20,
            cwd=tmp,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"示例代码执行失败：\n{proc.stderr}")
        return proc.stdout


# --------------------------------------------------------------------------
# 每个阶段的骨架定义。代码块一律用 <<>> 占位，生成时替换成真实输出。
# --------------------------------------------------------------------------
STAGES = {
    4: {
        "title": "复用：函数",
        "chapters": [
            {
                "title": "定义与调用",
                "lessons": [
                    {
                        "id": "L4-01",
                        "title": "def 与 return",
                        "concept": "函数把一段逻辑包起来，起个名字，以后可以反复调用。def 定义，return 把结果交回调用处。没有 return 的函数返回 None。",
                        "why": "复制粘贴的代码改一处要改十处。函数让你「写一次，用多次」，改也只改一个地方。",
                        "code": 'def add(a, b):\n    return a + b\n\nprint(add(3, 4))\nprint(add("3", "4"))\n',
                        "advanced": "return 之后代码不再执行。一个函数可以有多个 return，常用于提前退出：if not valid: return False。",
                        "exercise": {
                            "prompt": "写一个函数 double，返回参数的 2 倍，并输出 double(5)",
                            "skeleton": "def double(x):\n    return ___\n\nprint(double(5))",
                            "answer": "x * 2",
                            "expectedStdout": "10\n",
                            "hints": ["返回两倍的 x", "乘法用 *", "答案：return x * 2"],
                        },
                    },
                    {
                        "id": "L4-02",
                        "title": "参数的三种给法",
                        "concept": "位置参数按顺序传，关键字参数用名字传，默认参数在定义时给定值。带默认值的参数必须放在不带默认值的后面。",
                        "why": "参数一多，调用处全是数字根本看不出哪个是哪个。关键字参数让调用自解释，默认参数让常见用法变短。",
                        "code": 'def greet(name, greeting="你好"):\n    return f"{greeting}，{name}"\n\nprint(greet("小明"))\nprint(greet("小明", "早上好"))\nprint(greet(greeting="晚安", name="小明"))\n',
                        "advanced": "*args 收任意个位置参数（元组），**kwargs 收任意个关键字参数（字典）。这是写装饰器和通用包装函数的基础。",
                        "exercise": {
                            "prompt": "给函数加一个默认参数 suffix，默认值是 \"!\"，输出 hello!",
                            "skeleton": "def hello(suffix=___):\n    return \"hello\" + suffix\n\nprint(hello())",
                            "answer": "\"!\"",
                            "expectedStdout": "hello!\n",
                            "hints": ["默认值写在等号右边", "是个字符串", "答案：suffix=\"!\""],
                        },
                    },
                ],
            }
        ],
    },
    5: {
        "title": "进阶数据：效率与文件",
        "chapters": [
            {
                "title": "推导式",
                "lessons": [
                    {
                        "id": "L5-01",
                        "title": "列表推导式",
                        "concept": "推导式用一行生成一个列表：[表达式 for 变量 in 可迭代对象 if 条件]。它比先建空列表再 append 更快，也更短。",
                        "why": "「把每个元素平方」「挑出所有偶数」这类操作太常见了，值得有专门的语法。读熟了之后，一行推导式顶得五行循环。",
                        "code": "squares = [x * x for x in range(5)]\nprint(squares)\n\nevens = [x for x in range(10) if x % 2 == 0]\nprint(evens)\n\nprint({x: x * x for x in range(3)})\n",
                        "advanced": "字典推导式用 {k: v for ...}，集合推导式用 {x for ...}。嵌套推导式能替代双层循环，但超过两层就该拆成普通循环了。",
                        "exercise": {
                            "prompt": "用推导式生成 1 到 5 的平方列表并输出",
                            "skeleton": "print([___ for x in range(1, 6)])",
                            "answer": "x * x",
                            "expectedStdout": "[1, 4, 9, 16, 25]\n",
                            "hints": ["推导式方括号里先写表达式", "再写 for x in range(1, 6)", "答案：print([x * x for x in range(1, 6)])"],
                        },
                    },
                    {
                        "id": "L5-02",
                        "title": "文件读写与 with",
                        "concept": "open() 打开文件，返回文件对象。with 语句保证文件在使用完自动关闭——即使中间抛了异常。读用 read()/readlines()，写用 write()。",
                        "why": "忘记关闭文件会耗尽句柄，而且写入的内容可能还没落盘。with 把「关闭」这件事变成自动的，是 Python 里最值得养成的习惯之一。",
                        "code": "from pathlib import Path\nimport tempfile\n\np = Path(tempfile.gettempdir()) / \"pylearn_demo.txt\"\nwith open(p, \"w\", encoding=\"utf-8\") as f:\n    f.write(\"第一行\\n第二行\\n\")\n\nwith open(p, encoding=\"utf-8\") as f:\n    print(f.read())\n\np.unlink()\n",
                        "advanced": "写文件用 \"w\" 会覆盖，\"a\" 是追加。读大文件不要一次 read()，用 for line in f 逐行处理，内存占用恒定。",
                        "exercise": {
                            "prompt": "把变量 text 的内容按行数出来（打印行数）",
                            "skeleton": "text = \"a\\nb\\nc\\n\"\nlines = text.___(\"\\n\")\nprint(len([x for x in lines if x]))",
                            "answer": "split",
                            "expectedStdout": "3\n",
                            "hints": ["按换行符切分用 split", "空字符串要过滤掉", "答案：text.split(\"\\n\")"],
                        },
                    },
                ],
            }
        ],
    },
    6: {
        "title": "面向对象：用类组织世界",
        "chapters": [
            {
                "title": "类的基础",
                "lessons": [
                    {
                        "id": "L6-01",
                        "title": "class 与 self",
                        "concept": "类是「图纸」，实例是「照图纸造出来的东西」。__init__ 是构造函数，创建实例时自动调用。self 指实例自己，方法第一个参数永远是它。",
                        "why": "当数据和方法纠缠在一起时（比如一个用户有名字、有余额、能转账），用类把它们绑在一起，比散落的全局变量和函数清楚得多。",
                        "code": "class Dog:\n    def __init__(self, name):\n        self.name = name\n\n    def speak(self):\n        return f\"{self.name} 说 汪汪\"\n\nd = Dog(\"小黑\")\nprint(d.speak())\n",
                        "advanced": "忘记写 self 是最常见的错误之一：方法里用 self.name 却把参数写成别的名字，或者调用时手动传 self。记住：调用时不用传，Python 自动传。",
                        "exercise": {
                            "prompt": "补全类，让它能返回名字",
                            "skeleton": "class Cat:\n    def __init__(self, name):\n        self.___ = name\n\n    def get_name(self):\n        return self.name\n\nprint(Cat(\"小花\").get_name())",
                            "answer": "name",
                            "expectedStdout": "小花\n",
                            "hints": ["属性存在 self 后面", "后面方法里用的是 self.name", "答案：self.name = name"],
                        },
                    },
                    {
                        "id": "L6-02",
                        "title": "继承与 super()",
                        "concept": "子类继承父类的属性和方法，还能重写。super().__init__(...) 用来调用父类的构造函数，避免重复写一遍。",
                        "why": "继承表达的是「是一种」关系：猫是一种动物。写一次通用逻辑，子类只补充差异部分，这是复用层次最高的形式。",
                        "code": "class Animal:\n    def __init__(self, name):\n        self.name = name\n\n    def speak(self):\n        return \"...\"\n\nclass Cat(Animal):\n    def speak(self):\n        return f\"{self.name} 说 喵\"\n\nprint(Cat(\"小花\").speak())\nprint(isinstance(Cat(\"小花\"), Animal))\n",
                        "advanced": "组合往往比继承更好：需要「有」的关系（汽车有发动机）用属性组合，需要「是」的关系才用继承。滥用继承会让类层次变成一团乱麻。",
                        "exercise": {
                            "prompt": "让 Dog 继承 Animal，并调用父类构造函数设置 name",
                            "skeleton": "class Animal:\n    def __init__(self, name):\n        self.name = name\n\nclass Dog(Animal):\n    def __init__(self, name):\n        ___.__init__(name)\n\nprint(Dog(\"小黑\").name)",
                            "answer": "super()",
                            "expectedStdout": "小黑\n",
                            "hints": ["调用父类构造函数", "用 super()", "答案：super().__init__(name)"],
                        },
                    },
                ],
            }
        ],
    },
    7: {
        "title": "工程化：像工程师一样写",
        "chapters": [
            {
                "title": "模块化",
                "lessons": [
                    {
                        "id": "L7-01",
                        "title": "import 与 __name__",
                        "concept": "import 把别的文件里的功能拿过来用。每个模块被直接运行时 __name__ 等于 \"__main__\"，被导入时等于模块名——用它来区分「测试代码」和「对外接口」。",
                        "why": "一个文件写几百行、什么都往里塞，改起来会疯。拆成模块后，每个文件职责单一，也方便别人复用你的代码。",
                        "code": "import math\n\nprint(round(math.sqrt(16)))\n\nfrom datetime import date\nprint(date(2026, 12, 26).isoformat())\n\nprint(__name__)\n",
                        "advanced": "import 有副作用：模块顶层的代码会在导入时执行一次。所以顶层只放定义，执行逻辑放进 if __name__ == \"__main__\": 里。",
                        "exercise": {
                            "prompt": "导入 math 并输出 sqrt(81) 的结果（整数形式）",
                            "skeleton": "___ math\nprint(int(math.sqrt(81)))",
                            "answer": "import",
                            "expectedStdout": "9\n",
                            "hints": ["导入模块用 import", "后面通过 math. 访问", "答案：import math"],
                        },
                    },
                    {
                        "id": "L7-02",
                        "title": "异常处理",
                        "concept": "try/except 让你接住错误继续跑。except 可以指定异常类型，finally 无论是否出错都会执行。不要写裸 except: 把所有错误都吞掉。",
                        "why": "真实程序一定会遇到错误：文件不存在、网络断了、用户输入了字母。让程序崩掉是最差的体验，接住它、给出人话提示才是成熟的写法。",
                        "code": "for text in [\"10\", \"abc\"]:\n    try:\n        print(int(text) * 2)\n    except ValueError:\n        print(f\"{text} 不是数字\")\n    finally:\n        print(\"本次处理结束\")\n",
                        "advanced": "自定义异常继承 Exception 就能用：class ConfigError(Exception): pass。异常链用 raise NewError(...) from e，保留原始原因。",
                        "exercise": {
                            "prompt": "补全代码，转换失败时输出「输入无效」",
                            "skeleton": "try:\n    int(\"x\")\n___ ValueError:\n    print(\"输入无效\")",
                            "answer": "except",
                            "expectedStdout": "输入无效\n",
                            "hints": ["捕获异常用 except", "后面跟异常类型", "答案：except ValueError:"],
                        },
                    },
                ],
            }
        ],
    },
    8: {
        "title": "进阶：写出漂亮的 Python",
        "chapters": [
            {
                "title": "函数式工具",
                "lessons": [
                    {
                        "id": "L8-01",
                        "title": "装饰器",
                        "concept": "装饰器是「接收函数、返回新函数」的函数。@装饰器名 写在 def 上面，等价于 func = 装饰器(func)。它让你在不改原函数的情况下加功能。",
                        "why": "日志、计时、权限检查、缓存——这些「跟业务无关但要到处加」的逻辑，正是装饰器的主场。会用装饰器是 Python 进阶的分水岭。",
                        "code": "import functools\nimport time\n\n\ndef timed(fn):\n    @functools.wraps(fn)\n    def wrapper(*args, **kwargs):\n        start = time.monotonic()\n        result = fn(*args, **kwargs)\n        print(f\"{fn.__name__} 用时 {time.monotonic() - start:.4f}s\")\n        return result\n    return wrapper\n\n\n@timed\ndef work():\n    return sum(range(1000))\n\nprint(work())\n",
                        "advanced": "functools.wraps 会保留原函数的 __name__ 和文档字符串，不写的话装饰后的函数名字会变成 wrapper，调试时很难受。带参数的装饰器要再套一层函数。",
                        "exercise": {
                            "prompt": "用 functools.wraps 保留原函数名，输出 __name__",
                            "skeleton": "import functools\n\ndef deco(fn):\n    @functools.___(fn)\n    def wrapper():\n        return fn()\n    return wrapper\n\n@deco\ndef hello():\n    return 1\n\nprint(hello.__name__)",
                            "answer": "wraps",
                            "expectedStdout": "hello\n",
                            "hints": ["保留原函数信息的工具在 functools 里", "函数名是 wraps", "答案：@functools.wraps(fn)"],
                        },
                    },
                    {
                        "id": "L8-02",
                        "title": "生成器",
                        "concept": "函数里有 yield，就变成生成器：每次调用 next() 执行到下一个 yield 处暂停，下次从那里继续。它的价值是「不一次算完所有结果」。",
                        "why": "读一个 10GB 的文件，不需要把它整个读进内存。生成器让你一次只处理一行，内存占用恒定——这是处理大数据的基本功。",
                        "code": "def countdown(n):\n    while n > 0:\n        yield n\n        n -= 1\n\nfor i in countdown(4):\n    print(i)\n\nprint(sum(x for x in range(101)))\n",
                        "advanced": "生成器表达式 (x for x in ...) 是惰性求值的推导式。管道式处理：一行读、一行过滤、一行转换，全程不落地中间列表。",
                        "exercise": {
                            "prompt": "补全生成器，让它依次产出 1 2 3",
                            "skeleton": "def gen():\n    for i in range(1, 4):\n        ___ i\n\nprint(list(gen()))",
                            "answer": "yield",
                            "expectedStdout": "[1, 2, 3]\n",
                            "hints": ["生成器用 yield 产出值", "不是 return", "答案：yield i"],
                        },
                    },
                ],
            }
        ],
    },
    9: {
        "title": "实战：做完整的东西",
        "chapters": [
            {
                "title": "小项目",
                "lessons": [
                    {
                        "id": "L9-01",
                        "title": "项目一：猜数字",
                        "concept": "把学过的东西串起来：随机数、循环、条件、输入转换、函数。这是最经典的新手项目，因为它涵盖了所有基础语法。",
                        "why": "单看每个语法点都懂，合起来写就卡住——这是新手最典型的状态。做完整项目的意义就是把知识点连成网。",
                        "code": "import random\n\n\ndef guess_game(answer, guesses):\n    for attempt, value in enumerate(guesses, 1):\n        if value == answer:\n            return f\"第 {attempt} 次猜中\"\n        hint = \"大了\" if value > answer else \"小了\"\n        print(hint)\n    return \"没猜中\"\n\nprint(guess_game(7, [10, 3, 7]))\n",
                        "advanced": "把它改成支持 input() 交互版时，注意 input 返回字符串，必须 int() 转换，而且要处理用户输入非数字的情况（用 try/except 兜住）。",
                        "exercise": {
                            "prompt": "补全函数，猜中返回「命中」，否则返回「再试」",
                            "skeleton": "def check(guess, answer):\n    if guess == answer:\n        return ___\n    return \"再试\"\n\nprint(check(5, 5))",
                            "answer": "\"命中\"",
                            "expectedStdout": "命中\n",
                            "hints": ["返回字符串要加引号", "答案是两个字", "答案：return \"命中\""],
                        },
                    },
                    {
                        "id": "L9-02",
                        "title": "项目二：CSV 清洗",
                        "concept": "真实数据长这样：多余空格、空行、类型混乱、缺列。清洗就是把这些脏数据变成规整的表格。csv 模块负责读，你负责判断每一行合不合法。",
                        "why": "运维和网优的日常有一半在处理表格数据。会写一个清洗脚本，比手动在 Excel 里点一百次快得多，而且可重复。",
                        "code": "import csv\nimport io\n\nraw = \"name,score\\n 小明 , 90 \\n小红,abc\\n\\n\"\nrows = list(csv.DictReader(io.StringIO(raw)))\n\nfor row in rows:\n    name = row[\"name\"].strip()\n    score = row[\"score\"].strip()\n    if not score.isdigit():\n        print(f\"{name}: 分数无效\")\n        continue\n    print(f\"{name}: {int(score)}\")\n",
                        "advanced": "处理大文件时用 csv.reader 逐行流式处理，不要 list(...)。需要按列名取就用 DictReader，代价是每行多建一个字典。",
                        "exercise": {
                            "prompt": "用 csv 模块解析一行数据并输出第二个字段",
                            "skeleton": "import csv\nrow = next(csv.___([\"a,b,c\"]))\nprint(row[1])",
                            "answer": "reader",
                            "expectedStdout": "b\n",
                            "hints": ["csv 读数据用 reader", "reader 接受一个可迭代的行", "答案：next(csv.reader([\"a,b,c\"]))"],
                        },
                    },
                ],
            }
        ],
    },
    10: {
        "title": "版本特性：跟上时代的 Python",
        "chapters": [
            {
                "title": "新语法",
                "lessons": [
                    {
                        "id": "L10-01",
                        "title": "3.8–3.10 的关键变化",
                        "concept": "3.8 引入海象运算符 := 和仅位置参数 /；3.9 支持字典 | 合并和 list[int] 类型标注；3.10 有了 match/case 和更友好的错误提示。",
                        "why": "老代码里满是这些写法，看不懂就谈不上读懂别人的项目。而且新版本语法往往更短更准，知道有它，就不会一直写笨拙的循环。",
                        "code": "data = {\"a\": 1, \"b\": 2}\nextra = {\"c\": 3}\nprint(data | extra)\n\nfor chunk in iter(lambda: \"\", \"\"):\n    pass\n\nn = 42\nmatch n:\n    case 42:\n        print(\"答案\")\n    case _:\n        print(\"其他\")\n\nif (m := n * 2) > 80:\n    print(m)\n",
                        "advanced": "match/case 支持结构匹配，不只是值比较：case {\"name\": str(n)}: 能直接拆字典。它比一长串 if/elif 清楚得多。",
                        "exercise": {
                            "prompt": "用海象运算符：把 n * 2 的结果赋给 m 并判断，输出 True",
                            "skeleton": "n = 21\nif (m ___ n * 2) > 40:\n    print(True)",
                            "answer": ":=",
                            "expectedStdout": "True\n",
                            "hints": ["海象运算符是两个字符", "左边是变量，右边是表达式", "答案：if (m := n * 2) > 40"],
                        },
                    },
                    {
                        "id": "L10-02",
                        "title": "3.11–3.13 的关键变化",
                        "concept": "3.11 带来 tomllib（读 TOML 配置）和 ExceptionGroup；3.12 允许 f-string 里复用引号、引入 type 语句；3.13 支持类型参数默认值。",
                        "why": "Python 每年一个版本，语法在变。知道新特性存在，写新代码时可以少绕弯；读老代码时也不会被陌生写法卡住。",
                        "code": "import tomllib\n\ntext = b'name = \"pylearn\"\\nversion = \"0.1.0\"\\n'\nprint(tomllib.loads(text.decode())[\"name\"])\n\nname = '小明'\nprint(f\"{name.upper()} 你好\")\n\ntype Vector = list[float]\nprint(Vector)\n",
                        "advanced": "type 语句（3.12+）声明的是类型别名，不是变量赋值。它让类型检查器认识这个别名，但运行时它是一个 TypeAliasType 对象。",
                        "exercise": {
                            "prompt": "用 tomllib 解析并输出 name 的值",
                            "skeleton": "import tomllib\nraw = b'name=\"pylearn\"'\nprint(tomllib.___(raw.decode())[\"name\"])",
                            "answer": "loads",
                            "expectedStdout": "pylearn\n",
                            "hints": ["从字符串解析用 loads", "从文件解析用 load", "答案：tomllib.loads(raw.decode())[\"name\"]"],
                        },
                    },
                ],
            }
        ],
    },
}


def build_stage(stage_no: int, spec: dict) -> dict:
    lessons = []
    for chapter in spec["chapters"]:
        out_lessons = []
        for item in chapter["lessons"]:
            expected = run(item["code"])
            exercise = item["exercise"]
            out_lessons.append({
                "id": item["id"],
                "title": item["title"],
                "concept": item["concept"],
                "why": item["why"],
                "demo": {
                    "code": item["code"],
                    "expected": expected,
                },
                "advanced": item["advanced"],
                "exercises": [{
                    "type": "code_fill",
                    "prompt": exercise["prompt"],
                    "skeleton": exercise["skeleton"],
                    "answer": exercise["answer"],
                    "expectedStdout": exercise["expectedStdout"],
                    "hints": exercise["hints"],
                    "score": 10,
                }],
            })
        lessons.append({"title": chapter["title"], "lessons": out_lessons})
    return {"stage": stage_no, "title": spec["title"], "chapters": lessons}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    written = 0
    for stage_no, spec in sorted(STAGES.items()):
        path = CURRICULUM / f"stage-{stage_no:02d}.json"
        if path.exists() and not args.force:
            print(f"跳过（已存在）：{path.name}")
            continue
        data = build_stage(stage_no, spec)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8")
        print(f"生成：{path.name}（{len(data['chapters'][0]['lessons'])} 课）")
        written += 1

    print(f"完成，写入 {written} 个文件")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
