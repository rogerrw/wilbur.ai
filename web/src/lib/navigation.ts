/** Load a page from scratch, dropping anything kept in memory for the previous user. */
export function reloadTo(path: string) {
  window.location.assign(path);
}
