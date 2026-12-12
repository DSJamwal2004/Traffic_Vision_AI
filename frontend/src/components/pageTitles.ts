/** Page names shared by the header and the browser tab title. */
export function pageTitle(pathname: string): string {
  if (pathname === '/' || pathname === '/dashboard') return 'Dashboard';
  if (pathname.startsWith('/traffic')) return 'Traffic Explorer';
  if (pathname.startsWith('/predictions')) return 'Prediction Center';
  if (pathname.startsWith('/routes')) return 'Route Intelligence';
  if (pathname.startsWith('/alerts')) return 'Alerts & Incidents';
  if (pathname.startsWith('/notifications')) return 'Notifications';
  if (pathname.startsWith('/analytics')) return 'System Analytics';
  if (pathname.startsWith('/reports')) return 'Reporting Center';
  if (pathname === '/admin/cameras') return 'Manage cameras';
  if (pathname === '/admin/segments') return 'Manage segments';
  if (pathname === '/admin/routes') return 'Manage routes';
  if (pathname.startsWith('/admin')) return 'Administration';
  if (pathname === '/profile') return 'User Profile';
  return 'Traffic Vision AI';
}

export function documentTitle(pathname: string): string {
  const page = pageTitle(pathname);
  return page === 'Traffic Vision AI' ? page : `${page} | Traffic Vision AI`;
}
