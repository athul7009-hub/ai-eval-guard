import { useState } from "react";

export interface TrendPoint {
  label: string;
  title?: string;
  meta?: string;
  a: number;
  b?: number;
}

interface TrendChartProps {
  data: TrendPoint[];
  maxVal?: number;
  labelA: string;
  labelB?: string;
  colorA?: string;
  colorB?: string;
  unit?: string;
}

export function TrendChart({
  data,
  maxVal = 1,
  labelA,
  labelB,
  colorA = "#14b8a6",
  colorB = "#f59e0b",
  unit = "",
}: TrendChartProps) {
  const [hoverIdx, setHoverIdx] = useState<number | null>(null);

  if (!data.length) {
    return <div style={{ color: "var(--muted)", fontSize: 13 }}>No historical data yet.</div>;
  }

  const width = 620;
  const height = 220;
  const padX = 42;
  const padY = 20;
  const plotW = width - padX * 2;
  const plotH = height - padY * 2;

  const toX = (i: number) => (data.length === 1 ? width / 2 : padX + (i / (data.length - 1)) * plotW);
  const toY = (v: number) => padY + plotH - (Math.min(maxVal, Math.max(0, v)) / maxVal) * plotH;

  const pathLine = (key: "a" | "b") =>
    data
      .map((d, i) => `${i === 0 ? "M" : "L"} ${toX(i).toFixed(1)} ${toY((key === "a" ? d.a : d.b) ?? 0).toFixed(1)}`)
      .join(" ");

  const pathArea = (key: "a" | "b") => {
    const line = pathLine(key);
    const lastX = toX(data.length - 1).toFixed(1);
    const firstX = toX(0).toFixed(1);
    const baseY = (padY + plotH).toFixed(1);
    return `${line} L ${lastX} ${baseY} L ${firstX} ${baseY} Z`;
  };

  const formatVal = (v: number) => (maxVal === 1 ? `${(v * 100).toFixed(1)}%` : `${v.toFixed(1)}${unit}`);
  const active = hoverIdx !== null ? data[hoverIdx] : null;
  const activeX = hoverIdx !== null ? toX(hoverIdx) : 0;

  return (
    <div style={{ position: "relative" }} onMouseLeave={() => setHoverIdx(null)}>
      <div className="row mb" style={{ fontSize: 12, color: "var(--muted)", gap: 16 }}>
        <span>
          <span style={{ display: "inline-block", width: 10, height: 10, borderRadius: 2, background: colorA, marginRight: 6 }} />
          {labelA}
        </span>
        {labelB && (
          <span>
            <span style={{ display: "inline-block", width: 10, height: 10, borderRadius: 2, background: colorB, marginRight: 6 }} />
            {labelB}
          </span>
        )}
        <span style={{ marginLeft: "auto", fontSize: 11 }}>Hover points to inspect runs</span>
      </div>

      <svg viewBox={`0 0 ${width} ${height}`} style={{ width: "100%", height: "auto", display: "block" }}>
        <defs>
          <linearGradient id="areaA" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={colorA} stopOpacity="0.22" />
            <stop offset="100%" stopColor={colorA} stopOpacity="0.01" />
          </linearGradient>
          <linearGradient id="areaB" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={colorB} stopOpacity="0.16" />
            <stop offset="100%" stopColor={colorB} stopOpacity="0.01" />
          </linearGradient>
        </defs>

        {[0, 0.25, 0.5, 0.75, 1].map((t) => {
          const y = padY + plotH * (1 - t);
          return (
            <g key={t}>
              <line x1={padX} y1={y} x2={width - padX} y2={y} stroke="var(--border)" strokeDasharray="3 4" />
              <text x={padX - 8} y={y + 4} textAnchor="end" fontSize="10" fill="var(--muted)">
                {maxVal === 1 ? `${Math.round(t * 100)}%` : `${Math.round(t * maxVal)}${unit}`}
              </text>
            </g>
          );
        })}

        <path d={pathArea("a")} fill="url(#areaA)" />
        {labelB && <path d={pathArea("b")} fill="url(#areaB)" />}
        <path d={pathLine("a")} fill="none" stroke={colorA} strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
        {labelB && (
          <path d={pathLine("b")} fill="none" stroke={colorB} strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
        )}

        {hoverIdx !== null && (
          <line
            x1={activeX}
            y1={padY}
            x2={activeX}
            y2={padY + plotH}
            stroke="var(--border-strong)"
            strokeWidth="1"
            strokeDasharray="3 3"
          />
        )}

        {data.map((d, i) => {
          const cx = toX(i);
          const isH = hoverIdx === i;
          return (
            <g key={i} style={{ cursor: "pointer" }} onMouseEnter={() => setHoverIdx(i)}>
              <rect
                x={cx - plotW / Math.max(2, data.length * 2)}
                y={padY}
                width={plotW / Math.max(1, data.length)}
                height={plotH}
                fill="transparent"
              />
              <circle cx={cx} cy={toY(d.a)} r={isH ? 5.5 : 3.5} fill={colorA} stroke="var(--bg-card)" strokeWidth="2" />
              {labelB && (
                <circle
                  cx={cx}
                  cy={toY(d.b ?? 0)}
                  r={isH ? 5.5 : 3.5}
                  fill={colorB}
                  stroke="var(--bg-card)"
                  strokeWidth="2"
                />
              )}
              <text x={cx} y={height - 3} textAnchor="middle" fontSize="10" fill={isH ? "var(--text)" : "var(--muted)"}>
                {d.label}
              </text>
            </g>
          );
        })}
      </svg>

      {active && hoverIdx !== null && (
        <div
          style={{
            position: "absolute",
            top: 34,
            left: hoverIdx > data.length / 2 ? "auto" : "12%",
            right: hoverIdx > data.length / 2 ? "12%" : "auto",
            background: "var(--tooltip-bg)",
            color: "#f3f6f9",
            border: "1px solid var(--border-strong)",
            borderRadius: 9,
            padding: "9px 12px",
            fontSize: 12,
            pointerEvents: "none",
            boxShadow: "0 12px 28px rgba(0,0,0,0.35)",
            minWidth: 190,
          }}
        >
          <div style={{ fontWeight: 700, marginBottom: 3 }}>{active.title || active.label}</div>
          {active.meta && <div style={{ color: "#94a3b8", fontSize: 11, marginBottom: 5 }}>{active.meta}</div>}
          <div style={{ display: "flex", justifyContent: "space-between", gap: 14 }}>
            <span style={{ color: colorA }}>{labelA}</span>
            <strong>{formatVal(active.a)}</strong>
          </div>
          {labelB && (
            <div style={{ display: "flex", justifyContent: "space-between", gap: 14, marginTop: 2 }}>
              <span style={{ color: colorB }}>{labelB}</span>
              <strong>{formatVal(active.b ?? 0)}</strong>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
