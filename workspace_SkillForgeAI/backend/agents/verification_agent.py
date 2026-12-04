"""Verification and Gap Analysis Agent - merges data and identifies gaps/conflicts."""
import structlog
from typing import Dict, Any, List, Optional, Tuple
from collections import defaultdict
from datetime import datetime

from agents.base import BaseAgent
from schemas.agent import AgentType, VerificationResult, LinkedInExtractionResult, GitHubExtractionResult, ResumeExtractionResult
from schemas.profile import SourceType, VerificationStatus, ConfidenceLevel, ProfileSection

logger = structlog.get_logger(__name__)


class VerificationAgent(BaseAgent):
    """Agent for merging multi-source data, detecting conflicts, and identifying gaps."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(AgentType.VERIFICATION, config)
        self.confidence_threshold = config.get("confidence_threshold", 0.7) if config else 0.7

    async def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Verify and merge data from all sources."""
        self.update_progress(10, "Starting verification and gap analysis")

        # Extract results from each agent
        linkedin_data = input_data.get("linkedin_result", {})
        github_data = input_data.get("github_result", {})
        resume_data = input_data.get("resume_result", {})

        self.update_progress(20, "Parsing agent results")

        linkedin = LinkedInExtractionResult(**linkedin_data) if linkedin_data else None
        github = GitHubExtractionResult(**github_data) if github_data else None
        resume = ResumeExtractionResult(**resume_data) if resume_data else None

        self.update_progress(40, "Merging profile data")

        # Merge all data into unified profile
        existing_confirmed = input_data.get("existing_confirmed", {})
        merged_profile = self._merge_profiles(linkedin, github, resume, existing_confirmed)

        self.update_progress(60, "Detecting conflicts and gaps")

        # Identify missing, conflicting, and unverified fields
        missing_fields = self._identify_missing_fields(merged_profile, linkedin, github, resume)
        conflicting_fields = self._detect_conflicts(linkedin, github, resume)
        unverified_fields = self._identify_unverified_fields(merged_profile, linkedin, github, resume)

        self.update_progress(80, "Generating questions for student")

        # Generate questions for conversational agent
        questions = self._generate_questions(
            missing_fields, conflicting_fields, unverified_fields, linkedin, github, resume
        )

        # Build field sources, confidence, and per-field metadata
        field_sources, field_confidence, field_metadata = self._build_field_metadata(
            linkedin, github, resume
        )

        result = VerificationResult(
            merged_profile=merged_profile,
            missing_fields=missing_fields,
            conflicting_fields=conflicting_fields,
            unverified_fields=unverified_fields,
            field_sources=field_sources,
            field_confidence=field_confidence,
            field_metadata=field_metadata,
            questions_for_student=questions
        )

        self.update_progress(100, "Verification complete")
        return result.model_dump()

    def _merge_profiles(
        self,
        linkedin: Optional[LinkedInExtractionResult],
        github: Optional[GitHubExtractionResult],
        resume: Optional[ResumeExtractionResult],
        existing_confirmed: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Merge data from all sources into unified profile structure without overwriting confirmed fields."""
        existing_confirmed = existing_confirmed or {}
        merged = {
            "personal_info": {},
            "academic_info": {},
            "technical_skills": {},
            "projects": [],
            "experience": [],
            "certifications": [],
            "achievements": [],
            "career_preferences": {},
            "additional_info": {}
        }

        # Personal Information - prioritize resume > linkedin
        if resume and resume.personal_info:
            merged["personal_info"].update(resume.personal_info)
        if linkedin:
            if not merged["personal_info"].get("name") and linkedin.full_name:
                merged["personal_info"]["name"] = linkedin.full_name
            if not merged["personal_info"].get("email") and linkedin.email:
                merged["personal_info"]["email"] = linkedin.email
            if not merged["personal_info"].get("phone") and linkedin.phone:
                merged["personal_info"]["phone"] = linkedin.phone
            if not merged["personal_info"].get("address") and linkedin.address:
                merged["personal_info"]["address"] = linkedin.address
            if not merged["personal_info"].get("headline") and linkedin.headline:
                merged["personal_info"]["headline"] = linkedin.headline
            if not merged["personal_info"].get("about") and linkedin.about:
                merged["personal_info"]["about"] = linkedin.about
            if not merged["personal_info"].get("location") and (linkedin.location or linkedin.address):
                merged["personal_info"]["location"] = linkedin.location or linkedin.address

        # Academic Information - prioritize resume > linkedin, and map top-level fields
        if resume and resume.education:
            merged["academic_info"]["education"] = list(resume.education)
            if resume.cgpa is not None:
                merged["academic_info"]["cgpa"] = resume.cgpa
        if linkedin and linkedin.education:
            existing = merged["academic_info"].get("education", [])
            for edu in linkedin.education:
                if not self._is_duplicate_education(edu, existing):
                    existing.append(edu)
            merged["academic_info"]["education"] = existing

        # Populate normalized top-level academic fields from primary education record
        if merged["academic_info"].get("education"):
            primary_edu = merged["academic_info"]["education"][0]
            if primary_edu.get("institution") and not merged["academic_info"].get("college"):
                merged["academic_info"]["college"] = primary_edu["institution"]
            if primary_edu.get("degree") and not merged["academic_info"].get("degree"):
                merged["academic_info"]["degree"] = primary_edu["degree"]
            if primary_edu.get("field_of_study") and not merged["academic_info"].get("branch"):
                merged["academic_info"]["branch"] = primary_edu["field_of_study"]
            end_date = primary_edu.get("end_date") or ""
            import re
            yr_m = re.search(r"(20\d{2})", str(end_date))
            if yr_m and not merged["academic_info"].get("graduation_year"):
                merged["academic_info"]["graduation_year"] = yr_m.group(1)

        # Technical & Soft Skills - merge all sources without duplicates
        skills: Dict[str, List[str]] = {}
        if resume and resume.technical_skills:
            for cat, items in resume.technical_skills.items():
                skills[cat] = list(dict.fromkeys(items))
        if resume and resume.soft_skills:
            skills["soft_skills"] = list(dict.fromkeys(resume.soft_skills))
        if linkedin and linkedin.skills:
            existing_li = skills.get("linkedin_skills", [])
            skills["linkedin_skills"] = list(dict.fromkeys(existing_li + linkedin.skills))
            if linkedin.technical_skills:
                skills["linkedin_technical_skills"] = list(dict.fromkeys(linkedin.technical_skills))
            if linkedin.soft_skills:
                skills["linkedin_soft_skills"] = list(dict.fromkeys(linkedin.soft_skills))
                existing_soft = skills.get("soft_skills", [])
                skills["soft_skills"] = list(dict.fromkeys(existing_soft + linkedin.soft_skills))
        if github and github.technologies:
            existing_gh = skills.get("github_technologies", [])
            skills["github_technologies"] = list(dict.fromkeys(existing_gh + github.technologies))
        if resume and resume.programming_languages:
            skills["programming_languages"] = list(dict.fromkeys(resume.programming_languages))
        elif github and github.languages:
            skills["programming_languages"] = list(github.languages.keys())

        merged["technical_skills"] = skills

        # Projects - merge resume + linkedin + github (enriching duplicates instead of duplicating)
        if resume and resume.projects:
            merged["projects"].extend(resume.projects)
        if linkedin and linkedin.projects:
            for proj in linkedin.projects:
                if not self._is_duplicate_project(proj, merged["projects"]):
                    merged["projects"].append(proj)
        if github and github.repositories:
            for repo in github.repositories:
                if (repo.get("description") or repo.get("readme_summary")) and not repo.get("is_fork"):
                    project = {
                        "title": repo.get("name"),
                        "description": repo.get("description") or repo.get("readme_summary"),
                        "technologies": repo.get("technologies", []),
                        "github_url": repo.get("url"),
                        "stars": repo.get("stars", 0),
                        "source": "github"
                    }
                    dup = self._find_duplicate_project(project, merged["projects"])
                    if dup is not None:
                        if not dup.get("github_url") and project.get("github_url"):
                            dup["github_url"] = project["github_url"]
                        if project.get("stars"):
                            dup["stars"] = project["stars"]
                        if not dup.get("description") and project.get("description"):
                            dup["description"] = project["description"]
                        dup["technologies"] = list(dict.fromkeys(
                            (dup.get("technologies") or []) + (project.get("technologies") or [])
                        ))
                    else:
                        merged["projects"].append(project)

        # Experience - merge resume internships + work + linkedin
        if resume and resume.internships:
            for exp in resume.internships:
                exp["source"] = "resume"
                merged["experience"].append(exp)
        if resume and resume.work_experience:
            for exp in resume.work_experience:
                exp["source"] = "resume"
                merged["experience"].append(exp)
        if linkedin and linkedin.internships:
            for exp in linkedin.internships:
                exp["source"] = "linkedin"
                if not self._is_duplicate_experience(exp, merged["experience"]):
                    merged["experience"].append(exp)
        if linkedin and linkedin.work_experience:
            for exp in linkedin.work_experience:
                exp["source"] = "linkedin"
                if not self._is_duplicate_experience(exp, merged["experience"]):
                    merged["experience"].append(exp)

        # Certifications
        if resume and resume.certifications:
            for cert in resume.certifications:
                cert["source"] = "resume"
                merged["certifications"].append(cert)
        if linkedin and linkedin.certifications:
            for cert in linkedin.certifications:
                cert["source"] = "linkedin"
                if not self._is_duplicate_certification(cert, merged["certifications"]):
                    merged["certifications"].append(cert)

        # Achievements
        if resume and resume.achievements:
            merged["achievements"].extend(resume.achievements)
        if linkedin and linkedin.achievements:
            for ach in linkedin.achievements:
                if ach not in merged["achievements"]:
                    merged["achievements"].append(ach)

        # Career Preferences - merge resume + linkedin interests
        if resume and resume.career_preferences:
            merged["career_preferences"].update(resume.career_preferences)
        if linkedin and linkedin.professional_interests:
            merged["career_preferences"]["interested_domains"] = linkedin.professional_interests

        # Additional Info
        if resume:
            if resume.positions_of_responsibility:
                merged["additional_info"]["positions_of_responsibility"] = resume.positions_of_responsibility
            if resume.extracurricular_activities:
                merged["additional_info"]["extracurricular_activities"] = resume.extracurricular_activities
            if resume.volunteer_experience:
                merged["additional_info"]["volunteer_experience"] = resume.volunteer_experience
        if linkedin and linkedin.volunteer_experience:
            existing_vol = merged["additional_info"].get("volunteer_experience", [])
            merged["additional_info"]["volunteer_experience"] = existing_vol + linkedin.volunteer_experience

        # Preserve student-confirmed fields so lower-confidence extracted data never overwrites them
        for field_path, confirmed_val in existing_confirmed.items():
            if "." in field_path:
                sec, key = field_path.split(".", 1)
                if isinstance(merged.get(sec), dict):
                    merged[sec][key] = confirmed_val

        return merged

    def _is_duplicate_education(self, new_edu: Dict, existing: List[Dict]) -> bool:
        """Check if education entry is duplicate."""
        new_inst = (new_edu.get("institution") or "").lower()
        new_degree = (new_edu.get("degree") or "").lower()
        for edu in existing:
            if (edu.get("institution") or "").lower() == new_inst and \
               (edu.get("degree") or "").lower() == new_degree:
                return True
        return False

    def _normalize_project_name(self, name: str) -> str:
        return "".join(ch for ch in (name or "").lower() if ch.isalnum())

    def _normalize_github_url(self, url: str) -> str:
        return (url or "").strip().lower().rstrip("/").removesuffix(".git")

    def _find_duplicate_project(self, new_proj: Dict, existing: List[Dict]) -> Optional[Dict]:
        """Return existing project dict if new_proj matches by normalized title or GitHub URL."""
        new_title = self._normalize_project_name(new_proj.get("title") or "")
        new_url = self._normalize_github_url(new_proj.get("github_url") or "")
        for proj in existing:
            if new_title and self._normalize_project_name(proj.get("title") or "") == new_title:
                return proj
            if new_url and self._normalize_github_url(proj.get("github_url") or "") == new_url:
                return proj
        return None

    def _is_duplicate_project(self, new_proj: Dict, existing: List[Dict]) -> bool:
        """Check if project is duplicate."""
        return self._find_duplicate_project(new_proj, existing) is not None

    def _is_duplicate_experience(self, new_exp: Dict, existing: List[Dict]) -> bool:
        """Check if experience entry is duplicate."""
        new_company = (new_exp.get("company") or "").lower()
        new_role = (new_exp.get("role") or "").lower()
        for exp in existing:
            if (exp.get("company") or "").lower() == new_company and \
               (exp.get("role") or "").lower() == new_role:
                return True
        return False

    def _is_duplicate_certification(self, new_cert: Dict, existing: List[Dict]) -> bool:
        """Check if certification is duplicate."""
        new_name = (new_cert.get("name") or "").lower()
        for cert in existing:
            if (cert.get("name") or "").lower() == new_name:
                return True
        return False

    def _identify_missing_fields(
        self,
        merged: Dict,
        linkedin: Optional[LinkedInExtractionResult],
        github: Optional[GitHubExtractionResult],
        resume: Optional[ResumeExtractionResult]
    ) -> List[Dict[str, Any]]:
        """Identify missing essential fields."""
        missing = []

        # Define essential fields with their section and check function
        essential_fields = [
            # Personal
            ("personal_info", "name", lambda m: m.get("personal_info", {}).get("name"), True, "Full name"),
            ("personal_info", "email", lambda m: m.get("personal_info", {}).get("email"), True, "Email address"),
            ("personal_info", "phone", lambda m: m.get("personal_info", {}).get("phone"), False, "Phone number"),
            ("personal_info", "location", lambda m: m.get("personal_info", {}).get("location") or m.get("personal_info", {}).get("address"), False, "Location/Address"),

            # Academic
            ("academic_info", "college", lambda m: self._get_college(m), True, "College/University name"),
            ("academic_info", "degree", lambda m: self._get_degree(m), True, "Degree program"),
            ("academic_info", "branch", lambda m: self._get_branch(m), True, "Branch/Specialization"),
            ("academic_info", "graduation_year", lambda m: self._get_graduation_year(m), True, "Graduation year"),
            ("academic_info", "cgpa", lambda m: m.get("academic_info", {}).get("cgpa"), False, "CGPA"),

            # Technical Skills
            ("technical_skills", "programming_languages", lambda m: m.get("technical_skills", {}).get("programming_languages"), True, "Programming languages"),
            ("technical_skills", "frameworks", lambda m: m.get("technical_skills", {}).get("frameworks"), False, "Frameworks"),
            ("technical_skills", "tools", lambda m: m.get("technical_skills", {}).get("tools"), False, "Tools"),

            # Projects
            ("projects", "projects", lambda m: m.get("projects"), True, "Projects"),

            # Experience
            ("experience", "experience", lambda m: m.get("experience"), False, "Internships/Work experience"),

            # Career Preferences
            ("career_preferences", "preferred_roles", lambda m: m.get("career_preferences", {}).get("preferred_roles"), True, "Preferred job roles"),
            ("career_preferences", "interested_domains", lambda m: m.get("career_preferences", {}).get("interested_domains"), True, "Interested domains"),
            ("career_preferences", "preferred_locations", lambda m: m.get("career_preferences", {}).get("preferred_locations"), False, "Preferred work locations"),
        ]

        for section, field_name, getter, is_essential, description in essential_fields:
            value = getter(merged)
            if not value or (isinstance(value, list) and len(value) == 0) or (isinstance(value, str) and not value.strip()):
                missing.append({
                    "section": section,
                    "field_name": field_name,
                    "description": description,
                    "is_essential": is_essential,
                    "suggested_sources": self._suggest_sources(field_name, linkedin, github, resume)
                })

        return missing

    def _get_college(self, merged: Dict) -> Optional[str]:
        """Extract college from merged data."""
        edu = merged.get("academic_info", {}).get("education", [])
        if edu and isinstance(edu, list) and len(edu) > 0:
            return edu[0].get("institution")
        return None

    def _get_degree(self, merged: Dict) -> Optional[str]:
        """Extract degree from merged data."""
        edu = merged.get("academic_info", {}).get("education", [])
        if edu and isinstance(edu, list) and len(edu) > 0:
            return edu[0].get("degree")
        return None

    def _get_branch(self, merged: Dict) -> Optional[str]:
        """Extract branch from merged data."""
        edu = merged.get("academic_info", {}).get("education", [])
        if edu and isinstance(edu, list) and len(edu) > 0:
            return edu[0].get("field_of_study")
        return None

    def _get_graduation_year(self, merged: Dict) -> Optional[str]:
        """Extract graduation year from merged data."""
        edu = merged.get("academic_info", {}).get("education", [])
        if edu and isinstance(edu, list) and len(edu) > 0:
            end_date = edu[0].get("end_date")
            if end_date:
                return end_date.split("-")[0]
        return None

    def _suggest_sources(
        self,
        field_name: str,
        linkedin: Optional[LinkedInExtractionResult],
        github: Optional[GitHubExtractionResult],
        resume: Optional[ResumeExtractionResult]
    ) -> List[str]:
        """Suggest which sources might have this field."""
        sources = []
        if linkedin and field_name in ["name", "email", "phone", "headline", "about", "location", "college", "degree", "branch", "graduation_year", "experience", "projects", "certifications", "achievements", "interested_domains"]:
            sources.append("linkedin")
        if github and field_name in ["programming_languages", "frameworks", "tools", "projects", "technologies"]:
            sources.append("github")
        if resume and field_name in ["name", "email", "phone", "location", "college", "degree", "branch", "graduation_year", "cgpa", "programming_languages", "frameworks", "tools", "projects", "experience", "certifications", "achievements", "positions_of_responsibility", "extracurricular_activities"]:
            sources.append("resume")
        return sources

    def _detect_conflicts(
        self,
        linkedin: Optional[LinkedInExtractionResult],
        github: Optional[GitHubExtractionResult],
        resume: Optional[ResumeExtractionResult]
    ) -> List[Dict[str, Any]]:
        """Detect conflicting information across sources."""
        conflicts = []

        # Compare education
        if linkedin and resume:
            li_edu = linkedin.education
            res_edu = resume.education

            if li_edu and res_edu:
                # Compare first education entry
                li_first = li_edu[0] if li_edu else {}
                res_first = res_edu[0] if res_edu else {}

                # Check institution
                li_inst = (li_first.get("institution") or "").lower().strip()
                res_inst = (res_first.get("institution") or "").lower().strip()
                if li_inst and res_inst and li_inst != res_inst:
                    # Fuzzy match
                    if not self._fuzzy_match(li_inst, res_inst):
                        conflicts.append({
                            "field": "academic_info.institution",
                            "description": "College/University name differs between LinkedIn and Resume",
                            "linkedin_value": li_first.get("institution"),
                            "resume_value": res_first.get("institution"),
                            "github_value": None,
                            "severity": "high"
                        })

                # Check degree
                li_deg = (li_first.get("degree") or "").lower().strip()
                res_deg = (res_first.get("degree") or "").lower().strip()
                if li_deg and res_deg and li_deg != res_deg:
                    if not self._fuzzy_match(li_deg, res_deg):
                        conflicts.append({
                            "field": "academic_info.degree",
                            "description": "Degree differs between LinkedIn and Resume",
                            "linkedin_value": li_first.get("degree"),
                            "resume_value": res_first.get("degree"),
                            "github_value": None,
                            "severity": "high"
                        })

                # Check graduation date
                li_end = li_first.get("end_date")
                res_end = res_first.get("end_date")
                if li_end and res_end:
                    li_year = li_end.split("-")[0] if "-" in li_end else li_end
                    res_year = res_end.split("-")[0] if "-" in res_end else res_end
                    if li_year != res_year:
                        conflicts.append({
                            "field": "academic_info.graduation_year",
                            "description": "Graduation year differs between LinkedIn and Resume",
                            "linkedin_value": li_year,
                            "resume_value": res_year,
                            "github_value": None,
                            "severity": "medium"
                        })

        # Compare CGPA (only resume has it typically, but check if linkedin has grade)
        if resume and resume.cgpa and linkedin:
            for edu in linkedin.education:
                grade = edu.get("grade", "")
                if "cgpa" in grade.lower() or "gpa" in grade.lower():
                    # Extract numeric value
                    import re
                    match = re.search(r'([\d.]+)', grade)
                    if match:
                        li_cgpa = float(match.group(1))
                        if abs(li_cgpa - resume.cgpa) > 0.5:  # Significant difference
                            conflicts.append({
                                "field": "academic_info.cgpa",
                                "description": "CGPA differs between LinkedIn and Resume",
                                "linkedin_value": str(li_cgpa),
                                "resume_value": str(resume.cgpa),
                                "github_value": None,
                                "severity": "high"
                            })
                    break

        # Compare skills
        if linkedin and resume:
            li_skills = set(s.lower() for s in linkedin.skills)
            res_skills = set()
            for cat, skills in resume.technical_skills.items():
                res_skills.update(s.lower() for s in skills)
            res_skills.update(s.lower() for s in resume.programming_languages)

            # Find skills only in one source (potential gaps, not conflicts)
            # But if same skill has different proficiency claims, that's a conflict
            # For now, just note missing skills as gaps

        return conflicts

    def _fuzzy_match(self, str1: str, str2: str, threshold: float = 0.8) -> bool:
        """Simple fuzzy string matching."""
        from difflib import SequenceMatcher
        return SequenceMatcher(None, str1, str2).ratio() >= threshold

    def _identify_unverified_fields(
        self,
        merged: Dict,
        linkedin: Optional[LinkedInExtractionResult],
        github: Optional[GitHubExtractionResult],
        resume: Optional[ResumeExtractionResult]
    ) -> List[Dict[str, Any]]:
        """Identify fields that need verification (single source only)."""
        unverified = []

        # Track which fields come from which sources
        field_sources = defaultdict(list)

        # This would be more comprehensive in production
        # For now, return empty list
        return unverified

    def _generate_questions(
        self,
        missing_fields: List[Dict],
        conflicting_fields: List[Dict],
        unverified_fields: List[Dict],
        linkedin: Optional[LinkedInExtractionResult] = None,
        github: Optional[GitHubExtractionResult] = None,
        resume: Optional[ResumeExtractionResult] = None,
    ) -> List[Dict[str, Any]]:
        """Generate questions for the conversational agent."""
        questions = []
        checked_sources = []
        if linkedin:
            checked_sources.append("LinkedIn data")
        if resume:
            checked_sources.append("resume")
        if github:
            checked_sources.append("GitHub")
        source_phrase = " or ".join(checked_sources) if checked_sources else "your uploaded data"

        # Priority 1: Conflicts (need resolution)
        for conflict in conflicting_fields:
            questions.append({
                "id": f"conflict_{conflict['field']}",
                "type": "conflict_resolution",
                "field": conflict["field"],
                "question": f"I found conflicting information for {conflict['description'].lower()}. "
                           f"LinkedIn says: '{conflict.get('linkedin_value', 'N/A')}', "
                           f"Resume says: '{conflict.get('resume_value', 'N/A')}'. "
                           f"Which is correct?",
                "options": [
                    {"value": conflict.get("linkedin_value"), "label": f"LinkedIn: {conflict.get('linkedin_value')}"},
                    {"value": conflict.get("resume_value"), "label": f"Resume: {conflict.get('resume_value')}"},
                    {"value": "other", "label": "I'll provide the correct value"}
                ],
                "is_essential": conflict.get("severity") == "high",
                "context": conflict["description"]
            })

        # Priority 2: Essential missing fields
        essential_missing = [f for f in missing_fields if f["is_essential"]]
        for field in essential_missing:
            questions.append({
                "id": f"missing_{field['section']}_{field['field_name']}",
                "type": "missing_essential",
                "field": f"{field['section']}.{field['field_name']}",
                "question": self._generate_missing_question(field, source_phrase),
                "field_name": field["field_name"],
                "section": field["section"],
                "description": field["description"],
                "is_essential": True,
                "validation": self._get_validation_rules(field["field_name"]),
                "suggested_sources": field.get("suggested_sources", [])
            })

        # Priority 3: Non-essential missing fields
        non_essential_missing = [f for f in missing_fields if not f["is_essential"]]
        for field in non_essential_missing:
            questions.append({
                "id": f"missing_{field['section']}_{field['field_name']}",
                "type": "missing_optional",
                "field": f"{field['section']}.{field['field_name']}",
                "question": self._generate_missing_question(field, source_phrase),
                "field_name": field["field_name"],
                "section": field["section"],
                "description": field["description"],
                "is_essential": False,
                "validation": self._get_validation_rules(field["field_name"]),
                "suggested_sources": field.get("suggested_sources", []),
                "skippable": True
            })

        return questions

    def _generate_missing_question(self, field: Dict, source_phrase: str = "your LinkedIn data or resume") -> str:
        """Generate natural language question for missing field."""
        templates = {
            "name": f"I could not find your full name in {source_phrase}. What is your full name?",
            "email": f"I could not find your email address in {source_phrase}. Could you provide it?",
            "phone": f"I could not find your phone number in {source_phrase}. Could you provide it?",
            "location": f"I could not find your address or location in {source_phrase}. What is your current city and state?",
            "college": "Which college/university are you attending or did you graduate from?",
            "degree": "What degree are you pursuing or have you completed?",
            "branch": "What is your major/branch/specialization?",
            "graduation_year": "What is your expected or actual graduation year?",
            "cgpa": f"I could not find your CGPA in {source_phrase}. What is your current CGPA? (optional)",
            "programming_languages": "Which programming languages are you proficient in? (comma-separated)",
            "frameworks": "Which frameworks do you have experience with? (comma-separated, optional)",
            "tools": "What development tools are you familiar with? (comma-separated, optional)",
            "projects": "Tell me about your key projects. For each: title, brief description, technologies used, and GitHub link if available.",
            "experience": "Do you have any internships or work experience? Please describe: company, role, duration, and key responsibilities.",
            "preferred_roles": "What type of roles are you looking for? (e.g., Software Engineer, Data Scientist, Frontend Developer)",
            "interested_domains": "Which technical domains interest you most? (e.g., AI/ML, Web Development, Cloud, Embedded Systems)",
            "preferred_locations": "Which cities/regions would you prefer to work in? (optional)",
        }

        field_name = field["field_name"]
        return templates.get(field_name, f"I could not find your {field['description'].lower()} in {source_phrase}. Could you provide it?")

    def _get_validation_rules(self, field_name: str) -> Dict[str, Any]:
        """Get validation rules for a field."""
        rules = {
            "email": {"type": "email", "pattern": r"^[^@]+@[^@]+\.[^@]+$"},
            "phone": {"type": "phone", "pattern": r"^[\+]?[\d\s\-\(\)]{10,}$"},
            "graduation_year": {"type": "year", "min": 2020, "max": 2030},
            "cgpa": {"type": "float", "min": 0, "max": 10},
            "programming_languages": {"type": "list", "min_items": 1},
            "projects": {"type": "list", "min_items": 1},
        }
        return rules.get(field_name, {"type": "text"})

    def _build_field_metadata(
        self,
        linkedin: Optional[LinkedInExtractionResult],
        github: Optional[GitHubExtractionResult],
        resume: Optional[ResumeExtractionResult]
    ) -> Tuple[Dict[str, List[str]], Dict[str, str], Dict[str, Dict[str, Any]]]:
        """Build field sources, confidence mapping, and detailed per-field metadata."""
        field_sources = defaultdict(list)
        field_confidence = {}
        field_metadata: Dict[str, Dict[str, Any]] = {}

        if linkedin:
            for key, meta in linkedin.field_metadata.items():
                field_sources[key].append(meta.get("source") or "linkedin")
                conf = linkedin.extraction_confidence.get(key, 0.5)
                field_confidence[key] = self._confidence_to_level(conf)
                field_metadata[key] = dict(meta)
            if not linkedin.field_metadata:
                for key in ["full_name", "email", "phone", "address", "headline", "about", "location", "education",
                           "work_experience", "internships", "certifications", "skills", "technical_skills",
                           "soft_skills", "achievements", "volunteer_experience", "projects", "professional_interests"]:
                    field_sources[key].append(linkedin.extraction_source or "linkedin")
                    conf = linkedin.extraction_confidence.get(key, 0.5)
                    field_confidence[key] = self._confidence_to_level(conf)

        if github:
            for key in ["username", "public_repos", "repositories", "languages", "technologies", "commit_activity"]:
                field_sources[key].append("github")
                conf = github.extraction_confidence.get(key, 0.5)
                field_confidence[key] = self._confidence_to_level(conf)

        if resume:
            for key in ["personal_info", "education", "cgpa", "technical_skills", "programming_languages",
                       "projects", "internships", "work_experience", "certifications", "achievements"]:
                field_sources[key].append("resume")
                conf = resume.extraction_confidence.get(key, 0.5)
                field_confidence[key] = self._confidence_to_level(conf)

        return dict(field_sources), field_confidence, field_metadata

    def _confidence_to_level(self, conf: float) -> str:
        """Convert numeric confidence to level."""
        if conf >= 0.8:
            return "high"
        elif conf >= 0.6:
            return "medium"
        return "low"