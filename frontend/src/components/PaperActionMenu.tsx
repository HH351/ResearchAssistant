import { useState, useRef, useEffect } from 'react';
import { createPortal } from 'react-dom';
import { MoreVertical, Pencil, Trash2, X } from 'lucide-react';

interface PaperActionMenuProps {
  paperId: string;
  paperTitle: string;
  onRename: (paperId: string, newTitle: string) => Promise<void>;
  onDelete: (paperId: string) => Promise<void>;
}

export default function PaperActionMenu({
  paperId,
  paperTitle,
  onRename,
  onDelete
}: PaperActionMenuProps) {
  const [isMenuOpen, setIsMenuOpen] = useState(false);
  const [isRenameDialogOpen, setIsRenameDialogOpen] = useState(false);
  const [isDeleteDialogOpen, setIsDeleteDialogOpen] = useState(false);
  const [newTitle, setNewTitle] = useState(paperTitle);
  const [isLoading, setIsLoading] = useState(false);

  const menuRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  // 点击外部关闭菜单
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(event.target as Node)) {
        setIsMenuOpen(false);
      }
    };

    if (isMenuOpen) {
      document.addEventListener('mousedown', handleClickOutside);
    }
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, [isMenuOpen]);

  // 打开重命名对话框时聚焦输入框
  useEffect(() => {
    if (isRenameDialogOpen && inputRef.current) {
      inputRef.current.focus();
      inputRef.current.select();
    }
  }, [isRenameDialogOpen]);

  const handleMenuClick = (e: React.MouseEvent) => {
    e.stopPropagation();
    setIsMenuOpen(!isMenuOpen);
  };

  const handleRenameClick = (e: React.MouseEvent) => {
    e.stopPropagation();
    setNewTitle(paperTitle);
    setIsRenameDialogOpen(true);
    setIsMenuOpen(false);
  };

  const handleDeleteClick = (e: React.MouseEvent) => {
    e.stopPropagation();
    setIsDeleteDialogOpen(true);
    setIsMenuOpen(false);
  };

  const handleRenameSubmit = async () => {
    if (!newTitle.trim() || newTitle.trim() === paperTitle) {
      setIsRenameDialogOpen(false);
      return;
    }

    setIsLoading(true);
    try {
      await onRename(paperId, newTitle.trim());
      setIsRenameDialogOpen(false);
    } catch (error) {
      console.error('重命名失败:', error);
    } finally {
      setIsLoading(false);
    }
  };

  const handleDeleteConfirm = async () => {
    setIsLoading(true);
    try {
      await onDelete(paperId);
      setIsDeleteDialogOpen(false);
    } catch (error) {
      console.error('删除失败:', error);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <>
      {/* 菜单按钮 */}
      <div className="relative" ref={menuRef}>
        <button
          onClick={handleMenuClick}
          className="p-1.5 rounded-lg text-zinc-500 hover:text-zinc-300 hover:bg-dark-hover transition-all opacity-0 group-hover:opacity-100"
          title="更多操作"
        >
          <MoreVertical className="w-4 h-4" />
        </button>

        {/* 下拉菜单 */}
        {isMenuOpen && (
          <div className="absolute right-0 top-full mt-1 w-32 bg-dark-elevated border border-dark-border-subtle rounded-lg shadow-dark-lg z-50 py-1">
            <button
              onClick={handleRenameClick}
              className="w-full flex items-center gap-2 px-3 py-2 text-sm text-zinc-300 hover:bg-dark-hover transition-colors"
            >
              <Pencil className="w-3.5 h-3.5" />
              <span>重命名</span>
            </button>
            <button
              onClick={handleDeleteClick}
              className="w-full flex items-center gap-2 px-3 py-2 text-sm text-red-400 hover:bg-dark-hover transition-colors"
            >
              <Trash2 className="w-3.5 h-3.5" />
              <span>删除</span>
            </button>
          </div>
        )}
      </div>

      {/* 重命名对话框 - 使用 Portal 渲染到 body，避免父元素布局影响 */}
      {isRenameDialogOpen && createPortal(
        <div
          className="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center z-[100]"
          onClick={(e) => {
            e.stopPropagation();
            if (!isLoading) setIsRenameDialogOpen(false);
          }}
        >
          <div
            className="bg-dark-surface border border-dark-border-subtle rounded-xl p-6 w-full max-w-md mx-4 shadow-dark-xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-lg font-medium text-zinc-100">重命名论文</h3>
              <button
                onClick={() => !isLoading && setIsRenameDialogOpen(false)}
                className="p-1 text-zinc-500 hover:text-zinc-300 transition-colors"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <input
              ref={inputRef}
              type="text"
              value={newTitle}
              onChange={(e) => setNewTitle(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !isLoading) {
                  handleRenameSubmit();
                } else if (e.key === 'Escape' && !isLoading) {
                  setIsRenameDialogOpen(false);
                }
              }}
              className="w-full px-4 py-3 bg-dark-base border border-dark-border-default rounded-lg text-zinc-200 placeholder-zinc-500 focus:outline-none focus:border-accent-blue transition-colors"
              placeholder="输入新标题"
              disabled={isLoading}
            />

            <div className="flex justify-end gap-3 mt-6">
              <button
                onClick={() => !isLoading && setIsRenameDialogOpen(false)}
                className="px-4 py-2 text-sm text-zinc-400 hover:text-zinc-200 transition-colors"
                disabled={isLoading}
              >
                取消
              </button>
              <button
                onClick={handleRenameSubmit}
                disabled={isLoading || !newTitle.trim() || newTitle.trim() === paperTitle}
                className="px-4 py-2 text-sm bg-accent-blue text-white rounded-lg hover:bg-accent-blue/80 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
              >
                {isLoading ? '保存中...' : '确认'}
              </button>
            </div>
          </div>
        </div>,
        document.body
      )}

      {/* 删除确认对话框 - 使用 Portal 渲染到 body */}
      {isDeleteDialogOpen && createPortal(
        <div
          className="fixed inset-0 bg-black/60 backdrop-blur-sm flex items-center justify-center z-[100]"
          onClick={(e) => {
            e.stopPropagation();
            if (!isLoading) setIsDeleteDialogOpen(false);
          }}
        >
          <div
            className="bg-dark-surface border border-dark-border-subtle rounded-xl p-6 w-full max-w-md mx-4 shadow-dark-xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-lg font-medium text-zinc-100">删除论文</h3>
              <button
                onClick={() => !isLoading && setIsDeleteDialogOpen(false)}
                className="p-1 text-zinc-500 hover:text-zinc-300 transition-colors"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            <p className="text-sm text-zinc-400 mb-2">确定要删除这篇论文吗？</p>
            <p className="text-sm text-zinc-500 line-clamp-2 bg-dark-base rounded-lg p-3 mb-4">
              {paperTitle}
            </p>
            <p className="text-xs text-red-400/70">此操作不可撤销，相关的思维导图和笔记也将被删除。</p>

            <div className="flex justify-end gap-3 mt-6">
              <button
                onClick={() => !isLoading && setIsDeleteDialogOpen(false)}
                className="px-4 py-2 text-sm text-zinc-400 hover:text-zinc-200 transition-colors"
                disabled={isLoading}
              >
                取消
              </button>
              <button
                onClick={handleDeleteConfirm}
                disabled={isLoading}
                className="px-4 py-2 text-sm bg-red-500 text-white rounded-lg hover:bg-red-600 transition-colors disabled:opacity-50"
              >
                {isLoading ? '删除中...' : '确认删除'}
              </button>
            </div>
          </div>
        </div>,
        document.body
      )}
    </>
  );
}
