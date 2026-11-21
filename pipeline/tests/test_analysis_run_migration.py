"""Old analysis metadata is upgraded without fabricating historical evidence."""
import sqlite3

from ideogen_pipeline.analysis_runs import ensure_schema


def test_legacy_metadata_migration_preserves_rows_and_unknown_versions():
    with sqlite3.connect(":memory:") as db:
        db.execute("CREATE TABLE analysis_runs (analysis_run_id TEXT PRIMARY KEY, job_id TEXT, "
                   "status TEXT, created_at REAL, completed_at REAL, artifact_path TEXT)")
        db.execute("INSERT INTO analysis_runs VALUES ('old', 'job', 'completed', 1, 2, 'old.json')")
        ensure_schema(db)
        ensure_schema(db)
        assert db.execute("SELECT analysis_run_id,job_id,status,created_at,completed_at,artifact_path "
                          "FROM analysis_runs").fetchall() == [('old', 'job', 'completed', 1, 2, 'old.json')]
        assert db.execute("SELECT analyzer_version,schema_version,creator_video_id,source_identity "
                          "FROM analysis_runs").fetchone() == ('unknown', 0, None, None)
        assert 'idx_analysis_runs_creator_video' in {
            row[1] for row in db.execute("PRAGMA index_list(analysis_runs)")}


def test_current_metadata_is_not_overwritten():
    with sqlite3.connect(":memory:") as db:
        ensure_schema(db)
        db.execute("INSERT INTO analysis_runs (analysis_run_id,job_id,status,created_at,"
                   "analyzer_version,schema_version,creator_video_id) VALUES ('a','j','completed',1,'v',2,7)")
        before = db.execute("SELECT * FROM analysis_runs").fetchall()
        ensure_schema(db)
        assert db.execute("SELECT * FROM analysis_runs").fetchall() == before
