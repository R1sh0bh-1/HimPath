import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "HimPath | Winter Black-Ice, Fog & Convoy Safety Copilot",
  description:
    "Segment-by-segment Himalayan black-ice, highway fog visibility, and dead-zone convoy alerts powered by AWS.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="min-h-screen antialiased">{children}</body>
    </html>
  );
}
