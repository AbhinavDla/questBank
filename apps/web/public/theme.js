// Runs before anything is drawn, so nobody sees a flash of the wrong theme. A file of
// its own, because our Content-Security-Policy allows no script inside the page.
try {
  const { theme, mode, density } = JSON.parse(localStorage.getItem("look"));
  Object.assign(document.documentElement.dataset, { theme, mode, density });
} catch {
  // First visit: index.html already says "default"
}
