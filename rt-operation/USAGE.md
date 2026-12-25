# RT-operation 使用指南

## 常用请求

| 输入 | 结果 |
|---|---|
| 截图 + `apply 3.1.6 奥迪` | 上传原图和一张十方案合图，返回四段英文文案 |
| 截图 + `创建 RT，只生成内容` + 改动 | 生成含 Before、After 和 Mockup 的草稿，跳过提交 |
| `创建 RT` + 改动 | 在 MS / DE4 建单并返回链接。纯文字请求的图片字段填 `XXX` |
| `Todo List` | 我的 DE4 待办 |
| `我创建的` / `我创建的列表` | 本月本人创建、当前分配给本人且平台含 Flutter 的工单数量或明细 |
| `获取详情 361683` / `获取 comment 361683` | 工单正文或符合条件的 Todo 评论，附中文翻译 |

同一界面的多处改动可以放在一张 After 里。如果有多个状态，例如空白页、已上传照片和替换确认弹窗，每个状态各保留一张完整截图。草稿和正式工单都按交互顺序集中展示，Content 中不插入图片地址。单图仍用 `After: URL`，多图示例如下。

```text
After:
https://s.utui.cc/u/example-empty
https://s.utui.cc/u/example-photos
https://s.utui.cc/u/example-confirm
```

Mockup 默认从原图独立生成，如需同步改动，可写“Mockup 里也把编辑按钮移到标题右侧”。有截图时，草稿流程也会上传图片。可指定“不上传”或“跳过 Mockup”。

## 环境与认证

- 使用 Python 3.9+。首次配置、更换令牌或遇到 401 时，在终端进入技能目录，运行 `python3 -B scripts/todo.py --configure`，按提示隐藏输入。查询与建单共用 macOS 钥匙串 `cc.utui.rt.rt-operation`。403 时检查接口和 DE4 权限。
- 普通改图使用内置图像工具。仅对 Mockup 的原图、合图和待上传图片在本机检测人脸并打码，需 macOS 14+、Vision 和 Swift 命令行工具。仅生成本地 After 时跳过检测。图床单独认证。
- 生成 Mockup 或上传图片时优先复用本机 `mockup-generator`，缺失时需 Git、网络和仓库读取权限，从 `Mad11x/CodeXSkill` 的 main 分支安装到 `~/.agents/skills/mockup-generator`。

## 建单配置

默认指派给 MadMa，Modules 为 Others，Platforms 为 Flutter，Category 为 SM iOS，Sites 为 sm。类型和状态采用 DE4 默认值，优先级使用项目的 `default_priority`，缺失或为空时使用 `yt_128_1`。字段缺失或匹配不唯一时停止提交。

在技能目录运行 `python3 -B scripts/rt_work_item.py --check` 可只读检查配置。`priority_source` 显示优先级来源。检查通过不能证明有写入权限。
