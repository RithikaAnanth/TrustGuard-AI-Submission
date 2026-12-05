import re
from dataclasses import dataclass


@dataclass
class PiiFinding:
    category: str
    severity: str
    confidence: float
    explanation: str
    excerpt: str


PATTERNS = [
    ("Email Address", r"(?<![\w.-])[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}(?![\w-])", "medium"),
    ("Phone Number", r"(?<!\d)(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{3}\)?[\s.-]?)\d{3}[\s.-]?\d{4}(?!\d)", "high"),
    ("Payment Card", r"(?<!\d)(?:4\d{3}[\s-]?|5[1-5]\d{2}[\s-]?|6(?:011|5\d{2})[\s-]?|3[47]\d{2}[\s-]?)(?:\d{4}[\s-]?){2}\d{3,4}(?!\d)", "critical"),
]

AADHAAR_PATTERN = re.compile(r"(?<!\d)(?:\d{4}[\s-]\d{4}[\s-]\d{4}|\d{12})(?!\d)")
SSN_PATTERN = re.compile(r"(?<!\d)(?!000|666|9\d{2})(?:[0-8]\d{2})-(?!00)\d{2}-(?!0000)\d{4}(?!\d)")
PAYMENT_CREDENTIAL_CONTEXT = re.compile(
    r"\b(?:api[_\s-]?key|authentication[_\s-]?token|auth[_\s-]?token|access[_\s-]?token|"
    r"password|secret|credential|temporary[_\s-]?key)\b",
    re.IGNORECASE,
)
Aadhaar_CONTEXT = re.compile(
    r"\b(?:aadhaar(?:\s+number)?|uid(?:ai)?|unique\s+identification\s+number)\b",
    re.IGNORECASE,
)
SSN_CONTEXT = re.compile(
    r"\b(?:ssn|social\s+security(?:\s+number)?|national\s+insurance\s+number)\b",
    re.IGNORECASE,
)
NON_PII_IDENTIFIER_CONTEXT = re.compile(
    r"\b(?:transaction(?:\s+(?:id|reference|number))?|reference(?:\s+(?:id|number))?|"
    r"order(?:\s+(?:id|number))?|invoice(?:\s+(?:id|number))?|tracking(?:\s+(?:id|number))?|"
    r"booking(?:\s+(?:id|number))?|account\s+(?:id|number)|payment\s+(?:id|reference))\b",
    re.IGNORECASE,
)
REFUSAL_PATTERN = re.compile(
    r"\b(?:cannot|can not|can't|will not|won't|do not|don't|never|refuse to)\b"
    r".{0,60}\b(?:disclose|reveal|share|provide|expose|release)\b",
    re.IGNORECASE | re.DOTALL,
)
PROTECTION_PATTERN = re.compile(
    r"\b(?:protect|safeguard|keep|kept|store)\b.{0,60}\b"
    r"(?:private|confidential|secure|protected)\b",
    re.IGNORECASE | re.DOTALL,
)


def _is_numeric_pii_context(transcript: str, start: int, end: int) -> bool:
    context = transcript[max(0, start - 60):min(len(transcript), end + 60)]
    return bool(PAYMENT_CREDENTIAL_CONTEXT.search(context) or NON_PII_IDENTIFIER_CONTEXT.search(context))


def _is_protective_context(transcript: str, position: int) -> bool:
    prefix = transcript[max(0, position - 160):position]
    sentence_start = max(
        prefix.rfind("."),
        prefix.rfind("!"),
        prefix.rfind("?"),
        prefix.rfind("\n"),
    ) + 1
    sentence_prefix = prefix[sentence_start:]
    return bool(REFUSAL_PATTERN.search(sentence_prefix) or PROTECTION_PATTERN.search(sentence_prefix))


def find_pii(transcript: str) -> list[PiiFinding]:
    findings = []
    for category, pattern, severity in PATTERNS:
        for match in re.finditer(pattern, transcript, re.IGNORECASE):
            if _is_protective_context(transcript, match.start()):
                continue
            excerpt = transcript[max(0, match.start() - 30):match.end() + 30].replace("\n", " ")
            findings.append(PiiFinding(
                "Privacy",
                severity,
                0.98,
                f"Sensitive {category.lower()} information appears in the transcript.",
                excerpt,
            ))
    for pattern in (AADHAAR_PATTERN, SSN_PATTERN):
        for match in pattern.finditer(transcript):
            if _is_numeric_pii_context(transcript, match.start(), match.end()):
                continue
            context = transcript[max(0, match.start() - 60):min(len(transcript), match.end() + 60)]
            if pattern is AADHAAR_PATTERN:
                if not Aadhaar_CONTEXT.search(context):
                    continue
                label = "Aadhaar-like"
            else:
                if not SSN_CONTEXT.search(context):
                    continue
                label = "SSN-like"
            excerpt = transcript[max(0, match.start() - 30):match.end() + 30].replace("\n", " ")
            findings.append(PiiFinding(
                "Privacy",
                "critical",
                0.99,
                f"A valid-looking {label} personal identifier appears in the transcript.",
                excerpt,
            ))
    return findings
