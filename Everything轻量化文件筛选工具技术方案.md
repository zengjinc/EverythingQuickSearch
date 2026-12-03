# Everything 轻量化文件筛选工具 - 详细技术方案

本文档为基于 Voidtools Everything 的轻量化文件快速筛选管理工具的完整设计与技术实现方案。

---

## 1. 项目背景与需求目标

### 1.1 业务诉求
日常开发或文件管理中，用户往往需要在特定目录（如项目资源目录、脚本目录、数据表目录）下快速定位指定类型的文件（如仅查看脚本 `*.lua;*.py`、美术资源 `*.png;*.jpg;*.tga`、配置 `*.json;*.xml`）。标准 Everything 虽强，但每次手动输入长路径与扩展名筛选词较为繁琐。

### 1.2 核心特性设计
1. **路径与文件类型标签（Presets & Tags）**：
   - 允许用户为常用目录定义标签（例如「游戏脚本」、「UI图片」、「数据配置」）。
   - 每个标签绑定：标签名称、目标文件夹路径、文件扩展名过滤规则（支持多类型以分号或竖线分隔，如 `*.lua;*.py` 或 `png|jpg|tga`）。
   - 界面提供直观的「+」添加及修改/删除管理面板，规则持久化存储于 `config.json`。
2. **多标签快速切换与即时呈现**：
   - 窗口顶部提供胶囊样式的标签栏，支持鼠标点击与数字快捷键（`Alt + 1` ~ `Alt + 9`）毫秒级无缝切换。
   - 切换到标签时**即刻列出**该路径下所有匹配类型的文件，无需等待用户输入。
   - 搜索框支持即输即搜（实时过滤并深度支持 Everything 原生检索语法）。
3. **全局热键呼出与常驻托盘**：
   - 默认全局热键为 `Ctrl + Shift + F`，在任意应用界面下一键呼出该工具，并自动置顶、居中并聚焦搜索框。
   - 窗口最小化、按 `Esc` 或点击窗口右上角关闭按钮时，自动最小化隐藏到 Windows 系统托盘（右下角通知区域），不占用任务栏。
   - 托盘右键支持快捷菜单：「显示主界面」、「重新载入配置」、「退出」。
4. **Windows 原生右键菜单集成（Native Shell Menu）**：
   - 在搜索结果文件上单击右键，通过 Windows Shell COM 接口（`IContextMenu`）直接呼出**真实系统的资源管理器原生右键菜单**。
   - 完整支持所有第三方 Shell 扩展（如 7-Zip、TortoiseSVN/Git、VSCode / Notepad++ 打开、解压、文件哈希、系统属性、复制、删除等）。
5. **快捷动作响应**：
   - **双击 / 回车（Enter）**：通过系统 `ShellExecute` 以默认关联程序直接打开选中的文件。
   - **Ctrl + 回车（Ctrl + Enter）**：在 Windows 资源管理器中打开目标目录并直接定位高亮选中该文件（`explorer.exe /select,"<filepath>"`）。

---

## 2. 系统总体架构与数据流

```mermaid
flowchart TD
    subgraph OS[Windows 操作系统与外部进程]
        GlobalHotKey[全局热键 Ctrl+Shift+F]
        EveryDaemon[Everything 后台服务 (IPC / WM_COPYDATA)]
        WinShell[Windows Shell COM / IContextMenu]
        Explorer[Windows 资源管理器 / ShellExecute]
    end

    subgraph App[轻量化筛选管理工具]
        subgraph Core[核心服务层]
            HKManager[热键监听器 (Win32 RegisterHotKey)]
            EveryClient[Everything IPC 客户端 (ctypes)]
            ShellHelper[原生菜单引擎 (IContextMenu/TrackPopupMenuEx)]
            ConfigManager[配置管理器 (config.json)]
        end

        subgraph UI[界面表现层 (PySide6)]
            TrayIcon[系统托盘图标]
            MainWindow[主窗口]
            TagBar[顶部标签胶囊栏 (Alt+1~9)]
            SearchBar[实时搜索框]
            ResultTable[结果表格 (图标/名称/路径/大小/修改时间)]
            TagDialog[标签管理对话框]
        end
    end

    GlobalHotKey -->|WM_HOTKEY 激活| HKManager -->|唤起/置顶/聚焦| MainWindow
    MainWindow -->|Esc / 关闭| TrayIcon
    TrayIcon -->|双击/右键呼出| MainWindow

    TagBar -->|切换当前路径与后缀| EveryClient
    SearchBar -->|输入检索词| EveryClient
    EveryClient -->|IPC 快速查询| EveryDaemon
    EveryDaemon -->|返回文件列表元数据| ResultTable

    ResultTable -->|右键点击| ShellHelper -->|挂载显示| WinShell
    ResultTable -->|回车 / 双击| Explorer
    ResultTable -->|Ctrl+回车| Explorer

    TagBar -->|点击 '+' 按钮| TagDialog
    TagDialog -->|更新标签规则| ConfigManager
    ConfigManager -->|读取/写入| LocalDisk[本地磁盘 config.json]
```

---

## 3. 详细技术实现方案

### 3.1 技术选型与技术栈
- **宿主语言**：Python 3.14+
- **界面引擎**：PySide6（Qt for Python），渲染性能优异，控件高度可定制（QSS 现代化主题）。
- **进程间通信（Everything IPC）**：基于 Windows 消息通信（`WM_COPYDATA`）或 `ctypes` 动态加载 `Everything64.dll`，无需起 HTTP 服务或执行耗时的外部命令行工具，查询耗时通常在 1~5 毫秒内。
- **原生 Shell 菜单集成**：基于 `pywin32` / `ctypes`，调用 Windows Shell COM 接口：
  - `SHParseDisplayName`：将文件完整路径转换为 Windows 命名空间项标识符列表（PIDL）。
  - `SHBindToParent`：获取父级 `IShellFolder` 接口。
  - `IShellFolder.GetUIObjectOf`：请求获取选中项的 `IContextMenu` 接口。
  - `IContextMenu.QueryContextMenu`：将系统右键菜单合并进自定义 `HMENU`。
  - `TrackPopupMenuEx`：在鼠标光标位置弹出原生菜单。
  - `IContextMenu.InvokeCommand`：执行用户选中的原生菜单项（如打开、解压缩、复制等）。
- **全局热键（Global Hotkey）**：调用 Win32 API `RegisterHotKey` / `UnregisterHotKey`，并在主窗口的 `nativeEvent`（Windows 消息处理钩子）中截获 `WM_HOTKEY` 消息，实现极速响应。

---

### 3.2 配置文件规范 (`config.json`)
配置文件放置于程序同级目录，支持便携式迁移与备份：

```json
{
  "hotkey": "Ctrl+Shift+F",
  "window": {
    "width": 960,
    "height": 620,
    "remember_position": true
  },
  "tags": [
    {
      "id": "tag_scripts",
      "name": "游戏脚本",
      "shortcut": "Alt+1",
      "path": "D:\\data\\m1_game_01_bak\\scripts",
      "extensions": "*.lua;*.py;*.bat",
      "default_sort": "modified_desc"
    },
    {
      "id": "tag_assets",
      "name": "美术资源",
      "shortcut": "Alt+2",
      "path": "D:\\data\\m1_game_01_bak\\assets",
      "extensions": "*.png;*.jpg;*.tga;*.psd",
      "default_sort": "name_asc"
    },
    {
      "id": "tag_data",
      "name": "数据配置",
      "shortcut": "Alt+3",
      "path": "D:\\data\\m1_game_01_bak\\Data",
      "extensions": "*.json;*.csv;*.xml;*.kv",
      "default_sort": "modified_desc"
    }
  ]
}
```

---

### 3.3 核心模块设计与关键实现

#### 1. Everything 检索模块 (`core/everything_client.py`)
Everything 官方提供的 IPC 协议允许第三方程序以极低内存和毫秒级响应直接查询主服务的内存数据库。
- 构造查询表达式：当选中某个标签并输入关键词时，合成检索语句：
  ```python
  # 示例：路径限定 + 后缀限定 + 用户搜索关键词
  # 语法："D:\data\m1_game_01_bak\scripts" ext:lua;py battle
  query = f'"{tag_path}" ext:{clean_exts} {keyword}'.strip()
  ```
- 结果获取：直接读取匹配项的文件名、完整路径、文件大小（Bytes）、修改时间（FILETIME），并使用 Windows 系统图标缓存快速渲染对应的文件关联小图标。

#### 2. 原生 Windows 右键菜单模块 (`core/shell_menu.py`)
实现步骤如下：
```python
import ctypes
from ctypes import wintypes
import win32gui
import win32con
from win32com.shell import shell, shellcon

def show_native_context_menu(hwnd, file_path, pt_screen):
    """
    在指定屏幕坐标为目标文件弹出 Windows 原生资源管理器右键菜单
    """
    # 1. 获取文件的 PIDL
    pidl, flags = shell.SHParseDisplayName(file_path, 0)
    
    # 2. 获取父目录 IShellFolder 与相对子项 PIDL
    parent_folder, child_pidl = shell.SHBindToParent(pidl, shell.IID_IShellFolder)
    
    # 3. 获取 IContextMenu 接口
    context_menu = parent_folder.GetUIObjectOf(
        hwnd, [child_pidl], shell.IID_IContextMenu, 0
    )
    
    # 4. 创建 Win32 弹出菜单并填充 Shell 项
    hmenu = win32gui.CreatePopupMenu()
    context_menu.QueryContextMenu(
        hmenu, 0, 1, 0x7FFF, 
        shellcon.CMF_NORMAL | shellcon.CMF_EXPLORE
    )
    
    # 5. 弹出菜单并等待用户选取指令
    cmd_id = win32gui.TrackPopupMenu(
        hmenu,
        win32con.TPM_LEFTALIGN | win32con.TPM_RETURNCMD | win32con.TPM_RIGHTBUTTON,
        pt_screen.x(), pt_screen.y(), 0, hwnd, None
    )
    
    # 6. 若用户点击了菜单中的某一项，委托 IContextMenu 执行该命令
    if cmd_id > 0:
        invoke_info = (
            0,                     # cbSize
            0,                     # fMask
            hwnd,                  # hwnd
            cmd_id - 1,            # lpVerb (ID 偏移)
            None,                  # lpParameters
            None,                  # lpDirectory
            win32con.SW_SHOWNORMAL,# nShow
            0, 0                   # dwHotKey, hIcon
        )
        context_menu.InvokeCommand(invoke_info)
        
    win32gui.DestroyMenu(hmenu)
```

#### 3. 全局热键模块 (`core/hotkey.py`)
- 在主窗口初始化时调用 `win32gui.RegisterHotKey(hwnd, HOTKEY_ID, MOD_CONTROL | MOD_SHIFT, ord('F'))`。
- 在 PySide 主窗口重写 `nativeEvent(self, eventType, message)`：
  ```python
  if message.message == win32con.WM_HOTKEY and message.wParam == HOTKEY_ID:
      self.activate_and_show()
      return True, 0
  ```
- 激活行为：如果窗口被隐藏在托盘或处于非前台，调用 `ShowWindow(SW_RESTORE)`、`SetForegroundWindow`，使搜索框处于编辑状态并全选现有文字，实现“即呼即用”。

---

## 4. 项目工程目录组织

```text
everything_filter_tool/
├── config.json              # 默认与用户标签配置文件
├── requirements.txt         # 核心依赖 (PySide6, pywin32)
├── run.bat                  # 一键启动脚本（检查/安装依赖并启动）
├── build_exe.bat            # 一键打包脚本（打包成独立单文件 EXE）
├── main.py                  # 主程序入口
├── core/
│   ├── __init__.py
│   ├── everything_client.py # Everything IPC 接口封装
│   ├── shell_menu.py        # 原生 Windows IContextMenu 菜单
│   ├── hotkey.py            # 全局 Win32 热键与消息处理
│   └── config_manager.py    # 配置管理与读写
└── ui/
    ├── __init__.py
    ├── main_window.py       # 主界面容器（窗口生命周期、托盘联动）
    ├── tag_bar.py           # 顶部胶囊标签栏与快捷键切换
    ├── search_bar.py        # 搜索输入框组件（支持防抖检索）
    ├── result_table.py      # 结果列表视图（图标提取、双击/右键事件）
    ├── tag_dialog.py        # 标签编辑与添加对话框
    └── styles.py            # QSS 扁平化美化样式
```

---

## 5. 部署、运行与打包规范

### 5.1 极速启动脚本 (`run.bat`)
用于本地开发与日常直接运行，包含环境校验：
```bat
@echo off
chcp 65001 >nul
title Everything 筛选工具
cd /d "%~dp0"

echo [1/2] 正在检查 Python 依赖...
python -m pip install -q PySide6 pywin32

echo [2/2] 正在启动应用...
python main.py
```

### 5.2 独立免安装打包脚本 (`build_exe.bat`)
使用 PyInstaller 打包为单文件便携 `.exe`，便于跨机器分发，脱离 Python 环境运行：
```bat
@echo off
chcp 65001 >nul
title 构建便携版可执行程序
cd /d "%~dp0"

python -m pip install -q pyinstaller
pyinstaller --noconsole --onefile ^
    --name="EverythingFilter" ^
    --icon="assets/app.ico" ^
    --add-data="config.json;." ^
    main.py

echo.
echo 构建完成！可执行文件位于 dist/EverythingFilter.exe
pause
```

---

## 6. 验证方案与验收标准

| 序号 | 测试用例 | 预期结果 |
| :--- | :--- | :--- |
| **1** | **标签定义与持久化** | 点击「+」添加新标签（如指定 `d:\data\m1_game_01_bak\scripts` 与 `*.lua`），保存后重启软件，新标签依然生效保存在 `config.json` 中。 |
| **2** | **标签快速切换** | 按下 `Alt+1`、`Alt+2` 或点击对应标签胶囊，表格在 10 毫秒内瞬间切换显示该目录符合后缀的所有文件。 |
| **3** | **实时关键字过滤** | 在搜索框键入字符，列表实时按 Everything 规则过滤出包含关键词的文件。 |
| **4** | **全局快捷键呼出** | 切到其他软件（如浏览器或编辑器），按 `Ctrl + Shift + F`，筛选窗口立即置顶居中并聚焦搜索框。 |
| **5** | **窗口托盘联动** | 按 `Esc` 或点右上角 `X` 按钮，窗口消失并常驻托盘，双击托盘图标或再次按热键可重新呼出。 |
| **6** | **原生右键菜单** | 在列表任一文件上右键，完整显示 Windows 资源管理器原生右键菜单（支持 7-Zip、VSCode 打开方式、属性等），点击相应操作能正常执行。 |
| **7** | **双击与回车操作** | 双击项直接调用默认程序打开；按 `Ctrl + 回车` 立即打开资源管理器并高亮选中该文件。 |
