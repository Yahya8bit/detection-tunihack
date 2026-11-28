/* Runs before first paint so the saved theme is applied without a flash. Light is the default. */
(function () {
  var theme = "light";
  try {
    var saved = localStorage.getItem("tunance_theme");
    if (saved === "light" || saved === "dark") theme = saved;
  } catch (e) { /* storage unavailable: keep default */ }
  document.documentElement.setAttribute("data-theme", theme);
})();
