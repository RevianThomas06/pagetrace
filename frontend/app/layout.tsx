import type { Metadata } from "next";

import "./globals.css";

export const metadata: Metadata = {
  title: "PageTrace",
  description:
    "A Retrieval-Augmented Generation chatbot for technical documentation",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
