# Source access and publishable visuals

Use tools actually available in the session. Discover their supported operations
and read applicable tool/skill instructions. Tool names such as WebFetch are
examples, not required integrations.

## Choose the reading path

| Source | Preferred access and coverage |
| --- | --- |
| Public article or documentation | Available direct web fetch/scrape tool, such as WebFetch. Read the full body and check for truncation. |
| X post, thread, or X Article | Local browse connection to Brave. Inspect the source, authored thread, article body, media, and editorial links. |
| Other page blocked or incomplete through direct fetch | Try the local Brave session through browse. Identify any remaining access boundary. |
| Repository | Official repository connector, source view, or local checkout. Pin the relevant revision; inspect implementation beyond README claims when needed. |
| Paper or PDF | Read the body, methods, results, limitations, and relevant appendices. Inspect figures or tables visually when text extraction loses their meaning. |
| Video or podcast | Full available transcript with timestamps and speaker context. Inspect video frames for visual claims; a transcript alone cannot establish them. |
| Private wiki or LAN source | Use authorized local-network access. Do not send private URLs or content to a hosted scraper merely to bypass access limits. |

Do not fetch a third-party mirror as though it were the original source. Identify
archives or alternative versions and their dates. If login, paywall, deletion, or
transcript gaps prevent full reading, record the limit. Do not bypass access
controls or claim to have watched a video from its title and description.

## Browse with the existing Brave session

The conventional checkout is `~/Projects/browse` (plural `Projects`). Honor an
explicit alternate path. Use the exposed Browse MCP tools when available. For
the Rust build, read the checkout's README and the built CLI help. See
your local browser automation runbook
for the current fork setup and the historical TypeScript instructions.

From the Rust checkout, this status command checks the relay and extension:

```bash
~/Projects/browse/rust/target/release/browse status --json
```

If the shell's `browse` points to an older build, use the configured MCP
executable or the explicit checkout path. Reuse healthy pairing and keep
the relay running during research. Follow the project overview if the relay,
extension or pairing is missing. Do not change browser settings or restart an
active relay just to retrieve a page.

Once paired, the enabled extension connects while Brave runs. The agent can
open its own tabs directly. To use a tab the user already opened, have the
user lend it with the Browse toolbar button. Then select it by ID from
`tabs`. Inspect only the relevant content.

For an unpacked source build, select the checkout's `dist/` folder with
Brave's **Load unpacked** button. Follow the overview for pairing and browser
verification. Have the user complete browser-only installation or login steps
when needed.

Retain the returned tab ID across calls. Inspect the real page before choosing
locators. Confirm that the source content has loaded after navigation. An
initial snapshot may contain only the page shell. X Article selectors can
change, so inspect the current DOM.

Use the active relay's guidance for an interactive challenge. In attended
mode, request handoff where appropriate. Prefer another source when access
is refused. Do not retry-loop a blocked site or assume a challenge cleared.
Publisher access and authorization still govern what source content is available.

Close only the tabs opened for the task. Release lent tabs through Browse's
tab controls. Avoid global cleanup that could affect another task.

## Linked-resource coverage

For every supplied source, inventory its editorial links, embedded media, named
papers/repos, and cited resources. Deduplicate aliases and tracking variants while
retaining a canonical, usable URL. Distinguish the author’s own thread from replies.
Read relevant replies as discussion, not as statements by the original author.

The article's Source section can use a compact table:

| Resource | Role | Coverage |
| --- | --- | --- |
| Descriptive primary-source link | Original argument, implementation, evidence, or discussion | Full text read; relevant section read; unavailable with reason; or listed but not reviewed |

Do not describe an unresolved redirect, inaccessible document, or search snippet
as reviewed. Preserve a dead-link entry when it explains an evidence gap. Pursue
further references when needed for a central claim, rather than treating the
inventory as an unbounded crawl queue.

## Screenshots and source pictures

Include representative page screenshots for each article when access and privacy
allow. Capture the source title, relevant interface, figure, or evidence that helps
a reader understand the article. If a screenshot cannot be obtained or safely
published, say why and continue with supported prose. Do not fabricate a capture.

Prefer element-scoped screenshots of the source content. Keep account menus,
private replies, usernames from unrelated accounts, tokens, and other private UI
out of the capture. If those cannot be excluded, do not publish the screenshot.
Keep the source date and enough context to avoid misleading crops.

Collect relevant source figures or pictures when retrieval and reuse are allowed.
Use canonical image URLs and preserve figure numbers, captions, attribution,
source URL, and access date. Link to material when reuse permission is unclear.
Do not download every avatar, tracking image, advertisement, or decorative asset.
Do not turn an image URL into a claim that the image file was downloaded.

Inspect every retained image for legibility, clipping, context, privacy, and hidden
metadata. Prefer useful, readable crops over giant full-page captures. Describe
what the image demonstrates and its limits. A source screenshot supports what
was displayed, not the truth of every claim on that page.

Store reviewed assets under Agent Wiki's
`source/content/artifacts/ARTICLE_SLUG/`. Use descriptive filenames, captions,
accessible alternative text, and the wiki's native image/asset links. Put source
and capture provenance in the article or a linked concise artifact. Avoid copying
cookies, browser profiles, raw authenticated page dumps, or complete third-party
works into the wiki. Follow `agent-wiki-documentation` for optional diagrams and asset validation.
