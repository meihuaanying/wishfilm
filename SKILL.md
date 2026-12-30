---
name: wishfilm
display_name: "Wishfilm"
description: 把一句模糊许愿编成 AI 动作漫剧或游戏二创的可执行、可返修分镜工单。用于打戏、高速动作、复杂运镜、越肩/第一人称游戏视角、游戏CG、跨镜头角色/武器一致性、3–6秒动作拆镜、姿态锚点、SD2.6关键帧与本地Freevideo调度、指定镜头返修、批量生成计划和只输出JSON的导演测试。
---

# Wishfilm（动作游戏导演）

先用本 Skill 生成并校验工单，再用同目录的 `dramake` Skill 完成故事、资产母版、连续性、费用、质检与交付；不要重走与局部返修无关的全流程。

## 工作流

1. 识别 `action`（动作漫剧）或 `game`（游戏二创）。读取 `references/director-rules.json`，将规则原文注入每个镜头。
2. 从用户许愿补齐主角、目标、敌人、结果和空间方向；未指定的创作项采用可逆默认值，不自行改变用户已锁定的人设、武器、服设或参考图。
3. 先建立 `CHAR_* / ENV_* / PROP_* / HUD_*` 资产ID。每个镜头只能引用资产注册表中的ID；角色、服装、道具、场景布局和HUD分别锁定，不以镜头提示词重新设计。
4. 用 `scripts/director.py plan` 创建最小工单，再由 LLM 按具体剧情丰富动作节拍。禁止直接把三镜模板当成复杂剧情的最终创作结果；LLM 改过的 JSON 必须重新运行 `validate` 和 `emit-requests`，不能用自然语言保证替代脚本校验，也不能让旧请求文件与新工单不一致。
5. 每次交付或执行前运行 `scripts/director.py validate`。任何高速动作镜必须为3–6秒，每个动作节拍必须有姿态锚点和负面约束。
6. SD2.6负责角色三视图、关键帧与动作姿态锚点；Freevideo负责基础动态化。实际调用前读取当前工具schema或本机接口文档，把请求字段映射到真实入口，不臆造模型参数。
7. 生成后按 `dramake` 的物理、身份、连续性与真实素材门禁验收。只修最小失败单元；指定镜头返修用 `repair`，不整集盲重跑。

## Windows 本机入口

先读 `references/windows-local.md`，再执行只读预检：

```powershell
$Director = "<wishfilm 目录>"
python -B "$Director\scripts\check_local_engines.py"
```

预检不是媒体生成。只有 `ok=true` 且真实 schema 已映射，才允许进入真实任务适配；失败时保留工单，不盲目重试、不改 Freevideo 引擎、不结束其他进程、不重启服务。

## 最小命令

```powershell
$Director = "<wishfilm 目录>"
python -B "$Director\scripts\director.py" plan `
  --wish "主角在废墟反杀一群敌人" `
  --mode action --shots 3 `
  --out "output/action-test.json" `
  --requests-dir "output/requests"
python -B "$Director\scripts\director.py" validate "output/action-test.json"
# LLM丰富或返修改写工单后，重新同步请求文件：
python -B "$Director\scripts\director.py" emit-requests "output/action-test.json" `
  --requests-dir "output/requests"
```

游戏二创使用 `--mode game --camera-mode over_shoulder|first_person|free`；允许HUD时加 `--hud`。HUD仍由后期叠加，不让视频模型写关键文字。

动作镜必须逐镜走单镜 `generate/image_to_video` 适配，不把3–6秒打戏塞入偏好15–20秒长段的 `freevideo_drama_*` 工作流。文戏和长对白再按当前 Freevideo 文档选择短剧工具。

## 执行边界

- 默认 `plan_only`；只生成工单和请求文件不代表已经生成图片或视频。
- 真实执行前必须确认SD2.6与Freevideo的当前工具名、接口schema、参考图绑定方式、输出路径和任务恢复方式。缺少任一项时保留工单，明确指出卡点，不伪造调用结果。
- 本地电脑模式优先由 Agent 通过本机 CLI/HTTP 调用Freevideo；远程插件MCP不得配置 `localhost`、`127.0.0.1` 或内网穿透地址。
- Freevideo 端口记录必须和当前监听进程一致，且任务接口可读取；端口被其他应用占用或HTTP 404时不得提交。
- 同一时刻只运行一个GPU生成任务；批量是排队，不是并行烧显存。生成期间不并行超分、补帧或重CPU转码。
- 参考图、视频或私有资产上传前遵守用户授权；不把密钥、Cookie或私人绝对路径写入工单。
- 没有真实看过输出、抽帧和核对连续性，不得声称镜头通过。
- 返修时保留原版本；上游镜头变化后，将依赖其尾帧的下游镜头标为失效，不盲目重提状态未知的任务。

## 单镜返修

```powershell
python -B "$Director\scripts\director.py" repair "output/action-test.json" `
  --shot S002 --note "反击接触点不清，保留原运镜，只重做物理链" `
  --out "output/action-test-r2.json"
```

批量生产时复用同一资产注册表和规则文件，每集独立项目ID、请求指纹、任务状态与QC记录；本机执行器入口见 `assets/engines.local.json`，并发与重试原则见 `references/windows-local.md`。
