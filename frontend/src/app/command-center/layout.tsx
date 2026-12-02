import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Command Center | ASTRA Supply Chain OS",
  description:
    "Operational overview, priority risk alerts, shipment tracking, supply-chain exposure, and pre-dispatch ML risk scoring.",
};

export default function CommandCenterLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return <>{children}</>;
}
