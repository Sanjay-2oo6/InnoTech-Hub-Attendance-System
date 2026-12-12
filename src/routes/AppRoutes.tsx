import { Navigate, Route, Routes } from 'react-router-dom'
import { lazy, Suspense } from 'react'
import { useAuth } from '@/hooks/use-auth'
import { ProtectedRoute } from './ProtectedRoute'
import { RoleRoute } from './RoleRoute'
import { AuthLayout } from '@/layouts/AuthLayout'
import { AdminLayout } from '@/layouts/AdminLayout'
import { MemberLayout } from '@/layouts/MemberLayout'

// Lazy load login page for optimal bundle splitting (Issue #13)
const LoginPage = lazy(() => import('@/pages/LoginPage').then(m => ({ default: m.LoginPage })))

// Admin pages (lazy for code splitting)
const AdminDashboardPage = lazy(() => import('@/pages/admin/AdminDashboardPage').then(m => ({ default: m.AdminDashboardPage })))
const AdminEventsPage = lazy(() => import('@/pages/admin/AdminEventsPage').then(m => ({ default: m.AdminEventsPage })))
const EventCreatePage = lazy(() => import('@/pages/admin/EventCreatePage').then(m => ({ default: m.EventCreatePage })))
const EventDetailPage = lazy(() => import('@/pages/admin/EventDetailPage').then(m => ({ default: m.EventDetailPage })))
const AdminMonitoringPage = lazy(() => import('@/pages/admin/AdminMonitoringPage').then(m => ({ default: m.AdminMonitoringPage })))
const AdminReportingPage = lazy(() => import('@/pages/admin/AdminReportingPage').then(m => ({ default: m.AdminReportingPage })))
const AdminTicketsPage = lazy(() => import('@/pages/admin/AdminTicketsPage').then(m => ({ default: m.AdminTicketsPage })))
const AdminActivityPage = lazy(() => import('@/pages/admin/AdminActivityPage').then(m => ({ default: m.AdminActivityPage })))
const AdminActivityDetailPage = lazy(() => import('@/pages/admin/AdminActivityDetailPage').then(m => ({ default: m.AdminActivityDetailPage })))
const AdminActivityEditPage = lazy(() => import('@/pages/admin/AdminActivityEditPage').then(m => ({ default: m.AdminActivityEditPage })))
const AdminActivityCreatePage = lazy(() => import('@/pages/admin/AdminActivityCreatePage').then(m => ({ default: m.AdminActivityCreatePage })))
const AdminReviewQueuePage = lazy(() => import('@/pages/admin/AdminReviewQueuePage').then(m => ({ default: m.AdminReviewQueuePage })))
const AdminActivityReviewPage = lazy(() => import('@/pages/admin/AdminActivityReviewPage').then(m => ({ default: m.AdminActivityReviewPage })))
const TemplateManagementPage = lazy(() => import('@/pages/admin/TemplateManagementPage').then(m => ({ default: m.TemplateManagementPage })))
const TemplateDetailPage = lazy(() => import('@/pages/admin/TemplateDetailPage').then(m => ({ default: m.TemplateDetailPage })))
const TemplateCreatePage = lazy(() => import('@/pages/admin/TemplateCreatePage').then(m => ({ default: m.TemplateCreatePage })))
const TemplateEditPage = lazy(() => import('@/pages/admin/TemplateEditPage').then(m => ({ default: m.TemplateEditPage })))
const ApplyTemplatePage = lazy(() => import('@/pages/admin/ApplyTemplatePage').then(m => ({ default: m.ApplyTemplatePage })))
const ActivityReportsPage = lazy(() => import('@/pages/admin/ActivityReportsPage').then(m => ({ default: m.ActivityReportsPage })))
const AdminReportingHubPage = lazy(() => import('@/pages/admin/AdminReportingHubPage').then(m => ({ default: m.AdminReportingHubPage })))
const AdminBlocksPage = lazy(() => import('@/pages/admin/AdminBlocksPage').then(m => ({ default: m.AdminBlocksPage })))
const AdminUsersPage = lazy(() => import('@/pages/admin/AdminUsersPage').then(m => ({ default: m.AdminUsersPage })))

// Member pages (eager imports for offline support)
// NOTE: import each page from its own module, never from the '@/pages/member'
// barrel — a barrel import pulls every member page into a single chunk, which
// silently defeats per-route code splitting.
import { MemberDashboardPage } from '@/pages/member/MemberDashboardPage'
import { MemberEventsPage } from '@/pages/member/MemberEventsPage'
import { MemberCheckInPage } from '@/pages/member/MemberCheckInPage'
import { MemberAttendanceHistoryPage } from '@/pages/member/MemberAttendanceHistoryPage'
import { MemberActivityPage } from '@/pages/member/MemberActivityPage'
import { MemberActivityDashboardPage } from '@/pages/member/MemberActivityDashboardPage'
import { MemberAssignmentDetailPage } from '@/pages/member/MemberAssignmentDetailPage'
import { MemberActivityHistoryPage } from '@/pages/member/MemberActivityHistoryPage'
import { MemberEmergencyRequestPage } from '@/pages/member/MemberEmergencyRequestPage'
import { EvidenceCapture } from '@/pages/member/evidence/EvidenceCapture'
import { MemberActivitySubmitPage } from '@/pages/member/MemberActivitySubmitPage'

// Shared pages (lazy for code splitting)
import { NotificationsPage } from '@/pages/NotificationsPage'
const AccountPage = lazy(() => import('@/pages/AccountPage').then(m => ({ default: m.AccountPage })))
const NotFoundPage = lazy(() => import('@/pages/NotFoundPage').then(m => ({ default: m.NotFoundPage })))
const UnauthorizedPage = lazy(() => import('@/pages/UnauthorizedPage').then(m => ({ default: m.UnauthorizedPage })))

/** Loading fallback component for Suspense boundaries */
function LoadingFallback() {
  return <div className="flex items-center justify-center min-h-screen"><div className="text-lg">Loading...</div></div>
}

/** Send the user from "/" to the dashboard appropriate for their role. */
function HomeRedirect() {
  const { status, user } = useAuth()
  if (status === 'loading') return null
  if (!user) return <Navigate to="/login" replace />
  return <Navigate to={user.role === 'admin' ? '/admin' : '/member'} replace />
}

/**
 * Central route table (frontend_routing.md): public/auth, protected admin,
 * protected member, plus shared error routes.
 *
 * Admin and login pages are lazy-loaded for optimal bundle splitting (Issue #13).
 * Member pages are eagerly imported for offline support (Phase 4).
 */
export function AppRoutes() {
  return (
    <Suspense fallback={<LoadingFallback />}>
      <Routes>
        <Route path="/" element={<HomeRedirect />} />

        {/* Public / authentication */}
        <Route element={<AuthLayout />}>
          <Route path="/login" element={<LoginPage />} />
        </Route>

        {/* Protected — administrator */}
        <Route element={<ProtectedRoute />}>
          <Route element={<RoleRoute allow={['admin']} />}>
            <Route element={<AdminLayout />}>
              <Route path="/admin" element={<AdminDashboardPage />} />
              <Route path="/admin/events" element={<AdminEventsPage />} />
              <Route path="/admin/events/new" element={<EventCreatePage />} />
              <Route path="/admin/events/:id" element={<EventDetailPage />} />
              <Route path="/admin/events/:eventId/monitoring" element={<AdminMonitoringPage />} />
              <Route path="/admin/events/:eventId/report" element={<AdminReportingPage />} />
              <Route path="/admin/events/:eventId/tickets" element={<AdminTicketsPage />} />
              <Route path="/admin/activities" element={<AdminActivityPage />} />
              <Route path="/admin/activities/new" element={<AdminActivityCreatePage />} />
              <Route path="/admin/activities/:id" element={<AdminActivityDetailPage />} />
              <Route path="/admin/activities/:id/edit" element={<AdminActivityEditPage />} />
              <Route path="/admin/review-queue" element={<AdminReviewQueuePage />} />
              <Route path="/admin/submissions/:assignmentId/review" element={<AdminActivityReviewPage />} />
              <Route path="/admin/templates" element={<TemplateManagementPage />} />
              <Route path="/admin/templates/create" element={<TemplateCreatePage />} />
              <Route path="/admin/templates/:templateId" element={<TemplateDetailPage />} />
              <Route path="/admin/templates/:templateId/edit" element={<TemplateEditPage />} />
              <Route path="/admin/templates/:templateId/apply" element={<ApplyTemplatePage />} />
              <Route path="/admin/reports" element={<ActivityReportsPage />} />
              <Route path="/admin/reporting" element={<AdminReportingHubPage />} />
              <Route path="/admin/blocks" element={<AdminBlocksPage />} />
              <Route path="/admin/users" element={<AdminUsersPage />} />
              <Route path="/admin/notifications" element={<NotificationsPage />} />
              <Route path="/admin/account" element={<AccountPage />} />
            </Route>
          </Route>

          {/* Protected — member */}
          <Route element={<RoleRoute allow={['member']} />}>
            <Route element={<MemberLayout />}>
              <Route path="/member" element={<MemberDashboardPage />} />
              <Route path="/member/events" element={<MemberEventsPage />} />
              <Route path="/member/check-in/:eventId" element={<MemberCheckInPage />} />
              <Route path="/member/attendance" element={<MemberAttendanceHistoryPage />} />
              <Route path="/member/emergency-request" element={<MemberEmergencyRequestPage />} />
              <Route path="/member/activities" element={<MemberActivityPage />} />
              <Route path="/member/history" element={<MemberActivityHistoryPage />} />
              <Route path="/member/assignments/:assignmentId/evidence" element={<EvidenceCapture />} />
              <Route path="/member/assignments/:assignmentId/submit" element={<MemberActivitySubmitPage />} />
              <Route path="/member/assignments/:assignmentId" element={<MemberAssignmentDetailPage />} />
              <Route path="/member/assignments" element={<MemberActivityDashboardPage />} />
              <Route path="/member/notifications" element={<NotificationsPage />} />
              <Route path="/member/account" element={<AccountPage />} />
            </Route>
          </Route>
        </Route>

        {/* Error routes */}
        <Route path="/unauthorized" element={<UnauthorizedPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Routes>
    </Suspense>
  )
}


