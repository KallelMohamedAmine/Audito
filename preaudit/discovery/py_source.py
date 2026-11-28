"""Python source (stdlib `ast`) -> ROUTE / SQL_CONCAT / DANGEROUS_CALL / WEAK_HASH / DEBUG_FLAG / LOGGING.

We only PARSE the code (`ast.parse`); it is never imported or executed. `node.lineno`
gives exact line numbers for free. A `SyntaxError` adds a warning and skips the file.

| Pattern                                                              | Fact          |
|----------------------------------------------------------------------|---------------|
| `@app.route("/x")`, `@bp.get(...)`, FastAPI `@router.post(...)`        | ROUTE {method, path, has_auth} |
| `*.execute(f"...{x}")`, `"..." + x`, `"..." % x`, `"...".format(x)`  | SQL_CONCAT    |
| `eval`, `exec`, `pickle.loads`, `yaml.load` without SafeLoader, ...  | DANGEROUS_CALL|
| `hashlib.md5/sha1` in a function or line that mentions a password    | WEAK_HASH     |
| `app.run(debug=True)`, `app.debug = True`, `DEBUG = True` (settings) | DEBUG_FLAG    |
| `logging.basicConfig`, `dictConfig`, `fileConfig`, structlog/loguru  | LOGGING {configured: True} |

Owner: Swizzy (TASKS.md §4 step 7).
"""
from __future__ import annotations

import ast
import re

from preaudit.discovery.common import fact
from preaudit.models import Fact, FactKind

ROUTE_ATTRS = {"route", "get", "post", "put", "delete", "patch", "api_route", "websocket"}
AUTH_NAME = re.compile(
    r"login_required|jwt_required|token_required|auth|permission|roles?_required|admin_required"
    r"|current_user|verify_token|authenticated|requires_login|protected", re.I)
SQL_CALLS = {"execute", "executemany", "executescript", "raw", "exec_driver_sql"}
PASSWORD_WORDS = re.compile(r"passw(or)?d|pwd|passwd", re.I)
LOGGING_CALLS = {"basicConfig", "dictConfig", "fileConfig"}


def _name(node: ast.AST) -> str:
    """Dotted name of a Name/Attribute/Call chain: `logging.config.dictConfig` -> 'logging.config.dictConfig'."""
    if isinstance(node, ast.Call):
        return _name(node.func)
    if isinstance(node, ast.Attribute):
        base = _name(node.value)
        return f"{base}.{node.attr}" if base else node.attr
    if isinstance(node, ast.Name):
        return node.id
    return ""


def _const_str(node: ast.AST | None) -> str | None:
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def _unsafe_sql_expr(node: ast.AST | None) -> str | None:
    """Return the form ('fstring' | 'concat' | 'percent' | 'format') if `node` builds SQL from variables."""
    if isinstance(node, ast.JoinedStr):
        return "fstring" if any(isinstance(v, ast.FormattedValue) for v in node.values) else None
    if isinstance(node, ast.BinOp):
        if isinstance(node.op, ast.Add):
            sides = (node.left, node.right)
            has_str = any(_const_str(s) is not None or isinstance(s, ast.JoinedStr) or _unsafe_sql_expr(s) for s in sides)
            has_var = any(not isinstance(s, ast.Constant) for s in sides)
            return "concat" if has_str and has_var else None
        if isinstance(node.op, ast.Mod) and _const_str(node.left) is not None:
            return "percent"
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "format" \
            and _const_str(node.func.value) is not None and (node.args or node.keywords):
        return "format"
    return None


class _Visitor(ast.NodeVisitor):
    def __init__(self, rel: str, text: str, lines: list[str], subject: str):
        self.rel, self.text, self.lines, self.subject = rel, text, lines, subject
        self.facts: list[Fact] = []
        self.func_stack: list[ast.FunctionDef | ast.AsyncFunctionDef] = []
        self.assigns: list[dict[str, ast.AST]] = [{}]        # per-scope: var name -> last assigned value
        self.is_settings = rel.rsplit("/", 1)[-1].startswith("settings")

    def add(self, kind: FactKind, lineno: int, subject: str | None = None, **attrs) -> None:
        func = self.func_stack[-1].name if self.func_stack else None
        self.facts.append(fact(kind, subject or self.subject, self.rel, self.lines, lineno, function=func, **attrs))

    # ----- scopes -----
    def _visit_func(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        self._routes(node)
        self.func_stack.append(node)
        self.assigns.append({})
        self.generic_visit(node)
        self.assigns.pop()
        self.func_stack.pop()

    visit_FunctionDef = _visit_func
    visit_AsyncFunctionDef = _visit_func

    def visit_Assign(self, node: ast.Assign) -> None:
        for t in node.targets:
            if isinstance(t, ast.Name):
                self.assigns[-1][t.id] = node.value
            # app.debug = True / app.config["DEBUG"] = True / DEBUG = True in settings.py
            is_true = isinstance(node.value, ast.Constant) and node.value.value is True
            if is_true and (
                (isinstance(t, ast.Attribute) and t.attr == "debug")
                or (isinstance(t, ast.Subscript) and _const_str(t.slice) == "DEBUG")
                or (isinstance(t, ast.Name) and t.id == "DEBUG" and self.is_settings and not self.func_stack)
            ):
                self.add(FactKind.DEBUG_FLAG, node.lineno, key="debug", value="True", source="python")
        self.generic_visit(node)

    # ----- routes -----
    def _routes(self, fn: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        deco_names = [_name(d) for d in fn.decorator_list]
        has_auth = any(AUTH_NAME.search(n.rsplit(".", 1)[-1]) for n in deco_names)
        defaults = list(fn.args.defaults) + [d for d in fn.args.kw_defaults if d is not None]
        for d in defaults:  # FastAPI: user = Depends(get_current_user)
            if isinstance(d, ast.Call) and _name(d.func).rsplit(".", 1)[-1] in {"Depends", "Security"}:
                if any(AUTH_NAME.search(_name(a)) for a in d.args) or _name(d.func).endswith("Security"):
                    has_auth = True
        for deco in fn.decorator_list:
            if not (isinstance(deco, ast.Call) and isinstance(deco.func, ast.Attribute)):
                continue
            attr = deco.func.attr
            if attr not in ROUTE_ATTRS:
                continue
            path = _const_str(deco.args[0]) if deco.args else None
            kw = {k.arg: k.value for k in deco.keywords if k.arg}
            path = path or _const_str(kw.get("rule")) or _const_str(kw.get("path"))
            if not path or not path.startswith("/"):
                continue
            route_auth = has_auth
            deps = kw.get("dependencies")
            if isinstance(deps, (ast.List, ast.Tuple)) and any(AUTH_NAME.search(_name(e) + " " + " ".join(
                    _name(a) for a in getattr(e, "args", []))) for e in deps.elts):
                route_auth = True
            if attr in {"route", "api_route"}:
                methods_node = kw.get("methods")
                methods = [m.upper() for m in (_const_str(e) for e in getattr(methods_node, "elts", [])) if m] or ["GET"]
            elif attr == "websocket":
                methods = ["WS"]
            else:
                methods = [attr.upper()]
            for method in methods:
                self.add(FactKind.ROUTE, deco.lineno, subject=f"route:{method} {path}", method=method, path=path,
                         has_auth=route_auth, handler=fn.name, decorators=deco_names, framework="python")

    # ----- calls -----
    def visit_Call(self, node: ast.Call) -> None:
        name = _name(node.func)
        short = name.rsplit(".", 1)[-1]
        kw = {k.arg: k.value for k in node.keywords if k.arg}

        # SQL built from variables
        if isinstance(node.func, ast.Attribute) and short in SQL_CALLS and node.args:
            arg = node.args[0]
            form, via = _unsafe_sql_expr(arg), "inline"
            if form is None and isinstance(arg, ast.Name):
                for scope in reversed(self.assigns):
                    if arg.id in scope:
                        form, via = _unsafe_sql_expr(scope[arg.id]), "variable"
                        break
            if form:
                self.add(FactKind.SQL_CONCAT, node.lineno, call=short, form=form, via=via)

        # dangerous calls
        danger = None
        if isinstance(node.func, ast.Name) and node.func.id in {"eval", "exec"}:
            danger = node.func.id
        elif name in {"pickle.loads", "pickle.load", "cPickle.loads", "marshal.loads", "yaml.unsafe_load",
                      "dill.loads", "shelve.open"}:
            danger = name
        elif name == "yaml.load":
            loader = kw.get("Loader") or (node.args[1] if len(node.args) > 1 else None)
            if not (loader is not None and "SafeLoader" in _name(loader)):
                danger = "yaml.load"
        elif name in {"os.system", "os.popen"} and node.args and _const_str(node.args[0]) is None:
            danger = name
        elif name.startswith("subprocess.") and isinstance(kw.get("shell"), ast.Constant) \
                and kw["shell"].value is True and node.args and _const_str(node.args[0]) is None:
            danger = f"{name}(shell=True)"
        if danger:
            self.add(FactKind.DANGEROUS_CALL, node.lineno, call=danger)

        # weak hash for passwords
        algo = None
        if name in {"hashlib.md5", "hashlib.sha1", "md5", "sha1"}:
            algo = short
        elif name == "hashlib.new" and node.args and (_const_str(node.args[0]) or "").lower() in {"md5", "sha1"}:
            algo = _const_str(node.args[0]).lower()  # type: ignore[union-attr]
        if algo:
            context = self.lines[node.lineno - 1] if node.lineno <= len(self.lines) else ""
            if self.func_stack:
                context += " " + (ast.get_source_segment(self.text, self.func_stack[-1]) or self.func_stack[-1].name)
            if PASSWORD_WORDS.search(context):
                self.add(FactKind.WEAK_HASH, node.lineno, algo=algo)

        # debug server
        if short == "run" and isinstance(kw.get("debug"), ast.Constant) and kw["debug"].value is True:
            self.add(FactKind.DEBUG_FLAG, node.lineno, key="debug", value="True", source="python")

        # logging configured
        if short in LOGGING_CALLS or name in {"structlog.configure", "logger.add"} or short == "addHandler":
            self.add(FactKind.LOGGING, node.lineno, configured=True, how=name, source="python")

        self.generic_visit(node)


def parse(rel: str, text: str, lines: list[str], subject: str | None = None,
          warnings: list[str] | None = None) -> list[Fact]:
    try:
        tree = ast.parse(text, filename=rel)
    except (SyntaxError, ValueError) as e:
        if warnings is not None:
            warnings.append(f"{rel}: Python syntax error, skipped ({e.__class__.__name__})")
        return []
    v = _Visitor(rel, text, lines, subject or f"file:{rel}")
    v.visit(tree)
    return v.facts
