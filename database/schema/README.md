# Schema source of truth

SQLAlchemy models in `backend/app/models/entities.py` are the design source. Alembic revisions in `backend/alembic/versions/` are the deployment source. JSON columns use PostgreSQL `JSONB` through a dialect variant and regular JSON under SQLite.

Do not edit a deployed revision. Change the models and generate a new revision with `alembic revision --autogenerate -m "description"`, then review it before applying.

