# Windows 本机执行器接入与调优

## 进程分工

- LLM：理解许愿、补写剧情与动作节拍、把用户返修意见改成结构化字段、解释 QC。
- `director.py`：生成最小工单并做硬校验；任何 LLM 改写的 JSON 都必须重新 `validate`，再用 `emit-requests` 同步请求文件。
- SD2.6：角色三视图、姿态锚点、首尾关键帧；不是导演 LLM。
- Freevideo：单镜低成本动态化、文戏与口型；不是分镜校验器。

不要让 LLM 用自然语言“保证”时长、资产 ID 或负向约束已经合格；以脚本退出码和 JSON 为准。

## Freevideo 动态版本识别

每次运行前重新读取：

1. `%FREEVIDEO_HOME%\launcher\installation.json` 的 `source`，不要硬编码日期目录。
2. 当前 `source` 下的 `freevideo_engine\agent\skill\freevideo\SKILL.txt`。
3. `%FREEVIDEO_HOME%\agent\endpoint.json` 和当前端口进程。
4. 用 `--home`、`FREEVIDEO_HOME` 或本地私有配置 `assets/engines.local.json` 指定 FreeVideo home；开源示例不写死个人路径。

先运行只读预检：

```powershell
python -B scripts/check_local_engines.py
```

只有 `ok=true` 才允许进入真实任务适配。`ok=false` 时保留工单，不盲目重试、不改引擎、不重启服务、不提交视频。预检不会输出令牌。

### 端口防错

端点 JSON 是历史记录，不代表端口仍属于 Freevideo。必须同时满足：记录 PID 等于当前监听 PID，且 `/jobs?limit=1` 返回 HTTP 200。其他进程占用该端口或返回 404 时，一律停止真实提交。不要通过擅改 `machine.json` 或结束其他进程来“修复”。

## 3–6 秒动作镜与 Freevideo 短剧工具的区别

动作漫剧的每个高速动作镜是独立 3–6 秒生成单元，走单镜 image-to-video / generate 适配，不使用偏好 15–20 秒长段的 `freevideo_drama_*` 短剧工作流。文戏、对白和长段表演再按当前 Freevideo 文档选择短剧工具。用户的 3–6 秒动作硬约束优先于通用短剧默认长度，但仍须以当前引擎允许的实际帧数做 `plan` 预检。

一个高速动作镜只承载一个主要动作结果。踢击加接住、交剑等连续因果动作不拆断；跨镜延续用已验收尾帧，不强行把所有镜头首尾锁死。

## SD2.6 映射

豆包工作中优先使用宿主已有的图像/视频生成工具；在工具真实 schema 未确认前，只产出请求文件，不伪报生成。DSH 没有继承豆包工作的 SD2.6 工具时，仅负责导演 JSON 和请求文件，不假装能直接调用 SD2.6。

请求文件映射时必须保留：`project_id`、`shot_id`、资产引用、时长、姿态锚点、负向约束和 QC 状态。媒体返回后先登记实际文件与任务 ID，再把镜头从 `planned` 改为已生成；验收后才标 `accepted`。

## 本机资源护栏

- 同一时刻只跑一个 GPU 生成任务；批量是排队，不是并行烧显存。
- 不在生成期间并行超分、补帧、重 CPU 转码或另一个大模型推理。
- 失败先查状态与错误码；可恢复任务只恢复未完成部分，不重复提交同一 job。
- 本机免费不等于没有排队和资源成本；云端模型与媒体工具仍受账号额度约束。
