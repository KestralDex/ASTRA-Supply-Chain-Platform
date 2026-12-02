import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Data Explorer | ASTRA Supply Chain Intelligence",
  description:
    "Inspect multi-source supply-chain datasets, geospatial infrastructure, freight benchmarks, and operational risk telemetry.",
};

export default function ExplorerLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return <>{children}</>;
}
