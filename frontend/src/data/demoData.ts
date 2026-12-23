export interface DemoJob {
  id: string;
  title: string;
  company: string;
  location: string;
  remoteType: "remote" | "hybrid" | "onsite";
  employmentType: "internship" | "full_time";
  experienceLevel: "Fresher / 0-1 yr" | "Internship" | "Entry Level";
  compensation: string;
  sourceAttribution: string;
  postedLabel: string;
  matchPreview: number;
  skills: string[];
  description: string;
}

export interface DemoNotification {
  id: string;
  title: string;
  description: string;
  timeAgo: string;
  unread: boolean;
  href: string;
}

export const DEMO_JOBS: DemoJob[] = [
  {
    id: "demo-job-1",
    title: "Junior Data Analyst (SQL & Python)",
    company: "FinMetric Analytics (Demo)",
    location: "Bengaluru, India",
    remoteType: "hybrid",
    employmentType: "full_time",
    experienceLevel: "Fresher / 0-1 yr",
    compensation: "₹5.5L – ₹7.2L / yr",
    sourceAttribution: "Demo Sample · Greenhouse Format",
    postedLabel: "Sample · 2d ago",
    matchPreview: 91,
    skills: ["SQL", "Python", "Pandas", "Excel"],
    description:
      "Phase 2 visual preview listing. Real job feeds from Himalayas, Greenhouse, Lever, and licensed Adzuna will sync server-side in Phase 7.",
  },
  {
    id: "demo-job-2",
    title: "Frontend Engineering Intern (React + TS)",
    company: "Northstar EdTech (Demo)",
    location: "Remote (India / Global)",
    remoteType: "remote",
    employmentType: "internship",
    experienceLevel: "Internship",
    compensation: "₹25,000 / mo stipend",
    sourceAttribution: "Demo Sample · Himalayas Format",
    postedLabel: "Sample · 1d ago",
    matchPreview: 86,
    skills: ["React", "TypeScript", "Tailwind CSS"],
    description:
      "Phase 2 visual preview listing showing remote internship layout, attribution badge, and original Apply Now link slot.",
  },
  {
    id: "demo-job-3",
    title: "Associate Python Backend Developer",
    company: "CloudScale Labs (Demo)",
    location: "Pune, India",
    remoteType: "onsite",
    employmentType: "full_time",
    experienceLevel: "Entry Level",
    compensation: "₹6.0L – ₹8.5L / yr",
    sourceAttribution: "Demo Sample · Lever Format",
    postedLabel: "Sample · 4d ago",
    matchPreview: 82,
    skills: ["Python", "FastAPI", "PostgreSQL", "Docker"],
    description:
      "Phase 2 visual preview listing demonstrating onsite full-time filtering and skill overlap badges.",
  },
  {
    id: "demo-job-4",
    title: "AI / ML Trainee Engineer",
    company: "Veritas DataWorks (Demo)",
    location: "Hyderabad, India",
    remoteType: "hybrid",
    employmentType: "full_time",
    experienceLevel: "Fresher / 0-1 yr",
    compensation: "₹6.8L – ₹9.0L / yr",
    sourceAttribution: "Demo Sample · Himalayas Format",
    postedLabel: "Sample · 5d ago",
    matchPreview: 77,
    skills: ["Python", "Scikit-learn", "Pandas", "SQL"],
    description:
      "Phase 2 visual preview listing for graduate/fresher ML roles.",
  },
];

export const DEMO_NOTIFICATIONS: DemoNotification[] = [
  {
    id: "notif-1",
    title: "Demo: Roadmap Milestone Ready",
    description: "Month 2 (Python & Pandas) preview tasks are ready to inspect.",
    timeAgo: "10m ago",
    unread: true,
    href: "/dashboard",
  },
  {
    id: "notif-2",
    title: "Demo: 2 New Matching Sample Jobs",
    description: "Explore remote internships and fresher roles in the Job Discovery shell.",
    timeAgo: "1h ago",
    unread: true,
    href: "/jobs",
  },
  {
    id: "notif-3",
    title: "Demo: Career Assessment Ready",
    description: "Complete the Career Discovery Quiz to unlock personalized recommendations.",
    timeAgo: "Today",
    unread: false,
    href: "/assessment",
  },
];
