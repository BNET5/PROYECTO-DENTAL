document.addEventListener("DOMContentLoaded", () => {
  const adminSearch = document.getElementById("searchbar");
  if (adminSearch) {
    adminSearch.placeholder = "Buscar registros...";
    adminSearch.setAttribute("aria-label", "Buscar registros");
  }

  document.querySelectorAll("[data-back-link]").forEach((link) => {
    if (!document.referrer) return;
    const previousPage = new URL(document.referrer);
    const isLoginPage = ["/accounts/login/", "/admin/login/"].includes(
      previousPage.pathname,
    );
    if (
      previousPage.origin === window.location.origin &&
      !isLoginPage &&
      previousPage.href !== window.location.href
    ) {
      link.href = previousPage.href;
    }
  });

  document.querySelectorAll(".alert-close").forEach((button) => {
    button.addEventListener("click", () => button.closest(".alert").remove());
  });

  const chart = document.querySelector("[data-odontogram]");
  if (!chart) return;

  const tabs = chart.querySelectorAll("[data-dentition-tab]");
  const panels = chart.querySelectorAll("[data-dentition-panel]");
  tabs.forEach((tab) => {
    tab.addEventListener("click", () => {
      tabs.forEach((item) => {
        const selected = item === tab;
        item.classList.toggle("active", selected);
        item.setAttribute("aria-selected", String(selected));
      });
      panels.forEach((panel) => {
        panel.hidden = panel.dataset.dentitionPanel !== tab.dataset.dentitionTab;
      });
    });
  });

  const label = document.getElementById("selected-tooth-label");
  const addLink = document.getElementById("add-finding-link");
  chart.querySelectorAll("[data-tooth]").forEach((tooth) => {
    tooth.addEventListener("click", () => {
      chart.querySelectorAll("[data-tooth]").forEach((item) => {
        item.setAttribute("aria-pressed", String(item === tooth));
      });
      label.textContent = `${tooth.dataset.toothName} seleccionada`;
      label.parentElement.classList.add("selected");
      addLink.href = `${chart.dataset.addUrl}?tooth=${encodeURIComponent(tooth.dataset.tooth)}`;
      addLink.classList.remove("disabled-link");
      addLink.removeAttribute("aria-disabled");
    });
  });
});
