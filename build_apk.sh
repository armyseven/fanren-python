#!/usr/bin/env bash
# APK 构建。必须在 macOS arm64 或 Linux x86_64 上跑（Linux aarch64 缺 build-tools）。
set -euo pipefail
cd "$(dirname "$0")"

# ---- 闸门 1：架构 ----
case "$(uname -s)-$(uname -m)" in
  Darwin-arm64|Linux-x86_64) ;;
  *)
    echo "❌ $(uname -s)-$(uname -m) 不能构建 APK"
    echo "   Google 只发布 linux-x86_64 的 build-tools，ARM 主机无法运行。"
    echo "   请在 macOS arm64 上构建，或把代码同步到 Mac（scripts/sync_to_mac.sh）。"
    exit 2
    ;;
esac

# ---- 闸门 2：JDK 17 ----
if ! command -v java >/dev/null 2>&1; then
  echo "❌ 找不到 java。先装 JDK 17：mise use -g java@17"
  exit 2
fi
JAVA_VER=$(java -version 2>&1 | head -1 | sed -E 's/.*"([0-9]+)\..*/\1/')
if [ "$JAVA_VER" != "17" ]; then
  echo "❌ 需要 JDK 17，当前是 $(java -version 2>&1 | head -1)"
  exit 2
fi

# ---- 闸门 3：briefcase ----
BRIEF=(uv tool run --from briefcase==0.4.8 --python 3.12 briefcase)
"${BRIEF[@]}" --version >/dev/null 2>&1 || {
  echo "安装 briefcase 0.4.8…"
  uv tool install "briefcase==0.4.8" --python 3.12
}

# ---- 闸门 4：build_id 必须在 create 之前写 ----
# Briefcase 的 create 阶段会把 sources 里的目录**整份拷贝**到
# build/<app>/android/gradle/app/src/main/python/ 和 build/python/sources/，
# 之后再写 pylearn/build_info.py 不会重新拷贝（package 只做资源打包）。
# 顺序错了 /api/health 的 build_id 就永远是 "dev"。
VER=$(grep -m1 '^version' pyproject.toml | cut -d'"' -f2)
BUILD_STAMP="${VER}-$(date +%Y%m%d%H%M%S)"
cat > pylearn/build_info.py <<EOF
"""构建标识（由 build_apk.sh 在打包前自动写入，不要手改）。"""

BUILD_ID = "${BUILD_STAMP}"
VERSION = "${VER}"
EOF
echo "   build_id：${BUILD_STAMP}"

# ---- 闸门 4：SDK 许可（CI/无人值守时必须提前接受）----
SDK_DIR="${ANDROID_HOME:-$HOME/Library/Caches/org.beeware.briefcase/tools/android_sdk}"
SDKMANAGER="$SDK_DIR/cmdline-tools/21.0/bin/sdkmanager"
if [ -x "$SDKMANAGER" ]; then
  yes 2>/dev/null | "$SDKMANAGER" --sdk_root="$SDK_DIR" --licenses >/dev/null 2>&1 || true
fi

echo "==> briefcase create android"
# 已有 build 目录时 Briefcase 会问 overwrite。yes 会在 create 成功后继续输出，
# 把后续 briefcase 的 stdout 管道冲坏，所以这里用 `|| true` 兜住退出码。
printf 'y\n' | "${BRIEF[@]}" create android >/tmp/pylearn-create.log 2>&1 || true
if ! grep -q "Created build/pylearn/android/gradle" /tmp/pylearn-create.log; then
  echo "❌ briefcase create 失败，日志尾部："
  tail -20 /tmp/pylearn-create.log
  exit 1
fi
echo "   create 完成"

# ⚠️ build_id 已在闸门 4 写入 pylearn/build_info.py（必须在 create 之前）

# ---- 同步 pylearn/ 到构建目录 ----
# ⚠️ 这一步是**整个构建流程最容易骗人的地方**。
#
# `briefcase create` 会把 `sources`（pylearn/ 和 data/）整份拷到
# `build/.../python/sources/debug/`。之后我们改源文件，`briefcase package`
# **不会**重新拷贝 —— 它只打包磁盘上现有的那份。
#
# 表现极具迷惑性：
#   - 构建成功（BUILD SUCCESSFUL）
#   - 产物时间戳更新了
#   - 但 APK 里跑的还是旧代码
# 本项目的实际踩坑：改了 app.js 的导出逻辑、改了 native.py 的线程处理，
# 连着三次构建"成功"但真机上行为完全没变。
#
# 所以这里强制同步整个 pylearn/，并清掉所有 .pyc（否则可能读到缓存字节码）。
# ⚠️ 0.1.10 实测确认：Chaquopy 打包读的是 `app/src/main/python/pylearn`，
#    而不是 `app/build/python/sources/debug/pylearn`（后者是 briefcase 的中间目录，
#    改它不会进 APK，之前靠 briefcase create 重建模板才碰巧生效）。
#    两处都同步，保证无论走不走 create 都能打进最新代码。
for SYNC_DST in \
  "build/pylearn/android/gradle/app/src/main/python/pylearn" \
  "build/pylearn/android/gradle/app/build/python/sources/debug/pylearn"; do
  if [ -d "$SYNC_DST" ]; then
    rsync -a --delete --exclude '__pycache__' --exclude '*.pyc' pylearn/ "$SYNC_DST/"
    echo "   pylearn/ 已同步到 $SYNC_DST"
  fi
done
# data/ 同样必须同步：pyproject 的 sources 里列了 data，语言题库读的是
# data/lang/<key>.json。0.1.11 铺满 11 类时如果只同步 pylearn/，
# APK 里会缺 11 份词库，启动后 LanguageBank._load 直接抛 BankError。
for DATA_DST in \
  "build/pylearn/android/gradle/app/src/main/python/data" \
  "build/pylearn/android/gradle/app/build/python/sources/debug/data"; do
  if [ -d "$DATA_DST" ]; then
    rsync -a --delete --exclude '__pycache__' --exclude '*.pyc' data/ "$DATA_DST/"
    echo "   data/ 已同步到 $DATA_DST"
  fi
done
# 清掉 Chaquopy 的增量 app.imy，避免 Gradle 误判 UP-TO-DATE 打进旧包
rm -f build/pylearn/android/gradle/app/build/python/assets/source/debug/chaquopy/app.imy \
      build/pylearn/android/gradle/app/build/intermediates/assets/debug/mergeDebugAssets/chaquopy/app.imy

# ---- 注入 App 图标 ----
# Briefcase 的 create 会用自己的默认图标覆盖 res/mipmap-*，所以必须在 create
# **之后**、package **之前**替换。顺序错了就会被冲掉（这正是"手改 android/ 无效"的原因）。
RES="build/pylearn/android/gradle/app/src/main/res"
if [ -d "$RES" ] && [ -d assets/icons ]; then
  for d in mdpi hdpi xhdpi xxhdpi xxxhdpi; do
    cp -f "assets/icons/icon-${d}.png"            "$RES/mipmap-${d}/ic_launcher.png"
    cp -f "assets/icons/icon-${d}-round.png"      "$RES/mipmap-${d}/ic_launcher_round.png"
    cp -f "assets/icons/icon-${d}-foreground.png" "$RES/mipmap-${d}/ic_launcher_foreground.png"
  done
  echo "   App 图标已注入 $RES"
else
  echo "⚠️  跳过图标注入（找不到 $RES 或 assets/icons）"
fi

# ---- 注入「安装未知应用」权限 ----
# App 内升级要把下载好的 APK 交给系统安装器，API 26+ 需要声明
# REQUEST_INSTALL_PACKAGES 并由用户在系统弹窗里授权。Briefcase 的 create
# 会整份覆盖 AndroidManifest.xml，所以必须和图标一样在 create 之后注入。
MANIFEST="build/pylearn/android/gradle/app/src/main/AndroidManifest.xml"
if [ -f "$MANIFEST" ] && ! grep -q "REQUEST_INSTALL_PACKAGES" "$MANIFEST"; then
  python3 - "$MANIFEST" <<'PY'
import sys
from pathlib import Path
p = Path(sys.argv[1])
s = p.read_text()
needle = '<uses-permission android:name="android.permission.INTERNET"/>'
assert needle in s, "模板 Manifest 结构变了，找不到 INTERNET 权限"
p.write_text(s.replace(
    needle,
    needle + '\n    <uses-permission android:name="android.permission.REQUEST_INSTALL_PACKAGES"/>',
    1))
PY
  echo "   REQUEST_INSTALL_PACKAGES 已注入 $MANIFEST"
fi

echo "==> briefcase package android -p debug-apk"
"${BRIEF[@]}" package android -p debug-apk

# Briefcase 0.4.8 直接把产物放进项目根的 dist/，文件名是 formal_name
# （"PyLearn 从零学 Python-0.1.0.debug.apk"）。这里再兜一层：也接受 gradle 产物目录。
APK=$(ls -t dist/*.apk 2>/dev/null | head -1)
[ -n "$APK" ] || APK=$(find build -path '*outputs/apk/debug/*.apk' 2>/dev/null | head -1)
[ -n "$APK" ] || { echo "❌ 未找到 APK"; exit 1; }
echo "   产物：$APK"

VER=$(grep -m1 '^version' pyproject.toml | cut -d'"' -f2)
mkdir -p dist dist/archive
# 统一成不含空格/中文的文件名，方便脚本和 adb 处理（App 内显示名仍是中文）
cp -f "$APK" "dist/PyLearn-${VER}-arm64-v8a-debug.apk"
# 旧版本先归档再删：直接删会让「保留上一版」变成不可能 ——
# 用户升级前想对比/回滚时找不到旧包（0.1.2 构建时真实发生过，0.1.1 被删没了）。
find dist -maxdepth 1 -name '*.apk' ! -name "PyLearn-${VER}-arm64-v8a-debug.apk" \
  -exec mv -f {} dist/archive/ \; 2>/dev/null || true
# 归档只留最近 10 个版本，避免 dist 无限膨胀
# ⚠️ 原来写的是「留 3 个」（`tail -n +4`），2026-12-29 重建 0.2.5 时
# 把 0.2.6 / 0.2.7 的归档连带删掉了 —— 用户明确要求「保留旧版本，
# 每次发新版旧 APK 归档，不覆盖」，留 3 个等于主动违反。
# 改成 10 个（按修改时间倒序，删第 11 个起），且**只删 PyLearn-*.apk**
# （不碰 `凡人修仙传-*.debug.apk` 这类带中文名的副本，那是人手动放的）。
ls -t dist/archive/PyLearn-*.apk 2>/dev/null | tail -n +11 | xargs -r rm -f

echo
echo "✅ 产物："
ls -lh dist/*.apk
echo
echo "安装：adb install -r dist/PyLearn-${VER}-arm64-v8a-debug.apk"
echo "启动：adb shell monkey -p com.pylearn.pylearn -c android.intent.category.LAUNCHER 1"
echo "日志：adb logcat -s python.stdout python.stderr"
