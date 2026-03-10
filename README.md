# gInk PyQt5 重构版

> 原项目：[geovens/gInk](https://github.com/geovens/gInk) — C# / Windows Forms  
> 本版本：Python 3.8+ / PyQt5 跨平台重构

---

## 项目概述

gInk 是一款轻量级屏幕标注工具，可在屏幕上直接绘画，适用于演示、教学、协作场景。
本重构版保留了原版的核心设计理念，并将技术栈迁移至 Python/PyQt5，实现跨平台支持。

---

## 架构分析（原版 C#）

```
gInk (C# / Windows Forms)
├── Root.cs              # 核心控制器：系统托盘、状态管理、组件协调
├── MainForm.cs          # 全屏透明绘图窗口（WS_EX_LAYERED + Microsoft Ink API）
├── FormDrawingToolbar   # 浮动工具栏（可拖拽）
├── Configs.cs           # 应用配置 + 5个可配置画笔
├── HotKey.cs            # 全局热键注册（RegisterHotKey Win32 API）
├── FormOptions.cs       # 设置对话框
├── Program.cs           # 入口点 + 崩溃处理
└── bin/config.ini       # INI 配置持久化
```

**核心设计模式：**
- `Root` 类作为中心控制器，协调所有子系统
- 画笔 = 颜色 + 宽度 + 透明度 的命名预设（非每次单独调节）
- 透明叠加层 + Windows 消息钩子实现鼠标穿透
- INI 文件持久化配置

---

## 本版本架构（Python / PyQt5）

```
gink_pyqt5/
├── main.py              # 入口点，依赖检查，QApplication 初始化
├── app_controller.py    # Root 类等价物：系统托盘、热键、生命周期管理
├── drawing_canvas.py    # 全屏透明绘图 QWidget（贝塞尔笔触 + 压感支持）
├── toolbar.py           # 浮动工具栏（玻璃态 UI + 拖拽）
├── options_dialog.py    # 多标签设置对话框
├── models.py            # 数据模型：PenConfig、Stroke、AppSettings
├── config_manager.py    # INI 配置读写（configparser）
└── requirements.txt
```

**架构映射对比：**

| 原版 C# | 本版 Python/PyQt5 | 说明 |
|---------|-------------------|------|
| `Root.cs` | `AppController` | 中心控制器 |
| `MainForm.cs` | `DrawingCanvas` | 透明绘图层 |
| `FormDrawingToolbar` | `Toolbar` | 浮动工具栏 |
| `Configs.cs` | `models.py` + `config_manager.py` | 配置模型 + 持久化 |
| `HotKey.cs` | `keyboard` 库 | 全局热键 |
| `FormOptions.cs` | `OptionsDialog` | 设置 UI |
| Windows Ink API | QPainter + QPainterPath | 平滑贝塞尔笔触 |
| WS_EX_TRANSPARENT | ctypes (Win) / WA_TransparentForMouseEvents | 鼠标穿透 |

---

## 安装与运行

### Windows

```bash
# 安装依赖
pip install PyQt5 keyboard

# 运行
python main.py

# 打包exe
python build_exe.py
```

### macOS

```bash
# 安装依赖 (keyboard 库在 macOS 可选，需要 root 权限)
pip install PyQt5

# 运行
python main.py

# 打包 .app
chmod +x build_mac.sh
./build_mac.sh

# 或使用 Python 脚本
python build_mac.py
```

**注意**: macOS 上全局热键需要 root 权限，建议通过菜单栏图标启动绘图。

---

## 功能列表

| 功能 | Windows | macOS | Linux |
|------|---------|-------|-------|
| 全屏透明绘图叠加层 | ✅ | ✅ | ✅ |
| 5 个可配置画笔（颜色/宽度/透明度） | ✅ | ✅ | ✅ |
| 橡皮擦模式 | ✅ | ✅ | ✅ |
| 撤销 / 重做 | ✅ | ✅ | ✅ |
| 清除全部 | ✅ | ✅ | ✅ |
| 鼠标穿透模式 | ✅ (原生) | ⚠️ (有限支持) | ⚠️ (有限支持) |
| 截图保存 + 复制到剪贴板 | ✅ | ✅ | ✅ |
| 系统托盘图标 | ✅ | ✅ | ✅ |
| 全局热键 | ✅ | ⚠️ (需root) | ✅ |
| 数位板压感支持 | ✅ | ✅ | ✅ |
| 平滑贝塞尔笔触 | ✅ | ✅ | ✅ |
| INI 配置持久化 | ✅ | ✅ | ✅ |
| 设置对话框 | ✅ | ✅ | ✅ |
| 多显示器支持 | ✅ | ✅ | ✅ |

---

## 默认快捷键

| 快捷键 | 功能 |
|--------|------|
| `Ctrl+Alt+G` | 开启 / 关闭绘图 |
| `Ctrl+Z` | 撤销 |
| `ESC` (工具栏按钮) | 退出绘图 |

---

## 技术说明

### 透明叠加层实现
```python
# PyQt5 透明无边框窗口
self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
self.setAttribute(Qt.WA_TranslucentBackground, True)
```

### 鼠标穿透（Windows）
```python
import ctypes
WS_EX_TRANSPARENT = 0x00000020
hwnd = int(self.winId())
style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
style |= WS_EX_TRANSPARENT
ctypes.windll.user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style)
```

### 平滑笔触
使用 `QPainterPath` + 中点贝塞尔曲线，将鼠标采样点连接为平滑曲线，
避免锯齿折线效果，效果接近原版 Microsoft Ink API 渲染质量。

---

## License

MIT — 遵循原项目 gInk 许可证
