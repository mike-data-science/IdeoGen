"""Safe IDEOGEN migration restore; see docs/vm_migration_restore_v1.md."""
from ideogen_data_pack import cli

if __name__ == "__main__":
    raise SystemExit(cli("restore"))
