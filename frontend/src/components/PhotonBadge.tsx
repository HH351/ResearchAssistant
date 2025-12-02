interface PhotonBadgeProps {
  cost: number;
  className?: string;
}

/**
 * 光子费用徽章 - 极简设计
 *
 * 设计理念：融入而非突兀
 * - 半透明背景自动适应父元素颜色
 * - 极简的光子符号
 * - 小巧不抢眼
 */
export function PhotonBadge({ cost, className = '' }: PhotonBadgeProps) {
  return (
    <span
      className={`
        inline-flex items-center gap-[3px]
        px-1.5 py-0.5
        bg-white/20 backdrop-blur-[2px]
        rounded-md
        text-[10px] font-medium
        opacity-90
        ${className}
      `}
      title={`消耗 ${cost} 光子`}
    >
      <svg
        className="w-2.5 h-2.5"
        viewBox="0 0 12 12"
        fill="currentColor"
      >
        <path d="M6 0L11 6L6 12L1 6L6 0Z" fillOpacity="0.9" />
      </svg>
      <span>{cost}</span>
    </span>
  );
}
