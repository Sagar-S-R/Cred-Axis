import type { Metadata } from "next";
import "./globals.css";
import { QueryProvider } from "@/lib/queryClient";
import Sidebar from "@/components/layout/Sidebar";
import { Toaster } from "sonner";

export const metadata: Metadata = {
  title: "CredAxis — Credit Decisioning Platform",
  description: "AI-powered corporate loan credit decisioning platform for loan officers.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
        <link
          href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&family=Playfair+Display:ital,wght@0,600;0,700;1,600&display=swap"
          rel="stylesheet"
        />
      </head>
      <body>
        <QueryProvider>
          <Sidebar />
          <main className="main-content">
            {children}
          </main>
          <Toaster
            richColors
            position="top-right"
            toastOptions={{
              style: {
                fontFamily: "'Inter', sans-serif",
              },
            }}
          />
        </QueryProvider>
      </body>
    </html>
  );
}
