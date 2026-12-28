import Payments from "@/features/paiements/admin/collections/Payments";

export default function PaymentsPage() {
  return (
    <div className="space-y-5">
      <div>
        <h1 className="font-heading font-bold text-2xl sm:text-3xl text-dark">Finance · Paiements</h1>
        <p className="text-muted text-sm mt-1">Chaque paiement et son numéro chez le prestataire, ce qui est à surveiller, et l&apos;état des prestataires.</p>
      </div>
      <Payments />
    </div>
  );
}
