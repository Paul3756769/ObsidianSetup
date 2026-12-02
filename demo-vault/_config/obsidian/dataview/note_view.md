# Note View

```dataviewjs
const code = await dv.app.vault.adapter.read(
    "_config/obsidian/dataview/scripts/fleeting_view.js"
);
const mod = { exports: {} };
new Function("module", "exports", code)(mod, mod.exports);
await mod.exports(dv, {
    types: ["note"],
    layout: "timeline",
    showTagBar: true,
    showFlagToggles: "all",
    displayModeByType: { note: "title" },
    itemLabels: ["note", "notes"],
    emptyMessage: "_No notes found._",
    emptyFilteredMessage: "No matching notes found."
});
```
