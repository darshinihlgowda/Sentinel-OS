"""Safe AST-based arithmetic calculator (zero eval/exec)."""

import ast
import operator
from typing import Callable


BINARY_OPS: dict[type[ast.operator], Callable[[float, float], float]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}

UNARY_OPS: dict[type[ast.unaryop], Callable[[float], float]] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

MAX_EXPRESSION_LENGTH = 128
MAX_POWER_EXPONENT = 100


class UnsafeExpressionError(ValueError):
    """Raised when an expression contains non-arithmetic AST nodes or unsafe bounds."""


def _eval_node(node: ast.AST) -> float | int:
    if isinstance(node, ast.Expression):
        return _eval_node(node.body)

    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
            raise UnsafeExpressionError("Only numeric constants are permitted")
        return node.value

    if isinstance(node, ast.UnaryOp):
        op_fn = UNARY_OPS.get(type(node.op))
        if op_fn is None:
            raise UnsafeExpressionError(f"Unsupported unary operator: {type(node.op).__name__}")
        return op_fn(_eval_node(node.operand))

    if isinstance(node, ast.BinOp):
        op_fn = BINARY_OPS.get(type(node.op))
        if op_fn is None:
            raise UnsafeExpressionError(f"Unsupported operator: {type(node.op).__name__}")
        left = _eval_node(node.left)
        right = _eval_node(node.right)
        if isinstance(node.op, ast.Pow):
            if abs(right) > MAX_POWER_EXPONENT or abs(left) > 1_000_000:
                raise UnsafeExpressionError("Exponentiation bounds exceeded")
        if isinstance(node.op, (ast.Div, ast.FloorDiv, ast.Mod)) and right == 0:
            raise UnsafeExpressionError("Division by zero is not permitted")
        return op_fn(left, right)

    raise UnsafeExpressionError(
        f"Disallowed syntax '{type(node).__name__}': only pure arithmetic is allowed"
    )


def validate_expression(expression: str) -> float | int:
    """Validate and evaluate an arithmetic expression via strict AST whitelisting."""
    if not isinstance(expression, str) or not expression.strip():
        raise UnsafeExpressionError("Expression must be a non-empty string")
    cleaned = expression.strip()
    if len(cleaned) > MAX_EXPRESSION_LENGTH:
        raise UnsafeExpressionError(f"Expression exceeds {MAX_EXPRESSION_LENGTH} character limit")

    try:
        tree = ast.parse(cleaned, mode="eval")
    except SyntaxError as exc:
        raise UnsafeExpressionError("Invalid arithmetic syntax") from exc

    return _eval_node(tree)


def calculate_handler(expression: str) -> dict:
    """Safely evaluate a mathematical expression via strict AST whitelisting."""
    value = validate_expression(expression)
    return {"expression": expression.strip(), "result": value}
