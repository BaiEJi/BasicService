import { create } from 'zustand';

type ThemeMode = 'dark' | 'light';

interface ThemeState {
  mode: ThemeMode;
  toggle: () => void;
  setMode: (mode: ThemeMode) => void;
}

// 深色为默认根（index.css 中 :root 即深色）。
// 切到浅色时给 <html> 加 .light 类覆盖 token。
const storedMode =
  (typeof window !== 'undefined' && localStorage.getItem('theme') as ThemeMode | null) || 'dark';
if (typeof window !== 'undefined') {
  document.documentElement.classList.toggle('light', storedMode === 'light');
}

/** 切换主题时临时启用全局 transition，让颜色平滑过渡而非瞬间跳变。 */
let transitionTimer: ReturnType<typeof setTimeout> | undefined;
function withTransition(fn: () => void) {
  const root = document.documentElement;
  root.classList.add('theme-transitioning');
  fn();
  // 清除上一次的计时器（应对快速连续切换），200ms 后移除（略大于 transition 的 150ms）
  if (transitionTimer) clearTimeout(transitionTimer);
  transitionTimer = setTimeout(() => root.classList.remove('theme-transitioning'), 200);
}

export const useThemeStore = create<ThemeState>((set) => ({
  mode: storedMode,
  toggle: () =>
    set((s) => {
      const next: ThemeMode = s.mode === 'dark' ? 'light' : 'dark';
      withTransition(() => {
        localStorage.setItem('theme', next);
        document.documentElement.classList.toggle('light', next === 'light');
      });
      return { mode: next };
    }),
  setMode: (mode) => {
    withTransition(() => {
      localStorage.setItem('theme', mode);
      document.documentElement.classList.toggle('light', mode === 'light');
    });
    set({ mode });
  },
}));
