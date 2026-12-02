# Threads View

```dataviewjs
const code = await dv.app.vault.adapter.read(
    "_config/obsidian/dataview/scripts/thread_view.js"
);
const mod = { exports: {} };
new Function("module", "exports", code)(mod, mod.exports);
await mod.exports(dv, {
    defaultOnlyActive: false,
    defaultOnlyPriority: false,
    maxLinksPerThread: 10,
    emptyMessage: "_No thread notes found._",
    emptyFilteredMessage: "No matching threads found."
});
```
