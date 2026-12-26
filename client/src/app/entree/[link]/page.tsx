import JoinEntrance from "@/features/billetterie/entrance/JoinEntrance";

/** Link given by the team to the people of the reception. */
export default async function JoinPage({ params }: { params: Promise<{ link: string }> }) {
  return <JoinEntrance link={decodeURIComponent((await params).link)} />;
}
