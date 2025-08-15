import fitz  # PyMuPDF
import spacy
import re
import json

nlp = spacy.load("en_core_web_sm")

# Load section keywords
with open("resume_section_keywords.json", "r", encoding="utf-8") as f:
    section_keywords_data = json.load(f)

SECTION_KEYWORDS = {kw.upper() for group in section_keywords_data.values() for kw in group}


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


def get_name_from_top(sections, top_lines=1):
    """Extract candidate name from the first few lines of the resume."""
    top_text = " ".join([sec["text"] for sec in sections[:top_lines]])
    doc = nlp(top_text)

    for ent in doc.ents:
        if ent.label_ == "PERSON":
            return ent.text  # First PERSON match is likely the name
    return None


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

    # Get name from only the top few lines
    final_name = get_name_from_top(sections)

    data = {
        "Name": final_name,
        "Emails": list(set(emails)),
        "Phones": list(set(phones)),
        "Sections": detected_sections
    }

    with open(output_json, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)
    print(f"Parsed results saved to {output_json}")

    return data


if __name__ == "__main__":
    pdf_path = "MUHAMMAD_HUZAIFA_KHAN.pdf"
    parse_resume_with_sections(pdf_path)
