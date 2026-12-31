import "@fontsource-variable/hanken-grotesk";
import "./globals.css";
import type { Metadata, Viewport } from "next";

export const metadata: Metadata = {
  title: { default: "BriefReady: turn vague ideas into clear project requirements", template: "%s · BriefReady" },
  description: "Turn a client's message into evidence-backed requirements, practise the client call, map the project and see what every change affects.",
};
export const viewport: Viewport = { themeColor: "#f4f6f8" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
