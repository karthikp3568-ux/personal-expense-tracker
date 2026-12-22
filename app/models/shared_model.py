"""Parameterized SQL data-access helpers for shared expense groups.

Compatible with both MySQL 8 and the SQLite test harness.
"""

from decimal import Decimal, ROUND_HALF_UP
from app import db as db_module
from app.db import execute, execute_rowcount, fetch_all, fetch_one


def _to_decimal(value):
    """Quantize a numeric value to two decimal places."""
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def create_group(name, description, created_by):
    """Create a group and add its creator as the first group_members row."""
    clean_name = (name or "").strip()[:100]
    clean_description = (description or "").strip()[:255] or None

    user = fetch_one(
        """
        SELECT id, first_name, last_name, email, username
        FROM users
        WHERE id = %s
        """,
        (created_by,),
    )
    if not user:
        raise ValueError("Creator user does not exist.")

    full_name = f"{user.get('first_name') or ''} {user.get('last_name') or ''}".strip()
    display_name = (full_name or user.get("username") or "Member")[:80]
    email = (user.get("email") or "").strip().lower() or None

    conn = db_module.get_db()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO expense_groups (name, description, created_by)
                VALUES (%s, %s, %s)
                """,
                (clean_name, clean_description, created_by),
            )
            group_id = cursor.lastrowid
            cursor.execute(
                """
                INSERT INTO group_members (group_id, user_id, display_name, email)
                VALUES (%s, %s, %s, %s)
                """,
                (group_id, created_by, display_name, email),
            )
        conn.commit()
        return group_id
    except Exception:
        conn.rollback()
        raise


def list_user_groups(user_id):
    """Return groups created by or containing user_id, with member count and spend."""
    query = """
        SELECT g.id, g.name, g.description, g.created_by, g.created_at,
               (SELECT COUNT(*)
                FROM group_members gm_cnt
                WHERE gm_cnt.group_id = g.id) AS member_count,
               (SELECT COALESCE(SUM(ge.amount), 0)
                FROM group_expenses ge
                WHERE ge.group_id = g.id) AS total_spent,
               (SELECT COUNT(*)
                FROM group_expenses ge_cnt
                WHERE ge_cnt.group_id = g.id) AS expense_count
        FROM expense_groups g
        WHERE g.created_by = %s
           OR EXISTS (
               SELECT 1
               FROM group_members gm
               WHERE gm.group_id = g.id AND gm.user_id = %s
           )
        ORDER BY g.created_at DESC, g.id DESC
    """
    return fetch_all(query, (user_id, user_id))


def is_group_member(group_id, user_id):
    """Return True if user_id is the group's creator or a linked member."""
    if not group_id or not user_id:
        return False
    row = fetch_one(
        """
        SELECT g.id
        FROM expense_groups g
        WHERE g.id = %s
          AND (
              g.created_by = %s
              OR EXISTS (
                  SELECT 1
                  FROM group_members gm
                  WHERE gm.group_id = g.id AND gm.user_id = %s
              )
          )
        """,
        (group_id, user_id, user_id),
    )
    return row is not None


def get_group_by_id(group_id):
    """Fetch a single expense group by primary key, or None if not found."""
    return fetch_one(
        """
        SELECT g.id, g.name, g.description, g.created_by, g.created_at,
               u.first_name AS creator_first_name,
               u.last_name AS creator_last_name,
               u.username AS creator_username
        FROM expense_groups g
        LEFT JOIN users u ON u.id = g.created_by
        WHERE g.id = %s
        """,
        (group_id,),
    )


def list_members(group_id):
    """Return all members belonging to group_id ordered by join sequence."""
    return fetch_all(
        """
        SELECT id, group_id, user_id, display_name, email, added_at
        FROM group_members
        WHERE group_id = %s
        ORDER BY id ASC
        """,
        (group_id,),
    )


def add_member(group_id, display_name, email=None, user_id=None):
    """Add a member to group_id and return the new member ID."""
    clean_name = (display_name or "").strip()[:80]
    if not clean_name:
        raise ValueError("Member display name is required.")
    clean_email = (email or "").strip().lower()[:120] or None
    return execute(
        """
        INSERT INTO group_members (group_id, user_id, display_name, email)
        VALUES (%s, %s, %s, %s)
        """,
        (group_id, user_id, clean_name, clean_email),
    )


def create_group_expense(
    group_id,
    paid_by_member_id,
    description,
    category,
    amount,
    split_type,
    expense_date,
    splits,
):
    """Insert a shared expense and its group_splits atomically."""
    clean_amount = _to_decimal(amount)
    if clean_amount <= 0:
        raise ValueError("Expense amount must be greater than zero.")
    if not splits:
        raise ValueError("At least one split share is required.")

    clean_description = (description or "").strip()[:255]
    clean_category = (category or "Miscellaneous").strip()[:50]
    clean_split_type = "custom" if split_type == "custom" else "equal"
    normalized_splits = [
        (int(member_id), _to_decimal(share_amount))
        for member_id, share_amount in splits
    ]

    conn = db_module.get_db()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO group_expenses
                    (group_id, paid_by_member_id, description, category,
                     amount, split_type, expense_date)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    group_id,
                    paid_by_member_id,
                    clean_description,
                    clean_category,
                    clean_amount,
                    clean_split_type,
                    expense_date,
                ),
            )
            expense_id = cursor.lastrowid
            for member_id, share_amount in normalized_splits:
                cursor.execute(
                    """
                    INSERT INTO group_splits
                        (group_expense_id, member_id, share_amount)
                    VALUES (%s, %s, %s)
                    """,
                    (expense_id, member_id, share_amount),
                )
        conn.commit()
        return expense_id
    except Exception:
        conn.rollback()
        raise


def list_group_expenses(group_id):
    """Return expenses for group_id with payer display name and split details."""
    expenses = fetch_all(
        """
        SELECT ge.id, ge.group_id, ge.paid_by_member_id, ge.description,
               ge.category, ge.amount, ge.split_type, ge.expense_date,
               ge.created_at,
               gm.display_name AS paid_by_name
        FROM group_expenses ge
        INNER JOIN group_members gm ON gm.id = ge.paid_by_member_id
        WHERE ge.group_id = %s
        ORDER BY ge.expense_date DESC, ge.id DESC
        """,
        (group_id,),
    )
    if not expenses:
        return []

    splits = fetch_all(
        """
        SELECT gs.id, gs.group_expense_id, gs.member_id, gs.share_amount,
               gm.display_name AS member_name
        FROM group_splits gs
        INNER JOIN group_expenses ge ON ge.id = gs.group_expense_id
        INNER JOIN group_members gm ON gm.id = gs.member_id
        WHERE ge.group_id = %s
        ORDER BY gs.id ASC
        """,
        (group_id,),
    )

    splits_by_expense = {}
    for split in splits:
        exp_id = split["group_expense_id"]
        splits_by_expense.setdefault(exp_id, []).append(split)

    for expense in expenses:
        expense["splits"] = splits_by_expense.get(expense["id"], [])

    return expenses


def delete_group_expense(expense_id, group_id):
    """Delete a group expense strictly scoped to group_id. Returns affected rows."""
    return execute_rowcount(
        """
        DELETE FROM group_expenses
        WHERE id = %s AND group_id = %s
        """,
        (expense_id, group_id),
    )


def record_settlement(
    group_id, from_member_id, to_member_id, amount, settled_date, note=""
):
    """Record a settlement payment between two members of group_id."""
    clean_amount = _to_decimal(amount)
    if clean_amount <= 0:
        raise ValueError("Settlement amount must be greater than zero.")
    if int(from_member_id) == int(to_member_id):
        raise ValueError("Payer and recipient must be different members.")
    clean_note = (note or "").strip()[:255] or None

    return execute(
        """
        INSERT INTO group_settlements
            (group_id, from_member_id, to_member_id, amount, settled_date, note)
        VALUES (%s, %s, %s, %s, %s, %s)
        """,
        (
            group_id,
            int(from_member_id),
            int(to_member_id),
            clean_amount,
            settled_date,
            clean_note,
        ),
    )


def list_settlements(group_id):
    """Return settlement history for group_id with member display names."""
    return fetch_all(
        """
        SELECT gs.id, gs.group_id, gs.from_member_id, gs.to_member_id,
               gs.amount, gs.settled_date, gs.note, gs.created_at,
               mf.display_name AS from_name,
               mt.display_name AS to_name
        FROM group_settlements gs
        INNER JOIN group_members mf ON mf.id = gs.from_member_id
        INNER JOIN group_members mt ON mt.id = gs.to_member_id
        WHERE gs.group_id = %s
        ORDER BY gs.settled_date DESC, gs.id DESC
        """,
        (group_id,),
    )


def delete_group(group_id, user_id):
    """Delete a group only if user_id is its creator. Returns affected rows."""
    return execute_rowcount(
        """
        DELETE FROM expense_groups
        WHERE id = %s AND created_by = %s
        """,
        (group_id, user_id),
    )
