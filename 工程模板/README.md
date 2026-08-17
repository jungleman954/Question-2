# 变电题库刷题网站

项目使用 React + TypeScript + Vite，一套刷题界面同时支持两套互相独立的静态题库：

- 变电二次：`变电二次题库.xlsx` → `public/questions.json`
- 变电一次：`变电一次.xlsx` → `public/questions-primary.json`

浏览器运行时不读取 Excel，不需要后端、数据库或账号系统。两套题库的练习记录、错题、收藏、正确率和考试进度通过题库 ID 分别保存在 `localStorage`。

“变电一次”的首个 Sheet 与 `Sheet1` 在页面中作为两个独立题集入口；选项在转换阶段按 `$;$` 精确拆分。

## 启动与构建

```powershell
pnpm install
pnpm dev
```

生产构建：

```powershell
pnpm build
```

## 更新题库

先安装转换依赖（已安装时可跳过）：

```powershell
python -m pip install openpyxl==3.1.5
```

同时重新生成两套题库并校验：

```powershell
pnpm convert:questions
pnpm validate:questions
```

仅更新变电一次：

```powershell
pnpm convert:primary
pnpm validate:primary
```

仅更新变电二次：

```powershell
pnpm convert:secondary
pnpm validate:secondary
```

转换报告分别保存在 `reports/question_bank_conversion.json` 和 `reports/primary_question_bank_conversion.json`。
