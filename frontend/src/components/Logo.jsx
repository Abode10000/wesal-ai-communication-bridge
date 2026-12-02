export default function Logo({ className = 'h-9 w-9' }) {
  return (
    <svg viewBox="0 0 64 64" className={className} aria-hidden="true">
      <rect width="64" height="64" rx="16" fill="#0b1f3a" />
      <path d="M14 22c6 0 6 20 12 20s6-20 12-20 6 20 12 20" fill="none" stroke="#2dd4bf" strokeWidth="6" strokeLinecap="round" />
    </svg>
  );
}
