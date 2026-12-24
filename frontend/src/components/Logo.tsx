export function SafeWithMeLogo({ className = "h-8 w-8" }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 40 40"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
      aria-label="SAFE_WITH_ME logo"
      role="img"
    >
      <defs>
        <linearGradient id="swm-shield-edge" x1="4" y1="4" x2="36" y2="36" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#00d4ff" />
          <stop offset="50%" stopColor="#6c5ce7" />
          <stop offset="100%" stopColor="#ff2e97" />
        </linearGradient>
        <radialGradient id="swm-shield-fill" cx="50%" cy="42%" r="60%">
          <stop offset="0%" stopColor="#1b2668" />
          <stop offset="65%" stopColor="#0e1033" />
          <stop offset="100%" stopColor="#070718" />
        </radialGradient>
        <filter id="swm-neon" x="-25%" y="-25%" width="150%" height="150%">
          <feGaussianBlur stdDeviation="1.3" result="blur" />
          <feMerge>
            <feMergeNode in="blur" />
            <feMergeNode in="SourceGraphic" />
          </feMerge>
        </filter>
      </defs>
      {/* Outer glowing shield */}
      <path
        d="M20 2.5L34 8.2V19.6C34 28.2 28 34.8 20 37.6C12 34.8 6 28.2 6 19.6V8.2L20 2.5Z"
        fill="url(#swm-shield-fill)"
        stroke="url(#swm-shield-edge)"
        strokeWidth="2.1"
        filter="url(#swm-neon)"
      />
      {/* Electric neural veins inside the shield */}
      <path
        d="M20 7.5V29.5M20 14L13.5 11.2M20 18.5L12 16.5M20 23.5L14 25.5"
        stroke="#00d4ff"
        strokeWidth="1.25"
        strokeLinecap="round"
        strokeOpacity="0.95"
      />
      <path
        d="M20 13.5L26.5 10.8M20 18.5L28 16.5M20 23.5L26.2 25.8"
        stroke="#ff2e97"
        strokeWidth="1.25"
        strokeLinecap="round"
        strokeOpacity="0.95"
      />
      {/* Core neural nodes */}
      <circle cx="20" cy="14" r="1.5" fill="#00e5ff" />
      <circle cx="13.5" cy="11.2" r="1.1" fill="#00d4ff" />
      <circle cx="26.5" cy="10.8" r="1.1" fill="#ff2e97" />
      <circle cx="20" cy="23.5" r="1.4" fill="#c084fc" />
    </svg>
  );
}
