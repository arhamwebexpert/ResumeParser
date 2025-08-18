import fitz  # PyMuPDF
import spacy
import re
import json
from datetime import datetime
import dateutil.parser as date_parser

nlp = spacy.load("en_core_web_sm")

# Load section keywords
with open("resume_section_keywords.json", "r", encoding="utf-8") as f:
    section_keywords_data = json.load(f)

SECTION_KEYWORDS = {kw.upper() for group in section_keywords_data.values() for kw in group}

# Enhanced patterns and keywords
SKILL_KEYWORDS = {
    'programming': ['python', 'java', 'javascript', 'c++', 'c#', 'php', 'ruby', 'go', 'rust', 'swift'],
    'web': ['html', 'css', 'react', 'angular', 'vue', 'node.js', 'express', 'django', 'flask'],
    'database': ['sql', 'mysql', 'postgresql', 'mongodb', 'redis', 'oracle'],
    'cloud': ['aws', 'azure', 'gcp', 'docker', 'kubernetes', 'terraform'],
    'tools': ['git', 'github', 'jira', 'jenkins', 'prometheus', 'grafana']
}

def extract_sections_with_format(pdf_path):
    doc = fitz.open(pdf_path)
    sections = []
    
    for page in doc:
        blocks = page.get_text("dict")["blocks"]
        for b in blocks:
            if "lines" in b:
                for l in b["lines"]:
                    for s in l["spans"]:
                        text = s["text"].strip()
                        if not text:
                            continue
                        
                        is_bold = "Bold" in s["font"]
                        is_large = s["size"] > 10
                        
                        sections.append({
                            "text": text,
                            "size": s["size"],
                            "bold": is_bold,
                            "font": s["font"]
                        })
    return sections

def extract_name_components(full_name):
    """Extract first, middle, and last name components"""
    if not full_name:
        return "", "", ""
    
    parts = full_name.strip().split()
    if len(parts) == 1:
        return parts[0], "", ""
    elif len(parts) == 2:
        return parts[0], "", parts[1]
    elif len(parts) >= 3:
        return parts[0], " ".join(parts[1:-1]), parts[-1]
    return "", "", ""

def extract_skills(text):
    """Extract technical skills from text"""
    skills = []
    text_lower = text.lower()
    
    for category, skill_list in SKILL_KEYWORDS.items():
        for skill in skill_list:
            if skill in text_lower:
                skills.append(skill.title())
    
    # Additional pattern matching for skills
    skill_patterns = [
        r'\b(Python|Java|JavaScript|React|SQL|AWS|Docker|Git)\b',
        r'\b([A-Z][a-z]+(?:\.[a-z]+)?)\b'  # Common tech terms
    ]
    
    for pattern in skill_patterns:
        matches = re.findall(pattern, text, re.IGNORECASE)
        for match in matches:
            if isinstance(match, str) and len(match) > 2:
                skills.append(match.title())
    
    return list(set(skills))

def extract_education(sections_text):
    """Extract education information"""
    education = []
    
    # Common degree patterns
    degree_patterns = [
        r'\b(Bachelor[s]?|Master[s]?|PhD|Doctorate|Associate|BS|MS|MBA|BCS|MCS)\s+(?:of\s+|in\s+)?([A-Za-z\s]+)',
        r'\b(B\.?S\.?|M\.?S\.?|Ph\.?D\.?|M\.?B\.?A\.?)\s+(?:in\s+)?([A-Za-z\s]+)'
    ]
    
    # Institution patterns
    institution_patterns = [
        r'\b(University|College|Institute|School)\s+of\s+([A-Za-z\s]+)',
        r'\b([A-Z][A-Za-z\s]+(?:University|College|Institute))'
    ]
    
    # Date patterns
    date_patterns = [
        r'\b(19|20)\d{2}\b',
        r'\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+(19|20)\d{2}\b'
    ]
    
    education_text = ""
    for section_name, content in sections_text.items():
        if 'education' in section_name.lower() or 'academic' in section_name.lower():
            education_text = " ".join(content)
            break
    
    if education_text:
        degree_match = None
        for pattern in degree_patterns:
            match = re.search(pattern, education_text, re.IGNORECASE)
            if match:
                degree_match = match
                break
        
        institution_match = None
        for pattern in institution_patterns:
            match = re.search(pattern, education_text, re.IGNORECASE)
            if match:
                institution_match = match
                break
        
        dates = re.findall(date_patterns[0], education_text)
        
        edu_entry = {
            "degree": degree_match.group(0) if degree_match else "",
            "field_of_study": degree_match.group(2).strip() if degree_match and len(degree_match.groups()) > 1 else "",
            "institution": institution_match.group(0) if institution_match else "",
            "location": "",
            "start_date": dates[0] if len(dates) > 0 else "",
            "end_date": dates[1] if len(dates) > 1 else "Present" if dates else "",
            "grade_or_gpa": "",
            "activities_and_societies": ""
        }
        education.append(edu_entry)
    
    return education

def extract_experience(sections_text):
    """Extract work experience"""
    experience = []
    
    # Job title patterns
    job_patterns = [
        r'\b(Manager|Developer|Engineer|Analyst|Consultant|Intern|Associate|Director|Specialist|Coordinator)\b',
        r'\b(Software|Data|Web|Mobile|Frontend|Backend|Full Stack|DevOps|QA|IT)\s+(Engineer|Developer|Analyst)\b'
    ]
    
    # Company patterns
    company_patterns = [
        r'\b([A-Z][A-Za-z\s&]+(?:Inc|Corp|Company|Ltd|LLC|Bank|Technologies|Systems))\b',
        r'\b([A-Z][A-Za-z\s]+(?:Bank|Limited|Corporation))\b'
    ]
    
    experience_text = ""
    for section_name, content in sections_text.items():
        if any(keyword in section_name.lower() for keyword in ['experience', 'work', 'employment', 'career']):
            experience_text = " ".join(content)
            break
    
    if experience_text:
        job_match = None
        for pattern in job_patterns:
            match = re.search(pattern, experience_text, re.IGNORECASE)
            if match:
                job_match = match
                break
        
        company_match = None
        for pattern in company_patterns:
            match = re.search(pattern, experience_text, re.IGNORECASE)
            if match:
                company_match = match
                break
        
        # Extract technologies mentioned
        technologies = extract_skills(experience_text)
        
        exp_entry = {
            "job_title": job_match.group(0) if job_match else "",
            "company": company_match.group(0) if company_match else "",
            "location": "",
            "industry": "",
            "start_date": "",
            "end_date": "",
            "is_current": False,
            "job_description": experience_text[:200] + "..." if len(experience_text) > 200 else experience_text,
            "achievements": [],
            "technologies": technologies[:5],  # Limit to first 5
            "total_years": ""
        }
        experience.append(exp_entry)
    
    return experience

def extract_projects(sections_text):
    """Extract project information"""
    projects = []
    
    project_text = ""
    for section_name, content in sections_text.items():
        if 'project' in section_name.lower():
            project_text = " ".join(content)
            break
    
    if project_text:
        # Split by common project separators
        project_entries = re.split(r'\n\n|\n-|\n•', project_text)
        
        for entry in project_entries[:5]:  # Limit to 5 projects
            if len(entry.strip()) > 20:  # Only consider substantial entries
                project = {
                    "name": entry.split('\n')[0][:50] if entry else "Project",
                    "description": entry[:300] + "..." if len(entry) > 300 else entry,
                    "role": "",
                    "technologies": extract_skills(entry)[:3],
                    "start_date": "",
                    "end_date": "",
                    "link": ""
                }
                projects.append(project)
    
    return projects

def extract_certifications(sections_text):
    """Extract certifications"""
    certifications = []
    
    cert_text = ""
    for section_name, content in sections_text.items():
        if any(keyword in section_name.lower() for keyword in ['certification', 'certificate', 'training']):
            cert_text = " ".join(content)
            break
    
    if cert_text:
        # Common certification patterns
        cert_patterns = [
            r'\b([A-Z][A-Za-z\s]+(?:Certification|Certificate|Training))\b',
            r'\b(AWS|Microsoft|Google|Oracle|Cisco|CompTIA)\s+([A-Za-z\s]+)\b'
        ]
        
        for pattern in cert_patterns:
            matches = re.findall(pattern, cert_text, re.IGNORECASE)
            for match in matches:
                cert_name = match if isinstance(match, str) else " ".join(match)
                certification = {
                    "certification_name": cert_name,
                    "issuing_organization": "",
                    "issue_date": "",
                    "expiration_date": "",
                    "credential_id": "",
                    "credential_url": ""
                }
                certifications.append(certification)
    
    return certifications

def get_name_from_top(sections, top_lines=3):
    """Extract candidate name from the first few lines of the resume."""
    top_text = " ".join([sec["text"] for sec in sections[:top_lines]])
    doc = nlp(top_text)
    
    for ent in doc.ents:
        if ent.label_ == "PERSON":
            return ent.text
    
    # Fallback: assume first line with proper capitalization is name
    for sec in sections[:top_lines]:
        text = sec["text"].strip()
        if re.match(r'^[A-Z][a-z]+\s+[A-Z][a-z]+', text):
            return text
    
    return None

def calculate_score(data):
    """Calculate a simple completeness score"""
    score = 0
    
    # Name (20 points)
    if data.get("full_name"):
        score += 20
    
    # Contact info (20 points)
    if data.get("email"):
        score += 10
    if data.get("phone"):
        score += 10
    
    # Skills (20 points)
    skills = data.get("skills", {}).get("technical_skills", [])
    score += min(len(skills) * 2, 20)
    
    # Experience (20 points)
    experience = data.get("experience", [])
    score += min(len(experience) * 10, 20)
    
    # Education (10 points)
    education = data.get("education", [])
    score += min(len(education) * 10, 10)
    
    # Projects (10 points)
    projects = data.get("projects", [])
    score += min(len(projects) * 2, 10)
    
    return min(score, 100)

def parse_resume_with_sections(pdf_path, output_json="parsed_results.json"):
    sections = extract_sections_with_format(pdf_path)
    full_text = " ".join([sec["text"] for sec in sections])
    doc = nlp(full_text)
    
    # Regex patterns
    email_pattern = r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b"
    phone_pattern = r"\+?\d[\d\s\-\(\)]{8,}\d"
    
    emails = re.findall(email_pattern, full_text)
    phones = re.findall(phone_pattern, full_text)
    
    detected_sections = {}
    current_section = None
    
    for sec in sections:
        text_upper = sec["text"].strip().upper()
        if text_upper in SECTION_KEYWORDS:
            current_section = text_upper
            detected_sections[current_section] = []
        elif current_section:
            detected_sections[current_section].append(sec["text"])
    
    # Get name and extract components
    full_name = get_name_from_top(sections)
    first_name, middle_name, last_name = extract_name_components(full_name)
    
    # Extract structured information
    education = extract_education(detected_sections)
    experience = extract_experience(detected_sections)
    projects = extract_projects(detected_sections)
    certifications = extract_certifications(detected_sections)
    technical_skills = extract_skills(full_text)
    
    # Generate summary
    summary = f"Aspiring professional with experience in {', '.join(technical_skills[:3])}." if technical_skills else ""
    
    # Build comprehensive data structure
    data = {
        "full_name": full_name or "",
        "first_name": first_name,
        "middle_name": middle_name,
        "last_name": last_name,
        "email": emails[0] if emails else "",
        "phone": phones[0] if phones else "",
        "address": "",
        "date_of_birth": "",
        "gender": "",
        "nationality": "",
        "marital_status": "",
        "linkedin_url": "",
        "github_url": "",
        "website_url": "",
        "photo_url": "",
        "total_experience": "",
        "current_job_title": experience[0]["job_title"] if experience else "",
        "current_company": experience[0]["company"] if experience else "",
        "score": 0,  # Will be calculated
        "total_experience_years": "",
        "summary": summary,
        "objective": "",
        "skills": {
            "technical_skills": technical_skills,
            "soft_skills": [],
            "languages": [],
            "certifications": certifications,
            "other_skills": []
        },
        "education": education,
        "experience": experience,
        "projects": projects,
        "internships": [],
        "publications": [],
        "awards": [],
        "volunteer_experience": [],
        "extracurricular_activities": [],
        "references": [],
        "custom_sections": []
    }
    
    # Calculate score
    data["score"] = calculate_score(data)
    
    with open(output_json, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    
    print(f"Enhanced parsed results saved to {output_json}")
    print(f"Completeness Score: {data['score']}/100")
    
    return data

if __name__ == "__main__":
    pdf_path = "Maha B.pdf"
    parse_resume_with_sections(pdf_path)