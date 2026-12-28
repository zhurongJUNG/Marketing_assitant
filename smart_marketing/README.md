# 智慧营销助手

保险企业智慧营销 + 线上商城导购（讯飞智慧营销助手模式），含数字分身（Duix-Avatar）。

演示账号：管理员 `admin/admin123` · 销售 `sales1/sales123`（sales2 同密码）· 消费者 `consumer1/cons123`

## 功能

| 角色 | 能力 |
|---|---|
| 消费者 | 语音导购（vosk 离线中文识别）、产品推荐、产品中心详情、数字分身播报 |
| 销售 | 会话工作台（左侧消费者会话列表，可接手未绑定会话）、接待分析、按时间/客户类型/客户名筛交流记录、话术助手（生成/AI润色/一键带到会话）、质检检索、数据看板、维护自己的客户画像与数字分身 |
| 管理员 | 全部 + 管理后台：产品 CRUD（含详情页内容）、用户管理、用户画像（绑定销售）、交流日志、系统设置（大模型 / Duix 服务地址 / 分析要点规则 CRUD + AI 辅助增强） |

技术要点：
- Flask + SQLite（WAL，线程安全），`/api/v1` 统一接口，错误码 400/401/403/404/409/500/504
- 三角色令牌鉴权；销售数据隔离（只见自己 + 未绑定会话）
- 大模型接入：OpenAI 兼容协议（base_url/api_key/model 后台可配置）；未配置时接待分析/话术/质检自动降级为规则引擎/模板，页面标注引擎来源
- 语音识别：vosk-model-small-cn-0.22（66MB，本地离线，可平滑替换讯飞 ASR）；前端 AudioContext 重采样编码 16k WAV
- 数字分身：按 Duix.Avatar 开放 API 协议实现（TTS 18180 / 视频合成 8383 / preprocess_and_tran 声音克隆）；无 NVIDIA GPU 时自动降级动画数字人

## 本地运行

```bash
cd smart_marketing
python app.py          # http://127.0.0.1:8800  首次启动自动建表播种
```

依赖：Python 3.11+，`pip install flask vosk`。模型目录 `models/vosk-model-small-cn-0.22` 已含。

## Docker 运行

```bash
cd smart_marketing
docker build -t smart-marketing:latest .
docker run -d --name smart-marketing -p 8800:8800 -v sm-data:/app/data smart-marketing:latest
```

数据卷 `/app/data` 存 SQLite；首次启动自动播种。

## Duix.Avatar 数字分身（可选，需 NVIDIA GPU）

在 GPU 服务器上按 [Duix.Avatar](https://github.com/duixcom/Duix-Avatar) 官方 docker-compose 启动三容器
（`guiji2025/duix.avatar`、`fish-speech-ziming`、`fun-asr`），然后在
管理后台 → 系统设置 → Duix-Avatar 填地址并连通测试。销售在「数字分身」页登记
10 秒形象视频 + 参考音频即可启用口播视频；分身视频文件放 GPU 服务器的
`duix_avatar_data` 共享卷目录。

## 测试

```bash
cd smart_marketing
python ut_full_matrix.py    # 72 项全功能多角色矩阵（认证/权限/CRUD/推荐/话术/质检/会话隔离/数据一致性）
```

## 目录

```
smart_marketing/
  app.py            # 全部接口（含 /api/v1/admin、/api/v1/sales、/api/v1/avatars）
  db.py             # SQLite 数据层（users/products/profiles/chat_logs/analysis_rules/settings/avatars/avatar_tasks）
  llm.py            # OpenAI 兼容大模型调用与降级
  duix.py           # Duix.Avatar 适配层（TTS/声音克隆/视频合成/降级）
  index.html        # 前台（登录、三角色菜单、语音导购/会话工作台/接待分析/话术/质检/看板）
  admin.html        # 管理后台（产品/用户/分身/画像/日志/系统设置）
  models/           # vosk 中文模型
  ut_full_matrix.py # 全功能测试矩阵
  Dockerfile
```
