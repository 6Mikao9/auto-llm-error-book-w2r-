# AI错题整理助手 — 产品需求文档（PRD）

> 版本：v0.2 | 日期：2026-06-19 | 作者：个人自用工具，基于调研与实际需求迭代

---

## 一、产品概述

### 1.1 产品定位

「AI错题整理助手」是一款个人自用的Windows桌面端工具，利用多模态大模型（通过API-Key调用）自动识别试卷/练习册中的错题（以叉号"×"为标记），让模型将题目文字以正确的LaTeX格式"抄写"输出（公式、符号、排版全部LaTeX化），同时裁剪题目中的配图（几何图、电路图、化学结构图等），最终将LaTeX文字+配图组合为结构化的 `.tex` 文件，编译生成可打印的PDF文档。核心价值在于让多模态模型代替手动抄录题目文字，同时智能分离配图，输出排版精致的LaTeX文档供打印重做。

### 1.2 使用场景

考研备考中，刷真题和模拟卷后需要整理错题。错题来源包括纸质试卷扫描件、微信同学分享的PDF截图、网课PDF打印件等。整理流程的理想终态是：一份排版整洁的LaTeX编译PDF，题目文字由模型抄写为LaTeX（公式可编辑），配图作为裁剪图片嵌入，打印后即可纸笔重做。

### 1.3 核心痛点

- **手动抄录耗时**：考研题目大量含数学公式（积分、矩阵、极限等），手抄一遍30~60分钟，且公式极易抄错。LaTeX排版虽然美观，但手动从图片逐字翻译成LaTeX更是噩梦级耗时。
- **配图无法文字化**：几何图、电路图、分子结构等图形内容无法用LaTeX文字还原，必须裁剪保留原图。
- **现有工具无LaTeX输出**：市面上的错题工具（试卷帮、拍试卷等）全是Word/PDF输出，公式要么变成乱码要么以图片形式嵌入（不可编辑），无法满足LaTeX用户的需求。
- **微信图片导入困难**：微信PC版拖拽图片仅触发剪贴板复制而非生成文件，现有工具未适配此场景。

### 1.4 产品愿景

**从微信截图或扫描件中，一键让AI抄写出LaTeX格式的题目文字，裁剪配图，自动编译生成排版精致的PDF，直接打印重做。**

---

## 二、竞品分析

### 2.1 现有错题工具功能矩阵

| 产品 | 平台 | 输出格式 | 公式处理 | 配图处理 | LaTeX支持 | 微信导入 | 批量处理 |
|------|------|---------|---------|---------|----------|---------|---------|
| 试卷帮 | 手机App | PDF/图片 | 图片嵌入(不可编辑) | 手动框选 | 不支持 | 不支持 | 不支持 |
| 拍试卷 | 手机App | Word/PDF | 图片嵌入(不可编辑) | 自动裁剪(粗略) | 不支持 | 不支持 | 批量上传 |
| 试卷星 | 手机App | Word/PDF | 图片嵌入/乱码 | 手动框选 | 不支持 | 不支持 | 不支持 |
| 小猿搜题 | 手机App | App内 | 无导出 | 题库匹配 | 不支持 | 不支持 | 不支持 |
| Smart Wrong Notebook | Web(Docker) | PDF/打印 | LaTeX实时预览 | 手动裁剪框选 | 部分(仅公式渲染) | 不支持 | 不支持 |
| 阿里CutQuestions API | 云API | 开发者自定 | 结构化题干 | 返回坐标框+子图 | 不直接提供 | 不适用 | 支持整页 |
| 腾讯云QuestionSplitOCR | 云API | 开发者自定 | 文字识别+坐标 | 切题图片Base64 | 不直接提供 | 不适用 | 支持整页 |

### 2.2 竞品共性缺陷

- **无一支持LaTeX输出**：所有现有工具的导出格式要么是Word（公式变图片或乱码），要么是PDF（不可编辑）。Smart Wrong Notebook虽然使用 `rehype-katex` 渲染公式，但仅限于Web预览而非导出为 `.tex` 源码。
- **公式处理灾难**：OCR类工具对数学公式的识别率极低，积分符号、矩阵括号、希腊字母等频繁出错或丢失，生成结果不可编辑。
- **配图与文字未分离**：要么整题裁剪为图片（公式不可编辑），要么OCR文字丢失配图区域，没有"文字LaTeX化+配图裁剪"的混合输出方案。

---

## 三、功能需求

### 3.1 功能架构总览

```
┌──────────────┐    ┌──────────────────────────────┐    ┌────────────────────┐
│  图片导入     │ →  │  AI识别：叉号检测 +           │ →  │  LaTeX组装 +       │
│  (Input)     │    │  LaTeX文字抄写 + 配图裁剪      │    │  编译导出 (Output) │
└──────────────┘    └──────────────────────────────┘    └────────────────────┘
```

核心环节从原来的"裁剪图片拼入Word"变为"LaTeX文字抄写+配图裁剪嵌入tex源码"。

### 3.2 P0级功能（必须实现）

#### 3.2.1 图片导入

**F01 微信截图剪贴板导入**

微信PC版拖拽图片不生成文件（仅触发剪贴板复制），采用剪贴板监听方案：

- 方案A（推荐）：监听系统剪贴板，用户从微信聊天框复制图片（Ctrl+C或右键复制）后，自动捕获剪贴板图像数据并添加到导入队列。使用 `clipboard-monitor` 库或 `win32clipboard` + PIL 组合实现。
- 方案B（补充）：提供"从剪贴板粘贴"按钮（快捷键 Ctrl+V），用户在微信复制图片后切换到本软件按Ctrl+V导入。
- 方案C（兼容）：支持拖拽本地图片文件（PNG/JPG/BMP）到软件窗口。

交互细节：
- 剪贴板监听默认开启，设置中可关闭（隐私考量）。
- 每次捕获新图片时在右侧"待处理队列"实时显示缩略图，附带来源标记。
- 剪贴板监听内置去重机制（相同图片hash不重复添加）。

**F02 批量文件导入**

- 支持一次性选择多个图片文件（PNG/JPG/JPEG/BMP/PDF），通过文件选择对话框或拖拽文件夹实现。
- PDF文件自动拆页，每页作为一张图片加入处理队列。
- 批量导入时显示进度条和文件计数。
- 导入完成后，所有图片以缩略图网格展示在"待处理队列"，支持拖拽排序。

**F03 截图工具集成**

- 内置简单截图功能（快捷键 Ctrl+Shift+A），截取屏幕上的题目区域。
- 截图完成后自动添加到处理队列，无需手动保存再导入。

#### 3.2.2 AI识别与结构化输出

**F04 错题自动识别（叉号/对号检测）**

这是产品的入口级功能——先判断哪些题是错题，再对错题进行深入处理。通过多模态大模型API实现：

- 输入：试卷/练习册整页图片
- 模型任务一：识别图片中所有题目的批改标记（×叉号=错误、√对号=正确、半对=部分正确），返回每道题的编号和批改标记类型。
- 输出格式（结构化JSON）：

```json
{
  "questions": [
    {
      "id": 1,
      "mark": "wrong",
      "mark_type": "×",
      "confidence": 0.95
    },
    {
      "id": 2,
      "mark": "correct",
      "mark_type": "√",
      "confidence": 0.97
    }
  ]
}
```

- 默认只提取 `mark == "wrong"` 的题目进行后续LaTeX抄写和裁剪处理。
- 对于 `mark == "half_correct"` 的题目，可选纳入处理（用户设置中配置）。

**F05 LaTeX文字抄写（核心功能）**

这是本产品与所有现有工具的核心差异点：让多模态模型将题目文字"抄写"为正确的LaTeX格式。

针对每道被识别为错题的题目（或用户手动选定的题目），将该题目区域的裁剪子图单独发送给多模态模型，Prompt要求模型：

1. 逐字识别题目的文字内容。
2. 将所有数学公式、符号、希腊字母等以正确的LaTeX语法输出（如积分用 `\int`，矩阵用 `\begin{bmatrix}`，极限用 `\lim`）。
3. 将题目结构（题干、选项、已知条件、求解目标等）以LaTeX的 `enumerate`、`itemize` 等环境组织。
4. 标注题目是否包含无法用LaTeX还原的配图（几何图、电路图、分子结构图等），若有配图则返回配图区域的坐标框。

输出格式：

```json
{
  "id": 1,
  "latex_text": "\\item 设函数 $f(x) = \\int_0^x e^{-t^2} dt$, 则 $f'(x) = $ \\\\\n\\begin{enumerate}\n\\item[(A)] $e^{-x^2}$ \n\\item[(B)] $-e^{-x^2}$ \n\\item[(C)] $2xe^{-x^2}$ \n\\item[(D)] $-2xe^{-x^2}$ \n\\end{enumerate}",
  "has_figure": true,
  "figure_bbox": [x1, y1, x2, y2],
  "figure_description": "电路图：三个电阻串联",
  "confidence": 0.92
}
```

关键质量要求：
- LaTeX公式必须语法正确且可编译，不允许 `\int`写成 `\int_` 或括号不匹配等低级错误。
- 公式排版需符合数学书写惯例（分数用 `\frac`而非 `/`，矩阵用 `bmatrix`而非手动排列）。
- 中文题目文字直接以UTF-8编码写入tex文件（配合 `ctexart`文档类）。
- 若模型对某些符号不确定，用 `{\\color{red} ?}` 标注，方便用户后续手动修正。

**F06 配图智能裁剪**

对于 `has_figure == true` 的题目，使用PIL/Pillow根据模型返回的坐标框裁剪原图中的配图区域：

- 裁剪策略：
  - 配图裁剪框需完整包含图形边界，不可截断。
  - 自动添加8px白色边距。
  - 裁剪后的配图保存为PNG格式（透明背景需求时可选PNG-alpha），存入项目目录的 `figures/` 子文件夹。
  - 配图命名规则：`{科目}_{日期}_{题号}_fig.png`，如 `math_20260619_q5_fig.png`。
- 裁剪结果在界面中展示预览，用户可微调裁剪框边界（四角拖拽缩放）。

**F07 人工校对与微调**

LaTeX抄写不可能100%准确（尤其是复杂公式），必须提供校对环节：

- 界面布局：左侧原图区域，中间LaTeX源码编辑器（支持语法高亮），右侧LaTeX实时编译预览。
- 校对操作：
  - 左图右码对照：用户对比原图与LaTeX渲染结果，检查公式是否抄写正确。
  - LaTeX源码可直接编辑修正：双击公式区域进入编辑模式，修改后实时预览刷新。
  - 配图裁剪预览：可微调裁剪框边界或手动框选遗漏的配图区域。
  - 删除误识别的题目、手动添加遗漏的错题。
  - 标记不确定处（红色标注）供后续手动修正。
- 校对完成后，点击"确认并组装tex文件"。

#### 3.2.3 LaTeX组装与编译导出

**F08 LaTeX文件组装**

将所有校对确认后的错题LaTeX文字+配图引用组装为完整的 `.tex` 文件：

- `.tex` 文件模板结构：

```latex
\documentclass[12pt,a4paper]{ctexart}
\usepackage{amsmath,amssymb,amsfonts}
\usepackage{graphicx}
\usepackage{geometry}
\geometry{top=2cm, bottom=2cm, left=2cm, right=2cm}
\usepackage{enumitem}
\usepackage{xcolor}

% 页眉页脚
\usepackage{fancyhdr}
\pagestyle{fancy}
\fancyhead[L]{错题整理}
\fancyhead[R]{%SUBJECT% — %DATE%}
\fancyfoot[C]{\thepage}

\title{错题整理 — %SUBJECT%}
\date{%DATE%}

\begin{document}
\maketitle

\begin{enumerate}[label=\textbf{第\arabic*题}]
%QUESTION_BLOCKS%
\end{enumerate}

\end{document}
```

- 每道错题的组装块模板：

```latex
% --- 题目文字 ---
\item %LATEX_TEXT%

% --- 配图（若有） ---
\begin{center}
\includegraphics[width=0.6\textwidth]{figures/%FIGURE_FILENAME%}
\end{center}

% --- 空白重做区域 ---
\vspace{3cm}
\hrule
\vspace{0.5cm}
```

- `%QUESTION_BLOCKS%` 由程序按题号顺序替换填充。
- 配图路径使用相对路径 `figures/xxx.png`，tex文件与figures目录同级。
- 可选配置：是否在每道题目下方留空白重做区域（默认开启，留3cm空白+分割线）。

**F09 LaTeX编译与PDF导出**

- 调用本地LaTeX环境（XeLaTeX，因 `ctexart` 需XeLaTeX编译）编译 `.tex` 文件生成PDF。
- 编译命令：`xelatex -interaction=nonstopmode output.tex`
- 编译失败时：
  - 捕获编译日志，定位错误行号并提示用户（如"第15行公式语法错误：`\frac`缺少右括号"）。
  - 自动尝试修复常见LaTeX错误（如缺失 `$`闭合、未转义的 `%`符号等）。
  - 最多重试编译2次，仍失败则弹出错误日志供用户手动修正。
- 编译成功后：
  - 自动打开PDF预览。
  - 可选一键打印（调用系统打印机）。

**F10 科目与标签管理**

- 每次导入图片时指定科目（数学/英语/政治/专业课等），科目作为预设下拉选项也支持自定义。
- 错题自动编号：按科目+日期编号，如 `math_20260619_q5`。
- 支持为错题添加知识点标签（如"线性代数-矩阵"、"阅读理解-主旨题"），标签可手动输入或从AI分析结果采纳。
- 科目和标签数据持久化存储（SQLite本地数据库）。

### 3.3 P1级功能（重要但非首批）

**F11 历史错题库**

- 所有处理过的错题保存到本地数据库（含LaTeX源码+配图路径+原图引用）。
- 支持按科目、日期、标签检索。
- "复习模式"：随机抽取若干错题重新组装tex文件，生成新PDF供二次重做。
- 标记掌握状态（未掌握/部分掌握/已掌握），已掌握题目默认不出现在复习文档中。

**F12 AI错因分析**

- 对每道错题可选调用大模型进行错因分析，输出：错误类型（计算错误/概念混淆/审题失误等）、涉及知识点、建议复习方向。
- 错因分析结果以LaTeX注释形式嵌入tex文件（不影响编译），同时在PDF中以灰色文字显示于题目下方。
- 此功能增加API调用成本，需用户主动触发而非默认执行。

**F13 图片预处理**

- 自动旋转校正歪斜扫描件。
- 图片增强（对比度、锐化）提升裁剪配图清晰度。
- 注意：不提供"去手写"功能，因为叉号标记是核心识别依据，擦除手写会丢失批改标记。

**F14 快捷键体系**

| 快捷键 | 功能 |
|--------|------|
| Ctrl+V | 从剪贴板粘贴图片 |
| Ctrl+Shift+A | 内置截图工具 |
| Ctrl+O | 批量导入文件 |
| Ctrl+E | 组装tex文件 |
| Ctrl+B | 编译PDF |
| Ctrl+P | 打印PDF |
| Ctrl+Z | 撤销裁剪框调整 |
| Space | 切换到下一张待处理图片 |
| Delete | 删除当前题目 |

**F15 模型切换与成本控制**

- 支持配置多个多模态模型API-Key：
  - 阿里云百炼 qwen3-vl-plus（均衡：输入1元/百万Token，识别+LaTeX抄写精度较高）
  - 阿里云百炼 qwen3-vl-max（高精度：输入1.6元/百万Token，复杂公式识别更准确）
  - 阿里云百炼 qwen-vl-ocr（极低成本：输入0.3元/百万Token，适合纯文字题OCR）
  - 阿里云百炼 CutQuestions API（公测免费1000次/天，专用于试卷切题+结构化）
  - 腾讯云 QuestionSplitOCR（试卷切题+坐标定位+子图Base64）
  - OpenAI GPT-4o（高精度，LaTeX输出质量最好但成本较高）
  - 其他兼容OpenAI API格式的模型（GLM-4V、DeepSeek-VL等）
- 显示预估API调用成本。
- 支持混合策略：先用低成本模型做叉号识别+文字OCR，再用高精度模型做LaTeX公式精修。

### 3.4 P2级功能（远期规划）

**F16 举一反三（变式题生成）**

- 对已确认的错题，可选调用大模型生成同知识点变式题目（以LaTeX格式输出）。
- 变式题附加在错题文档末尾，标注"变式练习"。

**F17 LaTeX模板自定义**

- 支持自定义 `.tex` 模板（页面大小、字体、边距、页眉页脚等），用户可选择紧凑版/宽松版/双栏版等预设模板。
- 模板文件存放于 `templates/` 目录，用户可手动编辑。

---

## 四、交互设计

### 4.1 主界面布局

三栏式布局：导航栏 | 工作区 | 待处理队列。工作区内嵌LaTeX编辑器+实时预览。

```
┌─────────┬────────────────────────────────────┬───────────────┐
│ 导航栏   │            工作区                   │  待处理队列    │
│         │                                    │               │
│ [科目]   │ ┌──────────────────────────────┐   │  [缩略图1]    │
│ [标签]   │ │  原图+标注框 (上方)           │   │  [缩略图2]    │
│ [历史]   │ └──────────────────────────────┘   │  [缩略图3]    │
│ [设置]   │                                    │               │
│         │ ┌─────────────┬────────────────┐   │               │
│         │ │LaTeX源码编辑│ 编译实时预览    │   │               │
│         │ │(语法高亮)   │ (PDF渲染)      │   │               │
│         │ └─────────────┴────────────────┘   │               │
│         │                                    │               │
│         │ [确认并组装tex]  [编译PDF]         │  [清空队列]    │
└─────────┴────────────────────────────────────┴───────────────┘
```

### 4.2 操作流程（用户视角）

**场景：从微信收到3页真题PDF截图，提取错题并打印重做**

1. **导入阶段**（10秒）：
   - 用户在微信PC版中，对第一页截图右键→复制图片。
   - 切换到本软件，剪贴板监听自动捕获图片，右侧队列出现缩略图1。
   - 重复复制第2页、第3页，队列中出现缩略图2和3。

2. **识别阶段**（20~40秒）：
   - 点击"开始识别"，软件依次将3张图片发送给多模态API。
   - 模型返回每张图片中所有题目的叉号/对号标记。
   - 工作区上方显示原图+标注框：红色框=错题，绿色框=正确题目。

3. **LaTeX抄写阶段**（每道错题5~15秒）：
   - 软件自动将每道错题的裁剪子图发送给模型进行LaTeX抄写。
   - 工作区中间左栏显示LaTeX源码，右栏显示编译实时预览。
   - 用户逐题对照原图与LaTeX渲染结果，检查公式是否抄写正确。
   - 发现第3题的 `\frac{dy}{dx}` 抄写为 `\frac{y}{x}`，手动修正源码。
   - 发现第8题裁剪框截断了电路图右侧，拖拽调整裁剪框。
   - 点击"确认并组装tex文件"。

4. **编译导出阶段**（5秒）：
   - 软件组装完整 `.tex` 文件，调用XeLaTeX编译生成PDF。
   - 自动打开PDF预览，可选一键打印。

**总耗时：约3~6分钟（对比手动抄录LaTeX需1~2小时）**

### 4.3 微信图片导入技术方案

详见上一版文档，核心结论不变：
- 首选：剪贴板监听+Ctrl+V粘贴（覆盖90%场景）。
- 辅助：本地文件拖拽（批量场景）。
- 进阶：微信图片目录监控（可选功能）。

### 4.4 个人自用工具的精简设计

相比面向大众的产品，自用工具的设计重心在于效率而非"上手门槛"，因此：

- 不需要"零配置启动"的过度简化——用户熟悉LaTeX和API-Key配置。
- 界面不追求华丽，追求信息密度和操作效率：左图+右码+实时预览的三栏对照是最重要的交互。
- LaTeX编译错误是常态而非异常——提供精确的错误定位和快速修正通道，而非试图"自动修复一切"。
- 成本控制是个人关注点——每次处理前显示预估费用，累计统计月度花费。

---

## 五、技术方案

### 5.1 技术架构选型

| 层级 | 技术选择 | 选型理由 |
|------|----------|----------|
| GUI框架 | PySide6（Qt for Python） | Python生态原生支持，拖拽/Drop事件处理成熟，剪贴板API完善（QClipboard），与Python后端无缝集成 |
| 多模态AI | 阿里云百炼API（主）+ 腾讯云OCR（辅） | 百炼提供从OCR专用到通用VL的完整梯度，CutQuestions API公测免费；腾讯云QuestionSplitOCR提供坐标定位+子图 |
| 图片裁剪 | Pillow（PIL） | Python标准图片处理库，根据坐标框裁剪配图 |
| LaTeX编辑器 | QPlainTextEdit + 语法高亮 | PySide6内置文本编辑组件，自定义LaTeX语法高亮规则 |
| LaTeX实时预览 | 调用XeLaTeX编译 + QPDFView渲染 | 每次源码修改后触发编译（可设为手动触发避免频繁编译），编译PDF用Qt内置PDF查看器展示 |
| LaTeX编译 | XeLaTeX（本地环境） | `ctexart`文档类需要XeLaTeX编译，用户本地已有LaTeX环境 |
| 本地存储 | SQLite | 轻量级嵌入式数据库 |
| 剪贴板监听 | clipboard-monitor / win32clipboard | 事件驱动架构+去重机制 |
| 截图工具 | PySide6 QScreen + QPixmap | Qt内置截图能力 |

### 5.2 AI识别与LaTeX抄写技术方案

核心任务分两层：

**第一层：叉号识别（入口筛选）**

将整页图片发送给多模态模型，Prompt要求识别批改标记并返回JSON。此任务相对简单，低成本模型即可胜任。

**第二层：LaTeX文字抄写+配图定位（核心输出）**

将单道错题的裁剪子图发送给高精度多模态模型，Prompt要求：

```
你是一个数学/理工科题目的LaTeX抄写专家。请仔细分析这张题目图片，完成以下任务：

1. 逐字识别题目的文字内容，将所有数学公式、符号、希腊字母等以正确的LaTeX语法输出。
   - 分数用 \frac{}{}，积分用 \int，极限用 \lim，矩阵用 \begin{bmatrix}...\end{bmatrix}
   - 希腊字母用 \alpha, \beta, \theta 等
   - 所有行内公式用 $...$，独立公式用 $$...$$
   - 中文文字直接以UTF-8编码写入
2. 将题目结构以LaTeX enumerate/itemize环境组织（题干、选项等）。
3. 判断题目是否包含无法用LaTeX还原的图形内容（几何图、电路图、化学结构图、函数图象等）。若有，返回配图区域的坐标框。
4. 以JSON格式返回结果：
{
  "latex_text": "...",      // 完整的LaTeX源码片段
  "has_figure": true/false,
  "figure_bbox": [x1,y1,x2,y2] | null,  // 配图坐标框（若有）
  "figure_description": "...",  // 配图简述（如"抛物线与直线交点图"）
  "confidence": 0.0~1.0    // LaTeX抄写置信度
}

关键要求：
- LaTeX必须语法正确且可编译，不允许括号不匹配、命令拼写错误等。
- 对不确定的符号，用 {\color{red} ?} 标注，而非猜测。
- 配图坐标需要精确，确保裁剪后图形完整不被截断。
```

**方案选择**：

- 简单文字题（纯选择题/填空题，公式少）：使用 qwen3-vl-flash（低成本0.15元/百万Token输入）。
- 含复杂公式的题（积分、矩阵、概率等）：使用 qwen3-vl-plus（1元/百万Token输入，LaTeX输出精度更高）。
- 含配图的题：先用 CutQuestions API 获取精确坐标框，再发送给VL模型做LaTeX抄写。

### 5.3 LaTeX编译方案

用户本地已有LaTeX环境（XeLaTeX），编译流程：

1. 程序组装 `.tex` 文件，保存到输出目录（如 `output/math_20260619.tex`）。
2. 配图裁剪保存到 `output/figures/` 子目录。
3. 调用命令 `xelatex -interaction=nonstopmode math_20260619.tex` 编译。
4. 检查编译日志，若失败则定位错误行号并提示。
5. 编译成功后生成 `math_20260619.pdf`，自动打开预览。

编译失败常见原因及自动修复策略：
- 缺失 `$` 闭合：自动检测并补全。
- 未转义的特殊字符（`%`、`&`、`#`）：自动转义为 `\%`、`\&`、`\#`。
- 图片文件路径错误：检查figures目录是否存在对应文件。
- 中文字符编码问题：确认XeLaTeX + ctexart配置正确。

最多自动修复+重试2次，仍失败则弹出日志供用户手动修正tex源码。

### 5.4 多模态模型API成本估算

以一张含8道题目的试卷图片为例（3道错题含复杂公式，1道含配图）：

| 处理步骤 | 模型 | 预估费用 |
|---------|------|---------|
| 整页叉号识别 | qwen3-vl-flash | ¥0.0005 |
| 2道简单文字题LaTeX抄写 | qwen3-vl-flash | ¥0.001 |
| 1道复杂公式题LaTeX抄写 | qwen3-vl-plus | ¥0.003 |
| 1道含配图题：坐标定位+LaTeX抄写 | CutQuestions + qwen3-vl-plus | ¥0（公测）+ ¥0.003 |
| **单张合计** | | **¥0.007** |

典型月度成本（50~100张试卷）：¥0.35~0.70，使用flash为主力模型可更低。远低于上一版Word方案的成本估算，因为LaTeX抄写只需处理错题而非全部题目。

---

## 六、数据模型

### 6.1 本地数据库表结构（SQLite）

```sql
-- 科目表
CREATE TABLE subjects (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 错题记录表
CREATE TABLE wrong_questions (
    id INTEGER PRIMARY KEY,
    subject_id INTEGER REFERENCES subjects(id),
    source_image_path TEXT,       -- 原图文件路径
    question_number INTEGER,      -- 原题号
    mark_type TEXT,               -- × / √ / 半对 / 无标记

    -- LaTeX文字抄写
    latex_text TEXT,              -- 模型输出的LaTeX源码片段（经校对修正后的版本）
    latex_raw TEXT,               -- 模型原始输出的LaTeX（未校对版本，用于回溯）
    latex_confidence REAL,        -- LaTeX抄写置信度

    -- 配图裁剪
    has_figure BOOLEAN,
    figure_bbox TEXT,             -- JSON: [x1, y1, x2, y2]
    figure_cropped_path TEXT,     -- 裁剪后配图文件路径 (figures/xxx.png)
    figure_description TEXT,      -- 配图简述（如"抛物线与直线交点图"）

    -- 元数据
    tags TEXT,                    -- JSON: ["线性代数", "矩阵"]
    mastery_status TEXT DEFAULT 'unmastered',
    ai_analysis TEXT,             -- 错因分析结果（可选）
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 标签表
CREATE TABLE tags (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    category TEXT                -- 知识点/题型/难度
);

-- 导出记录表
CREATE TABLE exports (
    id INTEGER PRIMARY KEY,
    tex_file_path TEXT NOT NULL,  -- .tex文件路径
    pdf_file_path TEXT,           -- 编译后PDF路径
    subject_id INTEGER REFERENCES subjects(id),
    question_count INTEGER,
    compile_status TEXT,          -- success / failed
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- API调用统计表
CREATE TABLE api_stats (
    id INTEGER PRIMARY KEY,
    model_name TEXT,
    task_type TEXT,               -- mark_detection / latex_copywrite / figure_crop
    input_tokens INTEGER,
    output_tokens INTEGER,
    cost REAL,
    status TEXT,                  -- success / failed
    error_type TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

---

## 七、非功能需求

### 7.1 性能要求

- 单张图片（1200×1600分辨率）叉号识别：5~10秒。
- 单道错题LaTeX抄写：5~15秒（取决于公式复杂度）。
- 配图裁剪（PIL处理）：0.5秒以内。
- LaTeX编译：5~15秒（取决于题目数量和配图大小）。
- 完整流程（导入→识别→抄写→校对→编译）：3~6分钟（不含用户手动校对时间）。

### 7.2 可靠性要求

- API调用失败自动重试1次（间隔3秒），仍失败则记录错误并提示。
- 软件崩溃时，已处理的LaTeX源码和裁剪结果缓存到本地，重启可恢复中断点。
- LaTeX编译失败时，保存 `.tex` 文件和编译日志，不丢失用户已校对的源码。

### 7.3 安全性

- API-Key加密存储（Windows DPAPI或AES），不明文。
- 剪贴板监听仅捕获图像类型数据，不捕获文本。
- 所有数据本地存储，不上传云端。

### 7.4 兼容性

- 操作系统：Windows 10/11（64位）。
- LaTeX环境：需要本地已安装XeLaTeX（支持ctexart文档类）。首次启动时检测LaTeX环境，未安装则提示安装指引。
- 分辨率：1366×768及以上。
- Python版本：3.10及以上。

---

## 八、里程碑规划

### Phase 1：MVP — 预计4周

- F01（剪贴板粘贴+文件拖拽导入）
- F02（批量文件导入）
- F04（叉号/对号识别，使用qwen3-vl-flash）
- F05（LaTeX文字抄写，使用qwen3-vl-plus）
- F06（配图裁剪，PIL根据坐标框裁剪）
- F07（基础校对：左图右码对照+LaTeX源码编辑）
- F08+F09（tex文件组装+XeLaTeX编译+PDF输出）

### Phase 2：完善体验 — 预计3周

- F01增强（剪贴板自动监听+提示）
- F03（内置截图工具）
- F10（科目与标签管理）
- F07增强（LaTeX实时预览、语法高亮、编译错误定位）
- F15（模型切换+成本估算）
- 混合策略实现（CutQuestions API坐标定位+VL模型LaTeX抄写）

### Phase 3：增值功能 — 预计3周

- F11（历史错题库+复习模式）
- F12（AI错因分析）
- F13（图片预处理）
- F14（快捷键体系）
- F17（LaTeX模板自定义）

### Phase 4：远期

- F16（举一反三变式题生成）
- 考虑开放为开源项目

---

## 九、风险与应对

| 风险 | 影响 | 应对策略 |
|------|------|---------|
| LaTeX公式抄写错误率高 | 生成的tex文件编译失败或公式含义错误 | 提供左图右码对照校对界面；不确定处用红色标注；编译失败自动定位错误行号 |
| 多模态模型无法输出精确LaTeX | 公式语法不规范、括号不匹配 | 使用高精度模型(qwen3-vl-plus/GPT-4o)处理复杂公式题；Prompt明确要求语法正确性；校对环节兜底 |
| 配图裁剪坐标精度不足 | 配图被截断 | 手动微调裁剪框；混合策略(CutQuestions API获取精确坐标) |
| XeLaTeX编译环境缺失 | 无法编译PDF | 首次启动检测LaTeX环境，未安装则提供安装指引链接；可选输出仅.tex文件供用户手动编译 |
| 微信剪贴板格式兼容 | 某些图片无法捕获 | 兼容BMP/DIB/PNG格式；失败提示另存为文件再拖拽 |
| API成本超出预期 | 个人月度开支不可控 | 默认使用最经济模型；每次处理前显示预估费用；累计统计 |

---

## 十、参考来源

1. [多款AI提分、错题工具实测对比 - 搜狐](https://www.sohu.com/a/1027934695_121255262)
2. [用WorkBuddy开发错题整理App - 腾讯云开发者社区](https://cloud.tencent.com/developer/article/2640887)
3. [Intelligent-Error-Sorting-and-Learning-Assistance-System - GitHub](https://github.com/moonlight760/Intelligent-Error-Sorting-and-Learning-Assistance-System)
4. [Smart Wrong Notebook 开源智能错题本 - AI23](https://ai23.cn/news/gemini-ocr-smart-wrong-notebook-photo-entry-personalized-practice/)
5. [阿里云CutQuestions试卷切题API - 阿里云文档](https://help.aliyun.com/zh/model-studio/api-edututor-2025-07-07-cutquestions)
6. [腾讯云试卷切题识别QuestionSplitOCR - 腾讯云文档](https://cloud.tencent.com/document/product/866/115930)
7. [阿里云百炼模型定价 - 阿里云文档](https://help.aliyun.com/zh/model-studio/model-pricing)
8. [Python剪贴板监控clipboard-monitor - 阿里云开发者社区](https://developer.aliyun.com/article/1673356)
9. [微信PC版图片拖拽技术限制 - CSDN](https://ask.csdn.net/questions/9265416)
10. [桌面开发框架对比(Qt/Electron/Tauri) - CSDN](https://blog.csdn.net/qq_57391324/article/details/151248552)
11. [Youtu-VL-4B教育领域错题本实战 - CSDN](https://blog.csdn.net/weixin_32925455/article/details/158518205)
12. [基于Dify构建智能错题本系统 - 百度开发者中心](https://developer.baidu.com/article/detail.html?id=7073828)
