# Journal View (By Tag)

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

// Extract unique first-level core tags (e.g., "#work/meeting" -> "#work")
function getCoreTags(page) {
    const seen = new Map(); // lowercased key -> display label
    const rawTags = page.file.tags ? Array.from(page.file.tags) : [];
    for (const rawTag of rawTags) {
        if (typeof rawTag !== "string") continue;
        const firstLevel = rawTag.split("/")[0].trim();
        if (!firstLevel) continue;
        const key = firstLevel.toLowerCase();
        if (!seen.has(key)) {
            seen.set(key, firstLevel);
        }
    }
    return seen;
}

function isTruthyFlag(val) {
    return val === true || String(val).toLowerCase() === "true";
}

function escapeHtml(str) {
    return str
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
}

// Query notes of type "entry" inside the notes folder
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
    const coreTags = getCoreTags(page);
    const isActive = isTruthyFlag(page.active);
    const isPriority = isTruthyFlag(page.priority);
    entries.push({ page, ...parsed, excerpt, coreTags, isActive, isPriority });
}

// Sort newest to oldest by timestamp, then collision suffix descending
entries.sort((a, b) => {
    if (b.timeKey !== a.timeKey) return b.timeKey - a.timeKey;
    return b.suffix - a.suffix;
});

// Count entries per first-level core tag, sorted by most frequent first
const tagStats = new Map();
for (const entry of entries) {
    for (const [key, label] of entry.coreTags.entries()) {
        if (!tagStats.has(key)) {
            tagStats.set(key, { key, label, count: 0 });
        }
        tagStats.get(key).count += 1;
    }
}

const sortedTags = Array.from(tagStats.values()).sort((a, b) => {
    if (b.count !== a.count) return b.count - a.count;
    return a.label.localeCompare(b.label);
});

// Scoped styles
const style = document.createElement("style");
style.textContent = `
    .jv-tag-root {
        display: flex;
        flex-direction: column;
        gap: 1.4rem;
        margin-top: 0.75rem;
        max-width: 72ch;
    }
    .jv-tag-controls {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        justify-content: space-between;
        gap: 0.75rem;
        padding-bottom: 0.9rem;
        border-bottom: 1px solid var(--background-modifier-border);
    }
    .jv-tag-bar {
        display: flex;
        flex-wrap: wrap;
        gap: 0.45rem;
    }
    .jv-tag-toggles {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 0.45rem;
        padding-left: 0.75rem;
        border-left: 1px solid var(--background-modifier-border);
    }
    .jv-tag-pill {
        display: inline-flex;
        align-items: center;
        gap: 0.4rem;
        padding: 0.28rem 0.7rem;
        border-radius: 999px;
        border: 1px solid var(--background-modifier-border);
        background: var(--background-secondary);
        color: var(--text-normal);
        font-size: 0.84rem;
        cursor: pointer;
        user-select: none;
        transition: background-color 0.15s ease, border-color 0.15s ease, color 0.15s ease, opacity 0.15s ease;
    }
    .jv-tag-pill.is-dimmed {
        opacity: 0.5;
    }
    .jv-tag-pill:hover {
        border-color: var(--text-accent);
    }
    .jv-tag-pill.is-active {
        background: var(--interactive-accent);
        border-color: var(--interactive-accent);
        color: var(--text-on-accent);
    }
    .jv-tag-pill-count {
        font-family: var(--font-monospace);
        font-size: 0.75rem;
        opacity: 0.8;
    }
    .jv-tag-notice {
        font-size: 0.86rem;
        color: var(--text-muted);
        font-style: italic;
    }
    .jv-tag-results {
        display: flex;
        flex-direction: column;
        gap: 1.8rem;
    }
    .jv-tag-day-header {
        display: flex;
        align-items: baseline;
        justify-content: space-between;
        padding-bottom: 0.45rem;
        margin-bottom: 0.85rem;
        border-bottom: 1px solid var(--background-modifier-border);
    }
    .jv-tag-day-title {
        font-size: 1.06rem;
        font-weight: 650;
        color: var(--text-normal);
    }
    .jv-tag-day-count {
        font-size: 0.8rem;
        color: var(--text-muted);
    }
    .jv-tag-list {
        display: flex;
        flex-direction: column;
        border-left: 2px solid var(--background-modifier-border);
        margin-left: 0.35rem;
        padding-left: 1.15rem;
        gap: 1rem;
    }
    .jv-tag-item {
        position: relative;
        padding-bottom: 0.9rem;
        border-bottom: 1px dashed var(--background-modifier-border);
    }
    .jv-tag-item:last-child {
        padding-bottom: 0;
        border-bottom: none;
    }
    .jv-tag-item::before {
        content: "";
        position: absolute;
        left: -1.42rem;
        top: 0.42rem;
        width: 7px;
        height: 7px;
        border-radius: 50%;
        background: var(--text-accent);
    }
    .jv-tag-meta {
        display: flex;
        flex-wrap: wrap;
        align-items: baseline;
        gap: 0.6rem;
        margin-bottom: 0.25rem;
    }
    .jv-tag-time {
        font-family: var(--font-monospace);
        font-size: 0.8rem;
        color: var(--text-muted);
        flex-shrink: 0;
    }
    .jv-tag-link {
        font-weight: 600;
        font-size: 0.94rem;
        text-decoration: none;
    }
    .jv-tag-chips {
        display: inline-flex;
        flex-wrap: wrap;
        gap: 0.3rem;
        margin-left: auto;
    }
    .jv-tag-chip {
        font-size: 0.74rem;
        color: var(--text-muted);
        background: var(--background-secondary);
        border: 1px solid var(--background-modifier-border);
        border-radius: 999px;
        padding: 0.05rem 0.45rem;
        cursor: pointer;
    }
    .jv-tag-chip:hover {
        color: var(--text-accent);
        border-color: var(--text-accent);
    }
    .jv-tag-excerpt {
        font-size: 0.93rem;
        line-height: 1.55;
        color: var(--text-normal);
        margin: 0;
    }
    .jv-tag-empty {
        color: var(--text-muted);
        font-style: italic;
    }
`;
dv.container.appendChild(style);

if (entries.length === 0) {
    dv.paragraph("_No journal entries found._");
} else {
    let selectedTagKey = null; // null = show all
    let onlyActive = false;
    let onlyPriority = false;

    const root = dv.container.createDiv({ cls: "jv-tag-root" });
    const controlsBar = root.createDiv({ cls: "jv-tag-controls" });
    const tagBar = controlsBar.createDiv({ cls: "jv-tag-bar" });
    const togglesBar = controlsBar.createDiv({ cls: "jv-tag-toggles" });
    const resultsEl = root.createDiv({ cls: "jv-tag-results" });

    const pillButtons = new Map();

    function getFlagFilteredEntries() {
        return entries.filter(e => {
            if (onlyActive && !e.isActive) return false;
            if (onlyPriority && !e.isPriority) return false;
            return true;
        });
    }

    function createPill(key, label, count) {
        const btn = tagBar.createEl("button", {
            cls: "jv-tag-pill",
            attr: { type: "button" }
        });
        btn.createSpan({ text: label });
        const countEl = btn.createSpan({ cls: "jv-tag-pill-count", text: String(count) });
        btn.addEventListener("click", () => {
            if (key === null) {
                selectedTagKey = null;
            } else {
                selectedTagKey = selectedTagKey === key ? null : key;
            }
            updateControls();
            renderResults();
        });
        pillButtons.set(key, { btn, countEl });
    }

    function createToggle(label, getState, setState) {
        const btn = togglesBar.createEl("button", {
            cls: "jv-tag-pill",
            attr: { type: "button" }
        });
        btn.createSpan({ text: label });
        const countEl = btn.createSpan({ cls: "jv-tag-pill-count", text: "" });
        btn.addEventListener("click", () => {
            setState(!getState());
            updateControls();
            renderResults();
        });
        return { btn, countEl, getState };
    }

    const activeToggle = createToggle(
        "Only Active",
        () => onlyActive,
        val => { onlyActive = val; }
    );
    const priorityToggle = createToggle(
        "Only Priority",
        () => onlyPriority,
        val => { onlyPriority = val; }
    );

    function updateControls() {
        const flagFiltered = getFlagFilteredEntries();

        for (const [key, { btn, countEl }] of pillButtons.entries()) {
            const count = key === null
                ? flagFiltered.length
                : flagFiltered.filter(e => e.coreTags.has(key)).length;
            countEl.textContent = String(count);
            btn.classList.toggle("is-active", key === selectedTagKey);
            btn.classList.toggle("is-dimmed", count === 0 && key !== selectedTagKey);
        }

        const tagFiltered = selectedTagKey === null
            ? entries
            : entries.filter(e => e.coreTags.has(selectedTagKey));

        activeToggle.btn.classList.toggle("is-active", onlyActive);
        activeToggle.countEl.textContent = String(
            tagFiltered.filter(e => e.isActive && (!onlyPriority || e.isPriority)).length
        );

        priorityToggle.btn.classList.toggle("is-active", onlyPriority);
        priorityToggle.countEl.textContent = String(
            tagFiltered.filter(e => e.isPriority && (!onlyActive || e.isActive)).length
        );
    }

    function renderResults() {
        resultsEl.empty();

        const filtered = getFlagFilteredEntries().filter(e =>
            selectedTagKey === null || e.coreTags.has(selectedTagKey)
        );

        if (filtered.length === 0) {
            resultsEl.createEl("p", {
                cls: "jv-tag-notice",
                text: "No matching journal entries found."
            });
            return;
        }

        const dayGroups = new Map();
        for (const entry of filtered) {
            if (!dayGroups.has(entry.dayKey)) {
                dayGroups.set(entry.dayKey, { dayLabel: entry.dayLabel, items: [] });
            }
            dayGroups.get(entry.dayKey).items.push(entry);
        }

        for (const [, group] of dayGroups) {
            const section = resultsEl.createDiv({ cls: "jv-tag-day" });

            const header = section.createDiv({ cls: "jv-tag-day-header" });
            header.createSpan({ cls: "jv-tag-day-title", text: group.dayLabel });
            const countText = group.items.length === 1 ? "1 entry" : `${group.items.length} entries`;
            header.createSpan({ cls: "jv-tag-day-count", text: countText });

            const list = section.createDiv({ cls: "jv-tag-list" });

            for (const item of group.items) {
                const row = list.createDiv({ cls: "jv-tag-item" });

                const meta = row.createDiv({ cls: "jv-tag-meta" });
                meta.createSpan({ cls: "jv-tag-time", text: item.timeLabel });
                meta.createEl("a", {
                    cls: "internal-link jv-tag-link",
                    text: item.page.file.name,
                    attr: {
                        "data-href": item.page.file.path,
                        href: item.page.file.path,
                        rel: "noopener"
                    }
                });

                if (item.coreTags.size > 0) {
                    const chips = meta.createDiv({ cls: "jv-tag-chips" });
                    for (const [tagKey, tagLabel] of item.coreTags.entries()) {
                        const chip = chips.createSpan({ cls: "jv-tag-chip", text: tagLabel });
                        chip.addEventListener("click", () => {
                            selectedTagKey = selectedTagKey === tagKey ? null : tagKey;
                            updateControls();
                            renderResults();
                        });
                    }
                }

                if (item.excerpt) {
                    const p = row.createEl("p", { cls: "jv-tag-excerpt" });
                    p.innerHTML = escapeHtml(item.excerpt);
                } else {
                    row.createEl("p", {
                        cls: "jv-tag-excerpt jv-tag-empty",
                        text: "No content yet"
                    });
                }
            }
        }
    }

    createPill(null, "All", entries.length);
    for (const tag of sortedTags) {
        createPill(tag.key, tag.label, tag.count);
    }

    if (sortedTags.length === 0) {
        root.createEl("div", {
            cls: "jv-tag-notice",
            text: "No tags found in journal entries yet. Add frontmatter tags or inline #tags to filter by tag."
        });
    }

    updateControls();
    renderResults();
}
```
