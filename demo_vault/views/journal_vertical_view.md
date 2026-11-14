# Journal View (Vertical)

```dataviewjs
// === Configuration ===
const MAX_CHARS = 200; // Maximum characters shown from the first paragraph
const ENTRY_TYPE = "entry";

// Parse timestamp from filename: "YYMMDD HHmmss" or "YYMMDD HHmmss N"
function parseFilenameTime(fileName) {
    const match = fileName.match(/^(\d{2})(\d{2})(\d{2})\s+(\d{2})(\d{2})(\d{2})(?:\s+(\d+))?$/);
    if (!match) return null;

    const [, yy, mm, dd, hh, min, ss, suffixStr] = match;
    const year = 2000 + parseInt(yy, 10);
    const month = parseInt(mm, 10);
    const day = parseInt(dd, 10);
    const suffix = suffixStr ? parseInt(suffixStr, 10) : 0;

    const dayKey = `${year}-${mm}-${dd}`;
    const dateObj = new Date(year, month - 1, day);
    const weekday = dateObj.toLocaleDateString(undefined, { weekday: "long" });
    const dayLabel = `${dayKey} — ${weekday}`;
    const timeLabel = `${hh}:${min}:${ss}` + (suffix > 0 ? ` (${suffix})` : "");

    // Numeric key for descending sort (newest to oldest)
    const timeKey = Number(`${year}${mm}${dd}${hh}${min}${ss}`);

    return { dayKey, dayLabel, timeLabel, timeKey, suffix };
}

// Extract and truncate the first non-empty paragraph of the markdown body
function extractFirstParagraph(rawContent, maxChars) {
    const withoutFrontmatter = rawContent.replace(/^---\r?\n[\s\S]*?\r?\n---(?:\r?\n|$)/, "");
    const paragraphs = withoutFrontmatter
        .split(/\r?\n\s*\r?\n/)
        .map(p => p.replace(/\r?\n+/g, " ").trim())
        .filter(Boolean);

    if (paragraphs.length === 0) return "";

    const first = paragraphs[0];
    if (first.length <= maxChars) return first;
    return first.slice(0, maxChars).trimEnd() + "…";
}

function escapeHtml(str) {
    return str
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
}

// Query notes of type "entry" inside the notes folder (excluding templates)
const pages = dv.pages()
    .where(p =>
        p.type === ENTRY_TYPE &&
        (p.file.folder === "notes" || p.file.folder.endsWith("/notes"))
    )
    .array();

const entries = [];
for (const page of pages) {
    const parsed = parseFilenameTime(page.file.name);
    if (!parsed) continue;

    const raw = await dv.io.load(page.file.path);
    const excerpt = extractFirstParagraph(raw, MAX_CHARS);
    entries.push({ page, ...parsed, excerpt });
}

// Sort newest to oldest by timestamp, then collision suffix descending
entries.sort((a, b) => {
    if (b.timeKey !== a.timeKey) return b.timeKey - a.timeKey;
    return b.suffix - a.suffix;
});

// Group by day (preserving newest-to-oldest order)
const dayGroups = new Map();
for (const entry of entries) {
    if (!dayGroups.has(entry.dayKey)) {
        dayGroups.set(entry.dayKey, { dayLabel: entry.dayLabel, items: [] });
    }
    dayGroups.get(entry.dayKey).items.push(entry);
}

// Scoped vertical timeline styles using Obsidian CSS variables (no cards)
const style = document.createElement("style");
style.textContent = `
    .jv-vert-wrap {
        display: flex;
        flex-direction: column;
        gap: 2rem;
        margin-top: 0.75rem;
        max-width: 72ch;
    }
    .jv-vert-day-header {
        display: flex;
        align-items: baseline;
        justify-content: space-between;
        padding-bottom: 0.45rem;
        margin-bottom: 0.85rem;
        border-bottom: 1px solid var(--background-modifier-border);
    }
    .jv-vert-day-title {
        font-size: 1.08rem;
        font-weight: 650;
        color: var(--text-normal);
        letter-spacing: -0.01em;
    }
    .jv-vert-day-count {
        font-size: 0.8rem;
        color: var(--text-muted);
    }
    .jv-vert-list {
        display: flex;
        flex-direction: column;
        border-left: 2px solid var(--background-modifier-border);
        margin-left: 0.35rem;
        padding-left: 1.15rem;
        gap: 1rem;
    }
    .jv-vert-item {
        position: relative;
        padding-bottom: 0.9rem;
        border-bottom: 1px dashed var(--background-modifier-border);
    }
    .jv-vert-item:last-child {
        padding-bottom: 0;
        border-bottom: none;
    }
    .jv-vert-item::before {
        content: "";
        position: absolute;
        left: -1.42rem;
        top: 0.42rem;
        width: 7px;
        height: 7px;
        border-radius: 50%;
        background: var(--text-accent);
    }
    .jv-vert-meta {
        display: flex;
        align-items: baseline;
        gap: 0.65rem;
        margin-bottom: 0.25rem;
    }
    .jv-vert-time {
        font-family: var(--font-monospace);
        font-size: 0.8rem;
        color: var(--text-muted);
        flex-shrink: 0;
    }
    .jv-vert-link {
        font-weight: 600;
        font-size: 0.94rem;
        text-decoration: none;
    }
    .jv-vert-excerpt {
        font-size: 0.93rem;
        line-height: 1.55;
        color: var(--text-normal);
        margin: 0;
    }
    .jv-vert-empty {
        color: var(--text-muted);
        font-style: italic;
    }
`;
dv.container.appendChild(style);

if (dayGroups.size === 0) {
    dv.paragraph("_No journal entries found._");
} else {
    const wrap = dv.container.createDiv({ cls: "jv-vert-wrap" });

    for (const [, group] of dayGroups) {
        const section = wrap.createDiv({ cls: "jv-vert-day" });

        const header = section.createDiv({ cls: "jv-vert-day-header" });
        header.createSpan({ cls: "jv-vert-day-title", text: group.dayLabel });
        const countText = group.items.length === 1 ? "1 entry" : `${group.items.length} entries`;
        header.createSpan({ cls: "jv-vert-day-count", text: countText });

        const list = section.createDiv({ cls: "jv-vert-list" });

        for (const item of group.items) {
            const row = list.createDiv({ cls: "jv-vert-item" });

            const meta = row.createDiv({ cls: "jv-vert-meta" });
            meta.createSpan({ cls: "jv-vert-time", text: item.timeLabel });
            meta.createEl("a", {
                cls: "internal-link jv-vert-link",
                text: item.page.file.name,
                attr: {
                    "data-href": item.page.file.path,
                    href: item.page.file.path,
                    rel: "noopener"
                }
            });

            if (item.excerpt) {
                const p = row.createEl("p", { cls: "jv-vert-excerpt" });
                p.innerHTML = escapeHtml(item.excerpt);
            } else {
                row.createEl("p", {
                    cls: "jv-vert-excerpt jv-vert-empty",
                    text: "No content yet"
                });
            }
        }
    }
}
```
