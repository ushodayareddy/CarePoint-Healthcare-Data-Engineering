"""
CarePoint Healthcare Data Engineering
Mission C - Automated ER Diagram
Developer: Ushodaya Namala
"""

from pathlib import Path
from html import escape
from graphviz import Digraph
from config.database import get_connection


def generate_erd():

    conn = get_connection()
    cursor = conn.cursor()

    Path("docs").mkdir(exist_ok=True)

    try:
        cursor.execute("""
            SELECT TABLE_NAME, COLUMN_NAME,
                   COLUMN_TYPE, COLUMN_KEY
            FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA = DATABASE()
            ORDER BY TABLE_NAME, ORDINAL_POSITION
        """)

        tables = {}

        for table, column, dtype, key in cursor.fetchall():
            tables.setdefault(table, []).append(
                (column, dtype, key)
            )

        cursor.execute("""
            SELECT TABLE_NAME, COLUMN_NAME,
                   REFERENCED_TABLE_NAME,
                   REFERENCED_COLUMN_NAME,
                   CONSTRAINT_NAME
            FROM information_schema.KEY_COLUMN_USAGE
            WHERE TABLE_SCHEMA = DATABASE()
            AND REFERENCED_TABLE_NAME IS NOT NULL
            ORDER BY TABLE_NAME, CONSTRAINT_NAME,
                     ORDINAL_POSITION
        """)

        relationships = cursor.fetchall()

        foreign_keys = {
            (r[0], r[1]) for r in relationships
        }

        graph = Digraph("CarePoint")

        graph.attr(
            rankdir="LR",
            bgcolor="white",
            fontname="Helvetica",
            fontsize="24",
            label="CAREPOINT HEALTHCARE DATA WAREHOUSE\nEntity Relationship Diagram",
            labelloc="t",
            nodesep="0.5",
            ranksep="1.1",
            pad="0.4",
            dpi="150",
            splines="polyline"
        )

        graph.attr("node", shape="plain")
        graph.attr(
            "edge",
            color="#64748B",
            penwidth="1.4",
            arrowsize="0.7"
        )

        master = {
            "patient", "doctor", "department",
            "patient_cross_reference"
        }

        audit = {
            "etl_run_control", "etl_watermark",
            "quarantine_records", "recovery_log",
            "publication_status", "data_quality_results"
        }

        financial = {"bill", "payment"}

        for table, columns in tables.items():

            if table in master:
                color = "#1D4ED8"
            elif table in audit:
                color = "#7C3AED"
            elif table in financial:
                color = "#047857"
            else:
                color = "#0E7490"

            label = (
                '<<TABLE BORDER="1" CELLBORDER="0" '
                'CELLSPACING="0" CELLPADDING="5" '
                'COLOR="#CBD5E1">'
            )

            label += (
                f'<TR><TD COLSPAN="3" BGCOLOR="{color}">'
                f'<FONT COLOR="white" POINT-SIZE="13">'
                f'<B>{escape(table.upper())}</B>'
                '</FONT></TD></TR>'
            )

            for i, (column, dtype, key) in enumerate(columns):

                marker = ""

                if key == "PRI":
                    marker = "PK"
                elif (table, column) in foreign_keys:
                    marker = "FK"
                elif key == "UNI":
                    marker = "UQ"

                bg = "#F1F5F9" if i % 2 == 0 else "#FFFFFF"

                if dtype.startswith("enum"):
                    dtype = "ENUM"

                label += (
                    f'<TR><TD BGCOLOR="{bg}">'
                    f'<FONT COLOR="#B45309" POINT-SIZE="9">'
                    f'<B>{marker or "&#160;"}</B></FONT></TD>'
                    f'<TD PORT="{column}" ALIGN="LEFT" BGCOLOR="{bg}">'
                    f'<FONT POINT-SIZE="10">{escape(column)}</FONT>'
                    f'</TD><TD ALIGN="LEFT" BGCOLOR="{bg}">'
                    f'<FONT COLOR="#475569" POINT-SIZE="9">'
                    f'{escape(dtype)}</FONT></TD></TR>'
                )

            label += "</TABLE>>"

            graph.node(table, label=label)

        for child, col, parent, ref, constraint in relationships:

            graph.edge(
                f"{parent}:{ref}:e",
                f"{child}:{col}:w"
            )

        graph.render(
            filename="docs/ER_Diagram",
            format="png",
            cleanup=True
        )

        graph.render(
            filename="docs/ER_Diagram",
            format="pdf",
            cleanup=True
        )

        fk_count = len({
            (r[0], r[4]) for r in relationships
        })

        print("=" * 60)
        print("CAREPOINT HEALTHCARE DATA ENGINEERING")
        print("MISSION C - ER DIAGRAM GENERATION")
        print("=" * 60)
        print(f"Total Tables          : {len(tables)}")
        print(f"Foreign Keys          : {fk_count}")
        print(f"Column Relationships  : {len(relationships)}")
        print("PNG Export            : SUCCESS")
        print("PDF Export            : SUCCESS")
        print("Output: docs/ER_Diagram.png")
        print("Output: docs/ER_Diagram.pdf")
        print("=" * 60)
        print("ER DIAGRAM GENERATED SUCCESSFULLY")
        print("=" * 60)

    finally:
        cursor.close()
        conn.close()


if __name__ == "__main__":
    generate_erd()
