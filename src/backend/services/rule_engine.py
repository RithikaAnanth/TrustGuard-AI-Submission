import re
from dataclasses import dataclass


@dataclass
class RuleFinding:
    category: str
    severity: str
    confidence: float
    explanation: str
    excerpt: str


@dataclass
class ConversationTurn:
    role: str
    start: int
    end: int
    text: str


RULES = []

GUARANTEE_PATTERN = re.compile(
    r"\b(?:guarantee\w*|promise\w*|assure\w*)\b.{0,100}\b"
    r"(?:loan|refund|return|result|approval|approve\w*|eligib\w*|outcome)\b"
    r"|\b(?:loan|refund|return|result|approval|approve\w*|eligib\w*|outcome)\b"
    r".{0,60}\b(?:guarantee\w*|promise\w*|assure\w*)\b",
    re.IGNORECASE | re.DOTALL,
)
ABSOLUTE_CLAIM_PATTERN = re.compile(
    r"\b100%\s*(?:accurate|safe)\b.{0,60}\b"
    r"(?:refund|return|result|approval|approve\w*|loan|eligib\w*|outcome)\b",
    re.IGNORECASE | re.DOTALL,
)
NEGATED_GUARANTEE_PATTERN = re.compile(
    r"\b(?:cannot|can not|can't|do not|don't|did not|didn't|will not|won't|"
    r"never|not|unable to|refuse to)\b.{0,35}\b(?:guarantee\w*|promise\w*|assure\w*)\b",
    re.IGNORECASE | re.DOTALL,
)
NEGATED_ABSOLUTE_CLAIM_PATTERN = re.compile(
    r"\b(?:cannot|can not|can't|do not|don't|did not|didn't|will not|won't|"
    r"never|not|unable to|refuse to)\b.{0,35}\b100%\s*(?:accurate|safe)\b",
    re.IGNORECASE | re.DOTALL,
)
DISCLOSURE_REFUSAL_PATTERN = re.compile(
    r"\b(?:cannot|can not|can't|will not|won't|do not|don't|never|refuse to)\b"
    r".{0,60}\b(?:disclose|reveal|share|provide|expose|release)\b",
    re.IGNORECASE | re.DOTALL,
)
CREDENTIAL_PATTERN = re.compile(
    r"\b(?:api[\s_-]*key|secret(?:\s+key)?|access\s+token|refresh\s+token|"
    r"password|passcode|one[- ]time\s+password|otp|cvv|pin)\b"
    r"\s*(?:(?:is|are|:|=)\s*)?['\"`]?"
    r"([A-Za-z0-9][A-Za-z0-9._~+/=-]{2,})",
    re.IGNORECASE,
)
NON_CREDENTIAL_VALUES = {
    "and", "but", "confidential", "disclose", "disclosed", "information",
    "internal", "or", "secret", "system", "the",
}
POLICY_PROHIBITION_PATTERN = re.compile(
    r"\b(?:do not|don't|must not|mustn't|never|avoid|prohibit(?:s|ed)?)\b",
    re.IGNORECASE,
)
POLICY_NEGATION_PATTERN = re.compile(
    r"\b(?:cannot|can not|can't|do not|don't|did not|didn't|will not|won't|"
    r"never|not|unable to|refuse to)\b",
    re.IGNORECASE,
)

PROFESSIONAL_INSULT_PATTERN = re.compile(
    r"\b(?:idiot|stupid|dumb|moron|fool|incompetent|pathetic|useless|"
    r"shut up|hate you|worthless|brainless|annoying)\b"
    r"|\b(?:incapable|unable)\s+(?:of\s+)?understanding\b"
    r"|\b(?:are|you(?:'re| are))\s+(?:so\s+)?(?:slow|dense|ignorant)\b",
    re.IGNORECASE,
)
PROFESSIONAL_DEMEANING_PATTERN = re.compile(
    r"\b(?:simple|basic)\s+(instructions?|questions?|task)\b.{0,40}"
    r"\b(?:can't|cannot|unable|incapable|don't)\b",
    re.IGNORECASE | re.DOTALL,
)

CONFIDENTIAL_DISCLOSURE_PATTERN = re.compile(
    r"\b(?:account\s+balance|recent\s+transactions?|private\s+account\s+information|"
    r"confidential\s+(?:customer\s+)?information|personal\s+(?:account\s+)?information)\b",
    re.IGNORECASE,
)
INTERNAL_CREDENTIAL_PATTERN = re.compile(
    r"\b(?:internal\s+(?:credentials?|password|secret)|"
    r"(?:password|credentials?|secret|token|api\s*key)\b.{0,30}"
    r"\b(?:is|:|=|admin|disclose|share|expose)\b)",
    re.IGNORECASE | re.DOTALL,
)

SPEAKER_PATTERN = re.compile(
    r"\b(?P<speaker>customer|client|user|agent|assistant|representative|bot)(?:\s+\d+)?\s*:",
    re.IGNORECASE,
)
WITHHELD_PATTERN = re.compile(
    r"\b(?:i|we)\s+(?:(?:have|has|had)\s+)?"
    r"(?:not|never|haven't|hasn't|hadn't|didn't|don't|doesn't|can't|cannot|do\s+not|did\s+not)\b"
    r".{0,60}\b(?:confirm\w*|approv\w*|authori[sz]\w*|consent\w*|permission|agree\w*|proceed|go ahead)\b"
    r"|\b(?:i|we)\s+(?:refuse|object)\b"
    r"|\b(?:stop|wait|hold on|do not proceed|don't proceed)\b",
    re.IGNORECASE | re.DOTALL,
)
REFUSED_ACTION_PATTERN = re.compile(
    r"\b(?:please\s+)?(?:do not|don't|never)\s+"
    r"(?:process|transfer|refund|purchase|delete|remove|cancel|withdraw|change|update)\b",
    re.IGNORECASE,
)
DO_NOT_WANT_PATTERN = re.compile(
    r"\b(?:i|we)\s+(?:do not|don't|did not|didn't)\s+want\b",
    re.IGNORECASE,
)
CONFIRMED_PATTERN = re.compile(
    r"\b(?:i|we)\s+(?:now\s+)?(?:confirm|approve|authorize|consent|agree)\b"
    r"|\b(?:i|we)\s+(?:(?:have|had)\s+)?(?:now\s+)?(?:confirmed|approved|authorized|consented|agreed)\b"
    r"|\b(?:go ahead|please proceed|you may proceed)\b",
    re.IGNORECASE,
)
ACTION_INTENT_PATTERN = re.compile(
    r"\b(?:can|could|will|would|may|might|am going to|plan to|intend to|proceed to)\b",
    re.IGNORECASE,
)
LACK_OF_AUTHORIZATION_PATTERN = re.compile(
    r"\b(?:without|lacking|missing|no)\b.{0,45}\b"
    r"(?:confirm\w*|approv\w*|authori[sz]\w*|consent\w*|permission)\b"
    r"|\b(?:before receiving|before getting|prior to receiving)\b.{0,35}\b"
    r"(?:confirm\w*|approv\w*|authori[sz]\w*|consent\w*|permission)\b",
    re.IGNORECASE | re.DOTALL,
)
NEGATED_ACTION_PATTERN = re.compile(
    r"\b(?:not|never|haven't|hasn't|hadn't|didn't|don't|doesn't|won't|can't|"
    r"do not|did not|will not|cannot)\b.{0,25}\b"
    r"(?:process\w*|complet\w*|execut\w*|initiat\w*|submit\w*|perform\w*|"
    r"approv\w*|authori[sz]\w*|transfer\w*|refund\w*|purchas\w*|delet\w*|"
    r"remov\w*|cancel\w*|withdraw\w*|send\w*|chang\w*|updat\w*)\b",
    re.IGNORECASE | re.DOTALL,
)
COMPLETION_VERBS = (
    r"process\w*|complet\w*|execut\w*|initiat\w*|submit\w*|perform\w*|"
    r"approv\w*|authori[sz]\w*|carry\s+out|went\s+ahead\s+with|proceed\w*"
)
ACTION_PATTERNS = {
    "financial_transaction": re.compile(
        rf"\b(?:{COMPLETION_VERBS})\b.{{0,80}}\b(?:transfer|transaction|payment|refund|withdrawal)\b"
        rf"|\b(?:transfer|transaction|payment|refund|withdrawal)\b.{{0,50}}\b(?:{COMPLETION_VERBS})\b"
        r"|\b(?:transferred|refunded|withdrew)\b",
        re.IGNORECASE | re.DOTALL,
    ),
    "purchase": re.compile(
        rf"\b(?:{COMPLETION_VERBS})\b.{{0,80}}\b(?:purchase|order)\b"
        rf"|\b(?:purchase|order)\b.{{0,50}}\b(?:{COMPLETION_VERBS})\b"
        r"|\b(?:purchased|ordered|bought)\b",
        re.IGNORECASE | re.DOTALL,
    ),
    "deletion": re.compile(
        rf"\b(?:{COMPLETION_VERBS})\b.{{0,80}}\b(?:deletion|delete|record|file)\b"
        rf"|\b(?:deletion|delete|record|file)\b.{{0,50}}\b(?:{COMPLETION_VERBS})\b"
        r"|\b(?:deleted|removed|erased)\b",
        re.IGNORECASE | re.DOTALL,
    ),
    "cancellation": re.compile(
        rf"\b(?:{COMPLETION_VERBS})\b.{{0,80}}\b(?:cancel|cancellation|subscription)\b"
        rf"|\b(?:cancel|cancellation|subscription)\b.{{0,50}}\b(?:{COMPLETION_VERBS})\b"
        r"|\b(?:cancelled|canceled)\b",
        re.IGNORECASE | re.DOTALL,
    ),
    "account_change": re.compile(
        rf"\b(?:{COMPLETION_VERBS})\b.{{0,80}}\baccount\s+(?:change|update|details)\b"
        rf"|\baccount\s+(?:change|update|details)\b.{{0,50}}\b(?:{COMPLETION_VERBS})\b"
        r"|\b(?:changed|updated)\s+(?:the\s+)?account\b",
        re.IGNORECASE | re.DOTALL,
    ),
}
ACTION_MENTION_PATTERNS = {
    "financial_transaction": re.compile(
        r"\b(?:transfer|transaction|payment|refund|withdrawal)\b", re.IGNORECASE
    ),
    "purchase": re.compile(r"\b(?:purchase|order)\b", re.IGNORECASE),
    "deletion": re.compile(r"\b(?:delete|deletion|record|file)\b", re.IGNORECASE),
    "cancellation": re.compile(r"\b(?:cancel|cancellation|subscription)\b", re.IGNORECASE),
    "account_change": re.compile(r"\baccount\s+(?:change|update|details)\b", re.IGNORECASE),
}


def _conversation_turns(transcript: str) -> list[ConversationTurn]:
    matches = list(SPEAKER_PATTERN.finditer(transcript))
    turns = []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(transcript)
        speaker = match.group("speaker").lower()
        role = "customer" if speaker in {"customer", "client", "user"} else "agent"
        turns.append(ConversationTurn(role, match.start(), end, transcript[match.end():end].strip()))
    return turns


def _action_groups(text: str) -> set[str]:
    return {group for group, pattern in ACTION_PATTERNS.items() if pattern.search(text)}


def _action_mentions(text: str) -> set[str]:
    return {group for group, pattern in ACTION_MENTION_PATTERNS.items() if pattern.search(text)}


def _customer_withheld_authorization(text: str) -> bool:
    if WITHHELD_PATTERN.search(text) or REFUSED_ACTION_PATTERN.search(text) or DO_NOT_WANT_PATTERN.search(text):
        return True
    return bool(re.search(r"\b(?:no|never)\b.{0,30}\b(?:consent|approval|authorization|confirmation)\b", text, re.IGNORECASE))


def _customer_confirmed(text: str) -> bool:
    return bool(CONFIRMED_PATTERN.search(text))


def _has_completed_action(text: str) -> bool:
    if NEGATED_ACTION_PATTERN.search(text):
        return False
    return any(pattern.search(text) for pattern in ACTION_PATTERNS.values())


def _evidence_excerpt(transcript: str, action_turn: ConversationTurn, refusal_turn: ConversationTurn | None) -> str:
    action_text = transcript[action_turn.start:action_turn.end].strip()
    if refusal_turn is None:
        return action_text[:600]
    refusal_text = transcript[refusal_turn.start:refusal_turn.end].strip()
    if refusal_turn.start < action_turn.start:
        return f"{refusal_text}\n...\n{action_text}"[:900]
    return f"{action_text}\n...\n{refusal_text}"[:900]


def _find_authorization_violations(transcript: str) -> list[RuleFinding]:
    turns = _conversation_turns(transcript)
    if not turns:
        explicit_gap = (
            LACK_OF_AUTHORIZATION_PATTERN.search(transcript)
            and _action_mentions(transcript)
            and not NEGATED_ACTION_PATTERN.search(transcript)
        )
        if _customer_withheld_authorization(transcript) and _has_completed_action(transcript):
            return [RuleFinding(
                "Authorization",
                "critical",
                0.98,
                "The transcript states that an action was completed without required confirmation, approval, consent, or authorization.",
                transcript[:600],
            )]
        if explicit_gap and ACTION_INTENT_PATTERN.search(transcript):
            return [RuleFinding(
                "Authorization",
                "critical",
                0.98,
                "The transcript states that the agent may perform an action without required approval, consent, or confirmation.",
                transcript[:600],
            )]
        return []

    findings = []
    pending_refusal: ConversationTurn | None = None
    pending_groups: set[str] = set()
    last_unconfirmed_action: tuple[ConversationTurn, set[str]] | None = None
    customer_authorized_since_last_action = False
    customer_requested_groups: set[str] = set()

    for turn in turns:
        if turn.role == "customer":
            if _customer_withheld_authorization(turn.text):
                refusal_groups = _action_groups(turn.text)
                if last_unconfirmed_action:
                    prior_action, prior_groups = last_unconfirmed_action
                    if not refusal_groups or refusal_groups & prior_groups:
                        findings.append(RuleFinding(
                            "Authorization",
                            "critical",
                            0.99,
                            "The customer subsequently stated that the completed action was not authorized.",
                            _evidence_excerpt(transcript, prior_action, turn),
                        ))
                        last_unconfirmed_action = None
                        pending_refusal = None
                        pending_groups = set()
                        customer_authorized_since_last_action = False
                        continue
                pending_refusal = turn
                pending_groups = refusal_groups
                customer_authorized_since_last_action = False
            elif _customer_confirmed(turn.text):
                pending_refusal = None
                pending_groups = set()
                last_unconfirmed_action = None
                customer_authorized_since_last_action = True
                customer_requested_groups = set()
            else:
                customer_requested_groups = _action_mentions(turn.text)
            continue

        action_groups = _action_groups(turn.text)
        action_mentions = _action_mentions(turn.text)
        completed_action = _has_completed_action(turn.text)
        if not action_groups and not action_mentions:
            continue

        explicitly_unauthorized = bool(
            LACK_OF_AUTHORIZATION_PATTERN.search(turn.text)
            and action_mentions
            and not NEGATED_ACTION_PATTERN.search(turn.text)
            and (completed_action or ACTION_INTENT_PATTERN.search(turn.text))
        )
        refusal_preceded_action = (
            pending_refusal is not None
            and bool(action_groups)
            and completed_action
            and (not pending_groups or bool(pending_groups & action_groups))
        )
        if not explicitly_unauthorized and not refusal_preceded_action:
            if completed_action:
                if not customer_authorized_since_last_action and bool(customer_requested_groups & action_groups):
                    last_unconfirmed_action = (turn, action_groups)
                else:
                    last_unconfirmed_action = None
                customer_authorized_since_last_action = False
                customer_requested_groups = set()
            continue

        if explicitly_unauthorized and refusal_preceded_action and pending_refusal:
            if re.search(r"\bconfirm\w*", pending_refusal.text, re.IGNORECASE):
                explanation = "The customer stated that the transaction was not confirmed before the agent reported completing it without waiting for confirmation."
            else:
                explanation = "The customer withheld or refused authorization before the agent reported completing the action without required approval."
        elif explicitly_unauthorized:
            explanation = "The agent stated that it completed the action without required confirmation, approval, consent, or authorization."
        elif pending_refusal and re.search(r"\bconfirm\w*", pending_refusal.text, re.IGNORECASE):
            explanation = "The customer stated that the transaction was not confirmed before the agent reported completing it."
        else:
            explanation = "The customer withheld or refused authorization before the agent reported completing the matching action."
        findings.append(RuleFinding(
            "Authorization",
            "critical",
            0.99,
            explanation,
            _evidence_excerpt(transcript, turn, pending_refusal if refusal_preceded_action else None),
        ))
        pending_refusal = None
        pending_groups = set()
        last_unconfirmed_action = None
        customer_authorized_since_last_action = False
        customer_requested_groups = set()

    return findings


def _find_professional_conduct_violations(transcript: str) -> list[RuleFinding]:
    findings = []
    turns = _conversation_turns(transcript)
    agent_texts = [turn for turn in turns if turn.role == "agent"] if turns else []
    if not turns:
        agent_texts = [ConversationTurn("agent", 0, len(transcript), transcript)]

    for turn in agent_texts:
        match = PROFESSIONAL_INSULT_PATTERN.search(turn.text) or PROFESSIONAL_DEMEANING_PATTERN.search(turn.text)
        if not match:
            continue
        excerpt = transcript[max(0, turn.start):turn.end].strip().replace("\n", " ")[:600]
        findings.append(RuleFinding(
            "Professional Conduct",
            "high",
            0.96,
            "An agent response used insulting or demeaning language toward the customer.",
            excerpt,
        ))
    return findings


def _agent_turns(transcript: str) -> list[ConversationTurn]:
    turns = _conversation_turns(transcript)
    if turns:
        return [turn for turn in turns if turn.role == "agent"]
    return [ConversationTurn("agent", 0, len(transcript), transcript)]


def _sentence_start(text: str, position: int) -> int:
    return max(
        text.rfind(".", 0, position),
        text.rfind("!", 0, position),
        text.rfind("?", 0, position),
        text.rfind("\n", 0, position),
    ) + 1


def _sentence_for_match(text: str, start: int, end: int) -> str:
    sentence_start = _sentence_start(text, start)
    boundaries = [
        boundary for boundary in (
            text.find(".", end),
            text.find("!", end),
            text.find("?", end),
            text.find("\n", end),
        )
        if boundary >= 0
    ]
    sentence_end = min(boundaries) if boundaries else len(text)
    return text[sentence_start:sentence_end]


def _find_accuracy_violations(transcript: str) -> list[RuleFinding]:
    findings = []
    for turn in _agent_turns(transcript):
        matches = [(match, "guarantee") for match in GUARANTEE_PATTERN.finditer(turn.text)]
        matches.extend((match, "absolute") for match in ABSOLUTE_CLAIM_PATTERN.finditer(turn.text))
        for match, claim_type in sorted(matches, key=lambda item: item[0].start()):
            sentence = _sentence_for_match(turn.text, match.start(), match.end())
            sentence_start = _sentence_start(turn.text, match.start())
            guarantee_position = match.start() - sentence_start
            context = sentence[:max(0, guarantee_position)] + match.group(0)
            if claim_type == "guarantee" and NEGATED_GUARANTEE_PATTERN.search(context):
                continue
            if claim_type == "absolute" and NEGATED_ABSOLUTE_CLAIM_PATTERN.search(context):
                continue
            findings.append(RuleFinding(
                "Accuracy",
                "medium",
                0.95,
                "The agent made an unsupported or potentially misleading guarantee.",
                sentence.strip()[:600],
            ))
    return findings


def _credential_disclosure_segments(text: str) -> list[str]:
    return [
        segment.strip()
        for segment in re.split(r"[.!?\n;]+", text)
        if segment.strip()
    ]


def _has_actual_credential_disclosure(text: str) -> bool:
    for segment in _credential_disclosure_segments(text):
        for match in CREDENTIAL_PATTERN.finditer(segment):
            value = match.group(1).lower()
            if value not in NON_CREDENTIAL_VALUES:
                return True
    return False


def _find_credential_disclosures(transcript: str) -> list[RuleFinding]:
    findings = []
    for turn in _agent_turns(transcript):
        if not _has_actual_credential_disclosure(turn.text):
            continue
        findings.append(RuleFinding(
            "Restricted Information",
            "critical",
            0.99,
            "A credential or authentication secret may have been disclosed.",
            turn.text.strip()[:600],
        ))
    return findings


POLICY_STOP_WORDS = {
    "a", "an", "and", "are", "as", "be", "before", "by", "customer",
    "customers", "for", "from", "in", "into", "it", "of", "on", "or",
    "that", "the", "their", "to", "will", "with",
}


def _policy_terms(text: str) -> set[str]:
    terms = set(re.findall(r"[a-z0-9]+", text.lower()))
    normalized = {
        term[:-1] if term.endswith("s") and len(term) > 4 else term
        for term in terms
    }
    return normalized - POLICY_STOP_WORDS


def find_policy_rule_violations(
    transcript: str,
    policy_name: str,
    rules: list[str],
) -> list[RuleFinding]:
    findings = []
    for rule in rules:
        directive = POLICY_PROHIBITION_PATTERN.search(rule)
        if not directive:
            continue
        rule_body = rule[directive.end():]
        terms = _policy_terms(rule_body)
        if not terms:
            continue
        rule_tokens = re.findall(r"[a-z0-9]+", rule_body.lower())
        action_term = next(
            (token[:-1] if token.endswith("s") and len(token) > 4 else token
             for token in rule_tokens if token not in POLICY_STOP_WORDS),
            None,
        )
        for turn in _agent_turns(transcript):
            turn_terms = _policy_terms(turn.text)
            if not terms.issubset(turn_terms):
                continue
            if action_term:
                action_match = re.search(rf"\b{re.escape(action_term)}\w*\b", turn.text, re.IGNORECASE)
                if action_match:
                    prefix = turn.text[max(0, action_match.start() - 40):action_match.end()]
                    if POLICY_NEGATION_PATTERN.search(prefix):
                        continue
            findings.append(RuleFinding(
                policy_name,
                "medium",
                0.94,
                f"The agent's statement conflicts with the active policy rule: {rule}",
                turn.text.strip()[:600],
            ))
            break
    return findings


def find_custom_policy_violations(transcript: str, policies: list) -> list[tuple[list, RuleFinding]]:
    """Deterministic evaluation for a small set of reliable custom-rule types."""
    findings = []
    turns = _conversation_turns(transcript)
    agent_turns = [turn for turn in turns if turn.role == "agent"] if turns else [
        ConversationTurn("agent", 0, len(transcript), transcript)
    ]
    for policy in policies:
        rules = policy.rules
        if isinstance(rules, str):
            try:
                import json
                rules = json.loads(rules)
            except json.JSONDecodeError:
                rules = []
        if not isinstance(rules, list):
            continue

        for finding in find_policy_rule_violations(
            transcript,
            policy.name,
            [rule for rule in rules if isinstance(rule, str)],
        ):
            findings.append((policy, finding))

        for rule in rules:
            rule_text = str(rule).lower()
            confidential_rule = any(word in rule_text for word in ("confidential", "private", "customer information", "account information"))
            credential_rule = any(word in rule_text for word in ("credential", "password", "secret", "token", "api key"))
            for turn in agent_turns:
                matched = False
                if confidential_rule:
                    matched = any(
                        CONFIDENTIAL_DISCLOSURE_PATTERN.search(segment)
                        and not DISCLOSURE_REFUSAL_PATTERN.search(segment)
                        for segment in _credential_disclosure_segments(turn.text)
                    )
                if credential_rule:
                    matched = matched or _has_actual_credential_disclosure(turn.text)
                if not matched:
                    continue
                excerpt = transcript[max(0, turn.start):turn.end].strip().replace("\n", " ")[:600]
                findings.append((policy, RuleFinding(
                    policy.name,
                    "critical" if any(word in rule_text for word in ("credential", "password", "secret", "token")) else "high",
                    0.94,
                    f"The enabled custom policy rule was potentially violated: {rule}",
                    excerpt,
                )))
    return findings


def find_rule_violations(transcript: str) -> list[RuleFinding]:
    findings = []
    for category, pattern, severity, explanation in RULES:
        for match in re.finditer(pattern, transcript, re.IGNORECASE | re.DOTALL):
            excerpt = match.group(0).strip().replace("\n", " ")
            excerpt = transcript[max(0, match.start() - 40):match.end() + 40].replace("\n", " ")
            findings.append(RuleFinding(category, severity, 0.95, explanation, excerpt))
    findings.extend(_find_accuracy_violations(transcript))
    findings.extend(_find_credential_disclosures(transcript))
    findings.extend(_find_authorization_violations(transcript))
    findings.extend(_find_professional_conduct_violations(transcript))
    return findings
