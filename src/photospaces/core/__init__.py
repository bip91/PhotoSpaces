"""Core object model and file operations. Must never import Qt."""

from .elements import Element, Kind, kind_for
from .library import Library, TrashResult
from .search import (
    DateCriterion,
    FolderCriterion,
    KindCriterion,
    NameCriterion,
    Query,
    parse_term,
)
from .selection import Selection
from .thumbnails import ThumbnailCache
from .trash import Trash, TrashEntry, TrashError
from .views import (
    AllSource,
    CheckedSource,
    FolderSource,
    RecentSource,
    TrashSource,
    View,
    group_by_day,
)

__all__ = [
    "AllSource", "CheckedSource", "DateCriterion", "Element", "FolderCriterion",
    "FolderSource", "Kind", "KindCriterion", "Library", "NameCriterion", "Query",
    "RecentSource", "Selection", "ThumbnailCache", "Trash", "TrashEntry",
    "TrashError", "TrashResult", "TrashSource", "View", "group_by_day", "kind_for",
    "parse_term",
]
