import type { Metadata } from "next";
import { AuthBootstrap } from "@/components/AuthBootstrap";
import "./globals.css";

export const metadata: Metadata = {
  title: "SkillSphere",
  description: "Build in public, learn from what others ship.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <AuthBootstrap>{children}</AuthBootstrap>
      </body>
    </html>
  );
}
