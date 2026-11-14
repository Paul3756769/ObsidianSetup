# Journal View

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

// Scoped card styles using Obsidian CSS variables
const style = document.createElement("style");
style.textContent = `
    .journal-view-wrap {
        display: flex;
        flex-direction: column;
        gap: 1.5rem;
        margin-top: 0.5rem;
    }
    .journal-day-header {
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding-bottom: 0.4rem;
        margin-bottom: 0.75rem;
        border-bottom: 1px solid var(--background-modifier-border);
    }
    .journal-day-title {
        font-size: 1.05rem;
        font-weight: 600;
        color: var(--text-normal);
    }
    .journal-day-count {
        font-size: 0.78rem;
        color: var(--text-muted);
        background: var(--background-secondary);
        border: 1px solid var(--background-modifier-border);
        border-radius: 999px;
        padding: 0.1rem 0.55rem;
    }
    .journal-card-grid {
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
        gap: 0.75rem;
    }
    .journal-card {
        display: flex;
        flex-direction: column;
        gap: 0.45rem;
        padding: 0.85rem 1rem;
        background: var(--background-secondary);
        border: 1px solid var(--background-modifier-border);
        border-radius: var(--radius-m, 8px);
        transition: border-color 0.15s ease, transform 0.15s ease;
    }
    .journal-card:hover {
        border-color: var(--text-accent);
        transform: translateY(-1px);
    }
    .journal-card-top {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 0.5rem;
    }
    .journal-card-link {
        font-weight: 600;
        font-size: 0.92rem;
        text-decoration: none;
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
    }
    .journal-card-time {
        font-family: var(--font-monospace);
        font-size: 0.78rem;
        color: var(--text-muted);
        flex-shrink: 0;
    }
    .journal-card-excerpt {
        font-size: 0.88rem;
        line-height: 1.45;
        color: var(--text-normal);
        margin: 0;
    }
    .journal-card-empty {
        color: var(--text-muted);
        font-style: italic;
    }
`;
dv.container.appendChild(style);

if (dayGroups.size === 0) {
    dv.paragraph("_No journal entries found._");
} else {
    const wrap = dv.container.createDiv({ cls: "journal-view-wrap" });

    for (const [, group] of dayGroups) {
        const section = wrap.createDiv({ cls: "journal-day-section" });

        const header = section.createDiv({ cls: "journal-day-header" });
        header.createSpan({ cls: "journal-day-title", text: group.dayLabel });
        const countText = group.items.length === 1 ? "1 entry" : `${group.items.length} entries`;
        header.createSpan({ cls: "journal-day-count", text: countText });

        const grid = section.createDiv({ cls: "journal-card-grid" });

        for (const item of group.items) {
            const card = grid.createDiv({ cls: "journal-card" });

            const top = card.createDiv({ cls: "journal-card-top" });
            const link = top.createEl("a", {
                cls: "internal-link journal-card-link",
                text: item.page.file.name,
                attr: {
                    "data-href": item.page.file.path,
                    href: item.page.file.path,
                    rel: "noopener"
                }
            });
            top.createSpan({ cls: "journal-card-time", text: item.timeLabel });

            if (item.excerpt) {
                const p = card.createEl("p", { cls: "journal-card-excerpt" });
                p.innerHTML = escapeHtml(item.excerpt);
            } else {
                card.createEl("p", {
                    cls: "journal-card-excerpt journal-card-empty",
                    text: "No content yet"
                });
            }
        }
    }
}
```
