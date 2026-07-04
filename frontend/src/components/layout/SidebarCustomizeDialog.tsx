import {
  DndContext,
  closestCenter,
  PointerSensor,
  useSensor,
  useSensors,
  type DragEndEvent,
} from '@dnd-kit/core';
import {
  SortableContext,
  useSortable,
  verticalListSortingStrategy,
  arrayMove,
} from '@dnd-kit/sortable';
import { CSS } from '@dnd-kit/utilities';
import { GripVertical, Eye, EyeOff, RotateCcw } from 'lucide-react';
import { Dialog, DialogContent, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { useSidebarStore } from '@/stores/sidebar';
import type { NavItem } from './sidebar-config';

interface SidebarCustomizeDialogProps {
  open: boolean;
  onClose: () => void;
  items: NavItem[];
}

export function SidebarCustomizeDialog({ open, onClose, items }: SidebarCustomizeDialogProps) {
  const { order, hidden, setOrder, toggleHidden, reset } = useSidebarStore();

  // 按 store 的 order 排序；不在 order 中的追加到末尾
  const sortedItems: NavItem[] = [...items].sort((a, b) => {
    const ai = order.indexOf(a.path);
    const bi = order.indexOf(b.path);
    if (ai === -1 && bi === -1) return 0;
    if (ai === -1) return 1;
    if (bi === -1) return -1;
    return ai - bi;
  });

  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 4 } })
  );

  const handleDragEnd = (e: DragEndEvent) => {
    const { active, over } = e;
    if (!over || active.id === over.id) return;
    const oldIndex = sortedItems.findIndex((i) => i.path === active.id);
    const newIndex = sortedItems.findIndex((i) => i.path === over.id);
    if (oldIndex === -1 || newIndex === -1) return;
    const newOrder = arrayMove(sortedItems, oldIndex, newIndex).map((i) => i.path);
    setOrder(newOrder);
  };

  const visibleCount = sortedItems.filter((i) => !hidden.includes(i.path)).length;

  const handleReset = () => {
    reset();
  };

  return (
    <Dialog open={open} onOpenChange={(v) => !v && onClose()}>
      <DialogContent className="sm:max-w-md">
        <DialogHeader>
          <DialogTitle>自定义导航栏</DialogTitle>
        </DialogHeader>

        <p className="text-xs text-[var(--muted-foreground)] -mt-1">
          拖拽调整顺序，点击眼睛切换显示
        </p>

        <DndContext sensors={sensors} collisionDetection={closestCenter} onDragEnd={handleDragEnd}>
          <SortableContext
            items={sortedItems.map((i) => i.path)}
            strategy={verticalListSortingStrategy}
          >
            <div className="space-y-1">
              {sortedItems.map((item) => (
                <SortableRow
                  key={item.path}
                  item={item}
                  isHidden={hidden.includes(item.path)}
                  canHide={visibleCount > 1 || hidden.includes(item.path)}
                  onToggleHidden={() => toggleHidden(item.path)}
                />
              ))}
            </div>
          </SortableContext>
        </DndContext>

        <div className="flex items-center justify-between pt-2">
          <Button variant="ghost" size="sm" onClick={handleReset}>
            <RotateCcw className="mr-1 h-3.5 w-3.5" /> 重置默认
          </Button>
          <Button size="sm" onClick={onClose}>完成</Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}

// ============================================================
// 可排序行
// ============================================================

function SortableRow({
  item,
  isHidden,
  canHide,
  onToggleHidden,
}: {
  item: NavItem;
  isHidden: boolean;
  canHide: boolean;
  onToggleHidden: () => void;
}) {
  const { attributes, listeners, setNodeRef, transform, transition, isDragging } = useSortable({
    id: item.path,
  });

  return (
    <div
      ref={setNodeRef}
      style={{
        transform: CSS.Transform.toString(transform),
        transition,
        zIndex: isDragging ? 10 : undefined,
        opacity: isDragging ? 0.8 : undefined,
      }}
      className={`flex items-center gap-2 rounded-lg border border-[var(--border)] px-3 py-2 transition-colors ${
        isDragging ? 'shadow-lg border-[var(--primary)]' : 'hover:border-[var(--muted-foreground)]/40'
      } ${isHidden ? 'opacity-40' : ''}`}
    >
      {/* 拖拽手柄 */}
      <button
        type="button"
        className="cursor-grab text-[var(--muted-foreground)] hover:text-[var(--foreground)] active:cursor-grabbing touch-none"
        {...attributes}
        {...listeners}
      >
        <GripVertical className="h-4 w-4" />
      </button>

      {/* 图标 + 名称 */}
      <item.icon className="h-4 w-4 shrink-0 text-[var(--muted-foreground)]" />
      <span className="flex-1 text-sm truncate">{item.name}</span>
      {item.children && (
        <span className="text-xs text-[var(--muted-foreground)]">{item.children.length} 项</span>
      )}

      {/* 可见性切换 */}
      <button
        type="button"
        disabled={!canHide}
        onClick={onToggleHidden}
        className="rounded p-1 text-[var(--muted-foreground)] transition-colors hover:text-[var(--foreground)] disabled:opacity-30 disabled:cursor-not-allowed"
      >
        {isHidden ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
      </button>
    </div>
  );
}
