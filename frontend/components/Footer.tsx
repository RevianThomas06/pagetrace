import React from 'react';

const Footer = () => {
  return (
    <footer className="bg-[#1a4f8a] text-white py-4 mt-auto">
      <div className="container mx-auto px-4 text-center">
        <p className="text-sm">
          PageTrace - Powered by Langchain, OpenAI, and FastAPI &copy; {new Date().getFullYear()}
        </p>
      </div>
    </footer>
  );
};

export default Footer; 