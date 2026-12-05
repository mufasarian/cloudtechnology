for (const link of document.querySelectorAll("[data-service]")) {
  const service = link.dataset.service;
  try {
    const url = new URL(window.courseLinks[service]);
    if (url.protocol !== "https:" || (service === "telegram" && url.hostname !== "t.me")) continue;
    link.href = url.href;
    link.hidden = false;
    document.querySelector(`[data-status="${service}"]`).hidden = true;
  } catch {
    // Keep the unavailable message until an HTTPS address is configured.
  }
}
