# Journal
```dataviewjs
const pages = dv.pages("")
    .where(p =>
       p.type === "entry" &&
        /^\d{6} \d{4}$/.test(p.file.name)
    )
    .sort(p => p.file.name, "desc");

for (const page of pages) {
    const content = await dv.io.load(page.file.path);
    const body = content.replace(/^---[\s\S]*?---\s*/, "");
    const line = body.split(/\r?\n/).find(l => l.trim()) ?? "";

    dv.paragraph(`${line} — ${dv.fileLink(page.file.path, false, page.file.name)}`);
}
```
