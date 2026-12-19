import "./globals.css";
export const metadata = { title: "MA Benefit Card · Executive Scorecard" };
export default function RootLayout({ children }: { children: React.ReactNode }) {
  return <html lang="en"><body>{children}</body></html>;
}
