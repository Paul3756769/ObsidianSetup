# Journal View (By Tag)

```dataviewjs
const code = await dv.app.vault.adapter.read(
    "_config/obsidian/dataview/scripts/fleeting_view.js"
);
const mod = { exports: {} };
new Function("module", "exports", code)(mod, mod.exports);
await mod.exports(dv, {
    types: ["entry"],
    layout: "timeline",
    showTagBar: true,
    showFlagToggles: "all",
    displayModeByType: { entry: "excerpt" },
    itemLabels: ["entry", "entries"],
    emptyMessage: "_No journal entries found._",
    emptyFilteredMessage: "No matching journal entries found."
});
```
