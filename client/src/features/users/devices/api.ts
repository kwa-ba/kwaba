import api from "@/lib/api";

const SESSIONS = "/v1/users/me/sessions/";

/** A signed-in session of the account (ADR-054 of kwaba): one per sign-in, kept across token renewals. */
export interface ConnectedDevice {
  id: string;
  client: "web" | "ios" | "android";
  browser: string;
  operating_system: string;
  device_name: string;
  created_at: string;
  last_seen_at: string;
  current: boolean;
}

export async function listConnectedDevices() {
  return (await api.get<ConnectedDevice[]>(SESSIONS)).data;
}

/** Signs this device out at once: its next request is refused. */
export async function signOutDevice(id: ConnectedDevice["id"]) {
  await api.delete(`${SESSIONS}${id}/`);
}

export async function signOutOtherDevices() {
  return (await api.post<{ closed: number }>(`${SESSIONS}revoke-others/`)).data;
}
