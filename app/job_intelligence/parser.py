"""Deterministic extraction of explicit job-page markup; no AI inference."""

from __future__ import annotations

from datetime import UTC, datetime
from html.parser import HTMLParser
import re

from app.job_intelligence.models import ExtractionIssue, JobRecord


class _Node:
    def __init__(self, tag: str, attributes: dict[str, str], parent: _Node | None) -> None:
        self.tag = tag
        self.attributes = attributes
        self.parent = parent
        self.children: list[_Node] = []
        self.parts: list[str] = []

    def text(self) -> str:
        return _normalize(" ".join([*self.parts, *(child.text() for child in self.children)]))


class _MarkupTree(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = _Node("document", {}, None)
        self.current = self.root
        self.saw_element = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.saw_element = True
        node = _Node(tag.lower(), {key.lower(): value or "" for key, value in attrs}, self.current)
        self.current.children.append(node)
        if tag.lower() not in {"meta", "link", "img", "br", "input", "hr"}:
            self.current = node

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        if tag.lower() not in {"meta", "link", "img", "br", "input", "hr"}:
            self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        cursor = self.current
        while cursor.parent is not None:
            if cursor.tag == tag.lower():
                self.current = cursor.parent
                return
            cursor = cursor.parent

    def handle_data(self, data: str) -> None:
        self.current.parts.append(data)


def _normalize(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def _unique(values: list[str]) -> list[str]:
    result: list[str] = []
    for value in values:
        normalized = _normalize(value)
        if normalized and normalized not in result:
            result.append(normalized)
    return result


def _walk(node: _Node) -> list[_Node]:
    nodes = [node]
    for child in node.children:
        nodes.extend(_walk(child))
    return nodes


def _attribute_contains(node: _Node, term: str) -> bool:
    return term in f"{node.attributes.get('class', '')} {node.attributes.get('id', '')}".lower()


def _list_text(node: _Node) -> list[str]:
    values = [child.text() for child in _walk(node) if child.tag == "li"]
    return _unique(values) or _unique([line for line in node.text().split("\n") if line])


class JobParser:
    """Extract only visible, explicit facts from supplied HTML."""

    _section_headers = {
        "experience_requirements": ("experience", "qualifications", "requirements"),
        "required_skills": ("skills", "technical qualifications"),
        "responsibilities": ("responsibilities", "what you will do", "what you'll do", "duties"),
    }

    def extract(self, source_url: str, html: str) -> JobRecord:
        tree = _MarkupTree()
        try:
            tree.feed(html)
            tree.close()
        except Exception:
            return self._failed(source_url, "malformed_content")
        if not tree.saw_element or not tree.root.text():
            return self._failed(source_url, "malformed_content")

        nodes = _walk(tree.root)
        title_values = [node.text() for node in nodes if node.tag == "h1"]
        company_values = self._named_values(nodes, "company")
        location_values = self._named_values(nodes, "location")
        employment_type_values = self._named_values(nodes, "employment-type") + self._labelled_values(nodes, "employment type")
        title = self._scalar(title_values)
        company = self._scalar(company_values)
        location = self._scalar(location_values)
        employment_type = self._scalar(employment_type_values)
        sections = {field: self._section_values(nodes, headers) for field, headers in self._section_headers.items()}
        experience = [item for item in sections["experience_requirements"] if re.search(r"\b(?:\d+\+?\s+years?|experience)\b", item, re.I)]
        requirements = _unique([*experience, *sections["required_skills"]])
        description = self._description(nodes)

        scalar_values = {
            "company": (company, company_values),
            "title": (title, title_values),
            "location": (location, location_values),
            "employment_type": (employment_type, employment_type_values),
        }
        issues = [
            ExtractionIssue(field=field, reason="ambiguous" if len(_unique(candidates)) > 1 else "not_found")
            for field, (value, candidates) in scalar_values.items()
            if value is None
        ]
        for field, values in (("experience_requirements", experience), ("required_skills", sections["required_skills"]), ("responsibilities", sections["responsibilities"])):
            if not values:
                issues.append(ExtractionIssue(field=field, reason="not_found"))
        status = "complete" if not issues else "partial"
        return JobRecord(source_url=source_url, ats=self._ats(source_url), company=company, title=title, location=location,
                         description_text=description, requirements=requirements, experience_requirements=experience,
                         required_skills=sections["required_skills"], responsibilities=sections["responsibilities"],
                         employment_type=employment_type, extracted_at=datetime.now(UTC), extraction_status=status,
                         extraction_issues=issues)

    def _failed(self, source_url: str, reason: str) -> JobRecord:
        fields = ("company", "title", "location", "experience_requirements", "required_skills", "responsibilities", "employment_type")
        return JobRecord(source_url=source_url, ats=self._ats(source_url), extracted_at=datetime.now(UTC), extraction_status="failed",
                         extraction_issues=[ExtractionIssue(field=field, reason=reason) for field in fields])

    @staticmethod
    def _ats(source_url: str) -> str | None:
        return "greenhouse" if "greenhouse.io" in source_url.lower() else None

    @staticmethod
    def _scalar(values: list[str]) -> str | None:
        values = _unique(values)
        return values[0] if len(values) == 1 else None

    @staticmethod
    def _named_values(nodes: list[_Node], term: str) -> list[str]:
        return [node.text() for node in nodes if _attribute_contains(node, term)]

    @staticmethod
    def _labelled_values(nodes: list[_Node], label: str) -> list[str]:
        pattern = re.compile(rf"^{re.escape(label)}\s*:\s*(.+)$", re.I)
        return [match.group(1) for node in nodes if (match := pattern.match(node.text()))]

    def _section_values(self, nodes: list[_Node], headers: tuple[str, ...]) -> list[str]:
        values: list[str] = []
        for heading in nodes:
            if heading.tag not in {"h2", "h3", "h4"} or heading.text().lower() not in headers:
                continue
            parent = heading.parent
            if parent is None:
                continue
            start = parent.children.index(heading) + 1
            for sibling in parent.children[start:]:
                if sibling.tag in {"h2", "h3", "h4"}:
                    break
                values.extend(_list_text(sibling))
        return _unique(values)

    @staticmethod
    def _description(nodes: list[_Node]) -> str | None:
        main = next((node.text() for node in nodes if node.tag == "main"), None)
        return main or next((node.text() for node in nodes if _attribute_contains(node, "description")), None)
