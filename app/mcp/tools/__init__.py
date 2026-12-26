"""MCP tool registration. One module per area."""

from __future__ import annotations

from mcp.server.mcpserver import MCPServer

from app.mcp.runtime import McpRuntime
from app.mcp.tools import (
    budget,
    calendar,
    feedback,
    goals,
    history,
    money,
    profile,
    recurring,
    regional,
    setup,
    spending,
    transactions,
    windows,
)

READ_TOOLS = (
    "get_money_history",
    "get_profile",
    "get_setup_status",
    "get_financial_summary",
    "list_transactions",
    "get_spending_breakdown",
    "get_budget_status",
    "get_budget_forecast",
    "get_recurring_expenses",
    "review_recurring_expense",
    "get_goals",
    "get_spending_history",
    "get_financial_climate",
    "get_regional_context",
    "preview_monthly_budget",
    "get_calendar_month",
    "show_financial_calendar",
    "get_spending_now",
)

WRITE_TOOLS = (
    "set_money_on_hand",
    "record_income",
    "correct_income",
    "cancel_balance_check",
    "update_financial_profile",
    "save_spending_patterns",
    "add_transaction",
    "add_transactions",
    "update_transaction",
    "delete_transaction",
    "add_recurring_expense",
    "apply_recurring_expense_review",
    "create_savings_goal",
    "save_monthly_budget",
    "set_spending_windows",
    "submit_feedback",
    "set_usage_analytics",
)

PUBLISHED_TOOLS = READ_TOOLS + WRITE_TOOLS


def register_tools(server: MCPServer, runtime: McpRuntime) -> None:
    money.register(server, runtime)
    profile.register(server, runtime)
    setup.register(server, runtime)
    spending.register(server, runtime)
    transactions.register(server, runtime)
    budget.register(server, runtime)
    calendar.register(server, runtime)
    windows.register(server, runtime)
    recurring.register(server, runtime)
    goals.register(server, runtime)
    history.register(server, runtime)
    regional.register(server, runtime)
    feedback.register(server, runtime)
