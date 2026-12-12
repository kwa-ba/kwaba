import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { listConnectedDevices, signOutDevice, signOutOtherDevices } from "./api";

const CONNECTED_DEVICES_KEY = ["users", "connected-devices"];

export function useConnectedDevices() {
  return useQuery({ queryKey: CONNECTED_DEVICES_KEY, queryFn: listConnectedDevices });
}

export function useSignOutDevice() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: signOutDevice,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: CONNECTED_DEVICES_KEY }),
  });
}

export function useSignOutOtherDevices() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: signOutOtherDevices,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: CONNECTED_DEVICES_KEY }),
  });
}
