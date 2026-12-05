for (const link of document.querySelectorAll("[data-service]")) {
  const service = link.dataset.service;
  try {
    if (service === "cloud" && window.location.pathname.startsWith("/portal/")) {
      link.href = "/login?redirect_url=%2Fapps%2Ffiles%2F";
      link.hidden = false;
      document.querySelector('[data-status="cloud"]').hidden = true;
      continue;
    }
    const url = new URL(window.courseLinks[service]);
    if (url.protocol !== "https:" || (service === "telegram" && url.hostname !== "t.me")) continue;
    link.href = url.href;
    link.hidden = false;
    document.querySelector(`[data-status="${service}"]`).hidden = true;
  } catch {
    // Keep the unavailable message until an HTTPS address is configured.
  }
}
