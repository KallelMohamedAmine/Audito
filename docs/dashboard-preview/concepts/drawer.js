let returnFocus = null;
function openDrawer(id, sibs) {
  current = id;
  siblings = sibs || [id];
  currentTab = concept === "queue" ? "fix" : "auditor";
  const drawer = get("drawer");
  if (!drawer.open) returnFocus = document.activeElement;
  renderDrawer();
  if (!drawer.open) drawer.showModal();
  get("d-close").focus();
}
get("tabs").addEventListener("click", event => {
  const tab = event.target.closest("[data-tab]")?.dataset.tab;
  if (!tab) return;
  currentTab = tab;
  renderDrawer();
  get("tabs").querySelector("[data-tab='" + CSS.escape(tab) + "']")?.focus();
  get("d-body").scrollTop = 0;
});
get("d-head").addEventListener("click", event => {
  const picked = event.target.closest("[data-pick]")?.dataset.pick;
  if (!picked) return;
  current = picked;
  renderDrawer();
  get("d-head").querySelector("[data-pick='" + CSS.escape(picked) + "']")?.focus();
});
get("d-close").addEventListener("click", () => get("drawer").close());
get("drawer").addEventListener("close", () => {
  current = null;
  if (returnFocus instanceof HTMLElement && returnFocus !== document.body && returnFocus.isConnected) {
    returnFocus.focus();
  } else if (!get("pane-topology").hidden) {
    get("graph-component").focus();
  }
  returnFocus = null;
});
get("lang").addEventListener("click", () => {
  LANG = LANG === "fr" ? "en" : "fr";
  header();
  counts();
  table();
  if (current) renderDrawer();
});
