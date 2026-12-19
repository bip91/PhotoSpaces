"""Core object model and file operations. Must never import Qt."""

from .collections import Collection, CollectionKind, CollectionStore
from .edits import EditStore, Recipe, Resize
from .elements import Element, Kind, kind_for
from .index import Index
from .library import Library, RefreshResult, TrashResult
from .search import (
    CollectionCriterion,
    DateCriterion,
    ExtensionCriterion,
    FolderCriterion,
    KindCriterion,
    NameCriterion,
    NotCriterion,
    RatingCriterion,
    Query,
    parse_term,
)
from .selection import Selection
from . import previews, traits
from .thumbnails import ThumbnailCache
from .trash import Trash, TrashEntry, TrashError
from .views import (
    AllSource,
    CheckedSource,
    CollectionSource,
    FolderSource,
    RecentSource,
    TrashSource,
    View,
    group_by_day,
)

__all__ = [
    "AllSource", "CheckedSource", "Collection", "CollectionKind", "CollectionSource",
    "CollectionStore", "CollectionCriterion", "DateCriterion", "EditStore", "Element", "ExtensionCriterion",
    "FolderCriterion", "FolderSource", "Index", "Kind", "KindCriterion", "Library",
    "NameCriterion", "NotCriterion", "Query", "RatingCriterion", "Recipe", "Resize",
    "RecentSource", "RefreshResult", "Selection", "ThumbnailCache", "Trash", "TrashEntry",
    "TrashError", "TrashResult", "TrashSource", "View", "group_by_day", "kind_for",
    "parse_term", "previews", "traits",
]
