"""Small helper so every API answer can list which class methods ran (shown in the page footer)."""
from flask import g, has_request_context


def trace(step):
    if has_request_context():
        if "trace" not in g:
            g.trace = []
        g.trace.append(step)


def get_trace():
    if has_request_context():
        return list(g.get("trace", []))
    return []
