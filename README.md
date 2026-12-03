# CleverCalculator 多功能计算器

**当前版本：v0.1.0**

GitHub 仓库：<https://github.com/Shikaraw/CleverCalculator>

自动检查更新默认走 GitHub 的 **jsDelivr 镜像**，国内网络也可以正常检查。

把原来三个独立的 PySide6 小应用 —— **微积分计算器、矩阵计算器、微分方程求解器** ——
合并成一个桌面程序：一个窗口、一套键盘、一套手写排版、一份历史记录、三套主题。

![微积分界面](docs/screenshots/light_calculus.png)

## 合并后做了什么

| 原来的问题 | 合并后的处理 |
| --- | --- |
| 三份几乎相同的窗口、键盘、主题、历史代码，改一处要同步三处 | 抽出 `core/` 引擎层与 `ui/` 通用层，三个页面只声明各自的键位、侧栏和工具 |
| 历史记录分散在三个 `hiscal.json`，不能互查 | 统一为 `data/hiscal.json`（schema v2），支持按模块筛选、搜索、回填、重算；首次启动自动迁移旧记录 |
| 长积分、符号矩阵计算时窗口卡住 | `TaskRunner` 把计算放到后台线程，状态栏显示“计算中…”，界面仍可操作 |
| 占位符一次只能填一个，填完还要再点开下一个 | 填写窗一次列出全部待填项，`回车` 逐个跳转，带实时手写预览 |
| 手写排版对 `C₁`、撇号、中文变量、占位符支持不完整 | 扩展 mathtext 解析器；矩阵、操作链、结果卡都走同一套渲染与缓存 |
| 矩阵工具、侧栏、键盘在 1080p 下容易被截断 | 重新排布键盘（8 列/7 列/6 列）与工具面板，1240×980 下完整显示 |
| 结果只能看，不能安全地继续用 | `Display.insert_text` 区分“可插入的表达式”和“判断/多行说明”，按钮自动禁用并提示 |
| 绘图 3D 逐点 Python 求值很慢 | NumPy 向量化；支持 `pi` 范围、主题配色、非法范围原地提示 |
| 相似/合同判断存在数学错误 | 合同按**惯性指数（含重特征值）**判断；相似比较**约当块签名**而不是变换矩阵 `P` |

## 界面

| 矩阵 | 微分方程 |
| --- | --- |
| ![矩阵界面](docs/screenshots/light_matrix.png) | ![微分方程界面](docs/screenshots/light_ode.png) |

| 历史记录（三模块统一） | 夜间模式 |
| --- | --- |
| ![历史记录](docs/screenshots/light_history.png) | ![夜间模式](docs/screenshots/dark_calculus.png) |

更多截图见 [`docs/screenshots/`](docs/screenshots/)：占位符填写窗、帮助、关于、绘图。

## 功能

### 微积分

- 不定积分 `∫(f, x)`、定积分 `∫(f, x, a, b)`、二重/三重积分（内层上下限可写函数）
- 求导 `d(f, x)` / `d(f, x, n)`，侧栏对话框可选阶数
- 化简、展开、因式分解、解方程等 SymPy 常规运算
- 结果卡左侧原文、右侧手写排版；支持复制、插入输入框
- 2D 曲线、3D 曲面、定积分区域填充绘图
- `ln` / `lg` / `log(x, base)`，希腊字母、上下标、撇号

### 矩阵

- 侧栏一键生成 `2×2`…`5×5`、`2×3`、`3×2`，也可自定义行列
- 生成后逐格填写（`□` 小方块），回车自动跳下一格；一次填不完可稍后继续
- 矩阵表达式：`+ - * ^`、数乘、`A B C D`、`a b c k α β`，支持符号元素
- 经典运算：`det` / `transpose` / `inverse` / `adjugate` / `rank` / `trace`
- 特征理论：`diag` / `eigenval` / `eigenvect` / `echelon` / `rref`
- 二次型：`quadratic` / `standard` / `normal`
- 子式：`minor` / `cofactor` / `leading_minor`
- 初等变换：交换行/列、行/列乘 k、`rᵢ+k·rⱼ`、`cᵢ+k·cⱼ`
- 判断：可逆、对称、正交、正定、线性相关；等价 `≅`、相似 `~`、合同 `≃`
- **操作链**：从一条矩阵开始，每次转置/求逆/变换都会追加节点；标量/判断结果是链的终点
- **回退**：任意一步可撤销，输入、结果、操作链同步回退

### 微分方程

- 记号：`y'`、`y''`、`y'''`、`y^(n)`、`dy/dx`；方程可带等号，也可省略（视为 `=0`）
- 侧栏预设：齐次、可化为齐次、一阶线性、伯努利、二阶线性、常系数齐次/非齐次、欧拉方程
- 求解条件：`y|x=0=1`、`y'|x=0=1`、`y'(0)=1` 等；无条件求通解，有条件求特解
- 解法覆盖：可分离变量、齐次、一阶线性、伯努利、可降阶、常系数齐次/非齐次、欧拉方程，
  最后用 SymPy `dsolve` 兜底
- 普通表达式会自动降级为化简/积分/求导，和微积分页面行为一致

### 通用体验

- 三个模块共享输入键盘、手写预览、结果卡、主题和历史
- 主题：**白天 / 夜间 / 护眼**，每个模块有独立强调色（微积分靛蓝、矩阵青绿、微分方程琥珀）
- 字号：小 / 中 / 大三档，主题、字号、当前模块、窗口大小都会记忆
- 顶部三个分段按钮切换模块，也可用 `Ctrl+1/2/3`
- 计算结果显示耗时；后台计算时状态栏高亮
- 启动 2 秒后在后台检查更新，默认 12 小时最多检查一次；可在「帮助 → 检查更新」手动检查
- 关闭确认可勾选“下次不再询问”，也可在「文件 → 退出时确认」重新打开
- 窗口最小 1000×640；内容超出时页面自动出现滚动条

### 自动检查更新

- 检查地址是仓库根目录的 [`version.json`](version.json)，按以下顺序读取：
  1. `cdn.jsdelivr.net/gh/Shikaraw/CleverCalculator@main/version.json`（GitHub 镜像，默认）
  2. `raw.githubusercontent.com/.../version.json`（GitHub 原始地址）
  3. `gh-proxy.com/https://raw.githubusercontent.com/...`（代理镜像）
- 发现新版本时弹窗显示版本号、更新说明和下载按钮；下载按钮优先走镜像下载地址，
  也可以直接打开发布页。**不会静默下载或静默安装**。

![检查更新](docs/screenshots/light_update.png)
- 「帮助 → 启动时检查更新」可关闭自动检查；勾选“跳过此版本”后，该版本不再自动提示，
  但仍可手动检查。
- 可用环境变量 `CLEVERCALC_UPDATE_URL` 覆盖更新源（多个 URL 用逗号分隔），
  方便内网或调试：

  ```powershell
  $env:CLEVERCALC_UPDATE_URL = "https://example.com/version.json"
  python main.py
  ```

- 发布新版本时：修改 `__version__` 和 `version.json` 的 `version`、`release_url`、
  `download_url`、`mirror_download_url`、`notes`，同时同步 `build_release.ps1` 的
  `$version`、`installer/CleverCalculator.iss` 的 `MyAppVersion` 和
  `installer/version_info.txt` 的版本号；重新构建后提交并推送 `v*` 标签，
  GitHub Actions 会自动把安装包上传到 Releases。

## Android 版

同一套纯 Python 数学核心已复用到 Android：Kotlin + Jetpack Compose + Chaquopy，
包含微积分、矩阵、微分方程三个页面、本地 KaTeX 公式渲染、历史记录，以及一个
**桌面小部件**（显示最近结果，一键打开对应模块）。

源码在 [`android/`](android/)，构建与安装说明见 [`android/README.md`](android/README.md)。
Android 工程有独立的 GitHub Actions 工作流，push 后会自动构建 debug APK。

## 快速开始

要求 **Python 3.10+**（开发环境为 3.11.9），Windows 10/11。

```bash
cd CleverCalculator
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

也可以直接双击 `start.bat`（它会切到脚本所在目录再启动）。

依赖：PySide6 ≥ 6.6、SymPy ≥ 1.12、Matplotlib ≥ 3.8、NumPy ≥ 1.26。

## 构建 Windows 应用与安装程序

已提供 `build_release.ps1`，会先跑测试，然后用 PyInstaller 构建 one-dir 应用，
最后用 Inno Setup 生成安装程序：

```powershell
# 需要 PyInstaller 6+ 和 Inno Setup 6（ISCC.exe）
powershell -ExecutionPolicy Bypass -File .\build_release.ps1
```

推送 `v*` 标签会触发 [`.github/workflows/release.yml`](.github/workflows/release.yml)：
在 GitHub Actions 的 Windows runner 上跑测试、构建 exe/绿色包/安装程序，并把产物上传到
GitHub Releases。本仓库的 Release 页面：
<https://github.com/Shikaraw/CleverCalculator/releases>

如果只想快速打包、跳过测试：

```powershell
powershell -ExecutionPolicy Bypass -File .\build_release.ps1 -SkipTests
```

产物：

```text
dist/CleverCalculator/CleverCalculator.exe              # 可直接运行的绿色版
release/CleverCalculator-v0.1.0-portable.zip            # 绿色版压缩包
release/CleverCalculator-Setup-v0.1.0.exe               # 安装程序
```

- 安装程序按当前用户安装到 `%LOCALAPPDATA%\Programs\CleverCalculator`，无需管理员权限；
- 安装向导为简体中文；安装时可勾选创建桌面快捷方式；
- 绿色版/安装版的历史记录默认放在程序目录的 `data/hiscal.json`，目录不可写时回退到
  `%LOCALAPPDATA%\CleverCalculator`；也可用 `CLEVERCALC_DATA_DIR` 覆盖；
- 打包后的 exe 支持 `CleverCalculator.exe --self-test`：不进入交互界面，依次验证微积分、
  矩阵、ODE 引擎和手写排版/绘图，适合 CI 与安装后自检；`--smoke-test` 只验证窗口能正常启动和关闭；
- `build/`、`dist/`、`release/` 都是构建产物，已在 `.gitignore` 中排除，不会进入版本库。

> 当前构建未做代码签名，Windows SmartScreen 可能在首次运行时提示“未知发布者”；
> 正式分发时建议使用代码签名证书对 exe 和安装程序签名。

## 快捷键

| 快捷键 | 作用 |
| --- | --- |
| `Enter` | 计算；占位符窗打开时确认当前填写 |
| `F5` | 计算 |
| `Tab` | 打开占位符填写窗 / 跳到下一个空位 |
| `Esc` | 关闭当前填写窗 |
| `Ctrl+L` | 清除当前输入（矩阵会同时结束当前操作链） |
| `Ctrl+H` | 历史记录 |
| `Ctrl+Shift+C` | 复制当前结果 |
| `Ctrl+P` | 当前模块允许时打开绘图 |
| `Ctrl+D` | 求导对话框（微积分） |
| `Ctrl+E` | 求解条件（微分方程） |
| `Ctrl+1/2/3` | 微积分 / 矩阵 / 微分方程 |
| `Ctrl+T` | 循环切换主题 |
| `F1` | 使用帮助 |
| `Ctrl+Q` | 退出 |

## 输入语法

### 微积分

| 类型 | 写法 |
| --- | --- |
| 不定积分 | `∫(x**2, x)` |
| 定积分 | `∫(x**2, x, 0, 1)` |
| 二重积分 | `∫∫(x*y, x, 0, y, y, 0, 1)`（内层 → 外层） |
| 三重积分 | `∫∫∫(x*y*z, x, 0, y, y, 0, z, z, 0, 1)` |
| 求导 | `d(x**4, x, 2)` |

### 矩阵

| 操作 | 写法 |
| --- | --- |
| 矩阵 | `[[1, 2], [3, 4]]` |
| 行列式 / 秩 / 迹 | `det(A)` / `rank(A)` / `trace(A)` |
| 转置 / 逆 / 伴随 | `transpose(A)` / `inverse(A)` / `adjugate(A)` |
| 对角化 / 特征值 / 特征向量 | `diag(A)` / `eigenval(A)` / `eigenvect(A)` |
| 行阶梯 / 行最简 | `echelon(A)` / `rref(A)` |
| 二次型 / 标准形 / 规范形 | `quadratic(A)` / `standard(A)` / `normal(A)` |
| 子式 | `minor(A, i, j)` / `cofactor(A, i, j)` / `leading_minor(A, k)` |
| 交换 / 乘 / 加 | `swap(A, i, j)` / `mulrow(A, i, k)` / `addrow(A, i, k, j)` |
| 关系 | `A ≅ B`、`A ~ B`、`A ≃ B`，或 `equivalent(A, B)` 等 |

### 微分方程

| 类型 | 写法 |
| --- | --- |
| 一阶 | `y'=2*x*y`、`y'+2*x*y=x` |
| 高阶 | `y''+3*y'+2*y=0` |
| 导数记号 | `y'`、`y''`、`y^(3)`、`dy/dx` |
| 条件 | <code>y'&#124;x=0=1</code>、<code>y&#124;x=1=2</code>、`y'(0)=1` |
| 普通计算 | `2+3*4`、`∫(x**2, x, 0, 1)` |

## 数据与旧记录迁移

- 默认历史文件：`<项目目录>/data/hiscal.json`；打包后默认为 exe 同目录 `data/hiscal.json`
- 若目录不可写：回退到 `%LOCALAPPDATA%\CleverCalculator\hiscal.json`
- 可用环境变量 `CLEVERCALC_DATA_DIR` 指定数据目录（测试就使用临时目录，不会碰真实历史）
- 写入采用“临时文件 + `os.replace`”原子替换；异常退出不会把 JSON 截断
- 首次启动会读取 `legacy/Calculus/hiscal.json`、`legacy/Matrix/hiscal.json`、
  `legacy/DifferentialEquation/hiscal.json`，合并去重后写入统一历史；每个来源只迁移一次
- 旧版 `hiscal.json` 没有 `mode` 字段时，按来源目录自动归类

## 目录结构

```text
CleverCalculator/
├─ main.py                     # 统一入口
├─ start.bat
├─ version.json                # 更新检查元数据（版本/说明/下载地址）
├─ requirements.txt
├─ CleverCalculator.spec       # PyInstaller 打包配置
├─ build_release.ps1           # 测试 + exe + 绿色包 + 安装程序
├─ .gitignore
├─ assets/
│  ├─ app.ico                  # exe/安装程序图标
│  └─ app.png
├─ installer/
│  ├─ CleverCalculator.iss     # Inno Setup 6 脚本
│  ├─ ChineseSimplified.isl    # 安装向导简体中文
│  └─ version_info.txt         # exe 文件版本资源
├─ tools/make_icon.py          # 重新生成图标
├─ data/hiscal.json            # 统一历史（首次运行/迁移后生成）
├─ docs/screenshots/           # 界面截图
├─ legacy/                     # 原三个独立应用（归档，合并版不依赖它）
│  ├─ Calculus/
│  ├─ Matrix/
│  └─ DifferentialEquation/
└─ clevercalc/
   ├─ core/
   │  ├─ calculus_engine.py    # 微积分引擎
   │  ├─ matrix_engine.py      # 矩阵引擎
   │  ├─ ode_engine.py         # 微分方程引擎
   │  ├─ display.py            # 引擎文本 → 展示模型（math/copy/insert）
   │  ├─ history.py            # 统一历史、迁移、去重、原子保存
   │  ├─ updater.py            # 版本比较、jsDelivr/Raw/代理更新源
   │  ├─ mathutil.py           # 括号/占位符/顶层分割
   │  └─ errors.py
   ├─ ui/
   │  ├─ main_window.py        # 主窗口、菜单、模块切换、状态栏、更新检查
   │  ├─ update_check.py       # 后台线程检查更新
   │  ├─ update_dialog.py      # 新版本提示窗
   │  ├─ theme.py              # 3 主题 × 3 强调色 × 字号 → QSS
   │  ├─ mathtex.py            # mathtext 渲染、矩阵、操作链、缓存
   │  ├─ widgets.py            # MathInput / Keypad / Sidebar / ResultPanel / ChainView
   │  ├─ dialogs.py            # 填写窗、历史、帮助、条件、参数
   │  ├─ plotter.py            # 2D/3D/定积分绘图
   │  ├─ async_runner.py       # 后台计算线程
   │  ├─ icons.py              # 程序/模块矢量图标
   │  ├─ context.py            # 页面共享上下文
   │  └─ pages/                # base + calculus/matrix/ode
   └─ tests/
      ├─ test_engines.py       # 引擎回归测试
      ├─ test_updater.py       # 版本比较/更新源解析测试
      └─ test_gui_smoke.py     # 离屏 GUI 冒烟测试

android/                       # Kotlin + Compose + Chaquopy Android 版
├─ app/src/main/java/...       # 三模块 UI、历史、KaTeX、桌面组件
├─ app/src/main/python/        # engine_api.py + 与桌面共享的 core
└─ tests/                      # Python 桥接/LaTeX 测试
```

## 测试

```bash
python -m clevercalc.tests.test_engines
python -m clevercalc.tests.test_updater
python -m clevercalc.tests.test_gui_smoke
python -m unittest discover -s android/tests -p "test_*.py" -v
```

- 引擎测试覆盖三个引擎的常用输入、边界、异常和矩阵关系判断回归。
- 更新测试覆盖版本号比较、预发布后缀、更新源覆盖和 JSON 解析，不访问网络。
- Android 测试不启动模拟器，直接验证 Python 桥接的 JSON 协议与 LaTeX 转换。
- GUI 冒烟测试在 `offscreen` 下构建完整窗口，覆盖计算、占位符、绘图、矩阵操作链、
  回退、历史、主题/字号切换、模块切换和关闭保存；使用临时 `QSettings` 与临时历史，
  不会污染 `data/hiscal.json`。
- 在 Windows 上测试会自动设置 `QT_QPA_FONTDIR=C:\Windows\Fonts`，保证离屏截图中的中文正常。

## 实现说明

- **一页一键盘**：`BasePage` 负责输入卡、结果卡、手写预览、键盘卡和侧栏的通用布局；
  子类只提供 `KeySpec`、侧栏按钮、工具组和 `engine_compute`。
- **手写排版**：Matplotlib `FigureCanvasAgg` 离屏渲染，按内容裁剪成 `QPixmap`；
  对 `∫`、矩阵、上下标、撇号、中文变量和占位符做专门处理，并用 LRU 缓存避免重复渲染。
- **主题**：QSS 用 `string.Template` 生成，切换模块时只改强调色并重新应用；预览区始终
  保持深色墨底，保证浅色/深色主题下公式对比度。
- **异步计算**：`TaskRunner` 在独立线程执行引擎调用，`TaskOutcome` 把成功/异常/复杂超时
  分类回主线程；页面用 `_pending_rid` 丢弃过期结果。
- **历史 schema v2**：条目为 `{id, mode, time, expr/result, steps?}`；矩阵操作链保存
  `steps`，`entry_final_text()` 回填最终矩阵，`entry_text()` 取链首用于重算。

## 已知限制

- 极端复杂的符号积分/矩阵化简可能很慢，超过阈值会提示“过于复杂”；这不是死循环。
- Matplotlib mathtext 不是完整 LaTeX，少数命令会退回纯文本显示。
- 3D 曲面只绘制实部；复数结果会取实部并提示。
- 相似判断依赖约当标准形，含大量符号的矩阵可能退化到最小多项式比较。
- 更新检查依赖 GitHub 仓库中的 `version.json` 和 Releases 安装包；如果镜像尚未刷新，
  可以稍后重试或走 GitHub 原始地址。
- 构建未做代码签名，Windows 可能显示“未知发布者”。

## 旧版

`legacy/` 保存了合并前的三个独立项目及其原始 README、`hiscal.json`，仅作归档和迁移来源。
合并版不会 import 它们；如果确认不再需要，可以整个目录删除（删除前先备份其中的历史记录）。
