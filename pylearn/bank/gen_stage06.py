"""L6 面向对象：class、__init__、继承、多态、魔术方法、dataclass。"""

from __future__ import annotations

import random

from pylearn.bank.core import Family, cf, ch, dbg, fb

NAMES = ["小明", "小红", "阿强", "小白", "老李", "小美"]
ANIMALS = ["猫", "狗", "鸟", "鱼"]


def _class_init(rng: random.Random) -> dict:
    name = rng.choice(NAMES)
    age = rng.randint(18, 50)
    return cf(
        prompt=f"补全 Dog 类，让 dog.name 是「{name}」，输出它。",
        skeleton=f"class Dog:\n    def __init__(self, name):\n        self.___ = name\n\ndog = Dog('{name}')\nprint(dog.name)",
        answer="name",
        hints=["实例属性挂在 self 上", "self.name = name 把参数存进实例"],
        explain=f"__init__ 里 self.name = name 把参数存成实例属性，之后 dog.name 就能读到 {name}。",
    )


def _self_meaning(rng: random.Random) -> dict:
    return ch(
        prompt="类方法里的 self 指什么？",
        correct="调用这个方法的实例对象",
        distractors=["类本身", "当前模块", "固定为 None"],
        rng=rng,
        explain="self 是实例的引用。调用 dog.bark() 时，Python 自动把 dog 作为 self 传进去。",
    )


def _class_method_vs_static(rng: random.Random) -> dict:
    return ch(
        prompt="要定义一个不依赖实例、但逻辑上属于这个类的方法，应该用？",
        correct="@staticmethod",
        distractors=["@classmethod", "@property", "直接写普通方法"],
        rng=rng,
        explain="staticmethod 不接收 self，也不接收 cls，逻辑上归类但不需要实例。classmethod 第一个参数是类本身。",
    )


def _inheritance_super(rng: random.Random) -> dict:
    return cf(
        prompt="让子类构造时先调用父类的 __init__。补全 super 调用。",
        skeleton=(
            "class Animal:\n    def __init__(self, name):\n        self.name = name\n\n"
            "class Dog(Animal):\n    def __init__(self, name, breed):\n"
            "        ___\n        self.breed = breed\n\nd = Dog('旺财', '柯基')\nprint(d.name, d.breed)"
        ),
        answer="super().__init__(name)",
        hints=["super() 返回父类对象", "调用父类方法用 super().方法名()"],
        explain="super().__init__(name) 让父类完成它那部分初始化，避免重复写。",
    )


def _polymorphism(rng: random.Random) -> dict:
    return ch(
        prompt="不同子类重写了同一个方法，用统一接口调用时会怎样？",
        correct="实际调用的是对象所属类的那个版本",
        distractors=["会调用父类的版本", "会报错，必须类型一致", "只会调用最后定义的那个"],
        rng=rng,
        explain="Python 在运行时按对象真实类型查找方法，这叫多态。",
    )


def _dunder_str(rng: random.Random) -> dict:
    name = rng.choice(NAMES)
    return cf(
        prompt="补全 __str__，让 print 输出「名字-年龄」这种格式。",
        skeleton=(
            "class Person:\n    def __init__(self, name, age):\n"
            "        self.name = name\n        self.age = age\n"
            "    def __str__(self):\n        ___\n\nprint(Person('小明', 20))"
        ),
        answer='return f"{self.name}-{self.age}"',
        hints=["__str__ 必须返回字符串", "用 f-string 拼一下"],
        explain="print() 会调用对象的 __str__。不定义的话输出 <__main__.Person object at 0x...>。",
    )


def _dunder_repr(rng: random.Random) -> dict:
    return ch(
        prompt="交互模式里直接敲变量名显示的内容，来自哪个方法？",
        correct="__repr__",
        distractors=["__str__", "__init__", "__call__"],
        rng=rng,
        explain="__repr__ 是给开发者看的明确表示，__str__ 是给用户看的。没定义 __str__ 时会退回到 __repr__。",
    )


def _dunder_len(rng: random.Random) -> dict:
    items = rng.sample(NAMES, rng.randint(2, 5))
    return cf(
        prompt="给容器类加上 __len__，让 len(team) 能正常工作。补全返回语句。",
        skeleton=(
            "class Team:\n    def __init__(self, members):\n        self.members = members\n"
            "    def __len__(self):\n        ___\n\n"
            f"team = Team({items})\nprint(len(team))"
        ),
        answer="return len(self.members)",
        hints=["__len__ 必须返回整数", "数一下内部列表的长度"],
        explain="实现了 __len__ 后，len(实例) 才能工作，否则报 TypeError。",
    )


def _property_decorator(rng: random.Random) -> dict:
    return cf(
        prompt="把 area 变成只读属性，用 c.area 访问。补全装饰器。",
        skeleton=(
            "class Circle:\n    def __init__(self, r):\n        self.r = r\n"
            "    @___ \n    def area(self):\n        return 3.14 * self.r ** 2\n\nprint(Circle(10).area)"
        ),
        answer="property",
        hints=["@property 让方法能像属性一样访问", "访问时不用加括号"],
        explain="@property 把方法变成只读属性。访问 c.area 时自动调用方法并返回结果。",
    )


def _dataclass_fields(rng: random.Random) -> dict:
    return cf(
        prompt="用 dataclass 简化类定义，自动生成 __init__ 和 __repr__。补全装饰器。",
        skeleton=(
            "from dataclasses import dataclass\n\n@___\nclass Point:\n    x: int\n    y: int\n\nprint(Point(1, 2))"
        ),
        answer="dataclass",
        hints=["dataclass 是装饰器，不是基类", "只需声明带类型标注的字段"],
        explain="@dataclass 自动为带类型标注的字段生成 __init__、__repr__、__eq__。",
    )


def _dataclass_default(rng: random.Random) -> dict:
    return ch(
        prompt="dataclass 里要声明一个列表类型的字段并给默认值，正确写法是？",
        correct="tags: list = field(default_factory=list)",
        distractors=["tags: list = []", "tags: list = list", "tags: list = field(default=[])"],
        rng=rng,
        explain="dataclass 里可变默认值必须用 field(default_factory=...)，否则所有实例共享同一个对象，或者直接报错。",
    )


def _isinstance_check(rng: random.Random) -> dict:
    return cf(
        prompt="补全类型检查：如果是 Dog 的实例就输出「是 Dog」。",
        skeleton=(
            "class Animal:\n    pass\n\nclass Dog(Animal):\n    pass\n\n"
            "d = Dog()\nif ___\n    print('是 Dog')"
        ),
        answer="isinstance(d, Dog):",
        hints=["isinstance 判断对象是不是某类型（含子类）", "注意别漏了冒号"],
        explain="isinstance(obj, Class) 会考虑继承关系。type(obj) == Class 不会。",
    )


def _method_resolution(rng: random.Random) -> dict:
    return fb(
        prompt="多继承时 Python 按什么顺序查找方法？填英文缩写（3 个字母）",
        answer="MRO",
        hints=["全称 Method Resolution Order", "可以用 类名.__mro__ 查看"],
        explain="Python 用 C3 线性化算法算出 MRO（方法解析顺序），可用 Class.__mro__ 查看。",
    )


def _abstract_base(rng: random.Random) -> dict:
    return cf(
        prompt="定义抽象基类，强制子类实现 area()。补全装饰器和基类。",
        skeleton=(
            "from abc import ABC, abstractmethod\n\nclass Shape(___):\n"
            "    @abstractmethod\n    def area(self):\n        ...\n\n"
            "class Square(Shape):\n    def area(self):\n        return 4\n\nprint(Square().area())"
        ),
        answer="ABC",
        hints=["抽象基类要继承 ABC", "abstractmethod 标记的方法子类必须实现"],
        explain="继承 ABC 并给方法加 @abstractmethod 后，不实现该方法的子类无法实例化。",
    )


def _debug_init_typo(rng: random.Random) -> dict:
    broken = "class Dog:\n    def _init_(self, name):\n        self.name = name\n\nprint(Dog('旺财').name)"
    fixed = "class Dog:\n    def __init__(self, name):\n        self.name = name\n\nprint(Dog('旺财').name)"
    return dbg(
        prompt="下面代码实例化后会报 TypeError，找不到 name。请写出修复后的完整代码。",
        broken=broken,
        fixed=fixed,
        hints=["构造方法名字两侧各两个下划线", "__init__ 不是 _init_"],
        explain="构造方法必须是 __init__（双下划线），写错名字 Python 会当成普通方法，实例化时不会执行。",
    )


def _debug_self_missing(rng: random.Random) -> dict:
    broken = "class Counter:\n    def __init__(self):\n        self.n = 0\n\n    def inc():\n        self.n += 1\n\nc = Counter()\nc.inc()\nprint(c.n)"
    fixed = "class Counter:\n    def __init__(self):\n        self.n = 0\n\n    def inc(self):\n        self.n += 1\n\nc = Counter()\nc.inc()\nprint(c.n)"
    return dbg(
        prompt="下面代码调用 inc() 会报 TypeError（多传了参数）。请写出修复后的完整代码。",
        broken=broken,
        fixed=fixed,
        hints=["实例方法第一个参数必须是 self", "调用 c.inc() 时 Python 会自动把 c 传进去"],
        explain="实例方法的第一个参数必须写 self，否则 c.inc() 传入的 self 无处可去，报多传参数。",
    )


def _staticmethod_in_class(rng: random.Random) -> dict:
    x = rng.randint(2, 12)
    return cf(
        prompt=f"给类加一个静态方法，输出 is_even({x}) 的结果。",
        skeleton=(
            "class Utils:\n    @staticmethod\n    def is_even(n):\n        return ___\n\n"
            f"print(Utils.is_even({x}))"
        ),
        answer="n % 2 == 0",
        hints=["静态方法不用 self", "返回布尔值即可"],
        explain="静态方法不依赖实例状态，可以当作组织在一起的工具函数。",
    )


FAMILIES = [
    Family(6, "class_init", "类与 __init__", 10, 1, _class_init),
    Family(6, "self_meaning", "self 的含义", 6, 1, _self_meaning),
    Family(6, "class_method_vs_static", "classmethod 与 staticmethod", 6, 4, _class_method_vs_static),
    Family(6, "inheritance_super", "继承与 super", 10, 2, _inheritance_super),
    Family(6, "polymorphism", "多态", 5, 3, _polymorphism),
    Family(6, "dunder_str", "__str__ 打印", 8, 3, _dunder_str),
    Family(6, "dunder_repr", "__repr__ 与 __str__", 5, 4, _dunder_repr),
    Family(6, "dunder_len", "__len__ 协议", 6, 3, _dunder_len),
    Family(6, "property_decorator", "@property 只读属性", 8, 3, _property_decorator),
    Family(6, "dataclass_fields", "dataclass 简化定义", 8, 3, _dataclass_fields),
    Family(6, "dataclass_default", "dataclass 可变默认值", 5, 4, _dataclass_default),
    Family(6, "isinstance_check", "isinstance 类型判断", 6, 2, _isinstance_check),
    Family(6, "method_resolution", "MRO 方法解析顺序", 4, 4, _method_resolution),
    Family(6, "abstract_base", "抽象基类", 5, 4, _abstract_base),
    Family(6, "debug_init_typo", "改错：__init__ 写错", 8, 2, _debug_init_typo),
    Family(6, "debug_self_missing", "改错：方法缺 self", 8, 3, _debug_self_missing),
    Family(6, "staticmethod_in_class", "静态方法", 6, 2, _staticmethod_in_class),
]
