export function Logo({ light }: { light?: boolean }) {
  return (
    <span className={`inline-flex items-center gap-2 text-lg font-bold tracking-tight ${light ? "text-white" : "text-ink"}`}>
      <svg viewBox="0 0 32 32" width="26" height="26" aria-hidden><rect width="32" height="32" rx="7" fill={light ? "#fff" : "#15181e"} /><rect x="7" y="8" width="18" height="3" rx="1" fill={light ? "#15181e" : "#fff"} opacity=".5" /><rect x="7" y="14" width="18" height="5" rx="1" fill="#ffe94a" stroke={light ? "#15181e" : "none"} /><rect x="7" y="22" width="11" height="3" rx="1" fill={light ? "#15181e" : "#fff"} opacity=".5" /></svg>
      BriefReady
    </span>
  );
}
