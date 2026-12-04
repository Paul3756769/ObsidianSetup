/**
 * Shared pure utilities for fleeting notes (journal entries & notes) in DataviewJS views.
 */
(function (root, factory) {
    if (typeof module !== "undefined" && module.exports) {
        module.exports = factory();
    } else {
        root.FleetingUtils = factory();
    }
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
    "use strict";

    const FILENAME_TIME_RE = /^(\d{2})(\d{2})(\d{2})\s+(\d{2})(\d{2})(\d{2})?(?:\s+(\d+))?$/;
    const DAILY_FILENAME_RE = /^(\d{2})(\d{2})(\d{2})$/;

    function parseFilenameTime(fileName) {
        if (typeof fileName !== "string") return null;
        const match = fileName.match(FILENAME_TIME_RE);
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
        const timePart = ss ? `${hh}:${min}:${ss}` : `${hh}:${min}`;
        const timeLabel = timePart + (suffix > 0 ? ` (${suffix})` : "");
        const timeKey = Number(`${year}${mm}${dd}${hh}${min}${ss || "00"}`);

        return { dayKey, dayLabel, timeLabel, timeKey, suffix };
    }

    function extractFirstParagraph(rawContent, maxChars) {
        if (typeof rawContent !== "string") return "";
        const withoutFrontmatter = rawContent.replace(
            /^---\r?\n(?:[\s\S]*?\r?\n)?---(?:\r?\n|$)/,
            ""
        );
        const paragraphs = withoutFrontmatter
            .split(/\r?\n\s*\r?\n/)
            .map(p => p.replace(/\r?\n+/g, " ").trim())
            .filter(Boolean);

        if (paragraphs.length === 0) return "";

        const first = paragraphs[0];
        if (first.length <= maxChars) return first;
        return first.slice(0, maxChars).trimEnd() + "…";
    }

    function getCoreTags(page) {
        const seen = new Map();
        const rawTags = page && page.file && page.file.tags ? Array.from(page.file.tags) : [];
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
        return String(str)
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#39;");
    }

    function isInNotesFolder(page) {
        const folder = page && page.file && typeof page.file.folder === "string"
            ? page.file.folder
            : "";
        return folder === "notes" || folder.endsWith("/notes");
    }

    function resolveNoteTitle(page) {
        const rawTitle = page ? page.title : null;
        if (rawTitle !== null && rawTitle !== undefined) {
            const trimmed = String(rawTitle).trim();
            if (trimmed.length > 0) {
                return { label: trimmed, isFallback: false };
            }
        }
        const fallback = page && page.file && page.file.name ? String(page.file.name) : "";
        return { label: fallback, isFallback: true };
    }

    function sortFleetingItems(items) {
        return items.sort((a, b) => {
            if (b.timeKey !== a.timeKey) return b.timeKey - a.timeKey;
            return b.suffix - a.suffix;
        });
    }

    function groupItemsByDay(items) {
        const dayGroups = new Map();
        for (const item of items) {
            if (!dayGroups.has(item.dayKey)) {
                dayGroups.set(item.dayKey, { dayLabel: item.dayLabel, items: [] });
            }
            dayGroups.get(item.dayKey).items.push(item);
        }
        return dayGroups;
    }

    function collectTagStats(items) {
        const tagStats = new Map();
        for (const item of items) {
            for (const [key, label] of item.coreTags.entries()) {
                if (!tagStats.has(key)) {
                    tagStats.set(key, { key, label, count: 0 });
                }
                tagStats.get(key).count += 1;
            }
        }
        return Array.from(tagStats.values()).sort((a, b) => {
            if (b.count !== a.count) return b.count - a.count;
            return a.label.localeCompare(b.label);
        });
    }

    function filterFleetingItems(items, options) {
        const opts = options || {};
        const hideSensible = opts.hideSensible !== undefined ? opts.hideSensible : true;
        const onlyActive = Boolean(opts.onlyActive);
        const onlyPriority = Boolean(opts.onlyPriority);
        const selectedTagKey = opts.selectedTagKey !== undefined ? opts.selectedTagKey : null;

        return items.filter(item => {
            if (hideSensible && item.isSensible) return false;
            if (onlyActive && !item.isActive) return false;
            if (onlyPriority && !item.isPriority) return false;
            if (selectedTagKey !== null && !item.coreTags.has(selectedTagKey)) return false;
            return true;
        });
    }

    function parseDailyFilename(fileName) {
        if (typeof fileName !== "string") return null;
        const match = fileName.match(DAILY_FILENAME_RE);
        if (!match) return null;

        const [, yy, mm, dd] = match;
        const year = 2000 + parseInt(yy, 10);
        const month = parseInt(mm, 10);
        const day = parseInt(dd, 10);
        const dateObj = new Date(year, month - 1, day);

        if (
            dateObj.getFullYear() !== year ||
            dateObj.getMonth() !== month - 1 ||
            dateObj.getDate() !== day
        ) {
            return null;
        }

        const dateKey = `${year}-${mm}-${dd}`;
        const monthKey = `${year}-${mm}`;
        const weekday = dateObj.toLocaleDateString(undefined, { weekday: "long" });
        const monthName = dateObj.toLocaleDateString(undefined, { month: "long", year: "numeric" });
        const dateLabel = `${dateKey} — ${weekday}`;
        const monthLabel = `${monthKey} — ${monthName}`;
        const sortKey = Number(`${year}${mm}${dd}`);

        return { dateKey, monthKey, monthLabel, dateLabel, shortCode: fileName, sortKey };
    }

    function sortDailyItems(items) {
        return items.sort((a, b) => b.sortKey - a.sortKey);
    }

    function groupDailyItemsByMonth(items) {
        const monthGroups = new Map();
        for (const item of items) {
            if (!monthGroups.has(item.monthKey)) {
                monthGroups.set(item.monthKey, { monthLabel: item.monthLabel, items: [] });
            }
            monthGroups.get(item.monthKey).items.push(item);
        }
        return monthGroups;
    }

    function sortThreadItems(items) {
        return items.sort((a, b) => {
            if (a.isPriority !== b.isPriority) return a.isPriority ? -1 : 1;
            if (a.isActive !== b.isActive) return a.isActive ? -1 : 1;
            if (b.mtime !== a.mtime) return b.mtime - a.mtime;
            return a.name.localeCompare(b.name);
        });
    }

    function filterThreadItems(items, options) {
        const opts = options || {};
        const onlyActive = Boolean(opts.onlyActive);
        const onlyPriority = Boolean(opts.onlyPriority);

        return items.filter(item => {
            if (onlyActive && !item.isActive) return false;
            if (onlyPriority && !item.isPriority) return false;
            return true;
        });
    }

    function resolveLinkedNoteLabel(linkedPage, fallbackPath) {
        if (linkedPage) {
            const rawTitle = linkedPage.title;
            if (rawTitle !== null && rawTitle !== undefined) {
                const trimmed = String(rawTitle).trim();
                if (trimmed.length > 0) return trimmed;
            }
            if (linkedPage.file && linkedPage.file.name) {
                return String(linkedPage.file.name);
            }
        }
        const pathStr = String(fallbackPath || "");
        const base = pathStr.split("/").pop() || pathStr;
        return base.replace(/\.md$/i, "");
    }

    return {
        parseFilenameTime,
        extractFirstParagraph,
        getCoreTags,
        isTruthyFlag,
        escapeHtml,
        isInNotesFolder,
        resolveNoteTitle,
        sortFleetingItems,
        groupItemsByDay,
        collectTagStats,
        filterFleetingItems,
        parseDailyFilename,
        sortDailyItems,
        groupDailyItemsByMonth,
        sortThreadItems,
        filterThreadItems,
        resolveLinkedNoteLabel
    };
});
