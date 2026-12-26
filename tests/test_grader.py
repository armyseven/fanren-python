"""判分与错误教练测试：四类题型各至少 3 个用例。"""

from __future__ import annotations

from pylearn.curriculum.models import Exercise
from pylearn.engine import coach, grader


def ex(**kwargs) -> Exercise:
    defaults = {"type": "code_fill", "prompt": "题目", "score": 10}
    defaults.update(kwargs)
    return Exercise(**defaults)


class TestChoice:
    def test_correct(self):
        result = grader.grade(ex(type="choice", answer="0"), "0")
        assert result["ok"] and result["score"] == 10

    def test_wrong(self):
        result = grader.grade(ex(type="choice", answer="0"), "1")
        assert not result["ok"] and result["score"] == 0

    def test_strips_whitespace(self):
        result = grader.grade(ex(type="choice", answer="2"), " 2 ")
        assert result["ok"]


class TestFillBlank:
    def test_exact_match(self):
        assert grader.grade(ex(type="fill_blank", answer="#"), "#")["ok"]

    def test_normalizes_whitespace(self):
        assert grader.grade(ex(type="fill_blank", answer="pass"), "  pass\n")["ok"]

    def test_wrong_answer(self):
        assert not grader.grade(ex(type="fill_blank", answer="pass"), "return")["ok"]


class TestCodeFill:
    def test_fills_skeleton(self):
        e = ex(skeleton="print(___)", answer='"hi"', expected_stdout="hi\n")
        result = grader.grade(e, '"hi"')
        assert result["ok"], result

    def test_rejects_wrong_output(self):
        e = ex(skeleton="print(___)", answer='"hi"', expected_stdout="hi\n")
        result = grader.grade(e, '"bye"')
        assert not result["ok"]
        assert result["actual"] == "bye\n"

    def test_reports_error_line(self):
        e = ex(skeleton="___", answer="1/0", expected_stdout="")
        result = grader.grade(e, "1/0")
        assert not result["ok"]
        assert result["line"] == 1

    def test_blocked_by_sandbox(self):
        e = ex(skeleton="___", answer="import subprocess", expected_stdout="")
        result = grader.grade(e, "import subprocess")
        assert not result["ok"]
        assert "不允许" in result["message"]

    def test_stdin_used(self):
        e = ex(skeleton="___", answer="x = input()\nprint(x)", expected_stdout="42\n",
               stdin="42\n")
        assert grader.grade(e, "x = input()\nprint(x)")["ok"]


class TestDebug:
    def test_passes_assertions(self):
        e = ex(type="debug", answer_code="print('ok')", expected_stdout="ok\n",
               assertions=['stdout == "ok\\n"'])
        assert grader.grade(e, "print('ok')")["ok"]

    def test_fails_assertions(self):
        e = ex(type="debug", answer_code="print('ok')", expected_stdout="ok\n",
               assertions=['stdout == "ok\\n"'])
        assert not grader.grade(e, "print('bad')")["ok"]


class TestCoach:
    def test_name_error(self):
        tag, text = coach.explain("NameError: name 'x' is not defined")
        assert tag == "变量未定义"

    def test_indentation_error(self):
        tag, _ = coach.explain("IndentationError: unexpected indent")
        assert "缩进" in tag

    def test_key_error(self):
        tag, _ = coach.explain("KeyError: 'name'")
        assert "字典" in tag

    def test_unknown_error_returns_none(self):
        assert coach.explain("") is None

    def test_common_mistakes_table(self):
        table = coach.common_mistakes()
        assert len(table) >= 8
        assert all({"错", "对", "说明"} <= set(item) for item in table)
