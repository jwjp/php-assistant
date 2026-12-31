"""Questions and the rules that decide whether an answer is correct."""

import re
import shutil
import subprocess
import tomllib
from pathlib import Path

QUESTIONS = Path(__file__).parent / "questions"

SETS = ("ci4", "ci4_check", "laravel", "ci4_tasks", "laravel_tasks", "ci4_unclear")

# Code that belongs to another framework, or to CodeIgniter 3.
FOREIGN = {
    "ci4": r"\bRoute::|\bSchema::|\bDB::|\bphp artisan\b|\bIlluminate\\|@csrf\b"
    r"|\$this->load->|\$this->input->|\$this->form_validation->|\bCI_Controller\b|\bCI_Model\b|\$route\[",
    "laravel": r"\bphp spark\b|\bCodeIgniter\\|\$routes->|\$this->load->|\bdb_connect\(",
}


def framework_of(questions: str) -> str:
    """"ci4_check" holds questions about "ci4"."""
    return questions.split("_")[0]


def load(questions: str) -> list[dict]:
    with open(QUESTIONS / f"{questions}.toml", "rb") as file:
        return tomllib.load(file)["q"]


def syntax_error(answer: str) -> str:
    """The first error PHP finds in the code blocks, or an empty string."""
    php = shutil.which("php")
    if not php:
        raise RuntimeError("Grading tasks needs PHP")
    # The PHP only gets parsed (-l), never run.
    for language, code in re.findall(r"^\s*```(\w*)\n(.*?)^\s*```", answer, re.M | re.S):
        if language not in ("php", "") or "$" not in code:
            continue
        if re.match(r"\s*((/\*.*?\*/|//[^\n]*)\s*)*(public|protected|private) ", code, re.S):
            code = "class A {\n" + code + "\n}"  # Methods shown without their class.
        if not re.search(r"<\?(php|=)", code):
            code = "<?php\n" + code
        result = subprocess.run(
            [php, "-n", "-d", "display_errors=1", "-l"], input=code.encode(), capture_output=True
        )
        if result.returncode:
            return result.stdout.decode(errors="replace").strip().splitlines()[0]
    return ""


def is_correct(framework: str, question: dict, answer: str) -> bool:
    """Code from another framework would not run, so it is never correct."""
    if is_foreign(framework, answer):
        return False
    if "reference" not in question and syntax_error(answer):
        return False
    return all(re.search(p, answer) for p in question["all"]) and not any(
        re.search(p, answer) for p in question.get("none", [])
    )


def is_foreign(framework: str, answer: str) -> bool:
    return re.search(FOREIGN[framework], answer) is not None
