import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Intelligence | ASTRA Supply Chain OS",
  description:
    "Combined internal and external supply-chain intelligence, entity resolution, and risk diagnostics.",
};

export default function IntelligenceLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return <>{children}</>;
}
