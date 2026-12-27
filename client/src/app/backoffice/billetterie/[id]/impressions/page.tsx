import EventAdmin from "@/features/billetterie/admin/EventAdmin";

export default async function PrintsPage({ params }: { params: Promise<{ id: string }> }) {
  return <EventAdmin id={(await params).id} page="prints" />;
}
