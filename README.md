# Skills

一套可复用的 AI Agent Skills 合集，每个 Skill 以独立目录存放，包含 `SKILL.md` 说明、脚本、模板与参考资料。

## 目录结构

```
skills/
├── README.md
├── LICENSE
└── <skill-name>/
    ├── SKILL.md            # Skill 定义与使用说明（含 YAML frontmatter）
    ├── scripts/            # 可执行的自动化脚本（可选）
    ├── templates/          # 配置/计划模板（可选）
    └── references/         # 详细文档、设计规范与踩坑记录（可选）
```

## Skills 列表

| Skill | 说明 |
| --- | --- |
| [vlog-documentary](vlog-documentary/) | 把多段手机/相机实拍素材（MP4/MOV/照片）加上地图截图或导航录屏，用 ffmpeg + edge-tts 做成中文纪录片风格旅行 VLOG：完整旁白、逐句字幕、电影调色、标题/数据卡/章节卡/地点标签、画中画、配乐与混音、抽帧验收。 |

## 使用方式

### 1. 作为 Agent Skill 加载

将需要的 Skill 目录放入客户端的 skills 目录（或直接引用本仓库路径），Agent 会根据 `SKILL.md` 中的 `description` 自动匹配并加载。

例如 OpenCode：

```bash
# 克隆仓库
git clone https://github.com/We-IOT/skills.git

# 将需要的 skill 链接到全局 skills 目录（按需替换 <name> 与客户端路径）
ln -s "$(pwd)/skills/<name>" ~/.config/opencode/skills/<name>
```

### 2. 直接运行脚本

每个 Skill 的 `SKILL.md` 都包含环境要求、运行步骤和命令示例，可脱离 Agent 手动执行。

以 `vlog-documentary` 为例：

```bash
ffmpeg -version | head -1
python3 -c "import PIL, numpy, soundfile, pydub, edge_tts; print(edge_tts.__version__)"
```

其余步骤详见 [vlog-documentary/SKILL.md](vlog-documentary/SKILL.md)。

## 新增 Skill 规范

1. 在仓库根目录创建 `<skill-name>/` 目录，名称使用小写字母和连字符。
2. 根目录下必须包含 `SKILL.md`，并以 YAML frontmatter 声明 `name` 与 `description`（description 写清楚“做什么 + 何时使用”，便于 Agent 匹配）。
3. 可执行脚本放 `scripts/`，模板放 `templates/`，长文档/规范放 `references/`。
4. 避免提交密钥、个人数据、大体积素材和运行产物；必要时补充 `.gitignore`。
5. 更新本 README 的 Skills 列表。

## 贡献

欢迎提交 PR 分享你的 Skill。请确保：

- `SKILL.md` 描述准确、步骤可复现
- 脚本经过实际运行验证
- 不包含敏感信息

## License

本项目基于 [Apache License 2.0](LICENSE) 开源。
