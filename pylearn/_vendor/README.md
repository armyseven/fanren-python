# pylearn/_vendor/

项目内置的第三方纯 Python 库副本。

## 为什么要有 vendor 目录

这些库**只发布 sdist（源码包），没有 wheel**。Chaquopy 构建 Android APK 时
不会为 sdist 编译（需要 NDK 工具链），写成 pyproject 依赖会直接构建失败：

```
ERROR: Could not find a version that satisfies the requirement lunar-python>=1.5.2
```

纯 Python 包不需要编译，直接把源码放进包里、让 Briefcase 当普通资源打包即可。

## 收录清单

| 库 | 版本 | 用途 | 体积 | 许可 |
|---|---|---|---|---|
| `lunar_python` | 1.5.2 | 农历、干支、生肖、二十四节气 | 440KB / 34 个 .py | MIT（作者 6tail） |

## 更新方式

```bash
# 1. 装到临时环境
uv run python -m pip install --target /tmp/lp_update lunar-python==<新版本>

# 2. 替换（去掉 pycache）
rm -rf pylearn/_vendor/lunar_python
cp -R /tmp/lp_update/lunar_python pylearn/_vendor/lunar_python
find pylearn/_vendor/lunar_python -name "__pycache__" -type d -exec rm -rf {} +
find pylearn/_vendor/lunar_python -name "*.pyc" -delete

# 3. 确认 LICENSE 还在，然后跑测试
uv run pytest tests/test_calendar.py -q
```

## 许可

各库许可证在各自目录内的 `LICENSE` 文件。本项目整体 MIT 发布，
vendor 目录下的代码保留其原始版权声明。
