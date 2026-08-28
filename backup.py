import argparse
import zipfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKUP_DIR = ROOT / 'backups'
KEEP_LATEST = 14


def add_folder(zf, folder: Path, arc_prefix: str):
    if not folder.exists():
        return
    for root, _dirs, files in os.walk(folder):
        for name in files:
            p = Path(root) / name
            zf.write(p, f"{arc_prefix}/{p.relative_to(folder)}")


def prune_old(keep: int):
    backups = sorted(BACKUP_DIR.glob('windy-private-cloud-backup-*.zip'))
    for old in backups[:-keep] if keep else []:
        old.unlink()
        print(f"  Pruned: {old.name}")


def main():
    parser = argparse.ArgumentParser(description='Windy Private Cloud backup tool')
    parser.add_argument('--with-uploads', action='store_true',
                        help='include uploads/ folder (larger but complete)')
    parser.add_argument('--keep', type=int, default=KEEP_LATEST,
                        help=f'number of backups to keep (default {KEEP_LATEST})')
    args = parser.parse_args()

    BACKUP_DIR.mkdir(exist_ok=True)
    ts = datetime.now().strftime('%Y%m%d-%H%M%S')
    out = BACKUP_DIR / f'windy-private-cloud-backup-{ts}.zip'

    print(f"[Backup] Creating {out.name} ...")
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as zf:
        db = ROOT / 'instance' / 'cloud.db'
        if db.exists():
            zf.write(db, 'cloud.db')
            print("  + cloud.db")
        log = ROOT / 'activity.log'
        if log.exists():
            zf.write(log, 'activity.log')
            print("  + activity.log")
        if args.with_uploads:
            print("  + uploads/ (this may take a while)...")
            add_folder(zf, ROOT / 'uploads', 'uploads')

    size_mb = out.stat().st_size / (1024 * 1024)
    print(f"[Backup] Done: {out} ({size_mb:.1f} MB)")

    prune_old(args.keep)


if __name__ == '__main__':
    import os
    main()
