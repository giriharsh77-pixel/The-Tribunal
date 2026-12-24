"""Dual-version model assignment and role-based model routing.

Two execution versions share one repository and one application:

* ``single_llm`` (Version 1) — one explicitly selected model plays all seven
  participants (four advocates and three judges).
* ``multi_llm`` (Version 2) — seven explicitly selected models play the seven
  participants, one distinct model each.

Both versions use identical case assets, profiles, role prompts, evidence rules,
context-isolation policy, structural validation, semantic review, targeted repair,
output formats and research methodology. Only the participant model assignment
differs; nothing in this module may change model-visible prompt text.

Rules enforced here:

* Model identifiers must be explicit and syntactically valid. Automatic routing
  selectors (for example ``openrouter/free``) cannot guarantee which model answers
  and are rejected.
* The auxiliary reviewer model is configured separately and is never counted as a
  participant model.
* Participant clients are built up front. A participant that cannot be configured
  raises; it is never silently replaced by another participant's model.
* Requested and responding model identity is recorded per call, and an unexpected
  responding model is detected (and can stop the call).

Standard library only.
"""
from __future__ import annotations

import os
import re
import threading
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Tuple

from .llm import (
    LLMConfig,
    LLMError,
    OpenAICompatClient,
    PROVIDER_REGISTRY,
    _ACTIVE_OBSERVER,
    _ACTIVE_ROUTE,
    _infer_mock_route,
    make_client,
    normalize_provider,
    resolve_provider_name,
)
from .profiles import ADVOCATES, JUDGES
from .provenance import execution_mode as client_execution_mode

PARTICIPANTS: Tuple[str, ...] = (
    "jon", "tyrion", "daenerys", "grey_worm", "kant", "mill", "arendt",
)
ADVOCATE_PARTICIPANTS: Tuple[str, ...] = tuple(k for k in PARTICIPANTS if k in ADVOCATES)
JUDGE_PARTICIPANTS: Tuple[str, ...] = tuple(k for k in PARTICIPANTS if k in JUDGES)
EXECUTION_VERSIONS: Tuple[str, ...] = ("single_llm", "multi_llm")
REVIEWER_SLOT = "reviewer"

_VERSION_ALIASES = {
    "single": "single_llm", "single_llm": "single_llm", "one": "single_llm",
    "v1": "single_llm", "same": "single_llm",
    "multi": "multi_llm", "multi_llm": "multi_llm", "seven": "multi_llm",
    "v2": "multi_llm", "distinct": "multi_llm",
}

MODEL_ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,159}")
MODEL_ID_MAX = 160

# Selectors that name a routing policy rather than one identifiable model.
_AUTO_EXACT = frozenset({
    "auto", "default", "latest", "best", "any", "random", "router", "route",
    "free", "all", "none", "unknown", "tbd", "*",
})
_AUTO_SEGMENT_RE = re.compile(r"(?:^|[/_.:-])auto(?:$|[/_.:-])")


class RoutingError(LLMError):
    """Configuration/routing error. Sanitized, non-retryable, safe to persist."""

    def __init__(self, message: str, *, category: str = "configuration_error"):
        super().__init__(message, category=category, retryable=False)


def normalize_execution_version(version) -> str:
    raw = str(version if version is not None else "").strip().lower()
    raw = re.sub(r"[\s-]+", "_", raw)
    resolved = _VERSION_ALIASES.get(raw)
    if resolved is None:
        raise RoutingError(
            f"Unknown execution version {version!r}; expected one of "
            + ", ".join(EXECUTION_VERSIONS) + "."
        )
    return resolved


def is_auto_routing_model(value) -> bool:
    """True when an identifier selects a routing policy instead of one model."""
    if not isinstance(value, str):
        return False
    low = value.strip().lower()
    if not low:
        return False
    if low in ("openrouter/free", "openrouter/auto", "openrouter/community"):
        return True
    if low.split("/")[-1] in _AUTO_EXACT:
        return True
    return bool(_AUTO_SEGMENT_RE.search(low))


def validate_model_id(value, *, field_name: str = "model") -> str:
    if not isinstance(value, str) or not value:
        raise RoutingError(
            f"{field_name} must be a non-empty string model identifier."
        )
    if value != value.strip() or len(value) > MODEL_ID_MAX:
        raise RoutingError(
            f"{field_name} {value!r} is malformed; use a trimmed identifier of at "
            f"most {MODEL_ID_MAX} characters."
        )
    if is_auto_routing_model(value):
        raise RoutingError(
            f"{field_name} {value!r} is an automatic routing selector that cannot "
            "guarantee model identity; select one explicit model identifier."
        )
    if not MODEL_ID_RE.fullmatch(value) or not value[-1].isalnum():
        raise RoutingError(
            f"{field_name} {value!r} is malformed; expected letters, digits and "
            "._:/- only, starting and ending with a letter or digit."
        )
    return value


def validate_provider_name(value, *, field_name: str = "provider") -> str:
    if not isinstance(value, str) or not value.strip():
        raise RoutingError(f"{field_name} must be a non-empty provider name.")
    resolved = normalize_provider(value)
    if resolved != "mock" and resolved not in PROVIDER_REGISTRY:
        raise RoutingError(
            f"{field_name} {value!r} is unknown; supported providers: "
            + ", ".join(list(PROVIDER_REGISTRY) + ["mock"]) + "."
        )
    return resolved


def _provider_family(resolved: str) -> str:
    return "mock" if resolved == "mock" else "live"


def participant_for_route(route) -> Optional[str]:
    """Map an out-of-band call route to a participant key; reviewer lanes map to None."""
    if not isinstance(route, (tuple, list)) or len(route) != 2:
        return None
    kind, key = route[0], route[1]
    if kind == "advocate" and key in ADVOCATES:
        return key
    if kind == "judge" and key in JUDGES:
        return key
    return None


@dataclass
class ModelAssignment:
    """Explicit participant model assignment shared by both execution versions."""

    version: str
    models: Dict[str, str] = field(default_factory=dict)
    providers: Dict[str, str] = field(default_factory=dict)

    # -- construction --------------------------------------------------------
    @classmethod
    def build(cls, version, *, model=None, models=None, providers=None,
              default_provider=None) -> "ModelAssignment":
        resolved_version = normalize_execution_version(version)

        explicit_providers: Dict[str, str] = {}
        if providers is not None:
            if not isinstance(providers, dict):
                raise RoutingError("providers must be a mapping of participant to provider.")
            unknown_providers = sorted(set(providers) - set(PARTICIPANTS))
            if unknown_providers:
                raise RoutingError(
                    "unknown participant provider assignment(s): "
                    + ", ".join(unknown_providers) + "."
                )
            for participant, provider in providers.items():
                explicit_providers[participant] = validate_provider_name(
                    provider, field_name=f"provider for {participant}"
                )
        if default_provider not in (None, ""):
            validate_provider_name(default_provider, field_name="default provider")

        families = {
            _provider_family(p) for p in
            [*explicit_providers.values(),
             *([normalize_provider(default_provider)]
               if default_provider not in (None, "") else [])]
        }
        if len(families) > 1:
            raise RoutingError(
                "provider families must not mix mock and live providers in one "
                "execution version; select a single provider family."
            )

        if resolved_version == "single_llm":
            models = _single_models(model, models)
        else:
            models = _multi_models(model, models)

        return cls(version=resolved_version, models=models,
                   providers=explicit_providers)

    def model_for(self, participant: str) -> str:
        if participant not in self.models:
            raise RoutingError(f"unknown participant {participant!r}.")
        return self.models[participant]

    def provider_for(self, participant: str, default: Optional[str] = None
                     ) -> Optional[str]:
        return self.providers.get(participant) or default

    @property
    def distinct_models(self) -> Tuple[str, ...]:
        return tuple(dict.fromkeys(self.models.values()))

    def to_record(self) -> dict:
        return {
            "execution_version": self.version,
            "participants": list(PARTICIPANTS),
            "participant_models": dict(self.models),
            "participant_providers": dict(self.providers),
            "distinct_participant_models": len(set(self.models.values())),
        }


def _single_models(model, models) -> Dict[str, str]:
    if models is None:
        if model is None:
            raise RoutingError(
                "single_llm requires exactly one explicit model identifier for all "
                "seven participants."
            )
        chosen = validate_model_id(model, field_name="model")
        return {p: chosen for p in PARTICIPANTS}

    if not isinstance(models, dict):
        raise RoutingError("models must be a mapping of participant to model id.")
    unknown = sorted(set(models) - set(PARTICIPANTS))
    if unknown:
        raise RoutingError("unknown participant assignment(s): " + ", ".join(unknown) + ".")
    missing = sorted(set(PARTICIPANTS) - set(models))
    if missing:
        raise RoutingError(
            "single_llm requires all seven participants; missing assignment(s): "
            + ", ".join(missing) + "."
        )
    values = [validate_model_id(models[p], field_name=f"model for {p}")
              for p in PARTICIPANTS]
    if len(set(values)) != 1:
        raise RoutingError(
            "single_llm requires exactly one distinct participant model; got "
            f"{len(set(values))}."
        )
    if model is not None and validate_model_id(model, field_name="model") != values[0]:
        raise RoutingError(
            "single_llm received two different models; pass one model identifier."
        )
    return {p: values[0] for p in PARTICIPANTS}


def _multi_models(model, models) -> Dict[str, str]:
    if model is not None:
        raise RoutingError(
            "multi_llm takes seven explicit participant models; a single --model "
            "identifier cannot be combined with them."
        )
    if not isinstance(models, dict) or not models:
        raise RoutingError(
            "multi_llm requires seven explicit participant model assignments; "
            "missing participant assignment(s): "
            + ", ".join(PARTICIPANTS) + "."
        )
    unknown = sorted(set(models) - set(PARTICIPANTS))
    if unknown:
        raise RoutingError("unknown participant assignment(s): " + ", ".join(unknown) + ".")
    missing = sorted(set(PARTICIPANTS) - set(models))
    if missing:
        raise RoutingError(
            "multi_llm is missing participant assignment(s): " + ", ".join(missing) + "."
        )
    validated: Dict[str, str] = {}
    for participant in PARTICIPANTS:
        validated[participant] = validate_model_id(
            models[participant], field_name=f"model for {participant}"
        )
    counts: Dict[str, List[str]] = {}
    for participant, value in validated.items():
        counts.setdefault(value, []).append(participant)
    duplicates = sorted(v for v, keys in counts.items() if len(keys) > 1)
    if duplicates:
        raise RoutingError(
            "multi_llm rejects duplicate participant model assignment(s): "
            + ", ".join(duplicates) + "; each of the seven participants needs its "
            "own distinct model."
        )
    if len(validated) != 7 or len(set(validated.values())) != 7:
        raise RoutingError(
            "multi_llm requires exactly seven distinct participant models."
        )
    return validated


def build_assignment(version, *, model=None, models=None, providers=None,
                     default_provider=None) -> ModelAssignment:
    """Validate and build the shared model-assignment contract."""
    return ModelAssignment.build(
        version, model=model, models=models, providers=providers,
        default_provider=default_provider,
    )


class _LocalObserver:
    """Minimal observer used when no audit observer is attached to the call."""

    __slots__ = ("request_payload", "request_sha256", "usage", "responding_model",
                 "expected_model", "participant", "model_identity")

    def __init__(self):
        self.request_payload = None
        self.request_sha256 = None
        self.usage = None
        self.responding_model = None
        self.expected_model = None
        self.participant = None
        self.model_identity = None

    def on_request(self, payload) -> None:  # never persisted outside this call
        return None

    def on_response(self, content, usage) -> None:
        self.usage = usage


def requested_model(client, route=None) -> str:
    """Model identifier a call will request, independent of routing metadata."""
    if route is not None and hasattr(client, "requested_model_for"):
        try:
            return client.requested_model_for(route)
        except LLMError:
            pass
    return str(getattr(client, "model", "?"))


class RoutedClient:
    """One client that serves every participant through its assigned model.

    Role selection is out-of-band: the active route supplied by ``invoke_client``
    picks the participant. Model-routing metadata never appears in model-visible
    prompt text.
    """

    def __init__(self, assignment: ModelAssignment, clients: Dict[str, object],
                 *, reviewer_client=None, reviewer_model: Optional[str] = None,
                 identity_source: str = "provider_reported",
                 enforce_model_identity: bool = True):
        if not isinstance(assignment, ModelAssignment):
            raise RoutingError("RoutedClient requires a ModelAssignment.")
        missing = [p for p in PARTICIPANTS if p not in clients]
        if missing:
            raise RoutingError(
                "missing participant client(s): " + ", ".join(missing) + "."
            )
        self.assignment = assignment
        self.model_assignment = assignment
        self._clients = dict(clients)
        self.reviewer_client = reviewer_client
        self.reviewer_model = reviewer_model
        self.identity_source = identity_source
        self.enforce_model_identity = bool(enforce_model_identity)
        self._lock = threading.Lock()
        self._checked = 0
        self._violations: List[dict] = []

        sample = list(self._clients.values())
        if reviewer_client is not None:
            sample.append(reviewer_client)
        modes = {client_execution_mode(c) for c in sample}
        if len(modes) > 1:
            raise RoutingError(
                "provider families must not mix mock and live clients in one "
                "execution version; select a single provider family."
            )
        self.execution_mode = modes.pop()
        providers = {getattr(c, "provider", None) for c in sample}
        providers.discard(None)
        self.provider = providers.pop() if len(providers) == 1 else "routed"

        first = next(iter(self._clients.values()))
        self.cfg = getattr(first, "cfg", None)
        self.temperature = getattr(first, "temperature", None)
        self.max_tokens = getattr(first, "max_tokens", None)
        self.reasoning_effort = getattr(first, "reasoning_effort", None)
        self.simulated_review = self.execution_mode == "mock"
        demo_metadata = next(
            (getattr(c, "demo_metadata", None) for c in sample
             if isinstance(getattr(c, "demo_metadata", None), dict)),
            None,
        )
        if demo_metadata:
            self.demo_metadata = demo_metadata

    # -- identity ------------------------------------------------------------
    @property
    def model(self) -> str:
        if self.assignment.version == "single_llm":
            return self.assignment.models[PARTICIPANTS[0]]
        return "multi_llm"

    def requested_model_for(self, route) -> str:
        participant = participant_for_route(route)
        if participant is not None:
            return self.assignment.model_for(participant)
        if isinstance(route, (tuple, list)) and len(route) == 2 and route[0] == "grader":
            if self.reviewer_model is None:
                raise RoutingError("No reviewer model is configured.")
            return self.reviewer_model
        return self.model

    def identity_report(self) -> dict:
        with self._lock:
            violations = [dict(v) for v in self._violations]
            checked = self._checked
        return {
            "execution_version": self.assignment.version,
            "identity_source": self.identity_source,
            "enforce_model_identity": self.enforce_model_identity,
            "checked": checked,
            "mismatches": len(violations),
            "violations": violations,
        }

    def _record_identity(self, observer, requested: str, participant: Optional[str]
                         ) -> str:
        actual = getattr(observer, "responding_model", None)
        if self.identity_source == "local_label":
            status = "not_applicable"
        elif not isinstance(actual, str) or not actual:
            status = "unreported"
        elif actual.strip().lower() == requested.strip().lower():
            status = "match"
        else:
            status = "mismatch"
        observer.model_identity = {
            "participant": participant or REVIEWER_SLOT,
            "requested_model": requested,
            "responding_model": actual,
            "status": status,
        }
        with self._lock:
            self._checked += 1
            if status == "mismatch":
                self._violations.append(dict(observer.model_identity))
        return status

    # -- dispatch ------------------------------------------------------------
    def complete(self, system: str, user: str, temperature: Optional[float] = None) -> str:
        route = _ACTIVE_ROUTE.get()
        if route is None:
            route = _infer_mock_route(system, user)
        participant = participant_for_route(route)
        if participant is not None:
            client = self._clients[participant]
        elif isinstance(route, (tuple, list)) and len(route) == 2 and route[0] == "grader":
            if self.reviewer_client is None:
                raise RoutingError("No reviewer client is configured for review calls.")
            client = self.reviewer_client
        else:
            raise RoutingError(
                "No participant route was supplied for this call; role-based model "
                "routing cannot select a model."
            )
        requested = self.requested_model_for(route)

        observer = _ACTIVE_OBSERVER.get()
        token = None
        if observer is None:
            observer = _LocalObserver()
            token = _ACTIVE_OBSERVER.set(observer)
        observer.expected_model = requested
        observer.participant = participant or REVIEWER_SLOT
        try:
            content = client.complete(system, user, temperature)
        finally:
            if token is not None:
                _ACTIVE_OBSERVER.reset(token)

        status = self._record_identity(observer, requested, participant)
        if status == "mismatch" and self.enforce_model_identity:
            raise LLMError(
                "Responding model does not match the model assigned to this "
                "participant; refusing output from an unassigned model.",
                category="model_identity_mismatch", retryable=False,
            )
        return content


def _identity_strict_default() -> bool:
    raw = os.environ.get("TRIBUNAL_MODEL_IDENTITY_STRICT", "true").strip().lower()
    return raw not in ("false", "0", "no", "off")


def build_routed_client(assignment: ModelAssignment, *, reviewer_model=None,
                        reviewer_provider=None, default_provider=None,
                        client_factory=None, identity_source=None,
                        enforce_model_identity=None, secrets=None, base_url=None,
                        api_key=None, temperature=None, max_tokens=None,
                        reasoning_effort=None, timeout=None) -> RoutedClient:
    """Build one client per participant (plus the separate reviewer client).

    Every participant client is built eagerly: a participant that cannot be
    configured raises ``RoutingError`` instead of silently falling back to
    another participant's model.
    """
    if not isinstance(assignment, ModelAssignment):
        raise RoutingError("build_routed_client requires a ModelAssignment.")

    options = {
        "default_provider": default_provider,
        "secrets": secrets,
        "base_url": base_url,
        "api_key": api_key,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "reasoning_effort": reasoning_effort,
        "timeout": timeout,
    }
    factory = client_factory or _default_client_factory

    def build(participant: str, model: str, provider: Optional[str]):
        try:
            return factory(participant, model, provider, options)
        except RoutingError:
            raise
        except LLMError as exc:
            raise RoutingError(
                f"Participant {participant!r} could not be configured "
                f"({exc.category}); no fallback model was substituted."
            ) from None
        except Exception as exc:  # pragma: no cover - defensive sanitization
            raise RoutingError(
                f"Participant {participant!r} could not be configured "
                f"({type(exc).__name__}); no fallback model was substituted."
            ) from None

    clients: Dict[str, object] = {}
    for participant in PARTICIPANTS:
        clients[participant] = build(
            participant,
            assignment.model_for(participant),
            assignment.provider_for(participant, default_provider),
        )

    if reviewer_model is None:
        if assignment.version != "single_llm":
            raise RoutingError(
                "multi_llm requires an explicit reviewer model; the auxiliary "
                "reviewer model is configured separately from the seven "
                "participant models."
            )
        reviewer_model = assignment.models[PARTICIPANTS[0]]
    else:
        reviewer_model = validate_model_id(reviewer_model, field_name="reviewer model")
    reviewer_client = build(
        REVIEWER_SLOT, reviewer_model,
        reviewer_provider or assignment.provider_for(PARTICIPANTS[0], default_provider),
    )

    families = {client_execution_mode(c) for c in [*clients.values(), reviewer_client]}
    if len(families) > 1:
        raise RoutingError(
            "provider families must not mix mock and live clients in one "
            "execution version; select a single provider family."
        )
    family = families.pop()
    resolved_source = identity_source or (
        "local_label" if family == "mock" else "provider_reported"
    )
    if resolved_source not in ("local_label", "provider_reported"):
        raise RoutingError("identity_source must be local_label or provider_reported.")
    enforce = enforce_model_identity
    if enforce is None:
        enforce = _identity_strict_default() if resolved_source == "provider_reported" else False

    return RoutedClient(
        assignment, clients, reviewer_client=reviewer_client,
        reviewer_model=reviewer_model, identity_source=resolved_source,
        enforce_model_identity=enforce,
    )


def _default_client_factory(participant: str, model: str, provider: Optional[str],
                            options: dict):
    resolved = resolve_provider_name(provider or options.get("default_provider"),
                                     secrets=options.get("secrets"))
    if resolved == "mock":
        return make_client("mock")
    return OpenAICompatClient(LLMConfig.from_env(
        provider=resolved,
        secrets=options.get("secrets"),
        model=model,
        base_url=options.get("base_url"),
        api_key=options.get("api_key"),
        temperature=options.get("temperature"),
        max_tokens=options.get("max_tokens"),
        reasoning_effort=options.get("reasoning_effort"),
        timeout=options.get("timeout"),
    ))


def assignment_from_clients(*clients) -> Optional[ModelAssignment]:
    """First model assignment found among the given clients, if any."""
    for client in clients:
        assignment = getattr(client, "model_assignment", None)
        if isinstance(assignment, ModelAssignment):
            return assignment
    return None


def participant_models_for(assignment: ModelAssignment,
                           participants: Iterable[str]) -> Dict[str, str]:
    return {p: assignment.models[p] for p in participants}


__all__ = [
    "ADVOCATE_PARTICIPANTS",
    "EXECUTION_VERSIONS",
    "JUDGE_PARTICIPANTS",
    "MODEL_ID_MAX",
    "ModelAssignment",
    "PARTICIPANTS",
    "REVIEWER_SLOT",
    "RoutedClient",
    "RoutingError",
    "assignment_from_clients",
    "build_assignment",
    "build_routed_client",
    "is_auto_routing_model",
    "normalize_execution_version",
    "participant_for_route",
    "participant_models_for",
    "requested_model",
    "validate_model_id",
    "validate_provider_name",
]
