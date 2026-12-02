import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "My Data | ASTRA Supply Chain OS",
  description:
    "Connect, validate, and inspect merchant-owned supply chain datasets and telemetry.",
};

export default function MyDataLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return <>{children}</>;
}
