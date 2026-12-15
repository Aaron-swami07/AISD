"""Fresh child entry for the exact proposed supervisor, test target only."""
import os
import sys
from ops.prospective_sports import load_overlay


def main():
    if os.getenv('SPORTS_WORKFLOW_WORKERS_APPROVED')!='YES':raise RuntimeError('Worker acceptance approval required.')
    if '--test-database' not in sys.argv or os.getenv('TEST_DB_NAME')!='unisport_ai_test':
        raise RuntimeError('Only the exact test worker is allowed.')
    with load_overlay():
        from ops.supervise_worker import main as supervise
        return supervise()


if __name__=='__main__':raise SystemExit(main())
