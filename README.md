# 大小周排班微信提醒 & 安卓自动闹钟助手

专为**大小周（一周单休周六上班、一周双休）**、工作时间 **08:00 - 17:15** 打造的免费自动化日期助手，依托 **GitHub Actions + GitHub Pages** 零服务器成本运行。

## 核心功能

1. **每日微信提醒（每晚 20:30 自动推送）**：
   - 明确告知明天是 **上班** 还是 **休息**，并标明原因（正常工作日 / 小周周六上班 / 大周双休 / 法定节假日 / 调休）。
   - 附带工作时间（`08:00 - 17:15`）、闹钟开关提醒、距离下次休息/连休倒计时、未来 7 天排班一览。
2. **安卓手机自动开关闹钟**：
   - 每日自动更新极简接口 `tomorrow_work.txt`（内容为 `1` 表示明天上班，`0` 表示明天休息）和 `status.json`。
   - 配合安卓 **MacroDroid**（免费）或 **Tasker**，每晚自动读取接口并开关你的早起闹钟。
3. **日历订阅 & 手机排班看板**：
   - 自动生成 `schedule.ics`（未来 180 天大小周排班日历），可直接导入安卓日历。
   - 提供 `docs/index.html` 手机端排班网页，随时查看未来 30 天单双休。

---

## 快速配置（3 步上线）

### 第一步：核对排班配置（`config.json`）

打开 `config.json` 检查以下几项：
- `rotation.anchor_single_rest_saturday`：默认 `"2027-01-02"`（单休周六，每 14 天循环，春节后顺延）。
- `alarm.work_alarm_time`：默认 `"07:20"`，可改成你自己的起床闹钟时间。
- `overrides`：已预设 `2027-01-10` 和 `2027-01-24` 为调休上班（`"is_workday": true`）。
  > 如果这两天是**调休放假**，把 `"is_workday": true` 改成 `false`，`"reason"` 改成 `"调休放假"` 即可；平时临时请假或调班也直接往 `overrides` 里加一行即可。

### 第二步：绑定微信推送（推荐 PushPlus，免费零门槛）

1. 打开 [PushPlus 官网](http://www.pushplus.plus/)，微信扫码登录并关注公众号，复制你的 **Token**。
2. 在本 GitHub 仓库页面依次点击：**Settings → Secrets and variables → Actions → New repository secret**。
3. 新建 Secret：
   - Name：`PUSHPLUS_TOKEN`
   - Secret：粘贴你刚才复制的 Token
4. *(可选)* 本项目同时兼容其他微信渠道，只需添加对应 Secret 即可自动生效：
   - **Server酱**：`SERVERCHAN_KEY`
   - **WxPusher**：`WXPUSHER_APP_TOKEN` 和 `WXPUSHER_UIDS`（多个 UID 用逗号分隔）
   - **企业微信机器人**：`WECOM_WEBHOOK`

配置好后，在仓库 **Actions → 每日大小周排班微信提醒 → Run workflow** 点击手动运行一次，手机微信就会立刻收到一条测试提醒！

### 第三步：开启 GitHub Pages + 配置安卓自动闹钟

#### 1. 开启 GitHub Pages
在仓库点击 **Settings → Pages**：
- Source 选择 **Deploy from a branch**
- Branch 选择 **`main`**，文件夹选择 **`/docs`**，点击 Save。

几分钟后，以下地址就会生效（把 `<你的用户名>` 换成 `wenjiet15-sys`）：
- 📱 排班看板：`https://wenjiet15-sys.github.io/datahelp/`
- ⏰ 闹钟标识接口：`https://wenjiet15-sys.github.io/datahelp/tomorrow_work.txt`（返回 `1` 或 `0`）
- 📆 日历订阅文件：`https://wenjiet15-sys.github.io/datahelp/schedule.ics`

#### 2. 安卓自动开关闹钟（以免费软件 MacroDroid 为例）
1. 在安卓手机安装 **MacroDroid**，在系统时钟里建好一个固定闹钟（例如 `07:20`，标签设为 `上班闹钟`）。
2. 在 MacroDroid 中新建一个宏（Macro）：
   - **触发器（Triggers）**：选择 `日期/时间 → 固定时间`，设置为每天 **21:00**（GitHub Actions 20:30 更新完后）。
   - **动作（Actions）**：
     1. 添加 `网络 → HTTP 请求`（GET）：
        - URL 填：`https://wenjiet15-sys.github.io/datahelp/tomorrow_work.txt`
        - 勾选「将响应保存到字符串变量」，变量名设为 `work_flag`。
     2. 添加 `条件判断（If）`：如果变量 `work_flag` 等于 `1`：
        - 执行 `日期/时间 → 闹钟 → 启用闹钟`（或重新设置 07:20 闹钟）。
     3. 添加 `否则（Else）`：
        - 执行 `日期/时间 → 闹钟 → 禁用闹钟`（关闭 07:20 上班闹钟）。
3. 授予 MacroDroid 后台运行和闹钟权限，以后每天晚上 9 点手机就会自动帮你开/关明天的上班闹钟！

> 💡 **小米 / 华为 / OPPO / vivo 用户提示**：如果手机自带系统日历支持导入 `.ics`，也可以直接下载 `schedule.ics` 导入日历，直观查看全年大小周。

---

## 本地运行与测试

```bash
# 试运行（预览明天微信消息，并更新 docs/ 下的文件，不实际发微信）
python3 -m src.main --dry-run

# 模拟任意日期（例如测试 2027-01-09 晚上推送 1月10日调休提醒）
python3 -m src.main --date 2027-01-09 --dry-run

# 运行单元测试
python3 -m unittest discover -s tests -v
```
