"""L2 数据：字符串、列表、元组、字典、集合、切片。"""

from __future__ import annotations

import random

from pylearn.bank.core import Family, cf, ch, dbg, fb, run_code

WORDS = ["python", "hello", "world", "tianjin", "apple", "banana", "orange",
         "learn", "study", "code", "data", "list", "dict", "numpy"]
NAMES = ["小明", "小红", "阿强", "小白", "老李", "小美", "阿珍", "大壮"]
ITEMS = ["苹果", "香蕉", "橘子", "葡萄", "西瓜", "桃子", "梨子", "草莓"]
KEYS = ["name", "age", "city", "score", "grade"]


def _slice_index(rng: random.Random) -> dict:
    s = rng.choice(WORDS)
    i = rng.randrange(-len(s), len(s))
    from pylearn.bank.core import run_code
    got = run_code(f'print("{s}"[{i}])').strip()
    return fb(
        prompt=f'w = "{s}"，print(w[{i}]) 的输出是什么？（填一个字符）',
        answer=got,
        hints=["负索引从末尾往前数", "-1 是最后一个字符"],
        explain=f'w[{i}] 取到第 {i} 个字符，是 "{got}"。',
    )


def _slice_range(rng: random.Random) -> dict:
    s = rng.choice(WORDS)
    a = rng.randint(0, len(s) - 2)
    b = rng.randint(a + 1, len(s))
    return cf(
        prompt=f'补全代码，让输出是 "{s[a:b]}"',
        skeleton=f'w = "{s}"\nprint(___)',
        answer=f"w[{a}:{b}]",
        hints=["切片语法是 [起点:终点]", "终点不包含在结果里", f"答案：print(w[{a}:{b}])"],
        explain=f'切片 w[{a}:{b}] 取下标 {a} 到 {b - 1}，共 {b - a} 个字符。',
    )


def _slice_step(rng: random.Random) -> dict:
    s = rng.choice(WORDS)
    return cf(
        prompt=f'补全代码，把字符串 "{s}" 反转输出。',
        skeleton=f'w = "{s}"\nprint(___)',
        answer="w[::-1]",
        hints=["步长放在第三个冒号位", "负步长表示倒着走", "答案：print(w[::-1])"],
        explain=f'w[::-1] 用 -1 步长遍历，得到 "{s[::-1]}"。',
    )


def _str_upper_lower(rng: random.Random) -> dict:
    w = rng.choice(WORDS).upper()
    return cf(
        prompt=f'把 "{w}" 转成小写输出。',
        skeleton=f'w = "{w}"\nprint(___)',
        answer="w.lower()",
        hints=["转小写用 lower()", "转大写用 upper()", "答案：print(w.lower())"],
        explain="字符串方法返回新字符串，原字符串不变（字符串不可变）。",
    )


def _str_strip(rng: random.Random) -> dict:
    w = rng.choice(WORDS)
    return cf(
        prompt=f'去掉两侧空白后输出 "{w}"。',
        skeleton=f'w = "  {w}  "\nprint(___)',
        answer="w.strip()",
        hints=["去两侧空白用 strip()", "lstrip 只去左边", "答案：print(w.strip())"],
        explain="strip() 去掉首尾空白字符，多用于清洗用户输入和文件行。",
    )


def _str_split(rng: random.Random) -> dict:
    parts = rng.sample(WORDS, 3)
    joined = ",".join(parts)
    return cf(
        prompt=f'把 "{joined}" 按逗号切开，输出列表。',
        skeleton=f's = "{joined}"\nprint(___)',
        answer="s.split(',')",
        hints=["split 默认按空白切", "指定分隔符要传参数", "答案：print(s.split(','))"],
        explain=f'split(",") 返回 {parts}。',
    )


def _str_join(rng: random.Random) -> dict:
    parts = rng.sample(NAMES, 3)
    return cf(
        prompt=f"把 {parts} 用顿号连成一个字符串输出。",
        skeleton=f"names = {parts}\nprint(___)",
        answer='"、".join(names)',
        hints=["join 是字符串的方法", "调用形式是 分隔符.join(列表)", '答案：print("、".join(names))'],
        explain='join 是 str 的方法，把一个可迭代的字符串按分隔符连起来。',
    )


def _str_find(rng: random.Random) -> dict:
    base = rng.choice(["abcdefgh", "pythonlearn", "helloworld"])
    sub = base[rng.randint(0, len(base) - 3):][:3]
    from pylearn.bank.core import run_code
    got = run_code(f'print("{base}".find("{sub}"))').strip()
    return fb(
        prompt=f'print("{base}".find("{sub}")) 的输出是什么？',
        answer=got,
        hints=["find 返回第一次出现的下标", "找不到返回 -1"],
        explain=f'"{sub}" 在 "{base}" 里第一次出现在下标 {got}。',
    )


def _str_replace(rng: random.Random) -> dict:
    w = rng.choice(["a-b-c", "1,2,3", "x.y.z"])
    old, new = rng.choice([("-", "_"), (",", ";"), (".", "/")])
    if old not in w:
        w = w.replace(w[1], old)
    from pylearn.bank.core import run_code
    got = run_code(f'print("{w}".replace("{old}", "{new}"))').strip()
    return cf(
        prompt=f'把 "{w}" 里的 "{old}" 全换成 "{new}"，输出结果。',
        skeleton=f's = "{w}"\nprint(___)',
        answer=f's.replace("{old}", "{new}")',
        hints=["replace(旧, 新) 替换所有匹配", "字符串不可变，要接返回值", f'答案：print(s.replace("{old}", "{new}"))'],
        explain=f'结果是 "{got}"。',
    )


def _str_len(rng: random.Random) -> dict:
    w = rng.choice(WORDS + NAMES)
    return fb(
        prompt=f'len("{w}") 的结果是什么？（填数字）',
        answer=str(len(w)),
        hints=["len 数的是字符个数", "中文一个汉字也算 1"],
        explain=f'"{w}" 有 {len(w)} 个字符。Python 里中文字符算一个字符，不是三个字节。',
    )


def _str_format_percent(rng: random.Random) -> dict:
    n = rng.randint(1, 99)
    return cf(
        prompt=f"输出「进度 {n}%」（百分号要原样输出）。",
        skeleton=f"n = {n}\nprint(___)",
        answer='f"进度 {n}%"',
        hints=["f-string 里正常写内容就行", "要字面量百分号直接写 %", '答案：print(f"进度 {n}%")'],
        explain="f-string 里只有花括号是特殊语法，% 就是普通字符。",
    )


def _list_append(rng: random.Random) -> dict:
    items = rng.sample(ITEMS, 3)
    new = rng.choice([i for i in ITEMS if i not in items])
    from pylearn.bank.core import run_code
    got = run_code(f"items = {items}\nitems.append('{new}')\nprint(items)").strip()
    return cf(
        prompt=f"往列表末尾加上「{new}」，再输出整个列表。",
        skeleton=f"items = {items}\n___\nprint(items)",
        answer=f'items.append("{new}")',
        hints=["往末尾加元素用 append()", "append 没有返回值，不要写 items = items.append()"],
        explain=f"append 原地修改列表，结果是 {got}",
    )


def _list_index(rng: random.Random) -> dict:
    items = rng.sample(ITEMS, 4)
    i = rng.randrange(len(items))
    return fb(
        prompt=f"items = {items}，items[{i}] 的值是什么？",
        answer=items[i],
        hints=["下标从 0 开始", f"下标 {i} 是第 {i + 1} 个元素"],
        explain=f"列表下标从 0 开始，items[{i}] 是第 {i + 1} 个元素「{items[i]}」。",
    )


def _list_len_sum(rng: random.Random) -> dict:
    nums = [rng.randint(1, 50) for _ in range(rng.randint(3, 7))]
    return cf(
        prompt="输出这个列表所有元素的和。",
        skeleton=f"nums = {nums}\nprint(___)",
        answer="sum(nums)",
        hints=["求和用内置 sum()", "求平均用 sum() / len()"],
        explain=f"sum 把 {nums} 加起来得 {sum(nums)}。",
    )


def _list_sort(rng: random.Random) -> dict:
    nums = rng.sample(range(1, 99), rng.randint(4, 6))
    from pylearn.bank.core import run_code
    got = run_code(f"nums = {nums}\nnums.sort()\nprint(nums)").strip()
    return cf(
        prompt="把列表升序排序后输出。",
        skeleton=f"nums = {nums}\n___\nprint(nums)",
        answer="nums.sort()",
        hints=["原地排序用 sort()", "不想改原列表用 sorted()", "答案：nums.sort()"],
        explain=f"sort() 原地排序，结果是 {got}",
    )


def _list_remove_if(rng: random.Random) -> dict:
    nums = [rng.randint(1, 20) for _ in range(5)]
    target = rng.choice(nums)
    from pylearn.bank.core import run_code
    got = run_code(f"nums = {nums}\nnums.remove({target})\nprint(nums)").strip()
    return cf(
        prompt=f"删掉列表里第一次出现的 {target}，输出结果。",
        skeleton=f"nums = {nums}\n___\nprint(nums)",
        answer=f"nums.remove({target})",
        hints=["remove 按值删", "pop 按下标删", f"答案：nums.remove({target})"],
        explain=f"remove({target}) 删掉第一个 {target}，结果是 {got}",
    )


def _dict_get(rng: random.Random) -> dict:
    d = {"name": rng.choice(NAMES), "age": rng.randint(18, 50)}
    missing = rng.choice(KEYS[:1] + ["city", "score"])
    if missing in d:
        missing = "score"
    return fb(
        prompt=f'd = {d}，d.get("{missing}", "未知") 的结果是什么？',
        answer="未知",
        hints=["get 找不到 key 时返回默认值", "直接 d[key] 会抛 KeyError"],
        explain=f'd 里没有 "{missing}"，get 返回默认值 "未知"。直接写 d["{missing}"] 会 KeyError。',
    )


def _dict_items(rng: random.Random) -> dict:
    names = rng.sample(NAMES, 2)
    d = {names[0]: rng.randint(60, 100), names[1]: rng.randint(60, 100)}
    skeleton = f"d = {d}\nfor k, v in ___:\n    print(f'{{k}}: {{v}}')"
    return cf(
        prompt="遍历字典，每行输出「名字: 分数」。补全 for 的迭代对象。",
        skeleton=skeleton,
        answer="d.items()",
        hints=["同时拿键和值用 items()", "只拿键可以 for k in d"],
        explain="items() 返回 (键, 值) 二元组，可以一次解包两个变量。",
    )


def _dict_keys_count(rng: random.Random) -> dict:
    d = {"a": 1, "b": 2, "c": 3}
    return fb(
        prompt=f"len({d}) 的结果是什么？",
        answer="3",
        hints=["len 数字典的键值对个数", "不是所有值的和"],
        explain="len() 对字典返回键值对的个数。",
    )


def _set_dedupe(rng: random.Random) -> dict:
    base = rng.sample(WORDS, 4)
    dup = base[:2]
    src = base + dup
    from pylearn.bank.core import run_code
    got = run_code(f"print(len(set({src})))").strip()
    return cf(
        prompt=f"列表 {src} 有重复项，输出去重后的元素个数。",
        skeleton=f"items = {src}\nprint(___)",
        answer="len(set(items))",
        hints=["集合会自动去重", "set() 把列表转成集合", "答案：print(len(set(items)))"],
        explain=f"set() 去重后剩 {got} 个元素。",
    )


def _set_ops(rng: random.Random) -> dict:
    a = rng.sample(["a", "b", "c", "d", "e"], 3)
    b = rng.sample(["c", "d", "e", "f", "g"], 3)
    from pylearn.bank.core import run_code
    op, name = rng.choice([("&", "交集"), ("|", "并集"), ("-", "差集")])
    got = run_code(f"print(sorted(set({a}) {op} set({b})))").strip()
    return fb(
        prompt=f"集合 A={sorted(set(a))}，B={sorted(set(b))}，A {op} B 的{name}（排序后）是什么？",
        answer=got,
        hints=["& 交集，| 并集，- 差集"],
        explain=f"set({a}) {op} set({b}) = {got}",
    )


def _tuple_unpack(rng: random.Random) -> dict:
    a, b = rng.randint(1, 9), rng.randint(1, 9)
    return cf(
        prompt=f"用解包给 x、y 赋值，让 x={a}，y={b}，然后输出 x+y。",
        skeleton="___\nprint(x + y)",
        answer=f"x, y = {a}, {b}",
        hints=["解包语法是 x, y = 表达式", "右边可以是一个元组"],
        explain=f"x, y = {a}, {b} 把 {a} 给 x、{b} 给 y，x+y 得 {a + b}。",
    )


def _mutable_vs_immutable(rng: random.Random) -> dict:
    return ch(
        prompt="下面哪个类型是可变的（mutable）？",
        correct="list",
        distractors=["str", "tuple", "int", "frozenset"],
        rng=rng,
        explain="str、tuple、int 都不可变，改它们只能生成新对象。list、dict、set 是可变的。",
    )


def _list_vs_tuple(rng: random.Random) -> dict:
    return ch(
        prompt="需要把一组坐标 (x, y) 当作字典的键，应该用哪种容器？",
        correct="tuple",
        distractors=["list", "set", "dict"],
        rng=rng,
        explain="字典的键必须可哈希，list 不可哈希会报 TypeError，tuple 可以。",
    )


def _list_comprehension_basic(rng: random.Random) -> dict:
    n = rng.randint(4, 10)
    return cf(
        prompt=f"用列表推导式生成 1 到 {n} 的平方，输出这个列表。",
        skeleton=f"n = {n}\nprint(___)",
        answer="[i * i for i in range(1, n + 1)]",
        hints=["推导式格式：[表达式 for 变量 in 序列]", "注意 range 右开，要写 n+1"],
        explain="列表推导式比普通 for 循环更紧凑，等价于先建空列表再 append。",
    )


def _list_slice_copy(rng: random.Random) -> dict:
    return ch(
        prompt="要复制一个列表并得到完全独立的新列表，正确写法是？",
        correct="b = a[:]",
        distractors=["b = a", "b = a[0]", "b = (a)"],
        rng=rng,
        explain="b = a 只是多一个引用，改 b 会影响 a。a[:] 和 list(a) 都是浅拷贝。",
    )


def _debug_list_mutate(rng: random.Random) -> dict:
    nums = rng.sample(range(1, 20), 4)
    broken = f"def add_one(items):\n    items = items + [99]\n    return items\n\nnums = {nums}\nadd_one(nums)\nprint(nums)"
    fixed = f"def add_one(items):\n    items.append(99)\n    return items\n\nnums = {nums}\nadd_one(nums)\nprint(nums)"
    return dbg(
        prompt="下面代码想在调用后让 nums 多出 99，但输出没变。请写出修复后的完整代码。",
        broken=broken,
        fixed=fixed,
        hints=["items + [99] 生成的是新列表，不影响原对象", "要用原地修改的方法，比如 append"],
        explain="items = items + [99] 让局部变量指向新列表，原来的列表没变。append 才是原地修改。",
    )


def _debug_dict_keyerror(rng: random.Random) -> dict:
    name = rng.choice(NAMES)
    broken = f'd = {{"name": "{name}"}}\nprint(d["age"])'
    fixed = f'd = {{"name": "{name}"}}\nprint(d.get("age", "未知"))'
    return dbg(
        prompt="下面代码会抛 KeyError，请改成取不到 key 时输出「未知」。",
        broken=broken,
        fixed=fixed,
        hints=["用 get() 并提供默认值", "或者用 in 先判断键是否存在"],
        explain="d[key] 找不到会抛 KeyError；d.get(key, 默认值) 找不到就返回默认值。",
    )


FAMILIES = [
    Family(2, "slice_index", "索引取值", 6, 1, _slice_index),
    Family(2, "slice_range", "切片范围", 8, 1, _slice_range),
    Family(2, "slice_step", "步长与反转", 6, 2, _slice_step),
    Family(2, "str_upper_lower", "大小写转换", 6, 1, _str_upper_lower),
    Family(2, "str_strip", "去空白", 8, 1, _str_strip),
    Family(2, "str_split", "split 切分", 8, 1, _str_split),
    Family(2, "str_join", "join 连接", 8, 2, _str_join),
    Family(2, "str_find", "find 查找", 6, 2, _str_find),
    Family(2, "str_replace", "replace 替换", 6, 2, _str_replace),
    Family(2, "str_len", "len 求长度", 6, 1, _str_len),
    Family(2, "str_format_percent", "f-string 百分号", 5, 2, _str_format_percent),
    Family(2, "list_append", "append 追加", 8, 1, _list_append),
    Family(2, "list_index", "列表索引", 6, 1, _list_index),
    Family(2, "list_len_sum", "sum 求和", 6, 1, _list_len_sum),
    Family(2, "list_sort", "sort 排序", 8, 2, _list_sort),
    Family(2, "list_remove_if", "remove 删除", 6, 2, _list_remove_if),
    Family(2, "dict_get", "dict.get 默认值", 8, 2, _dict_get),
    Family(2, "dict_items", "遍历键值对", 8, 2, _dict_items),
    Family(2, "dict_keys_count", "字典长度", 4, 1, _dict_keys_count),
    Family(2, "set_dedupe", "集合去重", 8, 2, _set_dedupe),
    Family(2, "set_ops", "集合运算", 6, 3, _set_ops),
    Family(2, "tuple_unpack", "元组解包", 6, 2, _tuple_unpack),
    Family(2, "mutable_vs_immutable", "可变与不可变", 6, 3, _mutable_vs_immutable),
    Family(2, "list_vs_tuple", "list 与 tuple 选型", 5, 3, _list_vs_tuple),
    Family(2, "list_comprehension_basic", "列表推导式", 8, 3, _list_comprehension_basic),
    Family(2, "list_slice_copy", "浅拷贝", 5, 3, _list_slice_copy),
    Family(2, "debug_list_mutate", "改错：列表没变", 6, 3, _debug_list_mutate),
    Family(2, "debug_dict_keyerror", "改错：KeyError", 6, 3, _debug_dict_keyerror),
]
