"""常见错误对照表 → 中文解释。

「错误也是教材」：报错时不只丢一句 traceback，还要匹配出这条错误在学习路径上
对应哪个知识点。匹配按正则顺序，第一条命中即返回。
"""

from __future__ import annotations

import re

RULES: list[tuple[re.Pattern, str, str]] = [
    (re.compile(r"^SyntaxError:.*(?<!:)\s*$", re.M),
     "缩进或冒号",
     "Python 用缩进表示层次。检查这一行末尾有没有冒号 `:`，以及下一行是否缩进了 4 个空格。"),
    (re.compile(r"IndentationError"),
     "缩进错误",
     "同一层代码的缩进必须完全一致。混用 Tab 和空格是最常见的原因，建议全部用 4 个空格。"),
    (re.compile(r"SyntaxError: invalid syntax.*(?:\n|$)"),
     "语法错误",
     "常见的三个原因：`=` 写成了 `==`、漏了冒号、用了中文标点（，。；（））。"),
    (re.compile(r"NameError: name '(\w+)' is not defined"),
     "变量未定义",
     "这个变量还没赋值就使用了。检查变量名拼写，或者确认它在使用前已经创建。"),
    (re.compile(r"TypeError: .*not all arguments converted"),
     "print 参数个数",
     "print 里只有一个格式化字符串时，不要额外传参数。要么用 f-string，要么用 % 或 .format。"),
    (re.compile(r"TypeError: '(\w+)' object is not callable"),
     "把变量当函数调用了",
     "你是不是给一个变量起了和函数一样的名字？比如 `str = 'hello'` 之后再调用 `str()` 就会报这个错。"),
    (re.compile(r"TypeError: .*missing \d+ required positional argument"),
     "参数个数不对",
     "调用函数时参数不够。有默认值的参数可以省略，没有默认值的必须传。"),
    (re.compile(r"KeyError: '?(.+?)'?$"),
     "字典里没有这个键",
     "用 `d[key]` 取一个不存在的键会报错。想安全取值用 `d.get(key)`，或者先 `if key in d`。"),
    (re.compile(r"IndexError: (?:list|string) index out of range"),
     "下标越界",
     "最后一个元素的下标是 `len(x) - 1`。检查循环条件是不是写成了 `<= len(x)`。"),
    (re.compile(r"ZeroDivisionError"),
     "除以零",
     "分母为 0。做除法前先判断分母是不是 0。"),
    (re.compile(r"AttributeError: .*has no attribute '(\w+)'"),
     "对象没有这个属性/方法",
     "检查对象类型：字符串的方法不能用在列表上，`self.` 后面要跟定义过的属性名。"),
    (re.compile(r"ValueError: invalid literal for int\(\)"),
     "转换失败",
     "`int()` 只能转纯数字字符串。用户输入 'abc' 或带空格的内容时，先 `.strip()` 再判断。"),
    (re.compile(r"RecursionError"),
     "递归太深",
     "递归缺少终止条件，或者终止条件永远不成立。加一个 `if` 判断，让递归能在某一步停下来。"),
    (re.compile(r"ModuleNotFoundError"),
     "模块不存在",
     "手机上只能导入基础库。电脑上练习 `pip install` 时请确认包名和拼写。"),
    (re.compile(r"UnboundLocalError"),
     "局部变量未赋值",
     "函数里给变量赋值后，这个变量在整个函数内都是局部的。想改全局变量要写 `global 名字`。"),
]


def explain(stderr: str) -> tuple[str, str] | None:
    """返回 (知识点, 中文解释)，没匹配上返回 None。"""
    if not stderr:
        return None
    for pattern, tag, text in RULES:
        if pattern.search(stderr):
            return tag, text
    return None


def common_mistakes() -> list[dict]:
    """常见错误对照表（页面「常见错误」区块用）。"""
    return [
        {"错": "print 'hello'", "对": "print('hello')", "说明": "Python 3 的 print 是函数，必须加括号"},
        {"错": "if x = 1:", "对": "if x == 1:", "说明": "`=` 是赋值，比较用 `==`"},
        {"错": "for i in range(3)", "对": "for i in range(3):", "说明": "语句末尾漏了冒号"},
        {"错": "print('你好'", "对": "print('你好')", "说明": "括号或引号没有配对"},
        {"错": "print（'你好'）", "对": "print('你好')", "说明": "用了中文括号，必须用英文半角"},
        {"错": "class A:\n  def f(self)\n    pass", "对": "def f(self):", "说明": "方法定义末尾漏了冒号"},
        {"错": "self.name = name", "对": "self.name = name（在 __init__ 里）", "说明": "属性要写在方法里，且第一参数是 self"},
        {"错": "def f(a=[]):", "对": "def f(a=None):\n  a = a or []", "说明": "可变默认参数只创建一次，会被多次调用共享"},
        {"错": "if 'x' in s: print(s)", "对": "缩进 4 个空格再写 print", "说明": "if 后面的代码块必须缩进"},
    ]
