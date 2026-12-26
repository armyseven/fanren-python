"""L7 工程化：模块、包、虚拟环境、类型标注、日志、测试、路径处理。"""

from __future__ import annotations

import random

from pylearn.bank.core import Family, cf, ch, dbg, fb

WORDS = ["python", "hello", "world", "learn", "code", "data"]


def _import_alias(rng: random.Random) -> dict:
    # 不能用 numpy：APK 里没装，Android 后端会 ImportError。
    # 用标准库 collections，既能演示 as，又保证两个后端都能跑。
    return cf(
        prompt="补全导入：把 collections 导入并起别名 coll。",
        skeleton="import collections ___ coll\n\nprint(coll.Counter('aab')['a'])",
        answer="as",
        hints=["起别名用 as", "格式：import 模块 as 别名"],
        explain="import collections as coll 让模块有了短名字，之后写 coll.xxx 就行。",
    )


def _from_import(rng: random.Random) -> dict:
    n = rng.randint(2, 20)
    return cf(
        prompt="只导入 sqrt 函数，输出 sqrt(%d) 的结果。补全导入语句。" % n,
        skeleton=f"from math ___ sqrt\n\nprint(sqrt({n}))",
        answer="import",
        hints=["from 模块 import 名字", "这样调用时不用写 math."],
        explain="from math import sqrt 把 sqrt 直接放进当前命名空间，调用时不需要模块前缀。",
    )


def _main_guard(rng: random.Random) -> dict:
    return ch(
        prompt="if __name__ == '__main__': 这段判断的作用是什么？",
        correct="只有在直接运行这个文件时才执行，被 import 时不执行",
        distractors=["提高运行速度", "声明这是一个可执行文件", "强制 Python 从第一行开始执行"],
        rng=rng,
        explain="脚本被 import 时 __name__ 是模块名，直接运行才是 '__main__'。这个判断让模块既能被导入又能当脚本跑。",
    )


def _dunder_name_import(rng: random.Random) -> dict:
    return fb(
        prompt="模块被 import 时，__name__ 的值是模块名还是 '__main__'？（填 '__main__' 或 模块名）",
        answer="模块名",
        hints=["直接运行才是 __main__", "被导入时是模块自己的名字"],
        explain="被 import 时 __name__ 是模块名；直接运行时是 '__main__'。",
    )


def _type_hint(rng: random.Random) -> dict:
    # 原来把答案放在参数位置，但题干说的是「参数是 int，返回 str」——
    # 一眼看去会填到参数上。拆成两个明确的空。
    return cf(
        prompt="给函数加上类型标注：参数 n 是 int，返回值是 str。",
        skeleton=(
            "def describe(n___ ) -> str:\n    return str(n)\n\n"
            "print(describe(3))"
        ),
        answer=": int",
        hints=["参数标注写在参数名后面用冒号", "返回值标注写在括号后面用箭头"],
        explain="参数标注写成 n: int，返回值标注写成 -> str。标注只是提示信息，Python 运行时不做强制检查。",
    )


def _type_hint_return(rng: random.Random) -> dict:
    return cf(
        prompt="给函数加上返回值类型标注，声明它返回 str。",
        skeleton="def describe(n) ___:\n    return str(n)\n\nprint(describe(3))",
        answer="-> str",
        hints=["返回标注写在参数括号后面", "箭头加空格再加类型名"],
        explain="-> str 声明返回类型。它和参数标注一样只是提示，不影响运行。",
    )


def _type_hint_optional(rng: random.Random) -> dict:
    return ch(
        prompt="参数可能为 None，正确的类型标注是？",
        correct="def f(x: int | None = None):",
        distractors=["def f(x: int = None):", "def f(x: None):", "def f(x: optional int):"],
        rng=rng,
        explain="Python 3.10+ 用 X | None 表示可选。type hints 里 None 是 NoneType，不能替代 int。",
    )


def _logging_levels(rng: random.Random) -> dict:
    return ch(
        prompt="要记录「程序正式启动」这类信息，应该用哪个日志级别？",
        correct="logging.info()",
        distractors=["logging.debug()", "logging.error()", "logging.critical()"],
        rng=rng,
        explain="debug 是调试细节，info 是常规运行信息，warning 是可疑但能继续，error 是出错，critical 是严重故障。",
    )


def _logging_config(rng: random.Random) -> dict:
    # 演示代码要真能跑出可判分的输出：basicConfig 不产生 stdout，
    # 所以最后用一条 print 回显格式串，让学员能立刻看到对错。
    return cf(
        prompt="补全日志格式配置，让日志带上时间、级别和消息。",
        skeleton=(
            "import logging\n\n"
            "logging.basicConfig(level=logging.INFO, format=___)\n"
            "fmt = logging.getLogger().handlers[0].formatter._fmt\n"
            "print(fmt)"
        ),
        answer='"%(asctime)s %(levelname)s %(message)s"',
        hints=["format 里用 % 开头的占位符", "常用：asctime / levelname / message"],
        explain="format 字符串里的 %(asctime)s 等占位符由 logging 自动填充。print 回显的是实际生效的格式串。",
    )


def _unittest_assert(rng: random.Random) -> dict:
    # 断言成功不打印任何东西，所以要显式回显，否则 expectedStdout 为空、判分失效。
    return cf(
        prompt="补全单元测试断言：判断结果等于预期，并输出「断言通过」。",
        skeleton=(
            "import unittest\n\nclass TestAdd(unittest.TestCase):\n"
            "    def test_add(self):\n        ___(1 + 1, 2)\n\n"
            "t = TestAdd('test_add')\nt.test_add()\nprint('断言通过')"
        ),
        answer="self.assertEqual",
        hints=["assert 系列方法挂在 TestCase 上", "断言相等用 assertEqual"],
        explain="assertEqual(实际, 期望) 是 unittest 的相等断言，失败时会打印两者的值。",
    )


def _pytest_raises(rng: random.Random) -> dict:
    # pytest 在 APK 里没装，而且题目要能真跑。这里用 try/except 讲同一件事，
    # 但保证标准库可执行。题干点明这在 pytest 里对应 pytest.raises。
    return cf(
        prompt="验证 int('abc') 会抛 ValueError：用 try/except 捕获并输出「抛了 ValueError」。（pytest 里等价写法是 pytest.raises(ValueError)）",
        skeleton=(
            "try:\n    int('abc')\nexcept ___ as e:\n    print('抛了', type(e).__name__)"
        ),
        answer="ValueError",
        hints=["except 后面跟要捕获的异常类型", "多种异常用一个元组", "pytest 里对应 pytest.raises(ValueError)"],
        explain="except ValueError 只捕获这一种。pytest 里断言抛异常的标准写法是 with pytest.raises(ValueError):。",
    )


def _pathlib_usage(rng: random.Random) -> dict:
    return cf(
        prompt="用 pathlib 拼接路径并输出字符串形式。",
        skeleton=(
            "from pathlib import Path\n\nbase = Path('/data')\n"
            "target = ___\nprint(target)"
        ),
        answer="base / 'sub' / 'file.txt'",
        hints=["Path 支持 / 运算符拼接", "不要再手动拼斜杠"],
        explain="Path 用 / 拼接路径，自动处理分隔符差异，比 os.path.join 更直观。",
    )


def _pathlib_exists(rng: random.Random) -> dict:
    return ch(
        prompt="判断一个路径是否是文件，应该用哪个方法？",
        correct="p.is_file()",
        distractors=["p.exists()", "p.is_dir()", "p.open()"],
        rng=rng,
        explain="exists() 只判断存在；is_file() 判断是普通文件；is_dir() 判断是目录。",
    )


def _virtualenv_purpose(rng: random.Random) -> dict:
    return ch(
        prompt="Python 虚拟环境（venv）主要解决什么问题？",
        correct="让不同项目的依赖版本互不干扰",
        distractors=["让 Python 跑得更快", "让代码更小", "自动修复语法错误"],
        rng=rng,
        explain="虚拟环境把依赖装在项目自己的目录里，不同项目可以有不同版本的库。",
    )


def _pyproject_deps(rng: random.Random) -> dict:
    return fb(
        prompt="在 pyproject.toml 里，声明运行时依赖的表头叫什么？（填英文）",
        answer="[project]",
        hints=["PEP 621 规定依赖写在 [project] 下的 dependencies", "不是 requirements.txt"],
        explain="现代 Python 项目用 pyproject.toml 的 [project] 表声明元数据，dependencies 是其中一项。",
    )


def _req_pin(rng: random.Random) -> dict:
    return ch(
        prompt="生产环境锁定依赖版本，推荐哪种写法？",
        correct="flask==3.0.0",
        distractors=["flask", "flask>=3.0.0", "flask~=3.0"],
        rng=rng,
        explain="== 精确锁定版本，保证每次装出来完全一致。>= 和 ~= 会随发布变化，构建不可复现。",
    )


def _git_ignore(rng: random.Random) -> dict:
    return ch(
        prompt="哪些内容应该写进 .gitignore，不提交到仓库？",
        correct=".venv/ 和 __pycache__/ 和 *.pyc",
        distractors=["所有 .py 文件", "README.md", "所有 .md 文件"],
        rng=rng,
        explain="虚拟环境和字节码是本地生成的产物，不该进仓库。提交代码、文档、配置才有意义。",
    )


def _docstring(rng: random.Random) -> dict:
    return fb(
        prompt="函数文档字符串用几个引号？（填引号本身）",
        answer='"""',
        hints=["文档字符串用三引号", "这样能跨行写"],
        explain='三引号字符串可以跨行，且位置在函数体第一句时会成为 __doc__。',
    )


def _dir_and_help(rng: random.Random) -> dict:
    return ch(
        prompt="想知道一个对象有哪些方法，最快的方式是？",
        correct="dir(obj)",
        distractors=["help(obj)", "print(obj)", "obj.methods()"],
        rng=rng,
        explain="dir() 返回属性和方法名列表。help() 会打印详细文档，信息量更大但更慢。",
    )


def _debug_missing_import(rng: random.Random) -> dict:
    broken = "n = math.sqrt(16)\nprint(n)"
    fixed = "import math\n\nn = math.sqrt(16)\nprint(n)"
    return dbg(
        prompt="下面代码报 NameError: name 'math' is not defined。请写出修复后的完整代码。",
        broken=broken,
        fixed=fixed,
        hints=["用 math 之前要先导入", "import math 放在最前面"],
        explain="Python 不会自动导入标准库模块，用之前必须 import。",
    )


def _debug_relative_import(rng: random.Random) -> dict:
    # 这道题要真跑，就得先有 models 模块。execute 时同目录写一个 models.py
    # 会污染磁盘，所以这里把「修复后」的答案改成不依赖外部文件的写法：
    # 在同一个文件里先定义 User，再演示「直接运行脚本不能用相对导入」这个知识点。
    broken = (
        "from .models import User\n"
        "print(User)"
    )
    fixed = (
        "class User:\n    pass\n\n"
        "print(User)"
    )
    return dbg(
        prompt="下面代码报 ImportError: attempted relative import with no known parent package。请写出能直接运行的版本（把 User 定义在文件里）。",
        broken=broken,
        fixed=fixed,
        hints=["相对导入（点号开头）要求文件在包里被导入", "直接运行脚本时 __package__ 是空的"],
        explain="点号开头的相对导入依赖包结构。直接运行脚本时 __package__ 是空的，相对导入必然失败。要么改成绝对导入，要么把代码放进包再用 python -m 运行。",
    )


FAMILIES = [
    Family(7, "import_alias", "import as 别名", 8, 1, _import_alias),
    Family(7, "from_import", "from import", 8, 1, _from_import),
    Family(7, "main_guard", "__main__ 判断", 10, 2, _main_guard),
    Family(7, "dunder_name_import", "__name__ 取值", 6, 3, _dunder_name_import),
    Family(7, "type_hint", "参数类型标注", 8, 2, _type_hint),
    Family(7, "type_hint_return", "返回类型标注", 6, 2, _type_hint_return),
    Family(7, "type_hint_optional", "Optional 标注", 6, 4, _type_hint_optional),
    Family(7, "logging_levels", "日志级别", 8, 2, _logging_levels),
    Family(7, "logging_config", "日志格式", 6, 3, _logging_config),
    Family(7, "unittest_assert", "unittest 断言", 8, 3, _unittest_assert),
    Family(7, "pytest_raises", "pytest.raises", 6, 4, _pytest_raises),
    Family(7, "pathlib_usage", "pathlib 拼路径", 8, 2, _pathlib_usage),
    Family(7, "pathlib_exists", "pathlib 判断类型", 6, 2, _pathlib_exists),
    Family(7, "virtualenv_purpose", "虚拟环境作用", 6, 2, _virtualenv_purpose),
    Family(7, "pyproject_deps", "pyproject 依赖声明", 4, 4, _pyproject_deps),
    Family(7, "req_pin", "锁定依赖版本", 5, 3, _req_pin),
    Family(7, "git_ignore", ".gitignore 该忽略什么", 4, 3, _git_ignore),
    Family(7, "docstring", "文档字符串", 5, 2, _docstring),
    Family(7, "dir_and_help", "dir 与 help", 4, 2, _dir_and_help),
    Family(7, "debug_missing_import", "改错：忘记导入", 8, 1, _debug_missing_import),
    Family(7, "debug_relative_import", "改错：相对导入", 8, 4, _debug_relative_import),
]
