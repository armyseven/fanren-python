"""L10 版本特性：3.8 海象、3.9 字典合并、3.10 match、3.11 异常组、3.12 f-string、3.13 等。"""

from __future__ import annotations

import random

from pylearn.bank.core import Family, cf, ch, dbg, fb

NAMES = ["小明", "小红", "阿强", "小白", "老李", "小美"]
WORDS = ["python", "hello", "world", "learn", "code", "data"]


def _walrus(rng: random.Random) -> dict:
    n = rng.randint(3, 12)
    return cf(
        prompt=f"用海象运算符，在 while 条件里赋值并判断，输出读到的前 {n} 行数。",
        skeleton=(
            "data = ['a', 'b', 'c', 'd', 'e', 'f', 'g']\ncount = 0\n"
            "while (line := ___ ) is not None and count < %d:\n    count += 1\nprint(count)"
        ) % n,
        answer="data.pop(0) if data else None",
        hints=[":= 在表达式内部赋值", "变量赋值后还能在同一表达式里用"],
        explain="海象运算符 := 把赋值表达式化，可以在 while 条件里一边取值一边判断。",
    )


def _walrus_if(rng: random.Random) -> dict:
    # 只用长度 > 4 的词，否则 if 不成立、题目没有输出、expectedStdout 为空。
    s = rng.choice([w for w in WORDS if len(w) > 4])
    return cf(
        prompt=f's = "{s}"。用海象运算符把长度存进 n，长度大于 4 就输出它。',
        skeleton=f's = "{s}"\nif (n := ___ ) > 4:\n    print(n)\nelse:\n    print("太短")',
        answer="len(s)",
        hints=["赋值和判断写在一个括号里", "格式：(变量 := 值)"],
        explain=f"海象运算符让「先赋值再判断」合并成一句。这里 len(\"{s}\") = {len(s)}，所以输出 {len(s)}。",
    )


def _dict_merge(rng: random.Random) -> dict:
    a = {"a": rng.randint(1, 9)}
    b = {"b": rng.randint(1, 9)}
    return cf(
        prompt="把两个字典合并成一个新字典，输出结果。",
        skeleton=f"a = {a}\nb = {b}\nprint(___)",
        answer="a | b",
        hints=["Python 3.9+ 字典支持 | 运算符", "和集合的并集写法一样"],
        explain="| 返回新字典，后面的字典覆盖前面的同名键。原地更新用 |=。",
    )


def _dict_merge_conflict(rng: random.Random) -> dict:
    return ch(
        prompt="a = {'x': 1}，b = {'x': 2}，print(a | b) 的输出是什么？",
        correct="{'x': 2}",
        distractors=["{'x': 1}", "{'x': 1, 'x': 2}", "报错"],
        rng=rng,
        explain="字典合并且在同名键时右边的赢。",
    )


def _match_literal(rng: random.Random) -> dict:
    v = rng.choice([1, 2, 3])
    desc = {1: "一", 2: "二", 3: "三"}[v]
    return cf(
        prompt=f"v = {v}。用 match 语句把数字转成中文输出。",
        skeleton=f"v = {v}\nmatch v:\n    case 1:\n        print('一')\n    case ___:\n        print('二')\n    case 3:\n        print('三')",
        answer="2",
        hints=["case 后面直接写字面量", "不需要 break，匹配完自动退出"],
        explain="match 匹配到就执行对应分支，不会像 C 的 switch 那样继续往下掉。",
    )


def _match_guard(rng: random.Random) -> dict:
    pt = (rng.randint(-5, 5), rng.randint(-5, 5))
    return cf(
        prompt="匹配二元组，两个分量都是正数时输出「第一象限」。补全 case。",
        skeleton=(
            f"pt = {pt}\nmatch pt:\n    case (x, y) if ___:\n        print('第一象限')\n"
            "    case _:\n        print('其他')"
        ),
        answer="x > 0 and y > 0",
        hints=["case 支持 if 守卫", "守卫能用匹配到的变量"],
        explain="case 后面的 if 叫守卫（guard），匹配成功且守卫为真才进入该分支。",
    )


def _match_class(rng: random.Random) -> dict:
    return ch(
        prompt="match 想按类匹配（类似 isinstance），应该写哪种语法？",
        correct="case Point(x=int(x), y=int(y)):",
        distractors=["case Point() as p:", "case isinstance(Point):", "case Point:"],
        rng=rng,
        explain="类模式用 类名(属性=模式)，会做 isinstance 检查并解构属性。",
    )


def _match_star(rng: random.Random) -> dict:
    return fb(
        prompt="匹配任意长度的列表并捕获剩余元素，应该写 case [first, ___]。填两个符号",
        answer="*rest",
        hints=["捕获剩余用星号", "类似 *args"],
        explain="case [first, *rest] 匹配至少一个元素的序列，rest 收集剩余部分。",
    )


def _except_star(rng: random.Random) -> dict:
    return ch(
        prompt="Python 3.11 里想同时捕获多个异常并逐个处理，应该用哪个语法？",
        correct="except* ValueError as e:",
        distractors=["except (ValueError, KeyError) as e:", "except* (ValueError, KeyError):", "except ValueError, e:"],
        rng=rng,
        explain="except* 用于 ExceptionGroup（3.11 引入），能分别处理组内不同类型的异常。",
    )


def _exception_group(rng: random.Random) -> dict:
    return fb(
        prompt="把多个异常打包成一个异常的类叫什么？（英文，3.11 引入）",
        answer="ExceptionGroup",
        hints=["全称 ExceptionGroup", "配合 except* 使用"],
        explain="ExceptionGroup 把多个异常打包在一起，配合 except* 可以分别处理。适合并发任务的错误聚合。",
    )


def _tomllib(rng: random.Random) -> dict:
    return cf(
        prompt="Python 3.11 起标准库内置了 TOML 解析，补全导入。",
        skeleton="import ___ \n\ndata = tomllib.loads('x = 1')\nprint(data['x'])",
        answer="tomllib",
        hints=["3.11 新增了 tomllib", "在标准库里，不用装第三方包"],
        explain="tomllib 是 3.11 加入标准库的 TOML 解析器，只支持读取。写 TOML 仍需第三方库。",
    )


def _fstring_nested_quote(rng: random.Random) -> dict:
    name = rng.choice(NAMES)
    return cf(
        prompt=f"Python 3.12 允许 f-string 里复用同种引号。补全输出「{name}」，用双引号包裹整个 f-string。",
        skeleton=f"name = \"{name}\"\nprint(___)",
        answer='f"名字：{name}"',
        hints=["3.12 前 f-string 内外不能用同种引号", "3.12 起这个限制被取消了"],
        explain="3.12 重写了 f-string 解析器（PEP 701），内外引号可以相同，还能写多行表达式和注释。",
    )


def _fstring_debug(rng: random.Random) -> dict:
    return ch(
        prompt="Python 3.12 之前，下面哪个 f-string 写法会报 SyntaxError？",
        correct='f"他说：{ \"你好\" }"',
        distractors=['f\'他说：{"你好"}\'', 'f"他说：{1 + 1}"', 'f"他说：{x}"'],
        rng=rng,
        explain="3.12 前 f-string 里不能用与外层相同的引号，否则解析器会提前结束字符串。3.12 起合法。",
    )


def _typing_self(rng: random.Random) -> dict:
    return ch(
        prompt="Python 3.11 起，方法要返回自身类型，推荐用哪个标注？",
        correct="typing.Self",
        distractors=["typing.Any", "typing.TypeVar", "typing.ClassVar"],
        rng=rng,
        explain="typing.Self（3.11 加入）表示返回当前类的实例，写链式调用时最合适。",
    )


def _generic_syntax(rng: random.Random) -> dict:
    return cf(
        prompt="Python 3.12 的新泛型语法用方括号声明，补全定义。",
        skeleton="type ___ = list[int]\n\nprint(Pair)",
        answer="Pair",
        hints=["3.12 用 type 语句定义类型别名", "语法：type 名字 = 表达式"],
        explain="3.12 的 type 语句创建惰性求值的类型别名，不再需要 TypeAlias 标注。",
    )


def _perf_improvements(rng: random.Random) -> dict:
    return ch(
        prompt="关于 3.11 的性能提升，哪个说法正确？",
        correct="3.11 比 3.10 平均快 10%–60%",
        distractors=["3.11 比 3.10 慢了 20%", "3.11 只优化了启动速度", "3.11 移除了 GIL"],
        rng=rng,
        explain="3.11 通过专项自适应解释器和内联缓存等优化，官方数据是平均快 1.25 倍左右。",
    )


def _str_removeprefix(rng: random.Random) -> dict:
    s = "test_hello"
    return cf(
        prompt=f"把 \"{s}\" 的前缀 \"test_\" 去掉，输出结果（用 3.9+ 的方法）。",
        skeleton=f's = "{s}"\nprint(s.___(\"test_\"))',
        answer="removeprefix",
        hints=["3.9 加入了 removeprefix", "lstrip 是按字符集去掉，不是按前缀"],
        explain="removeprefix 精确去掉指定前缀。lstrip 会去掉任意组合的字符，容易误伤。",
    )


def _zoneinfo(rng: random.Random) -> dict:
    return ch(
        prompt="Python 3.9 起处理时区，标准库推荐的模块是？",
        correct="zoneinfo",
        distractors=["pytz", "dateutil", "tzinfo"],
        rng=rng,
        explain="zoneinfo（3.9 引入）直接读系统时区数据库，不再需要 pytz。pytz 已停止维护。",
    )


def _debug_walrus_scope(rng: random.Random) -> dict:
    broken = "if n := 10:\n    print(n)\nprint(n + 1)"
    fixed = "if (n := 10) > 0:\n    print(n)\nprint(n + 1)"
    return dbg(
        prompt="下面代码逻辑上想判断 n > 0，但实际判断的是 n 本身的真值（虽然这里恰好成立）。请改成正确的比较写法，写出修复后的完整代码。",
        broken=broken,
        fixed=fixed,
        hints=["条件应该是 n > 0 而不是 n", "整个赋值表达式要加括号"],
        explain="if n := 10 判断的是 10 的真值。要判断大小得写成 if (n := 10) > 0。",
    )


def _debug_dict_merge_inplace(rng: random.Random) -> dict:
    broken = "a = {'x': 1}\nb = {'y': 2}\na | b\nprint(a)"
    fixed = "a = {'x': 1}\nb = {'y': 2}\na |= b\nprint(a)"
    return dbg(
        prompt="下面代码本意是把 b 合并进 a，但 a 没变。请写出修复后的完整代码。",
        broken=broken,
        fixed=fixed,
        hints=["| 返回新字典，不改原对象", "原地合并要用 |="],
        explain="a | b 生成新字典并丢弃。原地更新用 a |= b（Python 3.9+）。",
    )


FAMILIES = [
    Family(10, "walrus", "海象运算符 :=", 10, 3, _walrus),
    Family(10, "walrus_if", "海象用于 if", 8, 3, _walrus_if),
    Family(10, "dict_merge", "字典合并 |", 10, 2, _dict_merge),
    Family(10, "dict_merge_conflict", "字典合并冲突", 5, 3, _dict_merge_conflict),
    Family(10, "match_literal", "match 字面量", 8, 3, _match_literal),
    Family(10, "match_guard", "match 守卫", 6, 4, _match_guard),
    Family(10, "match_class", "match 类模式", 5, 5, _match_class),
    Family(10, "match_star", "match 捕获剩余", 5, 5, _match_star),
    Family(10, "except_star", "except* 异常组", 5, 5, _except_star),
    Family(10, "exception_group", "ExceptionGroup", 4, 5, _exception_group),
    Family(10, "tomllib", "tomllib 解析 TOML", 5, 4, _tomllib),
    Family(10, "fstring_nested_quote", "f-string 引号复用", 6, 4, _fstring_nested_quote),
    Family(10, "fstring_debug", "f-string 历史限制", 5, 5, _fstring_debug),
    Family(10, "typing_self", "typing.Self", 4, 5, _typing_self),
    Family(10, "generic_syntax", "新泛型语法", 4, 5, _generic_syntax),
    Family(10, "perf_improvements", "版本性能对比", 4, 4, _perf_improvements),
    Family(10, "str_removeprefix", "removeprefix", 6, 3, _str_removeprefix),
    Family(10, "zoneinfo", "zoneinfo 时区", 4, 4, _zoneinfo),
    Family(10, "debug_walrus_scope", "改错：海象优先级", 6, 4, _debug_walrus_scope),
    Family(10, "debug_dict_merge_inplace", "改错：|= 原地合并", 6, 4, _debug_dict_merge_inplace),
]
