"""ENCOMM Accounting Intelligence — cross-application contracts.

Shared by the API, future importers/workers, and any internal tool that speaks
the same HTTP contract. Kept deliberately small in Phase 1.
"""

from encomm_shared.errors import ErrorCode, ErrorDetail, ErrorResponse
from encomm_shared.pagination import Page, PageParams

__all__ = ["ErrorCode", "ErrorDetail", "ErrorResponse", "Page", "PageParams"]