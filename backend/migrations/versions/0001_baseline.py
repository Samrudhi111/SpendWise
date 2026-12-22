from alembic import op
from app.migrate import upgrade as run
revision = "0001"
down_revision = None
def upgrade(): run(op.get_bind())
