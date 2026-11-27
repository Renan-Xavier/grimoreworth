"use client";

import React from "react";
import type { Locale } from "@/lib/i18n";

function BrazilFlagSvg({ active }: { active: boolean }) {
  return (
    <svg
      width="20"
      height="14"
      viewBox="0 0 20 14"
      aria-hidden="true"
      style={{
        borderRadius: 2,
        opacity: active ? 1 : 0.55,
        boxShadow: "0 1px 2px rgba(0,0,0,0.45)",
      }}
    >
      <rect width="20" height="14" fill="#009b3a" />
      <polygon points="10,1.6 18.2,7 10,12.4 1.8,7" fill="#fedf00" />
      <circle cx="10" cy="7" r="3.1" fill="#002776" />
      <path
        d="M7.1 6.4 Q10 5.3 12.9 7.3"
        fill="none"
        stroke="#ffffff"
        strokeWidth="0.8"
      />
    </svg>
  );
}

function UsaFlagSvg({ active }: { active: boolean }) {
  return (
    <svg
      width="20"
      height="14"
      viewBox="0 0 20 14"
      aria-hidden="true"
      style={{
        borderRadius: 2,
        opacity: active ? 1 : 0.55,
        boxShadow: "0 1px 2px rgba(0,0,0,0.45)",
      }}
    >
      <rect width="20" height="14" fill="#b22234" />
      <rect y="2" width="20" height="1.8" fill="#ffffff" />
      <rect y="5.6" width="20" height="1.8" fill="#ffffff" />
      <rect y="9.2" width="20" height="1.8" fill="#ffffff" />
      <rect y="12.6" width="20" height="1.4" fill="#ffffff" />
      <rect width="8.6" height="7.6" fill="#3c3b6e" />
      <circle cx="2.2" cy="2.1" r="0.6" fill="#ffffff" />
      <circle cx="4.3" cy="2.1" r="0.6" fill="#ffffff" />
      <circle cx="6.4" cy="2.1" r="0.6" fill="#ffffff" />
      <circle cx="3.2" cy="3.9" r="0.6" fill="#ffffff" />
      <circle cx="5.3" cy="3.9" r="0.6" fill="#ffffff" />
      <circle cx="2.2" cy="5.7" r="0.6" fill="#ffffff" />
      <circle cx="4.3" cy="5.7" r="0.6" fill="#ffffff" />
      <circle cx="6.4" cy="5.7" r="0.6" fill="#ffffff" />
    </svg>
  );
}

interface LanguageToggleProps {
  locale: Locale;
  onChange: (next: Locale) => void;
}

export function LanguageToggle({ locale, onChange }: LanguageToggleProps) {
  return (
    <div
      className="lang-switcher-pill"
      role="group"
      aria-label={locale === "pt" ? "Idioma / Language" : "Language / Idioma"}
    >
      <button
        type="button"
        className={`lang-flag-btn ${locale === "pt" ? "active" : ""}`}
        onClick={() => onChange("pt")}
        title="Português (PT-BR)"
      >
        <BrazilFlagSvg active={locale === "pt"} />
        <span>PT</span>
      </button>
      <button
        type="button"
        className={`lang-flag-btn ${locale === "en" ? "active" : ""}`}
        onClick={() => onChange("en")}
        title="English (EN)"
      >
        <UsaFlagSvg active={locale === "en"} />
        <span>EN</span>
      </button>
    </div>
  );
}
