"""Local role- and skill-specific question and feedback templates."""
PROBES = {
    "sql":"Walk through a query you wrote. How did you verify the joins and filters?",
    "java":"Describe a class you designed. Which responsibilities did you keep outside it?",
    "python":"Describe a Python component you wrote. How did you test an unexpected input?",
    "flask":"Trace a request through a Flask route, including validation and the response.",
    "git":"Describe a Git change you reviewed. How did you verify the merged result?",
    "spring boot":"Trace a request from a Spring controller to the database. Where did validation happen?",
    "excel":"How did you check your workbook for duplicate rows and incorrect totals?",
    "figma":"What user observation led you to revise a Figma prototype?",
}


def guidance(title, analysis):
    matched, missing = analysis["matched_skills"], analysis["missing_skills"]
    questions = [f"Which project best prepares you for the {title} role? Explain your contribution and one outcome."]
    for skill in (matched or analysis["detected_skills"])[:2]:
        questions.append(PROBES.get(skill, f"Where did you use {skill}? Describe one design choice and how you tested it."))
    if missing:
        questions.append(f"The document gives limited evidence for {missing[0]}. What related work could you demonstrate?")
    tips = []
    if analysis["match_score"] is None:
        tips.append("Use a selectable-text resume with Skills and Projects sections. Ask the recruiter to review the original.")
    if matched:
        tips.append(f"Connect {matched[0]} to a specific project, your contribution and a result you can verify.")
    if missing:
        tips.append(f"If you used {', '.join(missing[:3])}, add a concrete example. Otherwise explain related learning separately.")
    if not tips:
        tips.append("Add a project with a named tool, your responsibility and an outcome.")
    tips.append("Prepare a project artifact or test result to discuss during the interview.")
    return questions, tips
