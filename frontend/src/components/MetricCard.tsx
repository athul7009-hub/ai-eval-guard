import { Badge } from "./Badge";

interface MetricCardProps {
  label: string;
  value: string;
  sub?: string;
  badgeText?: string;
  badgeTone?: "success" | "danger" | "warn" | "info" | "amber" | "muted";
  sparkline?: number[];
  strokeColor?: string;
}

export function MetricCard({
  label,
  value,
  sub,
  badgeText,
  badgeTone = "muted",
  sparkline,
  strokeColor = "#14b8a6",
}: MetricCardProps) {
  const renderSpark = () => {
    if (!sparkline || sparkline.length < 2) return null;
    const w = 78;
    const h = 28;
    const min = Math.min(...sparkline);
    const max = Math.max(...sparkline);
    const range = max - min || 1;
    const pts = sparkline.map((v, i) => {
      const x = (i / (sparkline.length - 1)) * w;
      const y = h - 3 - ((v - min) / range) * (h - 6);
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    });
    const gradId = `sp-${label.replace(/[^a-zA-Z0-9]/g, "")}`;
    return (
      <svg width={w} height={h} viewBox={`0 0 ${w} ${h}`} aria-hidden="true">
        <defs>
          <linearGradient id={gradId} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={strokeColor} stopOpacity="0.28" />
            <stop offset="100%" stopColor={strokeColor} stopOpacity="0.0" />
          </linearGradient>
        </defs>
        <path
          d={`M 0,${h} L ${pts.join(" L ")} L ${w},${h} Z`}
          fill={`url(#${gradId})`}
        />
        <polyline
          points={pts.join(" ")}
          fill="none"
          stroke={strokeColor}
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
    );
  };

  return (
    <div className="metric-card">
      <div className="metric-top">
        <div className="metric-label">{label}</div>
        {renderSpark()}
      </div>
      <div className="metric-value">{value}</div>
      <div className="metric-bottom">
        {badgeText ? (
          <Badge tone={badgeTone}>{badgeText}</Badge>
        ) : (
          <span className="metric-sub">{sub}</span>
        )}
        {badgeText && sub && <span className="metric-sub">{sub}</span>}
      </div>
    </div>
  );
}
