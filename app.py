import os

import bleach
import markdown
import psycopg2.errors
from dotenv import load_dotenv
from markupsafe import Markup

load_dotenv()

from flask import Flask, abort, redirect, render_template, request, url_for

from db import close_db, dict_cursor, get_db

_MD_EXTENSIONS = [
    "markdown.extensions.extra",
    "markdown.extensions.nl2br",
]

_MD_TAGS = [
    "p",
    "br",
    "div",
    "span",
    "strong",
    "em",
    "b",
    "i",
    "del",
    "s",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "ul",
    "ol",
    "li",
    "blockquote",
    "pre",
    "code",
    "hr",
    "a",
    "abbr",
    "sup",
    "sub",
    "table",
    "thead",
    "tbody",
    "tfoot",
    "caption",
    "colgroup",
    "col",
    "tr",
    "th",
    "td",
    "img",
]

_MD_ATTRS = {
    "a": ["href", "title", "rel"],
    "img": ["src", "alt", "title", "width", "height"],
    "th": ["colspan", "rowspan", "align"],
    "td": ["colspan", "rowspan", "align"],
    "code": ["class"],
    "pre": ["class"],
    "col": ["span"],
    "colgroup": ["span"],
}


def render_markdown(text):
    if text is None:
        return Markup("")
    s = str(text)
    if not s.strip():
        return Markup("")
    raw = markdown.markdown(s, extensions=_MD_EXTENSIONS)
    cleaned = bleach.clean(
        raw,
        tags=_MD_TAGS,
        attributes=_MD_ATTRS,
        strip=True,
    )
    return Markup(cleaned)


app = Flask(__name__)
app.teardown_appcontext(close_db)
app.jinja_env.filters["markdown"] = render_markdown

@app.route("/")
def index():
    with dict_cursor() as cur:
        cur.execute(
            """
            SELECT id, slug, name, sort_order
            FROM main_category
            ORDER BY sort_order
            """
        )
        categories = cur.fetchall()
    return render_template("index.html", categories=categories)

@app.route("/main/<slug>")
def main_category(slug):
    with dict_cursor() as cur:
        cur.execute(
            "SELECT id, slug, name FROM main_category WHERE slug = %s",
            (slug,),
        )
        main = cur.fetchone()
        if not main:
            abort(404)
        cur.execute(
            """
            SELECT id, name, sort_order
            FROM subcategory
            WHERE main_category_id = %s
            ORDER BY sort_order
            """,
            (main["id"],),
        )
        subs = cur.fetchall()
        entries_by_sub = {}
        cur.execute(
            """
            SELECT e.id, e.title, e.subcategory_id
            FROM knowledge_entry e
            JOIN subcategory s ON s.id = e.subcategory_id
            WHERE s.main_category_id = %s
            ORDER BY e.subcategory_id, e.sort_order ASC
            """,
            (main["id"],),
        )
        for row in cur.fetchall():
            sid = str(row["subcategory_id"])
            entries_by_sub.setdefault(sid, []).append(row)
    return render_template(
        "main_category.html",
        main=main,
        subcategories=subs,
        entries_by_sub=entries_by_sub,
    )

@app.post("/main/<slug>/subcategory")
def create_subcategory(slug):
    name = request.form.get("name", "").strip()
    if not name:
        return redirect(url_for("main_category", slug=slug))
    conn = get_db()
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id FROM main_category WHERE slug = %s",
            (slug,),
        )
        row = cur.fetchone()
        if not row:
            abort(404)
        main_id = row[0]
        cur.execute(
            """
            INSERT INTO subcategory (main_category_id, name, sort_order, created_at, updated_at)
            VALUES (
              %s,
              %s,
              (SELECT COALESCE(MAX(sort_order), 0) + 1 FROM subcategory WHERE main_category_id = %s),
              now(),
              now()
            )
            """,
            (main_id, name, main_id),
        )
    conn.commit()
    return redirect(url_for("main_category", slug=slug))

def _swap_subcategory_order(conn, sub_id, direction):
    """
    Swap sort_order with the neighbor above (direction='up') or below (direction='down').
    All writes run in one DB transaction. Uses temporary sort_order = -1 to satisfy
    UNIQUE (main_category_id, sort_order) while swapping. First/last rows: no neighbor → rollback, no-op.
    """
    conn.autocommit = False
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, main_category_id, sort_order FROM subcategory WHERE id = %s",
                (sub_id,),
            )
            row = cur.fetchone()
            if not row:
                conn.rollback()
                return None, "not_found"
            _id, main_id, so = row
            if direction == "up":
                cur.execute(
                    """
                    SELECT id, sort_order FROM subcategory
                    WHERE main_category_id = %s AND sort_order < %s
                    ORDER BY sort_order DESC
                    LIMIT 1
                    """,
                    (main_id, so),
                )
            else:
                cur.execute(
                    """
                    SELECT id, sort_order FROM subcategory
                    WHERE main_category_id = %s AND sort_order > %s
                    ORDER BY sort_order ASC
                    LIMIT 1
                    """,
                    (main_id, so),
                )
            neighbor = cur.fetchone()
            if not neighbor:
                conn.rollback()
                return "noop", None
            nid, n_so = neighbor
            cur.execute(
                "UPDATE subcategory SET sort_order = -1, updated_at = now() WHERE id = %s",
                (_id,),
            )
            cur.execute(
                "UPDATE subcategory SET sort_order = %s, updated_at = now() WHERE id = %s",
                (so, nid),
            )
            cur.execute(
                "UPDATE subcategory SET sort_order = %s, updated_at = now() WHERE id = %s",
                (n_so, _id),
            )
        conn.commit()
        return "ok", None
    except Exception:
        conn.rollback()
        raise

@app.post("/subcategory/<sub_id>/move-up")
def move_sub_up(sub_id):
    conn = get_db()
    _status, err = _swap_subcategory_order(conn, sub_id, "up")
    if err == "not_found":
        abort(404)
    return redirect(request.referrer or "/")

@app.post("/subcategory/<sub_id>/move-down")
def move_sub_down(sub_id):
    conn = get_db()
    _status, err = _swap_subcategory_order(conn, sub_id, "down")
    if err == "not_found":
        abort(404)
    return redirect(request.referrer or "/")


def _swap_entry_order(conn, entry_id, direction):
    """
    Swap sort_order with the neighbor above (up) or below (down) within the same subcategory.
    Uses temporary sort_order = -1 like subcategory swaps. UNIQUE (subcategory_id, sort_order).
    """
    conn.autocommit = False
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, subcategory_id, sort_order FROM knowledge_entry WHERE id = %s",
                (entry_id,),
            )
            row = cur.fetchone()
            if not row:
                conn.rollback()
                return None, "not_found"
            _id, sub_id, so = row
            if direction == "up":
                cur.execute(
                    """
                    SELECT id, sort_order FROM knowledge_entry
                    WHERE subcategory_id = %s AND sort_order < %s
                    ORDER BY sort_order DESC
                    LIMIT 1
                    """,
                    (sub_id, so),
                )
            else:
                cur.execute(
                    """
                    SELECT id, sort_order FROM knowledge_entry
                    WHERE subcategory_id = %s AND sort_order > %s
                    ORDER BY sort_order ASC
                    LIMIT 1
                    """,
                    (sub_id, so),
                )
            neighbor = cur.fetchone()
            if not neighbor:
                conn.rollback()
                return "noop", None
            nid, n_so = neighbor
            cur.execute(
                "UPDATE knowledge_entry SET sort_order = -1, updated_at = now() WHERE id = %s",
                (_id,),
            )
            cur.execute(
                "UPDATE knowledge_entry SET sort_order = %s, updated_at = now() WHERE id = %s",
                (so, nid),
            )
            cur.execute(
                "UPDATE knowledge_entry SET sort_order = %s, updated_at = now() WHERE id = %s",
                (n_so, _id),
            )
        conn.commit()
        return "ok", None
    except Exception:
        conn.rollback()
        raise


@app.post("/entry/<entry_id>/move-up")
def move_entry_up(entry_id):
    conn = get_db()
    _status, err = _swap_entry_order(conn, entry_id, "up")
    if err == "not_found":
        abort(404)
    return redirect(request.referrer or "/")


@app.post("/entry/<entry_id>/move-down")
def move_entry_down(entry_id):
    conn = get_db()
    _status, err = _swap_entry_order(conn, entry_id, "down")
    if err == "not_found":
        abort(404)
    return redirect(request.referrer or "/")


@app.route("/search")
def search():
    q = request.args.get("q", "").strip()
    pattern = "%" + q + "%" if q else "%"
    main_id = request.args.get("main_id") or None
    sub_id = request.args.get("sub_id") or None
    tag_ids = [t for t in request.args.getlist("tag_id") if t]

    where_clause = """
        WHERE
          (e.title ILIKE %s OR e.problem ILIKE %s)
          AND (%s::uuid IS NULL OR mc.id = %s::uuid)
          AND (%s::uuid IS NULL OR s.id = %s::uuid)
    """
    params = [pattern, pattern, main_id, main_id, sub_id, sub_id]

    with dict_cursor() as cur:
        if tag_ids:
            ph = ",".join(["%s"] * len(tag_ids))
            sql = f"""
                SELECT DISTINCT e.id, e.title, e.updated_at, s.name AS subcategory_name, mc.name AS main_category_name
                FROM knowledge_entry e
                JOIN subcategory s ON s.id = e.subcategory_id
                JOIN main_category mc ON mc.id = s.main_category_id
                INNER JOIN knowledge_entry_tag jet ON jet.knowledge_entry_id = e.id
                  AND jet.tag_id IN ({ph})
                {where_clause}
                ORDER BY e.updated_at DESC
            """
            cur.execute(sql, tag_ids + params)
        else:
            sql = f"""
                SELECT DISTINCT e.id, e.title, e.updated_at, s.name AS subcategory_name, mc.name AS main_category_name
                FROM knowledge_entry e
                JOIN subcategory s ON s.id = e.subcategory_id
                JOIN main_category mc ON mc.id = s.main_category_id
                {where_clause}
                ORDER BY e.updated_at DESC
            """
            cur.execute(sql, params)
        rows = cur.fetchall()
    with dict_cursor() as cur:
        cur.execute("SELECT id, slug, name FROM main_category ORDER BY sort_order")
        mains = cur.fetchall()
        cur.execute("SELECT id, name, main_category_id FROM subcategory ORDER BY name")
        subs = cur.fetchall()
        cur.execute("SELECT id, name, kind FROM tag ORDER BY kind, name")
        tags = cur.fetchall()
    return render_template(
        "search.html",
        results=rows,
        q=q,
        mains=mains,
        subs=subs,
        tags=tags,
    )

def _all_tags():
    with dict_cursor() as cur:
        cur.execute("SELECT id, name, kind FROM tag ORDER BY kind, name")
        return cur.fetchall()

@app.route("/tags")
def tags_list():
    with dict_cursor() as cur:
        cur.execute(
            """
            SELECT t.id, t.name, t.kind,
                   COUNT(j.knowledge_entry_id) AS entry_count
            FROM tag t
            LEFT JOIN knowledge_entry_tag j ON j.tag_id = t.id
            GROUP BY t.id, t.name, t.kind
            ORDER BY t.kind, t.name
            """
        )
        tags = cur.fetchall()
    error = request.args.get("error")
    return render_template("tags.html", tags=tags, error=error)

@app.post("/tags/new")
def tag_new():
    name = request.form.get("name", "").strip()
    kind = request.form.get("kind", "").strip()
    if not name or kind not in ("thematic", "situative", "target_group"):
        return redirect(url_for("tags_list"))
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO tag (name, kind) VALUES (%s, %s)",
                (name, kind),
            )
        conn.commit()
    except psycopg2.errors.UniqueViolation:
        conn.rollback()
    return redirect(url_for("tags_list"))

@app.post("/tags/<tag_id>/rename")
def tag_rename(tag_id):
    name = request.form.get("name", "").strip()
    if not name:
        return redirect(url_for("tags_list"))
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute("UPDATE tag SET name = %s WHERE id = %s", (name, tag_id))
        conn.commit()
    except psycopg2.errors.UniqueViolation:
        conn.rollback()
    return redirect(url_for("tags_list"))

@app.post("/tags/<tag_id>/delete")
def tag_delete(tag_id):
    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM tag WHERE id = %s", (tag_id,))
        conn.commit()
    except psycopg2.errors.ForeignKeyViolation:
        conn.rollback()
        return redirect(url_for("tags_list", error="in_use"))
    return redirect(url_for("tags_list"))

@app.post("/subcategory/<sub_id>/rename")
def rename_subcategory(sub_id):
    name = request.form.get("name", "").strip()
    if not name:
        return redirect(request.referrer or "/")
    conn = get_db()
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE subcategory SET name = %s, updated_at = now() WHERE id = %s",
            (name, sub_id),
        )
    conn.commit()
    return redirect(request.referrer or "/")

@app.post("/subcategory/<sub_id>/delete")
def delete_subcategory(sub_id):
    conn = get_db()
    with conn.cursor() as cur:
        cur.execute("DELETE FROM subcategory WHERE id = %s", (sub_id,))
    conn.commit()
    return redirect(request.referrer or "/")

@app.route("/sub/<sub_id>")
def subcategory(sub_id):
    with dict_cursor() as cur:
        cur.execute(
            """
            SELECT s.id, s.name, mc.slug AS main_slug, mc.name AS main_name
            FROM subcategory s
            JOIN main_category mc ON mc.id = s.main_category_id
            WHERE s.id = %s
            """,
            (sub_id,),
        )
        sub = cur.fetchone()
        if not sub:
            abort(404)
        cur.execute(
            """
            SELECT id, title, updated_at, sort_order
            FROM knowledge_entry
            WHERE subcategory_id = %s
            ORDER BY sort_order ASC
            """,
            (sub_id,),
        )
        entries = cur.fetchall()
    return render_template("subcategory.html", sub=sub, entries=entries)

@app.route("/entry/<entry_id>")
def entry_view(entry_id):
    with dict_cursor() as cur:
        cur.execute(
            """
            SELECT e.*, s.name AS sub_name, mc.slug AS main_slug
            FROM knowledge_entry e
            JOIN subcategory s ON s.id = e.subcategory_id
            JOIN main_category mc ON mc.id = s.main_category_id
            WHERE e.id = %s
            """,
            (entry_id,),
        )
        entry = cur.fetchone()
        if not entry:
            abort(404)
        cur.execute(
            """
            SELECT t.id, t.name, t.kind
            FROM tag t
            JOIN knowledge_entry_tag j ON j.tag_id = t.id
            WHERE j.knowledge_entry_id = %s
            ORDER BY t.kind, t.name
            """,
            (entry_id,),
        )
        entry_tags = cur.fetchall()
    return render_template("entry_view.html", entry=entry, entry_tags=entry_tags)

@app.route("/entry/new", methods=["GET", "POST"])
def entry_new():
    sub_id = request.args.get("subcategory_id") or request.form.get("subcategory_id")
    if request.method == "GET":
        if not sub_id:
            abort(400)
        return render_template(
            "entry_form.html",
            entry=None,
            tags=_all_tags(),
            subcategory_id=sub_id,
            selected_tag_ids=set(),
        )
    title = request.form.get("title", "").strip()
    if not title or not sub_id:
        return redirect(request.referrer or "/")
    problem = request.form.get("problem", "")
    link = request.form.get("link") or None
    tag_ids = request.form.getlist("tag_id")
    conn = get_db()
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE knowledge_entry SET sort_order = -sort_order WHERE subcategory_id = %s",
            (sub_id,),
        )
        cur.execute(
            "UPDATE knowledge_entry SET sort_order = (-sort_order) + 1 WHERE subcategory_id = %s",
            (sub_id,),
        )
        cur.execute(
            """
            INSERT INTO knowledge_entry (
              subcategory_id, title, problem, solution_approaches, link, sort_order, created_at, updated_at
            ) VALUES (%s, %s, %s, '', %s, 1, now(), now())
            RETURNING id
            """,
            (sub_id, title, problem, link),
        )
        new_id = cur.fetchone()[0]
        for tid in tag_ids:
            cur.execute(
                """
                INSERT INTO knowledge_entry_tag (knowledge_entry_id, tag_id)
                VALUES (%s, %s)
                ON CONFLICT DO NOTHING
                """,
                (new_id, tid),
            )
    conn.commit()
    return redirect(url_for("entry_view", entry_id=new_id))

@app.route("/entry/<entry_id>/edit", methods=["GET", "POST"])
def entry_edit(entry_id):
    if request.method == "GET":
        with dict_cursor() as cur:
            cur.execute("SELECT * FROM knowledge_entry WHERE id = %s", (entry_id,))
            entry = cur.fetchone()
            if not entry:
                abort(404)
            cur.execute(
                "SELECT tag_id FROM knowledge_entry_tag WHERE knowledge_entry_id = %s",
                (entry_id,),
            )
            selected = {r["tag_id"] for r in cur.fetchall()}
        return render_template(
            "entry_form.html",
            entry=entry,
            tags=_all_tags(),
            selected_tag_ids=selected,
            subcategory_id=str(entry["subcategory_id"]),
        )
    title = request.form.get("title", "").strip()
    if not title:
        return redirect(url_for("entry_view", entry_id=entry_id))
    problem = request.form.get("problem", "")
    link = request.form.get("link") or None
    tag_ids = request.form.getlist("tag_id")
    conn = get_db()
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE knowledge_entry
            SET title = %s, problem = %s, link = %s, updated_at = now()
            WHERE id = %s
            """,
            (title, problem, link, entry_id),
        )
        cur.execute(
            "DELETE FROM knowledge_entry_tag WHERE knowledge_entry_id = %s",
            (entry_id,),
        )
        for tid in tag_ids:
            cur.execute(
                "INSERT INTO knowledge_entry_tag (knowledge_entry_id, tag_id) VALUES (%s, %s)",
                (entry_id, tid),
            )
    conn.commit()
    return redirect(url_for("entry_view", entry_id=entry_id))

@app.post("/entry/<entry_id>/delete")
def entry_delete(entry_id):
    conn = get_db()
    main_slug = None
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT mc.slug
            FROM knowledge_entry e
            JOIN subcategory s ON s.id = e.subcategory_id
            JOIN main_category mc ON mc.id = s.main_category_id
            WHERE e.id = %s
            """,
            (entry_id,),
        )
        row = cur.fetchone()
        if row:
            main_slug = row[0]
        cur.execute("DELETE FROM knowledge_entry WHERE id = %s", (entry_id,))
    conn.commit()
    if main_slug:
        return redirect(url_for("main_category", slug=main_slug))
    return redirect(url_for("index"))

@app.errorhandler(400)
def bad_request(_e):
    return render_template("errors/400.html"), 400

@app.errorhandler(404)
def not_found(_e):
    return render_template("errors/404.html"), 404

@app.errorhandler(500)
def server_error(_e):
    return render_template("errors/500.html"), 500

if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
