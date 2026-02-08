import ast
import operator

# Map AST operators to safe Python functions
OPS_MAP = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod, ast.Pow: operator.pow, 
    ast.LShift: operator.lshift, ast.RShift: operator.rshift, 
    ast.BitOr: operator.or_, ast.BitXor: operator.xor, 
    ast.BitAnd: operator.and_, ast.USub: operator.neg, ast.Not: operator.not_,
    ast.Invert: operator.invert, ast.UAdd: operator.pos
}

class StrictPolicyError(SyntaxError):
    pass

class SafetyViolation(ValueError):
    pass

def verify_only(filepath, protected_names=None, **limits):
    """
    Performs purely static analysis to certify the file contract.
    Does NOT execute the code.
    Use this for build-time verification pipelines.
    """
    with open(filepath, 'r') as f:
        try:
            tree = ast.parse(f.read(), filename=filepath)
        except SyntaxError as e:
            raise StrictPolicyError(f"Invalid Syntax: {e}")

    _enforce_grammar(tree, protected_names)
    _check_safe_evaluation(tree, **limits)
    return True

def load(filepath, context=None, protected_names=None, max_value_size=10**100, max_string_len=10000, max_exponent=10000, max_shift=10000):
    """
    Parses, verifies, AND executes a Python config file.
    Use this for runtime loading with "Smuggling" (Context Injection).
    """
    with open(filepath, 'r') as f:
        try:
            tree = ast.parse(f.read(), filename=filepath)
        except SyntaxError as e:
            raise StrictPolicyError(f"Invalid Syntax: {e}")

    # Default protection: Host-injected variables are immutable to the script
    protection = protected_names if protected_names is not None else (list(context.keys()) if context else [])
    
    _enforce_grammar(tree, protection)
    _check_safe_evaluation(tree, max_value_size, max_string_len, max_exponent, max_shift)

    # Execute (The Binding)
    safe_locals = context.copy() if context else {}
    code = compile(tree, filename=filepath, mode='exec')
    
    try:
        exec(code, {"__builtins__": {}}, safe_locals)
    except (ValueError, OverflowError, MemoryError) as e:
        raise SafetyViolation(f"Runtime safety trigger: {e}")
    
    return {k: v for k, v in safe_locals.items() if not k.startswith('__')}

def _enforce_grammar(node, protected_names=None):
    """Ensures the AST is a DAG of literals (No control flow/functions)."""
    names = protected_names or []
    ALLOWED = {
        ast.Module, ast.Assign, ast.AnnAssign, ast.AugAssign,
        ast.Store, ast.Load, ast.Name, ast.Dict, ast.List, ast.Tuple, ast.Set,
        ast.Constant, ast.Expr, ast.UnaryOp, ast.BinOp, ast.JoinedStr, ast.FormattedValue 
    }
    ALLOWED.update(OPS_MAP.keys())
    
    if type(node) not in ALLOWED:
        raise StrictPolicyError(f"Strict Violation: Forbidden mechanism '{type(node).__name__}'")
    
    if isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
        targets = node.targets if hasattr(node, 'targets') else [node.target]
        for target in targets:
            if isinstance(target, ast.Name) and target.id in names:
                raise StrictPolicyError(f"Poison Attempt: Cannot override protected variable '{target.id}'")

    for child in ast.iter_child_nodes(node):
        _enforce_grammar(child, protected_names=names)

def _check_safe_evaluation(node, value_limit=10**100, str_limit=10000, exp_limit=10000, shift_limit=10000):
    """Recursively evaluates arithmetic nodes to prevent resource exhaustion."""
    if isinstance(node, ast.Constant):
        return node.value

    if isinstance(node, (ast.BinOp, ast.UnaryOp)):
        if isinstance(node, ast.BinOp):
            left = _check_safe_evaluation(node.left, value_limit, str_limit, exp_limit, shift_limit)
            right = _check_safe_evaluation(node.right, value_limit, str_limit, exp_limit, shift_limit)
            operands, op_func = (left, right), OPS_MAP.get(type(node.op))
            
            # Safety Guards
            if isinstance(node.op, ast.Pow) and isinstance(right, (int, float)) and right > exp_limit:
                raise SafetyViolation("Exponent exceeds safety limit")
            if isinstance(node.op, (ast.LShift, ast.RShift)):
                if not isinstance(right, int) or right < 0 or right > shift_limit:
                    raise SafetyViolation("Invalid shift operation")
            if isinstance(node.op, ast.Mult):
                if (isinstance(left, str) and isinstance(right, int) and len(left) * right > str_limit):
                    raise SafetyViolation("String multiplication too large")
        else:
            operand = _check_safe_evaluation(node.operand, value_limit, str_limit, exp_limit, shift_limit)
            operands, op_func = (operand,), OPS_MAP.get(type(node.op))

        try:
            res = op_func(*operands)
            if (isinstance(res, int) and abs(res) > value_limit) or (isinstance(res, str) and len(res) > str_limit):
                raise SafetyViolation("Computed constant exceeds limits")
            return res
        except Exception:
            return None

    elif isinstance(node, ast.JoinedStr):
        total_len = 0
        for p in node.values:
            val = _check_safe_evaluation(p.value if isinstance(p, ast.FormattedValue) else p, value_limit, str_limit, exp_limit, shift_limit)
            total_len += len(str(val))
        if total_len > str_limit:
            raise SafetyViolation("f-string exceeds limit")
        return "v" * total_len

    for child in ast.iter_child_nodes(node):
        _check_safe_evaluation(child, value_limit, str_limit, exp_limit, shift_limit)