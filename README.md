# Everything 快搜 (Quick Search)

基于 [Voidtools Everything](https://www.voidtools.com/) 的 Windows 轻量化文件筛选工具：为常用目录配置「标签」，一键切换目录 + 文件类型过滤，实时搜索、原生右键菜单，全程键盘操作。

![Python](https://img.shields.io/badge/Python-3.9%2B-blue)
![PySide6](https://img.shields.io/badge/GUI-PySide6-green)
![Platform](https://img.shields.io/badge/Platform-Windows-lightgrey)

## 功能特性

- **标签预设**：为项目目录绑定名称、路径、扩展名过滤（如 `*.lua;*.py`）与默认排序，持久化到 `config.json`
- **标签即时切换**：`Alt + 1` ~ `Alt + 9` 秒级切换，切标签后自动按路径 + 类型刷新结果
- **全局热键常驻**：默认 `Ctrl + Shift + F` 唤起，`Esc` 自动隐藏到系统托盘，不占任务栏
- **原生右键菜单**：通过 Windows Shell `IContextMenu` 接口调用真实系统右键菜单，兼容 7-Zip、TortoiseGit/SVN、VS Code 等 Shell 扩展
- **快捷操作**：回车打开文件、`Ctrl + 回车` 在资源管理器中定位、双击打开
- **高性能搜索**：直接调用 Everything SDK（`Everything64.dll` / `Everything32.dll`），支持 Everything 原生搜索语法

## 环境要求

- Windows 10 / 11
- 已安装并**正在运行** [Everything](https://www.voidtools.com/downloads/)（本工具通过 Everything SDK 查询其索引）
- Python 3.9+（仅源码运行需要；打包后的 EXE 无需 Python）

## 快速开始

```bat
git clone <this-repo-url>
cd quick_search

:: 首次运行前准备配置文件（也可跳过，程序会自动生成默认配置）
copy config.example.json config.json

:: 安装依赖并启动
run.bat
```

或手动执行：

```bat
python -m pip install -r requirements.txt
python main.py
```

## 打包为单文件 EXE

```bat
build_exe.bat
```

产物位于 `dist\EverythingQuickSearch.exe`，绿色免安装。打包前请确保根目录存在 `config.json`（可由 `config.example.json` 复制）。

## 使用说明

| 操作 | 快捷键 |
| --- | --- |
| 唤起 / 隐藏窗口 | `Ctrl + Shift + F` / `Esc` |
| 切换标签 | `Alt + 1` ~ `Alt + 9` |
| 打开选中文件 | `Enter` / 双击 |
| 在资源管理器中定位 | `Ctrl + Enter` |
| 焦点在列表与搜索框间切换 | `↑` / `↓` |

## 项目结构

```
quick_search/
├── main.py                     # 程序入口：全局热键、托盘、启动流程
├── core/
│   ├── config_manager.py       # config.json 读写与默认配置
│   ├── everything_client.py    # Everything SDK 封装与查询
│   ├── hotkey.py               # 全局热键注册
│   ├── logger.py               # 日志（app.log）
│   └── shell_menu.py           # Windows 原生右键菜单
├── ui/
│   ├── main_window.py          # 主窗口与业务编排
│   ├── search_bar.py           # 搜索框
│   ├── result_table.py         # 结果表格
│   ├── tag_bar.py              # 标签侧边栏
│   ├── tag_dialog.py           # 标签新增/编辑对话框
│   └── styles.py               # QSS 样式
├── assets/                     # 图标资源
├── Everything64.dll            # Everything SDK（64 位）
├── Everything32.dll            # Everything SDK（32 位）
├── config.example.json         # 配置模板
├── EverythingQuickSearch.spec  # PyInstaller 配置
├── build_exe.bat               # 一键打包脚本
└── run.bat                     # 一键运行脚本
```

## 配置说明

配置保存于根目录 `config.json`（已加入 `.gitignore`，不随仓库分发）：

```json
{
  "hotkey": "Ctrl+Shift+F",
  "window": { "width": 980, "height": 640, "remember_position": true },
  "tags": [
    {
      "id": "tag_scripts",
      "name": "游戏脚本",
      "shortcut": "Alt+1",
      "path": "D:\\data\\project\\scripts",
      "extensions": "*.lua;*.py;*.bat",
      "default_sort": "modified_desc"
    }
  ]
}
```

- `extensions`：多条规则用分号或竖线分隔，如 `*.png;*.jpg` 或 `png|jpg`
- `default_sort`：`modified_desc`（修改时间倒序）、`name_asc`（名称升序）等
- 标签也可在界面中直接新增、修改、删除

## 技术方案

详细设计见 [Everything轻量化文件筛选工具技术方案.md](./Everything轻量化文件筛选工具技术方案.md)。

## 许可证

[MIT](./LICENSE)
