"use client";

import React, { useRef, useState } from "react";
import { type Locale, UI_COPY } from "@/lib/i18n";
import type { LocalWowProbeInfo } from "@/lib/local-sync-client";

interface AuctionatorGatePageProps {
  locale: Locale;
  localProbe: LocalWowProbeInfo;
  hasExistingData: boolean;
  loading: boolean;
  errorMessage: string | null;
  onSelectFile: (file: File) => void;
  onQuickLoadLocal: () => void;
  onBackToGrimoire: () => void;
}

export function AuctionatorGatePage({
  locale,
  localProbe,
  hasExistingData,
  loading,
  errorMessage,
  onSelectFile,
  onQuickLoadLocal,
  onBackToGrimoire,
}: AuctionatorGatePageProps) {
  const t = UI_COPY[locale];
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [dragActive, setDragActive] = useState(false);
  const [copied, setCopied] = useState(false);

  const displayedFolderPath = localProbe.auctionatorPath
    ? localProbe.auctionatorPath.replace(/\\Auctionator\.lua$/i, "")
    : "C:\\World of Warcraft\\_forever_\\WTF\\Account";

  const displayedFullPath =
    localProbe.auctionatorPath || t.gatePathExample;

  const handleCopyPath = async () => {
    try {
      await navigator.clipboard.writeText(displayedFolderPath);
      setCopied(true);
      setTimeout(() => setCopied(false), 2200);
    } catch {
      // Clipboard fallback ignored
    }
  };

  const handleDrop = (ev: React.DragEvent<HTMLDivElement>) => {
    ev.preventDefault();
    setDragActive(false);
    const file = ev.dataTransfer.files?.[0];
    if (file) {
      onSelectFile(file);
    }
  };

  return (
    <main className="tome-leather-frame">
      <div className="parchment-sheet gate-parchment-sheet">
        <div className="parchment-content gate-content">
          {hasExistingData && (
            <div style={{ marginBottom: 10 }}>
              <button
                type="button"
                className="paper-pill-btn"
                onClick={onBackToGrimoire}
              >
                {t.gateBackToGrimoireBtn}
              </button>
            </div>
          )}

          {/* Hero Crest + Grimoreworth Title */}
          <div className="gate-hero">
            <img
              src="/wow-forever-crest.png"
              alt="World of Warcraft Forever"
              className="gate-crest-img"
            />
            <span className="ink-badge verdict-seal-situational gate-req-badge">
              {t.gateBadge}
            </span>
            <h2 className="gate-title">{t.gateTitle}</h2>
            <p className="gate-subtitle">{t.gateSubtitle}</p>
          </div>

          <div className="spellbook-ornament-rule" aria-hidden="true">
            <span className="spellbook-ornament-curl">❧</span>
            <div className="spellbook-ornament-line" />
          </div>

          {/* Mandatory Auctionator Addon Notice */}
          <div className="gate-addon-alert">
            <strong>{t.gateAddonNoticeTitle}</strong>
            <p>{t.gateAddonNoticeBody}</p>
          </div>

          {/* HUGE Central Choose Auctionator.lua Dropzone & Button */}
          <div
            className={`gate-central-dropzone ${dragActive ? "drag-active" : ""}`}
            onDragOver={(ev) => {
              ev.preventDefault();
              setDragActive(true);
            }}
            onDragLeave={() => setDragActive(false)}
            onDrop={handleDrop}
          >
            <button
              type="button"
              className="gate-huge-choose-btn"
              disabled={loading}
              onClick={() => inputRef.current?.click()}
            >
              {loading ? `⏳ ${t.syncBtnLoading}` : t.gateChooseBtn}
            </button>

            <p className="gate-choose-sub">
              {dragActive ? t.gateDropActive : t.gateChooseSub}
            </p>

            <input
              ref={inputRef}
              type="file"
              accept=".lua"
              style={{ display: "none" }}
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) onSelectFile(file);
                e.target.value = "";
              }}
            />

            {localProbe.available && (
              <div className="gate-auto-detected-box">
                <span>{t.gateAutoDetectedTitle}</span>
                <button
                  type="button"
                  className="wow-btn"
                  disabled={loading}
                  onClick={onQuickLoadLocal}
                >
                  {t.gateAutoDetectedBtn(localProbe.accountName || "WoW Forever")}
                </button>
              </div>
            )}

            {errorMessage && (
              <div className="gate-error-msg" role="alert">
                ❌ {errorMessage}
              </div>
            )}
          </div>

          {/* Below the Big Button: Exact Folder Path + Copy Button */}
          <section className="gate-info-card">
            <h3>{t.gatePathTitle}</h3>
            <div className="gate-path-row">
              <code className="gate-path-code">{displayedFullPath}</code>
              <button
                type="button"
                className="paper-pill-btn"
                onClick={() => void handleCopyPath()}
              >
                📋 {copied ? t.gateCopiedBtn : t.gateCopyPathBtn}
              </button>
            </div>
            <p className="gate-path-explain">{t.gatePathExplain}</p>
          </section>

          {/* Prominent Reminder Not to Forget Scanning the Auction House */}
          <section className="gate-scan-warning">
            <h3>{t.gateScanRemindTitle}</h3>
            <ul>
              {t.gateScanRemindSteps.map((step, i) => (
                <li key={i}>{step}</li>
              ))}
            </ul>
          </section>
        </div>
      </div>
    </main>
  );
}
