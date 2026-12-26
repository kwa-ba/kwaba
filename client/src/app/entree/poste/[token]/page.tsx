import EntrancePost from "@/features/billetterie/entrance/EntrancePost";

/** A phone of the reception, once it has asked to help. */
export default async function PostPage({ params }: { params: Promise<{ token: string }> }) {
  return <EntrancePost token={decodeURIComponent((await params).token)} />;
}
