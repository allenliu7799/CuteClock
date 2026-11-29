# CuteClock · 番茄桌面时钟

一个 Windows 桌面小挂件：**10cm × 5cm 的胖番茄**，圆角外部全透明，浮在其他窗口之上。

双击可设定 10 / 15 / 20 / 25 / 30 分钟倒计时，到点后窗口放大两倍连弹三次提醒你，
然后留在最上层等你处理；不想挡工作时右键一键沉到所有窗口下面。

![截图](screenshot.png)

## 特性

| 能力 | 说明 |
|---|---|
| 番茄钟面 | 波浪果形 + 5 瓣沟 + 顶部绿蒂，窗口外部透明，无边框、无任务栏图标 |
| 倒计时 | 双击弹出下拉框选 10/15/20/25/30 分钟，顶部进度条 + 底部剩余时间 |
| 到点提醒 | 以自身中心放大 **2 倍**再缩回，连续 **3 次**（约 1.7 秒），全程置顶 |
| 置于最底层 | 右键勾选后沉到桌面，不遮挡任何窗口；到点仍会自动浮起 |
| 拖动 / 记忆 | 左键拖动改位置，位置和沉底状态写入配置，下次启动照旧 |
| 单实例 | 重复启动不会开出第二个；再次双击图标可把沉底中的时钟叫回最上层 |
| 开机自启 | 右键菜单勾选即可（写入用户启动目录） |

## 运行要求

- Windows 10 / 11
- Python 3.11+（**只用标准库 tkinter，无需 pip 安装任何东西**）

> 如果目标机器没装 Python，见下文「打包成 exe」。

## 快速开始

```bat
git clone https://github.com/alllenliu7799/CuteClock.git
cd CuteClock
```

然后任选一种启动方式：

- 双击 `start_clock.vbs`（推荐，无控制台窗口）
- 或命令行运行 `pythonw cute_clock.pyw`

想放到桌面固定用，可右键 `start_clock.vbs` → 「发送到」→ 桌面快捷方式，
再在快捷方式属性里把图标换成 `icon.ico`。

## 操作说明

| 操作 | 效果 |
|---|---|
| 左键拖动 | 移动位置（自动记忆） |
| **双击** | 弹出时间下拉框（10/15/20/25/30 分钟） |
| 右键 | 菜单：立刻试一次 / 定时… / 取消定时 / 置于最底层 / 开机自动启动 / 退出 |
| 再次双击桌面图标 | 时钟已沉底被遮住时，把它叫回最上层 |

## 可调参数

打开 `cute_clock.pyw`，文件顶部常量：

| 常量 | 含义 | 默认 |
|---|---|---|
| `W_CM` / `H_CM` | 时钟物理尺寸（厘米） | `10.0` / `5.0` |
| `TIMER_OPTIONS` | 下拉框可选项（分钟） | `(10, 15, 20, 25, 30)` |
| `PULSE_ZOOM` | 到点放大的倍数 | `2.0` |
| `PULSE_TIMES` | 连续放大几次 | `3` |
| `PULSE_PERIOD` | 单次放大+缩回耗时（秒） | `0.56` |

番茄形状在 `tomato_geom()` / `tomato_pts()`：

- `tomato_geom()` 返回的 `rx` 决定果实宽度占比（默认 `w * 0.405`，改小更圆、左右透明区更宽）
- `tomato_pts()` 的 `lobe` 是瓣沟深度，`sq` 是圆润度（越大越接近方枕）

## 目录结构

```
CuteClock/
├── cute_clock.pyw    # 主程序（纯标准库，约 900 行）
├── start_clock.vbs   # 静默启动器
├── make_icon.py      # 生成 icon.ico 的脚本
├── icon.ico          # 图标
├── screenshot.png    # 截图
└── README.md
```

## 配置与日志

- 配置：`%APPDATA%\CuteClock\config.json`（窗口位置、沉底状态）
- 异常日志：`%APPDATA%\CuteClock\error.log`（程序启动不了时看这里）

## 常见问题

**双击图标没反应？**
先看屏幕右下角；再看 `%APPDATA%\CuteClock\error.log`。若已在运行，程序会静默退出（单实例保护）。

**放在别的显示器 / 改过缩放比例，尺寸变了？**
程序启动时读取系统 DPI 换算像素，比例改动后重开即可。

**打包成 exe 发给没装 Python 的人**

```bat
pip install pyinstaller
pyinstaller -F -w -i icon.ico --name CuteClock cute_clock.pyw
```

产物在 `dist\CuteClock.exe`，双击即用，不需要 Python 环境。

## 许可

MIT，见 [LICENSE](LICENSE)。
