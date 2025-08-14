import json

# Load the resume parser results
with open("parsed_results.json", "r", encoding="utf-8") as f:
    data = json.load(f)

# Start HTML
html = """
<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<title>Resume Parser Results</title>
<style>
    body { font-family: Arial, sans-serif; background: #f9f9f9; padding: 20px; }
    h1 { text-align: center; }
    .parser { background: white; border-radius: 8px; padding: 20px; margin-bottom: 30px; box-shadow: 0 2px 8px rgba(0,0,0,0.1); }
    .section { margin-bottom: 15px; }
    .section h2 { background: #007BFF; color: white; padding: 8px; border-radius: 5px; font-size: 18px; }
    .section p { background: #f4f4f4; padding: 10px; border-radius: 5px; white-space: pre-wrap; }
</style>
</head>
<body>
<h1>Resume Parser Output</h1>
"""

# Parser main info
html += '<div class="parser">'
html += f"<h2>Name</h2><p>{data.get('Name', 'N/A')}</p>"
html += f"<h2>Email(s)</h2><p>{', '.join(data.get('Emails', [])) or 'N/A'}</p>"
html += f"<h2>Phone(s)</h2><p>{', '.join(data.get('Phones', [])) or 'N/A'}</p>"

# Resume sections
if "Sections" in data:
    for section_name, content in data["Sections"].items():
        html += f'''
        <div class="section">
            <h2>{section_name}</h2>
            <p>{'<br>'.join(content) if isinstance(content, list) else content}</p>
        </div>
        '''

html += "</div>"  # Close parser div

# End HTML
html += """
</body>
</html>
"""

# Save HTML file
with open("resume_results.html", "w", encoding="utf-8") as f:
    f.write(html)

print("HTML file created: resume_results.html")
