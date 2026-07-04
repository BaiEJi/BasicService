import React, { useState, useRef, useCallback, useMemo } from 'react'
import { useNavigate, useLocation, Outlet } from 'react-router-dom'
import { LogOut, PanelLeftClose, PanelLeftOpen, GripVertical, ChevronDown, Settings2 } from 'lucide-react'
import { useAuthStore } from '@/stores/auth'
import { useSidebarStore } from '@/stores/sidebar'
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from '@/components/ui/alert-dialog'
import { navItems } from './sidebar-config'
import { ThemeToggle } from '@/components/ui/theme-toggle'
import { SidebarCustomizeDialog } from './SidebarCustomizeDialog'

const SIDEBAR_MIN = 200
const SIDEBAR_MAX = 320
const SIDEBAR_DEFAULT = 240
const COLLAPSED_WIDTH = 56
const STORAGE_KEY = 'sidebar-width'
const COLLAPSED_KEY = 'sidebar-collapsed'

/**
 * 应用外壳：可折叠 + 可拖动缩放的 sidebar + header + content。
 *
 * - 折叠：点击 header 的折叠按钮，sidebar 缩为图标条（56px）。
 * - 拖动：sidebar 右边缘有拖拽条，鼠标拖动调整宽度（200-320px）。
 * - 持久化：宽度和折叠状态存 localStorage。
 * - 动画：width 用 CSS transition 平滑过渡（拖动时临时禁用 transition 保证跟手）。
 */
const AppShell: React.FC = () => {
  const navigate = useNavigate()
  const location = useLocation()
  const { logout } = useAuthStore()
  const user = useAuthStore((state) => state.user)
  const [logoutDialogOpen, setLogoutDialogOpen] = useState(false)

  // 侧边栏状态
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem(COLLAPSED_KEY) === 'true')
  const [width, setWidth] = useState(() => {
    const stored = Number(localStorage.getItem(STORAGE_KEY))
    return stored || SIDEBAR_DEFAULT
  })
  const [isDragging, setIsDragging] = useState(false)
  const draggingRef = useRef(false)

  // 侧边栏自定义
  const [customizeOpen, setCustomizeOpen] = useState(false)
  const { order: sidebarOrder, hidden: sidebarHidden } = useSidebarStore()

  // 子列表展开状态：自动展开当前路由匹配的分组
  const [expandedGroups, setExpandedGroups] = useState<Set<string>>(() => {
    for (const item of navItems) {
      if (item.children?.some((c) => location.pathname.startsWith(c.path))) {
        return new Set([item.path])
      }
    }
    return new Set()
  })

  const toggleGroup = (path: string) => {
    setExpandedGroups((prev) => {
      const next = new Set(prev)
      if (next.has(path)) next.delete(path)
      else next.add(path)
      return next
    })
  }

  // 拖动逻辑
  const startDrag = useCallback((e: React.MouseEvent) => {
    if (collapsed) return
    e.preventDefault()
    setIsDragging(true)
    draggingRef.current = true

    const onMove = (ev: MouseEvent) => {
      if (!draggingRef.current) return
      const newWidth = Math.min(SIDEBAR_MAX, Math.max(SIDEBAR_MIN, ev.clientX))
      setWidth(newWidth)
    }
    const onUp = () => {
      draggingRef.current = false
      setIsDragging(false)
      document.removeEventListener('mousemove', onMove)
      document.removeEventListener('mouseup', onUp)
      // 存最终宽度
      setWidth((w) => {
        localStorage.setItem(STORAGE_KEY, String(w))
        return w
      })
    }
    document.addEventListener('mousemove', onMove)
    document.addEventListener('mouseup', onUp)
  }, [collapsed])

  const toggleCollapse = () => {
    setCollapsed((c) => {
      const next = !c
      localStorage.setItem(COLLAPSED_KEY, String(next))
      return next
    })
  }

  // 先按 store 的 order 重排序 + 过滤 hidden，再叠加 adminOnly 过滤
  const filteredNavItems = useMemo(() => {
    // 按 sidebarOrder 排序；不在 order 中的追加到末尾
    const ordered = [...navItems].sort((a, b) => {
      const ai = sidebarOrder.indexOf(a.path);
      const bi = sidebarOrder.indexOf(b.path);
      if (ai === -1 && bi === -1) return 0;
      if (ai === -1) return 1;
      if (bi === -1) return -1;
      return ai - bi;
    });
    return ordered.filter(
      (item) =>
        !sidebarHidden.includes(item.path) &&
        (!item.adminOnly || user?.role === 'admin')
    );
  }, [sidebarOrder, sidebarHidden, user?.role])

  const getPageTitle = () => {
    for (const item of filteredNavItems) {
      if (item.children) {
        const child = item.children.find((c) =>
          location.pathname.startsWith(c.path)
        )
        if (child) return child.name
      }
      if (location.pathname.startsWith(item.path)) {
        return item.name
      }
    }
    return 'BasicServices'
  }

  const handleLogout = () => {
    logout()
    navigate('/login')
    setLogoutDialogOpen(false)
  }

  const sidebarWidth = collapsed ? COLLAPSED_WIDTH : width

  return (
    <div className="flex h-screen overflow-hidden bg-[var(--background)]">
      {/* Sidebar */}
      <aside
        className="relative flex shrink-0 flex-col border-r border-[var(--border)] bg-[var(--card)]"
        style={{
          width: sidebarWidth,
          transition: isDragging ? 'none' : 'width 0.2s cubic-bezier(0.4, 0, 0.2, 1)',
        }}
      >
        {/* Logo / 折叠按钮 */}
        <div className="flex h-14 items-center border-b border-[var(--border)] px-4 shrink-0">
          {!collapsed && (
            <span className="text-[15px] font-semibold tracking-tight truncate">
              BasicServices
            </span>
          )}
          <button
            type="button"
            onClick={toggleCollapse}
            className="ml-auto flex h-7 w-7 items-center justify-center rounded-md text-[var(--muted-foreground)] transition-colors hover:bg-[var(--accent)] hover:text-[var(--foreground)] shrink-0"
            aria-label={collapsed ? '展开侧边栏' : '折叠侧边栏'}
          >
            {collapsed ? <PanelLeftOpen className="h-4 w-4" /> : <PanelLeftClose className="h-4 w-4" />}
          </button>
        </div>

        {/* Nav */}
        <nav className="flex-1 space-y-1 p-2 overflow-y-auto overflow-x-hidden">
          {filteredNavItems.map((item) => {
            if (item.children) {
              const isExpanded = expandedGroups.has(item.path)
              const hasActiveChild = item.children.some((c) =>
                location.pathname.startsWith(c.path)
              )
              return (
                <div key={item.path} className="space-y-1">
                  <button
                    type="button"
                    onClick={() =>
                      collapsed
                        ? navigate(item.children![0].path)
                        : toggleGroup(item.path)
                    }
                    title={collapsed ? item.name : undefined}
                    className={`flex w-full items-center rounded-md py-2 text-sm transition-colors ${
                      collapsed ? 'justify-center px-0' : 'gap-3 px-3'
                    } ${
                      hasActiveChild
                        ? 'bg-[var(--accent)] text-[var(--accent-foreground)]'
                        : 'text-[var(--muted-foreground)] hover:bg-[var(--accent)]/50 hover:text-[var(--foreground)]'
                    }`}
                  >
                    <item.icon className="h-[18px] w-[18px] shrink-0" />
                    {!collapsed && (
                      <>
                        <span className="truncate flex-1 text-left">{item.name}</span>
                        <ChevronDown
                          className={`h-4 w-4 shrink-0 transition-transform ${isExpanded ? '' : '-rotate-90'}`}
                        />
                      </>
                    )}
                  </button>
                  {!collapsed &&
                    isExpanded &&
                    item.children.map((child) => {
                      const childActive = location.pathname.startsWith(child.path)
                      return (
                        <button
                          key={child.path}
                          type="button"
                          onClick={() => navigate(child.path)}
                          className={`flex w-full items-center gap-3 rounded-md py-1.5 pl-10 pr-3 text-[13px] transition-colors ${
                            childActive
                              ? 'bg-[var(--accent)] text-[var(--accent-foreground)]'
                              : 'text-[var(--muted-foreground)] hover:bg-[var(--accent)]/50 hover:text-[var(--foreground)]'
                          }`}
                        >
                          <child.icon className="h-4 w-4 shrink-0" />
                          <span className="truncate">{child.name}</span>
                        </button>
                      )
                    })}
                </div>
              )
            }

            const isActive = location.pathname.startsWith(item.path)
            return (
              <button
                key={item.path}
                type="button"
                onClick={() => navigate(item.path)}
                title={collapsed ? item.name : undefined}
                className={`flex w-full items-center rounded-md py-2 text-sm transition-colors ${
                  collapsed ? 'justify-center px-0' : 'gap-3 px-3'
                } ${
                  isActive
                    ? 'bg-[var(--accent)] text-[var(--accent-foreground)]'
                    : 'text-[var(--muted-foreground)] hover:bg-[var(--accent)]/50 hover:text-[var(--foreground)]'
                }`}
              >
                <item.icon className="h-[18px] w-[18px] shrink-0" />
                {!collapsed && <span className="truncate">{item.name}</span>}
              </button>
            )
          })}
        </nav>

        {/* 自定义导航按钮 */}
        <div className="shrink-0 border-t border-[var(--border)] p-2">
          <button
            type="button"
            onClick={() => setCustomizeOpen(true)}
            title={collapsed ? '自定义导航' : undefined}
            className={`flex w-full items-center rounded-md py-2 text-sm transition-colors ${
              collapsed ? 'justify-center px-0' : 'gap-3 px-3'
            } text-[var(--muted-foreground)] hover:bg-[var(--accent)]/50 hover:text-[var(--foreground)]`}
          >
            <Settings2 className="h-[18px] w-[18px] shrink-0" />
            {!collapsed && <span>自定义导航</span>}
          </button>
        </div>

        {/* 拖拽条（折叠时不显示） */}
        {!collapsed && (
          <div
            onMouseDown={startDrag}
            className="absolute top-0 right-0 h-full w-1.5 cursor-col-resize group"
            style={{ touchAction: 'none' }}
          >
            <div
              className={`h-full w-px transition-colors ${
                isDragging ? 'bg-[var(--primary)]' : 'group-hover:bg-[var(--primary)]/50 bg-transparent'
              }`}
            />
            <GripVertical
              className={`absolute top-1/2 right-[-6px] h-3 w-3 -translate-y-1/2 rotate-90 text-[var(--muted-foreground)] transition-opacity ${
                isDragging ? 'opacity-100' : 'opacity-0 group-hover:opacity-60'
              }`}
            />
          </div>
        )}
      </aside>

      {/* 主区域 */}
      <div className="flex flex-1 flex-col overflow-hidden">
        {/* Header */}
        <header className="flex h-14 shrink-0 items-center justify-between border-b border-[var(--border)] px-6">
          <h2 className="text-[15px] font-medium text-[var(--foreground)]">
            {getPageTitle()}
          </h2>
          <div className="flex items-center gap-2">
            <ThemeToggle />
            <AlertDialog
              open={logoutDialogOpen}
              onOpenChange={setLogoutDialogOpen}
            >
              <AlertDialogTrigger asChild>
                <button
                  className="flex h-8 w-8 items-center justify-center rounded-md text-[var(--muted-foreground)] transition-colors hover:bg-[var(--accent)] hover:text-[var(--foreground)]"
                  aria-label="退出登录"
                >
                  <LogOut className="h-[18px] w-[18px]" />
                </button>
              </AlertDialogTrigger>
              <AlertDialogContent>
                <AlertDialogHeader>
                  <AlertDialogTitle>确认退出登录?</AlertDialogTitle>
                  <AlertDialogDescription>
                    将清除当前会话，需要重新登录。
                  </AlertDialogDescription>
                </AlertDialogHeader>
                <AlertDialogFooter>
                  <AlertDialogCancel>取消</AlertDialogCancel>
                  <AlertDialogAction onClick={handleLogout}>
                    确认
                  </AlertDialogAction>
                </AlertDialogFooter>
              </AlertDialogContent>
            </AlertDialog>
          </div>
        </header>

        {/* Content */}
        <main className="flex-1 overflow-auto p-6">
          <React.Suspense
            fallback={
              <div className="flex items-center justify-center h-full min-h-[200px]">
                <div className="h-6 w-6 animate-spin rounded-full border-2 border-[var(--primary)] border-t-transparent" />
              </div>
            }
          >
            <Outlet />
          </React.Suspense>
        </main>
      </div>

      {/* 侧边栏自定义弹窗 */}
      <SidebarCustomizeDialog
        open={customizeOpen}
        onClose={() => setCustomizeOpen(false)}
        items={navItems}
      />
    </div>
  )
}

export default AppShell
