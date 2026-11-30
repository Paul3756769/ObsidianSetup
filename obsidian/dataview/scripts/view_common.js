/**
 * Shared DataviewJS DOM and module-loading helpers across vault views.
 */
(function (root, factory) {
    if (typeof module !== "undefined" && module.exports) {
        module.exports = factory();
    } else {
        root.ViewCommon = factory();
    }
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
    "use strict";

    async function loadModule(dv, path) {
        const code = await dv.app.vault.adapter.read(path);
        const mod = { exports: {} };
        new Function("module", "exports", code)(mod, mod.exports);
        return mod.exports;
    }

    async function readTextSafe(dv, path, fallback) {
        try {
            return await dv.app.vault.adapter.read(path);
        } catch (_) {
            return fallback;
        }
    }

    async function loadViewDeps(dv, paths) {
        const [utils, rawConfig, cssText] = await Promise.all([
            loadModule(dv, paths.utilsPath),
            readTextSafe(dv, paths.configPath, "{}"),
            readTextSafe(dv, paths.cssPath, "")
        ]);

        let externalConfig = {};
        try {
            externalConfig = JSON.parse(rawConfig);
        } catch (_) {
            externalConfig = {};
        }

        if (cssText) {
            const style = document.createElement("style");
            style.textContent = cssText;
            dv.container.appendChild(style);
        }

        return { utils, externalConfig };
    }

    function createInternalLink(parent, cls, text, filePath) {
        return parent.createEl("a", {
            cls: `internal-link ${cls}`,
            text,
            attr: {
                "data-href": filePath,
                href: filePath,
                rel: "noopener"
            }
        });
    }

    function createPillButton(parent, label, initialCount, isActive, onClick) {
        const btn = parent.createEl("button", {
            cls: isActive ? "fv-pill is-active" : "fv-pill",
            attr: { type: "button" }
        });
        btn.createSpan({ text: label });
        const countEl = btn.createSpan({ cls: "fv-pill-count", text: String(initialCount) });
        btn.addEventListener("click", onClick);
        return { btn, countEl };
    }

    function renderExcerpt(parent, utils, excerpt, emptyText) {
        if (excerpt) {
            const p = parent.createEl("p", { cls: "fv-excerpt" });
            p.innerHTML = utils.escapeHtml(excerpt);
        } else {
            parent.createEl("p", {
                cls: "fv-excerpt fv-empty",
                text: emptyText || "No content yet"
            });
        }
    }

    return {
        loadModule,
        readTextSafe,
        loadViewDeps,
        createInternalLink,
        createPillButton,
        renderExcerpt
    };
});
