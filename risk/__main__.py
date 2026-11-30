"""python -m risk [--as-of YYYY-MM-DD] [--out DIR]   (reads the database named in .env)"""
import argparse

from . import ROOT
from .db import make_engine
from .pipeline import run, save, summary_markdown


def main():
    ap = argparse.ArgumentParser(description='Run Phases 1-3 and today\'s scoring on the database.')
    ap.add_argument('--as-of', help='treat this date as today (default: today, or AS_OF_DATE)')
    ap.add_argument('--out', default=str(ROOT / 'data' / 'risk-runs' / 'latest'), help='where to write the CSV files and summary')
    args = ap.parse_args()
    try:
        res = run(make_engine(), args.as_of)
    except KeyError as exc:
        raise SystemExit(f'Missing setting {exc} in .env (needs DB_NAME, DB_USERNAME, DB_PASSWORD, and DB_HOST/DB_PORT).')
    except ConnectionError as exc:
        raise SystemExit(str(exc))
    except Exception as exc:                                    # a missing table usually means the API has not created the schema yet
        if 'doesn' in str(exc) and 'exist' in str(exc):
            raise SystemExit(f'A table is missing ({exc.__class__.__name__}). Start the API once so it creates the tables, then load data.')
        raise
    out = save(res, args.out)
    print(summary_markdown(res)); print(f'Files written to {out}')


if __name__ == '__main__':
    main()
