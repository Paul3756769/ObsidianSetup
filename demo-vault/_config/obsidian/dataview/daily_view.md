# Daily Notes View

```dataviewjs
const code = await dv.app.vault.adapter.read(
    "_config/obsidian/dataview/scripts/daily_view.js"
);
const mod = { exports: {} };
new Function("module", "exports", code)(mod, mod.exports);
await mod.exports(dv, {
    layout: "grid",
    emptyMessage: "_No daily notes found._"
});
```
