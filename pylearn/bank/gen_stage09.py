"""L9 实战：猜数字、待办清单、通讯录、词频统计、CSV 清洗、天气查询。

每个项目族给定真实的数据集/规则，生成可运行的小程序。
"""

from __future__ import annotations

import random

from pylearn.bank.core import Family, cf, ch, dbg, fb, run_code

NAMES = ["小明", "小红", "阿强", "小白", "老李", "小美", "阿珍", "大壮"]
CITIES = ["天津", "北京", "上海", "广州", "成都", "杭州"]
WORDS = ["python", "hello", "world", "learn", "code", "data", "loop", "list"]


# ---------------------------------------------------------------- 1. 猜数字
def _guess_logic(rng: random.Random) -> dict:
    answer = rng.randint(1, 50)
    tries = [rng.randint(1, 50) for _ in range(3)]
    output = []
    for t in tries:
        if t == answer:
            output.append(f"第 {tries.index(t) + 1} 次猜中")
            break
        output.append("大了" if t > answer else "小了")
    else:
        output.append("没猜中")

    def logic(ans, guesses):
        for i, g in enumerate(guesses, 1):
            if g == ans:
                return f"第 {i} 次猜中"
            print("大了" if g > ans else "小了")
        return "没猜中"

    return cf(
        prompt=f"补全猜数字逻辑：answer={answer}，猜测序列 {tries}。补全空白处。",
        skeleton=(
            "def logic(ans, guesses):\n    for i, g in enumerate(guesses, 1):\n"
            "        if g == ans:\n            return f'第 {i} 次猜中'\n"
            "        ___\n    return '没猜中'\n\n"
            f"print(logic({answer}, {tries}))"
        ),
        answer='print("大了" if g > ans else "小了")',
        hints=["要按顺序输出每次判断", "比答案大输出「大了」", "否则输出「小了」"],
        explain=f"正确输出是 {' / '.join(output)}。循环按顺序判断，猜中就返回。",
    )


def _guess_count(rng: random.Random) -> dict:
    answer = rng.randint(1, 100)
    lo, hi = 1, 100
    steps = 0
    while lo <= hi:
        mid = (lo + hi) // 2
        steps += 1
        if mid == answer:
            break
        if mid < answer:
            lo = mid + 1
        else:
            hi = mid - 1
    return fb(
        prompt=f"在 1 到 100 里用二分法猜 {answer}，最多需要几次？（答数字）",
        answer=str(steps),
        hints=["每次把范围砍一半", "100 → 50 → 25 → ..."],
        explain=f"二分查找 {answer} 用 {steps} 次。log2(100) ≈ 7，所以最多 7 次。",
    )


def _guess_input_convert(rng: random.Random) -> dict:
    return ch(
        prompt="猜数字游戏里 input() 拿到的值要转成整数，因为？",
        correct="input 永远返回字符串，字符串不能和整数比较大小",
        distractors=["整数比较更慢", "input 返回的是字节", "整数不能被 print 输出"],
        rng=rng,
        explain="input() 返回 str。直接用 str 和 int 比较在 Python 3 里会 TypeError。",
    )


def _guess_debug(rng: random.Random) -> dict:
    answer = rng.randint(1, 20)
    broken = (
        f"answer = {answer}\nguess = {rng.randint(1, 20)}\n"
        "if guess > answer:\n    print('小了')\nelse:\n    print('大了')"
    )
    fixed = (
        f"answer = {answer}\nguess = {rng.randint(1, 20)}\n"
        "if guess > answer:\n    print('大了')\nelse:\n    print('小了')"
    )
    return dbg(
        prompt="下面代码把「大了」「小了」写反了。请写出修复后的完整代码。",
        broken=broken,
        fixed=fixed,
        hints=["猜的数比答案大，应该说「大了」", "反过来是「小了」"],
        explain="猜的数 > 答案，说明猜大了。条件的两个分支要对应上。",
    )


# ---------------------------------------------------------------- 2. 待办清单
def _todo_add(rng: random.Random) -> dict:
    tasks = rng.sample(["写日报", "回邮件", "改 bug", "开会", "备份数据"], rng.randint(2, 4))
    new = rng.choice([t for t in ["写日报", "回邮件", "改 bug", "开会", "备份数据"] if t not in tasks])
    return cf(
        prompt=f"往待办列表里加上「{new}」，输出完整列表。",
        skeleton=f"todos = {tasks}\n___\nprint(todos)",
        answer=f"todos.append('{new}')",
        hints=["往末尾加用 append", "append 没有返回值"],
        explain=f"append 原地修改，结果是 {tasks + [new]}",
    )


def _todo_done_mark(rng: random.Random) -> dict:
    tasks = [{"title": t, "done": rng.random() > 0.5}
             for t in rng.sample(["写日报", "回邮件", "改 bug", "开会"], 3)]
    return cf(
        prompt="把第一条待办标记为已完成，输出整个列表。",
        skeleton=f"todos = {tasks}\n___\nprint(todos)",
        answer="todos[0]['done'] = True",
        hints=["列表里每个元素是字典", "先取第一个，再改它的 done 键"],
        explain="todos[0] 取出第一个字典，['done'] 定位到键，赋值即修改。",
    )


def _todo_filter_pending(rng: random.Random) -> dict:
    tasks = [{"title": t, "done": rng.random() > 0.5}
             for t in rng.sample(["写日报", "回邮件", "改 bug", "开会"], 4)]
    pending = [t for t in tasks if not t["done"]]
    return cf(
        prompt="筛出所有未完成的待办，输出这个列表。",
        skeleton=f"todos = {tasks}\nprint(___)",
        answer="[t for t in todos if not t['done']]",
        hints=["列表推导式可以带 if", "未完成的条件是 not t['done']"],
        explain=f"筛选后剩 {len(pending)} 条未完成待办。",
    )


def _todo_debug_duplicate(rng: random.Random) -> dict:
    broken = (
        "todos = []\ncmd = 'add 写日报'\nif cmd.startswith('add '):\n"
        "    todos.append(cmd[4:])\ntodos.append(cmd[4:])\nprint(todos)"
    )
    fixed = (
        "todos = []\ncmd = 'add 写日报'\nif cmd.startswith('add '):\n"
        "    todos.append(cmd[4:])\nprint(todos)"
    )
    return dbg(
        prompt="下面代码添加了重复项（出现了两次），请删掉多余的一行，写出修复后的完整代码。",
        broken=broken,
        fixed=fixed,
        hints=["有一行 append 重复了", "它缩进在 if 外面，所以每次都会执行"],
        explain="第二次 append 在 if 外面，不管命令是什么都会执行，导致重复添加。",
    )


# ---------------------------------------------------------------- 3. 通讯录
def _contact_dict(rng: random.Random) -> dict:
    name = rng.choice(NAMES)
    phone = f"1{rng.choice([3,5,7,8,9])}{rng.randint(100000000, 999999999)}"
    return cf(
        prompt=f"给通讯录加上「{name}」的电话 {phone}，输出整个字典。",
        skeleton=f"contacts = {{}}\n___\nprint(contacts)",
        answer=f'contacts["{name}"] = "{phone}"',
        hints=["字典赋值用 d[键] = 值", "键不存在时会新增"],
        explain="字典用方括号赋值添加键值对。已存在的键会被覆盖。",
    )


def _contact_search(rng: random.Random) -> dict:
    contacts = {rng.choice(NAMES): f"138{rng.randint(10000000,99999999)}" for _ in range(3)}
    name = rng.choice(list(contacts))
    return cf(
        prompt=f"查找「{name}」的电话，找不到就输出「未找到」。",
        skeleton=f"contacts = {contacts}\nprint(contacts.___('{name}', '未找到'))",
        answer="get",
        hints=["字典的 get 方法可以带默认值", "直接 contacts[key] 找不到会报错"],
        explain=f"get 找不到键时返回默认值，不会抛 KeyError。{name} 的电话是 {contacts[name]}。",
    )


def _contact_fuzzy(rng: random.Random) -> dict:
    contacts = {"王小明": "13800001111", "王小刚": "13800002222", "李建国": "13800003333"}
    key = "王"
    return cf(
        prompt=f"找出名字里含「{key}」的所有联系人，输出名字列表。",
        skeleton=f"contacts = {contacts}\nprint(___)",
        answer='[n for n in contacts if "王" in n]',
        hints=["字典迭代得到的是键", "用 in 判断子串"],
        explain="迭代字典时拿到的是键。用 in 判断子串就能做模糊查找。",
    )


def _contact_phone_validate(rng: random.Random) -> dict:
    return fb(
        prompt="中国移动手机号是 11 位数字。要判断字符串 s 是否是 11 位纯数字，应该写什么表达式？（填 s.isdigit() 之类的完整表达式）",
        answer="len(s) == 11 and s.isdigit()",
        hints=["长度和是否纯数字都要判断", "字符串有 isdigit() 方法"],
        explain="两个条件都满足才合法。只判断长度挡不住字母，只判断数字挡不住位数不对。",
    )


def _contact_sort_by_name(rng: random.Random) -> dict:
    contacts = {n: f"138{rng.randint(10000000,99999999)}" for n in rng.sample(NAMES, 4)}
    got = str(sorted(contacts.items()))
    return cf(
        prompt="按姓名排序输出所有联系人（键值对列表）。",
        skeleton=f"contacts = {contacts}\nprint(sorted(___))",
        answer="contacts.items()",
        hints=["items() 返回 (键, 值) 元组", "元组排序先比第一个元素"],
        explain=f"对 items() 排序会先按键（姓名）比较，结果是 {got}",
    )


# ---------------------------------------------------------------- 4. 词频统计
def _wordfreq_count(rng: random.Random) -> dict:
    text = rng.choice([
        "the quick brown fox jumps over the lazy dog the fox",
        "python is easy python is fun python",
        "data data science with python data",
    ])
    from collections import Counter
    c = Counter(text.split())
    top = c.most_common(1)[0]
    return cf(
        prompt="统计这段英文里出现最多的单词，输出该单词。",
        skeleton=f"from collections import Counter\n\ntext = {text!r}\nwords = text.split()\nprint(Counter(words).___(1)[0][0])",
        answer="most_common",
        hints=["Counter 有统计最常见的元素的方法", "most_common(n) 返回前 n 个"],
        explain=f"出现最多的是「{top[0]}」，共 {top[1]} 次。",
    )


def _wordfreq_normalize(rng: random.Random) -> dict:
    text = "Python python PYTHON"
    return cf(
        prompt=f"把 \"{text}\" 统一成小写后再统计，输出这个词的出现次数。",
        skeleton=f"text = \"{text}\"\nprint(text.___().split().count('python'))",
        answer="lower",
        hints=["统计前要统一大小写", "转小写用 lower()"],
        explain=f"转小写后三个词都变成 python，出现 3 次。",
    )


def _wordfreq_sort(rng: random.Random) -> dict:
    text = "apple banana apple cherry banana apple"
    from collections import Counter
    got = str(Counter(text.split()).most_common())
    return fb(
        prompt=f"统计 \"{text}\" 的词频并按次数降序，Counter.most_common() 的输出是什么？",
        answer=got,
        hints=["每个元素是 (词, 次数) 元组", "默认按次数从高到低"],
        explain=f"输出 {got}。出现次数相同时顺序取决于首次出现。",
    )


def _wordfreq_debug_punct(rng: random.Random) -> dict:
    text = "hello, world! hello"
    broken = (
        f"text = '{text}'\n"
        "counts = {}\nfor w in text.split():\n    counts[w] = counts.get(w, 0) + 1\n"
        "print(counts)"
    )
    fixed = (
        f"text = '{text}'\n"
        "counts = {}\nfor w in text.split():\n    w = w.strip('.,!?').lower()\n"
        "    counts[w] = counts.get(w, 0) + 1\nprint(counts)"
    )
    return dbg(
        prompt="下面代码把「hello,」和「hello」当成两个不同的词。请写出修复后的完整代码。",
        broken=broken,
        fixed=fixed,
        hints=["统计前先去掉标点符号", "顺便统一大小写更稳"],
        explain="标点粘在单词上会被当成不同词。统计前先 strip 标点。",
    )


# ---------------------------------------------------------------- 5. CSV 清洗
def _csv_reader(rng: random.Random) -> dict:
    # csv.reader 要吃「字符串的可迭代」，不能直接喂列表 —— 会报
    # "iterator should return strings, not list"。所以要过一遍 io.StringIO。
    name = rng.choice(NAMES)
    score = rng.randint(60, 100)
    line = f"{name},{score}"
    skeleton = (
        "import csv, io\n\n"
        f"row = next(csv.___(io.StringIO('{line}')))\n"
        "print(row[1])"
    )
    return cf(
        prompt=f"用 csv 模块解析一行「{line}」，输出第二个字段（分数）。",
        skeleton=skeleton,
        answer="reader",
        hints=["csv 读数据用 reader", "reader 要一个按行产出字符串的可迭代对象", "io.StringIO 可以把字符串变成文件对象"],
        explain="csv.reader 接收的是「每次迭代返回一行字符串」的对象。文件对象和 StringIO 都符合，直接传列表会报 iterator should return strings。",
    )


def _csv_dictreader(rng: random.Random) -> dict:
    name = rng.choice(NAMES)
    score = rng.randint(60, 100)
    raw = f"name,score\\n{name},{score}\\n"
    skeleton = (
        "import csv, io\n\n"
        f"raw = '{raw}'\n"
        "rows = list(csv.DictReader(io.StringIO(raw)))\n"
        "print(rows[0][___])"
    )
    return cf(
        prompt=f"用 DictReader 按列名取值，输出 {name} 的分数（{score}）。",
        skeleton=skeleton,
        answer='"score"',
        hints=["DictReader 每行返回字典", "键就是表头那一行的名字"],
        explain=f"DictReader 把表头当键，rows[0]['score'] 得到 {score}。",
    )


def _csv_skip_bad(rng: random.Random) -> dict:
    rows = [("小明", "90"), ("小红", "abc"), ("阿强", "80")]
    good = [(n, int(s)) for n, s in rows if s.isdigit()]
    return cf(
        prompt="清洗数据：跳过分数不是数字的行，输出有效记录数。",
        skeleton=(
            "rows = %r\ncount = 0\nfor name, score in rows:\n"
            "    if not score.___():\n        continue\n    count += 1\nprint(count)"
        ) % (rows,),
        answer="isdigit",
        hints=["判断字符串是否全是数字用 isdigit()", "非数字就 continue 跳过"],
        explain=f"有效记录 {len(good)} 条：{good}",
    )


def _csv_write(rng: random.Random) -> dict:
    rows = [["姓名", "分数"], ["小明", "90"], ["小红", "85"]]
    return cf(
        prompt="把数据写成一个 CSV 字符串并输出。",
        skeleton=f"import csv, io\n\nrows = {rows}\nbuf = io.StringIO()\nwriter = csv.___(buf)\nwriter.writerows(rows)\nprint(buf.getvalue())",
        answer="writer",
        hints=["写数据用 csv.writer", "writerows 一次写多行"],
        explain="csv.writer 会正确处理引号和转义，比手动 join 安全。",
    )


def _csv_debug_header(rng: random.Random) -> dict:
    broken = (
        "import csv, io\n\nraw = 'name,score\\n小明,90\\n'\n"
        "rows = list(csv.reader(io.StringIO(raw)))\nfor name, score in rows:\n"
        "    print(name, score)"
    )
    fixed = (
        "import csv, io\n\nraw = 'name,score\\n小明,90\\n'\n"
        "rows = list(csv.reader(io.StringIO(raw)))\nfor name, score in rows[1:]:\n"
        "    print(name, score)"
    )
    return dbg(
        prompt="下面代码把表头也当数据打印了。请写出修复后的完整代码（跳过第一行）。",
        broken=broken,
        fixed=fixed,
        hints=["表头是第一行", "切片 rows[1:] 跳过它", "或者改用 DictReader"],
        explain="reader 不区分表头。要么手动跳过第一行，要么用 DictReader 按列名取值。",
    )


# ---------------------------------------------------------------- 6. 天气查询
def _weather_dict(rng: random.Random) -> dict:
    city = rng.choice(CITIES)
    temp = rng.randint(-5, 38)
    skeleton = (
        f"weather = {{'天津': 12, '北京': 8, '{city}': {temp}, '上海': 20}}\n"
        "print(weather[___])"
    )
    return cf(
        prompt=f"从天气数据里取出「{city}」的温度，输出它。",
        skeleton=skeleton,
        answer=f'"{city}"',
        hints=["字典用方括号按键取值", "键要用引号包起来"],
        explain=f"weather[\"{city}\"] 返回 {temp}。",
    )


def _weather_avg(rng: random.Random) -> dict:
    temps = {c: rng.randint(5, 35) for c in rng.sample(CITIES, 4)}
    got = round(sum(temps.values()) / len(temps), 1)
    return cf(
        prompt="算出这几个城市的平均温度，输出结果。",
        skeleton=f"temps = {temps}\nprint(round(___ / len(temps), 1))",
        answer="sum(temps.values())",
        hints=["字典的值用 values() 取", "求和用 sum()"],
        explain=f"平均温度 {got}℃。",
    )


def _weather_classify(rng: random.Random) -> dict:
    temp = rng.randint(-10, 40)
    label = "冷" if temp < 10 else "舒适" if temp < 28 else "热"
    return cf(
        prompt=f"temp = {temp}。低于 10 度输出「冷」，低于 28 度输出「舒适」，否则「热」。",
        skeleton=f"temp = {temp}\nif ___:\n    print('冷')\nelif temp < 28:\n    print('舒适')\nelse:\n    print('热')",
        answer="temp < 10",
        hints=["第一个分支判断最低的那档", "条件顺序要从低到高"],
        explain=f"{temp}℃ 属于「{label}」。",
    )


def _weather_degrade(rng: random.Random) -> dict:
    return ch(
        prompt="真实项目里查询天气 API 失败时，最合理的处理是？",
        correct="返回缓存的上次结果，并提示数据可能过期",
        distractors=["直接崩溃让整个程序退出", "返回 0 并当作真实温度", "无限重试直到成功"],
        rng=rng,
        explain="真实系统要有降级策略：缓存兜底 + 明确告知。崩掉或返回假数据都比不可用更糟。",
    )


def _weather_json_parse(rng: random.Random) -> dict:
    city = rng.choice(CITIES)
    temp = rng.randint(-5, 38)
    # 注意：skeleton 里用双引号包 JSON，内部键也要双引号，所以要手写转义。
    # 直接用 json.dumps 造字符串会多一层转义，改用手拼。
    skeleton = (
        "import json\n\n"
        f'raw = \'{{"city": "{city}", "temp": {temp}, "unit": "C"}}\'\n'
        "data = json.loads(raw)\n"
        "print(data[___])"
    )
    return cf(
        prompt=f"从 JSON 响应里取出温度（{temp}），输出它。",
        skeleton=skeleton,
        answer='"temp"',
        hints=["json.loads 返回字典", "按键名取值"],
        explain=f"解析后是字典，data[\"temp\"] 得到 {temp}。",
    )


def _weather_debug_loop(rng: random.Random) -> dict:
    broken = (
        "temps = {'天津': 12, '北京': 8, '上海': 20}\n"
        "for t in temps:\n    print(temps(t))"
    )
    fixed = (
        "temps = {'天津': 12, '北京': 8, '上海': 20}\n"
        "for t in temps:\n    print(temps[t])"
    )
    return dbg(
        prompt="下面代码报 TypeError: 'dict' object is not callable。请写出修复后的完整代码。",
        broken=broken,
        fixed=fixed,
        hints=["字典取值用方括号，不是圆括号", "temps[t] 才是取值"],
        explain="temps(t) 是想调用 temps，字典不能被调用。取值要用 temps[t] 或 temps.get(t)。",
    )


FAMILIES = [
    # 项目一 猜数字
    Family(9, "guess_logic", "猜数字：核心逻辑", 10, 2, _guess_logic),
    Family(9, "guess_count", "猜数字：二分次数", 5, 4, _guess_count),
    Family(9, "guess_input_convert", "猜数字：输入转换", 6, 1, _guess_input_convert),
    Family(9, "guess_debug", "猜数字：改错", 6, 2, _guess_debug),
    # 项目二 待办清单
    Family(9, "todo_add", "待办清单：添加", 8, 1, _todo_add),
    Family(9, "todo_done_mark", "待办清单：标记完成", 6, 2, _todo_done_mark),
    Family(9, "todo_filter_pending", "待办清单：筛选未完成", 6, 3, _todo_filter_pending),
    Family(9, "todo_debug_duplicate", "待办清单：改错", 6, 3, _todo_debug_duplicate),
    # 项目三 通讯录
    Family(9, "contact_dict", "通讯录：添加记录", 8, 1, _contact_dict),
    Family(9, "contact_search", "通讯录：查找", 8, 2, _contact_search),
    Family(9, "contact_fuzzy", "通讯录：模糊查找", 6, 3, _contact_fuzzy),
    Family(9, "contact_phone_validate", "通讯录：号码校验", 5, 3, _contact_phone_validate),
    Family(9, "contact_sort_by_name", "通讯录：排序", 5, 3, _contact_sort_by_name),
    # 项目四 词频统计
    Family(9, "wordfreq_count", "词频：最高频词", 8, 2, _wordfreq_count),
    Family(9, "wordfreq_normalize", "词频：归一化", 6, 2, _wordfreq_normalize),
    Family(9, "wordfreq_sort", "词频：排序输出", 5, 3, _wordfreq_sort),
    Family(9, "wordfreq_debug_punct", "词频：改错", 6, 4, _wordfreq_debug_punct),
    # 项目五 CSV 清洗
    Family(9, "csv_reader", "CSV：reader", 8, 2, _csv_reader),
    Family(9, "csv_dictreader", "CSV：DictReader", 8, 3, _csv_dictreader),
    Family(9, "csv_skip_bad", "CSV：跳过脏行", 6, 3, _csv_skip_bad),
    Family(9, "csv_write", "CSV：写出", 6, 3, _csv_write),
    Family(9, "csv_debug_header", "CSV：改错", 6, 3, _csv_debug_header),
    # 项目六 天气查询
    Family(9, "weather_dict", "天气：取值", 8, 1, _weather_dict),
    Family(9, "weather_avg", "天气：求平均", 6, 2, _weather_avg),
    Family(9, "weather_classify", "天气：分档", 6, 2, _weather_classify),
    Family(9, "weather_degrade", "天气：失败降级", 5, 4, _weather_degrade),
    Family(9, "weather_json_parse", "天气：解析 JSON", 6, 2, _weather_json_parse),
    Family(9, "weather_debug_loop", "天气：改错", 6, 2, _weather_debug_loop),
]
