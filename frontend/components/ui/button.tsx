import React from 'react';

interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  className?: string;
  children: React.ReactNode;
}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className = '', children, ...props }, ref) => {
    return (
      <button
        className={`bg-[#FF6B35] border-2 border-[#1A1A1A] shadow-[3px_3px_0px_0px_rgba(0,0,0,0.9)] hover:translate-y-1 hover:shadow-[2px_2px_0px_0px_rgba(0,0,0,0.9)] transition-all text-white px-4 py-2 rounded-lg ${className}`}
        ref={ref}
        {...props}
      >
        {children}
      </button>
    );
  }
);

Button.displayName = 'Button'; 