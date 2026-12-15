# `pages/context/` — 插件 WebUI 构建说明

| 路径 | 角色 | 能否手改 |
| --- | --- | --- |
| `source.html` | 完整可读的前端源码（HTML + CSS + JS 单文件） | **✅ 唯一修改入口** |
| `index.html` | 自动生成的薄壳 HTML（引用内容哈希 CSS/JS） | **❌ 禁止手改** |
| `assets/app.<hash>.{css,js}` | 自动生成的压缩静态资源 | **❌ 禁止手改** |
| `assets/app.<hash>.{css,js}.gz` | level-9 预压包（供反代 `gzip_static on` 零 CPU 直出） | **❌ 禁止手改** |

## 修改与构建命令

编辑 `pages/context/source.html` 后，在插件根目录执行：

```bash
python3 scripts/build_context_assets.py
```

执行完成后，将 `source.html`、`index.html` 与 `assets/` 下新生成的哈希文件（并移除旧哈希文件）一起提交或部署即可。

> 若反向代理（如 Nginx）将 `/se-assets/` 映射到 `pages/context/assets/` 并开启 `gzip_static on` + `Cache-Control: public, max-age=31536000, immutable`，页面可命中强缓存瞬开；若未配置反代，`index.html` 内置的 `onerror` 会自动回退到相对路径 `./assets/`，无需额外配置也可正常工作。
