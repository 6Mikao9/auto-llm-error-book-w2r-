# wrong2right — AI 错题整理助手

> 毕业设计项目：基于**边缘-云端协同推理**（Edge-Cloud Collaborative Inference）的错题自动整理与归因系统。

## 项目简介

系统通过边缘端小模型（YOLO）进行实时检测，云端大模型（Qwen3-VL）完成精细识别与归因，结合 LSTM 时序预测能力，构建高效的错题采集、整理与复习闭环。

核心研究方向：

- **大小模型协同推理**：动态路由决策 + 知识蒸馏 + 级联推理 + 提前退出
- **边缘增量学习**：云端难例反馈持续优化 YOLO Detection Head
- **时序异常预测**：LSTM 预测设备故障，<1MB 模型边缘运行

## 目录结构

```
wrong2right/
├── docs/                # 项目文档
│   └── 产品需求/         # 产品需求文档（PRD）
├── .gitignore
└── README.md
```

> 代码模块将随开发进度逐步补充。

## 版本控制

- 仓库采用 Git 管理，默认分支为 `main`。
- 提交信息建议遵循 Conventional Commits 规范：
  - `feat:` 新功能
  - `fix:` Bug 修复
  - `docs:` 文档更新
  - `refactor:` 重构
  - `chore:` 构建/工具相关
- 模型权重、数据集、虚拟环境等已通过 `.gitignore` 忽略，**请勿提交大文件**。

## 快速开始

### 环境准备

```powershell
# 创建虚拟环境并安装依赖
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
```

### 配置 API Key

复制 `.env.example` 为 `.env`，填入你的大模型 API Key：

```
MLLM_API_KEY=sk-你的key
```

### 命令行使用

```powershell
# 识别错题并入库
.\.venv\Scripts\python.exe -m wrong2right.cli add 错题.jpg

# 查看错题统计
.\.venv\Scripts\python.exe -m wrong2right.cli stats

# 列出错题
.\.venv\Scripts\python.exe -m wrong2right.cli list

# 导出错题本 PDF
.\.venv\Scripts\python.exe -m wrong2right.cli export
```

### 图形界面

```powershell
.\.venv\Scripts\python.exe -m wrong2right.cli gui
```

功能：
- 左栏：按科目分组的错题列表
- 中栏：原图预览 + LaTeX 编辑器（可微调识别结果、改科目、加易错点标签）
- 右栏：PDF 实时预览
- 工具栏：导入图片 / 粘贴截图 / 编译预览 / 按科目导出 / 导出错题本
- 支持拖拽图片到窗口直接识别

## 成本估算

使用 qwen3.7-plus 模型（阿里云百炼 DashScope），定价：输入 2 元/百万Token、输出 8 元/百万Token（非思考模式）。

每张错题照片典型消耗：Prompt ~500 Token + 图片 ~2000-3000 Token + 输出 JSON ~800-4000 Token。

**单张照片成本**：1 道错题约 0.015-0.03 元，一页多道错题约 0.03-0.05 元。

> 阿里云百炼开通后 90 天内有 100 万 Token 免费额度，约可免费识别 300-500 张照片。
