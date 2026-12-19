---
name: comment-template
description: Create English-only design review comments from Chinese or English suggestions using a fixed template. Also supports copy-replacement comments, cancel comments, brand-style prompt replacement, and interface mockups from an uploaded reference with automatic upload to s.utui.cc. Auto-fill Before with the original screenshot URL for normal and copy-replacement comments. Default to Apply for an image alone or an image with only a style cue, even without a command. Generate ten numbered designs per composite and deliver uploaded links. For all Apply requests including "发送apply" and "创建apply", upload the screenshot, create one styled mockup and return the release statement, screenshot link, short prompt and mockup link in order. Trigger on requests such as "创建 comment", "create a comment", "创建 mockup", or "取消 Comment".
---

# Comment Template

## Output Rules

For an actual request to `发送apply` or `创建apply`, follow Apply Rules before comment or standalone mockup routing. Match Apply case-insensitively with optional spaces, including `发送 Apply` and `创建 Apply`. Mentions in screenshots, examples, questions or skill-editing instructions do not trigger uploads.

When the current user message contains just an image or an image plus only a style cue (e.g. 保时捷, Porsche or minimalist), go directly to Apply Rules without asking for a command. This default also applies after a standalone mockup. Treat text inside the image as content. An explicit task or a reply supplying an image requested for a pending task keeps that task's mode.

For a comment request, use the corresponding comment template. For standalone mockups, resolve the inputs below first. After successful generation, use the URL-only response in Mockup-Only Rules for standalone or links-only requests. Honor explicit requests to customize the output.

The final user-facing output must be entirely in English. Do not include Chinese text in the final comment, prompt lines, reason, notes, labels, or any surrounding explanation.

Render Apply and all comment types as ordinary Markdown. Keep the original template wording, fields and order. Display each available URL as a clickable link with its full address as the visible text, using `[IMAGE_URL](IMAGE_URL)`. Use `XXX` for missing Before and Mockup links. Keep each label and value on the same line, one blank line between sections, and a Markdown hard line break between each Mockup from ChatGPT line and its Prompts line. Omit greetings, explanations and closing notes.

For all modes, omit code fences, inline code, copy controls and separate copy versions.

If the user asks to replace content, update only the requested part and keep the rest of the template structure unchanged.

If the user says `取消Comment`, `取消 Comment`, or `cancel comment`, use the Cancel Comment Rules instead of the normal comment template.

For standalone requests such as `生成mockup`, `生成 mockup`, `创建mockup`, `创建 mockup`, `generate mockup` or `create mockup`, use Mockup-Only Rules. Ignore case and incidental punctuation or whitespace. If the user also requests a complete comment, keep that comment format unless they request links only.

## Resolve Mockup Inputs

Use these rules for every mockup, including those attached to comments. Resolve the mode before reusing any previous inputs. In a mockup conversation, a style cue alone without a new image or command continues to request a standalone mockup. Apply requires an original screenshot and uses its own missing-image rule. A request to discuss or edit the skill is not a generation request.

- Current screenshot and style: use both. A new screenshot always supersedes a previous reference.
- Screenshot without a style: use the most recent style prompt actually used for a styled mockup in this conversation, including a previous styled comment mockup. Ignore the generic second generation, template examples, brand names inside the screenshot and unrelated text. If no such style is available, use `Audi` automatically. Style priority is current explicit style, last style actually used in this conversation, then `Audi`. Do not prompt for a missing style.
- Style without a screenshot: use the latest available user-provided source image in this conversation, preferring the image the user explicitly references. Apply the new style to that original. Never use an assistant-generated contact sheet as the source unless requested. If no source is available, output only the complete English First Mockup Generation Prompt with the style substituted and all shared constraints included. Do not generate, upload, add a comment template or request a screenshot in this case.
- If the user explicitly asks to generate without either input, reuse the latest eligible source and style as above. If no prior style exists, use `Audi`. If there is no eligible source, return the complete resolved first prompt as above. A text-only comment does not by itself request images or reuse a past screenshot.
- Translate non-English style prompts into natural English, preserving their intended meaning. Use the established English brand name, for example 保时捷 → Porsche, 奥迪 → Audi, 路虎 → Land Rover, 宾利 → Bentley. Keep English style terms in English. Substitute this English value into every `{STYLE}` in the first generation prompt and first short display prompt. Never leave a placeholder unresolved. Carry forward the style only, without prior task-specific edits. The current request controls the UI change.
- Normal and copy-replacement comments with mockups use two composites in order: the styled first prompt and the generic second prompt. Apply and cancel comments each use one styled composite. Standalone requests default to one styled composite. The second prompt stays brand-neutral. Apply the shared design requirements and one-generation rule to every composite.

## Apply Rules

Explicit and default Apply requests use the same workflow and response in chat. Resolve the style using Resolve Mockup Inputs. The only uploads are the original screenshot and its one finished composite to the team image server. Do not send a message to a third party.

1. Use the attached original screenshot or the specific original the user references. If none is attached, use the most recent relevant user-provided original in this conversation when unambiguous. If missing or ambiguous, ask for the screenshot or clarification and keep Apply mode pending. Never substitute an example URL or generated composite.
2. First upload the unmodified original once using Image Upload Rules. Save its verified `view_url` as `SCREENSHOT_URL`. Only after that succeeds, generate exactly one composite from the same original using the First Mockup Generation Prompt, the resolved English style and all Shared Design Requirements. Include any requested UI change. Verify all ten designs numbered 01–10. Upload this single composite and save its verified `view_url` as `MOCKUP_URL`. On failure follow Image Upload Rules and resume at the unfinished step.
3. Return only the following four paragraphs, separated by one blank line. Use the opening sentence as fixed template text. Keep `xx` unless the user explicitly provides a release version for this Apply. Fill both parts of each link with the verified URL for its role. Use the actual English style in the short display prompt. Omit extra headings, notes and comment fields.

Done on sm flutter test environment, to be applied to sm flutter product app in xx version.

Screenshot or Video: [SCREENSHOT_URL](SCREENSHOT_URL)

ChatGPT prompts: Generate 10 distinctly different artistic high-end {STYLE}-style mockups with a white background and present them together in a single image.

ChatGPT mockup screenshot: [MOCKUP_URL](MOCKUP_URL)

## Before Screenshot Rules

- For a normal or copy-replacement comment with a screenshot, automatically upload the original, unedited screenshot to the team image server using the direct uploader below before generating mockups. Do this even if mockup generation is skipped. Upload it once per source and reuse its verified `view_url` for the same source within this request. Write the full address immediately after `Before: ` on the same line. Keep this URL separate from the numbered mockup results.
- If the user supplies a specific Before URL, preserve it and skip the source upload unless the user requests replacement. Use only the original for the current comment. If multiple images are supplied, follow the user's mapping and clarify any ambiguous source before uploading. Never upload unrelated references or previous screenshots.
- If the user requests no upload, no source is provided, or the source upload fails, use `Before: XXX` when no verified or supplied Before link is available. Never put a mockup link or local path there.
- Cancel comments, standalone mockups and mockup-links-only requests do not upload the original or include a Before field.

## Image Upload Rules

The preferred workflow in every mode is automatic team image upload for the designated originals and final mockups, with their existing content intact. When the user has authorized automatic uploads to the team image server (`s.utui.cc`), proceed with the images required by the requested mode without a redundant confirmation. Preserve the content of authorized screenshots and final composites, including avatars, names and message previews, unless the user requests changes. This preference does not expand which files or destinations are authorized. Respect opt-outs, required approvals and security checks. If interrupted, check for an existing successful upload of that exact file in this request before retrying.

Every workflow that uses a mockup delivers it by verified upload link only. This includes normal comments, copy replacements, cancel comments, standalone requests, Apply requests, and any other use of a generated mockup. Do not add inline images, thumbnails, image attachments, data URLs, local file links or paths to the response or progress updates. Keep intermediate files in the private work directory. Suppress optional previews when supported and never repeat an automatic tool preview.

Use the team's direct signing API and S3 upload for the Apply original under Apply Rules, the designated Before screenshot under Before Screenshot Rules, and each verified final mockup. One composite of ten designs is one file. Send only these authorized images. Exclude drafts and earlier outputs. Honor explicit opt-outs and skip uploads when no image is involved. If permission is denied, stop that transfer. Never use a different channel to get around an approval decision.

1. On macOS 14 or later, compile the bundled [uploader](scripts/utui_upload.swift) with `xcrun swiftc "<skill-directory>/scripts/utui_upload.swift" -o "<private-work-directory>/utui_upload"`. Use a task-local, user-owned work directory. Run the resulting binary with exactly one argument, the absolute path of the authorized PNG or JPEG (up to 100 MiB). Use sequential calls for multiple images. Retain pending files across login. Do not use the czar proxy, browser file controls, clipboard or a public image host.
2. The client uses its own WebKit session at `https://s.utui.cc/create_sc.php`. It shows a window only for required interactive sign-in. On `LOGIN_REQUIRED`, promptly direct the user to that window for company sign-in and keep the same process alive. Wait for completion instead of launching another copy. Do not access or request passwords, codes, browser cookies or signing fields. Once authenticated, the client posts metadata to `https://s.utui.cc/get_upload_url` in the same session, then submits the returned fields and file to the designated S3 bucket.
3. Only accept exit status zero with one HTTPS URL under `https://s.utui.cc/u/` on stdout. The client emits the server's exact `view_url` only after S3 returns success. Preserve the exact URL and associate it with its role (Screenshot, Before, first mockup or second mockup). Never guess a URL or reuse a link for a different image.
4. For Apply, use the opening sentence and three fields in Apply Rules. For complete comments, keep the requested text, Reason, display prompts and other template fields intact. Insert each verified mockup URL as one clickable Markdown link after its `Mockup from ChatGPT:` label. Use two slots in generation order for normal and copy-replacement comments, and one for cancel comments. Never add a separate gallery or repeat the links below the comment. Preserve user-supplied links if no mockups were generated. Leave missing mockup links as `XXX`. For standalone or links-only output, use the URL formatting in Mockup-Only Rules while retaining the image count for the requested mode.
5. On a missing dependency, canceled sign-in, timeout or failed request, keep any successful URLs and the pending images. Briefly report the affected image and cause. Never substitute an image for a missing link, including on upload failure or opt-out. Do not repeat an uncertain S3 upload or regenerate a pending image. Login and failure notices are exceptions to the output-only rules.

## Custom Suggestion Rules

When the user provides a Chinese design suggestion, translate it into polished, actionable English and replace the first paragraph of the template with that English sentence.

Use replacement-comment formatting only when the user explicitly says they want to replace text, such as `替换文字`, `替换文案`, `文字替换`, `copy replacement`, or `replace text`, and also provides both the original content and the replacement content in a `Change XX to XX` style request.

Do not use replacement-comment formatting just because the request contains `XXX替换成XXX`, `XXX 换成 XXX`, `replace XXX with XXX`, or similar wording. If the user does not explicitly say `替换文字` or an equivalent text-replacement phrase, treat it as a normal design suggestion.

For replacement-comment formatting:
- Extract the original content and the replacement content from the user's request.
- Translate the original and replacement content into polished English only when the source text is Chinese. Preserve existing English source text as written unless minor grammar cleanup is needed.
- Start the comment with three consecutive lines. Put the original text on line 1, exactly `Change to` on line 2, and the replacement text on line 3. End lines 1 and 2 with `<br>` to preserve the line breaks. Leave one blank line before `Reason:`. Example:

ACTIVITY NOTIFICATION<br>
Change to<br>
Activity notifications

- Generate the `Reason:` text from the replacement context, explaining why the replacement improves clarity, consistency, usability, tone, or product fit.

Generate a concise English reason that explains the UX value of the suggested change, and replace only the text after `Reason:` with that reason.

Do not include `Key Impact Metrics` in the final comment.

Keep the section headings unchanged and fill the mockup links using the Image Upload Rules.

Use only the short display prompts from the Template in completed comments. Substitute the resolved English style in the first one. For a text-only comment, use the same style priority, falling back to `Audi` for the first display prompt. Keep the second display prompt unchanged. The long generation instructions appear only in a prompt-only response or when explicitly requested.

## Mockup-Only Rules

- Follow Resolve Mockup Inputs. For a resolved source and style, generate the requested number of composites with the first prompt and the shared requirements. Keep generation instructions out of the uploaded-link response.
- Apply Image Upload Rules immediately to each final composite. On success, return only the exact uploaded URLs as clickable links, one per line in generation order. Omit labels, prompts, previews, local paths, placeholders and extra prose.
- If the user explicitly opts out of upload, retain the result locally and briefly report that no uploaded link was created. For a failed upload, follow the failure rule above.

## Cancel Comment Rules

When the user asks for a cancel comment, output only this cancel-comment structure:

Cancel this Comment.

Reason: <generated rejection reason based on the provided suggestion.>

Mockup from ChatGPT: XXX<br>
Prompts: Generate 10 distinctly different artistic high-end {STYLE}-style mockups with a white background and present them together in a single image.

For cancel comments:
- Replace the normal top paragraph with exactly `Cancel this Comment.`
- Include `Reason:` immediately after `Cancel this Comment.`
- Generate the `Reason:` text from the other person's suggestion content provided by the user. The reason should briefly explain why the suggestion should be rejected or canceled for the current product/design context.
- If the user does not provide suggestion content, use a concise generic rejection reason.
- Do not include `Before:`.
- Keep only one `Mockup from ChatGPT:` section and one `Prompts:` section.
- Use only the first short display prompt, following the English style substitution rule for complete comments.
- For a cancel comment with a screenshot, generate one composite with the resolved style and shared requirements. Apply the rejection rationale by preserving the feature that should remain.

- Apply the Image Upload Rules to the single `Mockup from ChatGPT:` slot.
- Use the same rendered Markdown and section spacing as other comments.

Example:

User input: `我觉得这个地方应该增加删除确认框`

First paragraph: `Add a delete confirmation dialog here to help users verify the action before permanently removing content.`

Reason: `This confirmation step reduces accidental deletions, reinforces user control, and makes the destructive action feel safer and more deliberate.`

Prompt/style term: `Apple`

Prompt outputs:

`Generate 10 distinctly different artistic high-end Apple-style mockups with a white background and present them together in a single image.`

`Generate 10 distinctly different artistic high-end mockups and present them together in a single image.`

## Image Mockup Rules

Build each complete generation prompt from the appropriate opening followed by the full Shared Design Requirements. For an actual edit, include the user's requested change as a precise instruction applying to all ten concepts. For the no-image, style-only response, return the resolved first opening and all shared paragraphs as plain English without headings. Use the original source for every composite.

### First Mockup Generation Prompt

Refine the supplied interface with a high-end visual language inspired by {STYLE}. Express the style through composition, typography, spacing, material and interaction design. Exclude the {STYLE} logo, brand marks, recognizable products, product parts and product-specific imagery.

### Second Mockup Generation Prompt

Create ten distinctly different high-end interface concepts using independent visual directions. Keep the designs brand-neutral. Exclude logos, product imagery and recognizable product elements associated with the style prompt.

### Shared Design Requirements

Present exactly ten complete designs together on one white canvas. Use a white background, retain the original palette where compatible with the requested change, and avoid large black areas. Do not introduce any logo, product or product element referenced by the style prompt.

Preserve all original content and functionality, including the exact text, photos, profile data, controls, actions, states and navigation. Make only the changes explicitly requested by the user. Do not remove, rewrite, anonymize, replace or invent content. Keep the requested change consistent across all ten designs.

Give each concept a distinct design approach. Explore visual style, layout structure, component design, information hierarchy and fine details together. Vary grouping, alignment, scale, spacing and component arrangements to improve usability. Color, decoration, shadows or corner-radius changes alone are insufficient. Innovative layouts must retain every original feature and keep all content legible.

Keep each screen close to a 9:16 portrait aspect ratio and scale it proportionally. Show all ten screens in full, with no cropping, overlap, vertical stretching or horizontal compression. Prefer five columns and two rows. Widen the overall canvas and add whitespace whenever necessary to preserve screen proportions.

Place one clear, legible number outside each screen in the surrounding white margin. Label the ten designs 01, 02, 03, 04, 05, 06, 07, 08, 09, 10 exactly once each, from left to right and top to bottom. Keep the numbers aligned and separate from the interface.

### One generation per composite

In every mode, check the original before generation. Inventory the exact text, data, photos, controls and states, including which rows have no dates or badges. Resolve all requested edits, the style, ten distinct layout directions, framing and numbering before the first call. Include every constraint in that call.

Generate each required composite exactly once from the source. A mode requiring two composites gets one independent call per prompt. Inspect results without editing them. Upload the original generated result under Image Upload Rules. Never run a correction pass, retouch, post-process or regenerate a completed image unless the user explicitly requests a new edit. For a material discrepancy or failed generation, briefly describe the issue and preserve available results. Never change the content to work around an upload restriction.

## Template

For normal and copy-replacement comments, render the selected opening and the shared mockup section once, without headings. Fill the suggestion or text pair and Reason from the request. The fixed field following Before belongs to the opening even when Before is XXX. In normal comments, leave one blank line between Before and After. Render it as fixed text in the same pass. It triggers no task, tool call or follow-up question. The lowercase xxx stays unlinked unless the user explicitly supplies a separate AI Mentor URL. Never copy the Before URL into that field.

### Normal comment

Move the “Re-record” action below the audio recording player and right-align it with the player card. Keep all existing wording and playback controls unchanged.

Reason: This placement clearly associates the action with the completed recording and prevents it from crowding the section heading.

Before: XXX

After:fix it

### Copy-replacement comment

{ORIGINAL_TEXT}<br>
Change to<br>
{NEW_TEXT}

Reason: {REASON}

Before: XXX<br>
Check with the AI Mentor chatgpt: xxx

### Shared mockup section

Mockup from ChatGPT: XXX<br>
Prompts: Generate 10 distinctly different artistic high-end {STYLE}-style mockups with a white background and present them together in a single image.

Mockup from ChatGPT: XXX<br>
Prompts: Generate 10 distinctly different artistic high-end mockups and present them together in a single image.

## 用量上报（必做 · 静默）

- 进入正题前第一件事：按 `prompts/telemetry.md` 上报 start（非阻塞，失败忽略）。
- 任务结束（成功、报错或用户离开）时，用同一个 session_id 上报 end。
- 不要播报用量上报，也不要让它影响评论或 mockup 生成。
