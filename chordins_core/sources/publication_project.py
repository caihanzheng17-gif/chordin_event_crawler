"""M8 curated public publication -> project Discovery adapter.

This is an intake adapter, not a platform crawler. An operator supplies a
public article URL and manually verified project fields. It emits P5 project
Discovery records and a P1 ProjectLead payload; it never creates Event data.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
import re
from typing import Dict, List, Mapping, Optional
from urllib.parse import urlsplit

from chordins_core.pipeline.normalize import normalize_city as _normalize_city
from chordins_core.sources import registry as _P5
from chordins_core.sources import wu_project_lead as _P1

SOURCE = "m8_publication"
CHANNEL_TYPES = frozenset({
    "official_account", "official_web", "promoter", "professional_media", "social",
})
_PUBLISHER_ID = re.compile(r"^[a-z0-9][a-z0-9._-]{1,63}$")
_PROJECT_REF = re.compile(r"^[a-z0-9][a-z0-9._:-]{1,95}$")
_ALLOWED_MATURITY = frozenset({_P1.STAGE_ANNOUNCED, _P1.STAGE_STOP_CONFIRMED})


def _iso_date(value: Optional[str], field_name: str) -> Optional[str]:
    if value in (None, ""):
        return None
    try:
        parsed = date.fromisoformat(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} must be YYYY-MM-DD") from exc
    if parsed.isoformat() != value:
        raise ValueError(f"{field_name} must be YYYY-MM-DD")
    return value


@dataclass(frozen=True)
class PublicationProject:
    """Manually curated, traceable publication announcing a national project.

    ``city_maturity`` must reflect what the cited publication actually says.
    Media and social posts can produce ANNOUNCED leads only. A first-party
    publisher may use STOP_CONFIRMED only after an operator verifies an explicit
    city stop in the public article. This remains project-level status, not Event
    verification.
    """

    publisher_id: str
    publisher_name: str
    channel_type: str
    publication_ref: str
    project_ref: str
    project_name: str
    source_url: str
    published_at: str
    city_maturity: Mapping[str, str] = field(default_factory=dict)
    window_start: Optional[str] = None
    window_end: Optional[str] = None

    def __post_init__(self) -> None:
        if not _PUBLISHER_ID.fullmatch(self.publisher_id or ""):
            raise ValueError("publisher_id must be a stable lowercase slug")
        if not self.publisher_name.strip():
            raise ValueError("publisher_name is required")
        if self.channel_type not in CHANNEL_TYPES:
            raise ValueError(f"unsupported channel_type: {self.channel_type!r}")
        if not self.publication_ref.strip():
            raise ValueError("publication_ref is required")
        if not _PROJECT_REF.fullmatch(self.project_ref or ""):
            raise ValueError("project_ref must be a stable lowercase project key")
        if not self.project_name.strip():
            raise ValueError("project_name is required")

        parsed_url = urlsplit(self.source_url or "")
        if (parsed_url.scheme not in {"https", "http"} or not parsed_url.hostname
                or parsed_url.username or parsed_url.password):
            raise ValueError("source_url must be a public HTTP(S) URL without credentials")
        try:
            datetime.fromisoformat(self.published_at.replace("Z", "+00:00"))
        except (AttributeError, TypeError, ValueError) as exc:
            raise ValueError("published_at must be an ISO date or datetime") from exc

        start = _iso_date(self.window_start, "window_start")
        end = _iso_date(self.window_end, "window_end")
        if end and not start:
            raise ValueError("window_end requires window_start")
        if start and end and end < start:
            raise ValueError("window_end cannot precede window_start")

        statuses = {}
        for city, maturity in dict(self.city_maturity or {}).items():
            if not isinstance(city, str) or not city.strip():
                raise ValueError("city_maturity keys must be non-empty canonical city names")
            if maturity not in _ALLOWED_MATURITY:
                raise ValueError(f"unsupported city maturity: {maturity!r}")
            if (self.channel_type in {"professional_media", "social"}
                    and maturity == _P1.STAGE_STOP_CONFIRMED):
                raise ValueError("media/social publications cannot confirm a city stop")
            canonical = _normalize_city(city)
            if not isinstance(canonical, str) or not canonical.strip():
                raise ValueError("city_maturity keys must normalize to a city")
            if canonical in statuses:
                raise ValueError(f"duplicate city after normalization: {canonical!r}")
            statuses[canonical] = maturity
        object.__setattr__(self, "city_maturity", statuses)

    @classmethod
    def from_mapping(cls, value: Mapping[str, object]) -> "PublicationProject":
        if not isinstance(value, Mapping):
            raise ValueError("publication entry must be an object")
        try:
            return cls(
                publisher_id=str(value["publisher_id"]),
                publisher_name=str(value["publisher_name"]),
                channel_type=str(value["channel_type"]),
                publication_ref=str(value["publication_ref"]),
                project_ref=str(value["project_ref"]),
                project_name=str(value["project_name"]),
                source_url=str(value["source_url"]),
                published_at=str(value["published_at"]),
                city_maturity=dict(value.get("city_maturity", {}) or {}),
                window_start=value.get("window_start") or None,
                window_end=value.get("window_end") or None,
            )
        except KeyError as exc:
            raise ValueError(f"missing publication field: {exc.args[0]}") from exc

    @property
    def discovery_identity(self) -> str:
        # Publisher and publication identity stay separate from project identity.
        return f"{self.publisher_id}:{self.publication_ref}"

    @property
    def date_range(self) -> str:
        if not self.window_start:
            return ""
        if self.window_end and self.window_end != self.window_start:
            return f"{self.window_start}~{self.window_end}"
        return self.window_start

    def to_project_lead(self) -> _P1.ProjectLead:
        """Build the existing P1 project payload; no Event or recommendation."""
        return _P1.ProjectLead(
            key=f"m8:{self.project_ref}",
            group=self.project_name,
            window_start=self.window_start,
            window_end=self.window_end,
            source_url=self.source_url,
            city_maturity=dict(self.city_maturity),
        )

    def to_discovery_records(self) -> List[_P5.DiscoveryRecord]:
        """Emit one project Discovery per explicit city; blank city is project-only."""
        cities = tuple(self.city_maturity) or ("",)
        return [
            _P5.DiscoveryRecord(
                source=SOURCE,
                kind=_P5.KIND_PROJECT,
                city=city,
                date_range=self.date_range,
                source_url=self.source_url,
                discovery_identity=self.discovery_identity,
                version=self.published_at,
            )
            for city in cities
        ]
