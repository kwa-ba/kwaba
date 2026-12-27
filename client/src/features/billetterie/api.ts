import api, { estErreurApi } from "@/lib/api";
import type { BuyerDetails, Order, OrderRefusal } from "./types";

const ORDERS = "/v1/billetterie/orders/";
const orderUrl = (token: string) => `${ORDERS}${encodeURIComponent(token)}/`;

export async function openOrder(categoryId: string, quantity: number) {
  return (await api.post<Order>(ORDERS, { category_id: categoryId, quantity })).data;
}

/** null: unknown or erased order, or sales closed. */
export async function readOrder(token: string): Promise<Order | null> {
  try {
    return (await api.get<Order>(orderUrl(token))).data;
  } catch (error) {
    if (estErreurApi(error) && error.response?.status === 404) return null;
    throw error;
  }
}

export async function saveDetails(token: string, details: BuyerDetails) {
  return (await api.patch<Order>(orderUrl(token), details)).data;
}

export async function releaseOrder(token: string) {
  return (await api.delete<Order>(orderUrl(token))).data;
}

export const askRefund = async (token: string) => (await api.post<Order>(`${orderUrl(token)}refund/`)).data;

/** Without an address: the one of the order. */
export const askTickets = async (token: string, email = "") => (await api.post<Order>(`${orderUrl(token)}sending/`, { email })).data;

export const findTickets = async (email: string) => { await api.post("/v1/billetterie/lost-tickets/", { email }); };

export function orderRefusal(error: unknown): OrderRefusal | null {
  return estErreurApi(error) && error.response?.status === 409 ? (error.response.data as OrderRefusal) : null;
}
