/**
 * Shared frontend interactions: mobile sidebar toggle, delete confirmation modal,
 * and automatic alert dismissal.
 */
document.addEventListener("DOMContentLoaded", () => {
    // Mobile sidebar drawer
    const sidebar = document.getElementById("appSidebar");
    const backdrop = document.getElementById("sidebarBackdrop");
    const openBtn = document.getElementById("sidebarToggle");
    const closeBtn = document.getElementById("sidebarClose");

    const setSidebarState = (isOpen) => {
        if (!sidebar || !backdrop) return;
        sidebar.classList.toggle("open", isOpen);
        backdrop.classList.toggle("open", isOpen);
    };

    if (openBtn) openBtn.addEventListener("click", () => setSidebarState(true));
    if (closeBtn) closeBtn.addEventListener("click", () => setSidebarState(false));
    if (backdrop) backdrop.addEventListener("click", () => setSidebarState(false));

    // Populate delete confirmation modal dynamically
    const deleteModal = document.getElementById("deleteExpenseModal");
    if (deleteModal) {
        deleteModal.addEventListener("show.bs.modal", (event) => {
            const trigger = event.relatedTarget;
            if (!trigger) return;

            const actionUrl = trigger.getAttribute("data-delete-url");
            const desc = trigger.getAttribute("data-expense-desc") || "this expense";
            const amount = trigger.getAttribute("data-expense-amount") || "";
            const nextUrl = trigger.getAttribute("data-next-url") || "";

            const form = document.getElementById("deleteExpenseForm");
            const descEl = document.getElementById("deleteExpenseDesc");
            const amountEl = document.getElementById("deleteExpenseAmount");
            const nextInput = document.getElementById("deleteExpenseNext");

            if (form && actionUrl) form.setAttribute("action", actionUrl);
            if (descEl) descEl.textContent = desc;
            if (amountEl) amountEl.textContent = amount;
            if (nextInput) nextInput.value = nextUrl;
        });
    }

    // Auto-dismiss non-danger flash alerts after 5 seconds
    document.querySelectorAll(".alert[data-auto-dismiss='true']").forEach((alertEl) => {
        setTimeout(() => {
            if (typeof bootstrap !== "undefined" && bootstrap.Alert) {
                bootstrap.Alert.getOrCreateInstance(alertEl).close();
            }
        }, 5000);
    });
});
