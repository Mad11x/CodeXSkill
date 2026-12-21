# Comment Template 使用说明

## 什么时候使用

当你需要把中文或英文的设计建议整理成格式统一、可以直接复制到邮件或评审系统的英文评论时使用。它也适合创建 RT、制作文字替换评论、取消某条评论，以及根据界面截图生成指定品牌风格的 mockup。

## 怎么使用

- 只发图片，或只发图片加风格词（如“保时捷”），默认走 Apply。即使上次是单独生成 Mockup，也无需再写“发送apply”或“创建apply”。先上传原图，再生成并上传 1 张包含 01–10 编号方案的合成图，结果仅在当前对话返回。明确指定其他任务或为待处理任务补图时，按该任务执行。
- 说“帮我创建一个 comment：删除按钮前应该增加确认弹窗”，会得到完整的英文评审评论和对应 Reason。
- 附上截图并说“创建RT，把右上角的筛选图标改成文字按钮，宝马”，会在 RT 的 MS 工作区 DE4 项目创建一条工单，只生成并上传一张 BMW 风格合成图。也支持“创建 RT”和“create RT”，忽略大小写。
- 说“替换文字：把 ACTIVITY NOTIFICATION 改为 Activity notifications”，评论开头会分三行显示原文、Change to 和新文案。

  ACTIVITY NOTIFICATION<br>
  Change to<br>
  Activity notifications

- 上传一张界面截图并说“创建 mockup，Apple”，会按 Apple 风格生成界面 mockup，自动上传后只返回图片网址。
- 说“取消 Comment：这个改动会降低主要操作的可见性”，会得到取消评论结构和简洁的拒绝理由。

## 建议和 Reason 的写作规则

普通 Comment、替换文字 Comment、Cancel Comment 和 RT 都按以下规则生成英文文案，预览与提交使用相同的标准。

- 保留原始意图、必要功能和全部要求。用自然、简洁、专业的英文说清改动位置和具体操作，避免逐字直译。
- 结合实际使用场景说明用户遇到的困难和改进后的收益，优先考虑易用性、可读性、无障碍体验、操作效率和交互清晰度。取消评论时说明保留现有方案对用户的价值或能避免的困难。
- 表达客观、合理、有建设性，避免主观评价、夸张和无依据的效果承诺。不保证审核通过，也不规避审核规则。
- Reason 正文必须为英文，最多 120 个字符，包含空格和标点，不计固定的 `Reason: ` 标签。输出前检查，超限时改写并重新计数。RT 客户端在提交前还会校验长度。
- 原有模板格式保持不变，只有 RT 使用 `Content:` 前缀。文案替换保留指定的原文和新文案，取消评论保留固定开头。

## 创建 RT 工单

说“创建 RT，只生成内容”或“创建 RT，不真的创建”时，只跳过向 RT 提交工单这一步。提供截图时，仍会上传原图，生成并上传一张带风格的 Mockup，返回带前缀的 Title 和含两个图片链接的完整正文。明确要求不上传或不生图时按当次要求执行。

明确要求创建 RT 时，技能通过 Add work item 接口提交。标题优先使用你给出的 Title，否则用英文概括修改建议。所有 RT 标题统一以 `SeniorMatch-` 开头，前缀后不加空格，已有前缀时不会重复添加。正文从 `Content:` 开始，保留 Reason、Before、After 和一组 Mockup 链接及提示词。只有文字时，缺失的图片链接使用 XXX。

| 字段 | 取值 |
| --- | --- |
| 工作区和项目 | MS / DE4 |
| Assignees | MadMa |
| Modules | Others |
| Platforms | Flutter |
| Category | SM iOS |
| Sites | sm |
| 状态、优先级、类型 | DE4 当前默认值 |

创建前会在 DE4 的可指派成员中匹配 MadMa。找不到唯一匹配时暂停提交。首次使用或登录过期时，在 RT 窗口选择 Continue with Keycloak 并完成登录。成功后回复末尾附上工单链接。若提交结果不确定，先在 DE4 核对，避免重复创建。只看示例、预览草稿或修改模板时不会提交工单。

## 要准备什么

普通评论和 RT 都可以只提供文字。没有截图时不会自动沿用旧图，缺失的链接保留 XXX。Apply 优先使用本次提供或明确指定的原图。没有附件时沿用当前对话中最近一张明确相关的用户原图。若没有可用原图或指向不明，会先请你提供或确认截图。以下风格规则适用于 Apply、单独生成 Mockup 和评论配图。

- 同时提供图片和风格时，使用本次图片，先将风格词转为英文，例如“保时捷”对应 Porsche。
- 只给图片时，沿用本对话中上一次实际使用的风格。没有可沿用的风格时，自动使用默认风格 Audi，无需再次输入。
- 单独创建 Mockup 时若只给风格词，用最近一张你提供的原图重新设计。没有可用原图时，直接返回完整的英文生图提示词。

所有模式都在出图前核对内容、布局、比例和编号，每张合成图只生成一次。需要两张合成图时，两组提示词各生成一次。除非你明确要求修改，出图后直接使用首版，不再自动修图或重做。

每张合成图包含 10 个方案，按从左到右、从上到下的顺序在界面外标注 01–10。使用白底，避免大面积黑色和风格品牌的标志、产品元素。每个界面约为 9:16，等比缩放并完整展示，必要时加宽画布和留白。方案应在视觉、布局、组件、信息层级和细节上有实质差异。除你指定的改动外，保留原始内容和全部功能。

创建普通评论、RT 或文案替换评论时，技能会将本次提供的原始截图按原样上传到团队图床，把返回的网址填入 Before。若已指定 Before 网址，则优先使用该网址，不重复上传。没有原图或可用链接时保留 XXX。

## 输出什么

评论按正常段落排版，网址可直接点击，缺失的 Before 和 Mockup 链接标记为 XXX。普通评论、RT 和文案替换评论中，Before 后的字段是模板固定文案，随评论一起输出，不触发额外操作。

成功生成并上传后，用链接交付 Mockup。回复中不附图片、缩略图或本地路径。

- Apply 先输出固定文案 “Done on sm flutter test environment, to be applied to sm flutter product app in xx version.”，再依次输出 Screenshot or Video（原图链接）、ChatGPT prompts（带英文风格词的简短提示词）、ChatGPT mockup screenshot（成图链接）。四段之间各空一行。仅在明确指定发布版本时替换 xx。风格依次取本次指定、最近实际使用、默认 Audi。
- 普通评论在 Before 后空一行，再固定显示 `After:fix it`，然后按生成顺序填入两个 Mockup 网址。
- RT 首行以 `Content:` 开头，空一格后直接写英文建议。后续保留 Reason、Before 和 `After:fix it`，Before 与 After 之间空一行。只保留第一组 Mockup from ChatGPT 和 Prompts，不生成第二张无品牌合成图。
- 文案替换在 Before 的下一行默认显示 `Check with the AI Mentor chatgpt: xxx`，保留两个 Mockup 网址。只有你单独指定 AI Mentor 网址时才会替换 xxx。
- 取消评论保留取消模板，填入一个 Mockup 网址。
- 单独生成 Mockup 或明确要求只给链接时，只返回可点击的图片网址，按生成顺序每行一个。

所有模式默认采用自动上传，统一使用同一套规则。已授权自动上传时，技能按当前模式将所需原图或成图直接上传到团队图床 s.utui.cc，保留头像、昵称、消息预览等原有内容，不重复询问。可以在当次请求中指定不上传或先脱敏。系统要求的授权和安全审核仍然适用。

在 macOS 14 及以上系统中，技能会用 Swift 工具直接向团队图床申请上传签名，再将成图上传到 S3。需要安装 Xcode 或命令行工具。首次登录或会话过期时，请在工具打开的独立「图床登录」窗口完成公司账号登录。该窗口与 Chrome 的登录状态相互独立。登录完成后工具会自动继续，不需要手动选图、复制 Cookie 或登录 czar。S3 确认成功后才返回图片网址。完整评论按生成顺序回填链接。每张含 10 个方案的合成图只上传一次。访问链接可能需要团队登录。取消评论和单独生成 Mockup 时只上传成图。遇到权限或安全审核拦截时会停止上传并说明原因。上传失败时会保留成功的链接并提示具体是哪张图，完整评论中缺失的链接保留占位符。跳过上传或上传失败时也不会改发图片。

## 使用注意事项

The generated review comment is designed for direct use in email and design-review tools. Check the Before link before sending, replace placeholder links when no team image link is available, and provide a clear screenshot when requesting mockups. The skill keeps the original interface color tone unless the request explicitly asks for a visual change. For reliable results, state whether the task is a normal suggestion, an RT, a copy replacement, a mockup-only request, or a cancellation. The skill translates style terms into English and reuses only the latest relevant style in this conversation.
