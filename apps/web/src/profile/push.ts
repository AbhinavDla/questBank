import { api } from "../api/client";

/** Why this browser can't show reminders, or null when it can. */
export function whyNot(): string | null {
  if ("PushManager" in window && "serviceWorker" in navigator) return null;
  if (/iPhone|iPad/.test(navigator.userAgent)) {
    return "On an iPhone, reminders work once QuestBank is on your home screen (iOS 16.4 or later): tap Share, then Add to Home Screen, and open it from there.";
  }
  return "This browser can't show reminders.";
}

export async function currentDevice(): Promise<PushSubscription | null> {
  if (whyNot()) return null;
  const registration = await navigator.serviceWorker.getRegistration();
  return (await registration?.pushManager.getSubscription()) ?? null;
}

/** Call this from a tap: browsers ignore a question that nobody asked for. */
export async function turnOn(publicKey: string): Promise<void> {
  if ((await Notification.requestPermission()) !== "granted") {
    throw new Error(
      "Notifications are off for this site. Allow them in your browser settings.",
    );
  }
  const registration = await navigator.serviceWorker.getRegistration();
  if (!registration) throw new Error("Reminders need the installed app. Reload, and try again.");
  const device = await registration.pushManager.subscribe({
    userVisibleOnly: true,
    applicationServerKey: publicKey,
  });
  const { endpoint, keys } = device.toJSON();
  await api.POST("/me/reminders/devices", {
    body: { endpoint: endpoint!, p256dh: keys!.p256dh, auth: keys!.auth },
  });
}

export async function turnOff(): Promise<void> {
  const device = await currentDevice();
  if (!device) return;
  await api.POST("/me/reminders/devices/remove", { body: { endpoint: device.endpoint } });
  await device.unsubscribe();
}
