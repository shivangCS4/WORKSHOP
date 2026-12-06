export interface TeamMember {
  id: string;
  name: string;
  role: string;
  badge: string;
  bio: string;
  highlights: string[];
  githubUrl?: string;
  linkedinUrl?: string;
  profileUrl?: string;
  isPlaceholder?: boolean;
}

export const FOUNDERS_TEAM: TeamMember[] = [
  {
    id: "shivang-titwania",
    name: "Shivang Titwania",
    role: "Founder · Harness & ML Systems Engineer",
    badge: "Founder",
    bio: "Architected FORGEBENCH's Dual Verification Engine (Bug-Proof FAIL_TO_PASS Gate + AST Mutation Test Guard), isolated git worktree sandboxes, Karpathy AST wiki compiler, and Render/Vercel production pipeline.",
    highlights: [
      "Dual Verification Engine",
      "AST Mutation Guard",
      "FastAPI + Next.js",
    ],
    githubUrl: "https://github.com/shivangCS4",
    linkedinUrl: "https://www.linkedin.com/in/shivang-titwania-166a72315",
  },
  {
    id: "co-founder-slot",
    // Editable co-founder entry: fill real details below or remove this object if solo-founded.
    name: "[CO_FOUNDER_NAME]",
    role: "Co-Founder · [CO_FOUNDER_ROLE]",
    badge: "Co-Founder",
    bio: "Core contributor collaborating on verification benchmarks, evaluation datasets, and demo engineering.",
    highlights: ["Benchmark Curation", "QA & Release"],
    profileUrl: "[CO_FOUNDER_LINK]",
    isPlaceholder: true,
  },
];

export const ACTIVE_FOUNDERS_TEAM: TeamMember[] = FOUNDERS_TEAM.filter(
  (member) =>
    !member.isPlaceholder &&
    !member.name.includes("[CO_FOUNDER_") &&
    !member.role.includes("[CO_FOUNDER_")
);
