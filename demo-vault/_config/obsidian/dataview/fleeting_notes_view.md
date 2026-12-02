# Fleeting Notes View

```dataviewjs
const code = await dv.app.vault.adapter.read(
    "_config/obsidian/dataview/scripts/fleeting_view.js"
);
const mod = { exports: {} };
new Function("module", "exports", code)(mod, mod.exports);
await mod.exports(dv, {
    types: ["entry", "note"],
    layout: "timeline",
    showTagBar: true,
    showFlagToggles: "all",
    displayModeByType: { entry: "excerpt", note: "title" },
    showTypeBadge: true,
    itemLabels: ["item", "items"],
    emptyMessage: "_No fleeting notes found._",
    emptyFilteredMessage: "No matching fleeting notes found."
});
```
