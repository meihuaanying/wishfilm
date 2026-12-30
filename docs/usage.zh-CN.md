# 使用说明书与 LLM 分工建议

## 1. 角色分工

- **导演 LLM**：理解许愿、补写剧情和动作节拍、处理返修意见。
- **`director.py`**：生成最小工单并执行硬校验；LLM 改写后必须重新 `validate` 和 `emit-requests`。
- **SD2.6**：角色三视图、姿态锚点和关键帧，不是导演 LLM。
- **FreeVideo**：单镜动态化、文戏和口型，不是分镜校验器。
- **视觉验收**：实际看图、抽帧、核对连续性，不能只看提示词就宣布通过。

## 2. 自然语言用法

动作漫剧：

> 使用 Wishfilm，把“主角在废墟反杀一群敌人”生成 3 镜动作漫剧工单。每镜 3–6 秒，输出 JSON 和 SD2.6／FreeVideo 请求文件，只规划，不生成媒体，最后运行校验。

游戏二创：

> 使用 Wishfilm，把“主角在遗迹中闪避敌人并反击”生成 3 镜游戏 CG 工单。采用越肩视角，允许 HUD，但 HUD 后期叠加；禁止电影镜头语言混入。只输出 JSON 和请求文件。

单镜返修：

> 只返修 S002。保留原运镜和角色资产，重做反击接触点与受力链；S003 如依赖 S002 尾帧则标为失效，其他镜头不要重做。

## 3. 常用命令

```bash
python scripts/director.py plan --wish "废墟反杀" --mode action --shots 3 --out output/action.json --requests-dir output/requests
python scripts/director.py validate output/action.json
python scripts/director.py emit-requests output/action.json --requests-dir output/requests
python scripts/director.py repair output/action.json --shot S002 --note "只修物理链" --out output/action-r2.json
```

游戏模式支持：

- `over_shoulder`：越肩；
- `first_person`：第一人称；
- `free`：自由游戏视角。

允许 HUD 时添加 `--hud`，关键文字和 HUD 仍建议后期叠加。

## 4. 专用约束在哪里改

编辑 `references/director-rules.json`：

- `action.high_speed_shot_duration_sec`：动作镜时长；
- `action.pose_anchor_required_per_action_beat`：姿态锚点门禁；
- `action.required_negative_constraints`：动作负向约束；
- `game.allowed_camera_modes`：游戏镜头模式；
- `game.hud_policy`：HUD 规则；
- `game.cg_style_keywords`：游戏 CG 关键词；
- `game.forbidden_film_terms`：游戏视角禁用电影语言。

修改后必须重新运行校验。不要只让 LLM 在回答中口头承诺规则。

## 5. LLM 推荐

模型选择应以你的实际可用账号、上下文长度、视觉能力和成本为准。以下是分工建议，不是统一跑分排名。

| 任务 | 建议 |
|---|---|
| 日常许愿拆解、单镜返修、JSON 丰富 | 使用响应快、工具调用稳定的通用导演模型；本机验证采用 **DeepSeek V4.1 Flash**。 |
| 多角色、复杂招式和长连续性链 | 可用更强的推理模型做首轮策划，例如 **DeepSeek V4 Pro**；仍须经过脚本硬校验。 |
| 第二意见和提示词审查 | 可让另一系列模型检查空间关系、动作因果和遗漏约束，例如 **Qwen3.8 Max**。 |
| 本地隐私草稿 | 可使用你已部署的本地指令模型；先验证 JSON 遵循和工具调用，再用于生产。 |
| 图片与视频验收 | 使用实际视觉读取、抽帧与媒体 QC 能力；纯文本模型不能替代画面验收。 |

推荐生产顺序：快速模型出初稿 → 难镜头用强推理模型重排 → 第二模型审查 → `validate` 硬门禁 → 媒体执行 → 视觉验收。

## 6. FreeVideo 预检

每次接入前重新读取当前安装记录，不硬编码旧版本目录：

```bash
python scripts/check_local_engines.py --home "<FreeVideo Home>"
```

也可用 `FREEVIDEO_HOME` 或本地私有 `assets/engines.local.json` 指定目录。

只有 `ok=true` 才能继续真实 API 适配。预检会核对：

1. 当前生效源码；
2. 端点记录 PID 与实际监听进程；
3. 任务接口是否可读；
4. 是否存在过期端点或错端口。

它不会提交生成任务，也不会输出令牌。不要为通过预检而结束其他应用、修改引擎配置或盲目重启服务。

## 7. 3–6 秒动作镜路由

高速动作按单镜 `generate / image_to_video` 适配，不直接套用偏好 15–20 秒长段的短剧工作流。文戏和长对白再按当前 FreeVideo 文档选择合适工具。实际帧数必须先通过引擎计划预检。

## 8. 批量与返修守则

- 同一时刻只运行一个 GPU 生成任务；批量是排队，不是并行烧显存。
- 每集复用资产注册表，但使用独立项目 ID、请求指纹和 QC 记录。
- 状态未知的任务先查询，不重复提交。
- 只返修失败镜头及其依赖，不整集盲重跑。
- 请求文件不等于真实媒体；实际生成和验收后才能更新对应状态。
