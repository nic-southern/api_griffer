import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "API Griffer Sample Target",
  description: "A small API target for testing API Griffer scans.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
