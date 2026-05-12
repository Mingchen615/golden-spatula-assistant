# 金铲铲助手 (Golden Spatula Assistant)

基于AI屏幕识别与阵容推荐的 **金铲铲之战** 辅助工具，适配腾讯手游助手窗口。

## 功能特点

- **窗口自动识别** - 自动检测腾讯手游助手及常见模拟器窗口
- **屏幕实时监控** - 定时截取游戏画面，分析当前状态
- **金币/等级识别** - OCR识别当前金币数量和玩家等级
- **阵容智能推荐** - 基于当前局面推荐最优阵容搭配
- **半透明悬浮窗** - 不遮挡游戏视野，随时查看推荐
- **快捷键操作** - 全局快捷键控制，游戏内随时调用
- **赛季数据更新** - 支持S17星神赛季阵容数据

## 系统要求

- Windows 10 或更高版本
- Python 3.8+ (推荐 3.10)
- 4GB+ 内存
- 1GB+ 硬盘空间
- NVIDIA RTX 5060 Ti (可选，用于GPU加速)

## 快速开始

### 1. 安装依赖

双击运行 `install.bat`，或手动安装：

```bash
pip install -r requirements.txt
```

### 2. 安装 Tesseract OCR

1. 下载：https://github.com/UB-Mannheim/tesseract/wiki
2. 安装后添加到系统 PATH
3. 或设置环境变量 `TESSERACT_PATH`

### 3. 运行程序

```bash
# 方式1：双击 start.bat
# 方式2：命令行运行
python golden_spatula_assistant.py
```

**注意**：建议以管理员身份运行

## 使用说明

### 首次设置

1. 打开金铲铲之战游戏，进入对局
2. 运行金铲铲助手
3. 程序会自动检测游戏窗口
4. 点击"开始监控"按钮

### 界面说明

- **总览** - 显示当前金币、等级、羁绊状态
- **阵容推荐** - 显示推荐阵容列表，点击查看详情
- **设置** - 调整监控间隔、窗口选择等

### 快捷键

| 快捷键 | 功能 |
|--------|------|
| F9 | 开始/停止监控 |
| F10 | 刷新推荐 |
| F11 | 显示/隐藏窗口 |

### 阵容推荐逻辑

程序会根据以下因素推荐阵容：
- 当前玩家等级
- 当前金币数量
- 阵容难度和强度评分

## 目录结构

```
GoldenSpatulaAssistant/
├── golden_spatula_assistant.py  # 主程序
├── requirements.txt             # 依赖列表
├── install.bat                  # 安装脚本
├── start.bat                    # 启动脚本
├── README.md                    # 说明文档
├── config/
│   └── settings.json            # 配置文件
├── data/
│   ├── compositions.json        # 阵容数据
│   └── heroes.json              # 英雄数据
├── icons/                       # 图标资源
└── logs/                        # 日志文件
```

## 数据更新

### 更新阵容数据

编辑 `data/compositions.json`：

```json
{
    "name": "阵容名称",
    "level": 8,
    "core_units": ["英雄1", "英雄2"],
    "traits": {"羁绊名": 数量},
    "items": ["装备1", "装备2"],
    "carry": "主C",
    "tank": "前排",
    "rating": 9,
    "difficulty": "medium"
}
```

### 更新英雄数据

编辑 `data/heroes.json`

## 常见问题

### Q: 窗口检测失败？
A: 确保游戏窗口处于前台，或在设置中手动选择窗口

### Q: OCR识别不准？
A: 
1. 确保 Tesseract OCR 已安装
2. 在设置中调整监控间隔
3. 确保游戏画面清晰

### Q: 悬浮窗无法置顶？
A: 尝试以管理员身份运行程序

### Q: Python 版本不兼容？
A: 推荐使用 Python 3.8-3.10

## 免责声明

- 本工具仅供学习交流
- 请勿用于违规操作
- 作者不对使用后果负责

## 更新日志

### v1.0 (2025-01-15)
- 初始版本
- 支持窗口截图和OCR识别
- 内置S17星神赛季阵容数据
- PyQt5半透明悬浮窗UI

## 联系方式

如有问题或建议，请提交 Issue
