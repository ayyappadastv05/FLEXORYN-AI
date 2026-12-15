/** Notification links are written as client / trainer / maintenance / admin paths. An admin reads the same
 *  alert inside the admin portal, so some links are translated. */
const ADMIN_ONLY_PREFIX = ['/admin'];
export function resolveLink(link, role) {
  if (!link) return null;
  if (role === 'admin') {
    if (ADMIN_ONLY_PREFIX.some((p) => link.startsWith(p))) return link;
    if (link.startsWith('/maintenance')) return link.replace('/maintenance', '/admin');
    if (link.startsWith('/trainer') || link.startsWith('/client')) return '/admin/workflow';
    return '/admin';
  }
  return link.startsWith(`/${role}`) ? link : `/${role}`;
}
