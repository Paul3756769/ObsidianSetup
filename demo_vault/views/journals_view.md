# Journal View (By Journal)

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

// Extract unique journal values from the "journals" (or legacy "journal") frontmatter list property
// Supports YAML lists, DataArrays, single strings, or wikilinks
function getJournals(page) {
    const seen = new Map(); // lowercased key -> display label
    const sources = [page.journals, page.journal];

    for (const raw of sources) {
        if (raw === null || raw === undefined) continue;

        const items = Array.isArray(raw)
            ? raw
            : (typeof raw === "object" && !raw.path && typeof raw[Symbol.iterator] === "function")
                ? Array.from(raw)
                : [raw];

        for (const item of items) {
            if (item === null || item === undefined) continue;
            let label = "";
            if (typeof item === "string") {
                label = item.trim();
            } else if (typeof item === "object" && item.path) {
                const baseName = item.path.split("/").pop().replace(/\.md$/i, "");
                label = (item.display || baseName).trim();
            } else {
                label = String(item).trim();
            }
            if (!label) continue;
            const key = label.toLowerCase();
            if (!seen.has(key)) {
                seen.set(key, label);
            }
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
    const journals = getJournals(page);
    const isActive = isTruthyFlag(page.active);
    const isPriority = isTruthyFlag(page.priority);
    entries.push({ page, ...parsed, excerpt, journals, isActive, isPriority });
}

// Sort newest to oldest by timestamp, then collision suffix descending
entries.sort((a, b) => {
    if (b.timeKey !== a.timeKey) return b.timeKey - a.timeKey;
    return b.suffix - a.suffix;
});

// Count entries per journal, sorted by most frequent first
const journalStats = new Map();
for (const entry of entries) {
    for (const [key, label] of entry.journals.entries()) {
        if (!journalStats.has(key)) {
            journalStats.set(key, { key, label, count: 0 });
        }
        journalStats.get(key).count += 1;
    }
}

const sortedJournals = Array.from(journalStats.values()).sort((a, b) => {
    if (b.count !== a.count) return b.count - a.count;
    return a.label.localeCompare(b.label);
});

// Scoped styles
const style = document.createElement("style");
style.textContent = `
    .jv-jrnl-root {
        display: flex;
        flex-direction: column;
        gap: 1.4rem;
        margin-top: 0.75rem;
        max-width: 72ch;
    }
    .jv-jrnl-controls {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        justify-content: space-between;
        gap: 0.75rem;
        padding-bottom: 0.9rem;
        border-bottom: 1px solid var(--background-modifier-border);
    }
    .jv-jrnl-bar {
        display: flex;
        flex-wrap: wrap;
        gap: 0.45rem;
    }
    .jv-jrnl-toggles {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        gap: 0.45rem;
        padding-left: 0.75rem;
        border-left: 1px solid var(--background-modifier-border);
    }
    .jv-jrnl-pill {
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
    .jv-jrnl-pill:hover {
        border-color: var(--text-accent);
    }
    .jv-jrnl-pill.is-active {
        background: var(--interactive-accent);
        border-color: var(--interactive-accent);
        color: var(--text-on-accent);
    }
    .jv-jrnl-pill.is-dimmed {
        opacity: 0.5;
    }
    .jv-jrnl-pill-count {
        font-family: var(--font-monospace);
        font-size: 0.75rem;
        opacity: 0.8;
    }
    .jv-jrnl-notice {
        font-size: 0.86rem;
        color: var(--text-muted);
        font-style: italic;
    }
    .jv-jrnl-results {
        display: flex;
        flex-direction: column;
        gap: 1.8rem;
    }
    .jv-jrnl-day-header {
        display: flex;
        align-items: baseline;
        justify-content: space-between;
        padding-bottom: 0.45rem;
        margin-bottom: 0.85rem;
        border-bottom: 1px solid var(--background-modifier-border);
    }
    .jv-jrnl-day-title {
        font-size: 1.06rem;
        font-weight: 650;
        color: var(--text-normal);
    }
    .jv-jrnl-day-count {
        font-size: 0.8rem;
        color: var(--text-muted);
    }
    .jv-jrnl-list {
        display: flex;
        flex-direction: column;
        border-left: 2px solid var(--background-modifier-border);
        margin-left: 0.35rem;
        padding-left: 1.15rem;
        gap: 1rem;
    }
    .jv-jrnl-item {
        position: relative;
        padding-bottom: 0.9rem;
        border-bottom: 1px dashed var(--background-modifier-border);
    }
    .jv-jrnl-item:last-child {
        padding-bottom: 0;
        border-bottom: none;
    }
    .jv-jrnl-item::before {
        content: "";
        position: absolute;
        left: -1.42rem;
        top: 0.42rem;
        width: 7px;
        height: 7px;
        border-radius: 50%;
        background: var(--text-accent);
    }
    .jv-jrnl-meta {
        display: flex;
        flex-wrap: wrap;
        align-items: baseline;
        gap: 0.6rem;
        margin-bottom: 0.25rem;
    }
    .jv-jrnl-time {
        font-family: var(--font-monospace);
        font-size: 0.8rem;
        color: var(--text-muted);
        flex-shrink: 0;
    }
    .jv-jrnl-link {
        font-weight: 600;
        font-size: 0.94rem;
        text-decoration: none;
    }
    .jv-jrnl-chips {
        display: inline-flex;
        flex-wrap: wrap;
        gap: 0.3rem;
        margin-left: auto;
    }
    .jv-jrnl-chip {
        font-size: 0.74rem;
        color: var(--text-muted);
        background: var(--background-secondary);
        border: 1px solid var(--background-modifier-border);
        border-radius: 999px;
        padding: 0.05rem 0.45rem;
        cursor: pointer;
    }
    .jv-jrnl-chip:hover {
        color: var(--text-accent);
        border-color: var(--text-accent);
    }
    .jv-jrnl-excerpt {
        font-size: 0.93rem;
        line-height: 1.55;
        color: var(--text-normal);
        margin: 0;
    }
    .jv-jrnl-empty {
        color: var(--text-muted);
        font-style: italic;
    }
`;
dv.container.appendChild(style);

if (entries.length === 0) {
    dv.paragraph("_No journal entries found._");
} else {
    let selectedJournalKey = null; // null = show all
    let onlyActive = false;
    let onlyPriority = false;

    const root = dv.container.createDiv({ cls: "jv-jrnl-root" });
    const controlsBar = root.createDiv({ cls: "jv-jrnl-controls" });
    const journalBar = controlsBar.createDiv({ cls: "jv-jrnl-bar" });
    const togglesBar = controlsBar.createDiv({ cls: "jv-jrnl-toggles" });
    const resultsEl = root.createDiv({ cls: "jv-jrnl-results" });

    const pillButtons = new Map();

    function getFlagFilteredEntries() {
        return entries.filter(e => {
            if (onlyActive && !e.isActive) return false;
            if (onlyPriority && !e.isPriority) return false;
            return true;
        });
    }

    function createPill(key, label, count) {
        const btn = journalBar.createEl("button", {
            cls: "jv-jrnl-pill",
            attr: { type: "button" }
        });
        btn.createSpan({ text: label });
        const countEl = btn.createSpan({ cls: "jv-jrnl-pill-count", text: String(count) });
        btn.addEventListener("click", () => {
            if (key === null) {
                selectedJournalKey = null;
            } else {
                selectedJournalKey = selectedJournalKey === key ? null : key;
            }
            updateControls();
            renderResults();
        });
        pillButtons.set(key, { btn, countEl });
    }

    function createToggle(label, getState, setState) {
        const btn = togglesBar.createEl("button", {
            cls: "jv-jrnl-pill",
            attr: { type: "button" }
        });
        btn.createSpan({ text: label });
        const countEl = btn.createSpan({ cls: "jv-jrnl-pill-count", text: "" });
        btn.addEventListener("click", () => {
            setState(!getState());
            updateControls();
            renderResults();
        });
        return { btn, countEl };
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
                : flagFiltered.filter(e => e.journals.has(key)).length;
            countEl.textContent = String(count);
            btn.classList.toggle("is-active", key === selectedJournalKey);
            btn.classList.toggle("is-dimmed", count === 0 && key !== selectedJournalKey);
        }

        const journalFiltered = selectedJournalKey === null
            ? entries
            : entries.filter(e => e.journals.has(selectedJournalKey));

        activeToggle.btn.classList.toggle("is-active", onlyActive);
        activeToggle.countEl.textContent = String(
            journalFiltered.filter(e => e.isActive && (!onlyPriority || e.isPriority)).length
        );

        priorityToggle.btn.classList.toggle("is-active", onlyPriority);
        priorityToggle.countEl.textContent = String(
            journalFiltered.filter(e => e.isPriority && (!onlyActive || e.isActive)).length
        );
    }

    function renderResults() {
        resultsEl.empty();

        const filtered = getFlagFilteredEntries().filter(e =>
            selectedJournalKey === null || e.journals.has(selectedJournalKey)
        );

        if (filtered.length === 0) {
            resultsEl.createEl("p", {
                cls: "jv-jrnl-notice",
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
            const section = resultsEl.createDiv({ cls: "jv-jrnl-day" });

            const header = section.createDiv({ cls: "jv-jrnl-day-header" });
            header.createSpan({ cls: "jv-jrnl-day-title", text: group.dayLabel });
            const countText = group.items.length === 1 ? "1 entry" : `${group.items.length} entries`;
            header.createSpan({ cls: "jv-jrnl-day-count", text: countText });

            const list = section.createDiv({ cls: "jv-jrnl-list" });

            for (const item of group.items) {
                const row = list.createDiv({ cls: "jv-jrnl-item" });

                const meta = row.createDiv({ cls: "jv-jrnl-meta" });
                meta.createSpan({ cls: "jv-jrnl-time", text: item.timeLabel });
                meta.createEl("a", {
                    cls: "internal-link jv-jrnl-link",
                    text: item.page.file.name,
                    attr: {
                        "data-href": item.page.file.path,
                        href: item.page.file.path,
                        rel: "noopener"
                    }
                });

                if (item.journals.size > 0) {
                    const chips = meta.createDiv({ cls: "jv-jrnl-chips" });
                    for (const [jKey, jLabel] of item.journals.entries()) {
                        const chip = chips.createSpan({ cls: "jv-jrnl-chip", text: jLabel });
                        chip.addEventListener("click", () => {
                            selectedJournalKey = selectedJournalKey === jKey ? null : jKey;
                            updateControls();
                            renderResults();
                        });
                    }
                }

                if (item.excerpt) {
                    const p = row.createEl("p", { cls: "jv-jrnl-excerpt" });
                    p.innerHTML = escapeHtml(item.excerpt);
                } else {
                    row.createEl("p", {
                        cls: "jv-jrnl-excerpt jv-jrnl-empty",
                        text: "No content yet"
                    });
                }
            }
        }
    }

    createPill(null, "All", entries.length);
    for (const j of sortedJournals) {
        createPill(j.key, j.label, j.count);
    }

    if (sortedJournals.length === 0) {
        root.createEl("div", {
            cls: "jv-jrnl-notice",
            text: "No journal values found yet. Add items to the `journals` frontmatter list on notes to filter here."
        });
    }

    updateControls();
    renderResults();
}
```
