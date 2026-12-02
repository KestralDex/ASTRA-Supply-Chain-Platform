import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Scenario Lab | ASTRA Supply Chain Intelligence",
  description:
    "Simulate cascading supply-chain disruptions on an interactive digital twin and optimize recovery strategies with HiGHS MILP.",
};

export default function SimulatorLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return <>{children}</>;
}
