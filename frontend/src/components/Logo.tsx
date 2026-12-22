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
        <linearGradient id="swm-shield" x1="6" y1="4" x2="34" y2="36" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#6b46d9" />
          <stop offset="100%" stopColor="#0d74bd" />
        </linearGradient>
      </defs>
      <path
        d="M20 3L33.5 8.2V19.2C33.5 27.6 27.8 34.1 20 37C12.2 34.1 6.5 27.6 6.5 19.2V8.2L20 3Z"
        fill="#ede8f9"
        stroke="url(#swm-shield)"
        strokeWidth="2.2"
      />
      <rect
        x="14.5"
        y="18.5"
        width="11"
        height="8.5"
        rx="2"
        fill="#ffffff"
        stroke="#6b46d9"
        strokeWidth="1.6"
      />
      <path
        d="M16.5 18.5V15.8C16.5 13.867 18.067 12.3 20 12.3C21.933 12.3 23.5 13.867 23.5 15.8V18.5"
        stroke="#0d74bd"
        strokeWidth="1.7"
        strokeLinecap="round"
      />
      <path
        d="M18 22.8L19.4 24.2L22.2 21.4"
        stroke="#6b46d9"
        strokeWidth="1.8"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}
