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
      hoverClass: 'hover:bg-gradient-to-r hover:from-purple-500 hover:to-pink-500 hover:text-white hover:shadow-lg hover:shadow-purple-500/30',
      defaultClass: 'bg-white border-2 border-purple-200 text-purple-700',
      tooltip: '轻松对话，生动有趣'
    },
    {
      style: 'beginner' as const,
      label: '小白风',
      icon: GraduationCap,
      activeClass: 'bg-gradient-to-r from-blue-500 to-cyan-500 text-white shadow-lg shadow-blue-500/30',
      hoverClass: 'hover:bg-gradient-to-r hover:from-blue-500 hover:to-cyan-500 hover:text-white hover:shadow-lg hover:shadow-blue-500/30',
      defaultClass: 'bg-white border-2 border-blue-200 text-blue-700',
      tooltip: '通俗易懂，零门槛'
    },
    {
      style: 'professional' as const,
      label: '专业风',
      icon: BookOpen,
      activeClass: 'bg-gradient-to-r from-emerald-500 to-teal-500 text-white shadow-lg shadow-emerald-500/30',
      hoverClass: 'hover:bg-gradient-to-r hover:from-emerald-500 hover:to-teal-500 hover:text-white hover:shadow-lg hover:shadow-emerald-500/30',
      defaultClass: 'bg-white border-2 border-emerald-200 text-emerald-700',
      tooltip: '学术严谨，术语精确'
    }
  ];

  return (
    <div className="flex items-center justify-center space-x-3 px-4 py-3 bg-gradient-to-r from-neutral-50 to-neutral-100 border-t border-neutral-200">
      <span className="text-xs font-medium text-neutral-500 mr-1">快速总结:</span>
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