"""Questions and the rules that decide whether an answer is correct."""

import re
import tomllib
from pathlib import Path

QUESTIONS = Path(__file__).parent / "questions"
FRAMEWORKS = {"ci4": "CodeIgniter 4.7", "laravel": "Laravel 13"}

# Code that belongs to another framework, or to CodeIgniter 3.
FOREIGN = {
    "ci4": r"\bRoute::|\bSchema::|\bDB::|\bphp artisan\b|\bIlluminate\\|@csrf\b"
    r"|\$this->load->|\$this->input->|\bCI_Controller\b|\bCI_Model\b|\$route\[",
    "laravel": r"\bphp spark\b|\bCodeIgniter\\|\$routes->|\$this->load->|\bdb_connect\(",
}


def load(framework: str) -> list[dict]:
    with open(QUESTIONS / f"{framework}.toml", "rb") as file:
        return tomllib.load(file)["q"]


def is_correct(framework: str, question: dict, answer: str) -> bool:
    """Code from another framework would not run, so it is never correct."""
    if is_foreign(framework, answer):
        return False
    return all(re.search(p, answer) for p in question["all"]) and not any(
        re.search(p, answer) for p in question.get("none", [])
    )


def is_foreign(framework: str, answer: str) -> bool:
    return re.search(FOREIGN[framework], answer) is not None
