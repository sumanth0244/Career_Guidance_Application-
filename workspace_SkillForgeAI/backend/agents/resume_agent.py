"""Resume Analysis Agent - extracts structured data from PDF resumes."""
import base64
import io
import re
from typing import Any, Dict, List, Optional
import structlog

import fitz  # PyMuPDF
try:
    import pdfplumber
except ImportError:
    pdfplumber = None

from agents.base import BaseAgent
from schemas.agent import AgentType, ResumeExtractionResult

logger = structlog.get_logger(__name__)

TECH_KEYWORDS: Dict[str, List[str]] = {
    "programming_languages": [
        "python", "java", "javascript", "typescript", "c++", "c#", "go", "rust",
        "swift", "kotlin", "php", "ruby", "scala", "r", "matlab", "sql", "html", "css", "c"
    ],
    "frameworks": [
        "react", "react.js", "vue", "vue.js", "angular", "next.js", "nuxt", "svelte",
        "django", "flask", "fastapi", "spring", "spring boot", "express.js", "express",
        "node.js", "nodejs", "nestjs", "laravel", "rails", ".net", "tailwind css",
        "tailwindcss", "bootstrap", "redux", "tensorflow", "pytorch", "keras", "scikit-learn"
    ],
    "tools": [
        "git", "github", "gitlab", "docker", "kubernetes", "jenkins", "github actions",
        "gitlab ci", "terraform", "ansible", "vagrant", "webpack", "vite", "npm", "yarn",
        "postman", "swagger", "jira", "confluence", "vs code", "intellij", "figma", "linux"
    ],
    "databases": [
        "postgresql", "postgres", "mysql", "mongodb", "redis", "elasticsearch",
        "cassandra", "dynamodb", "firebase", "sqlite", "oracle", "sql server", "mariadb"
    ],
    "cloud": [
        "aws", "azure", "gcp", "google cloud", "heroku", "vercel", "netlify",
        "digitalocean", "linode", "cloudflare"
    ],
}

SOFT_SKILL_LIST = [
    "communication", "leadership", "teamwork", "collaboration", "problem solving",
    "problem-solving", "critical thinking", "time management", "adaptability",
    "creativity", "public speaking", "presentation", "mentoring", "project management",
    "agile", "scrum", "analytical thinking", "attention to detail", "interpersonal",
]

SECTION_HEADING_PATTERNS: Dict[str, str] = {
    "personal": r"^(?:personal\s*(?:information|details)|contact(?:\s*(?:information|details))?)$",
    "summary": r"^(?:summary|about(?:\s*me)?|profile(?:\s*summary)?|objective|career\s*objective)$",
    "education": r"^(?:education|academic(?:\s*(?:background|details|qualifications?))?|qualifications?)$",
    "skills": r"^(?:technical\s*skills|skills(?:\s*(?:&|and)\s*technologies)?|core\s*competencies|technologies(?:\s*(?:&|and)\s*tools)?)$",
    "projects": r"^(?:projects?|academic\s*projects?|personal\s*projects?|key\s*projects?)$",
    "experience": r"^(?:(?:work\s*|professional\s*)?experience|employment(?:\s*history)?|internships?(?:\s*(?:&|and)\s*experience)?)$",
    "certifications": r"^(?:certifications?(?:\s*(?:&|and)\s*licenses?)?|certificates?|licenses?)$",
    "achievements": r"^(?:achievements?|awards?(?:\s*(?:&|and)\s*honors?)?|honors?(?:\s*(?:&|and)\s*awards?)?|accomplishments?|hackathons?(?:\s*(?:&|and)\s*competitions?)?)$",
    "positions": r"^(?:positions?\s*of\s*responsibility|leadership(?:\s*(?:&|and)\s*responsibilities)?|responsibilities)$",
    "volunteer": r"^(?:volunteer(?:ing)?(?:\s*experience)?|community\s*(?:service|involvement))$",
    "extracurricular": r"^(?:extracurricular(?:\s*activities)?|activities(?:\s*(?:&|and)\s*interests)?|co-curricular(?:\s*activities)?)$",
    "career": r"^(?:career\s*(?:preferences|interests|goals)|interests)$",
}


class ResumeAnalysisAgent(BaseAgent):
    """Agent for extracting structured information from PDF resumes."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(AgentType.RESUME_ANALYSIS, config)
        self.use_llm = config.get("use_llm", True) if config else True

    async def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Extract information from resume PDF."""
        self.update_progress(10, "Initializing resume analysis")

        resume_base64 = input_data.get("resume_file_base64")
        resume_file_name = input_data.get("resume_file_name", "resume.pdf")

        if not resume_base64:
            raise ValueError("Resume file (base64) must be provided")

        if "," in resume_base64 and resume_base64.strip().startswith("data:"):
            resume_base64 = resume_base64.split(",", 1)[1]

        self.update_progress(20, "Decoding and validating PDF")

        try:
            pdf_bytes = base64.b64decode(resume_base64)
        except Exception as e:
            raise ValueError(f"Invalid base64 encoding: {str(e)}") from e

        if not self._is_valid_pdf(pdf_bytes):
            raise ValueError("Invalid or corrupted PDF file")

        self.update_progress(30, "Extracting text from PDF")

        text_pymupdf = self._extract_with_pymupdf(pdf_bytes)
        text_pdfplumber = self._extract_with_pdfplumber(pdf_bytes)
        full_text = text_pymupdf if len(text_pymupdf) >= len(text_pdfplumber) else text_pdfplumber

        if not full_text or len(full_text.strip()) < 30:
            raise ValueError("Could not extract sufficient text from PDF. Ensure it is not a scanned image.")

        self.update_progress(50, "Parsing resume sections")
        result = await self._parse_resume(full_text, resume_file_name)

        self.update_progress(90, "Structuring extracted data")
        return result.model_dump()

    def _is_valid_pdf(self, pdf_bytes: bytes) -> bool:
        return pdf_bytes[:4] == b"%PDF"

    def _extract_with_pymupdf(self, pdf_bytes: bytes) -> str:
        try:
            doc = fitz.open(stream=pdf_bytes, filetype="pdf")
            text = "\n".join(page.get_text() for page in doc)
            doc.close()
            return text
        except Exception as e:
            logger.warning("PyMuPDF extraction failed", error=str(e))
            return ""

    def _extract_with_pdfplumber(self, pdf_bytes: bytes) -> str:
        if pdfplumber is None:
            return ""
        try:
            parts = []
            with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
                for page in pdf.pages:
                    page_text = page.extract_text()
                    if page_text:
                        parts.append(page_text)
            return "\n".join(parts)
        except Exception as e:
            logger.warning("pdfplumber extraction failed", error=str(e))
            return ""

    async def _parse_resume(self, text: str, file_name: str) -> ResumeExtractionResult:
        """Parse resume text into structured data while preserving line breaks."""
        cleaned = self._clean_text(text)
        sections = self._identify_sections(cleaned)

        personal_info = self._extract_personal_info(cleaned, sections)
        education = self._extract_education(cleaned, sections)
        cgpa = self._extract_cgpa(cleaned, sections)
        technical_skills = self._extract_technical_skills(cleaned, sections)
        soft_skills = self._extract_soft_skills(cleaned, sections)
        programming_languages = technical_skills.get("programming_languages", [])
        projects = self._extract_projects(cleaned, sections)
        internships = self._extract_experience(cleaned, sections, "internship")
        work_experience = self._extract_experience(cleaned, sections, "work")
        certifications, hackathon_achievements = self._extract_certifications(cleaned, sections)
        achievements = self._extract_achievements(cleaned, sections)
        for item in hackathon_achievements:
            if item not in achievements:
                achievements.append(item)
        positions = self._extract_positions(cleaned, sections)
        volunteer_experience = self._extract_volunteer(cleaned, sections)
        extracurricular = self._extract_extracurricular(cleaned, sections)
        career_preferences = self._extract_career_preferences(cleaned, sections)

        return ResumeExtractionResult(
            personal_info=personal_info,
            education=education,
            cgpa=cgpa,
            technical_skills=technical_skills,
            soft_skills=soft_skills,
            programming_languages=programming_languages,
            projects=projects,
            internships=internships,
            work_experience=work_experience,
            certifications=certifications,
            achievements=achievements,
            positions_of_responsibility=positions,
            volunteer_experience=volunteer_experience,
            extracurricular_activities=extracurricular,
            career_preferences=career_preferences,
            extraction_confidence={
                "personal_info": 0.85 if personal_info else 0.0,
                "education": 0.9 if education else 0.0,
                "cgpa": 0.85 if cgpa is not None else 0.0,
                "technical_skills": 0.85 if technical_skills else 0.0,
                "soft_skills": 0.8 if soft_skills else 0.0,
                "programming_languages": 0.9 if programming_languages else 0.0,
                "projects": 0.85 if projects else 0.0,
                "internships": 0.85 if internships else 0.0,
                "work_experience": 0.85 if work_experience else 0.0,
                "certifications": 0.9 if certifications else 0.0,
                "achievements": 0.8 if achievements else 0.0,
            },
        )

    def _clean_text(self, text: str) -> str:
        """Normalize whitespace within lines while preserving line breaks."""
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        # Replace common bullet symbols with standard '- '
        text = re.sub(r"[•●▪◦]", "- ", text)
        # Keep ASCII printable + newlines
        text = re.sub(r"[^\x20-\x7E\n]", " ", text)
        lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
        return "\n".join(line for line in lines if line)

    def _identify_sections(self, text: str) -> Dict[str, str]:
        """Identify resume sections by matching line-level headings."""
        lines = text.split("\n")
        heading_indices: List[tuple[int, str]] = []

        for idx, line in enumerate(lines):
            candidate = line.strip(" :|-_").strip()
            if not candidate or len(candidate) > 60:
                continue
            for sec_name, pattern in SECTION_HEADING_PATTERNS.items():
                if re.match(pattern, candidate, re.IGNORECASE):
                    heading_indices.append((idx, sec_name))
                    break

        sections: Dict[str, str] = {}
        if heading_indices:
            first_idx = heading_indices[0][0]
            if first_idx > 0:
                sections["header"] = "\n".join(lines[:first_idx])
            for pos, (start_idx, sec_name) in enumerate(heading_indices):
                end_idx = heading_indices[pos + 1][0] if pos + 1 < len(heading_indices) else len(lines)
                body = "\n".join(lines[start_idx + 1 : end_idx]).strip()
                if body:
                    if sec_name in sections:
                        sections[sec_name] += "\n" + body
                    else:
                        sections[sec_name] = body
        else:
            sections["header"] = text

        return sections

    def _extract_personal_info(self, text: str, sections: Dict[str, str]) -> Dict[str, Any]:
        """Extract personal details from header/personal section."""
        info: Dict[str, Any] = {}
        header_text = sections.get("header") or sections.get("personal") or "\n".join(text.split("\n")[:10])
        search_text = f"{header_text}\n{sections.get('personal', '')}".strip()

        email_match = re.search(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b", search_text)
        if email_match:
            info["email"] = email_match.group()

        phone_match = re.search(r"(?:\+?\d{1,3}[-.\s]?)?(?:\(?\d{3,5}\)?[-.\s]?)?\d{3,5}[-.\s]?\d{4,5}", search_text)
        if phone_match:
            digits = re.sub(r"\D", "", phone_match.group())
            if len(digits) >= 10:
                info["phone"] = phone_match.group().strip()

        linkedin_match = re.search(r"(?:https?://)?(?:www\.)?linkedin\.com/in/[\w-]+", search_text, re.IGNORECASE)
        if linkedin_match:
            info["linkedin"] = linkedin_match.group()

        github_match = re.search(r"(?:https?://)?(?:www\.)?github\.com/[\w-]+", search_text, re.IGNORECASE)
        if github_match:
            info["github"] = github_match.group()

        # City, State (supports both 2-letter US codes and Indian/international cities)
        loc_match = re.search(
            r"\b([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)*,\s*(?:[A-Z]{2}|[A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)*))\b",
            search_text,
        )
        if loc_match:
            loc_val = loc_match.group(1).strip()
            if "@" not in loc_val and "http" not in loc_val.lower():
                info["location"] = loc_val

        # Address line if explicitly labeled
        addr_match = re.search(r"(?i)address[:\s]+([^\n]+)", search_text)
        if addr_match:
            info["address"] = addr_match.group(1).strip()

        # Name: first clean line in header that isn't an email/URL/phone/heading
        for line in header_text.split("\n"):
            clean_line = line.strip()
            if not clean_line:
                continue
            if any(tok in clean_line.lower() for tok in ("@", "http", "linkedin.com", "github.com", "resume", "curriculum")):
                continue
            if re.match(r"^[\d\s+\-()]+$", clean_line):
                continue
            words = [w for w in re.split(r"\s+", clean_line) if w]
            if 2 <= len(words) <= 5 and len(clean_line) <= 50:
                info["name"] = clean_line
                break

        # Headline / About from summary section if present
        if sections.get("summary"):
            summary_text = sections["summary"].strip()
            info["about"] = summary_text[:500]
            first_sentence = summary_text.split(".")[0].strip()
            if 10 <= len(first_sentence) <= 120:
                info["headline"] = first_sentence

        return info

    def _extract_education(self, text: str, sections: Dict[str, str]) -> List[Dict[str, Any]]:
        """Extract separated education entries with college, degree, branch, dates, and grade."""
        section_text = sections.get("education", "")
        if not section_text:
            return []

        degree_re = re.compile(
            r"(?i)\b(Bachelor\s+of\s+Engineering|Bachelor\s+of\s+Technology|Bachelor\s+of\s+Science|"
            r"Master\s+of\s+Engineering|Master\s+of\s+Technology|Master\s+of\s+Science|"
            r"B\.?E\.?|B\.?Tech|B\.?S\.?c?|M\.?E\.?|M\.?Tech|M\.?S\.?c?|Ph\.?D\.?|Diploma)\b"
            r"(?:\s*(?:in|of|-)\s*([^\n,|]+))?"
        )
        college_re = re.compile(
            r"(?i)([A-Z][A-Za-z0-9&.,'\s-]{2,60}?\b(?:University|Institute(?:\s+of\s+[A-Za-z\s]+)?|College(?:\s+of\s+[A-Za-z\s]+)?|School|Polytechnic)\b)"
        )
        expected_year_re = re.compile(
            r"(?i)(?:expected|graduating|graduation|class\s+of)?\s*(?:(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+)?(20\d{2})"
        )
        range_re = re.compile(
            r"(?i)((?:(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+)?20\d{2})\s*[-–to]+\s*((?:(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+)?20\d{2}|present|current|expected\s+20\d{2})"
        )

        education: List[Dict[str, Any]] = []
        current: Dict[str, Any] = {}

        def _flush():
            nonlocal current
            if current and (current.get("institution") or current.get("degree")):
                education.append(current)
            current = {}

        for raw_line in section_text.split("\n"):
            line = raw_line.strip(" -")
            if not line:
                continue

            deg_m = degree_re.search(line)
            col_m = college_re.search(line)

            # Start a new entry if current already has both institution & degree and a new one appears
            if col_m and current.get("institution"):
                _flush()
            elif deg_m and current.get("degree") and not col_m:
                _flush()

            if col_m:
                current["institution"] = col_m.group(1).strip(" ,.-")

            if deg_m:
                current["degree"] = deg_m.group(1).strip()
                branch = (deg_m.group(2) or "").strip(" ,.-")
                # Strip trailing year/CGPA from branch if on same line
                branch = re.split(r"(?i)\b(?:20\d{2}|cgpa|gpa|expected|september|january|june|july)\b", branch)[0].strip(" ,.-")
                if branch:
                    current["field_of_study"] = branch

            range_m = range_re.search(line)
            if range_m:
                current["start_date"] = range_m.group(1).strip()
                current["end_date"] = range_m.group(2).strip()
            elif not current.get("end_date"):
                exp_m = expected_year_re.search(line)
                if exp_m and ("expected" in line.lower() or "graduat" in line.lower() or re.search(r"\b20\d{2}\b", line)):
                    current["end_date"] = exp_m.group(1)

            grade_m = re.search(r"(?i)(cgpa|gpa|grade|percentage)[:\s]*([\d.]+(?:\s*/\s*\d+(?:\.\d+)?)?%?)", line)
            if grade_m:
                current["grade"] = f"{grade_m.group(1).upper()}: {grade_m.group(2).strip()}"

        _flush()
        return education

    def _extract_cgpa(self, text: str, sections: Dict[str, str]) -> Optional[float]:
        search_texts = [sections.get("education", ""), text]
        for search_text in search_texts:
            patterns = [
                r"(?i)cgpa[:\s]*([\d.]+)\s*/\s*10",
                r"(?i)cgpa[:\s]*([\d.]+)",
                r"(?i)gpa[:\s]*([\d.]+)\s*/\s*4",
                r"(?i)gpa[:\s]*([\d.]+)",
                r"(?i)percentage[:\s]*([\d.]+)\s*%",
            ]
            for pattern in patterns:
                match = re.search(pattern, search_text)
                if match:
                    value = float(match.group(1))
                    if "gpa" in pattern.lower() and ("/4" in pattern.lower() or value <= 4.0):
                        value = value * 2.5
                    return round(value, 2)
        return None

    def _extract_technical_skills(self, text: str, sections: Dict[str, str]) -> Dict[str, List[str]]:
        """Extract categorized technical skills using token-safe matching."""
        skills: Dict[str, List[str]] = {cat: [] for cat in TECH_KEYWORDS}
        section_text = sections.get("skills") or text
        text_lower = section_text.lower()

        display_map = {
            "c++": "C++", "c#": "C#", ".net": ".NET", "sql": "SQL", "html": "HTML",
            "css": "CSS", "aws": "AWS", "gcp": "GCP", "php": "PHP", "c": "C", "r": "R",
            "node.js": "Node.js", "nodejs": "Node.js", "express.js": "Express.js",
            "react.js": "React", "vue.js": "Vue.js", "next.js": "Next.js",
            "mongodb": "MongoDB", "postgresql": "PostgreSQL", "mysql": "MySQL",
            "fastapi": "FastAPI", "typescript": "TypeScript", "javascript": "JavaScript",
            "vs code": "VS Code", "tailwind css": "Tailwind CSS", "tailwindcss": "Tailwind CSS",
        }

        for category, keywords in TECH_KEYWORDS.items():
            for kw in keywords:
                escaped = re.escape(kw)
                pattern = rf"(?<![a-z0-9]){escaped}(?![a-z0-9])"
                if re.search(pattern, text_lower):
                    formatted = display_map.get(kw, kw.title())
                    if formatted not in skills[category]:
                        skills[category].append(formatted)

        return {k: v for k, v in skills.items() if v}

    def _extract_soft_skills(self, text: str, sections: Dict[str, str]) -> List[str]:
        section_text = (sections.get("skills") or "") + "\n" + (sections.get("summary") or "")
        text_lower = section_text.lower()
        found = []
        for sk in SOFT_SKILL_LIST:
            if re.search(rf"(?<![a-z]){re.escape(sk)}(?![a-z])", text_lower):
                formatted = sk.title()
                if formatted not in found:
                    found.append(formatted)
        return found

    def _extract_programming_languages(self, text: str, sections: Dict[str, str]) -> List[str]:
        return self._extract_technical_skills(text, sections).get("programming_languages", [])

    def _extract_projects(self, text: str, sections: Dict[str, str]) -> List[Dict[str, Any]]:
        """Extract each project as its own structured record."""
        section_text = sections.get("projects", "")
        if not section_text:
            return []

        lines = section_text.split("\n")
        blocks: List[List[str]] = []
        current_block: List[str] = []

        for line in lines:
            stripped = line.strip()
            if not stripped:
                continue
            is_bullet = stripped.startswith("- ")
            is_meta_line = bool(re.match(r"(?i)^(technologies?|tech\s*stack|tools|github|repo|link|url|role)\s*:", stripped.lstrip("- ")))
            is_new_project_header = (
                not is_bullet
                and not is_meta_line
                and len(stripped) <= 120
                and (
                    " | " in stripped
                    or " - " in stripped
                    or " — " in stripped
                    or bool(re.match(r"^\d+[\.)]\s+", stripped))
                    or (len(current_block) >= 2 and not stripped.endswith("."))
                )
            )
            if is_new_project_header and current_block:
                blocks.append(current_block)
                current_block = [stripped]
            else:
                current_block.append(stripped)

        if current_block:
            blocks.append(current_block)

        all_tech_flat = [kw for kws in TECH_KEYWORDS.values() for kw in kws]
        projects: List[Dict[str, Any]] = []

        for block in blocks:
            block_text = "\n".join(block)
            if len(block_text) < 15:
                continue
            first_line = re.sub(r"^\d+[\.)]\s+", "", block[0].lstrip("- ")).strip()
            title = first_line
            inline_desc = ""
            for sep in (" - ", " — ", " | ", ": "):
                if sep in first_line:
                    parts = first_line.split(sep, 1)
                    title = parts[0].strip()
                    inline_desc = parts[1].strip()
                    break

            desc_lines = [inline_desc] if inline_desc else []
            role = ""
            github_url = ""
            techs: List[str] = []

            for l in block[1:]:
                clean_l = l.lstrip("- ").strip()
                if re.match(r"(?i)^role\s*:", clean_l):
                    role = clean_l.split(":", 1)[1].strip()
                elif re.match(r"(?i)^(github|repo|link|url)\s*:", clean_l):
                    gh_m = re.search(r"(?:https?://)?github\.com/[\w-]+/[\w.-]+", clean_l, re.IGNORECASE)
                    if gh_m:
                        url = gh_m.group()
                        github_url = url if url.startswith("http") else f"https://{url}"
                elif re.match(r"(?i)^(technologies?|tech\s*stack|tools)\s*:", clean_l):
                    raw_techs = clean_l.split(":", 1)[1]
                    for t in re.split(r"[,|/]", raw_techs):
                        t_clean = t.strip()
                        if t_clean and t_clean not in techs:
                            techs.append(t_clean)
                else:
                    desc_lines.append(clean_l)

            if not github_url:
                gh_m = re.search(r"(?:https?://)?github\.com/[\w-]+/[\w.-]+", block_text, re.IGNORECASE)
                if gh_m:
                    url = gh_m.group()
                    github_url = url if url.startswith("http") else f"https://{url}"

            block_lower = block_text.lower()
            for kw in all_tech_flat:
                if len(kw) <= 2:
                    continue
                if re.search(rf"(?<![a-z0-9]){re.escape(kw)}(?![a-z0-9])", block_lower):
                    formatted = kw.title()
                    if formatted.lower() not in {t.lower() for t in techs}:
                        techs.append(formatted)

            projects.append({
                "title": title[:100],
                "description": " ".join(d for d in desc_lines if d)[:500],
                "technologies": techs,
                "github_url": github_url,
                "role": role,
                "source": "resume",
            })

        return projects[:10]

    def _extract_experience(self, text: str, sections: Dict[str, str], exp_type: str) -> List[Dict[str, Any]]:
        section_text = sections.get("experience", "")
        if not section_text:
            return []

        type_keywords = {
            "internship": ["intern", "internship", "trainee", "summer"],
            "work": ["engineer", "developer", "analyst", "consultant", "manager", "lead", "architect"],
        }

        lines = section_text.split("\n")
        blocks: List[List[str]] = []
        cur: List[str] = []
        for line in lines:
            stripped = line.strip()
            if not stripped:
                continue
            if not stripped.startswith("- ") and (
                re.search(r"(?i)\s+(?:at|@)\s+", stripped) or re.search(r"\s+[-–—]\s+", stripped)
            ) and cur:
                blocks.append(cur)
                cur = [stripped]
            else:
                cur.append(stripped)
        if cur:
            blocks.append(cur)

        experience: List[Dict[str, Any]] = []
        for block in blocks:
            entry = "\n".join(block)
            if len(entry) < 15:
                continue
            entry_lower = entry.lower()
            is_intern = any(kw in entry_lower for kw in type_keywords["internship"])
            if exp_type == "internship" and not is_intern:
                continue
            if exp_type == "work" and is_intern:
                continue

            exp = {
                "company": "",
                "role": "",
                "description": " ".join(l.lstrip("- ") for l in block[1:])[:500] if len(block) > 1 else entry[:500],
                "start_date": "",
                "end_date": "",
                "location": "",
                "type": exp_type,
            }

            first = block[0].lstrip("- ").strip()
            m_at = re.match(r"(?i)^([^@\n]+?)\s+(?:at|@)\s+([^,\n]+)", first)
            m_dash = re.match(r"(?i)^([^-\n]+?)\s*[-–—]\s*([^,\n]+)", first)
            if m_at:
                exp["role"] = m_at.group(1).strip()
                exp["company"] = m_at.group(2).strip()
            elif m_dash:
                exp["role"] = m_dash.group(1).strip()
                exp["company"] = m_dash.group(2).strip()
            else:
                exp["role"] = first

            date_match = re.search(
                r"(?i)((?:(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+)?20\d{2})\s*[-–]\s*((?:(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+)?20\d{2}|present|current)",
                entry,
            )
            if date_match:
                exp["start_date"] = date_match.group(1).strip()
                exp["end_date"] = date_match.group(2).strip()

            experience.append(exp)

        return experience[:10]

    def _extract_certifications(self, text: str, sections: Dict[str, str]) -> tuple[List[Dict[str, Any]], List[str]]:
        """Extract certifications, separating out hackathon participation without a certificate."""
        certifications: List[Dict[str, Any]] = []
        hackathon_achievements: List[str] = []
        section_text = sections.get("certifications", "")
        if not section_text:
            return certifications, hackathon_achievements

        for raw_line in section_text.split("\n"):
            line = raw_line.lstrip("- ").strip()
            if len(line) < 6:
                continue
            lower = line.lower()
            if "hackathon" in lower and not any(w in lower for w in ("certificate", "certified", "credential")):
                hackathon_achievements.append(line[:200])
                continue

            parts = [p.strip() for p in re.split(r"\s+[-–—]\s+|\s*\|\s*", line)]
            cert = {
                "name": parts[0][:120],
                "issuing_organization": parts[1] if len(parts) > 1 else "",
                "issue_date": parts[2] if len(parts) > 2 else "",
                "credential_id": "",
                "credential_url": "",
                "source": "resume",
            }
            if not cert["issuing_organization"]:
                org_match = re.search(r"(?i)(?:by|from|issued by)\s+([^,\n]+)", line)
                if org_match:
                    cert["issuing_organization"] = org_match.group(1).strip()
            if not cert["issue_date"]:
                date_match = re.search(r"(20\d{2})", line)
                if date_match:
                    cert["issue_date"] = date_match.group(1)
            url_m = re.search(r"https?://\S+", line)
            if url_m:
                cert["credential_url"] = url_m.group()
            cred_m = re.search(r"(?i)(?:id|credential)[:\s#]*([A-Za-z0-9-]+)", line)
            if cred_m:
                cert["credential_id"] = cred_m.group(1)

            certifications.append(cert)

        return certifications[:15], hackathon_achievements

    def _extract_achievements(self, text: str, sections: Dict[str, str]) -> List[str]:
        achievements: List[str] = []
        section_text = sections.get("achievements", "")
        for raw_line in section_text.split("\n"):
            line = raw_line.lstrip("- ").strip()
            if 6 < len(line) < 220:
                achievements.append(line)
        return achievements[:15]

    def _extract_positions(self, text: str, sections: Dict[str, str]) -> List[str]:
        positions: List[str] = []
        for raw_line in sections.get("positions", "").split("\n"):
            line = raw_line.lstrip("- ").strip()
            if 4 < len(line) < 160:
                positions.append(line)
        return positions[:10]

    def _extract_volunteer(self, text: str, sections: Dict[str, str]) -> List[Dict[str, Any]]:
        volunteer: List[Dict[str, Any]] = []
        for raw_line in sections.get("volunteer", "").split("\n"):
            line = raw_line.lstrip("- ").strip()
            if len(line) < 5:
                continue
            parts = [p.strip() for p in re.split(r"\s+[-–—|]\s+|\s+at\s+", line, maxsplit=1)]
            volunteer.append({
                "role": parts[0],
                "organization": parts[1] if len(parts) > 1 else "",
                "description": line,
                "source": "resume",
            })
        return volunteer[:10]

    def _extract_extracurricular(self, text: str, sections: Dict[str, str]) -> List[str]:
        activities: List[str] = []
        for raw_line in sections.get("extracurricular", "").split("\n"):
            line = raw_line.lstrip("- ").strip()
            if 4 < len(line) < 160:
                activities.append(line)
        return activities[:10]

    def _extract_career_preferences(self, text: str, sections: Dict[str, str]) -> Dict[str, Any]:
        prefs: Dict[str, Any] = {}
        career_text = (sections.get("career") or "") + "\n" + (sections.get("summary") or "")
        role_matches = re.findall(
            r"(?i)\b(software engineer|full[- ]stack developer|backend developer|frontend developer|data scientist|ml engineer|machine learning engineer|devops engineer|cloud engineer)\b",
            career_text,
        )
        if role_matches:
            prefs["preferred_roles"] = list(dict.fromkeys(r.title() for r in role_matches))
        return prefs
