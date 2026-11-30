export interface DemoCareer {
  id: string;
  title: string;
  category: "software" | "data_ai" | "security_cloud";
  summary: string;
  matchScore: number;
  demandLabel: string;
  entryEducation: string;
  salaryRangeInr: string;
  requiredSkills: string[];
  preferredSkills: string[];
  responsibilities: string[];
  roadmapMonths: number;
}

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

export const DEMO_STUDENT_PROFILE = {
  fullName: "Aarav Sharma",
  email: "aarav.demo@student.pathpilot.local",
  educationLevel: "Undergraduate (B.Tech CSE · 3rd Year)",
  institution: "Pune Institute of Technology (Demo)",
  location: "Pune, India",
  profileCompletion: 78,
  targetCareer: "Data Analyst",
  roadmapCompletion: 62,
  weeklyStudyHours: 10,
};

export const DEMO_SKILL_PROGRESS_SERIES = [
  { week: "Wk 1", readiness: 42, hours: 6 },
  { week: "Wk 2", readiness: 48, hours: 8 },
  { week: "Wk 3", readiness: 54, hours: 9 },
  { week: "Wk 4", readiness: 61, hours: 10 },
  { week: "Wk 5", readiness: 68, hours: 11 },
  { week: "Wk 6", readiness: 74, hours: 12 },
];

export const DEMO_ADMIN_CAREER_DEMAND = [
  { career: "Software Dev", students: 420 },
  { career: "Data Analyst", students: 365 },
  { career: "AI/ML Eng", students: 310 },
  { career: "Frontend Dev", students: 245 },
  { career: "Cybersecurity", students: 210 },
  { career: "Cloud Eng", students: 185 },
];

export const DEMO_CAREERS: DemoCareer[] = [
  {
    id: "data-analyst",
    title: "Data Analyst",
    category: "data_ai",
    summary:
      "Transform raw business datasets into clear metrics, SQL queries, and decision-ready dashboards.",
    matchScore: 89,
    demandLabel: "High Fresher Demand",
    entryEducation: "Diploma / Undergraduate / Fresher",
    salaryRangeInr: "₹4.5L – ₹8.5L / yr (Demo Benchmark)",
    requiredSkills: ["SQL", "Excel", "Python", "Pandas", "Data Visualization"],
    preferredSkills: ["Power BI", "Statistics", "A/B Testing"],
    responsibilities: [
      "Clean and validate structured datasets from product and operations databases.",
      "Write reproducible SQL queries and build weekly KPI dashboards.",
      "Communicate clear insights and anomaly root causes to stakeholders.",
    ],
    roadmapMonths: 6,
  },
  {
    id: "software-developer",
    title: "Software Developer",
    category: "software",
    summary:
      "Design, test, and maintain reliable web services, APIs, and full-stack user applications.",
    matchScore: 84,
    demandLabel: "Core Entry Role",
    entryEducation: "Diploma / Undergraduate / Graduate",
    salaryRangeInr: "₹5.0L – ₹10.0L / yr (Demo Benchmark)",
    requiredSkills: ["Python", "TypeScript", "Git", "REST APIs", "PostgreSQL"],
    preferredSkills: ["Docker", "Automated Testing", "React"],
    responsibilities: [
      "Build modular backend endpoints and accessible frontend workflows.",
      "Write unit and integration tests before shipping pull requests.",
      "Debug production issues using structured logs and query profiling.",
    ],
    roadmapMonths: 6,
  },
  {
    id: "ai-ml-engineer",
    title: "AI / ML Engineer",
    category: "data_ai",
    summary:
      "Build data pipelines, evaluate machine learning models, and ship reliable AI-backed APIs.",
    matchScore: 76,
    demandLabel: "Growing Specialist Track",
    entryEducation: "Undergraduate / Postgraduate",
    salaryRangeInr: "₹6.5L – ₹14.0L / yr (Demo Benchmark)",
    requiredSkills: ["Python", "Pandas", "Scikit-learn", "Linear Algebra", "FastAPI"],
    preferredSkills: ["NLP", "Model Evaluation", "Docker"],
    responsibilities: [
      "Prepare clean feature datasets and run reproducible cross-validation.",
      "Package inference services behind versioned FastAPI endpoints.",
      "Monitor drift, latency, and ethical model evaluation metrics.",
    ],
    roadmapMonths: 8,
  },
  {
    id: "frontend-developer",
    title: "Frontend Developer",
    category: "software",
    summary:
      "Craft fast, responsive, accessible interfaces in React and TypeScript backed by clean API state.",
    matchScore: 81,
    demandLabel: "High Internship Volume",
    entryEducation: "Class 12+ / Diploma / Undergraduate",
    salaryRangeInr: "₹4.5L – ₹9.0L / yr (Demo Benchmark)",
    requiredSkills: ["React", "TypeScript", "Tailwind CSS", "HTML/CSS", "Accessibility"],
    preferredSkills: ["TanStack Query", "Playwright", "Zod"],
    responsibilities: [
      "Translate design systems into reusable, keyboard-accessible UI components.",
      "Manage server state, optimistic updates, and clear error/empty states.",
      "Optimize bundle performance and mobile viewport responsiveness.",
    ],
    roadmapMonths: 5,
  },
  {
    id: "cybersecurity-analyst",
    title: "Cybersecurity Analyst",
    category: "security_cloud",
    summary:
      "Protect applications, networks, and student/enterprise data through triage, auditing, and hardening.",
    matchScore: 71,
    demandLabel: "Steady Demand",
    entryEducation: "Diploma / Undergraduate / Graduate",
    salaryRangeInr: "₹5.0L – ₹9.5L / yr (Demo Benchmark)",
    requiredSkills: ["Networking", "Linux", "OWASP Top 10", "Log Analysis", "Python"],
    preferredSkills: ["SIEM Basics", "IAM", "Cloud Security"],
    responsibilities: [
      "Monitor security alerts and investigate suspicious access patterns.",
      "Perform vulnerability assessments and verify remediation patches.",
      "Document incident timelines and enforce least-privilege controls.",
    ],
    roadmapMonths: 6,
  },
  {
    id: "cloud-engineer",
    title: "Cloud Engineer",
    category: "security_cloud",
    summary:
      "Provision reproducible containers, managed databases, CI/CD pipelines, and resilient cloud infra.",
    matchScore: 73,
    demandLabel: "Strong Mid-Long Term",
    entryEducation: "Diploma / Undergraduate / Graduate",
    salaryRangeInr: "₹5.5L – ₹11.0L / yr (Demo Benchmark)",
    requiredSkills: ["Linux", "Docker", "PostgreSQL", "Networking", "CI/CD"],
    preferredSkills: ["Terraform", "Redis", "Monitoring"],
    responsibilities: [
      "Containerize services and automate reproducible deployment pipelines.",
      "Configure backups, health checks, and least-privilege network rules.",
      "Optimize cloud compute and database reliability under load.",
    ],
    roadmapMonths: 7,
  },
];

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

export const DEMO_ADMIN_PROVIDERS = [
  {
    name: "Himalayas Remote Jobs",
    adapter: "himalayas.py",
    status: "Planned (Phase 7)",
    listings: "—",
    lastSync: "Not yet active",
  },
  {
    name: "Greenhouse Job Board API",
    adapter: "greenhouse.py",
    status: "Planned (Phase 7)",
    listings: "—",
    lastSync: "Not yet active",
  },
  {
    name: "Lever Postings API",
    adapter: "lever.py",
    status: "Planned (Phase 7)",
    listings: "—",
    lastSync: "Not yet active",
  },
  {
    name: "Adzuna API (Commercial License)",
    adapter: "adzuna.py",
    status: "Disabled by Default",
    listings: "—",
    lastSync: "Requires API Key",
  },
];
