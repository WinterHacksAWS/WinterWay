// Connects the home page (home.html, kept exactly as designed) to the real website.
// Its buttons open built-in previews that use archived forecasts and a demo camera.
// Here they go to the real trip planner, fog camera, notices and data pages instead.
// "map" (fly the 3D route) and "menu" stay on the home page.
(() => {
  const pages = {
    planner: "/#/plan",
    weather: "/#/plan",
    fog: "/fog-camera/",
    notices: "/#/notices",
    sources: "/#/data",
  };
  // The capture phase runs before the page's own click handler, which is then never reached.
  window.addEventListener(
    "click",
    (event) => {
      const button = event.target instanceof Element ? event.target.closest("[data-open]") : null;
      const name = button ? button.getAttribute("data-open") : "";
      if (!Object.hasOwn(pages, name)) return;
      const page = pages[name];
      event.preventDefault();
      event.stopImmediatePropagation();
      location.assign(page);
    },
    true,
  );
})();
