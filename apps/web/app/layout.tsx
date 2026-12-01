import AccessBar from "./_product/AccessBar";
import "./_product/product.css";
import type { ReactNode } from "react";
import "./globals.css";
import Nav from "./components/nav";

export const metadata = {
  title: "OmniStudio — multimodal generation jobs",
  description: "Typed workflows, scheduled generation jobs, content-addressed assets.",
};

const NAV = [
  { href: "/", label: "Studio" },
  { href: "/workflows", label: "Workflows" },
  { href: "/queue", label: "Queue" },
  { href: "/models", label: "Models" },
  { href: "/fleet", label: "Fleet" },
  { href: "/assets", label: "Assets" },
  { href: "/benchmarks", label: "Benchmarks" },
  { href: "/plugins", label: "Plugins" },
  { href: "/settings", label: "Settings" },
];

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>
        <a className="skip" href="#main">Skip to content</a>
        <div className="shell">
          <aside className="side">
            <div className="brand"><span className="dot" aria-hidden="true" />OmniStudio</div>
            <Nav items={NAV} />
          </aside>
          <main id="main" className="main"><AccessBar />{children}</main>
        </div>
      </body>
    </html>
  );
}
