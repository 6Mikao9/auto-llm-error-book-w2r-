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

> 待代码模块建立后补充。
