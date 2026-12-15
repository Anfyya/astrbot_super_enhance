# AGENTS.md

本文件面向在 `astrbot_super_enhance` 仓库中工作的 AI Agent 与开发者。

## WebUI（上下文与状态管理页）修改规范（必读）

`pages/context/` 采用**源码 + 构建薄壳 + 内容哈希强缓存静态包**结构，修改 WebUI 时**必须**遵守以下流程：

1. **唯一可编辑的前端源码**：`pages/context/source.html`。
2. **严禁直接修改自动生成产物**：
   - `pages/context/index.html`（由脚本生成的薄壳 HTML）
   - `pages/context/assets/app.<hash>.css` / `.css.gz`
   - `pages/context/assets/app.<hash>.js` / `.js.gz`
   - 直接手改这些文件会被下次构建覆盖；更严重的是，若反代（如 Nginx）对 `/se-assets/` 配置了 `Cache-Control: public, max-age=31536000, immutable`，直接改已发布的哈希资产会导致浏览器/CDN 长期命中旧缓存而不更新。
3. **改完必须重新构建**：
   ```bash
   python3 scripts/build_context_assets.py
   ```
   脚本零外部依赖，会自动：
   - 从 `pages/context/source.html` 提取并压缩 `<style>` / `<script>`；
   - 生成带 8 位内容哈希的 `pages/context/assets/app.<hash>.{css,js}` 及其 level-9 预压 `.gz`；
   - 自动清理旧哈希产物并对生成的 JS 执行 `node --check`（若环境有 `node`）；
   - 重写薄壳 `pages/context/index.html`（优先引用 `/se-assets/`，失败时自动降级到 `./assets/`）。
4. **提交与部署注意事项**：
   - 提交代码和上传服务器时，需一并同步 `pages/context/source.html`、`pages/context/index.html` 以及 `pages/context/assets/` 下的新哈希文件（上传到服务器时记得清理 `pages/context/assets/` 里不再使用的旧哈希文件）。

## WebUI 性能架构约定（改动前先了解）

- **前端 SWR 秒开与防空刷**：`source.html` 实现了 `localStorage` SWR 秒开首屏、`<link rel="preload">` + `async` 异步加载 `bridge-sdk.js`、O(1) `_ver` 判脏，以及 SSE `hello` 版本对比防断连重连空刷；改动首屏渲染或 SSE 逻辑时请保留这套机制。
- **接口懒加载（`core/page_api.py`）**：
  - `ctx/things` 默认仅下发未结束项与精确 `ended_summary` 统计，按需传 `?include_ended=1` 拉取历史「没了的」；
  - `ctx/world` 默认仅下发未解除约束与 `lifted_counts`，按需传 `?include_lifted=1` 拉取已解除约束；
  - 核心只读接口均返回 12 位 `_ver` 指纹，`ctx/stream` 的 `hello` / `change` 事件会携带 `_live_versions()`；
  - 插件启动后由 `_bg_warmup()` 异步预热缓存，非请求上下文读 query 参数务必走 `_req_args()` 辅助函数，不要直接读 `request.args`。
- **只读扫描零拷贝**：`WorldStore.entries_ro()` / `find_ro()` 返回内部只读视图，只读统计/渲染逻辑严禁原地修改其返回的字典或列表；需要修改时请使用 `entries()` / `find()`。
