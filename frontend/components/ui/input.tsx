import React from 'react';

interface InputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  className?: string;
}

export const Input = React.forwardRef<HTMLInputElement, InputProps>(
  ({ className = '', ...props }, ref) => {
    return (
      <input
        className={`flex-1 border-2 border-[#1A1A1A] rounded-lg p-3 focus-visible:ring-[#FF6B35] focus-visible:outline-none focus-visible:ring-2 ${className}`}
        ref={ref}
        {...props}
      />
    );
  }
);

Input.displayName = 'Input'; 