/**
 * DataviewJS view renderer for daily scratchpad notes (type: daily, filename YYMMDD).
 */
(function (root, factory) {
    if (typeof module !== "undefined" && module.exports) {
        module.exports = factory();
    } else {
        root.renderDailyView = factory();
    }
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
    "use strict";

    const SCRIPTS_DIR = "_config/obsidian/dataview/scripts";
    const COMMON_PATH = `${SCRIPTS_DIR}/view_common.js`;
    const UTILS_PATH = `${SCRIPTS_DIR}/fleeting_utils.js`;
    const CONFIG_PATH = `${SCRIPTS_DIR}/fleeting_config.json`;
    const CSS_PATH = `${SCRIPTS_DIR}/fleeting_view.css`;

    const DEFAULT_CONFIG = {
        layout: "grid",
        maxChars: 200,
        emptyMessage: "_No daily notes found._"
    };

    async function loadCommon(dv) {
        const code = await dv.app.vault.adapter.read(COMMON_PATH);
        const mod = { exports: {} };
        new Function("module", "exports", code)(mod, mod.exports);
        return mod.exports;
    }

    async function loadDailyItems(dv, utils, config) {
        const pages = dv.pages()
            .where(p => p.type === "daily" && utils.isInNotesFolder(p))
            .array();

        const rawItems = await Promise.all(
            pages.map(async page => {
                const parsed = utils.parseDailyFilename(page.file.name);
                if (!parsed) return null;

                const raw = await dv.io.load(page.file.path);
                const excerpt = utils.extractFirstParagraph(raw, config.maxChars);

                return {
                    page,
                    excerpt,
                    ...parsed
                };
            })
        );

        const items = rawItems.filter(Boolean);
        utils.sortDailyItems(items);
        return items;
    }

    async function renderDailyView(dv, userConfig) {
        const common = await loadCommon(dv);
        const { utils, externalConfig } = await common.loadViewDeps(dv, {
            utilsPath: UTILS_PATH,
            configPath: CONFIG_PATH,
            cssPath: CSS_PATH
        });

        const config = Object.assign({}, DEFAULT_CONFIG, externalConfig || {}, userConfig || {});
        const items = await loadDailyItems(dv, utils, config);

        if (items.length === 0) {
            dv.paragraph(config.emptyMessage);
            return;
        }

        const isGrid = config.layout !== "timeline";
        const root = dv.container.createDiv({
            cls: isGrid ? "fv-root fv-root--grid" : "fv-root fv-root--timeline"
        });

        const summary = root.createDiv({ cls: "fv-summary" });
        summary.createSpan({
            text: items.length === 1 ? "1 daily note" : `${items.length} daily notes`
        });

        const resultsEl = root.createDiv({ cls: "fv-results" });
        const monthGroups = utils.groupDailyItemsByMonth(items);

        for (const [, group] of monthGroups) {
            const section = resultsEl.createDiv({ cls: "fv-day-section" });
            const header = section.createDiv({ cls: "fv-day-header" });
            header.createSpan({ cls: "fv-day-title", text: group.monthLabel });
            header.createSpan({
                cls: "fv-day-count",
                text: group.items.length === 1 ? "1 day" : `${group.items.length} days`
            });

            if (isGrid) {
                const grid = section.createDiv({ cls: "fv-card-grid" });
                for (const item of group.items) {
                    const card = grid.createDiv({ cls: "fv-card" });
                    const top = card.createDiv({ cls: "fv-card-top" });
                    common.createInternalLink(top, "fv-card-link", item.dateLabel, item.page.file.path);
                    top.createSpan({ cls: "fv-time", text: item.shortCode });
                    common.renderExcerpt(card, utils, item.excerpt, "Empty scratchpad");
                }
            } else {
                const list = section.createDiv({ cls: "fv-timeline-list" });
                for (const item of group.items) {
                    const row = list.createDiv({ cls: "fv-timeline-item fv-timeline-item--with-body" });
                    const meta = row.createDiv({ cls: "fv-timeline-meta" });
                    meta.createSpan({ cls: "fv-time", text: item.shortCode });
                    common.createInternalLink(meta, "fv-link", item.dateLabel, item.page.file.path);
                    common.renderExcerpt(row, utils, item.excerpt, "Empty scratchpad");
                }
            }
        }
    }

    return renderDailyView;
});
