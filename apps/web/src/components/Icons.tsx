import type { SVGProps } from "react";

type IconProps = SVGProps<SVGSVGElement>;

function BaseIcon({ children, ...props }: IconProps) {
  return (
    <svg
      width={16}
      height={16}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.8}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      {...props}
    >
      {children}
    </svg>
  );
}

export const IconCommand = (p: IconProps) => (
  <BaseIcon {...p}>
    <rect x="3" y="3" width="7" height="7" rx="1" />
    <rect x="14" y="3" width="7" height="7" rx="1" />
    <rect x="3" y="14" width="7" height="7" rx="1" />
    <rect x="14" y="14" width="7" height="7" rx="1" />
  </BaseIcon>
);

export const IconRadar = (p: IconProps) => (
  <BaseIcon {...p}>
    <circle cx="12" cy="12" r="9" />
    <circle cx="12" cy="12" r="4" />
    <path d="M12 12l6-6" />
  </BaseIcon>
);

export const IconSearch = (p: IconProps) => (
  <BaseIcon {...p}>
    <circle cx="11" cy="11" r="7" />
    <path d="M21 21l-4.3-4.3" />
  </BaseIcon>
);

export const IconInvestigation = (p: IconProps) => (
  <BaseIcon {...p}>
    <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
    <path d="M14 2v6h6" />
    <path d="M9 15l2 2 4-4" />
  </BaseIcon>
);

export const IconNetwork = (p: IconProps) => (
  <BaseIcon {...p}>
    <circle cx="12" cy="5" r="2.5" />
    <circle cx="5" cy="18" r="2.5" />
    <circle cx="19" cy="18" r="2.5" />
    <path d="M12 7.5v4M12 11.5L6.8 16M12 11.5L17.2 16" />
  </BaseIcon>
);

export const IconScenario = (p: IconProps) => (
  <BaseIcon {...p}>
    <path d="M4 19h16" />
    <path d="M6 15l4-4 3 3 5-6" />
  </BaseIcon>
);

export const IconShield = (p: IconProps) => (
  <BaseIcon {...p}>
    <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
    <path d="M9 12l2 2 4-4" />
  </BaseIcon>
);

export const IconCpu = (p: IconProps) => (
  <BaseIcon {...p}>
    <rect x="6" y="6" width="12" height="12" rx="2" />
    <path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4" />
  </BaseIcon>
);

export const IconAudit = (p: IconProps) => (
  <BaseIcon {...p}>
    <path d="M4 6h16M4 12h16M4 18h10" />
  </BaseIcon>
);

export const IconMenu = (p: IconProps) => (
  <BaseIcon {...p}>
    <path d="M3 6h18M3 12h18M3 18h18" />
  </BaseIcon>
);

export const IconRefresh = (p: IconProps) => (
  <BaseIcon {...p}>
    <path d="M21 12a9 9 0 1 1-3-6.7L21 8" />
    <path d="M21 3v5h-5" />
  </BaseIcon>
);

export const IconClose = (p: IconProps) => (
  <BaseIcon {...p}>
    <path d="M18 6L6 18M6 6l12 12" />
  </BaseIcon>
);

export const IconChevron = (p: IconProps) => (
  <BaseIcon {...p}>
    <path d="M9 18l6-6-6-6" />
  </BaseIcon>
);

export const IconLogOut = (p: IconProps) => (
  <BaseIcon {...p}>
    <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
    <path d="M16 17l5-5-5-5M21 12H9" />
  </BaseIcon>
);
