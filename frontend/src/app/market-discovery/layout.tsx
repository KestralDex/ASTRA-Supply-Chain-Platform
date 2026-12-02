import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Market Discovery | ASTRA Supply Chain OS",
  description:
    "Discover external suppliers, logistics providers, and verified market intelligence feeds.",
};

export default function MarketDiscoveryLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return <>{children}</>;
}
