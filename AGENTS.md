# AGENTS.md · 海外人名条批量生成

给接手的 AI/开发者（如 Codex）的项目说明。**先读这一份，再看 README。**

---

## 这是什么

在**剪映专业版（Windows）**里批量生成"海外人名条"竖版短视频的桌面工具。

工作方式：读一份名字列表 → 逐条替换剪映时间轴上字幕条的文字 → Ctrl+M 导出 → 把导出的 mp4 按名字归置到输出目录。

- 语言/框架：Python 3.10 + tkinter（无 Qt、无 Web 前端）
- 自动化手段：`uiautomation`（Windows UIA）+ 模拟键鼠（`keybd_event` / `mouse_event`）
- 打包：PyInstaller onefile（无控制台窗口）

---

## 位置与仓库

| | |
|---|---|
| 本地项目 | `F:\OH-WorkSpace\projects\Jianying-Name-Entry` |
| 远程仓库 | `https://github.com/vhdaqd0410/Jianying-Name-Entry.git` |
| 分支 | `main` |
| 当前版本 | 见 `VERSION`（目前 2.0.0） |
| 交付位置 | 桌面 `C:\Users\Admin\Desktop\海外人名条批量生成.exe`（用户要求放桌面） |

---

## 目录结构与职责

```
Jianying-Name-Entry/
├── gui_batch.pyw            # ★ 全部 UI + 业务逻辑，单一文件（约 2950 行）
├── src/pyJianYingDraft/
│   └── jianying_controller.py   # 剪映窗口查找 / 导出完成等待（UIA 封装，精简自 capcut-mate）
├── gui_batch.spec           # ★ 完整版打包配置
├── gui_batch_lite.spec      # ★ 精简版打包配置
├── lite.txt                 # 精简版标记文件（打进包内即切换为精简版）
├── tests/                   # 11 个离线测试，见下
├── VERSION                  # 版本号（纯文本）
├── version_info.txt         # exe 文件属性里的版本（必须与 VERSION 同步改）
└── README.md                # 面向用户的使用说明 + 版本历史
```

`gui_batch.pyw` 里两个主要类：

- **`App`** — 界面。`_setup_theme` 负责样式与整体布局，`_build_ui` 搭建控件。
- **`BatchRunner`** — 后台线程执行的批量流程，与界面通过回调交互（`log_cb` / `progress_cb`）。

单文件是有意为之：这是个小工具，改动集中、便于整份审阅。**不要为了"结构漂亮"拆成一堆模块**，除非有明确收益。

---

## 两个版本，一份源码

| 版本 | 构建 | 差异 |
|---|---|---|
| 完整版 | `gui_batch.spec` | 导出的成片除了存输出目录，还可按剧名自动归档到 `O:\AI漫剧剪辑一组\<项目>\人名条\` |
| 精简版 | `gui_batch_lite.spec` | 只存输出目录，无任何归档 |

**必须遵守：精简版不是另一个代码库。** 同一份 `gui_batch.pyw`，靠打包时打入 `lite.txt` 切换（模块级 `LITE` 常量）。这样修 bug 只改一处。

- 判定只在打包产物内（`sys._MEIPASS/lite.txt`）或环境变量 `JY_NAME_LITE=1`。
- **不要把 `lite.txt` 放到源码根目录当模板**——项目根目录已经有一个了，它只被 spec 取用；`is_lite()` 不看源码目录，否则跑测试会全被判成精简版（曾经踩过，9 项测试变红）。
- 两版配置目录隔离：`%APPDATA%\JianyingNameEntry` / `%APPDATA%\JianyingNameEntryLite`。

---

## 构建（务必按这个来）

**必须用项目自带的 `.venv`**，因为系统 Python 没装 `uiautomation` / `comtypes`（实测确认），而打包需要它们来收集依赖：

```bat
cd /d F:\OH-WorkSpace\projects\Jianying-Name-Entry

:: 完整版
.venv\Scripts\python.exe -m PyInstaller gui_batch.spec --noconfirm --distpath _dist --workpath _build

:: 精简版
.venv\Scripts\python.exe -m PyInstaller gui_batch_lite.spec --noconfirm --distpath _ldist --workpath _lbuild
```

### 打包三个致命坑（都真实踩过，会让 exe 直接不可用）

1. **必须收集 `comtypes` 子模块**，尤其 `comtypes.stream`。漏了的表现是：exe 里"检测剪映"永远显示未连接、批量替换失效，但"启动剪映"正常（它只调 subprocess，不碰 UIA）——极具迷惑性。
   → 已经在 spec 的 `hiddenimports` 里写全了，别删。

2. **uiautomation 自带两个原生 DLL**（`UIAutomationClient_VC140_X64/X86.dll`），必须用 `binaries` 收到 `uiautomation/bin/`，不能用 `datas`。

3. **不要用"全量枚举 comtypes 子模块"的做法**补 hiddenimports：会连带引入 `win32com`，PyInstaller 的 `pyi_rth_win32comgenpy` 钩子会因缺 `pythoncom` 让 exe **启动即崩**。spec 里已显式 `excludes` 掉 `win32com/pythoncom/pywintypes`。

4. **必须用干净的 `--workpath`**。复用旧 `build/` 缓存会打出启动即闪退的 exe，报 `Bootloader did not set sys._pyinstaller_pyz!`。

> 改完 spec 跑 `python tests/test_packaging.py` 做静态校验。

---

## 测试

```bat
.venv\Scripts\python.exe tests\run_all.py     :: 一次跑完全部（当前 246 项）
```

全部离线，**不需要剪映在运行**，用临时目录 + DOM 桩验证逻辑。

| 文件 | 管什么 |
|---|---|
| `test_export_detect.py` | 找新导出文件：不依赖文件名前缀、多目录、时间窗、变化检测、超时取证 |
| `test_deliver_batch.py` | 整批投送、只搬本次产物、四种同名冲突策略 |
| `test_final_match.py` | 剧名归一化、项目文件夹匹配 |
| `test_title_autofill.py` | 剧名自动填入规则与边界 |
| `test_match_dialog.py` | 导入后自动匹配预览弹窗、倒计时、失败重试 |
| `test_ui_v180.py` | 界面重塑：关键控件可见性、滚动、折叠分组、宽度分配 |
| `test_v170_optimize.py` | 断点续跑、空格热键、重跑不丢名单、窗口尺寸、日志、线程堆积 |
| `test_lite.py` | 精简版无归档入口、不弹预览、不搬文件、配置隔离 |
| `test_packaging.py` | 打包依赖完整性（comtypes.stream / UIA DLL / 排除 win32com） |
| `test_final_dir_ui.py` | 界面控件、配置持久化 |

### 测试的两条铁律

- **不要硬编码外部真实数据的名字**（如某个具体项目文件夹名）。用户的 `O:\AI漫剧剪辑一组` 下项目会随归档变动，写死就会常态化误报。改为"用文件夹自身名字反查自身"这类不依赖具体内容的断言。
- 断言要测**真实行为**，不要写成 `x or True` 这种永远通过的假断言。

---

## 关键实现点（改之前务必理解）

### 找导出文件（`_snapshot_exports` / `_diff_exports` / `wait_new_export`）

**不要退回"固定目录 + 文件名前缀"的老写法。** 老写法在换电脑后必然卡死：剪映导出目录可能不是桌面、草稿名也可能不同，于是永远等不到文件。

现在的做法：
- 候选目录 = 用户指定的导出目录 > 输出目录 > 桌面/视频/下载/文档
- 对目录做视频快照，比对**新增或大小/时间变化**的文件
- 10 分钟时间窗，避免把旧片当成新导出
- 文件名前缀只用于多候选时排优先级，不参与判定
- 超时会把"扫过的目录 + 各自视频数量"写进日志，便于现场定位

### 界面（tkinter 若干坑）

- **DPI 感知**：启动前调 `enable_dpi_awareness()`（必须在 `Tk()` 之前），否则高分屏整窗被位图拉伸发虚。
- **勾选框用原生 `tk.Checkbutton`**，不要用 ttk：clam 主题下 ttk 勾选框选中/未选中都画成方框 X 形，状态无法辨认。走 `_cbtn()`。
- **卡片内控件要白底**：clam 下 `ttk.Frame` / `ttk.TLabel` 继承页面灰，放进白卡片会成为明显色块。走 `Card.TFrame` / `Card.TLabel`（`_retint_card_widgets` 统一处理）。
- **底部控制区必须固定**：开始/停止/进度条放在不参与滚动的独立区，只有设置卡片区滚动。否则小窗口下按钮被挤出可视区，用户根本点不到。
- **ttk 的 `cget('state')` 不可靠**（返回 Tcl 对象，与字符串比较恒为假），判断禁用要用 `instate(['disabled'])`。
- **空格热键**：全局绑在 root，但处理时必须按焦点让路——焦点在 `Text/Entry/Combobox` 时不拦键不暂停，否则名字里的空格（如 `Amanda Sterling`）打不进去。

### 剪映自动化

- 替换文字必须用**真实键盘输入**（点击文本框 → Ctrl+A → Ctrl+V），不要用 UIA `SetValue`：那只是显示层假替换，剪映导出时会回退。全选后直接粘贴、**不要先按 Delete**，否则段落字体会丢。
- 替换后要**读回验证**确认文字真的换了才导出。
- 导出等待靠 `wait_for_export_completion`（轮询导出成功弹窗）。

### 后台线程与界面

- 批量跑在后台线程，**任何界面操作都必须通过 `self.root.after(0, ...)` 回主线程**。
- 连接状态轮询的 `_link_checking` 标志必须由**后台线程真正结束时**才清除。若改用主线程定时器清，会因单次探测耗时（剪映未开时最长 12 秒）远大于清除间隔而**并发堆积探测线程**（曾经实测峰值 2、稳态 2~4 个）。

---

## 已知问题 / 待办

- **「分辨率」「帧率」两个下拉是死控件**：从没接到导出流程（全文只有赋值和配置读写）。用户明确要求**暂不处理**，保留原样。真要接需要走剪映导出对话框的 UIA 操作，工作量不小。
- **精简版 exe 目前不在桌面**（历史上部署过，后经核实桌面上已无该文件，推测被用户删除或移走）。需要时按上面的命令自行打包。
- `src/pyJianYingDraft/` 是精简自 `capcut-mate` 的自包含副本，只保留导出所需能力。

---

## 工作约定

1. **改完先跑 `tests/run_all.py`**，通过再打包。
2. **升版本要改两处**：`VERSION` 和 `version_info.txt`（`filevers`/`prodvers` 及两个字符串），否则 exe 属性里的版本对不上。
3. **打包后用截图或像素检测确认真实可用**，不要只看"构建成功"。判断连接状态可以截窗口看左上角状态灯颜色（绿=已连接 / 红=未连接）。
4. **交付到桌面**，文件名保持 `海外人名条批量生成.exe` / `海外人名条批量生成-精简版.exe`（用户习惯）。
5. **不要复制出第二个代码库**做"另一版"；加构建开关。
6. 提交信息用中文，说明"改了什么 + 为什么"，修 bug 时把根因写清楚（便于以后不再踩）。
7. **区分验证过的事实和推测**。说不准就说不准，不要用"看起来应该没问题"来交付。

---

## 用户环境（已知）

- Windows 10 19045，2K 屏（2560 宽）
- 剪映：`C:\Users\Admin\Desktop\电脑剪映专业版 v6.0.1 解锁激活版\JianyingPro.exe`（DLL 类名为 `MainWindow_QMLTYPE_*`，UIA 可正常识别）
- 成片归档根目录：`O:\AI漫剧剪辑一组`（其下是各剧项目文件夹，内含 `人名条` 子目录）
- 剧本/人名 CSV 来源：桌面 `短剧剧本交付\<编号_剧名>\<剧名>_角色场景表.csv`
- 常用 ffmpeg：`C:\ffmpeg\bin\ffmpeg.exe`
