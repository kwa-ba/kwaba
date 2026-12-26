import EventAdmin from "@/features/billetterie/admin/EventAdmin";

/** /backoffice/billetterie/nouveau: a new event. */
export default async function EvenementPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <EventAdmin id={id === "nouveau" ? null : id} />;
}
