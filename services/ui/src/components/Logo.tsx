import React from 'react';

export const Logo: React.FC<{ light?: boolean }> = ({ light }) => (
  <span className={`flex items-center gap-2.5 font-display text-lg font-extrabold tracking-tight ${light ? 'text-white' : 'text-ink'}`}>
    <svg viewBox="0 0 32 32" className="h-7 w-7 shrink-0" aria-hidden="true">
      <rect width="32" height="32" rx="8" fill={light ? '#FFFFFF' : '#3A6EA5'} />
      <rect x="5" y="13" width="18" height="6" rx="2" fill={light ? '#3A6EA5' : '#FFFFFF'} />
      <rect x="20" y="6" width="3" height="20" rx="1.5" fill={light ? '#9AA6B2' : '#D9EAFD'} />
    </svg>
    <span className="whitespace-nowrap">Idea Validator</span>
  </span>
);
