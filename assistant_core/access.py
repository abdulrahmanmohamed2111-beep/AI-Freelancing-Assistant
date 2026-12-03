"""Request-scoped ownership checks. No identity comes from a workspace selector."""
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
import re


class AccessDenied(ValueError):
    pass


@dataclass(frozen=True)
class Principal:
    account_id: str
    username: str
    workspace_id: str


_principal = ContextVar('freelance_principal', default=None)


@contextmanager
def account_scope(principal):
    token = _principal.set(principal)
    try:
        yield
    finally:
        _principal.reset(token)


def active_workspace():
    principal = _principal.get()
    if principal is None:
        raise AccessDenied('Sign in to access your workspace.')
    return principal.workspace_id


def validate_workspace_id(workspace):
    if not isinstance(workspace,str) or (workspace not in {'personal','demo'} and
            not re.fullmatch(r'user:[0-9a-f]{32}',workspace)):
        raise ValueError('Unknown profile workspace.')


def require_workspace(workspace):
    validate_workspace_id(workspace)
    principal = _principal.get()
    if principal is not None:
        if workspace != principal.workspace_id:
            raise AccessDenied('This workspace is not available to your account.')
    elif workspace not in {'personal','demo'}:
        # Legacy names are retained for trusted offline migration/evaluation CLI
        # tools. The web app always authenticates and binds an account scope.
        raise AccessDenied('Sign in to access your workspace.')
