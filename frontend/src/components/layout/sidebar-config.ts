import { LayoutDashboard, Database, Users, Settings, Crown, Gauge, UserCog, BarChart3, Activity, Bell, History, Compass, HardDrive, Send, Mail, Lock, Shield, Wrench } from 'lucide-react'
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
  { path: '/files', name: '文件存储', icon: HardDrive },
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
  {
    path: '/metrics',
    name: '指标监控',
    icon: Activity,
    children: [
      { path: '/metrics/overview', name: '概览', icon: Gauge },
      { path: '/metrics/dashboards', name: '监控大盘', icon: LayoutDashboard },
      { path: '/metrics/explorer', name: '指标浏览', icon: Compass },
      { path: '/metrics/alerts', name: '告警规则', icon: Bell },
      { path: '/metrics/history', name: '告警历史', icon: History },
    ],
  },
  {
    path: '/notification',
    name: '通知发送',
    icon: Send,
    children: [
      { path: '/notification/email', name: '邮件发送', icon: Mail },
    ],
  },
  {
    path: '/crypto',
    name: '加密工具',
    icon: Lock,
    children: [
      { path: '/crypto/vault', name: '保险库', icon: Shield },
      { path: '/crypto/tools', name: '工具箱', icon: Wrench },
    ],
  },
]