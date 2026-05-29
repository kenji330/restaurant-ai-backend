# 餐饮 AI 辅助决策系统 · 后端

这是餐饮多智能体方案的「自建后端」。第一版实现了设计文档第 5.6 节的 **T7 菜单分析智能体**：

- **规则计算层（不调用大模型）**：菜品数量、价格带分布、人均价格、菜单复杂度评分
- **大模型分析层（调用 DeepSeek）**：调价建议、删菜建议、爆品建议、菜单结构总结
- **质检门槛**：菜品识别率低于 80% 时，只输出初步摘要，不生成调价/删菜建议
- **假数据（mock）模式**：没有真实 DeepSeek Key 也能本地跑通整个流程和测试

> 技术栈：Python 3.11 + FastAPI + PostgreSQL + SQLAlchemy + Alembic + Docker。

---

## 这份文档是写给「完全不懂代码的人」的

请放心，下面每一步都照着复制粘贴就行。你需要做的只有：**装一个软件、敲几条命令**。

---

## 第 0 步：先装好 Docker Desktop（只需做一次）

Docker 是一个「帮你把数据库和后端打包好、一键启动」的工具。

1. 打开浏览器，访问 <https://www.docker.com/products/docker-desktop/>
2. 下载 **Mac** 版本（M 系列芯片选 Apple Silicon），安装。
3. 安装完成后，打开「Docker Desktop」这个应用，等左下角的小鲸鱼图标变成稳定状态（不再转圈），说明 Docker 已经在运行。

> 只要 Docker Desktop 是打开的，后面的命令才能用。

---

## 第 1 步：把代码下载到电脑上

打开 Mac 自带的「终端」（在「启动台」里搜索「终端」或「Terminal」）。

复制下面这两行，逐行回车：

```bash
git clone https://github.com/kenji330/restaurant-ai-backend.git
cd restaurant-ai-backend
```

> 第一行：把代码下载下来。第二行：进入代码文件夹。后面所有命令都在这个文件夹里执行。

---

## 第 2 步：准备配置文件

```bash
cp .env.example .env
```

这会复制出一份你自己的配置文件 `.env`。**现在什么都不用改**，默认就是「假数据模式」，可以直接跑通。
（明天拿到 DeepSeek 的 Key 后再来改，见最后一节。）

---

## 第 3 步：一条命令启动（含数据库）

```bash
docker compose up --build
```

第一次启动会下载和构建，需要等几分钟。看到类似下面这行，就说明启动成功了：

```
restaurant_ai_api  | [entrypoint] 启动 API 服务 (http://0.0.0.0:8000) ...
```

> 这条命令同时启动了：① PostgreSQL 数据库 ② 后端 API，并自动建好了数据库表。

---

## 第 4 步：在浏览器里测试

启动成功后，打开浏览器访问：

- 接口文档（可以直接点按钮测试）：<http://localhost:8000/docs>
- 健康检查：<http://localhost:8000/health>

### 怎么测试菜单分析？

1. 打开 <http://localhost:8000/docs>
2. 找到 **POST /api/v1/menu/analyze**，点开，点右边的「Try it out」。
3. 把下面这段示例粘进输入框，点蓝色的「Execute」：

```json
{
  "store_name": "示例餐厅",
  "store_positioning": "中端商务正餐",
  "city": "上海",
  "target_avg_price": 80,
  "items": [
    {"category": "凉菜", "name": "拍黄瓜", "price": 18, "confidence": 0.96},
    {"category": "凉菜", "name": "口水鸡", "price": 38, "confidence": 0.95},
    {"category": "热菜", "name": "红烧肉", "price": 58, "spec": "大份", "confidence": 0.94},
    {"category": "热菜", "name": "清蒸鱼", "price": 128, "confidence": 0.93},
    {"category": "主食", "name": "米饭", "price": 4, "confidence": 0.99}
  ]
}
```

4. 你会在下方看到返回结果：规则计算指标（菜品数量、价格带、均价、复杂度）+ 大模型建议（调价/删菜/爆品）。

> 现在是「假数据模式」，大模型建议里会带「（MOCK）」字样，这是正常的——说明流程通了。明天换上真实 Key 后就是真实分析。

### 怎么关闭？

回到终端，按 `Control + C`，然后：

```bash
docker compose down
```

---

## 第 5 步：跑自动化测试（可选）

如果你想确认代码没问题，可以跑测试。测试在「假数据模式」下全部能通过，**不需要数据库也不需要真实 Key**。

需要先装一个 Python 环境。如果你电脑没有 Python，可以跳过这步，不影响使用。

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt pytest-env
LLM_MOCK=true python -m pytest
```

看到 `14 passed` 就说明全部通过。

---

## 质检门槛说明（重要逻辑）

- 系统会计算「菜品识别率」（所有菜品识别置信度的平均值）。
- **识别率 ≥ 80%**：正常生成规则指标 + 大模型的调价/删菜/爆品建议。
- **识别率 < 80%**：只输出「初步摘要」，**不**生成调价/删菜建议，并提示你补充更清晰的菜单。
- **缺数据时**（比如没价格、没目标人均），系统会在 `missing_info` 里明确说明，**绝不硬编结论**。

阈值可在 `.env` 的 `RECOGNITION_THRESHOLD` 调整。

---

## 项目结构

```
restaurant-ai-backend/
├── app/
│   ├── main.py              # FastAPI 入口
│   ├── core/                # 配置、数据库连接
│   ├── models/              # 数据库表（standard_menu_item / menu_analysis_result）
│   ├── schemas/             # 请求/响应数据结构（Pydantic）
│   ├── routers/             # API 路由（/api/v1/menu/analyze）
│   └── services/            # 业务逻辑
│       ├── rule_metrics.py  # 规则计算层（不调大模型）
│       ├── menu_analysis.py # 编排：规则 + 质检 + 大模型 + 落库
│       └── llm/             # DeepSeek 封装 + mock + JSON Schema 校验
├── alembic/                 # 数据库迁移（自动建表）
├── tests/                   # pytest 单元测试（mock 模式全部通过）
├── docker-compose.yml       # 一键启动（数据库 + 后端）
├── Dockerfile
├── .env.example             # 配置模板
└── requirements.txt
```

---

## 明天：怎么填 DeepSeek 的 Key

1. 去 DeepSeek 开放平台 <https://platform.deepseek.com/> 注册并创建一个 API Key（形如 `sk-xxxxxxxx`）。
2. 用文本编辑器打开项目里的 `.env` 文件，改两处：

   ```
   DEEPSEEK_API_KEY=sk-你的真实key
   LLM_MOCK=false
   ```

3. 保存后，重新启动：

   ```bash
   docker compose down
   docker compose up --build
   ```

4. 再到 <http://localhost:8000/docs> 测试，这时返回的就是 DeepSeek 的真实分析（不再带「MOCK」字样）。

> 注意：`.env` 里有你的真实 Key，已在 `.gitignore` 中排除，不会被上传到 GitHub。请妥善保管，不要发给别人。

---

## 设计原则（来自方案文档）

- **能用规则算的，不交给大模型**：指标计算全部由后端确定性完成。
- **所有大模型输出必须经过 JSON Schema 校验**：双重校验（jsonschema + Pydantic），脏数据一律拦截。
- **缺数据时明确返回缺失说明，绝不硬生成结论**。
