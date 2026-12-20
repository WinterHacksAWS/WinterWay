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
  /** "Shimla – Manali": kept for the planner as a trip tomorrow at 8 am, which it then works out live. */
  function keepTrip(text) {
    const [from, lon, lat, to, lon2, lat2] = text.split(",");
    const spot = (name, x, y) => ({ name, lon: Number(x), lat: Number(y) });
    const date = new Date(Date.now() + 330 * 60_000 + 86_400_000).toISOString().slice(0, 10); // Tomorrow in India
    sessionStorage.setItem("winterway.trip", JSON.stringify({
      from: "SHIMLA", to: "NARKANDA", date, time: "08:00", stay: 120,
      route: { origin: spot(from, lon, lat), destination: spot(to, lon2, lat2), key: null, choice: null },
    }));
  }
  // The capture phase runs before the page's own click handler, which is then never reached.
  window.addEventListener(
    "click",
    (event) => {
      const trip = event.target instanceof Element ? event.target.closest("[data-trip]") : null;
      if (trip) {
        try { keepTrip(trip.getAttribute("data-trip")); } catch { /* Storage is blocked: the planner opens without it. */ }
        location.assign("/#/plan");
        return;
      }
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
