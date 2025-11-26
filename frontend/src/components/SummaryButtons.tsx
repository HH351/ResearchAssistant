import { Sparkles, GraduationCap, BookOpen } from 'lucide-react';
import { PhotonBadge } from './PhotonBadge';

interface SummaryButtonsProps {
  onSummarize: (style: 'blog' | 'beginner' | 'professional') => void;
  disabled: boolean;
  loading: boolean;
  activeStyle?: 'blog' | 'beginner' | 'professional' | null;
  photonCost?: number | null;
}

export function SummaryButtons({ onSummarize, disabled, loading, activeStyle, photonCost }: SummaryButtonsProps) {
  const buttonBaseClass = "flex items-center gap-2 px-4 py-2.5 rounded-lg text-sm font-medium transition-all duration-200 disabled:opacity-50 disabled:cursor-not-allowed";

  const buttons = [
    {
      style: 'blog' as const,
      label: '博客风',
      icon: Sparkles,
      activeClass: 'bg-gradient-to-r from-purple-500 to-pink-500 text-white shadow-lg shadow-purple-500/30',
      hoverClass: 'hover:bg-purple-500/20 hover:border-purple-400 hover:text-purple-300',
      defaultClass: 'bg-neutral-800/50 border border-purple-500/30 text-purple-400',
      tooltip: '轻松对话，生动有趣'
    },
    {
      style: 'beginner' as const,
      label: '小白风',
      icon: GraduationCap,
      activeClass: 'bg-gradient-to-r from-blue-500 to-cyan-500 text-white shadow-lg shadow-blue-500/30',
      hoverClass: 'hover:bg-blue-500/20 hover:border-blue-400 hover:text-blue-300',
      defaultClass: 'bg-neutral-800/50 border border-blue-500/30 text-blue-400',
      tooltip: '通俗易懂，零门槛'
    },
    {
      style: 'professional' as const,
      label: '专业风',
      icon: BookOpen,
      activeClass: 'bg-gradient-to-r from-emerald-500 to-teal-500 text-white shadow-lg shadow-emerald-500/30',
      hoverClass: 'hover:bg-emerald-500/20 hover:border-emerald-400 hover:text-emerald-300',
      defaultClass: 'bg-neutral-800/50 border border-emerald-500/30 text-emerald-400',
      tooltip: '学术严谨，术语精确'
    }
  ];

  return (
    <div className="flex items-center justify-center space-x-3 px-4 py-3 bg-neutral-900/80 border-t border-neutral-700">
      <span className="text-xs font-medium text-neutral-400 mr-1">快速总结:</span>
      {buttons.map(({ style, label, icon: Icon, activeClass, hoverClass, defaultClass, tooltip }) => {
        const isActive = activeStyle === style && loading;
        return (
          <button
            key={style}
            onClick={() => onSummarize(style)}
            disabled={disabled || loading}
            className={`${buttonBaseClass} ${isActive ? activeClass : defaultClass} ${!isActive && !disabled && !loading ? hoverClass : ''}`}
            title={tooltip}
          >
            <Icon className={`w-4 h-4 ${loading && isActive ? 'animate-spin' : ''}`} />
            <span>{label}</span>
            {photonCost && <PhotonBadge cost={photonCost} />}
          </button>
        );
      })}
    </div>
  );
}