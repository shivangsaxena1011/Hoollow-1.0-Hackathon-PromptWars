import type { Metadata } from "next";

import { RoleProvider } from "@/components/auth/RoleProvider";

import "./globals.css";

export const metadata: Metadata = {
  title: "PROTOCOL ZERO — Evidence-to-Action Compiler",
  description: "Human Intent. Verified Action.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="font-sans antialiased">
        <RoleProvider>{children}</RoleProvider>
      </body>
    </html>
  );
}
