import React from "react";

interface BadgeProps {
  tone?: "success" | "danger" | "warn" | "info" | "amber" | "muted" | "purple";
  dot?: boolean;
  children: React.ReactNode;
}

export function Badge({ tone = "muted", dot = false, children }: BadgeProps) {
  // Map legacy "purple" tone to amber so no purple remains anywhere in the UI.
  const mapped = tone === "purple" ? "amber" : tone;
  return (
    <span className={`badge badge-${mapped}`}>
      {dot && <span className="badge-dot" />}
      {children}
    </span>
  );
}

export function severityTone(sev: string): BadgeProps["tone"] {
  if (sev === "critical" || sev === "high") return "danger";
  if (sev === "medium") return "warn";
  if (sev === "low") return "info";
  return "success";
}
