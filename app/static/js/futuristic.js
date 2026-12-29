/**
 * Futuristic UI Engine:
 *  - Anti-flash Light / Cyber-Slate Dark theme switcher (persisted in localStorage 'pet-theme')
 *  - Global Ctrl+K / Cmd+K Command Palette with keyboard navigation & smart route resolution
 *  - Safe animated count-up for [data-count-up] elements + subtle entry polish
 */
(function () {
    "use strict";

    const THEME_STORAGE_KEY = "pet-theme";
    const VALID_THEMES = new Set(["light", "dark"]);

    const getStoredTheme = () => {
        try {
            const raw = window.localStorage.getItem(THEME_STORAGE_KEY);
            return VALID_THEMES.has(raw) ? raw : "light";
        } catch {
            return "light";
        }
    };

    const saveTheme = (theme) => {
        try {
            window.localStorage.setItem(THEME_STORAGE_KEY, theme);
        } catch {
            // Ignore storage errors (private browsing / restricted context)
        }
    };

    const updateThemeButtons = (theme) => {
        const isDark = theme === "dark";
        const buttons = document.querySelectorAll("#themeToggleBtn, [data-theme-toggle]");
        buttons.forEach((btn) => {
            btn.setAttribute("aria-pressed", String(isDark));
            btn.setAttribute(
                "aria-label",
                isDark ? "Switch to light mode" : "Switch to dark mode"
            );
            btn.setAttribute(
                "title",
                isDark ? "Switch to Light Mode" : "Switch to Dark Mode"
            );

            let icon = btn.querySelector("i");
            if (!icon) {
                icon = document.createElement("i");
                btn.prepend(icon);
            }
            icon.className = isDark ? "bi bi-sun-fill" : "bi bi-moon-stars-fill";

            const labelEl = btn.querySelector("[data-theme-label]");
            if (labelEl) {
                labelEl.textContent = isDark ? "Light Mode" : "Dark Mode";
            }
        });
    };

    const applyTheme = (theme, { persist = true, emit = true } = {}) => {
        const resolved = VALID_THEMES.has(theme) ? theme : "light";
        document.documentElement.setAttribute("data-theme", resolved);
        if (persist) saveTheme(resolved);
        updateThemeButtons(resolved);

        if (emit) {
            window.dispatchEvent(
                new CustomEvent("pet:theme-change", { detail: { theme: resolved } })
            );
        }
        return resolved;
    };

    // Apply stored theme ASAP to prevent light/dark flash on load
    const initialTheme = getStoredTheme();
    applyTheme(initialTheme, { persist: false, emit: false });

    // Expose lightweight theme API for Chart.js modules and templates
    window.PETTheme = {
        get: () => document.documentElement.getAttribute("data-theme") || "light",
        set: (theme) => applyTheme(theme, { persist: true, emit: true }),
        toggle: () => {
            const current =
                document.documentElement.getAttribute("data-theme") || "light";
            return applyTheme(current === "dark" ? "light" : "dark", {
                persist: true,
                emit: true,
            });
        },
        onChange: (callback) => {
            if (typeof callback !== "function") return () => {};
            const handler = (event) => callback(event.detail.theme);
            window.addEventListener("pet:theme-change", handler);
            return () => window.removeEventListener("pet:theme-change", handler);
        },
    };

    /* ----------------------------------------------------------------------
       Command Palette Registry & Smart URL Resolution
       ---------------------------------------------------------------------- */
    const DEFAULT_COMMANDS = [
        {
            id: "dashboard",
            label: "Dashboard",
            section: "Core",
            icon: "bi-speedometer2",
            url: "/dashboard",
            keywords: "home overview kpi summary",
        },
        {
            id: "add-expense",
            label: "Add Expense",
            section: "Core",
            icon: "bi-plus-circle",
            url: "/expenses/add",
            keywords: "new create log spend transaction",
        },
        {
            id: "receipts",
            label: "Scan Receipt",
            section: "Core",
            icon: "bi-camera",
            url: "/receipts/scan",
            keywords: "ocr image upload scan receipt bill",
        },
        {
            id: "history",
            label: "Expense History",
            section: "Core",
            icon: "bi-clock-history",
            url: "/expenses/history",
            keywords: "list transactions ledger filter search edit delete",
        },
        {
            id: "budgets",
            label: "Smart Budgets",
            section: "Fintech Suite",
            icon: "bi-sliders",
            url: "/budgets",
            keywords: "limits caps alerts category budget",
        },
        {
            id: "income",
            label: "Income & Cashflow",
            section: "Fintech Suite",
            icon: "bi-cash-coin",
            url: "/income",
            keywords: "salary earnings net savings inflow",
        },
        {
            id: "recurring",
            label: "Recurring Bills",
            section: "Fintech Suite",
            icon: "bi-arrow-repeat",
            url: "/recurring",
            keywords: "autopay rent emi monthly schedule bills",
        },
        {
            id: "subscriptions",
            label: "Subscriptions",
            section: "Fintech Suite",
            icon: "bi-credit-card-2-front",
            url: "/subscriptions",
            keywords: "netflix spotify streaming renewal plans monthly yearly",
        },
        {
            id: "lend-borrow",
            label: "Lend & Borrow",
            section: "Fintech Suite",
            icon: "bi-arrow-left-right",
            url: "/lend-borrow",
            keywords: "loan debt owe owes lent borrowed friend pay back",
        },
        {
            id: "bank-messages",
            label: "Bank Messages",
            section: "Fintech Suite",
            icon: "bi-chat-left-text",
            url: "/bank-messages",
            keywords: "upi sms phonepe gpay paytm bank automatic debited credited",
        },
        {
            id: "goals",
            label: "Savings Goals",
            section: "Fintech Suite",
            icon: "bi-piggy-bank",
            url: "/goals",
            keywords: "targets emergency fund milestones save",
        },
        {
            id: "shared",
            label: "Shared Expenses",
            section: "Fintech Suite",
            icon: "bi-people",
            url: "/shared",
            keywords: "split group settle balance friends trip bills",
        },
        {
            id: "insights",
            label: "AI Insights",
            section: "Intelligence",
            icon: "bi-stars",
            url: "/insights",
            keywords: "forecast anomaly score health smart recommendations radar",
        },
        {
            id: "assistant",
            label: "Finance Assistant",
            section: "Intelligence",
            icon: "bi-chat-dots",
            url: "/assistant",
            keywords: "chat ask bot questions nlp spending help",
        },
        {
            id: "analytics",
            label: "Analytics",
            section: "Intelligence",
            icon: "bi-bar-chart-line",
            url: "/analytics",
            keywords: "charts graphs spending breakdown comparison",
        },
        {
            id: "export-csv",
            label: "Export CSV",
            section: "Data & Reports",
            icon: "bi-filetype-csv",
            url: "/expenses/export/csv",
            keywords: "download spreadsheet backup csv",
        },
        {
            id: "export-xlsx",
            label: "Export Excel (.xlsx)",
            section: "Data & Reports",
            icon: "bi-file-earmark-excel",
            url: "/expenses/export/xlsx",
            keywords: "download excel workbook xlsx report",
        },
        {
            id: "export-pdf",
            label: "Export PDF Report",
            section: "Data & Reports",
            icon: "bi-file-earmark-pdf",
            url: "/expenses/export/pdf",
            keywords: "download pdf statement summary",
        },
        {
            id: "export-json",
            label: "Export JSON",
            section: "Data & Reports",
            icon: "bi-filetype-json",
            url: "/expenses/export/json",
            keywords: "download api backup data json",
        },
        {
            id: "import-csv",
            label: "Import CSV",
            section: "Data & Reports",
            icon: "bi-upload",
            url: "/expenses/import",
            keywords: "upload bulk migrate csv",
        },
        {
            id: "printable-report",
            label: "Printable Report",
            section: "Data & Reports",
            icon: "bi-printer",
            url: "/expenses/report",
            keywords: "print a4 statement summary",
        },
        {
            id: "notifications",
            label: "Notifications",
            section: "System",
            icon: "bi-bell",
            url: "/notifications",
            keywords: "alerts reminders unread bell renewals budget",
        },
        {
            id: "settings",
            label: "Settings",
            section: "System",
            icon: "bi-gear",
            url: "/settings",
            keywords: "preferences currency theme notifications export delete account",
        },
        {
            id: "profile",
            label: "Profile & Audit",
            section: "System",
            icon: "bi-person-circle",
            url: "/profile",
            keywords: "password account user audit log security",
        },
        {
            id: "toggle-theme",
            label: "Toggle Dark/Light Mode",
            section: "Preferences",
            icon: "bi-circle-half",
            keywords: "theme appearance dark light cyber slate mode",
            action: () => window.PETTheme.toggle(),
        },
    ];

    const resolveCommandUrl = (cmd) => {
        if (!cmd.url) return null;

        // 1. Explicit global override map from template (optional)
        if (window.PET_COMMAND_URLS && window.PET_COMMAND_URLS[cmd.id]) {
            return window.PET_COMMAND_URLS[cmd.id];
        }

        // 2. Match explicit data-command-id link in DOM
        const taggedLink = document.querySelector(`a[data-command-id="${cmd.id}"]`);
        if (taggedLink && taggedLink.getAttribute("href")) {
            return taggedLink.getAttribute("href");
        }

        // 3. Match sidebar link text (handles Flask url_for variations automatically)
        const targetLabel = cmd.label.toLowerCase();
        const sidebarLinks = document.querySelectorAll(".sidebar-link[href]");
        for (const link of sidebarLinks) {
            const text = (link.textContent || "").trim().toLowerCase();
            if (text === targetLabel) {
                return link.getAttribute("href");
            }
        }

        return cmd.url;
    };

    const escapeHtml = (str) =>
        String(str).replace(/[&<>"']/g, (ch) => {
            const map = {
                "&": "&amp;",
                "<": "&lt;",
                ">": "&gt;",
                '"': "&quot;",
                "'": "&#39;",
            };
            return map[ch];
        });

    const initCommandPalette = () => {
        let backdrop = document.getElementById("commandPaletteBackdrop");
        if (!backdrop) {
            backdrop = document.createElement("div");
            backdrop.id = "commandPaletteBackdrop";
            backdrop.className = "command-palette-backdrop";
            backdrop.setAttribute("role", "dialog");
            backdrop.setAttribute("aria-modal", "true");
            backdrop.setAttribute("aria-label", "Command Palette");
            backdrop.innerHTML = `
                <div class="command-palette" role="document">
                    <div class="command-header">
                        <i class="bi bi-search"></i>
                        <input
                            type="text"
                            id="commandPaletteInput"
                            class="command-input"
                            placeholder="Jump to a page or run an action..."
                            autocomplete="off"
                            spellcheck="false"
                            aria-label="Search commands"
                        >
                        <span class="kbd-hint">Esc</span>
                    </div>
                    <div id="commandPaletteList" class="command-list" role="listbox"></div>
                    <div class="command-footer">
                        <div class="d-flex align-items-center gap-2 flex-wrap">
                            <span><span class="kbd-hint">&uarr;&darr;</span> Navigate</span>
                            <span><span class="kbd-hint">&crarr;</span> Open</span>
                        </div>
                        <span><span class="kbd-hint">Ctrl</span> <span class="kbd-hint">K</span> Toggle</span>
                    </div>
                </div>
            `;
            document.body.appendChild(backdrop);
        }

        const input = backdrop.querySelector("#commandPaletteInput");
        const listEl = backdrop.querySelector("#commandPaletteList");
        if (!input || !listEl) return;

        let isOpen = false;
        let activeIndex = 0;
        let filteredCommands = [];
        let lastFocusedElement = null;

        const getCommands = () =>
            DEFAULT_COMMANDS.map((cmd) => ({
                ...cmd,
                resolvedUrl: resolveCommandUrl(cmd),
            }));

        const renderList = (query = "") => {
            const q = query.trim().toLowerCase();
            const all = getCommands();
            filteredCommands = q
                ? all.filter((cmd) => {
                      const haystack =
                          `${cmd.label} ${cmd.section} ${cmd.keywords || ""}`.toLowerCase();
                      return q.split(/\s+/).every((term) => haystack.includes(term));
                  })
                : all;

            if (filteredCommands.length === 0) {
                listEl.innerHTML = `
                    <div class="command-empty">
                        <i class="bi bi-search d-block fs-4 mb-2 opacity-50"></i>
                        No matching commands for "<strong>${escapeHtml(query)}</strong>"
                    </div>
                `;
                activeIndex = -1;
                return;
            }

            if (activeIndex < 0 || activeIndex >= filteredCommands.length) {
                activeIndex = 0;
            }

            let html = "";
            let currentSection = "";
            const isDark = window.PETTheme.get() === "dark";

            filteredCommands.forEach((cmd, idx) => {
                if (!q && cmd.section !== currentSection) {
                    currentSection = cmd.section;
                    html += `<div class="command-section">${escapeHtml(currentSection)}</div>`;
                }

                const meta =
                    cmd.id === "toggle-theme"
                        ? isDark
                            ? "Switch to Light"
                            : "Switch to Dark"
                        : cmd.section;

                const iconClass =
                    cmd.id === "toggle-theme"
                        ? isDark
                            ? "bi-sun-fill"
                            : "bi-moon-stars-fill"
                        : cmd.icon;

                html += `
                    <button
                        type="button"
                        class="command-item${idx === activeIndex ? " is-active" : ""}"
                        data-command-index="${idx}"
                        role="option"
                        aria-selected="${idx === activeIndex}"
                    >
                        <span class="command-item-icon">
                            <i class="bi ${escapeHtml(iconClass)}"></i>
                        </span>
                        <span class="command-item-label">${escapeHtml(cmd.label)}</span>
                        <span class="command-item-meta">${escapeHtml(meta)}</span>
                    </button>
                `;
            });

            listEl.innerHTML = html;
            scrollActiveIntoView();
        };

        const updateActiveItem = (nextIndex) => {
            if (filteredCommands.length === 0) return;
            const total = filteredCommands.length;
            activeIndex = ((nextIndex % total) + total) % total;

            listEl.querySelectorAll(".command-item").forEach((el, idx) => {
                const selected = idx === activeIndex;
                el.classList.toggle("is-active", selected);
                el.setAttribute("aria-selected", String(selected));
            });
            scrollActiveIntoView();
        };

        const scrollActiveIntoView = () => {
            const activeEl = listEl.querySelector(".command-item.is-active");
            if (activeEl) {
                activeEl.scrollIntoView({ block: "nearest" });
            }
        };

        const runCommand = (cmd) => {
            if (!cmd) return;
            closePalette();
            if (typeof cmd.action === "function") {
                cmd.action();
                return;
            }
            if (cmd.resolvedUrl) {
                window.location.href = cmd.resolvedUrl;
            }
        };

        const openPalette = () => {
            if (isOpen) return;
            isOpen = true;
            lastFocusedElement = document.activeElement;
            backdrop.classList.add("open");
            document.body.style.overflow = "hidden";
            input.value = "";
            activeIndex = 0;
            renderList("");
            requestAnimationFrame(() => input.focus());
        };

        const closePalette = () => {
            if (!isOpen) return;
            isOpen = false;
            backdrop.classList.remove("open");
            document.body.style.overflow = "";
            if (lastFocusedElement && typeof lastFocusedElement.focus === "function") {
                lastFocusedElement.focus();
            }
        };

        const togglePalette = () => (isOpen ? closePalette() : openPalette());

        // Public API for templates or debugging
        window.PETCommandPalette = {
            open: openPalette,
            close: closePalette,
            toggle: togglePalette,
        };

        // Trigger buttons
        document.addEventListener("click", (event) => {
            const trigger = event.target.closest(
                "#commandPaletteTrigger, [data-command-palette-trigger]"
            );
            if (trigger) {
                event.preventDefault();
                openPalette();
            }
        });

        // Backdrop click closes palette
        backdrop.addEventListener("click", (event) => {
            if (event.target === backdrop) closePalette();
        });

        // Search input filtering
        input.addEventListener("input", () => {
            activeIndex = 0;
            renderList(input.value);
        });

        // Click / hover selection on list items
        listEl.addEventListener("click", (event) => {
            const item = event.target.closest(".command-item");
            if (!item) return;
            const idx = Number(item.getAttribute("data-command-index"));
            runCommand(filteredCommands[idx]);
        });

        listEl.addEventListener("mousemove", (event) => {
            const item = event.target.closest(".command-item");
            if (!item) return;
            const idx = Number(item.getAttribute("data-command-index"));
            if (!Number.isNaN(idx) && idx !== activeIndex) {
                updateActiveItem(idx);
            }
        });

        // Global keyboard shortcut: Ctrl+K / Cmd+K and modal navigation
        document.addEventListener("keydown", (event) => {
            const key = event.key.toLowerCase();
            if ((event.ctrlKey || event.metaKey) && key === "k") {
                event.preventDefault();
                togglePalette();
                return;
            }

            if (!isOpen) return;

            if (event.key === "Escape") {
                event.preventDefault();
                closePalette();
            } else if (event.key === "ArrowDown") {
                event.preventDefault();
                updateActiveItem(activeIndex + 1);
            } else if (event.key === "ArrowUp") {
                event.preventDefault();
                updateActiveItem(activeIndex - 1);
            } else if (event.key === "Enter") {
                event.preventDefault();
                runCommand(filteredCommands[activeIndex]);
            }
        });

        // Refresh theme command meta if theme changes while palette is open
        window.PETTheme.onChange(() => {
            if (isOpen) renderList(input.value);
        });
    };

    /* ----------------------------------------------------------------------
       Safe Animated Count-Up for [data-count-up]
       ---------------------------------------------------------------------- */
    const parseNumericDisplay = (el) => {
        const rawText = (el.textContent || "").trim();
        const attrVal = el.getAttribute("data-count-up");
        const explicitPrefix = el.getAttribute("data-prefix");
        const explicitSuffix = el.getAttribute("data-suffix");
        const explicitDecimals = el.getAttribute("data-decimals");

        // Extract prefix / number / suffix from existing text if needed
        const match = rawText.match(/^([^\d\-+]*?)([\-+]?[\d,]+(?:\.\d+)?)(.*)$/);
        const parsedTextNum = match ? Number(match[2].replace(/,/g, "")) : NaN;
        const parsedAttrNum =
            attrVal !== null && attrVal !== "" && attrVal !== "true"
                ? Number(String(attrVal).replace(/,/g, ""))
                : NaN;

        const target = Number.isFinite(parsedAttrNum) ? parsedAttrNum : parsedTextNum;
        if (!Number.isFinite(target)) return null;

        const prefix =
            explicitPrefix !== null ? explicitPrefix : match ? match[1] : "";
        const suffix =
            explicitSuffix !== null ? explicitSuffix : match ? match[3] : "";
        const useCommas = match ? match[2].includes(",") : Math.abs(target) >= 1000;

        let decimals = 0;
        if (explicitDecimals !== null && explicitDecimals !== "") {
            decimals = Math.max(0, parseInt(explicitDecimals, 10) || 0);
        } else if (match && match[2].includes(".")) {
            decimals = match[2].split(".")[1].length;
        } else if (
            attrVal &&
            String(attrVal).includes(".") &&
            !Number.isInteger(target)
        ) {
            decimals = Math.min(2, String(attrVal).split(".")[1].length);
        }

        const format = (val) => {
            const fixed = Number(val);
            if (useCommas) {
                return `${prefix}${fixed.toLocaleString(undefined, {
                    minimumFractionDigits: decimals,
                    maximumFractionDigits: decimals,
                })}${suffix}`;
            }
            return `${prefix}${fixed.toFixed(decimals)}${suffix}`;
        };

        return {
            target,
            decimals,
            duration: Math.max(
                200,
                parseInt(el.getAttribute("data-duration") || "850", 10) || 850
            ),
            format,
            originalText: rawText,
        };
    };

    const animateCountUp = (el) => {
        if (el.dataset.countUpDone === "true") return;
        const spec = parseNumericDisplay(el);
        if (!spec) return;

        el.dataset.countUpDone = "true";

        const reducedMotion =
            window.matchMedia &&
            window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        if (reducedMotion || spec.target === 0) {
            el.textContent = spec.format(spec.target);
            return;
        }

        const startTime = performance.now();
        const easeOutCubic = (t) => 1 - Math.pow(1 - t, 3);

        const step = (now) => {
            const progress = Math.min(1, (now - startTime) / spec.duration);
            const currentVal = spec.target * easeOutCubic(progress);
            el.textContent = spec.format(currentVal);
            if (progress < 1) {
                requestAnimationFrame(step);
            } else {
                el.textContent = spec.format(spec.target);
            }
        };

        requestAnimationFrame(step);
    };

    const initCountUps = () => {
        const targets = document.querySelectorAll("[data-count-up]");
        if (!targets.length) return;

        if ("IntersectionObserver" in window) {
            const observer = new IntersectionObserver(
                (entries) => {
                    entries.forEach((entry) => {
                        if (entry.isIntersecting) {
                            animateCountUp(entry.target);
                            observer.unobserve(entry.target);
                        }
                    });
                },
                { threshold: 0.15 }
            );
            targets.forEach((el) => observer.observe(el));
        } else {
            targets.forEach(animateCountUp);
        }
    };

    /* ----------------------------------------------------------------------
       Subtle Entry Polish
       ---------------------------------------------------------------------- */
    const initEntryPolish = () => {
        const reducedMotion =
            window.matchMedia &&
            window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        if (reducedMotion) return;

        const revealGroups = document.querySelectorAll(
            ".kpi-card, .goal-card"
        );
        revealGroups.forEach((el, idx) => {
            if (idx < 8 && !el.classList.contains("pet-reveal")) {
                el.style.animationDelay = `${idx * 45}ms`;
                el.classList.add("pet-reveal");
            }
        });
    };

    /* ----------------------------------------------------------------------
       Boot on DOMContentLoaded
       ---------------------------------------------------------------------- */
    document.addEventListener("DOMContentLoaded", () => {
        // Sync theme toggle button(s) once DOM exists
        updateThemeButtons(window.PETTheme.get());

        document.addEventListener("click", (event) => {
            const toggleBtn = event.target.closest(
                "#themeToggleBtn, [data-theme-toggle]"
            );
            if (toggleBtn) {
                event.preventDefault();
                window.PETTheme.toggle();
            }
        });

        initCommandPalette();
        initCountUps();
        initEntryPolish();
    });
})();
