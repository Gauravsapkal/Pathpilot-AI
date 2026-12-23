import { useMutation, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Sparkles, UploadCloud } from "lucide-react";
import * as React from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Modal } from "@/components/ui/modal";
import { Select } from "@/components/ui/select";
import { ApiError, apiRequest } from "@/lib/api";
import { type EducationLevel } from "@/lib/auth";
import { type StudentProfileData } from "@/pages/ProfilePage";

export interface ResumeAutofillData {
  full_name?: string | null;
  detected_email?: string | null;
  phone?: string | null;
  education_level?: EducationLevel | null;
  institution?: string | null;
  branch?: string | null;
  graduation_year?: number | null;
  location?: string | null;
  skills: Array<{ name: string; proficiency: "beginner" | "intermediate" | "advanced" }>;
  interests: string[];
  projects: Array<{ title: string; description: string; url?: string | null }>;
  experience: Array<{ role: string; organization: string; duration: string }>;
  target_roles: string[];
  missing_fields?: string[];
  parser_mode?: "rules_local" | "gemini_ai";
  source_file_name?: string | null;
  source_file_type?: "pdf" | "docx" | null;
}

interface PreviewResponseData {
  extracted: ResumeAutofillData;
  will_update_fields: string[];
  existing_non_empty_fields: string[];
}

interface Props {
  open: boolean;
  onClose: () => void;
  initialData?: ResumeAutofillData | null;
  onApplied?: (profile: StudentProfileData) => void;
}

export function ResumeAutofillModal({ open, onClose, initialData = null, onApplied }: Props) {
  const queryClient = useQueryClient();
  const [selectedFile, setSelectedFile] = React.useState<File | null>(null);
  const [fileError, setFileError] = React.useState<string | null>(null);
  const [previewMeta, setPreviewMeta] = React.useState<{
    existing: string[];
    willUpdate: string[];
  } | null>(null);

  const [extracted, setExtracted] = React.useState<ResumeAutofillData | null>(initialData);
  const [fullName, setFullName] = React.useState("");
  const [educationLevel, setEducationLevel] = React.useState<EducationLevel>("undergraduate");
  const [institution, setInstitution] = React.useState("");
  const [branch, setBranch] = React.useState("");
  const [graduationYear, setGraduationYear] = React.useState("");
  const [location, setLocation] = React.useState("");
  const [contactPhone, setContactPhone] = React.useState("");
  const [skillsText, setSkillsText] = React.useState("");

  const [applyBasic, setApplyBasic] = React.useState(true);
  const [applyEducation, setApplyEducation] = React.useState(true);
  const [applySkills, setApplySkills] = React.useState(true);
  const [applyProjects, setApplyProjects] = React.useState(true);
  const [applyExperience, setApplyExperience] = React.useState(true);
  const [mergeMode, setMergeMode] = React.useState<"merge" | "replace">("merge");

  const hydrateFromExtracted = React.useCallback((data: ResumeAutofillData) => {
    setExtracted(data);
    setFullName(data.full_name ?? "");
    setEducationLevel(data.education_level ?? "undergraduate");
    setInstitution(data.institution ?? "");
    setBranch(data.branch ?? "");
    setGraduationYear(data.graduation_year ? String(data.graduation_year) : "");
    setLocation(data.location ?? "");
    setContactPhone(data.phone ?? "");
    setSkillsText((data.skills ?? []).map((s) => s.name).join(", "));
  }, []);

  React.useEffect(() => {
    if (!open) return;
    setFileError(null);
    setSelectedFile(null);
    if (initialData) {
      hydrateFromExtracted(initialData);
    } else {
      setExtracted(null);
      setPreviewMeta(null);
    }
  }, [hydrateFromExtracted, initialData, open]);

  const previewMutation = useMutation({
    mutationFn: async () => {
      if (!selectedFile) {
        throw new Error("Select a PDF or DOCX resume file first.");
      }
      const formData = new FormData();
      formData.append("file", selectedFile);
      return apiRequest<PreviewResponseData>("/profiles/me/autofill-preview", {
        method: "POST",
        body: formData,
      });
    },
    onSuccess: (res) => {
      setFileError(null);
      setPreviewMeta({
        existing: res.data.existing_non_empty_fields,
        willUpdate: res.data.will_update_fields,
      });
      hydrateFromExtracted(res.data.extracted);
    },
  });

  const applyMutation = useMutation({
    mutationFn: () => {
      const parsedSkills = skillsText
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean)
        .map((name) => ({ name, proficiency: "intermediate" as const }));

      const gradNum = graduationYear.trim() ? Number.parseInt(graduationYear.trim(), 10) : null;
      return apiRequest<StudentProfileData>("/profiles/me/autofill-apply", {
        method: "POST",
        body: JSON.stringify({
          full_name: fullName.trim() || null,
          education_level: educationLevel,
          institution: institution.trim() || null,
          branch: branch.trim() || null,
          graduation_year: gradNum && gradNum >= 2000 && gradNum <= 2040 ? gradNum : null,
          location: location.trim() || null,
          contact_phone: contactPhone.trim() || null,
          skills: parsedSkills,
          interests: extracted?.interests ?? [],
          projects: extracted?.projects ?? [],
          experience: extracted?.experience ?? [],
          target_roles: extracted?.target_roles ?? [],
          apply_basic_info: applyBasic,
          apply_education: applyEducation,
          apply_skills: applySkills,
          apply_projects: applyProjects,
          apply_experience: applyExperience,
          merge_mode: mergeMode,
          source_file_name: extracted?.source_file_name ?? selectedFile?.name ?? null,
        }),
      });
    },
    onSuccess: (res) => {
      void queryClient.invalidateQueries({ queryKey: ["student-profile-me"] });
      void queryClient.invalidateQueries({ queryKey: ["progress-me"] });
      onApplied?.(res.data);
      onClose();
    },
  });

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setFileError(null);
    const file = e.target.files?.[0] ?? null;
    if (!file) {
      setSelectedFile(null);
      return;
    }
    const lower = file.name.toLowerCase();
    if (!lower.endsWith(".pdf") && !lower.endsWith(".docx")) {
      setFileError("Only .pdf or .docx resume files are supported.");
      setSelectedFile(null);
      return;
    }
    if (file.size > 5 * 1024 * 1024) {
      setFileError("Resume file exceeds 5 MB limit.");
      setSelectedFile(null);
      return;
    }
    setSelectedFile(file);
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Resume-Based Profile Autofill"
      description="Extract structured details from your PDF or DOCX resume, review them below, and merge safely without overwriting existing edits."
      className="max-w-2xl"
    >
      <div className="space-y-5">
        {!extracted ? (
          <div className="space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor="autofill-resume-input">Upload Resume (.pdf or .docx, max 5 MB)</Label>
              <input
                id="autofill-resume-input"
                type="file"
                accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                onChange={handleFileChange}
                className="block w-full rounded-xl border border-input bg-card/80 px-3 py-2 text-sm file:mr-3 file:rounded-lg file:border-0 file:bg-primary/10 file:px-3 file:py-1.5 file:text-xs file:font-semibold file:text-primary hover:file:bg-primary/20"
              />
              <p className="text-[11px] text-muted-foreground">
                Upload your resume and let PathPilot AI extract structured details. AI-assisted
                extraction with Gemini only runs if you opted into AI &amp; Data Consent in
                Settings; otherwise local rule-based parsing runs privately on-server.
              </p>
            </div>

            {fileError || previewMutation.isError ? (
              <p className="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-900 dark:border-red-500/30 dark:bg-red-500/10 dark:text-red-200">
                {fileError ||
                  (previewMutation.error instanceof ApiError
                    ? previewMutation.error.message
                    : "Could not extract resume details.")}
              </p>
            ) : null}

            <div className="flex justify-end gap-2">
              <Button type="button" variant="outline" onClick={onClose}>
                Cancel
              </Button>
              <Button
                type="button"
                variant="accent"
                disabled={!selectedFile || previewMutation.isPending}
                onClick={() => previewMutation.mutate()}
              >
                <UploadCloud className="h-4 w-4" aria-hidden="true" />
                {previewMutation.isPending ? "Extracting..." : "Extract & Preview"}
              </Button>
            </div>
          </div>
        ) : (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-cyan-200/70 bg-cyan-50/60 px-3.5 py-2.5 text-xs dark:border-cyan-400/25 dark:bg-cyan-500/10">
              <div className="flex flex-wrap items-center gap-2 font-medium text-foreground">
                <Sparkles className="h-4 w-4 text-cyan-600 dark:text-cyan-300" aria-hidden="true" />
                <span>
                  Extracted from {extracted.source_file_name || "resume"}
                </span>
                <Badge variant={extracted.parser_mode === "gemini_ai" ? "purple" : "secondary"}>
                  {extracted.parser_mode === "gemini_ai" ? "Gemini AI Enhanced" : "Local Parser"}
                </Badge>
              </div>
              {previewMeta && previewMeta.existing.length > 0 ? (
                <Badge variant="outline">
                  {previewMeta.existing.length} existing field(s) preserved in Safe Merge
                </Badge>
              ) : null}
            </div>
            {extracted.missing_fields && extracted.missing_fields.length > 0 ? (
              <p className="rounded-xl border border-amber-200/70 bg-amber-50/70 px-3 py-2 text-xs text-amber-900 dark:border-amber-500/30 dark:bg-amber-500/10 dark:text-amber-200">
                Not found in resume: {extracted.missing_fields.join(", ")}. You can fill any missing
                details manually below before applying.
              </p>
            ) : null}

            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1">
                <Label htmlFor="af-name">Full Name</Label>
                <Input
                  id="af-name"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                />
              </div>
              <div className="space-y-1">
                <Label htmlFor="af-location">Location</Label>
                <Input
                  id="af-location"
                  value={location}
                  onChange={(e) => setLocation(e.target.value)}
                />
              </div>
              <div className="space-y-1">
                <Label htmlFor="af-edu">Education Level</Label>
                <Select
                  id="af-edu"
                  value={educationLevel}
                  onChange={(e) => setEducationLevel(e.target.value as EducationLevel)}
                >
                  <option value="undergraduate">Undergraduate</option>
                  <option value="postgraduate">Postgraduate</option>
                  <option value="diploma">Diploma</option>
                  <option value="graduate_fresher">Graduate / Fresher</option>
                </Select>
              </div>
              <div className="space-y-1">
                <Label htmlFor="af-year">Graduation Year</Label>
                <Input
                  id="af-year"
                  type="number"
                  value={graduationYear}
                  onChange={(e) => setGraduationYear(e.target.value)}
                />
              </div>
              <div className="space-y-1">
                <Label htmlFor="af-inst">Institution</Label>
                <Input
                  id="af-inst"
                  value={institution}
                  onChange={(e) => setInstitution(e.target.value)}
                />
              </div>
              <div className="space-y-1">
                <Label htmlFor="af-branch">Branch / Major</Label>
                <Input
                  id="af-branch"
                  value={branch}
                  onChange={(e) => setBranch(e.target.value)}
                />
              </div>
              <div className="space-y-1 sm:col-span-2">
                <Label htmlFor="af-phone">Mobile Number</Label>
                <Input
                  id="af-phone"
                  type="tel"
                  value={contactPhone}
                  onChange={(e) => setContactPhone(e.target.value)}
                  placeholder="+91 98765 43210"
                />
              </div>
            </div>

            <div className="space-y-1">
              <Label htmlFor="af-skills">Extracted Skills (comma-separated)</Label>
              <Input
                id="af-skills"
                value={skillsText}
                onChange={(e) => setSkillsText(e.target.value)}
              />
            </div>

            <div className="rounded-xl border border-border bg-muted/30 p-3 space-y-2.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                  Select Sections to Apply
                </span>
                <Select
                  aria-label="Profile merge mode"
                  value={mergeMode}
                  onChange={(e) => setMergeMode(e.target.value as "merge" | "replace")}
                  className="h-8 w-56 text-xs"
                >
                  <option value="merge">Safe Merge (keep existing edits)</option>
                  <option value="replace">Replace selected sections</option>
                </Select>
              </div>
              <div className="grid gap-2 text-xs sm:grid-cols-3">
                <label className="flex items-center gap-2 cursor-pointer">
                  <Checkbox
                    checked={applyBasic}
                    onChange={(e) => setApplyBasic(e.target.checked)}
                  />
                  <span>Name &amp; Location</span>
                </label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <Checkbox
                    checked={applyEducation}
                    onChange={(e) => setApplyEducation(e.target.checked)}
                  />
                  <span>Education &amp; Branch</span>
                </label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <Checkbox
                    checked={applySkills}
                    onChange={(e) => setApplySkills(e.target.checked)}
                  />
                  <span>Skills ({skillsText.split(",").filter((s) => s.trim()).length})</span>
                </label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <Checkbox
                    checked={applyProjects}
                    onChange={(e) => setApplyProjects(e.target.checked)}
                  />
                  <span>Projects ({extracted.projects.length})</span>
                </label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <Checkbox
                    checked={applyExperience}
                    onChange={(e) => setApplyExperience(e.target.checked)}
                  />
                  <span>Experience ({extracted.experience.length})</span>
                </label>
              </div>
            </div>

            {applyMutation.isError ? (
              <p className="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-900 dark:border-red-500/30 dark:bg-red-500/15 dark:text-red-200">
                {applyMutation.error instanceof ApiError
                  ? applyMutation.error.message
                  : "Failed to apply autofill fields."}
              </p>
            ) : null}

            <div className="flex flex-wrap justify-between gap-2 pt-1">
              {!initialData ? (
                <Button
                  type="button"
                  variant="ghost"
                  onClick={() => {
                    setExtracted(null);
                    setSelectedFile(null);
                  }}
                >
                  Choose Another File
                </Button>
              ) : (
                <span />
              )}
              <div className="flex gap-2">
                <Button type="button" variant="outline" onClick={onClose}>
                  Cancel
                </Button>
                <Button
                  type="button"
                  variant="accent"
                  disabled={applyMutation.isPending}
                  onClick={() => applyMutation.mutate()}
                >
                  <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                  {applyMutation.isPending ? "Applying..." : "Confirm & Autofill Profile"}
                </Button>
              </div>
            </div>
          </div>
        )}
      </div>
    </Modal>
  );
}
