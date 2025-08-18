import fitz  # PyMuPDF
import spacy
import re
import json
import pytesseract
from PIL import Image
import cv2
import numpy as np
from datetime import datetime
import dateutil.parser as date_parser
import difflib
from typing import Dict, List, Tuple
import time
import os

# Configure Tesseract path for Windows
pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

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

class ResumeParser:
    def __init__(self):
        self.evaluation_metrics = {}
    
    def preprocess_image(self, image):
        """Preprocess image for better OCR results"""
        # Convert to grayscale
        gray = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2GRAY)
        
        # Apply denoising
        denoised = cv2.fastNlMeansDenoising(gray)
        
        # Apply threshold to get better contrast
        _, thresh = cv2.threshold(denoised, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        
        # Morphological operations to clean up
        kernel = np.ones((1, 1), np.uint8)
        cleaned = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel)
        
        return Image.fromarray(cleaned)
    
    def extract_text_ocr(self, pdf_path, use_preprocessing=True):
        """Extract text using OCR with optional preprocessing"""
        doc = fitz.open(pdf_path)
        all_text = []
        
        for page_num in range(len(doc)):
            page = doc[page_num]
            
            # Convert page to image
            mat = fitz.Matrix(2, 2)  # 2x zoom for better OCR quality
            pix = page.get_pixmap(matrix=mat)
            img_data = pix.tobytes("ppm")
            
            # Convert to PIL Image
            image = Image.open(io.BytesIO(img_data))
            
            if use_preprocessing:
                image = self.preprocess_image(image)
            
            # OCR with different configurations
            ocr_configs = [
                '--psm 6',  # Uniform block of text
                '--psm 4',  # Single column text
                '--psm 3'   # Fully automatic
            ]
            
            best_text = ""
            max_confidence = 0
            
            for config in ocr_configs:
                try:
                    # Extract text with confidence scores
                    data = pytesseract.image_to_data(image, config=config, output_type=pytesseract.Output.DICT)
                    
                    # Calculate average confidence
                    confidences = [int(conf) for conf in data['conf'] if int(conf) > 0]
                    avg_confidence = sum(confidences) / len(confidences) if confidences else 0
                    
                    if avg_confidence > max_confidence:
                        max_confidence = avg_confidence
                        best_text = pytesseract.image_to_string(image, config=config)
                
                except Exception as e:
                    print(f"OCR config {config} failed: {e}")
                    continue
            
            all_text.append({
                "page": page_num + 1,
                "text": best_text,
                "confidence": max_confidence
            })
            
            print(f"Page {page_num + 1} OCR completed with {max_confidence:.1f}% confidence")
        
        doc.close()
        return all_text
    
    def extract_sections_pymupdf(self, pdf_path):
        """Original PyMuPDF extraction method"""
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
                                "font": s["font"],
                                "method": "pymupdf"
                            })
        
        doc.close()
        return sections
    
    def extract_name_components(self, full_name):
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
    
    def extract_skills(self, text):
        """Extract technical skills from text"""
        skills = []
        text_lower = text.lower()
        
        for category, skill_list in SKILL_KEYWORDS.items():
            for skill in skill_list:
                if skill in text_lower:
                    skills.append(skill.title())
        
        # Additional pattern matching for skills
        skill_patterns = [
            r'\b(Python|Java|JavaScript|React|SQL|AWS|Docker|Git|HTML|CSS|PHP|C\+\+|C#)\b',
        ]
        
        for pattern in skill_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                if isinstance(match, str) and len(match) > 1:
                    skills.append(match)
        
        return list(set(skills))
    
    def get_name_from_text(self, text, method="spacy"):
        """Extract candidate name using different methods"""
        if method == "spacy":
            doc = nlp(text)
            for ent in doc.ents:
                if ent.label_ == "PERSON":
                    return ent.text
        
        elif method == "regex":
            # Pattern for names (2-3 capitalized words)
            name_pattern = r'\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,2}\b'
            matches = re.findall(name_pattern, text)
            if matches:
                return matches[0]
        
        return None
    
    def calculate_score(self, data):
        """Calculate a completeness score"""
        score = 0
        max_score = 100
        
        # Name (15 points)
        if data.get("full_name"):
            score += 15
        
        # Contact info (20 points)
        if data.get("email"):
            score += 10
        if data.get("phone"):
            score += 10
        
        # Skills (25 points)
        skills = data.get("skills", {}).get("technical_skills", [])
        score += min(len(skills) * 3, 25)
        
        # Experience (20 points)
        experience = data.get("experience", [])
        score += min(len(experience) * 10, 20)
        
        # Education (10 points)
        education = data.get("education", [])
        score += min(len(education) * 10, 10)
        
        # Projects (10 points)
        projects = data.get("projects", [])
        score += min(len(projects) * 2, 10)
        
        return min(score, max_score)
    
    def compare_extraction_methods(self, pdf_path):
        """Compare PyMuPDF vs OCR extraction"""
        print("=== EXTRACTION METHOD COMPARISON ===")
        
        # Method 1: PyMuPDF
        start_time = time.time()
        pymupdf_sections = self.extract_sections_pymupdf(pdf_path)
        pymupdf_text = " ".join([sec["text"] for sec in pymupdf_sections])
        pymupdf_time = time.time() - start_time
        
        # Method 2: OCR
        start_time = time.time()
        ocr_results = self.extract_text_ocr(pdf_path)
        ocr_text = " ".join([page["text"] for page in ocr_results])
        ocr_time = time.time() - start_time
        
        # Calculate metrics
        comparison = {
            "pymupdf": {
                "text_length": len(pymupdf_text),
                "processing_time": pymupdf_time,
                "method": "Native PDF extraction"
            },
            "ocr": {
                "text_length": len(ocr_text),
                "processing_time": ocr_time,
                "avg_confidence": sum([page["confidence"] for page in ocr_results]) / len(ocr_results),
                "method": "OCR extraction"
            }
        }
        
        # Text similarity
        similarity = difflib.SequenceMatcher(None, pymupdf_text.lower(), ocr_text.lower()).ratio()
        comparison["text_similarity"] = similarity
        
        return comparison, pymupdf_text, ocr_text
    
    def evaluate_extraction_quality(self, text, method_name):
        """Evaluate the quality of extracted text"""
        metrics = {}
        
        # Basic metrics
        metrics["text_length"] = len(text)
        metrics["word_count"] = len(text.split())
        metrics["line_count"] = len(text.split('\n'))
        
        # Email detection
        email_pattern = r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b"
        emails = re.findall(email_pattern, text)
        metrics["emails_found"] = len(emails)
        
        # Phone detection
        phone_pattern = r"\+?\d[\d\s\-\(\)]{8,}\d"
        phones = re.findall(phone_pattern, text)
        metrics["phones_found"] = len(phones)
        
        # Skills detection
        skills = self.extract_skills(text)
        metrics["skills_found"] = len(skills)
        
        # Name detection
        name_spacy = self.get_name_from_text(text, "spacy")
        name_regex = self.get_name_from_text(text, "regex")
        metrics["name_detected_spacy"] = bool(name_spacy)
        metrics["name_detected_regex"] = bool(name_regex)
        
        # Text quality indicators
        metrics["uppercase_ratio"] = sum(1 for c in text if c.isupper()) / len(text) if text else 0
        metrics["digit_ratio"] = sum(1 for c in text if c.isdigit()) / len(text) if text else 0
        metrics["special_char_ratio"] = sum(1 for c in text if not c.isalnum() and not c.isspace()) / len(text) if text else 0
        
        return metrics
    
    def run_comprehensive_evaluation(self, pdf_path, ground_truth=None):
        """Run comprehensive evaluation comparing methods"""
        print(f"\n🔍 COMPREHENSIVE RESUME PARSING EVALUATION")
        print(f"📄 File: {pdf_path}")
        print("=" * 60)
        
        # Compare extraction methods
        comparison, pymupdf_text, ocr_text = self.compare_extraction_methods(pdf_path)
        
        # Evaluate each method
        pymupdf_metrics = self.evaluate_extraction_quality(pymupdf_text, "PyMuPDF")
        ocr_metrics = self.evaluate_extraction_quality(ocr_text, "OCR")
        
        # Parse with both methods
        pymupdf_result = self.parse_text_to_json(pymupdf_text, "PyMuPDF")
        ocr_result = self.parse_text_to_json(ocr_text, "OCR")
        
        # Create evaluation report
        evaluation_report = {
            "file_info": {
                "filename": os.path.basename(pdf_path),
                "evaluation_timestamp": datetime.now().isoformat()
            },
            "method_comparison": comparison,
            "extraction_metrics": {
                "pymupdf": pymupdf_metrics,
                "ocr": ocr_metrics
            },
            "parsing_results": {
                "pymupdf": {
                    "score": pymupdf_result["score"],
                    "fields_extracted": self.count_extracted_fields(pymupdf_result)
                },
                "ocr": {
                    "score": ocr_result["score"],
                    "fields_extracted": self.count_extracted_fields(ocr_result)
                }
            },
            "recommendations": self.generate_recommendations(comparison, pymupdf_metrics, ocr_metrics)
        }
        
        # Print evaluation results
        self.print_evaluation_report(evaluation_report)
        
        # Save detailed results
        self.save_evaluation_results(evaluation_report, pymupdf_result, ocr_result, pdf_path)
        
        return evaluation_report
    
    def count_extracted_fields(self, result):
        """Count successfully extracted fields"""
        count = 0
        fields_to_check = [
            "full_name", "email", "phone", "summary"
        ]
        
        for field in fields_to_check:
            if result.get(field):
                count += 1
        
        # Count arrays
        array_fields = ["technical_skills", "experience", "education", "projects"]
        for field in array_fields:
            if field == "technical_skills":
                if result.get("skills", {}).get("technical_skills"):
                    count += 1
            elif result.get(field):
                count += 1
        
        return count
    
    def generate_recommendations(self, comparison, pymupdf_metrics, ocr_metrics):
        """Generate recommendations based on evaluation"""
        recommendations = []
        
        # Processing time recommendation
        if comparison["pymupdf"]["processing_time"] < comparison["ocr"]["processing_time"]:
            recommendations.append("PyMuPDF is significantly faster for this document")
        
        # Text extraction quality
        if pymupdf_metrics["text_length"] > ocr_metrics["text_length"] * 1.2:
            recommendations.append("PyMuPDF extracted more text content")
        elif ocr_metrics["text_length"] > pymupdf_metrics["text_length"] * 1.2:
            recommendations.append("OCR extracted more text content - document may be image-based")
        
        # Information extraction
        if pymupdf_metrics["emails_found"] > ocr_metrics["emails_found"]:
            recommendations.append("PyMuPDF better at extracting email addresses")
        elif ocr_metrics["emails_found"] > pymupdf_metrics["emails_found"]:
            recommendations.append("OCR better at extracting email addresses")
        
        # Overall recommendation
        if comparison["text_similarity"] < 0.7:
            recommendations.append("Low similarity between methods - consider hybrid approach")
        
        if not recommendations:
            recommendations.append("Both methods performed similarly")
        
        return recommendations
    
    def print_evaluation_report(self, report):
        """Print formatted evaluation report"""
        print("\n📊 EVALUATION RESULTS")
        print("-" * 40)
        
        comp = report["method_comparison"]
        print(f"⏱️  Processing Time:")
        print(f"   PyMuPDF: {comp['pymupdf']['processing_time']:.2f}s")
        print(f"   OCR: {comp['ocr']['processing_time']:.2f}s")
        
        print(f"\n📝 Text Extraction:")
        print(f"   PyMuPDF: {comp['pymupdf']['text_length']} characters")
        print(f"   OCR: {comp['ocr']['text_length']} characters")
        print(f"   Similarity: {comp['text_similarity']:.1%}")
        
        if 'avg_confidence' in comp['ocr']:
            print(f"   OCR Confidence: {comp['ocr']['avg_confidence']:.1f}%")
        
        print(f"\n🎯 Parsing Scores:")
        print(f"   PyMuPDF: {report['parsing_results']['pymupdf']['score']}/100")
        print(f"   OCR: {report['parsing_results']['ocr']['score']}/100")
        
        print(f"\n💡 Recommendations:")
        for rec in report["recommendations"]:
            print(f"   • {rec}")
    
    def save_evaluation_results(self, evaluation_report, pymupdf_result, ocr_result, pdf_path):
        """Save all evaluation results to files"""
        base_name = os.path.splitext(os.path.basename(pdf_path))[0]
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # Save evaluation report
        eval_filename = f"{base_name}_evaluation_{timestamp}.json"
        with open(eval_filename, "w", encoding="utf-8") as f:
            json.dump(evaluation_report, f, indent=2, ensure_ascii=False)
        
        # Save PyMuPDF results
        pymupdf_filename = f"{base_name}_pymupdf_{timestamp}.json"
        with open(pymupdf_filename, "w", encoding="utf-8") as f:
            json.dump(pymupdf_result, f, indent=2, ensure_ascii=False)
        
        # Save OCR results
        ocr_filename = f"{base_name}_ocr_{timestamp}.json"
        with open(ocr_filename, "w", encoding="utf-8") as f:
            json.dump(ocr_result, f, indent=2, ensure_ascii=False)
        
        print(f"\n💾 Results saved:")
        print(f"   Evaluation: {eval_filename}")
        print(f"   PyMuPDF: {pymupdf_filename}")
        print(f"   OCR: {ocr_filename}")
    
    def parse_text_to_json(self, text, method_name):
        """Parse extracted text to structured JSON"""
        # Basic parsing logic (simplified for this example)
        doc = nlp(text)
        
        # Extract basic information
        email_pattern = r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b"
        phone_pattern = r"\+?\d[\d\s\-\(\)]{8,}\d"
        
        emails = re.findall(email_pattern, text)
        phones = re.findall(phone_pattern, text)
        
        # Extract name
        full_name = self.get_name_from_text(text, "spacy")
        first_name, middle_name, last_name = self.extract_name_components(full_name)
        
        # Extract skills
        technical_skills = self.extract_skills(text)
        
        # Generate summary
        summary = f"Professional with experience in {', '.join(technical_skills[:3])}." if technical_skills else ""
        
        # Build data structure
        data = {
            "full_name": full_name or "",
            "first_name": first_name,
            "middle_name": middle_name,
            "last_name": last_name,
            "email": emails[0] if emails else "",
            "phone": phones[0] if phones else "",
            "address": "",
            "summary": summary,
            "skills": {
                "technical_skills": technical_skills,
                "soft_skills": [],
                "languages": [],
                "certifications": [],
                "other_skills": []
            },
            "education": [],
            "experience": [],
            "projects": [],
            "extraction_method": method_name,
            "score": 0
        }
        
        # Calculate score
        data["score"] = self.calculate_score(data)
        
        return data

# Usage example and testing
if __name__ == "__main__":
    import io
    
    parser = ResumeParser()
    
    # Test with a PDF file
    pdf_path = "osaid-1.pdf"
    
    if os.path.exists(pdf_path):
        # Run comprehensive evaluation
        evaluation_report = parser.run_comprehensive_evaluation(pdf_path)
        
        print(f"\n✅ Evaluation completed!")
        print(f"Check the generated JSON files for detailed results.")
    else:
        print(f"❌ PDF file not found: {pdf_path}")
        print("Please ensure the PDF file exists in the current directory.")