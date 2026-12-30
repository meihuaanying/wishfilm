# Wishfilm

**Wish → Film**：把许愿变成可执行的影片工单。

把一句模糊许愿拆成 **AI 动作漫剧 / 游戏二创分镜工单** 的轻量导演层，适配豆包工作、DSH 及其他支持 Agent Skills 的客户端。

Turn a vague prompt into a structured, repairable storyboard work order for AI action comics and game fan-made CG. Python standard library only; no mandatory runtime or cloud dependency.

## 特性

- 高速动作镜强制 **3–6 秒**，每个动作节拍必须有姿态锚点；
- 输出角色、场景、道具、HUD 资产 ID 和跨镜连续性字段；
- 动作物理链、武器状态和负向约束校验；
- 越肩 / 第一人称 / 自由游戏视角，HUD 后期叠加规则；
- 单镜返修，自动标记依赖上游尾帧的下游镜头；
- SD2.6 关键帧与 FreeVideo 动态化请求文件；
- LLM 丰富工单后，可重新校验并同步请求文件；
- Windows FreeVideo 动态版本、过期端点和错端口只读预检；
- 可选安装固定提交的 Dramake 导演底座及其 MIT 许可证。

## 当前边界

默认状态为 `plan_only`。本仓库实现导演、约束、工单和请求文件层，**不伪造媒体生成结果**。真实 SD2.6 / FreeVideo 执行前，仍需按你的宿主环境确认工具 schema、参考图绑定、任务回收和验收接口。

## 安装

要求 Python 3.10+。

```bash
git clone https://github.com/meihuaanying/wishfilm.git
cd wishfilm
python install.py --target-root "<你的 Skills 根目录>" --with-dramake
```

`--with-dramake` 会从上游固定提交安装 `dramake`。已有同名目录时安装器默认停止，确认覆盖才添加 `--force`。

也可以直接复制本仓库目录到 Skills 根目录，并改名为 `wishfilm`。

## 最小闭环

```bash
python scripts/director.py plan \
  --wish "主角在废墟反杀一群敌人" \
  --mode action --shots 3 \
  --out output/action.json \
  --requests-dir output/requests

python scripts/director.py validate output/action.json
```

Windows PowerShell 可将反斜杠续行换成反引号，或写成单行命令。

游戏二创：

```bash
python scripts/director.py plan \
  --wish "越肩视角穿过遗迹并锁定敌人" \
  --mode game --camera-mode over_shoulder --hud --shots 3 \
  --out output/game.json
```

LLM 丰富或修改 JSON 后：

```bash
python scripts/director.py validate output/action.json
python scripts/director.py emit-requests output/action.json --requests-dir output/requests
```

单镜返修：

```bash
python scripts/director.py repair output/action.json \
  --shot S002 --note "保留运镜，只重做反击物理链" \
  --out output/action-r2.json
```

## 配置

复制示例并填写你自己的本地路径；该文件已被 `.gitignore` 排除：

```text
assets/engines.local.example.json → assets/engines.local.json
```

也可通过 `FREEVIDEO_HOME` 或 `--home` 指定 FreeVideo 目录。不要提交 API Key、Token、Cookie、私有参考图或个人绝对路径。

```bash
python scripts/check_local_engines.py --home "<FreeVideo Home>"
```

预检只读，不提交媒体任务。

## 测试

```bash
python -m unittest discover -s tests -v
```

测试覆盖动作时长、姿态锚点、游戏镜头禁项、单镜返修、嵌套输出目录和请求重发。

## 文档

- [中文使用说明书与 LLM 分工建议](docs/usage.zh-CN.md)
- [Agent Skill 入口](SKILL.md)
- [动作与游戏规则](references/director-rules.json)
- [Windows 本机接入](references/windows-local.md)
- [第三方来源与许可证](NOTICE.md)

## 许可证

本仓库自定义导演层使用 [MIT License](LICENSE)。

Dramake 是独立上游项目，同样采用 MIT 许可证；使用可选安装器时会保留下载其许可证。详见 [NOTICE.md](NOTICE.md)。
