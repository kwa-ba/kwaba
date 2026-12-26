import EventAdmin from "@/features/billetterie/admin/EventAdmin";

export default async function CouleursPage({ params }: { params: Promise<{ id: string }> }) {
  return <EventAdmin id={(await params).id} page="colours" />;
}
