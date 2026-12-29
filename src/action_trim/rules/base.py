"""Base interface for all action-trim lint rules."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import List

from action_trim.models import Finding, RuleMeta, WorkflowDoc


class Rule(ABC):
    """Base class for a self-contained single-file lint rule."""

    meta: RuleMeta

    @abstractmethod
    def check(self, doc: WorkflowDoc) -> List[Finding]:
        """Inspect a parsed WorkflowDoc and return zero or more findings."""
        raise NotImplementedError
