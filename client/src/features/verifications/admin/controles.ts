/** Whether every line of the checklist is ticked (true when there is no checklist). */
export const toutCoche = (libelles: Record<string, string>, valeurs: Record<string, boolean>) =>
  Object.keys(libelles).every((cle) => valeurs[cle]);
