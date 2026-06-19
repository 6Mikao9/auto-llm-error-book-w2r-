# wrong2right — AI 错题整理助手

> **拍照即整理，错题变 PDF。** 告别手抄公式，让大模型当你的错题抄写员。

## 为什么用 wrong2right？

备考最耗时的不是做题，而是**整理错题**。一道含积分、矩阵的错题，手抄公式+排版要 5-10 分钟，一晚上整理不了几道。wrong2right 把这个过程压缩到**3 秒**：

| 传统方式 | wrong2right |
|---------|-------------|
| 手抄题干、公式、配图 | 大模型自动抄写为标准 LaTeX |
| 手动裁剪配图、贴图 | bbox 自动裁剪，可手动修正 |
| 手动分类归档 | 自动识别科目/子科目/知识点 |
| 做对的题也抄进去了 | **只收录做错的题**（识别错误标记） |
| 一页一道题逐张拍 | **一页多题自动拆分** |
| 排版混乱、公式错位 | 本地 xelatex 编译，出版级排版 |
| 整理完不知道哪些没复习 | 一键导出未导出错题，打印即做 |

### 核心竞争力

1. **零手抄** — 大模型将图片中的印刷体文字、行内/独立公式、希腊字母完整抄写为 LaTeX，连填空符号都保留
2. **只收录错题** — 自动识别叉号/圈注/划线等错误标记（不限颜色），做对的题不收录，不浪费整理时间
3. **一页多题** — 一张照片含多道题时逐题拆分，分别识别科目和知识点
4. **配图智能裁剪** — 几何图/电路图/受力图按 bbox 裁剪，遵循 Qwen3.7-Plus 原生坐标规范，支持手动拖拽修正
5. **一键导出新错题** — 自动筛选未导出的错题生成 PDF，导出后标记，下次只导新增，直接拿去打印
6. **全程本地化** — 数据存在本地 SQLite，断网可浏览历史错题，隐私不外泄

## 项目简介

wrong2right 是一款面向考研（11408）考生的桌面端智能错题整理工具。只需**手机拍照 → 微信发送到电脑 → 拖入软件**，即可自动完成错题识别、公式抄写、配图裁剪和 PDF 导出，全程尽量零人工干预。

### 技术特点

- **Qwen3.7-Plus 原生 bbox 规范**：0-1000 归一化坐标 + LANCZOS 正方形拉伸 + 32像素对齐 + 接口级像素锁定
- **增量模型开发**：分 4 个增量逐步交付（核心闭环 → 存储管理 → GUI → 自动化）
- **线程安全**：SQLite 跨线程访问 + QThread 异步处理，多图导入不卡顿
- **NVIDIA 风格深色 UI**：三页 Tab 布局（导入/错题库/导出），全局 QSS 样式表

## 截图

> 待补充

## 快速开始

### 环境要求

- Python 3.10+
- TeX Live 2025（或 MiKTeX）— 用于 LaTeX 编译
- 阿里云百炼 API Key（[获取地址](https://dashscope.console.aliyun.com)）

### 安装

```powershell
# 克隆项目
git clone <仓库地址>
cd wrong2right

# 创建虚拟环境并安装依赖
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
```

### 配置

1. 复制 `.env.example` 为 `.env`，填入 API Key：

```
MLLM_API_KEY=sk-你的key
```

2. 按需修改 `config.json`（图像预处理策略、模型、分辨率等，文件内有注释说明）：

```json
{
  "image": {
    "mode": "default",       // default=省钱 / square=精度高 / square_lite=折中
    "resolution": 1280       // 正方形边长，32的倍数
  }
}
```

### 启动

**图形界面**（推荐）：

```powershell
.\.venv\Scripts\python.exe -m wrong2right.cli gui
```

或双击桌面快捷方式 / 项目根目录的 `启动错题助手.vbs`。

**命令行**：

```powershell
# 识别错题并入库
.\.venv\Scripts\python.exe -m wrong2right.cli add 错题.jpg

# 查看统计
.\.venv\Scripts\python.exe -m wrong2right.cli stats

# 列出错题
.\.venv\Scripts\python.exe -m wrong2right.cli list

# 一键导出未导出的新错题
.\.venv\Scripts\python.exe -m wrong2right.cli export-new 数学

# 导出全部错题
.\.venv\Scripts\python.exe -m wrong2right.cli export

# 收藏/删除
.\.venv\Scripts\python.exe -m wrong2right.cli favorite <id>
.\.venv\Scripts\python.exe -m wrong2right.cli delete <id>
```

## 使用流程

```
手机拍照错题 → 微信文件传输助手发送到电脑 → 拖入软件导入页
                                                    ↓
                                    大模型自动识别（科目/公式/配图/知识点）
                                                    ↓
                                    错题库页浏览/编辑/收藏/筛选
                                                    ↓
                                    导出页勾选 → 一键生成 PDF → 拖拽副本到桌面
```

## 功能详解

### 📥 导入页

- 拖拽图片 / Ctrl+V 粘贴截图 / 文件选择
- 多图排队并发识别，进度条实时显示
- 自动识别错误标记，只收录做错的题
- 一页多题分别收录

### 📚 错题库页

- **筛选**：科目 / 子科目 / 仅收藏 / 仅未导出 / 关键词搜索 / 日期范围
- **详情编辑**：原图预览 + LaTeX 编辑器 + 科目/子科目/知识点修改
- **配图管理**：hover 预览配图 / 手动裁剪原图 / 删除配图
- **批量操作**：多选后批量收藏/删除

### 📄 导出页

- 错题勾选列表（自由选择）
- 快捷按钮：全选 / 取消全选 / 选中未导出
- 筛选：科目 / 仅未导出 / 日期范围
- PDF 自动存入 `data/exports/`，无需选路径
- 导出历史列表，**拖拽到桌面即可复制副本**
- 右侧 PDF 实时预览
- 导出后自动标记，下次只导新增

### 快捷键

| 快捷键 | 功能 |
|--------|------|
| Ctrl+1/2/3 | 切换导入/错题库/导出页 |
| Ctrl+V | 粘贴截图导入 |
| F5 | 刷新 |

## 成本估算

使用 qwen3.7-plus（阿里云百炼），定价：输入 2 元/百万Token、输出 8 元/百万Token。

| 图像模式 | 图片Token | 单张成本 | 3元处理量 | 适用场景 |
|---------|----------|---------|----------|---------|
| default | ~1600 | ~0.01元 | ~300张 | 日常使用，成本优先 |
| square_lite | ~1600 | ~0.015元 | ~200张 | 需要配图裁剪 |
| square | ~6400 | ~0.03元 | ~100张 | 最高精度配图裁剪 |

> 阿里云百炼开通后 90 天内有 100 万 Token 免费额度，约可免费识别 300-500 张照片。

## 项目结构

```
wrong2right/
├── src/wrong2right/
│   ├── cli.py              # 命令行入口
│   ├── config.py           # 配置加载(.env + config.json)
│   ├── pipeline.py         # 流水线编排
│   ├── logging_config.py   # 运行日志
│   ├── core/
│   │   ├── models.py       # 数据模型(Problem/Subject/ExtractionResult)
│   │   └── storage.py      # SQLite存储层(线程安全)
│   ├── mllm/
│   │   ├── extractor.py    # 多模态大模型提取+图像预处理
│   │   └── prompt.py       # 结构化Prompt模板
│   ├── image/
│   │   └── cropper.py      # 配图裁剪(Qwen3.7-Plus原生bbox规范)
│   ├── latex/
│   │   ├── assembler.py    # .tex文档组装+特殊字符清理
│   │   ├── compiler.py     # xelatex编译
│   │   └── templates/      # LaTeX导言区模板
│   └── gui/
│       ├── app.py          # GUI入口+全局QSS样式(NVIDIA配色)
│       ├── main_window.py  # 主窗口(三页Tab)
│       ├── workers.py      # 异步Worker(QThread)
│       ├── crop_dialog.py  # 交互式裁剪对话框
│       └── pages/
│           ├── import_page.py   # 导入页
│           ├── library_page.py  # 错题库页
│           └── export_page.py   # 导出页
├── docs/                   # 设计文档
├── config.json             # 配置文件(含注释)
├── .env                    # API Key(不入库)
├── pyproject.toml          # 项目配置
└── 启动错题助手.vbs        # Windows一键启动脚本
```

## 版本控制

- Git 管理，默认分支 `main`
- 遵循 Conventional Commits：`feat:` / `fix:` / `docs:` / `refactor:` / `chore:` / `style:`
- 模型权重、数据集、虚拟环境等已 `.gitignore` 忽略

## 日志与排错

运行日志位于 `data/logs/app.log`，记录 DEBUG 级别完整信息（含大模型原始返回、裁剪坐标、编译错误等）。遇到问题时查看日志末尾即可定位。

## 技术栈

| 层 | 技术 |
|----|------|
| 语言 | Python 3.11 |
| GUI | PySide6 6.8.3（Qt6） |
| 大模型 | qwen3.7-plus（阿里云百炼 DashScope） |
| 图像处理 | Pillow |
| LaTeX 编译 | xelatex（TeX Live 2025） |
| 存储 | SQLite（标准库 sqlite3，线程安全） |
| 数据校验 | pydantic v2 |
| 配置 | python-dotenv + JSON |

## License

个人项目，未开源。
