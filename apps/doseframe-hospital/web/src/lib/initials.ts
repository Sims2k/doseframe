/** Two letters for an avatar, from a display name. */
export function initials(name: string): string {
  // Only words that start with a letter count, so "Demo approver (physician)" gives "DA".
  const parts = name.trim().split(/\s+/).filter((part) => /^\p{L}/u.test(part));
  const letters = parts.length > 1 ? parts[0][0] + parts[parts.length - 1][0] : (parts[0] ?? "?").slice(0, 2);
  return letters.toUpperCase();
}
