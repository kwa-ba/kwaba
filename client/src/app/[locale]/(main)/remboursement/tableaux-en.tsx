/** Cancellation scales of the refund page (English). The terms of sale (annex 1) are now edited in the back-office
 * (ADR-067): a change of these scales is published there too. */

/** Accommodation cancellation scale (annex 1), also shown on the “Cancellation and refund” page. */
export function AccommodationTable() {
  return (
    <table>
      <thead><tr><th>Option</th><th>Cancellation by the customer</th><th>Refund</th></tr></thead>
      <tbody>
        <tr><td><strong>Flexible</strong></td><td>Up to 24 hours before arrival</td><td>Full, service fee included</td></tr>
        <tr><td></td><td>Less than 24 hours before</td><td>First night kept, rest refunded; service fee kept</td></tr>
        <tr><td><strong>Moderate</strong></td><td>Up to 5 days before arrival</td><td>Full, service fee included</td></tr>
        <tr><td></td><td>Between 5 days and 24 hours before</td><td>50% of the nights; service fee kept</td></tr>
        <tr><td></td><td>Less than 24 hours before</td><td>No refund</td></tr>
        <tr><td><strong>Strict</strong></td><td>Up to 30 days before arrival</td><td>Full, service fee included</td></tr>
        <tr><td></td><td>Between 30 and 7 days before</td><td>50% of the nights; service fee kept</td></tr>
        <tr><td></td><td>Less than 7 days before</td><td>No refund</td></tr>
      </tbody>
    </table>
  );
}

/** Mobility cancellation scale (annex 1). */
export function MobilityTable() {
  return (
    <table>
      <thead><tr><th>Service</th><th>Cancellation by the customer</th><th>Refund</th></tr></thead>
      <tbody>
        <tr><td>Airport transfer</td><td>Up to 24 hours before</td><td>Full</td></tr>
        <tr><td></td><td>Less than 24 hours before</td><td>No refund</td></tr>
        <tr><td>Car with or without driver, driver only</td><td>Up to 48 hours before</td><td>Full</td></tr>
        <tr><td></td><td>Between 48 and 24 hours before</td><td>50%</td></tr>
        <tr><td></td><td>Less than 24 hours before</td><td>No refund</td></tr>
      </tbody>
    </table>
  );
}
