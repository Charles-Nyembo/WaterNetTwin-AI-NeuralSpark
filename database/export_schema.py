"""Exporte database/schema.sql à partir des modèles SQLAlchemy (source de vérité unique)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sqlalchemy.dialects import postgresql  # noqa: E402
from sqlalchemy.schema import CreateIndex, CreateTable  # noqa: E402

import backend.app.models.models  # noqa: E402,F401
from backend.app.database.session import Base  # noqa: E402

out = ["-- WaterNetTwin-AI : schéma PostgreSQL (généré depuis backend/app/models/models.py)",
       "-- Régénérer : python database/export_schema.py", ""]
for t in Base.metadata.sorted_tables:
    out.append(str(CreateTable(t, if_not_exists=True).compile(dialect=postgresql.dialect())).strip() + ";\n")
    for ix in t.indexes:
        out.append(str(CreateIndex(ix, if_not_exists=True).compile(dialect=postgresql.dialect())).strip() + ";\n")
(Path(__file__).parent / "schema.sql").write_text("\n".join(out))
print("database/schema.sql écrit")
