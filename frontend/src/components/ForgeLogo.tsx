import React from "react";

interface ForgeLogoProps {
  size?: number;
  className?: string;
}

/**
 * Custom geometric FORGEBENCH emblem:
 * Precision anvil silhouette + code bracket geometry + verified checkmark node.
 */
export function ForgeLogo({ size = 32, className = "" }: ForgeLogoProps) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 40 40"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
      aria-label="FORGEBENCH logo mark"
    >
      <rect
        x="1.5"
        y="1.5"
        width="37"
        height="37"
        rx="8"
        fill="#11141B"
        stroke="#252B37"
        strokeWidth="1.5"
      />
      {/* Left code bracket */}
      <path
        d="M12.5 13L7.5 20L12.5 27"
        stroke="#9AA6B8"
        strokeWidth="2.2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      {/* Precision Anvil base + horn */}
      <path
        d="M14.5 17H28.5L26 22.5H16.5L14.5 17Z"
        fill="#F59E0B"
      />
      <path
        d="M17.5 22.5H25L27 28H15.5L17.5 22.5Z"
        fill="#D97706"
      />
      <path
        d="M13 28H29.5"
        stroke="#E8EDF5"
        strokeWidth="2"
        strokeLinecap="round"
      />
      {/* Verified Checkmark Node */}
      <circle cx="30" cy="11" r="5" fill="#10B981" stroke="#0B0D11" strokeWidth="1.5" />
      <path
        d="M27.8 11L29.3 12.5L32.3 9.5"
        stroke="#0B0D11"
        strokeWidth="1.7"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}
