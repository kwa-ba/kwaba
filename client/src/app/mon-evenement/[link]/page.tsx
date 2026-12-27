import HostPage from "@/features/billetterie/host/HostPage";

export default async function Page({ params }: { params: Promise<{ link: string }> }) {
  return <HostPage link={(await params).link} />;
}
