import { create } from 'zustand';

const ORDER_KEY = 'sidebar-order';
const HIDDEN_KEY = 'sidebar-hidden';

interface SidebarState {
  /** 最外层导航项的 path 排列顺序。 */
  order: string[];
  /** 被隐藏的最外层 path 列表。 */
  hidden: string[];
  /** 设置新的排序。 */
  setOrder: (order: string[]) => void;
  /** 切换某个 path 的可见性。 */
  toggleHidden: (path: string) => void;
  /** 重置为默认（清空存储，恢复 navItems 原始顺序）。 */
  reset: () => void;
}

function loadOrder(): string[] {
  try {
    const raw = localStorage.getItem(ORDER_KEY);
    if (raw) return JSON.parse(raw);
  } catch { /* ignore */ }
  return [];
}

function loadHidden(): string[] {
  try {
    const raw = localStorage.getItem(HIDDEN_KEY);
    if (raw) return JSON.parse(raw);
  } catch { /* ignore */ }
  return [];
}

export const useSidebarStore = create<SidebarState>((set) => ({
  order: loadOrder(),
  hidden: loadHidden(),

  setOrder: (order) => {
    localStorage.setItem(ORDER_KEY, JSON.stringify(order));
    set({ order });
  },

  toggleHidden: (path) => {
    set((state) => {
      const hidden = state.hidden.includes(path)
        ? state.hidden.filter((p) => p !== path)
        : [...state.hidden, path];
      localStorage.setItem(HIDDEN_KEY, JSON.stringify(hidden));
      return { hidden };
    });
  },

  reset: () => {
    localStorage.removeItem(ORDER_KEY);
    localStorage.removeItem(HIDDEN_KEY);
    set({ order: [], hidden: [] });
  },
}));
