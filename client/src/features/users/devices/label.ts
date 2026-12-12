import type { ConnectedDevice } from "./api";

/** Name shown for a device: the app's model ("Pixel 7"), or browser and system ("Chrome · Windows"). Empty when
 *  nothing is known: the page then shows a generic name. */
export function deviceName(device: Pick<ConnectedDevice, "browser" | "operating_system" | "device_name">): string {
  if (device.device_name) return device.device_name;
  return [device.browser, device.operating_system].filter(Boolean).join(" · ");
}
