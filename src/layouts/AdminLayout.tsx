import {
  BarChart3,
  Bell,
  CalendarDays,
  ClipboardCheck,
  FileBarChart,
  LayoutDashboard,
  LayoutTemplate,
  ListChecks,
  ShieldOff,
  Users,
} from 'lucide-react'
import { DashboardShell, type NavItem } from './DashboardShell'

/**
 * Administrator navigation.
 *
 * Previously listed only Dashboard, Sessions and Notifications, which left the
 * whole Activity Layer — activities, review queue, templates and reports —
 * reachable only by typing a URL or following a link buried in another page.
 * Every top-level admin area now has an entry.
 */
const adminNav: NavItem[] = [
  { label: 'Dashboard', to: '/admin', icon: LayoutDashboard, end: true },
  { label: 'Sessions', to: '/admin/events', icon: CalendarDays },
  { label: 'Activities', to: '/admin/activities', icon: ListChecks },
  { label: 'Review queue', to: '/admin/review-queue', icon: ClipboardCheck },
  { label: 'Templates', to: '/admin/templates', icon: LayoutTemplate },
  // "Reports" is activity report generation (Phase 3); "Analytics" is the
  // organisation-wide reporting hub (events / attendance / presence / volunteers).
  { label: 'Reports', to: '/admin/reports', icon: FileBarChart },
  { label: 'Analytics', to: '/admin/reporting', icon: BarChart3 },
  { label: 'Users', to: '/admin/users', icon: Users },
  { label: 'Blocks', to: '/admin/blocks', icon: ShieldOff },
  { label: 'Notifications', to: '/admin/notifications', icon: Bell },
]

export function AdminLayout() {
  return <DashboardShell roleLabel="Administrator" navItems={adminNav} />
}
