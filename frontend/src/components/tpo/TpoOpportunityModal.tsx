import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Modal } from "@/components/ui/modal";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";

export type OpportunityType =
  | "full_time"
  | "internship"
  | "part_time"
  | "apprenticeship"
  | "graduate_trainee"
  | "placement_drive";

export type OpportunityStatus = "draft" | "published" | "closed" | "expired";
export type WorkMode = "onsite" | "hybrid" | "remote";

export interface EligibilityCriteriaPayload {
  required_degree?: string | null;
  eligible_branches: string[];
  min_cgpa?: number | null;
  min_percentage?: number | null;
  graduation_years: number[];
  max_backlogs?: number | null;
  experience_requirement?: string | null;
}

export interface TPOOpportunityItem {
  id: string;
  tpo_profile_id: string;
  institution_name: string;
  title: string;
  company: string;
  company_logo_url?: string | null;
  opportunity_type: OpportunityType;
  opportunity_status: OpportunityStatus;
  description_sanitized: string;
  responsibilities?: string | null;
  required_skills: string[];
  preferred_skills: string[];
  eligibility_criteria: EligibilityCriteriaPayload;
  location: string;
  remote_type: WorkMode;
  salary_min?: number | null;
  salary_max?: number | null;
  salary_currency?: string | null;
  compensation_label?: string | null;
  application_open_at?: string | null;
  deadline_at?: string | null;
  published_at?: string | null;
  apply_url: string;
  accept_portal_applications?: boolean;
  contact_info?: string | null;
  additional_instructions?: string | null;
  views_count: number;
  saved_count: number;
  applications_count: number;
  external_apply_clicks: number;
  created_at: string;
  updated_at: string;
}

export interface TPOOpportunityFormPayload {
  title: string;
  company: string;
  company_logo_url: string | null;
  opportunity_type: OpportunityType;
  description: string;
  responsibilities: string | null;
  required_skills: string[];
  preferred_skills: string[];
  eligibility_criteria: EligibilityCriteriaPayload;
  location: string;
  remote_type: WorkMode;
  salary_min: number | null;
  salary_max: number | null;
  salary_currency: string | null;
  compensation_label: string | null;
  application_open_at: string | null;
  deadline_at: string;
  apply_url: string | null;
  accept_portal_applications: boolean;
  contact_info: string | null;
  additional_instructions: string | null;
  publish_immediately: boolean;
}

interface Props {
  open: boolean;
  onClose: () => void;
  editing: TPOOpportunityItem | null;
  submitting: boolean;
  errorMessage: string | null;
  onSubmit: (payload: TPOOpportunityFormPayload) => void;
}

function toLocalDateTimeInput(iso?: string | null, fallbackDays = 14): string {
  const date = iso ? new Date(iso) : new Date(Date.now() + fallbackDays * 86_400_000);
  if (Number.isNaN(date.getTime())) return "";
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(
    date.getHours()
  )}:${pad(date.getMinutes())}`;
}

function splitTags(value: string): string[] {
  return value
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
}

export function TpoOpportunityModal({
  open,
  onClose,
  editing,
  submitting,
  errorMessage,
  onSubmit,
}: Props) {
  const [title, setTitle] = useState("");
  const [company, setCompany] = useState("");
  const [companyLogoUrl, setCompanyLogoUrl] = useState("");
  const [opportunityType, setOpportunityType] = useState<OpportunityType>("full_time");
  const [description, setDescription] = useState("");
  const [responsibilities, setResponsibilities] = useState("");
  const [requiredSkills, setRequiredSkills] = useState("");
  const [preferredSkills, setPreferredSkills] = useState("");
  const [requiredDegree, setRequiredDegree] = useState("");
  const [eligibleBranches, setEligibleBranches] = useState("");
  const [minCgpa, setMinCgpa] = useState("");
  const [minPercentage, setMinPercentage] = useState("");
  const [graduationYears, setGraduationYears] = useState("");
  const [maxBacklogs, setMaxBacklogs] = useState("");
  const [experienceReq, setExperienceReq] = useState("");
  const [location, setLocation] = useState("");
  const [remoteType, setRemoteType] = useState<WorkMode>("onsite");
  const [salaryMin, setSalaryMin] = useState("");
  const [salaryMax, setSalaryMax] = useState("");
  const [salaryCurrency, setSalaryCurrency] = useState("INR");
  const [compensationLabel, setCompensationLabel] = useState("");
  const [openAt, setOpenAt] = useState("");
  const [deadlineAt, setDeadlineAt] = useState("");
  const [applyUrl, setApplyUrl] = useState("");
  const [acceptPortalApplications, setAcceptPortalApplications] = useState(true);
  const [contactInfo, setContactInfo] = useState("");
  const [additionalInstructions, setAdditionalInstructions] = useState("");
  const [publishImmediately, setPublishImmediately] = useState(false);

  useEffect(() => {
    if (!open) return;
    if (editing) {
      setTitle(editing.title);
      setCompany(editing.company);
      setCompanyLogoUrl(editing.company_logo_url ?? "");
      setOpportunityType(editing.opportunity_type);
      setDescription(editing.description_sanitized);
      setResponsibilities(editing.responsibilities ?? "");
      setRequiredSkills(editing.required_skills.join(", "));
      setPreferredSkills(editing.preferred_skills.join(", "));
      setRequiredDegree(editing.eligibility_criteria.required_degree ?? "");
      setEligibleBranches((editing.eligibility_criteria.eligible_branches ?? []).join(", "));
      setMinCgpa(
        editing.eligibility_criteria.min_cgpa !== null &&
          editing.eligibility_criteria.min_cgpa !== undefined
          ? String(editing.eligibility_criteria.min_cgpa)
          : ""
      );
      setMinPercentage(
        editing.eligibility_criteria.min_percentage !== null &&
          editing.eligibility_criteria.min_percentage !== undefined
          ? String(editing.eligibility_criteria.min_percentage)
          : ""
      );
      setGraduationYears((editing.eligibility_criteria.graduation_years ?? []).join(", "));
      setMaxBacklogs(
        editing.eligibility_criteria.max_backlogs !== null &&
          editing.eligibility_criteria.max_backlogs !== undefined
          ? String(editing.eligibility_criteria.max_backlogs)
          : ""
      );
      setExperienceReq(editing.eligibility_criteria.experience_requirement ?? "");
      setLocation(editing.location);
      setRemoteType(editing.remote_type);
      setSalaryMin(
        editing.salary_min !== null && editing.salary_min !== undefined
          ? String(editing.salary_min)
          : ""
      );
      setSalaryMax(
        editing.salary_max !== null && editing.salary_max !== undefined
          ? String(editing.salary_max)
          : ""
      );
      setSalaryCurrency(editing.salary_currency ?? "INR");
      setCompensationLabel(editing.compensation_label ?? "");
      setOpenAt(editing.application_open_at ? toLocalDateTimeInput(editing.application_open_at) : "");
      setDeadlineAt(toLocalDateTimeInput(editing.deadline_at, 14));
      setApplyUrl(editing.apply_url);
      setAcceptPortalApplications(Boolean(editing.accept_portal_applications));
      setContactInfo(editing.contact_info ?? "");
      setAdditionalInstructions(editing.additional_instructions ?? "");
      setPublishImmediately(editing.opportunity_status === "published");
    } else {
      setTitle("");
      setCompany("");
      setCompanyLogoUrl("");
      setOpportunityType("full_time");
      setDescription("");
      setResponsibilities("");
      setRequiredSkills("");
      setPreferredSkills("");
      setRequiredDegree("B.Tech / B.E.");
      setEligibleBranches("CSE, IT");
      setMinCgpa("");
      setMinPercentage("");
      setGraduationYears("2026, 2027");
      setMaxBacklogs("0");
      setExperienceReq("Fresher (0-1 years)");
      setLocation("Pune, India");
      setRemoteType("hybrid");
      setSalaryMin("");
      setSalaryMax("");
      setSalaryCurrency("INR");
      setCompensationLabel("");
      setOpenAt("");
      setDeadlineAt(toLocalDateTimeInput(null, 14));
      setApplyUrl("");
      setAcceptPortalApplications(true);
      setContactInfo("");
      setAdditionalInstructions("");
      setPublishImmediately(false);
    }
  }, [editing, open]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const gradYears = splitTags(graduationYears)
      .map((item) => Number.parseInt(item, 10))
      .filter((num) => Number.isFinite(num) && num >= 2000 && num <= 2040);

    onSubmit({
      title: title.trim(),
      company: company.trim(),
      company_logo_url: companyLogoUrl.trim() ? companyLogoUrl.trim() : null,
      opportunity_type: opportunityType,
      description: description.trim(),
      responsibilities: responsibilities.trim() ? responsibilities.trim() : null,
      required_skills: splitTags(requiredSkills),
      preferred_skills: splitTags(preferredSkills),
      eligibility_criteria: {
        required_degree: requiredDegree.trim() ? requiredDegree.trim() : null,
        eligible_branches: splitTags(eligibleBranches),
        min_cgpa: minCgpa.trim() ? Number(minCgpa) : null,
        min_percentage: minPercentage.trim() ? Number(minPercentage) : null,
        graduation_years: gradYears,
        max_backlogs: maxBacklogs.trim() ? Number.parseInt(maxBacklogs, 10) : null,
        experience_requirement: experienceReq.trim() ? experienceReq.trim() : null,
      },
      location: location.trim(),
      remote_type: remoteType,
      salary_min: salaryMin.trim() ? Number(salaryMin) : null,
      salary_max: salaryMax.trim() ? Number(salaryMax) : null,
      salary_currency: salaryCurrency.trim() || "INR",
      compensation_label: compensationLabel.trim() ? compensationLabel.trim() : null,
      application_open_at: openAt ? new Date(openAt).toISOString() : null,
      deadline_at: new Date(deadlineAt).toISOString(),
      apply_url: applyUrl.trim() ? applyUrl.trim() : null,
      accept_portal_applications: acceptPortalApplications,
      contact_info: contactInfo.trim() ? contactInfo.trim() : null,
      additional_instructions: additionalInstructions.trim()
        ? additionalInstructions.trim()
        : null,
      publish_immediately: publishImmediately,
    });
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={editing ? "Edit Campus Opportunity" : "Create Campus Opportunity"}
      description="Complete the placement opportunity specification. Save as Draft to review before publishing to students."
      className="max-w-3xl"
    >
      <form onSubmit={handleSubmit} className="space-y-5">
        {errorMessage ? (
          <p className="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-900 dark:border-red-500/30 dark:bg-red-500/15 dark:text-red-200">
            {errorMessage}
          </p>
        ) : null}

        <div className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-1.5">
            <Label htmlFor="opp-title">Opportunity Title *</Label>
            <Input
              id="opp-title"
              placeholder="e.g., Graduate Software Engineer"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              required
              minLength={3}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="opp-company">Company Name *</Label>
            <Input
              id="opp-company"
              placeholder="e.g., Acme Cloud Systems"
              value={company}
              onChange={(e) => setCompany(e.target.value)}
              required
              minLength={2}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="opp-type">Opportunity Type *</Label>
            <Select
              id="opp-type"
              value={opportunityType}
              onChange={(e) => setOpportunityType(e.target.value as OpportunityType)}
            >
              <option value="full_time">Full-time Job</option>
              <option value="internship">Internship</option>
              <option value="part_time">Part-time Job</option>
              <option value="apprenticeship">Apprenticeship</option>
              <option value="graduate_trainee">Graduate Trainee</option>
              <option value="placement_drive">Placement Drive</option>
            </Select>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="opp-logo">Company Logo URL (Optional)</Label>
            <Input
              id="opp-logo"
              type="url"
              placeholder="https://company.com/logo.png"
              value={companyLogoUrl}
              onChange={(e) => setCompanyLogoUrl(e.target.value)}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="opp-location">Location *</Label>
            <Input
              id="opp-location"
              placeholder="e.g., Pune / Bengaluru, India"
              value={location}
              onChange={(e) => setLocation(e.target.value)}
              required
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="opp-work-mode">Work Mode *</Label>
            <Select
              id="opp-work-mode"
              value={remoteType}
              onChange={(e) => setRemoteType(e.target.value as WorkMode)}
            >
              <option value="onsite">On-site</option>
              <option value="hybrid">Hybrid</option>
              <option value="remote">Remote</option>
            </Select>
          </div>
        </div>

        <div className="space-y-1.5">
          <Label htmlFor="opp-description">Job Description *</Label>
          <Textarea
            id="opp-description"
            rows={3}
            placeholder="Describe role scope, engineering expectations, and growth path (min 15 characters)."
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            required
            minLength={15}
          />
        </div>

        <div className="space-y-1.5">
          <Label htmlFor="opp-resp">Key Responsibilities</Label>
          <Textarea
            id="opp-resp"
            rows={2}
            placeholder="List day-to-day responsibilities and evaluation deliverables."
            value={responsibilities}
            onChange={(e) => setResponsibilities(e.target.value)}
          />
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-1.5">
            <Label htmlFor="opp-req-skills">Required Skills (comma separated)</Label>
            <Input
              id="opp-req-skills"
              placeholder="Python, FastAPI, React"
              value={requiredSkills}
              onChange={(e) => setRequiredSkills(e.target.value)}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="opp-pref-skills">Preferred Skills (comma separated)</Label>
            <Input
              id="opp-pref-skills"
              placeholder="PostgreSQL, Docker, AWS"
              value={preferredSkills}
              onChange={(e) => setPreferredSkills(e.target.value)}
            />
          </div>
        </div>

        <div className="rounded-xl border border-border/80 bg-muted/20 p-4 space-y-3">
          <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
            Eligibility Criteria
          </p>
          <div className="grid gap-3 sm:grid-cols-3">
            <div className="space-y-1">
              <Label htmlFor="elig-degree">Required Degree</Label>
              <Input
                id="elig-degree"
                placeholder="B.Tech / MCA / MBA"
                value={requiredDegree}
                onChange={(e) => setRequiredDegree(e.target.value)}
              />
            </div>
            <div className="space-y-1">
              <Label htmlFor="elig-branches">Eligible Branches</Label>
              <Input
                id="elig-branches"
                placeholder="CSE, IT, ECE"
                value={eligibleBranches}
                onChange={(e) => setEligibleBranches(e.target.value)}
              />
            </div>
            <div className="space-y-1">
              <Label htmlFor="elig-years">Graduation Years</Label>
              <Input
                id="elig-years"
                placeholder="2026, 2027"
                value={graduationYears}
                onChange={(e) => setGraduationYears(e.target.value)}
              />
            </div>
            <div className="space-y-1">
              <Label htmlFor="elig-cgpa">Min CGPA (0-10)</Label>
              <Input
                id="elig-cgpa"
                type="number"
                step="0.1"
                min="0"
                max="10"
                placeholder="7.0"
                value={minCgpa}
                onChange={(e) => setMinCgpa(e.target.value)}
              />
            </div>
            <div className="space-y-1">
              <Label htmlFor="elig-pct">Min Percentage (%)</Label>
              <Input
                id="elig-pct"
                type="number"
                step="0.5"
                min="0"
                max="100"
                placeholder="65"
                value={minPercentage}
                onChange={(e) => setMinPercentage(e.target.value)}
              />
            </div>
            <div className="space-y-1">
              <Label htmlFor="elig-backlogs">Max Active Backlogs</Label>
              <Input
                id="elig-backlogs"
                type="number"
                min="0"
                max="20"
                placeholder="0"
                value={maxBacklogs}
                onChange={(e) => setMaxBacklogs(e.target.value)}
              />
            </div>
          </div>
          <div className="space-y-1">
            <Label htmlFor="elig-exp">Experience Requirements</Label>
            <Input
              id="elig-exp"
              placeholder="Fresher (0-1 years)"
              value={experienceReq}
              onChange={(e) => setExperienceReq(e.target.value)}
            />
          </div>
        </div>

        <div className="grid gap-4 sm:grid-cols-4">
          <div className="space-y-1.5">
            <Label htmlFor="opp-sal-min">Min Salary / Stipend</Label>
            <Input
              id="opp-sal-min"
              type="number"
              min="0"
              placeholder="600000"
              value={salaryMin}
              onChange={(e) => setSalaryMin(e.target.value)}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="opp-sal-max">Max Salary / Stipend</Label>
            <Input
              id="opp-sal-max"
              type="number"
              min="0"
              placeholder="1000000"
              value={salaryMax}
              onChange={(e) => setSalaryMax(e.target.value)}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="opp-currency">Currency</Label>
            <Input
              id="opp-currency"
              value={salaryCurrency}
              onChange={(e) => setSalaryCurrency(e.target.value)}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="opp-comp-label">Package Label</Label>
            <Input
              id="opp-comp-label"
              placeholder="8 - 12 LPA / 30k mo"
              value={compensationLabel}
              onChange={(e) => setCompensationLabel(e.target.value)}
            />
          </div>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-1.5">
            <Label htmlFor="opp-open-at">Application Opening Date</Label>
            <Input
              id="opp-open-at"
              type="datetime-local"
              value={openAt}
              onChange={(e) => setOpenAt(e.target.value)}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="opp-deadline">Application Deadline *</Label>
            <Input
              id="opp-deadline"
              type="datetime-local"
              value={deadlineAt}
              onChange={(e) => setDeadlineAt(e.target.value)}
              required
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="opp-apply-url">
              External Application URL {acceptPortalApplications ? "(Optional)" : "*"}
            </Label>
            <Input
              id="opp-apply-url"
              type="url"
              placeholder="https://careers.company.com/apply/role"
              value={applyUrl}
              onChange={(e) => setApplyUrl(e.target.value)}
              required={!acceptPortalApplications}
            />
          </div>
          <div className="space-y-1.5">
            <Label htmlFor="opp-contact">Contact / Recruitment Info</Label>
            <Input
              id="opp-contact"
              placeholder="tpo@college.edu or coordinator phone"
              value={contactInfo}
              onChange={(e) => setContactInfo(e.target.value)}
            />
          </div>
        </div>

        <label className="flex items-center gap-2 text-sm text-foreground cursor-pointer">
          <Checkbox
            checked={acceptPortalApplications}
            onChange={(e) => setAcceptPortalApplications(e.target.checked)}
          />
          <span>
            Accept in-portal campus applications via PathPilot Student Profile (enables TPO
            Applicant Roster, rounds tracking &amp; CSV export)
          </span>
        </label>

        <div className="space-y-1.5">
          <Label htmlFor="opp-instructions">Additional Instructions</Label>
          <Textarea
            id="opp-instructions"
            rows={2}
            placeholder="Pre-placement talk timings, resume format rules, or interview venue details."
            value={additionalInstructions}
            onChange={(e) => setAdditionalInstructions(e.target.value)}
          />
        </div>

        {!editing ? (
          <label className="flex items-center gap-2 text-sm text-foreground cursor-pointer">
            <Checkbox
              checked={publishImmediately}
              onChange={(e) => setPublishImmediately(e.target.checked)}
            />
            <span>Publish immediately to student portal (leave unchecked to save as Draft)</span>
          </label>
        ) : null}

        <div className="flex flex-wrap justify-end gap-2 pt-2">
          <Button type="button" variant="outline" onClick={onClose} disabled={submitting}>
            Cancel
          </Button>
          <Button type="submit" variant="accent" disabled={submitting}>
            {submitting
              ? "Saving..."
              : editing
                ? "Save Changes"
                : publishImmediately
                  ? "Publish Opportunity"
                  : "Save as Draft"}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
