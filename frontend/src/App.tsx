import { lazy, useEffect } from 'react'
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import AppShell from '@/components/layout/AppShell'
import Login from '@/pages/Login'
import { useAuthStore } from '@/stores/auth'
import { useMe } from '@/hooks/queries'

const Dashboard = lazy(() => import('@/pages/Dashboard'))
const KvStore = lazy(() => import('@/pages/KvStore'))
const SpaceDetail = lazy(() => import('@/pages/SpaceDetail'))
const Files = lazy(() => import('@/pages/Files'))
const Settings = lazy(() => import('@/pages/Settings'))
const Users = lazy(() => import('@/pages/Users'))
const CrownFlowOverview = lazy(() => import('@/pages/crownflow/Overview'))
const CrownFlowMembers = lazy(() => import('@/pages/crownflow/Members'))
const CrownFlowMemberDetail = lazy(() => import('@/pages/crownflow/MemberDetail'))
const CrownFlowStatistics = lazy(() => import('@/pages/crownflow/Statistics'))
const CrownFlowSettings = lazy(() => import('@/pages/crownflow/Settings'))
const MetricsOverview = lazy(() => import('@/pages/metrics/Overview'))
const MetricsDashboards = lazy(() => import('@/pages/metrics/Dashboards'))
const MetricsDashboardView = lazy(() => import('@/pages/metrics/DashboardView'))
const MetricsExplorer = lazy(() => import('@/pages/metrics/Explorer'))
const MetricsAlerts = lazy(() => import('@/pages/metrics/Alerts'))
const MetricsHistory = lazy(() => import('@/pages/metrics/History'))
const NotificationEmail = lazy(() => import('@/pages/notification/Email'))
const CryptoVault = lazy(() => import('@/pages/crypto/Vault'))
const CryptoTools = lazy(() => import('@/pages/crypto/Tools'))

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 5_000,
      refetchOnWindowFocus: false,
      retry: 1,
    },
  },
})

function AdminRoute({ children }: { children: React.ReactNode }) {
  const user = useAuthStore((s) => s.user);
  // user 未加载时显示 loading，避免非 admin 闪现页面
  if (!user) {
    return <PageLoader />;
  }
  if (user.role !== 'admin') {
    return <Navigate to="/dashboard" replace />;
  }
  return <>{children}</>;
}

function PrivateRoute({ children }: { children: React.ReactNode }) {
  const token = useAuthStore((s) => s.token)
  return token ? <>{children}</> : <Navigate to="/login" replace />
}

function PageLoader() {
  return (
    <div className="flex items-center justify-center min-h-screen">
      <div className="h-8 w-8 animate-spin rounded-full border-4 border-[var(--primary)] border-t-transparent" />
    </div>
  )
}

/** 在已认证态下用 useMe 拉取并同步当前用户到 auth store，刷新后也能恢复。 */
function UserHydrator({ children }: { children: React.ReactNode }) {
  const token = useAuthStore((s) => s.token)
  const setUser = useAuthStore((s) => s.setUser)
  const { data: me } = useMe()
  useEffect(() => {
    if (me) setUser(me)
  }, [me, setUser])
  // token 不存在时不渲染子树（PrivateRoute 已处理），这里仅做 hydration
  void token
  return <>{children}</>
}

function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route
            path="/*"
            element={
              <PrivateRoute>
                <UserHydrator>
                  <Routes>
                    <Route path="/" element={<Navigate to="/dashboard" replace />} />
                    <Route element={<AppShell />}>
                      <Route path="/dashboard" element={<Dashboard />} />
                      <Route path="/kvstore" element={<KvStore />} />
                      <Route path="/kvstore/:sid" element={<SpaceDetail />} />
                      <Route path="/files" element={<Files />} />
                      <Route path="/settings" element={<Settings />} />
                      <Route path="/users" element={<AdminRoute><Users /></AdminRoute>} />
                      <Route path="/crownflow/overview" element={<CrownFlowOverview />} />
                      <Route path="/crownflow/members" element={<CrownFlowMembers />} />
                      <Route path="/crownflow/members/:id" element={<CrownFlowMemberDetail />} />
                      <Route path="/crownflow/statistics" element={<CrownFlowStatistics />} />
                      <Route path="/crownflow/settings" element={<CrownFlowSettings />} />
                      <Route path="/metrics/overview" element={<MetricsOverview />} />
                      <Route path="/metrics/dashboards" element={<MetricsDashboards />} />
                      <Route path="/metrics/dashboards/:id" element={<MetricsDashboardView />} />
                      <Route path="/metrics/explorer" element={<MetricsExplorer />} />
                      <Route path="/metrics/alerts" element={<MetricsAlerts />} />
                      <Route path="/metrics/history" element={<MetricsHistory />} />
                      <Route path="/notification/email" element={<NotificationEmail />} />
                      <Route path="/crypto/vault" element={<CryptoVault />} />
                      <Route path="/crypto/tools" element={<CryptoTools />} />
                    </Route>
                  </Routes>
                </UserHydrator>
              </PrivateRoute>
            }
          />
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  )
}

export default App
