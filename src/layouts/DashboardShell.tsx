import { useEffect, useRef, useState, type ComponentType } from 'react'
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { Bell, LogOut, Menu, X, type LucideProps } from 'lucide-react'
import { Logo } from '@/components/common/Logo'
import { Button } from '@/components/ui/button'
import { useAuth } from '@/hooks/use-auth'
import { useNotificationToaster } from '@/hooks/use-notifications'
import { cn } from '@/lib/utils'

export interface NavItem {
  label: string
  to: string
  icon: ComponentType<LucideProps>
  /** Match the route exactly (used for index/dashboard links). */
  end?: boolean
}

interface DashboardShellProps {
  /** Label shown next to the logo, e.g. "Administrator" / "Volunteer". */
  roleLabel: string
  navItems: NavItem[]
}

/**
 * Shared authenticated layout: fixed sidebar (desktop), slide-over drawer
 * (mobile), header with the current user + logout, and a scrollable main
 * content region rendering the active route via <Outlet>.
 *
 * The desktop sidebar is `hidden md:flex`, so below the md breakpoint there was
 * previously no way to reach any other page — on a phone the app was one
 * screen deep. This is a field tool used on phones, so the drawer below is the
 * primary navigation for most real usage, not a nicety.
 */
export function DashboardShell({ roleLabel, navItems }: DashboardShellProps) {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [mobileNavOpen, setMobileNavOpen] = useState(false)
  const menuButtonRef = useRef<HTMLButtonElement>(null)
  const drawerRef = useRef<HTMLDivElement>(null)

  function handleLogout() {
    logout()
    navigate('/login', { replace: true })
  }

  // Close on navigation, otherwise the drawer stays over the page the user
  // just asked for.
  useEffect(() => {
    setMobileNavOpen(false)
  }, [location.pathname])

  // Escape closes, and focus moves into the drawer on open / back to the
  // trigger on close so keyboard users are never stranded.
  useEffect(() => {
    if (!mobileNavOpen) return

    drawerRef.current?.focus()

    function onKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        setMobileNavOpen(false)
        menuButtonRef.current?.focus()
      }
    }
    document.addEventListener('keydown', onKeyDown)

    // Prevent the page behind the drawer from scrolling.
    const previousOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'

    return () => {
      document.removeEventListener('keydown', onKeyDown)
      document.body.style.overflow = previousOverflow
    }
  }, [mobileNavOpen])

  const count = useNotificationToaster()
  const notificationsPath = user?.role === 'admin' ? '/admin/notifications' : '/member/notifications'
  const accountPath = user?.role === 'admin' ? '/admin/account' : '/member/account'
  const initials = getInitials(user?.full_name)

  return (
    <div className="min-h-screen bg-background">
      {/* Sidebar (desktop) */}
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 flex-col border-r bg-card md:flex">
        <div className="flex h-16 items-center border-b px-5">
          <Logo />
        </div>
        <SidebarNav roleLabel={roleLabel} navItems={navItems} />
      </aside>

      {/* Mobile drawer */}
      {mobileNavOpen && (
        <div className="fixed inset-0 z-40 md:hidden">
          <div
            className="absolute inset-0 bg-foreground/40"
            onClick={() => setMobileNavOpen(false)}
            aria-hidden="true"
          />
          <div
            ref={drawerRef}
            tabIndex={-1}
            role="dialog"
            aria-modal="true"
            aria-label={`${roleLabel} navigation`}
            className="absolute inset-y-0 left-0 flex w-72 max-w-[85vw] flex-col border-r bg-card shadow-xl outline-none"
          >
            <div className="flex h-16 items-center justify-between border-b px-5">
              <Logo />
              <Button
                variant="ghost"
                size="sm"
                onClick={() => {
                  setMobileNavOpen(false)
                  menuButtonRef.current?.focus()
                }}
                aria-label="Close navigation"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </Button>
            </div>
            <SidebarNav roleLabel={roleLabel} navItems={navItems} />
          </div>
        </div>
      )}

      {/* Content column */}
      <div className="flex min-h-screen flex-col md:pl-64">
        <header className="sticky top-0 z-20 flex h-16 items-center justify-between gap-4 border-b bg-card/80 px-4 backdrop-blur md:px-8">
          <div className="flex items-center gap-2 md:hidden">
            <button
              ref={menuButtonRef}
              type="button"
              onClick={() => setMobileNavOpen(true)}
              aria-label="Open navigation"
              aria-expanded={mobileNavOpen}
              aria-haspopup="dialog"
              className="flex h-9 w-9 items-center justify-center rounded-md text-muted-foreground transition-colors hover:bg-accent hover:text-accent-foreground"
            >
              <Menu className="h-5 w-5" aria-hidden="true" />
            </button>
            <Logo compact />
          </div>
          <div className="ml-auto flex items-center gap-3">
            <NavLink
              to={notificationsPath}
              className={({ isActive }) =>
                cn(
                  'relative flex h-9 w-9 items-center justify-center rounded-full text-muted-foreground transition-colors hover:bg-accent hover:text-accent-foreground',
                  isActive && 'bg-primary/10 text-primary',
                )
              }
              aria-label={count > 0 ? `Notifications (${count} unread)` : 'Notifications'}
            >
              <Bell className="h-4 w-4" aria-hidden="true" />
              {count > 0 && (
                <span className="absolute -right-0.5 -top-0.5 flex h-4 min-w-[1rem] items-center justify-center rounded-full bg-destructive px-1 text-[10px] font-semibold leading-none text-destructive-foreground">
                  {count > 9 ? '9+' : count}
                </span>
              )}
            </NavLink>
            <NavLink
              to={accountPath}
              aria-label="My account"
              className="flex items-center gap-3 rounded-md p-1 transition-colors hover:bg-accent"
            >
              <div className="hidden text-right sm:block">
                <p className="text-sm font-medium leading-tight">{user?.full_name ?? 'User'}</p>
                <p className="text-xs capitalize text-muted-foreground">{user?.role}</p>
              </div>
              <span
                className="flex h-9 w-9 items-center justify-center rounded-full bg-primary/10 text-sm font-semibold text-primary"
                aria-hidden="true"
              >
                {initials}
              </span>
            </NavLink>
            <Button variant="ghost" size="sm" onClick={handleLogout}>
              <LogOut className="h-4 w-4" aria-hidden="true" />
              <span className="hidden sm:inline">Log out</span>
            </Button>
          </div>
        </header>

        <main className="flex-1 px-4 py-6 md:px-8 md:py-8">
          <Outlet />
        </main>
      </div>
    </div>
  )
}

/**
 * The navigation list itself. Shared by the desktop sidebar and the mobile
 * drawer so the two can never drift out of sync — a link added for one surface
 * is automatically present on the other.
 */
function SidebarNav({ roleLabel, navItems }: DashboardShellProps) {
  return (
    <nav className="flex-1 space-y-1 overflow-y-auto p-3" aria-label={`${roleLabel} sections`}>
      <p className="px-3 pb-2 pt-3 text-xs font-medium uppercase tracking-wider text-muted-foreground">
        {roleLabel}
      </p>
      {navItems.map((item) => (
        <NavLink
          key={item.to}
          to={item.to}
          end={item.end}
          className={({ isActive }) =>
            cn(
              'flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors',
              isActive
                ? 'bg-primary/10 text-primary'
                : 'text-muted-foreground hover:bg-accent hover:text-accent-foreground',
            )
          }
        >
          <item.icon className="h-4 w-4 shrink-0" aria-hidden="true" />
          {item.label}
        </NavLink>
      ))}
    </nav>
  )
}

function getInitials(name?: string): string {
  if (!name) return '?'
  const parts = name.trim().split(/\s+/)
  const first = parts[0]?.[0] ?? ''
  const last = parts.length > 1 ? (parts[parts.length - 1]?.[0] ?? '') : ''
  return (first + last).toUpperCase() || '?'
}
