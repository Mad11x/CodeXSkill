# RT-operation 使用说明

上传、改图和生成 Mockup 前，先用 macOS 14+ 的 Vision 在本机检测人脸，再检查头像、侧脸和多人照片。有人脸时只用遮挡后的副本作为后续原图，无人脸时沿用原文件。原文件不会被覆盖。成图也会检查。无法确认遮挡效果时暂停相关图片操作。

只有实际生成 After、Mockup 或上传图片时才会查找共享的 `mockup-generator`。已安装时直接读取本机版本，不访问 Git，也不会自动升级。未安装时，首次使用会从 `Mad11x/CodeXSkill` 的 main 分支安装到 `~/.agents/skills/mockup-generator`，需要 Python 3.9+、Git、网络和仓库读取权限。纯文本和查询任务不检查图片依赖。出图需要内置图像生成工具，团队上传需要 macOS 14+ 和 Swift 命令行工具。创建 RT 和查询统一使用 Python 3.9+ 与 macOS 钥匙串里的同一个 API Token。

RT 的 After 自动按 Content 在原图上改图。Apply 和 RT 的十方案 Mockup 仍独立使用原图和预设提示词，默认仅替换风格。要同时修改十方案合图，可另写“Mockup 里也把编辑按钮移到标题右侧”。

## Apply

只发图片、图片加风格词或明确输入 `apply`、`发送apply`、`创建apply`。优先用当前原图。明确要求 Apply 但没有附图时，使用最近的明确原图，无可用原图时请用户提供。上传原图后生成一张带 01–10 编号的合图并上传。风格依次取本次指定、最近实际使用、默认 Audi。

成功后仅返回固定版本说明、Screenshot or Video、ChatGPT prompts 和 ChatGPT mockup screenshot 四段，默认版本为 xx。Apply 不提交工单。

## 创建 RT 工单

说“创建 RT，只生成内容”或“创建 RT，不真的创建”时，只跳过向 RT 提交工单这一步。有截图时，草稿和正式工单默认都包含三个可点击的图片地址。Before 是原图，After 是按 Content 修改并核对后上传的单张效果图，Mockup 是从原图另行生成的十方案风格合图。只跳过 Mockup 时仍处理 After。明确要求不上传或不生图时按当次要求执行。需要的图片生成或上传失败时保留成功的链接，暂不提交。

草稿和正式工单的 Reason 默认不设长度上限，用尽量简短的英文说清对用户的影响。若你指定了长度或详略，以你的要求为准。

明确要求创建 RT 时，技能通过 RT API v2 提交。标题优先使用你给出的 Title，否则用英文概括修改建议。所有 RT 标题统一以 `SeniorMatch-` 开头，前缀后不加空格，已有前缀时不会重复添加。正文从 `Content:` 开始，保留 Reason、Before、After 和一组 Mockup 链接及提示词。只有文字时，缺失的图片链接使用 XXX。

| 字段 | 取值 |
| --- | --- |
| 工作区和项目 | MS / DE4 |
| Assignees | MadMa |
| Modules | Others |
| Platforms | Flutter |
| Category | SM iOS |
| Sites | sm |
| 状态、类型 | DE4 当前默认值 |
| 优先级 | 优先使用项目的 `default_priority`。缺失或为空时，DE4 使用 `yt_128_1`。只读检查中的 `priority_source` 标明来源。 |

创建前会在 DE4 的可指派成员中匹配 MadMa。找不到唯一匹配时暂停提交。已有查询令牌时直接复用，无需登录 RT 网页。首次配置或令牌失效时，在技能目录的交互终端运行 `python3 -B scripts/todo.py --configure`，按提示隐藏输入令牌。遇到 403 时检查 DE4 及接口权限。使用 `python3 -B scripts/rt_work_item.py --check` 可只读检查配置，无法据此确认写入权限。图床登录独立处理。成功后回复末尾附上工单链接。若提交结果不确定，先在 DE4 核对，避免重复创建。只看示例、预览草稿或修改模板时不会提交工单。

## 只读查询

- `todo list` 查看本人的 DE4 待办。
- `我创建的` 统计本月本人创建、分配给本人且平台包含 Flutter 的工单，追加“列表”查看明细。
- `获取详情 361316` 或 `获取评论 360367` 自动补全 DE4 编号，展示原文和中文翻译。
- 评论和回复按各自的内容和状态筛选。保留带 Todo 标记的评论和无状态的 Writer comment，即使同时触发了工作流变化。过滤空记录、单独的 API、QC 或取消标记，以及取消请求。例如，`api` 会被过滤，`Show API errors.` 仍可入选。
