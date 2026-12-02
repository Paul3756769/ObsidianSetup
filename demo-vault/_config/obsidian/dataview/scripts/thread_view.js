/**
 * DataviewJS view renderer for custom-named thread notes (type: thread).
 * Displays active/priority filters, status badges, and linked fleeting notes.
 */
(function (root, factory) {
    if (typeof module !== "undefined" && module.exports) {
        module.exports = factory();
    } else {
        root.renderThreadView = factory();
    }
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
    "use strict";

    const SCRIPTS_DIR = "_config/obsidian/dataview/scripts";
    const COMMON_PATH = `${SCRIPTS_DIR}/view_common.js`;
    const UTILS_PATH = `${SCRIPTS_DIR}/fleeting_utils.js`;
    const CONFIG_PATH = `${SCRIPTS_DIR}/fleeting_config.json`;
    const CSS_PATH = `${SCRIPTS_DIR}/fleeting_view.css`;

    const DEFAULT_CONFIG = {
        maxChars: 200,
        maxLinksPerThread: 10,
        defaultOnlyActive: false,
        defaultOnlyPriority: false,
        emptyMessage: "_No thread notes found._",
        emptyFilteredMessage: "No matching threads found."
    };

    async function loadCommon(dv) {
        const code = await dv.app.vault.adapter.read(COMMON_PATH);
        const mod = { exports: {} };
        new Function("module", "exports", code)(mod, mod.exports);
        return mod.exports;
    }

    function collectThreadLinks(dv, utils, page) {
        const seen = new Set();
        const links = [];

        function addLinks(rawLinks, isBacklink) {
            if (!rawLinks) return;
            for (const link of Array.from(rawLinks)) {
                if (!link || !link.path || link.path === page.file.path) continue;
                if (seen.has(link.path)) continue;

                const linkedPage = dv.page(link.path);
                if (linkedPage && !utils.isInNotesFolder(linkedPage)) continue;

                seen.add(link.path);
                links.push({
                    path: link.path,
                    label: utils.resolveLinkedNoteLabel(linkedPage, link.path),
                    isBacklink
                });
            }
        }

        addLinks(page.file.outlinks, false);
        addLinks(page.file.inlinks, true);
        return links;
    }

    async function loadThreadItems(dv, utils, config) {
        const pages = dv.pages()
            .where(p => p.type === "thread" && utils.isInNotesFolder(p))
            .array();

        const items = await Promise.all(
            pages.map(async page => {
                const raw = await dv.io.load(page.file.path);
                const mtime = page.file.mtime
                    ? (typeof page.file.mtime.toMillis === "function"
                        ? page.file.mtime.toMillis()
                        : Number(page.file.mtime))
                    : 0;

                return {
                    page,
                    name: String(page.file.name),
                    isActive: utils.isTruthyFlag(page.active),
                    isPriority: utils.isTruthyFlag(page.priority),
                    mtime: Number.isFinite(mtime) ? mtime : 0,
                    excerpt: utils.extractFirstParagraph(raw, config.maxChars),
                    linkedNotes: collectThreadLinks(dv, utils, page)
                };
            })
        );

        utils.sortThreadItems(items);
        return items;
    }

    function renderThreadCard(grid, common, utils, item, maxLinks) {
        const card = grid.createDiv({ cls: "fv-card" });
        const top = card.createDiv({ cls: "fv-card-top" });
        common.createInternalLink(top, "fv-card-link", item.name, item.page.file.path);

        const badges = top.createDiv({ cls: "fv-badges" });
        if (item.isPriority) {
            badges.createSpan({ cls: "fv-type-badge fv-badge--priority", text: "Priority" });
        }
        badges.createSpan({
            cls: item.isActive ? "fv-type-badge fv-badge--active" : "fv-type-badge fv-badge--inactive",
            text: item.isActive ? "Active" : "Inactive"
        });

        common.renderExcerpt(card, utils, item.excerpt, "No summary yet");

        const linksRow = card.createDiv({ cls: "fv-thread-links" });
        if (item.linkedNotes.length === 0) {
            linksRow.createSpan({
                cls: "fv-thread-links-label",
                text: "No linked fleeting notes yet"
            });
            return;
        }

        linksRow.createSpan({
            cls: "fv-thread-links-label",
            text: `Linked (${item.linkedNotes.length}):`
        });

        const visible = item.linkedNotes.slice(0, maxLinks);
        for (const link of visible) {
            const cls = link.isBacklink
                ? "fv-thread-link-pill fv-thread-link-pill--backlink"
                : "fv-thread-link-pill";
            const el = common.createInternalLink(linksRow, cls, link.label, link.path);
            if (link.isBacklink) {
                el.setAttribute("title", "Backlink referencing this thread");
            }
        }

        const remaining = item.linkedNotes.length - visible.length;
        if (remaining > 0) {
            linksRow.createSpan({
                cls: "fv-thread-more",
                text: `+${remaining} more`
            });
        }
    }

    async function renderThreadView(dv, userConfig) {
        const common = await loadCommon(dv);
        const { utils, externalConfig } = await common.loadViewDeps(dv, {
            utilsPath: UTILS_PATH,
            configPath: CONFIG_PATH,
            cssPath: CSS_PATH
        });

        const config = Object.assign({}, DEFAULT_CONFIG, externalConfig || {}, userConfig || {});
        const items = await loadThreadItems(dv, utils, config);

        if (items.length === 0) {
            dv.paragraph(config.emptyMessage);
            return;
        }

        const state = {
            onlyActive: Boolean(config.defaultOnlyActive),
            onlyPriority: Boolean(config.defaultOnlyPriority)
        };

        const root = dv.container.createDiv({ cls: "fv-root fv-root--grid" });
        const controlsBar = root.createDiv({ cls: "fv-controls-bar" });
        const summaryEl = controlsBar.createSpan({ cls: "fv-day-count" });
        const togglesBar = controlsBar.createDiv({ cls: "fv-toggles" });

        const toggles = [
            {
                key: "onlyActive",
                ...common.createPillButton(togglesBar, "Only Active", 0, state.onlyActive, () => {
                    state.onlyActive = !state.onlyActive;
                    refresh();
                })
            },
            {
                key: "onlyPriority",
                ...common.createPillButton(togglesBar, "Only Priority", 0, state.onlyPriority, () => {
                    state.onlyPriority = !state.onlyPriority;
                    refresh();
                })
            }
        ];

        const resultsEl = root.createDiv({ cls: "fv-results" });

        function refresh() {
            const filtered = utils.filterThreadItems(items, state);
            summaryEl.textContent = `${filtered.length} of ${items.length} ${items.length === 1 ? "thread" : "threads"}`;

            for (const toggle of toggles) {
                toggle.btn.classList.toggle("is-active", state[toggle.key]);
                const count = items.filter(item => {
                    if (toggle.key !== "onlyActive" && state.onlyActive && !item.isActive) return false;
                    if (toggle.key !== "onlyPriority" && state.onlyPriority && !item.isPriority) return false;
                    return toggle.key === "onlyActive" ? item.isActive : item.isPriority;
                }).length;
                toggle.countEl.textContent = String(count);
            }

            resultsEl.empty();
            if (filtered.length === 0) {
                resultsEl.createEl("p", { cls: "fv-notice", text: config.emptyFilteredMessage });
                return;
            }

            const grid = resultsEl.createDiv({ cls: "fv-thread-grid" });
            for (const item of filtered) {
                renderThreadCard(grid, common, utils, item, config.maxLinksPerThread);
            }
        }

        refresh();
    }

    return renderThreadView;
});
