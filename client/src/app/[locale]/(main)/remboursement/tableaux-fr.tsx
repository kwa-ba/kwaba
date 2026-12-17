/** Cancellation scales of the refund page (French). The terms of sale (appendix 1) are now edited in the back-office
 * (ADR-067): a change of these scales is published there too. */

/** Cancellation scale for stays (appendix 1), also shown on the "Cancellation and refund" page. */
export function TableauHebergement() {
  return (
    <table>
      <thead><tr><th>Option</th><th>Annulation par le client</th><th>Remboursement</th></tr></thead>
      <tbody>
        <tr><td><strong>Souple</strong></td><td>Jusqu’à 24 heures avant l’arrivée</td><td>Intégral, frais de service compris</td></tr>
        <tr><td></td><td>Moins de 24 heures avant</td><td>Première nuit retenue, reste remboursé ; frais de service conservés</td></tr>
        <tr><td><strong>Modérée</strong></td><td>Jusqu’à 5 jours avant l’arrivée</td><td>Intégral, frais de service compris</td></tr>
        <tr><td></td><td>Entre 5 jours et 24 heures avant</td><td>50 % des nuits ; frais de service conservés</td></tr>
        <tr><td></td><td>Moins de 24 heures avant</td><td>Aucun remboursement</td></tr>
        <tr><td><strong>Ferme</strong></td><td>Jusqu’à 30 jours avant l’arrivée</td><td>Intégral, frais de service compris</td></tr>
        <tr><td></td><td>Entre 30 et 7 jours avant</td><td>50 % des nuits ; frais de service conservés</td></tr>
        <tr><td></td><td>Moins de 7 jours avant</td><td>Aucun remboursement</td></tr>
      </tbody>
    </table>
  );
}

/** Cancellation scale for mobility (appendix 1). */
export function TableauMobilite() {
  return (
    <table>
      <thead><tr><th>Service</th><th>Annulation par le client</th><th>Remboursement</th></tr></thead>
      <tbody>
        <tr><td>Transfert depuis ou vers l’aéroport</td><td>Jusqu’à 24 heures avant</td><td>Intégral</td></tr>
        <tr><td></td><td>Moins de 24 heures avant</td><td>Aucun remboursement</td></tr>
        <tr><td>Voiture avec ou sans chauffeur, chauffeur seul</td><td>Jusqu’à 48 heures avant</td><td>Intégral</td></tr>
        <tr><td></td><td>Entre 48 et 24 heures avant</td><td>50 %</td></tr>
        <tr><td></td><td>Moins de 24 heures avant</td><td>Aucun remboursement</td></tr>
      </tbody>
    </table>
  );
}
