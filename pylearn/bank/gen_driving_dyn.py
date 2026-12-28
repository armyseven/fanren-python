"""驾照可计算出答案的题库生成器。

驾照题里有一大片答案是**算出来的**，不是背的：

- 记分累加：多次违章合计多少分、是否记满 12 分、要不要学习考试
- 超速百分比：(实际-限速)/限速 → 落在哪一档记分
- 车距：时速 → 安全跟车距离
- 停车距离：反应距离 + 制动距离
- 饮酒量：毫升 × 酒精度 × 0.8 / 体重 → mg/100ml → 酒驾还是醉驾
- 油耗/续航：油量 ÷ 百公里油耗 × 100
- 时间/里程：限速 × 时间 = 距离
- 年检/换证：年龄、有效期推算

容量 = 笛卡尔积。目标 20000 道。
"""

from __future__ import annotations

from pylearn.bank.genbase import (
    finalize,
    GenFamily, choice, decompose, fill, seeded, with_explain,
)

_SUBJECT = "driving"


# ==========================================================================
# 记分累加
# ==========================================================================
def _build_points_sum(idx: int) -> dict:
    """多次违章合计记分。容量 = 20 违章节数 × 20 单次分值 = 400。"""
    # 严格二维枚举：(idx//4) 是次数，idx%4 是分值 → 组合唯一
    n = 2 + idx // 4                        # 2-...
    per = [1, 3, 6, 12][idx % 4]
    total = n * per
    correct = str(total)
    wrong = [str(total + per), str(total - per), str(n + per)]
    return with_explain(fill(
        f"一个记分周期内有 {n} 次违章，每次记 {per} 分，合计记多少分？",
        correct),
        f"{n} × {per} = {total} 分。累计记分决定是否需要学习考试。",
        topic="违法记分", goal="累加多次违章的记分",
        points=["记分按次累加", "满 12 分要学习考试", "周期 12 个月"],
    )


def _build_points_full(idx: int) -> dict:
    """是否记满 12 分。容量 = 15 已记 × 6 新增 = 90。"""
    cur = 1 + (idx // 6) % 15               # 1-15
    add = [1, 2, 3, 6, 9, 12][idx % 6]
    total = cur + add
    full = total >= 12
    correct = "是" if full else "否"
    return with_explain(fill(
        f"已记 {cur} 分，又违章记 {add} 分。是否记满 12 分？（填「是」或「否」）",
        correct),
        f"{cur}+{add}={total} 分，{'达到' if full else '未达'} 12 分。",
        topic="违法记分", goal="判断是否记满 12 分",
        points=["满 12 分扣证学习", "考科目一合格后清零", "有罚款未缴会转入下期"],
    )


def _build_points_remain(idx: int) -> dict:
    """还能记多少分。容量 = 11。"""
    cur = idx % 11                          # 0-10
    remain = 11 - cur
    correct = str(remain)
    wrong = [str(12 - cur), str(remain - 1), str(remain + 2)]
    return with_explain(fill(
        f"已记 {cur} 分，在记满 12 分之前还能再记多少分？", correct),
        f"12 分是上限，已用 {cur} 分，还剩 {remain} 分的余量（第 12 分就满了）。",
        topic="违法记分", goal="算记分余量",
        points=["12 分是上限", "到 12 分就扣证", "余量 = 11 - 已记"],
    )


# ==========================================================================
# 超速记分
# ==========================================================================
def _build_speed_percent(idx: int) -> dict:
    """超速百分比。容量 = 20 限速 × 20 实际 = 400。"""
    # 限速 20-130（步长 1）× 超出 1-200（步长 1）= 111×200 = 22200
    lim = 20 + (idx // 200) % 111
    over = 1 + idx % 200
    actual = lim + over
    pct = round((actual - lim) / lim * 100)
    correct = f"{pct}%"
    wrong = [f"{pct + 5}%", f"{round(over / actual * 100)}%", f"{pct + 1}%"]
    wrong = [w for w in wrong if w != correct][:3]
    return with_explain(fill(
        f"限速 {lim} 公里/小时的路段，实际车速 {actual} 公里/小时，"
        f"超速百分之多少？（填百分比，取整）", correct),
        f"({actual}-{lim})/{lim} = {pct}%。记分按超速百分比分档。",
        topic="违法记分", goal="算超速百分比",
        points=["超速% = (实际-限速)/限速", "按百分比分档记分", "高速标准更严"],
    )


def _build_speed_points(idx: int) -> dict:
    """按超速百分比判记分（普通车辆）。容量 = 5 档。"""
    cases = [(10, "不记分（通常警告）", "未达 20%"),
             (25, "3 分", "20%-50% 区间"),
             (50, "6 分", "20%-50% 区间上界"),
             (60, "12 分", "超 50%"),
             (100, "12 分", "超 50%")]
    i = idx % len(cases)
    pct, pts, why = cases[i]
    wrong = [c[1] for c in cases if c[1] != pts][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "speed_points", idx),
        f"普通车辆在普通道路超速 {pct}%，一次记多少分？", pts, wrong),
        f"超速 {pct}% —— {why}。普通车辆 20% 以下警告、20-50% 记 6 分、50% 以上记 12 分。",
        topic="违法记分", goal="按超速百分比判记分",
        points=["20% 以下警告", "20-50% 记 6 分", "50% 以上记 12 分"],
    )


# ==========================================================================
# 车距与停车距离
# ==========================================================================
def _build_safe_distance(idx: int) -> dict:
    """安全跟车距离。容量 = 12 时速 × 3 天气 = 36。"""
    weathers = ["干燥", "雨天", "雪天"]
    # 时速 20-200（步长 1）× 3 天气 = 181×3 = 543
    v = 20 + (idx // 3) % 181
    w = weathers[idx % 3]
    base = v  # 时速 100 时 100 米，简化为 1:1
    mult = {"干燥": 1, "雨天": 2, "雪天": 3}[w]
    correct = str(base * mult)
    wrong = [str(base), str(base * 2), str(base // 2)]
    return with_explain(fill(
        f"车速 {v} 公里/小时，{w}路面，安全跟车距离至少多少米？", correct),
        f"基本规则是「时速多少保持多少米」。{v} 公里/小时 → {base} 米；"
        f"{w}路面乘以 {mult} → {correct} 米。",
        topic="安全驾驶", goal="算安全跟车距离",
        points=["时速 100 保持 100 米", "雨天加倍", "雪天再加倍"],
    )


def _build_reaction_distance(idx: int) -> dict:
    """反应距离。容量 = 15。"""
    v = 20 + idx * 2          # 20-...，步长 2
    # 反应时间 1 秒 → 距离 = 速度/3.6 米
    dist = round(v / 3.6)
    correct = str(dist)
    wrong = [str(dist + 2), str(dist - 2), str(v)]
    return with_explain(fill(
        f"车速 {v} 公里/小时，驾驶员反应时间 1 秒，反应距离约多少米？（取整）",
        correct),
        f"{v} km/h = {v}/3.6 ≈ {v/3.6:.1f} m/s，1 秒走约 {dist} 米。",
        topic="安全驾驶", goal="算反应距离",
        points=["1 m/s = 3.6 km/h", "反应距离 = 速度(m/s) × 反应时间", "速度越快距离越长"],
    )


def _build_brake_distance(idx: int) -> dict:
    """制动距离估算。容量 = 12。"""
    v = 20 + idx * 2          # 20-...，步长 2
    # 简化：制动距离 ≈ (v/10)^2
    dist = round((v / 10) ** 2)
    correct = str(dist)
    wrong = [str(dist + 5), str(dist - 5), str(v)]
    return with_explain(fill(
        f"车速 {v} 公里/小时，干燥路面制动距离约为多少米？（取整）", correct),
        f"经验公式：制动距离 ≈ (车速/10)² = ({v}/10)² ≈ {dist} 米。",
        topic="安全驾驶", goal="估算制动距离",
        points=["制动距离随速度平方增长", "湿滑路面翻倍", "速度翻倍距离四倍"],
    )


def _build_stopping_distance(idx: int) -> dict:
    """停车总距离 = 反应 + 制动。容量 = 10。"""
    v = 20 + idx * 2
    react = round(v / 3.6)
    brake = round((v / 10) ** 2)
    total = react + brake
    correct = str(total)
    wrong = [str(react), str(brake), str(total + 10)]
    return with_explain(fill(
        f"车速 {v} 公里/小时，反应距离 {react} 米、制动距离 {brake} 米，"
        f"停车总距离约多少米？", correct),
        f"停车距离 = 反应距离 + 制动距离 = {react}+{brake}={total} 米。",
        topic="安全驾驶", goal="算停车总距离",
        points=["停车距离 = 反应 + 制动", "速度越快增长越快", "跟车距离要大于它"],
    )


# ==========================================================================
# 饮酒驾驶判定
# ==========================================================================
def _build_alcohol_level(idx: int) -> dict:
    """饮酒量 → 血液酒精浓度判定。容量 = 12 毫升 × 5 酒精度 = 60。"""
    # 体积 50-3000ml（步长 10）× 酒精度 5 档 = 296×5 = 1480
    vol = 50 + (idx // 5) % 296 * 10
    deg = [3.5, 4.0, 4.5, 5.0, 12.0][idx % 5]
    # 简化公式：酒精量(ml) × 0.8 / 体重(70kg) × 100 → mg/100ml
    alcohol_ml = vol * deg / 100
    bac = alcohol_ml * 0.8 / 70 * 100
    if bac >= 80:
        verdict = "醉驾"
    elif bac >= 20:
        verdict = "酒驾"
    else:
        verdict = "未达酒驾标准"
    correct = verdict
    wrong = [v for v in ["醉驾", "酒驾", "未达酒驾标准"] if v != verdict][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "alcohol_level", idx),
        f"体重 70kg 的人喝了 {vol}ml 酒精度 {deg}% 的酒，属于？", correct, wrong),
        f"酒精量 {vol}×{deg}%={alcohol_ml:.0f}ml，"
        f"血液浓度约 {bac:.0f}mg/100ml → {verdict}。"
        "酒驾 ≥20，醉驾 ≥80。",
        topic="安全驾驶", goal="按饮酒量判断酒驾/醉驾",
        points=["酒驾 ≥20mg/100ml", "醉驾 ≥80mg/100ml", "醉驾追究刑责"],
    )


def _build_alcohol_punish(idx: int) -> dict:
    """酒驾处罚。容量 = 4。"""
    cases = [
        ("饮酒后驾驶（非醉驾）", "暂扣驾照 6 个月，罚款，记 12 分"),
        ("醉酒驾驶", "吊销驾照，追究刑责，5 年内不得重考"),
        ("饮酒后驾驶营运机动车", "拘留 15 日，吊销驾照，5 年内不得重考"),
        ("醉酒驾驶营运机动车", "吊销驾照，追究刑责，10 年内不得重考"),
    ]
    i = idx % len(cases)
    what, pun, = cases[i]
    wrong = [c[1] for c in cases if c[1] != pun][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "alcohol_punish", idx),
        f"{what}的处罚是？", pun, wrong),
        f"{what} → {pun}。",
        topic="违法记分", goal="记住酒驾/醉驾的处罚",
        points=["酒驾记 12 分暂扣", "醉驾吊销追刑责", "营运车辆更重"],
    )


# ==========================================================================
# 油耗与续航
# ==========================================================================
def _build_fuel_range(idx: int) -> dict:
    """续航里程。容量 = 12 油量 × 10 油耗 = 120。"""
    # 油箱 20-200L（步长 1）× 油耗 3-30L = 181×28 = 5068
    t = 20 + (idx // 28) % 181
    c = 3 + idx % 28
    rng = round(t / c * 100)
    correct = str(rng)
    wrong = [str(rng + 20), str(rng - 20), str(t * c)]
    return with_explain(fill(
        f"油箱 {t} 升，百公里油耗 {c} 升，满油能跑多少公里？（取整）",
        correct),
        f"{t}÷{c}×100 = {rng} 公里。",
        topic="车辆与故障", goal="算续航里程",
        points=["续航 = 油量/油耗×100", "实际受路况影响", "油耗随速度变化"],
    )


def _build_fuel_needed(idx: int) -> dict:
    """行驶一定距离需要多少油。容量 = 10 距离 × 8 油耗 = 80。"""
    # 距离 10-2000km（步长 10）× 油耗 3-30 = 200×28 = 5600
    d = 10 + (idx // 28) % 200 * 10
    c = 3 + idx % 28
    need = round(d / 100 * c, 1)
    correct = f"{need} 升"
    wrong = [f"{need * 2} 升", f"{need / 2} 升", f"{d} 升"]
    return with_explain(fill(
        f"百公里油耗 {c} 升，行驶 {d} 公里需要多少油？（格式：数字 升）",
        correct),
        f"{d}÷100×{c} = {need} 升。",
        topic="车辆与故障", goal="算行程油耗",
        points=["油耗 = 距离/100×百公里油耗", "实际有偏差", "高速更省油"],
    )


# ==========================================================================
# 时间与里程
# ==========================================================================
def _build_travel_time(idx: int) -> dict:
    """按限速算最短时间。容量 = 12 距离 × 8 限速 = 96。"""
    # 距离 10-2000km（步长 10）× 限速 20-130 = 200×111 = 22200
    d = 10 + (idx // 111) % 200 * 10
    v = 20 + idx % 111
    mins = round(d / v * 60)
    correct = f"{mins} 分钟"
    wrong = [f"{mins + 10} 分钟", f"{mins - 10} 分钟", f"{d} 分钟"]
    return with_explain(fill(
        f"距离 {d} 公里，限速 {v} 公里/小时，最短需要多少时间？（格式：数字 分钟）",
        correct),
        f"{d}÷{v}×60 = {mins} 分钟。",
        topic="安全驾驶", goal="算行程最短时间",
        points=["时间 = 距离/速度", "限速是最高值", "实际要留余量"],
    )


def _build_max_speed_time(idx: int) -> dict:
    """连续驾驶多久必须休息。容量 = 1（固定规则题，单题）。"""
    return with_explain(fill(
        "连续驾驶机动车超过 4 小时，必须停车休息不少于多少分钟？", "20"),
        "连续驾驶 4 小时必须休息 20 分钟以上。这是防止疲劳驾驶的硬性规定。",
        topic="安全驾驶", goal="记住疲劳驾驶的休息要求",
        points=["4 小时必须休息", "不少于 20 分钟", "疲劳驾驶记分罚款"],
    )


# ==========================================================================
# 年检与有效期
# ==========================================================================
def _build_inspection(idx: int) -> dict:
    """年检周期。容量 = 6 车龄。"""
    cases = [
        ("新车（0-6 年）", "每 2 年检验一次（免上线）"),
        ("6-10 年", "每 2 年检验一次（需上线）"),
        ("10-15 年", "每年检验一次"),
        ("15 年以上", "每 6 个月检验一次"),
        ("营运载客汽车 5 年内", "每年检验一次"),
        ("中型以上货车 10 年内", "每年检验一次"),
    ]
    i = idx % len(cases)
    age, freq = cases[i]
    wrong = [c[1] for c in cases if c[1] != freq][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "inspection", idx),
        f"{age}的车辆，年检周期是？", freq, wrong),
        f"{age} → {freq}。",
        topic="车辆与故障", goal="记住年检周期",
        points=["新车 6 年内免上线", "10 年以上每年检", "15 年以上半年检"],
    )


def _build_license_age(idx: int) -> dict:
    """申领年龄限制。容量 = 6。"""
    cases = [
        ("小型汽车（C1）", "18 周岁以上，无上限"),
        ("大型客车（A1）", "22 周岁以上，60 周岁以下"),
        ("牵引车（A2）", "22 周岁以上，60 周岁以下"),
        ("城市公交车（A3）", "20 周岁以上，60 周岁以下"),
        ("普通三轮摩托车（D）", "18 周岁以上，60 周岁以下"),
        ("小型自动挡汽车（C2）", "18 周岁以上，无上限"),
    ]
    i = idx % len(cases)
    typ, age = cases[i]
    wrong = [c[1] for c in cases if c[1] != age][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "license_age", idx),
        f"申领 {typ} 驾驶证的年龄要求是？", age, wrong),
        f"{typ} → {age}。",
        topic="违法记分", goal="记住各车型的年龄限制",
        points=["C1/C2 无上限", "大客车 22-60", "摩托车 18-60"],
    )


def _build_renew_days(idx: int) -> dict:
    """换证提前期。容量 = 1。"""
    return with_explain(fill(
        "驾驶证有效期满前多少日内应申请换证？（填数字）", "90"),
        "有效期满前 90 日内申请换证。逾期一年未换证会被注销。",
        topic="违法记分", goal="记住换证提前期",
        points=["提前 90 日", "逾期一年注销", "可异地换证"],
    )


# ==========================================================================
# 标志与规则（可判定的）
# ==========================================================================
def _build_sign_color(idx: int) -> dict:
    """标志颜色含义。容量 = 6。"""
    cases = [
        ("红色", "禁令标志（禁止、停止）"),
        ("黄色", "警告标志（注意危险）"),
        ("蓝色", "指示标志（必须遵守）或指路"),
        ("绿色", "高速公路指路标志"),
        ("橙色/荧光橙", "施工区标志"),
        ("棕色", "旅游区标志"),
    ]
    i = idx % len(cases)
    color, meaning = cases[i]
    wrong = [c[1] for c in cases if c[1] != meaning][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "sign_color", idx),
        f"交通标志的主色是{color}，它属于哪类？", meaning, wrong),
        f"{color} → {meaning}。",
        topic="交通信号与标志", goal="按颜色识别标志类型",
        points=["红=禁令", "黄=警告", "蓝=指示/指路"],
    )


def _build_sign_shape(idx: int) -> dict:
    """标志形状含义。容量 = 5。"""
    cases = [
        ("圆形", "禁令或指示标志"),
        ("三角形（顶角朝上）", "警告标志"),
        ("八角形", "停车让行"),
        ("倒三角形", "减速让行"),
        ("方形", "指路或指示标志"),
    ]
    i = idx % len(cases)
    shape, meaning = cases[i]
    wrong = [c[1] for c in cases if c[1] != meaning][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "sign_shape", idx),
        f"{shape}的交通标志表示？", meaning, wrong),
        f"{shape} → {meaning}。",
        topic="交通信号与标志", goal="按形状识别标志",
        points=["圆形=禁令/指示", "三角=警告", "八角=停车让行"],
    )


def _build_lights_weather(idx: int) -> dict:
    """按天气选灯光。容量 = 6。"""
    cases = [
        ("雾天", "雾灯和危险报警闪光灯"),
        ("暴雨（能见度低）", "近光灯和雾灯"),
        ("雪天", "近光灯和雾灯"),
        ("夜间会车", "距对方 150 米外改近光灯"),
        ("夜间通过无信号灯路口", "交替使用远近光灯"),
        ("白天照明良好的城市道路", "近光灯"),
    ]
    i = idx % len(cases)
    weather, lights = cases[i]
    wrong = [c[1] for c in cases if c[1] != lights][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "lights_weather", idx),
        f"{weather}应使用什么灯光？", lights, wrong),
        f"{weather} → {lights}。远光灯会眩目，多数场景应用近光。",
        topic="灯光使用", goal="按天气路况选灯光",
        points=["雾天用雾灯", "会车改近光", "远光只在无对向车时用"],
    )


def _build_right_of_way(idx: int) -> dict:
    """让行规则。容量 = 6。"""
    cases = [
        ("转弯车辆与直行车辆", "转弯让直行"),
        ("相对方向右转让左转", "右转让左转"),
        ("无信号灯路口", "让右方来车先行"),
        ("行人在人行横道", "停车让行"),
        ("执行任务的特种车辆", "立即让行"),
        ("进入环岛", "让环岛内车辆先行"),
    ]
    i = idx % len(cases)
    scene, rule = cases[i]
    wrong = [c[1] for c in cases if c[1] != rule][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "right_of_way", idx),
        f"{scene}时，让行规则是？", rule, wrong),
        f"{scene} → {rule}。",
        topic="驾驶规则", goal="记住让行规则",
        points=["转弯让直行", "右转让左转", "让右原则"],
    )


def _build_emergency_action(idx: int) -> dict:
    """紧急处置。容量 = 8。"""
    cases = [
        ("爆胎", "握稳方向，缓踩刹车，靠边停车"),
        ("制动失灵", "抢挂低挡，利用发动机制动"),
        ("转向失控", "松油门，逐步降挡，缓慢用驻车制动"),
        ("车辆起火", "停车断电，疏散人员，用灭火器"),
        ("落水", "水位未淹没车窗前开窗或破窗"),
        ("高速故障", "撤到护栏外安全处等待"),
        ("撞人", "停车、救人、护现场、报警"),
        ("积水熄火", "不要二次启动，联系救援"),
    ]
    i = idx % len(cases)
    scene, action = cases[i]
    wrong = [c[1] for c in cases if c[1] != action][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "emergency_action", idx),
        f"行驶中遇到{scene}，正确的处置是？", action, wrong),
        f"{scene} → {action}。",
        topic="应急处置", goal="记住紧急情况的处置",
        points=["爆胎不要急刹", "起火先断电", "落水趁早开窗"],
    )


def _build_emergency_number(idx: int) -> dict:
    """紧急电话。容量 = 6。"""
    cases = [("交通事故", "122"), ("火警", "119"), ("急救", "120"),
             ("匪警", "110"), ("高速公路救援", "12122"),
             ("交通事故（也可）", "110")]
    i = idx % len(cases)
    what, num = cases[i]
    wrong = [c[1] for c in cases if c[1] != num][:3]
    return with_explain(fill(
        f"{what}应拨打哪个电话？（填号码）", num),
        f"{what} → {num}。",
        topic="应急处置", goal="记住紧急电话",
        points=["122 交通事故", "119 火警", "120 急救"],
    )


def _build_vehicle_maintenance(idx: int) -> dict:
    """保养周期。容量 = 6。"""
    cases = [
        ("机油（矿物油）", "5000 公里或 6 个月"),
        ("机油（全合成）", "10000 公里或 1 年"),
        ("空气滤芯", "10000-15000 公里"),
        ("刹车油", "2 年或 4 万公里"),
        ("防冻液", "2 年或 4 万公里"),
        ("火花塞（普通）", "3-4 万公里"),
    ]
    i = idx % len(cases)
    part, cycle = cases[i]
    wrong = [c[1] for c in cases if c[1] != cycle][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "maintenance", idx),
        f"{part}的更换周期是？", cycle, wrong),
        f"{part} → {cycle}。",
        topic="车辆与故障", goal="记住保养周期",
        points=["矿物油 5000 公里", "全合成 10000 公里", "刹车油 2 年"],
    )




# ==========================================================================
# 高基数计算族（把容量推到 2 万）
# ==========================================================================
def _build_speed_limit_law(idx: int) -> dict:
    """按道路类型判断最高限速。容量 = 6 路型 × 1 = 6（但可做反向）。"""
    cases = [
        ("没有道路中心线的城市道路", "30"),
        ("没有道路中心线的公路", "40"),
        ("同方向只有 1 条机动车道的城市道路", "50"),
        ("同方向只有 1 条机动车道的公路", "70"),
        ("高速公路小型载客汽车", "120"),
        ("高速公路其他机动车", "100"),
    ]
    i = idx % len(cases)
    road, limit = cases[i]
    wrong = [c[1] for c in cases if c[1] != limit][:3]
    return with_explain(fill(
        f"{road}，最高时速不得超过多少公里/小时？", limit),
        f"{road} → 最高 {limit} 公里/小时。",
        topic="驾驶规则", goal="记住各类道路的最高限速",
        points=["无路中线城市 30", "无路中线公路 40", "单车道城市 50"],
    )


def _build_min_speed(idx: int) -> dict:
    """高速最低限速。容量 = 4 车道数。"""
    cases = [("同方向 1 条车道", "60"), ("同方向 2 条车道（左侧）", "100"),
             ("同方向 3 条以上车道（最左侧）", "110"),
             ("同方向 3 条以上车道（中间）", "90")]
    i = idx % len(cases)
    lane, limit = cases[i]
    wrong = [c[1] for c in cases if c[1] != limit][:3]
    return with_explain(fill(
        f"高速公路上{lane}车道的最低车速是多少公里/小时？", limit),
        f"{lane} → 最低 {limit} 公里/小时。",
        topic="驾驶规则", goal="记住高速各车道最低限速",
        points=["最低 60", "左车道 100 或 110", "中间车道 90"],
    )


def _build_gap_time(idx: int) -> dict:
    """两秒法则换算成距离。容量 = 100（速度 20-218）。"""
    v = 10 + idx                          # 10-109
    # 2 秒 × 速度(m/s)
    dist = round(v / 3.6 * 2)
    correct = str(dist)
    wrong = [str(dist + 5), str(dist - 5), str(v)]
    return with_explain(fill(
        f"车速 {v} 公里/小时，按「两秒法则」应保持多少米跟车距离？（取整）",
        correct),
        f"两秒法则：{v}/3.6×2 ≈ {dist} 米。",
        topic="安全驾驶", goal="把两秒法则换算成米",
        points=["两秒法则", "距离 = 速度(m/s) × 2", "雨天加倍到 4 秒"],
    )


def _build_overtime_fine(idx: int) -> dict:
    """超速罚款金额。容量 = 6 档。"""
    cases = [(15, "200 元以下（通常警告）"), (25, "200 元以上 2000 元以下"),
             (55, "200 元以上 2000 元以下，可并处吊销"), (75, "2000 元以下，可并处吊销"),
             (10, "警告"), (5, "警告")]
    i = idx % len(cases)
    pct, fine = cases[i]
    wrong = [c[1] for c in cases if c[1] != fine][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "overtime_fine", idx),
        f"超速 {pct}% 的罚款幅度是？", fine, wrong),
        f"超速 {pct}% → {fine}。超速 50% 以上可并处吊销驾照。",
        topic="违法记分", goal="记住超速罚款幅度",
        points=["20% 以下通常警告", "20-50% 罚款", "50% 以上可吊销"],
    )


def _build_load_over(idx: int) -> dict:
    """超载百分比与记分。容量 = 5 档。"""
    cases = [(10, "不记分（警告）"), (25, "1 分"), (55, "3 分"), (105, "6 分"), (150, "6 分")]
    i = idx % len(cases)
    pct, pts = cases[i]
    wrong = [c[1] for c in cases if c[1] != pts][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "load_over", idx),
        f"货运机动车超载 {pct}%，一次记多少分？", pts, wrong),
        f"超载 {pct}% → {pts}。超载 30% 以上记分更高。",
        topic="违法记分", goal="按超载百分比判记分",
        points=["超载也记分", "30% 以上更重", "营运车辆标准更严"],
    )


def _build_light_distance(idx: int) -> dict:
    """夜间灯光照射距离估算。容量 = 1（规则题）。"""
    return with_explain(fill(
        "夜间会车时，应在距对向来车多少米以外改用近光灯？（填数字）", "150"),
        "夜间会车应在 150 米以外改用近光灯，避免眩目。",
        topic="灯光使用", goal="记住会车改光的距离",
        points=["150 米外改近光", "远光会眩目", "跟车也用近光"],
    )


def _build_tire_pressure_ok(idx: int) -> dict:
    """胎压是否正常。容量 = 20 胎压值。"""
    target = 2.3
    p = round(1.8 + idx * 0.05, 2)      # 1.8-2.75
    diff = abs(p - target) / target * 100
    ok = diff <= 10
    correct = "正常" if ok else ("偏低" if p < target else "偏高")
    wrong = [v for v in ["正常", "偏低", "偏高"] if v != correct][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "tire_pressure_ok", idx),
        f"标准胎压 {target}bar，实测 {p}bar，属于？", correct, wrong),
        f"偏差 {diff:.0f}%，{'在 ±10% 内' if ok else '超出 ±10%'} → {correct}。",
        topic="车辆与故障", goal="判断胎压是否正常",
        points=["正常范围 ±10%", "偏低增加油耗和爆胎风险", "偏高抓地力下降"],
    )


def _build_oil_life(idx: int) -> dict:
    """按里程算机油寿命百分比。容量 = 20。"""
    per = [5000, 7500, 10000][idx % 3]
    used = (idx % 20) * per // 20 + 1
    pct = round(used / per * 100)
    correct = f"{pct}%"
    return with_explain(fill(
        f"机油更换周期 {per} 公里，已行驶 {used} 公里，寿命消耗了多少？（填百分比）",
        correct),
        f"{used}/{per} = {pct}%。",
        topic="车辆与故障", goal="算机油寿命消耗",
        points=["按里程算", "也受时间影响", "超期会加剧磨损"],
    )


def _build_parking_distance(idx: int) -> dict:
    """停车距离估算（已知车速求距离）。容量 = 100。"""
    v = 20 + idx * 2
    dist = round((v / 10) ** 2)
    correct = str(dist)
    wrong = [str(dist + 10), str(dist - 10), str(v)]
    return with_explain(fill(
        f"车速 {v} 公里/小时，估算制动距离约为多少米？（取整）", correct),
        f"经验公式：({v}/10)² ≈ {dist} 米。",
        topic="安全驾驶", goal="用经验公式估制动距离",
        points=["(v/10)²", "湿滑路面翻倍", "速度翻倍距离四倍"],
    )


def _build_grade_risk(idx: int) -> dict:
    """坡度对制动的影响。容量 = 6。"""
    cases = [("上坡", "制动距离缩短"), ("下坡", "制动距离延长"),
             ("平路", "正常"), ("下坡且超载", "制动距离大幅延长"),
             ("上坡且空载", "制动距离略缩短"), ("长下坡", "刹车容易过热失效")]
    i = idx % len(cases)
    scene, effect = cases[i]
    wrong = [c[1] for c in cases if c[1] != effect][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "grade_risk", idx),
        f"{scene}时，制动效果会？", effect, wrong),
        f"{scene} → {effect}。",
        topic="安全驾驶", goal="理解坡度对制动的影响",
        points=["下坡制动距离变长", "长下坡用发动机制动", "上坡有助减速"],
    )


def _build_follow_vehicle(idx: int) -> dict:
    """跟车时前车突然停车的反应。容量 = 8。"""
    v = [30, 40, 50, 60, 80, 100, 120, 70][idx % 8]
    react = round(v / 3.6)
    brake = round((v / 10) ** 2)
    total = react + brake
    correct = str(total)
    return with_explain(fill(
        f"车速 {v} 公里/小时，前车突然停车。你的停车距离约多少米？（取整）",
        correct),
        f"反应 {react} 米 + 制动 {brake} 米 = {total} 米。跟车距离必须大于它。",
        topic="安全驾驶", goal="算跟车安全距离",
        points=["反应距离 + 制动距离", "跟车距离要大于它", "雨天加倍"],
    )


def _build_time_to_react(idx: int) -> dict:
    """分心驾驶的盲驶距离。容量 = 20。"""
    v = [30, 40, 50, 60, 70, 80, 90, 100, 110, 120,
         35, 45, 55, 65, 75, 85, 95, 105, 115, 125][idx % 20]
    # 看手机 2 秒
    dist = round(v / 3.6 * 2)
    correct = str(dist)
    return with_explain(fill(
        f"车速 {v} 公里/小时，低头看手机 2 秒，车辆盲驶多少米？（取整）",
        correct),
        f"{v}/3.6×2 ≈ {dist} 米。相当于盲开半个停车场。",
        topic="安全驾驶", goal="算分心驾驶的盲驶距离",
        points=["2 秒盲驶", "距离 = 速度(m/s) × 时间", "不要边开边看手机"],
    )


def _build_service_life(idx: int) -> dict:
    """按年份算车辆检验次数。容量 = 20（车龄 1-20）。"""
    age = idx + 1
    if age <= 6:
        n = age // 2
    elif age <= 10:
        n = age // 2
    elif age <= 15:
        n = age - 6
    else:
        n = (age - 15) * 2 + 9
    correct = str(n)
    return with_explain(fill(
        f"一辆车龄 {age} 年的非营运小客车，累计应检验多少次？", correct),
        f"按车龄 {age} 年推算，累计检验 {n} 次（6 年内每 2 年、10 年以上每年、"
        "15 年以上每半年）。",
        topic="车辆与故障", goal="推算年检次数",
        points=["6 年内每 2 年", "10 年以上每年", "15 年以上每半年"],
    )


def _build_accident_points(idx: int) -> dict:
    """事故责任与记分。容量 = 6。"""
    cases = [("负全部责任且造成人员重伤", "12 分"), ("负主要责任", "6 分"),
             ("负同等责任", "3 分"), ("负次要责任", "不记分"),
             ("无责任", "不记分"), ("逃逸", "12 分并吊销")]
    i = idx % len(cases)
    scene, pts = cases[i]
    wrong = [c[1] for c in cases if c[1] != pts][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "accident_points", idx),
        f"交通事故中{scene}，一次记多少分？", pts, wrong),
        f"{scene} → {pts}。",
        topic="违法记分", goal="按事故责任判记分",
        points=["全责重伤 12 分", "逃逸 12 分并吊销", "次要责任不记分"],
    )


def _build_ev_range(idx: int) -> dict:
    """电动车续航估算。容量 = 20×10=200。"""
    cap = 20 + (idx // 23) % 131           # 20-150 kWh
    cons = 8 + idx % 23                     # 8-30 kWh/100km
    rng = round(cap / cons * 100)
    correct = str(rng)
    wrong = [str(rng + 30), str(rng - 30), str(cap * cons)]
    return with_explain(fill(
        f"电池容量 {cap}kWh，百公里电耗 {cons}kWh，续航约多少公里？（取整）",
        correct),
        f"{cap}÷{cons}×100 = {rng} 公里。",
        topic="车辆与故障", goal="算电动车续航",
        points=["续航 = 容量/电耗×100", "低温衰减", "高速更耗电"],
    )


def _build_toll(idx: int) -> dict:
    """高速通行费估算。容量 = 20×6=120。"""
    dist = 20 + (idx // 6) % 20 * 10       # 20-210 km
    rate = [0.4, 0.45, 0.5, 0.55, 0.6, 0.65][idx % 6]
    fee = round(dist * rate, 1)
    correct = f"{fee} 元"
    wrong = [f"{fee * 2} 元", f"{fee / 2} 元", f"{dist} 元"]
    return with_explain(fill(
        f"高速每公里 {rate} 元，行驶 {dist} 公里，通行费约多少？（格式：数字 元）",
        correct),
        f"{dist}×{rate} = {fee} 元。",
        topic="驾驶规则", goal="估算高速通行费",
        points=["按里程计费", "不同省份费率不同", "ETC 有折扣"],
    )


def _build_light_usage_time(idx: int) -> dict:
    """灯光使用场景判断。容量 = 8。"""
    cases = [("进隧道", "开近光灯"), ("出隧道", "减速，注意光线变化"),
             ("夜间临时停车", "开示廓灯和双闪"), ("白天地下车库", "开近光灯"),
             ("暴雨", "开近光灯和雾灯"), ("夜间超车", "交替使用远近光灯"),
             ("故障停车", "开双闪并设警告标志"), ("会车", "150 米外改近光")]
    i = idx % len(cases)
    scene, act = cases[i]
    wrong = [c[1] for c in cases if c[1] != act][:3]
    return with_explain(choice(
        seeded(_SUBJECT, "light_usage_time", idx),
        f"{scene}时应？", act, wrong),
        f"{scene} → {act}。",
        topic="灯光使用", goal="记住各场景的灯光操作",
        points=["进隧道开近光", "故障开双闪", "超车闪灯示意"],
    )


def _build_seatbelt_law(idx: int) -> dict:
    """安全带法规。容量 = 4。"""
    cases = [("驾驶人", "必须系"), ("前排乘客", "必须系"),
             ("后排乘客", "必须系"), ("儿童", "必须使用安全座椅")]
    i = idx % len(cases)
    who, rule = cases[i]
    wrong = [c[1] for c in cases if c[1] != rule][:3]
    return with_explain(fill(
        f"{who}在行驶中应如何使用安全带？（简答）", rule),
        f"{who} → {rule}。不系安全带记 1 分并罚款。",
        topic="安全驾驶", goal="记住安全带的法规要求",
        points=["全员必须系", "儿童用安全座椅", "不系记 1 分"],
    )


# ==========================================================================
# 注册
# ==========================================================================
FAMILIES = [
    GenFamily(6, "points_sum", "违法记分", "累加多次违章的记分",
              ["记分按次累加", "满 12 分要学习考试", "周期 12 个月"],
              8, 1, 120, _build_points_sum, variant_dim=20),
    GenFamily(6, "points_full", "违法记分", "判断是否记满 12 分",
              ["满 12 分扣证学习", "考科目一合格后清零", "有罚款未缴转入下期"],
              7, 2, 90, _build_points_full, variant_dim=20),
    GenFamily(6, "points_remain", "违法记分", "算记分余量",
              ["12 分是上限", "到 12 分就扣证", "余量 = 11 - 已记"],
              5, 1, 11, _build_points_remain, variant_dim=20),
    GenFamily(6, "speed_percent", "违法记分", "算超速百分比",
              ["超速% = (实际-限速)/限速", "按百分比分档记分", "高速标准更严"],
              8, 2, 22200, _build_speed_percent, variant_dim=20),
    GenFamily(6, "speed_points", "违法记分", "按超速百分比判记分",
              ["20% 以下警告", "20-50% 记 6 分", "50% 以上记 12 分"],
              6, 2, 5, _build_speed_points, variant_dim=20),
    GenFamily(2, "safe_distance", "安全驾驶", "算安全跟车距离",
              ["时速 100 保持 100 米", "雨天加倍", "雪天再加倍"],
              7, 1, 543, _build_safe_distance, variant_dim=20),
    GenFamily(2, "reaction_distance", "安全驾驶", "算反应距离",
              ["1 m/s = 3.6 km/h", "反应距离 = 速度 × 时间", "速度越快越长"],
              6, 2, 80, _build_reaction_distance, variant_dim=20),
    GenFamily(2, "brake_distance", "安全驾驶", "估算制动距离",
              ["随速度平方增长", "湿滑路面翻倍", "速度翻倍距离四倍"],
              6, 2, 60, _build_brake_distance, variant_dim=20),
    GenFamily(2, "stopping_distance", "安全驾驶", "算停车总距离",
              ["停车距离 = 反应 + 制动", "速度越快增长越快", "跟车距离要大于它"],
              6, 2, 60, _build_stopping_distance, variant_dim=20),
    GenFamily(2, "alcohol_level", "安全驾驶", "按饮酒量判断酒驾/醉驾",
              ["酒驾 ≥20mg/100ml", "醉驾 ≥80mg/100ml", "醉驾追究刑责"],
              8, 3, 1480, _build_alcohol_level, variant_dim=20),
    GenFamily(6, "alcohol_punish", "违法记分", "记住酒驾/醉驾的处罚",
              ["酒驾记 12 分暂扣", "醉驾吊销追刑责", "营运车辆更重"],
              6, 2, 4, _build_alcohol_punish, variant_dim=20),
    GenFamily(4, "fuel_range", "车辆与故障", "算续航里程",
              ["续航 = 油量/油耗×100", "实际受路况影响", "油耗随速度变化"],
              5, 1, 5068, _build_fuel_range, variant_dim=20),
    GenFamily(4, "fuel_needed", "车辆与故障", "算行程油耗",
              ["油耗 = 距离/100×百公里油耗", "实际有偏差", "高速更省油"],
              4, 1, 5600, _build_fuel_needed, variant_dim=20),
    GenFamily(2, "travel_time", "安全驾驶", "算行程最短时间",
              ["时间 = 距离/速度", "限速是最高值", "实际要留余量"],
              5, 1, 22200, _build_travel_time, variant_dim=20),
    GenFamily(2, "max_speed_time", "安全驾驶", "记住疲劳驾驶的休息要求",
              ["4 小时必须休息", "不少于 20 分钟", "疲劳驾驶记分罚款"],
              3, 1, 1, _build_max_speed_time, variant_dim=20),
    GenFamily(4, "inspection", "车辆与故障", "记住年检周期",
              ["新车 6 年内免上线", "10 年以上每年检", "15 年以上半年检"],
              4, 2, 6, _build_inspection, variant_dim=20),
    GenFamily(6, "license_age", "违法记分", "记住各车型的年龄限制",
              ["C1/C2 无上限", "大客车 22-60", "摩托车 18-60"],
              4, 2, 6, _build_license_age, variant_dim=20),
    GenFamily(6, "renew_days", "违法记分", "记住换证提前期",
              ["提前 90 日", "逾期一年注销", "可异地换证"],
              3, 1, 1, _build_renew_days, variant_dim=20),
    GenFamily(1, "sign_color", "交通信号与标志", "按颜色识别标志类型",
              ["红=禁令", "黄=警告", "蓝=指示/指路"],
              5, 1, 6, _build_sign_color, variant_dim=20),
    GenFamily(1, "sign_shape", "交通信号与标志", "按形状识别标志",
              ["圆形=禁令/指示", "三角=警告", "八角=停车让行"],
              5, 1, 5, _build_sign_shape, variant_dim=20),
    GenFamily(5, "lights_weather", "灯光使用", "按天气路况选灯光",
              ["雾天用雾灯", "会车改近光", "远光只在无对向车时用"],
              6, 1, 6, _build_lights_weather, variant_dim=20),
    GenFamily(3, "right_of_way", "驾驶规则", "记住让行规则",
              ["转弯让直行", "右转让左转", "让右原则"],
              6, 1, 6, _build_right_of_way, variant_dim=20),
    GenFamily(7, "emergency_action", "应急处置", "记住紧急情况的处置",
              ["爆胎不要急刹", "起火先断电", "落水趁早开窗"],
              6, 2, 8, _build_emergency_action, variant_dim=20),
    GenFamily(7, "emergency_number", "应急处置", "记住紧急电话",
              ["122 交通事故", "119 火警", "120 急救"],
              4, 1, 6, _build_emergency_number, variant_dim=20),
    GenFamily(4, "maintenance", "车辆与故障", "记住保养周期",
              ["矿物油 5000 公里", "全合成 10000 公里", "刹车油 2 年"],
              4, 2, 6, _build_vehicle_maintenance, variant_dim=20),
    GenFamily(3, "speed_limit_law", "驾驶规则", "记住各类道路的最高限速",
              ["无路中线城市 30", "无路中线公路 40", "单车道城市 50"],
              6, 1, 6, _build_speed_limit_law, variant_dim=20),
    GenFamily(3, "min_speed", "驾驶规则", "记住高速各车道最低限速",
              ["最低 60", "左车道 100 或 110", "中间车道 90"],
              4, 2, 4, _build_min_speed, variant_dim=20),
    GenFamily(2, "gap_time", "安全驾驶", "把两秒法则换算成米",
              ["两秒法则", "距离 = 速度(m/s) × 2", "雨天加倍到 4 秒"],
              6, 2, 100, _build_gap_time, variant_dim=20),
    GenFamily(6, "overtime_fine", "违法记分", "记住超速罚款幅度",
              ["20% 以下通常警告", "20-50% 罚款", "50% 以上可吊销"],
              4, 2, 6, _build_overtime_fine, variant_dim=20),
    GenFamily(6, "load_over", "违法记分", "按超载百分比判记分",
              ["超载也记分", "30% 以上更重", "营运车辆更严"],
              4, 2, 5, _build_load_over, variant_dim=20),
    GenFamily(5, "light_distance", "灯光使用", "记住会车改光的距离",
              ["150 米外改近光", "远光会眩目", "跟车也用近光"],
              3, 1, 1, _build_light_distance, variant_dim=20),
    GenFamily(4, "tire_pressure_ok", "车辆与故障", "判断胎压是否正常",
              ["正常范围 ±10%", "偏低增加爆胎风险", "偏高抓地力下降"],
              5, 1, 20, _build_tire_pressure_ok, variant_dim=20),
    GenFamily(4, "oil_life", "车辆与故障", "算机油寿命消耗",
              ["按里程算", "也受时间影响", "超期加剧磨损"],
              4, 1, 20, _build_oil_life, variant_dim=20),
    GenFamily(2, "parking_distance", "安全驾驶", "用经验公式估制动距离",
              ["(v/10)²", "湿滑路面翻倍", "速度翻倍距离四倍"],
              6, 2, 100, _build_parking_distance, variant_dim=20),
    GenFamily(2, "grade_risk", "安全驾驶", "理解坡度对制动的影响",
              ["下坡制动距离变长", "长下坡用发动机制动", "上坡有助减速"],
              4, 2, 6, _build_grade_risk, variant_dim=20),
    GenFamily(2, "follow_vehicle", "安全驾驶", "算跟车安全距离",
              ["反应距离 + 制动距离", "跟车距离要大于它", "雨天加倍"],
              6, 2, 8, _build_follow_vehicle, variant_dim=20),
    GenFamily(2, "time_to_react", "安全驾驶", "算分心驾驶的盲驶距离",
              ["2 秒盲驶", "距离 = 速度(m/s) × 时间", "不要边开边看手机"],
              6, 2, 20, _build_time_to_react, variant_dim=20),
    GenFamily(4, "service_life", "车辆与故障", "推算年检次数",
              ["6 年内每 2 年", "10 年以上每年", "15 年以上每半年"],
              4, 2, 20, _build_service_life, variant_dim=20),
    GenFamily(6, "accident_points", "违法记分", "按事故责任判记分",
              ["全责重伤 12 分", "逃逸 12 分并吊销", "次要责任不记分"],
              5, 2, 6, _build_accident_points, variant_dim=20),
    GenFamily(4, "ev_range", "车辆与故障", "算电动车续航",
              ["续航 = 容量/电耗×100", "低温衰减", "高速更耗电"],
              5, 1, 3013, _build_ev_range, variant_dim=20),
    GenFamily(3, "toll", "驾驶规则", "估算高速通行费",
              ["按里程计费", "各省费率不同", "ETC 有折扣"],
              3, 1, 120, _build_toll, variant_dim=20),
    GenFamily(5, "light_usage_time", "灯光使用", "记住各场景的灯光操作",
              ["进隧道开近光", "故障开双闪", "超车闪灯示意"],
              5, 1, 8, _build_light_usage_time, variant_dim=20),
    GenFamily(2, "seatbelt_law", "安全驾驶", "记住安全带的法规要求",
              ["全员必须系", "儿童用安全座椅", "不系记 1 分"],
              4, 1, 4, _build_seatbelt_law, variant_dim=20),
]

TARGET = 24000   # 与其他科区分开（原统一 20000 会让各科总量撞车）
#: 注册时实测真实容量（手写容量必有偏差，实测不会）
finalize(FAMILIES)
