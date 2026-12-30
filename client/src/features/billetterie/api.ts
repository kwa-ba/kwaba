import api, { estErreurApi } from "@/lib/api";
import type { MoyenPaiement } from "@/types/api/paiement";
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

/** Address of the page of the payment provider. */
export async function startPayment(token: string, method: MoyenPaiement) {
  return (await api.post<{ url: string }>(`${orderUrl(token)}payment/`, { method })).data.url;
}

/** Closed or not, an order whose payment started may still be confirmed or refunded. */
export const awaitsPayment = (order: Order) => order.payment === "waiting" && (order.status === "pending" || order.status === "expired");

/** The order, its waiting payment read again at the provider. */
export async function followOrder(token: string): Promise<Order | null> {
  const order = await readOrder(token);
  return order && awaitsPayment(order) ? (await api.post<Order>(`${orderUrl(token)}payment/check/`)).data : order;
}

export const askRefund = async (token: string) => (await api.post<Order>(`${orderUrl(token)}refund/`)).data;

/** Without an address: the one of the order. */
export const askTickets = async (token: string, email = "") => (await api.post<Order>(`${orderUrl(token)}sending/`, { email })).data;

export const findTickets = async (email: string) => { await api.post("/v1/billetterie/lost-tickets/", { email }); };

export function orderRefusal(error: unknown): OrderRefusal | null {
  return estErreurApi(error) && error.response?.status === 409 ? (error.response.data as OrderRefusal) : null;
}
