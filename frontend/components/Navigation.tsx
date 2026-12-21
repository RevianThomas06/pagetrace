import React from 'react';
import Link from 'next/link';

const Navigation = () => {
  return (
    <header className="fixed top-0 left-0 right-0 bg-[#1a4f8a] text-white p-4 z-50">
      <div className="container mx-auto flex justify-between items-center">
        <Link href="/" className="text-2xl font-bold tracking-wider flex items-center gap-2">
          PageTrace
        </Link>
        <nav>
          <ul className="flex space-x-6">
            <li>
              <Link href="/" className="hover:text-[#7ad7f0] transition-colors">
                Home
              </Link>
            </li>
            <li>
              <Link href="/" className="hover:text-[#7ad7f0] transition-colors">
                Chat
              </Link>
            </li>
          </ul>
        </nav>
      </div>
    </header>
  );
};

export default Navigation; 