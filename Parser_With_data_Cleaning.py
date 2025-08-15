import re
import spacy
import fitz  # PyMuPDF
import json
import os

nlp = spacy.load("en_core_web_sm")

class ResumeSectionExtractor:
    def __init__(self):
        self.section_keywords = {
            'PERSONAL_INFO': [
                'personal information', 'contact', 'contact information', 
                'personal details', 'about me', 'profile', 'summary'
            ],
            'OBJECTIVE': [
                'objective', 'career objective', 'professional objective',
                'career summary', 'professional summary', 'summary'
            ],
            'EXPERIENCE': [
                'experience', 'work experience', 'professional experience',
                'employment history', 'career history', 'work history'
            ],
            'EDUCATION': [
                'education', 'educational background', 'academic background',
                'qualifications', 'academic qualifications'
            ],
            'SKILLS': [
                'skills', 'technical skills', 'core competencies',
                'key skills', 'expertise', 'competencies', 'abilities'
            ],
            'PROJECTS': [
                'projects', 'key projects', 'major projects',
                'project experience', 'project work'
            ],
            'CERTIFICATIONS': [
                'certifications', 'certificates', 'professional certifications',
                'licenses', 'credentials'
            ],
            'ACHIEVEMENTS': [
                'achievements', 'accomplishments', 'awards',
                'honors', 'recognition'
            ],
            'REFERENCES': [
                'references', 'referees', 'reference contacts'
            ]
        }

    def extract_sections_with_format(self, pdf_path):
        """Extracts structured text with formatting info from PDF"""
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
                            sections.append({
                                "text": text,
                                "size": s["size"],
                                "bold": is_bold,
                                "font": s["font"],
                                "bbox": s.get("bbox", [0, 0, 0, 0])
                            })
        return sections

    def identify_section_headers(self, sections):
        """Identify headers using keywords + font size/bold cues"""
        detected_sections = {}
        for idx, sec in enumerate(sections):
            text_lower = sec["text"].lower()
            for section_type, keywords in self.section_keywords.items():
                for keyword in keywords:
                    if keyword in text_lower:
                        if sec["bold"] or sec["size"] > 11:
                            detected_sections[section_type] = {
                                "header": sec["text"],
                                "index": idx,
                                "matched_keyword": keyword
                            }
                        break
        return detected_sections

    def extract_section_content(self, sections, detected_sections):
        """Map content to the right section based on position in list"""
        section_contents = {}
        sorted_sections = sorted(detected_sections.items(),
                                 key=lambda x: x[1]['index'])

        for i, (section_type, section_info) in enumerate(sorted_sections):
            start_idx = section_info['index'] + 1
            if i + 1 < len(sorted_sections):
                end_idx = sorted_sections[i + 1][1]['index']
            else:
                end_idx = len(sections)

            content_lines = [sections[j]["text"] for j in range(start_idx, end_idx)
                             if sections[j]["text"].strip()]
            section_contents[section_type] = {
                "header": section_info["header"],
                "content": "\n".join(content_lines),
                "content_lines": content_lines,
                "line_range": (start_idx, end_idx - 1)
            }

        return section_contents

    def extract_keywords_from_sections(self, section_contents):
        """Use spaCy to get important keywords per section"""
        section_keywords = {}
        for section_type, content in section_contents.items():
            doc = nlp(content["content"])
            keywords = [token.text.lower() for token in doc
                        if token.pos_ in ["NOUN", "PROPN", "ADJ"]
                        and not token.is_stop
                        and token.is_alpha
                        and len(token.text) > 2]
            # Remove duplicates
            section_keywords[section_type] = list(dict.fromkeys(keywords))
        return section_keywords

    def extract_entities_from_text(self, text):
        doc = nlp(text)
        entities = {
            'PERSON': [], 'ORG': [], 'GPE': [],
            'DATE': [], 'MONEY': [], 'PERCENT': []
        }
        for ent in doc.ents:
            if ent.label_ in entities:
                entities[ent.label_].append({
                    'text': ent.text,
                    'start': ent.start_char,
                    'end': ent.end_char,
                    'label': ent.label_
                })
        return entities

    def process_resume_sections(self, pdf_path):
        print(f"Processing resume: {pdf_path}")
        sections = self.extract_sections_with_format(pdf_path)
        full_text = " ".join(sec["text"] for sec in sections)

        detected_sections = self.identify_section_headers(sections)
        section_contents = self.extract_section_content(sections, detected_sections)
        section_keywords = self.extract_keywords_from_sections(section_contents)
        entities = self.extract_entities_from_text(full_text)

        return {
            "file_path": pdf_path,
            "total_sections": len(detected_sections),
            "sections": section_contents,
            "section_keywords": section_keywords,
            "entities": entities
        }

    def save_section_analysis_json(self, result, output_file):
        json_data = {
            "file_path": result["file_path"],
            "total_sections": result["total_sections"],
            "sections": [],
            "entities": result["entities"]
        }
        for section_type, content in result["sections"].items():
            json_data["sections"].append({
                "section_type": section_type,
                "header": content["header"],
                "line_range": content["line_range"],
                "keywords": result["section_keywords"][section_type],
                "content": content["content"]
            })
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(json_data, f, ensure_ascii=False, indent=4)

# Usage
if __name__ == "__main__":
    extractor = ResumeSectionExtractor()
    resume_file = "Syed_Muneeb_Ahmed_Resume.pdf"
    result = extractor.process_resume_sections(resume_file)
    extractor.save_section_analysis_json(result, "resume.json")
    print(json.dumps(result, indent=2))
