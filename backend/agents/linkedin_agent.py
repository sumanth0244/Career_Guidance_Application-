"""LinkedIn Research Agent - extracts profile data from authorized LinkedIn exports and OAuth 2.0 API."""
import base64
import csv
import io
import json
import zipfile
from typing import Any, Dict, List, Optional, Tuple
import httpx
import structlog

from agents.base import BaseAgent
from schemas.agent import AgentType, LinkedInExtractionResult

logger = structlog.get_logger(__name__)

TECHNICAL_SKILL_KEYWORDS = {
    "python", "java", "javascript", "typescript", "c", "c++", "c#", "go", "rust", "ruby",
    "php", "swift", "kotlin", "scala", "r", "sql", "nosql", "html", "css", "sass",
    "react", "angular", "vue", "svelte", "next.js", "nuxt", "node.js", "express",
    "django", "flask", "fastapi", "spring", "spring boot", "rails", ".net",
    "postgresql", "mysql", "sqlite", "mongodb", "redis", "elasticsearch", "oracle",
    "aws", "gcp", "azure", "docker", "kubernetes", "terraform", "ansible", "jenkins",
    "git", "github", "gitlab", "ci/cd", "linux", "bash", "graphql", "rest", "grpc",
    "tensorflow", "pytorch", "keras", "scikit-learn", "pandas", "numpy", "opencv",
    "machine learning", "deep learning", "nlp", "data science", "data structures",
    "algorithms", "microservices", "tailwind", "vite", "webpack", "figma",
}

SOFT_SKILL_KEYWORDS = {
    "communication", "leadership", "teamwork", "collaboration", "problem solving",
    "problem-solving", "critical thinking", "time management", "adaptability",
    "creativity", "public speaking", "presentation", "mentoring", "project management",
    "agile", "scrum", "negotiation", "conflict resolution", "decision making",
    "analytical thinking", "attention to detail", "organization", "interpersonal",
}


class LinkedInResearchAgent(BaseAgent):
    """Agent for extracting student profile information from LinkedIn exports and authorized API."""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(AgentType.LINKEDIN_RESEARCH, config)

    async def execute(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        """Extract information from LinkedIn export, OAuth 2.0 API, or report URL-only limitation."""
        self.update_progress(10, "Initializing LinkedIn extraction")

        linkedin_url = input_data.get("linkedin_url")
        linkedin_data = input_data.get("linkedin_data")
        linkedin_file_base64 = input_data.get("linkedin_file_base64")
        linkedin_file_name = input_data.get("linkedin_file_name") or ""
        linkedin_access_token = input_data.get("linkedin_access_token")

        if not any([linkedin_url, linkedin_data, linkedin_file_base64, linkedin_access_token]):
            raise ValueError(
                "Provide LinkedIn export data (JSON/CSV/ZIP), an authorized OAuth 2.0 token, or a LinkedIn URL"
            )

        self.update_progress(30, "Processing LinkedIn data")

        if linkedin_file_base64:
            result = await self._parse_uploaded_file(linkedin_file_base64, linkedin_file_name)
        elif linkedin_data:
            result = await self._parse_raw_text_or_json(linkedin_data)
        elif linkedin_access_token:
            result = await self._extract_from_oauth_api(linkedin_access_token)
        else:
            result = self._handle_url_only(linkedin_url)

        self.update_progress(90, "Structuring extracted data")
        return result.model_dump()

    async def _parse_uploaded_file(self, file_base64: str, file_name: str) -> LinkedInExtractionResult:
        """Decode base64 file and dispatch to ZIP, JSON, or CSV parser."""
        if "," in file_base64 and file_base64.strip().startswith("data:"):
            file_base64 = file_base64.split(",", 1)[1]

        try:
            raw_bytes = base64.b64decode(file_base64)
        except Exception as exc:
            raise ValueError(f"Invalid base64 LinkedIn export file: {exc}") from exc

        lower_name = file_name.lower()
        is_zip = lower_name.endswith(".zip") or raw_bytes[:4] == b"PK\x03\x04"

        if is_zip:
            return await self._parse_linkedin_zip(raw_bytes, file_name or "linkedin_export.zip")

        text = raw_bytes.decode("utf-8-sig", errors="replace").strip()
        if lower_name.endswith(".json") or text.startswith("{") or text.startswith("["):
            return await self._parse_linkedin_export(text, source_label=f"linkedin_export_json:{file_name or 'data.json'}")

        return await self._parse_linkedin_csv(text, file_name=file_name or "Profile.csv")

    async def _parse_raw_text_or_json(self, linkedin_data: Any) -> LinkedInExtractionResult:
        """Parse pasted JSON or CSV text."""
        if isinstance(linkedin_data, dict):
            return await self._parse_linkedin_export(linkedin_data)
        text = str(linkedin_data).strip()
        if text.startswith("{") or text.startswith("["):
            return await self._parse_linkedin_export(text)
        return await self._parse_linkedin_csv(text, file_name="pasted.csv")

    async def _parse_linkedin_export(
        self,
        linkedin_data: Any,
        source_label: str = "linkedin_export_json",
    ) -> LinkedInExtractionResult:
        """Parse LinkedIn JSON data export provided by the student."""
        try:
            data = json.loads(linkedin_data) if isinstance(linkedin_data, str) else linkedin_data
        except json.JSONDecodeError as exc:
            raise ValueError("Invalid LinkedIn data format. Expected JSON or CSV.") from exc

        if not isinstance(data, dict):
            raise ValueError("LinkedIn JSON export must be a JSON object.")

        self.update_progress(50, "Parsing LinkedIn JSON export")

        full_name = self._extract_full_name(data)
        email = self._extract_email(data)
        phone = self._extract_phone(data)
        address = self._extract_address(data)
        location = self._clean_str(
            self._safe_get(data, "locationName")
            or self._safe_get(data, "location")
            or self._safe_get(data, "geoLocationName")
            or address
        )
        headline = self._clean_str(self._safe_get(data, "headline"))
        about = self._clean_str(self._safe_get(data, "about") or self._safe_get(data, "summary"))
        education = self._extract_education(data)
        work_experience = self._extract_experience(data, "positions") + self._extract_experience(data, "work_experience")
        internships = self._extract_experience(data, "internships")
        certifications = self._extract_certifications(data)
        skills = self._extract_skills(data)
        technical_skills, soft_skills = self._classify_skills(skills)
        achievements = self._extract_achievements(data)
        volunteer_experience = self._extract_volunteer(data)
        projects = self._extract_projects(data)
        professional_interests = self._extract_interests(data)

        return self._build_result(
            full_name=full_name,
            email=email,
            phone=phone,
            address=address,
            location=location,
            headline=headline,
            about=about,
            education=education,
            work_experience=work_experience,
            internships=internships,
            certifications=certifications,
            skills=skills,
            technical_skills=technical_skills,
            soft_skills=soft_skills,
            achievements=achievements,
            volunteer_experience=volunteer_experience,
            projects=projects,
            professional_interests=professional_interests,
            extraction_source=source_label,
            extraction_status="completed",
            default_confidence=0.9,
        )

    async def _parse_linkedin_csv(
        self,
        csv_text: str,
        file_name: str = "Profile.csv",
    ) -> LinkedInExtractionResult:
        """Parse a single LinkedIn CSV export file."""
        self.update_progress(50, f"Parsing LinkedIn CSV ({file_name})")
        acc = self._empty_accumulator()
        self._ingest_csv_into_accumulator(csv_text, file_name, acc)
        return self._accumulator_to_result(
            acc,
            extraction_source=f"linkedin_export_csv:{file_name}",
            default_confidence=0.9,
        )

    async def _parse_linkedin_zip(
        self,
        zip_bytes: bytes,
        archive_name: str = "linkedin_export.zip",
    ) -> LinkedInExtractionResult:
        """Parse a LinkedIn ZIP archive containing multiple CSV/JSON export files."""
        self.update_progress(50, "Extracting LinkedIn ZIP archive")
        acc = self._empty_accumulator()
        files_parsed = 0

        try:
            with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
                for info in zf.infolist():
                    if info.is_dir():
                        continue
                    base_name = info.filename.split("/")[-1].split("\\")[-1]
                    lower = base_name.lower()
                    if not (lower.endswith(".csv") or lower.endswith(".json")):
                        continue
                    raw = zf.read(info.filename).decode("utf-8-sig", errors="replace")
                    if lower.endswith(".json"):
                        try:
                            json_res = await self._parse_linkedin_export(raw, source_label=f"linkedin_export_zip:{base_name}")
                            self._merge_result_into_accumulator(json_res, acc)
                            files_parsed += 1
                        except ValueError:
                            continue
                    else:
                        self._ingest_csv_into_accumulator(raw, base_name, acc)
                        files_parsed += 1
        except zipfile.BadZipFile as exc:
            raise ValueError("Invalid LinkedIn ZIP archive.") from exc

        if files_parsed == 0:
            raise ValueError("No supported CSV or JSON files found in the LinkedIn ZIP archive.")

        return self._accumulator_to_result(
            acc,
            extraction_source=f"linkedin_export_zip:{archive_name}",
            default_confidence=0.92,
        )

    async def _extract_from_oauth_api(self, access_token: str) -> LinkedInExtractionResult:
        """Retrieve authorized profile fields using LinkedIn OAuth 2.0 approved endpoints."""
        self.update_progress(45, "Fetching authorized LinkedIn OAuth 2.0 profile")
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Accept": "application/json",
        }

        async with httpx.AsyncClient(headers=headers, timeout=20.0) as client:
            resp = await client.get("https://api.linkedin.com/v2/userinfo")
            if resp.status_code == 401:
                raise ValueError("LinkedIn OAuth token is invalid or expired.")
            if resp.status_code == 403:
                raise ValueError("LinkedIn OAuth token lacks required OpenID scopes (openid, profile, email).")
            if resp.status_code != 200:
                raise ValueError(f"LinkedIn API returned HTTP {resp.status_code}.")

            userinfo = resp.json()

        full_name = self._clean_str(
            userinfo.get("name")
            or f"{userinfo.get('given_name', '')} {userinfo.get('family_name', '')}".strip()
        )
        email = self._clean_str(userinfo.get("email"))
        locale = userinfo.get("locale")
        location = None
        if isinstance(locale, dict) and locale.get("country"):
            location = locale.get("country")
        elif isinstance(locale, str):
            location = locale

        return self._build_result(
            full_name=full_name,
            email=email,
            phone=None,
            address=None,
            location=location,
            headline=None,
            about=None,
            education=[],
            work_experience=[],
            internships=[],
            certifications=[],
            skills=[],
            technical_skills=[],
            soft_skills=[],
            achievements=[],
            volunteer_experience=[],
            projects=[],
            professional_interests=[],
            extraction_source="linkedin_api",
            extraction_status="partial",
            status_message=(
                "Retrieved authorized fields from LinkedIn OAuth 2.0 API (name, email). "
                "Standard OpenID scopes do not expose phone, education, experience, skills, or achievements; "
                "upload a LinkedIn data export (ZIP/CSV/JSON) or resume to populate those fields."
            ),
            default_confidence=0.95,
        )

    def _handle_url_only(self, linkedin_url: str) -> LinkedInExtractionResult:
        """Do not scrape or fabricate data when only a LinkedIn URL is supplied."""
        message = (
            "A LinkedIn URL alone does not provide unrestricted profile access. "
            "No profile data was fabricated. Please authorize with LinkedIn OAuth 2.0 "
            "or upload your LinkedIn data export (JSON, CSV, or ZIP)."
        )
        self.update_progress(90, message)
        return self._build_result(
            full_name=None,
            email=None,
            phone=None,
            address=None,
            location=None,
            headline=None,
            about=None,
            education=[],
            work_experience=[],
            internships=[],
            certifications=[],
            skills=[],
            technical_skills=[],
            soft_skills=[],
            achievements=[],
            volunteer_experience=[],
            projects=[],
            professional_interests=[],
            extraction_source="linkedin_url_only",
            extraction_status="requires_authorization_or_export",
            status_message=message,
            default_confidence=0.0,
        )

    def _empty_accumulator(self) -> Dict[str, Any]:
        return {
            "full_name": None,
            "email": None,
            "phone": None,
            "address": None,
            "location": None,
            "headline": None,
            "about": None,
            "education": [],
            "work_experience": [],
            "internships": [],
            "certifications": [],
            "skills": [],
            "achievements": [],
            "volunteer_experience": [],
            "projects": [],
            "professional_interests": [],
        }

    def _ingest_csv_into_accumulator(self, csv_text: str, file_name: str, acc: Dict[str, Any]) -> None:
        """Route a LinkedIn CSV file by filename and column headers into the accumulator."""
        reader = csv.DictReader(io.StringIO(csv_text.strip()))
        if not reader.fieldnames:
            return
        headers = {h.strip().lower(): h for h in reader.fieldnames if h}
        rows = [
            {k.strip().lower(): (v.strip() if isinstance(v, str) else v) for k, v in row.items() if k}
            for row in reader
        ]
        rows = [r for r in rows if any(v for v in r.values())]
        if not rows:
            return

        lower_file = file_name.lower()

        if "email" in lower_file or ("email address" in headers and len(headers) <= 5):
            for r in rows:
                addr = self._clean_str(r.get("email address") or r.get("email"))
                is_primary = str(r.get("primary", "")).lower() in ("yes", "true", "1")
                if addr and (not acc["email"] or is_primary):
                    acc["email"] = addr
            return

        if "phone" in lower_file or ("number" in headers and "type" in headers and len(headers) <= 4):
            for r in rows:
                num = self._clean_str(r.get("number") or r.get("phone") or r.get("phone number"))
                if num and not acc["phone"]:
                    acc["phone"] = num
            return

        if "education" in lower_file or "school name" in headers:
            for r in rows:
                edu = {
                    "institution": self._clean_str(r.get("school name") or r.get("institution")),
                    "degree": self._clean_str(r.get("degree name") or r.get("degree")),
                    "field_of_study": self._clean_str(r.get("field of study") or r.get("notes")),
                    "start_date": self._clean_str(r.get("start date")),
                    "end_date": self._clean_str(r.get("end date")),
                    "grade": self._clean_str(r.get("grade")),
                    "activities": [a.strip() for a in (r.get("activities") or "").split(",") if a.strip()],
                    "description": self._clean_str(r.get("notes") or r.get("description")),
                }
                if edu["institution"] or edu["degree"]:
                    acc["education"].append(edu)
            return

        if "position" in lower_file or ("company name" in headers and "title" in headers and "organization" not in headers):
            for r in rows:
                title = self._clean_str(r.get("title") or r.get("role")) or ""
                exp = {
                    "company": self._clean_str(r.get("company name") or r.get("company")),
                    "role": title or None,
                    "description": self._clean_str(r.get("description")),
                    "start_date": self._clean_str(r.get("started on") or r.get("start date")),
                    "end_date": self._clean_str(r.get("finished on") or r.get("end date")),
                    "location": self._clean_str(r.get("location")),
                }
                if exp["company"] or exp["role"]:
                    if "intern" in title.lower():
                        acc["internships"].append(exp)
                    else:
                        acc["work_experience"].append(exp)
            return

        if "interest" in lower_file:
            for r in rows:
                interest = self._clean_str(r.get("name") or r.get("interest") or r.get("topic"))
                if interest and interest not in acc["professional_interests"]:
                    acc["professional_interests"].append(interest)
            return

        if "skill" in lower_file or (set(headers.keys()) <= {"name"}):
            for r in rows:
                skill = self._clean_str(r.get("name") or r.get("skill"))
                if skill and skill not in acc["skills"]:
                    acc["skills"].append(skill)
            return

        if "certification" in lower_file or "authority" in headers or "license number" in headers:
            for r in rows:
                cert = {
                    "name": self._clean_str(r.get("name")),
                    "issuing_organization": self._clean_str(r.get("authority") or r.get("issuing organization")),
                    "issue_date": self._clean_str(r.get("started on") or r.get("issue date")),
                    "expiry_date": self._clean_str(r.get("finished on") or r.get("expiry date")),
                    "credential_id": self._clean_str(r.get("license number") or r.get("credential id")),
                    "credential_url": self._clean_str(r.get("url")),
                }
                if cert["name"]:
                    acc["certifications"].append(cert)
            return

        if "honor" in lower_file or "achievement" in lower_file or "award" in lower_file:
            for r in rows:
                title = self._clean_str(r.get("title") or r.get("name") or r.get("description"))
                if title and title not in acc["achievements"]:
                    acc["achievements"].append(title)
            return

        if "volunteer" in lower_file or ("organization" in headers and "cause" in headers):
            for r in rows:
                vol = {
                    "organization": self._clean_str(r.get("organization") or r.get("company name")),
                    "role": self._clean_str(r.get("role") or r.get("title")),
                    "cause": self._clean_str(r.get("cause")),
                    "description": self._clean_str(r.get("description")),
                    "start_date": self._clean_str(r.get("started on") or r.get("start date")),
                    "end_date": self._clean_str(r.get("finished on") or r.get("end date")),
                }
                if vol["organization"] or vol["role"]:
                    acc["volunteer_experience"].append(vol)
            return

        if "project" in lower_file:
            for r in rows:
                proj = {
                    "title": self._clean_str(r.get("title") or r.get("name")),
                    "description": self._clean_str(r.get("description")),
                    "url": self._clean_str(r.get("url")),
                    "start_date": self._clean_str(r.get("started on") or r.get("start date")),
                    "end_date": self._clean_str(r.get("finished on") or r.get("end date")),
                    "source": "linkedin",
                }
                if proj["title"]:
                    acc["projects"].append(proj)
            return

        # Default: Profile.csv or single-row generic profile CSV
        first = rows[0]
        fn = self._clean_str(first.get("first name") or first.get("firstname")) or ""
        ln = self._clean_str(first.get("last name") or first.get("lastname")) or ""
        full = self._clean_str(first.get("full name") or first.get("name")) or f"{fn} {ln}".strip()
        if full and not acc["full_name"]:
            acc["full_name"] = full
        if not acc["email"]:
            acc["email"] = self._clean_str(first.get("email") or first.get("email address"))
        if not acc["phone"]:
            acc["phone"] = self._clean_str(first.get("phone") or first.get("phone number"))
        if not acc["address"]:
            acc["address"] = self._clean_str(first.get("address") or first.get("street address"))
        if not acc["location"]:
            acc["location"] = self._clean_str(
                first.get("geo location") or first.get("location") or first.get("city") or acc["address"]
            )
        if not acc["headline"]:
            acc["headline"] = self._clean_str(first.get("headline"))
        if not acc["about"]:
            acc["about"] = self._clean_str(first.get("summary") or first.get("about"))
        if first.get("skills"):
            for s in first["skills"].split(","):
                s = s.strip()
                if s and s not in acc["skills"]:
                    acc["skills"].append(s)

    def _merge_result_into_accumulator(self, res: LinkedInExtractionResult, acc: Dict[str, Any]) -> None:
        for attr in ("full_name", "email", "phone", "address", "location", "headline", "about"):
            if not acc[attr] and getattr(res, attr):
                acc[attr] = getattr(res, attr)
        for attr in ("education", "work_experience", "internships", "certifications", "volunteer_experience", "projects"):
            acc[attr].extend(getattr(res, attr))
        for attr in ("skills", "achievements", "professional_interests"):
            for item in getattr(res, attr):
                if item not in acc[attr]:
                    acc[attr].append(item)

    def _accumulator_to_result(
        self,
        acc: Dict[str, Any],
        extraction_source: str,
        default_confidence: float,
    ) -> LinkedInExtractionResult:
        technical_skills, soft_skills = self._classify_skills(acc["skills"])
        return self._build_result(
            full_name=acc["full_name"],
            email=acc["email"],
            phone=acc["phone"],
            address=acc["address"],
            location=acc["location"],
            headline=acc["headline"],
            about=acc["about"],
            education=acc["education"],
            work_experience=acc["work_experience"],
            internships=acc["internships"],
            certifications=acc["certifications"],
            skills=acc["skills"],
            technical_skills=technical_skills,
            soft_skills=soft_skills,
            achievements=acc["achievements"],
            volunteer_experience=acc["volunteer_experience"],
            projects=acc["projects"],
            professional_interests=acc["professional_interests"],
            extraction_source=extraction_source,
            extraction_status="completed",
            default_confidence=default_confidence,
        )

    def _build_result(
        self,
        *,
        full_name: Optional[str],
        email: Optional[str],
        phone: Optional[str],
        address: Optional[str],
        location: Optional[str],
        headline: Optional[str],
        about: Optional[str],
        education: List[Dict[str, Any]],
        work_experience: List[Dict[str, Any]],
        internships: List[Dict[str, Any]],
        certifications: List[Dict[str, Any]],
        skills: List[str],
        technical_skills: List[str],
        soft_skills: List[str],
        achievements: List[str],
        volunteer_experience: List[Dict[str, Any]],
        projects: List[Dict[str, Any]],
        professional_interests: List[str],
        extraction_source: str,
        extraction_status: str,
        default_confidence: float,
        status_message: Optional[str] = None,
    ) -> LinkedInExtractionResult:
        field_values = {
            "full_name": full_name,
            "email": email,
            "phone": phone,
            "address": address,
            "location": location,
            "headline": headline,
            "about": about,
            "education": education,
            "work_experience": work_experience,
            "internships": internships,
            "certifications": certifications,
            "skills": skills,
            "technical_skills": technical_skills,
            "soft_skills": soft_skills,
            "achievements": achievements,
            "volunteer_experience": volunteer_experience,
            "projects": projects,
            "professional_interests": professional_interests,
        }

        extraction_confidence: Dict[str, float] = {}
        field_metadata: Dict[str, Dict[str, Any]] = {}
        conf_label = "high" if default_confidence >= 0.8 else ("medium" if default_confidence >= 0.6 else "low")

        for field_name, val in field_values.items():
            has_val = bool(val) if not isinstance(val, str) else bool(val.strip())
            conf = default_confidence if has_val else 0.0
            extraction_confidence[field_name] = conf
            field_metadata[field_name] = {
                "value": val if has_val else None,
                "source": extraction_source,
                "extraction_status": "extracted" if has_val else (
                    "unavailable" if extraction_status == "requires_authorization_or_export" else "missing"
                ),
                "confidence": conf_label if has_val else "low",
                "verification_status": "pending",
            }

        return LinkedInExtractionResult(
            full_name=full_name,
            email=email,
            phone=phone,
            address=address,
            location=location,
            headline=headline,
            about=about,
            education=education,
            work_experience=work_experience,
            internships=internships,
            certifications=certifications,
            skills=skills,
            technical_skills=technical_skills,
            soft_skills=soft_skills,
            achievements=achievements,
            volunteer_experience=volunteer_experience,
            projects=projects,
            professional_interests=professional_interests,
            extraction_source=extraction_source,
            extraction_status=extraction_status,
            status_message=status_message,
            extraction_confidence=extraction_confidence,
            field_metadata=field_metadata,
        )

    def _classify_skills(self, skills: List[str]) -> Tuple[List[str], List[str]]:
        technical: List[str] = []
        soft: List[str] = []
        for skill in skills:
            lower = skill.lower().strip()
            if lower in SOFT_SKILL_KEYWORDS:
                soft.append(skill)
            elif lower in TECHNICAL_SKILL_KEYWORDS or any(kw in lower for kw in ("python", "java", "js", "sql", "react", "node", "cloud", "aws", "docker", "ml", "ai", "data")):
                technical.append(skill)
            else:
                technical.append(skill)
        return technical, soft

    def _clean_str(self, value: Any) -> Optional[str]:
        if value is None:
            return None
        s = str(value).strip()
        return s if s else None

    def _extract_full_name(self, data: Dict[str, Any]) -> Optional[str]:
        explicit = self._clean_str(self._safe_get(data, "full_name") or self._safe_get(data, "name"))
        if explicit:
            return explicit
        first = self._clean_str(self._safe_get(data, "firstName")) or ""
        last = self._clean_str(self._safe_get(data, "lastName")) or ""
        combined = f"{first} {last}".strip()
        return combined or None

    def _extract_email(self, data: Dict[str, Any]) -> Optional[str]:
        direct = self._clean_str(self._safe_get(data, "email") or self._safe_get(data, "emailAddress"))
        if direct:
            return direct
        emails = data.get("emails") or data.get("emailAddresses") or []
        if isinstance(emails, list) and emails:
            first = emails[0]
            if isinstance(first, dict):
                return self._clean_str(first.get("emailAddress") or first.get("email"))
            return self._clean_str(first)
        return None

    def _extract_phone(self, data: Dict[str, Any]) -> Optional[str]:
        direct = self._clean_str(self._safe_get(data, "phone") or self._safe_get(data, "phoneNumber"))
        if direct:
            return direct
        phones = data.get("phoneNumbers") or data.get("phones") or []
        if isinstance(phones, list) and phones:
            first = phones[0]
            if isinstance(first, dict):
                return self._clean_str(first.get("number") or first.get("phoneNumber") or first.get("phone"))
            return self._clean_str(first)
        return None

    def _extract_address(self, data: Dict[str, Any]) -> Optional[str]:
        addr = self._safe_get(data, "address") or self._safe_get(data, "streetAddress")
        if isinstance(addr, dict):
            parts = [addr.get("line1"), addr.get("city"), addr.get("state"), addr.get("country")]
            return self._clean_str(", ".join(str(p) for p in parts if p))
        return self._clean_str(addr)

    def _safe_get(self, data: Dict, key: str, default: Any = None) -> Any:
        """Safely get value from nested dict."""
        keys = key.split(".")
        value = data
        for k in keys:
            if isinstance(value, dict):
                value = value.get(k)
            else:
                return default
            if value is None:
                return default
        return value if value is not None else default

    def _extract_education(self, data: Dict) -> List[Dict[str, Any]]:
        """Extract education from LinkedIn data."""
        education = []
        for edu in data.get("education", []):
            if not isinstance(edu, dict):
                continue
            institution = self._clean_str(self._safe_get(edu, "schoolName") or self._safe_get(edu, "institution"))
            degree = self._clean_str(self._safe_get(edu, "degreeName") or self._safe_get(edu, "degree"))
            if not institution and not degree:
                continue
            education.append({
                "institution": institution,
                "degree": degree,
                "field_of_study": self._clean_str(self._safe_get(edu, "fieldOfStudy") or self._safe_get(edu, "field_of_study")),
                "start_date": self._format_date(self._safe_get(edu, "startDate") or self._safe_get(edu, "start_date")),
                "end_date": self._format_date(self._safe_get(edu, "endDate") or self._safe_get(edu, "end_date")),
                "grade": self._clean_str(self._safe_get(edu, "grade")),
                "activities": self._safe_get(edu, "activities", []) or [],
                "description": self._clean_str(self._safe_get(edu, "description")),
            })
        return education

    def _extract_experience(self, data: Dict, key: str) -> List[Dict[str, Any]]:
        """Extract work experience or internships."""
        experience = []
        for exp in data.get(key, []):
            if not isinstance(exp, dict):
                continue
            company = self._clean_str(self._safe_get(exp, "companyName") or self._safe_get(exp, "company"))
            role = self._clean_str(self._safe_get(exp, "title") or self._safe_get(exp, "role"))
            if not company and not role:
                continue
            experience.append({
                "company": company,
                "role": role,
                "description": self._clean_str(self._safe_get(exp, "description")),
                "start_date": self._format_date(self._safe_get(exp, "startDate") or self._safe_get(exp, "start_date")),
                "end_date": self._format_date(self._safe_get(exp, "endDate") or self._safe_get(exp, "end_date")),
                "location": self._clean_str(self._safe_get(exp, "locationName") or self._safe_get(exp, "location")),
                "company_url": self._clean_str(self._safe_get(exp, "companyUrl")),
            })
        return experience

    def _extract_certifications(self, data: Dict) -> List[Dict[str, Any]]:
        """Extract certifications."""
        certs = []
        for cert in data.get("certifications", []):
            if not isinstance(cert, dict):
                continue
            name = self._clean_str(self._safe_get(cert, "name"))
            if not name:
                continue
            certs.append({
                "name": name,
                "issuing_organization": self._clean_str(self._safe_get(cert, "authority") or self._safe_get(cert, "issuing_organization")),
                "issue_date": self._format_date(self._safe_get(cert, "startDate") or self._safe_get(cert, "issue_date")),
                "expiry_date": self._format_date(self._safe_get(cert, "endDate") or self._safe_get(cert, "expiry_date")),
                "credential_id": self._clean_str(self._safe_get(cert, "licenseNumber") or self._safe_get(cert, "credential_id")),
                "credential_url": self._clean_str(self._safe_get(cert, "url") or self._safe_get(cert, "credential_url")),
            })
        return certs

    def _extract_skills(self, data: Dict) -> List[str]:
        """Extract skills."""
        skills = []
        for skill in data.get("skills", []):
            if isinstance(skill, str):
                skill_name = self._clean_str(skill)
            elif isinstance(skill, dict):
                skill_name = self._clean_str(self._safe_get(skill, "name"))
            else:
                skill_name = None
            if skill_name and skill_name not in skills:
                skills.append(skill_name)
        return skills

    def _extract_achievements(self, data: Dict) -> List[str]:
        """Extract achievements/honors."""
        achievements = []
        for item in (data.get("honors") or []) + (data.get("achievements") or []):
            if isinstance(item, str):
                title = self._clean_str(item)
            elif isinstance(item, dict):
                title = self._clean_str(self._safe_get(item, "title") or self._safe_get(item, "name"))
            else:
                title = None
            if title and title not in achievements:
                achievements.append(title)
        return achievements

    def _extract_volunteer(self, data: Dict) -> List[Dict[str, Any]]:
        """Extract volunteer experience."""
        volunteer = []
        for item in (data.get("volunteering") or []) + (data.get("volunteer_experience") or []):
            if not isinstance(item, dict):
                continue
            org = self._clean_str(self._safe_get(item, "organization") or self._safe_get(item, "companyName"))
            role = self._clean_str(self._safe_get(item, "role") or self._safe_get(item, "title"))
            if not org and not role:
                continue
            volunteer.append({
                "organization": org,
                "role": role,
                "cause": self._clean_str(self._safe_get(item, "cause")),
                "description": self._clean_str(self._safe_get(item, "description")),
                "start_date": self._format_date(self._safe_get(item, "startDate") or self._safe_get(item, "start_date")),
                "end_date": self._format_date(self._safe_get(item, "endDate") or self._safe_get(item, "end_date")),
            })
        return volunteer

    def _extract_projects(self, data: Dict) -> List[Dict[str, Any]]:
        """Extract projects if present in LinkedIn data."""
        projects = []
        for item in data.get("projects", []):
            if not isinstance(item, dict):
                continue
            title = self._clean_str(self._safe_get(item, "title") or self._safe_get(item, "name"))
            if not title:
                continue
            projects.append({
                "title": title,
                "description": self._clean_str(self._safe_get(item, "description")),
                "url": self._clean_str(self._safe_get(item, "url")),
                "start_date": self._format_date(self._safe_get(item, "startDate") or self._safe_get(item, "start_date")),
                "end_date": self._format_date(self._safe_get(item, "endDate") or self._safe_get(item, "end_date")),
                "source": "linkedin",
            })
        return projects

    def _extract_interests(self, data: Dict) -> List[str]:
        """Extract professional interests."""
        interests = []
        for interest in (data.get("interests") or []) + (data.get("professional_interests") or []):
            if isinstance(interest, str):
                name = self._clean_str(interest)
            elif isinstance(interest, dict):
                name = self._clean_str(self._safe_get(interest, "name"))
            else:
                name = None
            if name and name not in interests:
                interests.append(name)
        return interests

    def _format_date(self, date_obj: Any) -> Optional[str]:
        """Format LinkedIn date object to YYYY-MM string."""
        if not date_obj:
            return None
        if isinstance(date_obj, dict):
            year = date_obj.get("year")
            month = date_obj.get("month")
            if year and month:
                return f"{year}-{int(month):02d}"
            elif year:
                return str(year)
        return str(date_obj).strip() if date_obj else None
