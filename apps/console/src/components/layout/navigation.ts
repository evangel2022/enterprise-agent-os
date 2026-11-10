import type { LucideIcon } from "lucide-react";
import {
  Activity,
  Bot,
  ClipboardCheck,
  LayoutDashboard,
  Plug,
  ScrollText,
  Settings,
  Shield,
} from "lucide-react";

export type NavAvailability = "available" | "preview" | "planned";

export interface NavItem {
  label: string;
  to: string;
  icon: LucideIcon;
  availability: NavAvailability;
  end?: boolean;
}

export interface NavGroup {
  label: string;
  items: NavItem[];
}

export const navigation: NavGroup[] = [
  {
    label: "Workspace",
    items: [
      { label: "Overview", to: "/", icon: LayoutDashboard, availability: "available", end: true },
      { label: "Agents", to: "/agents", icon: Bot, availability: "preview" },
      { label: "Tools & MCP", to: "/tools", icon: Plug, availability: "planned" },
      { label: "Policies", to: "/policies", icon: Shield, availability: "planned" },
    ],
  },
  {
    label: "Operations",
    items: [
      { label: "Runs & Traces", to: "/runs", icon: Activity, availability: "available" },
      { label: "Approvals", to: "/approvals", icon: ClipboardCheck, availability: "planned" },
      { label: "Audit", to: "/audit", icon: ScrollText, availability: "planned" },
    ],
  },
  {
    label: "System",
    items: [{ label: "Settings", to: "/settings", icon: Settings, availability: "available" }],
  },
];

export const pageTitles: Record<string, string> = {
  "/": "Overview",
  "/agents": "Agents",
  "/tools": "Tools & MCP",
  "/policies": "Policies",
  "/runs": "Runs & Traces",
  "/approvals": "Approvals",
  "/audit": "Audit",
  "/settings": "Settings",
};
