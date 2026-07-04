import { LayoutDashboard, Database, Users, Settings, Crown, Gauge, UserCog, BarChart3 } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'

export interface NavItem {
  path: string
  name: string
  icon: LucideIcon
  adminOnly?: boolean
  children?: NavItem[]
}

export const navItems: NavItem[] = [
  { path: '/dashboard', name: 'Dashboard', icon: LayoutDashboard },
  { path: '/kvstore', name: 'KV存储', icon: Database },
  { path: '/users', name: '用户管理', icon: Users, adminOnly: true },
  { path: '/settings', name: '设置', icon: Settings },
  {
    path: '/crownflow',
    name: 'CrownFlow',
    icon: Crown,
    children: [
      { path: '/crownflow/overview', name: '概览', icon: Gauge },
      { path: '/crownflow/members', name: '会员管理', icon: UserCog },
      { path: '/crownflow/statistics', name: '统计图表', icon: BarChart3 },
      { path: '/crownflow/settings', name: '设置', icon: Settings },
    ],
  },
]