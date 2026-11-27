"use client";

import React, { useState } from "react";

const FALLBACK_SVG =
  "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='56' height='56' viewBox='0 0 56 56'%3E%3Crect width='56' height='56' fill='%2323150b'/%3E%3Ccircle cx='28' cy='28' r='18' fill='none' stroke='%23b58c47' stroke-width='2'/%3E%3Ctext x='28' y='34' text-anchor='middle' fill='%23e8c682' font-family='Georgia' font-size='18' font-weight='bold'%3E✦%3C/text%3E%3C/svg%3E";

interface WowIconProps {
  icon: string;
  alt: string;
  glow?: boolean;
  className?: string;
}

export function WowIcon({ icon, alt, glow = false, className }: WowIconProps) {
  const [failed, setFailed] = useState(false);
  const src = failed
    ? FALLBACK_SVG
    : `https://wow.zamimg.com/images/wow/icons/large/${icon.toLowerCase()}.jpg`;

  if (className) {
    return (
      <img
        src={src}
        alt={alt}
        className={className}
        loading="lazy"
        onError={() => setFailed(true)}
      />
    );
  }

  return (
    <div className={`spell-icon-wrap ${glow ? "glow-highlight" : ""}`}>
      <img
        src={src}
        alt={alt}
        className="spell-icon-img"
        loading="lazy"
        onError={() => setFailed(true)}
      />
    </div>
  );
}
