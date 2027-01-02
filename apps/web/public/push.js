// Part of the service worker: this runs when the app is closed.
self.addEventListener("push", (event) => {
  const { title, body, url } = event.data.json();
  // Browsers insist that every push shows something. "tag": a new one replaces the old
  event.waitUntil(
    self.registration.showNotification(title, {
      body,
      icon: "/icon-192.png",
      tag: "questbank",
      data: { url },
    }),
  );
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  event.waitUntil(openApp(event.notification.data.url));
});

/** Use the tab that's already open, or open one. */
async function openApp(url) {
  const open = await self.clients.matchAll({ type: "window" });
  if (open.length > 0) return open[0].focus();
  return self.clients.openWindow(url);
}
