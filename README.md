# 备考守护 — 考公考研压力管理平台

> 《面向考公考研群体的压力画像与心理预警系统的设计与实现》  
> 中北大学 · 软件学院 · 软件工程 毕业设计工程仓库（简体中文开发规范）

**备考守护**针对考公与考研备考群体周期长、不确定性高、竞争压力大的痛点，构建集 **高频自评打卡与回顾小记 — 标准化量表测评 — 五维压力画像建模 — 四级动态分级预警 — 分层闭环干预 — 隐私脱敏与群体态势治理** 于一体的三端一体化平台。

当前项目已完成 **桌面端全栈版（Vue 3 + FastAPI + MySQL / SQLite 双模）** 与 **手机端独立纯前端网页版（`VITE_STANDALONE_MODE=true` + `localStorage`）** 的双版本定稿与发布。

---

## 一、核心亮点与最新功能定稿

1. **温暖纸感、去评判化 UI 视觉系统**：采用燕麦暖纸底色（`#FAF7F2`–`#F3EFE6`）、无边框暖白圆角卡片与克制平实的现代产品文案，降低备考焦虑感与距离感。
2. **高频“压力打卡”默认首页与同页统计**：考生登录后默认直接进入【压力打卡】页，支持快捷记录心情、压力值（1–10 分）、精力状态、躯体反应与**日常小记**；右侧/下方同页实时呈现本周/本月打卡天数、连续打卡天数、近 7 天记录条与近 14 天趋势简图，完整五维压力画像按需跳转查看。
3. **新增【回顾小记】月历视图**：独立一级导航菜单，按月度日历呈现历史打卡状态；写有日常小记的日期使用柔和浅暖底色（`#F2E3D8`）搭配“记”角标区分，点击任意日期可在详情面板查看当天全部记录与完整小记正文。
4. **连续压力偏高 → 页内温和引导测评**：前端自动监测近 3 天/次打卡记录，若连续压力偏高或精力偏低，仅在打卡页顶部以低打扰圆角卡片温和提示（严禁突兀弹窗），支持一键“去测评”或“暂不”（当天通过 `localStorage` 记忆不再重复打扰）。
5. **可交互 3D 呼吸球与本地双纯音乐**：
   - 【放松训练】内置 **4-7-8 腹式呼吸球**，支持直接点击圆球或按钮启停/暂停/继续/重置，含悬停浮起、3D 鼠标微视差光泽跟随与按压回弹动画；
   - 移除合成电子音，改为原生 HTML5 `<audio>` 接入两首本地真实纯音乐（**轻律钢琴** / **海畔钢琴**），支持无缝循环、播放/暂停/切歌音量淡入淡出，**默认音量固定为 30%**，并与呼吸球训练互不冲突。
6. **高辨识度四级预警配色体系**：
   - `0 级 · 平稳 (1-4)`：鼠尾草绿 **`#5D8A7B`**
   - `1 级 · 轻度关注 (5-6)`：暖琥珀黄 **`#D9A441`**
   - `2 级 · 中度预警 (7-8)`：落日暖橙 **`#E66E2E`**
   - `3 级 · 高风险 (9-10)`：深朱红 **`#C0392B`**
   - 含日常小记：`#F2E3D8` 浅底 + “记”小标 ｜ 未打卡：`#DCD7D0` 淡柔米灰
7. **PC 全栈版 + 手机端响应式与独立网页版双覆盖**：全站完成手机端小屏响应式适配（抽屉式导航、顶栏自适应、紧凑月历格、自适应弹窗与音频滑块），并提供零后端依赖的 `dist-standalone/` 静态部署包，可一键托管至 Netlify / Cloudflare Pages / Vercel 生成手机随时可打开的永久 HTTPS 链接。

---

## 二、核心技术栈

| 层级 | 技术选型 | 说明 |
| :--- | :--- | :--- |
| **前端工程** | Vue 3 + Vite 5 + Pinia + Vue Router 4 + Axios + Element Plus + ECharts 5 | `<script setup>` 组合式 API，共 **24 个视图页面**；支持常规全栈模式与纯前端独立模式双构建 |
| **后端服务** | Python 3.11+ + FastAPI + Uvicorn + SQLAlchemy 2.0 (Async) + Pydantic v2 + PyJWT + bcrypt | 全异步 RESTful API（**92 个接口**），自动生成交互式 OpenAPI/Swagger 文档 |
| **主数据库** | MySQL 8.0 / MySQL 5.7.27+（兼容绿色版内置 SQLite 双模） | `utf8mb4_unicode_ci`，**24 张规范数据表**，全表全字段中文 `COMMENT` 注释 |
| **缓存（可选）** | Redis 7.x（支持进程内内存缓存优雅降级） | 默认 `ENABLE_REDIS=false`，最小环境无需强制启动 Redis |
| **离线/独立端** | `VITE_STANDALONE_MODE=true` + Hash 路由 + `localStorage` | 本地持久化演示引擎与相对路径静态资源，总包约 **17.16 MB** |

---

## 三、仓库目录结构

```text
.
├── AGENTS.md                       # 项目背景、中文开发规范、技术栈与安全基线
├── README.md                       # 项目总览、多端启动/部署说明与测试账号
├── build_client.ps1 / .bat         # 绿色免安装 Windows 包一键构建脚本
├── docs/
│   ├── 开题报告.md                 # 中北大学本科毕业设计开题报告
│   ├── 开题答辩PPT.pptx            # 定稿答辩 PPT（含 3D 几何心形 Logo 与最新亮点）
│   ├── 开题答辩讲稿.md             # 逐页对应的口语化答辩演讲稿
│   └── database.sql                # 24 张数据表建表脚本 + 中文注释 + 模拟种子数据
├── backend/                        # FastAPI 后端服务与打包脚本
│   ├── requirements.txt            # Python 依赖清单
│   ├── launcher.py                 # PyInstaller 桌面端免安装启动入口（SQLite 双模）
│   ├── packaging/双击使用说明.txt   # 绿色免安装分发包使用说明模板
│   ├── scripts/generate_defense_ppt.py # 答辩 PPT 自动生成脚本
│   ├── app/                        # API 路由、ORM 实体、画像预警与脱敏审计核心代码
│   └── tests/                      # 16 项 pytest 单元测试
└── frontend/                       # Vue 3 + Vite 前端工程
    ├── .env.standalone             # 独立模式环境变量（VITE_STANDALONE_MODE=true）
    ├── public/
    │   ├── logo.png                # 3D 低多边形暖色几何心形品牌 Logo
    │   ├── _redirects              # Netlify / Cloudflare Pages 单页回退规则
    │   └── audio/                  # 本地双纯音乐：calm-lofi-piano.mp3 / peaceful-sea-piano.mp3
    ├── src/
    │   ├── styles/theme.css        # 温暖纸感设计令牌、四级预警色板与移动端适配
    │   ├── utils/chartTheme.js     # ECharts 透明温暖图表主题与柔和提示文案
    │   ├── utils/request.js        # Axios 封装（支持独立模式自动切换本地适配器）
    │   ├── utils/standaloneMock.js # 纯前端 localStorage 数据引擎与内置示例数据
    │   ├── layouts/MainLayout.vue  # 三端统一布局（含移动端抽屉导航与消息中心）
    │   └── views/                  # 登录页及考生/咨询师/管理端共 24 个视图页面
    ├── dist/                       # 常规全栈构建产物（npm run build）
    └── dist-standalone/            # 手机端独立网页版产物（npm run build:standalone）
```

---

## 四、已固化的业务与安全规则

- **内置心理量表（3 套共 26 题）**：`PSS-10`（感知压力，含 4/5/7/8 反向计分）、`GAD-7`（广泛性焦虑）、`PHQ-9`（情绪状态筛查，第 9 题设为危机筛查项，命中触发高风险提醒）。
- **考试类型与备考阶段**：划分 `考公 (civil_service)` 与 `考研 (postgraduate)` 两类；备考阶段分为 `早期准备 (early)`、`中期复习 (mid)`、`考前冲刺 (sprint)`。
- **数据脱敏与隐私授权规则**：
  - 手机号保留前 3 后 4：`138****8001`；
  - 真实姓名保留姓氏：`张明远 -> 张*`，复姓 `欧阳雪 -> 欧阳*`；
  - 日常小记/心情日记与量表作答明细按考生隐私授权等级动态过滤：`0-私密`、`1-预警触发可见`、`2-完全授权`；管理端大屏默认仅输出脱敏聚合统计。

---

## 五、本地全栈版启动步骤（桌面端）

> **Windows PowerShell 提示**：如默认执行策略拦截 `npm.ps1`，请改用 `npm.cmd`。

### 第一步：初始化 MySQL 数据库

使用 Navicat 或命令行导入 `docs/database.sql`（自动创建 `exam_stress_guard` 数据库、**24 张表** 与模拟演示数据，兼容 MySQL 5.7.27+ 与 8.0）：

```powershell
& "C:\Program Files\MySQL\MySQL Server 5.7\bin\mysql.exe" -u root -p --default-character-set=utf8mb4 -e "source F:/毕设/docs/database.sql"
```

### 第二步：启动后端服务（FastAPI）

```powershell
cd F:\毕设\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env   # 按实际修改 DB_PASSWORD 等连接参数

uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- 在线接口文档（Swagger UI）：`http://127.0.0.1:8000/docs`
- 健康检查：`http://127.0.0.1:8000/api/v1/health`
- 运行单元测试：`pytest -v`（16 项核心测试）

### 第三步：启动前端开发服务（Vue 3 + Vite）

```powershell
cd F:\毕设\frontend
npm.cmd install
npm.cmd run dev
```

浏览器打开 `http://127.0.0.1:5173`（或同局域网 IP 访问 `5173` 端口），即可体验完整三端功能。

---

## 六、手机端独立网页版构建与公网发布（零后端 / `localStorage` 模式）

无需依赖电脑开机或连接同一 Wi-Fi，通过独立环境变量即可打包为纯静态网页应用：

```powershell
cd F:\毕设\frontend
npm.cmd run build:standalone
```

构建产物输出至 **`frontend/dist-standalone/`**（约 **17.16 MB**），已包含：
- `.env.standalone` 注入的 `VITE_STANDALONE_MODE=true` 开关（自动切换为本地 `localStorage` 数据引擎，不请求后端接口）；
- 预置近 13 天示例打卡、**日常小记**（覆盖四级预警色）、2 条量表测评历史、作息与模考数据、开放预约时段及站内消息；
- 登录页一键 **“以考生身份直接体验”** 按钮（同时保留 `student / 123456` 本地校验登录）；
- **Hash 路由** 与相对路径资源（`./logo.png`、`./audio/calm-lofi-piano.mp3`、`./audio/peaceful-sea-piano.mp3`），兼容任意静态托管平台且刷新不 404。

**推荐静态托管方式**（上传整个 `frontend/dist-standalone` 文件夹即可生成永久 HTTPS 公网链接）：
- **Netlify Drop**：打开 `https://app.netlify.com/drop`（建议登录账号防链接过期），直接拖入 `dist-standalone` 文件夹。
- **Cloudflare Pages**：登录 Cloudflare 控制台 → Workers & Pages → Create → Pages → Upload assets，上传 `dist-standalone` 目录内容或压缩包。
- **Vercel CLI**：在 `frontend/dist-standalone/` 目录执行 `npx vercel --prod`。

> 注：纯前端独立版中每位用户的记录独立保存在各自手机浏览器的 `localStorage` 中，清除浏览器缓存即可恢复内置演示数据；手机端浏览器需点击一次播放按钮或呼吸球后才会输出纯音乐声音。

---

## 七、三端默认测试账号

> **安全提示**：以下账号均为本地毕业设计演示数据，**统一初始密码为 `123456`**（数据库存储为每账号独立随机盐哈希），生产部署前请务必修改或删除演示账号。

| 角色端 | 登录账号 | 默认密码 | 脱敏展示名 | 账号特征与演示亮点 |
| :--- | :--- | :--- | :--- | :--- |
| **系统管理员** | `admin` | `123456` | 王* | 登录进入群体态势聚合看板，查看四级预警分布与考公/考研压力对比（不含个体隐私明文） |
| **心理咨询师（主）** | `counselor` | `123456` | 林* | 负责多张高危/中度预警工单，演示隐私动态脱敏与干预闭环 |
| **心理咨询师（副）** | `counselor2` | `123456` | 陈* | 演示跨咨询师权限隔离（未指派给自己的工单明细保持脱敏） |
| **考生用户（主）** | `student` | `123456` | 张* | 登录后默认进入【压力打卡 + 同页统计】；独立网页版亦支持一键直接体验 |
| 考生（附加样本） | `stu_li` | `123456` | 李* | 考公 · 中期复习 · 轻度关注 · 隐私级别 `2-完全授权` |
| 考生（附加样本） | `stu_wang` | `123456` | 王* | 考研 · 中期复习 · 平稳 · 隐私级别 `0-私密` |
| 考生（附加样本） | `stu_zhao` | `123456` | 赵* | 考公 · 考前冲刺 · 高风险（量表总分触发）· 隐私级别 `1-预警触发可见` |
| 考生（附加样本） | `stu_chen` | `123456` | 陈* | 考研 · 早期准备 · 平稳 · 隐私级别 `2-完全授权` |
| 考生（附加样本） | `stu_zhou` | `123456` | 周* | 考公 · 早期准备 · 平稳 · 隐私级别 `0-私密` |
| 考生（附加样本） | `stu_wu` | `123456` | 欧阳* | 考研 · 考前冲刺 · 高风险（PHQ-9 第9题危机筛查命中）· 演示复姓脱敏与转介闭环 |

---

## 八、免责声明与心理援助提示

本系统提供的心理量表测评结果、五维压力画像、标签与预警分级仅用于备考阶段心理状态自我觉察与支持性疏导，**不能替代正规医疗机构的精神心理诊断或治疗**。如您或身边同学正在经历严重心理困扰或危机，请及时联系学校心理健康中心、身边信任的亲友，或拨打 **全国统一心理援助热线 `12356` / 希望24热线 `400-161-9995`**（紧急生命危险请立即拨打 `120` 或 `110`）。
