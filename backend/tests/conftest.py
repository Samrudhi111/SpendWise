import os, tempfile
os.environ["SECRET_KEY"] = "t" * 40
os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/t.db"
