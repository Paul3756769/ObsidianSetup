/**
 * Unified DataviewJS view renderer for journal entries, notes, and combined fleeting notes.
 */
(function (root, factory) {
    if (typeof module !== "undefined" && module.exports) {
        module.exports = factory();
    } else {
        root.renderFleetingView = factory();
    }
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
    "use strict";

    const SCRIPTS_DIR = "_config/obsidian/dataview/scripts";
    const COMMON_PATH = `${SCRIPTS_DIR}/view_common.js`;
    const UTILS_PATH = `${SCRIPTS_DIR}/fleeting_utils.js`;
    const CONFIG_PATH = `${SCRIPTS_DIR}/fleeting_config.json`;
    const CSS_PATH = `${SCRIPTS_DIR}/fleeting_view.css`;

    const DEFAULT_CONFIG = {
        types: ["entry"],
        layout: "timeline",
        showTagBar: false,
        showFlagToggles: "sensible_only",
        displayModeByType: { entry: "excerpt", note: "title" },
        showTypeBadge: false,
        maxChars: 200,
        defaultHideSensible: true,
        defaultOnlyActive: false,
        defaultOnlyPriority: false,
        itemLabels: ["entry", "entries"],
        emptyMessage: "_No items found._",
        emptyFilteredMessage: "No matching items found."
    };

    async function loadCommon(dv) {
        const code = await dv.app.vault.adapter.read(COMMON_PATH);
        const mod = { exports: {} };
        new Function("module", "exports", code)(mod, mod.exports);
        return mod.exports;
    }

    function mergeConfig(externalConfig, userConfig) {
        const merged = Object.assign({}, DEFAULT_CONFIG, externalConfig || {}, userConfig || {});
        merged.displayModeByType = Object.assign(
            {},
            DEFAULT_CONFIG.displayModeByType,
            (externalConfig && externalConfig.displayModeByType) || {},
            (userConfig && userConfig.displayModeByType) || {}
        );
        return merged;
    }

    async function loadFleetingItems(dv, utils, config) {
        const allowedTypes = new Set(config.types);
        const pages = dv.pages()
            .where(p => allowedTypes.has(p.type) && utils.isInNotesFolder(p))
            .array();

        const rawItems = await Promise.all(
            pages.map(async page => {
                const parsed = utils.parseFilenameTime(page.file.name);
                if (!parsed) return null;

                const itemType = String(page.type);
                const displayMode = config.displayModeByType[itemType] || "excerpt";
                let excerpt = "";
                if (displayMode === "excerpt") {
                    const raw = await dv.io.load(page.file.path);
                    excerpt = utils.extractFirstParagraph(raw, config.maxChars);
                }

                const titleInfo = displayMode === "title"
                    ? utils.resolveNoteTitle(page)
                    : { label: page.file.name, isFallback: false };

                return {
                    page,
                    itemType,
                    displayMode,
                    titleInfo,
                    excerpt,
                    coreTags: config.showTagBar ? utils.getCoreTags(page) : new Map(),
                    isActive: utils.isTruthyFlag(page.active),
                    isPriority: utils.isTruthyFlag(page.priority),
                    isSensible: utils.isTruthyFlag(page.sensible),
                    ...parsed
                };
            })
        );

        const items = rawItems.filter(Boolean);
        utils.sortFleetingItems(items);
        return items;
    }

    function buildControls(root, common, utils, items, config, state, onFilterChange) {
        const pillButtons = new Map();
        const flagToggles = [];

        function registerFlagToggle(parent, label, stateKey) {
            const pill = common.createPillButton(parent, label, 0, state[stateKey], () => {
                state[stateKey] = !state[stateKey];
                onFilterChange();
            });
            flagToggles.push({ ...pill, stateKey });
        }

        if (config.showTagBar || config.showFlagToggles === "all") {
            const controlsBar = root.createDiv({ cls: "fv-controls-bar" });
            const tagBar = controlsBar.createDiv({ cls: "fv-tag-bar" });
            const togglesBar = controlsBar.createDiv({ cls: "fv-toggles" });

            if (config.showTagBar) {
                const sortedTags = utils.collectTagStats(items);
                const addTagPill = (key, label, count) => {
                    const pill = common.createPillButton(tagBar, label, count, false, () => {
                        state.selectedTagKey = key === null || state.selectedTagKey === key ? null : key;
                        onFilterChange();
                    });
                    pillButtons.set(key, pill);
                };

                addTagPill(null, "All", items.length);
                for (const tag of sortedTags) {
                    addTagPill(tag.key, tag.label, tag.count);
                }

                if (sortedTags.length === 0) {
                    root.createEl("div", {
                        cls: "fv-notice",
                        text: "No tags found yet. Add frontmatter tags or inline #tags to filter by tag."
                    });
                }
            }

            if (config.showFlagToggles === "all") {
                registerFlagToggle(togglesBar, "Only Active", "onlyActive");
                registerFlagToggle(togglesBar, "Only Priority", "onlyPriority");
            }
            registerFlagToggle(togglesBar, "Hide Sensible", "hideSensible");
        } else {
            const controls = root.createDiv({ cls: "fv-controls-simple" });
            registerFlagToggle(controls, "Hide Sensible", "hideSensible");
        }

        return function updateControls() {
            const flagFiltered = utils.filterFleetingItems(items, {
                hideSensible: state.hideSensible,
                onlyActive: state.onlyActive,
                onlyPriority: state.onlyPriority,
                selectedTagKey: null
            });

            for (const [key, { btn, countEl }] of pillButtons.entries()) {
                const count = key === null
                    ? flagFiltered.length
                    : flagFiltered.filter(e => e.coreTags.has(key)).length;
                countEl.textContent = String(count);
                btn.classList.toggle("is-active", key === state.selectedTagKey);
                btn.classList.toggle("is-dimmed", count === 0 && key !== state.selectedTagKey);
            }

            const tagFiltered = state.selectedTagKey === null
                ? items
                : items.filter(e => e.coreTags.has(state.selectedTagKey));

            for (const toggle of flagToggles) {
                toggle.btn.classList.toggle("is-active", state[toggle.stateKey]);
                const matchingCount = tagFiltered.filter(item => {
                    if (toggle.stateKey !== "hideSensible" && state.hideSensible && item.isSensible) return false;
                    if (toggle.stateKey !== "onlyActive" && state.onlyActive && !item.isActive) return false;
                    if (toggle.stateKey !== "onlyPriority" && state.onlyPriority && !item.isPriority) return false;
                    if (toggle.stateKey === "onlyActive") return item.isActive;
                    if (toggle.stateKey === "onlyPriority") return item.isPriority;
                    return item.isSensible;
                }).length;
                toggle.countEl.textContent = String(matchingCount);
            }
        };
    }

    function renderItemBody(parent, utils, item) {
        if (item.displayMode !== "excerpt") return;
        if (item.excerpt) {
            const p = parent.createEl("p", { cls: "fv-excerpt" });
            p.innerHTML = utils.escapeHtml(item.excerpt);
        } else {
            parent.createEl("p", {
                cls: "fv-excerpt fv-empty",
                text: "No content yet"
            });
        }
    }

    function renderItemChips(parent, item, showTagBar, onTagSelect) {
        if (!showTagBar || item.coreTags.size === 0) return;
        const chips = parent.createDiv({ cls: "fv-chips" });
        for (const [tagKey, tagLabel] of item.coreTags.entries()) {
            const chip = chips.createSpan({ cls: "fv-chip", text: tagLabel });
            chip.addEventListener("click", () => onTagSelect(tagKey));
        }
    }

    function renderGridItems(section, common, utils, items) {
        const grid = section.createDiv({ cls: "fv-card-grid" });
        for (const item of items) {
            const card = grid.createDiv({ cls: "fv-card" });
            const top = card.createDiv({ cls: "fv-card-top" });
            const linkCls = item.titleInfo.isFallback ? "fv-card-link is-untitled" : "fv-card-link";
            common.createInternalLink(top, linkCls, item.titleInfo.label, item.page.file.path);
            top.createSpan({ cls: "fv-time", text: item.timeLabel });
            renderItemBody(card, utils, item);
        }
    }

    function renderTimelineItems(section, common, utils, items, config, onTagSelect) {
        const list = section.createDiv({ cls: "fv-timeline-list" });
        for (const item of items) {
            const hasBody = item.displayMode === "excerpt";
            const row = list.createDiv({
                cls: hasBody ? "fv-timeline-item fv-timeline-item--with-body" : "fv-timeline-item"
            });

            const meta = row.createDiv({ cls: "fv-timeline-meta" });
            meta.createSpan({ cls: "fv-time", text: item.timeLabel });

            if (config.showTypeBadge && item.itemType === "note") {
                meta.createSpan({ cls: "fv-type-badge", text: "Note" });
            }

            const linkCls = item.titleInfo.isFallback ? "fv-link is-untitled" : "fv-link";
            common.createInternalLink(meta, linkCls, item.titleInfo.label, item.page.file.path);

            renderItemChips(meta, item, config.showTagBar, onTagSelect);
            renderItemBody(row, utils, item);
        }
    }

    async function renderFleetingView(dv, userConfig) {
        const common = await loadCommon(dv);
        const { utils, externalConfig } = await common.loadViewDeps(dv, {
            utilsPath: UTILS_PATH,
            configPath: CONFIG_PATH,
            cssPath: CSS_PATH
        });

        const config = mergeConfig(externalConfig, userConfig);
        const items = await loadFleetingItems(dv, utils, config);

        if (items.length === 0) {
            dv.paragraph(config.emptyMessage);
            return;
        }

        const isGrid = config.layout === "grid";
        const state = {
            selectedTagKey: null,
            onlyActive: Boolean(config.defaultOnlyActive),
            onlyPriority: Boolean(config.defaultOnlyPriority),
            hideSensible: config.defaultHideSensible !== undefined ? Boolean(config.defaultHideSensible) : true
        };

        const root = dv.container.createDiv({
            cls: isGrid ? "fv-root fv-root--grid" : "fv-root fv-root--timeline"
        });

        let updateControls = () => {};
        let resultsEl = null;

        function refresh() {
            updateControls();
            renderResults();
        }

        updateControls = buildControls(root, common, utils, items, config, state, refresh);
        resultsEl = root.createDiv({ cls: "fv-results" });

        function renderResults() {
            resultsEl.empty();

            const filtered = utils.filterFleetingItems(items, state);
            if (filtered.length === 0) {
                resultsEl.createEl("p", { cls: "fv-notice", text: config.emptyFilteredMessage });
                return;
            }

            const dayGroups = utils.groupItemsByDay(filtered);
            const [singularNoun, pluralNoun] = config.itemLabels;

            for (const [, group] of dayGroups) {
                const section = resultsEl.createDiv({ cls: "fv-day-section" });
                const header = section.createDiv({ cls: "fv-day-header" });
                header.createSpan({ cls: "fv-day-title", text: group.dayLabel });
                const countText = group.items.length === 1
                    ? `1 ${singularNoun}`
                    : `${group.items.length} ${pluralNoun}`;
                header.createSpan({ cls: "fv-day-count", text: countText });

                if (isGrid) {
                    renderGridItems(section, common, utils, group.items);
                } else {
                    renderTimelineItems(section, common, utils, group.items, config, tagKey => {
                        state.selectedTagKey = state.selectedTagKey === tagKey ? null : tagKey;
                        refresh();
                    });
                }
            }
        }

        refresh();
    }

    return renderFleetingView;
});
