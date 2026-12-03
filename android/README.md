# CleverCalculator Android

Kotlin + Jetpack Compose + Chaquopy 的 Android 版本，复用桌面的纯 Python 计算核心（微积分、矩阵、微分方程），并提供一个桌面小部件。

## 功能

- **微积分**：积分、求导、方程求解、普通表达式。
- **矩阵**：矩阵字面量、行列式、逆、秩、RREF 等。
- **微分方程**：通解与初值条件。
- **公式渲染**：本地 KaTeX（WebView），无需联网。
- **历史记录**：最近 30 条，保存在 SharedPreferences。
- **桌面组件**：显示最近一次计算结果，可一键打开对应模块并刷新。

## 环境要求

- JDK 17（Gradle 8.11.1 / AGP 8.7.3）
- Android SDK Platform 35、Build-Tools 35
- 本机 Python **3.11**（Chaquopy 用它安装 SymPy、编译 Python 字节码）
- 首次构建需要联网下载 Chaquopy 运行时和 SymPy

`android/local.properties` 写入 SDK 路径，例如：

```properties
sdk.dir=C\:\\Users\\you\\AppData\\Local\\Android\\Sdk
```

该文件已被 `.gitignore` 忽略。

## 构建

```powershell
cd android
$env:JAVA_HOME = "C:\Program Files\Microsoft\jdk-17.0.12.7-hotspot"
.\gradlew.bat assembleDebug
```

APK 输出：`android/app/build/outputs/apk/debug/app-debug.apk`。

构建 release（未签名）：

```powershell
.\gradlew.bat assembleRelease
```

发布前请用你自己的 keystore 签名，不要使用仓库外的 debug keystore。

## 安装与桌面组件

```powershell
adb install -r app\build\outputs\apk\debug\app-debug.apk
```

在桌面长按空白处 → **小部件 / Widgets** → **CleverCalculator 计算器**，拖到桌面即可。点击组件上的模式按钮会直接打开对应模块；点击 `↻` 刷新最近结果。

## Python 核心同步

Android 的 `app/src/main/python/clevercalc/core` 是桌面 `clevercalc/core` 的副本，避免维护两套数学逻辑。桌面核心改动后运行：

```powershell
.\sync_core.ps1
```

`updater.py`、Qt/Matplotlib 相关模块不会同步。

## 测试

不启动 Android 也能测试 Python 桥接与 LaTeX 转换：

```powershell
python -m unittest discover -s android\tests -p "test_*.py" -v
```

## 结构

```
android/
  app/src/main/java/com/shikaraw/clevercalculator/
    MainActivity.kt              Compose 入口、桌面组件跳转
    data/                        Python 桥、历史、组件状态
    model/                       模式与结果模型
    ui/                          Compose 界面、KaTeX WebView
    widget/                      AppWidgetProvider
  app/src/main/python/
    engine_api.py                Kotlin → Python 的唯一入口（JSON）
    latex_util.py                引擎文本 → KaTeX
    clevercalc/core/             与桌面共享的数学核心
  app/src/main/assets/katex/     KaTeX 0.16.11 + 字体
```
